"""The Framecheck worksheet's arithmetic and its promises, including the negative cases.

The worksheet is a static page, so its arithmetic is not a service and not prose: the checker
re-computes every case from the numbers printed on the page. These controls hold the rule
itself on unseen samples — including the zero-qualifying-clips and the missing-score cases —
and prove that a page which printed a wrong number, a zero price, a winner where the rule
withholds one, or the word "saved" fails.

Product's round-5 walk found the numbers themselves obscured at 320 CSS px: the spend values
sat partly under a fixed run identifier, and the clip counts did the same. So each case table
now stands as `Metric | Run A | Run B` — one metric per row, both runs beside it, inside the
comparison layout — and these controls hold that shape as well as the arithmetic.
"""

from __future__ import annotations

import re
import shutil
import tempfile
import unittest
from pathlib import Path

from tests.support import REPO_ROOT, load_module

worksheet = load_module("scripts/docs/check_worksheet.py")

PAGE = REPO_ROOT / "worksheet.md"


class TestTheRule(unittest.TestCase):
    """The arithmetic on unseen samples, independent of the page."""

    def test_cost_per_usable_clip_rounds_only_the_result(self) -> None:
        self.assertEqual("$1.33", worksheet.cost_per_usable(120, 90, 0))
        self.assertEqual("$1.60", worksheet.cost_per_usable(120, 75, 0))

    def test_unseen_samples(self) -> None:
        cases = [
            (200, 3, "$66.67"),     # a third rounds up at the second decimal
            (100, 8, "$12.50"),     # an exact half
            (250, 3, "$83.33"),     # a third rounds down
            (10, 8, "$1.25"),       # small numbers
            (1000, 1, "$1000.00"),  # a single qualifying clip
            (120, 100, "$1.20"),    # every clip qualifies
        ]
        for spend, qualifying, expected in cases:
            self.assertEqual(
                expected, worksheet.cost_per_usable(spend, qualifying, 0),
                f"{spend} over {qualifying}",
            )

    def test_zero_qualifying_clips_has_no_price(self) -> None:
        """Never a zero price: a zero would read as free when it means nothing qualified."""
        self.assertEqual("no usable clips", worksheet.cost_per_usable(120, 0, 0))
        self.assertNotIn("$", worksheet.cost_per_usable(120, 0, 0))

    def test_a_missing_score_withholds_that_run(self) -> None:
        self.assertEqual("withheld", worksheet.cost_per_usable(120, 70, 10))
        self.assertEqual("withheld", worksheet.cost_per_usable(120, 90, 10))

    def test_the_range_a_missing_score_leaves_open(self) -> None:
        """The two prices a run lies between: every unscored clip qualifies, or none does."""
        self.assertEqual(("$1.71", "$1.50"), worksheet.price_range(120, 70, 10))
        self.assertIsNone(worksheet.price_range(120, 75, 0), "a complete score has no range")
        self.assertIsNone(worksheet.price_range(120, 0, 10), "no qualifying clip has no price")

    def test_the_winner_is_withheld_when_the_rule_withholds(self) -> None:
        rows = [{"run": "A", "cost": "withheld"}, {"run": "B", "cost": "$1.60"}]
        self.assertEqual("withheld", worksheet.winner_for(rows))
        rows = [{"run": "A", "cost": "no usable clips"}, {"run": "B", "cost": "$1.60"}]
        self.assertEqual("withheld", worksheet.winner_for(rows))
        rows = [{"run": "A", "cost": "$1.33"}, {"run": "B", "cost": "$1.60"}]
        self.assertEqual("A", worksheet.winner_for(rows))
        rows = [{"run": "A", "cost": "$1.33"}, {"run": "B", "cost": "$1.33"}]
        self.assertEqual("tie", worksheet.winner_for(rows))


class TestThePage(unittest.TestCase):
    def test_the_worksheet_passes(self) -> None:
        self.assertEqual([], worksheet.check(PAGE))

    def broken(self, old: str, new: str) -> list[str]:
        """A copy of the real page with one exact change, checked."""
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / "worksheet.md"
            shutil.copyfile(PAGE, copy)
            text = copy.read_text(encoding="utf-8")
            self.assertIn(old, text)
            copy.write_text(text.replace(old, new, 1), encoding="utf-8")
            return worksheet.check(copy)

    def test_negative_a_wrong_cost_fails(self) -> None:
        problems = self.broken("<td>$1.33</td>", "<td>$1.30</td>")
        self.assertTrue(any("states '$1.30'" in problem for problem in problems), problems)

    def test_negative_a_zero_price_fails(self) -> None:
        problems = self.broken("<td>no usable clips</td>", "<td>$0.00</td>")
        self.assertTrue(any("zero price" in problem for problem in problems), problems)

    def test_negative_a_winner_where_the_rule_withholds_fails(self) -> None:
        problems = self.broken(
            'data-claim="worksheet-zero-result" data-winner="withheld"',
            'data-claim="worksheet-zero-result" data-winner="B"',
        )
        self.assertTrue(any("states winner 'B'" in problem for problem in problems), problems)

    def test_negative_a_missing_result_paragraph_fails(self) -> None:
        problems = self.broken(
            'data-claim="worksheet-missing-result" data-winner="withheld"',
            'data-claim="worksheet-missing-result"',
        )
        self.assertTrue(any("no result paragraph" in problem for problem in problems), problems)

    def test_negative_more_clips_scored_than_produced_fails(self) -> None:
        problems = self.broken("<td>150</td>", "<td>15</td>")
        self.assertTrue(any("of" in problem and "produced" in problem for problem in problems),
                        problems)

    def test_negative_the_word_saved_fails(self) -> None:
        problems = self.broken(
            "The page sends nothing anywhere.",
            "your comparison is saved here.",
        )
        self.assertTrue(any("nothing here saves anything" in problem for problem in problems), problems)

    def test_negative_a_form_fails(self) -> None:
        problems = self.broken("</textarea>", "</textarea>\n  <form></form>")
        self.assertTrue(any("a form element" in problem for problem in problems), problems)

    def test_negative_a_script_fails(self) -> None:
        problems = self.broken("</textarea>", "</textarea>\n  <script></script>")
        self.assertTrue(any("a script element" in problem for problem in problems), problems)

    def test_negative_an_external_address_fails(self) -> None:
        problems = self.broken(
            "The page sends nothing anywhere.",
            'The page sends nothing to <a href="https://example.test/">x</a>.',
        )
        self.assertTrue(any("external address" in problem for problem in problems), problems)

    def test_negative_two_cases_are_not_enough(self) -> None:
        problems = self.broken('data-case="missing"', 'data-x="missing"')
        self.assertTrue(any("case(s)" in problem for problem in problems), problems)


class TestTheWorkspaceAccessReference(unittest.TestCase):
    """The worksheet points at the page that describes workspace access, not at the homepage.

    The homepage never mentions workspace access; the developer page has a section on it. The
    reference is checked on the built site, because a fragment that names a section which is
    not there is a link a reader follows to nowhere.
    """

    def test_the_sentence_points_at_the_developer_page_section(self) -> None:
        text = PAGE.read_text(encoding="utf-8")
        self.assertIn(
            '<a href="/developers/#next">workspace access on the developer page</a>', text
        )
        self.assertNotIn("described on the", text)

    def test_the_anchor_resolves_on_the_built_site(self) -> None:
        text = PAGE.read_text(encoding="utf-8")
        match = re.search(r'href="(/developers/)#([^"]+)"', text)
        self.assertIsNotNone(match, "the worksheet has no anchored developer-page reference")
        path, anchor = match.group(1), match.group(2)
        built = REPO_ROOT / "_site" / path.strip("/") / "index.html"
        self.assertTrue(built.is_file(), f"{built} is not built; build the site first")
        self.assertIn(f'id="{anchor}"', built.read_text(encoding="utf-8"))


class TestTheWrittenOutArithmetic(unittest.TestCase):
    """The check-the-calculation panel and the tables are one set of numbers, written twice.

    A reader who follows the written-out division must arrive at the number the table prints.
    Each control changes one side and leaves the other alone: the panel alone, the table alone.
    """

    def broken(self, old: str, new: str) -> list[str]:
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / "worksheet.md"
            shutil.copyfile(PAGE, copy)
            text = copy.read_text(encoding="utf-8")
            self.assertIn(old, text)
            copy.write_text(text.replace(old, new, 1), encoding="utf-8")
            return worksheet.check(copy)

    def test_the_panel_and_the_tables_agree_on_the_page(self) -> None:
        self.assertEqual([], worksheet.check(PAGE))

    def test_negative_a_panel_result_changed_alone_fails(self) -> None:
        problems = self.broken(
            "A: $120 / 90 usable clips = $1.33", "A: $120 / 90 usable clips = $1.30"
        )
        self.assertTrue(
            any("the panel states '$1.30'" in problem for problem in problems), problems
        )

    def test_negative_a_panel_divisor_changed_alone_fails(self) -> None:
        problems = self.broken(
            "A: $120 / 90 usable clips = $1.33", "A: $120 / 95 usable clips = $1.33"
        )
        self.assertTrue(
            any(
                "the panel divides by 95 clips and the table says 90 scored" in problem
                for problem in problems
            ),
            problems,
        )

    def test_negative_a_table_figure_changed_alone_fails_in_the_panel_too(self) -> None:
        problems = self.broken("<td>$120</td>", "<td>$100</td>")
        self.assertTrue(
            any(
                "the panel divides $120 and the table says 100" in problem for problem in problems
            ),
            problems,
        )

    def test_negative_a_run_the_panel_does_not_write_out_fails(self) -> None:
        problems = self.broken("  B: $120 / 75 usable clips = $1.60\n", "")
        self.assertTrue(
            any(
                "case All scored: the table has run 'B' and the panel does not write it out"
                in problem
                for problem in problems
            ),
            problems,
        )

    def test_negative_a_panel_case_with_no_table_fails(self) -> None:
        problems = self.broken(
            "<caption>None qualify · one run has no clip scoring 4 or 5</caption>",
            "<caption>a second run summary</caption>",
        )
        self.assertTrue(
            any("names no case in its caption" in problem for problem in problems), problems
        )
        self.assertTrue(
            any(
                "the panel writes out the case 'None qualify' and no table carries it" in problem
                for problem in problems
            ),
            problems,
        )

    def test_negative_a_duplicate_caption_name_fails(self) -> None:
        """ADV-TD13-R1-F5 — two tables under one case name shadow the earlier one."""
        problems = self.broken(
            "<caption>None qualify · one run has no clip scoring 4 or 5</caption>",
            "<caption>All scored · one run has no clip scoring 4 or 5</caption>",
        )
        self.assertTrue(
            any("already names 'All scored'" in problem for problem in problems), problems
        )

    def test_negative_the_range_changed_alone_fails(self) -> None:
        problems = self.broken(
            "lies between $1.71 and $1.50, on both sides", "lies between $1.71 and $1.40, on both sides"
        )
        self.assertTrue(
            any("states the range $1.71 to $1.40" in problem for problem in problems), problems
        )

    def test_negative_a_straddle_claim_that_does_not_hold_fails(self) -> None:
        """The reason the page gives for withholding is itself arithmetic, so it is checked."""
        problems = self.broken("on both sides of B's $1.60", "on both sides of B's $1.50")
        self.assertTrue(
            any(
                "places the range on both sides of run B's $1.50 and the table says '$1.60'"
                in problem
                for problem in problems
            ),
            problems,
        )

    def test_negative_the_figures_that_straddled_nothing_fail(self) -> None:
        """The round-3 figures: at 90 qualifying clips the range is wholly below B's $1.60, so
        the withheld ranking taught a reader nothing about why it was withheld."""
        problems = self.broken("<td>70</td>", "<td>90</td>")
        self.assertTrue(
            any(
                "the panel states the range $1.71 to $1.50 and the rule gives $1.33 to $1.20"
                in problem
                for problem in problems
            ),
            problems,
        )
        self.assertTrue(
            any("falls on both sides of $1.60 and it does not" in problem for problem in problems),
            problems,
        )

    def test_negative_a_panel_line_that_is_not_arithmetic_fails(self) -> None:
        problems = self.broken(
            "A: $120 / 90 usable clips = $1.33", "A: run A is the better run"
        )
        self.assertTrue(
            any("neither a division nor an unscored-count line" in problem for problem in problems),
            problems,
        )


class TestTheTurningPoint(unittest.TestCase):
    """Product's round-4 question: how many of the unscored clips would have to qualify?

    The missing-score case withholds the ranking and prints the range; the reader's next
    question is the fair one. The page answers it in one sentence, and the sentence is copy, so
    the counts in it are re-derived here from the page's own figures.
    """

    SENTENCE = (
        "If five of the ten unscored clips qualify, the runs tie. "
        "If six or more qualify, A becomes cheaper."
    )

    def test_the_arithmetic_behind_the_sentence(self) -> None:
        """The three divisions the sentence rests on, at the page's own figures."""
        self.assertEqual("$1.60", worksheet.cost_per_usable(120, 75, 0))
        self.assertLess(
            worksheet.cost_per_usable(120, 76, 0), "$1.60",
            "six qualifying unscored clips must make run A cheaper",
        )
        self.assertGreater(
            worksheet.cost_per_usable(120, 70, 0), "$1.60",
            "with none of the ten qualifying, run A is dearer than run B",
        )

    def test_the_sentence_is_on_the_page_once_and_its_counts_are_re_derived(self) -> None:
        text = re.sub(r"\s+", " ", PAGE.read_text(encoding="utf-8"))
        self.assertEqual(1, text.count(self.SENTENCE))
        problems = worksheet.check(PAGE)
        self.assertEqual([], problems)

    def broken(self, old: str, new: str) -> list[str]:
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / "worksheet.md"
            shutil.copyfile(PAGE, copy)
            text = copy.read_text(encoding="utf-8")
            self.assertIn(old, text)
            copy.write_text(text.replace(old, new, 1), encoding="utf-8")
            return worksheet.check(copy)

    def test_negative_a_wrong_tie_count_fails(self) -> None:
        problems = self.broken("five of the ten unscored clips qualify", "four of the ten unscored clips qualify")
        self.assertTrue(
            any("the page's own figures say 5" in problem for problem in problems), problems
        )

    def test_negative_a_wrong_cheaper_count_fails(self) -> None:
        problems = self.broken("If six or more qualify", "If seven or more qualify")
        self.assertTrue(
            any("the page's own figures say 6" in problem for problem in problems), problems
        )

    def test_negative_the_sentence_missing_fails(self) -> None:
        problems = self.broken(
            "qualify, the runs tie.", "qualify, the two runs are level."
        )
        self.assertTrue(
            any("time(s); it states the turning point once" in problem for problem in problems),
            problems,
        )

    def test_negative_the_panel_without_the_turning_point_fails(self) -> None:
        problems = self.broken(
            "\n  If the ten unscored clips qualify: five of them = $120 / 75 = $1.60, so the runs tie; six or more = $120 / 76 = $1.58, so A is cheaper",
            "",
        )
        self.assertTrue(
            any("arithmetic panel does not carry the count at which the two runs tie" in problem
                for problem in problems),
            problems,
        )

    def test_negative_the_take_away_without_the_turning_point_fails(self) -> None:
        problems = self.broken(
            "If the ten unscored were filled in: five qualifying ties the runs, six or more makes A cheaper\n",
            "",
        )
        self.assertTrue(
            any("take-away text a reader copies does not carry the count" in problem
                for problem in problems),
            problems,
        )


class TestTheComparisonLayout(unittest.TestCase):
    """Product's round-5 finding: at 320 CSS px a value was partly hidden under a run's name.

    The three case tables now put the two runs beside each other — one metric per row — inside
    a wrapper that carries the comparison layout. These controls hold that shape, and hold that
    a table which drifted back to runs-down-the-side, lost a metric, renamed a run or stood
    outside the layout fails rather than being read as if it were still correct.
    """

    HEADER = ("Metric", "Run A", "Run B")
    METRICS = ("Spend", "Produced", "Qualified", "Unscored", "Cost per usable clip")

    def broken(self, old: str, new: str) -> list[str]:
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / "worksheet.md"
            shutil.copyfile(PAGE, copy)
            text = copy.read_text(encoding="utf-8")
            self.assertIn(old, text)
            copy.write_text(text.replace(old, new, 1), encoding="utf-8")
            return worksheet.check(copy)

    def test_every_case_table_puts_the_two_runs_beside_each_other(self) -> None:
        text = PAGE.read_text(encoding="utf-8")
        tables = re.findall(r"<table\b[^>]*data-case=\"[^\"]+\".*?</table>", text, re.S)
        self.assertEqual(3, len(tables), "the worksheet states three cases")
        for table in tables:
            headers = re.findall(r'<th scope="col">(.*?)</th>', table)
            self.assertEqual(list(self.HEADER), headers)
            metrics = re.findall(r'<th scope="row">(.*?)</th>', table)
            self.assertEqual(list(self.METRICS), metrics)
            for row in re.findall(r"<tr>(.*?)</tr>", table, re.S):
                if 'scope="col"' in row:
                    continue
                self.assertEqual(1, row.count('<th scope="row">'), row)
                self.assertEqual(2, row.count("<td>"), row)
        self.assertEqual(
            3, len(re.findall(r'<div class="table-wrap compare-metrics">', text))
        )

    def test_the_sample_case_reads_run_a_against_run_b_metric_by_metric(self) -> None:
        text = PAGE.read_text(encoding="utf-8")
        sample = re.search(r'<table\b[^>]*data-case="sample".*?</table>', text, re.S).group(0)
        rows = re.findall(
            r'<th scope="row">(.*?)</th>\s*<td>(.*?)</td>\s*<td>(.*?)</td>', sample, re.S
        )
        self.assertEqual(
            [
                ("Spend", "$120", "$120"),
                ("Produced", "100", "150"),
                ("Qualified", "90", "75"),
                ("Unscored", "0", "0"),
                ("Cost per usable clip", "$1.33", "$1.60"),
            ],
            rows,
        )

    def test_negative_a_wrong_run_header_fails(self) -> None:
        problems = self.broken(
            '<th scope="col">Run B</th>', '<th scope="col">Run C</th>'
        )
        self.assertTrue(
            any(
                "columns are ['Metric', 'Run A', 'Run C'], expected ['Metric', 'Run A', 'Run B']"
                in problem
                for problem in problems
            ),
            problems,
        )

    def test_negative_a_renamed_metric_row_fails(self) -> None:
        problems = self.broken(
            '<th scope="row">Qualified</th>', '<th scope="row">Usable</th>'
        )
        self.assertTrue(
            any("the metric 'Usable' is not one of" in problem for problem in problems), problems
        )
        self.assertTrue(
            any("the table states no ['Qualified'] row(s)" in problem for problem in problems),
            problems,
        )

    def test_negative_a_missing_metric_row_fails(self) -> None:
        problems = self.broken(
            '        <tr>\n          <th scope="row">Unscored</th>\n          <td>0</td>\n'
            "          <td>0</td>\n        </tr>\n",
            "",
        )
        self.assertTrue(
            any("the table states no ['Unscored'] row(s)" in problem for problem in problems),
            problems,
        )

    def test_negative_a_metric_row_stated_twice_fails(self) -> None:
        problems = self.broken(
            '<th scope="row">Unscored</th>\n          <td>0</td>\n          <td>0</td>',
            '<th scope="row">Spend</th>\n          <td>0</td>\n          <td>0</td>',
        )
        self.assertTrue(
            any("the metric 'Spend' is stated twice" in problem for problem in problems), problems
        )

    def test_negative_a_spend_with_no_dollar_sign_fails(self) -> None:
        problems = self.broken("<td>$120</td>", "<td>120</td>")
        self.assertTrue(
            any("is not a whole dollar amount" in problem for problem in problems), problems
        )

    def test_negative_a_row_with_one_value_cell_fails(self) -> None:
        problems = self.broken(
            '<th scope="row">Spend</th>\n          <td>$120</td>\n          <td>$120</td>',
            '<th scope="row">Spend</th>\n          <td>$120</td>',
        )
        self.assertTrue(
            any("the 'Spend' row has 1 value cell(s)" in problem for problem in problems),
            problems,
        )

    def test_negative_a_table_outside_the_comparison_layout_fails(self) -> None:
        problems = self.broken(
            '<div class="table-wrap compare-metrics">', '<div class="table-wrap">'
        )
        self.assertTrue(
            any("are not wrapped in" in problem for problem in problems), problems
        )


if __name__ == "__main__":
    unittest.main()
