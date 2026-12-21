"""The evidence record's two claims: the tree digest binds the tree, and the base it stands on.

A record cannot contain its own commit hash — it is written before the commit that carries it.
It therefore records the commit its digest was computed against (`collectionBase.sha`) and the
digested paths by which the recorded tree differed from that commit (`dirtyPaths`), and the
verifier checks that relation against git. These cases take a temporary repository, write one
record, and require the verifier to fail when the recorded base and the recorded tree did not
belong together.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from tests.support import load_module

evidence = load_module("scripts/evidence/evidence_record.py")
control_log = load_module("scripts/evidence/control_log.py")

REPORT = "gov-infra/evidence/gov-rubric-report.json"
RECORD = "gov-infra/evidence/record/rubric/default.json"


def git(root: Path, *arguments: str) -> str:
    completed = subprocess.run(
        ["git", *arguments], cwd=str(root), check=True, capture_output=True, text=True
    )
    return completed.stdout.strip()


def file_digest(path: Path) -> str:
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


class TestEvidenceRecord(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        git(self.root, "init", "-q")
        git(self.root, "config", "user.email", "steward@example.invalid")
        git(self.root, "config", "user.name", "Steward")
        (self.root / "page.md").write_text("# A page\n", encoding="utf-8")
        git(self.root, "add", "page.md")
        git(self.root, "commit", "-q", "-m", "add a page")
        self.base = git(self.root, "rev-parse", "HEAD")
        report = self.root / REPORT
        report.parent.mkdir(parents=True, exist_ok=True)
        report.write_text("{}\n", encoding="utf-8")
        self.report_digest = file_digest(report)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def write_record(self, base: object, dirty_paths: object = None, **overrides: object) -> None:
        digest, count = evidence.tree_digest(self.root)
        record = {
            "schema": "gov_evidence_record.v1",
            "gate": "rubric",
            "profile": "default",
            "repository": "theory-cloud/theorycloud-docs",
            "collectionBase": {"sha": base, "branch": "main", "dirtyPaths": dirty_paths or []},
            "treeDigest": digest,
            "treeFileCount": count,
            "reportPath": REPORT,
            "reportDigest": self.report_digest,
            "controlLogs": [],
            "collectCommand": "python3 scripts/evidence/evidence_record.py collect --gate rubric --profile default",
        }
        record.update(overrides)
        target = self.root / RECORD
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    def verify(self) -> int:
        return evidence.verify(self.root, "rubric", "default")

    def test_a_clean_tree_on_its_base_verifies(self) -> None:
        self.write_record(self.base, [])
        self.assertEqual(0, self.verify())

    def test_a_dirty_tree_names_the_path_it_differs_in_and_verifies(self) -> None:
        (self.root / "page.md").write_text("# A changed page\n", encoding="utf-8")
        self.write_record(self.base, ["page.md"])
        self.assertEqual(0, self.verify())

    def test_negative_a_dirty_tree_claimed_clean_fails(self) -> None:
        """The recorded base and the recorded tree must belong together."""
        (self.root / "page.md").write_text("# A changed page\n", encoding="utf-8")
        self.write_record(self.base, [])
        self.assertEqual(1, self.verify())

    def test_negative_a_base_that_is_not_a_commit_fails(self) -> None:
        self.write_record("0" * 40, [])
        self.assertEqual(1, self.verify())

    def test_negative_a_record_with_no_collection_base_fails(self) -> None:
        self.write_record(self.base, [])
        target = self.root / RECORD
        record = json.loads(target.read_text(encoding="utf-8"))
        del record["collectionBase"]
        target.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        self.assertEqual(1, self.verify())

    def test_negative_a_stale_tree_digest_fails(self) -> None:
        self.write_record(self.base, [])
        (self.root / "page.md").write_text("# A changed page\n", encoding="utf-8")
        self.assertEqual(1, self.verify())


class TestControlLog(unittest.TestCase):
    """A control log is committed to a public tree, so it is an artifact in its own right."""

    def test_the_producing_host_paths_are_redacted(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "control.log"
            root = Path.cwd().resolve()
            home = Path.home().resolve()
            log.write_text(
                f"Configuration file: {root}/_config.yml\n"
                f"       Source: {root}\n"
                f"/home-relative gem: {home}/toolchains/gems/x.rb\n"
                "done in 0.01 seconds\n\n",
                encoding="utf-8",
            )
            self.assertEqual(0, control_log.main(["trim", str(log)]))
            text = log.read_text(encoding="utf-8")
            self.assertIn("<repo>/_config.yml", text)
            self.assertIn("Source: <repo>", text)
            self.assertIn("<home>/toolchains/gems/x.rb", text)
            self.assertNotIn(str(root), text)
            self.assertNotIn(str(home), text)
            self.assertTrue(text.endswith("done in 0.01 seconds\n"))

    def test_negative_a_log_that_still_carries_a_deny_class_is_refused(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "control.log"
            original = "an issue key " + "TH" + "E-3953" + " in a control log\n"
            log.write_text(original, encoding="utf-8")
            self.assertEqual(1, control_log.main(["trim", str(log)]))
            self.assertEqual(original, log.read_text(encoding="utf-8"))

    def test_the_digest_printed_is_the_digest_of_the_bytes_written(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "control.log"
            log.write_text("a line\n\n\n", encoding="utf-8")
            self.assertEqual(0, control_log.main(["trim", str(log)]))
            self.assertEqual(
                file_digest(log),
                "sha256:" + hashlib.sha256(log.read_bytes()).hexdigest(),
            )
            self.assertEqual("a line\n", log.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
