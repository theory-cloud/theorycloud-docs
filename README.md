# Theory Cloud documentation

The public documentation and public presence of Theory Cloud: what the platform offers, what a
reader can do next, what changed, and what remains unproven.

This repository is being built in stages. It carries the *pipeline* — the build, the guide
contract, the machine-readable outputs, the forbidden-content scan and the freshness manifests —
and the first reader-facing pages: the homepage, the Framecheck worksheet, the developer
diagnostic and the Ethos. A page appears
here only once it passes every check the pipeline runs, and every capability statement a page makes carries a maturity label, a date and an
evidence class. The guide's task pages land in a later stage.

## What is in the repository

| Path | What it holds |
| --- | --- |
| `index.md`, `worksheet.md`, `developers.md`, `ethos.md` | Reader-facing pages: the homepage, the Framecheck worksheet, the developer diagnostic and the Ethos. |
| `docs/ethos/` | The vendored copy of the operator-authored Ethos, its fidelity check and the local sync command. |
| `docs/old-links/` | The old theorycloud.ai deep links, read once from public DNS and HTTP, and where each one goes. |
| `docs/claims.yaml` | Every capability statement the pages make, with its maturity label, its evidence class and its date. |
| `docs/a11y/` | What the presentation check proves about the built pages and the stylesheet, and the scripted assistive-technology journeys a person runs. |
| `_layouts/`, `_plugins/`, `assets/` | The page shell, the one build-time renderer (the Ethos article, from the vendored copy), the stylesheet and the mark — site scaffolding, never a page of their own. |
| `docs/_contract.yaml` | The scope contract: what is ingestible, what is contract only, what is out of scope. |
| `docs/task-page-contract.md` | The fields a guide page must carry, and what each one is for. |
| `docs/forbidden-content-policy.md` | The classes of material that must never reach a public artifact. |
| `docs/freshness/` | Docs-side surface manifests, their pinned sources, and the release-time comparison. |
| `docs/README.md` | How the documentation set is organised. |
| `llms.txt`, `llms-full.txt`, `search.json`, `faq.json` | Generated from the contract's ingestible set; never edited by hand. |
| `scripts/docs/` | The checks the pipeline runs. |
| `gov-infra/` | The repository governance pack: rubric, control matrix, evidence. |

## Posture

GitHub Pages is enabled from `main` by the operator and deploys only from a push to `main`
with `PAGES_DEPLOY_ENABLED` set. The published site serves on the custom domain
`www.theorycloud.ai`, with `theorycloud.ai` redirecting to it. Knowledge-base publication
is gated separately by the live publisher variables and also runs only from a push to
`main`. A local preview is still a local build or a CI artifact.

## Contributing

Change arrives as a pull request against `staging` that names the check it satisfies, and it
merges only after the required checks are green on the exact head commit. The repository
instructions — branch and profile contract, write scope, deploy posture, validation commands —
are in [`AGENTS.md`](AGENTS.md).
