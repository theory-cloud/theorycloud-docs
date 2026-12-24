"""Controls for the local lane serve, its make contract and the browser journey runner.

The site here is served on loopback for a lane, and these are the controls that hold
without a browser: the request-path resolution (clean URLs inside the site root,
traversal refused), the port and address rules (a lane's own port window, loopback
only, the reserved port never taken), the `make` dry-run contract a lane harness
relies on (the lane id printed, nothing executed), the up/down lifecycle over a real
loopback server, the refusals, and the TLS pair.

Playwright is not needed by any of them and is never imported here: the browser
journeys themselves are driven by `scripts/docs/run_browser_journeys.py` against a
real Chromium, and what this suite checks about them is that their plan, their
refusals and their arguments are the ones this repository states.
"""

from __future__ import annotations

import json
import os
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from tests.support import REPO_ROOT, load_module

serve_local = load_module("scripts/docs/serve_local.py")
runner = load_module("scripts/docs/run_browser_journeys.py")

SERVE_SCRIPT = REPO_ROOT / "scripts" / "docs" / "serve_local.py"
RUNNER_SCRIPT = REPO_ROOT / "scripts" / "docs" / "run_browser_journeys.py"
JOURNEY_SCRIPT = REPO_ROOT / "scripts" / "docs" / "browser_journeys.cjs"
MAKEFILE = REPO_ROOT / "Makefile"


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
