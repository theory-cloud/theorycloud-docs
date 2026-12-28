# Scripted assistive-technology journeys

These are the journeys a person runs against a preview build of this site and records. The
automated check (`scripts/docs/check_a11y.py`) reads markup and colour; it cannot tell you
whether a page is usable when you are zoomed to 400 % or reading it with a screen reader. These
journeys are that part, written so that anyone can run them the same way twice.

**State of these journeys:** written, not yet executed. No result is recorded here, because no
person has run them yet. Their execution is the phase gate's, and a journey with no recorded
result is not a pass.

## Before you start

Build the preview locally, from the repository root, through the toolchain wrapper:

    <factory-root>/scripts/tc-toolchain exec theorycloud-docs -- bundle exec jekyll build --trace

Serve the built site over a local static server — it is a static site and nothing needs a
backend. The addresses below are the local preview's own paths: a journey is run against this
local build, not against the published site.

| Page | Preview path |
| --- | --- |
| Homepage | `/` |
| Framecheck worksheet | `/worksheet/` |
| Developer diagnostic | `/developers/` |
| Aspiring Ethos | `/ethos/` |

## How to record a journey

One row per journey per page, in the phase gate's record (not in this file — this file is the
script, and a script that carries its own results stops being a script). Record:

| Field | What goes in it |
| --- | --- |
| journey | the journey id below, for example `AT-04` |
| page | the preview path |
| executor | who ran it |
| date | the day it was run, ISO 8601 |
| environment | browser and version, operating system, assistive technology and version, viewport, zoom |
| result | `pass`, `fail`, or `not run` |
| notes | what you saw; for a `fail`, the step number and what happened instead |

A journey that fails is a defect. It is reproduced, fixed on a task branch of this repository,
and re-run — the record keeps both runs.

## The journeys

### AT-01 — 320 CSS px reflow

**What it proves:** the page is readable and operable at a 320 CSS px viewport without
horizontal scrolling of the page itself.

1. Set the browser viewport to 320 × 640 CSS px (or use a 320 px device emulation).
2. Open each preview path in turn.
3. Read from the top of the page to the footer without zooming.
4. Name, at each page, the one forward action you can take, and take it.

**Pass:** no part of the page needs a sideways scroll to read (a wide table may scroll inside
its own box, which is not the page scrolling); nothing is cut off or hidden; the forward action
is reachable and works.

### AT-02 — 200 % zoom

**What it proves:** at 200 % zoom the composition still holds and nothing overlaps.

1. Set the viewport to 1280 × 1024 CSS px and zoom the page to 200 %.
2. Open each preview path and scroll the whole page.

**Pass:** text is not clipped; no control is covered; the page does not scroll sideways.

### AT-03 — 400 % zoom

**What it proves:** the 400 % reflow requirement holds: at a 1280 px wide window zoomed to
400 %, the page becomes a single column and stays usable.

1. Set the viewport to 1280 × 1024 CSS px and zoom to 400 %.
2. Open each preview path, scroll to the footer, then keyboard-tab to the skip link.

**Pass:** the content is one column; no text is clipped; the skip link is visible when focused
and moves you to the main content.

### AT-04 — Landscape phone

**What it proves:** the landscape composition does not truncate the header, the actions or the
tables.

1. Use a phone-sized device emulation (for example 844 × 390 CSS px) in landscape.
2. Open each preview path; open the navigation and follow one link.
3. On the worksheet, scroll the comparison table to its last column.

**Pass:** the navigation is reachable and its links are tappable; the table's last column is
reachable inside the table's own scroll area; nothing overlaps the header.

### AT-05 — Keyboard only

**What it proves:** every action on every page can be taken from the keyboard, in a visible
order, with the focus always visible.

1. Put the pointer somewhere harmless and do not use it again.
2. On each preview path, press Tab from the top of the document and list, in order, every focus
   stop: the skip link, the brand link, the navigation links, the content's links and controls,
   the footer links.
3. Activate the skip link. Confirm the focus lands in the main content.
4. On the worksheet, Tab into the take-away text box, select all of its text and copy it.
5. On the developer diagnostic, Tab into the fixture text box and select its text.

**Pass:** every stop is visible against its background; the order follows the reading order; the
skip link skips the navigation; both read-only text boxes can be reached and their text
selected and copied. There is no focus trap and no control that only a pointer can use.

### AT-06 — Screen reader

**What it proves:** a screen-reader user hears the page's structure, its labels and its claim
statements in a sensible order.

1. Turn on a screen reader (VoiceOver with Safari, or NVDA with Firefox).
2. On each preview path, read the landmarks and the heading list before reading the page.
3. On the homepage, read the two actions ("Try an example", "I have an existing app") and
   confirm each is announced as a link with that name.
4. Read one claim region and confirm the maturity label, its date and the evidence class are
   announced with the statement, not as decoration.
5. On the worksheet, read the comparison table and confirm each cell is announced with its
   column and row header; then read the three case results and confirm the "withheld" cases say
   so in words.
6. On the developer diagnostic, read the fixture and the two metric tables.
7. On the Ethos page, confirm the article is read as a document, that its title is announced
   once as the page's heading, and that the canonical text is reached through the "Original text
   and verification" disclosure rather than read out in the middle of the article.

**Pass:** landmarks are announced with their names; one first-level heading; headings in order;
both actions are announced as links with their names; the claim labels are read with their
statements; the tables announce their headers; nothing is announced that a sighted reader does
not see.

### AT-07 — Reduced motion

**What it proves:** a reader who asks their system for less motion is not given any.

1. Turn on the operating system's "reduce motion" setting (macOS: Accessibility → Display →
   Reduce motion; Windows: Settings → Accessibility → Visual effects → Animation effects off).
2. Open each preview path and move the focus through the page, including the skip link.

**Pass:** nothing animates, transitions or scrolls smoothly; the page still works.

### AT-08 — Status is words, not a disabled control

**What it proves:** the rule the pages are built to — one valid forward action per guided step,
and a status written in words with the owner of the next real action named, never a disabled
control standing in for a status.

1. On each preview path, list every control a visitor can act on.
2. For each one, confirm it does something when used, and note where it goes.
3. Find each statement of what is not available yet (for example the account path and the
   workspace-access step) and confirm it is stated in words, names the owner of the next step,
   and renders no control at all.

**Pass:** every control on every page acts; no element is rendered disabled; each unavailable
statement is prose, with its owner named.

## What these journeys cannot establish

- They say nothing about a real customer's task success; the phase gate's acceptance criteria
  do.
- They are run against a local build of a preview. That the pages are published does not make a
  result recorded here a live result: a live result needs a person to have reached the thing
  the page describes.
- A screen reader reads what the markup says. A page whose markup is right and whose wording
  misleads still fails a reader, and no checklist catches that.
