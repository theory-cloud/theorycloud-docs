#!/usr/bin/env python3
"""Check that every built page has a staged corpus unit, or a recorded exception.

The knowledge base answers from what this repository stages, not from the site it was built
from. A page the site serves and the bundle does not stage is a question the knowledge base
cannot answer from the page that answers it, and nobody would notice: the publish would succeed
and the corpus would simply be smaller. So the two directions are checked mechanically, here:

* every built page in the site map is staged in the bundle, or is named in
  `RECORDED_EXCEPTIONS` below with a reason — and an exception has to be one specific page
  route with a reason that says something. A glob, a `*`, a route that is also staged, or an
  empty reason is refused, because an exception that can mean anything records nothing;
* every staged document is named in the bundle contract's `contract.fixed_ingestible`, every
  entry there exists on disk, and no staged markdown file is left out of the list. The
  knowledge base's own audit reads that list, so a mismatch here is a corpus the service will
  either drop or reject.

The reverse direction — a corpus unit with no page behind it — is recorded rather than failed:
a staged document with no built page is reported in the summary and named as a noted
limitation, because the bundle stages one document per built page and anything else would be a
document read from somewhere the site does not serve.

Usage:
    python3 scripts/docs/check_kt_coverage.py [--site _site] [--bundle dist/kt-bundle]
                                              [--report PATH]
Exit codes:
    0  every built page is accounted for, in both directions
    1  an unaccounted page, a missing staged file, a stale entry, or a malformed record
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import build_kt_bundle  # noqa: E402
import yamlish  # noqa: E402

SCHEMA = build_kt_bundle.SCHEMA
COVERAGE_MAP = "coverage-map.json"
CONTRACT = "docs/_contract.yaml"

# The pages a reader can open in the built site that are deliberately not staged as corpus
# units. Each entry is one exact route with the reason it is not staged; there is no glob, no
# pattern and no catch-all here. It is empty today because every page the build produces is
# staged, and it stays in the file so that a future exception is a recorded decision with a
# reason rather than a gap nobody can see. An entry that names a route which is in fact staged
# fails the check: a stale exception is a record that no longer describes the bundle.
RECORDED_EXCEPTIONS: dict[str, str] = {}

MIN_REASON_WORDS = 3


def reason_problem(route: str, reason: object) -> str | None:
    """Why an exception reason is not usable, or None when it is."""
    if not isinstance(reason, str) or not reason.strip():
        return f"exception {route}: carries no reason"
    if len(reason.split()) < MIN_REASON_WORDS:
        return (
            f"exception {route}: the reason {reason.strip()!r} says nothing; an exception has "
            f"to say why, in at least {MIN_REASON_WORDS} words"
        )
    return None


def exception_problems(exceptions: dict[str, str]) -> list[str]:
    """Everything wrong with the exception table itself, before any page is looked at."""
    problems: list[str] = []
    for route, reason in sorted(exceptions.items()):
        if not isinstance(route, str) or not route.startswith("/"):
            problems.append(f"exception {route!r}: is not a page route (a route starts with '/')")
            continue
        if any(character in route for character in "*?[]"):
            problems.append(
                f"exception {route}: is a pattern, not one page. An exception names one exact "
                "route, because a pattern records a decision about pages nobody has read"
            )
            continue
        problem = reason_problem(route, reason)
        if problem:
            problems.append(problem)
    return problems


def check(
    site: Path,
    bundle: Path,
    exceptions: dict[str, str] | None = None,
) -> tuple[list[str], dict]:
    """Problems and a summary for one built site and one bundle."""
    recorded = dict(RECORDED_EXCEPTIONS if exceptions is None else exceptions)
    problems: list[str] = exception_problems(recorded)

    coverage_map_path = bundle / COVERAGE_MAP
    if not coverage_map_path.is_file():
        return problems + [
            f"{coverage_map_path}: the bundle carries no coverage map. Run: "
            "python3 scripts/docs/build_kt_bundle.py --site _site --out dist/kt-bundle"
        ], {}
    try:
        coverage = json.loads(coverage_map_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        return problems + [f"{coverage_map_path}: is not readable JSON ({error})"], {}

    if coverage.get("schema") != SCHEMA:
        problems.append(
            f"{coverage_map_path}: schema is {coverage.get('schema')!r}, expected {SCHEMA!r}"
        )

    if not site.is_dir():
        return problems + [f"the built site is missing: {site}"], {}

    built = dict(build_kt_bundle.built_pages(site))
    entries = coverage.get("pages") or []
    staged_by_route: dict[str, str] = {}
    for entry in entries:
        if not isinstance(entry, dict) or not entry.get("route") or not entry.get("staged"):
            problems.append(f"{coverage_map_path}: an entry names no route or no staged path")
            continue
        staged_by_route[entry["route"]] = entry["staged"]

    for route in sorted(built):
        if route in staged_by_route:
            staged = staged_by_route[route]
            if not (bundle / staged).is_file():
                problems.append(
                    f"{route}: the coverage map names {staged} and that file is not in the "
                    "bundle, so the knowledge base would answer from a corpus missing this page"
                )
            continue
        if route in recorded:
            continue
        problems.append(
            f"{route}: a built page with no staged corpus unit and no recorded exception. "
            "Stage it, or add one exact route to RECORDED_EXCEPTIONS with the reason"
        )

    for route in sorted(set(staged_by_route) - set(built)):
        problems.append(
            f"{route}: the coverage map stages this route and the build produced no such page"
        )

    for route in sorted(set(recorded) & set(staged_by_route)):
        problems.append(
            f"{route}: a recorded exception for a page that is staged anyway; the exception is "
            "stale and no longer describes the bundle"
        )

    contract_path = bundle / CONTRACT
    if not contract_path.is_file():
        return problems + [f"{contract_path}: the bundle carries no contract"], {}
    try:
        document = yamlish.load(contract_path)
    except yamlish.YamlishError as error:
        return problems + [f"{contract_path}: is not readable ({error})"], {}
    if not isinstance(document, dict):
        return problems + [f"{contract_path}: is not a mapping"], {}

    mapping = document.get("contract")
    if not isinstance(mapping, dict):
        return problems + [
            f"{contract_path}: has no top-level 'contract:' mapping, which is the shape the "
            "knowledge base reads"
        ], {}

    ingestible = mapping.get("fixed_ingestible")
    if not isinstance(ingestible, list) or not ingestible:
        return problems + [
            f"{contract_path}: contract.fixed_ingestible is empty; the knowledge base would "
            "fall back to its legacy fixed-file contract"
        ], {}
    ingestible_set = {str(entry) for entry in ingestible}

    for path in sorted(ingestible_set):
        if not (bundle / path).is_file():
            problems.append(
                f"{path}: named in {CONTRACT} contract.fixed_ingestible and not present in the "
                "bundle; the knowledge base audit reports the corpus as incomplete"
            )

    staged_files = sorted(
        path.relative_to(bundle).as_posix()
        for path in (bundle / "docs").rglob("*.md")
    )
    for path in staged_files:
        if path not in ingestible_set:
            problems.append(
                f"{path}: staged in the bundle and not named in {CONTRACT} "
                "contract.fixed_ingestible, so the knowledge base would not ingest it"
            )

    unrouted = sorted(set(staged_files) - set(staged_by_route.values()))
    summary = {
        "built_pages": len(built),
        "staged_documents": len(staged_files),
        "contract_entries": len(ingestible_set),
        "recorded_exceptions": len(recorded),
        "units_without_a_page": unrouted,
        "noted_limitation": (
            "a staged document with no built page behind it is reported here and not failed: "
            "the bundle stages one document per built page, so any other file would be "
            "documentation the site does not serve" if unrouted else ""
        ),
    }
    return problems, summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--site", default="_site", help="the built site (default: _site)")
    parser.add_argument("--bundle", default="dist/kt-bundle", help="the bundle directory")
    parser.add_argument("--report", default="", help="optional path to write the JSON summary")
    args = parser.parse_args(argv)

    problems, summary = check(Path(args.site), Path(args.bundle))
    if args.report:
        Path(args.report).write_text(
            json.dumps({"problems": problems, "summary": summary}, indent=2) + "\n",
            encoding="utf-8",
        )
    if problems:
        print("kt-coverage: FAIL")
        for problem in problems:
            print(f"  - {problem}")
        return 1
    print(
        f"kt-coverage: PASS ({summary['built_pages']} built page(s), "
        f"{summary['staged_documents']} staged document(s), "
        f"{summary['contract_entries']} contract entr(ies), "
        f"{summary['recorded_exceptions']} recorded exception(s); every built page is staged or "
        "recorded, every staged document is named in the contract, and every contract entry is "
        "on disk)"
    )
    if summary["units_without_a_page"]:
        print(
            "  noted limitation: staged with no built page behind it: "
            + ", ".join(summary["units_without_a_page"])
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
