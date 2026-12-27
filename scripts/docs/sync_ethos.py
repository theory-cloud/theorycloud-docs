#!/usr/bin/env python3
"""Compare the vendored Ethos copy with the authoring source, and report any drift.

The Aspiring Ethos is operator-authored and lives outside this repository. The repository
keeps a vendored copy of it and builds the public page from that copy, so the copy has to be
kept in step with the source by a person on a host that can read both — never by a build, and
never by a workflow.

    python3 scripts/docs/sync_ethos.py --source /path/to/THE_ASPIRING_ETHOS.md --check
    python3 scripts/docs/sync_ethos.py --source /path/to/THE_ASPIRING_ETHOS.md --write

`--check` compares the two byte for byte and reports the first difference; it writes nothing.
`--write` copies the source over the vendored copy — the operator's text is the source of
truth, so a drift is repaired in the direction of the source and never the other way. The
source path is passed in rather than recorded here: a path into the authoring workspace is one
of this repository's own forbidden-content classes, and a public repository does not carry one.

With no `--source`, and no `ETHOS_SOURCE` in the environment, the command says plainly that the
authoring source is not available on this host and exits 2. It never guesses a path and never
reaches the network.

Usage:
    python3 scripts/docs/sync_ethos.py --source PATH --check [--vendor docs/ethos/...]
    python3 scripts/docs/sync_ethos.py --source PATH --write [--vendor docs/ethos/...]
Exit codes:
    0  the two copies are identical (or the write succeeded)
    1  the copies differ, or the write did not produce an identical copy
    2  no source was given, or the source or the vendored copy cannot be read
"""

from __future__ import annotations

import argparse
import hashlib
import os
import sys
from pathlib import Path

DEFAULT_VENDOR = "docs/ethos/THE_ASPIRING_ETHOS.md"


def digest(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def first_difference(left: bytes, right: bytes) -> str:
    limit = min(len(left), len(right))
    for index in range(limit):
        if left[index] != right[index]:
            return f"first differing byte at offset {index} ({len(left)} against {len(right)} bytes)"
    return f"one copy ends at byte {limit} ({len(left)} against {len(right)} bytes)"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--source", default=os.environ.get("ETHOS_SOURCE", ""))
    parser.add_argument("--vendor", default=DEFAULT_VENDOR)
    parser.add_argument("--root", default=".")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--write", action="store_true")
    args = parser.parse_args(argv)

    if not args.source:
        print(
            "sync-ethos: the authoring source is not available on this host. Pass "
            "--source PATH (or set ETHOS_SOURCE) to the operator's authoring copy of the Ethos; "
            "the vendored copy committed in this repository is the record of what the page "
            "carries. Nothing was read and nothing was written.",
            file=sys.stderr,
        )
        return 2

    source = Path(args.source).expanduser()
    vendor = Path(args.root).resolve() / args.vendor
    if not source.is_file():
        print(f"sync-ethos: ERROR — the authoring source {args.source} is not readable", file=sys.stderr)
        return 2
    if not vendor.is_file():
        print(f"sync-ethos: ERROR — the vendored copy {args.vendor} is not there", file=sys.stderr)
        return 2

    source_bytes = source.read_bytes()
    vendor_bytes = vendor.read_bytes()

    if args.check:
        if source_bytes == vendor_bytes:
            print(
                "sync-ethos: PASS (the vendored copy and the authoring source are identical: "
                f"{len(vendor_bytes)} bytes, {digest(vendor_bytes)})"
            )
            return 0
        print("sync-ethos: DRIFT")
        print(f"  - vendored copy {digest(vendor_bytes)}")
        print(f"  - authoring source {digest(source_bytes)}")
        print(f"  - {first_difference(vendor_bytes, source_bytes)}")
        print("  run the same command with --write to bring the vendored copy into step")
        return 1

    vendor.write_bytes(source_bytes)
    if vendor.read_bytes() != source_bytes:
        print("sync-ethos: FAIL — the written vendored copy does not match the source", file=sys.stderr)
        return 1
    print(
        f"sync-ethos: wrote {args.vendor} ({len(source_bytes)} bytes, {digest(source_bytes)}); "
        "the page must then be rebuilt and the fidelity check re-run"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
