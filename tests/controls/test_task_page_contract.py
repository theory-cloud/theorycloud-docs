"""The task-page contract, with a negative case for every rule the linter enforces.

The repository's own `guide/` is empty in this stage, so the pages under test are built in a
temporary directory. Each one is the same valid page with exactly one thing broken: a page
that cannot state its evidence class, its observable result or what it does not prove does not
ship.
"""

from __future__ import annotations

import shutil
import tempfile
import textwrap
import unittest
from pathlib import Path

from tests.support import REPO_ROOT, load_module

linter = load_module("scripts/docs/lint_task_pages.py")

VALID_PAGE = textwrap.dedent(
    """\
    ---
    task_id: "sample-task"
    audience: "A developer evaluating the platform without an account"
    eligibility: "none: the page needs no account and no prior task"
    prerequisites: "A workstation with a shell"
    effects: "Nothing changes for the reader or for anyone else"
    cost: "unknown: no price is listed for this stage"
    time: "unknown: not measured yet"
    steps:
      - action: "Copy the fixture into a new directory"
      - action: "Run the check and read the first line of output"
    host_variants:
      - "No host-specific step: the procedure is plain shell"
    observable_result: "The check prints one ranking line for each of the two fixtures"
    does_not_prove:
      - "That the platform does anything with the fixture"
    safe_retry: "Repeatable: the step writes nothing outside the new directory"
    undo: "Delete the directory"
    return: "Return to the guide index"
    help_route: "No support route is published yet; the operator owns that route"
    owner: "theorycloud-docs"
    versions: "Pinned heads as recorded in docs/freshness/sources.json"
    evidence_class: "local"
    last_verified: "2026-12-21"
    review_date: "2099-12-31"
    ---

    The body of the page.
    """
)


class TestTaskPageContract(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        (self.root / "docs").mkdir()
        shutil.copy(REPO_ROOT / "docs" / "_contract.yaml", self.root / "docs" / "_contract.yaml")

    def write_page(self, text: str, name: str = "sample-task.md") -> None:
        guide = self.root / "guide"
        guide.mkdir(exist_ok=True)
        (guide / name).write_text(text, encoding="utf-8")

    def test_repository_guide_is_clean(self) -> None:
        self.assertEqual([], linter.lint(REPO_ROOT))

    def test_a_valid_page_passes(self) -> None:
        self.write_page(VALID_PAGE)
        self.assertEqual([], linter.lint(self.root))

    def test_negative_missing_field_fails(self) -> None:
        broken = VALID_PAGE.replace(
            'does_not_prove:\n  - "That the platform does anything with the fixture"\n', ""
        )
        self.assertNotEqual(broken, VALID_PAGE, "the mutation must change the page")
        self.write_page(broken)
        problems = linter.lint(self.root)
        self.assertTrue(any("does_not_prove" in p for p in problems), problems)

    def test_negative_unknown_evidence_class_fails(self) -> None:
        self.write_page(VALID_PAGE.replace('evidence_class: "local"', 'evidence_class: "available"'))
        problems = linter.lint(self.root)
        self.assertTrue(any("evidence_class" in p for p in problems), problems)

    def test_negative_expired_review_date_fails(self) -> None:
        self.write_page(VALID_PAGE.replace('review_date: "2099-12-31"', 'review_date: "2020-01-01"'))
        problems = linter.lint(self.root)
        self.assertTrue(any("review_date" in p for p in problems), problems)

    def test_negative_two_actions_in_one_step_fails(self) -> None:
        self.write_page(
            VALID_PAGE.replace(
                '  - action: "Copy the fixture into a new directory"',
                '  - action: "Copy the fixture into a new directory"\n'
                '    link: "/guide/sample-task"\n'
                '    command: "cp fixture.csv example/"',
            )
        )
        problems = linter.lint(self.root)
        self.assertTrue(any("one step carries one action" in p for p in problems), problems)

    def test_negative_disabled_control_fails(self) -> None:
        self.write_page(
            VALID_PAGE.replace(
                '  - action: "Run the check and read the first line of output"',
                '  - action: "Run the check and read the first line of output"\n'
                '    disabled: true',
            )
        )
        problems = linter.lint(self.root)
        self.assertTrue(any("disabled control" in p for p in problems), problems)

    def test_negative_task_id_mismatch_fails(self) -> None:
        self.write_page(VALID_PAGE, name="another-name.md")
        problems = linter.lint(self.root)
        self.assertTrue(any("task_id" in p for p in problems), problems)

    def test_negative_missing_front_matter_fails(self) -> None:
        self.write_page("# A page with no contract fields\n")
        problems = linter.lint(self.root)
        self.assertTrue(any("no front matter" in p for p in problems), problems)


if __name__ == "__main__":
    unittest.main()
