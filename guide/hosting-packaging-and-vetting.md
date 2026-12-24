---
layout: guide
title: "Package an application to be hosted, and have it vetted"
description: "What packaging fixes about an application before anybody vouches for it, what vetting is a statement about, and why the two are one task."
eyebrow: "Guide · Set C · Hosting: packaging and vetting"
task_id: "hosting-packaging-and-vetting"
audience: "Someone who has an application that works on their own machine and wants it to run somewhere they do not administer"
eligibility: "An application you are entitled to run, and an account that could own it. Neither the host nor the account exists in this preview"
prerequisites: "An application that starts from a documented command, and a written list of everything it reaches for"
effects: "A package fixes the artifact that will run. Vetting records what was checked about that artifact, and what was not"
cost: "unknown: no price is recorded on this site, and the operator owns that record"
time: "unknown: no packaging or vetting has been run with a customer, so this page states no figure"
steps:
  - action: "Write down what the application reaches for before you package it"
    note: "Data, other services and the machine it runs on: a package that assumes one of these is a package that fails where it is hosted"
  - action: "Package the exact artifact you will run, from a documented command, with its configuration beside it"
    note: "Vetting reads the artifact it is given; a package rebuilt afterwards is a different artifact"
  - action: "Name who owns the application and what its failure would mean, in the package itself"
    note: "An application nobody owns is one nobody can decide about when it misbehaves"
  - action: "Treat vetting as one review of one artifact, and record what it did not cover"
    note: "A vetting pass says the named artifact was reviewed; it never says the application is safe"
host_variants:
  - "A package is the artifact, not the machine: the same package starts the same way wherever it is hosted"
  - "Which assistant hosts are attested is recorded in the operator's dated claim inventory, which is not accepted here, so this page names none"
observable_result: "You have one artifact that starts from a documented command, and a written statement of what was checked about it and what was not"
does_not_prove:
  - "That a vetted application is safe to expose: vetting is a review of a named artifact, and the reader still decides what it may reach"
  - "That packaging once is packaging for good: a changed artifact is an artifact nobody vetted"
  - "That anything is hosted after this page: nothing is hosted in this preview, by anyone, at any address"
safe_retry: "Packaging can be repeated as often as you like: each run produces an artifact, and the last one is the one you keep"
undo: "Discard the package. Nothing leaves your machine until a hosting step is taken, and no hosting step exists in this preview"
return: "Every guide page, listed with what each one covers: /guide/"
help_route: "No help route is published yet: the operator of Theory Cloud owns the route to help, and this preview names no address for it"
owner: "theorycloud-docs"
versions: "Preview build 2026-12-24; the pinned heads behind the site are recorded in docs/freshness/sources.json"
evidence_class: "discovery"
last_verified: "2026-12-24"
review_date: "2027-01-23"
---

<p class="lede">Packaging and vetting are one task, not two: vetting is a statement about an
artifact, so the artifact has to stop moving before anybody can vouch for it.</p>

<p class="claim" data-claim="guide-hosting-packaging-vetting-status">
  <strong>Hosting is not offered in this preview.</strong> Nothing is packaged for a host, nothing
  is vetted, and no application runs at an address served for a customer. This page records the
  task because the order it states — decide what it reaches, fix the artifact, then have that
  artifact reviewed — is what a reader can hold themselves to before a host exists. Who owns the
  next step: the operator of Theory Cloud.
  <span class="badge" data-label="unavailable" data-label-date="2026-12-24">Unavailable · 2026-12-24</span>
  <span class="badge" data-evidence="discovery">Read, not tested here</span>
</p>

<h2 id="decide-what-it-reaches">Decide what it reaches, first</h2>

<p>An application that works on your machine has been quietly relying on your machine. Packaging
turns those assumptions into requirements that fail somewhere else: a file that happened to be
there, a service that answered without asking who was calling, a command the reader had installed
months ago and forgotten. Writing the list first is what makes the package a package rather than
a copy.</p>

<h2 id="fix-the-artifact">Fix the artifact before anybody looks at it</h2>

<p>What vetting reads is the artifact it is handed. So the artifact has to be the finished one,
with its configuration beside it rather than inside somebody's shell history, and it has to start
from a command that works with no reader present. A package changed after it is vetted is an
artifact nobody vetted, whatever the record says.</p>

<h2 id="what-vetting-is">What vetting is a statement about</h2>

<p class="claim" data-claim="guide-hosting-packaging-vetting-limits">
  One review of one artifact. It says the named artifact was looked at, that the review is
  recorded, and where its coverage stops. It does not say the application is safe to expose, that
  its dependencies will stay what they are, or that a later change inherited the review. A page
  that let a vetting pass stand for any of those would be selling a guarantee nobody made; the
  operator of Theory Cloud owns the record of what was checked and what was left open.
  <span class="badge" data-label="unavailable" data-label-date="2026-12-24">Unavailable · 2026-12-24</span>
  <span class="badge" data-evidence="discovery">Read, not tested here</span>
</p>

<h2 id="what-is-still-missing">What is still missing after this page</h2>

<p>Where the application would run, for how long and under what terms is
<a href="/guide/hosting-leases-and-cost/">leases and what hosting would cost</a>: a lease is the
thing that makes a vetted artifact a running one, and it ends.</p>
