---
layout: guide
title: "Revoke access: what ends and what does not"
description: "What revoking a membership, an invitation or a connection stops, what it leaves behind, and where it stands today."
eyebrow: "Guide · Set B · Revocation"
task_id: "revocation"
audience: "Someone who has to end another person's access, or their own, and needs to know what stopping means"
eligibility: "An owner of the workspace, or the person holding the access being revoked. Neither exists in this preview"
prerequisites: "A workspace you own, and the name of the person or connection whose access is ending"
effects: "Revoking stops the access from being usable. What was already read, written or sent stays where it is"
cost: "unknown: no price is recorded on this site, and the operator owns that record"
time: "unknown: nobody has revoked access with a customer, so this page states no figure"
steps:
  - action: "Decide which of three things you are ending: an invitation, a membership, or a host connection"
    note: "They end different things, and the page names each so a reader does not revoke the wrong one"
  - action: "Revoke the invitation or the membership, and read back that it is gone"
    note: "Read back: a revocation a reader assumes is a revocation nobody checked"
  - action: "Disconnect the host connection separately, because a membership ending does not disconnect a host"
    note: "A connection holds its own access; end it in the place it was made"
  - action: "Tell the person, if the revocation was not their decision"
    note: "A person who finds out from a failed step learns the wrong lesson about their own access"
host_variants:
  - "A membership belongs to the workspace; a connection belongs to the host it was made in, and both have to be ended"
  - "Which assistant hosts are attested is recorded in the operator's dated claim inventory, which is not accepted here, so this page names none"
observable_result: "You know which of the three you ended, that ending one does not end the others, and that what was already done stays done"
does_not_prove:
  - "That revoking access unwrites anything: what a person read or changed before is theirs and the workspace's to keep"
  - "That revoking a membership disconnected a host: it did not, and the step above says so"
  - "That revocation removes a published definition or an installed agent: those are separate records and separate machines"
safe_retry: "Revoking again is safe: a revocation that already happened changes nothing. Do not treat a failed read-back as a success"
undo: "A revoked membership is restored by inviting the person again. A revoked invitation cannot be restored; send a new one"
return: "Every guide page, listed with what each one covers: /guide/"
help_route: "No help route is published yet: the operator of Theory Cloud owns the route to help, and this preview names no address for it"
owner: "theorycloud-docs"
versions: "Preview build 2026-12-24; the pinned heads behind the site are recorded in docs/freshness/sources.json"
evidence_class: "discovery"
last_verified: "2026-12-24"
review_date: "2027-01-23"
---

<p class="lede">Ending access is three different tasks that a reader can easily mistake for one.
This page names each of them, says what it ends, and says what it leaves standing.</p>

<p class="claim" data-claim="guide-revocation-status">
  <strong>Revocation is not offered in this preview.</strong> There is no workspace to remove
  anybody from, no invitation to withdraw and no connection to disconnect. This page records the
  task and the distinction that makes it safe: ending a membership does not disconnect a host, and
  neither of them unwrites anything. Who owns the next step: the operator of Theory Cloud.
  <span class="badge" data-label="unavailable" data-label-date="2026-12-24">Unavailable · 2026-12-24</span>
  <span class="badge" data-evidence="discovery">Read, not tested here</span>
</p>

<h2 id="the-three-things">The three things a reader can end</h2>

<p><strong>An invitation</strong> that has not been accepted. It is withdrawn, and the person
never joined. This is the only one of the three that leaves no trace in the workspace's history of
membership.</p>

<p><strong>A membership</strong>, of somebody who has joined. They stop being able to reach the
workspace. What they read or changed while they were a member stays.</p>

<p><strong>A host connection</strong>, of the host you connected. It stops being able to reach
Theory Cloud as you. This is the one a reader most often forgets, because it lives in the host
rather than in the workspace.</p>

<h2 id="read-back">Read it back, do not assume it</h2>

<p class="claim" data-claim="guide-revocation-read-back">
  Every step above ends with the same instruction in different words: read back that it is gone.
  A revocation nobody checked is a revocation not yet known to have happened, and the reader who
  needed it ended has no way to tell. The operator of Theory Cloud owns the record that shows what
  access exists; a reader who cannot see that record should say so rather than assume the removal
  took effect.
  <span class="badge" data-label="unavailable" data-label-date="2026-12-24">Unavailable · 2026-12-24</span>
  <span class="badge" data-evidence="discovery">Read, not tested here</span>
</p>

<h2 id="what-revocation-does-not-do">What revocation does not do</h2>

<p>It does not unwrite anything. What a person read, wrote or sent before the access ended is
where it is, and the workspace keeps it. It does not remove a published definition, and it does
not remove an installed agent from a machine: those are separate records, and the second is on a
machine the workspace was never given.</p>

<h2 id="when-there-is-nobody-to-revoke-for">When there is nobody left to ask</h2>

<p>If every person who could act in a workspace has gone — a lost account, a departed colleague,
a closed laptop — revocation is not the task. That is <a href="/guide/recovery/">recovery</a>,
which is staff-assisted and operator-gated.</p>
