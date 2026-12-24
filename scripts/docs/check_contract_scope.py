#!/usr/bin/env python3
"""Check that every tracked path has exactly one class in the scope contract.

The contract is docs/_contract.yaml. This check is what makes it a boundary rather than a
description: a tracked path that no class covers, a path that two classes claim, or an entry
the contract names that is not there, fails the build.

Five classes are classified per path — ingestible (the fixed list, or a sanctioned glob),
site scaffolding (what the build reads and serves without rendering a page of its own),
generated output, contract only (which is also out of scope) and out of scope. A scaffolding
entry covers a directory's whole subtree, exactly as an out_of_scope entry does.

Usage:
    python3 scripts/docs/check_contract_scope.py [--root DIR]
Exit codes:
    0  every tracked path is classified, and every named entry exists
    1  an unclassified path, an overlap, or a missing entry
"""

from __future__ import annotations

import argparse
import fnmatch
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import yamlish  # noqa: E402


def tracked_files(root: Path) -> list[str]:
    completed = subprocess.run(
        ["git", "ls-files", "-z"], cwd=str(root), capture_output=True, check=True
    )
    return sorted(item for item in completed.stdout.decode("utf-8").split("\0") if item)


def covers(entry: str, path: str) -> bool:
    """Does an exclusion entry cover a path: by equality or as a directory prefix?"""
    return path == entry or path.startswith(entry.rstrip("/") + "/")


def matches(pattern: str, path: str) -> bool:
    return fnmatch.fnmatchcase(path, pattern)


def check(root: Path) -> tuple[list[str], dict]:
    contract = yamlish.load(root / "docs" / "_contract.yaml")
    problems: list[str] = []

    fixed_ingestible = list(contract.get("fixed_ingestible") or [])
    contract_only = list(contract.get("fixed_contract_only") or [])
    optional = list(contract.get("sanctioned_optional_ingestible") or [])
    generated = list(contract.get("generated_outputs") or [])
    out_of_scope = list(contract.get("out_of_scope") or [])
    scaffolding = list(contract.get("site_scaffolding") or [])

    overlap = sorted(set(fixed_ingestible) & set(contract_only))
    if overlap:
        problems.append(f"entries in both fixed_ingestible and fixed_contract_only: {overlap}")

    for entry in fixed_ingestible + contract_only + scaffolding:
        if not (root / entry).exists():
            problems.append(f"{entry}: named in the contract and not present")

    for entry in scaffolding:
        if any(covers(item, entry) for item in out_of_scope):
            problems.append(
                f"{entry}: named as site scaffolding and excluded from the build by out_of_scope; "
                "a file the build needs cannot also be a file the build excludes"
            )
    for entry in generated:
        if not (root / entry).is_file():
            problems.append(f"{entry}: generated output named in the contract and not present")
    for entry in contract_only:
        if not any(covers(item, entry) for item in out_of_scope):
            problems.append(f"{entry}: contract only, and no out_of_scope entry excludes it")

    counts = {"ingestible": 0, "generated": 0, "out_of_scope": 0, "scaffolding": 0}
    for path in tracked_files(root):
        ingestible = path in fixed_ingestible or any(matches(p, path) for p in optional)
        is_generated = path in generated
        excluded = any(covers(entry, path) for entry in out_of_scope)
        scaffolded = any(covers(entry, path) for entry in scaffolding)

        classes = [
            name
            for name, present in (
                ("ingestible", ingestible),
                ("generated", is_generated),
                ("out_of_scope", excluded),
                ("scaffolding", scaffolded),
            )
            if present
        ]
        if not classes:
            problems.append(f"{path}: no class in docs/_contract.yaml")
        elif len(classes) > 1:
            problems.append(f"{path}: claimed by more than one class: {classes}")
        else:
            counts[classes[0]] += 1

    summary = {
        "tracked": len(tracked_files(root)),
        "counts": counts,
        "entries": {
            "fixed_ingestible": len(fixed_ingestible),
            "fixed_contract_only": len(contract_only),
            "sanctioned_optional_ingestible": len(optional),
            "generated_outputs": len(generated),
            "out_of_scope": len(out_of_scope),
            "site_scaffolding": len(scaffolding),
        },
    }
    return problems, summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=".")
    args = parser.parse_args(argv)

    problems, summary = check(Path(args.root).resolve())
    if problems:
        print("contract-scope: FAIL")
        for problem in problems:
            print(f"  - {problem}")
        return 1
    print(
        "contract-scope: PASS "
        f"({summary['tracked']} tracked paths: {summary['counts']['ingestible']} ingestible, "
        f"{summary['counts']['scaffolding']} site scaffolding, "
        f"{summary['counts']['generated']} generated, {summary['counts']['out_of_scope']} out of scope)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
