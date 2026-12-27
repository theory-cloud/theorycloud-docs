# Threat model

This repository is public, and everything in it is copied. The threat is not an attacker
breaking in; it is something true that should not be public reaching a public artifact, once.

## The two trust zones

**Zone A — the repository tree.** Tracked files, public the moment they are pushed. Nothing
here is private, and nothing here can be made private again. The tree is the widest zone and the
one every other zone is built from.

**Zone B — the artifacts built from it.** The built site, the ingestible corpus and the
generated machine-readable outputs. They are wider than the tree in the only way that matters:
a reader or a machine reads them without ever seeing the repository, and a cache keeps a copy
after the source is corrected.

There is no zone C. This repository holds no credential that reaches a production system, no
account data and no privileged configuration — and the point of the pack is to keep it that
way, because a public repository is the wrong place to find out that it is not.

## What the pack defends

| Threat | Control | Why the control is the right shape |
| --- | --- | --- |
| A restricted item is published in a page, a corpus document or a tracked file. | `SEC-01`, `SEC-02` | The scan reads all three scopes against one rule set and honours no exclusion list, so hiding the item behind an exclusion does not help. |
| The site serves something the contract never allowed. | `CON-01`, `CON-02` | Every tracked path has exactly one class, and the three exclusion lists are mechanically the same list. |
| A workflow becomes a deploy or a publish path nobody decided on. | `CON-03` | The posture is checked as a claim about the workflow text, with a negative case for each guard. |
| A generated output and its source drift apart, so the corpus says one thing and the page says another. | `GEN-01` | The outputs are deterministic; the build fails when the committed bytes do not match their sources. |
| A page describes a surface that has since moved. | `FRS-01`, `FRS-02` | The manifests are bound to the commit they were extracted at, and the release-time comparison demands a recorded decision. |
| A materialized host surface — which holds the steward's own instructions — is committed by accident. | `GOV-01` | The materialized paths are ignored, and a force-add is refused rather than tolerated. |
| Evidence is asserted without a check behind it. | `QUA-01` | Every control carries a negative case; a control that only ever passes is not accepted. |

## What the pack does not defend

- **A sentence that names no restricted thing and still should not be public.** A procedure
  written for staff, in ordinary words, with no marker and no address, passes the scan. The
  reviewer is the control for that, and the pack says so rather than implying otherwise.
- **A claim that outruns its evidence.** The rubric runs checks; it does not read a claim
  against the claim inventory.
- **Anything after publication.** A cached copy is not recallable. The scan runs before the
  bytes are public because afterwards there is no fix, only a report.
- **The contents of an image or another binary.** The scan reads text.
