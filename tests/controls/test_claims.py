"""The claim-label lint, including the negative cases.

A capability statement a visitor can read must carry its maturity label, its date and its
evidence class, and must be recorded in docs/claims.yaml. These controls prove the lint
refuses each thing it is supposed to refuse, one break at a time, in a temporary copy.
"""

from __future__ import annotations

import io
import re
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from tests.support import REPO_ROOT, load_module

lint_claims = load_module("scripts/docs/lint_claims.py")

PAGES = ("index.md", "worksheet.md", "developers.md", "ethos.md")


class TestTheRepository(unittest.TestCase):
    def test_the_repository_pages_pass(self) -> None:
        problems, _ = lint_claims.check(REPO_ROOT)
        self.assertEqual([], problems)

    def test_every_reachable_page_carries_a_labelled_claim(self) -> None:
        problems, summary = lint_claims.check(REPO_ROOT)
        self.assertEqual([], problems)
        self.assertGreaterEqual(summary["claims"], 18)
        self.assertEqual(summary["claims"], summary["recorded"])
        self.assertFalse(summary["operator_claim_inventory_accepted"])

    def test_the_vocabulary_is_the_five_labels_and_four_evidence_classes(self) -> None:
        self.assertEqual(
            ("live-self-service", "assisted", "limited", "lab-only", "unavailable"),
            lint_claims.LABELS,
        )
        self.assertEqual(("discovery", "local", "lab", "live"), lint_claims.EVIDENCE_CLASSES)
        self.assertEqual(
            ("host-support", "cost", "availability", "support-path"),
            lint_claims.RESTRICTED_SHAPES,
        )

    def test_the_restricted_shapes_are_carried_unavailable(self) -> None:
        inventory = lint_claims.load_inventory(REPO_ROOT)
        restricted = [entry for entry in inventory["claims"] if entry.get("shapes")]
        self.assertTrue(restricted, "no restricted shape is recorded; the rule is untested")
        for entry in restricted:
            self.assertEqual(lint_claims.RESTRICTED_LABEL, entry["label"], entry["id"])


class TestTheCheck(unittest.TestCase):
    def broken(self, mutate) -> list[str]:
        """Copy the pages and the inventory, break one thing, and check."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "docs").mkdir()
            shutil.copy(REPO_ROOT / "docs" / "claims.yaml", root / "docs" / "claims.yaml")
            for name in PAGES:
                shutil.copy(REPO_ROOT / name, root / name)
            mutate(root)
            return lint_claims.check(root)[0]

    def edit(self, root: Path, name: str, old: str, new: str, count: int = 1) -> None:
        path = root / name
        text = path.read_text(encoding="utf-8")
        self.assertIn(old, text)
        path.write_text(text.replace(old, new, count), encoding="utf-8")

    def test_negative_an_unlabelled_capability_claim_fails(self) -> None:
        def mutate(root: Path) -> None:
            self.edit(
                root,
                "index.md",
                '<p class="muted">Two ways in',
                "<p>You can sign up for Theory Cloud today.</p>\n\n"
                '<p class="muted">Two ways in',
            )

        problems = self.broken(mutate)
        self.assertTrue(
            any("an unlabelled capability claim" in problem for problem in problems), problems
        )

    def test_negative_a_host_support_claim_outside_a_region_fails(self) -> None:
        def mutate(root: Path) -> None:
            self.edit(
                root,
                "developers.md",
                "<h2",
                "<p>The developer workspace works with Cursor and ChatGPT.</p>\n  <h2",
            )

        problems = self.broken(mutate)
        self.assertTrue(
            any("an unlabelled capability claim" in problem for problem in problems), problems
        )

    def test_negative_a_support_path_outside_a_region_fails(self) -> None:
        def mutate(root: Path) -> None:
            self.edit(
                root,
                "developers.md",
                "<h2",
                "<p>If it breaks, contact support and we will help.</p>\n  <h2",
            )

        problems = self.broken(mutate)
        self.assertTrue(
            any("a support-path claim" in problem for problem in problems), problems
        )

    def test_negative_a_claim_region_with_no_label_fails(self) -> None:
        def mutate(root: Path) -> None:
            self.edit(
                root,
                "index.md",
                '<span class="badge" data-label="unavailable" data-label-date="2026-12-21">'
                "Unavailable · 2026-12-21</span>",
                "",
            )

        problems = self.broken(mutate)
        self.assertTrue(
            any("maturity label" in problem for problem in problems), problems
        )

    def test_negative_a_label_outside_the_vocabulary_fails(self) -> None:
        def mutate(root: Path) -> None:
            self.edit(root, "ethos.md", 'data-label="lab-only"', 'data-label="preview"')

        problems = self.broken(mutate)
        self.assertTrue(any("outside the vocabulary" in problem for problem in problems), problems)

    def test_negative_a_label_with_no_date_fails(self) -> None:
        def mutate(root: Path) -> None:
            self.edit(root, "ethos.md", ' data-label-date="2026-12-21"', "")

        problems = self.broken(mutate)
        self.assertTrue(any("label date" in problem for problem in problems), problems)

    def test_negative_a_date_that_is_not_iso_fails(self) -> None:
        def mutate(root: Path) -> None:
            self.edit(root, "ethos.md", 'data-label-date="2026-12-21"', 'data-label-date="yesterday"')

        problems = self.broken(mutate)
        self.assertTrue(any("is not an ISO date" in problem for problem in problems), problems)

    def test_negative_a_claim_region_with_no_evidence_class_fails(self) -> None:
        def mutate(root: Path) -> None:
            self.edit(
                root,
                "ethos.md",
                '<span class="badge" data-evidence="local">Evidence: local</span>',
                "",
            )

        problems = self.broken(mutate)
        self.assertTrue(any("evidence class" in problem for problem in problems), problems)

    def test_negative_an_unrecorded_claim_fails(self) -> None:
        def mutate(root: Path) -> None:
            self.edit(root, "ethos.md", 'data-claim="ethos-verbatim"', 'data-claim="ethos-new"')

        problems = self.broken(mutate)
        self.assertTrue(
            any("is on the page and not in docs/claims.yaml" in problem for problem in problems),
            problems,
        )

    def test_negative_a_recorded_claim_no_page_carries_fails(self) -> None:
        def mutate(root: Path) -> None:
            self.edit(root, "ethos.md", 'data-claim="ethos-verbatim"', 'data-claim="ethos-other"')

        problems = self.broken(mutate)
        self.assertTrue(
            any("no page " in problem and "carries that claim region" in problem for problem in problems),
            problems,
        )

    def test_negative_a_label_that_differs_from_the_inventory_fails(self) -> None:
        def mutate(root: Path) -> None:
            self.edit(
                root,
                "ethos.md",
                '<span class="badge" data-label="lab-only" data-label-date="2026-12-21">'
                "Lab only · 2026-12-21</span>",
                '<span class="badge" data-label="limited" data-label-date="2026-12-21">'
                "Limited · 2026-12-21</span>",
            )

        problems = self.broken(mutate)
        self.assertTrue(
            any("is labelled 'limited' and recorded as 'lab-only'" in problem for problem in problems),
            problems,
        )

    def test_negative_an_evidence_class_that_differs_from_the_inventory_fails(self) -> None:
        def mutate(root: Path) -> None:
            self.edit(
                root, "ethos.md", 'data-evidence="local"', 'data-evidence="live"'
            )

        problems = self.broken(mutate)
        self.assertTrue(
            any("carries evidence 'live'" in problem for problem in problems), problems
        )

    def test_negative_the_same_claim_id_on_two_pages_fails(self) -> None:
        def mutate(root: Path) -> None:
            self.edit(root, "ethos.md", 'data-claim="ethos-verbatim"', 'data-claim="home-offer"')

        problems = self.broken(mutate)
        self.assertTrue(
            any("claim id home-offer is also on" in problem for problem in problems), problems
        )

    def relabel(self, root: Path, name: str, claim_id: str, new_label: str) -> None:
        """Change the maturity label inside one claim region, and nothing else."""
        path = root / name
        text = path.read_text(encoding="utf-8")
        match = re.search(r'data-claim="' + re.escape(claim_id) + r'"[\s\S]*?</p>', text)
        self.assertIsNotNone(match, claim_id)
        segment = re.sub(
            r'data-label="[^"]*"', f'data-label="{new_label}"', match.group(0), count=1
        )
        path.write_text(text[: match.start()] + segment + text[match.end() :], encoding="utf-8")

    def record_label(self, root: Path, claim_id: str, label: str) -> None:
        path = root / "docs" / "claims.yaml"
        text = path.read_text(encoding="utf-8")
        old = f"  - id: {claim_id}\n    page: index.md\n    label: "
        start = text.index(old) + len(old)
        end = text.index("\n", start)
        path.write_text(text[:start] + label + text[end:], encoding="utf-8")

    def test_negative_a_restricted_shape_with_any_other_label_fails(self) -> None:
        def mutate(root: Path) -> None:
            self.relabel(root, "index.md", "home-assistant-intent", "limited")
            self.record_label(root, "home-assistant-intent", "limited")

        problems = self.broken(mutate)
        self.assertTrue(
            any(
                "touches the restricted shape host-support" in problem for problem in problems
            ),
            problems,
        )

    def test_the_restricted_rule_lifts_when_the_inventory_is_accepted(self) -> None:
        def mutate(root: Path) -> None:
            self.relabel(root, "index.md", "home-assistant-intent", "limited")
            self.record_label(root, "home-assistant-intent", "limited")
            path = root / "docs" / "claims.yaml"
            path.write_text(
                path.read_text(encoding="utf-8").replace(
                    "operator_claim_inventory_accepted: false",
                    "operator_claim_inventory_accepted: true",
                ),
                encoding="utf-8",
            )

        problems = self.broken(mutate)
        self.assertEqual([], problems)

    def test_negative_widening_the_label_vocabulary_fails(self) -> None:
        def mutate(root: Path) -> None:
            path = root / "docs" / "claims.yaml"
            text = path.read_text(encoding="utf-8").replace(
                "  - unavailable\n", "  - unavailable\n  - preview\n"
            )
            path.write_text(text, encoding="utf-8")

        with self.assertRaises(lint_claims.InventoryError):
            self.broken(mutate)

    def test_negative_a_missing_inventory_exits_two(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()) as out:
            root = Path(tmp)
            for name in PAGES:
                shutil.copy(REPO_ROOT / name, root / name)
            self.assertEqual(2, lint_claims.main(["--root", str(root)]))
            self.assertIn("missing", out.getvalue())


class TestTheCommand(unittest.TestCase):
    def test_the_command_passes_on_the_repository(self) -> None:
        with redirect_stdout(io.StringIO()) as out:
            code = lint_claims.main(["--root", str(REPO_ROOT)])
        self.assertEqual(0, code, out.getvalue())
        self.assertIn("claims: PASS", out.getvalue())
        self.assertIn("operator claim inventory accepted: false", out.getvalue())

    def test_the_command_fails_on_an_unlabelled_claim(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()) as out:
            root = Path(tmp)
            (root / "docs").mkdir()
            shutil.copy(REPO_ROOT / "docs" / "claims.yaml", root / "docs" / "claims.yaml")
            for name in PAGES:
                shutil.copy(REPO_ROOT / name, root / name)
            index = root / "index.md"
            index.write_text(
                index.read_text(encoding="utf-8").replace(
                    '<p class="muted">Two ways in',
                    "<p>We support three assistant hosts.</p>\n\n"
                    '<p class="muted">Two ways in',
                ),
                encoding="utf-8",
            )
            self.assertEqual(1, lint_claims.main(["--root", str(root)]))
            self.assertIn("claims: FAIL", out.getvalue())
