---
layout: guide
title: "Memory and knowledge: what an agent keeps and what it can quote"
description: "The difference between what an agent remembers and what it can cite, what a reader should rely on each for, and where both stand today."
eyebrow: "Guide · Set B · Progenitor: memory and knowledge"
task_id: "progenitor-memory-and-knowledge"
audience: "Someone deciding whether to let an agent keep notes about their work, and what it may read from theirs"
eligibility: "An installed and verified agent, and a workspace you own. Neither exists in this preview"
prerequisites: "An account, a workspace, and an installed agent — memory and knowledge belong to a running agent"
effects: "Memory records what an agent was asked to keep; knowledge makes a corpus readable to it. Both would be readable by anyone who can use the agent"
cost: "unknown: no price is recorded on this site, and the operator owns that record"
time: "unknown: nobody has timed either task with a customer, so this page states no figure"
steps:
  - action: "Decide what an agent may keep before it keeps anything, because memory outlives the session that wrote it"
    note: "Write the rule down where your workspace publishes guidance, so a later session reads it"
  - action: "Treat memory as notes, not as evidence: a note records what someone said, not what is true"
    note: "The distinction matters most when a note and a source disagree"
  - action: "Choose the corpus an agent may quote from, and expect an answer to cite the page it read"
    note: "A quoted answer with no citation is a claim from memory, whatever it was labelled"
  - action: "Remove what you no longer want kept, on the page that records ending access"
    note: "Removing a note stops it being read; it does not unwrite what a person already read"
host_variants:
  - "What an agent remembers and what it can cite are properties of the agent and the workspace, not of the host"
  - "Which assistant hosts are attested is recorded in the operator's dated claim inventory, which is not accepted here, so this page names none"
observable_result: "You can tell a remembered note from a cited source, and you know which of the two to check when they disagree"
does_not_prove:
  - "That a remembered note is accurate: memory records what was said, and nothing here makes it true"
  - "That an agent has read your corpus: a corpus it may quote from is not a corpus it has read"
  - "That either is available in this preview: neither is, and no page here offers a control for it"
safe_retry: "Deciding what to keep is repeatable; keeping something you later regret is not fully reversible, so decide the rule first"
undo: "Remove the note, or withdraw the corpus from the workspace. A reader who has already read an answer keeps what they read"
return: "Every guide page, listed with what each one covers: /guide/"
help_route: "No help route is published yet: the operator of Theory Cloud owns the route to help, and this preview names no address for it"
owner: "theorycloud-docs"
versions: "Preview build 2026-12-24; the pinned heads behind the site are recorded in docs/freshness/sources.json"
evidence_class: "discovery"
last_verified: "2026-12-24"
review_date: "2027-01-23"
---

<p class="lede">Two things an agent holds that a reader should keep apart: notes it keeps between
sessions, and a corpus it is allowed to quote from. One is a record of what was said; the other
is where an answer has to point.</p>

<p class="claim" data-claim="guide-progenitor-memory-status">
  <strong>Neither is offered in this preview.</strong> There is no agent to remember anything, no
  workspace to hold a corpus and no account to agree to it with. This page records the difference
  between the two, because a reader who cannot tell a note from a source cannot tell an answer
  from a recollection. Who owns the next step: the operator of Theory Cloud.
  <span class="badge" data-label="unavailable" data-label-date="2026-12-24">Unavailable · 2026-12-24</span>
  <span class="badge" data-evidence="discovery">Read, not tested here</span>
</p>

<h2 id="memory">Memory is what an agent was asked to keep</h2>

<p>A note outlives the session that wrote it. That is what makes memory useful and what makes it
dangerous: a session that wrote something wrong, and wrote it down, has left the error where a
later session will read it as settled.</p>

<p>So the first step on this page is a decision rather than an action: what may an agent keep,
and what must it never write down. A workspace that publishes that rule with its guidance gives
every session the same answer to it.</p>

<h2 id="knowledge">Knowledge is what an answer can point at</h2>

<p>Knowledge is different in kind. A corpus an agent may quote from does not make the agent
believe anything; it gives an answer somewhere to point. The useful answer names the page it
read, so a reader can go and check the sentence the agent is standing on.</p>

<p class="claim" data-claim="guide-progenitor-knowledge-grounding">
  An answer with no citation is a recollection, whatever it is labelled. This guide's own pages
  are built so a machine can read them and cite them, and the same rule holds here: a statement
  about what Theory Cloud does carries its label, its date and the class of evidence behind it. A
  reader is entitled to the same from an agent — the operator of Theory Cloud owns the record of
  what may be claimed, and a page that let an agent answer without one would be loosening it.
  <span class="badge" data-label="unavailable" data-label-date="2026-12-24">Unavailable · 2026-12-24</span>
  <span class="badge" data-evidence="discovery">Read, not tested here</span>
</p>

<h2 id="when-they-disagree">When the two disagree</h2>

<p>When a remembered note and a cited source disagree, the source is what the reader checks and
the note is what the agent should be told to correct. A workspace that lets a note outrank a
source has quietly turned its memory into its evidence.</p>

<p>Where this task continues: <a href="/guide/progenitor-integrations-and-mailbox/">integrations
and the mailbox</a>, which is what an agent would reach out to.</p>
