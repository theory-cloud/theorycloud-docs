#!/usr/bin/env python3
"""Check that every guide task the milestone enumerates has a page, and every page a row.

`docs/guide-coverage.yaml` is the coverage record: one row per guide task in this milestone's
scope, naming the page that records it. This check is the mechanical half of it, so that "the
guide covers the tasks" is a property of the repository rather than a sentence in a review:

* every row names a page that exists, is named in the scope contract's `fixed_ingestible`, is a
  page the task-page lint reads, and whose `task_id` is that file's stem;
* every page under the guide root has a row — a page nobody mapped is a page nobody checked;
* a topic appears once, and so does a page;
* what the record says is deferred is recorded as deferred, with a reason, rather than left to
  be noticed by its absence.

The two directions matter equally. A row without a page is a task a reader cannot read; a page
without a row is a task the milestone never accounted for.

Usage:
    python3 scripts/docs/check_guide_coverage.py [--root DIR]
Exit codes:
    0  the record and the guide agree, in both directions
    1  a row without a page, a page without a row, or a malformed record
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import lint_task_pages  # noqa: E402
import yamlish  # noqa: E402

SCHEMA = "theorycloud_docs_guide_coverage.v1"
RECORD = Path("docs") / "guide-coverage.yaml"


def load_record(root: Path) -> dict:
    path = root / RECORD
    if not path.is_file():
        raise SystemExit(f"guide-coverage: FAIL (the coverage record is missing: {RECORD})")
    try:
        document = yamlish.load(path)
    except yamlish.YamlishError as error:
        raise SystemExit(f"guide-coverage: FAIL ({RECORD} is not readable: {error})") from error
    if not isinstance(document, dict):
        raise SystemExit(f"guide-coverage: FAIL ({RECORD} is not a mapping)")
    return document


def check(root: Path) -> tuple[list[str], dict]:
    document = load_record(root)
    problems: list[str] = []

    if document.get("schema") != SCHEMA:
        problems.append(f"the record's schema is {document.get('schema')!r}, expected {SCHEMA!r}")

    rows = document.get("rows")
    if not isinstance(rows, list) or not rows:
        return problems + ["the record carries no rows: a guide with no recorded task covers nothing"], {}

    contract = yamlish.load(root / "docs" / "_contract.yaml")
    ingestible = set(contract.get("fixed_ingestible") or [])
    guide_root = root / str(contract.get("task_page_root") or "guide")
    pages = {path.relative_to(root).as_posix(): path for path in lint_task_pages.task_pages(guide_root)}

    topics: dict[str, str] = {}
    mapped: dict[str, str] = {}
    for number, row in enumerate(rows, start=1):
        if not isinstance(row, dict):
            problems.append(f"row {number} is not a mapping with a topic and a page")
            continue
        topic = row.get("topic")
        page = row.get("page")
        covers = row.get("covers")
        if not isinstance(topic, str) or not topic.strip():
            problems.append(f"row {number} names no topic")
            continue
        if not isinstance(page, str) or not page.strip():
            problems.append(f"row {topic}: names no page")
            continue
        if not isinstance(covers, str) or not covers.strip():
            problems.append(f"row {topic}: says nothing about what the page covers")
        if topic in topics:
            problems.append(f"row {topic}: the topic is recorded twice ({topics[topic]} and {page})")
        topics[topic] = page
        if page in mapped:
            problems.append(f"{page}: mapped from two topics ({mapped[page]} and {topic})")
        mapped[page] = topic
        if page not in pages:
            problems.append(f"row {topic}: {page} is not a page under the guide root")
            continue
        if page not in ingestible:
            problems.append(
                f"row {topic}: {page} is not named in docs/_contract.yaml fixed_ingestible, so the "
                "page is not in the corpus a machine reader is fed"
            )
        block = lint_task_pages.front_matter(pages[page].read_text(encoding="utf-8"))
        if block is None:
            problems.append(f"row {topic}: {page} carries no contract front matter")
            continue
        parsed = yamlish.loads(block)
        task_id = parsed.get("task_id") if isinstance(parsed, dict) else None
        if task_id != Path(page).stem:
            problems.append(
                f"row {topic}: {page} declares task_id {task_id!r}; the record maps it by file name"
            )

    for page in sorted(set(pages) - set(mapped)):
        problems.append(
            f"{page}: a guide page with no row in {RECORD}; every page a reader can open is a "
            "task this record accounts for, or it is not a page"
        )

    deferred = document.get("deferred") or []
    if not isinstance(deferred, list):
        problems.append("the record's deferred list must be a list of topics with reasons")
        deferred = []
    for number, entry in enumerate(deferred, start=1):
        if not isinstance(entry, dict):
            problems.append(f"deferred entry {number} is not a mapping with a topic and a reason")
            continue
        if not str(entry.get("topic") or "").strip():
            problems.append(f"deferred entry {number} names no topic")
        if not str(entry.get("reason") or "").strip():
            problems.append(f"deferred entry {number} gives no reason")

    summary = {
        "rows": len(topics),
        "pages": len(pages),
        "deferred": len(deferred),
    }
    return problems, summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=".")
    args = parser.parse_args(argv)

    problems, summary = check(Path(args.root).resolve())
    if problems:
        print("guide-coverage: FAIL")
        for problem in problems:
            print(f"  - {problem}")
        return 1
    print(
        f"guide-coverage: PASS ({summary['rows']} recorded task(s), {summary['pages']} guide "
        f"page(s), {summary['deferred']} deferred topic(s) recorded with their reason; every row "
        "names a page in the corpus and every page has a row)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
