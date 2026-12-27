# The theorycloud-docs rubric

The rubric is the list of commands this repository runs to prove what it claims about itself.
`gov-infra/verifiers/gov-verify-rubric.sh` runs them and records what they did; it does not
summarise, weight or reinterpret them.

## Control statuses

| Status | What it means |
| --- | --- |
| `observed` | The control ran on this host and its command exited 0. |
| `failed` | The control ran on this host and its command exited non-zero. |
| `blocked` | The control could not run: a required toolchain selector is absent. The probe that failed is recorded in the control's `note`. |

A control is never `skipped`. There is no fourth status for "we decided not to".

## Gate policy

The gate is `rubric`, profile `default`. Its scope is the whole tracked tree minus
`gov-infra/evidence/` and the materialized host surfaces:

- a change to a page, a script, a workflow, the verifier or the pack documentation stales the
  record and forces a new one;
- writing the report, the logs and the record inside `gov-infra/evidence/` does not stale the
  record it just wrote.

The evidence directory is the only place the verifier writes.

## Exit codes

| Code | Overall status | Meaning |
| --- | --- | --- |
| 0 | `green` | Every control ran on this host and passed. |
| 3 | `partial` | Nothing failed, and at least one control is blocked. |
| 1 | `red` | At least one control ran and failed. |

The report is written at all three exit codes, because a run that leaves no report leaves no
evidence of why it was red.

## What the rubric does not decide

A green report says the repository's own checks passed on this host at this tree. It does not
say a page is accurate, that a capability is available, or that anything was deployed. Evidence
classes stay distinct, and a passing control is not a live result.
