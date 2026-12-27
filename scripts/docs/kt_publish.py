#!/usr/bin/env python3
"""Publish the documentation corpus to the shared knowledge base — the lab stage and the live stage.

This script is the gate in front of the publish, and most of it is the gate. It checks the
prerequisites in order and reports the first one that is missing as a named blocker, with the
owner of the next real action. Where a value is owned by somebody else — the role to assume,
the module to publish into, the endpoint, the source prefix, the publish command itself — it
comes from an environment variable that the repository's variables supply, so nothing about
another account is written into this public repository.

Two stages exist, and they are two separate registrations, never interchangeable:

  * `--stage lab` publishes into the lab module. It is the stage the `premain` workflow asks
    for, and the five `KT_LAB_*` variables name its registration.
  * `--stage live` publishes into the live module. It is the stage the `main` workflow asks
    for, on a push to `main` only, under the operator's P6 live gate; the five `KT_LIVE_*`
    variables name its registration, and the bucket digest pinned for the live stage is a
    different pin from the lab one. A live run is never satisfied by lab variables and a lab
    run is never satisfied by live variables: the stage asked for decides which variables and
    which bucket digest are read, so a mis-set variable cannot move a publish between stages.

Nothing here publishes on its own. A stage runs only when a workflow calls this script with
every prerequisite of that stage in place, and a run with one missing stops at the gate and
names the variable and whose action it is waiting on. `--dry-run` reads the gate and runs no
command at all, which is how the workflow decides whether to assume a role.

The publish is two actions in a fixed order, and both are here rather than inside the recorded
publish command:

  1. the staged bundle is synced to the source prefix the knowledge base reads
     (`aws s3 sync --delete <bundle>/docs/ <the stage's source prefix variable>` —
     `KT_LAB_SOURCE_S3_PREFIX` for the lab stage, `KT_LIVE_SOURCE_S3_PREFIX` for the live
     stage), so the objects that
     the module's source locator lists are the objects this build just produced; and
  2. only after that sync exits zero, the recorded publish command runs, which asks the
     knowledge base to ingest what is now in the prefix.

The publish command's exit code is not the evidence that the sync was published. The knowledge
base debounces a module trigger (`DefaultTriggerDebounceSeconds = 180`): a trigger inside that
window answers HTTP 200 with `status: "rate_limited"` and the *previous* job's id, so a command
that polls the id it was given reads that older job's `terminal: true, status: "COMPLETED"`
and exits 0 — after this run synced new objects that nothing ingested. Factory saw exactly that
false success in the lab. So the command's own printed responses are read and checked before
anything is claimed: the run must have had a trigger it enqueued (`status: "enqueued"`, not a
debounced, deduped or in-flight answer), and the last terminal status it printed must be
`COMPLETED`, for that same job, with a `completed_at` no older than the moment this run asked.
A publish that cannot show that is refused and reported, and no publish of that stage is
claimed.

The step output `ready` is what a workflow reads back, and a runner takes the last line that
names it. So the script writes `ready=false` on every path that returns non-zero — the refused
stage, the refused prefix, the missing prerequisite, the failed sync, the failed publish command
and the publish whose own responses cannot prove this run's ingest — and `ready=true` only for a
publish that proved itself and for a dry run whose gate was satisfied.

The stage's source prefix variable is validated before either action runs — `KT_LAB_SOURCE_S3_PREFIX`
for `--stage lab`, `KT_LIVE_SOURCE_S3_PREFIX` for `--stage live`. The registered source locator is
`s3://<bucket>/theorycloud-docs/` and the staging layout keeps its `docs/` segment literally, so
the only accepted key prefix is `theorycloud-docs/docs/`: a value that points anywhere else is
refused rather than synced, and the sync is refused with it. The bucket is pinned too, by the
SHA-256 digest of its name rather than by the name — the bucket name lives in a repository
variable and never in this file — so a value naming any other bucket is refused as well, and
`aws s3 sync --delete` cannot be pointed at another bucket by a mis-set variable.

Each stage has its own bucket pin, because each stage has its own registered sources bucket:
`EXPECTED_SOURCES_BUCKET_SHA256` for the lab stage and `EXPECTED_LIVE_SOURCES_BUCKET_SHA256`
for the live stage. Only the pin of the stage asked for is read, so the lab bucket is refused
by a live run and the live bucket is refused by a lab run — the prefix validation is as
stage-specific as the variable names are.

Usage:
    python3 scripts/docs/kt_publish.py --stage lab [--site _site] [--bundle dist/kt-bundle]
                                        [--dry-run]
    python3 scripts/docs/kt_publish.py --stage live [--site _site] [--bundle dist/kt-bundle]
                                        [--dry-run]
Exit codes:
    0  the publish ran and its own responses prove this run's job completed (only possible
       once every prerequisite of the stage asked for is in place), or a dry run found the
       gate satisfied
    1  the built site or the bundle is missing, a command failed, or the publish command's
       responses do not prove that the synced corpus was ingested: a defect here, not a
       missing authorization
    2  refused: the stage asked for is not one this publisher has (the argument parser exits
       2 on an unknown stage before any of this runs), or the source prefix is not the
       registered one for that stage
    3  blocked on a named authorization or registration (never a silent skip)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shlex
import subprocess
import sys
from datetime import datetime, timedelta, timezone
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

# Each stage's live registration: the variable, what it means, and whose action unblocks it.
# The live rows mirror the lab ones exactly, under the live variable names: the live stage is
# registered separately, and a lab variable never satisfies a live prerequisite.
LIVE_PREREQUISITES = (
    (
        "KT_LIVE_PUBLISH_ROLE_ARN",
        "the OIDC role the workflow assumes on main to publish into the live module",
        "the operator, at the P6 live gate, with Factory executing the authorized change",
    ),
    (
        "KT_LIVE_MODULE",
        "the module this corpus is registered as in the live knowledge base",
        "the operator, at the P6 live gate, with Factory executing the authorized change",
    ),
    (
        "KT_LIVE_ENDPOINT",
        "the live endpoint the publish targets",
        "the operator, at the P6 live gate, with Factory executing the authorized change",
    ),
    (
        "KT_LIVE_PUBLISH_COMMAND",
        "the publish command the live registration records, so no argument list is guessed here",
        "the operator, at the P6 live gate, with Factory executing the authorized change",
    ),
    (
        "KT_LIVE_SOURCE_S3_PREFIX",
        "the live source prefix the bundle is synced to before the publish is requested",
        "the operator, at the P6 live gate, with Factory executing the authorized change",
    ),
)

# The one key prefix the bundle is allowed to sync to. The registered source locator is
# `s3://<bucket>/theorycloud-docs/`, and the knowledge base maps an object key under it to
# `docs/<key>` when the key does not already start with `docs/`; syncing into
# `<prefix>/docs/` makes the key prefix literal, so `docs/index.md` in the bundle becomes
# `s3://<bucket>/theorycloud-docs/docs/index.md` and `docs/index.md` on the other side.
#
# The key prefix is the same literal for both stages: the registered source locator reads
# `theorycloud-docs/` for the module in either knowledge base, and the staging layout under it
# keeps `docs/` literally.
REGISTERED_KEY_PREFIX = "theorycloud-docs/docs/"

# The registered sources bucket is the other half of that address. Its name is the operator's
# and is supplied by the repository variable, so this file carries a SHA-256 digest of the name
# instead of the name: the digest is irreversible, it names no account, and it is what makes
# `aws s3 sync --delete` unable to target a bucket other than the registered one even if the
# stage's source prefix variable is mis-set. The literal key prefix above is pinned the same way
# the digest is: both halves are exact, and a value that matches neither is refused before any
# command runs.
EXPECTED_SOURCES_BUCKET_SHA256 = "1225e0a0d4604de77a0dfa3ecc62d9302c6f69f5a7553dbad89f610e0dcc77b5"

# The live stage's own registered sources bucket, pinned the same way and independently: the
# two knowledge bases are two deployments with two buckets, so neither digest is accepted for the
# other stage. Each digest was computed from the exact bucket name the stage's stack exposes and
# is recorded here as a digest only, for the same reason as the lab one.
EXPECTED_LIVE_SOURCES_BUCKET_SHA256 = "db565f3d4c05e07a88e846890ef80788065566fba0e21e0b136936f1f4e341fd"


def stage_prerequisites(stage: str) -> tuple[tuple[str, str, str], ...]:
    """The prerequisite rows of the stage asked for; the lab rows for anything that is not live."""
    return LIVE_PREREQUISITES if stage == STAGE_LIVE else PREREQUISITES


def stage_bucket_digest(stage: str) -> str:
    """The registered sources bucket digest of the stage asked for.

    Read from the module attribute at call time rather than captured at import, so a control can
    pin a fixture bucket's digest for either stage and the validation it exercises is the code
    this file ships.
    """
    if stage == STAGE_LIVE:
        return EXPECTED_LIVE_SOURCES_BUCKET_SHA256
    return EXPECTED_SOURCES_BUCKET_SHA256


def stage_prefix_variable(stage: str) -> str:
    """The environment variable that carries the source prefix of the stage asked for."""
    return "KT_LIVE_SOURCE_S3_PREFIX" if stage == STAGE_LIVE else "KT_LAB_SOURCE_S3_PREFIX"


def stage_command_variable(stage: str) -> str:
    """The environment variable that carries the publish command of the stage asked for."""
    return "KT_LIVE_PUBLISH_COMMAND" if stage == STAGE_LIVE else "KT_LAB_PUBLISH_COMMAND"


STAGES = (STAGE_LAB, STAGE_LIVE)


def set_output(name: str, value: str) -> None:
    """Publish a step output when running inside a workflow; harmless on a host."""
    path = os.environ.get("GITHUB_OUTPUT")
    if not path:
        return
    with open(path, "a", encoding="utf-8") as handle:
        handle.write(f"{name}={value}\n")


def prerequisites(
    site: Path, bundle: Path, stage: str = STAGE_LAB
) -> list[tuple[str, str, str, bool]]:
    """(variable, meaning, owner, satisfied) for every prerequisite of the stage, in order."""
    rows = []
    for variable, meaning, owner in stage_prerequisites(stage):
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


def validate_prefix(value: str, stage: str = STAGE_LAB) -> str | None:
    """Why a source prefix is not the registered one for this stage, or None when it is.

    The rule is the exact registered layout rather than a pattern, on both halves of the
    address: the bucket is the one sources bucket registered for the stage asked for, pinned
    here by the SHA-256 digest of its name (`EXPECTED_SOURCES_BUCKET_SHA256` for the lab stage,
    `EXPECTED_LIVE_SOURCES_BUCKET_SHA256` for the live stage) so this public repository carries
    no bucket name and no account number, and the key prefix is the literal
    `theorycloud-docs/docs/`. A prefix outside it — another bucket, another stage's bucket,
    another project's directory, a parent prefix, a wildcard — is refused before any command
    runs.

    The stage decides which digest is read and nothing else does: the lab bucket's address is
    refused for `--stage live` and the live bucket's address is refused for `--stage lab`.
    """
    text = value.strip()
    if not text.startswith("s3://"):
        return f"{text!r} is not an s3:// address"
    location = text[len("s3://") :]
    bucket, _, key = location.partition("/")
    if not bucket:
        return f"{text!r} names no bucket"
    if hashlib.sha256(bucket.encode("utf-8")).hexdigest() != stage_bucket_digest(stage):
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


def run_publish(argv: list[str]) -> subprocess.CompletedProcess:
    """Run the recorded publish command, and keep what it printed.

    Same contract as `run` — an explicit argument list, never a shell, never a string — with one
    difference: the command's output is evidence, so it is collected as well as shown. Standard
    error is merged into the one pipe (`stderr=subprocess.STDOUT`) because that is where the
    responses are read from and where a refusal must not be lost to a separate stream, and the
    merged pipe is read line by line to the end before the exit status is taken (`proc.wait()`),
    so a chatty command cannot fill a pipe buffer and deadlock while the parent waits for it.

    Each line is echoed straight to stdout as it arrives, so a reader watching the job still
    sees the command work, and the same text is returned in `stdout` for the caller to check.
    A non-zero exit status is returned to the caller rather than raised: the caller decides what
    a failure means, and this function only reports what happened.
    """
    process = subprocess.Popen(
        argv,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )
    captured: list[str] = []
    stream = process.stdout
    if stream is not None:
        for line in stream:
            captured.append(line)
            sys.stdout.write(line)
            sys.stdout.flush()
        stream.close()
    code = process.wait()
    return subprocess.CompletedProcess(argv, code, "".join(captured), "")


# How far a job's own timestamp may trail the moment this run asked for it before the job is
# read as somebody else's. The two clocks are on different machines — this one and the
# knowledge base's — so a small disagreement is expected, and a debounced job is not small: it
# finished minutes or hours before this run started, which is what the tolerance separates.
CLOCK_SKEW_TOLERANCE = timedelta(seconds=60)


def json_objects(text: str) -> list[dict]:
    """Every JSON object the command printed, one per line; every other line is ignored.

    The recorded command echoes each HTTP response body it reads as one line of JSON and prints
    human progress lines around them, so the responses are picked out by parsing rather than by
    position. A line that is not JSON, or whose JSON is not an object, is not a response.
    """
    objects: list[dict] = []
    for line in text.splitlines():
        candidate = line.strip()
        if not candidate:
            continue
        try:
            parsed = json.loads(candidate)
        except (ValueError, TypeError):
            continue
        if isinstance(parsed, dict):
            objects.append(parsed)
    return objects


def trigger_object(objects: list[dict]) -> dict | None:
    """The trigger response in the command's output, or None when it printed none.

    The two responses are told apart by the field the status response always carries and the
    trigger response never does: `terminal`. The trigger answers with `job_id`, `module` and
    `status`; every status poll answers with `terminal` as a boolean. So the trigger is the
    first object carrying `job_id` and `status` and no `terminal` key — the first one, because a
    command that retried its trigger would print the answer this run actually acted on first
    and anything else later, and a later `enqueued` line must never be read back over an earlier
    refusal.
    """
    for obj in objects:
        if "job_id" in obj and "status" in obj and "terminal" not in obj:
            return obj
    return None


def publish_problem(objects: list[dict], publish_started: datetime) -> str | None:
    """Why the command's output does not prove this run's publish, or None when it does.

    Only one shape of answer proves that the corpus this run just synced was ingested: a
    trigger this run enqueued a job (`status: "enqueued"`), and a terminal status for that same
    job whose own `completed_at` is not older than this run's start. Everything else that prints
    and exits zero is somebody else's publish or no publish at all:

      * `rate_limited` is the debounced trigger: the knowledge base did not accept a job, it
        answered with the id of the module's previous job, which has already completed — so the
        terminal line the command then prints is that older publish's;
      * `deduped` and `in_flight` name a job this run did not enqueue either: a deduped trigger
        returns the in-flight job another request already started, so its completion says
        nothing about whether the corpus that was synced a moment ago is the corpus it read;
      * a terminal status for another job, or one that completed before this run started, is the
        same problem one step later — the job id and the completion time both have to belong to
        this run.

    Each of those is named in the returned sentence, because the operator reading a failed
    publish has to know which one it was.
    """
    trigger = trigger_object(objects)
    if trigger is None:
        return (
            "the publish command printed no trigger response carrying a job_id and a status, "
            "so no job can be tied to this run"
        )

    status = trigger.get("status")
    job = trigger.get("job_id")
    if status != "enqueued":
        if status == "rate_limited":
            return (
                f"the trigger was debounced (status 'rate_limited') and answered with the "
                f"previous job {job!r}: the knowledge base accepted no job for this sync, and "
                "the job that reports completed is an earlier publish's"
            )
        return (
            f"the trigger status is {status!r}, not 'enqueued': only a job this run enqueued "
            f"itself can prove the corpus it just synced was ingested (job {job!r})"
        )

    terminals = [obj for obj in objects if obj.get("terminal") is True]
    if not terminals:
        return (
            "the publish command exited 0 without a terminal status: no status line carried "
            "terminal: true, so no job is reported as finished"
        )

    last = terminals[-1]
    if last.get("status") != "COMPLETED":
        return (
            f"the last terminal status for job {last.get('job_id')!r} is "
            f"{last.get('status')!r}, not 'COMPLETED'"
        )

    finished_job = last.get("job_id")
    if not isinstance(finished_job, str) or not finished_job:
        return "the last terminal status carries no job_id"
    if finished_job != job:
        return (
            f"the completed job_id is {finished_job!r} but this run enqueued {job!r}: the "
            "job that completed is not this publish"
        )

    completed_at = last.get("completed_at")
    if not isinstance(completed_at, str) or not completed_at.strip():
        return (
            "the terminal status carries no completed_at, so the job cannot be dated against "
            "this run"
        )
    try:
        moment = datetime.fromisoformat(completed_at.replace("Z", "+00:00"))
    except ValueError:
        return f"the completed_at {completed_at!r} is not an ISO-8601 timestamp"
    if moment.tzinfo is None:
        return f"the completed_at {completed_at!r} carries no timezone, so it is not a UTC instant"
    if moment.astimezone(timezone.utc) < publish_started - CLOCK_SKEW_TOLERANCE:
        return (
            f"the completed_at {completed_at} is older than this publish started "
            f"({publish_started.strftime('%Y-%m-%dT%H:%M:%SZ')}): the completed job finished "
            "before this run asked, so it is an earlier publish's status, not this one's"
        )
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--stage", required=True, choices=STAGES)
    parser.add_argument("--site", default="_site")
    parser.add_argument("--bundle", default="dist/kt-bundle", help="the staged bundle directory")
    parser.add_argument("--dry-run", action="store_true", help="report the gate, publish nothing")
    args = parser.parse_args(argv)

    if args.stage not in STAGES:
        # The parser refuses an unknown stage before this point and exits 2; this is the same
        # refusal for a caller that reached `main` with a stage it made up.
        print(
            "kt-publish: REFUSED — this publisher has two stages, lab and live, and no other. "
            "Nothing was synced and nothing was published.",
            file=sys.stderr,
        )
        set_output("ready", "false")
        return 2

    stage = args.stage
    site = Path(args.site)
    bundle = Path(args.bundle)
    rows = prerequisites(site, bundle, stage)
    missing = [row for row in rows if not row[3]]

    if missing:
        variable, meaning, owner, _ = missing[0]
        print(f"kt-publish: BLOCKED — {variable}: {meaning} is not registered yet.")
        print(f"  Owner of the next real action: {owner}.")
        print(f"  Nothing was published. The corpus was built; no {stage} publish is claimed.")
        for name, _, _, satisfied in rows:
            print(f"  prerequisite {name}: {'in place' if satisfied else 'missing'}")
        if args.dry_run:
            print("  dry run: no publish was attempted")
        set_output("ready", "false")
        return 3

    prefix_variable = stage_prefix_variable(stage)
    prefix = os.environ[prefix_variable].strip()
    problem = validate_prefix(prefix, stage)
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
            f"registered one for the {stage} stage; nothing was synced and nothing was "
            "published by this dry run"
        )
        set_output("ready", "true")
        return 0

    # `ready=true` is announced here, before the two commands run, because a step that syncs and
    # then publishes has to say what it is attempting while it attempts it. Every path that then
    # fails writes `ready=false` after it, so the last `ready=` line in `GITHUB_OUTPUT` — the one
    # a workflow runner reads — is `true` only for a run that finished, or for a dry run that was
    # ready to.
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
        set_output("ready", "false")
        return completed.returncode or 1
    print("kt-publish: the staged bundle is in the source prefix")

    command = shlex.split(os.environ[stage_command_variable(stage)])
    print(f"kt-publish: running the recorded publish command against the {stage} module")
    # The instant is taken before the command runs: a job whose own completion predates this run
    # cannot be the ingest this run asked for, whatever its id says.
    publish_started = datetime.now(timezone.utc)
    completed = run_publish(command)
    if completed.returncode != 0:
        print(f"kt-publish: FAILED — the publish command exited {completed.returncode}", file=sys.stderr)
        set_output("ready", "false")
        return completed.returncode or 1

    problem = publish_problem(json_objects(completed.stdout or ""), publish_started)
    if problem is not None:
        print(
            f"kt-publish: FAILED — the publish command exited 0 but its own responses do not "
            f"prove this sync was ingested: {problem}. The bundle is in the source prefix and no "
            f"{stage} publish is claimed.",
            file=sys.stderr,
        )
        set_output("ready", "false")
        return 1

    print(f"kt-publish: published to the {stage} module")
    return 0


if __name__ == "__main__":
    sys.exit(main())
