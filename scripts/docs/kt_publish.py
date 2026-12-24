#!/usr/bin/env python3
"""Publish the documentation corpus to the shared knowledge base — lab stage only in P1.

This script is the gate in front of the publish, and in P1 it is mostly a gate. It checks the
prerequisites in order and reports the first one that is missing as a named blocker, with the
owner of the next real action. Where a value is owned by somebody else — the role to assume,
the module to publish into, the endpoint, the source prefix, the publish command itself — it
comes from an environment variable that the repository's variables supply, so nothing about
another account is written into this public repository.

The publish is two actions in a fixed order, and both are here rather than inside the recorded
publish command:

  1. the staged bundle is synced to the source prefix the knowledge base reads
     (`aws s3 sync --delete <bundle>/docs/ <KT_LAB_SOURCE_S3_PREFIX>`), so the objects that
     the module's source locator lists are the objects this build just produced; and
  2. only after that sync exits zero, the recorded publish command runs, which asks the
     knowledge base to ingest what is now in the prefix.

`KT_LAB_SOURCE_S3_PREFIX` is validated before either runs. The registered source locator is
`s3://<bucket>/theorycloud-docs/` and the staging layout keeps its `docs/` segment literally, so
the only accepted key prefix is `theorycloud-docs/docs/`: a value that points anywhere else is
refused rather than synced, and the sync is refused with it. The bucket is pinned too, by the
SHA-256 digest of its name rather than by the name — the bucket name lives in a repository
variable and never in this file — so a value naming any other bucket is refused as well, and
`aws s3 sync --delete` cannot be pointed at another bucket by a mis-set variable.

The live stage is refused outright. A live publish, the live role and the main-branch publish
wiring land at P6 with the operator's authorization; until then, a script that could be asked
for the live stage would be a live publish path wearing a flag.

Usage:
    python3 scripts/docs/kt_publish.py --stage lab [--site _site] [--bundle dist/kt-bundle]
                                        [--dry-run]
Exit codes:
    0  the publish ran (only possible once every prerequisite is in place)
    1  the built site or the bundle is missing, or a command failed: a defect here, not a
       missing authorization
    2  refused: the stage asked for is not the lab stage, or the source prefix is not the
       registered one
    3  blocked on a named authorization or registration (never a silent skip)
"""

from __future__ import annotations

import argparse
import hashlib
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
    (
        "KT_LAB_SOURCE_S3_PREFIX",
        "the source prefix the bundle is synced to before the publish is requested",
        "Factory, on the same registration request",
    ),
)

# The one key prefix the bundle is allowed to sync to. The registered source locator is
# `s3://<bucket>/theorycloud-docs/`, and the knowledge base maps an object key under it to
# `docs/<key>` when the key does not already start with `docs/`; syncing into
# `<prefix>/docs/` makes the key prefix literal, so `docs/index.md` in the bundle becomes
# `s3://<bucket>/theorycloud-docs/docs/index.md` and `docs/index.md` on the other side.
REGISTERED_KEY_PREFIX = "theorycloud-docs/docs/"

# The registered sources bucket is the other half of that address. Its name is the operator's
# and is supplied by the repository variable, so this file carries a SHA-256 digest of the name
# instead of the name: the digest is irreversible, it names no account, and it is what makes
# `aws s3 sync --delete` unable to target a bucket other than the registered one even if
# `KT_LAB_SOURCE_S3_PREFIX` is mis-set. The literal key prefix above is pinned the same way the
# digest is: both halves are exact, and a value that matches neither is refused before any
# command runs.
EXPECTED_SOURCES_BUCKET_SHA256 = "1225e0a0d4604de77a0dfa3ecc62d9302c6f69f5a7553dbad89f610e0dcc77b5"


def set_output(name: str, value: str) -> None:
    """Publish a step output when running inside a workflow; harmless on a host."""
    path = os.environ.get("GITHUB_OUTPUT")
    if not path:
        return
    with open(path, "a", encoding="utf-8") as handle:
        handle.write(f"{name}={value}\n")


def prerequisites(site: Path, bundle: Path) -> list[tuple[str, str, str, bool]]:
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
    rows.append(
        (
            "staged bundle",
            f"the staged bundle at {bundle}/docs",
            "this repository: run python3 scripts/docs/build_kt_bundle.py --site _site "
            "--out dist/kt-bundle",
            (bundle / "docs").is_dir(),
        )
    )
    return rows


def validate_prefix(value: str) -> str | None:
    """Why a source prefix is not the registered one, or None when it is.

    The rule is the exact registered layout rather than a pattern, on both halves of the
    address: the bucket is the one registered sources bucket, pinned here by the SHA-256 digest
    of its name (`EXPECTED_SOURCES_BUCKET_SHA256`) so this public repository carries no bucket
    name and no account number, and the key prefix is the literal `theorycloud-docs/docs/`.
    A prefix outside it — another bucket, another project's directory, a parent prefix, a
    wildcard — is refused before any command runs.
    """
    text = value.strip()
    if not text.startswith("s3://"):
        return f"{text!r} is not an s3:// address"
    location = text[len("s3://") :]
    bucket, _, key = location.partition("/")
    if not bucket:
        return f"{text!r} names no bucket"
    if hashlib.sha256(bucket.encode("utf-8")).hexdigest() != EXPECTED_SOURCES_BUCKET_SHA256:
        return "the s3 bucket does not match the pinned registered theorycloud-docs sources bucket digest"
    if any(character in location for character in "*?[] "):
        return f"{text!r} is a pattern or carries whitespace; the prefix is one exact address"
    if key != REGISTERED_KEY_PREFIX:
        return (
            f"the key prefix is {key!r}; the registered source locator reads "
            f"{REGISTERED_KEY_PREFIX!r} and this publisher syncs nowhere else"
        )
    if ".." in location:
        return f"{text!r} climbs out of the registered prefix"
    return None


def run(argv: list[str]) -> subprocess.CompletedProcess:
    """Run one command from an explicit argument list. Never a shell, never a string."""
    return subprocess.run(argv, check=False)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--stage", required=True, choices=(STAGE_LAB, STAGE_LIVE))
    parser.add_argument("--site", default="_site")
    parser.add_argument("--bundle", default="dist/kt-bundle", help="the staged bundle directory")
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
    bundle = Path(args.bundle)
    rows = prerequisites(site, bundle)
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

    prefix = os.environ["KT_LAB_SOURCE_S3_PREFIX"].strip()
    problem = validate_prefix(prefix)
    if problem:
        print(
            f"kt-publish: REFUSED — the source prefix is not the registered one: {problem}. "
            "Nothing was synced and nothing was published.",
            file=sys.stderr,
        )
        set_output("ready", "false")
        return 2

    if args.dry_run:
        print(
            "kt-publish: READY — every prerequisite is in place and the source prefix is the "
            "registered one; nothing was synced and nothing was published by this dry run"
        )
        set_output("ready", "true")
        return 0

    set_output("ready", "true")
    staged = str(bundle / "docs").rstrip("/") + "/"
    sync = ["aws", "s3", "sync", "--delete", staged, prefix]
    print(f"kt-publish: syncing the staged bundle to the registered source prefix ({prefix})")
    completed = run(sync)
    if completed.returncode != 0:
        print(
            "kt-publish: FAILED — the bundle sync exited "
            f"{completed.returncode}; the publish was not requested",
            file=sys.stderr,
        )
        return completed.returncode or 1
    print("kt-publish: the staged bundle is in the source prefix")

    command = shlex.split(os.environ["KT_LAB_PUBLISH_COMMAND"])
    print("kt-publish: running the recorded publish command against the lab module")
    completed = run(command)
    if completed.returncode != 0:
        print(f"kt-publish: FAILED — the publish command exited {completed.returncode}", file=sys.stderr)
        return completed.returncode or 1
    print("kt-publish: published to the lab module")
    return 0


if __name__ == "__main__":
    sys.exit(main())
