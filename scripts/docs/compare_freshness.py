#!/usr/bin/env python3
"""Compare two sets of freshness manifests and require a documentation decision for a change.

The base set is what the documentation was written against. The candidate set is what the
release would ship. For every surface the comparison lists the entries the candidate adds and
the entries it drops, and then asks the only question that matters before promotion: does a
documented task cover this change?

`docs/freshness/coverage.json` is where that decision is recorded. A surface listed there with
its covering task ids is a decision somebody took; a surface listed nowhere is a decision
nobody has taken yet, and the comparison fails so that it is taken before the promotion rather
than discovered afterwards. A change to a source commit that changes no entry is reported and
passes: the surface did not move.

Usage:
    python3 scripts/docs/compare_freshness.py --base DIR --candidate DIR [--coverage FILE]
    python3 scripts/docs/compare_freshness.py --fixtures tests/freshness/fixtures
    python3 scripts/docs/compare_freshness.py --fixtures tests/freshness/fixtures --expect-change
Exit codes:
    0  no surface changed, or every changed surface is covered by a recorded decision
    1  a surface changed and no documented task covers it (or, under --expect-change, no
       surface change was caught at all)
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def load_directory(directory: Path) -> dict[str, dict]:
    manifests: dict[str, dict] = {}
    if not directory.is_dir():
        raise SystemExit(f"compare-freshness: FAIL (no manifest directory at {directory})")
    for path in sorted(directory.glob("*.json")):
        document = json.loads(path.read_text(encoding="utf-8"))
        surface = document.get("surface") or path.stem
        manifests[surface] = document
    if not manifests:
        raise SystemExit(f"compare-freshness: FAIL (no manifests in {directory})")
    return manifests


def load_coverage(path: Path) -> dict[str, list[str]]:
    if not path.is_file():
        return {}
    document = json.loads(path.read_text(encoding="utf-8"))
    covered: dict[str, list[str]] = {}
    for surface, record in (document.get("surfaces") or {}).items():
        task_ids = record.get("covered_by") or []
        if task_ids:
            covered[surface] = list(task_ids)
    return covered


def compare(base: dict[str, dict], candidate: dict[str, dict]) -> list[dict]:
    changes: list[dict] = []
    for surface in sorted(set(base) | set(candidate)):
        before = base.get(surface, {})
        after = candidate.get(surface, {})
        before_entries = set(before.get("entries") or [])
        after_entries = set(after.get("entries") or [])
        changes.append(
            {
                "surface": surface,
                "base_sha": before.get("source_sha"),
                "candidate_sha": after.get("source_sha"),
                "added": sorted(after_entries - before_entries),
                "removed": sorted(before_entries - after_entries),
                "source_moved": before.get("source_sha") != after.get("source_sha"),
            }
        )
    return changes


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base")
    parser.add_argument("--candidate")
    parser.add_argument("--fixtures", help="a directory holding base/ and candidate/ manifests")
    parser.add_argument("--coverage", default="docs/freshness/coverage.json")
    parser.add_argument(
        "--expect-change",
        action="store_true",
        help="run as a control: pass when a real surface change is caught, fail when none is",
    )
    args = parser.parse_args(argv)

    if args.fixtures:
        root = Path(args.fixtures).resolve()
        base_dir, candidate_dir = root / "base", root / "candidate"
    elif args.base and args.candidate:
        base_dir, candidate_dir = Path(args.base).resolve(), Path(args.candidate).resolve()
    else:
        parser.error("give --base and --candidate, or --fixtures")

    base = load_directory(base_dir)
    candidate = load_directory(candidate_dir)
    coverage = load_coverage(Path(args.coverage))

    changes = compare(base, candidate)
    caught = [c for c in changes if c["added"] or c["removed"]]
    uncovered: list[dict] = []
    for change in changes:
        added, removed = change["added"], change["removed"]
        moved = "" if change["source_moved"] else " (source unchanged)"
        if not added and not removed:
            note = "moved" if change["source_moved"] else "unchanged"
            print(
                f"compare-freshness: {change['surface']}: no surface change{(' — source ' + note) if note else ''}"
            )
            continue
        covering = coverage.get(change["surface"])
        state = f"covered by {covering}" if covering else "NO DOCUMENTED TASK COVERS IT"
        print(
            f"compare-freshness: {change['surface']}: "
            f"{change['base_sha'][:12] if change['base_sha'] else '?'} -> "
            f"{change['candidate_sha'][:12] if change['candidate_sha'] else '?'}{moved} — {state}"
        )
        for entry in added:
            print(f"  + {entry}")
        for entry in removed:
            print(f"  - {entry}")
        if not covering:
            uncovered.append(change)

    if args.expect_change:
        if caught:
            print(
                f"compare-freshness: PASS ({len(caught)} surface change(s) caught: "
                + ", ".join(change["surface"] for change in caught)
                + ")"
            )
            return 0
        print("compare-freshness: FAIL (this control expects a real surface change and none was caught)")
        return 1

    if uncovered:
        print(
            f"compare-freshness: FAIL ({len(uncovered)} surface(s) changed with no documented task "
            "covering the change; decide the documentation impact and record it in "
            f"{args.coverage})"
        )
        return 1
    print(f"compare-freshness: PASS ({len(changes)} surface(s) compared)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
