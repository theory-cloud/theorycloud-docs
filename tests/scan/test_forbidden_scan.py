"""One planted fixture per deny class, in each of the three scopes.

The fixtures are assembled from fragments at run time, because a committed file carrying a
real account identifier or a real key identifier would be the very thing the scan looks for.
Each case plants a fixture, requires the scan to name its class, then removes it and requires
the scan to pass again: failing first, then passing, in the same test.

The last two cases are the ones the scan exists for. A forbidden item behind an exclusion list
must still fail the scan, and a materialized host surface must never be tracked.
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.support import REPO_ROOT, load_module

scan = load_module("scripts/docs/scan_forbidden.py")

# Every fixture is built from fragments so that no deny-class string is committed here.
FIXTURES = {
    "aws-account-id": "account " + "12" + "3456789012" + " is the one to probe",
    "aws-arn": "the object lives at " + "arn" + ":aws:s3:::sample-bucket",
    "iam-role-address": "assume the " + "role/" + "documents-pipeline-sample",
    "restricted-material-marker": "STAFF" + "-ONLY: " + "rotate the credential before the demo",
    "lab-only-address": "reach it at " + "https" + "://" + "lab" + ".example.test/publish",
    "secret": "\n".join(
        [
            "key id " + "AK" + "IA" + "IOSFODNN7EXAMPLE",
            "block " + "-----BEGIN " + "RSA PRIVATE KEY-----",
            "token " + "gh" + "p_" + "A" * 30,
            "api_key" + " = " + '"' + "abcdefghijklmnop" + '"',
        ]
    ),
    "internal-record": "\n".join(
        [
            "tracked as " + "TH" + "E-3953",
            "the plan is " + "docs/" + "174-" + "customer-experience-wave-roadmap.md",
            "receipts under " + "factory" + "-receipts/2026-12-21",
            "checkout at " + "Agent" + "Space/factory",
        ]
    ),
}


def git(root: Path, *arguments: str) -> None:
    subprocess.run(["git", *arguments], cwd=str(root), check=True, capture_output=True)


class TestForbiddenScan(unittest.TestCase):
    def test_every_class_has_a_fixture(self) -> None:
        self.assertEqual(sorted(class_id for class_id, _, _ in scan.RULES), sorted(FIXTURES))

    def test_repository_tree_and_corpus_are_clean(self) -> None:
        self.assertEqual([], findings_for(["--tree", "--corpus"]))

    def test_tree_scope_fails_on_each_class_then_passes(self) -> None:
        for class_id, fixture in sorted(FIXTURES.items()):
            with self.subTest(class_id=class_id), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                git(root, "init", "-q")
                planted = root / "planted.md"
                planted.write_text(fixture + "\n", encoding="utf-8")
                git(root, "add", "planted.md")

                findings: list[dict] = []
                scan.scan_tree(root, findings)
                self.assertTrue(
                    any(finding["class"] == class_id for finding in findings),
                    f"{class_id} was not found in the tree scope: {findings}",
                )

                git(root, "rm", "-q", "--cached", "planted.md")
                planted.unlink()
                findings_after: list[dict] = []
                scan.scan_tree(root, findings_after)
                self.assertEqual([], findings_after)

    def test_corpus_scope_fails_on_each_class_then_passes(self) -> None:
        for class_id, fixture in sorted(FIXTURES.items()):
            with self.subTest(class_id=class_id), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                (root / "docs").mkdir()
                (root / "docs" / "_contract.yaml").write_text(
                    "schema: theorycloud_docs_contract.v1\n"
                    "fixed_ingestible:\n"
                    '  - "corpus-doc.md"\n'
                    "sanctioned_optional_ingestible: []\n",
                    encoding="utf-8",
                )
                document = root / "corpus-doc.md"
                document.write_text("# A document\n\n" + fixture + "\n", encoding="utf-8")

                findings: list[dict] = []
                scan.scan_corpus(root, findings)
                self.assertTrue(
                    any(finding["class"] == class_id for finding in findings),
                    f"{class_id} was not found in the corpus scope: {findings}",
                )

                document.write_text("# A document\n\nnothing to find here\n", encoding="utf-8")
                findings_after: list[dict] = []
                scan.scan_corpus(root, findings_after)
                self.assertEqual([], findings_after)

    def test_built_site_scope_fails_on_each_class_then_passes(self) -> None:
        for class_id, fixture in sorted(FIXTURES.items()):
            with self.subTest(class_id=class_id), tempfile.TemporaryDirectory() as tmp:
                built = Path(tmp) / "_site"
                built.mkdir()
                page = built / "index.html"
                page.write_text(f"<html><body><p>{fixture}</p></body></html>\n", encoding="utf-8")

                findings: list[dict] = []
                scan.scan_built(built, findings)
                self.assertTrue(
                    any(finding["class"] == class_id for finding in findings),
                    f"{class_id} was not found in the built-site scope: {findings}",
                )

                page.write_text("<html><body><p>nothing here</p></body></html>\n", encoding="utf-8")
                findings_after: list[dict] = []
                scan.scan_built(built, findings_after)
                self.assertEqual([], findings_after)

    def test_a_fixture_behind_an_excluded_path_still_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            git(root, "init", "-q")
            (root / "scripts").mkdir()
            planted = root / "scripts" / "excluded-but-public.md"
            planted.write_text(FIXTURES["aws-arn"] + "\n", encoding="utf-8")
            git(root, "add", "scripts/excluded-but-public.md")

            findings: list[dict] = []
            scan.scan_tree(root, findings)
            self.assertTrue(any(finding["class"] == "aws-arn" for finding in findings), findings)

    def test_a_tracked_materialized_surface_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            git(root, "init", "-q")
            (root / ".vibe").mkdir()
            (root / ".vibe" / "instructions.md").write_text("materialized\n", encoding="utf-8")
            git(root, "add", ".vibe/instructions.md")

            findings: list[dict] = []
            scan.scan_tree(root, findings)
            self.assertTrue(
                any(finding["class"] == "materialized-surface-tracked" for finding in findings),
                findings,
            )

    def test_the_scan_refuses_to_scan_a_site_that_is_not_built(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(2, scan.main(["--built", "--root", tmp]))

    # --- binary files: what the tree scope reads, and what it says it skipped ---------------

    def test_tree_scope_reads_every_tracked_file_or_counts_it_as_skipped(self) -> None:
        """No tracked file is silently absent: each one is read, or it is counted as skipped."""
        stats: dict[str, int] = {}
        findings: list[dict] = []
        scanned = scan.scan_tree(REPO_ROOT, findings, stats)
        tracked = scan.tracked_files(REPO_ROOT)
        files = [relative for relative in tracked if (REPO_ROOT / relative).is_file()]
        self.assertEqual(
            len(files),
            scanned + stats.get("tree", 0),
            "every tracked file is either read as text or counted as binary and skipped",
        )
        self.assertEqual(
            {},
            stats,
            "a text repository tracks no binary file; a binary in the tree is a review question",
        )

    def test_a_tracked_path_absent_from_disk_is_neither_read_nor_counted(self) -> None:
        """The recorded limit of the tree scope: it reads what is on disk.

        `git ls-files` names a tracked path whose bytes are not in the working tree — a sparse
        checkout, a skip-worktree entry. There is nothing to read, so the path is not read and
        not counted as a skipped binary either; the claim is about the files on disk.
        """
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            git(root, "init", "-q")
            (root / "present.md").write_text("# Present\n", encoding="utf-8")
            (root / "absent.md").write_text("# Absent\n", encoding="utf-8")
            git(root, "add", "-A")
            (root / "absent.md").unlink()

            stats: dict[str, int] = {}
            findings: list[dict] = []
            scanned = scan.scan_tree(root, findings, stats)
            self.assertEqual(1, scanned)
            self.assertEqual({}, stats, "an absent tracked path is not a skipped binary file")
            self.assertEqual([], findings)

    def test_a_binary_file_is_skipped_and_counted(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            git(root, "init", "-q")
            binary = root / "asset.bin"
            binary.write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR")
            git(root, "add", "asset.bin")

            stats: dict[str, int] = {}
            findings: list[dict] = []
            scanned = scan.scan_tree(root, findings, stats)
            self.assertEqual(0, scanned)
            self.assertEqual(1, stats.get("tree"), "the skipped file must be counted, not hidden")
            self.assertEqual([], findings)

    def test_a_deny_class_inside_a_binary_file_is_not_found(self) -> None:
        """The recorded limitation, asserted: the scan reads text and counts what it skipped."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            git(root, "init", "-q")
            binary = root / "asset.bin"
            binary.write_bytes(b"\x00\x01" + FIXTURES["aws-account-id"].encode("utf-8"))
            git(root, "add", "asset.bin")

            stats: dict[str, int] = {}
            findings: list[dict] = []
            scan.scan_tree(root, findings, stats)
            self.assertEqual([], findings)
            self.assertEqual(1, stats.get("tree"))


def findings_for(argv: list[str]) -> list[dict]:
    """Run the scanner over the repository and return its findings, asserting a clean run."""
    findings: list[dict] = []
    if "--tree" in argv:
        scan.scan_tree(REPO_ROOT, findings)
    if "--corpus" in argv:
        scan.scan_corpus(REPO_ROOT, findings)
    return findings


if __name__ == "__main__":
    unittest.main()
