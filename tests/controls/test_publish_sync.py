"""The publisher's two actions, in order, nothing on a dry run, and no success it cannot prove.

`scripts/docs/kt_publish.py` is a gate first and a command runner second. These controls hold
both halves: the gate refuses what it should refuse before any command runs, and once the gate
is satisfied the staged bundle is synced to the registered source prefix before the recorded
publish command is run — never after it, and never at all when the sync failed.

The second half of the file is the proof the publisher has to show before it may say it
published. The recorded publish command exits 0 in more than one situation that is not a
publish of this sync: the knowledge base debounces a trigger inside `DefaultTriggerDebounceSeconds`
and answers HTTP 200 with `status: "rate_limited"` and the *previous* job id, and the command
then polls a job that completed before this run started and exits 0. So the command's exit code
is not the evidence — the trigger response and the terminal status it prints are, and they have
to belong to this run. Each negative case below is one way that evidence can fail to be this
run's publish.

The runners are substituted, so no control here reaches a network, an account or a bucket: the
commands the publisher *would* run are recorded and read back. `kt_publish.run` is the
`aws s3 sync` action and `kt_publish.run_publish` is the recorded publish command, each mocked
at its own seam so a control can give the two different exit codes and different output.

The last group reads the `GITHUB_OUTPUT` file the script wrote, the way a workflow runner does:
the last line naming `ready` is the value the step reports, so every path that fails after the
script says it is ready has to say so again — a failed run whose last line is `ready=true` is a
failed run a downstream job reads as ready.
"""

from __future__ import annotations

import hashlib
import json
import os
import shlex
import subprocess
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from tests.support import load_module

kt_publish = load_module("scripts/docs/kt_publish.py")

FIXTURE_BUCKET = "example-bucket"
PREFIX = f"s3://{FIXTURE_BUCKET}/theorycloud-docs/docs/"
SUCCESS = "kt-publish: published to the lab module"


# --- the shape the recorded publish command prints ---------------------------------------
#
# The command posts the module's publish trigger and then polls the job's status, echoing each
# response as one JSON line. The trigger response carries `job_id`, `module` and `status` and
# no `terminal` key; a status response carries `terminal` as a boolean and, when the job has
# finished, `completed_at` as an RFC 3339 timestamp. Human progress lines stand between them.


def _iso(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def trigger_json(job_id: str, status: str) -> str:
    return json.dumps({"job_id": job_id, "module": "theorycloud-docs", "status": status})


def status_json(job_id: str, status: str, terminal: bool = True, **extra: object) -> str:
    payload: dict[str, object] = {
        "job_id": job_id,
        "module": "theorycloud-docs",
        "status": status,
        "terminal": terminal,
        "units_total": 23,
        "units_indexed": 23,
        "updated_at": _iso(datetime.now(timezone.utc)),
    }
    payload.update(extra)
    return json.dumps(payload)


def output(*lines: str) -> str:
    return "\n".join(lines) + "\n"


def healthy_output(job_id: str = "job-new-1") -> str:
    """A trigger that enqueued this run's job, and that job completing, with noise in between."""
    return output(
        "triggering the module publish",
        trigger_json(job_id, "enqueued"),
        f"polling the status of {job_id}",
        "  indexing: 11/23 units",
        status_json(job_id, "INDEXING", terminal=False),
        "  waiting for the module to finish indexing",
        status_json(
            job_id,
            "COMPLETED",
            terminal=True,
            completed_at=_iso(datetime.now(timezone.utc)),
        ),
    )


def debounced_output(job_id: str = "job-old", age_minutes: int = 30) -> str:
    """What the debounced trigger prints: `rate_limited` and the previous job's id."""
    finished = datetime.now(timezone.utc) - timedelta(minutes=age_minutes)
    return output(
        "triggering the module publish",
        trigger_json(job_id, "rate_limited"),
        f"polling the status of {job_id}",
        status_json(job_id, "COMPLETED", terminal=True, completed_at=_iso(finished)),
    )


class Order:
    """The order the two commands ran in, across their two separate recorders."""

    def __init__(self) -> None:
        self.events: list[str] = []

    def record(self, label: str) -> None:
        self.events.append(label)


class Recorder:
    """A stand-in for `kt_publish.run`: records each sync argv and returns the codes given."""

    def __init__(self, codes: list[int] | None = None, order: Order | None = None) -> None:
        self.calls: list[list[str]] = []
        self.codes = list(codes or [])
        self.order = order

    def __call__(self, argv: list[str]) -> subprocess.CompletedProcess:
        self.calls.append(list(argv))
        if self.order is not None:
            self.order.record("sync")
        code = self.codes.pop(0) if self.codes else 0
        return subprocess.CompletedProcess(argv, code, "", "")


class PublishRecorder:
    """A stand-in for `kt_publish.run_publish`: records the publish argv and returns its output."""

    def __init__(
        self,
        stdout: str = "",
        codes: list[int] | None = None,
        order: Order | None = None,
    ) -> None:
        self.calls: list[list[str]] = []
        self.stdout = stdout
        self.codes = list(codes or [])
        self.order = order

    def __call__(self, argv: list[str]) -> subprocess.CompletedProcess:
        self.calls.append(list(argv))
        if self.order is not None:
            self.order.record("publish")
        code = self.codes.pop(0) if self.codes else 0
        return subprocess.CompletedProcess(argv, code, self.stdout, "")


class Publisher(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.site = Path(self.tmp.name) / "site"
        self.site.mkdir()
        (self.site / "index.html").write_text("<main><p>Hello.</p></main>", encoding="utf-8")
        self.bundle = Path(self.tmp.name) / "kt-bundle"
        (self.bundle / "docs").mkdir(parents=True)
        (self.bundle / "docs" / "_contract.yaml").write_text("contract: {}\n", encoding="utf-8")
        # The registered sources bucket is pinned by a SHA-256 digest of its name, and the
        # repository never carries the name. These controls publish to a fixture bucket, so
        # they pin that fixture's digest instead: everything else about the gate stays as
        # shipped.
        registered = mock.patch.object(
            kt_publish,
            "EXPECTED_SOURCES_BUCKET_SHA256",
            hashlib.sha256(FIXTURE_BUCKET.encode("utf-8")).hexdigest(),
        )
        registered.start()
        self.addCleanup(registered.stop)

    def environment(self, **overrides: str | None) -> dict[str, str]:
        values: dict[str, str | None] = {
            "KT_LAB_PUBLISH_ROLE_ARN": "configured",
            "KT_LAB_MODULE": "theorycloud-docs",
            "KT_LAB_ENDPOINT": "configured",
            "KT_LAB_PUBLISH_COMMAND": "publish-command --flag",
            "KT_LAB_SOURCE_S3_PREFIX": PREFIX,
        }
        values.update(overrides)
        return {key: value for key, value in values.items() if value is not None}

    def publish(
        self,
        recorder: Recorder | None = None,
        publisher: PublishRecorder | None = None,
        **overrides: object,
    ) -> tuple[int, "_capture"]:
        sync = recorder if recorder is not None else Recorder()
        command = publisher if publisher is not None else PublishRecorder(stdout=healthy_output())
        argv = [
            "--stage",
            "lab",
            "--site",
            str(self.site),
            "--bundle",
            str(self.bundle),
        ]
        if overrides.pop("dry_run", None):
            argv.append("--dry-run")
        environment = self.environment(**overrides)
        with mock.patch.dict(os.environ, environment, clear=True), mock.patch.object(
            kt_publish, "run", sync
        ), mock.patch.object(kt_publish, "run_publish", command):
            with _capture() as printed:
                code = kt_publish.main(argv)
        return code, printed

    # --- the ready output a workflow reads ------------------------------------------------

    def output_path(self) -> Path:
        """A `GITHUB_OUTPUT` file for one case, which the script appends its outputs to."""
        return Path(self.tmp.name) / "github-output.txt"

    def last_ready(self, path: Path) -> str | None:
        """The last `ready=` line the script wrote, read the way a workflow runner reads it.

        A runner takes the last line that names an output. So an earlier `ready=true` holds
        only for as long as nothing writes `ready=false` after it, and a failed run whose last
        line is `ready=true` is read downstream as a publish that is ready to proceed.
        """
        if not path.exists():
            return None
        values = [
            line.partition("=")[2]
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.startswith("ready=")
        ]
        return values[-1] if values else None

    def test_a_failed_sync_reports_ready_false(self) -> None:
        output = self.output_path()
        recorder = Recorder(codes=[1])
        code, printed = self.publish(
            recorder, PublishRecorder(stdout=healthy_output()), GITHUB_OUTPUT=str(output)
        )
        self.assertEqual(1, code, printed.stdout + printed.stderr)
        self.assertEqual("false", self.last_ready(output))

    def test_a_failed_publish_command_reports_ready_false(self) -> None:
        output = self.output_path()
        publisher = PublishRecorder(stdout=healthy_output(), codes=[7])
        code, printed = self.publish(Recorder(codes=[0]), publisher, GITHUB_OUTPUT=str(output))
        self.assertEqual(7, code, printed.stdout + printed.stderr)
        self.assertEqual("false", self.last_ready(output))

    def test_a_publish_that_cannot_prove_its_own_ingest_reports_ready_false(self) -> None:
        output = self.output_path()
        publisher = PublishRecorder(stdout=debounced_output("job-old"))
        code, printed = self.publish(Recorder(), publisher, GITHUB_OUTPUT=str(output))
        self.assertEqual(1, code, printed.stdout + printed.stderr)
        self.assertEqual("false", self.last_ready(output))

    def test_a_publish_that_ran_and_proved_itself_reports_ready_true(self) -> None:
        output = self.output_path()
        code, printed = self.publish(
            Recorder(), PublishRecorder(stdout=healthy_output()), GITHUB_OUTPUT=str(output)
        )
        self.assertEqual(0, code, printed.stdout + printed.stderr)
        self.assertEqual("true", self.last_ready(output))

    def test_a_dry_run_reports_ready_true_and_runs_nothing(self) -> None:
        output = self.output_path()
        recorder = Recorder()
        publisher = PublishRecorder(stdout=healthy_output())
        code, printed = self.publish(
            recorder, publisher, dry_run=True, GITHUB_OUTPUT=str(output)
        )
        self.assertEqual(0, code, printed.stdout + printed.stderr)
        self.assertEqual("true", self.last_ready(output))
        self.assertEqual([], recorder.calls)
        self.assertEqual([], publisher.calls)

    # --- the gate -------------------------------------------------------------------------

    def test_a_dry_run_runs_no_sync_and_no_publish(self) -> None:
        recorder = Recorder()
        publisher = PublishRecorder(stdout=healthy_output())
        code, _ = self.publish(recorder, publisher, dry_run=True)
        self.assertEqual(0, code)
        self.assertEqual([], recorder.calls)
        self.assertEqual([], publisher.calls)

    def test_a_missing_source_prefix_is_a_named_blocker(self) -> None:
        recorder = Recorder()
        publisher = PublishRecorder(stdout=healthy_output())
        with mock.patch.dict(os.environ, self.environment(KT_LAB_SOURCE_S3_PREFIX=None), clear=True):
            with mock.patch.object(kt_publish, "run", recorder), mock.patch.object(
                kt_publish, "run_publish", publisher
            ):
                with _capture() as printed:
                    code = kt_publish.main(
                        ["--stage", "lab", "--site", str(self.site), "--bundle", str(self.bundle)]
                    )
        self.assertEqual(3, code)
        self.assertIn("KT_LAB_SOURCE_S3_PREFIX", printed.stdout)
        self.assertIn("BLOCKED", printed.stdout)
        self.assertEqual([], recorder.calls)
        self.assertEqual([], publisher.calls)

    def test_the_live_stage_reads_no_lab_variable_and_runs_nothing(self) -> None:
        """Lab variables left in the environment are not a live registration."""
        recorder = Recorder()
        publisher = PublishRecorder(stdout=healthy_output())
        with mock.patch.dict(os.environ, self.environment(), clear=True), mock.patch.object(
            kt_publish, "run", recorder
        ), mock.patch.object(kt_publish, "run_publish", publisher):
            with _capture() as printed:
                code = kt_publish.main(["--stage", "live", "--site", str(self.site)])
        self.assertEqual(3, code, printed.stdout + printed.stderr)
        self.assertIn("KT_LIVE_PUBLISH_ROLE_ARN", printed.stdout)
        self.assertEqual([], recorder.calls)
        self.assertEqual([], publisher.calls)

    def test_a_missing_bundle_is_a_named_blocker(self) -> None:
        recorder = Recorder()
        self.bundle = Path(self.tmp.name) / "absent-bundle"
        with mock.patch.dict(os.environ, self.environment(), clear=True), mock.patch.object(
            kt_publish, "run", recorder
        ):
            with _capture() as printed:
                code = kt_publish.main(
                    ["--stage", "lab", "--site", str(self.site), "--bundle", str(self.bundle)]
                )
        self.assertEqual(3, code)
        self.assertIn("staged bundle", printed.stdout)
        self.assertEqual([], recorder.calls)

    def test_negative_a_prefix_outside_the_registered_layout_is_refused(self) -> None:
        for prefix in (
            "s3://example-bucket/other-project/",
            "s3://example-bucket/theorycloud-docs/",
            "s3://example-bucket/theorycloud-docs/other/",
            "s3://example-bucket/",
            "example-bucket/theorycloud-docs/docs/",
            "s3:///theorycloud-docs/docs/",
            "s3://example-bucket/theorycloud-docs/docs/*",
            "s3://example-bucket/../theorycloud-docs/docs/",
        ):
            with self.subTest(prefix=prefix):
                recorder = Recorder()
                code, _ = self.publish(recorder, KT_LAB_SOURCE_S3_PREFIX=prefix)
                self.assertEqual(2, code, prefix)
                self.assertEqual([], recorder.calls, prefix)

    def test_the_registered_prefix_is_accepted(self) -> None:
        self.assertIsNone(kt_publish.validate_prefix(PREFIX))
        self.assertIsNone(kt_publish.validate_prefix(f"  {PREFIX}  "))

    def test_negative_another_bucket_name_is_refused_before_any_command_runs(self) -> None:
        recorder = Recorder()
        code, _ = self.publish(
            recorder,
            KT_LAB_SOURCE_S3_PREFIX="s3://another-bucket/theorycloud-docs/docs/",
        )
        self.assertEqual(2, code)
        self.assertEqual([], recorder.calls)

    # --- the two actions ------------------------------------------------------------------

    def test_the_sync_runs_first_and_then_the_publish_command(self) -> None:
        order = Order()
        recorder = Recorder(order=order)
        publisher = PublishRecorder(stdout=healthy_output(), order=order)
        code, printed = self.publish(recorder, publisher)
        self.assertEqual(0, code, printed.stderr)
        self.assertEqual(
            [
                [
                    "aws",
                    "s3",
                    "sync",
                    "--delete",
                    str(self.bundle / "docs") + "/",
                    PREFIX,
                ]
            ],
            recorder.calls,
        )
        self.assertEqual([["publish-command", "--flag"]], publisher.calls)
        self.assertEqual(["sync", "publish"], order.events)

    def test_the_publish_command_is_shlex_split_and_never_a_shell_string(self) -> None:
        command = 'publish-command --module "two words"'
        publisher = PublishRecorder(stdout=healthy_output())
        code, printed = self.publish(Recorder(), publisher, KT_LAB_PUBLISH_COMMAND=command)
        self.assertEqual(0, code, printed.stderr)
        self.assertEqual([["publish-command", "--module", "two words"]], publisher.calls)
        self.assertEqual([shlex.split(command)], publisher.calls)
        for call in publisher.calls:
            self.assertIsInstance(call, list)
            self.assertTrue(all(isinstance(part, str) for part in call))

    def test_the_sync_source_ends_with_a_slash_so_keys_land_under_the_prefix(self) -> None:
        recorder = Recorder()
        self.publish(recorder)
        self.assertEqual(str(self.bundle / "docs") + "/", recorder.calls[0][4])
        self.assertEqual(PREFIX, recorder.calls[0][5])

    def test_a_failed_sync_stops_the_publish_command(self) -> None:
        recorder = Recorder(codes=[1])
        publisher = PublishRecorder(stdout=healthy_output())
        code, _ = self.publish(recorder, publisher)
        self.assertEqual(1, code)
        self.assertEqual(1, len(recorder.calls), recorder.calls)
        self.assertEqual([], publisher.calls)

    def test_a_failed_publish_propagates_its_exit_code(self) -> None:
        recorder = Recorder(codes=[0])
        publisher = PublishRecorder(stdout=debounced_output(), codes=[7])
        code, printed = self.publish(recorder, publisher)
        self.assertEqual(7, code)
        self.assertEqual(1, len(recorder.calls))
        self.assertEqual(1, len(publisher.calls))
        self.assertNotIn(SUCCESS, printed.stdout)

    def test_no_command_is_run_as_a_shell_string(self) -> None:
        recorder = Recorder()
        publisher = PublishRecorder(stdout=healthy_output())
        self.publish(recorder, publisher)
        for call in recorder.calls + publisher.calls:
            self.assertIsInstance(call, list)
            self.assertTrue(all(isinstance(part, str) for part in call))

    # --- the proof the publisher needs before it may say it published ---------------------

    def test_a_fresh_enqueued_trigger_and_its_completed_status_report_a_publish(self) -> None:
        recorder = Recorder()
        publisher = PublishRecorder(stdout=healthy_output("job-new-1"))
        code, printed = self.publish(recorder, publisher)
        self.assertEqual(0, code, printed.stdout + printed.stderr)
        self.assertIn(SUCCESS, printed.stdout)
        self.assertNotIn("FAILED", printed.stderr)

    def test_negative_a_rate_limited_trigger_with_the_old_job_completing_is_not_a_publish(self) -> None:
        """The debounced trigger returns the previous job, which has already completed."""
        publisher = PublishRecorder(stdout=debounced_output("job-old"), codes=[0])
        code, printed = self.publish(Recorder(), publisher)
        self.assertEqual(1, code, printed.stdout + printed.stderr)
        self.assertNotIn(SUCCESS, printed.stdout)
        self.assertIn("FAILED", printed.stderr)
        self.assertIn("rate_limited", printed.stderr)
        self.assertIn("job-old", printed.stderr)

    def test_negative_a_trigger_that_was_not_enqueued_is_not_a_publish(self) -> None:
        for status in ("deduped", "in_flight", "rate_limited"):
            with self.subTest(status=status):
                payload = output(
                    trigger_json("job-new-1", status),
                    status_json(
                        "job-new-1",
                        "COMPLETED",
                        terminal=True,
                        completed_at=_iso(datetime.now(timezone.utc)),
                    ),
                )
                code, printed = self.publish(Recorder(), PublishRecorder(stdout=payload))
                self.assertEqual(1, code, status)
                self.assertNotIn(SUCCESS, printed.stdout, status)
                self.assertIn("FAILED", printed.stderr, status)
                self.assertIn(status, printed.stderr, status)

    def test_negative_a_zero_exit_with_no_trigger_response_is_not_a_publish(self) -> None:
        payload = output(
            "polling the status of job-new-1",
            status_json(
                "job-new-1",
                "COMPLETED",
                terminal=True,
                completed_at=_iso(datetime.now(timezone.utc)),
            ),
        )
        code, printed = self.publish(Recorder(), PublishRecorder(stdout=payload))
        self.assertEqual(1, code, printed.stdout + printed.stderr)
        self.assertNotIn(SUCCESS, printed.stdout)
        self.assertIn("FAILED", printed.stderr)

    def test_negative_a_terminal_status_for_another_job_is_not_this_publish(self) -> None:
        payload = output(
            trigger_json("job-new", "enqueued"),
            status_json(
                "job-old",
                "COMPLETED",
                terminal=True,
                completed_at=_iso(datetime.now(timezone.utc)),
            ),
        )
        code, printed = self.publish(Recorder(), PublishRecorder(stdout=payload))
        self.assertEqual(1, code, printed.stdout + printed.stderr)
        self.assertNotIn(SUCCESS, printed.stdout)
        self.assertIn("FAILED", printed.stderr)
        self.assertIn("job_id", printed.stderr)

    def test_negative_a_stale_completed_at_is_not_this_publish(self) -> None:
        finished = datetime.now(timezone.utc) - timedelta(minutes=30)
        payload = output(
            trigger_json("job-new", "enqueued"),
            status_json("job-new", "COMPLETED", terminal=True, completed_at=_iso(finished)),
        )
        code, printed = self.publish(Recorder(), PublishRecorder(stdout=payload))
        self.assertEqual(1, code, printed.stdout + printed.stderr)
        self.assertNotIn(SUCCESS, printed.stdout)
        self.assertIn("FAILED", printed.stderr)
        self.assertIn("completed_at", printed.stderr)

    def test_a_completed_at_inside_the_clock_skew_tolerance_is_accepted(self) -> None:
        finished = datetime.now(timezone.utc) - timedelta(seconds=30)
        payload = output(
            trigger_json("job-new", "enqueued"),
            status_json("job-new", "COMPLETED", terminal=True, completed_at=_iso(finished)),
        )
        code, printed = self.publish(Recorder(), PublishRecorder(stdout=payload))
        self.assertEqual(0, code, printed.stdout + printed.stderr)
        self.assertIn(SUCCESS, printed.stdout)

    def test_negative_a_completed_at_outside_the_clock_skew_tolerance_is_refused(self) -> None:
        finished = datetime.now(timezone.utc) - timedelta(seconds=120)
        payload = output(
            trigger_json("job-new", "enqueued"),
            status_json("job-new", "COMPLETED", terminal=True, completed_at=_iso(finished)),
        )
        code, printed = self.publish(Recorder(), PublishRecorder(stdout=payload))
        self.assertEqual(1, code, printed.stdout + printed.stderr)
        self.assertNotIn(SUCCESS, printed.stdout)

    def test_negative_a_missing_completed_at_is_not_a_publish(self) -> None:
        payload = output(
            trigger_json("job-new", "enqueued"),
            status_json("job-new", "COMPLETED", terminal=True),
        )
        code, printed = self.publish(Recorder(), PublishRecorder(stdout=payload))
        self.assertEqual(1, code, printed.stdout + printed.stderr)
        self.assertNotIn(SUCCESS, printed.stdout)
        self.assertIn("completed_at", printed.stderr)

    def test_negative_an_unparseable_completed_at_is_not_a_publish(self) -> None:
        payload = output(
            trigger_json("job-new", "enqueued"),
            status_json("job-new", "COMPLETED", terminal=True, completed_at="yesterday"),
        )
        code, printed = self.publish(Recorder(), PublishRecorder(stdout=payload))
        self.assertEqual(1, code, printed.stdout + printed.stderr)
        self.assertNotIn(SUCCESS, printed.stdout)
        self.assertIn("completed_at", printed.stderr)

    def test_negative_a_completed_at_with_no_timezone_is_not_a_publish(self) -> None:
        payload = output(
            trigger_json("job-new", "enqueued"),
            status_json(
                "job-new", "COMPLETED", terminal=True, completed_at="2026-12-24T12:00:00"
            ),
        )
        code, printed = self.publish(Recorder(), PublishRecorder(stdout=payload))
        self.assertEqual(1, code, printed.stdout + printed.stderr)
        self.assertNotIn(SUCCESS, printed.stdout)
        self.assertIn("completed_at", printed.stderr)

    def test_negative_a_zero_exit_with_no_terminal_status_is_not_a_publish(self) -> None:
        payload = output(
            trigger_json("job-new-1", "enqueued"),
            "  indexing: 11/23 units",
            status_json("job-new-1", "INDEXING", terminal=False),
            "  the command gave up waiting",
        )
        code, printed = self.publish(Recorder(), PublishRecorder(stdout=payload))
        self.assertEqual(1, code, printed.stdout + printed.stderr)
        self.assertNotIn(SUCCESS, printed.stdout)
        self.assertIn("FAILED", printed.stderr)
        self.assertIn("terminal", printed.stderr)

    def test_negative_a_terminal_failed_status_is_not_a_publish(self) -> None:
        payload = output(
            trigger_json("job-new-1", "enqueued"),
            status_json(
                "job-new-1",
                "FAILED",
                terminal=True,
                completed_at=_iso(datetime.now(timezone.utc)),
            ),
        )
        code, printed = self.publish(Recorder(), PublishRecorder(stdout=payload))
        self.assertEqual(1, code, printed.stdout + printed.stderr)
        self.assertNotIn(SUCCESS, printed.stdout)
        self.assertIn("FAILED", printed.stderr)

    def test_the_last_terminal_status_is_the_one_judged(self) -> None:
        """A completed job followed by a later failed status is not a completed publish."""
        payload = output(
            trigger_json("job-new-1", "enqueued"),
            status_json(
                "job-new-1",
                "COMPLETED",
                terminal=True,
                completed_at=_iso(datetime.now(timezone.utc)),
            ),
            status_json("job-new-1", "FAILED", terminal=True),
        )
        code, printed = self.publish(Recorder(), PublishRecorder(stdout=payload))
        self.assertEqual(1, code, printed.stdout + printed.stderr)
        self.assertNotIn(SUCCESS, printed.stdout)


class SourcesBucketDigest(unittest.TestCase):
    """The sources bucket is pinned by digest, so a mis-set variable syncs nowhere.

    The key prefix was already pinned literally; the bucket is the other half of the address,
    and `aws s3 sync --delete` deletes wherever it is told. The registered bucket's name is
    the operator's and never appears in this repository, so the pin is a SHA-256 digest of the
    name: a value naming any other bucket is refused with a reason, before any command runs,
    and the refusal never echoes a bucket name.
    """

    FIXTURE = "example-sources-bucket"
    DIGEST = hashlib.sha256(FIXTURE.encode("utf-8")).hexdigest()

    def validate(self, value: str) -> str | None:
        with mock.patch.object(kt_publish, "EXPECTED_SOURCES_BUCKET_SHA256", self.DIGEST):
            return kt_publish.validate_prefix(value)

    def test_the_module_pins_a_sha256_digest_of_the_registered_bucket(self) -> None:
        digest = kt_publish.EXPECTED_SOURCES_BUCKET_SHA256
        self.assertEqual(64, len(digest))
        self.assertEqual(
            "1225e0a0d4604de77a0dfa3ecc62d9302c6f69f5a7553dbad89f610e0dcc77b5", digest
        )
        self.assertTrue(all(character in "0123456789abcdef" for character in digest), digest)

    def test_the_module_pins_a_separate_sha256_digest_of_the_live_bucket(self) -> None:
        digest = kt_publish.EXPECTED_LIVE_SOURCES_BUCKET_SHA256
        self.assertEqual(64, len(digest))
        self.assertEqual(
            "db565f3d4c05e07a88e846890ef80788065566fba0e21e0b136936f1f4e341fd", digest
        )
        self.assertTrue(all(character in "0123456789abcdef" for character in digest), digest)
        self.assertNotEqual(kt_publish.EXPECTED_SOURCES_BUCKET_SHA256, digest)

    def test_negative_another_bucket_is_refused_even_with_the_registered_key_prefix(self) -> None:
        reason = self.validate("s3://anything/theorycloud-docs/docs/")
        self.assertIsNotNone(reason)
        self.assertIn("bucket", reason)
        self.assertNotIn("anything", reason)

    def test_the_registered_bucket_with_the_registered_key_prefix_is_accepted(self) -> None:
        self.assertIsNone(self.validate(f"s3://{self.FIXTURE}/theorycloud-docs/docs/"))
        self.assertIsNone(self.validate(f"  s3://{self.FIXTURE}/theorycloud-docs/docs/  "))

    def test_negative_the_registered_bucket_with_another_key_prefix_is_still_refused(self) -> None:
        for key in ("theorycloud-docs/other/", "other-project/", "", "theorycloud-docs/docs"):
            with self.subTest(key=key):
                reason = self.validate(f"s3://{self.FIXTURE}/{key}")
                self.assertIsNotNone(reason)
                self.assertIn("key prefix", reason)


class _capture:
    """Capture stdout from a `kt_publish.main` call."""

    def __init__(self) -> None:
        self.stdout = ""
        self.stderr = ""
        self._redirect = None

    def __enter__(self) -> "_capture":
        from contextlib import redirect_stderr, redirect_stdout
        import io

        self._out = io.StringIO()
        self._err = io.StringIO()
        self._redirect = (redirect_stdout(self._out), redirect_stderr(self._err))
        self._redirect[0].__enter__()
        self._redirect[1].__enter__()
        return self

    def __exit__(self, *_: object) -> None:
        self._redirect[0].__exit__(None, None, None)
        self._redirect[1].__exit__(None, None, None)
        self.stdout = self._out.getvalue()
        self.stderr = self._err.getvalue()


if __name__ == "__main__":
    unittest.main()
