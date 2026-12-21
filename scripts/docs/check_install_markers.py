#!/usr/bin/env python3
"""Check the materialized steward against its install markers and the ignore rules.

The published definition in the Theory Cloud namespace is the source of truth for the
materialized host surfaces, and those surfaces are never tracked: `.gitignore` keeps them out
of the public repository and the marker records what was materialized. This check proves the
three facts a reader of this repository can verify:

  1. no materialized host path is tracked in git;
  2. every materialized host path is ignored by git;
  3. the install markers agree with each other and with the profile this repository carries.

The install manifest is read and reported. Its state is `unpopulated` in this stage, so
per-entry checksum verification is not available — the manifest says so itself, and this check
repeats that rather than pretending otherwise.

On a host that has no materialized surfaces (continuous integration checks out the tracked tree
only), the check reports that there is nothing to verify and passes: the markers live on the
producing host, not in the repository.

Usage:
    python3 scripts/docs/check_install_markers.py [--root DIR]
Exit codes:
    0  the markers agree (or there are none on this host)
    1  a marker disagrees, a materialized path is tracked, or one is not ignored
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

AGENT_ID = "theorycloud-docs"
CLIENT_NAMESPACE = "theorycloud"
PROFILE_VERSION = "software_repo_gov_infra"

HOSTS = {
    ".agents": "antigravity",
    ".claude": "claude_code",
    ".codex": "codex",
    ".vibe": "vibe",
}

IGNORED_PATHS = (
    ".agents/",
    ".claude/",
    ".codex/",
    ".kimi-code/",
    ".theorymcp/",
    ".vibe/",
    ".mcp.json",
    "GEMINI.md",
)


def git(root: Path, *arguments: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", *arguments], cwd=str(root), capture_output=True, text=True, check=False
    )


def check(root: Path) -> tuple[list[str], list[str]]:
    problems: list[str] = []
    notes: list[str] = []

    tracked = git(root, "ls-files").stdout.split()
    for path in tracked:
        if any(path == entry.rstrip("/") or path.startswith(entry) for entry in IGNORED_PATHS):
            problems.append(f"{path}: a materialized host surface must not be tracked")

    for entry in IGNORED_PATHS:
        candidate = root / entry.rstrip("/")
        if not candidate.exists():
            continue
        completed = git(root, "check-ignore", "-q", entry.rstrip("/"))
        if completed.returncode != 0:
            problems.append(f"{entry}: present on disk and not ignored by git")

    markers: dict[str, dict] = {}
    for directory, client_profile in sorted(HOSTS.items()):
        path = root / directory / "theorymcp" / AGENT_ID / "install-marker.json"
        if not path.is_file():
            continue
        try:
            marker = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as error:
            problems.append(f"{directory}: install marker is not JSON: {error}")
            continue
        markers[directory] = marker
        expected = {
            "agent_id": AGENT_ID,
            "client_namespace": CLIENT_NAMESPACE,
            "layout_profile_version": PROFILE_VERSION,
            "client_profile": client_profile,
        }
        for field, value in expected.items():
            if marker.get(field) != value:
                problems.append(
                    f"{directory}: install marker {field} is {marker.get(field)!r}, expected {value!r}"
                )

    content_checksums = {
        directory: marker.get("published_content_checksum")
        for directory, marker in markers.items()
    }
    if len(set(content_checksums.values())) > 1:
        problems.append(
            f"the install markers disagree about the published content checksum: {content_checksums}"
        )

    manifest_path = root / ".theorymcp" / "install-manifest.json"
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest.get("agent_id") != AGENT_ID:
            problems.append(
                f"install manifest agent_id is {manifest.get('agent_id')!r}, expected {AGENT_ID!r}"
            )
        state = manifest.get("state")
        entries = manifest.get("entries") or {}
        if state == "unpopulated":
            notes.append(
                "install manifest state is unpopulated: per-entry checksum verification is not "
                "available on this host, and the manifest records that fact itself"
            )
        elif not entries:
            problems.append("install manifest state is populated and it carries no entry")
        else:
            notes.append(f"install manifest carries {len(entries)} entry(ies)")

    if markers:
        notes.append(
            f"{len(markers)} install marker(s) agree: {', '.join(sorted(markers))}"
        )
    else:
        notes.append("no materialized surfaces on this host: nothing to verify")
    return problems, notes


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=".")
    args = parser.parse_args(argv)

    problems, notes = check(Path(args.root).resolve())
    if problems:
        print("install-markers: FAIL")
        for problem in problems:
            print(f"  - {problem}")
        return 1
    print("install-markers: PASS")
    for note in notes:
        print(f"  - {note}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
