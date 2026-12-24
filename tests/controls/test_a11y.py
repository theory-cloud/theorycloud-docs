"""The accessibility and presentation check, including the negative cases.

The check reads the built pages and the stylesheet. These controls run it against this
repository's own build, then break one rule at a time in a temporary copy and confirm the
check says so.
"""

from __future__ import annotations

import io
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from tests.support import REPO_ROOT, load_module

check_a11y = load_module("scripts/docs/check_a11y.py")

CSS = REPO_ROOT / "assets" / "css" / "site.css"


class TestTheRepository(unittest.TestCase):
    def test_every_built_page_and_the_stylesheet_pass(self) -> None:
        problems, _ = check_a11y.check(REPO_ROOT / "_site", CSS)
        self.assertEqual([], problems)

    def test_the_check_covers_every_built_page(self) -> None:
        _, summary = check_a11y.check(REPO_ROOT / "_site", CSS)
        self.assertEqual(
            sorted(summary["pages"]),
            sorted(path.relative_to(REPO_ROOT / "_site").as_posix()
                   for path in (REPO_ROOT / "_site").rglob("*.html")),
        )
        self.assertGreaterEqual(len(summary["pages"]), 4)
        self.assertIn("ethos/index.html", summary["pages"])

    def test_the_lowest_contrast_pair_clears_the_floor(self) -> None:
        _, summary = check_a11y.check(REPO_ROOT / "_site", CSS)
        self.assertGreaterEqual(summary["lowest"][2], check_a11y.CONTRAST_FLOOR)

    def test_steel_is_never_a_text_colour(self) -> None:
        css = CSS.read_text(encoding="utf-8")
        problems, _ = check_a11y.check_stylesheet(css)
        self.assertEqual([], problems)
        self.assertNotIn("color: var(--steel)", css)

    def test_the_contrast_arithmetic_is_the_wcag_one(self) -> None:
        self.assertAlmostEqual(21.0, check_a11y.contrast("#FFFFFF", "#000000"), places=2)
        self.assertAlmostEqual(1.0, check_a11y.contrast("#123456", "#123456"), places=2)
        self.assertLess(check_a11y.contrast("#6F7D95", "#081226"), 4.5)

    def test_the_scripted_journeys_are_committed_and_not_claimed_as_run(self) -> None:
        journeys = (REPO_ROOT / "docs" / "a11y" / "at-journeys.md").read_text(encoding="utf-8")
        for journey in ("AT-01", "AT-02", "AT-03", "AT-04", "AT-05", "AT-06", "AT-07", "AT-08"):
            self.assertIn(journey, journeys)
        self.assertIn("not yet executed", journeys)


class TestThePageRules(unittest.TestCase):
    def broken(self, page: str, mutate) -> list[str]:
        with tempfile.TemporaryDirectory() as tmp:
            site = Path(tmp) / "_site"
            shutil.copytree(REPO_ROOT / "_site", site)
            path = site / page
            text = path.read_text(encoding="utf-8")
            updated = mutate(text)
            self.assertNotEqual(text, updated, "the mutation changed nothing")
            path.write_text(updated, encoding="utf-8")
            problems, _ = check_a11y.check(site, CSS)
            return problems

    def test_negative_a_page_with_no_language_fails(self) -> None:
        problems = self.broken(
            "index.html", lambda text: text.replace('<html lang="en">', "<html>", 1)
        )
        self.assertTrue(any("no lang attribute" in problem for problem in problems), problems)

    def test_negative_a_page_with_no_title_fails(self) -> None:
        problems = self.broken(
            "index.html",
            lambda text: text.replace(
                text[text.index("<title>") : text.index("</title>") + len("</title>")], ""
            ),
        )
        self.assertTrue(any("no non-empty title" in problem for problem in problems), problems)

    def test_negative_a_second_first_level_heading_fails(self) -> None:
        problems = self.broken(
            "ethos/index.html",
            lambda text: text.replace("<h2", "<h1>repeated</h1><h2", 1),
        )
        self.assertTrue(any("first-level heading" in problem for problem in problems), problems)

    def test_negative_a_skipped_heading_level_fails(self) -> None:
        problems = self.broken(
            "index.html",
            lambda text: text.replace("<h2", "<h4>skipped</h4><h2", 1),
        )
        self.assertTrue(any("a level is skipped" in problem for problem in problems), problems)

    def test_negative_a_viewport_that_caps_zoom_fails(self) -> None:
        problems = self.broken(
            "index.html",
            lambda text: text.replace(
                'content="width=device-width, initial-scale=1"',
                'content="width=device-width, initial-scale=1, maximum-scale=1, user-scalable=no"',
                1,
            ),
        )
        self.assertTrue(any("user-scalable=no" in problem for problem in problems), problems)
        self.assertTrue(any("caps zoom" in problem for problem in problems), problems)

    def test_negative_no_skip_link_fails(self) -> None:
        problems = self.broken(
            "index.html", lambda text: text.replace('class="skip-link"', 'class="skipped"', 1)
        )
        self.assertTrue(any("no skip link" in problem for problem in problems), problems)

    def test_negative_a_main_landmark_that_cannot_take_focus_fails(self) -> None:
        """Product's observation: the skip link scrolled to #main and left focus on the body."""
        problems = self.broken(
            "index.html", lambda text: text.replace(' tabindex="-1"', "", 1)
        )
        self.assertTrue(
            any("the main landmark is not focusable" in problem for problem in problems), problems
        )

    def test_negative_an_image_with_no_alt_fails(self) -> None:
        problems = self.broken(
            "index.html",
            lambda text: text.replace(' alt=""', "", 1),
        )
        self.assertTrue(any("no alt attribute" in problem for problem in problems), problems)

    def test_negative_a_navigation_landmark_with_no_name_fails(self) -> None:
        problems = self.broken(
            "index.html",
            lambda text: text.replace('<nav class="actions" aria-label="Ways to start"',
                                      '<nav class="actions"', 1),
        )
        self.assertTrue(
            any("no accessible name" in problem for problem in problems), problems
        )

    def test_negative_a_table_with_no_caption_fails(self) -> None:
        problems = self.broken(
            "worksheet/index.html",
            lambda text: text.replace("<caption>", "<p>", 1).replace("</caption>", "</p>", 1),
        )
        self.assertTrue(any("no caption" in problem for problem in problems), problems)

    def test_negative_a_header_cell_with_no_scope_fails(self) -> None:
        problems = self.broken(
            "index.html", lambda text: text.replace('<th scope="col">', "<th>", 1)
        )
        self.assertTrue(any("no scope attribute" in problem for problem in problems), problems)

    def test_negative_a_form_control_with_no_label_fails(self) -> None:
        problems = self.broken(
            "worksheet/index.html",
            lambda text: text.replace("<label", "<span", 1).replace("</label>", "</span>", 1),
        )
        self.assertTrue(any("no label" in problem for problem in problems), problems)

    def test_negative_a_link_with_no_audible_text_fails(self) -> None:
        problems = self.broken(
            "index.html",
            lambda text: text.replace('href="/worksheet/">Try an example</a>',
                                      'href="/worksheet/"></a>', 1),
        )
        self.assertTrue(
            any("no text a reader can hear" in problem for problem in problems), problems
        )

    def test_negative_a_disabled_control_fails(self) -> None:
        problems = self.broken(
            "developers/index.html",
            lambda text: text.replace("<h2", "<button disabled>Request access</button><h2", 1),
        )
        self.assertTrue(any("is disabled" in problem for problem in problems), problems)

    def test_negative_aria_disabled_fails(self) -> None:
        problems = self.broken(
            "developers/index.html",
            lambda text: text.replace("<h2", '<span aria-disabled="true">Nope</span><h2', 1),
        )
        self.assertTrue(any("aria-disabled" in problem for problem in problems), problems)

    def test_negative_a_positive_tabindex_fails(self) -> None:
        problems = self.broken(
            "index.html",
            lambda text: text.replace('<a class="skip-link"', '<a tabindex="3" class="skip-link"', 1),
        )
        self.assertTrue(any("positive tabindex" in problem for problem in problems), problems)

    def test_negative_autofocus_fails(self) -> None:
        problems = self.broken(
            "worksheet/index.html",
            lambda text: text.replace("<textarea", "<textarea autofocus", 1),
        )
        self.assertTrue(any("autofocus" in problem for problem in problems), problems)

    def test_negative_a_meta_refresh_fails(self) -> None:
        problems = self.broken(
            "index.html",
            lambda text: text.replace(
                "</head>", '<meta http-equiv="refresh" content="5"></head>', 1
            ),
        )
        self.assertTrue(any("meta refresh" in problem for problem in problems), problems)


class TestTheStylesheetRules(unittest.TestCase):
    def problems(self, mutate) -> list[str]:
        css = CSS.read_text(encoding="utf-8")
        updated = mutate(css)
        self.assertNotEqual(css, updated, "the mutation changed nothing")
        problems, _ = check_a11y.check_stylesheet(updated)
        return problems

    def test_negative_a_text_colour_with_no_background_fails(self) -> None:
        problems = self.problems(
            lambda css: css.replace(
                ".hint {\n  font-size: 0.9375rem;\n  background-color: var(--midnight);\n",
                ".hint {\n  font-size: 0.9375rem;\n",
                1,
            )
        )
        self.assertTrue(
            any("sets color without background-color" in problem for problem in problems),
            problems,
        )

    def test_negative_a_pair_under_the_floor_fails(self) -> None:
        problems = self.problems(
            lambda css: css.replace(
                ".muted {\n  background-color: var(--midnight);\n  color: var(--mist);",
                ".muted {\n  background-color: var(--midnight);\n  color: var(--steel);",
                1,
            )
        )
        self.assertTrue(any("Steel as a text" in problem for problem in problems), problems)
        self.assertTrue(any("under the 4.5:1 floor" in problem for problem in problems), problems)

    def test_negative_a_width_wider_than_the_reflow_floor_fails(self) -> None:
        problems = self.problems(
            lambda css: css.replace(
                ".table-wrap {\n", ".table-wrap {\n  min-width: 720px;\n", 1
            )
        )
        self.assertTrue(any("wider than 320 CSS px" in problem for problem in problems), problems)

    def test_negative_a_scrolling_table_with_no_sticky_row_heading_fails(self) -> None:
        """Product's W4: at 320 px the run's name left view before the last column."""
        problems = self.problems(
            lambda css: css.replace("position: sticky;", "position: static;", 1)
        )
        self.assertTrue(any("position: sticky" in problem for problem in problems), problems)

    def test_the_sticky_column_owns_its_ground_and_its_dividers(self) -> None:
        """Product's round-4 320 px finding, held without a browser.

        A browser sweep found that at 320 px the sticky run column lost both of its borders the
        moment the table scrolled: a collapsed border belongs to the table, so it travelled away
        with the scrolled cells and the run's name was left touching a half-scrolled number.
        The stylesheet now separates the borders and gives the sticky cell its own, and these
        controls hold that so the regression cannot come back unnoticed.
        """
        css = CSS.read_text(encoding="utf-8")
        problems, _ = check_a11y.check_stylesheet(css)
        self.assertEqual([], problems)
        self.assertIn("border-collapse: separate;", css)
        self.assertNotIn("border-collapse: collapse;", css)
        sticky = css[css.index('.table-wrap th[scope="row"]') :]
        self.assertIn("position: sticky;", sticky)
        self.assertIn("background-color: var(--container);", sticky)
        self.assertIn("border-right: 1px solid var(--steel);", sticky)

    def test_negative_a_collapsed_border_on_the_sticky_table_fails(self) -> None:
        problems = self.problems(
            lambda css: css.replace("border-collapse: separate;", "border-collapse: collapse;", 1)
        )
        self.assertTrue(
            any(
                "a collapsed border belongs to the table" in problem for problem in problems
            ),
            problems,
        )

    def test_negative_a_sticky_heading_with_no_border_of_its_own_fails(self) -> None:
        problems = self.problems(
            lambda css: css.replace(
                '  z-index: 2;\n  background-color: var(--container);\n'
                "  border-right: 1px solid var(--steel);\n}",
                "  z-index: 2;\n  background-color: var(--container);\n}",
                1,
            )
        )
        self.assertTrue(
            any("sets no border of its own" in problem for problem in problems), problems
        )

    def test_negative_a_see_through_sticky_ground_fails(self) -> None:
        problems = self.problems(
            lambda css: css.replace(
                '  z-index: 2;\n  background-color: var(--container);',
                "  z-index: 2;\n  background-color: rgba(17, 30, 56, 0.5);",
                1,
            )
        )
        self.assertTrue(
            any("sets no opaque background-color" in problem for problem in problems), problems
        )

    def test_negative_no_reduced_motion_block_fails(self) -> None:
        problems = self.problems(
            lambda css: css.replace("@media (prefers-reduced-motion: reduce)", "@media screen", 1)
        )
        self.assertTrue(any("prefers-reduced-motion" in problem for problem in problems), problems)

    def test_negative_no_pre_wrap_fails(self) -> None:
        problems = self.problems(
            lambda css: css.replace("white-space: pre-wrap;", "white-space: pre;", 1)
        )
        self.assertTrue(any("pre-wrap" in problem for problem in problems), problems)

    def test_negative_a_colour_that_is_not_resolvable_fails(self) -> None:
        problems = self.problems(
            lambda css: css.replace(
                ".muted {\n  background-color: var(--midnight);\n  color: var(--mist);",
                ".muted {\n  background-color: var(--midnight);\n  color: var(--not-defined);",
                1,
            )
        )
        self.assertTrue(
            any("not a resolvable hex or custom property" in problem for problem in problems),
            problems,
        )


class TestTheComparisonLayout(unittest.TestCase):
    """Product's round-5 finding, held without a browser.

    At 320 CSS px the spend values sat partly under a fixed run identifier, and the clip counts
    did the same. The comparison tables now put the two runs beside each other and their row
    headings no longer float above the values: the rule that made a row heading sticky for a
    scrolling table is answered, for the comparison layout only, by a rule that leaves it in the
    flow, and the columns are fixed so a value cannot push its column wider than the container.
    """

    def problems(self, mutate) -> list[str]:
        css = CSS.read_text(encoding="utf-8")
        updated = mutate(css)
        self.assertNotEqual(css, updated, "the mutation changed nothing")
        problems, _ = check_a11y.check_stylesheet(updated)
        return problems

    def test_the_comparison_rules_are_in_the_stylesheet(self) -> None:
        css = CSS.read_text(encoding="utf-8")
        problems: list[str] = []
        check_a11y.check_comparison_metrics(css, problems)
        self.assertEqual([], problems)
        self.assertIn(".table-wrap.compare-metrics th[scope=\"row\"] {", css)
        self.assertIn("table-layout: fixed;", css)
        # The scrolling table's sticky rule is still the only sticky rule in the file, and it
        # still comes first, so the comparison override cannot be mistaken for it.
        self.assertEqual(1, css.count("position: sticky;"))
        self.assertLess(
            css.index(".table-wrap th[scope=\"row\"]"),
            css.index(".table-wrap.compare-metrics th[scope=\"row\"]"),
        )

    def test_negative_a_comparison_row_heading_that_floats_again_fails(self) -> None:
        problems = self.problems(
            lambda css: css.replace("position: static;", "position: sticky;", 1)
        )
        self.assertTrue(
            any(
                "the comparison table's `th[scope=\"row\"]` rule sets position 'sticky'"
                in problem
                for problem in problems
            ),
            problems,
        )
        self.assertTrue(
            any("makes a cell sticky" in problem for problem in problems), problems
        )

    def test_negative_a_comparison_table_without_fixed_columns_fails(self) -> None:
        problems = self.problems(
            lambda css: css.replace("table-layout: fixed;", "table-layout: auto;", 1)
        )
        self.assertTrue(
            any(
                "the comparison table sets table-layout 'auto'" in problem
                for problem in problems
            ),
            problems,
        )

    def test_negative_a_comparison_rule_with_no_row_heading_rule_fails(self) -> None:
        problems = self.problems(
            lambda css: css.replace(
                '.table-wrap.compare-metrics th[scope="row"] {', ".table-wrap.compare-metrics x {", 1
            )
        )
        self.assertTrue(
            any(
                "the comparison table's `th[scope=\"row\"]` rule sets position 'nothing'"
                in problem
                for problem in problems
            ),
            problems,
        )


class TestTheCommand(unittest.TestCase):
    def test_the_command_passes_on_the_repository(self) -> None:
        with redirect_stdout(io.StringIO()) as out:
            code = check_a11y.main([])
        self.assertEqual(0, code, out.getvalue())
        self.assertIn("a11y: PASS", out.getvalue())
        self.assertIn("lowest", out.getvalue())

    def test_a_missing_site_exits_two(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()) as out:
            code = check_a11y.main(["--site", str(Path(tmp) / "nowhere")])
            self.assertEqual(2, code)
            self.assertIn("built site is missing", out.getvalue())

    def test_a_missing_stylesheet_exits_two(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()) as out:
            code = check_a11y.main(["--css", str(Path(tmp) / "nowhere.css")])
            self.assertEqual(2, code)
            self.assertIn("stylesheet is missing", out.getvalue())

    def test_a_failing_page_exits_one(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()) as out:
            site = Path(tmp) / "_site"
            shutil.copytree(REPO_ROOT / "_site", site)
            index = site / "index.html"
            index.write_text(
                index.read_text(encoding="utf-8").replace('<html lang="en">', "<html>", 1),
                encoding="utf-8",
            )
            code = check_a11y.main(["--site", str(site), "--css", str(CSS)])
            self.assertEqual(1, code)
            self.assertIn("a11y: FAIL", out.getvalue())
            self.assertIn("no lang attribute", out.getvalue())
