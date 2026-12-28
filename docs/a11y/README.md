# Accessibility: what is checked, and what a person checks

Two things live here: the automated check that runs in CI on every page the preview build
serves, and the scripted journeys a person runs and records.

- `scripts/docs/check_a11y.py` — the automated half, run as
  `python3 scripts/docs/check_a11y.py` after the site is built. It is Python standard library
  only: no browser, no Node runtime and no unpinned selector set was added to the repository
  for it.
- `docs/a11y/at-journeys.md` — the manual half: eight scripted journeys (320 px reflow, 200 %
  zoom, 400 % zoom, landscape, keyboard only, screen reader, reduced motion, and status stated
  in words rather than a disabled control), written so a person can run them the same way
  twice. **They are written and not yet executed**; their execution is the phase gate's.

## What the automated check proves

On every built page:

| Rule | What it refuses |
| --- | --- |
| language and title | an `html` element with no `lang`, or a page with no non-empty `title` |
| headings | anything but exactly one `h1`, and any heading level skipped on the way down (an `h3` directly under an `h1`, say) |
| zoom | a viewport meta tag that is missing, that omits `width=device-width`, that sets `user-scalable=no`, or that caps `maximum-scale` below 2 |
| skip link | no skip link, a skip link whose target is not the main landmark's id, one that comes after the main landmark, or a main landmark with no `tabindex`, which a skip link scrolls to while leaving focus on the body |
| images | an `img` with no `alt` attribute (an empty `alt=""` is allowed — that is how a decorative image is marked) |
| landmarks | a `nav` with no accessible name |
| tables | a `table` with no `caption`, or a header cell with no `scope` |
| controls | a `textarea`, `input` or `select` with no label — no `label for=` and no `aria-label`/`aria-labelledby` |
| links | an `a` with no text a reader can hear |
| status | a `disabled` attribute, `aria-disabled="true"`, a positive `tabindex`, `autofocus`, or a `meta refresh` |

On the stylesheet (`assets/css/site.css`):

| Rule | What it refuses |
| --- | --- |
| contrast | any rule that sets `color` without `background-color`, any text colour or ground that is not a resolvable hex or custom property, and any such pair measuring under 4.5:1 |
| Steel | Steel (`#6F7D95`) used as a text colour or a background — it is a boundary colour and measures 4.48:1 on Midnight |
| reflow | any rule whose `width` or `min-width` in pixels is wider than 320 CSS px |
| motion | a stylesheet with no `@media (prefers-reduced-motion: reduce)` block |
| wrapping | a stylesheet with no `white-space: pre-wrap`, so a quoted block would truncate or scroll instead of reflowing |
| row identity | a stylesheet with no `position: sticky`, so at 320 px a wide table scrolls sideways and the row's own heading leaves view before the last column |

The contrast rule holds because the stylesheet keeps one invariant: every rule that sets a text
colour also sets its background, so no pair has to be read against a guessed inherited ground.
The 4.5:1 floor is applied to every pair, including large text, where the WCAG floor is 3:1 —
a stricter rule is a simpler one to keep.

## What the automated check does not prove

- It reads markup and colour. It does not render the page, so it cannot see an overlap, a
  clipped line, or a focus ring lost behind a panel. That is what the journeys are for.
- It does not run a screen reader, so it cannot tell you whether the reading order makes sense.
- It does not read the Ethos as a reader does. The fidelity check on `/ethos/` proves the
  operator's text is the same bytes as the vendored copy; that is a source claim, not
  screen-reader evidence, and it says nothing about how the article is announced.
- It says nothing about whether the wording is understandable, which for a public page is the
  part that matters most.
- It applies to the pages this build serves. A page that is not built is not checked.

## The evidence class

A pass here is **local** evidence: the check ran over a build of this repository. It is not
**lab** evidence (nothing ran in the lab environment) and not **live** evidence (it read markup
in a build here: a published page is not a customer having reached the thing the page
describes, and the operator owns that gate).
