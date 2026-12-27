#!/usr/bin/env python3
"""Extract a docs-side freshness manifest from an application surface at a pinned head.

The extraction reads another repository's committed files at a named commit, read-only, from
a local checkout that is already on the machine: `git ls-tree` and `git show` read the object
store and write nothing. Nothing is cloned, fetched or checked out, and continuous integration
never runs this command — CI has no credentials for another repository, and does not need any:
it verifies the committed manifests against the sources and digests they record, and runs the
comparison on committed fixtures.

Usage:
    python3 scripts/docs/extract_freshness.py \
        --repo <path to a local checkout of the source repository> \
        --surface tca-portal-routes \
        --sha <commit> \
        --out docs/freshness/manifests/tca-portal-routes.json

Surfaces and what each one extracts:

    tca-portal-routes     the portal's route paths
    tca-host-setup        the host setup headings of the bootstrap instructions
    tms-mcp-tools         the public MCP tool names
    tms-help-content      the help topic documents
    autheory-hosted-pages the hosted sign-in faces

Exit codes:
    0  manifest written
    2  the pinned commit, the path, or the surface is not there
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

SCHEMA = "theorycloud_docs_freshness_manifest.v1"

# surface -> (paths, extractor, description)
SURFACES: dict[str, dict] = {
    "tca-portal-routes": {
        "paths": ["control-plane/src/portal-routes.js"],
        "extractor": "portal-routes",
        "description": "The portal's route paths, as declared in the route map.",
    },
    "tca-host-setup": {
        "paths": ["portal/bootstrap-instructions/source.md"],
        "extractor": "markdown-headings",
        "description": "The host setup headings of the bootstrap instructions a reader pastes into a session.",
    },
    "tms-mcp-tools": {
        "paths": ["internal/mcp/tools"],
        "extractor": "go-tool-names",
        "description": "The public MCP tool names the namespace and agent routes advertise.",
    },
    "tms-help-content": {
        "paths": ["control-plane/src/help-content"],
        "extractor": "markdown-topics",
        "description": "The help topic documents the control plane serves.",
    },
    "autheory-hosted-pages": {
        "paths": ["cmd/hosted-auth-web/src/faces"],
        "extractor": "typescript-faces",
        "description": "The faces of the hosted sign-in application a reader can be sent to.",
    },
}


def git(repo: Path, *arguments: str) -> str:
    completed = subprocess.run(
        ["git", "-C", str(repo), *arguments], capture_output=True, text=True, check=False
    )
    if completed.returncode != 0:
        raise SystemExit(
            f"extract-freshness: FAIL (git {' '.join(arguments)}: {completed.stderr.strip()})"
        )
    return completed.stdout


def commit_of(repo: Path, sha: str) -> str:
    kind = git(repo, "cat-file", "-t", sha).strip()
    if kind != "commit":
        raise SystemExit(f"extract-freshness: FAIL ({sha} is a {kind}, not a commit)")
    return git(repo, "rev-parse", sha).strip()


def files_at(repo: Path, sha: str, paths: list[str]) -> list[str]:
    out = git(repo, "ls-tree", "-r", "--name-only", sha, "--", *paths)
    files = [line for line in out.splitlines() if line.strip()]
    if not files:
        raise SystemExit(f"extract-freshness: FAIL (no file at {sha} under {paths})")
    return sorted(files)


def blob(repo: Path, sha: str, path: str) -> bytes:
    completed = subprocess.run(
        ["git", "-C", str(repo), "show", f"{sha}:{path}"], capture_output=True, check=False
    )
    if completed.returncode != 0:
        raise SystemExit(f"extract-freshness: FAIL (cannot read {path} at {sha})")
    return completed.stdout


def entries_for(extractor: str, files: list[str], contents: dict[str, str]) -> list[str]:
    entries: set[str] = set()
    if extractor == "portal-routes":
        pattern = re.compile(r"path:\s*'([^']*)'")
        for text in contents.values():
            entries.update(match.group(1) for match in pattern.finditer(text))
    elif extractor == "markdown-headings":
        for text in contents.values():
            for line in text.splitlines():
                if re.match(r"^#{2,3}\s+\S", line):
                    entries.add(line.lstrip("#").strip())
    elif extractor == "go-tool-names":
        pattern = re.compile(r'^\s*\w*ToolName\s*=\s*"([a-z0-9_]+)"', re.M)
        for path, text in contents.items():
            if path.endswith("_test.go"):
                continue
            entries.update(match.group(1) for match in pattern.finditer(text))
    elif extractor == "markdown-topics":
        for path in contents:
            name = Path(path).stem
            if name.upper() in ("STYLE", "README"):
                continue
            entries.add(name)
    elif extractor == "typescript-faces":
        for path in contents:
            if not path.endswith(".ts") or path.endswith("_test.ts"):
                continue
            marker = "faces/"
            index = path.find(marker)
            relative = path[index + len(marker) :] if index >= 0 else path
            entries.add(relative[: -len(".ts")])
    else:  # pragma: no cover - the extractor name comes from SURFACES
        raise SystemExit(f"extract-freshness: FAIL (unknown extractor {extractor})")
    return sorted(entries)


def files_digest(rows: list[dict]) -> str:
    payload = json.dumps(
        [[row["path"], row["sha256"]] for row in rows],
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    return "sha256:" + hashlib.sha256(payload).hexdigest()


def digest_of(entries: list[str]) -> str:
    payload = json.dumps(entries, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return "sha256:" + hashlib.sha256(payload).hexdigest()


def build(repo: Path, surface: str, sha: str) -> dict:
    if surface not in SURFACES:
        raise SystemExit(
            f"extract-freshness: FAIL (unknown surface {surface}; known: {sorted(SURFACES)})"
        )
    spec = SURFACES[surface]
    commit = commit_of(repo, sha)
    files = files_at(repo, commit, spec["paths"])
    contents: dict[str, str] = {}
    file_rows = []
    for path in files:
        data = blob(repo, commit, path)
        contents[path] = data.decode("utf-8", errors="replace")
        file_rows.append(
            {"path": path, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
        )
    entries = entries_for(spec["extractor"], files, contents)
    if not entries:  # pragma: no cover - an empty surface is an extraction defect
        raise SystemExit(f"extract-freshness: FAIL ({surface} extracted no entry)")
    file_rows.sort(key=lambda row: row["path"])
    # A directory surface can hold hundreds of files. The manifest binds all of them through
    # one digest; it lists the rows only while there are few enough for a reviewer to read.
    manifest = {
        "schema": SCHEMA,
        "surface": surface,
        "description": spec["description"],
        "repository": None,
        "source_sha": commit,
        "paths": spec["paths"],
        "extractor": spec["extractor"],
        "files_digest": files_digest(file_rows),
        "file_count": len(file_rows),
        "entries": entries,
        "entry_count": len(entries),
        "entry_digest": digest_of(entries),
        "extracted_with": "scripts/docs/extract_freshness.py",
    }
    if len(file_rows) <= 40:
        manifest["files"] = file_rows
    return manifest


def render(manifest: dict, repository: str) -> str:
    document = dict(manifest)
    document["repository"] = repository
    return json.dumps(document, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo", required=True, help="local read-only checkout of the source repository")
    parser.add_argument("--surface", required=True, choices=sorted(SURFACES))
    parser.add_argument("--sha", required=True)
    parser.add_argument("--repository", required=True, help="the public repository slug, e.g. theory-cloud/example")
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)

    manifest = build(Path(args.repo).resolve(), args.surface, args.sha)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(manifest, args.repository), encoding="utf-8")
    print(
        f"extract-freshness: wrote {out} ({manifest['entry_count']} entries from "
        f"{manifest['file_count']} file(s) at {manifest['source_sha'][:12]}, "
        f"files {manifest['files_digest'][:19]})"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
