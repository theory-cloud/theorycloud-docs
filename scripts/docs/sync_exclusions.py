#!/usr/bin/env python3
"""Keep every exclusion list in the repository mechanically in sync.

`out_of_scope` in docs/_contract.yaml is the one list anybody edits. Two other files carry the
same list because they have to:

    _config.yml            `exclude`, so the site builder leaves those paths out
    scripts/docs/corpus.json  `excluded`, so the corpus collector leaves them out

`--write` copies the contract's list into both. `--check` compares the three as sets and fails
when one of them has an entry the others do not, which is what makes "an entry in one is an
entry in all" a property of the repository rather than a habit.

Usage:
    python3 scripts/docs/sync_exclusions.py --check
    python3 scripts/docs/sync_exclusions.py --write
Exit codes:
    0  the three lists agree (or were written)
    1  they differ; the message names the entry and the lists it is missing from
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import yamlish  # noqa: E402

BLOCK_START = "# --- exclusion list"
BLOCK_END = "# --- end exclusion list ---"
CORPUS_RELATIVE = Path("scripts") / "docs" / "corpus.json"
CORPUS_SCHEMA = "theorycloud_docs_corpus.v1"


def contract_exclusions(root: Path) -> list[str]:
    contract = yamlish.load(root / "docs" / "_contract.yaml")
    entries = contract.get("out_of_scope") or []
    if not isinstance(entries, list) or not all(isinstance(item, str) for item in entries):
        raise SystemExit("sync-exclusions: FAIL (out_of_scope must be a list of paths)")
    if len(set(entries)) != len(entries):
        raise SystemExit("sync-exclusions: FAIL (out_of_scope has a duplicate entry)")
    return sorted(entries)


def config_exclusions(root: Path) -> list[str]:
    config = yamlish.load(root / "_config.yml")
    entries = config.get("exclude") or []
    return sorted(str(item) for item in entries)


def corpus_exclusions(root: Path) -> list[str]:
    path = root / CORPUS_RELATIVE
    if not path.is_file():
        return []
    document = json.loads(path.read_text(encoding="utf-8"))
    return sorted(str(item) for item in document.get("excluded") or [])


def render_config(root: Path, entries: list[str]) -> str:
    """Rewrite the exclusion block of _config.yml, leaving everything else untouched."""
    path = root / "_config.yml"
    lines = path.read_text(encoding="utf-8").splitlines()
    try:
        start = next(index for index, line in enumerate(lines) if line.startswith(BLOCK_START))
        end = next(index for index, line in enumerate(lines) if line.startswith(BLOCK_END))
    except StopIteration as error:  # pragma: no cover - the markers are part of the file
        raise SystemExit(f"sync-exclusions: FAIL (_config.yml has no exclusion block markers: {error})")
    block = [lines[start], "exclude:"]
    block.extend(f'  - "{entry}"' for entry in entries)
    return "\n".join(lines[:start] + block + lines[end:]) + "\n"


def render_corpus(root: Path, entries: list[str]) -> str:
    path = root / CORPUS_RELATIVE
    document = {}
    if path.is_file():
        document = json.loads(path.read_text(encoding="utf-8"))
    document.update(
        {
            "schema": CORPUS_SCHEMA,
            "description": (
                "The corpus collector's own view of the scope contract. `ingestibleClasses` names "
                "the contract classes that are collected; `excluded` is out_of_scope, kept in "
                "sync by scripts/docs/sync_exclusions.py."
            ),
            "ingestibleClasses": ["fixed_ingestible", "sanctioned_optional_ingestible"],
            "excluded": entries,
        }
    )
    return json.dumps(document, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=".")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--write", action="store_true")
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    contract = contract_exclusions(root)

    if args.write:
        (root / "_config.yml").write_text(render_config(root, contract), encoding="utf-8")
        (root / CORPUS_RELATIVE).write_text(render_corpus(root, contract), encoding="utf-8")
        print(f"sync-exclusions: wrote {len(contract)} entries into _config.yml and {CORPUS_RELATIVE}")
        return 0

    lists = {
        "docs/_contract.yaml out_of_scope": contract,
        "_config.yml exclude": config_exclusions(root),
        f"{CORPUS_RELATIVE} excluded": corpus_exclusions(root),
    }
    names = list(lists)
    all_entries = sorted({entry for values in lists.values() for entry in values})
    problems: list[str] = []
    for entry in all_entries:
        missing = [name for name in names if entry not in lists[name]]
        if missing:
            problems.append(f"{entry}: present in some lists, missing from {missing}")

    if problems:
        print("sync-exclusions: FAIL")
        for problem in problems:
            print(f"  - {problem}")
        print("  run python3 scripts/docs/sync_exclusions.py --write")
        return 1
    print(
        "sync-exclusions: PASS "
        f"({len(all_entries)} entries agree across {len(names)} lists)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
