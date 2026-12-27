# Old links under theorycloud.ai, and where each one goes

`theorycloud.ai` serves somebody else's documentation today, and the new documentation will be
served at that address one day. A bookmark, a search result or a link in a chat thread that
points at the old address has to land somewhere that makes sense. This directory is the record
of what those links are and where each one goes.

## What was read, and how

One pass, on 2026-12-21, from one host, with public DNS and public HTTP reads only:

| What was read | What it showed |
| --- | --- |
| DNS for `theorycloud.ai` and `www.theorycloud.ai` | both resolve to the same eight addresses, four IPv4 and four IPv6 |
| `HEAD https://theorycloud.ai/` | `301` to `https://www.theorycloud.ai/`, served by GitHub.com |
| `GET https://www.theorycloud.ai/` | `200`, title `Welcome · TheoryMCP` |
| `GET https://www.theorycloud.ai/robots.txt` | points at the sitemap |
| `GET https://www.theorycloud.ai/sitemap.xml` | `200`, twenty URLs |
| each of those twenty URLs | `200`, and the anchors each one links to |

No account was used, no repository was read, no DNS record and no repository setting was
changed, and nothing was published anywhere.

## The map

`inventory.json` is the machine-readable map; this table is the same thing in prose. Twenty-one
of the twenty-two entries are an old page or anchor with **no successor page yet**, and each
names the owner of the next step.

| Old link | Observed | New target | Owner of the next step |
| --- | --- | --- | --- |
| `/` | `200` | `/` — the new homepage | operator (the cutover) |
| `/how-it-works/` | `200` | none yet | `theorycloud-docs` (the guide's pages); operator (the cutover) |
| `/how-it-works/#always-ground-first` | `200` | none yet | `theorycloud-docs`; operator |
| `/getting-started/` | `200` | none yet | `theorycloud-docs`; operator |
| `/connect/`, `/connect/mcp-remote-bridge/` | `200` | none yet | `theorycloud-docs`; operator |
| `/use/agents/`, `/use/knowledge/`, `/use/mailbox/`, `/use/memory/` | `200` | none yet | `theorycloud-docs`; operator |
| `/author/`, `/author/compose/`, `/author/publish/`, `/author/replicate/` | `200` | none yet | `theorycloud-docs`; operator |
| `/integrate/`, `/integrate/materialize/`, `/integrate/verify-and-sync/` | `200` | none yet | `theorycloud-docs`; operator |
| `/reference/glossary/`, `/reference/prompts/`, `/reference/routes/`, `/reference/tools/` | `200` | none yet | `theorycloud-docs`; operator |
| `/reference/tools/#adl-v2-placeholders` | `200` | none yet | `theorycloud-docs`; operator |

The old pages describe the agent platform's machinery. The new documentation starts at the
entrance — an example, a developer route, the Ethos — and its guide pages are a later stage.
So the honest map for this stage is one root that stays where it is and twenty-one links that
say "no successor yet", rather than twenty redirects into pages that do not exist.

An anchor cannot outlive the page it sits on: a fragment link to a page with no successor has
no successor either, and it is listed separately so that a later stage can find it.

## The check

`python3 scripts/docs/check_old_links.py` runs against the built site — a local build or a CI
artifact, never a public address — and fails when

- a mapped target does not resolve in the built site;
- a mapped entry carries an anchor the built target does not have;
- an entry has no observed status, or has no successor and no owner named;
- an `old` path appears twice;
- no entry maps to anything, so the test would pass without testing anything.

It fetches nothing: the observations were made once and recorded with their date, and the check
reads only files in this repository.

## What this does not establish

- **Search terms and deployed prompts are not observable.** What a person typed to arrive, and
  the prompt text other systems carry, cannot be seen from a public read, so they are not
  inventoried.
- **The apex origin repository is not visible** to the account that made these reads. The list
  comes from the site's own sitemap and pages, so a page the site neither links nor lists would
  be missed.
- **"No stranded links at cutover" is not claimed here.** It is a claim about the cutover, and
  it belongs to the operator as a later-stage proof. Nothing in this directory changes a DNS
  record, a repository setting or serving configuration.
