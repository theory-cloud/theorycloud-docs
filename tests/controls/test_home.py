"""The homepage's own identity, its actions, and the line between platform and example.

Product's round-4 walk of the served homepage found that a visitor could conclude Theory Cloud
offers video-cost analysis: the page's one example was introduced before anything said what
Theory Cloud is building. These controls hold what the page now says, in the order a reader
meets it — what the platform is for, that Framecheck is a worked example of that approach and
not the definition of the product, and what this early preview offers today — and they hold the
reader-facing wording: no repository, no build check, no insider role and no internal evidence
class in the words a visitor reads.

Product's round-5 walk found the opposite fault on the same page: at 320 CSS px the visitor
pressed Page Down three times before reaching a button, because the philosophy sat between the
headline and the ways to start. So the order is now held from the headline outwards: the
headline, the identity sentence, the two buttons, and one line about what the preview asks of
a visitor — and the words between the headline and the buttons are counted rather than trusted.
The deeper explanation of the approach sits below the example, where a reader who has just seen
the judgment being exercised can read why it matters; and the site no longer says in words that
Theory Cloud is not a video cost-analysis service, because the page no longer leads a reader to
wonder. That denial returning is a regression these controls catch.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

from tests.support import REPO_ROOT

HOMEPAGE = REPO_ROOT / "index.md"
LAYOUT = REPO_ROOT / "_layouts" / "default.html"

# Product's own sentence, verbatim: the hero lead directly under the headline.
IDENTITY = (
    "Work with specialized AI agents to turn ideas into useful software, improve what you "
    "already have, and keep your team capable of changing it as the world changes."
)

# What the example is, before a reader can mistake it for the product. Both phrases sit in one
# paragraph, and that paragraph sits below the example table.
EXAMPLE_FRAMING = (
    "Framecheck is a worked example",
    "not the definition of Theory Cloud",
)

# Product's round-5 block, verbatim: the sentence a visitor reads straight after the buttons.
PREVIEW_LINE = (
    "Explore this preview without an account, upload or connection to your repository."
)

# Product's round-5 block, verbatim: the example's own heading and the question it opens with.
FRAMECHECK_HEADING = "Meet Framecheck"
FRAMECHECK_TAGLINE = (
    "Which video run gives you better value? Discover how defining success changes the answer."
)

# The two ways to start, and where each one goes. The labels and the addresses are the design
# language Product retained in round 4, so they are held exactly.
ACTIONS = (
    ("Try an example", "/worksheet/"),
    ("I have an existing app", "/developers/"),
)

# How many words may stand between the beginning of the headline and the ways to start. The
# page's own block is the headline and the identity sentence: 32 words, with the buttons next.
# A budget rather than a measurement, so a paragraph that creeps back in fails here.
HERO_WORDS = 60

# The deeper explanation of the approach, by its own opening words: it sits below the example.
PHILOSOPHY = "The aim is bigger than a better first draft"

# Good information architecture makes the clarification unnecessary, so the sentence that
# denied the misreading disappears with the misreading. It is not allowed back.
DENIAL = "cost-analysis"

# Words that read like internal review material to a visitor.
INTERNAL = (
    "Evidence: local",
    "Evidence: discovery",
    "in this repository",
    "this repository",
    "the operator",
    "fails the build",
    "build check",
)


def squeezed(fragment: str) -> str:
    return re.sub(r"\s+", " ", fragment).strip()


def plain(fragment: str) -> str:
    return squeezed(re.sub(r"<[^>]+>", " ", fragment))


def _heading(homepage: str) -> re.Match[str] | None:
    return re.search(r"<h1\b[^>]*>(.*?)</h1>", homepage, re.S)


def _actions_nav(homepage: str) -> re.Match[str] | None:
    return re.search(r'<nav\b[^>]*class="actions"[^>]*>', homepage)


def hero_words(homepage: str) -> int:
    """The words a visitor reads between the headline and the ways to start.

    The headline and the identity sentence are inside the count, because those are the words a
    reader passes on the way to a button. A page with no actions landmark has no count.
    """
    heading, nav = _heading(homepage), _actions_nav(homepage)
    if not heading or not nav or nav.start() <= heading.start():
        return -1
    return len(plain(homepage[heading.start() : nav.start()]).split())


def check(homepage: str, layout: str = "") -> list[str]:
    """What the homepage has to say, in the order a reader meets it."""
    problems: list[str] = []
    text = squeezed(homepage)

    problems.extend(_check_identity(text, homepage))
    problems.extend(_check_actions(homepage))
    problems.extend(_check_framecheck(homepage))
    problems.extend(_check_example(homepage))
    problems.extend(_check_depth(homepage))
    problems.extend(_check_no_denial(homepage))
    problems.extend(_check_preview(text))
    problems.extend(_check_words(homepage, layout))
    return problems


def _check_identity(text: str, homepage: str) -> list[str]:
    problems: list[str] = []
    heading = _heading(homepage)
    if not heading:
        return ["the homepage has no first-level heading to introduce the platform under"]
    if squeezed(homepage).count(IDENTITY) != 1:
        problems.append(
            "the homepage carries the sentence about working with specialized AI agents "
            f"{squeezed(homepage).count(IDENTITY)} time(s); it is the hero lead and is stated once"
        )
    after = homepage[heading.end() :]
    first = re.search(r"<(\w+)\b([^>]*)>(.*?)</\1>", after, re.S)
    if not first:
        problems.append("nothing follows the homepage's first-level heading")
        return problems
    if first.group(1) != "p" or "lede" not in (first.group(2) or ""):
        problems.append(
            "the first thing under the headline is "
            f"<{first.group(1)}> and it has to be the hero lead paragraph: the sentence that "
            "says what Theory Cloud is for comes before anything else on the page"
        )
    elif squeezed(plain(first.group(3))) != IDENTITY:
        problems.append(
            "the hero lead paragraph is not the sentence about working with specialized AI "
            f"agents: {squeezed(plain(first.group(3)))[:90]!r}"
        )
    return problems


def _check_actions(homepage: str) -> list[str]:
    """The ways to start come straight after the identity sentence, and soon after the headline.

    Product's round-5 finding was measured, not stylistic: at 320 CSS px a visitor pressed Page
    Down three times before reaching a button. So the order of the two elements that carry the
    actions is structural — nothing may sit between the hero lead and the `nav` — and the words
    before them are counted.
    """
    problems: list[str] = []
    heading, nav = _heading(homepage), _actions_nav(homepage)
    if not nav:
        problems.append(
            'the homepage has no ways to start: there is no <nav class="actions"> landmark '
            "carrying the two buttons"
        )
        return problems
    if heading and nav.start() < heading.start():
        problems.append(
            "the ways to start come before the headline; a visitor meets the buttons first"
        )
        return problems

    words = hero_words(homepage)
    if words > HERO_WORDS:
        problems.append(
            f"there are {words} words between the beginning of the headline and the ways to "
            f"start; the buttons follow the identity sentence, within {HERO_WORDS} words"
        )

    lede = re.search(r'<p class="lede"[^>]*>.*?</p>', homepage, re.S)
    if not lede:
        problems.append(
            "the homepage has no hero lead paragraph for the ways to start to follow"
        )
    elif not re.match(r"\s*<nav\b", homepage[lede.end() :]):
        problems.append(
            "something sits between the hero lead and the ways to start: the buttons follow "
            "the identity sentence directly, with no paragraph, heading or note in between"
        )

    end = homepage.find("</nav>", nav.start())
    block = homepage[nav.start() : end if end != -1 else len(homepage)]
    for label, href in ACTIONS:
        link = re.search(
            r'<a\b[^>]*href="%s"[^>]*>(.*?)</a>' % re.escape(href), block, re.S
        )
        if not link:
            problems.append(
                f"the ways to start do not offer {label!r}: there is no link to {href} in the "
                "actions landmark"
            )
        elif squeezed(plain(link.group(1))) != label:
            problems.append(
                f"the link to {href} reads {squeezed(plain(link.group(1)))!r}; the ways to "
                f"start offer {label!r}"
            )
    if end == -1:
        problems.append("the ways to start are never closed: the actions landmark has no </nav>")
        return problems

    following = re.match(r"\s*<p\b[^>]*>(.*?)</p>", homepage[end + len("</nav>") :], re.S)
    if not following:
        problems.append(
            "nothing follows the ways to start; the page says next what this preview asks of a "
            "visitor"
        )
    else:
        said = squeezed(plain(following.group(1)))
        if said != PREVIEW_LINE:
            problems.append(
                "the sentence straight after the ways to start is not the one that says what "
                f"this preview asks of a visitor: {said[:90]!r}"
            )
    return problems


def _check_framecheck(homepage: str) -> list[str]:
    """The example introduces itself before a reader meets its table."""
    problems: list[str] = []
    heading = re.search(
        r"<h2\b[^>]*>\s*%s\s*</h2>" % re.escape(FRAMECHECK_HEADING), homepage, re.S
    )
    table = homepage.find("<table")
    if not heading:
        problems.append(
            f"the homepage has no {FRAMECHECK_HEADING!r} heading; the example names itself "
            "before it shows its table"
        )
    elif table != -1 and heading.start() > table:
        problems.append(
            f"the {FRAMECHECK_HEADING!r} heading comes after the example's table; a reader "
            "meets the table before its name"
        )
    tagline = [
        body
        for body in re.findall(r"<p\b[^>]*>(.*?)</p>", homepage, re.S)
        if squeezed(plain(body)) == FRAMECHECK_TAGLINE
    ]
    if len(tagline) != 1:
        problems.append(
            "the homepage carries the example's opening question "
            f"{FRAMECHECK_TAGLINE!r} {len(tagline)} time(s); it is the line under "
            f"{FRAMECHECK_HEADING!r} and it is stated once"
        )
    else:
        found = homepage.find(FRAMECHECK_TAGLINE)
        if table != -1 and found > table:
            problems.append(
                "the example's opening question comes after its table; a reader meets the "
                "numbers before the question they answer"
            )
    return problems


def _check_example(homepage: str) -> list[str]:
    problems: list[str] = []
    paragraphs = [squeezed(plain(body)) for body in re.findall(r"<p\b[^>]*>(.*?)</p>", homepage, re.S)]
    if not any(all(phrase in body for phrase in EXAMPLE_FRAMING) for body in paragraphs):
        problems.append(
            "no paragraph introduces Framecheck as a worked example of the platform approach "
            "that is not the definition of Theory Cloud"
        )
    return problems


def _check_depth(homepage: str) -> list[str]:
    """The explanation of the approach sits below the example, not above the buttons.

    Product's round-5 instruction: let people experience our judgment before asking them to
    read our philosophy. A page that puts either the framing paragraph or the philosophy
    paragraph back above the example has undone that.
    """
    problems: list[str] = []
    table = homepage.find("<table")
    if table == -1:
        problems.append("the homepage shows no example table for the deeper reading to follow")
        return problems
    for body in re.findall(r"<p\b[^>]*>(.*?)</p>", homepage, re.S):
        said = squeezed(plain(body))
        if not all(phrase in said for phrase in EXAMPLE_FRAMING):
            continue
        if homepage.find(body.strip()[:120]) < table:
            problems.append(
                "the paragraph that frames Framecheck as a worked example comes before the "
                "example's table; the explanation of the approach follows the example"
            )
    philosophy = homepage.find(PHILOSOPHY)
    if philosophy == -1:
        problems.append(
            "the homepage no longer explains the approach the example demonstrates: the "
            "paragraph beginning 'The aim is bigger than a better first draft' is gone"
        )
    elif philosophy < table:
        problems.append(
            "the paragraph that explains the approach comes before the example's table; a "
            "reader meets the philosophy before the judgment it rests on"
        )
    return problems


def _check_no_denial(homepage: str) -> list[str]:
    problems: list[str] = []
    if DENIAL in homepage:
        problems.append(
            "the homepage says in words that Theory Cloud is not a video cost-analysis "
            f"service ({DENIAL!r}); the example introduces itself as a worked example now, and "
            "the denial that good information architecture makes unnecessary stays out"
        )
    return problems


def _check_preview(text: str) -> list[str]:
    problems: list[str] = []
    if "This preview is early" not in text:
        problems.append(
            "the homepage does not say plainly that this preview is smaller than the platform it "
            "describes"
        )
    if "what you can read here today" not in text:
        problems.append(
            "the homepage does not separate what the platform is being built to do from what "
            "this preview offers today"
        )
    claims = len(re.findall(r'<p class="claim"\s+data-claim="', text))
    if claims < 8:
        problems.append(
            f"the homepage carries {claims} labelled claim region(s); the labels are what keep "
            "the page honest and they stay"
        )
    return problems


def _check_words(homepage: str, layout: str) -> list[str]:
    problems: list[str] = []
    for name, text in (("index.md", homepage), ("_layouts/default.html", layout)):
        for phrase in INTERNAL:
            if phrase in text:
                problems.append(
                    f"{name}: {phrase!r} reads like internal review material; a visitor reads "
                    "what we checked and how we know"
                )
    for phrase in ("Checked locally", "Read, not tested here"):
        if phrase not in homepage:
            problems.append(f"index.md: the evidence wording {phrase!r} is not explained in words")
    if "how we know" not in homepage:
        problems.append("index.md: the page does not say how we know what a label rests on")
    return problems


class TestTheHomepage(unittest.TestCase):
    def test_the_repository_homepage_passes(self) -> None:
        problems = check(
            HOMEPAGE.read_text(encoding="utf-8"), LAYOUT.read_text(encoding="utf-8")
        )
        self.assertEqual([], problems)

    def broken(self, old: str, new: str, name: str = "index.md") -> list[str]:
        source = HOMEPAGE if name == "index.md" else LAYOUT
        homepage = HOMEPAGE.read_text(encoding="utf-8")
        layout = LAYOUT.read_text(encoding="utf-8")
        text = homepage if name == "index.md" else layout
        self.assertIn(old, text)
        changed = text.replace(old, new, 1)
        if name == "index.md":
            homepage = changed
        else:
            layout = changed
        return check(homepage, layout)

    def moved(self, mutate) -> list[str]:
        """A copy of the real homepage with one structural change, checked."""
        homepage = HOMEPAGE.read_text(encoding="utf-8")
        layout = LAYOUT.read_text(encoding="utf-8")
        changed = mutate(homepage)
        self.assertNotEqual(homepage, changed, "the mutation changed nothing")
        return check(changed, layout)

    def test_the_identity_sentence_is_the_hero_lead_under_the_headline(self) -> None:
        homepage = HOMEPAGE.read_text(encoding="utf-8")
        self.assertEqual(1, squeezed(homepage).count(IDENTITY))
        self.assertIn(
            '<p class="lede">Work with specialized AI agents to turn ideas into useful software',
            homepage,
        )

    def test_the_words_between_the_headline_and_the_actions_are_counted(self) -> None:
        """Product's round-5 measurement, held as a number rather than a hope."""
        count = hero_words(HOMEPAGE.read_text(encoding="utf-8"))
        self.assertGreater(count, 0, "the page has no headline-to-actions span to count")
        self.assertLessEqual(
            count,
            HERO_WORDS,
            f"{count} words stand between the beginning of the headline and the ways to start",
        )

    def test_the_actions_follow_the_identity_sentence_directly(self) -> None:
        homepage = HOMEPAGE.read_text(encoding="utf-8")
        self.assertRegex(
            homepage,
            re.compile(
                r'<p class="lede">.*?</p>\s*<nav class="actions" aria-label="Ways to start">',
                re.S,
            ),
        )
        self.assertRegex(
            homepage,
            r"</nav>\s*<p\b[^>]*>\s*Explore this preview without an account, upload or "
            r"connection to your repository\.\s*</p>",
        )

    def test_the_example_names_itself_before_its_table(self) -> None:
        homepage = HOMEPAGE.read_text(encoding="utf-8")
        self.assertEqual(1, homepage.count(FRAMECHECK_HEADING))
        self.assertIn(FRAMECHECK_TAGLINE, squeezed(homepage))
        self.assertLess(homepage.index(FRAMECHECK_HEADING), homepage.index("<table"))
        self.assertLess(homepage.index("Which video run gives you better value?"), homepage.index("<table"))
        self.assertLess(homepage.index("<table"), homepage.index(PHILOSOPHY))

    def test_the_page_no_longer_denies_a_cost_analysis_service(self) -> None:
        homepage = HOMEPAGE.read_text(encoding="utf-8")
        self.assertNotIn(DENIAL, homepage)
        self.assertNotIn("cost-analysis service", homepage)

    def test_negative_a_hero_without_the_identity_sentence_fails(self) -> None:
        problems = self.broken(
            "Work with specialized AI agents to turn ideas into useful software, improve",
            "Our goal is to help you build something useful, and to leave your team able to "
            "change it later.",
        )
        self.assertTrue(
            any("the hero lead paragraph is not the sentence" in problem for problem in problems),
            problems,
        )

    def test_negative_something_else_under_the_headline_first_fails(self) -> None:
        problems = self.broken(
            '<p class="lede">Work with specialized AI agents',
            '<p class="muted">A visitor meets this first and it says nothing about the '
            "platform.</p>\n\n    <p class=\"lede\">Work with specialized AI agents",
        )
        self.assertTrue(
            any("has to be the hero lead paragraph" in problem for problem in problems), problems
        )

    def test_negative_a_paragraph_between_the_lead_and_the_actions_fails(self) -> None:
        problems = self.moved(
            lambda text: re.sub(
                r'(</p>\s*)(<nav class="actions")',
                r"\1<p>One more note before the buttons.</p>\n\n    \2",
                text,
                count=1,
            )
        )
        self.assertTrue(
            any(
                "something sits between the hero lead and the ways to start" in problem
                for problem in problems
            ),
            problems,
        )

    def test_negative_words_between_the_headline_and_the_actions_fail(self) -> None:
        long_note = " ".join(["This sentence stands between the headline and the buttons"] * 6)
        problems = self.moved(
            lambda text: re.sub(
                r'(</p>\s*)(<nav class="actions")',
                r"\1<p>" + long_note + r"</p>\n\n    \2",
                text,
                count=1,
            )
        )
        self.assertTrue(
            any("words between the beginning of the headline" in problem for problem in problems),
            problems,
        )

    def test_negative_philosophy_placed_before_the_actions_fails(self) -> None:
        """Product's round-5 regression, in its own shape: philosophy above the buttons."""

        def mutate(text: str) -> str:
            paragraph = re.search(r"<p>The aim is bigger.*?</p>", text, re.S)
            self.assertIsNotNone(paragraph, "the philosophy paragraph is not on the page")
            body = paragraph.group(0)
            text = text[: paragraph.start()] + text[paragraph.end() :]
            return text.replace(
                '<nav class="actions"', body + '\n\n    <nav class="actions"', 1
            )

        problems = self.moved(mutate)
        self.assertTrue(
            any(
                "something sits between the hero lead and the ways to start" in problem
                for problem in problems
            ),
            problems,
        )
        self.assertTrue(
            any("words between the beginning of the headline" in problem for problem in problems),
            problems,
        )
        self.assertTrue(
            any(
                "the paragraph that explains the approach comes before the example's table"
                in problem
                for problem in problems
            ),
            problems,
        )

    def test_negative_the_preview_sentence_missing_after_the_actions_fails(self) -> None:
        problems = self.broken(
            "Explore this preview without an account, upload or connection to your repository.",
            "Read on to see what the example does.",
        )
        self.assertTrue(
            any(
                "the sentence straight after the ways to start is not the one" in problem
                for problem in problems
            ),
            problems,
        )

    def test_negative_the_denial_sentence_returning_fails(self) -> None:
        problems = self.broken(
            "not the definition of Theory Cloud.",
            "not the definition of Theory Cloud, and this site is not a video cost-analysis "
            "service.",
        )
        self.assertTrue(
            any("cost-analysis" in problem for problem in problems), problems
        )

    def test_negative_the_example_without_its_own_heading_fails(self) -> None:
        problems = self.broken("Meet Framecheck", "Framecheck, in one table")
        self.assertTrue(
            any("no 'Meet Framecheck' heading" in problem for problem in problems), problems
        )

    def test_negative_the_example_opening_question_missing_fails(self) -> None:
        problems = self.broken(
            "Which video run gives you better value? Discover how defining success changes the "
            "answer.",
            "Two invented runs, the same $120 each.",
        )
        self.assertTrue(
            any("opening question" in problem for problem in problems), problems
        )

    def test_negative_the_example_framed_as_the_product_fails(self) -> None:
        problems = self.broken("not the definition of Theory Cloud", "the definition of Theory Cloud")
        self.assertTrue(
            any("no paragraph introduces Framecheck as a worked example" in problem for problem in problems),
            problems,
        )

    def test_negative_a_page_that_does_not_separate_the_preview_fails(self) -> None:
        problems = self.broken("This preview is early", "This is it")
        self.assertTrue(
            any("this preview is smaller than the platform" in problem for problem in problems),
            problems,
        )

    def test_negative_internal_wording_on_the_page_fails(self) -> None:
        problems = self.broken("Checked locally</span>", "Evidence: local</span>")
        self.assertTrue(
            any("reads like internal review material" in problem for problem in problems), problems
        )

    def test_negative_internal_wording_in_the_layout_fails(self) -> None:
        problems = self.broken(
            "prepared and checked before they are shown", "built and checked in this repository",
            name="_layouts/default.html",
        )
        self.assertTrue(
            any("_layouts/default.html" in problem for problem in problems), problems
        )


if __name__ == "__main__":
    unittest.main()
