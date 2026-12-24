#!/usr/bin/env python3
"""Re-compute the Framecheck worksheet's arithmetic from the page's own figures.

The worksheet makes three promises, and each of them is a claim about numbers a reader can
check with a pocket calculator:

  1. cost per usable clip is total spend divided by qualifying clips, rounded once at the end;
  2. a run with zero qualifying clips has **no usable clips** and no unit price — never $0.00,
     which would read as free when it means nothing qualified;
  3. a run with a missing score has no unit price of its own, and the case's ranking is
     withheld, because the count it would be computed from is not known — and the page prints
     the range the price lies between, which is what tells a reader why the ranking waits.

So the arithmetic is not asserted in prose and it is not computed by a service: it is computed
here, from the numbers printed on the page, and compared with the numbers printed on the page.
A reader who divides the same two numbers gets the same answer, and a page that printed a wrong
one fails the build.

What is checked:

  * every table marked `data-case` is laid out as `Metric | Run A | Run B` — one metric per row
    and the two runs beside each other, so a reader at 320 CSS px reads a run's number next to
    the metric it belongs to instead of scrolling it under a fixed identifier column — states
    each of the five metrics exactly once, and every run's figure parses as the kind of value
    that metric holds;
  * a run never claims more scored or unscored clips than it produced;
  * each run's cost cell is what the rule gives: `$x.xx`, or the literal `no usable clips`, or
    the literal `withheld`;
  * the result paragraph for a case carries the `data-winner` the rule gives — the cheaper run,
    `tie`, or `withheld` when any run in the case has no price to compare;
  * the arithmetic written out in the check-the-calculation panel agrees with the tables it is
    written from: the same cases, the same runs in each, the same spend and divisor, and the
    same result — a change to one without the other fails, because a reader who follows the
    written-out division must arrive at the number the table prints;
  * where a run has clips nobody scored, the range the panel prints is the range the rule gives
    — the price if every unscored clip qualifies to the price if none of them do — and a
    claim that the range falls on both sides of the other run's price is checked against the
    other run's price, because that is the reason the page gives for withholding the ranking;
  * the one sentence that says how many of the unscored clips would have to qualify for the two
    runs to tie — and how many for the cheaper run to change — is re-derived from the page's own
    figures: the count the sentence names is the count the table's spend, the table's
    qualifying clips and the other run's price give, the price at that count equals the other
    run's price, one more qualifying clip is cheaper than it, and the page says the same thing
    in the written-out panel and in the take-away text a reader copies;
  * no two case tables carry the same case name in their caption: the panel is matched to a
    table by that name, so a repeated name would leave the earlier table unchecked;
  * the page offers nothing to save and nothing to send: no form, no script, no storage call
    and no external address.

Usage:
    python3 scripts/docs/check_worksheet.py [--page worksheet.md] [--root DIR]
Exit codes:
    0  the page's arithmetic holds
    1  a number, a result or a structural promise does not hold
    2  the page is not there
"""

from __future__ import annotations

import argparse
import re
import sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

NO_USABLE_CLIPS = "no usable clips"
WITHHELD = "withheld"

# What the page must not offer: a form to submit, a script to run, a place to store, a URL to
# call. The worksheet is a static page, and its own copy says so.
FORBIDDEN = (
    (re.compile(r"(?i)<\s*form\b"), "a form element"),
    (re.compile(r"(?i)<\s*script\b"), "a script element"),
    (re.compile(r"(?i)\blocalStorage\b|\bsessionStorage\b|\bindexedDB\b"), "a browser storage call"),
    (re.compile(r"(?i)\bfetch\s*\(|\bXMLHttpRequest\b"), "a network call"),
    (re.compile(r"(?i)(?:href|src)\s*=\s*[\"']https?://"), "an external address"),
    (re.compile(r"(?i)\baction\s*=\s*[\"']"), "a form action"),
)

# The one word this page may never use: nothing here can save anything, so nothing may say so.
SAVE = re.compile(r"(?i)\bsav(?:e|es|ed|ing)\b")

COLUMNS = (
    "Metric",
    "Run A",
    "Run B",
)

# One row per metric, in this order, and the two runs side by side. The order is the one a
# reader compares in: what was spent, what came out, what qualified, what nobody scored, and
# what a usable clip therefore cost.
METRICS = (
    "Spend",
    "Produced",
    "Qualified",
    "Unscored",
    "Cost per usable clip",
)

MONEY = re.compile(r"^\$(\d+\.\d\d)$")
# A figure's spend is written as a dollar amount: the table is the page's own arithmetic, and
# "$120" is the number the written-out panel divides.
SPEND = re.compile(r"^\$(\d+)$")
INTEGER = re.compile(r"^\d+$")
# The wrapper class the comparison layout hangs on: the two runs beside each other, no sticky
# row heading painting over the value next to it (scripts/docs/check_a11y.py holds the rules).
COMPARISON_WRAPPER = re.compile(
    r'<div\b[^>]*class="table-wrap compare-metrics"[^>]*>\s*<table\b[^>]*data-case\s*='
)

TABLE = re.compile(r"<table\b(?P<attrs>[^>]*)>(?P<body>.*?)</table>", re.S)
THEAD = re.compile(r"<thead\b[^>]*>(.*?)</thead>", re.S)
TBODY = re.compile(r"<tbody\b[^>]*>(.*?)</tbody>", re.S)
CASE_ATTR = re.compile(r'data-case\s*=\s*"([^"]+)"')
HEAD = re.compile(r"<th\b[^>]*>(.*?)</th>", re.S)
CELL = re.compile(r"<td\b[^>]*>(.*?)</td>", re.S)
RESULT = re.compile(r'data-winner\s*=\s*"([^"]+)"')
CAPTION = re.compile(r"<caption\b[^>]*>(.*?)</caption>", re.S)
# The three cases are named by what they show rather than by a letter: "Case A" beside "Run A"
# is two different A's on one page. The names are the page's own, and the panel is matched to a
# table by the name its caption carries.
CASE_NAMES = ("All scored", "None qualify", "Some scores missing")
CASE_NAME = re.compile(r"\b(" + "|".join(CASE_NAMES) + r")\b")
PANEL = re.compile(r"<pre\b[^>]*>(.*?)</pre>", re.S)
PANEL_CASE = re.compile(
    r"^\s*(?P<name>" + "|".join(CASE_NAMES) + r")\b", re.M
)
PANEL_LINE = re.compile(r"^\s*(?P<run>[A-Za-z0-9]+):\s*(?P<body>\S.*?)\s*$", re.M)
DIVISION = re.compile(
    r"^\$(?P<spend>\d+) / (?P<divisor>\d+) usable clips\s*=\s*(?P<result>.+)$"
)
UNSCORED = re.compile(
    r"^(?P<unscored>\d+) of (?P<produced>\d+) clips carry no score\s*=\s*(?P<result>.+)$"
)
RANGE = re.compile(r"\blies between \$(?P<high>\d+\.\d\d) and \$(?P<low>\d+\.\d\d)")
STRADDLE = re.compile(
    r"\bon both sides of (?P<run>[A-Za-z0-9]+)'s \$(?P<price>\d+\.\d\d)"
)

# The one sentence that says where the withheld comparison turns: how many of the unscored clips
# would have to qualify for the two runs to cost the same, and how many for the run with the
# missing scores to become the cheaper one. It is the sentence a reader asks for after reading
# the range, so its numbers are re-derived from the page's own figures rather than trusted, and
# the count it names in words is compared with the count the arithmetic gives.
TIE_SENTENCE = (
    "If five of the ten unscored clips qualify, the runs tie. "
    "If six or more qualify, A becomes cheaper."
)
TIE_SENTENCE_PARTS = re.compile(
    r"If (?P<tie>[a-z]+) of the ten unscored clips qualify, the runs tie\. "
    r"If (?P<cheaper>[a-z]+) or more qualify, (?P<run>[A-Za-z0-9]+) becomes cheaper\."
)
NUMBER_WORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
}
# The written-out panel and the take-away box a reader copies have to carry the same turning
# point as the sentence above, in their own words, or a reader who copies the page copies a
# comparison that stops one step short of its answer.
PANEL_TIE = re.compile(r"(?i)\bthe runs tie\b[^.]*|\bso the runs tie\b")
PANEL_CHEAPER = re.compile(r"(?i)\bA is cheaper\b|\bA becomes cheaper\b|\bmakes A cheaper\b")
TAKEAWAY = re.compile(r"<textarea\b[^>]*\bid=\"takeaway-text\"[^>]*>(?P<body>.*?)</textarea>", re.S)


def text_of(fragment: str) -> str:
    return re.sub(r"<[^>]+>", "", fragment).strip()


def cost_per_usable(spend: int, qualifying: int, unscored: int) -> str:
    """The rule the page states, as a function.

    Zero qualifying clips has no unit price, and a missing score withholds the comparison. Both
    come before any arithmetic, so neither can produce a number.
    """
    if unscored:
        return WITHHELD
    if qualifying == 0:
        return NO_USABLE_CLIPS
    value = (Decimal(spend) / Decimal(qualifying)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    return f"${value}"


def price_range(spend: int, qualifying: int, unscored: int) -> tuple[str, str] | None:
    """The prices a run with `unscored` clips lies between, as (high, low) strings.

    The highest price is if none of the unscored clips qualify; the lowest is if every one of
    them does. No range when every clip carries a score, or when none qualifies at all.
    """
    if not unscored or qualifying == 0:
        return None
    high = (Decimal(spend) / Decimal(qualifying)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    low = (Decimal(spend) / Decimal(qualifying + unscored)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    return f"${high}", f"${low}"


def winner_for(rows: list[dict]) -> str:
    """The run with the lower cost per usable clip, or WITHHELD when the rule withholds it."""
    costs = {row["run"]: row["cost"] for row in rows}
    if any(value in (WITHHELD, NO_USABLE_CLIPS) for value in costs.values()):
        return WITHHELD
    ordered = sorted(costs.items(), key=lambda item: Decimal(item[1].lstrip("$")))
    if ordered[0][1] == ordered[1][1]:
        return "tie"
    return ordered[0][0]


def caption_case(body: str) -> str:
    """The case name a table's caption carries, or an empty string."""
    caption = CAPTION.search(body)
    if not caption:
        return ""
    found = CASE_NAME.search(text_of(caption.group(1)))
    return found.group(1) if found else ""


def parse_case(name: str, body: str, problems: list[str]) -> list[dict]:
    """The runs of one case, read out of a `Metric | Run A | Run B` table.

    One metric per row and the two runs beside each other: at 320 CSS px a reader reads a run's
    number next to the metric it belongs to, with nothing to scroll and no cell floating above
    another. Each value cell is the figure the row's metric names, for the run its column
    names, so the numbers are read by their row and their column rather than by position in a
    six-column grid.
    """
    head = THEAD.search(body)
    rows_html = TBODY.search(body)
    if not head or not rows_html:
        problems.append(f"case {name}: a case needs a header row and a body")
        return []
    header = [text_of(cell) for cell in HEAD.findall(head.group(1))]
    if tuple(header) != COLUMNS:
        problems.append(f"case {name}: columns are {header}, expected {list(COLUMNS)}")
        return []
    # "Run A" names run A: the panel's own lines are written `A:` and `B:`.
    runs = [label.split()[-1] for label in COLUMNS[1:]]

    figures: dict[str, tuple[str, str]] = {}
    for index, row_html in enumerate(
        re.findall(r"<tr\b[^>]*>(.*?)</tr>", rows_html.group(1), re.S), start=1
    ):
        cells = [text_of(cell) for cell in CELL.findall(row_html)]
        heading = re.search(r"<th\b[^>]*>(.*?)</th>", row_html, re.S)
        if not heading:
            problems.append(
                f"case {name}: row {index} states no metric; every row is headed by the metric "
                "whose figures it holds"
            )
            continue
        label = text_of(heading.group(1))
        if label in figures:
            problems.append(
                f"case {name}: the metric {label!r} is stated twice; each metric is stated once"
            )
            continue
        if label not in METRICS:
            problems.append(
                f"case {name}: the metric {label!r} is not one of {list(METRICS)}; two runs are "
                "compared on the same five figures"
            )
            continue
        if len(cells) != len(runs):
            problems.append(
                f"case {name}: the {label!r} row has {len(cells)} value cell(s); the table "
                f"carries {len(runs)} runs"
            )
            continue
        figures[label] = (cells[0], cells[1])

    missing = [label for label in METRICS if label not in figures]
    if missing:
        problems.append(
            f"case {name}: the table states no {missing} row(s); every case states "
            f"{list(METRICS)}"
        )
        return []

    rows: list[dict] = []
    for column, run in enumerate(runs):
        spend_text = figures["Spend"][column]
        produced = figures["Produced"][column]
        scored = figures["Qualified"][column]
        unscored = figures["Unscored"][column]
        cost = figures["Cost per usable clip"][column]
        money = SPEND.match(spend_text)
        if money is None:
            problems.append(
                f"case {name}: run {run} spend {spend_text!r} is not a whole dollar amount "
                "written as $120"
            )
        for label_name, value in (("produced", produced), ("qualifying", scored),
                                  ("unscored", unscored)):
            if not INTEGER.match(value):
                problems.append(
                    f"case {name}: run {run} {label_name} {value!r} is not a whole number"
                )
        if money is None or not (INTEGER.match(produced) and INTEGER.match(scored)
                                 and INTEGER.match(unscored)):
            continue
        spend = money.group(1)
        if int(scored) + int(unscored) > int(produced):
            problems.append(
                f"case {name}: run {run} scores {scored} plus {unscored} unscored of {produced} "
                "produced"
            )
            continue
        rows.append(
            {
                "run": run,
                "spend": int(spend),
                "produced": int(produced),
                "scored": int(scored),
                "unscored": int(unscored),
                "cost": cost,
                "stated": cost,
            }
        )
    return rows


def stated_result(fragment: str) -> str:
    """The result a written-out line states: a price, no usable clips, or withheld."""
    money = re.search(r"\$\d+\.\d\d", fragment)
    if money:
        return money.group(0)
    if NO_USABLE_CLIPS in fragment:
        return NO_USABLE_CLIPS
    if "no price" in fragment or WITHHELD in fragment:
        return WITHHELD
    return fragment.strip()


def panel_sections(panel: str) -> dict[str, list[str]]:
    """The check-the-calculation panel as case name -> its run lines."""
    sections: dict[str, list[str]] = {}
    name = ""
    for line in panel.splitlines():
        heading = PANEL_CASE.match(line)
        if heading:
            name = heading.group("name")
            sections.setdefault(name, [])
            continue
        if name and PANEL_LINE.match(line):
            sections[name].append(line)
    return sections


def check_panel(text: str, cases: dict[str, list[dict]], problems: list[str]) -> None:
    """The arithmetic written out in the panel against the tables it is written from.

    One page, one set of numbers, written twice: in the tables and in the panel a reader can
    check with a pocket calculator. A change to one without the other is a page that tells two
    readers two different things, so it fails here.
    """
    panels = PANEL.findall(text)
    if not panels:
        problems.append("the page has no written-out arithmetic panel")
        return
    sections = panel_sections(panels[0])
    if not sections:
        problems.append("the written-out arithmetic panel names no case")
        return

    for name, rows in sorted(cases.items()):
        if not name:
            problems.append(
                "a case table names no case in its caption; the panel cannot be matched to it"
            )
            continue
        if name not in sections:
            problems.append(
                f"the written-out arithmetic panel has no section for the case {name!r}"
            )
            continue
        by_run = {row["run"]: row for row in rows}
        written: set[str] = set()
        for line in sections[name]:
            match = PANEL_LINE.match(line)
            assert match is not None
            run = match.group("run")
            body = match.group("body")
            row = by_run.get(run)
            if row is None:
                problems.append(
                    f"case {name}: the panel writes out run {run!r} and the table has no such run"
                )
                continue
            written.add(run)
            expected = cost_per_usable(row["spend"], row["scored"], row["unscored"])
            division = DIVISION.match(body)
            unscored = UNSCORED.match(body)
            if division:
                if int(division.group("spend")) != row["spend"]:
                    problems.append(
                        f"case {name} run {run}: the panel divides ${division.group('spend')} "
                        f"and the table says {row['spend']}"
                    )
                if int(division.group("divisor")) != row["scored"]:
                    problems.append(
                        f"case {name} run {run}: the panel divides by "
                        f"{division.group('divisor')} clips and the table says {row['scored']} "
                        "scored"
                    )
            elif unscored:
                if int(unscored.group("unscored")) != row["unscored"]:
                    problems.append(
                        f"case {name} run {run}: the panel writes "
                        f"{unscored.group('unscored')} unscored and the table says "
                        f"{row['unscored']}"
                    )
                if int(unscored.group("produced")) != row["produced"]:
                    problems.append(
                        f"case {name} run {run}: the panel writes "
                        f"{unscored.group('produced')} produced and the table says "
                        f"{row['produced']}"
                    )
            else:
                problems.append(
                    f"case {name} run {run}: the panel line {body!r} is neither a division nor "
                    "an unscored-count line"
                )
                continue
            result = division.group("result") if division else unscored.group("result")
            span = RANGE.search(result)
            if span:
                # Where a score is missing the page prints the range the price lies between, so
                # a reader can see why the ranking waits instead of taking that on trust.
                bounds = price_range(row["spend"], row["scored"], row["unscored"])
                stated_bounds = (f"${span.group('high')}", f"${span.group('low')}")
                if bounds is None:
                    problems.append(
                        f"case {name} run {run}: the panel states a price range and the run has "
                        f"{row['unscored']} unscored clip(s), so the rule gives "
                        f"{expected!r} with no range"
                    )
                elif stated_bounds != bounds:
                    problems.append(
                        f"case {name} run {run}: the panel states the range {stated_bounds[0]} to "
                        f"{stated_bounds[1]} and the rule gives {bounds[0]} to {bounds[1]} for "
                        f"{row['spend']} over {row['scored']} qualifying with "
                        f"{row['unscored']} unscored"
                    )
                if expected != WITHHELD:
                    problems.append(
                        f"case {name} run {run}: the panel states a price range and the rule "
                        f"gives the price {expected!r}"
                    )
                if WITHHELD not in result and "no price" not in result:
                    problems.append(
                        f"case {name} run {run}: the panel states a price range and does not say "
                        "that the ranking is withheld"
                    )
                stated = WITHHELD
                straddle = STRADDLE.search(result)
                if straddle:
                    # The page's one sentence of reason: the range falls on both sides of the
                    # other run's price. That is checkable, so it is checked.
                    other = next(
                        (item for item in rows if item["run"] == straddle.group("run")), None
                    )
                    price = Decimal(straddle.group("price"))
                    other_cost = other.get("cost", other["stated"]) if other else ""
                    if other is None:
                        problems.append(
                            f"case {name} run {run}: the panel compares the range with run "
                            f"{straddle.group('run')!r} and the table has no such run"
                        )
                    elif other_cost != f"${price}":
                        problems.append(
                            f"case {name} run {run}: the panel places the range on both sides of "
                            f"run {straddle.group('run')}'s ${price} and the table says "
                            f"{other_cost!r}"
                        )
                    elif bounds and not (Decimal(bounds[1].lstrip("$")) < price
                                         < Decimal(bounds[0].lstrip("$"))):
                        problems.append(
                            f"case {name} run {run}: the panel says the range "
                            f"{bounds[0]} to {bounds[1]} falls on both sides of "
                            f"${price} and it does not"
                        )
            else:
                stated = stated_result(result)
            if stated != expected:
                problems.append(
                    f"case {name} run {run}: the panel states {stated!r} and the rule gives "
                    f"{expected!r} for {row['spend']} over {row['scored']} qualifying "
                    f"({row['unscored']} unscored)"
                )
        for run in sorted(set(by_run) - written):
            problems.append(
                f"case {name}: the table has run {run!r} and the panel does not write it out"
            )

    for name in sorted(set(sections) - set(cases)):
        problems.append(f"the panel writes out the case {name!r} and no table carries it")


def squeezed(fragment: str) -> str:
    return re.sub(r"\s+", " ", fragment)


def check_tie_threshold(text: str, cases: dict[str, list[dict]], problems: list[str]) -> None:
    """The turning point the page states after the range, re-derived from its own figures.

    The missing-score case withholds the ranking, and the reader's next question is the fair
    one: how many of the unscored clips would have to qualify for the comparison to turn? The
    page answers it in one sentence. That sentence is copy, so the numbers in it are re-derived
    here — from the table's spend, the table's qualifying clips and the other run's price — and
    the words are compared with the numbers. The written-out panel and the take-away text a
    reader copies have to carry the same turning point, or the page a reader copies stops one
    step short of the page they read.
    """
    normal = squeezed(text)
    found = normal.count(squeezed(TIE_SENTENCE))
    if found != 1:
        problems.append(
            f"the page carries the sentence about how many unscored clips would have to qualify "
            f"{found} time(s); it states the turning point once and needs to carry it exactly once"
        )

    rows = cases.get("Some scores missing") or []
    incomplete = [row for row in rows if row["unscored"]]
    complete = [
        row for row in rows if not row["unscored"] and str(row["cost"]).startswith("$")
    ]
    if not incomplete or not complete:
        problems.append(
            "the missing-score case has no run with a missing score beside a run that states a "
            "price, so the turning point has no figures to be checked against"
        )
        return
    row, other = incomplete[0], complete[0]
    run = row["run"]
    spend = Decimal(row["spend"])
    qualifying = Decimal(row["scored"])
    unscored = Decimal(row["unscored"])
    other_price = Decimal(str(other["cost"]).lstrip("$"))

    tie = spend / other_price - qualifying
    if tie != tie.to_integral_value() or tie <= 0:
        problems.append(
            f"case Some scores missing: run {run}'s {row['spend']} over {other_price} less its "
            f"{row['scored']} qualifying clips is {tie}, which is not a count of the "
            f"{row['unscored']} unscored clips, so the runs cannot be made to tie"
        )
        return
    tie_at = int(tie)
    cheaper_at = tie_at + 1
    if tie_at > unscored:
        problems.append(
            f"case Some scores missing: run {run} would need {tie_at} qualifying unscored clips "
            f"to tie and it has {unscored}"
        )
        return
    if cheaper_at > unscored:
        problems.append(
            f"case Some scores missing: run {run} needs {cheaper_at} qualifying unscored clips "
            f"to be cheaper and it has {unscored}, so the page cannot promise a cheaper price"
        )
        return

    tied = (spend / (qualifying + tie_at)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    cheaper = (spend / (qualifying + cheaper_at)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if tied != other_price:
        problems.append(
            f"case Some scores missing: run {run} with {tie_at} of the {unscored} unscored clips "
            f"qualifying costs ${tied} and run {other['run']} costs ${other_price}, so the runs "
            "do not tie there"
        )
    if not cheaper < other_price:
        problems.append(
            f"case Some scores missing: run {run} with {cheaper_at} of the {unscored} unscored "
            f"clips qualifying costs ${cheaper} and run {other['run']} costs ${other_price}, so "
            f"{cheaper_at} qualifying does not make run {run} cheaper"
        )
    if not (spend / qualifying) > other_price:
        problems.append(
            f"case Some scores missing: run {run} with none of its unscored clips qualifying "
            f"costs ${(spend / qualifying).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)}, "
            f"which is not above run {other['run']}'s ${other_price}; the range the page prints "
            "would not straddle it"
        )

    parts = TIE_SENTENCE_PARTS.search(normal)
    if parts:
        named_tie = NUMBER_WORDS.get(parts.group("tie"))
        named_cheaper = NUMBER_WORDS.get(parts.group("cheaper"))
        if named_tie != tie_at:
            problems.append(
                f"the sentence says {parts.group('tie')!r} of the unscored clips make the runs "
                f"tie and the page's own figures say {tie_at}"
            )
        if named_cheaper != cheaper_at:
            problems.append(
                f"the sentence says {parts.group('cheaper')!r} qualifying makes a run cheaper "
                f"and the page's own figures say {cheaper_at}"
            )
        if parts.group("run") != run:
            problems.append(
                f"the sentence says run {parts.group('run')!r} becomes cheaper and the run with "
                f"the missing score is {run!r}"
            )
    elif found:
        problems.append(
            "the sentence about the turning point is on the page in words this check cannot "
            "read, so its counts cannot be compared with the page's figures"
        )

    panels = PANEL.findall(text)
    panel = squeezed(text_of(panels[0])) if panels else ""
    box = TAKEAWAY.search(text)
    taken = squeezed(text_of(box.group("body"))) if box else ""
    for where, body in (("the written-out arithmetic panel", panel),
                        ("the take-away text a reader copies", taken)):
        if not re.search(r"(?i)\bthe runs tie\b|\bties the runs\b|\bruns tie\b", body):
            problems.append(f"{where} does not carry the count at which the two runs tie")
        if not re.search(r"(?i)\bA (?:is|becomes) cheaper\b|\bmakes A cheaper\b", body):
            problems.append(
                f"{where} does not carry the count at which run {run} becomes the cheaper run"
            )


def check(page: Path) -> list[str]:
    problems: list[str] = []
    text = page.read_text(encoding="utf-8")

    for pattern, description in FORBIDDEN:
        match = pattern.search(text)
        if match:
            line = text[: match.start()].count("\n") + 1
            problems.append(f"{page.name}:{line}: the worksheet offers {description}")

    save = SAVE.search(text)
    if save:
        line = text[: save.start()].count("\n") + 1
        problems.append(
            f"{page.name}:{line}: the word {save.group(0)!r} appears; nothing here saves anything"
        )

    cases = 0
    case_rows: dict[str, list[dict]] = {}
    for match in TABLE.finditer(text):
        attrs, body = match.group("attrs"), match.group("body")
        case_match = CASE_ATTR.search(attrs)
        if not case_match:
            continue
        cases += 1
        name = case_match.group(1)
        rows = parse_case(name, body, problems)
        if len(rows) < 2:
            problems.append(f"case {name}: a comparison needs two runs, found {len(rows)}")
            continue
        caption = caption_case(body)
        if caption and caption in case_rows:
            problems.append(
                f"case {name}: the caption already names {caption!r} on an earlier table of "
                "this page; the written-out arithmetic panel is matched to a table by the case "
                "name in its caption, so a repeated name leaves one of the two tables unchecked"
            )
        else:
            case_rows[caption] = rows

        stated_winner = None
        # the result paragraph for a case is the one that carries data-winner, after the table
        after = text[match.end():]
        following = RESULT.search(after)
        if following:
            stated_winner = following.group(1)

        for row in rows:
            expected = cost_per_usable(row["spend"], row["scored"], row["unscored"])
            if row["stated"] != expected:
                problems.append(
                    f"case {name}: {row['run']} states {row['stated']!r} and the rule gives "
                    f"{expected!r} for {row['spend']} over {row['scored']} qualifying "
                    f"({row['unscored']} unscored)"
                )
            if row["stated"] == "$0.00":
                problems.append(
                    f"case {name}: {row['run']} shows a zero price; zero qualifying clips is "
                    f"{NO_USABLE_CLIPS!r}, never a price"
                )
            row["cost"] = expected

        expected_winner = winner_for(rows)
        if stated_winner is None:
            problems.append(f"case {name}: no result paragraph states the outcome")
        elif stated_winner != expected_winner:
            problems.append(
                f"case {name}: states winner {stated_winner!r} and the rule gives {expected_winner!r}"
            )

    if cases < 3:
        problems.append(
            f"{page.name}: found {cases} case(s); the worksheet states the sample, the "
            "zero-qualifying-clips case and the missing-score case"
        )
    wrapped = len(COMPARISON_WRAPPER.findall(text))
    if cases and wrapped < cases:
        problems.append(
            f"{page.name}: {cases - wrapped} case table(s) are not wrapped in "
            '<div class="table-wrap compare-metrics">; the comparison layout is what keeps a '
            "run's value inside its own column beside the metric it belongs to"
        )
    for empty in [name for name in case_rows if not name]:
        problems.append(
            f"{page.name}: a case table names no case in its caption; the panel cannot be "
            "matched to it (the page names its cases " + ", ".join(CASE_NAMES) + ")"
        )
        case_rows.pop(empty)
    else:
        check_panel(text, case_rows, problems)
    check_tie_threshold(text, case_rows, problems)
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=".")
    parser.add_argument("--page", default="worksheet.md")
    args = parser.parse_args(argv)

    page = (Path(args.root).resolve() / args.page)
    if not page.is_file():
        print(f"worksheet: ERROR — {args.page} is not there", file=sys.stderr)
        return 2
    problems = check(page)
    if problems:
        print("worksheet: FAIL")
        for problem in problems:
            print(f"  - {problem}")
        return 1
    print(
        "worksheet: PASS (every case laid out as Metric | Run A | Run B with each metric stated "
        "once and wrapped in the comparison layout, and every case re-computed from the page's "
        "own figures: cost per usable clip, no usable clips at zero qualifying, ranking "
        "withheld on a missing score and the range the price lies between printed and checked; "
        "the count of unscored clips that would tie the runs, and the count that would change "
        "the cheaper run, re-derived from the same figures and carried in the panel and the "
        "take-away text; the written-out arithmetic panel agrees with the tables it is written "
        "from; no form, no script, no storage and no external address)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
