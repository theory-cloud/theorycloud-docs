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
        """The action's enablement input defaults to true, so the false has to be written."""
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
        """A step that says nothing is not safe: the action's default is to enable Pages."""
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_workflows(Path(tmp))
            workflow = root / ".github" / "workflows" / "pages.yml"
            replace_once(
                workflow,
                "        uses: actions/configure-pages@v5\n"
                "        with:\n"
                "          # The action's `enablement` input defaults to true and would create the Pages site\n"
                "          # on a Pages-disabled repository. The explicit false is the guard.\n"
                "          enablement: false\n",
                "        uses: actions/configure-pages@v5\n",
            )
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
                "      - uses: actions/deploy-pages@v4\n",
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
