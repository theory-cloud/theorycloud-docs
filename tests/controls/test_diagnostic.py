"""The developer diagnostic's fixture and expected results, including the negative cases.

The diagnostic promises a developer that two rankings can be reproduced in their own tool from
two synthetic rows. These controls hold the arithmetic on unseen rows, require the fixture
printed on the page to equal the committed fixture, and prove that a wrong number, a wrong
winner, a drifted fixture and a form all fail.
"""

from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

from tests.support import REPO_ROOT, load_module

diagnostic = load_module("scripts/docs/check_diagnostic.py")

PAGE = REPO_ROOT / "developers.md"
FIXTURE = REPO_ROOT / "tests" / "fixtures" / "developers" / "cost-fixture.csv"


class TestTheArithmetic(unittest.TestCase):
    def test_the_two_metrics_answer_differently_on_the_same_rows(self) -> None:
        row_a = {"run": "A", "usd": "120", "generated": "100", "accepted": "90"}
        row_b = {"run": "B", "usd": "120", "generated": "150", "accepted": "75"}
        self.assertEqual("$1.20", diagnostic.cost_for(row_a, "per-generated"))
        self.assertEqual("$0.80", diagnostic.cost_for(row_b, "per-generated"))
        self.assertEqual("$1.33", diagnostic.cost_for(row_a, "per-accepted"))
        self.assertEqual("$1.60", diagnostic.cost_for(row_b, "per-accepted"))
        self.assertEqual(
            "B", diagnostic.winner_for({"A": "$1.20", "B": "$0.80"})
        )
        self.assertEqual(
            "A", diagnostic.winner_for({"A": "$1.33", "B": "$1.60"})
        )

    def test_unseen_rows(self) -> None:
        row = {"run": "C", "usd": "300", "generated": "400", "accepted": "12"}
        self.assertEqual("$0.75", diagnostic.cost_for(row, "per-generated"))
        self.assertEqual("$25.00", diagnostic.cost_for(row, "per-accepted"))
        row = {"run": "D", "usd": "10", "generated": "3", "accepted": "0"}
        self.assertEqual("$3.33", diagnostic.cost_for(row, "per-generated"))
        self.assertEqual("no usable clips", diagnostic.cost_for(row, "per-accepted"))
        self.assertEqual(
            "withheld", diagnostic.winner_for({"C": "$0.75", "D": "no usable clips"})
        )

    def test_a_tie_is_not_a_winner(self) -> None:
        self.assertEqual("tie", diagnostic.winner_for({"A": "$1.00", "B": "$1.00"}))


class TestThePage(unittest.TestCase):
    def broken(self, old: str, new: str, fixture: Path = FIXTURE) -> list[str]:
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / "developers.md"
            shutil.copyfile(PAGE, copy)
            text = copy.read_text(encoding="utf-8")
            self.assertIn(old, text)
            copy.write_text(text.replace(old, new, 1), encoding="utf-8")
            return diagnostic.check(copy, fixture)

    def test_the_diagnostic_passes(self) -> None:
        self.assertEqual([], diagnostic.check(PAGE, FIXTURE))

    def test_negative_a_wrong_cost_fails(self) -> None:
        problems = self.broken("<td>$0.80</td>", "<td>$0.75</td>")
        self.assertTrue(any("states '$0.75'" in problem for problem in problems), problems)

    def test_negative_a_wrong_winner_fails(self) -> None:
        problems = self.broken(
            'data-claim="developers-per-generated" data-winner="B"',
            'data-claim="developers-per-generated" data-winner="A"',
        )
        self.assertTrue(any("states winner 'A'" in problem for problem in problems), problems)

    def test_negative_a_drifted_fixture_fails(self) -> None:
        problems = self.broken("B,120,150,75", "B,120,150,76")
        self.assertTrue(
            any("differs from cost-fixture.csv" in problem for problem in problems), problems
        )

    def test_negative_a_missing_metric_table_fails(self) -> None:
        problems = self.broken('data-metric="per-accepted"', 'data-metric-x="per-accepted"')
        self.assertTrue(any("per-accepted" in problem for problem in problems), problems)

    def test_negative_a_form_fails(self) -> None:
        problems = self.broken("</textarea>", "</textarea>\n  <form></form>")
        self.assertTrue(any("a form element" in problem for problem in problems), problems)

    def test_the_committed_fixture_is_the_page_fixture(self) -> None:
        """The fixture a developer copies is the file a control reproduces."""
        self.assertTrue(FIXTURE.is_file())
        self.assertEqual(
            "run,usd,generated,accepted\nA,120,100,90\nB,120,150,75",
            FIXTURE.read_text(encoding="utf-8").strip(),
        )


class TestWhatAMatchEstablishes(unittest.TestCase):
    """Product's round-4 finding: the page contradicted its own next instruction.

    Two rankings are both correct on the same two rows. A report that matches one of them points
    at a metric; only the metric's own definition confirms it. The page said a report showing one
    of them "has told you which metric it counts", and then told the reader to check the
    definition. A match suggests; it does not establish.
    """

    OVERCLAIM = "has told you which metric it counts"

    def broken(self, old, new: str = "") -> list[str]:
        pairs = old if isinstance(old, list) else [(old, new)]
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / "developers.md"
            shutil.copyfile(PAGE, copy)
            text = copy.read_text(encoding="utf-8")
            for before, after in pairs:
                self.assertIn(before, text)
                text = text.replace(before, after, 1)
            copy.write_text(text, encoding="utf-8")
            return diagnostic.check(copy, FIXTURE)

    def test_the_page_says_a_match_suggests_the_metric(self) -> None:
        text = PAGE.read_text(encoding="utf-8")
        self.assertNotIn(self.OVERCLAIM, text)
        self.assertIn("suggests</strong> which metric it counts; it does not", text)
        self.assertIn("check the definition before", text)
        self.assertEqual([], diagnostic.check(PAGE, FIXTURE))

    def test_negative_the_overclaim_sentence_fails(self) -> None:
        problems = self.broken(
            "it does not\n  establish it.",
            f"and a report that shows one of them {self.OVERCLAIM}.",
        )
        self.assertTrue(
            any("a matching result settles the metric" in problem for problem in problems),
            problems,
        )

    def test_negative_a_page_that_does_not_say_a_match_suggests_fails(self) -> None:
        problems = self.broken(
            "suggests</strong> which metric it counts", "confirms</strong> which metric it counts"
        )
        self.assertTrue(
            any("no paragraph says a matching result suggests" in problem for problem in problems),
            problems,
        )

    def test_negative_a_page_that_does_not_send_the_reader_to_the_definition_fails(self) -> None:
        problems = self.broken([
            ("so check the definition before\n  you rely on the number.", "so the number is all you need."),
            ("check the report's metric definition before changing any code.",
             "change the code straight away."),
            ("Read the metric's own definition in your report:",
             "Look at the numbers in your report:"),
        ])
        self.assertTrue(
            any("does not send the reader to the metric's own definition" in problem
                for problem in problems),
            problems,
        )


if __name__ == "__main__":
    unittest.main()
