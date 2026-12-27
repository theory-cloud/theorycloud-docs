#!/usr/bin/env python3
"""Build the knowledge-base publication bundle from the built site.

The knowledge base does not read HTML, and it does not read this repository's own contract
format. It reads a directory of markdown documents under `<bundle>/docs/` plus a
`<bundle>/docs/_contract.yaml` in its own `contract:` shape, and it stages everything under the
`docs/` prefix of its source locator. So this script does the translation:

* one staged markdown document per built page, rendered from the built page's own `<main>`
  content, with the site chrome, the navigation and every template construct gone. Rendering
  from the built page rather than the source file is what carries the guide's steps and its
  twenty contract fields into the corpus: those are assembled by the page layout, and a
  front-matter strip would drop them;
* `<bundle>/docs/_contract.yaml` in the knowledge base's format — a top-level `contract:`
  mapping that names *every* staged document explicitly, so the knowledge base's own audit
  reports a staged file that went missing rather than silently ingesting a shorter corpus.
  A non-empty `contract:` also takes the knowledge base off its legacy fixed-file contract,
  which expects a six-page topic layout this site does not have and never will;
* `<bundle>/coverage-map.json`, beside `docs/` and never inside it, so the record of which
  built page became which staged document travels with the bundle without being uploaded as
  documentation. `scripts/docs/check_kt_coverage.py` reads it.

No knowledge base triad (`_concepts` / `_patterns` / `_decisions`) is staged. This site's
triads are its own format and are contract-only; the knowledge base would read them as
`concepts`/`patterns`/`decisions` units of a shape they are not, so the bundle carries markdown
and the contract and nothing else.

One fenced exception is the operator's own text and is deliberately left as authored: the
verbatim quotation of `THE_ASPIRING_ETHOS.md` on the Ethos page preserves its source reference
line — including its `[image1]` reference definition, which carries an inline `data:` image — for
byte and character fidelity with the authored document, which the `ethos-fidelity` controls pin.
Every article element outside that quotation renders cleanly: no inline `data:` image, and no
emphasis marker inside a heading.

The route-to-path rule is fixed and stated once here, because the coverage check and the
evaluation suite both depend on it:

    /                       -> docs/index.md
    /guide/                 -> docs/guide/index.md
    /<segment>/             -> docs/<segment>.md
    /<segment>/<slug>/      -> docs/<segment>/<slug>.md

Usage:
    python3 scripts/docs/build_kt_bundle.py --site _site --out dist/kt-bundle
Exit codes:
    0  the bundle was written
    1  the built site is missing, or a staged document would carry template residue
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from html.parser import HTMLParser
from pathlib import Path

SCHEMA = "theorycloud_docs_kt_bundle.v1"
CONTRACT_SCHEMA = "theorycloud_docs_kt_contract.v1"

# Written at the top of the staged contract: the knowledge base reads the `contract:` mapping
# and ignores this note, and a reviewer reads the note before the list.
CONTRACT_HEADER = """\
# The documentation scope this bundle declares to the knowledge base.
#
# KnowledgeTheory reads this file from the `docs/` directory of a module stage and takes the
# top-level `contract:` mapping as the whole scope: a non-empty mapping replaces its legacy
# fixed-file contract, which expects a topic layout this site does not use. Every staged
# document is named explicitly in `fixed_ingestible`, so a file that goes missing from the
# bundle is reported by the knowledge base's own audit instead of quietly shrinking the corpus.
#
# Nothing here is this repository's own docs/_contract.yaml: that file is the site's scope
# contract in its own format, and it is never copied into this bundle.
schema: {schema}
contract:
  fixed_ingestible:
{ingestible}
  fixed_contract_only:
    - "docs/_contract.yaml"
  sanctioned_optional_ingestible: []
  out_of_scope: []
"""

# Tags whose content never becomes corpus text.
SKIP_TAGS = frozenset({"nav", "script", "style", "noscript", "svg", "form", "template"})

MAIN = re.compile(r"<main\b[^>]*>(.*?)</main>", re.DOTALL)
HEADING_TAGS = frozenset({"h1", "h2", "h3", "h4", "h5", "h6"})
TITLE = re.compile(r"<h1\b[^>]*>(.*?)</h1>", re.DOTALL)
TAG = re.compile(r"<[^>]+>")
TEMPLATE_MARKERS = ("{%", "{{", "%}", "}}")


class TemplateResidue(Exception):
    """A staged document still carries something the site template should have rendered."""


def strip_tags(fragment: str) -> str:
    return re.sub(r"\s+", " ", TAG.sub("", fragment)).strip()


class MarkdownRenderer(HTMLParser):
    """Render the `<main>` content of a built page as a standalone markdown document.

    The conversion is deliberately small and explicit: it names every tag it renders and
    passes everything else through as text, so a page that grows a new element does not lose
    its words from the corpus. It never emits raw HTML, never emits a link to a page that the
    build did not produce, and drops the site chrome the page already repeats on every route.

    Two things the pages carry are presentation rather than language, and both are kept out of
    the corpus:

    * an inline `data:` image URI is the picture itself, not an address, so its base64 payload
      is never staged — and neither is the alt text of a decorative brand mark;
    * an emphasis marker inside a heading would turn the heading's own words into
      `**Our conviction**` and `*Agency...*`, in the chunk's title as well as its text, so
      `strong`/`b`, `em`/`i` and `dt` emit their markers only outside a heading.
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.chunks: list[str] = []
        self.space = False
        self.skip = 0
        self.pre = 0
        self.heading_level = 0
        self.hrefs: list[str] = []
        self.lists: list[str] = []
        self.table: list[list[str]] | None = None
        self.row: list[str] | None = None
        self.cell: list[str] | None = None
        self.ordered_index: list[int] = []

    # --- output helpers -------------------------------------------------------------------

    def write(self, text: str) -> None:
        self.chunks.append(text)

    def flush_space(self) -> None:
        """Emit the whitespace that stood between two pieces of text, as one space.

        The built pages are indented HTML, so every tag is surrounded by newlines and
        indentation that mean nothing. Collapsing that to a pending flag keeps a stray space
        out of the markdown while keeping the space a reader needs between two words that
        happened to sit either side of an inline tag.
        """
        if not self.space:
            return
        self.space = False
        joined = "".join(self.chunks)
        if joined and not joined.endswith((" ", "\n")):
            self.write(" ")

    def inline(self, marker: str) -> None:
        self.flush_space()
        self.write(marker)

    def blank(self) -> None:
        self.space = False
        joined = "".join(self.chunks)
        if not joined or joined.endswith("\n\n"):
            return
        self.write("\n" if joined.endswith("\n") else "\n\n")

    def newline(self) -> None:
        self.space = False
        if self.chunks and not "".join(self.chunks[-2:]).endswith("\n"):
            self.write("\n")

    # --- the parser -----------------------------------------------------------------------

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = {name: (value or "") for name, value in attrs}
        classes = attributes.get("class", "").split()

        if tag in SKIP_TAGS:
            self.skip += 1
            return
        if self.skip:
            return
        if self.table is not None:
            self._table_start(tag, classes)
            return

        if tag in HEADING_TAGS:
            self.blank()
            self.write("#" * int(tag[1]) + " ")
            self.space = False
            self.heading_level = int(tag[1])
        elif tag == "p":
            self.blank()
        elif tag in {"ul", "ol"}:
            self.blank()
            self.lists.append(tag)
            self.ordered_index.append(0)
        elif tag == "li":
            self.newline()
            if self.lists and self.lists[-1] == "ol":
                self.ordered_index[-1] += 1
                self.write(f"{self.ordered_index[-1]}. ")
            else:
                self.write("- ")
        elif tag == "a":
            self.hrefs.append(attributes.get("href", ""))
            self.inline("[")
        elif tag in {"strong", "b"}:
            if not self.heading_level:
                self.inline("**")
        elif tag in {"em", "i"}:
            if not self.heading_level:
                self.inline("*")
        elif tag == "code":
            self.inline("`")
        elif tag == "pre":
            self.pre += 1
            self.blank()
            self.write("```\n")
        elif tag == "dt":
            if not self.heading_level:
                self.blank()
                self.inline("**")
        elif tag == "dd":
            self.newline()
        elif tag == "span" and "badge" in classes:
            self.newline()
        elif tag == "span" and "muted" in classes:
            self.space = False
            self.write(" — ")
        elif tag == "table":
            self.blank()
            self.table = []
        elif tag == "br":
            self.newline()
        elif tag == "hr":
            self.blank()
            self.write("---\n\n")
        elif tag == "img":
            alt = attributes.get("alt", "")
            source = attributes.get("src", "")
            # An inline `data:` URI is the picture itself, not an address to it: the pages carry
            # their brand marks as base64 PNGs directly in the `src` attribute. Staged as
            # markdown it becomes a base64 image payload sitting in the middle of the corpus
            # text, beside the page's own sentences, where the knowledge base chunks and embeds
            # it. The scheme is compared the way a browser reads it — lower-cased, and with the
            # whitespace a `src` attribute may carry stripped — because `DATA:...` and a padded
            # value name the same inline picture as the lower-case one, and a literal byte
            # comparison would stage the two spellings it did not anticipate. The image's words
            # are its alt text, and the alt text of a decorative brand mark is empty or a label
            # for the picture rather than a sentence of the page, so nothing is staged for it.
            # Every other source is an address a reader can follow and keeps the markdown image
            # it already had.
            if source.strip().lower().startswith("data:"):
                return
            if alt and source:
                self.write(f"![{alt}]({source})")

    def _table_start(self, tag: str, classes: list[str]) -> None:
        del classes
        if tag == "tr":
            self.row = []
        elif tag in {"th", "td"}:
            self.cell = []
        elif tag == "caption":
            self.blank()

    def handle_endtag(self, tag: str) -> None:
        if tag in SKIP_TAGS:
            self.skip = max(0, self.skip - 1)
            return
        if self.skip:
            return
        if tag in HEADING_TAGS:
            self._heading_end(tag)
            return
        if self.table is not None and tag != "table":
            self._table_end(tag)
            return

        if tag in {"p", "blockquote"}:
            self.blank()
        elif tag in {"ul", "ol"}:
            self.lists.pop()
            self.ordered_index.pop()
            self.blank()
        elif tag == "li":
            self.newline()
        elif tag == "a":
            href = self.hrefs.pop() if self.hrefs else ""
            self.space = False
            self.write(f"]({href})" if href else "]()")
        elif tag in {"strong", "b"}:
            if not self.heading_level:
                self.space = False
                self.write("**")
        elif tag in {"em", "i"}:
            if not self.heading_level:
                self.space = False
                self.write("*")
        elif tag == "code":
            self.space = False
            self.write("`")
        elif tag == "pre":
            self.pre = max(0, self.pre - 1)
            self.write("\n```\n\n")
        elif tag == "dt":
            if not self.heading_level:
                self.write("**")
        elif tag == "dd":
            self.write("\n")
        elif tag == "table":
            self._emit_table()
            self.table = None

    def _heading_end(self, tag: str) -> None:
        """Close a heading, before the table branch can return ahead of it.

        A malformed page can open a heading and then open a table inside it without closing the
        table: the heading's own end tag then arrives while the table is still open, and the
        table branch returns before the heading is closed — leaving `heading_level` set for the
        rest of the document, hitting every later `strong`, `em` and `dt` marker, while the open
        table swallows the body text. So the heading close is handled first here: the level is
        reset, and a table left open inside the heading is emitted rather than kept.

        A heading whose close tag arrives with a table open and no heading level set is a
        heading inside a table cell, which never set the level: there is nothing to close and
        the cell and the table are left exactly as they were.
        """
        del tag
        if self.table is not None and not self.heading_level:
            return
        self.heading_level = 0
        if self.table is not None:
            self._emit_table()
            self.table = None
            self.row = None
            self.cell = None
        self.blank()

    def _table_end(self, tag: str) -> None:
        if tag in {"th", "td"} and self.cell is not None and self.row is not None:
            self.row.append(" ".join("".join(self.cell).split()))
            self.cell = None
        elif tag == "tr" and self.row is not None and self.table is not None:
            self.table.append(self.row)
            self.row = None

    def _emit_table(self) -> None:
        rows = [row for row in (self.table or []) if row]
        if not rows:
            return
        width = max(len(row) for row in rows)
        rows = [row + [""] * (width - len(row)) for row in rows]
        header, *body = rows
        lines = ["| " + " | ".join(header) + " |", "| " + " | ".join(["---"] * width) + " |"]
        lines += ["| " + " | ".join(row) + " |" for row in body]
        self.blank()
        self.write("\n".join(lines) + "\n\n")

    def handle_data(self, data: str) -> None:
        if self.skip:
            return
        if self.table is not None:
            if self.cell is not None:
                self.cell.append(data)
            return
        if self.pre:
            self.write(data)
            return
        if not data.strip():
            self.space = True
            return
        if data[0].isspace():
            self.space = True
        self.flush_space()
        self.write(" ".join(data.split()))
        if data[-1].isspace():
            self.space = True

    def text(self) -> str:
        raw = "".join(self.chunks)
        lines = [line.strip() for line in raw.splitlines()]
        cleaned = "\n".join(lines)
        cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
        cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
        return cleaned.strip() + "\n"


def html_to_markdown(fragment: str) -> str:
    """The `<main>` content of a built page, as a markdown document."""
    renderer = MarkdownRenderer()
    renderer.feed(fragment)
    renderer.close()
    return renderer.text()


def built_pages(site: Path) -> list[tuple[str, Path]]:
    """Every page the build produced: (route, file), sorted by route.

    A built page is an `index.html` under the site root: `permalink: pretty` gives every page a
    directory and an index file, so the directory is the route. Anything else the build copies
    — a static file, an asset, a generated output — is not a page and is not staged.
    """
    pages: list[tuple[str, Path]] = []
    for path in sorted(site.rglob("index.html")):
        relative = path.parent.relative_to(site).as_posix()
        route = "/" if relative == "." else f"/{relative}/"
        pages.append((route, path))
    return sorted(pages)


def staged_path(route: str) -> str:
    """The staged corpus path for a built route. See the module docstring for the rule."""
    segments = [segment for segment in route.split("/") if segment]
    if not segments:
        return "docs/index.md"
    if segments == ["guide"]:
        return "docs/guide/index.md"
    return "docs/" + "/".join(segments) + ".md"


def render_page(path: Path) -> str:
    """One built page as a markdown document, with the site chrome outside `<main>` dropped."""
    built = path.read_text(encoding="utf-8")
    match = MAIN.search(built)
    if not match:
        raise TemplateResidue(f"{path}: the built page carries no <main> content")
    return html_to_markdown(match.group(1))


def check_staged(text: str, where: str) -> None:
    """Refuse a staged document that is not a clean standalone markdown file."""
    if text.startswith("---"):
        raise TemplateResidue(f"{where}: the staged document starts with a front-matter fence")
    for marker in TEMPLATE_MARKERS:
        if marker in text:
            raise TemplateResidue(
                f"{where}: the staged document carries template residue ({marker!r}), so the "
                "page was rendered from its source rather than from the built site"
            )
    if not text.strip():
        raise TemplateResidue(f"{where}: the staged document is empty")


def contract_yaml(staged: list[str]) -> str:
    """The knowledge base's own contract format, naming every staged document explicitly."""
    lines = "\n".join(f'    - "{path}"' for path in staged)
    return CONTRACT_HEADER.format(schema=CONTRACT_SCHEMA, ingestible=lines)


def build(site: Path, out: Path) -> dict:
    """Write the bundle into `out` and return the coverage map."""
    if not site.is_dir():
        raise SystemExit(
            f"kt-bundle: FAIL (the built site is missing: {site}. "
            "Run: bundle exec jekyll build --trace)"
        )
    pages = built_pages(site)
    if not pages:
        raise SystemExit(f"kt-bundle: FAIL (the built site at {site} has no pages)")

    docs = out / "docs"
    if docs.exists():
        shutil.rmtree(docs)
    docs.mkdir(parents=True)

    entries: list[dict[str, str]] = []
    staged: list[str] = []
    for route, path in pages:
        staged_rel = staged_path(route)
        text = render_page(path)
        check_staged(text, staged_rel)
        target = out / staged_rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        staged.append(staged_rel)
        entries.append(
            {
                "route": route,
                "built": path.relative_to(site).as_posix(),
                "staged": staged_rel,
            }
        )

    ordered = sorted(set(staged))
    (docs / "_contract.yaml").write_text(contract_yaml(ordered), encoding="utf-8")

    coverage = {
        "schema": SCHEMA,
        "contract": "docs/_contract.yaml",
        "staged": ordered,
        "pages": entries,
    }
    (out / "coverage-map.json").write_text(
        json.dumps(coverage, indent=2, sort_keys=False) + "\n", encoding="utf-8"
    )
    return coverage


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--site", default="_site", help="the built site (default: _site)")
    parser.add_argument("--out", default="dist/kt-bundle", help="the bundle directory to write")
    args = parser.parse_args(argv)

    site = Path(args.site)
    out = Path(args.out)
    try:
        coverage = build(site, out)
    except TemplateResidue as residue:
        print(f"kt-bundle: FAIL ({residue})")
        return 1

    print(
        f"kt-bundle: PASS ({len(coverage['pages'])} built page(s) staged as "
        f"{len(coverage['staged'])} markdown document(s) under {out}/docs, with "
        f"{out}/docs/_contract.yaml naming every one of them, and the coverage map beside it at "
        f"{out}/coverage-map.json)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
