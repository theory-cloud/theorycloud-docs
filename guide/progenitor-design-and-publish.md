---
layout: guide
title: "Design an agent with Progenitor and publish its definition"
description: "What designing and publishing an agent definition would do, why publishing is not installing, and where both stand today."
eyebrow: "Guide · Set B · Progenitor: design and publish"
task_id: "progenitor-design-and-publish"
audience: "Someone who wants an agent shaped for their work, and needs to know what publishing does and does not reach"
eligibility: "An account and a workspace: a definition belongs to a workspace, and neither exists in this preview"
prerequisites: "An account, and a workspace you are a member of. Progenitor itself is not reachable from here"
effects: "A publish would record a new version of the definition for the workspace. Nothing a reader holds on their own machine changes"
cost: "unknown: no price is recorded on this site, and the operator owns that record"
time: "unknown: nobody has published a definition with a customer, so there is no measured figure"
steps:
  - action: "Write down what the agent is for and what it must never do, before anything is generated"
    note: "A definition that cannot say what it refuses is not ready to publish"
  - action: "Have Progenitor draft the definition from that statement, and read the draft"
    note: "The draft is yours to change: Progenitor proposes, the workspace owner decides"
  - action: "Publish the definition, which records a version for the workspace and tells no host anything"
    note: "Publishing is not installing: see the paragraph below before you expect an agent to appear"
  - action: "Take the published version to a host as an install plan, on the page that records that step"
    link: "/guide/progenitor-install-and-update/"
host_variants:
  - "Designing and publishing do not depend on the assistant host you use: a definition belongs to the workspace"
  - "Installing the definition does depend on the host, and that is the next page; this page names no host"
observable_result: "You know the difference between a published definition and an installed agent, and what each one would record"
does_not_prove:
  - "That publishing put an agent anywhere a person can use: published is not installed, and nothing here installs one"
  - "That a published version has been reviewed by anyone but its owner: publishing records a version, it does not approve one"
  - "That any of this can be done from this preview: there is no account, no workspace and no Progenitor here"
safe_retry: "Publishing again records a new version rather than overwriting the last one, so a mistake is corrected by publishing again and installing the version you meant"
undo: "A published version cannot be unpublished; the workspace can stop installing it, and a revocation page records what ending access does"
return: "Every guide page, listed with what each one covers: /guide/"
help_route: "No help route is published yet: the operator of Theory Cloud owns the route to help, and this preview names no address for it"
owner: "theorycloud-docs"
versions: "Preview build 2026-12-24; the pinned heads behind the site are recorded in docs/freshness/sources.json"
evidence_class: "discovery"
last_verified: "2026-12-24"
review_date: "2027-01-23"
---

<p class="lede">Two steps a reader should keep apart: designing a definition with Progenitor, and
publishing it. Neither of them puts an agent in anybody's hands — that is the third step, and
it happens on a different page.</p>

<p class="claim" data-claim="guide-progenitor-publish-status">
  <strong>Designing and publishing are not offered in this preview.</strong> There is no
  Progenitor here, no workspace to publish into and no account to publish as. This page records
  the task, the order of its steps and the boundary a reader has to understand before anything
  else: publishing a definition tells no host anything. Who owns the next step: the operator of
  Theory Cloud.
  <span class="badge" data-label="unavailable" data-label-date="2026-12-24">Unavailable · 2026-12-24</span>
  <span class="badge" data-evidence="discovery">Read, not tested here</span>
</p>

<h2 id="published-is-not-installed">Published is not installed</h2>

<p>A published definition is a record in a workspace: a version, what the agent is for, and what
it refuses. An installed agent is something else entirely — files on a machine, written from
that record, by that machine's own tool. Between the two sits a person who installs, and that
person is the reader on the next page.</p>

<p class="claim" data-claim="guide-progenitor-published-not-installed">
  Publishing a definition does not install anything anywhere. A reader who publishes and then
  looks at their host will find nothing new there, and a page that let them believe otherwise
  would be misleading them about the one thing this task is easiest to misunderstand. What an
  installed agent is: files written from a named version, on a named host, by the person who
  installed it. The operator of Theory Cloud owns the record that would say an install is
  current.
  <span class="badge" data-label="unavailable" data-label-date="2026-12-24">Unavailable · 2026-12-24</span>
  <span class="badge" data-evidence="discovery">Read, not tested here</span>
</p>

<h2 id="what-publishing-records">What publishing records</h2>

<p>A publish records a version of the definition for the workspace. It does not approve the
version, and it does not announce it: nothing leaves the workspace on its own. A version that
turns out to be wrong is corrected by publishing the next one, which is why publishing again is
safe and why the previous version stays where it is.</p>

<p>That is also why the order in the steps is what it is. A reader who publishes before writing
down what the agent must never do has published an agent with no refusal in it, and the version
records that.</p>

<h2 id="what-this-page-does-not-say">What this page does not say</h2>

<p>It does not say which assistant hosts can install a definition, and it does not say that
Progenitor will be the tool that designs one. Which hosts are attested is recorded in the
operator's dated claim inventory, and that record is not accepted here; the operator owns both
answers, and this page names no host as one that works.</p>

<p>Where the task continues: <a href="/guide/progenitor-install-and-update/">install a published
agent, and update it</a>.</p>
