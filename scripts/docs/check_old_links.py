#!/usr/bin/env python3
"""Test the old-link map against the built preview site.

`docs/old-links/inventory.json` records the deep links and anchors that exist under
theorycloud.ai today, read once from public DNS and public HTTP, and where each one goes when
the new documentation is served there. The map is only worth keeping if the targets it names
exist, so this check runs against the built site — a local build or a CI artifact, never a
public address:

  * every mapped target resolves in the built site, the same way `check_links.py` resolves a
    root-relative reference;
  * when a mapped entry carries an anchor, the built target carries that id;
  * every entry has an observed HTTP status, and every entry with no successor names the owner
    of the next step instead — an empty disposition is a hole in the map, not a decision;
  * every `old` path appears once;
  * at least one entry maps to a page in this build, so a map that maps nothing cannot pass.

Nothing here fetches anything: the observations were made once and recorded with their date,
and this check reads only files in this repository.

Usage:
    python3 scripts/docs/check_old_links.py [--root DIR] [--built _site]
                                            [--inventory docs/old-links/inventory.json]
Exit codes:
    0  every mapped target resolves and every entry is accounted for
    1  a target does not resolve, an anchor is missing, or an entry is a hole
    2  the inventory or the built site is not there
"""

from __future__ import annotations

import argparse
import json
import posixpath
import sys
from pathlib import Path

MAX_ANCHOR_WINDOW = 400


def resolve(site: Path, target: str) -> tuple[bool, str]:
    """Resolve a root-relative path in the built site, as check_links.py does."""
    path = posixpath.normpath(target.lstrip("/"))
    if path == ".":
        path = ""
    candidate = site / path
    if candidate.is_dir():
        index = candidate / "index.html"
        if index.is_file():
            return True, str(index)
        return False, f"{target}: directory without an index page in the built site"
    if candidate.is_file():
        return True, str(candidate)
    if (site / (path + ".html")).is_file():
        return True, str(site / (path + ".html"))
    return False, f"{target}: no such target in the built site"


def check(root: Path, inventory_name: str, built_name: str) -> list[str]:
    problems: list[str] = []
    inventory_path = root / inventory_name
    site = root / built_name
    if not inventory_path.is_file():
        return [f"{inventory_name}: the inventory is not there"]
    if not site.is_dir():
        return [f"{built_name}: the built site is not there; build it first"]

    document = json.loads(inventory_path.read_text(encoding="utf-8"))
    links = document.get("links")
    if not isinstance(links, list) or not links:
        return [f"{inventory_name}: no links are recorded"]

    if not document.get("inventoryDate"):
        problems.append(f"{inventory_name}: no inventory date")
    if document.get("evidenceClass") != "discovery":
        problems.append(
            f"{inventory_name}: the observations are a public read; the evidence class is "
            "'discovery'"
        )

    seen: set[str] = set()
    mapped = 0
    for entry in links:
        old = entry.get("old")
        if not isinstance(old, str) or not old.startswith("/"):
            problems.append(f"{inventory_name}: entry {entry!r} has no root-relative old path")
            continue
        if old in seen:
            problems.append(f"{old}: appears twice in the inventory")
        seen.add(old)

        if not isinstance(entry.get("observedStatus"), int):
            problems.append(f"{old}: no observed HTTP status recorded")

        target = entry.get("new")
        if target is None:
            if not entry.get("disposition") or not entry.get("owner"):
                problems.append(
                    f"{old}: no successor, and no disposition and owner recorded — a hole in the "
                    "map is not a decision"
                )
            continue
        if not isinstance(target, str) or not target.startswith("/"):
            problems.append(f"{old}: 'new' must be a root-relative path or null")
            continue

        page, _, fragment = target.partition("#")
        ok, resolved = resolve(site, page)
        if not ok:
            problems.append(f"{old}: {resolved}")
            continue
        mapped += 1
        if fragment:
            text = Path(resolved).read_text(encoding="utf-8", errors="replace")
            if f'id="{fragment}"' not in text and f"id='{fragment}'" not in text:
                problems.append(
                    f"{old}: the mapped target {page} carries no element with id {fragment!r}"
                )

    if mapped == 0:
        problems.append(
            f"{inventory_name}: no entry maps to a page in this build; the test would pass "
            "without testing anything"
        )
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=".")
    parser.add_argument("--built", default="_site")
    parser.add_argument("--inventory", default="docs/old-links/inventory.json")
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    if not (root / args.inventory).is_file():
        print(f"old-links: ERROR — {args.inventory} is not there", file=sys.stderr)
        return 2
    if not (root / args.built).is_dir():
        print(f"old-links: ERROR — {args.built} is not there; build the site first", file=sys.stderr)
        return 2

    problems = check(root, args.inventory, args.built)
    if problems:
        print("old-links: FAIL")
        for problem in problems:
            print(f"  - {problem}")
        return 1
    document = json.loads((root / args.inventory).read_text(encoding="utf-8"))
    mapped = sum(1 for entry in document["links"] if entry.get("new"))
    print(
        f"old-links: PASS ({len(document['links'])} inventoried links, {mapped} mapped to a page "
        f"this build serves and resolved there, "
        f"{len(document['links']) - mapped} with no successor and an owner named)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
