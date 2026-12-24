"""Every action reference is pinned to the commit its release names, not to a moving ref.

An action reference is a supply-chain edge. ``uses: actions/checkout@v7`` resolves the tag when
the job runs, and a tag can be moved; ``uses: actions/checkout@<40 hex>`` names one tree for
good. This control reads every ``uses:`` line the repository's workflows and composite actions
carry and requires the reference to be a full 40-character lowercase commit SHA, optionally
followed by the release comment that names the version the commit is
(``# v7.0.1``) — the form Dependabot maintains and code scanning reads as pinned.

What the scan refuses, exactly: a reference whose part after ``@`` is not 40 lowercase hex
characters. That covers a release tag (``@v7``), a branch (``@main``), a shortened SHA and an
empty ref. A reference to a local action (``./...``) and a container reference
(``docker://...``) are not tag references to a repository action and are not judged here.

The negative cases mutate a copy of the workflows in a temporary directory and require the
scan to catch a tag, a branch and a shortened SHA: a check that only ever passes is not a
control.
"""

from __future__ import annotations

import re
import tempfile
import unittest
from pathlib import Path

from tests.support import REPO_ROOT, copy_workflows

USES_LINE = re.compile(r"^[ \t]*(?:-[ \t]+)?uses:[ \t]*(?P<reference>[^#\s]+)[ \t]*(?:#.*)?$")
PINNED = re.compile(r"^[0-9a-f]{40}$")
NOT_A_REPOSITORY_ACTION = ("./", "docker://")


def reference_files(root: Path) -> list[Path]:
    """The files that can carry a ``uses:`` reference: workflows and composite actions."""
    files: list[Path] = []
    workflows = root / ".github" / "workflows"
    if workflows.is_dir():
        files.extend(sorted([*workflows.glob("*.yml"), *workflows.glob("*.yaml")]))
    actions = root / ".github" / "actions"
    if actions.is_dir():
        files.extend(
            sorted(
                [
                    *actions.glob("*/action.yml"),
                    *actions.glob("*/action.yaml"),
                    *actions.glob("*/*/action.yml"),
                    *actions.glob("*/*/action.yaml"),
                ]
            )
        )
    return files


def action_references(text: str) -> list[tuple[int, str]]:
    """Every ``uses:`` reference in one file, with the line number it sits on."""
    found: list[tuple[int, str]] = []
    for number, line in enumerate(text.splitlines(), start=1):
        if line.lstrip().startswith("#"):
            continue
        match = USES_LINE.match(line)
        if match:
            found.append((number, match.group("reference")))
    return found


def unpinned_references(root: Path) -> list[str]:
    """Every reference in the repository's workflows that is not a full commit SHA."""
    found: list[str] = []
    for path in reference_files(root):
        text = path.read_text(encoding="utf-8")
        for number, reference in action_references(text):
            if reference.startswith(NOT_A_REPOSITORY_ACTION):
                continue
            _, at, ref = reference.partition("@")
            if at and PINNED.match(ref):
                continue
            where = path.relative_to(root)
            found.append(f"{where}:{number}: '{reference}' is not pinned to a 40-character commit SHA")
    return found


def _that_carries_a_reference(path: Path) -> tuple[int, str]:
    """The line number and reference of the first ``uses:`` line in a file."""
    for number, reference in action_references(path.read_text(encoding="utf-8")):
        return number, reference
    raise AssertionError(f"no `uses:` reference to mutate in {path.name}")


def _replace_first_reference(path: Path, reference: str) -> None:
    """Rewrite the first ``uses:`` reference in a file, leaving the rest of it alone."""
    number, current = _that_carries_a_reference(path)
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    line = lines[number - 1]
    rewritten = line.replace(f"uses: {current}", f"uses: {reference}", 1)
    if rewritten == line:  # pragma: no cover - the reference came from this very line
        raise AssertionError(f"could not rewrite {current!r} on {path.name}:{number}")
    lines[number - 1] = rewritten
    path.write_text("".join(lines), encoding="utf-8")


class TestActionPins(unittest.TestCase):
    def test_every_reference_is_pinned_to_a_commit_sha(self) -> None:
        self.assertEqual([], unpinned_references(REPO_ROOT))

    def test_the_scan_reads_every_workflow(self) -> None:
        """A scan that reads nothing passes for the wrong reason, so the reading is asserted."""
        workflows = sorted((REPO_ROOT / ".github" / "workflows").glob("*.y*ml"))
        self.assertTrue(workflows, "no workflow files found")
        self.assertEqual([], [path for path in workflows if path not in reference_files(REPO_ROOT)])
        for path in workflows:
            references = action_references(path.read_text(encoding="utf-8"))
            self.assertTrue(references, f"{path.name} carries no action reference to pin")
        self.assertGreaterEqual(
            sum(len(action_references(path.read_text(encoding="utf-8"))) for path in workflows),
            14,
            "the scan sees fewer references than the workflows carry",
        )

    def test_a_pinned_reference_may_carry_its_release_comment(self) -> None:
        line = "      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1\n"
        self.assertEqual(
            [(1, "actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1")],
            action_references(line),
        )

    # --- negative cases: each mutation must make the scan fail -----------------------------

    def _unpinned_after_mutation(self, reference: str) -> list[str]:
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_workflows(Path(tmp))
            workflow = root / ".github" / "workflows" / "governance.yml"
            _replace_first_reference(workflow, reference)
            return unpinned_references(root)

    def test_negative_a_tag_reference_fails_the_check(self) -> None:
        found = self._unpinned_after_mutation("actions/checkout@v7")
        self.assertTrue(found, "a release tag must fail the pinning check")
        self.assertTrue(any("governance.yml" in item for item in found), found)
        self.assertTrue(any("actions/checkout@v7" in item for item in found), found)

    def test_negative_a_branch_reference_fails_the_check(self) -> None:
        found = self._unpinned_after_mutation("actions/checkout@main")
        self.assertTrue(found, "a branch reference must fail the pinning check")

    def test_negative_a_shortened_sha_fails_the_check(self) -> None:
        found = self._unpinned_after_mutation("actions/checkout@3d3c42e")
        self.assertTrue(found, "a shortened commit SHA must fail the pinning check")

    def test_negative_a_reference_with_no_ref_fails_the_check(self) -> None:
        found = self._unpinned_after_mutation("actions/checkout")
        self.assertTrue(found, "a reference with no ref at all must fail the pinning check")


if __name__ == "__main__":
    unittest.main()
