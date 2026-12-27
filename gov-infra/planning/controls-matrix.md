# Control matrix

One row per control. The `command` column is what the verifier runs; the `evidence` column is
the field of `gov-infra/evidence/gov-rubric-report.json` that records the result for that
control id.

| Id | Requirement | Command | Evidence | Blocked when |
| --- | --- | --- | --- | --- |
| `BLD-01` | The site builds with the pinned Jekyll, so a page that breaks the build never reaches a reader. | `bundle exec jekyll build` | `controls[id=BLD-01]` | The Ruby on PATH is not the pinned 3.3.12, or `bundle` is absent. |
| `LNK-01` | Every internal link and root path in the built site resolves, and no reference climbs out of the site root. | `python3 scripts/docs/check_links.py _site` | `controls[id=LNK-01]` | The built site `_site` is absent. |
| `CON-01` | Every tracked path has exactly one class in the scope contract. | `python3 scripts/docs/check_contract_scope.py` | `controls[id=CON-01]` | — |
| `CON-02` | The contract's `out_of_scope`, the site builder's `exclude` and the corpus collector's list carry the same entries. | `python3 scripts/docs/sync_exclusions.py --check` | `controls[id=CON-02]` | — |
| `CON-03` | No Pages deploy path exists for a ref other than `main`, no workflow enables Pages, and the knowledge-service publisher runs one stage per job: the `lab` stage from `premain` on `KT_LAB_*` variables, the `live` stage from a push to `main` on `KT_LIVE_*` variables, with no publish on a pull request, no live token outside the live job and no cancellation in progress. | `python3 scripts/docs/check_workflow_posture.py` | `controls[id=CON-03]` | — |
| `SEC-01` | No deny class appears in the public tree or in the ingestible corpus, including behind an exclusion list. | `python3 scripts/docs/scan_forbidden.py --tree --corpus` | `controls[id=SEC-01]` | — |
| `SEC-02` | No deny class appears in the built site. | `python3 scripts/docs/scan_forbidden.py --built` | `controls[id=SEC-02]` | The built site `_site` is absent. |
| `GEN-01` | The committed machine-readable outputs match what the generator produces from the current corpus. | `python3 scripts/docs/generate.py --check` | `controls[id=GEN-01]` | — |
| `FRS-01` | Every freshness manifest matches the repository, commit and digests recorded for its surface. | `python3 scripts/docs/verify_manifests.py` | `controls[id=FRS-01]` | — |
| `FRS-02` | The release-time comparison catches a real surface change between two pinned heads. | `python3 scripts/docs/compare_freshness.py --fixtures tests/freshness/fixtures --expect-change` | `controls[id=FRS-02]` | — |
| `QUA-01` | The control suite passes, including every negative case. | `python3 -m unittest discover -s tests -t .` | `controls[id=QUA-01]` | — |
| `QUA-02` | Every guide page meets the task-page contract. | `python3 scripts/docs/lint_task_pages.py .` | `controls[id=QUA-02]` | — |
| `GOV-01` | No materialized host surface is tracked, every one is ignored by git, and the install markers agree with the profile this repository carries. | `python3 scripts/docs/check_install_markers.py` | `controls[id=GOV-01]` | — |

## The negative case behind each control

A control that only ever passes is a comment. Every check above carries a negative case in
`tests/`:

| Control | Negative case |
| --- | --- |
| `CON-03` | Removing the `main` guard, adding a second deploy path, enabling Pages, pushing to a branch that is not a publish ref, removing a stage's ref guard or its push-event guard, guarding a stage's job to the other stage's ref, naming a live token outside the live job, giving a lab job a live variable or a live job a lab variable, taking a live variable from a literal, un-gating a publish step, cancelling a publish in progress, triggering the publisher on a pull request. |
| `SEC-01`, `SEC-02` | One planted fixture per deny class, in each of the three scopes, plus one planted behind an excluded path. |
| `GEN-01` | Changing a source document without regenerating. |
| `FRS-01` | Tampering with a manifest, and removing one. |
| `FRS-02` | The real two-head pair, plus a run on identical heads that must report no change. |
| `QUA-02` | A page missing a field, an unknown evidence class, an expired review date, two actions in a step, a disabled control, a task id that does not match the file name. |
| `GOV-01` | A tracked materialized surface, and a marker with another profile. |
| `LNK-01` | A broken reference, a directory without an index page, a reference that climbs out of the site root. |
| `CON-01` | An unclassified path, and an entry named in the contract that is not there. |
