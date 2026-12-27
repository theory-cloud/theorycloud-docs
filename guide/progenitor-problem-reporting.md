---
layout: guide
title: "Report a problem an agent cannot fix itself"
description: "What a problem report would carry, who reads it, what a status means, and what a report never is."
eyebrow: "Guide · Set B · Progenitor: problem reporting"
task_id: "progenitor-problem-reporting"
audience: "Someone who has hit a failure an agent cannot repair, and wants the record to reach the people who can"
eligibility: "An installed agent and a workspace you own. A reader with neither has nothing to report from"
prerequisites: "The failing step, what it said, and what you expected instead — the three things a report is made of"
effects: "A report records what happened and where, and it tells the operator. It changes nothing else"
cost: "unknown: no price is recorded on this site, and the operator owns that record"
time: "about two minutes to write a report that names the failing step and the evidence"
steps:
  - action: "Name the step that failed, in the words of the page you were following"
    note: "A report that says which step failed can be reproduced; one that says it did not work cannot"
  - action: "Collect the evidence the report carries: what you ran, what it said, and what changed"
    note: "Evidence beats a description: a reader can paste output, and only describe a feeling"
  - action: "Send the report, and record the status it returns so you can follow it"
    note: "A report is read by people; it is not a live channel with someone watching"
  - action: "Leave the failing step alone until the report's status changes"
    note: "Repeating a failing step that spends something is not a retry; the stop rule is to wait for the status"
host_variants:
  - "A report is written from wherever the failure happened; the report's own shape does not depend on the host"
  - "Which assistant hosts are attested is recorded in the operator's dated claim inventory, which is not accepted here, so this page names none"
observable_result: "You know what a report carries, that a people-read record answers it, and that its status is what tells you whether the problem is fixed"
does_not_prove:
  - "That sending a report fixes anything: a report is a record, and the fix is somebody's work"
  - "That anyone is watching a channel while you write: a report is read, not answered live"
  - "That a report can be withdrawn from whoever read it: it is a public artifact of the failure, and it stays"
safe_retry: "Sending the same report twice is safe and usually unhelpful: a second report on the same failing step buries the first. Wait for the status to change"
undo: "A sent report cannot be unsent. Write it as if the operator will read it, because they will"
return: "Every guide page, listed with what each one covers: /guide/"
help_route: "No help route is published yet: the operator of Theory Cloud owns the route to help, and this preview names no address for it"
owner: "theorycloud-docs"
versions: "Preview build 2026-12-24; the pinned heads behind the site are recorded in docs/freshness/sources.json"
evidence_class: "discovery"
last_verified: "2026-12-24"
review_date: "2027-01-23"
---

<p class="lede">A failure an agent cannot repair is not a dead end, but it is a record rather
than a conversation. This page says what the record carries, who reads it, and what its status
does and does not tell you.</p>

<p class="claim" data-claim="guide-progenitor-report-status">
  <strong>Reporting is not offered in this preview.</strong> There is no agent to report a failure
  of, no workspace to report from and nothing here that would carry a report anywhere. This page
  records the task so that a reader knows what a report is made of before they need one. Who owns
  the next step: the operator of Theory Cloud.
  <span class="badge" data-label="unavailable" data-label-date="2026-12-24">Unavailable · 2026-12-24</span>
  <span class="badge" data-evidence="discovery">Read, not tested here</span>
</p>

<h2 id="what-a-report-carries">What a report carries</h2>

<p>Three things, and none of them is a mood. The step that failed, in the words of the page the
reader was following. What the failure said, copied rather than paraphrased. And what the reader
expected instead, because a report that cannot say what was expected cannot be judged wrong.</p>

<p>Everything else — a narrative of the afternoon, a guess at the cause, a list of everything
that works — makes the report longer without making it more reproducible.</p>

<h2 id="who-reads-it">Who reads it, and what a status means</h2>

<p class="claim" data-claim="guide-progenitor-report-is-read">
  A report is read by people, at their own pace, and its status is the answer: whether the problem
  is known, whether the record of it has changed, and whether anything has been done. It is not a
  channel with somebody watching it, and no page here promises one. The operator of Theory Cloud
  owns the record the report lands in and the status it carries.
  <span class="badge" data-label="unavailable" data-label-date="2026-12-24">Unavailable · 2026-12-24</span>
  <span class="badge" data-evidence="discovery">Read, not tested here</span>
</p>

<p>That distinction is the reason this page exists. A reader who expects a reply and gets a
status has not been ignored; a reader who was told to expect a reply and got a status has been
misled. So this page says "status", and it says what happens to it.</p>

<h2 id="what-a-report-is-not">What a report is not</h2>

<p>It is not a way to change something: a report records what happened, and the change is
somebody's work. It is not private either — a report about a failure is a public artifact of that
failure, and it is not withdrawn from whoever read it. A reader who would not write a detail into
a report should not write that detail into the report.</p>

<p>Where a reader goes when the failing step is access rather than a defect: <a
href="/guide/recovery/">recover access</a>, which is the page that says plainly which parts are a
person's work and whose.</p>
