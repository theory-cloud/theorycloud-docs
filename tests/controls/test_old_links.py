"""The old-link map against the built site, including the negative cases.

The map is a claim about the preview build: every target it names is a page this build serves,
and every entry without a successor names the owner of the next step. These controls use the
repository's own map and build, then break one thing at a time in a temporary copy.
"""

from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from tests.support import REPO_ROOT, load_module

old_links = load_module("scripts/docs/check_old_links.py")

INVENTORY = REPO_ROOT / "docs" / "old-links" / "inventory.json"


class TestTheMap(unittest.TestCase):
    def test_the_repository_map_resolves(self) -> None:
        problems = old_links.check(REPO_ROOT, "docs/old-links/inventory.json", "_site")
        self.assertEqual([], problems)

    def test_the_inventory_records_its_date_and_class(self) -> None:
        document = json.loads(INVENTORY.read_text(encoding="utf-8"))
        self.assertEqual("2026-12-21", document["inventoryDate"])
        self.assertEqual("discovery", document["evidenceClass"])
        self.assertEqual(22, len(document["links"]))
        self.assertTrue(any(entry.get("fragment") for entry in document["links"]))


class TestTheCheck(unittest.TestCase):
    def broken(self, mutate) -> list[str]:
        """Break one thing in a copy of the map and of the site, then check."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "docs" / "old-links").mkdir(parents=True)
            shutil.copytree(REPO_ROOT / "_site", root / "_site")
            document = json.loads(INVENTORY.read_text(encoding="utf-8"))
            mutate(document)
            (root / "docs" / "old-links" / "inventory.json").write_text(
                json.dumps(document), encoding="utf-8"
            )
            return old_links.check(root, "docs/old-links/inventory.json", "_site")

    def test_negative_a_mapped_target_that_does_not_exist_fails(self) -> None:
        def mutate(document: dict) -> None:
            document["links"][0]["new"] = "/a-page-this-build-does-not-serve/"

        problems = self.broken(mutate)
        self.assertTrue(any("no such target in the built site" in problem for problem in problems),
                        problems)

    def test_negative_a_mapped_target_is_a_directory_without_an_index(self) -> None:
        def mutate(document: dict) -> None:
            document["links"][0]["new"] = "/assets/css/"

        problems = self.broken(mutate)
        self.assertTrue(any("directory without an index page" in problem for problem in problems),
                        problems)

    def test_negative_an_anchor_the_target_does_not_carry_fails(self) -> None:
        def mutate(document: dict) -> None:
            document["links"][0]["new"] = "/#no-such-anchor"

        problems = self.broken(mutate)
        self.assertTrue(any("carries no element with id" in problem for problem in problems),
                        problems)

    def test_negative_an_entry_with_no_successor_and_no_owner_fails(self) -> None:
        def mutate(document: dict) -> None:
            for entry in document["links"]:
                if entry["old"] == "/author/":
                    entry.pop("owner")

        problems = self.broken(mutate)
        self.assertTrue(any("a hole in the map is not a decision" in problem for problem in problems),
                        problems)

    def test_negative_a_missing_observed_status_fails(self) -> None:
        def mutate(document: dict) -> None:
            document["links"][0].pop("observedStatus")

        problems = self.broken(mutate)
        self.assertTrue(any("no observed HTTP status" in problem for problem in problems), problems)

    def test_negative_a_duplicated_old_path_fails(self) -> None:
        def mutate(document: dict) -> None:
            document["links"].append(dict(document["links"][0]))

        problems = self.broken(mutate)
        self.assertTrue(any("appears twice" in problem for problem in problems), problems)

    def test_negative_a_map_that_maps_nothing_fails(self) -> None:
        def mutate(document: dict) -> None:
            for entry in document["links"]:
                entry["new"] = None
                entry["disposition"] = "no successor page in this stage"
                entry["owner"] = "operator"

        problems = self.broken(mutate)
        self.assertTrue(any("would pass without testing anything" in problem for problem in problems),
                        problems)

    def test_negative_a_wrong_evidence_class_fails(self) -> None:
        def mutate(document: dict) -> None:
            document["evidenceClass"] = "live"

        problems = self.broken(mutate)
        self.assertTrue(any("evidence class" in problem for problem in problems), problems)

    def test_negative_a_missing_built_site_is_an_error_not_a_pass(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(2, old_links.main(["--root", tmp]))


if __name__ == "__main__":
    unittest.main()
