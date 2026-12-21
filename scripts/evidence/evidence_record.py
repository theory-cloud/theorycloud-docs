#!/usr/bin/env python3
"""Collect and verify the governance evidence record for a gate.

The record binds the committed tree, not a moment in time. `collect` runs the gate's commands
on the producing host, writes the report and the per-control logs, and records a digest of the
tracked tree as it stood. `verify` recomputes that digest and re-checks every log digest the
report carries, so continuous integration can decide whether the committed evidence still
describes the candidate tree — without installing a toolchain, starting a container or running
a suite.

A tree that has changed stales the record: verify fails and names the command that produces a
matching one. Writing inside `gov-infra/evidence/` does not stale the record it just wrote,
because the evidence directory is outside the digested surface.

Usage:
    python3 scripts/evidence/evidence_record.py collect --gate rubric [--profile default]
    python3 scripts/evidence/evidence_record.py verify --gate rubric [--profile default]
Exit codes:
    0  the record was collected, or it matches the candidate tree
    1  the record is stale, incomplete, or does not match the tree
    2  the verifier could not run
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

EVIDENCE = "gov-infra/evidence"
REPORT = "gov-infra/evidence/gov-rubric-report.json"
VERIFIER = "gov-infra/verifiers/gov-verify-rubric.sh"
MATERIALIZED = (
    ".agents/",
    ".claude/",
    ".codex/",
    ".kimi-code/",
    ".theorymcp/",
    ".vibe/",
    ".mcp.json",
    "GEMINI.md",
)


def git(root: Path, *arguments: str) -> str:
    completed = subprocess.run(
        ["git", "-C", str(root), *arguments], capture_output=True, text=True, check=False
    )
    if completed.returncode != 0:
        raise SystemExit(f"evidence-record: FAIL (git {' '.join(arguments)}: {completed.stderr.strip()})")
    return completed.stdout


def digested_paths(root: Path) -> list[str]:
    """The committed tree, minus the evidence directory and the materialized host surfaces.

    Only tracked paths are digested, because the record binds the commit. An untracked file is
    not part of the tree any reviewer of the commit sees, and a build tool that writes one —
    a gem lockfile from `bundle install`, say — must not change the digest of a tree that did
    not change.
    """
    listed = git(root, "ls-files", "-z", "--cached")
    paths = []
    for item in listed.split("\0"):
        if not item:
            continue
        if item.startswith(EVIDENCE + "/") or item == EVIDENCE:
            continue
        if any(item == entry.rstrip("/") or item.startswith(entry) for entry in MATERIALIZED):
            continue
        paths.append(item)
    return sorted(paths)


def tree_digest(root: Path) -> tuple[str, int]:
    digest = hashlib.sha256()
    paths = digested_paths(root)
    for relative in paths:
        path = root / relative
        if not path.is_file():
            continue
        digest.update(relative.encode("utf-8"))
        digest.update(b"\0")
        digest.update(hashlib.sha256(path.read_bytes()).hexdigest().encode("ascii"))
        digest.update(b"\n")
    return "sha256:" + digest.hexdigest(), len(paths)


def record_path(root: Path, gate: str, profile: str) -> Path:
    return root / EVIDENCE / "record" / gate / f"{profile}.json"


def file_digest(path: Path) -> str:
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def collect(root: Path, gate: str, profile: str) -> int:
    completed = subprocess.run(["bash", VERIFIER], cwd=str(root), capture_output=False, check=False)
    digest, count = tree_digest(root)
    report = root / REPORT
    if not report.is_file():
        print(f"evidence-record: FAIL (the verifier wrote no report at {REPORT})", file=sys.stderr)
        return 1
    document = json.loads(report.read_text(encoding="utf-8"))
    record = {
        "schema": "gov_evidence_record.v1",
        "gate": gate,
        "profile": profile,
        "repository": "theory-cloud/theorycloud-docs",
        "collectedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "head": git(root, "rev-parse", "HEAD").strip(),
        "branch": git(root, "rev-parse", "--abbrev-ref", "HEAD").strip(),
        "treeDigest": digest,
        "treeFileCount": count,
        "reportPath": REPORT,
        "reportDigest": file_digest(report),
        "overallStatus": document.get("overallStatus"),
        "verifierExitCode": completed.returncode,
        "controlLogs": [
            {"id": control["id"], "path": control["logRef"], "digest": control["logDigest"]}
            for control in document.get("controls", [])
            if control.get("logRef")
        ],
        "collectCommand": "python3 scripts/evidence/evidence_record.py collect --gate rubric --profile default",
        "nonClaims": [
            "The record binds the tree, not a deployment: it says the repository's own commands produced this report on the producing host at the recorded tree.",
            "A partial report is not a pass: a control blocked on a missing toolchain selector is recorded as blocked.",
        ],
    }
    target = record_path(root, gate, profile)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"evidence-record: wrote {target} (tree {digest[:19]}, {count} files)")
    return 0


def verify(root: Path, gate: str, profile: str) -> int:
    target = record_path(root, gate, profile)
    if not target.is_file():
        print(
            "evidence-record: FAIL (no record; run "
            "python3 scripts/evidence/evidence_record.py collect --gate rubric --profile default)"
        )
        return 1
    record = json.loads(target.read_text(encoding="utf-8"))
    problems: list[str] = []

    digest, count = tree_digest(root)
    if record.get("treeDigest") != digest:
        problems.append(
            f"the tree has changed since the record: recorded {str(record.get('treeDigest'))[:19]}, "
            f"now {digest[:19]} ({count} files)"
        )
    report = root / REPORT
    if not report.is_file():
        problems.append(f"the report {REPORT} is missing")
    elif file_digest(report) != record.get("reportDigest"):
        problems.append("the report does not match the digest the record carries")

    for entry in record.get("controlLogs", []):
        log = root / entry["path"]
        if not log.is_file():
            problems.append(f"control log {entry['path']} is missing")
        elif file_digest(log) != entry["digest"]:
            problems.append(f"control log {entry['path']} does not match its recorded digest")

    if problems:
        print("evidence-record: FAIL")
        for problem in problems:
            print(f"  - {problem}")
        print(f"  run: {record.get('collectCommand')}")
        return 1
    print(
        f"evidence-record: PASS (tree {digest[:19]}, {count} files, "
        f"{len(record.get('controlLogs', []))} control log(s) verified)"
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("action", choices=("collect", "verify"))
    parser.add_argument("--gate", default="rubric")
    parser.add_argument("--profile", default="default")
    parser.add_argument("--root", default=".")
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    if args.action == "collect":
        return collect(root, args.gate, args.profile)
    return verify(root, args.gate, args.profile)


if __name__ == "__main__":
    sys.exit(main())
