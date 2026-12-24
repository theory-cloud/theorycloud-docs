"""The guide coverage record, in both directions, with a negative case for each rule.

A row without a page is a task a reader cannot read; a page without a row is a task this
milestone never accounted for. The controls hold the record and the guide to each other, and
each negative case works on a copy in a temporary directory so the repository is never written.
"""

from __future__ import annotations

import copy
import shutil
import tempfile
import textwrap
import unittest
from pathlib import Path

from tests.support import REPO_ROOT, load_module

coverage = load_module("scripts/docs/check_guide_coverage.py")
linter = load_module("scripts/docs/lint_task_pages.py")

PAGE = textwrap.dedent(
    """\
    ---
    layout: guide
    title: "A task a reader could be given"
    task_id: "{task_id}"
    audience: "A developer evaluating the platform without an account"
    eligibility: "none: the page needs no account and no prior task"
    prerequisites: "A workstation with a shell"
    effects: "Nothing changes for the reader or for anyone else"
    cost: "unknown: no price is listed for this stage"
    time: "unknown: not measured yet"
    steps:
      - action: "Copy the fixture into a new directory"
    host_variants:
      - "No host-specific step: the procedure is plain shell"
    observable_result: "The check prints one ranking line for each of the two fixtures"
    does_not_prove:
      - "That the platform does anything with the fixture"
    safe_retry: "Repeatable: the step writes nothing outside the new directory"
    undo: "Delete the directory"
    return: "Return to the guide index"
    help_route: "No help route is published yet; the operator owns that route"
    owner: "theorycloud-docs"
    versions: "Pinned heads as recorded in docs/freshness/sources.json"
    evidence_class: "local"
    last_verified: "2026-12-24"
    review_date: "2099-12-31"
    ---

    The body of the page.
    """
)

RECORD = textwrap.dedent(
    """\
    schema: theorycloud_docs_guide_coverage.v1
    steward: theorycloud-docs
    recorded: "2026-12-24"
    source: "a fixture record"
    rows:
      - topic: "sample-task"
        page: "guide/sample-task.md"
        covers: "What the sample page records"
    deferred:
      - topic: "Conspiring"
        reason: "Deferred, and recorded as deferred rather than left out"
    """
)


class TestGuideCoverage(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        (self.root / "docs").mkdir()
        contract = (REPO_ROOT / "docs" / "_contract.yaml").read_text(encoding="utf-8")
        (self.root / "docs" / "_contract.yaml").write_text(
            contract.replace('  - "guide/index.md"\n', '  - "guide/index.md"\n  - "guide/sample-task.md"\n'),
            encoding="utf-8",
        )
        (self.root / "docs" / "guide-coverage.yaml").write_text(RECORD, encoding="utf-8")
        (self.root / "guide").mkdir()
        (self.root / "guide" / "sample-task.md").write_text(
            PAGE.format(task_id="sample-task"), encoding="utf-8"
        )

    def write_record(self, text: str) -> None:
        (self.root / "docs" / "guide-coverage.yaml").write_text(text, encoding="utf-8")

    # --- the positive case ----------------------------------------------------------------

    def test_a_mapped_page_passes(self) -> None:
        problems, summary = coverage.check(self.root)
        self.assertEqual([], problems)
        self.assertEqual(1, summary["rows"])
        self.assertEqual(1, summary["pages"])

    def test_the_repository_record_covers_every_guide_page(self) -> None:
        problems, summary = coverage.check(REPO_ROOT)
        self.assertEqual([], problems)
        self.assertGreaterEqual(summary["rows"], 5)
        self.assertEqual(summary["pages"], summary["rows"])
        self.assertGreaterEqual(summary["deferred"], 1)

    def test_the_lint_reads_at_least_as_many_pages_as_the_contract_names(self) -> None:
        """The lint cannot pass on an empty guide while the contract names pages."""
        contract = load_module("scripts/docs/yamlish.py").load(
            REPO_ROOT / "docs" / "_contract.yaml"
        )
        named = [entry for entry in contract["fixed_ingestible"] if entry.startswith("guide/")]
        pages = linter.task_pages(REPO_ROOT / "guide")
        self.assertGreaterEqual(len(pages), len(named))
        self.assertGreaterEqual(len(pages), 5)

    # --- the negative cases ---------------------------------------------------------------

    def test_negative_a_row_with_no_page_fails(self) -> None:
        self.write_record(RECORD.replace("guide/sample-task.md", "guide/a-page-that-is-not-there.md"))
        problems, _ = coverage.check(self.root)
        self.assertTrue(any("is not a page under the guide root" in p for p in problems), problems)

    def test_negative_a_page_with_no_row_fails(self) -> None:
        (self.root / "guide" / "unmapped-task.md").write_text(
            PAGE.format(task_id="unmapped-task"), encoding="utf-8"
        )
        problems, _ = coverage.check(self.root)
        self.assertTrue(
            any("unmapped-task.md: a guide page with no row" in p for p in problems), problems
        )

    def test_negative_a_page_missing_from_the_ingestible_set_fails(self) -> None:
        contract = (REPO_ROOT / "docs" / "_contract.yaml").read_text(encoding="utf-8")
        (self.root / "docs" / "_contract.yaml").write_text(
            contract.replace('  - "guide/sample-task.md"\n', ""), encoding="utf-8"
        )
        problems, _ = coverage.check(self.root)
        self.assertTrue(any("fixed_ingestible" in p for p in problems), problems)

    def test_negative_a_topic_recorded_twice_fails(self) -> None:
        (self.root / "guide" / "second-task.md").write_text(
            PAGE.format(task_id="second-task"), encoding="utf-8"
        )
        contract = (self.root / "docs" / "_contract.yaml").read_text(encoding="utf-8")
        (self.root / "docs" / "_contract.yaml").write_text(
            contract.replace('  - "guide/index.md"\n', '  - "guide/index.md"\n  - "guide/second-task.md"\n'),
            encoding="utf-8",
        )
        self.write_record(
            RECORD.replace(
                "  - topic: \"sample-task\"\n",
                "  - topic: \"sample-task\"\n    page: \"guide/second-task.md\"\n"
                "    covers: \"A second page under the same topic\"\n"
                "  - topic: \"sample-task\"\n",
            )
        )
        problems, _ = coverage.check(self.root)
        self.assertTrue(any("the topic is recorded twice" in p for p in problems), problems)

    def test_negative_a_row_that_says_nothing_about_its_page_fails(self) -> None:
        self.write_record(RECORD.replace('    covers: "What the sample page records"\n', ""))
        problems, _ = coverage.check(self.root)
        self.assertTrue(any("says nothing about what the page covers" in p for p in problems), problems)

    def test_negative_a_deferred_entry_without_a_reason_fails(self) -> None:
        self.write_record(
            RECORD.replace(
                '  - topic: "Conspiring"\n'
                '    reason: "Deferred, and recorded as deferred rather than left out"\n',
                '  - topic: "Conspiring"\n',
            )
        )
        problems, _ = coverage.check(self.root)
        self.assertTrue(any("gives no reason" in p for p in problems), problems)

    def test_negative_a_task_id_that_does_not_match_the_file_name_fails(self) -> None:
        (self.root / "guide" / "sample-task.md").write_text(
            PAGE.format(task_id="something-else"), encoding="utf-8"
        )
        problems, _ = coverage.check(self.root)
        self.assertTrue(any("declares task_id" in p for p in problems), problems)

    def test_negative_a_record_with_no_rows_fails(self) -> None:
        self.write_record(
            RECORD.split("rows:")[0] + "rows: []\n"
        )
        problems, _ = coverage.check(self.root)
        self.assertTrue(any("carries no rows" in p for p in problems), problems)

    def test_negative_a_missing_record_fails(self) -> None:
        (self.root / "docs" / "guide-coverage.yaml").unlink()
        with self.assertRaises(SystemExit) as caught:
            coverage.check(self.root)
        self.assertIn("the coverage record is missing", str(caught.exception))


class TestTheEnumerationIsCovered(unittest.TestCase):
    """The tasks this milestone enumerates, held to the record and to the guide.

    The bidirectional check holds the record to the guide; neither of them holds the record to
    the enumeration. A topic that left the guide together with its row would pass that check
    as a smaller guide, so the enumerated tasks are named in the checker and read against the
    record, and each row they answer still has to name a page that exists.
    """

    def record(self) -> dict:
        return copy.deepcopy(coverage.load_record(REPO_ROOT))

    def test_the_repository_record_covers_every_enumerated_task(self) -> None:
        problems, summary = coverage.check_enumeration(coverage.load_record(REPO_ROOT))
        self.assertEqual([], problems)
        self.assertEqual(summary["enumerated"], len(coverage.ENUMERATED_TASKS))
        self.assertGreaterEqual(summary["enumerated"], 17)

    def test_every_enumerated_task_names_a_page_that_exists(self) -> None:
        record = coverage.load_record(REPO_ROOT)
        rows = {row["topic"]: row["page"] for row in record["rows"]}
        for topic in coverage.ENUMERATED_TASKS:
            self.assertIn(topic, rows)
            self.assertTrue((REPO_ROOT / rows[topic]).is_file(), rows[topic])

    def test_the_deferred_topic_is_recorded_as_deferred_and_has_no_row(self) -> None:
        record = coverage.load_record(REPO_ROOT)
        deferred = {entry["topic"] for entry in record["deferred"]}
        self.assertEqual(set(coverage.DEFERRED_TOPICS), deferred)
        rows = {row["topic"] for row in record["rows"]}
        self.assertEqual(set(), rows & deferred)

    # --- the negative cases ---------------------------------------------------------------

    def test_negative_an_enumerated_task_with_no_row_fails(self) -> None:
        record = self.record()
        record["rows"] = [row for row in record["rows"] if row["topic"] != "revocation"]
        problems, _ = coverage.check_enumeration(record)
        self.assertTrue(any("revocation" in p and "no row" in p for p in problems), problems)

    def test_negative_a_row_the_enumeration_does_not_name_fails(self) -> None:
        record = self.record()
        record["rows"].append(
            {"topic": "something-nobody-enumerated", "page": "guide/discovery.md", "covers": "A topic this milestone does not enumerate"}
        )
        problems, _ = coverage.check_enumeration(record)
        self.assertTrue(
            any("something-nobody-enumerated" in p for p in problems), problems
        )

    def test_negative_a_deferred_topic_with_no_deferred_entry_fails(self) -> None:
        record = self.record()
        record["deferred"] = []
        problems, _ = coverage.check_enumeration(record)
        self.assertTrue(any("Conspiring" in p for p in problems), problems)

    def test_negative_a_deferred_topic_that_has_a_row_fails(self) -> None:
        record = self.record()
        record["rows"].append(
            {"topic": "Conspiring", "page": "guide/discovery.md", "covers": "A task the operator deferred"}
        )
        problems, _ = coverage.check_enumeration(record)
        self.assertTrue(any("Conspiring" in p for p in problems), problems)

    def test_the_fixture_record_fails_the_enumeration_check(self) -> None:
        """A record with one invented task does not satisfy the enumeration."""
        document = load_module("scripts/docs/yamlish.py").loads(
            RECORD.replace("  - topic: \"sample-task\"", "  - topic: \"discovery\"")
        )
        problems, _ = coverage.check_enumeration(document)
        self.assertTrue(any("no row" in p for p in problems), problems)


if __name__ == "__main__":
    unittest.main()
