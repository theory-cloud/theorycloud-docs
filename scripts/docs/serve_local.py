#!/usr/bin/env python3
"""Serve the built site on the loopback interface — from a lane, or by hand.

This is the docs half of the local lane serve: the built `_site` tree, served to
this machine only, on a port a lane derives from its own lane id, with a
per-lane state file that says what is running and a `down` that stops exactly
that and nothing else. It is a local preview build and never a deployment: the
server binds loopback and refuses every other address by name, it serves the
build product as it is, and it publishes nothing.

What a lane harness calls
--------------------------

The cross-application lane entry point substitutes the lane id into a member's
manifest command and runs it from that member's tree, after a dry run that must
print the lane id back (`cross_application.py`: `_substitute` and
`_require_harness_accepts_lane`). This repository's `Makefile` is that harness:
`make local-docs-up LANE=<lane>` and `make local-docs-down LANE=<lane>` expand
the lane id into the command lines below. The Makefile checks that lane id while it
is read — 6 to 41 characters of `a-z`, `0-9` and `-`, the first of them `a-z` or
`0-9`, the grammar the lane harness issues its ids from — and refuses anything else
at parse time, so a dry run (`make ... -n`) prints a lane id only when the value is
one, and executes nothing either way. `check_lane_id` below is this script's own
check on its own way in, and it is deliberately no narrower than that grammar: an id
the harness issues reaches the serve, and the record and the state directory come
from the lane id itself.

Lane TLS: a lane is served over TLS with a leaf certificate its lane CA signed.
This script takes the pair as `--tls-cert` and `--tls-key` (make: `TLS_CERT=` and
`TLS_KEY=`), and the CA file as `--cacert` (make: `CACERT=`), which is used only
for this script's own readiness probe. With no pair given the site is served over
plain HTTP on loopback: the pair is the lane bring-up's to hand over, and this
script has no way to sign its own.

Where the state lives
---------------------

One directory per lane id, outside the repository, under
`${TMPDIR:-/tmp}/theorycloud-docs-lanes/<lane id>/`:

  * `server.json` — the one record of what this lane's serve is: pid, host, port,
    scheme, the site root it serves, and the URL it answers on;
  * `serve.log` — the server's own log.

`down` reads that record, proves the recorded pid is *this lane's* serve by
reading its command line, and only then signals it: never a pattern, never a
broad kill. The directory is removed once the port is released.

Liveness: an answer, not a record. A lane harness probes a member's own health
path and counts any HTTP answer as served; the site root `/` answers 200 from a
build, and a 404 anywhere else is still an answer. So no path is invented here
that the site does not have: this server serves the built site and nothing else.

Usage:
    python3 scripts/docs/serve_local.py --lane LANE --up [--port N] [--host H]
                                       [--site DIR] [--build auto|always|never]
                                       [--tls-cert FILE --tls-key FILE] [--cacert FILE]
    python3 scripts/docs/serve_local.py --lane LANE --down
    python3 scripts/docs/serve_local.py --lane LANE --status
    python3 scripts/docs/serve_local.py --lane LANE --serve [--port N]   # foreground
One of `--up`, `--down`, `--status` or `--serve` is required: a bare `--lane <id>`
asks for nothing and is refused by the argument parser (exit 2) rather than taken
for an up, so no server is ever started by a command that named no action.
Exit codes:
    0  the request was carried out (including: already up, already stopped)
    1  the server did not come up, did not stop, or the record is not ours
    2  the request was refused before anything was started or signalled
"""

from __future__ import annotations

import argparse
import errno
import hashlib
import http.server
import ipaddress
import json
import mimetypes
import os
import re
import shlex
import shutil
import signal
import socket
import ssl
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote, urlsplit

REPO_ROOT = Path(__file__).resolve().parents[2]

LANES_ROOT_NAME = "theorycloud-docs-lanes"
STATE_NAME = "server.json"
LOG_NAME = "serve.log"

DEFAULT_LANE = "local"
DEFAULT_HOST = "127.0.0.1"
DEFAULT_SITE = "_site"
# The two addresses this serve binds. Nothing else is ever bound, and the record and
# the URL name whichever of the two was bound.
LOOPBACK_BIND_ADDRESSES = ("127.0.0.1", "::1")

# The deterministic port window a lane id maps into. A port outside this window is
# only ever taken when it is passed explicitly, and a port inside it is never taken
# from another live listener: an occupied port is a refusal, not a search that walks
# into somebody else's lane.
PORT_WINDOW = (4300, 4899)

# Ports this serve never takes, even when asked for by number. The shared Factory
# lane runner books 4173 for itself, so a docs preview on it would take a port that
# is not ours to use.
RESERVED_PORTS = {
    4173: "the shared lane runner books this port; a docs preview never takes it",
}

LANE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")

READY_TIMEOUT_SECONDS = 30.0
PORT_RELEASE_TIMEOUT_SECONDS = 20.0
STOP_TIMEOUT_SECONDS = 10.0
KILL_TIMEOUT_SECONDS = 5.0
PROBE_TIMEOUT_SECONDS = 5.0

CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".htm": "text/html; charset=utf-8",
    ".md": "text/markdown; charset=utf-8",
    ".txt": "text/plain; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".svg": "image/svg+xml",
    ".xml": "application/xml; charset=utf-8",
    ".csv": "text/csv; charset=utf-8",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".ico": "image/x-icon",
    ".woff2": "font/woff2",
}


class ServeRefused(RuntimeError):
    """The request is refused, and the refusal is the report. Nothing was started."""


# --- the lane, its directory and its port -------------------------------------------


def lanes_root(environ: dict[str, str] | None = None) -> Path:
    """Where a lane's state lives: the host's temporary directory, never the repository."""
    source = os.environ if environ is None else environ
    base = (source.get("TMPDIR") or "").strip() or "/tmp"
    return Path(base) / LANES_ROOT_NAME


def lane_state_dir(lane: str, environ: dict[str, str] | None = None) -> Path:
    return lanes_root(environ) / check_lane_id(lane)


def check_lane_id(lane: str) -> str:
    """A lane id is one path segment and nothing else.

    A lane id comes from outside this repository — a lane harness substitutes it
    into a command line — so it is checked before it is ever joined to a path: no
    separator, no `..`, nothing but the characters a lane id is made of.
    """
    value = (lane or "").strip()
    if not value:
        raise ServeRefused(
            "no lane id was given: a serve is per lane, so pass LANE=<lane id> (make) or "
            "--lane <lane id>"
        )
    if not LANE_ID_RE.match(value) or set(value) == {"."}:
        raise ServeRefused(
            f"lane id {value!r} is not a lane id: letters, digits, '.', '_' and '-' only, "
            "starting with a letter or digit, at most 64 characters, and no path separator"
        )
    return value


def port_for_lane(lane: str) -> int:
    """The port a lane id maps to: deterministic, inside the window, and only its own.

    Deterministic so two runs of the same lane land on the same port; inside a high
    loopback window so two lanes rarely contend; and never a reserved port. A
    contended port is refused rather than re-hashed, because walking to the next
    free port is how a lane ends up serving on a port its own record does not name.
    """
    first, last = PORT_WINDOW
    span = last - first + 1
    digest = hashlib.sha256(check_lane_id(lane).encode("utf-8")).digest()
    offset = int.from_bytes(digest[:8], "big") % span
    return first + offset


def check_port(port: int, explicit: bool) -> int:
    if port in RESERVED_PORTS:
        raise ServeRefused(f"port {port} is reserved: {RESERVED_PORTS[port]}")
    if not explicit:
        return port
    if not 1024 <= port <= 65535:
        raise ServeRefused(
            f"port {port} is not a port a person can bind without privilege: pass a port "
            "between 1024 and 65535, or leave PORT unset to let the lane id choose one"
        )
    return port


# --- loopback only ------------------------------------------------------------------


def loopback_host(host: str) -> str:
    """The one address this serve binds, chosen from two literals, or a refusal.

    The value returned is `127.0.0.1` or `::1` and nothing else, so the address a
    socket is bound to is never a string that reached here from outside: `0.0.0.0`,
    `::` and any other interface are refused by name rather than quietly narrowed,
    and `localhost` is taken as the `127.0.0.1` it actually binds — the record and
    the URL then name the address being served. The build this serves is a local
    preview and no public address serves it.
    """
    value = (host or "").strip()
    if not value:
        raise ServeRefused(
            "no bind address was given: this serve binds loopback and names it, "
            "127.0.0.1 or ::1"
        )
    if value.lower() == "localhost":
        return "127.0.0.1"
    if value in LOOPBACK_BIND_ADDRESSES:
        return value
    try:
        address = ipaddress.ip_address(value.strip("[]"))
    except ValueError:
        raise ServeRefused(
            f"bind address {value!r} is not one of the two loopback addresses this serve "
            "binds, 127.0.0.1 or ::1: a preview never binds a public interface, and the "
            "record names the address that is really bound"
        ) from None
    if not address.is_loopback:
        raise ServeRefused(
            f"bind address {value!r} is not loopback: this serve binds 127.0.0.1 or ::1 and "
            "refuses every other address, so a preview never becomes a public site"
        )
    text = str(address)
    if text in LOOPBACK_BIND_ADDRESSES:
        return text
    raise ServeRefused(
        f"bind address {value!r} is a loopback address this serve does not bind: it binds "
        "127.0.0.1 or ::1, and the record and the URL name the address that is really bound"
    )


def family_for(host: str) -> int:
    return socket.AF_INET6 if host == "::1" else socket.AF_INET


def bind_target(host: str) -> tuple[int, str]:
    """The address family and the literal address a socket binds here.

    The two literals are chosen here and nowhere else: an empty or wildcard address
    cannot reach a `bind` call through any caller, because there is no branch that
    returns one.
    """
    address = loopback_host(host)
    if address == "::1":
        return socket.AF_INET6, "::1"
    return socket.AF_INET, "127.0.0.1"


def port_is_free(host: str, port: int) -> bool:
    """Whether this process could take the port right now. Nothing is left listening."""
    family, target = bind_target(host)
    try:
        with socket.socket(family, socket.SOCK_STREAM) as probe:
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            probe.bind((target, port))
        return True
    except OSError as error:
        if error.errno in (errno.EADDRINUSE, errno.EACCES):
            return False
        raise


# --- resolving a request against the built site -------------------------------------


@dataclass(frozen=True)
class Resolution:
    """What one request path means: a file, a redirect, a refusal, or nothing there."""

    kind: str  # "file" | "redirect" | "forbidden" | "missing"
    target: str = ""


def resolve_path(site_root: Path, request_path: str) -> Resolution:
    """Resolve one request path inside the site root, refusing anything that leaves it.

    Clean URLs are the site's own shape: `/worksheet/` is `_site/worksheet/index.html`
    and `/worksheet` is a redirect to it, so a reader's address bar keeps the trailing
    slash the build gives a page. Traversal is refused rather than normalized: a
    percent-encoded `..`, a backslash, a NUL byte or a symlink out of the tree is a
    refusal, not a path this server quietly rewrites.
    """
    raw = urlsplit(request_path).path or "/"
    if "\x00" in raw or "\\" in raw:
        return Resolution("forbidden")
    decoded = unquote(raw)
    if "\x00" in decoded or "\\" in decoded:
        return Resolution("forbidden")
    segments = [segment for segment in decoded.split("/") if segment not in ("", ".")]
    if any(segment == ".." for segment in segments):
        return Resolution("forbidden")
    root = Path(site_root).resolve()
    candidate = root.joinpath(*segments) if segments else root
    try:
        candidate.resolve().relative_to(root)
    except ValueError:
        return Resolution("forbidden")
    if candidate.is_dir():
        if not decoded.endswith("/"):
            return Resolution("redirect", decoded + "/")
        index = candidate / "index.html"
        if index.is_file():
            return Resolution("file", str(index))
        return Resolution("missing")
    if candidate.is_file():
        return Resolution("file", str(candidate))
    return Resolution("missing")


def content_type(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix in CONTENT_TYPES:
        return CONTENT_TYPES[suffix]
    guessed, _ = mimetypes.guess_type(str(path))
    return guessed or "application/octet-stream"


# --- the server -----------------------------------------------------------------------


class SiteHandler(http.server.BaseHTTPRequestHandler):
    """The built site, served as it is. No listing, no rewrite, no other path."""

    protocol_version = "HTTP/1.1"
    server_version = "theorycloud-docs-serve-local"
    sys_version = ""

    def do_GET(self) -> None:  # noqa: N802 - the base class names these
        self._respond(send_body=True)

    def do_HEAD(self) -> None:  # noqa: N802
        self._respond(send_body=False)

    def _respond(self, send_body: bool) -> None:
        resolution = resolve_path(self.server.site_root, self.path)
        if resolution.kind == "file":
            body = Path(resolution.target).read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", content_type(Path(resolution.target)))
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            if send_body:
                self.wfile.write(body)
            return
        if resolution.kind == "redirect":
            self.send_response(301)
            self.send_header("Location", resolution.target)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if resolution.kind == "forbidden":
            self._plain(403, "403: that path is not inside this site", send_body)
            return
        self._plain(404, "404: no page at that path in this build", send_body)

    def _plain(self, status: int, text: str, send_body: bool) -> None:
        body = (text + "\n").encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if send_body:
            self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        stream = getattr(self.server, "log_stream", None) or sys.stderr
        stream.write(
            "serve-local: %s - %s\n" % (self.address_string(), format % args)
        )
        stream.flush()


class LoopbackSiteServer(http.server.ThreadingHTTPServer):
    """One thread per connection.

    A browser keeps its connection open between a page and its stylesheet, so a
    server that handled one connection at a time would hold the stylesheet behind
    the page that asked for it and the page would never finish loading. Threads
    (daemon, so a stop is never held up by an idle connection) are what keeps a
    kept-alive connection from starving the next one.
    """

    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, address, site_root: Path, log_stream):
        self.site_root = Path(site_root).resolve()
        self.log_stream = log_stream
        super().__init__(address, SiteHandler)


def make_server(host: str, port: int, site_root: Path, log_stream, tls_cert: Path | None,
                tls_key: Path | None) -> LoopbackSiteServer:
    address = loopback_host(host)
    family = family_for(address)
    server_class = LoopbackSiteServer
    if family == socket.AF_INET6:
        server_class = type("LoopbackSiteServer6", (LoopbackSiteServer,),
                            {"address_family": socket.AF_INET6})
    server = server_class((address, port), site_root, log_stream)
    if tls_cert is not None and tls_key is not None:
        # The serving side of a lane TLS pair: the standard library's own safe default
        # for a server, TLS 1.2 as an explicit floor, and the lane's leaf certificate
        # and key loaded from the paths the lane handed over. No authority is created
        # or stored here.
        context = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        context.load_cert_chain(certfile=str(tls_cert), keyfile=str(tls_key))
        server.socket = context.wrap_socket(server.socket, server_side=True)
    return server


def serve_forever(server: LoopbackSiteServer) -> None:
    """Serve until SIGTERM or SIGINT, then close the socket the way a lane expects."""
    stopping = threading.Event()

    def _stop(_number, _frame) -> None:
        stopping.set()
        threading.Thread(target=server.shutdown, daemon=True).start()

    for number in (signal.SIGTERM, signal.SIGINT):
        signal.signal(number, _stop)
    try:
        server.serve_forever(poll_interval=0.2)
    finally:
        server.server_close()


# --- what answers, and what the record says ------------------------------------------


def url_for(scheme: str, host: str, port: int) -> str:
    shown = f"[{host}]" if ":" in host else host
    return f"{scheme}://{shown}:{port}/"


def probe_context(cacert: Path | None) -> ssl.SSLContext:
    """The context this serve probes its own HTTPS address with.

    It is the standard library's own safe default (`create_default_context`) with
    TLS 1.2 as an explicit floor, and nothing here lowers either. With a CA file the
    probe verifies the certificate against that CA, which is the check a lane harness
    takes of a member's own address; without one it verifies against this host's own
    trust store. Either way a certificate this process cannot verify is still an
    answer rather than silence — `answers` says so — because the question is whether
    the server is there, not whether this process was handed its authority.
    """
    context = ssl.create_default_context(cafile=str(cacert) if cacert is not None else None)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    return context


def answers(url: str, cacert: Path | None = None) -> bool:
    """Whether something answers at that address at all.

    An answer is a response — 200, or any other status — and only a refused
    connection is absence. That is the same reading a lane harness takes of a
    member's health path, so a build that answers 404 somewhere still counts as
    served and is never started a second time.
    """
    context = None
    if url.startswith("https://"):
        context = probe_context(cacert)
    try:
        urllib.request.urlopen(url, context=context, timeout=PROBE_TIMEOUT_SECONDS)
        return True
    except urllib.error.HTTPError:
        return True
    except urllib.error.URLError as error:
        # A TLS handshake this process will not vouch for is still a handshake: an
        # answer at that address, never absence. Only a refused connection is silence.
        return isinstance(error.reason, ssl.SSLError)
    except (OSError, ValueError):
        return False


def read_state(state_dir: Path) -> dict | None:
    path = state_dir / STATE_NAME
    if not path.is_file():
        return None
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return record if isinstance(record, dict) else None


def write_state(state_dir: Path, record: dict) -> Path:
    state_dir.mkdir(parents=True, exist_ok=True)
    path = state_dir / STATE_NAME
    temporary = state_dir / (STATE_NAME + ".tmp")
    temporary.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    temporary.replace(path)
    return path


def pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def process_command(pid: int) -> str:
    try:
        completed = subprocess.run(
            ["ps", "-o", "command=", "-p", str(pid)],
            capture_output=True, text=True, check=False,
        )
    except OSError:
        return ""
    return completed.stdout.strip()


def is_this_lane_serve(pid: int, lane: str) -> bool:
    """Whether that pid is *this lane's* docs serve, read off its own command line.

    `down` signals one pid and only when that pid's command line says it is this
    script, started with this lane id. A recorded pid that has been reused by
    something else is a refusal, never a kill.
    """
    command = process_command(pid)
    if not command:
        return False
    try:
        tokens = shlex.split(command)
    except ValueError:
        tokens = command.split()
    if not any(Path(token).name == "serve_local.py" for token in tokens):
        return False
    recorded_lane = ""
    for index, token in enumerate(tokens):
        if token == "--lane" and index + 1 < len(tokens):
            recorded_lane = tokens[index + 1]
        elif token.startswith("--lane="):
            recorded_lane = token.split("=", 1)[1]
    return recorded_lane == lane


def live_state(state_dir: Path, lane: str) -> dict | None:
    """The lane's serve, when there is one that is both ours and still answering."""
    record = read_state(state_dir)
    if not record:
        return None
    pid = record.get("pid")
    if not isinstance(pid, int) or not pid_alive(pid):
        return None
    if not is_this_lane_serve(pid, lane):
        return None
    cacert = None
    recorded_ca = record.get("cacert")
    if recorded_ca and Path(recorded_ca).is_file():
        cacert = Path(recorded_ca)
    if not answers(str(record.get("url", "")), cacert):
        return None
    return record


# --- the build product ----------------------------------------------------------------


def ensure_site(site_root: Path, mode: str) -> Path:
    """The directory to serve: the built site, built first when the mode says so."""
    index = site_root / "index.html"
    if mode == "never" and not index.is_file():
        raise ServeRefused(
            f"{site_root} holds no built site (no index.html) and the build mode is "
            "'never': build it with `bundle exec jekyll build --trace` first"
        )
    if index.is_file() and mode in ("auto", "never"):
        return site_root.resolve()
    print(f"docs-serve: building the site for {site_root} with `bundle exec jekyll build --trace`",
          file=sys.stderr)
    completed = subprocess.run(
        ["bundle", "exec", "jekyll", "build", "--trace"], cwd=str(REPO_ROOT), check=False
    )
    if completed.returncode != 0:
        raise ServeRefused(
            f"the site did not build (exit {completed.returncode}); nothing was started"
        )
    if not index.is_file():
        raise ServeRefused(
            f"the build reported success and {site_root} still holds no index.html; "
            "nothing was started"
        )
    return site_root.resolve()


def resolve_site(site: str) -> Path:
    path = Path(site)
    return path if path.is_absolute() else (REPO_ROOT / path)


# --- tls ------------------------------------------------------------------------------


def tls_paths(cert: str, key: str) -> tuple[Path | None, Path | None]:
    cert_value = (cert or "").strip()
    key_value = (key or "").strip()
    if not cert_value and not key_value:
        return None, None
    if not cert_value or not key_value:
        raise ServeRefused(
            "a TLS serve takes both a certificate and its key: pass --tls-cert and --tls-key "
            "(make: TLS_CERT= and TLS_KEY=), or neither for a plain loopback serve"
        )
    cert_path, key_path = Path(cert_value), Path(key_value)
    for label, path in (("certificate", cert_path), ("key", key_path)):
        if not path.is_file():
            raise ServeRefused(f"the TLS {label} is not there: {path}")
    return cert_path, key_path


# --- commands -------------------------------------------------------------------------


def _record(lane: str, host: str, port: int, scheme: str, site_root: Path, cacert: Path | None,
            build: str) -> dict:
    return {
        "lane": lane,
        "pid": os.getpid(),
        "host": host,
        "port": port,
        "scheme": scheme,
        "url": url_for(scheme, host, port),
        "site_root": str(site_root),
        "cacert": str(cacert) if cacert else "",
        "build": build,
        "evidence_class": "local",
    }


def _redirect_stdio(log_path: Path) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    handle = os.open(str(log_path), os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    devnull = os.open(os.devnull, os.O_RDONLY)
    os.dup2(devnull, 0)
    os.dup2(handle, 1)
    os.dup2(handle, 2)
    os.close(devnull)
    os.close(handle)


def command_serve(args, lane: str, site_root: Path, host: str, port: int, tls_cert, tls_key,
                  cacert, state_dir: Path) -> int:
    """Foreground: serve until a signal. The record is written before the first answer."""
    scheme = "https" if tls_cert else "http"
    record = _record(lane, host, port, scheme, site_root, cacert, args.build)
    write_state(state_dir, record)
    log_stream = sys.stderr
    server = make_server(host, port, site_root, log_stream, tls_cert, tls_key)
    print(
        f"docs-serve: lane {lane} serving {record['url']} from {site_root} "
        f"(pid {record['pid']}, state {state_dir})",
        file=sys.stderr,
    )
    serve_forever(server)
    return 0


def command_up(args) -> int:
    lane = check_lane_id(args.lane)
    state_dir = lane_state_dir(lane)
    host = loopback_host(args.host)

    # A second `up` for the same lane starts nothing and builds nothing: the lane is
    # already served, and saying so is the whole answer.
    running = live_state(state_dir, lane)
    if running:
        print(
            f"docs-serve: lane {lane} is already served at {running['url']} "
            f"(pid {running['pid']}); nothing started"
        )
        return 0

    site_root = ensure_site(resolve_site(args.site), args.build)
    tls_cert, tls_key = tls_paths(args.tls_cert, args.tls_key)
    cacert = Path(args.cacert) if (args.cacert or "").strip() else None
    if cacert is not None and not cacert.is_file():
        raise ServeRefused(f"the CA file is not there: {cacert}")
    scheme = "https" if tls_cert else "http"

    explicit = args.port is not None
    port = check_port(int(args.port) if explicit else port_for_lane(lane), explicit)
    if not port_is_free(host, port):
        raise ServeRefused(
            f"port {port} on {host} is occupied by another process, so lane {lane} will not "
            f"serve there: stop what holds it, or pass PORT=<port> (make) / --port (here) to "
            "choose another port explicitly"
        )

    if args.serve:
        return command_serve(args, lane, site_root, host, port, tls_cert, tls_key, cacert,
                             state_dir)

    log_path = state_dir / LOG_NAME
    state_dir.mkdir(parents=True, exist_ok=True)
    sys.stdout.flush()
    sys.stderr.flush()
    pid = os.fork()
    if pid == 0:
        os.setsid()
        _redirect_stdio(log_path)
        try:
            write_state(state_dir, _record(lane, host, port, scheme, site_root, cacert,
                                           args.build))
            server = make_server(host, port, site_root, sys.stderr, tls_cert, tls_key)
            print(
                f"docs-serve: lane {lane} serving {url_for(scheme, host, port)} from "
                f"{site_root} (pid {os.getpid()}, state {state_dir})",
                file=sys.stderr,
            )
            serve_forever(server)
        finally:
            os._exit(0)

    url = url_for(scheme, host, port)
    deadline = time.monotonic() + READY_TIMEOUT_SECONDS
    ready = False
    while time.monotonic() < deadline:
        waited, _status = os.waitpid(pid, os.WNOHANG)
        if waited == pid:
            print(f"docs-serve: the server exited before it answered; log {log_path}",
                  file=sys.stderr)
            print(_tail(log_path), file=sys.stderr)
            return 1
        record = read_state(state_dir)
        if record and record.get("pid") == pid and answers(url, cacert):
            ready = True
            break
        time.sleep(0.1)
    if not ready:
        try:
            os.kill(pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        print(f"docs-serve: the server did not answer {url} within "
              f"{READY_TIMEOUT_SECONDS:.0f}s; it was stopped, and log {log_path} says why",
              file=sys.stderr)
        print(_tail(log_path), file=sys.stderr)
        return 1
    print(
        f"docs-serve: lane {lane} serving {url} from {site_root} "
        f"(pid {pid}, state {state_dir})"
    )
    print(f"docs-serve: stop it with `make local-docs-down LANE={lane}`")
    return 0


def _tail(path: Path, lines: int = 20) -> str:
    try:
        text = path.read_text(encoding="utf-8", errors="replace").strip().splitlines()
    except OSError:
        return ""
    return "\n".join(text[-lines:])


def command_down(args) -> int:
    lane = check_lane_id(args.lane)
    state_dir = lane_state_dir(lane)
    record = read_state(state_dir)
    if not record:
        print(f"docs-serve: lane {lane} is not served here; nothing to stop")
        return 0
    pid = record.get("pid")
    if not isinstance(pid, int) or not pid_alive(pid):
        print(f"docs-serve: lane {lane}'s recorded server (pid {pid}) is already gone; "
              "clearing the record")
        shutil.rmtree(state_dir, ignore_errors=True)
        return 0
    if not is_this_lane_serve(pid, lane):
        raise ServeRefused(
            f"the process recorded for lane {lane} (pid {pid}) is not this lane's docs serve "
            f"— its command line is {process_command(pid)[:200]!r} — so nothing was signalled "
            f"and {state_dir} is left as it is"
        )
    host = str(record.get("host") or DEFAULT_HOST)
    port = record.get("port")
    try:
        os.kill(pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    deadline = time.monotonic() + STOP_TIMEOUT_SECONDS
    while time.monotonic() < deadline and pid_alive(pid):
        time.sleep(0.1)
    if pid_alive(pid):
        try:
            os.kill(pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        kill_deadline = time.monotonic() + KILL_TIMEOUT_SECONDS
        while time.monotonic() < kill_deadline and pid_alive(pid):
            time.sleep(0.1)
        if pid_alive(pid):
            print(f"docs-serve: lane {lane}'s server (pid {pid}) did not stop; "
                  f"{state_dir} is left as it is", file=sys.stderr)
            return 1
        print(f"docs-serve: lane {lane}'s server (pid {pid}) ignored SIGTERM and was killed",
              file=sys.stderr)
    if isinstance(port, int):
        release_deadline = time.monotonic() + PORT_RELEASE_TIMEOUT_SECONDS
        while time.monotonic() < release_deadline and not port_is_free(host, port):
            time.sleep(0.1)
        if not port_is_free(host, port):
            print(f"docs-serve: port {port} was still bound {PORT_RELEASE_TIMEOUT_SECONDS:.0f}s "
                  f"after pid {pid} stopped; {state_dir} is left so the record is not lost",
                  file=sys.stderr)
            return 1
    shutil.rmtree(state_dir, ignore_errors=True)
    print(f"docs-serve: lane {lane} stopped (pid {pid}, port {port}); {state_dir} removed")
    return 0


def command_status(args) -> int:
    lane = check_lane_id(args.lane)
    state_dir = lane_state_dir(lane)
    record = read_state(state_dir)
    if not record:
        print(f"docs-serve: lane {lane} is not served here")
        return 0
    live = live_state(state_dir, lane)
    if live:
        print(f"docs-serve: lane {lane} is served at {live['url']} (pid {live['pid']}, "
              f"root {live['site_root']})")
        return 0
    print(f"docs-serve: lane {lane} has a record at {state_dir} that does not answer "
          f"(pid {record.get('pid')}, url {record.get('url')})")
    return 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Serve the built site on loopback, per lane.",
    )
    parser.add_argument("--lane", default=os.environ.get("LANE", DEFAULT_LANE),
                        help="the lane this serve belongs to (default: %(default)s)")
    # One of the four actions is required. A bare `--lane <id>` names a lane and asks for
    # nothing: it is an argument error (exit 2) and never falls through to an up.
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--up", action="store_true",
                        help="ensure this lane's server is up (idempotent)")
    action.add_argument("--down", action="store_true", help="stop this lane's server")
    action.add_argument("--status", action="store_true", help="report this lane's serve")
    action.add_argument("--serve", action="store_true", help="serve in the foreground")
    parser.add_argument("--host", default=DEFAULT_HOST, help="loopback bind address")
    parser.add_argument("--port", default=None, help="port; derived from the lane when unset")
    parser.add_argument("--site", default=DEFAULT_SITE, help="the built site directory")
    parser.add_argument("--build", default="auto", choices=("auto", "always", "never"),
                        help="when to build the site before serving")
    parser.add_argument("--tls-cert", default="", help="leaf certificate for a lane TLS serve")
    parser.add_argument("--tls-key", default="", help="the key for that certificate")
    parser.add_argument("--cacert", default="",
                        help="CA file for this script's own readiness probe")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.port is not None and not str(args.port).strip():
        args.port = None
    try:
        # `build_parser` requires exactly one of these four, so a command that named no
        # action never reaches a server: the parser refused it before this point.
        if args.down:
            return command_down(args)
        if args.status:
            return command_status(args)
        if args.serve:
            args.up = True
        return command_up(args)
    except ServeRefused as error:
        print(f"docs-serve: REFUSED — {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
