#!/usr/bin/env python3
"""Posture checks over the repository's workflows.

Two postures are pinned for this repository, and both of them are structural claims about
files, so both are checked as claims about files:

  1. No GitHub Pages deploy path exists for any ref other than ``main``, and no workflow
     enables GitHub Pages. Pages stays disabled on this repository until the operator enables
     it at P6. ``actions/configure-pages`` enables Pages unless it is told not to, because its
     ``enablement`` input defaults to true, so every step that names that action must carry an
     explicit ``enablement: false``; a missing value fails this check exactly as a true one
     does. The property rests on the workflow text, never on the permissions a job token
     happens to carry.

     What the reader judges, exactly: the action reference is matched as the literal text
     ``actions/configure-pages`` in that spelling, case-sensitively, against the step's own
     lines; so are the page-deploy and artifact action names the deploy-job count reads. A
     workflow that spelled the same action in another case would not be seen by this reader,
     and this check does not claim to see it: what it claims is that no step in these files
     names the action in this spelling without ``enablement: false``, that no workflow carries
     ``enablement: true``, that no workflow references the alternate Pages branch, and that no
     workflow creates or updates a Pages site through the API. The claim is about the files as
     read, not about every spelling a workflow could use.
  2. No live publication path exists in P1. The knowledge-service publisher runs from
     ``premain`` only and asks for the ``lab`` stage only; the live role and the main-branch
     publish wiring are a later item, not a comment somebody forgot to write.

The check reads the workflow text rather than a parsed document, because the pipeline runs on
the Python standard library only. That is a limitation of the reader, not of the claim: every
rule below names the exact text it refuses, and the control suite mutates a copy of the
workflows to prove each rule fails when the guard is removed.

Usage:
    python3 scripts/docs/check_workflow_posture.py [--root DIR]
Exit codes:
    0  clean
    1  violations
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

DEPLOY_PAGES = "deploy-pages"
UPLOAD_PAGES_ARTIFACT = "upload-pages-artifact"
CONFIGURE_PAGES = "configure-pages"
GH_PAGES_BRANCH = "gh-pages"

# The publisher's stage flag and the variables that would name a live role.
LIVE_TOKENS = (
    re.compile(r"--stage\s+live\b"),
    re.compile(r"\bstage:\s*live\b"),
    re.compile(r"\bKT_LIVE"),
    re.compile(r"\bKT_PUBLISH_LIVE"),
)

PAGES_API_CREATE = (
    re.compile(r"gh\s+api[^\n]*\bpages\b[^\n]*(-X|--method)\s*(POST|PUT|PATCH)", re.I),
    re.compile(r"(POST|PUT)\s+/repos/[^\s]+/pages\b"),
    re.compile(r"api\.github\.com/repos/[^\s]+/pages\b"),
)

# `actions/configure-pages` enables GitHub Pages unless it is told not to: the action's
# `enablement` input defaults to true. A step whose text names that action in this literal
# spelling must therefore carry the explicit `enablement: false`, and a step that says nothing
# fails exactly as a true one does. The literal is matched case-sensitively, and the reader
# claims nothing about a spelling it does not name.
ENABLEMENT_FALSE = re.compile(r"^\s*enablement:\s*false\s*$", re.M)
STEP_ITEM = re.compile(r"^(?P<indent>[ ]*)-\s+\S")


def workflow_files(root: Path) -> list[Path]:
    directory = root / ".github" / "workflows"
    if not directory.is_dir():
        return []
    return sorted([*directory.glob("*.yml"), *directory.glob("*.yaml")])


def _strip_comment(line: str) -> str:
    """Drop a trailing comment that is not inside quotes."""
    out = []
    quote = ""
    for char in line:
        if quote:
            out.append(char)
            if char == quote:
                quote = ""
            continue
        if char in "\"'":
            quote = char
            out.append(char)
            continue
        if char == "#":
            break
        out.append(char)
    return "".join(out).rstrip()


def job_blocks(text: str) -> dict[str, str]:
    """Split a workflow into its job blocks.

    A job starts at the first level of indentation under a top-level ``jobs:`` key. The block
    runs until the next key at that indentation. Anything outside ``jobs:`` is returned under
    the key ``"<workflow>"``.
    """
    lines = text.splitlines()
    blocks: dict[str, str] = {}
    preamble: list[str] = []
    in_jobs = False
    job_indent: int | None = None
    current: str | None = None
    current_lines: list[str] = []

    def flush() -> None:
        nonlocal current, current_lines
        if current is not None:
            blocks[current] = "\n".join(current_lines)
        current = None
        current_lines = []

    for raw in lines:
        line = _strip_comment(raw)
        stripped = line.strip()
        if not stripped:
            if current is not None:
                current_lines.append(line)
            continue
        indent = len(line) - len(line.lstrip(" "))
        if indent == 0:
            if stripped == "jobs:":
                in_jobs = True
                job_indent = None
                continue
            in_jobs = False
            flush()
            preamble.append(line)
            continue
        if not in_jobs:
            preamble.append(line)
            continue
        if job_indent is None:
            job_indent = indent
        if indent == job_indent and not stripped.startswith("- "):
            flush()
            current = stripped.split(":", 1)[0].strip()
            current_lines = [line]
        elif current is not None:
            current_lines.append(line)
    flush()
    blocks["<workflow>"] = "\n".join(preamble)
    return blocks


def job_if(block: str, job_indent: int = 2) -> str:
    """The job-level ``if:`` expression, or an empty string."""
    for raw in block.splitlines():
        line = _strip_comment(raw)
        if not line.strip():
            continue
        indent = len(line) - len(line.lstrip(" "))
        if indent == job_indent + 2 and line.strip().startswith("if:"):
            return line.strip().split(":", 1)[1].strip()
    return ""


def trigger_branches(text: str) -> dict[str, list[str]]:
    """Push and pull_request branch filters declared under ``on:``.

    Only the two event names this repository uses are read; a workflow that triggers on
    anything else still has to satisfy the job-level guard, which is checked separately.
    """
    branches: dict[str, list[str]] = {}
    in_on = False
    on_indent: int | None = None
    current: str | None = None
    branch_indent: int | None = None

    for raw in text.splitlines():
        line = _strip_comment(raw)
        stripped = line.strip()
        if not stripped:
            continue
        indent = len(line) - len(line.lstrip(" "))
        if indent == 0:
            in_on = stripped == "on:"
            on_indent = None
            current = None
            branch_indent = None
            continue
        if not in_on:
            continue
        if on_indent is None:
            on_indent = indent
        if indent == on_indent and stripped.endswith(":"):
            name = stripped[:-1].strip()
            current = name if name in ("push", "pull_request", "pull_request_target") else None
            if current is not None:
                branches.setdefault(current, [])
            branch_indent = None
            continue
        if current is None:
            continue
        if stripped == "branches:":
            branch_indent = indent
            continue
        if branch_indent is not None and indent > branch_indent and stripped.startswith("- "):
            branches[current].append(stripped[2:].strip().strip("\"'"))
    return branches


def step_blocks(text: str) -> list[str]:
    """Every ``- ...`` list item in a workflow, as its own block of lines.

    A step is one list item. Its block runs from the ``- `` line to the first following line
    that is not indented past the dash, so the ``uses:`` line and the ``with:`` inputs of one
    step are read together and never borrowed from a neighbour.
    """
    lines = text.splitlines()
    blocks: list[str] = []
    index = 0
    while index < len(lines):
        line = _strip_comment(lines[index])
        match = STEP_ITEM.match(line)
        if not match:
            index += 1
            continue
        indent = len(match.group("indent"))
        block = [line]
        cursor = index + 1
        while cursor < len(lines):
            following = _strip_comment(lines[cursor])
            if not following.strip():
                block.append(following)
                cursor += 1
                continue
            if len(following) - len(following.lstrip(" ")) <= indent:
                break
            block.append(following)
            cursor += 1
        blocks.append("\n".join(block))
        index = cursor
    return blocks


def enablement_violations(name: str, text: str) -> list[str]:
    """Every step whose text names ``configure-pages`` without an explicit ``enablement: false``.

    A missing value fails: the action's own default is to enable Pages. The action reference is
    the literal ``configure-pages``, matched case-sensitively against the step's own lines.
    """
    found: list[str] = []
    for step in step_blocks(text):
        if CONFIGURE_PAGES not in step:
            continue
        if not ENABLEMENT_FALSE.search(step):
            found.append(
                f"{name}: calls actions/configure-pages without an explicit 'enablement: false'; "
                "that input defaults to true and would enable Pages"
            )
    return found


def violations(root: Path) -> list[str]:
    found: list[str] = []

    workflows = workflow_files(root)
    if not workflows:
        found.append("no workflow files found under .github/workflows")
        return found

    deploy_jobs: list[tuple[str, str, str]] = []

    for path in workflows:
        name = path.name
        text = path.read_text(encoding="utf-8")
        blocks = job_blocks(text)

        for pattern in PAGES_API_CREATE:
            if pattern.search(text):
                found.append(f"{name}: creates or updates a Pages site through the API ({pattern.pattern})")

        if re.search(r"\benablement\s*:\s*true\b", text):
            found.append(f"{name}: configures Pages with enablement: true, which enables Pages")

        found.extend(enablement_violations(name, text))

        if GH_PAGES_BRANCH in text:
            found.append(f"{name}: references the {GH_PAGES_BRANCH} branch, which is a second deploy path")

        for job, block in blocks.items():
            if job == "<workflow>":
                continue
            if DEPLOY_PAGES in block or UPLOAD_PAGES_ARTIFACT in block:
                deploy_jobs.append((name, job, block))

        found.extend(_publish_violations(name, text, blocks))

    if len(deploy_jobs) != 1:
        found.append(
            "expected exactly one Pages deploy job across the workflows, found "
            f"{len(deploy_jobs)}: {[f'{n}:{j}' for n, j, _ in deploy_jobs]}"
        )
    for name, job, block in deploy_jobs:
        condition = job_if(block)
        if "refs/heads/main" not in condition:
            found.append(
                f"{name}: job '{job}' can reach a Pages deploy without a refs/heads/main guard "
                f"(job if: {condition!r})"
            )
    return found


def _publish_violations(name: str, text: str, blocks: dict[str, str]) -> list[str]:
    """The publication posture: lab stage only, premain only, no live role."""
    found: list[str] = []
    publishes = any("kt_publish" in block for block in blocks.values())
    if not publishes:
        return found

    for pattern in LIVE_TOKENS:
        if pattern.search(text):
            found.append(f"{name}: names a live publication stage or role ({pattern.pattern})")

    branches = trigger_branches(text)
    push_branches = branches.get("push", [])
    for branch in push_branches:
        if branch != "premain":
            found.append(f"{name}: publishes on a push to '{branch}'; P1 publishes from premain only")

    if "refs/heads/main" in text:
        found.append(f"{name}: references refs/heads/main; a main-branch push cannot publish in P1")

    for job, block in blocks.items():
        if job == "<workflow>":
            continue
        if "kt_publish" in block and "--stage lab" not in text:
            found.append(f"{name}: job '{job}' publishes without asking for the lab stage only")
    return found


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=".", help="repository root (default: the current directory)")
    args = parser.parse_args(argv)

    found = violations(Path(args.root).resolve())
    if found:
        print("workflow-posture: FAIL")
        for item in found:
            print(f"  - {item}")
        return 1
    count = len(workflow_files(Path(args.root).resolve()))
    print(
        f"workflow-posture: PASS ({count} workflow files: the only Pages deploy job is guarded to "
        "main; no workflow names the page-enabling action without an explicit enablement: false, "
        "sets enablement: true, references the alternate Pages branch, or creates a Pages site "
        "through the API; P1 lab-only)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
