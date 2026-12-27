#!/usr/bin/env python3
"""Drive the browser journeys over the built site, on loopback, and stop cleanly.

`browser_journeys.cjs` is the journey script; this is the runner that puts a served
build in front of it. Unless a base URL is passed, it binds the built site on an
ephemeral loopback port for the length of the run, waits until the site answers, runs
the journeys, and then stops the server and waits until the port is released. Nothing
is left listening and nothing is left running.

Playwright is not a dependency of this repository and this runner never assumes where
it lives: the module directory comes from `--node-modules` or from the `NODE_PATH`
already in the environment. Node reads `NODE_PATH` only for CommonJS `require`, which
is why the journey script is `.cjs`. Without a module directory that carries
Playwright the run is refused with exit 3 and nothing is started — a control suite on
a host with no browser is not a failure of this repository, and a missing browser is
never reported as a pass.

What this is evidence of: a local preview build, served on the loopback interface, in
Chromium. It is not a deployment and not a public site, and the CI control suite does
not need it: `tests/controls/test_local_serve.py` covers the serve, its lifecycle, the
make dry-run and the URL logic with the standard library alone.

Usage:
    python3 scripts/docs/run_browser_journeys.py --node-modules DIR [--widths 1280,320]
    python3 scripts/docs/run_browser_journeys.py --base-url URL --node-modules DIR
    python3 scripts/docs/run_browser_journeys.py --plan
Exit codes:
    0  every journey passed
    1  a journey failed, the server did not answer, or the port was not released
    2  the arguments are not usable
    3  node or Playwright is not available (nothing was started)
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import serve_local  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]
JOURNEY_SCRIPT = Path(__file__).resolve().parent / "browser_journeys.cjs"
DEFAULT_SITE = REPO_ROOT / "_site"
DEFAULT_VENDOR = REPO_ROOT / "docs" / "ethos" / "THE_ASPIRING_ETHOS.md"
DEFAULT_FIXTURE = REPO_ROOT / "tests" / "fixtures" / "developers" / "cost-fixture.csv"
JOURNEY_ID_RE = re.compile(r"\{\s*id:\s*'([^']+)'\s*,\s*title:\s*'([^']+)'")
READY_TIMEOUT_SECONDS = 30.0
PORT_RELEASE_TIMEOUT_SECONDS = 15.0


class RunRefused(RuntimeError):
    """The run cannot start, and the refusal is the report."""


class QuietLog:
    """Where the in-process server's request lines go unless --verbose is passed."""

    def write(self, _text: str) -> int:
        return 0

    def flush(self) -> None:
        return None


def journey_plan() -> list[tuple[str, str]]:
    """The journeys, read from the journey script so the two cannot drift apart."""
    text = JOURNEY_SCRIPT.read_text(encoding="utf-8")
    return JOURNEY_ID_RE.findall(text)


def check_widths(value: str) -> list[int]:
    try:
        widths = [int(item.strip()) for item in value.split(",") if item.strip()]
    except ValueError:
        raise RunRefused(f"--widths takes comma-separated pixel widths, not {value!r}") from None
    if not widths or any(width < 240 for width in widths):
        raise RunRefused(
            f"--widths takes pixel widths of 240 or more, not {value!r}: the 320 px reflow "
            "floor is one of the widths a journey must be able to check"
        )
    return widths


def resolve_node_modules(given: str) -> Path:
    """Where Playwright is: passed in, or already in NODE_PATH. Never guessed."""
    candidates = [given] if given.strip() else [os.environ.get("NODE_PATH", "")]
    for candidate in candidates:
        for item in candidate.split(os.pathsep):
            item = item.strip()
            if not item:
                continue
            path = Path(item)
            if (path / "playwright" / "package.json").is_file():
                return path.resolve()
    where = "--node-modules" if given.strip() else "NODE_PATH"
    raise RunRefused(
        f"no module directory carrying playwright was found through {where}: point "
        "--node-modules (or NODE_PATH) at a node_modules directory that holds playwright. "
        "Nothing was started, and this is not a pass: the journeys did not run"
    )


def resolve_node(given: str) -> str:
    node = given.strip() or shutil.which("node") or ""
    if not node:
        raise RunRefused("no node binary was found: pass --node or put node on PATH; "
                         "nothing was started")
    if not (Path(node).is_file() or shutil.which(node)):
        raise RunRefused(f"the node binary {node!r} is not there; nothing was started")
    return node


def start_server(site_root: Path, host: str, tls_cert: Path | None, tls_key: Path | None,
                 log_stream=None):
    """Serve the built site on an ephemeral loopback port, in this process."""
    if not (site_root / "index.html").is_file():
        raise RunRefused(
            f"{site_root} holds no built site (no index.html): build it with "
            "`bundle exec jekyll build --trace` first"
        )
    server = serve_local.make_server(host, 0, site_root, log_stream or QuietLog(),
                                     tls_cert, tls_key)
    port = server.server_address[1]
    if port == 4173:
        server.server_close()
        raise RunRefused(
            "the operating system handed this run port 4173, which the shared lane runner "
            "books for itself: no docs serve takes it, so the run stops here"
        )
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.2},
                              daemon=True)
    thread.start()
    return server, port, thread


def wait_until_answering(url: str, cacert: Path | None, seconds: float = READY_TIMEOUT_SECONDS) -> bool:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if serve_local.answers(url, cacert):
            return True
        time.sleep(0.1)
    return False


def stop_server(server, port: int, host: str, thread) -> bool:
    """Stop the server this run started and wait for the port to be free again."""
    server.shutdown()
    server.server_close()
    thread.join(timeout=5.0)
    deadline = time.monotonic() + PORT_RELEASE_TIMEOUT_SECONDS
    while time.monotonic() < deadline:
        if serve_local.port_is_free(host, port):
            return True
        time.sleep(0.1)
    return False


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--plan", action="store_true",
                        help="print the journeys this runner drives and exit")
    parser.add_argument("--base-url", default="",
                        help="run against a site already served, instead of starting one")
    parser.add_argument("--site", default=str(DEFAULT_SITE), help="the built site directory")
    parser.add_argument("--host", default=serve_local.DEFAULT_HOST, help="loopback bind address")
    parser.add_argument("--node", default="", help="the node binary (default: node on PATH)")
    parser.add_argument("--node-modules", default="",
                        help="the node_modules directory that carries playwright (or NODE_PATH)")
    parser.add_argument("--widths", default="1280,320", help="comma-separated viewport widths")
    parser.add_argument("--reduced-motion", action="store_true",
                        help="also run the pages with prefers-reduced-motion: reduce")
    parser.add_argument("--headed", action="store_true", help="show the browser while it runs")
    parser.add_argument("--verbose", action="store_true",
                        help="print the served requests while the journeys run")
    parser.add_argument("--vendor", default=str(DEFAULT_VENDOR),
                        help="the vendored operator-authored Ethos text")
    parser.add_argument("--fixture", default=str(DEFAULT_FIXTURE),
                        help="the committed developer diagnostic fixture")
    parser.add_argument("--tls-cert", default="", help="leaf certificate for a TLS serve")
    parser.add_argument("--tls-key", default="", help="the key for that certificate")
    parser.add_argument("--cacert", default="", help="the CA file for this runner's own probe")
    parser.add_argument("--out", default="", help="write the journey results as JSON here")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.plan:
        for identifier, title in journey_plan():
            print(f"{identifier} {title}")
        return 0

    try:
        widths = check_widths(args.widths)
    except RunRefused as error:
        print(f"browser-journeys: REFUSED — {error}", file=sys.stderr)
        return 2

    try:
        node = resolve_node(args.node)
        node_modules = resolve_node_modules(args.node_modules)
        for label, path in (("vendor", args.vendor), ("fixture", args.fixture)):
            if not Path(path).is_file():
                raise RunRefused(f"the {label} file is not there: {path}")
        host = serve_local.loopback_host(args.host)
        tls_cert, tls_key = serve_local.tls_paths(args.tls_cert, args.tls_key)
        cacert = Path(args.cacert) if args.cacert.strip() else None
        if cacert is not None and not cacert.is_file():
            raise RunRefused(f"the CA file is not there: {cacert}")
    except serve_local.ServeRefused as error:
        print(f"browser-journeys: REFUSED — {error}", file=sys.stderr)
        return 2
    except RunRefused as error:
        print(f"browser-journeys: REFUSED — {error}", file=sys.stderr)
        return 3

    server = None
    thread = None
    port = 0
    scheme = "https" if tls_cert else "http"
    if args.base_url.strip():
        base_url = args.base_url.strip().rstrip("/")
        if not wait_until_answering(base_url + "/", cacert):
            print(f"browser-journeys: nothing answers at {base_url}/; no server was started here",
                  file=sys.stderr)
            return 1
    else:
        try:
            server, port, thread = start_server(
                Path(args.site).resolve(), host, tls_cert, tls_key,
                sys.stderr if args.verbose else None,
            )
        except RunRefused as error:
            print(f"browser-journeys: REFUSED — {error}", file=sys.stderr)
            return 3
        base_url = serve_local.url_for(scheme, host, port).rstrip("/")
        if not wait_until_answering(base_url + "/", cacert):
            stop_server(server, port, host, thread)
            print(f"browser-journeys: the served build never answered {base_url}/",
                  file=sys.stderr)
            return 1
        print(f"browser-journeys: serving {args.site} at {base_url}/ (port {port}, loopback)")

    command = [
        node, str(JOURNEY_SCRIPT),
        "--base-url", base_url,
        "--vendor", args.vendor,
        "--fixture", args.fixture,
        "--widths", ",".join(str(width) for width in widths),
    ]
    if args.reduced_motion:
        command.append("--reduced-motion")
    if args.headed:
        command.append("--headed")
    if args.out:
        command.extend(["--out", args.out])

    environment = dict(os.environ)
    environment["NODE_PATH"] = str(node_modules)
    environment.setdefault("PYTHONDONTWRITEBYTECODE", "1")
    if cacert is not None:
        environment["NODE_EXTRA_CA_CERTS"] = str(cacert)

    returncode = 1
    try:
        completed = subprocess.run(command, cwd=str(REPO_ROOT), env=environment, check=False)
        returncode = completed.returncode
    finally:
        if server is not None:
            released = stop_server(server, port, host, thread)
            print(
                f"browser-journeys: stopped the server it started; port {port} "
                f"{'released' if released else 'STILL BOUND'}"
            )
            if not released and returncode == 0:
                returncode = 1
    if returncode == 3:
        print("browser-journeys: playwright was not resolvable in the browser process",
              file=sys.stderr)
    elif returncode != 0:
        print("browser-journeys: at least one journey failed", file=sys.stderr)
    return returncode


if __name__ == "__main__":
    sys.exit(main())
