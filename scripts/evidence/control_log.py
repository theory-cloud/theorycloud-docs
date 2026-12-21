#!/usr/bin/env python3
"""Write a control log so it ends with exactly one newline, and print the digest of the bytes.

A command that ends its own output with a blank line would otherwise leave a log that every
diff of a run reports as "new blank line at EOF". Nothing before that trailing newline is
rewritten: a trailing run of newlines collapses to one, and the digest recorded for the log is
the digest of the file as written.

Usage:
    python3 scripts/evidence/control_log.py trim <path>
Exit codes:
    0  the log was written and its digest printed
    1  the log could not be read or written
"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path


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
    trimmed = data.rstrip(b"\n") + b"\n"
    try:
        path.write_bytes(trimmed)
    except OSError as error:
        print(f"control-log: FAIL (cannot write {path}: {error})", file=sys.stderr)
        return 1
    print("sha256:" + hashlib.sha256(trimmed).hexdigest())
    return 0


if __name__ == "__main__":
    sys.exit(main())
