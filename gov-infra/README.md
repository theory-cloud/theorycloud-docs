# theorycloud-docs governance pack

This directory is the repository-local governance pack for `theory-cloud/theorycloud-docs`. It
is the pack the `software_repo_gov_infra` profile names: gov-infra is CI-core, repo-local and
never retired. It governs the **repository process** — what this repository checks before it
publishes a page — and it says nothing about a customer workload, a deployment or a live
capability.

## Files

| File | What it holds |
| --- | --- |
| `pack.json` | The pack manifest: which artifacts belong to the pack and where they live. |
| `AGENTS.md` | The rules for anyone, agent or human, working inside `gov-infra/`. |
| `planning/gov-rubric.md` | The rubric: control statuses, gate policy, exit codes. |
| `planning/controls-matrix.md` | Each control: requirement, command, evidence field, status vocabulary. |
| `planning/threat-model.md` | What the pack defends and where the boundary is. |
| `planning/evidence-plan.md` | The evidence model: the record, the tree binding, staleness, the stated gaps. |
| `verifiers/gov-verify-rubric.sh` | The verifier. Runs the repository's own commands and writes the report. |
| `evidence/gov-rubric-report.json` | The generated `gov_rubric_report.v1` report: one entry per control. |
| `evidence/record/rubric/default.json` | The committed record: the tree digest the run was taken at, and the digests of what it wrote. |
| `evidence/record/local/*.log` | The per-control logs the record digests. |

The tooling that produces and verifies the record lives in `scripts/evidence/`, outside the pack,
because it is repository tooling rather than pack content:

| Command | What it does |
| --- | --- |
| `python3 scripts/evidence/evidence_record.py collect --gate rubric --profile default` | Runs the verifier on the producing host and writes the report, the logs and the record. |
| `python3 scripts/evidence/evidence_record.py verify --gate rubric --profile default` | Recomputes the tree digest and re-checks every log digest the report carries. Runs nothing. |
| `python3 scripts/evidence/control_log.py trim <path>` | Writes a control log ending in exactly one newline and prints its digest. |

## The one rule

**The record binds the tree.** A gate runs on the producing host against a clean tree, and the
record it writes is committed. Continuous integration recomputes the digest of the candidate
tree and compares it with the record. A pull request whose tree does not match its record fails,
and the failure names the exact command that produces a matching record. Continuous integration
also runs the verifier itself, so the checks are re-run on the exact head rather than trusted.

Two consequences are intentional:

- a change to a page, a script, a workflow, the verifier or the pack documentation stales the
  record and forces a new one; the record binds the tree, it does not describe it;
- writing inside `gov-infra/evidence/` does not stale the record it just wrote.

Materialized host projections (`.agents/`, `.claude/`, `.codex/`, `.theorymcp/`, `.vibe/`,
`.mcp.json`, `GEMINI.md`) are ignored at the repository root and are never part of the input
surface, so re-materializing cannot change a digest.

## What this pack does not prove

- It does not prove a deployment, a lab run, a live publish or a customer workload.
- It does not prove that a page is *right*: the scan reads for classes of restricted material
  and the rubric runs the repository's checks; neither reads for a claim that outruns its
  evidence.
- A `partial` report is not a pass. A control blocked on a missing toolchain selector — the
  pinned Ruby on a host that does not have it, or the built site on a host that has not built
  one — is recorded as blocked with the probe that failed, and stays part of the record.
