#!/usr/bin/env python3
"""Verify the committed freshness manifests against the sources and digests they record.

Continuous integration has no credentials for another repository and needs none: this check
never reads the source repositories. It recomputes what each manifest claims about itself —
the entry digest, the file digest, the counts, the sorted order — and confirms that the
manifest's repository, commit and paths are the ones `docs/freshness/sources.json` records for
that surface. A manifest that does not match its own record, or a source with no manifest, is a
failure. Whether the surface has moved since is the comparison's question, not this one's.

Usage:
    python3 scripts/docs/verify_manifests.py [--root DIR]
Exit codes:
    0  every manifest matches its record
    1  a manifest is missing, malformed or inconsistent with its record
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

SCHEMA = "theorycloud_docs_freshness_manifest.v1"
SOURCES_SCHEMA = "theorycloud_docs_freshness_sources.v1"
FRESHNESS = Path("docs") / "freshness"


def entries_digest(entries: list[str]) -> str:
    payload = json.dumps(entries, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return "sha256:" + hashlib.sha256(payload).hexdigest()


def files_digest(rows: list[dict]) -> str:
    payload = json.dumps(
        [[row["path"], row["sha256"]] for row in rows],
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    return "sha256:" + hashlib.sha256(payload).hexdigest()


def check_manifest(path: Path, source: dict) -> list[str]:
    problems: list[str] = []
    raw = path.read_text(encoding="utf-8")
    try:
        manifest = json.loads(raw)
    except json.JSONDecodeError as error:
        return [f"{path.name}: not JSON: {error}"]

    canonical = json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    if canonical != raw:
        problems.append(
            f"{path.name}: the file is not in its canonical form; regenerate it with "
            "scripts/docs/extract_freshness.py rather than editing it"
        )

    if manifest.get("schema") != SCHEMA:
        problems.append(f"{path.name}: schema is {manifest.get('schema')!r}, expected {SCHEMA!r}")
    for field in ("repository", "source_sha", "paths", "extractor", "entry_count", "entry_digest"):
        if manifest.get(field) in (None, "", []):
            problems.append(f"{path.name}: field {field!r} is empty")

    if manifest.get("repository") != source.get("repository"):
        problems.append(
            f"{path.name}: repository {manifest.get('repository')!r} does not match the recorded "
            f"source {source.get('repository')!r}"
        )
    if manifest.get("source_sha") != source.get("source_sha"):
        problems.append(
            f"{path.name}: source_sha {manifest.get('source_sha')!r} does not match the recorded "
            f"source {source.get('source_sha')!r}"
        )
    if list(manifest.get("paths") or []) != list(source.get("paths") or []):
        problems.append(f"{path.name}: paths do not match the recorded source")

    entries = manifest.get("entries")
    if not isinstance(entries, list) or not entries:
        problems.append(f"{path.name}: entries must be a non-empty list")
    else:
        if entries != sorted(set(entries)):
            problems.append(f"{path.name}: entries must be sorted and unique")
        if manifest.get("entry_count") != len(entries):
            problems.append(
                f"{path.name}: entry_count {manifest.get('entry_count')} does not match "
                f"{len(entries)} entries"
            )
        if manifest.get("entry_digest") != entries_digest(entries):
            problems.append(f"{path.name}: entry_digest does not match the entries it claims")

    files = manifest.get("files")
    if files is not None:
        if manifest.get("file_count") != len(files):
            problems.append(f"{path.name}: file_count does not match the file rows")
        if manifest.get("files_digest") != files_digest(files):
            problems.append(f"{path.name}: files_digest does not match the file rows")
    elif not str(manifest.get("files_digest") or "").startswith("sha256:"):
        problems.append(f"{path.name}: files_digest is missing")
    return problems


def verify(root: Path) -> tuple[list[str], int]:
    directory = root / FRESHNESS
    sources_path = directory / "sources.json"
    if not sources_path.is_file():
        return [f"{sources_path} is missing"], 0
    document = json.loads(sources_path.read_text(encoding="utf-8"))
    if document.get("schema") != SOURCES_SCHEMA:
        return [f"sources.json: schema is {document.get('schema')!r}"], 0

    problems: list[str] = []
    sources = {entry["surface"]: entry for entry in document.get("sources") or []}
    manifests = {
        path.stem: path for path in sorted((directory / "manifests").glob("*.json"))
    }

    for surface in sorted(set(sources) - set(manifests)):
        problems.append(f"surface {surface}: recorded in sources.json with no manifest")
    for surface in sorted(set(manifests) - set(sources)):
        problems.append(f"surface {surface}: manifest present with no recorded source")
    for surface in sorted(set(manifests) & set(sources)):
        problems.extend(check_manifest(manifests[surface], sources[surface]))
    return problems, len(set(manifests) & set(sources))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=".")
    args = parser.parse_args(argv)

    problems, checked = verify(Path(args.root).resolve())
    if problems:
        print("verify-manifests: FAIL")
        for problem in problems:
            print(f"  - {problem}")
        return 1
    print(f"verify-manifests: PASS ({checked} manifest(s) match their recorded sources and digests)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
