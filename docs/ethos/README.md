# The Aspiring Ethos — the vendored copy and how it is kept honest

The Aspiring Ethos is Theory Cloud's foundational text. It is operator-authored, so this
repository never edits it, never paraphrases it and never reorders it: it is hosted verbatim,
and the hosting is checked by comparing bytes.

## What lives here

| Path | What it is |
| --- | --- |
| `docs/ethos/THE_ASPIRING_ETHOS.md` | The vendored copy of the authoring source, committed so a build can compare against it. Contract only: never rendered as a page of its own and never ingested. |
| `ethos.md` | The public page. It carries the same text in the one region marked `id="ethos-canonical"`, HTML-escaped only where the text itself contains a `<` or a `>`. |

## The fidelity check

`python3 scripts/docs/check_ethos_fidelity.py` unescapes the page's canonical region, compares
it with the vendored copy character for character, and does the same for the built page
`_site/ethos/index.html`. A single changed, added, removed or reordered byte fails the build and
the report names the position of the first difference. It runs in the Docs checks workflow,
after the build.

The check repairs nothing. A difference is a stop: the text is operator-authored, so a mismatch
means the copy and the source are out of step, and the person who can see both sides decides
which is right.

## Keeping the vendored copy in step with the source (a local step)

The authoring source is not in this repository and a build cannot reach it, so syncing is a
local command on a host that holds the source:

```
python3 scripts/docs/sync_ethos.py --source PATH/TO/THE_ASPIRING_ETHOS.md --check
python3 scripts/docs/sync_ethos.py --source PATH/TO/THE_ASPIRING_ETHOS.md --write
```

`--check` reports whether the vendored copy and the source are identical, and names the first
differing byte when they are not; it writes nothing. `--write` copies the source over the
vendored copy — the operator's text is the source of truth, so a drift is repaired in that
direction only, never the other way. After a write, rebuild the site and re-run the fidelity
check: the page carries the text too, and the check will catch a page left behind.

The source path is an argument, or `ETHOS_SOURCE` in the environment. It is not recorded here
because a path into the authoring workspace is one of this repository's own forbidden-content
classes, and a public repository does not carry one. With no source given, the command says
that the source is not available on this host and exits 2: it never guesses a path and never
reaches the network.

## What this does not prove

The check proves that the page and the vendored copy are the same bytes. It cannot prove that
the vendored copy is what the operator last authored — that is what the local sync command is
for, and its result is a fact about the host that ran it, not about a build. The record of the
authoring source's content is the operator's.
