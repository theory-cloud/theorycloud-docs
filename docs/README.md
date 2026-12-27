# How this documentation set is organised

The public documentation of Theory Cloud is built from this repository by a pipeline, and the
pipeline's rules are written down here rather than remembered.

## The scope contract

`docs/_contract.yaml` is the boundary. Every tracked path has exactly one class:

| Class | Present? | Rendered as a page? | Ingested into the corpus? |
| --- | --- | --- | --- |
| `fixed_ingestible` | must exist | yes | yes |
| `sanctioned_optional_ingestible` | when a file matches the pattern | yes | yes |
| `site_scaffolding` | must exist | no — used by the build | no |
| `generated_outputs` | written by the generator | served as a static file | no — it is derived from the corpus |
| `fixed_contract_only` | must exist | no | no |
| `out_of_scope` | may exist | no | no |

`site_scaffolding` is what the build reads and serves without rendering a page of its own: the
page shell in `_layouts/` and the stylesheet, the mark and any client script in `assets/`. A
directory entry covers its whole subtree. A scaffolding entry is never in `out_of_scope`,
because a file the build needs cannot also be a file the build excludes — the scope check fails
when one is named in both.

`out_of_scope` is the only exclusion list anybody edits. `scripts/docs/sync_exclusions.py
--write` copies it into `_config.yml` (`exclude`) and into `scripts/docs/corpus.json`
(`excluded`), and `--check` fails when the three lists differ by even one entry. That is what
"an entry in one is an entry in all" means mechanically.

## The guide and the task-page contract

Reader-facing tasks live under `guide/`, one page per task. Each page carries the front matter
that `docs/task-page-contract.md` states, and `scripts/docs/lint_task_pages.py` checks it. A
page that cannot state its evidence class, its observable result or what it does not prove does
not ship. `guide/_templates/task-page.md` is the page to copy: contract material, never a page
— it sits on a private path and `docs/_contract.yaml` names it contract only and out of scope.
Every page is named in the contract's `fixed_ingestible` list, in the commit that adds it.

`docs/guide-coverage.yaml` is the coverage record: one row per guide task this milestone's
scope enumerates, naming the page that records it, and a `deferred` list for a topic that is
deliberately not published. `scripts/docs/check_guide_coverage.py` fails the build when a row
names no page, when a page has no row, when a topic or a page is recorded twice, or when a
page a row names is missing from the contract's ingestible set — so coverage is a property of
two files rather than a sentence in a review.

## The changes page

`changes.md` is served at `/changes/` and is where a dated public change and a known limitation
are written down: each entry carries the date it took effect and the label the changed statement
carries today, and each limitation is named rather than left to be noticed by its absence. It
announces no release and no date for one — where a task stands is stated on the guide page that
documents it. The page is linked from the site navigation, from the homepage and from the
navigation every guide page carries, and it is named in `fixed_ingestible` like any other page a
reader can open.

## Claims and their labels

A capability statement a reader can find on a page sits inside a claim region and carries a
maturity label with its date and an evidence class:

```html
<p class="claim" data-claim="home-cost-availability">
  <span class="badge" data-label="unavailable" data-label-date="2026-12-21">Unavailable · 2026-12-21</span>
  <span class="badge" data-evidence="discovery">Read, not tested here</span>
  Cost: unknown. …
</p>
```

A badge carries its class in the `data-evidence` attribute the lint reads, and its words are
written for the reader: `Checked locally` for `local` — we built it and checked it here on the
date the label carries — and `Read, not tested here` for `discovery` — it comes from what we
have read, and we have not been able to test it here. The internal class names are the
inventory's, not the page's: a reader reads what we checked and how we know, not a taxonomy.

The five labels are `live-self-service`, `assisted`, `limited`, `lab-only` and `unavailable`;
the four evidence classes are the same as everywhere else in this repository. `docs/claims.yaml`
records every claim with the label, the class and the date it carries, and
`scripts/docs/lint_claims.py` fails the build when a page carries a claim the file does not
record, when the page's label, class or date differs from the recorded one, when a capability
statement appears outside a labelled region, or — while the operator's dated claim inventory is
not accepted — when a statement about host support, cost, availability or a support path carries
any label other than `unavailable`. The lint also reads each claim region's own text against a
pattern set per restricted shape and fails the build when the text matches a shape the claim
does not declare, or when a claim labelled `unavailable` asserts one in its own words; the
patterns and the reach of each of them are stated in `scripts/docs/lint_claims.py`. Text inside
a `<pre>` block is page voice and is scanned like any other text — the worksheet's arithmetic
panel is the page's own statement about its own numbers, not a quotation. The one exempt
quotation on the site is the operator-authored Aspiring Ethos on `/ethos/`, marked
`data-quoted` and identified by the id `ethos-canonical` on that page; a block marked
`data-quoted` with any other id, or with that id on any other page, fails the check and its
text is scanned, because a new exemption is a review question.

## The generated outputs

`llms.txt`, `llms-full.txt`, `search.json` and `faq.json` are written by
`scripts/docs/generate.py` from the contract's ingestible set. They are committed, so a reader
can fetch them, and the build fails when the committed bytes do not match what the generator
produces from the current sources. Nobody edits them by hand.

## What is public

Everything in this repository is public and permanent. `docs/forbidden-content-policy.md`
describes what must never reach an artifact, and `scripts/docs/scan_forbidden.py` reads the
built site, the ingestible corpus and the whole tracked tree for it.

## The freshness manifests

`docs/freshness/` holds the docs-side manifests of the application surfaces this
documentation describes, derived from named pinned heads by a documented command. What they
are, how they are extracted and how they are compared at release time is in
`docs/freshness/README.md`.

## Presentation and accessibility

`scripts/docs/check_a11y.py` reads every built page and the stylesheet: language, title, one
first-level heading, no skipped level, an uncapped viewport, a skip link to the main landmark,
alternative text, captions and scoped headers, labelled controls, named links and landmarks, no
disabled control and no positive tabindex — and, in the stylesheet, every text colour paired
with its background at or above 4.5:1 and no width wider than 320 CSS px. What that proves and
what it cannot is in `docs/a11y/README.md`; the manual journeys a person runs are in
`docs/a11y/at-journeys.md`.

## The governance pack

`gov-infra/` holds the repository rubric, the control matrix and the evidence the checks
produce. Its own README states what it proves and what it does not.
