"""The live stage: its own gate, its own bucket pin, its own variables, and no command on a refusal.

The live stage is the same publisher with a second registration: five `KT_LIVE_*` variables, a
second sources bucket pinned by its own SHA-256 digest, and the same two actions in the same
order. These controls hold the differences and the sameness:

  * the live stage is satisfied by live variables only — lab variables in the environment leave
    it blocked, and the live variables leave the lab stage blocked;
  * the lab bucket is refused for `--stage live` and the live bucket is refused for `--stage
    lab`, before any command runs, so a mis-set variable cannot move a publish between stages;
  * a stage the publisher does not have is refused with exit 2;
  * a dry run syncs nothing and publishes nothing, and so does a refused prefix — the two mocked
    seams (`kt_publish.run` for `aws s3 sync` and `kt_publish.run_publish` for the recorded
    publish command) are asserted to have been called zero times;
  * a live publish that cannot prove its own ingest claims nothing, exactly as in the lab.

No control here reaches a network, an account or a bucket: the bucket names are fixtures and the
digests are the fixtures' own, patched over the stage's pin for the length of one case. Nothing
in this file runs the publisher for real against a live registration, and the live repository
variables are never read from the host environment.

The last group mutates the workflow *text in memory* and calls the posture checker's own
functions — nothing is written to disk, and the repository's workflows are only read.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from tests.support import REPO_ROOT, load_module

kt_publish = load_module("scripts/docs/kt_publish.py")
posture = load_module("scripts/docs/check_workflow_posture.py")

PUBLISH_WORKFLOW = REPO_ROOT / ".github" / "workflows" / "knowledge-theory-publish.yml"
KT_PUBLISH = REPO_ROOT / "scripts" / "docs" / "kt_publish.py"

LAB_BUCKET = "test-lab-sources-bucket"
LIVE_BUCKET = "test-live-sources-bucket"
LAB_PREFIX = f"s3://{LAB_BUCKET}/theorycloud-docs/docs/"
LIVE_PREFIX = f"s3://{LIVE_BUCKET}/theorycloud-docs/docs/"
LIVE_SUCCESS = "kt-publish: published to the live module"

CLEAN_ENV = {
    key: value
    for key, value in os.environ.items()
    if not key.startswith(("KT_LAB_", "KT_LIVE_"))
}


def _iso(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def healthy_output(job_id: str = "job-live-1") -> str:
    """A trigger this run enqueued, and that same job completing inside the run."""
    lines = [
        "triggering the module publish",
        json.dumps({"job_id": job_id, "module": "theorycloud-docs", "status": "enqueued"}),
        f"polling the status of {job_id}",
        json.dumps(
            {
                "job_id": job_id,
                "module": "theorycloud-docs",
                "status": "COMPLETED",
                "terminal": True,
                "completed_at": _iso(datetime.now(timezone.utc)),
            }
        ),
    ]
    return "\n".join(lines) + "\n"


def debounced_output(job_id: str = "job-old", age_minutes: int = 30) -> str:
    """The debounced trigger: `rate_limited` and the previous job, which completed long ago."""
    finished = datetime.now(timezone.utc) - timedelta(minutes=age_minutes)
    lines = [
        json.dumps({"job_id": job_id, "module": "theorycloud-docs", "status": "rate_limited"}),
        json.dumps(
            {
                "job_id": job_id,
                "module": "theorycloud-docs",
                "status": "COMPLETED",
                "terminal": True,
                "completed_at": _iso(finished),
            }
        ),
    ]
    return "\n".join(lines) + "\n"


class Recorder:
    """A stand-in for `kt_publish.run`: records each sync argv and returns the codes given."""

    def __init__(self, codes: list[int] | None = None) -> None:
        self.calls: list[list[str]] = []
        self.codes = list(codes or [])

    def __call__(self, argv: list[str]) -> subprocess.CompletedProcess:
        self.calls.append(list(argv))
        code = self.codes.pop(0) if self.codes else 0
        return subprocess.CompletedProcess(argv, code, "", "")


class PublishRecorder:
    """A stand-in for `kt_publish.run_publish`: records the publish argv and returns its output."""

    def __init__(self, stdout: str = "", codes: list[int] | None = None) -> None:
        self.calls: list[list[str]] = []
        self.stdout = stdout
        self.codes = list(codes or [])

    def __call__(self, argv: list[str]) -> subprocess.CompletedProcess:
        self.calls.append(list(argv))
        code = self.codes.pop(0) if self.codes else 0
        return subprocess.CompletedProcess(argv, code, self.stdout, "")


class _capture:
    """Capture stdout and stderr from a `kt_publish.main` call."""

    def __enter__(self) -> "_capture":
        import io
        from contextlib import redirect_stderr, redirect_stdout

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


class LivePublisher(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.site = Path(self.tmp.name) / "site"
        self.site.mkdir()
        (self.site / "index.html").write_text("<main><p>Hello.</p></main>", encoding="utf-8")
        self.bundle = Path(self.tmp.name) / "kt-bundle"
        (self.bundle / "docs").mkdir(parents=True)
        (self.bundle / "docs" / "_contract.yaml").write_text("contract: {}\n", encoding="utf-8")
        # The live sources bucket is pinned by the digest of its name. These controls use fixture
        # bucket names, so they pin the fixtures' digests over both stage pins: everything else
        # about the gate stays as shipped.
        self.pin("EXPECTED_LIVE_SOURCES_BUCKET_SHA256", LIVE_BUCKET)
        self.pin("EXPECTED_SOURCES_BUCKET_SHA256", LAB_BUCKET)

    def pin(self, attribute: str, bucket: str) -> None:
        patch = mock.patch.object(
            kt_publish, attribute, hashlib.sha256(bucket.encode("utf-8")).hexdigest()
        )
        patch.start()
        self.addCleanup(patch.stop)

    def environment(self, **overrides: str | None) -> dict[str, str]:
        values: dict[str, str | None] = {
            "KT_LIVE_PUBLISH_ROLE_ARN": "configured",
            "KT_LIVE_REGION": "region-from-a-repository-variable",
            "KT_LIVE_MODULE": "theorycloud-docs",
            "KT_LIVE_ENDPOINT": "configured",
            "KT_LIVE_PUBLISH_COMMAND": "publish-command --flag",
            "KT_LIVE_SOURCE_S3_PREFIX": LIVE_PREFIX,
        }
        values.update(overrides)
        return {key: value for key, value in values.items() if value is not None}

    def lab_environment(self) -> dict[str, str]:
        return {
            "KT_LAB_PUBLISH_ROLE_ARN": "configured",
            "KT_LAB_REGION": "region-from-a-repository-variable",
            "KT_LAB_MODULE": "theorycloud-docs",
            "KT_LAB_ENDPOINT": "configured",
            "KT_LAB_PUBLISH_COMMAND": "publish-command --flag",
            "KT_LAB_SOURCE_S3_PREFIX": LAB_PREFIX,
        }

    def publish(
        self,
        recorder: Recorder | None = None,
        publisher: PublishRecorder | None = None,
        environment: dict[str, str] | None = None,
        dry_run: bool = False,
        **overrides: str | None,
    ) -> tuple[int, "_capture"]:
        sync = recorder if recorder is not None else Recorder()
        command = publisher if publisher is not None else PublishRecorder(stdout=healthy_output())
        argv = [
            "--stage",
            "live",
            "--site",
            str(self.site),
            "--bundle",
            str(self.bundle),
        ]
        if dry_run:
            argv.append("--dry-run")
        env = environment if environment is not None else self.environment(**overrides)
        with mock.patch.dict(os.environ, env, clear=True), mock.patch.object(
            kt_publish, "run", sync
        ), mock.patch.object(kt_publish, "run_publish", command):
            with _capture() as printed:
                code = kt_publish.main(argv)
        return code, printed

    # --- the gate -------------------------------------------------------------------------

    def test_a_complete_live_registration_publishes_and_claims_the_live_module(self) -> None:
        recorder = Recorder()
        publisher = PublishRecorder(stdout=healthy_output())
        code, printed = self.publish(recorder, publisher)
        self.assertEqual(0, code, printed.stdout + printed.stderr)
        self.assertIn(LIVE_SUCCESS, printed.stdout)
        self.assertEqual(
            [["aws", "s3", "sync", "--delete", str(self.bundle / "docs") + "/", LIVE_PREFIX]],
            recorder.calls,
        )
        self.assertEqual([["publish-command", "--flag"]], publisher.calls)

    def test_negative_lab_variables_do_not_satisfy_the_live_stage(self) -> None:
        recorder = Recorder()
        publisher = PublishRecorder(stdout=healthy_output())
        code, printed = self.publish(recorder, publisher, environment=self.lab_environment())
        self.assertEqual(3, code, printed.stdout + printed.stderr)
        self.assertIn("BLOCKED", printed.stdout)
        self.assertIn("KT_LIVE_PUBLISH_ROLE_ARN", printed.stdout)
        self.assertEqual([], recorder.calls)
        self.assertEqual([], publisher.calls)

    def test_negative_live_variables_do_not_satisfy_the_lab_stage(self) -> None:
        recorder = Recorder()
        publisher = PublishRecorder(stdout=healthy_output())
        with mock.patch.dict(os.environ, self.environment(), clear=True), mock.patch.object(
            kt_publish, "run", recorder
        ), mock.patch.object(kt_publish, "run_publish", publisher):
            with _capture() as printed:
                code = kt_publish.main(
                    ["--stage", "lab", "--site", str(self.site), "--bundle", str(self.bundle)]
                )
        self.assertEqual(3, code, printed.stdout + printed.stderr)
        self.assertIn("KT_LAB_PUBLISH_ROLE_ARN", printed.stdout)
        self.assertEqual([], recorder.calls)
        self.assertEqual([], publisher.calls)

    def test_negative_a_missing_live_variable_is_a_named_blocker_that_runs_nothing(self) -> None:
        for variable in (
            "KT_LIVE_PUBLISH_ROLE_ARN",
            "KT_LIVE_MODULE",
            "KT_LIVE_ENDPOINT",
            "KT_LIVE_PUBLISH_COMMAND",
            "KT_LIVE_SOURCE_S3_PREFIX",
        ):
            with self.subTest(variable=variable):
                recorder = Recorder()
                publisher = PublishRecorder(stdout=healthy_output())
                code, printed = self.publish(recorder, publisher, **{variable: None})
                self.assertEqual(3, code, printed.stdout + printed.stderr)
                self.assertIn(variable, printed.stdout)
                self.assertEqual([], recorder.calls)
                self.assertEqual([], publisher.calls)

    def test_a_dry_run_syncs_nothing_and_publishes_nothing(self) -> None:
        recorder = Recorder()
        publisher = PublishRecorder(stdout=healthy_output())
        code, printed = self.publish(recorder, publisher, dry_run=True)
        self.assertEqual(0, code, printed.stdout + printed.stderr)
        self.assertIn("READY", printed.stdout)
        self.assertEqual([], recorder.calls)
        self.assertEqual([], publisher.calls)

    # --- the prefix: the live bucket pin, and nothing else's ---------------------------------

    def test_negative_a_prefix_outside_the_registered_live_layout_is_refused(self) -> None:
        for prefix in (
            f"s3://{LIVE_BUCKET}/other-project/",
            f"s3://{LIVE_BUCKET}/theorycloud-docs/",
            f"s3://{LIVE_BUCKET}/theorycloud-docs/other/",
            f"s3://{LIVE_BUCKET}/",
            f"{LIVE_BUCKET}/theorycloud-docs/docs/",
            f"s3://{LIVE_BUCKET}/theorycloud-docs/docs/*",
            f"s3://{LIVE_BUCKET}/../theorycloud-docs/docs/",
        ):
            with self.subTest(prefix=prefix):
                recorder = Recorder()
                publisher = PublishRecorder(stdout=healthy_output())
                code, printed = self.publish(
                    recorder, publisher, KT_LIVE_SOURCE_S3_PREFIX=prefix
                )
                self.assertEqual(2, code, printed.stdout + printed.stderr)
                self.assertEqual([], recorder.calls)
                self.assertEqual([], publisher.calls)

    def test_negative_the_lab_bucket_is_refused_for_the_live_stage(self) -> None:
        recorder = Recorder()
        publisher = PublishRecorder(stdout=healthy_output())
        code, printed = self.publish(recorder, publisher, KT_LIVE_SOURCE_S3_PREFIX=LAB_PREFIX)
        self.assertEqual(2, code, printed.stdout + printed.stderr)
        self.assertIn("REFUSED", printed.stderr)
        self.assertEqual([], recorder.calls)
        self.assertEqual([], publisher.calls)

    def test_negative_the_live_bucket_is_refused_for_the_lab_stage(self) -> None:
        recorder = Recorder()
        publisher = PublishRecorder(stdout=healthy_output())
        environment = self.lab_environment()
        environment["KT_LAB_SOURCE_S3_PREFIX"] = LIVE_PREFIX
        with mock.patch.dict(os.environ, environment, clear=True), mock.patch.object(
            kt_publish, "run", recorder
        ), mock.patch.object(kt_publish, "run_publish", publisher):
            with _capture() as printed:
                code = kt_publish.main(
                    ["--stage", "lab", "--site", str(self.site), "--bundle", str(self.bundle)]
                )
        self.assertEqual(2, code, printed.stdout + printed.stderr)
        self.assertIn("REFUSED", printed.stderr)
        self.assertEqual([], recorder.calls)
        self.assertEqual([], publisher.calls)

    def test_the_live_prefix_is_accepted_for_the_live_stage_only(self) -> None:
        self.assertIsNone(kt_publish.validate_prefix(LIVE_PREFIX, "live"))
        self.assertIsNotNone(kt_publish.validate_prefix(LIVE_PREFIX, "lab"))
        self.assertIsNone(kt_publish.validate_prefix(LAB_PREFIX, "lab"))
        self.assertIsNotNone(kt_publish.validate_prefix(LAB_PREFIX, "live"))

    def test_negative_the_refusal_never_echoes_a_bucket_name(self) -> None:
        reason = kt_publish.validate_prefix(f"s3://{LAB_BUCKET}/theorycloud-docs/docs/", "live")
        self.assertIsNotNone(reason)
        self.assertNotIn(LAB_BUCKET, reason)

    # --- the proof, which is the same proof in the live stage ---------------------------------

    def test_negative_a_debounced_live_trigger_claims_no_publish(self) -> None:
        publisher = PublishRecorder(stdout=debounced_output("job-old"))
        code, printed = self.publish(Recorder(), publisher)
        self.assertEqual(1, code, printed.stdout + printed.stderr)
        self.assertNotIn(LIVE_SUCCESS, printed.stdout)
        self.assertIn("no live publish is claimed", printed.stderr)

    def test_negative_a_failed_live_sync_stops_before_the_publish_command(self) -> None:
        recorder = Recorder(codes=[1])
        publisher = PublishRecorder(stdout=healthy_output())
        code, printed = self.publish(recorder, publisher)
        self.assertEqual(1, code, printed.stdout + printed.stderr)
        self.assertEqual(1, len(recorder.calls))
        self.assertEqual([], publisher.calls)

    # --- the stage argument -------------------------------------------------------------------

    def test_negative_a_stage_the_publisher_does_not_have_exits_two(self) -> None:
        completed = subprocess.run(
            [sys.executable, str(KT_PUBLISH), "--stage", "bogus"],
            capture_output=True,
            text=True,
            env=CLEAN_ENV,
            cwd=str(REPO_ROOT),
            check=False,
        )
        self.assertEqual(2, completed.returncode, completed.stdout + completed.stderr)
        self.assertIn("--stage", completed.stderr)

    def test_a_dry_run_on_the_command_line_runs_nothing(self) -> None:
        """The shipped script, run as a process, with no live registration in the environment."""
        completed = subprocess.run(
            [
                sys.executable,
                str(KT_PUBLISH),
                "--stage",
                "live",
                "--dry-run",
                "--site",
                "/nonexistent-site",
            ],
            capture_output=True,
            text=True,
            env=CLEAN_ENV,
            cwd=str(REPO_ROOT),
            check=False,
        )
        self.assertEqual(3, completed.returncode, completed.stdout + completed.stderr)
        self.assertIn("KT_LIVE_PUBLISH_ROLE_ARN", completed.stdout)
        self.assertNotIn("syncing", completed.stdout)


class LiveWorkflowPosture(unittest.TestCase):
    """The live wiring, read as the posture checker reads it: from the text, in memory.

    Every case here mutates the workflow text in a string and calls the checker's own function
    on the mutated blocks. Nothing is written to disk and the checkout is only read.
    """

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = PUBLISH_WORKFLOW.read_text(encoding="utf-8")

    def found(self, text: str) -> list[str]:
        blocks = posture.job_blocks(text)
        return posture._publish_violations(PUBLISH_WORKFLOW.name, text, blocks)

    def mutate(self, old: str, new: str) -> list[str]:
        self.assertEqual(1, self.text.count(old), f"expected exactly one occurrence of {old!r}")
        return self.found(self.text.replace(old, new))

    def test_the_shipped_workflow_is_clean(self) -> None:
        self.assertEqual([], self.found(self.text))

    def test_negative_removing_the_main_ref_guard_fails_the_check(self) -> None:
        found = self.mutate(
            "    if: github.event_name == 'push' && github.ref == 'refs/heads/main'\n",
            "    if: github.event_name == 'push'\n",
        )
        self.assertTrue(any("refs/heads/main" in item for item in found), found)

    def test_negative_removing_the_push_event_guard_fails_the_check(self) -> None:
        found = self.mutate(
            "    if: github.event_name == 'push' && github.ref == 'refs/heads/main'\n",
            "    if: github.ref == 'refs/heads/main'\n",
        )
        self.assertTrue(any("event_name" in item for item in found), found)

    def test_negative_a_live_job_guarded_to_premain_fails_the_check(self) -> None:
        found = self.mutate(
            "    if: github.event_name == 'push' && github.ref == 'refs/heads/main'\n",
            "    if: github.event_name == 'push' && github.ref == 'refs/heads/premain'\n",
        )
        self.assertTrue(any("refs/heads/main" in item for item in found), found)
        self.assertTrue(any("other stage" in item for item in found), found)

    def test_negative_a_lab_job_guarded_to_main_fails_the_check(self) -> None:
        found = self.mutate(
            "    if: github.ref == 'refs/heads/premain'\n",
            "    if: github.ref == 'refs/heads/main'\n",
        )
        self.assertTrue(any("premain" in item for item in found), found)

    def test_negative_a_live_role_variable_in_the_lab_job_fails_the_check(self) -> None:
        found = self.mutate(
            "      KT_LAB_PUBLISH_ROLE_ARN: ${{ vars.KT_LAB_PUBLISH_ROLE_ARN }}\n",
            "      KT_LAB_PUBLISH_ROLE_ARN: ${{ vars.KT_LAB_PUBLISH_ROLE_ARN }}\n"
            "      KT_LIVE_PUBLISH_ROLE_ARN: ${{ vars.KT_LIVE_PUBLISH_ROLE_ARN }}\n",
        )
        self.assertTrue(any("live stage token" in item for item in found), found)
        self.assertTrue(any("publish-lab" in item for item in found), found)

    def test_negative_a_lab_variable_in_the_live_job_fails_the_check(self) -> None:
        found = self.mutate(
            "      KT_LIVE_MODULE: ${{ vars.KT_LIVE_MODULE }}\n",
            "      KT_LIVE_MODULE: ${{ vars.KT_LIVE_MODULE }}\n"
            "      KT_LAB_MODULE: ${{ vars.KT_LAB_MODULE }}\n",
        )
        self.assertTrue(any("KT_LAB" in item for item in found), found)

    def test_negative_a_live_variable_taken_from_a_literal_fails_the_check(self) -> None:
        found = self.mutate(
            "      KT_LIVE_SOURCE_S3_PREFIX: ${{ vars.KT_LIVE_SOURCE_S3_PREFIX }}\n",
            "      KT_LIVE_SOURCE_S3_PREFIX: s3://a-bucket/theorycloud-docs/docs/\n",
        )
        self.assertTrue(any("KT_LIVE_SOURCE_S3_PREFIX" in item for item in found), found)

    def test_negative_a_live_variable_missing_from_the_job_fails_the_check(self) -> None:
        found = self.mutate(
            "      KT_LIVE_REGION: ${{ vars.KT_LIVE_REGION }}\n",
            "",
        )
        self.assertTrue(any("KT_LIVE_REGION" in item for item in found), found)

    def test_negative_an_ungated_live_publish_step_fails_the_check(self) -> None:
        found = self.mutate(
            "      - name: Sync the bundle to the source prefix, then publish to the live module\n"
            "        if: steps.registration.outputs.ready == 'true'\n",
            "      - name: Sync the bundle to the source prefix, then publish to the live module\n",
        )
        self.assertTrue(any("for real without gating" in item for item in found), found)

    def test_negative_a_live_job_without_the_openid_token_fails_the_check(self) -> None:
        found = self.mutate(
            "    timeout-minutes: 15\n    permissions:\n      contents: read\n"
            "      id-token: write\n",
            "    timeout-minutes: 15\n    permissions:\n      contents: read\n",
        )
        self.assertTrue(any("id-token: write" in item for item in found), found)

    def test_negative_an_openid_token_at_the_workflow_level_fails_the_check(self) -> None:
        found = self.mutate(
            "permissions:\n  contents: read\n",
            "permissions:\n  contents: read\n  id-token: write\n",
        )
        self.assertTrue(any("workflow level" in item for item in found), found)

    def test_negative_a_cancelling_concurrency_group_fails_the_check(self) -> None:
        found = self.mutate(
            "  cancel-in-progress: false\n", "  cancel-in-progress: true\n"
        )
        self.assertTrue(any("cancel-in-progress" in item for item in found), found)

    def test_negative_a_concurrency_group_shared_by_two_refs_fails_the_check(self) -> None:
        found = self.mutate(
            "  group: knowledge-theory-publish-${{ github.ref }}\n",
            "  group: knowledge-theory-publish-all\n",
        )
        self.assertTrue(any("github.ref" in item for item in found), found)

    def test_negative_a_pull_request_trigger_on_the_publish_workflow_fails_the_check(self) -> None:
        found = self.mutate(
            "on:\n  push:\n    branches:\n      - premain\n      - main\n",
            "on:\n  pull_request:\n    branches:\n      - main\n  push:\n    branches:\n"
            "      - premain\n      - main\n",
        )
        self.assertTrue(any("pull_request" in item for item in found), found)

    def test_negative_an_unpinned_action_in_the_live_job_fails_the_check(self) -> None:
        block = posture.job_blocks(self.text)["publish-live"]
        live_pin = "ruby/setup-ruby@d04e0ade5751d863a3a446549819cebffb0a6973"
        self.assertEqual(1, block.count(live_pin))
        mutated = self.text.replace(live_pin, "ruby/setup-ruby@v1.349.0")
        found = self.found(mutated)
        self.assertTrue(any("pinned to a 40-character commit SHA" in item for item in found), found)

    def test_negative_a_job_publishing_both_stages_fails_the_check(self) -> None:
        found = self.mutate(
            "      - name: Check the live registration is in place\n",
            "      - name: Check the lab registration as well\n"
            "        run: python3 scripts/docs/kt_publish.py --stage lab --dry-run --site _site\n\n"
            "      - name: Check the live registration is in place\n",
        )
        self.assertTrue(any("more than one stage" in item for item in found), found)

    def test_negative_a_live_token_in_the_workflow_preamble_fails_the_check(self) -> None:
        found = self.mutate(
            "permissions:\n  contents: read\n",
            "permissions:\n  contents: read\n\nenv:\n  KT_LIVE_MODULE: theorycloud-docs\n",
        )
        self.assertTrue(any("outside its live job" in item for item in found), found)

    def test_negative_removing_the_live_job_entirely_fails_the_check(self) -> None:
        mutated = self.text.split("\n  publish-live:")[0] + "\n"
        self.assertNotIn("\n  publish-live:\n", mutated)
        found = self.found(mutated)
        # With no live job, a push to main triggers a publish workflow no job is guarded for.
        self.assertTrue(
            any("refs/heads/main" in item and "guarded" in item for item in found), found
        )


if __name__ == "__main__":
    unittest.main()
