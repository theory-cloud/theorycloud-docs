#!/usr/bin/env bash
# Purpose: run theorycloud-docs' repository rubric and write its report.
#
# Every control in gov-infra/planning/controls-matrix.md names a command this repository
# already runs for its own sake. This verifier runs those commands and records what they did:
# the real exit code, the duration and the log. It does not summarise, weight or reinterpret
# them.
#
# Each control log is the command's own output, written through scripts/evidence/control_log.py
# so it ends with exactly one newline, and the digest recorded for the log is the digest of the
# file as written.
#
# A control whose required tool is absent is recorded `blocked` with the probe that failed. It
# is never skipped silently, never recorded as observed and never simulated. `ruby` means the
# Ruby at the pinned version: a host Ruby of another version is not the pinned one, and the
# probe says so rather than running it.
#
# Exit codes:
#   0  green   — every control ran on this host and passed
#   3  partial — nothing failed, at least one control is blocked
#   1  red     — at least one control ran and failed
#
# The report is written to gov-infra/evidence/gov-rubric-report.json, schema
# gov_rubric_report.v1, whether the run is green, partial or red.
#
# Usage: gov-infra/verifiers/gov-verify-rubric.sh [--list]
set -uo pipefail

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
repo_root="$(cd "${script_dir}/../.." && pwd)"
cd "${repo_root}"

gate_id="rubric"
profile="default"
report_relative="gov-infra/evidence/gov-rubric-report.json"
log_directory_relative="gov-infra/evidence/record/local"
pinned_ruby="3.3.12"

# id | required tool | command | title
#
# One control per check the pipeline runs. The three that need a built site or the pinned Ruby
# are blocked on a host that has neither, and are observed in continuous integration.
controls=(
  "BLD-01|ruby|bundle exec jekyll build|The site builds with the pinned Jekyll"
  "LNK-01|built|python3 scripts/docs/check_links.py _site|Every internal link and root path in the built site resolves"
  "CON-01|python|python3 scripts/docs/check_contract_scope.py|Every tracked path has exactly one class in the scope contract"
  "CON-02|python|python3 scripts/docs/sync_exclusions.py --check|The three exclusion lists carry the same entries"
  "CON-03|python|python3 scripts/docs/check_workflow_posture.py|No Pages deploy path outside main, and one guarded publish job per stage with no live token outside it"
  "SEC-01|python|python3 scripts/docs/scan_forbidden.py --tree --corpus|No deny class in the public tree or the ingestible corpus"
  "SEC-02|built|python3 scripts/docs/scan_forbidden.py --built|No deny class in the built site"
  "GEN-01|python|python3 scripts/docs/generate.py --check|The committed machine-readable outputs match their sources"
  "FRS-01|python|python3 scripts/docs/verify_manifests.py|The freshness manifests match their recorded sources and digests"
  "FRS-02|python|python3 scripts/docs/compare_freshness.py --fixtures tests/freshness/fixtures --expect-change|The release-time comparison catches a real two-head surface change"
  "QUA-01|python|python3 -m unittest discover -s tests -t .|Every control holds, including its negative cases"
  "QUA-02|python|python3 scripts/docs/lint_task_pages.py .|Every guide page meets the task-page contract"
  "GOV-01|python|python3 scripts/docs/check_install_markers.py|The materialized steward agrees with its install markers and git ignores it"
)

if [[ "${1:-}" == "--list" ]]; then
  for control in "${controls[@]}"; do
    IFS='|' read -r id needs command title <<<"${control}"
    printf '%-8s %-8s %s\n' "${id}" "${needs}" "${command}"
  done
  exit 0
fi

if [[ $# -gt 0 ]]; then
  echo "rubric: FAIL (unknown argument: $1)" >&2
  exit 1
fi

mkdir -p "${log_directory_relative}"

run_id="$(date -u +%Y%m%dT%H%M%SZ)-$$"
results="$(mktemp)"
trap 'rm -f "${results}"' EXIT

python_probe() {
  if ! command -v python3 >/dev/null 2>&1; then
    echo "python3 is not on PATH"
    return 1
  fi
  return 0
}

ruby_probe() {
  if ! command -v ruby >/dev/null 2>&1; then
    echo "ruby is not on PATH"
    return 1
  fi
  local actual
  actual="$(ruby -e 'print RUBY_VERSION' 2>/dev/null)"
  if [[ "${actual}" != "${pinned_ruby}" ]]; then
    echo "ruby ${actual} on PATH is not the pinned ${pinned_ruby}: select the pinned Ruby in the toolchain, or build in continuous integration"
    return 1
  fi
  if ! command -v bundle >/dev/null 2>&1; then
    echo "bundle is not on PATH"
    return 1
  fi
  return 0
}

built_probe() {
  if [[ ! -d _site ]]; then
    echo "the built site _site is absent: run bundle exec jekyll build first (in continuous integration the build job does)"
    return 1
  fi
  return 0
}

observed=0
failed=0
blocked=0

echo "rubric: gate ${gate_id}, profile ${profile}, run ${run_id}"

for control in "${controls[@]}"; do
  IFS='|' read -r id needs command title <<<"${control}"
  note=""
  case "${needs}" in
    python) note="$(python_probe)" ;;
    ruby) note="$(ruby_probe)" ;;
    built) note="$(built_probe)" ;;
  esac

  if [[ -n "${note}" ]]; then
    blocked=$((blocked + 1))
    printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' \
      "${id}" "${needs}" "${title}" "${command}" "blocked" "" "" "" "${note}" "" >>"${results}"
    echo "rubric: ${id} blocked (${note})"
    continue
  fi

  log_relative="${log_directory_relative}/${gate_id}-${id}-${run_id}.log"
  started_at="$(python3 -c 'import time; print(time.time())')"
  bash -c "${command}" >"${log_relative}" 2>&1
  exit_code=$?
  finished_at="$(python3 -c 'import time; print(time.time())')"
  duration="$(python3 -c "print(round(${finished_at} - ${started_at}, 3))")"

  if [[ ${exit_code} -eq 0 ]]; then
    observed=$((observed + 1))
    status="observed"
  else
    failed=$((failed + 1))
    status="failed"
  fi

  if ! log_digest="$(python3 scripts/evidence/control_log.py trim "${log_relative}")"; then
    echo "rubric: FAIL (the control log ${log_relative} could not be written and digested)" >&2
    exit 1
  fi
  if [[ -z "${log_digest}" ]]; then
    echo "rubric: FAIL (the control log ${log_relative} produced no digest)" >&2
    exit 1
  fi

  printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' \
    "${id}" "${needs}" "${title}" "${command}" "${status}" "${exit_code}" "${duration}" "${log_relative}" "" "${log_digest}" >>"${results}"
  echo "rubric: ${id} ${status} (exit ${exit_code}, ${duration}s, log ${log_relative})"
done

python3 - "${results}" "${report_relative}" "${profile}" "${gate_id}" "${run_id}" "${observed}" "${failed}" "${blocked}" <<'PY'
import json
import os
import platform
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

(
    results_path,
    report_relative,
    profile,
    gate_id,
    run_id,
    observed,
    failed,
    blocked,
) = sys.argv[1:9]

root = Path.cwd()


def run(argv):
    """Run a probe, tolerating a program that is not installed."""
    try:
        return subprocess.run(argv, capture_output=True, text=True, check=False)
    except OSError:
        return None


def git(*args):
    completed = run(["git", *args])
    return completed.stdout.strip() if completed is not None and completed.returncode == 0 else ""


def probe(argv):
    completed = run(argv)
    if completed is None or completed.returncode != 0:
        return ""
    return completed.stdout.strip()


def dirty_paths():
    """Uncommitted paths on the tracked input surface, minus the evidence directory."""
    completed = run(["git", "status", "--porcelain=v1", "--untracked-files=all"])
    if completed is None or completed.returncode != 0:
        return []
    paths = []
    for line in completed.stdout.split("\n"):
        if not line:
            continue
        path = line[3:]
        if " -> " in path:
            path = path.split(" -> ", 1)[1]
        if path.startswith("gov-infra/evidence/"):
            continue
        paths.append(path)
    return paths


controls = []
for line in Path(results_path).read_text(encoding="utf-8").splitlines():
    if not line.strip():
        continue
    fields = line.split("\t")
    if len(fields) != 10:
        raise SystemExit(f"rubric: FAIL (malformed control row: {line!r})")
    control_id, needs, title, command, status, exit_code, duration, log_ref, note, log_digest = fields
    controls.append(
        {
            "id": control_id,
            "title": title,
            "needs": needs,
            "command": command,
            "status": status,
            "exitCode": None if exit_code == "" else int(exit_code),
            "durationSeconds": None if duration == "" else float(duration),
            "logRef": log_ref or None,
            "logDigest": log_digest or None,
            "note": note or None,
        }
    )

counts = {"observed": 0, "failed": 0, "blocked": 0, "unknown": 0}
for control in controls:
    counts[control["status"]] = counts.get(control["status"], 0) + 1

failed_count = int(failed)
blocked_count = int(blocked)
if failed_count:
    overall = "red"
elif blocked_count:
    overall = "partial"
else:
    overall = "green"

report = {
    "schema": "gov_rubric_report.v1",
    "rubricId": "theorycloud-docs-gov-rubric",
    "rubricVersion": "1",
    "repository": "theory-cloud/theorycloud-docs",
    "gate": gate_id,
    "profile": profile,
    "runId": run_id,
    "generatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    "generatedBy": "gov-infra/verifiers/gov-verify-rubric.sh",
    "head": {
        "branch": git("rev-parse", "--abbrev-ref", "HEAD"),
        "sha": git("rev-parse", "HEAD"),
        "dirty": bool(dirty_paths()),
        "dirtyPaths": dirty_paths()[:10],
    },
    "host": {
        "os": "darwin" if sys.platform == "darwin" else "linux" if sys.platform.startswith("linux") else sys.platform,
        "arch": platform.machine(),
        "python": f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
        "ruby": probe(["ruby", "--version"]),
    },
    "overallStatus": overall,
    "summary": {
        "controls": len(controls),
        "observed": counts["observed"],
        "failed": counts["failed"],
        "blocked": counts["blocked"],
        "unknown": counts["unknown"],
    },
    "controls": controls,
    "nonClaims": [
        "This report evidences the repository process on this host at the recorded tree. It is not a lab, deployment or live claim, and it says nothing about a customer workload.",
        "A partial report is not a pass: a control blocked on a missing toolchain selector is recorded as blocked, with the probe that failed.",
        "The scan is the floor under the publication boundary, not the ceiling: it reads text, and it does not judge whether a sentence that names no restricted thing is still an operational procedure a customer should not be handed.",
    ],
}

target = root / report_relative
target.parent.mkdir(parents=True, exist_ok=True)
handle = tempfile.NamedTemporaryFile(dir=str(target.parent), prefix=".tmp-", delete=False)
try:
    handle.write((json.dumps(report, indent=2, sort_keys=True) + "\n").encode("utf-8"))
    handle.flush()
    os.fsync(handle.fileno())
finally:
    handle.close()
os.replace(handle.name, target)

print(
    f"rubric: overall {overall} "
    f"({counts['observed']} observed, {counts['failed']} failed, {counts['blocked']} blocked) "
    f"-> {report_relative}"
)
PY
assembly=$?

if [[ ${assembly} -ne 0 ]]; then
  echo "rubric: FAIL (the report could not be assembled)" >&2
  exit 1
fi

if [[ ${failed} -gt 0 ]]; then
  exit 1
fi
if [[ ${blocked} -gt 0 ]]; then
  exit 3
fi
exit 0
