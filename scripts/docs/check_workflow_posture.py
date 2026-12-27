#!/usr/bin/env python3
"""Posture checks over the repository's workflows.

Two postures are pinned for this repository, and both of them are structural claims about
files, so both are checked as claims about files:

  1. No GitHub Pages deploy path exists for any ref other than ``main``, and no workflow
     enables GitHub Pages. Pages stays disabled on this repository until the operator enables
     it at P6. ``actions/configure-pages`` requires an explicit ``enablement: false`` per repo posture:
     upstream v6 defaults ``enablement`` to ``false``, and this repo pins it explicitly so nothing relies
     on defaults or job-token permissions — a missing value fails this check exactly as a true one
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
  2. The knowledge-service publication posture: one job per stage, each stage in its own job,
     its own ref and its own variables, and neither stage reachable from the other. The ``lab``
     job runs from ``premain`` only and reads ``KT_LAB_*``; the ``live`` job runs from a push to
     ``main`` only — the job-level guard carries both ``github.event_name == 'push'`` and
     ``github.ref == 'refs/heads/main'`` — and reads ``KT_LIVE_*``. A publishing workflow has no
     ``pull_request`` trigger, so no pull request can reach a publish; it declares a concurrency
     group that names the ref with ``cancel-in-progress: false``, so no publish that has begun
     syncing and ingesting is cancelled mid-run and the two stages never cancel each other; the
     workflow-level token is read-only and the OpenID token is granted on the publishing job
     alone; every live variable is supplied from a repository variable; and every ``uses:``
     reference inside a publish job is a full commit SHA. A live token outside the live job —
     in the workflow preamble or in the lab job — is refused, which is the same claim the P1
     rule made, now with the live job held to its own guard rather than refused outright.

     The live stage here is a gate and a wiring, not a publish: until the operator sets the live
     repository variables at the P6 live gate the live job stops at its dry run, assumes no role
     and syncs nothing. What this file judges is the structure of the workflow, never whether a
     live run happened.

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

# The publisher's stage flag and the variables that would name a live role. Inside a live job
# these are what the job is for; anywhere else — the workflow preamble, or the lab job — they are
# a second, unguarded route to the live stage.
LIVE_TOKENS = (
    re.compile(r"--stage\s+live\b"),
    re.compile(r"--stage=live\b"),
    re.compile(r"\bstage:\s*live\b"),
    re.compile(r"\bKT_LIVE"),
    re.compile(r"\bKT_PUBLISH_LIVE"),
)

# The lab stage's own tokens, refused inside a live job for the same reason in reverse.
LAB_TOKENS = (
    re.compile(r"--stage\s+lab\b"),
    re.compile(r"--stage=lab\b"),
    re.compile(r"\bKT_LAB"),
    re.compile(r"\bKT_PUBLISH_LAB"),
)

STAGE_FLAG = re.compile(r"--stage[=\s]+(?P<stage>[A-Za-z0-9_-]+)")

# The ref each stage's job must be guarded to. The live guard is not a ref alone: it is a push
# to main and nothing else, so a manual dispatch or any other event cannot reach it.
STAGE_REF = {"lab": "refs/heads/premain", "live": "refs/heads/main"}
OTHER_STAGE_REF = {"lab": "refs/heads/main", "live": "refs/heads/premain"}
PUSH_EVENT = re.compile(r"github\.event_name\s*==\s*'push'")

# Every variable a stage reads, and the environment it must be supplied from: the repository
# variables, never a literal in the file.
STAGE_VARIABLES = {
    "lab": (
        "KT_LAB_PUBLISH_ROLE_ARN",
        "KT_LAB_REGION",
        "KT_LAB_MODULE",
        "KT_LAB_ENDPOINT",
        "KT_LAB_PUBLISH_COMMAND",
        "KT_LAB_SOURCE_S3_PREFIX",
    ),
    "live": (
        "KT_LIVE_PUBLISH_ROLE_ARN",
        "KT_LIVE_REGION",
        "KT_LIVE_MODULE",
        "KT_LIVE_ENDPOINT",
        "KT_LIVE_PUBLISH_COMMAND",
        "KT_LIVE_SOURCE_S3_PREFIX",
    ),
}
STAGE_LABEL = {"lab": "KT_LAB", "live": "KT_LIVE"}

# A publish job's gate: the step that reads the stage's registration reports `ready` as a step
# output, and the two steps that act on it — assuming the role and running the publisher for
# real — run only when that output is 'true'. A sync that cannot be reached on a dry run that
# reported ready=false is the property this reads.
READY_OUTPUT = re.compile(r"steps\.[A-Za-z0-9_-]+\.outputs\.ready\s*==\s*'true'")
STEP_ID = re.compile(r"^\s*id:\s*(?P<id>[A-Za-z0-9_-]+)\s*$", re.M)
CANCEL_TRUE = re.compile(r"cancel-in-progress:\s*true\b")
CANCEL_FALSE = re.compile(r"cancel-in-progress:\s*false\b")
CONCURRENCY_GROUP = re.compile(r"^\s*group:\s*(?P<group>.+?)\s*$", re.M)
USES_LINE = re.compile(r"^\s*(?:-\s+)?uses:\s*(?P<reference>[^#\s]+)", re.M)
PINNED = re.compile(r"^[0-9a-f]{40}$")
PULL_REQUEST_EVENTS = ("pull_request", "pull_request_target")

PAGES_API_CREATE = (
    re.compile(r"gh\s+api[^\n]*\bpages\b[^\n]*(-X|--method)\s*(POST|PUT|PATCH)", re.I),
    re.compile(r"(POST|PUT)\s+/repos/[^\s]+/pages\b"),
    re.compile(r"api\.github\.com/repos/[^\s]+/pages\b"),
)

# Posture policy requires explicit `enablement: false` rather than relying on upstream defaults.
# A step that says nothing fails exactly as a true one does. The literal is matched case-sensitively, and the reader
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

    A missing value fails: posture requires explicit enablement: false rather than implicit defaults. The action reference is
    the literal ``configure-pages``, matched case-sensitively against the step's own lines.
    """
    found: list[str] = []
    for step in step_blocks(text):
        if CONFIGURE_PAGES not in step:
            continue
        if not ENABLEMENT_FALSE.search(step):
            found.append(
                f"{name}: calls actions/configure-pages without an explicit 'enablement: false'; "
                "explicit enablement: false is required by repo posture"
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
    """The publication posture: one stage per job, each guarded to its own ref."""
    found: list[str] = []
    publishing_jobs = {
        job: block
        for job, block in blocks.items()
        if job != "<workflow>" and "kt_publish" in block
    }
    if not publishing_jobs:
        return found

    preamble = blocks.get("<workflow>", "")

    # A publish never runs on a pull request: the workflow that publishes does not trigger on one.
    branches = trigger_branches(text)
    for event in PULL_REQUEST_EVENTS:
        if event in branches:
            found.append(
                f"{name}: publishes, and triggers on '{event}'; a pull request cannot reach a "
                "publish"
            )

    # The concurrency group and its policy: per ref, so the two stages never share a group, and
    # never cancelled in progress, because a publish that has begun syncing and ingesting is not
    # something a newer push may abort halfway.
    if CONCURRENCY_GROUP.search(text) is None:
        found.append(f"{name}: publishes without a concurrency group naming the ref")
    else:
        group = CONCURRENCY_GROUP.search(text).group("group")
        if "github.ref" not in group:
            found.append(
                f"{name}: publishes under concurrency group {group!r}, which does not name "
                "github.ref, so two refs could share one group"
            )
    if CANCEL_FALSE.search(text) is None:
        found.append(
            f"{name}: publishes without 'cancel-in-progress: false'; a publish is never "
            "cancelled mid-run"
        )
    if CANCEL_TRUE.search(text) is not None:
        found.append(
            f"{name}: publishes with 'cancel-in-progress: true'; a publish is never cancelled "
            "mid-run"
        )

    # The workflow-level token is read-only. The OpenID token a job needs to assume its role is
    # granted on the publishing job, never for the whole workflow.
    for line in preamble.splitlines():
        stripped = line.strip()
        if stripped.startswith("id-token:"):
            found.append(
                f"{name}: grants id-token at the workflow level; the OpenID token belongs to "
                "the publishing job alone"
            )

    # Push triggers: premain and main are the two refs a publish is wired to, and each of them is
    # named only by the job whose ref it is.
    push_branches = branches.get("push", [])
    for branch in push_branches:
        if branch not in ("premain", "main"):
            found.append(
                f"{name}: publishes on a push to '{branch}'; a publish runs from a push to "
                "premain (lab) or main (live) only"
            )

    live_job_tokens_outside = [
        pattern.pattern for pattern in LIVE_TOKENS if pattern.search(preamble)
    ]
    guarded_refs: set[str] = set()

    for job, block in publishing_jobs.items():
        stage = _stage_of(name, job, block, found)
        if stage is None:
            continue
        guard = job_if(block)
        ref = STAGE_REF[stage]
        if ref in guard:
            guarded_refs.add(ref)
        if ref not in guard:
            found.append(
                f"{name}: job '{job}' publishes the {stage} stage without a "
                f"{ref} guard (job if: {guard!r})"
            )
        if OTHER_STAGE_REF[stage] in guard or OTHER_STAGE_REF[stage] in block:
            found.append(
                f"{name}: job '{job}' publishes the {stage} stage and references "
                f"{OTHER_STAGE_REF[stage]}, which belongs to the other stage"
            )
        if stage == "live" and not PUSH_EVENT.search(guard):
            found.append(
                f"{name}: job '{job}' publishes the live stage without "
                "\"github.event_name == 'push'\" in its guard (job if: "
                f"{guard!r}), so an event other than a push could reach it"
            )
        if stage == "live" and "id-token: write" not in block:
            found.append(
                f"{name}: job '{job}' publishes the live stage without 'id-token: write' on "
                "the job, so the role it assumes through OIDC is not granted to it alone"
            )
        if stage == "live" and "role-session-name:" not in block:
            found.append(
                f"{name}: job '{job}' publishes the live stage without a role-session-name"
            )

        # The other stage's tokens have no business in this job.
        other = "lab" if stage == "live" else "live"
        other_patterns = LAB_TOKENS if stage == "live" else LIVE_TOKENS
        for pattern in other_patterns:
            if pattern.search(block):
                found.append(
                    f"{name}: job '{job}' publishes the {stage} stage and names a {other} "
                    f"stage token ({pattern.pattern})"
                )
        # Every variable of the stage comes from the repository variables.
        for variable in STAGE_VARIABLES[stage]:
            expected = f"{variable}: ${{{{ vars.{variable} }}}}"
            if expected not in block:
                found.append(
                    f"{name}: job '{job}' publishes the {stage} stage without "
                    f"'{expected}', so that variable is not supplied from the repository "
                    "variables"
                )

        # The gate: the dry run reports `ready`, and the steps that act on the stage run only
        # when it reported ready. A publish step that is not gated could sync with a registration
        # that is not in place.
        if READY_OUTPUT.search(block) is None:
            found.append(
                f"{name}: job '{job}' publishes the {stage} stage without gating its role and "
                "publish steps on a 'steps.<id>.outputs.ready == 'true'' output"
            )
        for step in step_blocks(block):
            if "kt_publish" not in step:
                continue
            if "--dry-run" in step:
                if STEP_ID.search(step) is None:
                    found.append(
                        f"{name}: job '{job}' runs the {stage} publisher's dry run without a "
                        "step id, so nothing can read what it reports"
                    )
                continue
            if READY_OUTPUT.search(step) is None:
                found.append(
                    f"{name}: job '{job}' runs the {stage} publisher for real without gating "
                    "that step on the ready output of its dry run"
                )

        # Every action reference inside a publish job is a full commit SHA: a publish job is the
        # last place a moving tag may point.
        for match in USES_LINE.finditer(block):
            reference = match.group("reference")
            if reference.startswith(("./", "docker://")):
                continue
            _, at, ref = reference.partition("@")
            if at and PINNED.match(ref):
                continue
            found.append(
                f"{name}: job '{job}' references '{reference}', which is not pinned to a "
                "40-character commit SHA"
            )

    # A push trigger with no job guarded to its ref would be a publish trigger nobody decided on:
    # the workflow would start on that push and do nothing, which is a wiring defect rather than a
    # safety hole, and it is exactly what deleting a stage's job leaves behind.
    for branch in push_branches:
        if branch in ("premain", "main") and f"refs/heads/{branch}" not in guarded_refs:
            found.append(
                f"{name}: triggers on a push to '{branch}' and no publishing job is guarded to "
                f"refs/heads/{branch}"
            )

    if live_job_tokens_outside:
        found.append(
            f"{name}: names a live publication stage or role outside its live job "
            f"({sorted(set(live_job_tokens_outside))})"
        )
    if "refs/heads/main" in preamble:
        found.append(
            f"{name}: references refs/heads/main outside a job guarded to it; only the live "
            "publish job names that ref"
        )
    return found


def _stage_of(name: str, job: str, block: str, found: list[str]) -> str | None:
    """The stage a publishing job asks for, recorded in ``found`` when it asks for none or two."""
    stages = {match.group("stage") for match in STAGE_FLAG.finditer(block)}
    if not stages:
        found.append(f"{name}: job '{job}' calls the publisher without naming a stage")
        return None
    if len(stages) > 1:
        found.append(
            f"{name}: job '{job}' calls the publisher asking for more than one stage "
            f"({sorted(stages)}); one job publishes one stage"
        )
        return None
    stage = stages.pop()
    if stage not in STAGE_REF:
        found.append(
            f"{name}: job '{job}' calls the publisher with --stage {stage}; the publisher has "
            "the lab stage and the live stage and no other"
        )
        return None
    return stage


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
        "through the API; the publisher runs one stage per job — lab from premain on KT_LAB "
        "variables, live from a push to main on KT_LIVE variables — with no pull request "
        "trigger, no cancellation in progress and pinned actions)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
