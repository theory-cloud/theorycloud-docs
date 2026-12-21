#!/usr/bin/env python3
"""Publish the documentation corpus to the shared knowledge base — lab stage only in P1.

This script is the gate in front of the publish, and in P1 it is mostly a gate. It checks the
prerequisites in order and reports the first one that is missing as a named blocker, with the
owner of the next real action. Where a value is owned by somebody else — the role to assume,
the module to publish into, the endpoint, the publish command itself — it comes from an
environment variable that the repository's variables supply, so nothing about another account
is written into this public repository.

The live stage is refused outright. A live publish, the live role and the main-branch publish
wiring land at P6 with the operator's authorization; until then, a script that could be asked
for the live stage would be a live publish path wearing a flag.

Usage:
    python3 scripts/docs/kt_publish.py --stage lab [--site _site] [--dry-run]
Exit codes:
    0  the publish ran (only possible once every prerequisite is in place)
    1  the built site or corpus is missing: a defect here, not a missing authorization
    2  refused: the stage asked for is not the lab stage
    3  blocked on a named authorization or registration (never a silent skip)
"""

from __future__ import annotations

import argparse
import os
import shlex
import subprocess
import sys
from pathlib import Path

STAGE_LAB = "lab"
STAGE_LIVE = "live"

# Each prerequisite: the variable, what it means, and whose action unblocks it.
PREREQUISITES = (
    (
        "KT_LAB_PUBLISH_ROLE_ARN",
        "the OIDC role the workflow assumes to publish into the lab module",
        "Factory, executing the operator's registration authorization through the governed path",
    ),
    (
        "KT_LAB_MODULE",
        "the module this corpus is registered as in the shared knowledge base",
        "Factory, on the same registration request",
    ),
    (
        "KT_LAB_ENDPOINT",
        "the lab endpoint the publish targets",
        "Factory, on the same registration request",
    ),
    (
        "KT_LAB_PUBLISH_COMMAND",
        "the publish command the registration records, so no argument list is guessed here",
        "Factory, on the same registration request",
    ),
)


def set_output(name: str, value: str) -> None:
    """Publish a step output when running inside a workflow; harmless on a host."""
    path = os.environ.get("GITHUB_OUTPUT")
    if not path:
        return
    with open(path, "a", encoding="utf-8") as handle:
        handle.write(f"{name}={value}\n")


def prerequisites(site: Path) -> list[tuple[str, str, str, bool]]:
    """(variable, meaning, owner, satisfied) for every prerequisite, in order."""
    rows = []
    for variable, meaning, owner in PREREQUISITES:
        rows.append((variable, meaning, owner, bool(os.environ.get(variable, "").strip())))
    rows.append(
        (
            "built site",
            f"the built site at {site}",
            "this repository: run bundle exec jekyll build",
            site.is_dir(),
        )
    )
    return rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--stage", required=True, choices=(STAGE_LAB, STAGE_LIVE))
    parser.add_argument("--site", default="_site")
    parser.add_argument("--dry-run", action="store_true", help="report the gate, publish nothing")
    args = parser.parse_args(argv)

    if args.stage != STAGE_LAB:
        print(
            "kt-publish: REFUSED — P1 publishes the lab stage only. The live role, the live "
            "publish and the main-branch publish wiring land at P6 with the operator's "
            "authorization; this repository has no live publish path before then.",
            file=sys.stderr,
        )
        return 2

    site = Path(args.site)
    rows = prerequisites(site)
    missing = [row for row in rows if not row[3]]

    if missing:
        variable, meaning, owner, _ = missing[0]
        print(f"kt-publish: BLOCKED — {variable}: {meaning} is not registered yet.")
        print(f"  Owner of the next real action: {owner}.")
        print("  Nothing was published. The corpus was built; no lab publish is claimed.")
        for name, _, _, satisfied in rows:
            print(f"  prerequisite {name}: {'in place' if satisfied else 'missing'}")
        if args.dry_run:
            print("  dry run: no publish was attempted")
        set_output("ready", "false")
        return 3

    if args.dry_run:
        print(
            "kt-publish: READY — every prerequisite is in place; nothing was published by "
            "this dry run"
        )
        set_output("ready", "true")
        return 0

    set_output("ready", "true")
    command = shlex.split(os.environ["KT_LAB_PUBLISH_COMMAND"])
    print("kt-publish: running the recorded publish command against the lab module")
    completed = subprocess.run(command, check=False)
    if completed.returncode != 0:
        print(f"kt-publish: FAILED — the publish command exited {completed.returncode}", file=sys.stderr)
        return completed.returncode or 1
    print("kt-publish: published to the lab module")
    return 0


if __name__ == "__main__":
    sys.exit(main())
