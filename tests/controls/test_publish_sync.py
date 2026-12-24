"""The publisher's two actions, in order, and nothing on a dry run.

`scripts/docs/kt_publish.py` is a gate first and a command runner second. These controls hold
both halves: the gate refuses what it should refuse before any command runs, and once the gate
is satisfied the staged bundle is synced to the registered source prefix before the recorded
publish command is run — never after it, and never at all when the sync failed.

The runner is substituted, so no control here reaches a network, an account or a bucket: the
commands the publisher *would* run are recorded and read back.
"""

from __future__ import annotations

import hashlib
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests.support import load_module

kt_publish = load_module("scripts/docs/kt_publish.py")

FIXTURE_BUCKET = "example-bucket"
PREFIX = f"s3://{FIXTURE_BUCKET}/theorycloud-docs/docs/"


class Recorder:
    """A stand-in for `kt_publish.run`: records each argv and returns the codes it is given."""

    def __init__(self, codes: list[int] | None = None) -> None:
        self.calls: list[list[str]] = []
        self.codes = list(codes or [])

    def __call__(self, argv: list[str]) -> subprocess.CompletedProcess:
        self.calls.append(list(argv))
        code = self.codes.pop(0) if self.codes else 0
        return subprocess.CompletedProcess(argv, code, "", "")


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

    def publish(self, recorder: Recorder, **overrides: object) -> tuple[int, Recorder]:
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
            kt_publish, "run", recorder
        ):
            with _capture():
                code = kt_publish.main(argv)
        return code, recorder

    # --- the gate -------------------------------------------------------------------------

    def test_a_dry_run_runs_no_sync_and_no_publish(self) -> None:
        recorder = Recorder()
        code, _ = self.publish(recorder, dry_run=True)
        self.assertEqual(0, code)
        self.assertEqual([], recorder.calls)

    def test_a_missing_source_prefix_is_a_named_blocker(self) -> None:
        recorder = Recorder()
        with mock.patch.dict(os.environ, self.environment(KT_LAB_SOURCE_S3_PREFIX=None), clear=True):
            with mock.patch.object(kt_publish, "run", recorder):
                with _capture() as printed:
                    code = kt_publish.main(
                        ["--stage", "lab", "--site", str(self.site), "--bundle", str(self.bundle)]
                    )
        self.assertEqual(3, code)
        self.assertIn("KT_LAB_SOURCE_S3_PREFIX", printed.stdout)
        self.assertIn("BLOCKED", printed.stdout)
        self.assertEqual([], recorder.calls)

    def test_the_live_stage_is_refused_before_anything_runs(self) -> None:
        recorder = Recorder()
        with mock.patch.dict(os.environ, self.environment(), clear=True), mock.patch.object(
            kt_publish, "run", recorder
        ):
            code = kt_publish.main(["--stage", "live", "--site", str(self.site)])
        self.assertEqual(2, code)
        self.assertEqual([], recorder.calls)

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
        recorder = Recorder()
        code, _ = self.publish(recorder)
        self.assertEqual(0, code)
        self.assertEqual(
            [
                [
                    "aws",
                    "s3",
                    "sync",
                    "--delete",
                    str(self.bundle / "docs") + "/",
                    PREFIX,
                ],
                ["publish-command", "--flag"],
            ],
            recorder.calls,
        )

    def test_the_sync_source_ends_with_a_slash_so_keys_land_under_the_prefix(self) -> None:
        recorder = Recorder()
        self.publish(recorder)
        self.assertEqual(str(self.bundle / "docs") + "/", recorder.calls[0][4])
        self.assertEqual(PREFIX, recorder.calls[0][5])

    def test_a_failed_sync_stops_the_publish_command(self) -> None:
        recorder = Recorder(codes=[1])
        code, _ = self.publish(recorder)
        self.assertEqual(1, code)
        self.assertEqual(1, len(recorder.calls), recorder.calls)

    def test_a_failed_publish_propagates_its_exit_code(self) -> None:
        recorder = Recorder(codes=[0, 7])
        code, _ = self.publish(recorder)
        self.assertEqual(7, code)
        self.assertEqual(2, len(recorder.calls))

    def test_no_command_is_run_as_a_shell_string(self) -> None:
        recorder = Recorder()
        self.publish(recorder)
        for call in recorder.calls:
            self.assertIsInstance(call, list)
            self.assertTrue(all(isinstance(part, str) for part in call))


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
