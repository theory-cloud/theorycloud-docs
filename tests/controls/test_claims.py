"""The claim-label lint, including the negative cases.

A capability statement a visitor can read must carry its maturity label, its date and its
evidence class, and must be recorded in docs/claims.yaml. These controls prove the lint
refuses each thing it is supposed to refuse, one break at a time, in a temporary copy.

They also hold the lint to reading the claim *text* and not only the declaration an author
wrote beside it: a region whose text states a price, an availability or a support route is
refused when docs/claims.yaml does not declare that shape, and an `unavailable` region whose
own text asserts the thing is refused too. One control per restricted shape, one for the
reviewer's own reproduction — a well-formed region with `shapes: []` — and one for the reach
the pattern sets claim in both directions: they catch these, and a denial is not an assertion.
"""

from __future__ import annotations

import io
import re
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout
from html.parser import HTMLParser
from pathlib import Path

from tests.support import REPO_ROOT, load_module

lint_claims = load_module("scripts/docs/lint_claims.py")

PAGES = ("index.md", "worksheet.md", "developers.md", "ethos.md", "changes.md")

# The sentence the paired reviewer put in a well-formed region with `shapes: []` and
# `operator_claim_inventory_accepted: false`: it passed the whole gate and rendered on the
# built homepage. It is one forgotten declaration, which is what these controls exist for.
REVIEWER_SENTENCE = (
    "Theory Cloud costs $5 per month and is available now; contact support to buy it today"
)


def region(claim_id: str, label: str, evidence: str, dated: str, body: str) -> str:
    """A claim region in the shape the pages use: one label badge, one evidence badge, text."""
    return (
        f'<p class="claim" data-claim="{claim_id}">\n'
        f'    <span class="badge" data-label="{label}" data-label-date="{dated}">'
        f"{label.title()} · {dated}</span>\n"
        f'    <span class="badge" data-evidence="{evidence}">Evidence: {evidence}</span>\n'
        f"    {body}\n"
        "  </p>\n"
    )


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


class Harness:
    """A copy of the pages, the inventory and the contract, broken one thing at a time."""

    def broken(self, mutate) -> list[str]:
        """Copy the pages, the inventory and the scope contract, break one thing, and check."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "docs").mkdir()
            shutil.copy(REPO_ROOT / "docs" / "claims.yaml", root / "docs" / "claims.yaml")
            shutil.copy(REPO_ROOT / "docs" / "_contract.yaml", root / "docs" / "_contract.yaml")
            for name in PAGES:
                shutil.copy(REPO_ROOT / name, root / name)
            # The guide is a set of served pages too, and the inventory records the claims they
            # carry: a copy without them would report every one of those as recorded and absent.
            (root / "guide").mkdir()
            for path in sorted((REPO_ROOT / "guide").glob("*.md")):
                shutil.copy(path, root / "guide" / path.name)
            mutate(root)
            return lint_claims.check(root)[0]

    def edit(self, root: Path, name: str, old: str, new: str, count: int = 1) -> None:
        path = root / name
        text = path.read_text(encoding="utf-8")
        self.assertIn(old, text)
        path.write_text(text.replace(old, new, count), encoding="utf-8")

    def add_claim(self, root: Path, claim_id: str, page: str, label: str, evidence: str,
                  dated: str, shapes: list[str]) -> None:
        """Record a claim in the copy of docs/claims.yaml, with the shapes the author declares."""
        path = root / "docs" / "claims.yaml"
        text = path.read_text(encoding="utf-8")
        if not text.endswith("\n"):
            text += "\n"
        declared = "[" + ", ".join(shapes) + "]" if shapes else "[]"
        text += (
            f"  - id: {claim_id}\n"
            f"    page: {page}\n"
            f"    label: {label}\n"
            f"    evidence: {evidence}\n"
            f'    dated: "{dated}"\n'
            f"    shapes: {declared}\n"
        )
        path.write_text(text, encoding="utf-8")

    def add_region(self, root: Path, page: str, html: str) -> None:
        """Put a claim region on a page, inside the document and outside every other region."""
        self.edit(root, page, '<nav class="actions"', html + '\n<nav class="actions"')

    def claim_with_text(self, claim_id: str, text: str, label: str = "unavailable",
                        shapes: list[str] | None = None, page: str = "index.md") -> list[str]:
        """One well-formed region carrying this text, recorded with the shapes the author names."""
        def mutate(root: Path) -> None:
            self.add_region(
                root, page, region(claim_id, label, "discovery", "2026-12-21", text)
            )
            self.add_claim(root, claim_id, page, label, "discovery", "2026-12-21", shapes or [])

        return self.broken(mutate)

    def in_prose(self, page: str, html: str) -> list[str]:
        """One paragraph of unlabelled prose, outside every claim region, on a copy of the tree."""
        def mutate(root: Path) -> None:
            self.edit(root, page, "  <h2", html + "\n  <h2")

        return self.broken(mutate)

class TestTheCheck(Harness, unittest.TestCase):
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
            any("the restricted shape support-path" in problem for problem in problems), problems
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
                '<span class="badge" data-evidence="local">Checked locally</span>',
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
            shutil.copy(REPO_ROOT / "docs" / "_contract.yaml", root / "docs" / "_contract.yaml")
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


class TestTheRegionTextIsRead(Harness, unittest.TestCase):
    """What a claim region says, not only the shapes its author declared.

    Each control puts one restricted shape in the text of a well-formed region — one label,
    one date, one evidence class, recorded in docs/claims.yaml — that declares no shapes, and
    requires the lint to refuse it by name. That is one forgotten declaration, the accident
    class this check exists for.
    """

    def test_negative_the_reviewers_reproduction_with_no_declared_shapes_fails(self) -> None:
        problems = self.claim_with_text("home-reviewer", REVIEWER_SENTENCE)
        self.assertTrue(problems, "the reviewer's sentence passed a region with shapes: []")
        for shape in ("cost", "availability", "support-path"):
            self.assertTrue(
                any(f"the restricted shape {shape}" in problem for problem in problems),
                (shape, problems),
            )

    def test_negative_a_cost_shape_the_inventory_does_not_declare_fails(self) -> None:
        problems = self.claim_with_text(
            "home-price", "Theory Cloud costs $5 per month for the workspace."
        )
        self.assertTrue(
            any("the restricted shape cost" in problem for problem in problems), problems
        )

    def test_negative_an_availability_shape_the_inventory_does_not_declare_fails(self) -> None:
        problems = self.claim_with_text(
            "home-available", "The workspace is available now, and the guide follows it."
        )
        self.assertTrue(
            any("the restricted shape availability" in problem for problem in problems), problems
        )

    def test_negative_a_support_path_shape_the_inventory_does_not_declare_fails(self) -> None:
        problems = self.claim_with_text(
            "home-support", "When a run fails, contact support and we will answer within a day."
        )
        self.assertTrue(
            any("the restricted shape support-path" in problem for problem in problems), problems
        )

    def test_negative_a_host_support_shape_the_inventory_does_not_declare_fails(self) -> None:
        problems = self.claim_with_text(
            "home-hosts", "The workspace works with Claude and Cursor today."
        )
        self.assertTrue(
            any("the restricted shape host-support" in problem for problem in problems), problems
        )

    def test_negative_an_unavailable_region_whose_text_asserts_the_thing_fails(self) -> None:
        """A declared shape with the right label is still refused when its own text asserts it."""
        def mutate(root: Path) -> None:
            self.edit(
                root,
                "index.md",
                "This page carries no price and\n    no launch date",
                "Theory Cloud costs $5 per month and this page carries no launch date",
            )

        problems = self.broken(mutate)
        self.assertTrue(
            any(
                "claim home-cost-availability is labelled 'unavailable' and its own text asserts "
                "the restricted shape cost" in problem
                for problem in problems
            ),
            problems,
        )

    def test_a_denial_in_a_region_is_not_an_assertion(self) -> None:
        """The rule reads the text both ways: a denial is not an assertion of the shape."""
        problems = self.claim_with_text(
            "home-denial",
            "There is no price for this and no support path is published; owner: the operator.",
            shapes=[],
        )
        self.assertEqual([], [p for p in problems if "home-denial" in p], problems)

    def test_a_host_support_statement_denied_in_the_same_clause_is_not_refused(self) -> None:
        """The homepage's own sentence: which assistant hosts are supported is unknown."""
        def mutate(root: Path) -> None:
            self.add_region(
                root,
                "index.md",
                region(
                    "home-unknown-hosts",
                    "unavailable",
                    "discovery",
                    "2026-12-21",
                    "Which assistant hosts are supported is unknown, so this page names none.",
                ),
            )
            self.add_claim(
                root, "home-unknown-hosts", "index.md", "unavailable", "discovery",
                "2026-12-21", ["host-support"],
            )

        problems = self.broken(mutate)
        self.assertEqual([], [p for p in problems if "home-unknown-hosts" in p], problems)

    def test_a_restricted_shape_outside_every_region_names_the_shape(self) -> None:
        def mutate(root: Path) -> None:
            self.edit(
                root,
                "developers.md",
                "<h2",
                "<p>The workspace comes with a launch date in March.</p>\n  <h2",
            )

        problems = self.broken(mutate)
        self.assertTrue(
            any("the restricted shape availability" in problem for problem in problems), problems
        )

    def test_every_restricted_shape_has_a_pattern_set(self) -> None:
        self.assertEqual(set(lint_claims.RESTRICTED_SHAPES), set(lint_claims.SHAPE_PATTERNS))
        for shape, patterns in lint_claims.SHAPE_PATTERNS.items():
            self.assertTrue(patterns, shape)
            for reason, pattern in patterns:
                self.assertTrue(reason, shape)
                self.assertTrue(pattern.pattern, shape)


class TestThePlainestPhrasings(Harness, unittest.TestCase):
    """ADV-TD13-R1-F1 — the plainest phrasings of a cost and of an invitation to buy.

    The reviewer's reproductions: each of these passed the whole gate while the lint's own
    description said such a phrasing was caught. Each is refused by the shape it belongs to,
    inside a claim region with no declared shapes and outside every region.
    """

    COST_PHRASES = ("It costs $5.", "Price: $5", "It costs $5 one-time.", "The price is $5.")
    INVITATION_PHRASES = ("Buy now.", "Register.", "Order now.", "Purchase today.", "Subscribe now.")

    def test_negative_the_price_sentence_in_a_region_with_no_declared_shapes_fails(self) -> None:
        problems = self.claim_with_text("home-price-sentence", "The price is $5.")
        self.assertTrue(problems, "the reviewer's price sentence passed a region with shapes: []")
        self.assertTrue(
            any("the restricted shape cost" in problem for problem in problems), problems
        )

    def test_negative_each_plain_cost_phrasing_reads_as_the_cost_shape(self) -> None:
        for phrase in self.COST_PHRASES:
            with self.subTest(phrase=phrase):
                self.assertTrue(lint_claims.asserted_hits("cost", phrase), phrase)

    def test_negative_each_plain_invitation_reads_as_the_availability_shape(self) -> None:
        for phrase in self.INVITATION_PHRASES:
            with self.subTest(phrase=phrase):
                self.assertTrue(lint_claims.asserted_hits("availability", phrase), phrase)

    def test_negative_each_plain_phrasing_inside_a_region_fails(self) -> None:
        for shape, phrase in (
            [("cost", phrase) for phrase in self.COST_PHRASES]
            + [("availability", phrase) for phrase in self.INVITATION_PHRASES]
        ):
            with self.subTest(phrase=phrase):
                problems = self.claim_with_text("home-plain-phrase", phrase)
                self.assertTrue(
                    any(f"the restricted shape {shape}" in problem for problem in problems),
                    (phrase, problems),
                )

    def test_negative_each_plain_phrasing_outside_every_region_fails(self) -> None:
        for phrase in self.COST_PHRASES + self.INVITATION_PHRASES:
            with self.subTest(phrase=phrase):
                problems = self.in_prose("developers.md", f"<p>{phrase}</p>")
                self.assertTrue(
                    any("an unlabelled capability claim" in problem for problem in problems),
                    (phrase, problems),
                )

    def test_negative_buy_now_outside_every_region_fails_by_name(self) -> None:
        """The reviewer's second reproduction, by the shape it asserts."""
        problems = self.in_prose("developers.md", "<p>Buy now.</p>")
        self.assertTrue(
            any(
                "an unlabelled capability claim" in problem
                and "the restricted shape availability" in problem
                for problem in problems
            ),
            problems,
        )

    def test_negative_the_imperative_set_does_not_take_a_named_phrase(self) -> None:
        """"in order to" and "that order" are not invitations; the verb must open a clause."""
        for phrase in ("Bring order to intelligence.", "Put that order in service.",
                       "Ten clips in order to compare.", "The buyer signs nothing."):
            with self.subTest(phrase=phrase):
                self.assertEqual([], lint_claims.asserted_hits("availability", phrase), phrase)


class TestHonestDenials(Harness, unittest.TestCase):
    """ADV-TD13-R1-F2 — a denial that governs the clause admits the sentence that carries it.

    The reviewer's two reproductions were refused in both positions: the cost attribution
    pattern's match opens at the attribution, so the denial cue sat inside the match and the
    clause in front of it denied nothing. A denial that governs the assertion is not a claim.
    """

    DENIALS = (
        "Theory Cloud does not cost $5 per month.",
        "We do not charge for this.",
    )

    def test_the_two_honest_denials_are_admitted_at_lint_level(self) -> None:
        for phrase in self.DENIALS:
            with self.subTest(phrase=phrase):
                self.assertEqual([], lint_claims.unlabelled_hits(phrase), phrase)

    def test_the_two_honest_denials_are_admitted_inside_a_region(self) -> None:
        for phrase in self.DENIALS:
            with self.subTest(phrase=phrase):
                problems = self.claim_with_text("home-honest-denial", phrase)
                self.assertEqual(
                    [], [problem for problem in problems if "home-honest-denial" in problem],
                    problems,
                )

    def test_the_two_honest_denials_are_admitted_outside_every_region(self) -> None:
        for phrase in self.DENIALS:
            with self.subTest(phrase=phrase):
                self.assertEqual([], self.in_prose("developers.md", f"<p>{phrase}</p>"), phrase)

    def test_negative_a_denial_that_does_not_govern_the_assertion_is_still_refused(self) -> None:
        """A negation that trails the price, or belongs to another sentence, denies nothing."""
        for phrase in (
            "It costs $5 per month, not $10.",
            "Theory Cloud costs $5 per month, not $10.",
            "There is no free tier. It costs $5 per month.",
        ):
            with self.subTest(phrase=phrase):
                self.assertTrue(lint_claims.asserted_hits("cost", phrase), phrase)

    def test_negative_a_denial_inside_the_match_still_has_to_govern_the_assertion(self) -> None:
        """The window ends at the operative phrase: words after it cannot deny it."""
        self.assertTrue(
            lint_claims.asserted_hits("cost", "Theory Cloud costs $5 per month and no less.")
        )


class TestTheDenialWindowStopsAtTheBlock(Harness, unittest.TestCase):
    """ADV-TD13-R1-F3 — a list item, a rendered line break and a block boundary end a clause.

    The reviewer's reproduction: "No free tier" and "It costs $5 per month" as two list items.
    The denial in the first item was read as denying the second, which it does not govern: on
    the rendered page those are two statements, not one.
    """

    ONE_LINE = "<ul><li>No free tier</li><li>It costs $5 per month</li></ul>"
    TWO_LINES = "<ul>\n    <li>No free tier</li>\n    <li>It costs $5 per month</li>\n  </ul>"

    def test_negative_a_two_item_list_is_refused_in_the_prose_path(self) -> None:
        for html in (self.TWO_LINES, self.ONE_LINE):
            with self.subTest(html=html):
                problems = self.in_prose("developers.md", html)
                self.assertTrue(
                    any("the restricted shape cost" in problem for problem in problems), problems
                )

    def test_negative_a_two_item_list_inside_a_region_is_refused(self) -> None:
        for html in (self.TWO_LINES, self.ONE_LINE):
            with self.subTest(html=html):
                problems = self.claim_with_text("home-list", html)
                self.assertTrue(
                    any(
                        "home-list" in problem and "the restricted shape cost" in problem
                        for problem in problems
                    ),
                    problems,
                )

    def test_negative_two_paragraphs_are_two_statements(self) -> None:
        problems = self.in_prose(
            "developers.md", "<p>No free tier</p><p>It costs $5 per month</p>"
        )
        self.assertTrue(any("the restricted shape cost" in p for p in problems), problems)

    def test_a_denial_in_its_own_statement_still_protects_it(self) -> None:
        """Breaking at a block must not cost a page the denials it legitimately writes."""
        for sentence in (
            "The pages here carry no price, no launch date and no support path.",
            "Which assistant hosts are supported is unknown, so this page names none.",
        ):
            with self.subTest(sentence=sentence):
                self.assertEqual([], lint_claims.unlabelled_hits(sentence), sentence)

    def test_a_wrapped_line_inside_one_paragraph_is_still_one_statement(self) -> None:
        """The author's line wrapping is not a break: Markdown wraps wherever the line ends."""
        wrapped = lint_claims.visible(
            "<p>The pages here carry no\n    price, no launch date and no\n    support path.</p>"
        )
        self.assertEqual([], lint_claims.unlabelled_hits(wrapped), wrapped)


class TestThePagesTheCheckReads(Harness, unittest.TestCase):
    """The pages read are the pages the site serves: the contract's out_of_scope is the list."""

    def test_the_repository_pages_are_the_served_pages(self) -> None:
        """Every page the site serves with front matter, and no file the contract excludes."""
        _, summary = lint_claims.check(REPO_ROOT)
        guide = sorted(
            path.relative_to(REPO_ROOT).as_posix() for path in (REPO_ROOT / "guide").glob("*.md")
        )
        self.assertEqual(
            sorted(["changes.md", "developers.md", "ethos.md", "index.md", "worksheet.md"] + guide),
            summary["pages"],
        )
        self.assertNotIn("guide/_templates/task-page.md", summary["pages"])

    def test_a_materialized_surface_is_not_read_as_a_page(self) -> None:
        def mutate(root: Path) -> None:
            skill = root / ".agents" / "skills" / "example" / "SKILL.md"
            skill.parent.mkdir(parents=True)
            skill.write_text(
                "---\nname: example\n---\n\n"
                "<p>You can sign up today and contact support to be first in line.</p>\n",
                encoding="utf-8",
            )

        self.assertEqual([], self.broken(mutate))

    def test_negative_a_missing_scope_contract_exits_two(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()) as out:
            root = Path(tmp)
            (root / "docs").mkdir()
            shutil.copy(REPO_ROOT / "docs" / "claims.yaml", root / "docs" / "claims.yaml")
            for name in PAGES:
                shutil.copy(REPO_ROOT / name, root / name)
            self.assertEqual(2, lint_claims.main(["--root", str(root)]))
            self.assertIn("scope contract", out.getvalue())


class TestThePreBlocks(Harness, unittest.TestCase):
    """A <pre> block is page voice unless it is marked as the one quotation this site carries.

    The worksheet's check-the-calculation panel is the page's own statement about its own
    numbers. It is not a quotation, and a claim put there is a claim.
    """

    PANEL = "  <pre>All scored · rule: at least 4 out of 5"

    def test_negative_a_restricted_claim_in_the_worksheet_panel_fails(self) -> None:
        def mutate(root: Path) -> None:
            self.edit(
                root,
                "worksheet.md",
                self.PANEL,
                "  <pre>" + REVIEWER_SENTENCE + "\nAll scored · rule: at least 4 out of 5",
            )

        problems = self.broken(mutate)
        for shape in ("cost", "availability", "support-path"):
            self.assertTrue(
                any(f"the restricted shape {shape}" in problem for problem in problems),
                (shape, problems),
            )

    def test_negative_a_restricted_claim_in_a_pre_inside_a_claim_region_fails(self) -> None:
        def mutate(root: Path) -> None:
            self.add_region(
                root,
                "index.md",
                region(
                    "home-pre",
                    "unavailable",
                    "discovery",
                    "2026-12-21",
                    "<pre>When a run fails, contact support and we will answer.</pre>",
                ),
            )
            self.add_claim(
                root, "home-pre", "index.md", "unavailable", "discovery", "2026-12-21", []
            )

        problems = self.broken(mutate)
        self.assertTrue(
            any(
                "claim home-pre" in problem and "the restricted shape support-path" in problem
                for problem in problems
            ),
            problems,
        )

    def test_negative_a_second_quoted_block_is_refused(self) -> None:
        """An author cannot exempt their own text: the exemption is enumerated, not declared."""
        def mutate(root: Path) -> None:
            self.edit(
                root,
                "worksheet.md",
                self.PANEL,
                '  <pre data-quoted="my-text">' + REVIEWER_SENTENCE
                + "\nAll scored · rule: at least 4 out of 5",
            )

        problems = self.broken(mutate)
        self.assertTrue(
            any("marked data-quoted with no id" in problem for problem in problems), problems
        )

    def test_negative_a_quoted_block_under_another_id_is_refused(self) -> None:
        def mutate(root: Path) -> None:
            self.edit(
                root,
                "ethos.md",
                '<pre id="ethos-canonical" markdown="0" data-quoted="operator-authored">',
                '<pre id="ethos-copy" markdown="0" data-quoted="operator-authored">',
            )

        problems = self.broken(mutate)
        self.assertTrue(
            any(
                "marked data-quoted with id 'ethos-copy'" in problem for problem in problems
            ),
            problems,
        )

    def test_the_one_exempt_quotation_is_the_ethos_canonical_text(self) -> None:
        """Exactly one data-quoted block on the whole site, on the page it is enumerated for."""
        found = []
        for name in PAGES:
            text = (REPO_ROOT / name).read_text(encoding="utf-8")
            for opening in lint_claims.QUOTED_OPEN.finditer(text):
                identifier = lint_claims.PRE_ID.search(opening.group(0))
                found.append((name, identifier.group(1) if identifier else ""))
        self.assertEqual([("ethos.md", "ethos-canonical")], found)
        self.assertEqual((("ethos.md", "ethos-canonical"),), lint_claims.EXEMPT_QUOTATIONS)

    def test_negative_the_exempt_id_on_another_page_exempts_nothing(self) -> None:
        """ADV-TD13-R1-F4 — the exemption is that text on its page, not an id an author reuses."""
        def mutate(root: Path) -> None:
            self.edit(
                root,
                "worksheet.md",
                self.PANEL,
                '  <pre id="ethos-canonical" data-quoted="operator-authored">'
                + REVIEWER_SENTENCE + "\nAll scored · rule: at least 4 out of 5",
            )

        problems = self.broken(mutate)
        self.assertTrue(
            any(
                "worksheet.md" in problem and "ethos-canonical" in problem
                and "data-quoted" in problem
                for problem in problems
            ),
            problems,
        )
        self.assertTrue(
            any("the restricted shape cost" in problem for problem in problems), problems
        )

    def test_the_exemption_carries_text_the_patterns_would_otherwise_refuse(self) -> None:
        """The exemption is load-bearing: without it the Ethos's own words would be flagged."""
        text = (REPO_ROOT / "ethos.md").read_text(encoding="utf-8")
        quoted = lint_claims.QUOTED_PRE.search(text)
        self.assertIsNotNone(quoted)
        self.assertTrue(
            lint_claims.asserted_hits("support-path", lint_claims.visible(quoted.group(0)))
        )

class TestTheMarkdownSourceSeam(Harness, unittest.TestCase):
    """ADV-TD13-R2-F1 = SAN-TD13-R2-F2 — a Markdown-authored block ends the clause too.

    The site builds with kramdown/GFM, so a list item, a heading, a blockquote line, a
    pipe-table row and a fenced block render as separate blocks (<li>, <h2> + <p>,
    <blockquote>, <tr>, <pre>). The round-1 reproduction pair — "No free tier" then "It costs
    $5 per month" — written in Markdown rather than HTML passed the lint, every reader-facing
    gate and all 235 controls, and reached llms-full.txt through the corpus. Each is refused
    by name here, in both positions: inside a claim region with shapes: [] and in the page's
    own prose.
    """

    MARKDOWN_BLOCKS = {
        "a bulleted list": "- No free tier\n- It costs $5 per month.",
        "an ordered list": "1. No free tier\n2. It costs $5 per month.",
        "a heading and a paragraph": "## No free tier\n\nIt costs $5 per month.",
        "a blockquote": "> No free tier\n> It costs $5 per month.",
        "a pipe table": (
            "| Tier | Note |\n| --- | --- |\n| No free tier | sample |\n"
            "| It costs $5 per month | sample |"
        ),
        "a fenced block": "```\nNo free tier\nIt costs $5 per month.\n```",
    }

    def test_negative_each_markdown_block_is_refused_in_a_region(self) -> None:
        for label, markdown in self.MARKDOWN_BLOCKS.items():
            with self.subTest(block=label):
                problems = self.claim_with_text("home-markdown", markdown)
                self.assertTrue(
                    any(
                        "home-markdown" in problem and "the restricted shape cost" in problem
                        for problem in problems
                    ),
                    (label, problems),
                )

    def test_negative_each_markdown_block_is_refused_in_the_prose_path(self) -> None:
        for label, markdown in self.MARKDOWN_BLOCKS.items():
            with self.subTest(block=label):
                problems = self.in_prose("developers.md", markdown)
                self.assertTrue(
                    any("the restricted shape cost" in problem for problem in problems),
                    (label, problems),
                )

    def test_negative_the_pipe_table_row_ends_the_clause(self) -> None:
        """The GFM pipe-table variant: two rows are two statements, not one clause."""
        problems = self.in_prose(
            "developers.md",
            "| No free tier | sample |\n| It costs $5 per month | sample |",
        )
        self.assertTrue(
            any(
                "the restricted shape cost" in problem
                and "a bare cost figure with a pronoun" in problem
                for problem in problems
            ),
            problems,
        )

    def test_negative_a_denial_in_another_cell_does_not_shield_the_row(self) -> None:
        """One row, two cells: the denial in the first cell denies its own cell only."""
        problems = self.in_prose(
            "developers.md", "| no free tier | it costs $5 per month |"
        )
        self.assertTrue(
            any("the restricted shape cost" in problem for problem in problems), problems
        )

    def test_negative_the_heading_ends_the_clause(self) -> None:
        problems = self.in_prose(
            "developers.md", "## There is no host support\n\nIt will cost $5 per month."
        )
        self.assertTrue(
            any("the restricted shape cost" in problem for problem in problems), problems
        )

    def test_the_markdown_break_does_not_cost_a_denial_its_own_statement(self) -> None:
        """A denial inside one Markdown block still protects that block."""
        for markdown in (
            "- No launch date is announced.\n- No support path is published.",
            "## No host is named\n\nNo support path is published here.",
            "| No price | No launch date |\n| --- | --- |",
        ):
            with self.subTest(block=markdown):
                self.assertEqual([], lint_claims.unlabelled_hits(lint_claims.visible(markdown)))

    def test_the_docstring_promise_holds_for_markdown_blocks(self) -> None:
        """The docstring says a Markdown-authored block ends the clause; this is that promise."""
        self.assertTrue(lint_claims.MD_BLOCK.match("- No free tier"))
        self.assertTrue(lint_claims.MD_BLOCK.match("2. No free tier"))
        self.assertTrue(lint_claims.MD_BLOCK.match("## No free tier"))
        self.assertTrue(lint_claims.MD_BLOCK.match("> No free tier"))
        self.assertTrue(lint_claims.MD_BLOCK.match("| No free tier | sample |"))
        self.assertTrue(lint_claims.MD_FENCE.match("```"))
        split = [
            line.strip().lstrip("- ") 
            for line in lint_claims.visible("- No free tier\n- It costs $5 per month.").splitlines()
            if line.strip()
        ]
        self.assertEqual(["No free tier", "It costs $5 per month."], split)

class TestAJoinedDenialShieldsNothing(Harness, unittest.TestCase):
    """SAN-TD13-R2-F1 — a denial's protection ends at a comma, a dash, a semicolon or "but".

    The reviewer's four reproductions put the denial in one clause and the assertion in the
    next, joined on by a comma, a hyphen, an em dash or a contrast conjunction. The denial
    governs its own clause and nothing after it.
    """

    JOINED = (
        "There is no free tier, it costs $5 per month.",
        "There is no free tier - it costs $5 per month.",
        "Theory Cloud does not charge for the beta — the price is $5.",
        "This costs nothing, but that costs $5.",
    )

    def test_negative_each_joined_denial_is_refused_at_lint_level(self) -> None:
        for phrase in self.JOINED:
            with self.subTest(phrase=phrase):
                self.assertTrue(lint_claims.unlabelled_hits(phrase), phrase)

    def test_negative_each_joined_denial_is_refused_inside_a_region(self) -> None:
        for phrase in self.JOINED:
            with self.subTest(phrase=phrase):
                problems = self.claim_with_text("home-joined-denial", phrase)
                self.assertTrue(
                    any(
                        "home-joined-denial" in problem and "the restricted shape cost" in problem
                        for problem in problems
                    ),
                    (phrase, problems),
                )

    def test_negative_each_joined_denial_is_refused_outside_every_region(self) -> None:
        for phrase in self.JOINED:
            with self.subTest(phrase=phrase):
                problems = self.in_prose("developers.md", f"<p>{phrase}</p>")
                self.assertTrue(
                    any("an unlabelled capability claim" in problem for problem in problems),
                    (phrase, problems),
                )

    def test_the_two_honest_denials_are_still_admitted(self) -> None:
        """Tightening the window must not cost a page the denials it legitimately writes."""
        for phrase in (
            "Theory Cloud does not cost $5 per month.",
            "We do not charge for this.",
        ):
            with self.subTest(phrase=phrase):
                self.assertEqual([], lint_claims.unlabelled_hits(phrase), phrase)

    def test_negative_a_contrast_conjunction_ends_the_denial_window(self) -> None:
        for phrase in (
            "The price is unknown, yet it costs $5 per month.",
            "There is no free tier though it costs $5 per month.",
        ):
            with self.subTest(phrase=phrase):
                self.assertTrue(lint_claims.unlabelled_hits(phrase), phrase)

class TestTheReachAtTheEdges(Harness, unittest.TestCase):
    """ADV-TD13-R2-F2, SAN-TD13-R2-F3 and SAN-TD13-R2-F4 — the edges the reach statement names.

    Each of these passed the whole gate and rendered. The sets now catch them, or the reach
    statement names them; the two residuals are asserted as residuals so the docstring cannot
    quietly claim more than the lint does.
    """

    REFUSED = (
        ("cost", "Prices start at $5."),
        ("cost", "Prices are $5."),
        ("cost", "It bills $5."),
        ("cost", "It will cost $5."),
        ("cost", "It would cost $5."),
        ("availability", "You should buy our plan."),
        ("availability", "Try it free — buy now."),
    )

    RESIDUAL = (
        "It costs somewhere in the neighborhood of $5.",
        "It is free.",
    )

    def test_negative_each_edge_phrase_is_refused_by_its_shape(self) -> None:
        for shape, phrase in self.REFUSED:
            with self.subTest(phrase=phrase):
                self.assertTrue(lint_claims.asserted_hits(shape, phrase), (shape, phrase))
                self.assertTrue(lint_claims.unlabelled_hits(phrase), phrase)

    def test_negative_each_edge_phrase_is_refused_inside_a_region(self) -> None:
        for shape, phrase in self.REFUSED:
            with self.subTest(phrase=phrase):
                problems = self.claim_with_text("home-edge", phrase)
                self.assertTrue(
                    any(f"the restricted shape {shape}" in problem for problem in problems),
                    (phrase, problems),
                )

    def test_the_two_named_residuals_are_residuals_and_the_docstring_says_so(self) -> None:
        """SAN-TD13-R2-F4 and SAN-TD13-R2-F5, kept as recorded gaps rather than claimed."""
        for phrase in self.RESIDUAL:
            with self.subTest(phrase=phrase):
                self.assertEqual([], lint_claims.unlabelled_hits(phrase), phrase)
        docstring = " ".join(lint_claims.__doc__.split())
        self.assertIn("the span between that verb and the amount is 24 characters", docstring)
        self.assertIn("somewhere in the neighborhood of $5", docstring)
        self.assertIn('a bare "free" ("It is free.")', docstring)
        self.assertIn("would refuse the worksheet's own honest sentence", docstring)

    def test_the_modal_between_the_pronoun_and_the_verb_keeps_the_denial(self) -> None:
        """The modal is inside the match, so a denial in front of it still governs it."""
        for phrase in ("It will not cost $5 per month.", "It would not cost $5."):
            with self.subTest(phrase=phrase):
                self.assertEqual([], lint_claims.unlabelled_hits(phrase), phrase)


# What a reader meets, and what belongs to the inventory. The evidence class is the
# inventory's word for how we know; the badge a reader sees says it in words — "Checked
# locally", "Read, not tested here" — and the internal class name, the repository and the
# operator are not the reader's vocabulary. Product's round-4 review of the served pages is
# where this list comes from: internal review material in a reader-facing sentence.
INTERNAL_WORDS = (
    "Evidence: local",
    "Evidence: discovery",
    "Evidence: lab",
    "Evidence: live",
    "this repository",
    "the operator",
    "fails the build",
    "build check",
)


class TestTheWordsAReaderMeets(unittest.TestCase):
    """The evidence class stays in the inventory, and the reader reads plain words.

    The Ethos is exempt and only the Ethos: its text is the operator's, hosted verbatim, and a
    word in it is the author's, not ours to reword.
    """

    def stripped(self, name: str) -> str:
        text = (REPO_ROOT / name).read_text(encoding="utf-8")
        return re.sub(
            r'<pre\b[^>]*\bdata-quoted="[^"]+"[^>]*>.*?</pre>', "", text, flags=re.DOTALL
        )

    def test_no_reader_facing_page_carries_internal_review_words(self) -> None:
        for name in PAGES:
            text = self.stripped(name)
            for phrase in INTERNAL_WORDS:
                with self.subTest(page=name, phrase=phrase):
                    self.assertNotIn(phrase, text)

    def test_negative_the_quotation_strip_is_what_exempts_the_ethos(self) -> None:
        """The operator's own text carries the words; the strip is what makes that not a fail."""
        raw = (REPO_ROOT / "ethos.md").read_text(encoding="utf-8")
        self.assertIn("the operator", raw)
        self.assertNotIn("the operator", self.stripped("ethos.md"))

    def test_the_homepage_layout_carries_none_either(self) -> None:
        layout = (REPO_ROOT / "_layouts" / "default.html").read_text(encoding="utf-8")
        for phrase in INTERNAL_WORDS:
            with self.subTest(phrase=phrase):
                self.assertNotIn(phrase, layout)


class TestTheMarkedQuotationCount(Harness, unittest.TestCase):
    """gate-WG8 residual — the lint alone counts the marked quotations on the site.

    A second ``ethos-canonical`` block on ``ethos.md`` passed this lint and was refused only by
    the control suite's site-wide exactly-one test. The lint counts the marked blocks itself
    now, so a second copy does not rest on another check to notice it.
    """

    OPENING = '<pre id="ethos-canonical" markdown="0" data-quoted="operator-authored">'

    def test_negative_a_second_copy_of_the_exempt_block_is_refused_by_the_lint(self) -> None:
        def mutate(root: Path) -> None:
            text = (root / "ethos.md").read_text(encoding="utf-8")
            self.assertIn(self.OPENING, text)
            start = text.index(self.OPENING)
            block = text[start : text.index("</pre>", start) + len("</pre>")]
            self.edit(root, "ethos.md", "  <h2", block + "\n  <h2")

        problems = self.broken(mutate)
        self.assertTrue(
            any(
                "marked data-quoted" in problem and "has to match the enumeration" in problem
                for problem in problems
            ),
            problems,
        )

    def test_the_count_is_the_enumeration_on_the_repository(self) -> None:
        marked = 0
        for name in PAGES:
            text = (REPO_ROOT / name).read_text(encoding="utf-8")
            marked += len(lint_claims.QUOTED_OPEN.findall(text))
        self.assertEqual(len(lint_claims.EXEMPT_QUOTATIONS), marked)


# AT-08 and the rule docs/claims.yaml states for a restricted shape: while the operator's
# dated claim inventory is not accepted, a restricted shape is written as a statement of
# intent with the owner of the next step named. Factory's scripted AT-08 pass over the built
# site found two statements of what is not available that rendered no control and named
# nobody, while the neighbouring blocks on the same pages already named the owner. These
# controls read the source pages, so they hold before and after the site is built.
ENTRANCE_PAGES = ("index.md", "worksheet.md", "developers.md")
OWNER_PHRASES = ("Who owns", "Owner of")
CONTROL_TAGS = ("button", "input", "select")
WORKSHEET_PROSE = ("Creating one is a later decision", "not offered by this page")

# The owner clause as a page writes it, wrapped or not: the pages wrap their prose, so the
# clause a reader reads as one sentence may carry a newline and an indent in the source.
OWNER_CLAUSE = re.compile(r"Who owns[^.]*?Theory\s+Cloud\.", re.DOTALL)

VOID_TAGS = frozenset({"area", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source"})


class _Blocks(HTMLParser):
    """Collect each ``<p>`` block of a source page: its attributes, tags, links and text.

    The pages carry their claim regions as raw HTML inside Markdown, so the text a reader
    meets is in the source page already and needs no build to be read.
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.blocks: list[dict] = []
        self._current: dict | None = None
        self._depth = 0

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "p" and self._current is None:
            self._current = {
                "attrs": attributes,
                "tags": [],
                "labels": [],
                "links": [],
                "text": [],
            }
            self._depth = 1
            return
        if self._current is None:
            return
        self._current["tags"].append(tag)
        if tag not in VOID_TAGS:
            self._depth += 1
        if "data-label" in attributes:
            self._current["labels"].append(attributes["data-label"])
        if tag == "a" and attributes.get("href"):
            self._current["links"].append(attributes["href"])

    def handle_endtag(self, tag):
        if self._current is None:
            return
        if tag == "p" and self._depth == 1:
            block = self._current
            block["text"] = " ".join("".join(block["text"]).split())
            self.blocks.append(block)
            self._current = None
            self._depth = 0
            return
        if tag not in VOID_TAGS:
            self._depth = max(0, self._depth - 1)

    def handle_data(self, data):
        if self._current is not None:
            self._current["text"].append(data)


def parse_blocks(text: str) -> list[dict]:
    """The ``<p>`` blocks of one source page, in document order."""
    parser = _Blocks()
    parser.feed(text)
    parser.close()
    return parser.blocks


def is_claim(block: dict) -> bool:
    return "claim" in (block["attrs"].get("class") or "").split()


def names_an_owner(block: dict) -> bool:
    return any(phrase in block["text"] for phrase in OWNER_PHRASES)


def ownerless_unavailable_claims(text: str) -> list[str]:
    """The unavailable claim regions of a page that name no owner of the next step."""
    return [
        block["attrs"].get("data-claim", "(unlabelled claim)")
        for block in parse_blocks(text)
        if is_claim(block) and "unavailable" in block["labels"] and not names_an_owner(block)
    ]


def ownerless_prose(text: str, phrase: str) -> list[str]:
    """The paragraphs of a page carrying ``phrase`` that name no owner of the next step."""
    return [
        block["text"]
        for block in parse_blocks(text)
        if not is_claim(block) and phrase in block["text"] and not names_an_owner(block)
    ]


class TestUnavailableStatementsNameAnOwner(unittest.TestCase):
    """AT-08 step 3 — every statement of what is not available names the owner of the next step.

    THE-3966 and THE-3962: the homepage's account path and assistant-intent statements and the
    worksheet's two prose statements said what is not offered and stopped there, so a reader
    was left with no owner of the next real action. What the control refuses is the missing
    owner clause, not the wording around it: a control tag inside such a statement is refused
    too, because a statement of what is not available is prose with nobody to press.
    """

    def read(self, name: str) -> str:
        return (REPO_ROOT / name).read_text(encoding="utf-8")

    def unavailable_claims(self, name: str) -> list[dict]:
        return [
            block
            for block in parse_blocks(self.read(name))
            if is_claim(block) and "unavailable" in block["labels"]
        ]

    def test_every_unavailable_claim_names_the_owner_of_the_next_step(self) -> None:
        for name in ENTRANCE_PAGES:
            with self.subTest(page=name):
                self.assertEqual([], ownerless_unavailable_claims(self.read(name)))

    def test_no_unavailable_claim_renders_a_control(self) -> None:
        for name in ENTRANCE_PAGES:
            for block in self.unavailable_claims(name):
                for tag in CONTROL_TAGS:
                    with self.subTest(
                        page=name, claim=block["attrs"].get("data-claim"), tag=tag
                    ):
                        self.assertNotIn(tag, block["tags"])

    def test_the_scan_reads_the_statements_it_is_supposed_to_read(self) -> None:
        """Without this the owner test above could pass by finding nothing at all."""
        home = [block["attrs"].get("data-claim") for block in self.unavailable_claims("index.md")]
        self.assertGreaterEqual(len(home), 3, home)
        self.assertIn("home-account-path", home)
        self.assertIn("home-assistant-intent", home)
        self.assertIn("home-cost-availability", home)
        developer = [
            block["attrs"].get("data-claim") for block in self.unavailable_claims("developers.md")
        ]
        self.assertIn("developers-workspace-access", developer)
        self.assertEqual([], self.unavailable_claims("worksheet.md"))

    def test_the_worksheet_prose_statements_name_the_owner_of_the_next_step(self) -> None:
        for phrase in WORKSHEET_PROSE:
            blocks = [b for b in parse_blocks(self.read("worksheet.md")) if phrase in b["text"]]
            with self.subTest(phrase=phrase):
                self.assertEqual(1, len(blocks), f"expected one worksheet paragraph with {phrase!r}")
                self.assertTrue(names_an_owner(blocks[0]), blocks[0]["text"][:240])
                self.assertEqual([], ownerless_prose(self.read("worksheet.md"), phrase))

    def test_the_worksheet_prose_statements_render_no_control(self) -> None:
        for phrase in WORKSHEET_PROSE:
            for block in parse_blocks(self.read("worksheet.md")):
                if phrase not in block["text"]:
                    continue
                for tag in CONTROL_TAGS:
                    with self.subTest(phrase=phrase, tag=tag):
                        self.assertNotIn(tag, block["tags"])

    def test_the_workspace_access_paragraph_keeps_its_working_link(self) -> None:
        """A link that goes somewhere is a valid forward action; only a control is refused."""
        for block in parse_blocks(self.read("worksheet.md")):
            if "not offered by this page" in block["text"]:
                self.assertIn("/developers/#next", block["links"])
                return
        self.fail("no worksheet paragraph carries the workspace-access statement")

    def test_negative_an_unavailable_claim_with_no_owner_is_reported(self) -> None:
        text = self.read("index.md")
        self.assertGreaterEqual(len(OWNER_CLAUSE.findall(text)), 3, "no owner clause to remove")
        self.assertEqual([], ownerless_unavailable_claims(text))
        stripped = OWNER_CLAUSE.sub("", text)
        self.assertEqual(
            ["home-account-path", "home-cost-availability", "home-assistant-intent"],
            ownerless_unavailable_claims(stripped),
        )

    def test_negative_a_worksheet_statement_with_no_owner_is_reported(self) -> None:
        text = self.read("worksheet.md")
        self.assertEqual(2, len(OWNER_CLAUSE.findall(text)), "no owner clause to remove")
        for phrase in WORKSHEET_PROSE:
            with self.subTest(phrase=phrase):
                self.assertEqual([], ownerless_prose(text, phrase))
                self.assertEqual(1, len(ownerless_prose(OWNER_CLAUSE.sub("", text), phrase)))
