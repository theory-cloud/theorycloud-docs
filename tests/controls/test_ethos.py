"""The Ethos fidelity check and its negative cases, including a one-byte drift.

The Ethos is operator-authored and hosted verbatim, so the check is a byte comparison and the
negative cases are the point: one changed byte, one added line, a reordered line, a missing
region, a missing built page and a missing vendored copy must all fail.
"""

from __future__ import annotations

import hashlib
import re
import shutil
import tempfile
import unittest
from pathlib import Path

from tests.support import REPO_ROOT, load_module

fidelity = load_module("scripts/docs/check_ethos_fidelity.py")
sync = load_module("scripts/docs/sync_ethos.py")

VENDOR = REPO_ROOT / "docs" / "ethos" / "THE_ASPIRING_ETHOS.md"
PAGE = REPO_ROOT / "ethos.md"


class TestTheRepositoryCopies(unittest.TestCase):
    def test_the_repository_passes(self) -> None:
        problems = fidelity.check(
            REPO_ROOT, "ethos.md", "docs/ethos/THE_ASPIRING_ETHOS.md", "_site/ethos/index.html"
        )
        self.assertEqual([], problems)

    def test_the_vendored_copy_is_the_commit_that_carries_it(self) -> None:
        """It is a copy, so it is committed with a digest a reader can recompute."""
        self.assertTrue(VENDOR.is_file())
        self.assertIn("The Aspiring Ethos", VENDOR.read_text(encoding="utf-8"))


class TestFidelity(unittest.TestCase):
    def build(self, page_text: str | None = None, vendor_text: str | None = None,
              built: bool = True) -> list[str]:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "docs" / "ethos").mkdir(parents=True)
            shutil.copyfile(VENDOR, root / "docs" / "ethos" / "THE_ASPIRING_ETHOS.md")
            shutil.copyfile(PAGE, root / "ethos.md")
            if built:
                (root / "_site" / "ethos").mkdir(parents=True)
                shutil.copyfile(
                    REPO_ROOT / "_site" / "ethos" / "index.html",
                    root / "_site" / "ethos" / "index.html",
                )
            if vendor_text is not None:
                target = root / "docs" / "ethos" / "THE_ASPIRING_ETHOS.md"
                target.write_text(vendor_text, encoding="utf-8")
            if page_text is not None:
                (root / "ethos.md").write_text(page_text, encoding="utf-8")
            return fidelity.check(
                root, "ethos.md", "docs/ethos/THE_ASPIRING_ETHOS.md", "_site/ethos/index.html"
            )

    def test_a_copy_of_the_tree_passes(self) -> None:
        self.assertEqual([], self.build())

    def test_negative_one_changed_byte_in_the_vendored_copy_fails(self) -> None:
        vendor = VENDOR.read_text(encoding="utf-8")
        self.assertIn("Agency is the purpose", vendor)
        problems = self.build(vendor_text=vendor.replace("Agency is the purpose", "AgencI is the purpose"))
        self.assertTrue(any("first difference at character" in problem for problem in problems),
                        problems)

    def test_negative_one_changed_byte_in_the_page_fails(self) -> None:
        page = PAGE.read_text(encoding="utf-8")
        self.assertIn("Make complexity manageable.", page)
        problems = self.build(page_text=page.replace("Make complexity manageable.", "Make complexity manageabIe.", 1))
        self.assertTrue(any("ethos.md: the page text" in problem for problem in problems), problems)

    def test_negative_a_removed_line_fails(self) -> None:
        vendor = VENDOR.read_text(encoding="utf-8")
        shortened = "\n".join(line for line in vendor.splitlines() if line.strip() != "**THE ASPIRING ETHOS / 02**")
        problems = self.build(vendor_text=shortened)
        self.assertTrue(problems)

    def test_negative_a_reordered_pair_of_lines_fails(self) -> None:
        lines = VENDOR.read_text(encoding="utf-8").splitlines()
        index = next(i for i, line in enumerate(lines) if line.startswith("**Make complexity"))
        lines[index + 1], lines[index + 2] = lines[index + 2], lines[index + 1]
        problems = self.build(vendor_text="\n".join(lines))
        self.assertTrue(problems)

    def test_negative_a_missing_region_fails(self) -> None:
        page = PAGE.read_text(encoding="utf-8").replace('id="ethos-canonical"', 'id="other"', 1)
        problems = self.build(page_text=page)
        self.assertTrue(any("no region marked" in problem for problem in problems), problems)

    def test_negative_a_missing_built_page_fails(self) -> None:
        problems = self.build(built=False)
        self.assertTrue(any("the built page is not there" in problem for problem in problems), problems)

    def test_negative_a_missing_vendored_copy_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copyfile(PAGE, root / "ethos.md")
            problems = fidelity.check(
                root, "ethos.md", "docs/ethos/THE_ASPIRING_ETHOS.md", "_site/ethos/index.html"
            )
            self.assertTrue(any("vendored copy is not there" in problem for problem in problems),
                            problems)



class TestTheRenderedArticle(unittest.TestCase):
    """E1 — the reader gets a document, and the source stays byte-identical.

    The page writes a Liquid tag and the build renders the article from the vendored copy, so
    the words on the page and the copy the fidelity check compares cannot drift apart. These
    controls hold the two halves Product asked for: reader navigation is the document's own,
    and the canonical source is still the operator's bytes.
    """

    BUILT = REPO_ROOT / "_site" / "ethos" / "index.html"
    SERVED = REPO_ROOT / "_site" / "ethos" / "THE_ASPIRING_ETHOS.md"
    HEADING = re.compile(r"<h([1-6])[^>]*>(.*?)</h\1>", re.S)

    def text(self) -> str:
        self.assertTrue(self.BUILT.is_file(), f"{self.BUILT} is not built; build the site first")
        return self.BUILT.read_text(encoding="utf-8")

    def plain(self, fragment: str) -> str:
        return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", fragment)).strip()

    def test_the_article_is_rendered_from_the_vendored_copy_at_build_time(self) -> None:
        page = PAGE.read_text(encoding="utf-8")
        self.assertIn("{% ethos_article %}", page)
        outside = re.sub(
            r'<pre id="ethos-canonical".*?</pre>', "", page, flags=re.S
        )
        self.assertEqual(
            2,
            outside.count("<h2"),
            "the page source carries only its own two h2 headings; the article's headings are "
            "generated at build time, not hand-kept here",
        )
        plugin = (REPO_ROOT / "_plugins" / "ethos_article.rb").read_text(encoding="utf-8")
        self.assertIn('"docs/ethos"', plugin)
        self.assertIn("THE_ASPIRING_ETHOS.md", plugin)
        self.assertNotIn("Agency is the purpose", plugin, "the renderer holds no text of its own")

    def test_the_heading_outline_is_the_documents_own(self) -> None:
        headings = [
            (int(level), self.plain(body)) for level, body in self.HEADING.findall(self.text())
        ]
        self.assertEqual(1, len([level for level, _ in headings if level == 1]))
        vendor = VENDOR.read_text(encoding="utf-8")
        titles = [
            line[2:].replace("**", "").strip()
            for line in vendor.splitlines()
            if line.startswith("# ")
        ]
        # The document's own title is the page's one first-level heading, so the article does
        # not print it again underneath; the document's sub-title sits directly under that
        # title at h2, and the rest of its headings are one level below its own.
        self.assertEqual(titles[0], headings[0][1], "the page's first-level heading is the title")
        sections = titles[1:]
        rendered = [label for level, label in headings if level == 2]
        for section in sections:
            self.assertIn(section, rendered)
        self.assertEqual(sections, [label for label in rendered if label in sections])
        self.assertEqual(
            ["The original file", "Where this text comes from"],
            rendered[-2:],
        )
        subtitles = [
            line[3:].replace("**", "").replace("*", "").strip()
            for line in vendor.splitlines()
            if line.startswith("## ")
        ]
        self.assertEqual(subtitles[0], rendered[0], "the document's sub-title sits under the title")
        rendered_h3 = [label for level, label in headings if level == 3]
        self.assertEqual(subtitles[1:], rendered_h3)

    def test_the_reading_flow_is_a_document_and_not_markdown_source(self) -> None:
        built = self.text()
        article = built[built.index('<div class="ethos-article"') : built.index('id="canonical"')]
        self.assertIn("<strong>", article)
        self.assertIn("<em>", article)
        self.assertIn("<p>", article)
        self.assertNotIn("**", article, "an asterisk emphasis in the article is unrendered Markdown")
        self.assertNotIn("<h1", article, "the article carries no heading above the page's own")
        self.assertIn('alt="Theory Cloud brand icon"', article)
        self.assertIn('src="data:image/png;base64,', article)

    def test_the_original_file_is_offered_separately_and_unchanged(self) -> None:
        page = PAGE.read_text(encoding="utf-8")
        self.assertIn('href="/ethos/THE_ASPIRING_ETHOS.md"', page)
        self.assertTrue(self.SERVED.is_file(), f"{self.SERVED} is not built; build the site first")
        self.assertEqual(
            VENDOR.read_text(encoding="utf-8"),
            self.SERVED.read_text(encoding="utf-8"),
            "the served original must be the vendored copy, byte for byte",
        )

    def test_the_title_is_printed_once_and_the_verification_sits_behind_a_disclosure(self) -> None:
        """Product's round-4 Ethos finding: the title was printed twice, and the explanation of
        how the site proves the text unedited interrupted the reading."""
        built = self.text()
        headings = [
            (int(level), self.plain(body)) for level, body in self.HEADING.findall(built)
        ]
        self.assertEqual(
            [(1, "The Aspiring Ethos")],
            [entry for entry in headings if entry[1] == "The Aspiring Ethos"],
            "the document's title is the page's one first-level heading and is not printed again",
        )
        article = built[built.index('<div class="ethos-article"') : built.index('id="canonical"')]
        for phrase in (
            "character by character",
            "A copy of the authoring source",
            "Where this text comes from",
        ):
            self.assertNotIn(
                phrase, article, "the verification note does not interrupt the reading flow"
            )
        summary = "<summary>Original text and verification</summary>"
        self.assertIn(summary, built)
        self.assertGreater(
            built.index(summary), built.index('<div class="ethos-article"'),
            "the disclosure sits after the article, not in front of it",
        )
        disclosure = built[built.index(summary) :]
        self.assertIn("character by character", disclosure)
        self.assertIn("Where this text comes from", disclosure)
        self.assertIn('id="ethos-canonical"', disclosure)
        self.assertLess(
            built.index("Download the original file"), built.index("<details>"),
            "the original download stays in the page's own action area, outside the disclosure",
        )

    def test_the_served_original_is_the_vendored_copy_byte_for_byte(self) -> None:
        self.assertTrue(self.SERVED.is_file(), f"{self.SERVED} is not built; build the site first")
        self.assertEqual(
            hashlib.sha256(VENDOR.read_bytes()).hexdigest(),
            hashlib.sha256(self.SERVED.read_bytes()).hexdigest(),
            "the file a reader downloads is the operator-authored source, byte for byte",
        )

    def test_the_canonical_source_still_abides_on_the_page_for_the_fidelity_check(self) -> None:
        page = PAGE.read_text(encoding="utf-8")
        self.assertIn('<pre id="ethos-canonical" markdown="0" data-quoted="operator-authored">', page)
        self.assertIn("<details>", page)
        self.assertLess(
            page.index("{% ethos_article %}"), page.index('id="ethos-canonical"'),
            "the reader meets the article before the authored source block",
        )


class TestTheSyncCommand(unittest.TestCase):
    def test_no_source_is_reported_and_exits_two(self) -> None:
        self.assertEqual(2, sync.main(["--check"]))

    def test_a_matching_source_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "THE_ASPIRING_ETHOS.md"
            shutil.copyfile(VENDOR, source)
            self.assertEqual(0, sync.main(["--source", str(source), "--check", "--root", str(REPO_ROOT)]))

    def test_a_drifted_source_is_reported_and_exits_one(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "THE_ASPIRING_ETHOS.md"
            source.write_text(VENDOR.read_text(encoding="utf-8") + "\n", encoding="utf-8")
            self.assertEqual(1, sync.main(["--source", str(source), "--check", "--root", str(REPO_ROOT)]))

    def test_write_takes_the_source_as_the_truth(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            vendor = root / "docs" / "ethos" / "THE_ASPIRING_ETHOS.md"
            vendor.parent.mkdir(parents=True)
            vendor.write_text("older copy\n", encoding="utf-8")
            source = root / "source.md"
            source.write_text("authored copy\n", encoding="utf-8")
            self.assertEqual(0, sync.main(["--source", str(source), "--write", "--root", str(root)]))
            self.assertEqual("authored copy\n", vendor.read_text(encoding="utf-8"))
            self.assertEqual("authored copy\n", source.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
