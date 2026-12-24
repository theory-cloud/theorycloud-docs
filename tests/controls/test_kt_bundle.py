"""The knowledge-base bundle: one staged document per built page, and a contract that says so.

The bundle is what the knowledge base ingests, so these controls read it the way the service
does: a `docs/` directory of markdown documents, a `docs/_contract.yaml` in the service's own
`contract:` shape naming every one of them, and nothing else. Each negative case mutates a copy
in a temporary directory, so the repository's own bundle is never the thing being broken.
"""

from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from tests.support import REPO_ROOT, load_module

builder = load_module("scripts/docs/build_kt_bundle.py")
coverage_check = load_module("scripts/docs/check_kt_coverage.py")
yamlish = load_module("scripts/docs/yamlish.py")

SITE = REPO_ROOT / "_site"


class TestTheRouteRule(unittest.TestCase):
    def test_the_rule_is_the_one_the_module_documents(self) -> None:
        self.assertEqual("docs/index.md", builder.staged_path("/"))
        self.assertEqual("docs/guide/index.md", builder.staged_path("/guide/"))
        self.assertEqual("docs/changes.md", builder.staged_path("/changes/"))
        self.assertEqual("docs/worksheet.md", builder.staged_path("/worksheet/"))
        self.assertEqual(
            "docs/guide/host-selection-and-connection.md",
            builder.staged_path("/guide/host-selection-and-connection/"),
        )

    def test_every_staged_path_is_a_markdown_file_under_docs(self) -> None:
        for route in ("/", "/guide/", "/changes/", "/guide/recovery/"):
            path = builder.staged_path(route)
            self.assertTrue(path.startswith("docs/"), path)
            self.assertTrue(path.endswith(".md"), path)

    def test_a_deeper_route_keeps_its_directories(self) -> None:
        self.assertEqual("docs/a/b/c.md", builder.staged_path("/a/b/c/"))


class TestTheRenderer(unittest.TestCase):
    def test_headings_paragraphs_and_links_become_markdown(self) -> None:
        markdown = builder.html_to_markdown(
            '<h1 id="t">Title</h1>\n<p>See <a href="/guide/">the guide</a>.</p>\n'
        )
        self.assertIn("# Title", markdown)
        self.assertIn("See [the guide](/guide/).", markdown)
        self.assertNotIn("<", markdown)

    def test_a_table_becomes_a_markdown_table(self) -> None:
        markdown = builder.html_to_markdown(
            "<table><caption>Two runs</caption><thead><tr><th>Run</th><th>Spend</th></tr></thead>"
            "<tbody><tr><th>A</th><td>$120</td></tr></tbody></table>"
        )
        self.assertIn("| Run | Spend |", markdown)
        self.assertIn("| --- | --- |", markdown)
        self.assertIn("| A | $120 |", markdown)

    def test_an_ordered_list_keeps_its_numbers(self) -> None:
        markdown = builder.html_to_markdown(
            '<ol class="steps"><li>One</li><li>Two</li></ol>'
        )
        self.assertIn("1. One", markdown)
        self.assertIn("2. Two", markdown)

    def test_navigation_is_dropped_and_text_is_kept(self) -> None:
        markdown = builder.html_to_markdown(
            '<nav class="actions"><a href="/">Home</a></nav><p>Kept.</p>'
        )
        self.assertNotIn("Home", markdown)
        self.assertIn("Kept.", markdown)

    def test_whitespace_between_inline_tags_is_one_space(self) -> None:
        markdown = builder.html_to_markdown("<p><strong>Bold</strong>\n  and then text.</p>")
        self.assertIn("**Bold** and then text.", markdown)


class TestTheCorpusHygiene(unittest.TestCase):
    """What the knowledge base ingests is the page's words, not the site's presentation.

    Two shapes of noise reached the staged corpus from the built pages themselves. An inline
    `data:` image URI put a base64 image payload into the markdown, right beside the page's own
    sentences, where the corpus is chunked and embedded. And an emphasis marker inside a
    heading turned the heading's words into `**Our conviction**` and `*Agency...*` — in the
    chunk's own title as well as its text. Neither is language the page is saying.
    """

    FIXTURE = (
        "<h1>Page</h1>"
        "<h2><em>Agency in an agentic world</em></h2>"
        "<h3><strong>Our conviction</strong></h3>"
        '<p>Body <strong>bold</strong> text.</p>'
        '<img src="data:image/png;base64,AAAA" alt="Brand icon">'
        '<img src="/assets/diagram.png" alt="Diagram">'
    )

    def markdown(self) -> str:
        return builder.html_to_markdown(self.FIXTURE)

    def test_a_heading_carries_its_words_and_no_emphasis_marker(self) -> None:
        markdown = self.markdown()
        self.assertIn("## Agency in an agentic world", markdown)
        self.assertIn("### Our conviction", markdown)
        self.assertNotIn("## *", markdown)
        self.assertNotIn("**Our conviction**", markdown)
        self.assertNotIn("*Our conviction*", markdown)

    def test_negative_an_inline_data_uri_never_reaches_the_corpus(self) -> None:
        markdown = self.markdown()
        self.assertNotIn("data:image", markdown)
        self.assertNotIn("base64", markdown)
        self.assertNotIn("AAAA", markdown)
        self.assertNotIn("Brand icon", markdown)

    def test_emphasis_outside_a_heading_is_still_marked(self) -> None:
        self.assertIn("**bold**", self.markdown())

    def test_an_emphasis_marker_after_a_heading_is_still_emitted(self) -> None:
        markdown = builder.html_to_markdown(
            "<h2><strong>Heading</strong></h2><p><strong>Body</strong> and <em>more</em>.</p>"
        )
        self.assertIn("## Heading", markdown)
        self.assertIn("**Body** and *more*.", markdown)

    def test_a_site_image_keeps_its_markdown_image(self) -> None:
        self.assertIn("![Diagram](/assets/diagram.png)", self.markdown())

    def test_negative_a_data_uri_written_another_way_is_still_not_staged(self) -> None:
        """The scheme is read the way a browser reads it, not as literal lower-case bytes.

        `DATA:image/png;base64,...` and a `src` with whitespace around it name the same inline
        picture as the lower-case value beside it, so a filter that compares the bytes would
        stage the base64 payload for the two spellings it did not anticipate. Every spelling
        is refused, and an address that is not a `data:` URI is still rendered as an image.
        """
        for source in (
            "DATA:image/png;base64,AAAA",
            " data:image/png;base64,AAAA",
            "Data:image/png;base64,AAAA",
            "data:image/png;base64,AAAA",
        ):
            with self.subTest(source=source):
                markdown = builder.html_to_markdown(
                    f'<p>Words.</p><img src="{source}" alt="x">'
                )
                self.assertNotIn("data:", markdown.lower())
                self.assertNotIn("base64", markdown.lower())
                self.assertNotIn("AAAA", markdown)
                self.assertIn("Words.", markdown)
        self.assertIn(
            "![Diagram](/assets/diagram.png)",
            builder.html_to_markdown('<img src="/assets/diagram.png" alt="Diagram">'),
        )

    def test_a_definition_term_outside_a_heading_keeps_its_marker(self) -> None:
        markdown = builder.html_to_markdown("<dl><dt>Cost</dt><dd>Ten minutes</dd></dl>")
        self.assertIn("**Cost**", markdown)
        self.assertIn("Ten minutes", markdown)

    def test_a_definition_term_inside_a_heading_carries_no_emphasis_marker(self) -> None:
        """A definition term's marker is presentation too, so a heading does not carry it."""
        markdown = builder.html_to_markdown(
            "<h2>Head <dt>Term</dt></h2><p>After <strong>bold</strong></p>"
        )
        heading = markdown.splitlines()[0]
        self.assertEqual("## Head Term", heading)
        self.assertNotIn("*", heading)
        self.assertIn("After **bold**", markdown)

    def test_a_heading_closed_after_its_table_leaves_no_level_set(self) -> None:
        renderer = builder.MarkdownRenderer()
        renderer.feed(
            "<h2><strong>Head</strong><table><tr><td>x</td></tr></table></h2>"
            "<p>After <strong>bold</strong></p>"
        )
        renderer.close()
        self.assertEqual(0, renderer.heading_level)
        markdown = renderer.text()
        self.assertIn("## Head", markdown)
        self.assertIn("After **bold**", markdown)

    def test_negative_a_heading_closed_inside_an_unclosed_table_does_not_swallow_the_body(
        self,
    ) -> None:
        """A malformed page must not leave the body rendered as an open heading.

        A table opened inside a heading and never closed leaves the table branch holding the
        `</h2>`; the heading's level then stays set for the rest of the document, so every
        later `strong` loses its markers and the table swallows the page's remaining words.
        The heading close is handled first, so the level is reset and the body still renders.
        """
        renderer = builder.MarkdownRenderer()
        renderer.feed(
            "<h2><strong>Head</strong><table><tr><td>x</td></tr></h2>"
            "<p>After <strong>bold</strong></p>"
        )
        renderer.close()
        self.assertEqual(0, renderer.heading_level)
        markdown = renderer.text()
        self.assertIn("## Head", markdown)
        self.assertIn("After **bold**", markdown)

    def test_a_heading_inside_dropped_chrome_does_not_leak_its_state(self) -> None:
        markdown = builder.html_to_markdown(
            "<nav><h2>Menu</h2></nav><p><strong>Body</strong> text.</p>"
        )
        self.assertNotIn("Menu", markdown)
        self.assertIn("**Body** text.", markdown)

    def test_an_image_with_neither_alt_nor_source_is_still_skipped(self) -> None:
        markdown = builder.html_to_markdown('<p>Words.</p><img src="">')
        self.assertIn("Words.", markdown)
        self.assertNotIn("![", markdown)


class TestTheStagedDocumentRules(unittest.TestCase):
    def test_negative_a_front_matter_fence_is_refused(self) -> None:
        with self.assertRaises(builder.TemplateResidue):
            builder.check_staged("---\nlayout: default\n---\n\nbody\n", "docs/x.md")

    def test_negative_template_residue_is_refused(self) -> None:
        for residue in ("{% if x %}body{% endif %}", "{{ page.title }} body"):
            with self.assertRaises(builder.TemplateResidue) as caught:
                builder.check_staged(residue, "docs/x.md")
            self.assertIn("template residue", str(caught.exception))

    def test_negative_an_empty_document_is_refused(self) -> None:
        with self.assertRaises(builder.TemplateResidue):
            builder.check_staged("\n \n", "docs/x.md")

    def test_a_clean_document_passes(self) -> None:
        builder.check_staged("# Title\n\nA paragraph.\n", "docs/x.md")


class TestTheRealBundle(unittest.TestCase):
    """The bundle built from this repository's own built site."""

    @classmethod
    def setUpClass(cls) -> None:
        if not SITE.is_dir():
            raise unittest.SkipTest("the site is not built; run bundle exec jekyll build")
        cls.tmp = tempfile.TemporaryDirectory()
        cls.bundle = Path(cls.tmp.name) / "kt-bundle"
        cls.coverage = builder.build(SITE, cls.bundle)
        cls.built = builder.built_pages(SITE)
        cls.contract = yamlish.load(cls.bundle / "docs" / "_contract.yaml")

    @classmethod
    def tearDownClass(cls) -> None:
        cls.tmp.cleanup()

    def test_every_built_page_is_staged(self) -> None:
        self.assertGreaterEqual(len(self.built), 23, "the site has fewer pages than expected")
        self.assertEqual(len(self.built), len(self.coverage["pages"]))
        for entry in self.coverage["pages"]:
            self.assertTrue(
                (self.bundle / entry["staged"]).is_file(), f"{entry['staged']} is not in the bundle"
            )

    def test_the_contract_is_in_the_knowledge_base_shape(self) -> None:
        mapping = self.contract.get("contract")
        self.assertIsInstance(mapping, dict, "the contract has no top-level contract: mapping")
        ingestible = mapping["fixed_ingestible"]
        self.assertIsInstance(ingestible, list)
        self.assertGreaterEqual(len(ingestible), 23)
        self.assertIn("docs/_contract.yaml", mapping["fixed_contract_only"])
        self.assertEqual([], mapping["sanctioned_optional_ingestible"])
        self.assertEqual([], mapping["out_of_scope"])

    def test_the_contract_names_every_staged_document_and_nothing_else(self) -> None:
        staged = sorted(
            path.relative_to(self.bundle).as_posix()
            for path in (self.bundle / "docs").rglob("*.md")
        )
        self.assertEqual(staged, sorted(self.contract["contract"]["fixed_ingestible"]))

    def test_no_staged_document_carries_front_matter_or_template_residue(self) -> None:
        for path in sorted((self.bundle / "docs").rglob("*.md")):
            text = path.read_text(encoding="utf-8")
            where = path.relative_to(self.bundle).as_posix()
            self.assertFalse(text.startswith("---"), where)
            self.assertNotIn("{%", text, where)
            self.assertNotIn("{{", text, where)
            self.assertNotIn("<main", text, where)
            self.assertTrue(text.strip(), where)

    def test_the_only_files_in_docs_are_markdown_and_the_contract(self) -> None:
        files = sorted(
            path.relative_to(self.bundle / "docs").as_posix()
            for path in (self.bundle / "docs").rglob("*")
            if path.is_file()
        )
        for name in files:
            self.assertTrue(name.endswith(".md") or name == "_contract.yaml", name)

    def test_no_triad_is_staged(self) -> None:
        for name in ("_concepts.yaml", "_patterns.yaml", "_decisions.yaml"):
            self.assertEqual([], list((self.bundle / "docs").rglob(name)))

    def test_the_coverage_map_stands_beside_docs_and_never_inside_it(self) -> None:
        self.assertTrue((self.bundle / "coverage-map.json").is_file())
        self.assertFalse((self.bundle / "docs" / "coverage-map.json").exists())
        document = json.loads((self.bundle / "coverage-map.json").read_text(encoding="utf-8"))
        self.assertEqual(builder.SCHEMA, document["schema"])
        self.assertEqual("docs/_contract.yaml", document["contract"])

    def test_a_guide_page_carries_its_steps_and_contract_fields(self) -> None:
        text = (self.bundle / "docs" / "guide" / "bootstrap.md").read_text(encoding="utf-8")
        self.assertIn("# Start a first session in a connected host", text)
        self.assertIn("**Effect", text.replace("Effects", "Effect"))
        self.assertIn("Unavailable · 2026-12-24", text)

    @staticmethod
    def speaking(text: str) -> str:
        """The staged text with its fenced quotations removed.

        One staged document quotes an authored text verbatim inside a fence: the Ethos page
        reproduces the operator's own source file, which carries its own markdown emphasis and
        its own `[image1]: <data:...>` reference. Those are the operator's words, hosted as
        authored and never edited here. Everything outside a fence is the page speaking, and
        that is the part the corpus hygiene rules are about.
        """
        kept: list[str] = []
        fenced = False
        for line in text.splitlines():
            if line.strip().startswith("```"):
                fenced = not fenced
                continue
            if not fenced:
                kept.append(line)
        return "\n".join(kept)

    def test_no_staged_document_carries_an_inline_data_uri(self) -> None:
        for path in sorted((self.bundle / "docs").rglob("*.md")):
            text = self.speaking(path.read_text(encoding="utf-8"))
            where = path.relative_to(self.bundle).as_posix()
            self.assertNotIn("data:image", text, where)
            self.assertNotIn(";base64,", text, where)

    def test_no_staged_heading_carries_an_emphasis_marker(self) -> None:
        headings = 0
        for path in sorted((self.bundle / "docs").rglob("*.md")):
            text = self.speaking(path.read_text(encoding="utf-8"))
            where = path.relative_to(self.bundle).as_posix()
            for line in text.splitlines():
                if line.startswith("#"):
                    headings += 1
                    self.assertNotIn("*", line, f"{where}: {line}")
        self.assertGreater(headings, 0, "no staged heading was read")

    def test_the_ethos_quotation_still_carries_the_operators_own_words(self) -> None:
        """The hygiene rules stop at the fence: the quoted source is hosted as authored."""
        text = (self.bundle / "docs" / "ethos.md").read_text(encoding="utf-8")
        self.assertIn("```", text)
        self.assertIn("## *Agency, growth, and stewardship in an agentic world.*", text)
        self.assertIn("[image1]: <data:image/png;base64,", text)

    def test_the_coverage_check_passes_on_the_real_bundle(self) -> None:
        problems, summary = coverage_check.check(SITE, self.bundle)
        self.assertEqual([], problems)
        self.assertEqual(summary["built_pages"], summary["staged_documents"])
        self.assertEqual(summary["built_pages"], summary["contract_entries"])
        self.assertEqual([], summary["units_without_a_page"])


class TestTheCoverageCheckNegatives(unittest.TestCase):
    """Each break arrives through a copy of the real bundle, one at a time."""

    @classmethod
    def setUpClass(cls) -> None:
        if not SITE.is_dir():
            raise unittest.SkipTest("the site is not built; run bundle exec jekyll build")
        cls.tmp = tempfile.TemporaryDirectory()
        cls.source = Path(cls.tmp.name) / "kt-bundle"
        builder.build(SITE, cls.source)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.tmp.cleanup()

    def broken(self, mutate, exceptions: dict[str, str] | None = None) -> tuple[list[str], dict]:
        with tempfile.TemporaryDirectory() as tmp:
            bundle = Path(tmp) / "kt-bundle"
            shutil.copytree(self.source, bundle)
            mutate(bundle)
            return coverage_check.check(SITE, bundle, exceptions)

    def test_negative_a_built_page_with_no_staged_unit_fails(self) -> None:
        """A page the bundle has no entry for, and no exception either."""

        def mutate(bundle: Path) -> None:
            coverage_path = bundle / "coverage-map.json"
            coverage = json.loads(coverage_path.read_text(encoding="utf-8"))
            coverage["pages"] = [
                entry for entry in coverage["pages"] if entry["route"] != "/changes/"
            ]
            coverage["staged"] = [
                path for path in coverage["staged"] if path != "docs/changes.md"
            ]
            coverage_path.write_text(json.dumps(coverage, indent=2) + "\n", encoding="utf-8")

        problems, _ = self.broken(mutate)
        self.assertTrue(
            any("/changes/" in item and "no recorded exception" in item for item in problems),
            problems,
        )

    def test_negative_a_mapped_page_missing_from_the_bundle_fails(self) -> None:
        def mutate(bundle: Path) -> None:
            (bundle / "docs" / "changes.md").unlink()

        problems, _ = self.broken(mutate)
        self.assertTrue(
            any("is not in the bundle" in item for item in problems), problems
        )

    def test_negative_a_contract_entry_missing_from_disk_fails(self) -> None:
        def mutate(bundle: Path) -> None:
            (bundle / "docs" / "worksheet.md").unlink()

        problems, _ = self.broken(mutate)
        self.assertTrue(any("worksheet.md" in item for item in problems), problems)

    def test_negative_a_staged_document_missing_from_the_contract_fails(self) -> None:
        def mutate(bundle: Path) -> None:
            extra = bundle / "docs" / "guide" / "stray.md"
            extra.write_text("# Stray\n", encoding="utf-8")

        problems, _ = self.broken(mutate)
        self.assertTrue(
            any("stray.md" in item and "fixed_ingestible" in item for item in problems), problems
        )

    def test_negative_a_pattern_exception_is_refused(self) -> None:
        for pattern in ("/guide/*", "/guide/**", "/?hanges/", "/[a-z]hanges/"):
            problems, _ = self.broken(lambda bundle: None, {pattern: "this page is not staged yet"})
            self.assertTrue(
                any("is a pattern, not one page" in item for item in problems),
                (pattern, problems),
            )

    def test_negative_a_catch_all_exception_is_refused(self) -> None:
        problems, _ = self.broken(lambda bundle: None, {"*": "every page is not staged yet"})
        self.assertTrue(any("is not a page route" in item for item in problems), problems)

    def test_negative_an_exception_with_no_reason_is_refused(self) -> None:
        problems, _ = self.broken(lambda bundle: None, {"/changes/": ""})
        self.assertTrue(any("carries no reason" in item for item in problems), problems)

    def test_negative_an_exception_reason_that_says_nothing_is_refused(self) -> None:
        problems, _ = self.broken(lambda bundle: None, {"/changes/": "n/a"})
        self.assertTrue(any("says nothing" in item for item in problems), problems)

    def test_negative_a_route_that_is_not_a_route_is_refused(self) -> None:
        problems, _ = self.broken(
            lambda bundle: None, {"changes": "this is not a route at all"}
        )
        self.assertTrue(any("is not a page route" in item for item in problems), problems)

    def test_negative_a_stale_exception_for_a_staged_page_fails(self) -> None:
        problems, _ = self.broken(
            lambda bundle: None, {"/changes/": "not staged in this bundle any more"}
        )
        self.assertTrue(any("stale" in item for item in problems), problems)

    def test_a_specific_exception_records_the_page_instead_of_staging_it(self) -> None:
        """A page the bundle does not stage is recorded once, by route, with its reason."""

        def mutate(bundle: Path) -> None:
            (bundle / "docs" / "changes.md").unlink()
            coverage_path = bundle / "coverage-map.json"
            coverage = json.loads(coverage_path.read_text(encoding="utf-8"))
            coverage["pages"] = [
                entry for entry in coverage["pages"] if entry["route"] != "/changes/"
            ]
            coverage["staged"] = [
                path for path in coverage["staged"] if path != "docs/changes.md"
            ]
            coverage_path.write_text(json.dumps(coverage, indent=2) + "\n", encoding="utf-8")
            contract = bundle / "docs" / "_contract.yaml"
            contract.write_text(
                "".join(
                    line
                    for line in contract.read_text(encoding="utf-8").splitlines(keepends=True)
                    if "docs/changes.md" not in line
                ),
                encoding="utf-8",
            )

        problems, summary = self.broken(
            mutate, {"/changes/": "the changes page is not part of the ingested corpus yet"}
        )
        self.assertEqual([], problems)
        self.assertEqual(1, summary["recorded_exceptions"])

    def test_negative_a_bundle_with_no_contract_is_refused(self) -> None:
        def mutate(bundle: Path) -> None:
            (bundle / "docs" / "_contract.yaml").unlink()

        problems, _ = self.broken(mutate)
        self.assertTrue(any("carries no contract" in item for item in problems), problems)

    def test_negative_a_contract_with_no_mapping_is_refused(self) -> None:
        def mutate(bundle: Path) -> None:
            (bundle / "docs" / "_contract.yaml").write_text(
                "schema: something_else\n", encoding="utf-8"
            )

        problems, _ = self.broken(mutate)
        self.assertTrue(any("no top-level 'contract:'" in item for item in problems), problems)

    def test_negative_an_empty_ingestible_list_is_refused(self) -> None:
        def mutate(bundle: Path) -> None:
            (bundle / "docs" / "_contract.yaml").write_text(
                "contract:\n  fixed_ingestible: []\n  fixed_contract_only:\n"
                '    - "docs/_contract.yaml"\n',
                encoding="utf-8",
            )

        problems, _ = self.broken(mutate)
        self.assertTrue(any("fixed_ingestible is empty" in item for item in problems), problems)

    def test_a_staged_document_with_no_page_is_reported_rather_than_failed(self) -> None:
        def mutate(bundle: Path) -> None:
            (bundle / "docs" / "orphan.md").write_text("# Orphan\n", encoding="utf-8")
            contract = bundle / "docs" / "_contract.yaml"
            text = contract.read_text(encoding="utf-8")
            contract.write_text(
                text.replace(
                    '  fixed_contract_only:',
                    '    - "docs/orphan.md"\n  fixed_contract_only:',
                    1,
                ),
                encoding="utf-8",
            )

        problems, summary = self.broken(mutate)
        self.assertEqual([], problems)
        self.assertEqual(["docs/orphan.md"], summary["units_without_a_page"])
        self.assertIn("reported here and not failed", summary["noted_limitation"])


class TestTheBundleRefusesAnUnbuiltSite(unittest.TestCase):
    def test_negative_a_missing_site_exits_with_a_defect_message(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(SystemExit) as caught:
                builder.build(Path(tmp) / "no-site", Path(tmp) / "out")
            self.assertIn("the built site is missing", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
