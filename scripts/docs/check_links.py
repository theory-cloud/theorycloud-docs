#!/usr/bin/env python3
"""Check the built site's internal links and root paths.

The canonical origin is undecided — the apex audit and the DNS cutover belong to the operator
at P6 — so no page may hard-code one and no check may assume one. Every internal reference is
resolved inside the built site instead:

  * a reference that starts with `/` resolves from the site root;
  * anything else resolves from the page it sits on;
  * a reference may not climb out of the site root;
  * the target must exist: a file, a directory's index.html, or the same path with `.html`.

External references are listed and not fetched: a build that reaches the network to check a
link is a build that fails when somebody else's site does.

Usage:
    python3 scripts/docs/check_links.py [_site] [--root DIR]
Exit codes:
    0  every internal reference resolves
    1  a reference does not resolve, or climbs out of the site root
    2  the built site is not there
"""

from __future__ import annotations

import argparse
import posixpath
import re
import sys
from pathlib import Path

REFERENCE = re.compile(r"""(?:href|src)\s*=\s*["']([^"']+)["']""")
SKIP_PREFIXES = ("#", "mailto:", "tel:", "javascript:", "data:", "http://", "https://", "//")


def is_external(reference: str) -> bool:
    return reference.startswith(("http://", "https://", "//"))


def resolve(page: Path, reference: str, site: Path) -> tuple[str | None, str]:
    """Return (resolved path relative to site, problem). A problem is an empty string on success."""
    target = reference.split("#", 1)[0].split("?", 1)[0]
    if target == "":
        return None, ""
    if target.startswith("//"):
        return None, ""
    if target.startswith("/"):
        resolved = posixpath.normpath(target.lstrip("/"))
    else:
        base = posixpath.dirname(str(page.relative_to(site)).replace("\\", "/"))
        resolved = posixpath.normpath(posixpath.join(base, target))
    if resolved == ".":
        resolved = ""
    if resolved.startswith(".."):
        return None, f"climbs out of the site root: {reference}"
    candidate = site / resolved
    if candidate.is_dir():
        index = candidate / "index.html"
        if index.is_file():
            return resolved, ""
        return None, f"directory without an index page: {reference}"
    if candidate.is_file():
        return resolved, ""
    if (site / (resolved + ".html")).is_file():
        return resolved, ""
    return None, f"no such target in the built site: {reference}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("site", nargs="?", default="_site")
    parser.add_argument("--root", default=".")
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    site = (root / args.site).resolve()
    if not site.is_dir():
        print(
            f"check-links: ERROR — the built site {args.site} is not there; build it first",
            file=sys.stderr,
        )
        return 2

    pages = sorted(site.rglob("*.html"))
    problems: list[str] = []
    internal = 0
    external: set[str] = set()

    for page in pages:
        text = page.read_text(encoding="utf-8", errors="replace")
        for reference in REFERENCE.findall(text):
            if reference.startswith(SKIP_PREFIXES) and not reference.startswith("//"):
                continue
            if is_external(reference):
                external.add(reference)
                continue
            if reference.startswith("//"):
                external.add(reference)
                continue
            internal += 1
            _, problem = resolve(page, reference, site)
            if problem:
                problems.append(f"{page.relative_to(site)}: {problem}")

    if problems:
        print("check-links: FAIL")
        for problem in problems:
            print(f"  - {problem}")
        return 1
    print(
        f"check-links: PASS ({len(pages)} page(s), {internal} internal reference(s) resolved, "
        f"{len(external)} external reference(s) listed and not fetched)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
