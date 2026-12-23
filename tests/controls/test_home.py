"""The homepage's own identity, and the line between the platform and its example.

Product's round-4 walk of the served homepage found that a visitor could conclude Theory Cloud
offers video-cost analysis: the page's one example was introduced before anything said what
Theory Cloud is building. These controls hold what the page now says, in the order a reader
meets it — what the platform is for, that Framecheck is a worked example of that approach and
not the definition of the product, and what this early preview offers today — and they hold the
reader-facing wording: no repository, no build check, no insider role and no internal evidence
class in the words a visitor reads.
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

# What the example is, before a reader can mistake it for the product.
EXAMPLE_FRAMING = (
    "Framecheck is a worked example",
    "not the definition of Theory Cloud",
    "not a video cost-analysis service",
)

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


def check(homepage: str, layout: str = "") -> list[str]:
    """What the homepage has to say, in the order a reader meets it."""
    problems: list[str] = []
    text = squeezed(homepage)

    problems.extend(_check_identity(text, homepage))
    problems.extend(_check_example(homepage))
    problems.extend(_check_preview(text))
    problems.extend(_check_words(homepage, layout))
    return problems


def _check_identity(text: str, homepage: str) -> list[str]:
    problems: list[str] = []
    heading = re.search(r"<h1\b[^>]*>(.*?)</h1>", homepage, re.S)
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


def _check_example(homepage: str) -> list[str]:
    problems: list[str] = []
    paragraphs = [squeezed(plain(body)) for body in re.findall(r"<p\b[^>]*>(.*?)</p>", homepage, re.S)]
    if not any(all(phrase in body for phrase in EXAMPLE_FRAMING) for body in paragraphs):
        problems.append(
            "no paragraph introduces Framecheck as a worked example of the platform approach "
            "that is not the definition of Theory Cloud and not a video cost-analysis service"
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

    def test_the_identity_sentence_is_the_hero_lead_under_the_headline(self) -> None:
        homepage = HOMEPAGE.read_text(encoding="utf-8")
        self.assertEqual(1, squeezed(homepage).count(IDENTITY))
        self.assertIn(
            '<p class="lede">Work with specialized AI agents to turn ideas into useful software',
            homepage,
        )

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
