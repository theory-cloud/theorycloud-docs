"""The publication posture: one stage per job, each guarded to its own ref.

The controls here are the two halves of the same claim. The workflow offers a route to the lab
stage from premain and to the live stage from a push to main, and no route from any other ref or
from a pull request; the publisher refuses a stage it does not have and refuses a source prefix
that is not the registered one for the stage asked for, so a mis-set variable cannot move a
publish between stages.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.support import REPO_ROOT, copy_workflows, load_module, replace_once

posture = load_module("scripts/docs/check_workflow_posture.py")
PUBLISH_WORKFLOW = REPO_ROOT / ".github" / "workflows" / "knowledge-theory-publish.yml"
KT_PUBLISH = REPO_ROOT / "scripts" / "docs" / "kt_publish.py"

CLEAN_ENV = {
    key: value
    for key, value in os.environ.items()
    if not key.startswith(("KT_LAB_", "KT_LIVE_"))
}


def run_publisher(*arguments: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(KT_PUBLISH), *arguments],
        capture_output=True,
        text=True,
        env=CLEAN_ENV,
        cwd=str(REPO_ROOT),
        check=False,
    )


class TestPublishPosture(unittest.TestCase):
    def test_publish_workflow_triggers_the_two_publish_refs_and_no_pull_request(self) -> None:
        triggers = posture.trigger_branches(PUBLISH_WORKFLOW.read_text(encoding="utf-8"))
        self.assertEqual(["premain", "main"], triggers.get("push", []))
        self.assertNotIn("pull_request", triggers)

    def test_each_publish_job_asks_for_its_own_stage_only(self) -> None:
        text = PUBLISH_WORKFLOW.read_text(encoding="utf-8")
        blocks = posture.job_blocks(text)
        self.assertIn("--stage lab", blocks["publish-lab"])
        self.assertNotIn("--stage live", blocks["publish-lab"])
        self.assertIn("--stage live", blocks["publish-live"])
        self.assertNotIn("--stage lab", blocks["publish-live"])

    def test_no_role_address_is_written_into_a_workflow(self) -> None:
        for path in posture.workflow_files(REPO_ROOT):
            text = path.read_text(encoding="utf-8")
            self.assertNotRegex(text, r"arn:aws", f"{path.name} carries a role address")
            self.assertNotRegex(
                text,
                r"role-to-assume:\s*['\"]?arn",
                f"{path.name} carries a literal role to assume",
            )

    def test_repository_workflows_are_clean(self) -> None:
        self.assertEqual([], posture.violations(REPO_ROOT))

    # --- the negative cases ---------------------------------------------------------------

    def test_negative_a_push_to_another_branch_fails_the_check(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_workflows(Path(tmp))
            workflow = root / ".github" / "workflows" / "knowledge-theory-publish.yml"
            replace_once(workflow, "  push:\n    branches:\n      - premain",
                         "  push:\n    branches:\n      - premain\n      - staging")
            found = posture.violations(root)
            self.assertTrue(any("staging" in item for item in found), found)

    def test_negative_a_lab_job_asking_for_the_live_stage_fails_the_check(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_workflows(Path(tmp))
            workflow = root / ".github" / "workflows" / "knowledge-theory-publish.yml"
            replace_once(
                workflow,
                "python3 scripts/docs/kt_publish.py --stage lab --dry-run --site _site",
                "python3 scripts/docs/kt_publish.py --stage live --dry-run --site _site",
            )
            found = posture.violations(root)
            self.assertTrue(any("live" in item for item in found), found)

    def test_negative_a_live_variable_in_the_lab_job_fails_the_check(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_workflows(Path(tmp))
            workflow = root / ".github" / "workflows" / "knowledge-theory-publish.yml"
            replace_once(workflow, "      KT_LAB_MODULE:", "      KT_LIVE_MODULE:\n      KT_LAB_MODULE:")
            found = posture.violations(root)
            self.assertTrue(any("KT_LIVE" in item for item in found), found)

    # --- the publisher's own refusal ------------------------------------------------------

    def test_publisher_refuses_a_stage_it_does_not_have(self) -> None:
        completed = run_publisher("--stage", "bogus")
        self.assertEqual(2, completed.returncode, completed.stdout + completed.stderr)
        self.assertIn("--stage", completed.stderr)

    def test_publisher_reports_the_lab_registration_as_a_named_blocker(self) -> None:
        with tempfile.TemporaryDirectory() as site:
            completed = run_publisher("--stage", "lab", "--site", site, "--dry-run")
        self.assertEqual(3, completed.returncode, completed.stdout + completed.stderr)
        self.assertIn("BLOCKED", completed.stdout)
        self.assertIn("KT_LAB_PUBLISH_ROLE_ARN", completed.stdout)
        self.assertIn("Nothing was published", completed.stdout)

    def test_publisher_reports_the_live_registration_as_a_named_blocker(self) -> None:
        with tempfile.TemporaryDirectory() as site:
            completed = run_publisher("--stage", "live", "--site", site, "--dry-run")
        self.assertEqual(3, completed.returncode, completed.stdout + completed.stderr)
        self.assertIn("BLOCKED", completed.stdout)
        self.assertIn("KT_LIVE_PUBLISH_ROLE_ARN", completed.stdout)
        self.assertNotIn("KT_LAB_", completed.stdout)
        self.assertIn("no live publish is claimed", completed.stdout)

    def test_publisher_reports_a_missing_site_as_a_defect_not_a_blocker(self) -> None:
        env = dict(CLEAN_ENV)
        for variable, value in (
            ("KT_LAB_PUBLISH_ROLE_ARN", "configured"),
            ("KT_LAB_MODULE", "configured"),
            ("KT_LAB_ENDPOINT", "configured"),
            ("KT_LAB_PUBLISH_COMMAND", "true"),
            ("KT_LAB_SOURCE_S3_PREFIX", "s3://example-bucket/theorycloud-docs/docs/"),
        ):
            env[variable] = value
        completed = subprocess.run(
            [sys.executable, str(KT_PUBLISH), "--stage", "lab", "--site", "/nonexistent-site"],
            capture_output=True,
            text=True,
            env=env,
            cwd=str(REPO_ROOT),
            check=False,
        )
        self.assertEqual(3, completed.returncode)
        self.assertIn("built site", completed.stdout)

    def test_publish_workflow_takes_the_source_prefix_from_a_repository_variable(self) -> None:
        text = PUBLISH_WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("KT_LAB_SOURCE_S3_PREFIX: ${{ vars.KT_LAB_SOURCE_S3_PREFIX }}", text)
        self.assertNotRegex(text, r"s3://[A-Za-z0-9]")

    def test_publish_workflow_stages_the_bundle_before_it_publishes(self) -> None:
        text = PUBLISH_WORKFLOW.read_text(encoding="utf-8")
        staged = text.index("scripts/docs/build_kt_bundle.py")
        checked = text.index("scripts/docs/check_kt_coverage.py")
        published = text.index("--stage lab --site _site")
        self.assertLess(staged, checked)
        self.assertLess(checked, published)

    def test_publish_workflow_names_a_live_token_only_inside_the_live_job(self) -> None:
        text = PUBLISH_WORKFLOW.read_text(encoding="utf-8")
        blocks = posture.job_blocks(text)
        preamble = blocks["<workflow>"]
        for pattern in posture.LIVE_TOKENS:
            self.assertIsNone(pattern.search(preamble), pattern.pattern)
            self.assertIsNone(pattern.search(blocks["publish-lab"]), pattern.pattern)
        for pattern in posture.LAB_TOKENS:
            self.assertIsNone(pattern.search(blocks["publish-live"]), pattern.pattern)
        self.assertNotIn("refs/heads/main", preamble)
        self.assertNotIn("refs/heads/main", blocks["publish-lab"])
        self.assertIn("refs/heads/main", posture.job_if(blocks["publish-live"]))


if __name__ == "__main__":
    unittest.main()
