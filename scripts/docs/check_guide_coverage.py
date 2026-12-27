#!/usr/bin/env python3
"""Check that every guide task the milestone enumerates has a page, and every page a row.

`docs/guide-coverage.yaml` is the coverage record: one row per guide task in this milestone's
scope, naming the page that records it. This check is the mechanical half of it, so that "the
guide covers the tasks" is a property of the repository rather than a sentence in a review:

* every row names a page that exists, is named in the scope contract's `fixed_ingestible`, is a
  page the task-page lint reads, and whose `task_id` is that file's stem;
* every page under the guide root has a row — a page nobody mapped is a page nobody checked;
* a topic appears once, and so does a page;
* every task this milestone enumerates has a row, a row does not record a task nobody
  enumerated, and a deferred task is recorded as deferred;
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

# The guide tasks this milestone enumerates, one row each in the record.
#
# The record says what the guide covers; this list says what the milestone asked it to cover,
# and both are needed. Without the list a task could leave the guide together with its row,
# and the bidirectional check above would read the smaller guide as a consistent one. The
# topics are the enumeration's own phrases, folded where one page answers two of them: memory
# with knowledge, integrations with mailbox, ownership with invitations, packaging with
# vetting, and leases with cost and receipts. The enumerated rows of the proposal this
# milestone's docs-side item names are not readable from this checkout, so what is pinned
# here is that item's enumeration, which is the docs-side statement of them.
ENUMERATED_TASKS = (
    "discovery",
    "signup-and-identity",
    "host-selection-and-connection",
    "bootstrap",
    "progenitor-design-and-publish",
    "progenitor-install-and-update",
    "progenitor-verification",
    "progenitor-memory-and-knowledge",
    "progenitor-integrations-and-mailbox",
    "progenitor-problem-reporting",
    "ownership-and-invitations",
    "revocation",
    "recovery",
    "event-reconciliation",
    "hosting-packaging-and-vetting",
    "hosting-leases-and-cost",
    "grounded-agent-self-help",
)

# What the milestone defers. A deferred topic has no row and a reason: the record says the gap
# is deliberate rather than leaving a reader to interpret its absence.
DEFERRED_TOPICS = ("Conspiring",)

# The guide's own entry page: not a task the milestone enumerates, and a row so that a reader
# has a page to start from and no page is left without one.
INDEX_TOPIC = "guide-index"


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


def check_enumeration(document: dict) -> tuple[list[str], dict]:
    """Hold the record to the tasks this milestone enumerates, in both directions.

    `check` holds the record to the guide: a row names a page and a page has a row. This holds
    the record to the enumeration, so a task cannot leave the guide by leaving the record at
    the same time, an enumerated task cannot be silently deferred, and a row cannot appear for
    a task nobody asked for.
    """
    problems: list[str] = []

    rows = document.get("rows") if isinstance(document, dict) else None
    topics: list[str] = []
    for row in rows if isinstance(rows, list) else []:
        topic = row.get("topic") if isinstance(row, dict) else None
        if isinstance(topic, str) and topic.strip():
            topics.append(topic)

    deferred = document.get("deferred") if isinstance(document, dict) else None
    deferred_topics: list[str] = []
    for entry in deferred if isinstance(deferred, list) else []:
        topic = entry.get("topic") if isinstance(entry, dict) else None
        if isinstance(topic, str) and topic.strip():
            deferred_topics.append(topic)

    recorded = set(topics)
    deferred_set = set(deferred_topics)
    enumerated = set(ENUMERATED_TASKS)

    for topic in ENUMERATED_TASKS:
        if topic not in recorded:
            problems.append(f"the milestone enumerates {topic!r} and the record has no row for it")
        if topic in deferred_set:
            problems.append(f"the milestone enumerates {topic!r} and the record defers it")

    for topic in DEFERRED_TOPICS:
        if topic not in deferred_set:
            problems.append(
                f"{topic!r} is deferred by this milestone and the record does not record it as "
                "deferred: what is deferred is written down, not left to be interpreted"
            )
        if topic in recorded:
            problems.append(f"row {topic}: {topic!r} is recorded as deferred, so it has no row")

    for topic in topics:
        if topic in enumerated or topic == INDEX_TOPIC:
            continue
        problems.append(
            f"row {topic}: this milestone enumerates no such task, so the row records a task "
            "nobody asked for"
        )

    summary = {
        "enumerated": len(ENUMERATED_TASKS),
        "rows": len(topics),
        "deferred": len(deferred_topics),
    }
    return problems, summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=".")
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    problems, summary = check(root)
    reasoned, enumerated = check_enumeration(load_record(root))
    problems += reasoned
    if problems:
        print("guide-coverage: FAIL")
        for problem in problems:
            print(f"  - {problem}")
        return 1
    print(
        f"guide-coverage: PASS ({summary['rows']} recorded task(s), {summary['pages']} guide "
        f"page(s), {summary['deferred']} deferred topic(s) recorded with their reason; every one "
        f"of the {enumerated['enumerated']} task(s) this milestone enumerates has a row, every "
        "row names a page in the corpus and every page has a row)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
