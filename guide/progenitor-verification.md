---
layout: guide
title: "Verify an installed agent"
description: "The check that says an installation still matches the version that was published, and what it does not settle."
eyebrow: "Guide · Set B · Progenitor: verification"
task_id: "progenitor-verification"
audience: "Someone who has installed an agent and wants to know whether what is on their machine is what was published"
eligibility: "An installation of a named version, on a machine you control. This page needs no account of its own"
prerequisites: "An installation you made from a published version, and the version number you installed"
effects: "A verification reads and compares. It changes nothing on your machine and nothing in the workspace"
cost: "unknown: no price is recorded on this site, and the operator owns that record"
time: "unknown: not measured with a customer installation, so this page states no figure"
steps:
  - action: "Note the version you installed, because a check against no version settles nothing"
    note: "The version is what the plan named when you applied it"
  - action: "Ask for the plan for that same version again and compare it with what is installed"
    note: "Same version, same plan: a difference is what verification is looking for"
  - action: "Read the result as a statement about files, not about behaviour"
    note: "Matching files say the installation is the published version; they say nothing about what it does"
  - action: "If the comparison differs, reinstall that version and check again rather than editing a file"
host_variants:
  - "The check compares files a plan named; where a host keeps them is the host's own arrangement"
  - "Which assistant hosts are attested is recorded in the operator's dated claim inventory, which is not accepted here, so this page names none"
observable_result: "You can say whether the installation matches the version you installed, and you know that a match is a statement about files"
does_not_prove:
  - "That the agent will behave as you expect: matching files are not a test of behaviour"
  - "That the version is the latest one published: verification compares against the version you named, not against the workspace"
  - "That an installation is current forever: a host that changes is a host to verify again"
safe_retry: "Repeatable: a verification writes nothing, so it can be run as often as a reader likes"
undo: "Nothing to undo: the check changes nothing"
return: "Every guide page, listed with what each one covers: /guide/"
help_route: "No help route is published yet: the operator of Theory Cloud owns the route to help, and this preview names no address for it"
owner: "theorycloud-docs"
versions: "Preview build 2026-12-24; the pinned heads behind the site are recorded in docs/freshness/sources.json"
evidence_class: "discovery"
last_verified: "2026-12-24"
review_date: "2027-01-23"
---

<p class="lede">The question this page answers is narrow and useful: is what is on my machine the
version that was published? It answers that one and says plainly what it leaves open.</p>

<p class="claim" data-claim="guide-progenitor-verification-status">
  <strong>Verification is not offered in this preview.</strong> There is no installation to check
  and no plan to compare against. This page records the task because the distinction it draws —
  a match is a statement about files, not about behaviour — is one a reader needs before relying
  on any check of this kind. Who owns the next step: the operator of Theory Cloud.
  <span class="badge" data-label="unavailable" data-label-date="2026-12-24">Unavailable · 2026-12-24</span>
  <span class="badge" data-evidence="discovery">Read, not tested here</span>
</p>

<h2 id="what-verification-compares">What verification compares</h2>

<p>A plan for a named version lists the files that version writes. An installation made from
that plan either has them, with the content the plan named, or it does not. Verification is that
comparison and nothing more: the same version, the same plan, what is actually there.</p>

<p>This is why the version has to be named. A check against "the latest" would silently compare
an installation with something the reader never installed, and a match would then mean less than
it appears to.</p>

<h2 id="what-a-match-does-not-say">What a match does not say</h2>

<p class="claim" data-claim="guide-progenitor-verification-limits">
  A match says the files on your machine are the files the published version names. It does not
  say the agent behaves as you expect, that the version is the latest, or that the host will
  keep working with it tomorrow. A page that let a file comparison stand for any of those would
  be selling certainty nobody has; the operator of Theory Cloud owns the record of which
  versions exist, and the behaviour is the reader's to test.
  <span class="badge" data-label="unavailable" data-label-date="2026-12-24">Unavailable · 2026-12-24</span>
  <span class="badge" data-evidence="discovery">Read, not tested here</span>
</p>

<h2 id="when-it-differs">When the comparison differs</h2>

<p>A difference has one safe repair: apply the plan for that version again. Editing the file
that differs turns an installation back into a draft, and the next verification will say so
truthfully and less usefully.</p>

<p>Where this task continues: <a href="/guide/progenitor-memory-and-knowledge/">memory and
knowledge</a>, which is what an agent holds once it is installed and working.</p>
