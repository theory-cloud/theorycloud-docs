"""The task-page contract, with a negative case for every rule the linter enforces.

The pages under test are built in a temporary directory. Each one is the same valid page with
exactly one thing broken: a page that cannot state its evidence class, its observable result
or what it does not prove does not ship.

The twenty contract fields are covered one at a time, not by example: removing any single
field from a page that otherwise conforms has to fail the lint with that field's name in the
message, so a field the linter stops enforcing is a red suite rather than a quiet gap.

The template is the other half. `guide/_templates/task-page.md` is the page to copy, and the
suite holds it to the linter: same field list, and never treated as a page — a broken file
under a private path is contract material the scope check owns, not a page the lint reads.
"""

from __future__ import annotations

import re
import shutil
import tempfile
import textwrap
import unittest
from pathlib import Path

from tests.support import REPO_ROOT, load_module

linter = load_module("scripts/docs/lint_task_pages.py")
yamlish = load_module("scripts/docs/yamlish.py")

TEMPLATE = REPO_ROOT / "guide" / "_templates" / "task-page.md"


def without_field(text: str, field: str) -> str:
    """The page with one front-matter field removed, and nothing else touched.

    A field is its own top-level line and every following indented line belongs to it: the
    `steps:` list and the `host_variants:` list are dropped with their key.
    """
    out: list[str] = []
    dropping = False
    for line in text.splitlines(keepends=True):
        if dropping:
            if line.startswith((" ", "\t")):
                continue
            dropping = False
        if re.match(rf"^{re.escape(field)}:", line):
            dropping = True
            continue
        out.append(line)
    return "".join(out)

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

    # --- one negative case per contract field ---------------------------------------------

    def test_negative_removing_each_contract_field_fails_naming_that_field(self) -> None:
        for field in linter.REQUIRED_FIELDS:
            with self.subTest(field=field):
                broken = without_field(VALID_PAGE, field)
                self.assertNotEqual(broken, VALID_PAGE, f"the mutation must remove {field}")
                self.write_page(broken)
                problems = linter.lint(self.root)
                self.assertTrue(
                    any(f"missing required field {field!r}" in problem for problem in problems),
                    f"{field}: {problems}",
                )

    def test_the_field_list_is_the_twenty_the_contract_states(self) -> None:
        self.assertEqual(20, len(linter.REQUIRED_FIELDS))
        self.assertEqual(20, len(set(linter.REQUIRED_FIELDS)))


class TestTaskPageTemplate(unittest.TestCase):
    def test_the_template_states_every_contract_field(self) -> None:
        block = linter.front_matter(TEMPLATE.read_text(encoding="utf-8"))
        self.assertIsNotNone(block, "the template carries front matter")
        fields = yamlish.loads(block)
        self.assertEqual(sorted(linter.REQUIRED_FIELDS), sorted(fields))

    def test_copying_the_template_reads_as_a_page_with_no_missing_field(self) -> None:
        """The template is inside the front-matter subset the linter reads, field for field.

        Copying it unchanged is not a finished page — the placeholders are not a page's values,
        and the linter says the two date fields are not dates — but it reports no missing
        field and no syntax it cannot read, so a steward who fills the placeholders starts
        from a page that is structurally right.
        """
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "docs").mkdir()
            shutil.copy(REPO_ROOT / "docs" / "_contract.yaml", root / "docs" / "_contract.yaml")
            (root / "guide").mkdir()
            (root / "guide" / "task-page.md").write_text(
                TEMPLATE.read_text(encoding="utf-8"), encoding="utf-8"
            )
            problems = linter.lint(root)
        self.assertTrue(problems, "the placeholders are not a finished page")
        self.assertFalse(
            [problem for problem in problems if "missing required field" in problem], problems
        )
        self.assertFalse(
            [problem for problem in problems if "supported subset" in problem], problems
        )
        self.assertTrue(
            [problem for problem in problems if "last_verified" in problem], problems
        )

    def test_the_template_is_contract_material_and_not_a_page(self) -> None:
        self.assertEqual([], linter.lint(REPO_ROOT))
        guide_root = REPO_ROOT / "guide"
        pages = [path.relative_to(guide_root).as_posix() for path in linter.task_pages(guide_root)]
        private = [
            path.relative_to(guide_root).as_posix() for path in linter.private_paths(guide_root)
        ]
        self.assertIn("_templates/task-page.md", private)
        self.assertNotIn("_templates/task-page.md", pages)

    def test_negative_a_broken_template_is_not_linted_as_a_page(self) -> None:
        """A private path is not a page: the scope contract, not this lint, owns it."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "docs").mkdir()
            shutil.copy(
                REPO_ROOT / "docs" / "_contract.yaml", root / "docs" / "_contract.yaml"
            )
            private = root / "guide" / "_templates"
            private.mkdir(parents=True)
            (private / "task-page.md").write_text("# no front matter at all\n", encoding="utf-8")
            self.assertEqual([], linter.lint(root))

    def test_negative_a_broken_page_beside_the_template_still_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "docs").mkdir()
            shutil.copy(
                REPO_ROOT / "docs" / "_contract.yaml", root / "docs" / "_contract.yaml"
            )
            (root / "guide" / "_templates").mkdir(parents=True)
            (root / "guide" / "_templates" / "task-page.md").write_text(
                TEMPLATE.read_text(encoding="utf-8"), encoding="utf-8"
            )
            (root / "guide" / "sample-task.md").write_text(
                without_field(VALID_PAGE, "evidence_class"), encoding="utf-8"
            )
            problems = linter.lint(root)
            self.assertTrue(any("evidence_class" in problem for problem in problems), problems)


if __name__ == "__main__":
    unittest.main()
