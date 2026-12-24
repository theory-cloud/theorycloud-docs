---
layout: guide
title: "Reconcile events across sessions"
description: "What an event list is, why a session keeps a mark of how far it read, and how a reader closes what happened while nobody was looking."
eyebrow: "Guide · Set C · Event reconciliation"
task_id: "event-reconciliation"
audience: "Someone running an agent that receives events on its own route, across sessions that start and stop"
eligibility: "An agent with a route, and events that arrive on it. Neither exists in this preview"
prerequisites: "The position the last session read to, and a handler for each event type you expect"
effects: "Reconciliation closes what arrived while no session was reading. It reads state; it does not send anything back"
cost: "unknown: no price is recorded on this site, and the operator owns that record"
time: "unknown: nobody has timed a reconciliation with a customer, so this page states no figure"
steps:
  - action: "Record how far you read, per agent, before a session ends"
    note: "A session that keeps no record of its place cannot say what it missed, and neither can the reader"
  - action: "At the start of a new session, read the list from that place through every page"
    note: "A list read only as far as its first page looks exactly like an empty one"
  - action: "Dispatch each row you have not handled to the handler that names its type"
    note: "A row whose handler did not run is a row still open, whatever the list says about it"
  - action: "Stop on a type you have no handler for rather than skipping past it"
    note: "An event you cannot name is one you have not understood; skipping it is how it stays that way"
  - action: "Close a row only after its handler reports it finished, at the sequence you observed"
    note: "Closing on the handler's behalf is how a reader loses the only record of what was left open"
host_variants:
  - "The list and the place you read to belong to the agent's own route, not to the host, so the steps read the same wherever the agent runs"
  - "Which assistant hosts are attested is recorded in the operator's dated claim inventory, which is not accepted here, so this page names none"
observable_result: "Every event that arrived while no session was reading has either been handled and closed, or is named as open with the reason it was not handled"
does_not_prove:
  - "That nothing happened in the gap: reconciliation reads what the route recorded, and a thing that never became an event left no row"
  - "That a closed row was handled correctly: it says the handler finished, not that what the handler did was right"
  - "That a session kept its place: if the last one did not, the next session can see only what the route still holds"
safe_retry: "Safe to repeat: reading the list and reconciling writes nothing to the route until a handler acts. Re-run it after any handler that stopped partway"
undo: "Nothing to undo: a reconciliation is a read, and the rows it closes are the rows a handler already finished"
return: "Every guide page, listed with what each one covers: /guide/"
help_route: "No help route is published yet: the operator of Theory Cloud owns the route to help, and this preview names no address for it"
owner: "theorycloud-docs"
versions: "Preview build 2026-12-24; the pinned heads behind the site are recorded in docs/freshness/sources.json"
evidence_class: "discovery"
last_verified: "2026-12-24"
review_date: "2027-01-23"
---

<p class="lede">An agent that receives events is only as good as what it knows happened while nobody
was reading. This page is the task of closing that gap, and it starts with the place you got to.</p>

<p class="claim" data-claim="guide-event-reconciliation-status">
  <strong>Event reconciliation is not offered in this preview.</strong> There is no agent route to
  read and no event list to page through. This page records the task because the order it states
  — your place in the list, every page, dispatch, then close — is the part a reader can check against whatever
  they build afterwards. Who owns the next step: the operator of Theory Cloud.
  <span class="badge" data-label="unavailable" data-label-date="2026-12-24">Unavailable · 2026-12-24</span>
  <span class="badge" data-evidence="discovery">Read, not tested here</span>
</p>

<h2 id="why-a-place">Why a place to start from, and why every page</h2>

<p>Events do not wait for a reader. A session starts, handles what has arrived, and ends; what
arrived after it ended is found by the next one. The place you read to is the only thing that lets the next
session ask the right question: show me what came after this. Without it a session can read the
first page and call the list empty — the failure that looks most like success.</p>

<p>Read to the end. A list read partway and a list that ended are the same page to a reader who
stopped early, and only one of them means nothing is waiting.</p>

<h2 id="dispatch-by-type">Dispatch by type, and stop on what you cannot name</h2>

<p>Each row is a thing of some kind, and a kind with a handler is a row the reader can act on.
A kind with no handler is not a row to skip: it is a gap in what the reader understands, and the
next session will meet it again with less context. Stop there and say so.</p>

<h2 id="what-closing-means">What closing a row means</h2>

<p class="claim" data-claim="guide-event-reconciliation-limits">
  A closed row means a handler finished, at a sequence the reader watched. It does not mean the
  handler was right, and it does not mean nothing happened in the gap: reconciliation reads what
  the route recorded, and what never became an event left nothing to read. Two things therefore
  stay unproven however tidy the reconciliation looks — that the gap held nothing else, and that a
  handler's effect was the one intended. The operator of Theory Cloud owns the record of what the
  route keeps and for how long.
  <span class="badge" data-label="unavailable" data-label-date="2026-12-24">Unavailable · 2026-12-24</span>
  <span class="badge" data-evidence="discovery">Read, not tested here</span>
</p>

<h2 id="where-this-continues">Where this task continues</h2>

<p>An event is usually a request to do something with an agent's own material, which is
<a href="/guide/progenitor-memory-and-knowledge/">memory and knowledge</a>. A failure no handler
can repair is <a href="/guide/progenitor-problem-reporting/">a problem report</a>.</p>
