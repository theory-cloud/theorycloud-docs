"""The remaining pipeline checks, each with a negative case.

Contract scope: an unclassified path and an overlap both fail.
Link and root path: a broken reference, a directory without an index page and a reference that
climbs out of the site root all fail.
Install markers: a tracked materialized surface and a marker that disagrees with the profile
both fail.
Materialized surfaces: every one is out of scope, so a local build cannot carry `GEMINI.md`
into the built site; dropping one from the contract is named.
"""

from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from tests.support import REPO_ROOT, load_module

scope = load_module("scripts/docs/check_contract_scope.py")
links = load_module("scripts/docs/check_links.py")
markers = load_module("scripts/docs/check_install_markers.py")
scan = load_module("scripts/docs/scan_forbidden.py")
yamlish = load_module("scripts/docs/yamlish.py")

CONTRACT = """\
schema: theorycloud_docs_contract.v1
contract_version: 1
fixed_ingestible:
  - "README.md"
fixed_contract_only:
  - "AGENTS.md"
sanctioned_optional_ingestible:
  - "guide/**"
generated_outputs: []
out_of_scope:
  - "AGENTS.md"
  - "scripts"
"""


def git(root: Path, *arguments: str) -> None:
    subprocess.run(["git", *arguments], cwd=str(root), check=True, capture_output=True)


def init_repo(root: Path, files: dict[str, str]) -> None:
    git(root, "init", "-q")
    for relative, content in files.items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    git(root, "add", "-A")


class TestContractScope(unittest.TestCase):
    def test_repository_is_classified(self) -> None:
        problems, _ = scope.check(REPO_ROOT)
        self.assertEqual([], problems)

    def test_negative_an_unclassified_path_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            init_repo(
                root,
                {
                    "docs/_contract.yaml": CONTRACT,
                    "README.md": "# Readme\n",
                    "AGENTS.md": "# Agents\n",
                    "notes.md": "a note nobody classified\n",
                },
            )
            problems, _ = scope.check(root)
            self.assertTrue(any("no class" in problem for problem in problems), problems)

    def test_negative_an_entry_named_and_absent_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            init_repo(root, {"docs/_contract.yaml": CONTRACT, "README.md": "# Readme\n"})
            problems, _ = scope.check(root)
            self.assertTrue(any("AGENTS.md" in problem for problem in problems), problems)

    def scaffolded_contract(self, extra_out_of_scope: str = "") -> str:
        """The fixture contract with a site_scaffolding class, optionally excluding it too."""
        lines = CONTRACT.splitlines()
        for index, line in enumerate(lines):
            if line.strip() == "out_of_scope:":
                insert = index + 1
                break
        lines.insert(insert, '  - "docs/_contract.yaml"')
        if extra_out_of_scope:
            lines.insert(insert, f'  - "{extra_out_of_scope}"')
        text = "\n".join(lines) + "\n"
        return text.replace(
            "sanctioned_optional_ingestible:",
            'site_scaffolding:\n  - "_layouts"\n  - "assets"\nsanctioned_optional_ingestible:',
        )

    def test_scaffolding_paths_are_classified_and_counted(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            init_repo(
                root,
                {
                    "docs/_contract.yaml": self.scaffolded_contract(),
                    "README.md": "# Readme\n",
                    "AGENTS.md": "# Agents\n",
                    "_layouts/default.html": "<html></html>\n",
                    "assets/css/site.css": "body {}\n",
                },
            )
            problems, summary = scope.check(root)
            self.assertEqual([], problems)
            self.assertEqual(2, summary["counts"]["scaffolding"])

    def test_negative_a_scaffolding_entry_named_and_absent_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            init_repo(
                root,
                {
                    "docs/_contract.yaml": self.scaffolded_contract(),
                    "README.md": "# Readme\n",
                    "AGENTS.md": "# Agents\n",
                },
            )
            problems, _ = scope.check(root)
            self.assertTrue(
                any("_layouts" in problem and "not present" in problem for problem in problems),
                problems,
            )

    def test_negative_scaffolding_also_excluded_from_the_build_fails(self) -> None:
        """A file the build needs cannot also be a file the build excludes."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            init_repo(
                root,
                {
                    "docs/_contract.yaml": self.scaffolded_contract(extra_out_of_scope="_layouts"),
                    "README.md": "# Readme\n",
                    "AGENTS.md": "# Agents\n",
                    "_layouts/default.html": "<html></html>\n",
                    "assets/css/site.css": "body {}\n",
                },
            )
            problems, _ = scope.check(root)
            self.assertTrue(
                any("excluded from the build by out_of_scope" in problem for problem in problems),
                problems,
            )


class TestLinks(unittest.TestCase):
    def run_check(self, files: dict[str, str]) -> int:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for relative, content in files.items():
                path = root / "_site" / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content, encoding="utf-8")
            return links.main(["_site", "--root", str(root)])

    def test_a_resolving_site_passes(self) -> None:
        code = self.run_check(
            {
                "index.html": '<a href="/docs/">docs</a> <a href="https://example.test/x">out</a>',
                "docs/index.html": '<a href="../index.html">home</a> <a href="#top">top</a>',
            }
        )
        self.assertEqual(0, code)

    def test_negative_a_broken_reference_fails(self) -> None:
        self.assertEqual(1, self.run_check({"index.html": '<a href="/guide/missing">x</a>'}))

    def test_negative_a_directory_without_an_index_fails(self) -> None:
        self.assertEqual(
            1, self.run_check({"index.html": '<a href="/empty/">x</a>', "empty/other.txt": "x"})
        )

    def test_negative_a_reference_that_climbs_out_fails(self) -> None:
        self.assertEqual(1, self.run_check({"index.html": '<a href="../../etc/passwd">x</a>'}))

    def test_negative_a_missing_site_is_an_error_not_a_pass(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(2, links.main(["_site", "--root", tmp]))


class TestInstallMarkers(unittest.TestCase):
    def test_repository_install_markers_agree(self) -> None:
        problems, _ = markers.check(REPO_ROOT)
        self.assertEqual([], problems)

    def test_negative_a_tracked_materialized_surface_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            init_repo(root, {".vibe/instructions.md": "materialized\n"})
            problems, _ = markers.check(root)
            self.assertTrue(any("must not be tracked" in problem for problem in problems), problems)

    def test_negative_a_tracked_kimi_code_surface_fails(self) -> None:
        """.kimi-code is one of the materialized layouts, so tracking it is the same failure."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            init_repo(root, {".kimi-code/agents/design.md": "materialized\n"})
            problems, _ = markers.check(root)
            self.assertTrue(any("must not be tracked" in problem for problem in problems), problems)

    def test_negative_a_present_kimi_code_surface_that_git_does_not_ignore_fails(self) -> None:
        """On disk and unignored: the materialized layout would reach the public repository."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            init_repo(root, {"README.md": "# Readme\n"})
            (root / ".gitignore").write_text(".vibe/\n", encoding="utf-8")
            surface = root / ".kimi-code" / "agents" / "design.md"
            surface.parent.mkdir(parents=True)
            surface.write_text("materialized\n", encoding="utf-8")
            problems, _ = markers.check(root)
            self.assertTrue(
                any(".kimi-code/" in problem and "not ignored" in problem for problem in problems),
                problems,
            )

    def test_the_repository_ignores_every_materialized_layout(self) -> None:
        """The repository's own .gitignore covers each layout the marker check walks."""
        ignored = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
        for entry in markers.IGNORED_PATHS:
            self.assertIn(entry, [line.strip() for line in ignored], entry)

    def test_negative_a_marker_with_another_profile_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".gitignore").write_text(".vibe/\n", encoding="utf-8")
            marker = root / ".vibe" / "theorymcp" / "theorycloud-docs" / "install-marker.json"
            marker.parent.mkdir(parents=True)
            marker.write_text(
                json.dumps(
                    {
                        "agent_id": "theorycloud-docs",
                        "client_namespace": "theorycloud",
                        "client_profile": "vibe",
                        "layout_profile_version": "some_other_profile",
                        "published_content_checksum": "sha256:abc",
                    }
                ),
                encoding="utf-8",
            )
            problems, _ = markers.check(root)
            self.assertTrue(
                any("layout_profile_version" in problem for problem in problems), problems
            )


class TestMaterializedSurfacesStayOutOfTheSite(unittest.TestCase):
    """A materialized steward surface is agent-local: it never reaches the built site.

    On a producing host those files exist on disk, and `GEMINI.md` is not a dot path, so the
    site builder copies it unless the exclusion lists name it. The lists are generated from the
    contract's `out_of_scope`, so this control reads the same source the build does.
    """

    def missing_entries(self, contract_text: str) -> list[str]:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "docs").mkdir()
            (root / "docs" / "_contract.yaml").write_text(contract_text, encoding="utf-8")
            contract = yamlish.load(root / "docs" / "_contract.yaml")
        out_of_scope = {str(entry).rstrip("/") for entry in contract.get("out_of_scope") or []}
        return sorted(
            path.rstrip("/")
            for path in scan.MATERIALIZED_HOST_PATHS
            if path.rstrip("/") not in out_of_scope
        )

    def test_every_materialized_host_path_is_out_of_scope(self) -> None:
        text = (REPO_ROOT / "docs" / "_contract.yaml").read_text(encoding="utf-8")
        self.assertEqual([], self.missing_entries(text))

    def test_the_builder_and_the_corpus_exclude_them_too(self) -> None:
        config = yamlish.load(REPO_ROOT / "_config.yml")
        excluded = {str(entry).rstrip("/") for entry in config.get("exclude") or []}
        corpus = json.loads((REPO_ROOT / "scripts" / "docs" / "corpus.json").read_text(encoding="utf-8"))
        corpus_excluded = {str(entry).rstrip("/") for entry in corpus.get("excluded") or []}
        for path in scan.MATERIALIZED_HOST_PATHS:
            entry = path.rstrip("/")
            self.assertIn(entry, excluded, f"_config.yml exclude does not name {entry}")
            self.assertIn(entry, corpus_excluded, f"corpus.json excluded does not name {entry}")

    def test_negative_a_materialized_path_dropped_from_the_contract_is_named(self) -> None:
        text = (REPO_ROOT / "docs" / "_contract.yaml").read_text(encoding="utf-8")
        dropped = text.replace('  - "GEMINI.md"\n', "")
        self.assertNotEqual(text, dropped, "the contract no longer names GEMINI.md")
        self.assertIn("GEMINI.md", self.missing_entries(dropped))


if __name__ == "__main__":
    unittest.main()
