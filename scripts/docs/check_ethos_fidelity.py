#!/usr/bin/env python3
"""The Ethos fidelity check: the page's text must equal the vendored copy, byte for byte.

The Aspiring Ethos is operator-authored and hosted verbatim. "Verbatim" is a claim about
bytes, so it is checked as one:

  * the vendored copy of the text is committed at `docs/ethos/THE_ASPIRING_ETHOS.md`;
  * the page carries the text inside the one region marked `id="ethos-canonical"`, HTML-escaped
    only where the text itself contains a `<` or a `>`;
  * this check unescapes that region and compares it with the vendored copy character for
    character, and then compares the built page the same way when the site has been built.

A single changed, added, removed or reordered byte fails the check, and the difference is
reported by position — never repaired here. Nothing in this script edits either side: repairing
a drift is a human step on the host that holds the authoring source, and
`scripts/docs/sync_ethos.py` names it.

Usage:
    python3 scripts/docs/check_ethos_fidelity.py [--root DIR] [--page ethos.md]
                                                 [--vendor docs/ethos/THE_ASPIRING_ETHOS.md]
                                                 [--built _site/ethos/index.html]
Exit codes:
    0  the page, the built page and the vendored copy carry the same bytes
    1  a difference, a missing region, or a missing vendored copy
    2  the page is not there
"""

from __future__ import annotations

import argparse
import html
import re
import sys
from pathlib import Path

REGION = re.compile(r'<pre\b[^>]*\bid="ethos-canonical"[^>]*>', re.S)
CLOSE = "</pre>"


def extract_region(text: str) -> str | None:
    """The canonical region's raw content, or None when the region is not there.

    The region's content starts after the newline that ends the opening tag and ends where
    `</pre>` begins, so the surrounding page cannot leak into the text.
    """
    opening = REGION.search(text)
    if not opening:
        return None
    start = text.find("\n", opening.end())
    if start < 0:
        return None
    end = text.find(CLOSE, start)
    if end < 0:
        return None
    return text[start + 1 : end]


def first_difference(left: str, right: str) -> str:
    """Where two texts first differ, by position, with a short window around it."""
    limit = min(len(left), len(right))
    for index in range(limit):
        if left[index] != right[index]:
            return (
                f"first difference at character {index}: "
                f"{left[index:index + 12]!r} against {right[index:index + 12]!r}"
            )
    if len(left) != len(right):
        return f"one text ends at character {limit} and the other continues: {len(left)} against {len(right)}"
    return "the texts are equal"


def compare(label: str, text: str, vendor: str, problems: list[str]) -> None:
    if text == vendor:
        return
    problems.append(f"{label}: {first_difference(text, vendor)}")


def check(root: Path, page_name: str, vendor_name: str, built_name: str) -> list[str]:
    problems: list[str] = []
    page = root / page_name
    vendor_path = root / vendor_name
    if not vendor_path.is_file():
        problems.append(f"{vendor_name}: the vendored copy is not there")
        return problems
    vendor = vendor_path.read_text(encoding="utf-8")

    source = page.read_text(encoding="utf-8")
    region = extract_region(source)
    if region is None:
        problems.append(f"{page_name}: no region marked id=\"ethos-canonical\"")
        return problems
    compare(f"{page_name}: the page text", html.unescape(region), vendor, problems)

    built = root / built_name
    if built.is_file():
        built_region = extract_region(built.read_text(encoding="utf-8"))
        if built_region is None:
            problems.append(f"{built_name}: the built page has no canonical region")
        else:
            compare(
                f"{built_name}: the built page text", html.unescape(built_region), vendor, problems
            )
    else:
        problems.append(f"{built_name}: the built page is not there; build the site first")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=".")
    parser.add_argument("--page", default="ethos.md")
    parser.add_argument("--vendor", default="docs/ethos/THE_ASPIRING_ETHOS.md")
    parser.add_argument("--built", default="_site/ethos/index.html")
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    if not (root / args.page).is_file():
        print(f"ethos-fidelity: ERROR — {args.page} is not there", file=sys.stderr)
        return 2
    problems = check(root, args.page, args.vendor, args.built)
    if problems:
        print("ethos-fidelity: FAIL")
        for problem in problems:
            print(f"  - {problem}")
        return 1
    vendor = (root / args.vendor).read_text(encoding="utf-8")
    print(
        "ethos-fidelity: PASS (the page and the built page carry the vendored copy of the "
        f"Ethos byte for byte: {len(vendor.encode('utf-8'))} bytes, "
        f"{len(vendor.splitlines())} lines)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
