---
# The task-page template.
#
# Copy this file to guide/<task-id>.md, set task_id to that file name, and fill every field.
# The contract for each field is docs/task-page-contract.md; scripts/docs/lint_task_pages.py is
# the part of it a build can enforce, and it fails the build when a field is missing, empty or
# the wrong shape.
#
# This file is not a page. It sits in a directory whose name starts with an underscore, so the
# site builder does not serve it, and docs/_contract.yaml names it as contract only and out of
# scope: it is never rendered and never ingested into the corpus. It is checked by the control
# suite instead — every field the linter requires is a field this template states, so a field
# added to the linter and forgotten here fails the tests rather than shipping.
task_id: "<the page's file name without .md; stable once published>"
audience: "<the role a reader recognises; never 'users' or 'everyone'>"
eligibility: "<what the reader must already be or hold to start, or none, with the reason>"
prerequisites: "<what must already exist: an account, a host, a tool, a previous task>"
effects: "<what changes for the reader and for anyone else; a step that changes nothing says so>"
cost: "<what it costs with its evidence class, or unknown with the sentence that says why>"
time: "<how long it takes with its evidence class, or unknown>"
steps:
  - action: "<one action sentence>"
    link: "<optional: at most one link, and never beside a command>"
  - action: "<the next action>"
    command: "<optional: at most one command, and never beside a link>"
    note: "<optional: what the reader should expect to see>"
host_variants:
  - "<the assistant hosts the steps were written against, and what changes in each>"
observable_result: "<what the reader can see when the task is done>"
does_not_prove:
  - "<what finishing the task does not establish; this list is never empty>"
safe_retry: "<whether a failed step can be repeated, and the stop rule when it cannot>"
undo: "<how to reverse the effect, or not reversible with that said plainly>"
return: "<where the reader goes when the task is done, and how to get back to a known state>"
help_route: "<where the reader gets help when the page does not work, and who owns that route>"
owner: "<the accountable owner of the page's accuracy>"
versions: "<the versions and pinned heads the page was written against>"
evidence_class: "<discovery, local, lab or live: the class of the strongest claim the page makes>"
last_verified: "<YYYY-MM-DD: the date the steps were last checked against the versions above>"
review_date: "<YYYY-MM-DD: the date the page must be re-checked by, after which it is stale>"
---

The page's body follows the fields. It opens with the task in the reader's words, states where
the task stands today inside a labelled claim region, and then either lists the steps to do it
or says in words why there is no step to take yet and who owns the next real action.

```html
<p class="claim" data-claim="<unique id across the site>">
  What a reader can do today, in one sentence.
  <span class="badge" data-label="unavailable" data-label-date="YYYY-MM-DD">Unavailable · YYYY-MM-DD</span>
  <span class="badge" data-evidence="discovery">Read, not tested here</span>
</p>
```

Every claim region is recorded in docs/claims.yaml with the same id, page, label, evidence
class and date, or scripts/docs/lint_claims.py fails the build.
