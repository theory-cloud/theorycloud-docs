#!/usr/bin/env python3
"""Re-compute the Framecheck worksheet's arithmetic from the page's own figures.

The worksheet makes three promises, and each of them is a claim about numbers a reader can
check with a pocket calculator:

  1. cost per usable clip is total spend divided by qualifying clips, rounded once at the end;
  2. a run with zero qualifying clips has **no usable clips** and no unit price — never $0.00,
     which would read as free when it means nothing qualified;
  3. a run with a missing score has no unit price of its own, and the case's ranking is
     withheld, because the count it would be computed from is not known.

So the arithmetic is not asserted in prose and it is not computed by a service: it is computed
here, from the numbers printed on the page, and compared with the numbers printed on the page.
A reader who divides the same two numbers gets the same answer, and a page that printed a wrong
one fails the build.

What is checked:

  * every table marked `data-case` has the columns the worksheet uses, and every run's cells
    parse as the kinds of value those columns hold;
  * a run never claims more scored or unscored clips than it produced;
  * each run's cost cell is what the rule gives: `$x.xx`, or the literal `no usable clips`, or
    the literal `withheld`;
  * the result paragraph for a case carries the `data-winner` the rule gives — the cheaper run,
    `tie`, or `withheld` when any run in the case has no price to compare;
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
    "Run",
    "Spend (USD)",
    "Clips produced",
    "Scored 4 or 5",
    "Not scored",
    "Cost per usable clip",
)

MONEY = re.compile(r"^\$(\d+\.\d\d)$")
INTEGER = re.compile(r"^\d+$")

TABLE = re.compile(r"<table\b(?P<attrs>[^>]*)>(?P<body>.*?)</table>", re.S)
THEAD = re.compile(r"<thead\b[^>]*>(.*?)</thead>", re.S)
TBODY = re.compile(r"<tbody\b[^>]*>(.*?)</tbody>", re.S)
CASE_ATTR = re.compile(r'data-case\s*=\s*"([^"]+)"')
HEAD = re.compile(r"<th\b[^>]*>(.*?)</th>", re.S)
CELL = re.compile(r"<td\b[^>]*>(.*?)</td>", re.S)
RESULT = re.compile(r'data-winner\s*=\s*"([^"]+)"')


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


def winner_for(rows: list[dict]) -> str:
    """The run with the lower cost per usable clip, or WITHHELD when the rule withholds it."""
    costs = {row["run"]: row["cost"] for row in rows}
    if any(value in (WITHHELD, NO_USABLE_CLIPS) for value in costs.values()):
        return WITHHELD
    ordered = sorted(costs.items(), key=lambda item: Decimal(item[1].lstrip("$")))
    if ordered[0][1] == ordered[1][1]:
        return "tie"
    return ordered[0][0]


def parse_case(name: str, body: str, problems: list[str]) -> list[dict]:
    head = THEAD.search(body)
    rows_html = TBODY.search(body)
    if not head or not rows_html:
        problems.append(f"case {name}: a case needs a header row and a body")
        return []
    header = [text_of(cell) for cell in HEAD.findall(head.group(1))]
    if tuple(header) != COLUMNS:
        problems.append(f"case {name}: columns are {header}, expected {list(COLUMNS)}")
        return []

    rows: list[dict] = []
    for index, row_html in enumerate(
        re.findall(r"<tr\b[^>]*>(.*?)</tr>", rows_html.group(1), re.S), start=1
    ):
        cells = [text_of(cell) for cell in CELL.findall(row_html)]
        if not cells:
            continue
        if len(cells) != len(COLUMNS) - 1:
            problems.append(f"case {name}: run {index} has {len(cells)} value cells")
            continue
        run = re.search(r"<th\b[^>]*>(.*?)</th>", row_html, re.S)
        label = text_of(run.group(1)) if run else f"row {index}"
        spend, produced, scored, unscored, cost = cells
        for label_name, value in (("spend", spend), ("produced", produced),
                                  ("scored", scored), ("not scored", unscored)):
            if not INTEGER.match(value):
                problems.append(f"case {name}: {label} {label_name} {value!r} is not a whole number")
        if not (INTEGER.match(spend) and INTEGER.match(produced)
                and INTEGER.match(scored) and INTEGER.match(unscored)):
            continue
        if int(scored) + int(unscored) > int(produced):
            problems.append(
                f"case {name}: {label} scores {scored} plus {unscored} unscored of {produced} produced"
            )
            continue
        rows.append(
            {
                "run": label,
                "spend": int(spend),
                "produced": int(produced),
                "scored": int(scored),
                "unscored": int(unscored),
                "cost": cost,
                "stated": cost,
            }
        )
    return rows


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
        "worksheet: PASS (every case re-computed from the page's own figures: cost per usable "
        "clip, no usable clips at zero qualifying, ranking withheld on a missing score; no form, "
        "no script, no storage and no external address)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
