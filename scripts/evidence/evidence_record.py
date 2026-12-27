#!/usr/bin/env python3
"""Collect and verify the governance evidence record for a gate.

The record binds the committed tree, not a moment in time. `collect` runs the gate's commands
on the producing host, writes the report and the per-control logs, and records a digest of the
tracked tree as it stood. `verify` recomputes that digest and re-checks every log digest the
report carries, so continuous integration can decide whether the committed evidence still
describes the candidate tree — without installing a toolchain, starting a container or running
a suite.

A record cannot contain its own commit hash: it is written before the commit that carries it,
and a commit hash names the tree that includes the record. So the record names what it can and
the verifier checks the relation between the two:

  * `treeDigest` binds the digested tree by content — that is the binding claim;
  * `collectionBase.sha` is the commit HEAD stood at while the digest was computed, and
    `collectionBase.dirtyPaths` names every digested path in which the recorded tree differed
    from that commit. Verify requires that commit to exist and requires the paths that differ
    between it and the tree on disk to be exactly those recorded paths, so a record whose base
    and tree did not belong together fails.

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


def changed_digested_paths(root: Path, base: str) -> list[str]:
    """Digested paths whose content on disk differs from the commit `base`.

    `git diff <commit>` compares the commit with the working tree, so the paths it lists are
    exactly the ones the recorded tree changed relative to its collection base.
    """
    listed = git(root, "diff", "--name-only", "-z", "--no-renames", base, "--")
    digested = set(digested_paths(root))
    return sorted(item for item in listed.split("\0") if item and item in digested)


def commit_exists(root: Path, sha: str) -> bool:
    completed = subprocess.run(
        ["git", "-C", str(root), "cat-file", "-e", f"{sha}^{{commit}}"],
        capture_output=True,
        text=True,
        check=False,
    )
    return completed.returncode == 0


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
    base = git(root, "rev-parse", "HEAD").strip()
    dirty = changed_digested_paths(root, base)
    record = {
        "schema": "gov_evidence_record.v1",
        "gate": gate,
        "profile": profile,
        "repository": "theory-cloud/theorycloud-docs",
        "collectedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "collectionBase": {
            "sha": base,
            "branch": git(root, "rev-parse", "--abbrev-ref", "HEAD").strip(),
            "dirtyPaths": dirty,
        },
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
            "A record cannot contain its own commit hash: it is written before the commit that carries it, so collectionBase.sha names the commit the digest was computed against and collectionBase.dirtyPaths the digested paths by which that tree differed from it. The digest, not the base, is what binds the tree.",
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

    # The relation between the recorded collection base and the recorded tree digest. A record
    # cannot name its own commit, so it names the base it was collected against and the paths
    # by which the recorded tree differed from it; both are checked against git here.
    base = record.get("collectionBase")
    if not isinstance(base, dict) or not base.get("sha") or "dirtyPaths" not in base:
        problems.append(
            "the record carries no collectionBase (sha and dirtyPaths): it does not say which "
            "commit its tree digest was computed against, so that relation cannot be checked"
        )
    else:
        sha = str(base["sha"])
        if not commit_exists(root, sha):
            problems.append(f"the recorded collection base {sha} is not a commit in this repository")
        else:
            recorded_dirty = sorted(base.get("dirtyPaths") or [])
            differing = changed_digested_paths(root, sha)
            if recorded_dirty != differing:
                problems.append(
                    f"the recorded tree does not stand on its collection base {sha[:12]}: the record "
                    f"names {len(recorded_dirty)} differing path(s) {recorded_dirty}, git reports "
                    f"{len(differing)} {differing}"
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
        f"{len(record.get('controlLogs', []))} control log(s) verified, "
        f"collection base {str(record.get('collectionBase', {}).get('sha'))[:12]} "
        f"with {len(record.get('collectionBase', {}).get('dirtyPaths') or [])} differing path(s))"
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
