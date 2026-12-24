"""Controls for the local lane serve, its make contract and the browser journey runner.

The site here is served on loopback for a lane, and these are the controls that hold
without a browser: the request-path resolution (clean URLs inside the site root,
traversal refused), the port and address rules (a lane's own port window, loopback
only, the reserved port never taken), the lane id grammar the Makefile enforces while
it is read (a value outside it refused at parse time, with no marker written, nothing
started and no recipe line printed, under `-n` and without it), the guard on the other
eight variables a recipe line interpolates — `HOST`, `PORT`, `SITE`, `BUILD`,
`TLS_CERT`, `TLS_KEY`, `CACERT`, `PYTHON` — which are read with `$(value ...)` and
allowlisted at parse time the same way, the `make` dry-run contract a lane harness
relies on (a valid lane id printed, nothing executed), the up/down lifecycle over a real
loopback server, the refusals — a command that names no action among them — and the TLS
pair.

Nothing in these controls is ever killed by name or by pattern: a lane a test starts is
stopped through `make local-docs-down LANE=<that lane>`, which reads that lane's own
record, proves the recorded pid's command line is that lane's serve, and signals only
that pid.

Playwright is not needed by any of them and is never imported here: the browser
journeys themselves are driven by `scripts/docs/run_browser_journeys.py` against a
real Chromium, and what this suite checks about them is that their plan, their
refusals and their arguments are the ones this repository states.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import socket
import ssl
import string
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from tests.support import REPO_ROOT, load_module

serve_local = load_module("scripts/docs/serve_local.py")
runner = load_module("scripts/docs/run_browser_journeys.py")

SERVE_SCRIPT = REPO_ROOT / "scripts" / "docs" / "serve_local.py"
RUNNER_SCRIPT = REPO_ROOT / "scripts" / "docs" / "run_browser_journeys.py"
JOURNEY_SCRIPT = REPO_ROOT / "scripts" / "docs" / "browser_journeys.cjs"
MAKEFILE = REPO_ROOT / "Makefile"

# The lane id grammar the lane harness issues ids from — 6 to 41 characters of a-z, 0-9
# and -, the first of them a-z or 0-9 — and the one the Makefile enforces while it is
# read, before any recipe line is printed or run.
LANE_GRAMMAR = re.compile(r"^[a-z0-9][a-z0-9-]{5,40}$")
LANE_GRAMMAR_CHARS = set("abcdefghijklmnopqrstuvwxyz0123456789-")

# The eight variables the site's recipe lines interpolate besides the lane id, and the
# alphabet every path or executable value the Makefile accepts is made of: the same
# characters `serve_local.py` takes for a lane's certificate, key, CA file and site root.
RECIPE_VARIABLES = ("HOST", "PORT", "SITE", "BUILD", "TLS_CERT", "TLS_KEY", "CACERT", "PYTHON")
PATH_VARIABLES = ("SITE", "TLS_CERT", "TLS_KEY", "CACERT", "PYTHON")
PATH_ALPHABET = set(string.ascii_letters) | set(string.digits) | set("_./-")


def makefile_code() -> str:
    """The Makefile's own lines: everything except its comment lines."""
    return "\n".join(line for line in MAKEFILE.read_text(encoding="utf-8").splitlines()
                     if not line.lstrip().startswith("#"))


def python_env(**extra: str) -> dict[str, str]:
    environment = dict(os.environ)
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    environment.pop("NODE_PATH", None)
    environment.update(extra)
    return environment


def free_loopback_port() -> int:
    """A port the operating system says is free right now, and never the reserved one."""
    for _ in range(20):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        if port != 4173 and port >= 1024:
            return port
    raise AssertionError("no free loopback port was handed out")


def free_high_port(offset: int = 0) -> int:
    """A free port in the high window these lanes serve from: 46000 to 46999.

    Bound to prove it is free and released again before make is handed it, so two tests
    running one after another do not land on the same port, and a port a run left held is
    stepped over rather than contended for.
    """
    start = 46000 + (os.getpid() * 7 + offset) % 1000
    for step in range(1000):
        candidate = 46000 + (start - 46000 + step) % 1000
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
            try:
                probe.bind(("127.0.0.1", candidate))
            except OSError:
                continue
        return candidate
    raise AssertionError("no free high loopback port was handed out")


def port_answers(port: int) -> bool:
    """Whether anything is listening on that port: a connection attempt and nothing else.

    `connect_ex` only: no signal is sent to any process, so this can never disturb a
    server that belongs to somebody else on this host.
    """
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.settimeout(1.0)
        return probe.connect_ex(("127.0.0.1", port)) == 0


class ServeFixture(unittest.TestCase):
    """A temporary lane root and a temporary built site, and no leftovers."""

    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="docs-lane-"))
        self.lanes_root = self.tmp / "tmpdir"
        self.lanes_root.mkdir()
        self.site = self.tmp / "site"
        (self.site / "worksheet").mkdir(parents=True)
        (self.site / "assets").mkdir()
        (self.site / "index.html").write_text("<!doctype html><h1>Home marker</h1>\n", encoding="utf-8")
        (self.site / "worksheet" / "index.html").write_text(
            "<!doctype html><h1>Worksheet marker</h1>\n", encoding="utf-8"
        )
        (self.site / "assets" / "site.css").write_text("body { color: #000; }\n", encoding="utf-8")
        (self.tmp / "outside.txt").write_text("outside the site root\n", encoding="utf-8")
        self.started: list[int] = []

    def tearDown(self) -> None:
        for pid in self.started:
            try:
                os.kill(pid, 15)
            except OSError:
                pass
        shutil.rmtree(self.tmp, ignore_errors=True)

    def serve(self, *arguments: str, lane: str = "li2ctrl", port: int | None = None,
              site: Path | None = None, extra_env: dict[str, str] | None = None):
        command = [
            sys.executable, str(SERVE_SCRIPT), "--lane", lane, *arguments,
            "--site", str(site or self.site), "--build", "never",
        ]
        if port is not None:
            command.extend(["--port", str(port)])
        environment = python_env(TMPDIR=str(self.lanes_root))
        if extra_env:
            environment.update(extra_env)
        completed = subprocess.run(command, cwd=str(REPO_ROOT), env=environment,
                                   capture_output=True, text=True, check=False)
        record = self.state(lane)
        if record and record.get("pid"):
            self.started.append(int(record["pid"]))
        return completed

    def state(self, lane: str) -> dict | None:
        path = self.lanes_root / serve_local.LANES_ROOT_NAME / lane / "server.json"
        if not path.is_file():
            return None
        return json.loads(path.read_text(encoding="utf-8"))

    def state_dir(self, lane: str) -> Path:
        return self.lanes_root / serve_local.LANES_ROOT_NAME / lane


class RequestPathTests(unittest.TestCase):
    """What a request path means inside the site root, and what is refused."""

    def setUp(self) -> None:
        self.root = Path(tempfile.mkdtemp(prefix="docs-resolve-"))
        (self.root / "worksheet").mkdir()
        (self.root / "index.html").write_text("home\n", encoding="utf-8")
        (self.root / "worksheet" / "index.html").write_text("worksheet\n", encoding="utf-8")
        (self.root / "notes.md").write_text("a note\n", encoding="utf-8")
        self.outside = self.root.parent / "docs-resolve-outside.txt"
        self.outside.write_text("outside\n", encoding="utf-8")

    def tearDown(self) -> None:
        shutil.rmtree(self.root, ignore_errors=True)
        self.outside.unlink(missing_ok=True)

    def test_a_clean_url_is_the_page_directory_index(self) -> None:
        resolution = serve_local.resolve_path(self.root, "/worksheet/")
        self.assertEqual(resolution.kind, "file")
        self.assertEqual(Path(resolution.target), (self.root / "worksheet" / "index.html").resolve())

    def test_a_page_path_without_its_slash_is_redirected_to_it(self) -> None:
        resolution = serve_local.resolve_path(self.root, "/worksheet")
        self.assertEqual(resolution.kind, "redirect")
        self.assertEqual(resolution.target, "/worksheet/")

    def test_the_query_string_does_not_change_the_page(self) -> None:
        resolution = serve_local.resolve_path(self.root, "/worksheet/?utm=1")
        self.assertEqual(resolution.kind, "file")

    def test_the_root_serves_the_site_index(self) -> None:
        resolution = serve_local.resolve_path(self.root, "/")
        self.assertEqual(resolution.kind, "file")
        self.assertEqual(Path(resolution.target), (self.root / "index.html").resolve())

    def test_a_file_is_served_by_its_own_path(self) -> None:
        resolution = serve_local.resolve_path(self.root, "/notes.md")
        self.assertEqual(resolution.kind, "file")

    def test_nothing_there_is_missing_not_a_listing(self) -> None:
        self.assertEqual(serve_local.resolve_path(self.root, "/absent/").kind, "missing")
        self.assertEqual(serve_local.resolve_path(self.root, "/absent.html").kind, "missing")

    def test_traversal_out_of_the_site_root_is_refused(self) -> None:
        for path in (
            "/../outside.txt",
            "/../../etc/passwd",
            "/worksheet/../../outside.txt",
            "/%2e%2e/outside.txt",
            "/%2E%2E%2Foutside.txt",
            "/..%2foutside.txt",
            "/\\..\\outside.txt",
            "/worksheet/%00.html",
        ):
            with self.subTest(path=path):
                self.assertEqual(serve_local.resolve_path(self.root, path).kind, "forbidden")

    def test_a_symlink_out_of_the_site_root_is_refused(self) -> None:
        link = self.root / "escape.txt"
        try:
            link.symlink_to(self.outside)
        except (OSError, NotImplementedError):  # pragma: no cover - a host without symlinks
            self.skipTest("this host cannot make a symbolic link")
        self.assertEqual(serve_local.resolve_path(self.root, "/escape.txt").kind, "forbidden")


class PortAndAddressTests(unittest.TestCase):
    """A lane's port, its window, and the one interface this serve binds."""

    def test_a_lane_port_is_deterministic_and_inside_the_window(self) -> None:
        first, last = serve_local.PORT_WINDOW
        for lane in ("local", "li2probe", "li2testprobe", "tca-lane-2", "docs-lane-2026"):
            port = serve_local.port_for_lane(lane)
            self.assertEqual(port, serve_local.port_for_lane(lane))
            self.assertGreaterEqual(port, first)
            self.assertLessEqual(port, last)
            self.assertNotEqual(port, 4173)

    def test_two_lanes_do_not_all_land_on_one_port(self) -> None:
        ports = {serve_local.port_for_lane(f"lane-{index}") for index in range(24)}
        self.assertGreater(len(ports), 20)

    def test_the_shared_runners_port_is_never_taken(self) -> None:
        with self.assertRaises(serve_local.ServeRefused) as raised:
            serve_local.check_port(4173, True)
        self.assertIn("4173", str(raised.exception))
        self.assertIn("books this port", str(raised.exception))

    def test_a_privileged_port_is_refused_when_asked_for_by_number(self) -> None:
        with self.assertRaises(serve_local.ServeRefused):
            serve_local.check_port(80, True)

    def test_loopback_names_resolve_to_the_two_addresses_this_serve_binds(self) -> None:
        self.assertEqual(serve_local.loopback_host("127.0.0.1"), "127.0.0.1")
        self.assertEqual(serve_local.loopback_host("::1"), "::1")
        self.assertEqual(serve_local.loopback_host("[::1]"), "::1")
        self.assertEqual(serve_local.loopback_host("localhost"), "127.0.0.1")

    def test_every_other_address_is_refused(self) -> None:
        for host in ("0.0.0.0", "::", "10.0.0.1", "192.168.1.5", "docs.example.com", "", "  ",
                     "127.0.0.2"):
            with self.subTest(host=host), self.assertRaises(serve_local.ServeRefused):
                serve_local.loopback_host(host)

    def test_a_socket_binds_one_of_two_loopback_literals_and_nothing_else(self) -> None:
        self.assertEqual(serve_local.bind_target("127.0.0.1"), (socket.AF_INET, "127.0.0.1"))
        self.assertEqual(serve_local.bind_target("::1"), (socket.AF_INET6, "::1"))
        self.assertEqual(serve_local.bind_target("localhost"), (socket.AF_INET, "127.0.0.1"))
        for host in ("0.0.0.0", "::", "", "10.0.0.1"):
            with self.subTest(host=host), self.assertRaises(serve_local.ServeRefused):
                serve_local.bind_target(host)

    def test_the_probe_context_never_allows_a_protocol_below_tls_12(self) -> None:
        for cacert in (None,):
            with self.subTest(cacert=cacert):
                context = serve_local.probe_context(cacert)
                self.assertEqual(context.minimum_version, ssl.TLSVersion.TLSv1_2)
                self.assertEqual(context.minimum_version.name, "TLSv1_2")

    def test_a_lane_id_is_one_path_segment_and_nothing_else(self) -> None:
        self.assertEqual(serve_local.check_lane_id("tca-lane-2"), "tca-lane-2")
        for lane in ("../escape", "a/b", "", "   ", ".", "..", "x" * 65, "lane name", "lane;rm -rf /"):
            with self.subTest(lane=lane), self.assertRaises(serve_local.ServeRefused):
                serve_local.check_lane_id(lane)

    def test_a_lane_state_directory_is_outside_the_repository(self) -> None:
        root = serve_local.lanes_root({"TMPDIR": "/tmp/example"})
        self.assertEqual(root, Path("/tmp/example") / serve_local.LANES_ROOT_NAME)
        self.assertEqual(serve_local.lanes_root({"TMPDIR": ""}), Path("/tmp") / serve_local.LANES_ROOT_NAME)
        for path in (root, serve_local.lane_state_dir("lane-a", {"TMPDIR": "/tmp/example"})):
            self.assertNotIn(str(REPO_ROOT), str(path))


class MakeDryRunTests(unittest.TestCase):
    """The contract a lane harness dry-runs: the lane id printed, nothing executed."""

    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="docs-make-"))
        self.make = shutil.which("make")
        if not self.make:
            self.skipTest("make is not installed on this host")

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def dry_run(self, *arguments: str):
        environment = python_env(TMPDIR=str(self.tmp))
        return subprocess.run(
            [self.make, *arguments, "-n"], cwd=str(REPO_ROOT), env=environment,
            capture_output=True, text=True, check=False,
        )

    def test_the_up_dry_run_prints_the_lane_and_starts_nothing(self) -> None:
        lane = "li2testprobe"
        completed = self.dry_run("local-docs-up", f"LANE={lane}")
        self.assertEqual(completed.returncode, 0, completed.stderr)
        printed = completed.stdout + completed.stderr
        self.assertIn(lane, printed)
        self.assertIn("serve_local.py", printed)
        self.assertNotIn("docs-serve:", printed)
        self.assertEqual(list(self.tmp.iterdir()), [], "the dry run created something")

    def test_the_down_dry_run_prints_the_lane_and_stops_nothing(self) -> None:
        lane = "li2testprobe"
        completed = self.dry_run("local-docs-down", f"LANE={lane}")
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn(lane, completed.stdout + completed.stderr)
        self.assertEqual(list(self.tmp.iterdir()), [])

    def test_two_lane_ids_print_two_different_command_lines(self) -> None:
        first = self.dry_run("local-docs-up", "LANE=lane-one").stdout
        second = self.dry_run("local-docs-up", "LANE=lane-two").stdout
        self.assertIn("lane-one", first)
        self.assertNotIn("lane-two", first)
        self.assertIn("lane-two", second)

    def test_no_recipe_line_carries_the_silent_recursion_prefix(self) -> None:
        """A `+` line, or one calling $(MAKE), is a line `make -n` would really run."""
        recipes = [line for line in MAKEFILE.read_text(encoding="utf-8").splitlines()
                   if line.startswith("\t")]
        self.assertGreaterEqual(len(recipes), 3, "no recipe lines were read from the Makefile")
        for line in recipes:
            with self.subTest(line=line[:60]):
                self.assertFalse(line.lstrip("\t").startswith("+"), line)
                self.assertNotIn("$(MAKE)", line)

    def test_the_targets_the_lane_contract_names_are_there(self) -> None:
        text = MAKEFILE.read_text(encoding="utf-8")
        for target in ("local-docs-up:", "local-docs-down:", "local-docs-status:"):
            self.assertIn(target, text)


class MakeLaneGrammarTests(unittest.TestCase):
    """The lane id grammar the Makefile enforces, and how it sits against serve_local.py.

    A lane id arrives from outside this repository, so the Makefile checks it with make's
    own string functions while the file is read — never by handing it to a shell — and
    these are the controls on that guard: it stays pure make, it stays out of the recipes,
    and the ids it accepts are ones `serve_local.check_lane_id` accepts too.
    """

    def test_the_makefile_reads_the_lane_id_without_expanding_it(self) -> None:
        code = makefile_code()
        self.assertIn("$(value LANE)", code,
                      "the lane id is read without $(value ...) and so can be expanded as make syntax")
        for function in ("$(shell", "$(eval", "$(call"):
            with self.subTest(function=function):
                self.assertNotIn(function, code,
                                 f"the Makefile hands the lane id to {function} ...)")

    def test_the_guard_is_evaluated_while_the_makefile_is_read_not_in_a_recipe(self) -> None:
        text = MAKEFILE.read_text(encoding="utf-8")
        guards = [line for line in text.splitlines() if "$(error" in line]
        self.assertTrue(guards, "the Makefile carries no parse-time $(error ...) refusal")
        for line in guards:
            with self.subTest(guard=line[:60]):
                self.assertFalse(line.startswith("\t"), "the lane guard stands in a recipe line")
        self.assertIn("ifneq", text, "the guard is not a make conditional read at parse time")

    def test_the_guard_names_exactly_the_characters_a_lane_id_may_hold(self) -> None:
        code = makefile_code()
        guard = "\n".join(line for line in code.splitlines() if line.startswith("_LANE_"))
        padded = set(re.findall(r"\$\(subst (.), \1 ,", guard))
        self.assertEqual(padded, LANE_GRAMMAR_CHARS,
                         "the guard's character set is not the lane id alphabet")
        listed = re.search(r"^_LANE_CHARS := (.+)$", code, re.MULTILINE)
        self.assertIsNotNone(listed, "the Makefile lists no lane id characters")
        self.assertEqual(set(listed.group(1).split()), LANE_GRAMMAR_CHARS)

    def test_every_lane_id_the_makefile_accepts_is_one_serve_local_accepts(self) -> None:
        for lane in ("abcdef", "localtest1", "li2-abc-9", "a0b1c2d3", "x" * 41, "lane-" + "9" * 5):
            with self.subTest(lane=lane):
                self.assertRegex(lane, LANE_GRAMMAR)
                self.assertEqual(serve_local.check_lane_id(lane), lane)
        # serve_local's own check is deliberately no narrower than the harness grammar, so
        # an id the harness issues is never refused there; the Makefile is the narrower of
        # the two, and these are ids it refuses that serve_local would have served.
        for lane in ("ABCdef1", "abc.def", "abc_def", "local"):
            with self.subTest(lane=lane):
                self.assertEqual(serve_local.check_lane_id(lane), lane)
                self.assertNotRegex(lane, LANE_GRAMMAR)

    def test_the_makefile_header_states_the_grammar_and_the_parse_time_refusal(self) -> None:
        header = "\n".join(line for line in MAKEFILE.read_text(encoding="utf-8").splitlines()
                           if line.lstrip().startswith("#"))
        for phrase in ("6 to 41 characters of", "a-z", "0-9", "parse time", "-n"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, header,
                              "the Makefile header does not state the precondition its guard enforces")


class HostileLaneTests(unittest.TestCase):
    """A lane id that is not one is refused while make reads the file: nothing runs.

    Each hostile value would, if it reached a recipe line, write a marker file or start an
    unintended server. The marker is inside this test's temporary directory and is proved
    absent afterwards, and the lane root is proved empty: nothing was started, nothing was
    printed, and make exited non-zero — under `-n` and without it.
    """

    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="docs-lane-grammar-"))
        self.lanes_root = self.tmp / "tmpdir"
        self.lanes_root.mkdir()
        self.site = self.tmp / "site"
        self.site.mkdir()
        (self.site / "index.html").write_text("<!doctype html><h1>Home marker</h1>\n", encoding="utf-8")
        self.make = shutil.which("make")
        if not self.make:
            self.skipTest("make is not installed on this host")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.addCleanup(self.stop_any_lane)

    def make_env(self) -> dict[str, str]:
        environment = python_env(TMPDIR=str(self.lanes_root), SITE=str(self.site), BUILD="never")
        environment.pop("LANE", None)
        return environment

    def make_run(self, *arguments: str, target: str = "local-docs-up", dry_run: bool = True):
        command = [self.make, target, *arguments]
        if dry_run:
            command.append("-n")
        return subprocess.run(command, cwd=str(REPO_ROOT), env=self.make_env(),
                              capture_output=True, text=True, check=False)

    def stop_any_lane(self) -> None:
        """Stop anything a refused lane id managed to start, so the host is left as it was."""
        root = self.lanes_root / serve_local.LANES_ROOT_NAME
        if not root.is_dir():
            return
        for record_path in sorted(root.glob("*/server.json")):
            record = serve_local.read_state(record_path.parent) or {}
            pid = int(record.get("pid") or 0)
            port = int(record.get("port") or 0)
            if pid and serve_local.pid_alive(pid):
                try:
                    os.kill(pid, 15)
                except OSError:
                    pass
                self.await_until(lambda: not serve_local.pid_alive(pid))
            if port:
                self.await_until(lambda: serve_local.port_is_free("127.0.0.1", port))

    @staticmethod
    def await_until(condition, seconds: float = 10.0) -> None:
        deadline = time.time() + seconds
        while time.time() < deadline and not condition():
            time.sleep(0.1)

    def hostile_values(self) -> list[tuple[str, object]]:
        """Lane id values that are not lane ids, and would run a command if trusted."""
        return [
            ("quote-semicolon", lambda marker: f'x"; touch {marker}; "'),
            ("backticks", lambda marker: f"`touch {marker}`"),
            ("shell-function", lambda marker: f"$(shell touch {marker})"),
            ("eval-shell-function", lambda marker: f"$(eval $(shell touch {marker}))"),
            ("call-shell-function", lambda marker: f"$(call shell,touch {marker})"),
            ("printf-function", lambda marker: f"$(shell printf x > {marker})"),
        ]

    def test_an_injected_lane_id_creates_no_marker_and_starts_no_server(self) -> None:
        for name, build in self.hostile_values():
            marker = self.tmp / f"marker-{name}"
            value = build(marker)
            for dry_run in (True, False):
                with self.subTest(case=name, dry_run=dry_run):
                    marker.unlink(missing_ok=True)
                    completed = self.make_run(f"LANE={value}", dry_run=dry_run)
                    self.assertNotEqual(completed.returncode, 0,
                                        f"make accepted {name!r}: {completed.stdout}")
                    self.assertFalse(marker.exists(), f"the lane id ran a command ({name})")
                    self.assertEqual(list(self.lanes_root.iterdir()), [],
                                     f"the lane id started something ({name})")
                    self.assertIn("is not a lane id", completed.stderr)
                    self.assertNotIn("serve_local.py", completed.stdout,
                                     "a recipe line was printed for a refused lane id")

    def test_no_listener_is_opened_for_the_injected_lane_id(self) -> None:
        port = serve_local.port_for_lane("x")
        if not serve_local.port_is_free("127.0.0.1", port):
            self.skipTest(f"lane x's own port {port} is already held on this host")
        marker = self.tmp / "marker-listener"
        completed = self.make_run(f'LANE=x"; touch {marker}; "', dry_run=False)
        self.assertNotEqual(completed.returncode, 0, completed.stdout)
        self.assertFalse(marker.exists())
        self.assertTrue(serve_local.port_is_free("127.0.0.1", port),
                        "an injected lane id opened the port of the lane it named")

    def test_lane_ids_outside_the_grammar_are_refused_at_parse_time(self) -> None:
        values = {
            "empty": "",
            "space": "a b",
            "semicolon": "abc;id",
            "too-short": "ab",
            "five-characters": "abcde",
            "too-long": "a" * 42,
            "uppercase": "ABCdef1",
            "leading-hyphen": "-abcdef",
            "dot": "abc.def",
            "underscore": "abc_def",
            "slash": "abc/def",
            "trailing-space": "abcdef ",
        }
        for name, value in values.items():
            with self.subTest(value=name):
                completed = self.make_run(f"LANE={value}", dry_run=True)
                self.assertEqual(completed.returncode, 2,
                                 f"make accepted the lane id {name!r}: {completed.stdout}")
                self.assertIn("is not a lane id", completed.stderr)
                self.assertNotIn("serve_local.py", completed.stdout)
                self.assertEqual(list(self.lanes_root.iterdir()), [])

    def test_a_lane_id_in_the_grammar_still_dry_runs_and_starts_nothing(self) -> None:
        for lane in ("localtest1", "li2-abc-9", "abcdef", "9abcde", "a" * 41):
            with self.subTest(lane=lane[:12]):
                completed = self.make_run(f"LANE={lane}", dry_run=True)
                self.assertEqual(completed.returncode, 0, completed.stderr)
                printed = completed.stdout + completed.stderr
                self.assertIn(lane, printed)
                self.assertIn("serve_local.py", printed)
                self.assertNotIn("docs-serve:", printed)
                self.assertEqual(list(self.lanes_root.iterdir()), [],
                                 "the dry run of a valid lane id created something")

    def test_the_default_lane_is_a_lane_id(self) -> None:
        completed = self.make_run(dry_run=True)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        printed = completed.stdout + completed.stderr
        found = re.search(r'--lane "([^"]+)"', printed)
        self.assertIsNotNone(found, printed)
        self.assertRegex(found.group(1), LANE_GRAMMAR,
                         "the Makefile's own default lane id is not a lane id")


class MakeLifecycleTests(unittest.TestCase):
    """A lane through the make targets themselves: up, an answer, then down and a free port."""

    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="docs-make-life-"))
        self.lanes_root = self.tmp / "tmpdir"
        self.lanes_root.mkdir()
        self.site = self.tmp / "site"
        self.site.mkdir()
        (self.site / "index.html").write_text("<!doctype html><h1>Home marker</h1>\n", encoding="utf-8")
        self.make = shutil.which("make")
        if not self.make:
            self.skipTest("make is not installed on this host")
        self.lane = "li2maketest"
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.addCleanup(self.stop_any_lane)

    def make_run(self, target: str, *arguments: str):
        environment = python_env(TMPDIR=str(self.lanes_root), SITE=str(self.site), BUILD="never")
        environment.pop("LANE", None)
        return subprocess.run([self.make, target, f"LANE={self.lane}", *arguments],
                              cwd=str(REPO_ROOT), env=environment,
                              capture_output=True, text=True, check=False)

    def stop_any_lane(self) -> None:
        down = self.make_run("local-docs-down")
        del down
        root = self.lanes_root / serve_local.LANES_ROOT_NAME
        if not root.is_dir():
            return
        for record_path in sorted(root.glob("*/server.json")):
            record = serve_local.read_state(record_path.parent) or {}
            pid = int(record.get("pid") or 0)
            if pid and serve_local.pid_alive(pid):
                try:
                    os.kill(pid, 15)
                except OSError:
                    pass

    def test_a_lane_comes_up_through_make_answers_and_stops_again(self) -> None:
        port = free_loopback_port()
        started = self.make_run("local-docs-up", f"PORT={port}")
        self.assertEqual(started.returncode, 0, started.stdout + started.stderr)
        record = serve_local.read_state(self.lanes_root / serve_local.LANES_ROOT_NAME / self.lane)
        self.assertIsNotNone(record, "make up left no record for the lane")
        self.assertEqual(record["port"], port)
        self.assertEqual(record["host"], "127.0.0.1")
        self.assertTrue(serve_local.answers(record["url"]), "the lane did not answer on loopback")

        stopped = self.make_run("local-docs-down")
        self.assertEqual(stopped.returncode, 0, stopped.stdout + stopped.stderr)
        self.assertFalse((self.lanes_root / serve_local.LANES_ROOT_NAME / self.lane).exists(),
                         "make down left the lane's state directory behind")
        self.assertTrue(serve_local.port_is_free("127.0.0.1", port), "the port was still bound")


class MakeRecipeVariableGuardTests(unittest.TestCase):
    """The guard on the eight other variables a recipe line interpolates.

    The lane id is not the only value that arrives from outside this repository: `HOST`,
    `PORT`, `SITE`, `BUILD`, `TLS_CERT`, `TLS_KEY`, `CACERT` and `PYTHON` come the same
    way. Each is read with `$(value <name>)` and allowlisted at parse time with make's own
    string functions, and these are the controls on that: the recipes never interpolate a
    variable any other way, the guard stands outside every recipe, it stays pure make, and
    the domain it enforces is the one `serve_local.py` enforces on its own way in.
    """

    def test_no_recipe_line_interpolates_a_variable_without_value(self) -> None:
        recipes = [line for line in MAKEFILE.read_text(encoding="utf-8").splitlines()
                   if line.startswith("\t")]
        self.assertGreaterEqual(len(recipes), 3, "no recipe lines were read from the Makefile")
        for line in recipes:
            for name in RECIPE_VARIABLES:
                with self.subTest(variable=name, line=line[:60]):
                    self.assertNotIn("$(%s)" % name, line,
                                     f"{name} is interpolated without $(value ...) and so "
                                     "can be expanded as make syntax")
                    self.assertNotIn("${%s}" % name, line)
        up = [line for line in recipes if "--up" in line]
        self.assertEqual(len(up), 1, "the up recipe line was not found")
        for name in RECIPE_VARIABLES:
            with self.subTest(variable=name):
                if name == "PYTHON":
                    # The interpreter is not on the recipe line itself: it is the head of
                    # `SERVE_LOCAL`, read there with `$(value ...)` and held to its own
                    # alphabet at parse time like the rest.
                    self.assertIn("SERVE_LOCAL := $(value PYTHON)", makefile_code())
                    self.assertIn("$(SERVE_LOCAL)", up[0])
                else:
                    self.assertIn('"$(value %s)"' % name, up[0],
                                  f"the up recipe line does not read {name} with $(value ...)")

    def test_the_interpreter_the_recipes_start_is_read_with_value_too(self) -> None:
        code = makefile_code()
        self.assertIn("SERVE_LOCAL := $(value PYTHON)", code,
                      "the recipes start an interpreter that is not read with $(value ...)")

    def test_every_recipe_variable_is_read_with_value_in_the_guard(self) -> None:
        code = makefile_code()
        for name in RECIPE_VARIABLES:
            with self.subTest(variable=name):
                self.assertIn("_%s_RAW := $(value %s)" % (name, name), code,
                              f"{name} is not read with $(value ...) before it is checked")

    def test_the_guard_is_a_parse_time_refusal_for_every_variable(self) -> None:
        text = MAKEFILE.read_text(encoding="utf-8")
        for name in RECIPE_VARIABLES:
            with self.subTest(variable=name):
                self.assertIn("$(error %s " % name, text,
                              f"the Makefile carries no parse-time refusal naming {name}")
        for line in text.splitlines():
            if "$(error" in line:
                with self.subTest(guard=line[:60]):
                    self.assertFalse(line.startswith("\t"), "a refusal stands in a recipe line")
        self.assertGreaterEqual(text.count("ifneq"), 8,
                                "the refusals are not make conditionals read at parse time")

    def test_the_path_alphabet_is_the_one_every_path_guard_names(self) -> None:
        code = makefile_code()
        listed = re.search(r"^_SAFE_PATH_CHARS := (.+)$", code, re.MULTILINE)
        self.assertIsNotNone(listed, "the Makefile lists no path characters")
        self.assertEqual(set(listed.group(1).split()), PATH_ALPHABET)
        for name in PATH_VARIABLES:
            block = "\n".join(line for line in code.splitlines()
                              if line.startswith("_%s_" % name))
            padded = set(re.findall(r"\$\(subst (.), \1 ,", block))
            with self.subTest(variable=name):
                self.assertEqual(padded, PATH_ALPHABET,
                                 f"the character set {name} is held to is not the path alphabet")

    def test_the_port_guard_names_the_digits_and_the_reserved_port(self) -> None:
        code = makefile_code()
        listed = re.search(r"^_PORT_CHARS := (.+)$", code, re.MULTILINE)
        self.assertIsNotNone(listed, "the Makefile lists no port characters")
        self.assertEqual(set(listed.group(1).split()), set(string.digits))
        for port in serve_local.RESERVED_PORTS:
            with self.subTest(port=port):
                self.assertIn(str(port), code,
                              "a port serve_local refuses is not refused while make is read")

    def test_the_domains_the_makefile_enforces_are_the_ones_serve_local_enforces(self) -> None:
        for host in ("127.0.0.1", "::1", "localhost"):
            with self.subTest(host=host):
                self.assertIn(serve_local.loopback_host(host),
                              serve_local.LOOPBACK_BIND_ADDRESSES)
        for port in (1024, 4321, 65535):
            with self.subTest(port=port):
                self.assertEqual(serve_local.check_port(port, True), port)
        for port in (1023, 65536, 4173):
            with self.subTest(port=port):
                with self.assertRaises(serve_local.ServeRefused):
                    serve_local.check_port(port, True)
        self.assertIn("_HOST_MEMBERS := 127.0.0.1 ::1 localhost", makefile_code())
        self.assertIn("_BUILD_MEMBERS := auto always never", makefile_code())
        choices = [action.choices for action in serve_local.build_parser()._actions
                   if action.dest == "build"]
        self.assertEqual(len(choices), 1, "serve_local declares no build modes")
        self.assertEqual(set(choices[0]), {"auto", "always", "never"})

    def test_the_makefile_header_states_the_domains_and_makes_its_own_limit_explicit(self) -> None:
        header = "\n".join(line for line in MAKEFILE.read_text(encoding="utf-8").splitlines()
                           if line.lstrip().startswith("#"))
        for phrase in ("HOST", "PORT", "SITE", "BUILD", "TLS_CERT", "TLS_KEY", "CACERT",
                       "PYTHON", "127.0.0.1", "::1", "4173", "parse time", "$(value",
                       "immediate assignment", "before it has read any Makefile"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, header,
                              "the Makefile header does not state the precondition it enforces")
        self.assertNotIn("$(shell", makefile_code(),
                         "a value from outside is handed to a shell function")
        self.assertNotIn("$(eval", makefile_code(),
                         "a value from outside is handed to $(eval ...)")
        self.assertNotIn("$(call", makefile_code(),
                         "a value from outside is handed to $(call ...)")


class HostileRecipeVariableTests(unittest.TestCase):
    """A recipe variable outside its domain is refused while make reads this file.

    Each hostile value below would write a marker file — or start an unintended server —
    if it were trusted and reached a recipe line: the marker is inside this test's own
    temporary directory and is proved absent afterwards, the lane root is proved empty, no
    recipe line is printed, and make exits non-zero under `-n` and without it. Nothing here
    is stopped or signalled by name: a lane this test somehow started is stopped through
    `make local-docs-down LANE=<that lane>`, which reads that lane's own record.
    """

    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="docs-lane-vars-"))
        self.lanes_root = self.tmp / "tmpdir"
        self.lanes_root.mkdir()
        self.site = self.tmp / "site"
        self.site.mkdir()
        (self.site / "index.html").write_text("<!doctype html><h1>Home marker</h1>\n",
                                              encoding="utf-8")
        self.make = shutil.which("make")
        if not self.make:
            self.skipTest("make is not installed on this host")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.addCleanup(self.stop_any_lane)

    def make_env(self, **extra: str) -> dict[str, str]:
        environment = python_env(TMPDIR=str(self.lanes_root))
        for name in ("LANE", *RECIPE_VARIABLES):
            environment.pop(name, None)
        environment.update(extra)
        return environment

    def make_run(self, *arguments: str, target: str = "local-docs-up", dry_run: bool = True,
                 **extra_env: str):
        command = [self.make, target, *arguments]
        if dry_run:
            command.append("-n")
        return subprocess.run(command, cwd=str(REPO_ROOT), env=self.make_env(**extra_env),
                              capture_output=True, text=True, check=False)

    def stop_any_lane(self) -> None:
        """Stop what this test's own lane root recorded, through that lane's own record."""
        root = self.lanes_root / serve_local.LANES_ROOT_NAME
        if not root.is_dir():
            return
        for state_dir in sorted(root.glob("*/server.json")):
            lane = state_dir.parent.name
            subprocess.run([self.make, "local-docs-down", f"LANE={lane}"], cwd=str(REPO_ROOT),
                           env=self.make_env(), capture_output=True, text=True, check=False)

    def hostile_shapes(self):
        """Values that are not one of their domain, and would run a command if trusted."""
        return [
            ("shell-function", lambda marker: f"$(shell touch {marker})"),
            ("eval-shell-function", lambda marker: f"$(eval $(shell touch {marker}))"),
            ("printf-function", lambda marker: f"$(shell printf x > {marker})"),
            ("call-shell-function", lambda marker: f"$(call shell,touch {marker})"),
            ("backticks", lambda marker: f"`touch {marker}`"),
            ("quote-semicolon", lambda marker: f'x"; touch {marker}; "'),
            ("single-quote", lambda marker: f"x'; touch {marker}; '"),
        ]

    def test_an_injected_recipe_variable_creates_no_marker_and_starts_nothing(self) -> None:
        for name in RECIPE_VARIABLES:
            for shape, build in self.hostile_shapes():
                marker = self.tmp / f"marker-{name.lower()}-{shape}"
                for dry_run in (True, False):
                    with self.subTest(variable=name, shape=shape, dry_run=dry_run):
                        marker.unlink(missing_ok=True)
                        completed = self.make_run(f"{name}={build(marker)}", dry_run=dry_run)
                        self.assertNotEqual(completed.returncode, 0,
                                            f"make accepted {name} ({shape}): {completed.stdout}")
                        self.assertFalse(marker.exists(),
                                         f"the {name} value ran a command ({shape})")
                        self.assertNotIn("serve_local.py", completed.stdout,
                                         "a recipe line was printed for a refused value")
                        self.assertEqual(list(self.lanes_root.iterdir()), [],
                                         f"the {name} value started something ({shape})")
                        self.assertIn(f"{name} is ", completed.stderr,
                                      "the refusal does not name the variable it refused")

    def test_an_injected_bind_address_or_port_falls_nothing_through(self) -> None:
        """The two values a shell quote would have broken out of, quoted both ways."""
        for name in ("HOST", "PORT"):
            for shape, value in (
                ("double-quote-semicolon", f'x"; touch {self.tmp / "marker-hp"}; "'),
                ("single-quote-semicolon", f"x'; touch {self.tmp / 'marker-hp'}; '"),
                ("command-substitution", f"$(touch {self.tmp / 'marker-hp'})"),
            ):
                marker = self.tmp / "marker-hp"
                for dry_run in (True, False):
                    with self.subTest(variable=name, shape=shape, dry_run=dry_run):
                        marker.unlink(missing_ok=True)
                        completed = self.make_run(f"{name}={value}", dry_run=dry_run)
                        self.assertEqual(completed.returncode, 2,
                                         f"make accepted {name} ({shape}): {completed.stdout}")
                        self.assertFalse(marker.exists())
                        self.assertNotIn("serve_local.py", completed.stdout)
                        self.assertEqual(list(self.lanes_root.iterdir()), [])

    def test_values_outside_their_domain_are_refused_at_parse_time(self) -> None:
        outside = {
            "HOST": ["0.0.0.0", "::", "127.0.0.2", "example.com", "", "localhost localhost"],
            "PORT": ["4173", "1023", "65536", "99999", "80", "0", "12345a", "43 00", "-1"],
            "SITE": ["", "a b", "x;rm -rf", "site x"],
            "BUILD": ["", "sometimes", "AUTO", "auto always"],
            "TLS_CERT": ["a b", "cert|pem", "cert;rm"],
            "TLS_KEY": ["k y", "key&pem"],
            "CACERT": ["ca|x", "ca y"],
            "PYTHON": ["", "py thon", "python3;rm", "/usr/bin/python3 x"],
        }
        for name in RECIPE_VARIABLES:
            for value in outside[name]:
                with self.subTest(variable=name, value=value):
                    completed = self.make_run(f"{name}={value}", dry_run=True)
                    self.assertNotEqual(completed.returncode, 0,
                                        f"make accepted {name}={value!r}: {completed.stdout}")
                    self.assertNotIn("serve_local.py", completed.stdout)
                    self.assertEqual(list(self.lanes_root.iterdir()), [])

    def test_the_defaults_pass_the_guard_and_the_dry_run_starts_nothing(self) -> None:
        lane = "li2r2guard"
        port = free_high_port()
        marker = self.tmp / "marker-default"
        completed = self.make_run(f"LANE={lane}", f"PORT={port}")
        self.assertEqual(completed.returncode, 0, completed.stderr)
        printed = completed.stdout + completed.stderr
        self.assertIn(lane, printed)
        self.assertIn(str(port), printed)
        self.assertIn("serve_local.py", printed)
        self.assertIn('--host "127.0.0.1"', printed)
        self.assertNotIn("docs-serve:", printed)
        self.assertFalse(marker.exists())
        self.assertEqual(list(self.lanes_root.iterdir()), [],
                         "the dry run of a valid lane created something")

    def test_a_value_inside_its_domain_still_dry_runs(self) -> None:
        accepted = [
            (), ("HOST=127.0.0.1",), ("HOST=::1",), ("HOST=localhost",),
            ("PYTHON=python3",), ("PYTHON=/usr/bin/python3",),
            ("SITE=_site",), ("SITE=/tmp/my-site_1",),
            ("BUILD=auto",), ("BUILD=always",), ("BUILD=never",),
            ("PORT=1024",), ("PORT=4321",), ("PORT=65535",),
            ("TLS_CERT=/tmp/cert.pem", "TLS_KEY=/tmp/key.pem", "CACERT=/tmp/ca.pem"),
        ]
        for arguments in accepted:
            with self.subTest(arguments=arguments):
                completed = self.make_run("LANE=li2r2guard", *arguments)
                self.assertEqual(completed.returncode, 0,
                                 f"{arguments}: {completed.stderr}")
                self.assertIn("serve_local.py", completed.stdout)
                self.assertNotIn("docs-serve:", completed.stdout)
                self.assertEqual(list(self.lanes_root.iterdir()), [])

    def test_a_lane_comes_up_through_make_answers_and_stops_again(self) -> None:
        """The real lifecycle behind the guard: up, a 200 on `/`, down, and down again."""
        lane = "li2r2varguard"
        port = free_high_port(offset=13)
        environment = {"SITE": str(self.site), "BUILD": "never"}
        started = self.make_run(f"LANE={lane}", f"PORT={port}", dry_run=False, **environment)
        self.assertEqual(started.returncode, 0, started.stdout + started.stderr)
        state_dir = self.lanes_root / serve_local.LANES_ROOT_NAME / lane
        record = serve_local.read_state(state_dir)
        self.assertIsNotNone(record, "make up left no record for the lane")
        self.assertEqual(record["lane"], lane)
        self.assertEqual(record["port"], port)
        self.assertEqual(record["host"], "127.0.0.1")
        self.assertEqual(record["url"], f"http://127.0.0.1:{port}/")
        with urllib.request.urlopen(record["url"], timeout=5) as response:
            self.assertEqual(response.status, 200, "the lane did not answer 200 on /")
            self.assertIn(b"Home marker", response.read())

        stopped = self.make_run(f"LANE={lane}", target="local-docs-down", dry_run=False)
        self.assertEqual(stopped.returncode, 0, stopped.stdout + stopped.stderr)
        self.assertFalse(state_dir.exists(),
                         "make down left the lane's state directory behind")
        self.assertFalse(port_answers(port), "the port was still bound after down")
        self.assertFalse(serve_local.pid_alive(record["pid"]))

        again = self.make_run(f"LANE={lane}", target="local-docs-down", dry_run=False)
        self.assertEqual(again.returncode, 0, again.stdout + again.stderr)
        self.assertIn("nothing to stop", again.stdout)


class LifecycleTests(ServeFixture):
    """Up, a second up that starts nothing, the answer, then down and a released port."""

    def test_a_lane_serves_answers_again_and_stops_cleanly(self) -> None:
        lane = "li2ctrl"
        port = free_loopback_port()

        first = self.serve("--up", lane=lane, port=port)
        self.assertEqual(first.returncode, 0, first.stderr)
        record = self.state(lane)
        self.assertIsNotNone(record)
        self.assertEqual(record["lane"], lane)
        self.assertEqual(record["port"], port)
        self.assertEqual(record["host"], "127.0.0.1")
        self.assertEqual(record["scheme"], "http")
        self.assertEqual(record["url"], f"http://127.0.0.1:{port}/")
        self.assertEqual(Path(record["site_root"]), self.site.resolve())
        self.assertEqual(record["evidence_class"], "local")
        self.assertTrue(serve_local.answers(record["url"]))
        self.assertEqual(serve_local.resolve_path(Path(record["site_root"]), "/worksheet/").kind, "file")

        second = self.serve("--up", lane=lane, port=port)
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertIn("already served", second.stdout)
        self.assertIn("nothing started", second.stdout)
        self.assertEqual(self.state(lane)["pid"], record["pid"], "a second up started a second server")

        status = self.serve("--status", lane=lane)
        self.assertEqual(status.returncode, 0, status.stderr)
        self.assertIn("is served", status.stdout)

        down = self.serve("--down", lane=lane)
        self.assertEqual(down.returncode, 0, down.stderr)
        self.assertIn("stopped", down.stdout)
        self.assertFalse(self.state_dir(lane).exists(), "the lane's state directory was left behind")
        self.assertTrue(serve_local.port_is_free("127.0.0.1", port), "the port was still bound")
        self.assertFalse(serve_local.pid_alive(record["pid"]))

        again = self.serve("--down", lane=lane)
        self.assertEqual(again.returncode, 0, again.stderr)
        self.assertIn("nothing to stop", again.stdout)

    def test_a_lane_id_derives_its_own_port_when_none_is_passed(self) -> None:
        lane = "li2derived"
        port = serve_local.port_for_lane(lane)
        if not serve_local.port_is_free("127.0.0.1", port):
            self.skipTest(f"the derived port {port} is busy on this host")
        started = self.serve("--up", lane=lane)
        self.assertEqual(started.returncode, 0, started.stderr)
        self.assertEqual(self.state(lane)["port"], port)
        stopped = self.serve("--down", lane=lane)
        self.assertEqual(stopped.returncode, 0, stopped.stderr)


class RefusalTests(ServeFixture):
    """Everything this serve refuses, refused before anything starts or is signalled."""

    def test_a_non_loopback_bind_is_refused_and_starts_nothing(self) -> None:
        completed = self.serve("--up", "--host", "0.0.0.0", lane="li2bind", port=free_loopback_port())
        self.assertEqual(completed.returncode, 2)
        self.assertIn("not loopback", completed.stderr)
        self.assertIn("REFUSED", completed.stderr)
        self.assertIsNone(self.state("li2bind"))

    def test_the_reserved_port_is_refused_at_the_command_line(self) -> None:
        completed = self.serve("--up", lane="li2reserved", port=4173)
        self.assertEqual(completed.returncode, 2)
        self.assertIn("4173", completed.stderr)
        self.assertIn("reserved", completed.stderr)
        self.assertIsNone(self.state("li2reserved"))

    def test_an_occupied_port_is_refused_by_name(self) -> None:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as holder:
            holder.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            holder.bind(("127.0.0.1", 0))
            holder.listen(1)
            port = holder.getsockname()[1]
            completed = self.serve("--up", lane="li2busy", port=port)
        self.assertEqual(completed.returncode, 2)
        self.assertIn(str(port), completed.stderr)
        self.assertIn("occupied", completed.stderr)
        self.assertIsNone(self.state("li2busy"))

    def test_a_half_tls_pair_is_refused(self) -> None:
        certificate = self.tmp / "cert.pem"
        certificate.write_text("not a certificate\n", encoding="utf-8")
        completed = self.serve("--up", "--tls-cert", str(certificate), lane="li2half",
                               port=free_loopback_port())
        self.assertEqual(completed.returncode, 2)
        self.assertIn("both a certificate and its key", completed.stderr)

    def test_a_lane_id_that_is_a_path_is_refused(self) -> None:
        completed = self.serve("--up", lane="../escape", port=free_loopback_port())
        self.assertEqual(completed.returncode, 2)
        self.assertIn("is not a lane id", completed.stderr)

    def test_a_command_with_no_action_flag_is_refused_and_starts_no_server(self) -> None:
        """A bare `--lane <id>` names a lane but asks for nothing: it is an error, not an up."""
        lane = "li2noaction"
        port = free_loopback_port()
        completed = self.serve(lane=lane, port=port)
        try:
            self.assertEqual(completed.returncode, 2, completed.stdout + completed.stderr)
            self.assertIn("--up", completed.stderr)
            self.assertIn("required", completed.stderr)
            self.assertIsNone(self.state(lane), "a command with no action started a server")
            self.assertNotIn("docs-serve", completed.stdout)
            self.assertTrue(serve_local.port_is_free("127.0.0.1", port),
                            "a command with no action opened the port")
        finally:
            if self.state(lane):
                self.serve("--down", lane=lane)

    def test_a_missing_site_is_refused_when_the_build_mode_says_never(self) -> None:
        empty = self.tmp / "empty-site"
        empty.mkdir()
        completed = self.serve("--up", lane="li2noserve", port=free_loopback_port(), site=empty)
        self.assertEqual(completed.returncode, 2)
        self.assertIn("no built site", completed.stderr)
        self.assertIsNone(self.state("li2noserve"))

    def test_down_never_signals_a_process_that_is_not_this_lane_serve(self) -> None:
        lane = "li2foreign"
        state_dir = self.state_dir(lane)
        state_dir.mkdir(parents=True)
        stranger = subprocess.Popen(["sleep", "120"])
        try:
            serve_local.write_state(state_dir, {
                "lane": lane, "pid": stranger.pid, "host": "127.0.0.1", "port": 4999,
                "scheme": "http", "url": "http://127.0.0.1:4999/", "site_root": str(self.site),
            })
            completed = self.serve("--down", lane=lane)
            self.assertEqual(completed.returncode, 2)
            self.assertIn("is not this lane", completed.stderr)
            self.assertIsNone(stranger.poll(), "down signalled a process that is not this lane's serve")
            self.assertTrue(state_dir.exists(), "the record was removed without proof")
        finally:
            stranger.terminate()
            stranger.wait(timeout=10)

    def test_down_clears_a_record_whose_process_is_gone(self) -> None:
        lane = "li2stale"
        state_dir = self.state_dir(lane)
        state_dir.mkdir(parents=True)
        serve_local.write_state(state_dir, {
            "lane": lane, "pid": 999999, "host": "127.0.0.1", "port": 4998,
            "scheme": "http", "url": "http://127.0.0.1:4998/", "site_root": str(self.site),
        })
        completed = self.serve("--down", lane=lane)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("already gone", completed.stdout)
        self.assertFalse(state_dir.exists())


class TlsServeTests(ServeFixture):
    """A lane serves over TLS with a certificate its own CA signed."""

    def setUp(self) -> None:
        super().setUp()
        self.openssl = shutil.which("openssl")
        if not self.openssl:
            self.skipTest("openssl is not installed on this host")
        self.cert = self.tmp / "cert.pem"
        self.key = self.tmp / "key.pem"
        completed = subprocess.run(
            [self.openssl, "req", "-x509", "-newkey", "rsa:2048", "-nodes",
             "-keyout", str(self.key), "-out", str(self.cert), "-days", "1",
             "-subj", "/CN=127.0.0.1",
             "-addext", "basicConstraints=critical,CA:TRUE",
             "-addext", "subjectAltName=IP:127.0.0.1"],
            capture_output=True, text=True, check=False,
        )
        if completed.returncode != 0 or not self.cert.is_file():
            self.skipTest("this host's openssl could not make a self-signed pair")

    def test_a_lane_serves_https_and_the_ca_probe_answers(self) -> None:
        lane = "li2tls"
        port = free_loopback_port()
        started = self.serve("--up", "--tls-cert", str(self.cert), "--tls-key", str(self.key),
                             "--cacert", str(self.cert), lane=lane, port=port)
        self.assertEqual(started.returncode, 0, started.stderr)
        record = self.state(lane)
        self.assertEqual(record["scheme"], "https")
        self.assertEqual(record["url"], f"https://127.0.0.1:{port}/")
        self.assertEqual(record["cacert"], str(self.cert))
        # The probe a lane harness takes: this lane's CA against this member's own address.
        self.assertTrue(serve_local.answers(record["url"], Path(record["cacert"])))
        stopped = self.serve("--down", lane=lane)
        self.assertEqual(stopped.returncode, 0, stopped.stderr)
        self.assertTrue(serve_local.port_is_free("127.0.0.1", port))

    def test_a_certificate_this_process_cannot_verify_is_an_answer_not_silence(self) -> None:
        lane = "li2tlsprobe"
        port = free_loopback_port()
        started = self.serve("--up", "--tls-cert", str(self.cert), "--tls-key", str(self.key),
                             lane=lane, port=port)
        self.assertEqual(started.returncode, 0, started.stderr)
        url = self.state(lane)["url"]
        self.assertTrue(serve_local.answers(url, Path(self.cert)), "the CA-verified probe")
        self.assertTrue(serve_local.answers(url, None), "a certificate nobody handed us an authority for is still an answer")
        self.assertFalse(serve_local.answers(f"https://127.0.0.1:{free_loopback_port()}/", None),
                         "only a refused connection is silence")
        self.assertEqual(self.serve("--down", lane=lane).returncode, 0)


class JourneyRunnerTests(unittest.TestCase):
    """The runner: its plan, its refusals, and no Playwright needed to check either."""

    def run_runner(self, *arguments: str):
        return subprocess.run(
            [sys.executable, str(RUNNER_SCRIPT), *arguments], cwd=str(REPO_ROOT),
            env=python_env(), capture_output=True, text=True, check=False,
        )

    def test_the_plan_names_the_five_journeys(self) -> None:
        completed = self.run_runner("--plan")
        self.assertEqual(completed.returncode, 0, completed.stderr)
        identifiers = [line.split(" ", 1)[0] for line in completed.stdout.strip().splitlines()]
        self.assertEqual(identifiers, ["J01", "J02", "J03", "J04", "J05"])
        self.assertEqual([identifier for identifier, _ in runner.journey_plan()], identifiers)

    def test_the_plan_reads_the_journey_script_and_not_a_copy(self) -> None:
        text = JOURNEY_SCRIPT.read_text(encoding="utf-8")
        for identifier in ("J01", "J02", "J03", "J04", "J05"):
            self.assertIn(f"id: '{identifier}'", text)
        self.assertIn("require('playwright')", text)
        self.assertNotIn("import ", text.splitlines()[0] + text[:2000])

    def test_a_missing_playwright_directory_is_refused_not_passed(self) -> None:
        completed = self.run_runner("--node-modules", str(Path(tempfile.gettempdir()) / "no-such-modules"))
        self.assertEqual(completed.returncode, 3, completed.stdout + completed.stderr)
        self.assertIn("Nothing was started", completed.stderr)
        self.assertIn("not a pass", completed.stderr)

    def test_widths_are_checked_before_anything_starts(self) -> None:
        completed = self.run_runner("--widths", "100")
        self.assertEqual(completed.returncode, 2, completed.stdout + completed.stderr)
        self.assertIn("--widths", completed.stderr)

    def test_a_width_list_is_read_as_pixels(self) -> None:
        self.assertEqual(runner.check_widths("1280,320"), [1280, 320])
        with self.assertRaises(runner.RunRefused):
            runner.check_widths("1280,wide")

    def test_the_runner_and_the_journeys_never_carry_this_hosts_paths(self) -> None:
        for path in (SERVE_SCRIPT, RUNNER_SCRIPT, JOURNEY_SCRIPT, MAKEFILE):
            with self.subTest(path=path.name):
                text = path.read_text(encoding="utf-8")
                self.assertNotIn("/Users/", text)
                self.assertNotIn("AgentSpace", text)
                self.assertNotIn("products/", text)

    def test_the_journey_script_parses_as_javascript(self) -> None:
        node = shutil.which("node")
        if not node:
            self.skipTest("node is not installed on this host")
        completed = subprocess.run([node, "--check", str(JOURNEY_SCRIPT)], cwd=str(REPO_ROOT),
                                   capture_output=True, text=True, check=False)
        self.assertEqual(completed.returncode, 0, completed.stderr)


if __name__ == "__main__":
    unittest.main()
