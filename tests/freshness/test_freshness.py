"""The freshness manifests, and the two-head comparison that catches a real surface change.

The comparison runs on committed fixtures extracted from a real pair of pinned heads: the
portal route map of `theory-cloud/theorycloud-ai` at `b312c5f7` and at `03a9d75d`, where
`/operator/namespaces/:slug` is present at one head and absent at the other. Continuous
integration needs no credential for that repository to re-run this: the fixtures are here.
"""

from __future__ import annotations

import contextlib
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from tests.support import REPO_ROOT, load_module

verify = load_module("scripts/docs/verify_manifests.py")
compare = load_module("scripts/docs/compare_freshness.py")

FIXTURES = REPO_ROOT / "tests" / "freshness" / "fixtures"
ADDED_ROUTE = "/operator/namespaces/:slug"


def run_compare(argv: list[str]) -> tuple[int, str]:
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        code = compare.main(argv)
    return code, buffer.getvalue()


class TestFreshnessManifests(unittest.TestCase):
    def test_committed_manifests_match_their_records(self) -> None:
        problems, checked = verify.verify(REPO_ROOT)
        self.assertEqual([], problems)
        self.assertEqual(5, checked)

    def test_negative_a_tampered_manifest_fails_verification(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(REPO_ROOT / "docs" / "freshness", root / "docs" / "freshness")
            manifest = root / "docs" / "freshness" / "manifests" / "tca-portal-routes.json"
            document = json.loads(manifest.read_text(encoding="utf-8"))
            document["entries"] = sorted(document["entries"] + ["/a-route-nobody-recorded"])
            document["entry_count"] = len(document["entries"])
            manifest.write_text(
                json.dumps(document, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )

            problems, _ = verify.verify(root)
            self.assertTrue(any("entry_digest" in problem for problem in problems), problems)

    def test_negative_a_missing_manifest_fails_verification(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(REPO_ROOT / "docs" / "freshness", root / "docs" / "freshness")
            (root / "docs" / "freshness" / "manifests" / "tms-mcp-tools.json").unlink()

            problems, _ = verify.verify(root)
            self.assertTrue(any("no manifest" in problem for problem in problems), problems)


class TestTwoHeadComparison(unittest.TestCase):
    def test_the_comparison_catches_a_real_surface_change(self) -> None:
        code, output = run_compare(["--fixtures", str(FIXTURES)])
        self.assertEqual(1, code, output)
        self.assertIn("tca-portal-routes", output)
        self.assertIn("+ " + ADDED_ROUTE, output)
        self.assertIn("NO DOCUMENTED TASK COVERS IT", output)
        self.assertIn("b312c5f77115", output)
        self.assertIn("03a9d75d627f", output)

    def test_identical_heads_report_no_surface_change(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(FIXTURES, root / "base")
            shutil.copytree(FIXTURES / "candidate", root / "base" / "candidate-ignored", dirs_exist_ok=True)
            code, output = run_compare(
                [
                    "--base",
                    str(FIXTURES / "candidate"),
                    "--candidate",
                    str(FIXTURES / "candidate"),
                ]
            )
        self.assertEqual(0, code, output)
        self.assertIn("no surface change", output)

    def test_a_recorded_decision_turns_the_comparison_green(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            coverage = Path(tmp) / "coverage.json"
            coverage.write_text(
                json.dumps(
                    {
                        "schema": "theorycloud_docs_freshness_coverage.v1",
                        "surfaces": {
                            "tca-portal-routes": {
                                "covered_by": ["sample-task"],
                                "decided": "2026-12-21",
                            }
                        },
                    }
                ),
                encoding="utf-8",
            )
            code, output = run_compare(
                ["--fixtures", str(FIXTURES), "--coverage", str(coverage)]
            )
        self.assertEqual(0, code, output)
        self.assertIn("covered by ['sample-task']", output)

    def test_the_repository_coverage_file_records_no_decision_yet(self) -> None:
        document = json.loads(
            (REPO_ROOT / "docs" / "freshness" / "coverage.json").read_text(encoding="utf-8")
        )
        self.assertEqual({}, document["surfaces"])


if __name__ == "__main__":
    unittest.main()
