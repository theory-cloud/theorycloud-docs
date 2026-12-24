#!/usr/bin/env python3
"""Lint the capability claims on the entrance pages.

A reader who cannot tell what is real from what is planned is being misled, so every
capability statement on a page of this site sits inside a labelled claim region, and every
labelled region is recorded in ``docs/claims.yaml``. This check refuses:

* a claim region with no maturity label, more than one, or a label outside the five-label
  vocabulary (live-self-service, assisted, limited, lab-only, unavailable);
* a label with no date, or a date that is not ISO 8601, or a date that differs from the one
  recorded in the inventory;
* a claim region with no evidence class, more than one, or a class outside the four evidence
  classes (discovery, local, lab, live);
* a claim region the inventory does not record, and an inventory entry no page carries;
* two regions with the same id, on one page or across pages;
* a capability statement outside any claim region — the shapes are listed in
  ``CLAIM_PATTERNS`` and ``SHAPE_PATTERNS`` below;
* a statement that touches a restricted shape (host support, cost, availability, support path)
  carrying any label other than ``unavailable`` while the operator's dated claim inventory is
  not accepted.

What a claim region *says* is read, not only what its author declared. ``docs/claims.yaml``
records the restricted shapes an author says a claim touches; this check does not take that
word for it. Every claim region's own text is matched against the pattern set for each of the
four restricted shapes (``SHAPE_PATTERNS``), and the check refuses, by name:

* a shape the region's own text matches and the inventory does not declare for it — the one
  forgotten declaration;
* an ``unavailable`` region whose own text asserts a shape — a statement that says in one
  breath that something does not exist and that it costs $5 a month.

The same pattern sets are also applied outside every claim region, so a restricted shape
written outside one is refused as an unlabelled claim rather than passing because the words
happened not to be in ``CLAIM_PATTERNS``.

A match counts as an assertion only when the clause in front of its operative phrase carries
no denial cue (``not``, ``no``, ``never``, ``none``, ``neither``, ``nothing``, ``without``,
``cannot``, ``n't``, ``unknown``). The operative phrase is the part of the match that asserts
— the cost verb, the invitation, the price noun — so a pattern whose match opens at the
subject of the sentence reads the denial in front of the verb: "Theory Cloud does not cost $5
per month" and "We do not charge for this" are denials and are not assertions, and so is "The
pages here carry no price", while "Theory Cloud costs $5 per month" has nothing denying it
and is. The window is the text between the operative phrase and the previous sentence,
clause or block break — ``.``, ``;``, ``:``, ``!``, ``?``, a comma, a dash between words (a
hyphen, an en dash or an em dash), a contrast conjunction (``but``, ``yet``, ``though``,
``although``), a pipe-table cell separator and a rendered line break — so a denial has to sit
with the phrase it denies:
"Theory Cloud is not cheap: it costs $5 a month" still matches the price, "It costs $5 per
month, not $10" is refused because the negation trails the price it does not deny, and so are
"There is no free tier, it costs $5 per month", "There is no free tier - it costs $5 per
month", "Theory Cloud does not charge for the beta — the price is $5" and "This costs
nothing, but that costs $5": a cue in an earlier clause joined on by a comma, a dash or a
contrast conjunction denies only that clause.

What a reader sees as separate statements are read as separate statements, whoever authored
them. A block element — a paragraph, a list item, a table cell, a heading — ends the clause,
and so does a line break inside a ``<pre>`` block, because the page renders both as a line
break: "No free tier" and "It costs $5 per month" as two list items are two claims, and the
denial in the first does not govern the second. The same holds for a block written in
Markdown rather than HTML, because the site builds with kramdown/GFM: a list-item line
(``- ``, ``* ``, ``+ ``, ``N. ``), an ATX heading, a blockquote line, a pipe-table row, a
thematic break, every line of a fenced block and a blank line (a paragraph break) each render
as a block of their own, so each is a block boundary the denial window stops at. The author's
own line wrapping inside a paragraph is *not* a break: Markdown wraps a sentence wherever the
line ends, and the rendered page joins it back into one line.

The reach of each pattern set is stated with the set, because a pattern catches what it is
written to catch and nothing else. Where a shape cannot be caught by pattern without failing
sentences that are not claims, the enforcement is declaration consistency plus review, and
this docstring says which phrases are out of the pattern's reach instead of implying a reach
it does not have:

* ``cost`` — a price with a billing cadence (``$5 per month``, ``$5/month``, ``$5 monthly``,
  ``$5 one-time``, ``$5 flat``); a price or charge attributed to Theory Cloud or to the
  offering (``Theory Cloud charges…``, ``the plan costs…``); a bare cost figure whose subject
  is a pronoun, with or without a modal between the two (``it costs $5``, ``this costs $5``,
  ``it will cost $5``, ``it would cost $5``) — the span between that verb and the amount is
  24 characters, so ``It costs somewhere in the neighborhood of $5`` passes and is a named
  residual rather than a silent gap; a billing verb with a currency amount (``it bills $5``,
  ``billing $5``); a price noun, singular or plural, with a currency amount (``the price is
  $5``, ``Prices start at $5``, ``Prices are $5``, ``Price: $5``, ``pricing starts at $5``);
  and pricing vocabulary (``free trial``, ``free tier``, ``pricing``, ``priced``, ``per
  seat``, ``per user``, ``per month``, ``starts at``, ``sign-up fee``, ``billed``,
  ``subscription``, ``subscribe``, ``checkout``, ``discount``, ``coupon``, ``order now``,
  ``buy it``, ``purchase it``). Not caught, by choice: a figure of a named run in a worked
  example, with no billing cadence and no price noun — ``run A costs $1.33 per usable clip``
  is arithmetic on sample data in a lab-only region that says the data is invented, and
  failing it would be a false positive this site cannot fix. Out of reach, and resting on
  declaration consistency plus review: a price written only in words ("five dollars a month"),
  a cost figure whose subject is neither a pronoun nor the offering ("the workspace costs
  $5"), and a bare "free" ("It is free.") — that word is outside this vocabulary, and adding
  it would refuse the worksheet's own honest sentence about a zero price reading as "free".
* ``availability`` — ``is``/``are``/``will be available``, ``now available``,
  ``available now|today|to everyone|to the public``, ``generally available``, ``coming soon``,
  ``goes live``, ``launch date``, a launch announced for a date, ``waitlist``, ``early
  access``, ``pre-order``, ``open to the public``, an invitation to sign up, buy, purchase,
  order, subscribe, register or open an account, with or without a modal between the person
  and the verb (``you can buy``, ``you should buy``, ``sign up today``), and the bare
  imperative that opens a clause or follows ``please``/``and``/``or``/``then``/a comma or a
  dash (``Buy now.``, ``Register.``, ``Order today.``, ``Try it free — buy now.``) — the same
  word inside a phrase that is not an invitation ("bring order to intelligence", "in order
  to") is not one. Not caught, and
  resting on declaration consistency plus review: a date given in words with none of those
  words ("the doors open in March"), and an invitation written as a noun phrase ("Sign-ups
  open in April.").
* ``support-path`` — ``contact us|support|sales|the team``, ``reach out to``,
  ``email``/``call`` us or support, ``support is available``, ``support path|channel|page|
  desk|email``, ``open``/``file``/``submit a ticket``, ``help desk`` and a ``support@``
  address. Not caught: a route named without any of those words.
* ``host-support`` — a named assistant host (claude, chatgpt, cursor, copilot, gemini,
  windsurf, codex), ``works with <named host>``, ``supported``/``compatible`` host, assistant,
  client, ide, editor or model, and ``host support``. Not caught: an unnamed host ("your
  favourite assistant").

Text inside a ``<pre>`` block is page voice and is scanned like any other text: the
worksheet's arithmetic panel is the page's own statement about its own numbers, not a
quotation, and a claim placed in it is judged like a claim placed anywhere else. One block on
this site is a quotation — the operator-authored Aspiring Ethos, hosted verbatim on
``ethos.md`` — and that block alone is exempt, by being marked ``data-quoted`` on that page
with the id ``ethos-canonical``. The exemption is enumerated by page and id *together*: a
``<pre>`` block marked ``data-quoted`` with any other id, or with that id on any other page,
fails this check and its text is scanned like the page's own — a new exemption is a review
question, not a line an author adds. The check also counts the marked blocks: a site that
carries more or fewer than the one enumerated quotation fails here, so a second copy of the
exempt block does not rest on another check to notice it.

Usage:
    python3 scripts/docs/lint_claims.py [--root DIR]
Exit codes:
    0  every capability claim is labelled, dated, evidenced, recorded and matched to its text
    1  an unlabelled claim, a label or evidence mismatch, or an inventory disagreement
    2  the claim inventory or the scope contract is missing or unreadable
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import yamlish  # noqa: E402

SCHEMA = "theorycloud_docs_claims.v1"
LABELS = ("live-self-service", "assisted", "limited", "lab-only", "unavailable")
EVIDENCE_CLASSES = ("discovery", "local", "lab", "live")
RESTRICTED_SHAPES = ("host-support", "cost", "availability", "support-path")
RESTRICTED_LABEL = "unavailable"

REGION = re.compile(
    r'<p class="claim"(?P<attrs>[^>]*)>(?P<body>.*?)</p>', re.DOTALL
)
# The label and evidence badges are the region's apparatus, not its statement: they carry the
# words of a maturity label, and the statement around them is what a reader reads.
BADGE = re.compile(r'<span class="badge"[^>]*>.*?</span>', re.DOTALL)
# A quotation is marked, and the one quotation this site carries is enumerated below by its
# page *and* its id: an id an author can reuse on another page is not an exemption, and a page
# that carries it is scanned like any other. Every other <pre> block is page voice and is read.
QUOTED_PRE = re.compile(r'<pre\b[^>]*\bdata-quoted="[^"]+"[^>]*>.*?</pre>', re.DOTALL)
QUOTED_OPEN = re.compile(r'<pre\b[^>]*\bdata-quoted="[^"]+"[^>]*>', re.DOTALL)
PRE_ID = re.compile(r'\bid="([^"]+)"')
EXEMPT_QUOTATIONS: tuple[tuple[str, str], ...] = (("ethos.md", "ethos-canonical"),)
FRONT_MATTER = re.compile(r"\A---\r?\n.*?\r?\n---\r?\n", re.DOTALL)
TAG = re.compile(r"<[^>]+>")
# Elements that render as blocks: the text on either side of one is not the same statement, so
# a rendered page shows them apart. A list item, a paragraph, a table cell and a heading are
# each a statement of its own.
PRE_BLOCK = re.compile(r"<pre\b[^>]*>.*?</pre>", re.DOTALL)
BLOCK_TAG = re.compile(
    r"</?(?:p|div|li|ul|ol|dl|dt|dd|tr|td|th|table|thead|tbody|tfoot|caption|section|article"
    r"|aside|header|footer|main|nav|blockquote|pre|figure|figcaption|h[1-6]|br|hr|details"
    r"|summary)\b[^>]*>",
    re.IGNORECASE,
)
# Stands for a rendered line break until the author's line wrapping has been joined back up.
LINE_BREAK = "\u2029"

# A Markdown-authored line the builder renders as a block of its own: the site builds with
# kramdown/GFM, so a list item, an ordered list item, an ATX heading, a blockquote line, a
# pipe-table row or a thematic break becomes an <li>, an <h2>, a <blockquote>, a <tr> or an
# <hr> on the page. A fenced block renders as one <pre>, so every line inside it is rendered
# as its own line break, as a line inside an HTML <pre> is.
MD_FENCE = re.compile(r"^[ \t]*(?:```|~~~)")
MD_BLOCK = re.compile(
    r"^[ \t]*(?:[-*+][ \t]|\d{1,9}[.)][ \t]|#{1,6}[ \t]|>|\||(?:-{3,}|\*{3,}|_{3,})[ \t]*$)"
)
ISO_DATE = re.compile(r"\A\d{4}-\d{2}-\d{2}\Z")

# A match is an assertion unless the clause carrying it denies it. The window stops at a
# sentence or clause break, at a comma, at a dash between words and at a contrast
# conjunction, so a cue has to sit with the phrase it denies: a denial in an earlier clause
# joined on by a comma, a dash or "but" denies only that clause. A denial that follows the
# phrase counts only when the phrase is its subject ("which hosts are supported is unknown"),
# not when a negation merely trails it ("costs $5 a month, not $10").
DENIAL = re.compile(
    r"n't\b|\b(?:not|no|never|none|neither|nothing|without|cannot|nor|unknown)\b", re.IGNORECASE
)
POST_DENIAL = re.compile(
    r"\s*(?:is|are|remains?|stays?)\s+(?:unknown|unrecorded|undecided|undetermined|unpublished"
    r"|unnamed|not|never|none|unavailable)\b",
    re.IGNORECASE,
)
CLAUSE_BREAK = re.compile(
    r"[.;:!?,]|\u2014|\u2013|[ \t]-[ \t]|\n|\||\b(?:but|yet|though|although)\b",
    re.IGNORECASE,
)
DENIAL_WINDOW = 90

# Shapes a capability statement takes on a public page. Each is a phrase a page would only
# write if it were asserting something a visitor could do or obtain; a page that writes one
# outside a labelled claim region is making an unlabelled claim.
CLAIM_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "an assertion that a visitor can do something",
        re.compile(
            r"\byou can (?:sign up|sign in|log in|register|buy|subscribe|purchase|deploy|upload|connect)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "an assertion that we support, offer or provide something",
        re.compile(
            r"\b(?:we|theory cloud) (?:supports?|offers?|provides?|hosts?|sells?|runs? for you)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "a service-level claim",
        re.compile(r"\b(?:uptime|sla|99\.9|guaranteed)\b", re.IGNORECASE),
    ),
)

# The four restricted shapes, one pattern set each: what a reader would have to read for a page
# to be claiming that Theory Cloud supports a named assistant host, what it costs, whether it
# can be obtained, or how a customer reaches help. The docstring above states what each set
# catches and what it does not.
SHAPE_PATTERNS: dict[str, tuple[tuple[str, re.Pattern[str]], ...]] = {
    "cost": (
        (
            "a currency amount with a billing cadence",
            re.compile(
                r"[$\u00a3\u20ac]\s?\d[\d.,]*\s*(?:/\s*)?(?:(?:per|a|an|each|every)\s+)?"
                r"(?:month|mo\b|week|day|year|yr\b|seat|user|licen[cs]e|subscriber|subscription"
                r"|one-?time|flat)\b"
                r"|[$\u00a3\u20ac]\s?\d[\d.,]*\s*(?:monthly|weekly|daily|annually|yearly)\b",
                re.IGNORECASE,
            ),
        ),
        (
            "a price or charge attributed to Theory Cloud",
            re.compile(
                r"\b(?:theory cloud|we|our (?:product|service|platform|plan|offering|pricing)"
                r"|the (?:product|service|platform|plan|offering))\b[^.;\n]{0,60}?"
                r"(?P<op>\b(?:costs?|charges?|priced|prices?|pricing|bills?|billing"
                r"|subscription)\b)",
                re.IGNORECASE,
            ),
        ),
        (
            "a price named with a currency amount",
            re.compile(
                r"\bpric(?:e|es|ing)\b\s*(?:[:=—–-]\s*)?"
                r"(?:(?:is|are|was|will be|of|starts? at|from|at)\b\s*)?"
                r"[$\u00a3\u20ac]\s?\d[\d.,]*",
                re.IGNORECASE,
            ),
        ),
        (
            "a bare cost figure with a pronoun for a subject",
            re.compile(
                r"\b(?:it|this|that|these|those|they)\b"
                r"(?P<op>\s+(?:(?:will|would|can|could|may|might|must|should|shall)\s+)?costs?\b)"
                r"[^.;\n]{0,24}?[$\u00a3\u20ac]\s?\d[\d.,]*",
                re.IGNORECASE,
            ),
        ),
        (
            "a billing verb with a currency amount",
            re.compile(
                r"\b(?:bills?|billing)\b[^.;\n]{0,24}?[$\u00a3\u20ac]\s?\d[\d.,]*",
                re.IGNORECASE,
            ),
        ),
        (
            "pricing vocabulary",
            re.compile(
                r"\b(?:free trial|free tier|pricing|priced|per seat|per user|per month"
                r"|starts at|sign ?up fee|billed|subscription|subscribe|checkout|discount"
                r"|coupon|order now|buy it|purchase it)\b",
                re.IGNORECASE,
            ),
        ),
    ),
    "availability": (
        (
            "an availability claim",
            re.compile(
                r"\b(?:is|are)\s+(?:now\s+)?available\b|\bwill be available\s+"
                r"(?:on|in|from|by|next|this|within)\b|\bnow available\b"
                r"|\bavailable\s+(?:now|today|to everyone|to all|to the public)\b"
                r"|\bgenerally available\b",
                re.IGNORECASE,
            ),
        ),
        (
            "a launch announcement",
            re.compile(
                r"\bcoming soon\b|\bgoes live\b|\bgo live\b|\bopen to (?:everyone|the public)\b"
                r"|\blaunch(?:es|ing)?\s+(?:date|day|today|soon|in|on)\b|\blaunch date\b"
                r"|\bwaitlist\b|\bearl?y access\b|\bpre-?order\b",
                re.IGNORECASE,
            ),
        ),
        (
            "an invitation to sign up or buy",
            re.compile(
                r"\byou\s+(?:can|may|should|could|will|would|must|might)\s+(?:now\s+)?"
                r"(?:sign up|sign in|log in|register|buy|subscribe|purchase"
                r"|order|create an account|open an account|get started)\b"
                r"|\bsign ?up (?:today|now|here)\b|\bcreate an account\b|\bopen an account\b",
                re.IGNORECASE,
            ),
        ),
        (
            "an imperative invitation to buy, order, register or subscribe",
            re.compile(
                r"(?:\A|[.!?;:]\s+|[\u2014\u2013,]\s*|\n\s*|\b(?:please|and|or|then)\s+)"
                r"(?P<op>buy|purchase|order|register|subscribe)\b",
                re.IGNORECASE,
            ),
        ),
    ),
    "support-path": (
        (
            "a route to help or sales",
            re.compile(
                r"\b(?:contact|email|call|reach out to|reach)\s+(?:us|support|sales|the team"
                r"|someone)\b",
                re.IGNORECASE,
            ),
        ),
        (
            "a support channel",
            re.compile(
                r"\bsupport (?:is\s+)?(?:available|offered|included)\b"
                r"|\bsupport (?:path|channel|page|desk|email|address|portal|team)\b"
                r"|\bhelp ?desk\b|\bhelp ?centre\b|\bhelp ?center\b"
                r"|\b(?:open|file|submit|raise) a (?:support )?ticket\b|\bticket system\b"
                r"|\bsupport@|\bhelp@",
                re.IGNORECASE,
            ),
        ),
    ),
    "host-support": (
        (
            "a named assistant host",
            re.compile(
                r"\b(?:claude|chatgpt|chat gpt|cursor|copilot|github copilot|gemini|windsurf"
                r"|codex|cody)\b",
                re.IGNORECASE,
            ),
        ),
        (
            "a host support statement",
            re.compile(
                r"\b(?:supported|compatible) (?:hosts?|assistants?|clients?|ides?|editors?"
                r"|models?)\b|\bhost support\b|\bhosts? are supported\b",
                re.IGNORECASE,
            ),
        ),
    ),
}


class InventoryError(Exception):
    """The claim inventory is missing, unreadable or widened."""


def load_inventory(root: Path) -> dict:
    path = root / "docs" / "claims.yaml"
    if not path.is_file():
        raise InventoryError(f"the claim inventory is missing: {path}")
    try:
        data = yamlish.load(path)
    except yamlish.YamlishError as error:
        raise InventoryError(f"docs/claims.yaml is not readable: {error}") from error
    if not isinstance(data, dict):
        raise InventoryError("docs/claims.yaml is not a mapping")
    if data.get("schema") != SCHEMA:
        raise InventoryError(f"docs/claims.yaml schema is {data.get('schema')!r}, expected {SCHEMA!r}")
    for key, closed in (
        ("labels", LABELS),
        ("evidence_classes", EVIDENCE_CLASSES),
        ("restricted_shapes", RESTRICTED_SHAPES),
    ):
        if tuple(data.get(key) or ()) != closed:
            raise InventoryError(
                f"docs/claims.yaml {key} must be exactly {list(closed)}; "
                "the vocabulary is held in code and a file may not widen it"
            )
    if not isinstance(data.get("operator_claim_inventory_accepted"), bool):
        raise InventoryError(
            "docs/claims.yaml must state operator_claim_inventory_accepted as true or false"
        )
    claims = data.get("claims")
    if not isinstance(claims, list) or not claims:
        raise InventoryError("docs/claims.yaml records no claims")
    ids = set()
    for entry in claims:
        if not isinstance(entry, dict):
            raise InventoryError("docs/claims.yaml: every claim must be a mapping")
        for field in ("id", "page", "label", "evidence", "dated"):
            if not entry.get(field):
                raise InventoryError(f"docs/claims.yaml: a claim is missing {field}: {entry}")
        if entry["id"] in ids:
            raise InventoryError(f"docs/claims.yaml records {entry['id']} twice")
        ids.add(entry["id"])
        if entry["label"] not in LABELS:
            raise InventoryError(
                f"docs/claims.yaml: {entry['id']} carries label {entry['label']!r}, "
                f"outside the vocabulary {list(LABELS)}"
            )
        if entry["evidence"] not in EVIDENCE_CLASSES:
            raise InventoryError(
                f"docs/claims.yaml: {entry['id']} carries evidence {entry['evidence']!r}, "
                f"outside the classes {list(EVIDENCE_CLASSES)}"
            )
        if not ISO_DATE.match(str(entry["dated"])):
            raise InventoryError(
                f"docs/claims.yaml: {entry['id']} dated {entry['dated']!r} is not an ISO date"
            )
        shapes = entry.get("shapes") or []
        if not isinstance(shapes, list) or any(s not in RESTRICTED_SHAPES for s in shapes):
            raise InventoryError(
                f"docs/claims.yaml: {entry['id']} names a shape outside {list(RESTRICTED_SHAPES)}"
            )
    return data


def scope_exclusions(root: Path) -> tuple[str, ...]:
    """The paths the site does not serve: the contract's own ``out_of_scope`` list.

    ``docs/_contract.yaml`` is the one list anybody edits; ``sync_exclusions.py`` copies it to
    the builder's exclude and to the corpus collector's view. Reading it here is what keeps the
    pages this check reads equal to the pages the site serves — on a producing host, where the
    materialized steward surfaces exist on disk and are nobody's public page, as much as in
    continuous integration, where they are not there at all.
    """
    path = root / "docs" / "_contract.yaml"
    if not path.is_file():
        raise InventoryError(f"the scope contract is missing: {path}")
    try:
        contract = yamlish.load(path)
    except yamlish.YamlishError as error:
        raise InventoryError(f"docs/_contract.yaml is not readable: {error}") from error
    entries = contract.get("out_of_scope") if isinstance(contract, dict) else None
    if not isinstance(entries, list) or not all(isinstance(item, str) for item in entries):
        raise InventoryError("docs/_contract.yaml out_of_scope must be a list of paths")
    return tuple(entries)


def is_out_of_scope(relative: str, exclusions: tuple[str, ...]) -> bool:
    for entry in exclusions:
        entry = entry.strip("/")
        if not entry:
            continue
        if "/" in entry:
            if relative == entry or relative.startswith(entry + "/"):
                return True
        elif relative.split("/")[0] == entry:
            return True
    return False


def pages(root: Path) -> list[Path]:
    """The pages the site serves: every Markdown file with Jekyll front matter, in scope."""
    exclusions = scope_exclusions(root)
    found = []
    for path in sorted(root.rglob("*.md")):
        relative = path.relative_to(root).as_posix()
        if relative.startswith((".git/", "_site/", "vendor/", "node_modules/")):
            continue
        if is_out_of_scope(relative, exclusions):
            continue
        text = path.read_text(encoding="utf-8")
        if FRONT_MATTER.match(text):
            found.append(path)
    return found


def regions(text: str) -> list[dict]:
    """Every claim region on a page, with the badges it carries."""
    out = []
    for match in REGION.finditer(text):
        attrs, body = match.group("attrs"), match.group("body")
        claim_id = re.search(r'data-claim="([^"]+)"', attrs)
        labels = re.findall(r'data-label="([^"]*)"', body)
        dates = re.findall(r'data-label-date="([^"]*)"', body)
        evidence = re.findall(r'data-evidence="([^"]*)"', body)
        out.append(
            {
                "id": claim_id.group(1) if claim_id else "",
                "labels": labels,
                "dates": dates,
                "evidence": evidence,
                "body": body,
                "span": match.span(),
            }
        )
    return out


def markdown_blocks(text: str) -> str:
    """Put a rendered break in front of every Markdown line that renders as its own block.

    The site builds with kramdown/GFM, so a list-item line, an ordered list-item line, an ATX
    heading, a blockquote line, a pipe-table row and a thematic break each become a block of
    their own on the page, and a fenced block becomes one ``<pre>`` whose lines are rendered
    line breaks. Each is a statement of its own here for the same reason an ``<li>`` or an
    ``<h2>`` is: what a reader sees apart is read apart.
    """
    out: list[str] = []
    fenced = False
    for line in text.split("\n"):
        if MD_FENCE.match(line):
            fenced = not fenced
            out.append(LINE_BREAK + line)
            continue
        if fenced or MD_BLOCK.match(line):
            out.append(LINE_BREAK + line)
            continue
        out.append(line)
    return "\n".join(out)


def flatten(fragment: str) -> str:
    """One fragment as a reader reads it, with the breaks a rendered page has.

    A block element ends a statement: a paragraph, a list item, a table cell, a heading — the
    text on either side of one is not the same sentence, so its boundary is a clause break.
    A line break inside a ``<pre>`` block is rendered, so it is one too, and so is the boundary
    of a block written in Markdown rather than HTML: kramdown renders a list-item line, a
    heading, a blockquote line, a pipe-table row and a fence as blocks, so each ends a
    statement here. The author's own line wrapping inside a paragraph is not a break: Markdown
    wraps a sentence wherever the line ends and the rendered page joins it back into one line.
    """
    text = PRE_BLOCK.sub(lambda match: match.group(0).replace("\n", LINE_BREAK), fragment)
    text = BLOCK_TAG.sub(LINE_BREAK, text)
    text = markdown_blocks(text)
    text = TAG.sub(" ", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"[ \t]*\n[ \t]*(?:\n[ \t]*)+", LINE_BREAK, text)
    text = re.sub(r"[ \t]*\n[ \t]*", " ", text)
    return text.replace(LINE_BREAK, "\n")


def quotation_exempt(page: str, fragment: str) -> bool:
    """True when this fragment is the one exempt quotation, on the page it belongs to.

    The exemption is enumerated by page and id together: the id alone exempts nothing, so
    reusing it on another page hides no claim.
    """
    identifier = PRE_ID.search(fragment)
    named = identifier.group(1) if identifier else ""
    return (page, named) in EXEMPT_QUOTATIONS


def prose(text: str, page: str) -> str:
    """The page's own visible prose: no front matter, no markup, no exempt quotation.

    A ``<pre>`` block is page voice and stays in, unless it is the one quotation this check
    exempts on this page — the vendored operator-authored Ethos text, on ``ethos.md``.
    """
    text = FRONT_MATTER.sub("", text)
    text = QUOTED_PRE.sub(
        lambda match: " " if quotation_exempt(page, match.group(0)) else match.group(0), text
    )
    return flatten(text)


def visible(fragment: str) -> str:
    """One fragment as a reader reads it: no markup, and the breaks a page renders."""
    return flatten(fragment).strip()


def statement_of(region: dict) -> str:
    """The words a claim region says, without the badge apparatus around them."""
    return visible(BADGE.sub(" ", region["body"]))


def clause_before(text: str, start: int) -> str:
    """The text between the match and the previous sentence or clause break."""
    window = text[max(0, start - DENIAL_WINDOW) : start]
    breaks = [match.end() for match in CLAUSE_BREAK.finditer(window)]
    if breaks:
        window = window[breaks[-1] :]
    return window


def operative_start(match: re.Match[str]) -> int:
    """Where the operative phrase — the words that assert — begins inside a match.

    A pattern whose match opens at the subject of the sentence ("Theory Cloud does not cost"
    matches from "Theory Cloud") marks the words that assert with the group ``op``, so a denial
    cue is read in the text in front of *them*. Where a pattern's match opens at its operative
    phrase, the match start is the operative start.
    """
    if "op" in match.re.groupindex:
        start = match.start("op")
        if start >= 0:
            return start
    return match.start()


def is_denied(text: str, match: re.Match[str]) -> bool:
    """True when the clause in front of a match's operative phrase denies it."""
    if DENIAL.search(clause_before(text, operative_start(match))):
        return True
    return bool(POST_DENIAL.match(text[match.end() : match.end() + DENIAL_WINDOW]))


def asserted_hits(shape: str, text: str) -> list[tuple[str, str, int]]:
    """The shape's patterns that find an assertion in text: (reason, words, position) triples."""
    hits = []
    for reason, pattern in SHAPE_PATTERNS[shape]:
        for match in pattern.finditer(text):
            if is_denied(text, match):
                continue
            hits.append((reason, " ".join(match.group(0).split()), match.start()))
    return hits


def unlabelled_hits(text: str) -> list[tuple[str, str, int]]:
    """Every capability shape text asserts, as (kind, reason, position) triples."""
    hits = []
    for reason, pattern in CLAIM_PATTERNS:
        for match in pattern.finditer(text):
            if is_denied(text, match):
                continue
            hits.append(("an unlabelled capability claim", f"{reason}: {match.group(0)!r}", match.start()))
    for shape in RESTRICTED_SHAPES:
        for reason, words, position in asserted_hits(shape, text):
            hits.append(
                (
                    "an unlabelled capability claim",
                    f"the restricted shape {shape} — {reason}: {words!r}",
                    position,
                )
            )
    return sorted(hits, key=lambda hit: hit[2])


def check(root: Path) -> tuple[list[str], dict]:
    inventory = load_inventory(root)
    problems: list[str] = []
    recorded = {entry["id"]: entry for entry in inventory["claims"]}
    seen: dict[str, str] = {}
    carried: set[str] = set()
    unaccepted = not inventory["operator_claim_inventory_accepted"]
    page_paths = pages(root)
    quoted_blocks = 0

    for path in page_paths:
        relative = path.relative_to(root).as_posix()
        text = path.read_text(encoding="utf-8")

        # A quotation is marked and its id is enumerated; anything else marked as a quotation
        # is an exemption an author granted themselves, which is a review question.
        for opening in QUOTED_OPEN.finditer(text):
            quoted_blocks += 1
            if quotation_exempt(relative, opening.group(0)):
                continue
            identifier = PRE_ID.search(opening.group(0))
            named = identifier.group(1) if identifier else ""
            exempt = ", ".join(f"{name!r} on {page}" for page, name in EXEMPT_QUOTATIONS)
            problems.append(
                f"{relative}: a <pre> block is marked data-quoted"
                + (f" with id {named!r}" if named else " with no id")
                + "; the only exempt quotation on this site is the vendored Ethos canonical "
                f"text ({exempt}) — the exemption is enumerated by page and id together, and a "
                "new exemption is a review question"
            )

        # Unlabelled capability statements: blank every claim region's *markup* out of the
        # prose first, so a claim inside its own region is never reported as unlabelled.
        without_regions = REGION.sub(" ", text)
        plain = prose(without_regions, relative)
        for kind, reason, position in unlabelled_hits(plain):
            snippet = " ".join(plain[max(0, position - 40) : position + 80].split())
            problems.append(
                f"{relative}: {kind} ({reason}): …{snippet}… "
                "— wrap it in a <p class=\"claim\" data-claim=\"…\"> region with its label"
            )

        page_regions = regions(text)
        for region in page_regions:
            claim_id = region["id"]
            if not claim_id:
                problems.append(f"{relative}: a claim region has no data-claim id")
                continue
            if claim_id in seen:
                problems.append(f"{relative}: claim id {claim_id} is also on {seen[claim_id]}")
            seen[claim_id] = relative
            carried.add(claim_id)

            if len(region["labels"]) != 1:
                problems.append(
                    f"{relative}: claim {claim_id} carries {len(region['labels'])} maturity "
                    "label(s); it needs exactly one"
                )
            else:
                label = region["labels"][0]
                if label not in LABELS:
                    problems.append(
                        f"{relative}: claim {claim_id} carries label {label!r}, outside the "
                        f"vocabulary {list(LABELS)}"
                    )
            if len(region["dates"]) != 1:
                problems.append(
                    f"{relative}: claim {claim_id} carries {len(region['dates'])} label date(s); "
                    "it needs exactly one"
                )
            elif not ISO_DATE.match(region["dates"][0]):
                problems.append(
                    f"{relative}: claim {claim_id} dated {region['dates'][0]!r} is not an ISO date"
                )

            if len(region["evidence"]) != 1:
                problems.append(
                    f"{relative}: claim {claim_id} carries {len(region['evidence'])} evidence "
                    "class(es); it needs exactly one"
                )
            else:
                klass = region["evidence"][0]
                if klass not in EVIDENCE_CLASSES:
                    problems.append(
                        f"{relative}: claim {claim_id} carries evidence {klass!r}, outside the "
                        f"classes {list(EVIDENCE_CLASSES)}"
                    )

            entry = recorded.get(claim_id)
            if entry is None:
                problems.append(
                    f"{relative}: claim {claim_id} is on the page and not in docs/claims.yaml"
                )
                continue
            if entry["page"] != relative:
                problems.append(
                    f"{relative}: claim {claim_id} is recorded against page {entry['page']}"
                )
            if region["labels"] and region["labels"][0] != entry["label"]:
                problems.append(
                    f"{relative}: claim {claim_id} is labelled {region['labels'][0]!r} and "
                    f"recorded as {entry['label']!r}"
                )
            if region["evidence"] and region["evidence"][0] != entry["evidence"]:
                problems.append(
                    f"{relative}: claim {claim_id} carries evidence {region['evidence'][0]!r} "
                    f"and is recorded as {entry['evidence']!r}"
                )
            if region["dates"] and region["dates"][0] != str(entry["dated"]):
                problems.append(
                    f"{relative}: claim {claim_id} is dated {region['dates'][0]!r} and recorded "
                    f"as {entry['dated']!r}"
                )

            shapes = entry.get("shapes") or []
            label = region["labels"][0] if len(region["labels"]) == 1 else ""
            if unaccepted:
                for shape in shapes:
                    if label and label != RESTRICTED_LABEL:
                        problems.append(
                            f"{relative}: claim {claim_id} touches the restricted shape {shape} "
                            f"and carries {label!r}; while the operator's dated claim "
                            f"inventory is not accepted it may carry {RESTRICTED_LABEL!r} only"
                        )

            # What the region says, read rather than assumed: the declaration in
            # docs/claims.yaml is an author's account of the text, not the text.
            said = statement_of(region)
            for shape in RESTRICTED_SHAPES:
                hits = asserted_hits(shape, said)
                if not hits:
                    continue
                reason, words, _ = hits[0]
                if shape not in shapes:
                    problems.append(
                        f"{relative}: claim {claim_id}: its own text reads as the restricted "
                        f"shape {shape} ({reason}: {words!r}) and docs/claims.yaml does not "
                        f"declare it — declare shapes: [{shape}] and label it "
                        f"{RESTRICTED_LABEL!r}, or take the statement out"
                    )
                elif label == RESTRICTED_LABEL:
                    problems.append(
                        f"{relative}: claim {claim_id} is labelled {RESTRICTED_LABEL!r} and its "
                        f"own text asserts the restricted shape {shape} ({reason}: {words!r}) — "
                        f"an {RESTRICTED_LABEL!r} claim states the position in words and names "
                        "the owner of the next step; it does not assert the thing"
                    )

    # Exactly one quotation is exempt on this site, and the exemption is enumerated. Counting
    # the marked blocks here is what keeps a second copy of the Ethos from resting on another
    # check to notice it.
    if quoted_blocks != len(EXEMPT_QUOTATIONS):
        exempt = ", ".join(f"{name!r} on {page}" for page, name in EXEMPT_QUOTATIONS)
        problems.append(
            f"the site carries {quoted_blocks} <pre> block(s) marked data-quoted; exactly "
            f"{len(EXEMPT_QUOTATIONS)} is exempt ({exempt}), so the count has to match the "
            "enumeration"
        )

    for claim_id, entry in sorted(recorded.items()):
        if claim_id not in carried:
            problems.append(
                f"docs/claims.yaml records {claim_id} against {entry['page']}, and no page "
                "carries that claim region"
            )

    summary = {
        "pages": [path.relative_to(root).as_posix() for path in page_paths],
        "claims": len(carried),
        "recorded": len(recorded),
        "operator_claim_inventory_accepted": inventory["operator_claim_inventory_accepted"],
    }
    return problems, summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=str(Path(__file__).resolve().parents[2]))
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    try:
        problems, summary = check(root)
    except InventoryError as error:
        print(f"claims: FAIL\n  - {error}")
        print("claims: the claim inventory or the scope contract is missing or unreadable")
        return 2
    if problems:
        print("claims: FAIL")
        for problem in problems:
            print(f"  - {problem}")
        return 1
    print(
        "claims: PASS "
        f"({summary['claims']} labelled claim(s) on {len(summary['pages'])} page(s), "
        f"{summary['recorded']} recorded in docs/claims.yaml, "
        "operator claim inventory accepted: "
        f"{str(summary['operator_claim_inventory_accepted']).lower()}; every claim region's own "
        "text read for the four restricted shapes; no capability statement outside a labelled "
        "region)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
