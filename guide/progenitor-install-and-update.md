---
layout: guide
title: "Install a published agent, and update it"
description: "What an install plan is, who applies it, what updating an installed agent does, and why installing is not the same as publishing."
eyebrow: "Guide · Set B · Progenitor: install and self-update"
task_id: "progenitor-install-and-update"
audience: "Someone who has a published agent definition and wants it working in the host they use"
eligibility: "A published definition in a workspace you belong to, a host you have connected, and a machine you control"
prerequisites: "A published version to install; a connected host; a directory on your own machine that you are willing to let a plan write into"
effects: "An install plan writes named files on your machine and records what it installed. Nothing in the workspace changes"
cost: "unknown: no price is recorded on this site, and the operator owns that record"
time: "unknown: nobody has timed an install with a customer, so this page states no figure"
steps:
  - action: "Ask for the install plan for the exact published version you mean"
    note: "A plan names every file it would write, and every file it would retire"
  - action: "Read the plan before you apply it, and check that it writes only where you expect"
    note: "A plan that would write outside the workspace you chose is a plan to refuse, not to edit"
  - action: "Apply the plan in your own host, and let the host report what it wrote"
    note: "The host applies the plan; the workspace never writes to your machine"
  - action: "Verify the installation on the page that records that check, rather than assuming it worked"
    link: "/guide/progenitor-verification/"
  - action: "Run the same plan path against the newer version when you want to update"
    note: "Updating is installing a named version over the one you have, and retiring what it replaced"
host_variants:
  - "The plan's shape is the same in every host; what applies it, and where it writes, is the host's own business"
  - "Which assistant hosts are attested is recorded in the operator's dated claim inventory, which is not accepted here, so this page names none and advertises none"
observable_result: "You know what an install plan lists, that the host applies it, and that an install is verified rather than assumed"
does_not_prove:
  - "That publishing the definition installed anything: nothing is installed until a plan is applied"
  - "That an installation that ran without an error is correct: the verification page is where that is settled"
  - "That an installed agent will keep working after the host changes: a host that changes is a host to verify against again"
safe_retry: "Applying a plan again is safe: it writes the same named files. Stop if the plan writes outside the directory you chose, and do not hand-edit a plan to make it work"
undo: "Apply the plan for the version you had before, or remove the files the plan named. Removing an installation does not change the workspace"
return: "Every guide page, listed with what each one covers: /guide/"
help_route: "No help route is published yet: the operator of Theory Cloud owns the route to help, and this preview names no address for it"
owner: "theorycloud-docs"
versions: "Preview build 2026-12-24; the pinned heads behind the site are recorded in docs/freshness/sources.json"
evidence_class: "discovery"
last_verified: "2026-12-24"
review_date: "2027-01-23"
---

<p class="lede">The step between a published definition and a working agent, and the step that
keeps it current: a plan the host applies, files a reader chose the place for, and a check
afterwards that says what happened.</p>

<p class="claim" data-claim="guide-progenitor-install-status">
  <strong>Installing and updating are not offered in this preview.</strong> There is no published
  definition to install, no connected host to install it into and no plan to read. This page
  records the task and the two rules that make it safe: the host applies the plan, and
  publishing something is not installing it. Who owns the next step: the operator of Theory
  Cloud.
  <span class="badge" data-label="unavailable" data-label-date="2026-12-24">Unavailable · 2026-12-24</span>
  <span class="badge" data-evidence="discovery">Read, not tested here</span>
</p>

<h2 id="what-a-plan-is">What an install plan is</h2>

<p>A plan is a list. It names the version it installs, every file it would write, and every path
an earlier version wrote that the new one retires. A reader can read all of it before anything
happens, which is the point: an install that a person cannot review before it writes is an
install nobody can be answerable for.</p>

<p>The host applies the plan. That sentence is doing real work: the workspace does not reach
into a machine, and a definition does not write its own files. A reader's machine changes
because a reader ran something on it.</p>

<h2 id="published-is-not-installed-here-too">Published is not installed, here too</h2>

<p class="claim" data-claim="guide-progenitor-install-boundary">
  A published version sits in a workspace until somebody installs it, and installing it in one
  place installs it in exactly one place. An agent that appears to be everywhere is an agent
  nobody installed deliberately. What the operator of Theory Cloud owns is the record of which
  versions exist; what they do not own is your machine, and no page here pretends otherwise.
  <span class="badge" data-label="unavailable" data-label-date="2026-12-24">Unavailable · 2026-12-24</span>
  <span class="badge" data-evidence="discovery">Read, not tested here</span>
</p>

<h2 id="updating">Updating is installing the next version</h2>

<p>There is no separate machinery for an update: a reader asks for the plan for the newer
version and applies it. What makes it an update rather than a second installation is that the
plan also names the paths the earlier version wrote, so a file an old generation left behind
does not survive beside the current one.</p>

<p>That is the failure mode this page exists to prevent — two generations of the same agent in
one directory, with the host reading whichever it finds first. A plan that retires nothing is
worth reading twice.</p>

<p>Where the task continues: <a href="/guide/progenitor-verification/">verify an installed
agent</a>.</p>
