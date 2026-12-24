"""The Pages posture: no deploy path for any ref other than main, and no workflow enables Pages.

Every case below is a control with its own negative: the last five tests take the repository's
own workflows, remove or add exactly one thing, and require the check to fail. A check that
only ever passes is not a control.
"""

from __future__ import annotations

import re
import tempfile
import unittest
from pathlib import Path

from tests.support import REPO_ROOT, copy_workflows, load_module, replace_once

posture = load_module("scripts/docs/check_workflow_posture.py")
PAGES_WORKFLOW = REPO_ROOT / ".github" / "workflows" / "pages.yml"

STEP_ITEM = re.compile(r"^(?P<indent>[ \t]*)-[ \t]+\S")
CONFIGURE_PAGES_USE = "uses: actions/configure-pages@"


def configure_pages_step(text: str) -> tuple[str, str]:
    """The configure-pages step as written, and the same step with its inputs cut.

    The step is located by the shape it has — the ``- `` list item that carries the
    ``uses: actions/configure-pages@`` line — and that ``uses:`` line is carried across
    verbatim, so the ref the action is pinned to is never written into this test. A literal
    block would fail the moment the action's release tag or commit SHA moves, which is a
    property of the pin and not of the guard under test.
    """
    lines = text.splitlines(keepends=True)
    uses_lines = [
        index for index, line in enumerate(lines) if line.strip().startswith(CONFIGURE_PAGES_USE)
    ]
    if len(uses_lines) != 1:
        raise AssertionError(f"expected exactly one configure-pages step, found {len(uses_lines)}")
    uses = uses_lines[0]
    start = uses
    while start >= 0 and not STEP_ITEM.match(lines[start]):
        start -= 1
    if start < 0:
        raise AssertionError("the configure-pages step carries no `- ` list item")
    indent = len(STEP_ITEM.match(lines[start]).group("indent"))
    end = uses + 1
    while end < len(lines):
        line = lines[end]
        if line.strip() and len(line) - len(line.lstrip(" \t")) <= indent:
            break
        end += 1
    while end > uses + 1 and not lines[end - 1].strip():
        end -= 1
    return "".join(lines[start:end]), "".join(lines[start : uses + 1])


def pinned_reference(action: str) -> str:
    """The ``uses:`` value this repository pins one action to, read from its own workflows.

    A fixture that names an action uses the repository's own pin, so no control here teaches a
    tag reference the pinning control refuses.
    """
    for path in posture.workflow_files(REPO_ROOT):
        match = re.search(rf"uses: ({re.escape(action)}@\S+)", path.read_text(encoding="utf-8"))
        if match:
            return match.group(1)
    raise AssertionError(f"no workflow in this repository pins {action}")


class TestPagesPosture(unittest.TestCase):
    def test_repository_workflows_are_clean(self) -> None:
        self.assertEqual([], posture.violations(REPO_ROOT))

    def test_deploy_job_is_guarded_by_main(self) -> None:
        blocks = posture.job_blocks(PAGES_WORKFLOW.read_text(encoding="utf-8"))
        self.assertIn("deploy", blocks)
        self.assertIn("refs/heads/main", posture.job_if(blocks["deploy"]))
        self.assertIn("PAGES_DEPLOY_ENABLED", posture.job_if(blocks["deploy"]))
        self.assertNotIn("deploy-pages", blocks["build"])

    def test_no_workflow_enables_pages(self) -> None:
        for path in posture.workflow_files(REPO_ROOT):
            text = path.read_text(encoding="utf-8")
            self.assertNotRegex(text, r"enablement\s*:\s*true", f"{path.name} would enable Pages")

    def test_configure_pages_step_carries_the_explicit_false(self) -> None:
        """Posture pins enablement: false explicitly rather than relying on action defaults."""
        text = PAGES_WORKFLOW.read_text(encoding="utf-8")
        steps = [step for step in posture.step_blocks(text) if "configure-pages" in step]
        self.assertEqual(1, len(steps), steps)
        self.assertIsNotNone(re.search(r"^\s*with:\s*$", steps[0], re.M), "the step must pass inputs")
        self.assertIsNotNone(re.search(r"^\s*enablement:\s*false\s*$", steps[0], re.M), steps[0])

    # --- negative cases: each mutation must make the check fail ---------------------------

    def test_negative_deploy_from_a_pull_request_fails_the_check(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_workflows(Path(tmp))
            workflow = root / ".github" / "workflows" / "pages.yml"
            replace_once(
                workflow,
                "    if: github.event_name == 'push' && github.ref == 'refs/heads/main' && vars.PAGES_DEPLOY_ENABLED == 'true'",
                "    if: github.event_name == 'pull_request'",
            )
            found = posture.violations(root)
            self.assertTrue(found, "removing the main guard must fail the posture check")
            self.assertTrue(any("refs/heads/main" in item for item in found), found)

    def test_negative_enablement_true_fails_the_check(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_workflows(Path(tmp))
            workflow = root / ".github" / "workflows" / "pages.yml"
            replace_once(
                workflow,
                "          enablement: false",
                "          enablement: true",
            )
            found = posture.violations(root)
            self.assertTrue(found, "enablement: true must fail the posture check")
            self.assertTrue(any("enablement" in item for item in found), found)

    def test_negative_missing_enablement_fails_the_check(self) -> None:
        """Posture requires an explicit enablement: false pin on every configure-pages step, never reliance on defaults."""
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_workflows(Path(tmp))
            workflow = root / ".github" / "workflows" / "pages.yml"
            block, stripped = configure_pages_step(workflow.read_text(encoding="utf-8"))
            self.assertIn("enablement: false", block, "the guard under test must be in the step")
            self.assertNotIn("enablement", stripped, "the mutation must remove the input")
            replace_once(workflow, block, stripped)
            found = posture.violations(root)
            self.assertTrue(found, "a configure-pages step with no enablement must fail")
            self.assertTrue(
                any("without an explicit 'enablement: false'" in item for item in found), found
            )

    def test_negative_second_deploy_path_fails_the_check(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_workflows(Path(tmp))
            extra = root / ".github" / "workflows" / "second-deploy.yml"
            extra.write_text(
                "name: Second deploy\n"
                "on:\n"
                "  pull_request:\n"
                "jobs:\n"
                "  publish:\n"
                "    name: Second Pages deploy\n"
                "    runs-on: ubuntu-latest\n"
                "    steps:\n"
                f"      - uses: {pinned_reference('actions/deploy-pages')}\n",
                encoding="utf-8",
            )
            found = posture.violations(root)
            self.assertTrue(found, "a second deploy path must fail the posture check")
            self.assertTrue(any("exactly one Pages deploy job" in item for item in found), found)

    def test_negative_gh_pages_branch_push_fails_the_check(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_workflows(Path(tmp))
            extra = root / ".github" / "workflows" / "push-branch.yml"
            extra.write_text(
                "name: Publish branch\n"
                "on:\n"
                "  pull_request:\n"
                "jobs:\n"
                "  mirror:\n"
                "    name: Mirror to a branch\n"
                "    runs-on: ubuntu-latest\n"
                "    steps:\n"
                "      - run: git push origin HEAD:gh-pages --force\n",
                encoding="utf-8",
            )
            found = posture.violations(root)
            self.assertTrue(found, "a gh-pages push must fail the posture check")
            self.assertTrue(any("gh-pages" in item for item in found), found)


if __name__ == "__main__":
    unittest.main()
