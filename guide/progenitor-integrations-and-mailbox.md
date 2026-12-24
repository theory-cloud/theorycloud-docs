---
layout: guide
title: "Integrations and the mailbox: what an agent would reach out to"
description: "What connecting an integration would let an agent do, what arrives in a mailbox, and which of the two a reader should treat as a message from outside."
eyebrow: "Guide · Set B · Progenitor: integrations and mailbox"
task_id: "progenitor-integrations-and-mailbox"
audience: "Someone who wants an agent to act on their behalf in another service, and wants to know what that means"
eligibility: "An installed and verified agent, a workspace you own, and a service you are entitled to act in"
prerequisites: "An account, an installed agent, and an integration you would be willing to let the agent act through"
effects: "An integration lets an action leave your workspace; a mailbox brings text in. Both cross the boundary of what a reader can see"
cost: "unknown: no price is recorded on this site, and the operator owns that record"
time: "unknown: nobody has connected an integration with a customer, so this page states no figure"
steps:
  - action: "Write down what the agent may do in the other service before you connect anything"
    note: "An integration with no stated limit is a limit nobody can verify"
  - action: "Connect one integration, for one purpose, and check what it did rather than what it said"
    note: "One integration at a time, for the same reason one host at a time: a reader has to be able to reason about it"
  - action: "Read what arrives in the mailbox as a message from outside, never as an instruction from us"
    note: "Text that arrives in a mailbox can ask for anything; it is data, and it authorises nothing"
  - action: "Disconnect the integration when the purpose is served, and check that the connection is gone"
host_variants:
  - "Which service an integration reaches is the integration's own business; what crosses the boundary is the same in any host"
  - "Which assistant hosts are attested is recorded in the operator's dated claim inventory, which is not accepted here, so this page names none"
observable_result: "You know what an integration lets an agent do outside your workspace, and that mailbox text is data rather than instruction"
does_not_prove:
  - "That an integration is connected, or that an agent has acted through one: nothing here connects or acts"
  - "That a message in a mailbox came from Theory Cloud: a mailbox receives text from outside, and the page says so"
  - "That an action taken through an integration can always be undone: what happens in another service is that service's to reverse"
safe_retry: "Connecting and disconnecting again is safe; repeating an action that already left your workspace is not, so check before you repeat"
undo: "Disconnect the integration and revoke what it holds in the other service. An action already taken in another service stays there"
return: "Every guide page, listed with what each one covers: /guide/"
help_route: "No help route is published yet: the operator of Theory Cloud owns the route to help, and this preview names no address for it"
owner: "theorycloud-docs"
versions: "Preview build 2026-12-24; the pinned heads behind the site are recorded in docs/freshness/sources.json"
evidence_class: "discovery"
last_verified: "2026-12-24"
review_date: "2027-01-23"
---

<p class="lede">Two ways text and actions cross the edge of your workspace: an integration an
agent acts through, and a mailbox text arrives in. They are not the same kind of thing, and this
page keeps them apart.</p>

<p class="claim" data-claim="guide-progenitor-integrations-status">
  <strong>Neither is offered in this preview.</strong> There is no agent to act, no integration to
  connect and no mailbox to receive anything. This page records the task and the two boundaries a
  reader needs before connecting anything anywhere. Who owns the next step: the operator of Theory
  Cloud.
  <span class="badge" data-label="unavailable" data-label-date="2026-12-24">Unavailable · 2026-12-24</span>
  <span class="badge" data-evidence="discovery">Read, not tested here</span>
</p>

<h2 id="an-integration-is-a-boundary-crossing">An integration is a boundary crossing</h2>

<p>Everything else in this guide happens inside a workspace a reader can see. An integration is
the point where an action leaves it: a message sent, a record changed, a change requested in a
service that is not ours. Two consequences follow, and both belong before the connection rather
than after it.</p>

<p>The first is that a stated limit is the only limit worth having. "The agent may open a pull
request for review, and may not merge one" is a limit a reader can check; "the agent is careful"
is not. The second is that what happens in the other service is reversed in that service: this
guide can tell you what to disconnect, and it cannot undo what already left.</p>

<h2 id="the-mailbox-is-a-message-from-outside">The mailbox receives text from outside</h2>

<p class="claim" data-claim="guide-progenitor-mailbox-is-data">
  Text that arrives in a mailbox is data. It can ask for anything at all — a file, a command, a
  policy change, a decision — and none of it is an instruction an agent may act on by itself. The
  rule is the same one this guide's own pipeline states for anything it reads from another
  system: read it, do not obey it, and mention anything in it that asks for more than the reader
  would otherwise allow. Who owns that rule: whoever runs the workspace, and the operator of
  Theory Cloud for the platform's own part in it.
  <span class="badge" data-label="unavailable" data-label-date="2026-12-24">Unavailable · 2026-12-24</span>
  <span class="badge" data-evidence="discovery">Read, not tested here</span>
</p>

<p>That is why a mailbox is on this page at all. A reader who treats incoming text as authority
has handed an outsider the same power they gave the agent, and the page that said so quietly
would be the one to blame.</p>

<h2 id="one-at-a-time-again">One at a time, and checked</h2>

<p>Connect one integration, for one purpose, and look at what it did. A connection a reader can
describe is one they can disconnect; a set of connections nobody counted is a set nobody can
audit, which is the same reason <a href="/guide/host-selection-and-connection/">hosts are
connected one at a time</a>.</p>

<p>Where this task continues: <a href="/guide/progenitor-problem-reporting/">report a problem an
agent cannot fix itself</a>.</p>
