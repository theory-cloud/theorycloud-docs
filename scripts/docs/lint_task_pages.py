#!/usr/bin/env python3
"""Lint every guide page against the task-page contract.

The contract is stated in docs/task-page-contract.md. This script is the part of it that a
build can enforce: the fields are present and shaped right, the evidence class is one of the
four, one step carries one action, no step offers a control that cannot act, and the review
date has not passed.

Usage:
    python3 scripts/docs/lint_task_pages.py [ROOT]
Exit codes:
    0  every page conforms (an empty guide conforms: it has no pages to fail)
    1  at least one page does not conform
"""

from __future__ import annotations

import datetime
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import yamlish  # noqa: E402

REQUIRED_FIELDS = (
    "task_id",
    "audience",
    "eligibility",
    "prerequisites",
    "effects",
    "cost",
    "time",
    "steps",
    "host_variants",
    "observable_result",
    "does_not_prove",
    "safe_retry",
    "undo",
    "return",
    "help_route",
    "owner",
    "versions",
    "evidence_class",
    "last_verified",
    "review_date",
)

STEP_KEYS = {"action", "link", "command", "note"}
# A step offers at most one way to act: one link, or one command, never both.
SINGLE_ACTION_KEYS = ("link", "command")


def front_matter(text: str) -> str | None:
    """The YAML front matter block, or None when the page has none."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None
    for index in range(1, len(lines)):
        if lines[index].strip() == "---":
            return "\n".join(lines[1:index])
    return None


def parse_date(value, field: str, problems: list[str], page: str) -> datetime.date | None:
    if not isinstance(value, str) or len(value) != 10:
        problems.append(f"{page}: {field} must be a YYYY-MM-DD date, found {value!r}")
        return None
    try:
        return datetime.date.fromisoformat(value)
    except ValueError:
        problems.append(f"{page}: {field} is not a real date: {value!r}")
        return None


def lint_page(path: Path, root: Path, evidence_classes: set[str], today: datetime.date) -> list[str]:
    problems: list[str] = []
    page = str(path.relative_to(root))
    text = path.read_text(encoding="utf-8")

    block = front_matter(text)
    if block is None:
        return [f"{page}: no front matter; a guide page states its contract fields before its body"]
    try:
        data = yamlish.loads(block)
    except yamlish.YamlishError as error:
        return [f"{page}: front matter is outside the supported subset: {error}"]
    if not isinstance(data, dict):
        return [f"{page}: front matter must be a mapping of fields"]

    for field in REQUIRED_FIELDS:
        if field not in data or data[field] in (None, "", []):
            problems.append(f"{page}: missing required field {field!r}")

    task_id = data.get("task_id")
    if isinstance(task_id, str) and task_id != path.stem:
        problems.append(f"{page}: task_id {task_id!r} does not match the file name {path.stem!r}")

    evidence_class = data.get("evidence_class")
    if evidence_class is not None and evidence_class not in evidence_classes:
        problems.append(
            f"{page}: evidence_class {evidence_class!r} is not one of {sorted(evidence_classes)}"
        )

    steps = data.get("steps")
    if isinstance(steps, list):
        if not steps:
            problems.append(f"{page}: steps is empty; a task page with no step moves nobody")
        for number, step in enumerate(steps, start=1):
            if not isinstance(step, dict):
                problems.append(f"{page}: step {number} must be a mapping with an 'action'")
                continue
            if step.get("disabled") is True:
                problems.append(
                    f"{page}: step {number} offers a disabled control; state the status in words "
                    "and name the owner of the next real action instead"
                )
            if not isinstance(step.get("action"), str) or not step["action"].strip():
                problems.append(f"{page}: step {number} has no 'action' sentence")
            unknown = sorted(set(step) - STEP_KEYS - {"disabled"})
            if unknown:
                problems.append(f"{page}: step {number} has unknown keys {unknown}")
            offered = [key for key in SINGLE_ACTION_KEYS if key in step]
            if len(offered) > 1:
                problems.append(
                    f"{page}: step {number} offers {offered}; one step carries one action"
                )

    for field in ("host_variants", "does_not_prove"):
        value = data.get(field)
        if value is not None and (not isinstance(value, list) or not value):
            problems.append(f"{page}: {field} must be a non-empty list")

    last_verified = parse_date(data.get("last_verified"), "last_verified", problems, page)
    review_date = parse_date(data.get("review_date"), "review_date", problems, page)
    if review_date is not None and review_date < today:
        problems.append(f"{page}: review_date {review_date} has passed; the page is stale")
    if last_verified is not None and review_date is not None and last_verified > review_date:
        problems.append(f"{page}: last_verified {last_verified} is after review_date {review_date}")

    return problems


def lint(root: Path, today: datetime.date | None = None) -> list[str]:
    today = today or datetime.date.today()
    contract = yamlish.load(root / "docs" / "_contract.yaml")
    evidence_classes = set(contract.get("evidence_classes") or [])
    guide_root = root / str(contract.get("task_page_root") or "guide")

    problems: list[str] = []
    if not guide_root.is_dir():
        return problems
    seen: dict[str, Path] = {}
    for path in sorted(guide_root.rglob("*.md")):
        problems.extend(lint_page(path, root, evidence_classes, today))
        block = front_matter(path.read_text(encoding="utf-8"))
        if block is None:
            continue
        try:
            parsed = yamlish.loads(block)
        except yamlish.YamlishError:
            continue
        task_id = parsed.get("task_id") if isinstance(parsed, dict) else None
        if task_id and task_id in seen:
            problems.append(f"duplicate task_id {task_id!r}: {seen[task_id]} and {path}")
        elif task_id:
            seen[task_id] = path
    return problems


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    root = Path(args[0]).resolve() if args else Path.cwd()
    problems = lint(root)
    if problems:
        print("task-pages: FAIL")
        for problem in problems:
            print(f"  - {problem}")
        return 1
    guide_root = root / "guide"
    count = len(list(guide_root.rglob("*.md"))) if guide_root.is_dir() else 0
    print(f"task-pages: PASS ({count} page(s) linted against the task-page contract)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
