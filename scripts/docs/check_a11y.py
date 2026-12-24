#!/usr/bin/env python3
"""Check the presentation of every page the preview build serves.

Two halves, both mechanical:

* the built pages, for the structure a reader or an assistive technology needs — a language,
  a title, one first-level heading and no skipped level, a viewport that does not cap zoom, a
  skip link that points at the main landmark and a main landmark that can take focus, so the
  link moves focus and not only the scroll position, alternative text on every image, a
  caption and scoped headers on every table, a label on every form control, a name on every
  link, an accessible name on every navigation landmark, and no disabled control, positive
  tabindex, autofocus or meta refresh standing in for a status;
* the stylesheet, for the contrast floor and the reflow rules — every rule that sets `color`
  also sets `background-color` (so a text colour is never read against an inherited ground the
  checker would have to guess), every such pair measures at least 4.5:1, the design pack's
  Steel is never used as a text colour, no rule forces a width wider than 320 CSS px, and the
  reduced-motion block is there; a table that scrolls sideways keeps its row heading in view
  with its own ground and dividers, and a comparison table — Metric | Run A | Run B — keeps its
  row heading out of the values' way, with fixed columns so a value stays inside its own column.

What it does not prove is stated in docs/a11y/README.md: it reads markup and colour, not a
person's experience. The scripted journeys in docs/a11y/at-journeys.md are what a person runs.

Usage:
    python3 scripts/docs/check_a11y.py [--site DIR] [--css FILE]
Exit codes:
    0  every page and the stylesheet pass
    1  a page or the stylesheet fails a rule
    2  the built site or the stylesheet is missing
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

CONTRAST_FLOOR = 4.5
REFLOW_FLOOR_PX = 320
STEEL = "#6F7D95"

RULE = re.compile(r"([^{}]+)\{([^{}]*)\}", re.DOTALL)
DECLARATION = re.compile(r"([-a-zA-Z]+)\s*:\s*([^;]+)")
VAR = re.compile(r"var\((--[a-zA-Z0-9-]+)\)")
HEX = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
PX = re.compile(r"^(-?\d+(?:\.\d+)?)px$")


def relative_luminance(colour: str) -> float:
    value = colour.lstrip("#")
    if len(value) == 3:
        value = "".join(char * 2 for char in value)
    channels = []
    for index in (0, 2, 4):
        raw = int(value[index : index + 2], 16) / 255
        channels.append(raw / 12.92 if raw <= 0.03928 else ((raw + 0.055) / 1.055) ** 2.4)
    red, green, blue = channels
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast(one: str, two: str) -> float:
    first, second = relative_luminance(one), relative_luminance(two)
    lighter, darker = max(first, second), min(first, second)
    return (lighter + 0.05) / (darker + 0.05)


def palette(css: str) -> dict[str, str]:
    """The custom properties the stylesheet defines, as colour values."""
    out: dict[str, str] = {}
    for block in re.finditer(r":root\s*\{([^{}]*)\}", css, re.DOTALL):
        for name, value in DECLARATION.findall(block.group(1)):
            value = value.strip()
            if HEX.match(value):
                out[name] = value
    return out


def resolve(value: str, colours: dict[str, str]) -> str | None:
    value = value.strip()
    if HEX.match(value):
        return value
    match = VAR.search(value)
    if match:
        return colours.get(match.group(1))
    return None


def check_sticky_column(css: str, colours: dict[str, str], problems: list[str]) -> None:
    """The sticky run-identifier column keeps its own ground and owns its own dividers.

    At 320 CSS px a six-column sample table scrolls sideways inside its own container and the
    row's own heading stays in view, so a reader never has to scroll back to see which run a
    price belongs to. Two properties make that readable and neither is visible to a check of the
    markup:

      * the sticky cell paints an opaque ground (an unresolvable or see-through background lets
        the cells that scroll under it show through the run's name);
      * the sticky cell owns its border and the table does not collapse borders, because a
        collapsed border belongs to the table: as soon as the container scrolls it travels away
        with the scrolled cells and the run's name is left touching a half-scrolled number.
    """
    sticky: dict[str, str] | None = None
    collapse = ""
    # The comments in this stylesheet sit directly above the rule they explain, so they ride
    # along in the selector text a rule match carries; they are read as prose here, not as part
    # of a selector.
    uncommented = re.sub(r"/\*.*?\*/", "", css, flags=re.DOTALL)
    for match in RULE.finditer(uncommented):
        selector = " ".join(match.group(1).split())
        if selector.startswith("@"):
            continue
        declarations = {
            name.strip().lower(): value.strip()
            for name, value in DECLARATION.findall(match.group(2))
        }
        if selector == "table":
            collapse = declarations.get("border-collapse", "").strip()
        if 'th[scope="row"]' in selector and declarations.get("position", "").strip() == "sticky":
            sticky = declarations
    if sticky is None:
        problems.append(
            "stylesheets: no rule makes `th[scope=\"row\"]` sticky, so the row's own heading "
            "leaves view as its table scrolls sideways"
        )
        return
    if resolve(sticky.get("background-color", ""), colours) is None:
        problems.append(
            "stylesheets: the sticky `th[scope=\"row\"]` rule sets no opaque background-color "
            f"({sticky.get('background-color', 'none')!r}); the cells that scroll under it would "
            "show through the run's own heading"
        )
    zindex = sticky.get("z-index", "").strip()
    try:
        if int(zindex) < 1:
            raise ValueError(zindex)
    except ValueError:
        problems.append(
            f"stylesheets: the sticky `th[scope=\"row\"]` rule sets z-index {zindex!r}; the run's "
            "own heading has to paint above the cells that scroll under it"
        )
    if not any(name in sticky for name in ("border", "border-right")):
        problems.append(
            "stylesheets: the sticky `th[scope=\"row\"]` rule sets no border of its own; the "
            "divider between the run's name and the column beside it has to belong to the sticky "
            "cell, not to the table"
        )
    if collapse != "separate":
        problems.append(
            "stylesheets: the table sets border-collapse: "
            f"{collapse or 'auto'!r}; a collapsed border belongs to the table, so it travels "
            "away with the scrolled cells and the sticky column loses its dividers as soon as "
            "the container scrolls — border-collapse: separate with the border on the cell "
            "keeps them"
        )


def check_comparison_metrics(css: str, problems: list[str]) -> None:
    """The comparison tables put the two runs beside each other and nothing floats above them.

    Product's round-5 finding: at 320 CSS px the spend values were partly obscured beneath a
    fixed run identifier, and the clip counts did the same on the way down. A sticky row heading
    paints above the cells that scroll under it, which is right for a wide table that really
    travels sideways and wrong for a comparison laid out as `Metric | Run A | Run B`, where
    nothing has to scroll at all. So the comparison layout states both halves of that:

      * its row heading is `position: static`, so the metric and the two runs' values share one
        layer and no cell can be painted over by another;
      * its table is `table-layout: fixed`, so a column is as wide as the layout says and a
        single long value cannot push the table wider than the container it sits in.
    """
    position = ""
    layout = ""
    floating: list[str] = []
    uncommented = re.sub(r"/\*.*?\*/", "", css, flags=re.DOTALL)
    for match in RULE.finditer(uncommented):
        selector = " ".join(match.group(1).split())
        if selector.startswith("@") or "compare-metrics" not in selector:
            continue
        declarations = {
            name.strip().lower(): value.strip()
            for name, value in DECLARATION.findall(match.group(2))
        }
        if 'th[scope="row"]' in selector:
            position = declarations.get("position", "").strip()
        if selector.split()[-1] == "table":
            layout = declarations.get("table-layout", "").strip()
        if declarations.get("position", "").strip() == "sticky":
            floating.append(selector)
    if position != "static":
        problems.append(
            "stylesheets: the comparison table's `th[scope=\"row\"]` rule sets position "
            f"{position or 'nothing'!r}; a Metric | Run A | Run B table has nothing to scroll, "
            "and a sticky row heading paints over the values beside it"
        )
    if layout != "fixed":
        problems.append(
            "stylesheets: the comparison table sets table-layout "
            f"{layout or 'nothing'!r}; fixed columns are what keep a whole value inside its own "
            "column at 320 CSS px"
        )
    for selector in floating:
        problems.append(
            f"stylesheets: the comparison rule `{selector}` makes a cell sticky; the numbers of "
            "a Metric | Run A | Run B table are read beside their metric, and a cell floating "
            "above its neighbours obscures them"
        )


def check_stylesheet(css: str) -> tuple[list[str], dict]:
    problems: list[str] = []
    colours = palette(css)
    if not colours:
        problems.append("stylesheets: no :root colour custom properties were found")
    pairs: list[tuple[str, str, float]] = []
    rules = 0
    for match in RULE.finditer(css):
        selector = " ".join(match.group(1).split())
        if selector.startswith("@"):
            continue
        declarations = {
            name.strip().lower(): value.strip()
            for name, value in DECLARATION.findall(match.group(2))
        }
        if not declarations:
            continue
        rules += 1
        if "color" in declarations:
            if "background-color" not in declarations:
                problems.append(
                    f"stylesheets: the rule `{selector}` sets color without background-color, "
                    "so its contrast cannot be read without guessing an inherited ground"
                )
                continue
            foreground = resolve(declarations["color"], colours)
            background = resolve(declarations["background-color"], colours)
            if foreground is None:
                problems.append(
                    f"stylesheets: the rule `{selector}` sets a text colour that is not a "
                    f"resolvable hex or custom property: {declarations['color']!r}"
                )
            if background is None:
                problems.append(
                    f"stylesheets: the rule `{selector}` sets a background that is not a "
                    f"resolvable hex or custom property: {declarations['background-color']!r}"
                )
            if foreground and background:
                if foreground.upper() == STEEL or background.upper() == STEEL:
                    problems.append(
                        f"stylesheets: the rule `{selector}` uses Steel as a text or ground "
                        "colour; Steel is a boundary colour and measures 4.48:1 on Midnight"
                    )
                ratio = contrast(foreground, background)
                pairs.append((selector, f"{foreground} on {background}", ratio))
                if ratio < CONTRAST_FLOOR:
                    problems.append(
                        f"stylesheets: the rule `{selector}` sets {foreground} on {background} "
                        f"at {ratio:.2f}:1, under the {CONTRAST_FLOOR}:1 floor"
                    )
        for name in ("width", "min-width"):
            value = declarations.get(name)
            if not value:
                continue
            match_px = PX.match(value)
            if match_px and float(match_px.group(1)) > REFLOW_FLOOR_PX:
                problems.append(
                    f"stylesheets: the rule `{selector}` sets {name}: {value}, wider than "
                    f"{REFLOW_FLOOR_PX} CSS px; the page would scroll sideways at 320 px"
                )
    check_sticky_column(css, colours, problems)
    check_comparison_metrics(css, problems)
    if "prefers-reduced-motion: reduce" not in css:
        problems.append(
            "stylesheets: no `@media (prefers-reduced-motion: reduce)` block; a reader who "
            "asks for less motion is not answered"
        )
    if "position: sticky" not in css:
        problems.append(
            "stylesheets: no `position: sticky`; at 320 px a wide table scrolls sideways and "
            "the row's own heading leaves view, so a reader reaches the last column without "
            "knowing which run it belongs to"
        )
    if "white-space: pre-wrap" not in css:
        problems.append(
            "stylesheets: no `white-space: pre-wrap`; a quoted block would truncate or scroll "
            "instead of reflowing at 320 px"
        )
    worst = min(pairs, key=lambda item: item[2]) if pairs else None
    summary = {
        "rules": rules,
        "pairs": len(pairs),
        "lowest": worst,
    }
    return problems, summary


def strip_tags(fragment: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", fragment)).strip()


def check_page(relative: str, text: str) -> list[str]:
    problems: list[str] = []

    if not re.search(r"<html[^>]*\slang=\"[a-zA-Z-]+\"", text):
        problems.append(f"{relative}: the html element carries no lang attribute")
    title = re.search(r"<title>(.*?)</title>", text, re.DOTALL)
    if not title or not strip_tags(title.group(1)):
        problems.append(f"{relative}: the page has no non-empty title")

    headings = [
        (int(level), strip_tags(body))
        for level, body in re.findall(r"<h([1-6])[^>]*>(.*?)</h\1>", text, re.DOTALL)
    ]
    first_level = [level for level, _ in headings if level == 1]
    if len(first_level) != 1:
        problems.append(
            f"{relative}: the page has {len(first_level)} first-level heading(s); it needs "
            "exactly one"
        )
    previous = 0
    for level, label in headings:
        if previous and level > previous + 1:
            problems.append(
                f"{relative}: the heading `{label}` is an h{level} directly under an "
                f"h{previous}; a level is skipped"
            )
        previous = level

    viewport = re.search(r'<meta[^>]*name="viewport"[^>]*content="([^"]*)"', text)
    if not viewport:
        problems.append(f"{relative}: the page has no viewport meta tag")
    else:
        content = viewport.group(1).replace(" ", "").lower()
        if "user-scalable=no" in content or "user-scalable=0" in content:
            problems.append(f"{relative}: the viewport caps zoom with user-scalable=no")
        for match in re.finditer(r"maximum-scale=([\d.]+)", content):
            if float(match.group(1)) < 2:
                problems.append(
                    f"{relative}: the viewport caps zoom at maximum-scale="
                    f"{match.group(1)}; a reader cannot reach 400 %"
                )
        if "width=device-width" not in content:
            problems.append(f"{relative}: the viewport does not set width=device-width")

    main = re.search(r'<main[^>]*\sid="([^"]+)"[^>]*>', text)
    if not main:
        problems.append(f"{relative}: the page has no main landmark with an id")
    else:
        if not re.search(r'\stabindex="(-?\d+)"', main.group(0)):
            problems.append(
                f"{relative}: the main landmark is not focusable (no tabindex); a skip link "
                "scrolls to it and leaves focus on the body, so the next Tab goes back to "
                "the header"
            )
        skip = re.search(r'<a[^>]*class="skip-link"[^>]*href="#([^"]+)"', text)
        if not skip:
            problems.append(f"{relative}: the page has no skip link")
        elif skip.group(1) != main.group(1):
            problems.append(
                f"{relative}: the skip link points at #{skip.group(1)} and the main landmark "
                f"is #{main.group(1)}"
            )
        elif text.index(skip.group(0)) > text.index(main.group(0)):
            problems.append(f"{relative}: the skip link comes after the main landmark")

    for tag in re.findall(r"<img\b[^>]*>", text):
        if not re.search(r"\salt=", tag):
            problems.append(f"{relative}: an image has no alt attribute: {tag[:80]}")

    for tag in re.findall(r"<nav\b[^>]*>", text):
        if not re.search(r"aria-label(?:ledby)?=\"[^\"]+\"", tag):
            problems.append(f"{relative}: a navigation landmark has no accessible name: {tag}")

    for table in re.findall(r"<table\b.*?</table>", text, re.DOTALL):
        if "<caption" not in table:
            problems.append(f"{relative}: a table has no caption")
        for cell in re.findall(r"<th\b[^>]*>", table):
            if not re.search(r"\sscope=\"(?:col|row|colgroup|rowgroup)\"", cell):
                problems.append(f"{relative}: a table header cell has no scope attribute")
                break

    ids = set(re.findall(r'\sid="([^"]+)"', text))
    for tag in re.findall(r"<(?:textarea|input|select)\b[^>]*>", text):
        if re.search(r"type=\"(?:hidden|submit|button)\"", tag):
            continue
        control_id = re.search(r'\sid="([^"]+)"', tag)
        named = re.search(r"aria-label(?:ledby)?=\"[^\"]+\"", tag)
        labelled = control_id and re.search(
            r'<label[^>]*\sfor="%s"' % re.escape(control_id.group(1)), text
        )
        if not named and not labelled:
            problems.append(
                f"{relative}: a form control has no label: {tag[:80]}"
            )
        if control_id and control_id.group(1) not in ids:
            problems.append(f"{relative}: an unreachable control id: {control_id.group(1)}")

    for tag in re.findall(r"<[a-zA-Z][^>]*>", text):
        if re.search(r"\sdisabled(?=[\s>])", tag):
            problems.append(
                f"{relative}: a control is disabled ({tag[:80]}); a control that cannot act is "
                "stated in words, not rendered disabled"
            )
        if re.search(r'aria-disabled="true"', tag):
            problems.append(f"{relative}: a control is aria-disabled ({tag[:80]})")
        tabindex = re.search(r'tabindex="([^"]+)"', tag)
        if tabindex:
            try:
                if int(tabindex.group(1)) > 0:
                    problems.append(
                        f"{relative}: a positive tabindex ({tabindex.group(1)}) breaks the "
                        f"reading order: {tag[:80]}"
                    )
            except ValueError:
                problems.append(f"{relative}: tabindex is not an integer: {tag[:80]}")
        if re.search(r"\sautofocus(?=[\s>])", tag):
            problems.append(f"{relative}: autofocus takes the reader's place: {tag[:80]}")

    if re.search(r'<meta[^>]*http-equiv="refresh"', text, re.IGNORECASE):
        problems.append(f"{relative}: the page refreshes itself with a meta refresh")

    for href, body in re.findall(r'<a\b[^>]*href="([^"]*)"[^>]*>(.*?)</a>', text, re.DOTALL):
        if "<img" in body and re.search(r'alt="[^"]+"', body):
            continue
        if not strip_tags(body):
            problems.append(f"{relative}: a link to {href!r} has no text a reader can hear")
    return problems


def built_pages(site: Path) -> list[Path]:
    return sorted(site.rglob("*.html"))


def check(site: Path, css_path: Path) -> tuple[list[str], dict]:
    problems: list[str] = []
    pages = built_pages(site)
    for page in pages:
        relative = page.relative_to(site).as_posix()
        problems.extend(check_page(relative, page.read_text(encoding="utf-8")))
    css = css_path.read_text(encoding="utf-8")
    css_problems, css_summary = check_stylesheet(css)
    problems.extend(css_problems)
    summary = {"pages": [page.relative_to(site).as_posix() for page in pages], **css_summary}
    return problems, summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--site", default=str(Path(__file__).resolve().parents[2] / "_site"))
    parser.add_argument(
        "--css",
        default=str(Path(__file__).resolve().parents[2] / "assets" / "css" / "site.css"),
    )
    args = parser.parse_args(argv)
    site, css = Path(args.site), Path(args.css)
    if not site.is_dir():
        print(f"a11y: FAIL\n  - the built site is missing: {site}")
        return 2
    if not css.is_file():
        print(f"a11y: FAIL\n  - the stylesheet is missing: {css}")
        return 2
    problems, summary = check(site, css)
    if problems:
        print("a11y: FAIL")
        for problem in problems:
            print(f"  - {problem}")
        return 1
    lowest = summary["lowest"]
    print(
        f"a11y: PASS ({len(summary['pages'])} built page(s): lang, title, one h1, no skipped "
        "heading level, uncapped zoom, skip link to a focusable main landmark, alt text, caption and "
        "scoped headers, labelled controls, named links and landmarks, no disabled control, no "
        "positive tabindex, no autofocus, no meta refresh; "
        f"{summary['pairs']} colour pair(s) across {summary['rules']} rule(s) at or above "
        f"{CONTRAST_FLOOR}:1, lowest {lowest[2]:.2f}:1 in `{lowest[0]}` ({lowest[1]}); "
        "a table's row heading stays in view as it scrolls, a comparison table lays its runs "
        "beside each other with nothing floating over the values, and the reduced-motion block "
        "is present)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
