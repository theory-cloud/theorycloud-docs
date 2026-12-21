# Evidence plan

## The three artifacts

1. **The report** — `gov-infra/evidence/gov-rubric-report.json`, schema `gov_rubric_report.v1`.
   One entry per control: its command, its status, its exit code, its duration, the log it
   wrote and the digest of that log. Written by the verifier at every exit code.
2. **The logs** — `gov-infra/evidence/record/local/rubric-<control>-<run>.log`, the command's
   own output, written so the file ends in exactly one newline.
3. **The record** — `gov-infra/evidence/record/rubric/default.json`, schema
   `gov_evidence_record.v1`. It carries the digest of the tracked tree the run was taken at,
   the digest of the report, and the digest of every control log.

## How the record binds the tree

`treeDigest` is a SHA-256 over the sorted list of `path\0sha256(content)\n` for every tracked
file, minus `gov-infra/evidence/` and minus the materialized host surfaces. It is a digest of
the content of the committed tree, so it is the same on the producing host and in continuous
integration, and it does not move when a build tool writes an untracked file such as a gem
lockfile.

`python3 scripts/evidence/evidence_record.py verify --gate rubric --profile default`
recomputes it and re-checks the report digest and every control-log digest. When they differ,
the command prints the exact command that produces a matching record and exits 1.

## Staleness

The record is stale the moment any digested file changes, and that is intended: the record
binds the tree, it does not describe it. The remedy is always the same two steps — re-collect
on the producing host, commit the report, the logs and the record with the change.

A blocked control does not stale the record; it is part of it. The record keeps a run that is
`partial` honest, which is more useful than a record that only exists when everything is
available.

## What continuous integration does with it

1. Recomputes the tree digest and compares it with the record (`verify`).
2. Runs the verifier itself on the exact head, so the controls are re-run and the report a
   reviewer reads is the one that ran on the candidate tree.
3. Uploads the report and the logs as a run artifact. It does not commit them: the committed
   record is the producing host's, and a CI-written record would claim a binding nobody made.

## Stated gaps

- **The record is not a signature.** It binds content the same host and CI both compute; it
  does not prove who produced it. Provenance comes from the signed commit that carries it.
- **A control blocked on a selector stays blocked until the selector exists.** On the
  steward's host the pinned Ruby is not available to this repository's toolchain selection, so
  `BLD-01`, `LNK-01` and `SEC-02` are `blocked` locally and `observed` in continuous
  integration, where the build job has the pinned Ruby. The report says which is which.
- **The install manifest is unpopulated in this stage**, so per-entry checksum verification of
  the materialized surfaces is not available. `GOV-01` reads the manifest and reports that
  state rather than implying a verification it did not do.
- **CI does not read another repository.** The freshness manifests are verified against the
  repository, commit and digests they record, and the comparison runs on committed fixtures.
  Refreshing a manifest is a host step with a local checkout, documented in
  `docs/freshness/README.md`.
