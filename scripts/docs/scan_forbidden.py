#!/usr/bin/env python3
"""The forbidden-content scan over the built site, the ingestible corpus and the public tree.

Three scopes, one rule set:

    --tree     every tracked file in the repository: what the public sees of this repository
    --corpus   the contract's ingestible set: what a machine reader is fed
    --built    the built site: what a reader is served

How a file is judged: a file whose first 4096 bytes carry a NUL byte is binary, and a binary
file is skipped rather than read as text. `--tree` therefore reads every tracked *text* file
that is present on the working tree. `git ls-files` can name a path that is tracked and absent
from disk — a sparse checkout, or a skip-worktree entry — and such a path is neither read nor
counted as skipped: there are no bytes to read. The run says how many files it did skip, so a
skipped file is a number in the result rather than a silence. Skipping is acceptable here
because this is a text repository — sources, Markdown, YAML, JSON — so a binary file in the
tracked tree is itself a review question, not a scan target; compiled bytecode is ignored
rather than tracked (`.gitignore`), and the deny classes below all describe text a reader or a
machine reader would receive.

The scan honours no exclusion list. The lists in docs/_contract.yaml, _config.yml and
scripts/docs/corpus.json decide what becomes the corpus and the site; they never decide what
counts as public. A forbidden item hidden behind an exclusion is exactly the failure this scan
exists for.

A finding is reported by class, file and line, and the matched text is never echoed: a scan
log is itself an artifact, and printing the secret it found would leak it a second time.

Usage:
    python3 scripts/docs/scan_forbidden.py --all [--root DIR] [--built-dir _site]
    python3 scripts/docs/scan_forbidden.py --tree
    python3 scripts/docs/scan_forbidden.py --list-classes
Exit codes:
    0  no finding
    1  at least one finding
    2  the scan could not run (a requested scope is missing)
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import yamlish  # noqa: E402

MATERIALIZED_HOST_PATHS = (
    ".agents/",
    ".claude/",
    ".codex/",
    ".kimi-code/",
    ".theorymcp/",
    ".vibe/",
    ".mcp.json",
    "GEMINI.md",
)

# One entry per deny class. A class with more than one pattern is still one class: the report
# names the class, so a reviewer reads "a role address was found", not a regex.
RULES: tuple[tuple[str, str, tuple[re.Pattern[str], ...]], ...] = (
    (
        "aws-account-id",
        "an account identifier: twelve digits standing on their own",
        (re.compile(r"\b\d{12}\b"),),
    ),
    (
        "aws-arn",
        "a resource address: an ARN with a service segment",
        (re.compile(r"\barn:aws[a-z-]*:[a-z0-9-]+:[a-z0-9-]*:"),),
    ),
    (
        "iam-role-address",
        "a role address or role path",
        (
            re.compile(r"\brole/[A-Za-z0-9+=,.@_-]{3,}"),
            re.compile(r"\biam::[A-Za-z0-9+=,.@_-]+"),
        ),
    ),
    (
        "restricted-material-marker",
        "a marker that labels material as restricted to staff, or forbids its publication",
        (
            re.compile(r"(?i)\bstaff[- ]only\b"),
            re.compile(r"(?i)\bemployee[- ]only\b"),
            re.compile(r"(?i)\bfor internal use\b"),
            re.compile(r"(?i)\binternal use only\b"),
            re.compile(r"(?i)\bnot for publication\b"),
            re.compile(r"(?i)\bdo not publish\b"),
            re.compile(r"(?i)\binternal runbook"),
        ),
    ),
    (
        "lab-only-address",
        "a URL whose host is a lab address",
        (re.compile(r"https?://[A-Za-z0-9.-]*\blab\b"),),
    ),
    (
        "secret",
        "a credential: a cloud key id, a private key block, a personal access token, a signed token, or a quoted secret assignment",
        (
            re.compile(r"\b(?:AKIA|ASIA|ABIA|ACCA)[0-9A-Z]{16}\b"),
            re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
            re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"),
            re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{4,}"),
            re.compile(r"(?i)\b(?:secret|password|passwd|token|api[_-]?key)\b\s*[:=]\s*[\"'][^\"'\s]{12,}[\"']"),
        ),
    ),
    (
        "internal-record",
        "a reference to internal planning material: an issue key, a numbered planning document, or a path into the planning workspace",
        (
            re.compile(r"\bTHE-\d{4}\b"),
            re.compile(r"\bdocs/1\d\d-[a-z0-9-]+\.md\b"),
            re.compile(r"\bfactory-receipts\b"),
            re.compile(r"AgentSpace[/]factory"),
            re.compile(r"\bfactory/products/"),
        ),
    ),
)


def is_materialized(relative: str) -> bool:
    return any(
        relative == path.rstrip("/") or relative.startswith(path)
        for path in MATERIALIZED_HOST_PATHS
    )


def looks_binary(data: bytes) -> bool:
    """A NUL byte in the first 4096 bytes: the only binary judgement this scan makes."""
    return b"\x00" in data[:4096]


def _skip(stats: dict[str, int], scope: str) -> None:
    """Count a file the scan did not read, so the skip appears in the result."""
    stats[scope] = stats.get(scope, 0) + 1


def scan_text(label: str, text: str, findings: list[dict]) -> None:
    for number, line in enumerate(text.splitlines(), start=1):
        for class_id, description, patterns in RULES:
            if any(pattern.search(line) for pattern in patterns):
                findings.append(
                    {"scope": label, "class": class_id, "line": number, "description": description}
                )


def tracked_files(root: Path) -> list[str]:
    completed = subprocess.run(
        ["git", "ls-files", "-z"], cwd=str(root), capture_output=True, check=True
    )
    return sorted(item for item in completed.stdout.decode("utf-8").split("\0") if item)


def scan_tree(root: Path, findings: list[dict], stats: dict[str, int] | None = None) -> int:
    skipped = stats if stats is not None else {}
    scanned = 0
    for relative in tracked_files(root):
        if is_materialized(relative):
            findings.append(
                {
                    "scope": "tree",
                    "class": "materialized-surface-tracked",
                    "line": 0,
                    "description": f"{relative} is a materialized host surface and must not be tracked",
                }
            )
            continue
        path = root / relative
        if not path.is_file():
            continue
        data = path.read_bytes()
        if looks_binary(data):
            _skip(skipped, "tree")
            continue
        scanned += 1
        scan_text(relative, data.decode("utf-8", errors="replace"), findings)
    return scanned


def scan_corpus(root: Path, findings: list[dict]) -> int:
    contract = yamlish.load(root / "docs" / "_contract.yaml")
    paths: dict[str, Path] = {}
    for entry in contract.get("fixed_ingestible") or []:
        paths[entry] = root / entry
    for pattern in contract.get("sanctioned_optional_ingestible") or []:
        for path in sorted(root.glob(pattern)):
            if path.is_file():
                paths.setdefault(str(path.relative_to(root)), path)
    scanned = 0
    for relative in sorted(paths):
        path = paths[relative]
        if not path.is_file():
            findings.append(
                {
                    "scope": "corpus",
                    "class": "corpus-entry-missing",
                    "line": 0,
                    "description": f"the contract names {relative} as ingestible and it is not there",
                }
            )
            continue
        scanned += 1
        scan_text(relative, path.read_text(encoding="utf-8", errors="replace"), findings)
    return scanned


def scan_built(built: Path, findings: list[dict], stats: dict[str, int] | None = None) -> int:
    skipped = stats if stats is not None else {}
    scanned = 0
    for path in sorted(built.rglob("*")):
        if not path.is_file():
            continue
        data = path.read_bytes()
        if looks_binary(data):
            _skip(skipped, "built")
            continue
        scanned += 1
        scan_text("_site/" + str(path.relative_to(built)), data.decode("utf-8", errors="replace"), findings)
    return scanned


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=".")
    parser.add_argument("--built-dir", default="_site")
    parser.add_argument("--tree", action="store_true")
    parser.add_argument("--corpus", action="store_true")
    parser.add_argument("--built", action="store_true")
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--list-classes", action="store_true")
    args = parser.parse_args(argv)

    if args.list_classes:
        for class_id, description, patterns in RULES:
            print(f"{class_id:24s} {len(patterns)} pattern(s)  {description}")
        return 0

    root = Path(args.root).resolve()
    scopes = {name for name in ("tree", "corpus", "built") if args.all or getattr(args, name)}
    if not scopes:
        parser.error("choose at least one of --tree, --corpus, --built, --all")

    findings: list[dict] = []
    counts: dict[str, int] = {}
    skipped: dict[str, int] = {}

    if "tree" in scopes:
        counts["tree"] = scan_tree(root, findings, skipped)
    if "corpus" in scopes:
        counts["corpus"] = scan_corpus(root, findings)
    if "built" in scopes:
        built = root / args.built_dir
        if not built.is_dir():
            print(
                f"scan-forbidden: ERROR — the built site {args.built_dir} is not there; "
                "build the site before scanning it",
                file=sys.stderr,
            )
            return 2
        counts["built"] = scan_built(built, findings, skipped)

    if findings:
        print("scan-forbidden: FAIL")
        for finding in findings:
            location = f"{finding['scope']}:{finding['line']}" if finding["line"] else finding["scope"]
            print(f"  - {finding['class']} at {location}: {finding['description']}")
        print(f"  {len(findings)} finding(s)")
        return 1
    summary = ", ".join(f"{name} {count}" for name, count in sorted(counts.items()))
    binary = sum(skipped.values())
    binary_detail = ", ".join(f"{name} {count}" for name, count in sorted(skipped.items()))
    print(
        f"scan-forbidden: PASS ({len(RULES)} deny classes, files scanned: {summary}; "
        f"binary files skipped: {binary}{f' ({binary_detail})' if binary_detail else ''})"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
