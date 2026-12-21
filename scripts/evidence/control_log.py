#!/usr/bin/env python3
"""Write a control log so it ends with exactly one newline, and print the digest of the bytes.

A control log is committed to a public repository, so it is an artifact in its own right. Two
things happen to it before its digest is taken:

  * the producing host's absolute paths are redacted — the repository root to `<repo>` and the
    home directory to `<home>`. A build log that prints where it read its configuration would
    otherwise put the steward host's workspace path into the public tree, and the scan this
    repository runs forbids exactly that;
  * the trailing run of newlines collapses to one, so a command that ends its own output with
    a blank line does not leave a log every diff of a run reports as "new blank line at EOF".

Nothing else is rewritten. The digest printed is the digest of the bytes actually written, and
a log that still matches a deny class after redaction is refused rather than written: the
class is named, the matched text never is.

Usage:
    python3 scripts/evidence/control_log.py trim <path>
Exit codes:
    0  the log was written and its digest printed
    1  the log could not be read or written, or it still carries a deny class
"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "docs"))

import scan_forbidden  # noqa: E402

REPO_PLACEHOLDER = "<repo>"
HOME_PLACEHOLDER = "<home>"


def redact(text: str, root: Path, home: Path) -> str:
    """Replace the producing host's absolute paths, longest first."""
    for prefix, placeholder in ((str(root), REPO_PLACEHOLDER), (str(home), HOME_PLACEHOLDER)):
        if prefix and prefix != "/":
            text = text.replace(prefix, placeholder)
    return text


def deny_classes(text: str) -> list[str]:
    """Every deny class the scanner's rules find in the text, by class name only."""
    return sorted(
        {
            class_id
            for class_id, _description, patterns in scan_forbidden.RULES
            if any(pattern.search(line) for pattern in patterns for line in text.splitlines())
        }
    )


def main(argv: list[str] | None = None) -> int:
    arguments = list(sys.argv[1:] if argv is None else argv)
    if len(arguments) != 2 or arguments[0] != "trim":
        print("control-log: FAIL (usage: control_log.py trim <path>)", file=sys.stderr)
        return 1
    path = Path(arguments[1])
    try:
        data = path.read_bytes()
    except OSError as error:
        print(f"control-log: FAIL (cannot read {path}: {error})", file=sys.stderr)
        return 1
    text = redact(
        data.decode("utf-8", errors="replace"),
        Path.cwd().resolve(),
        Path.home().resolve(),
    )
    findings = deny_classes(text)
    if findings:
        print(
            "control-log: FAIL (the log still carries a deny class after redaction: "
            f"{', '.join(findings)}); it is not written",
            file=sys.stderr,
        )
        return 1
    trimmed = text.rstrip("\n").encode("utf-8") + b"\n"
    try:
        path.write_bytes(trimmed)
    except OSError as error:
        print(f"control-log: FAIL (cannot write {path}: {error})", file=sys.stderr)
        return 1
    print("sha256:" + hashlib.sha256(trimmed).hexdigest())
    return 0


if __name__ == "__main__":
    sys.exit(main())
