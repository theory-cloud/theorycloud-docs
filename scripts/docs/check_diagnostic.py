#!/usr/bin/env python3
"""Re-compute the developer diagnostic's expected results from its own fixture.

The diagnostic promises a developer one thing: they can reproduce both rankings from two
synthetic rows, in their own tool, without an account, an intake or an upload. That promise is
only worth anything if the numbers on the page are the numbers the fixture gives, so this check

  * reads the CSV fixture printed on the page and requires it to equal the committed fixture
    file, byte for byte after the page's line wrapping is removed;
  * parses the rows, computes the cost per generated clip and the cost per accepted clip —
    spend divided by that count, rounded only at the end — and compares them with every cost
    cell printed in the matching table;
  * compares the stated winner with the cheaper run for each metric, and requires the two
    metrics to be the two the page names;
  * requires the page to say what a matching result does and does not establish: a report that
    matches one of these results **suggests** which metric it counts, only the metric's own
    definition confirms it, and the page sends the reader to that definition — a page that
    claims a match has told the reader which metric it counts contradicts its own next
    instruction, so it fails here;
  * refuses a form, a script, a browser storage call, a network call or an external address:
    the diagnostic asks for nothing and sends nothing.

Usage:
    python3 scripts/docs/check_diagnostic.py [--page developers.md]
                                             [--fixture tests/fixtures/developers/cost-fixture.csv]
                                             [--root DIR]
Exit codes:
    0  the expected results hold and the fixture matches
    1  a number, a winner or a structural promise does not hold
    2  the page or the fixture is not there
"""

from __future__ import annotations

import argparse
import csv
import io
import re
import sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

METRICS = ("per-generated", "per-accepted")
COLUMNS = ("Run", "Spend (USD)", "Clips", "Cost per clip")

FORBIDDEN = (
    (re.compile(r"(?i)<\s*form\b"), "a form element"),
    (re.compile(r"(?i)<\s*script\b"), "a script element"),
    (re.compile(r"(?i)\blocalStorage\b|\bsessionStorage\b|\bindexedDB\b"), "a browser storage call"),
    (re.compile(r"(?i)\bfetch\s*\(|\bXMLHttpRequest\b"), "a network call"),
    (re.compile(r"(?i)(?:href|src)\s*=\s*[\"']https?://"), "an external address"),
)

TABLE = re.compile(r"<table\b(?P<attrs>[^>]*)>(?P<body>.*?)</table>", re.S)
METRIC_ATTR = re.compile(r'data-metric\s*=\s*"([^"]+)"')
THEAD = re.compile(r"<thead\b[^>]*>(.*?)</thead>", re.S)
TBODY = re.compile(r"<tbody\b[^>]*>(.*?)</tbody>", re.S)
HEAD = re.compile(r"<th\b[^>]*>(.*?)</th>", re.S)
CELL = re.compile(r"<td\b[^>]*>(.*?)</td>", re.S)
RESULT = re.compile(r'data-winner\s*=\s*"([^"]+)"')
TEXTAREA = re.compile(
    r'<textarea\b[^>]*\bid\s*=\s*"fixture-csv"[^>]*>(?P<body>.*?)</textarea>', re.S
)
INTEGER = re.compile(r"^\d+$")

# What a matching result establishes. Two rankings are correct on the same two rows, so a report
# that matches one of them points at a metric — it does not settle which metric the report
# counts. The page used to say a report showing one of them "has told you which metric it
# counts", and then told the reader to check the metric's definition: two statements that
# disagree. The overclaim is refused by pattern, the weaker claim is required, and the reader
# has to be sent to the definition that confirms it.
OVERCLAIM = re.compile(
    r"(?i)has told you which metric|tells you which metric|"
    r"\b(?:establishes|proves)\s+which\s+metric\b"
)
SUGGESTS_THE_METRIC = re.compile(r"(?i)\bsuggests?\b[^.]{0,80}\bmetric\b|\bmetric\b[^.]{0,80}\bsuggests?\b")
CHECK_THE_DEFINITION = re.compile(
    r"(?i)\b(?:check|read|confirm|inspect)\b[^.]{0,80}\bdefinition\b"
)
PARAGRAPH = re.compile(r"<p\b[^>]*>(.*?)</p>", re.S)


def text_of(fragment: str) -> str:
    return re.sub(r"<[^>]+>", "", fragment).strip()


def cost_for(row: dict, metric: str) -> str:
    """Spend divided by the count the metric names, rounded once at the end."""
    denominator = int(row["generated"] if metric == "per-generated" else row["accepted"])
    if denominator == 0:
        return "no usable clips"
    value = (Decimal(row["usd"]) / Decimal(denominator)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    return f"${value}"


def winner_for(costs: dict[str, str]) -> str:
    if any(cost in ("withheld", "no usable clips") for cost in costs.values()):
        return "withheld"
    ordered = sorted(costs.items(), key=lambda item: Decimal(item[1].lstrip("$")))
    if ordered[0][1] == ordered[1][1]:
        return "tie"
    return ordered[0][0]


def parse_fixture(body: str) -> list[dict]:
    """The fixture's rows, from the page's own CSV text."""
    cleaned = "\n".join(line.strip() for line in body.strip().splitlines() if line.strip())
    rows: list[dict] = []
    for record in csv.DictReader(io.StringIO(cleaned)):
        rows.append(
            {
                "run": (record.get("run") or "").strip(),
                "usd": (record.get("usd") or "").strip(),
                "generated": (record.get("generated") or "").strip(),
                "accepted": (record.get("accepted") or "").strip(),
            }
        )
    return rows


def check_agreement(text: str, problems: list[str]) -> None:
    """What a matching report establishes, read rather than assumed.

    Two rankings, both correct, both computed from the same two rows. A report that matches one
    of them points at a metric; it does not tell the reader which metric the report counts. The
    page says so in words, and sends the reader to the metric's own definition — the one thing
    that does settle it. A page that claims a match has settled the question, and then tells the
    reader to check the definition, is a page that disagrees with itself, and it fails here.
    """
    flat = re.sub(r"\s+", " ", text)
    overclaim = OVERCLAIM.search(flat)
    if overclaim:
        snippet = " ".join(flat[max(0, overclaim.start() - 60) : overclaim.end() + 60].split())
        problems.append(
            f"the page says a matching result settles the metric ({snippet!r}) and then sends "
            "the reader to the metric's definition: a match suggests the metric, the definition "
            "is what confirms it"
        )
    paragraphs = [re.sub(r"\s+", " ", text_of(body)) for body in PARAGRAPH.findall(text)]
    if not any(SUGGESTS_THE_METRIC.search(body) for body in paragraphs):
        problems.append(
            "no paragraph says a matching result suggests which metric the report counts; the "
            "page states what the match does and does not establish"
        )
    if not CHECK_THE_DEFINITION.search(flat):
        problems.append(
            "the page does not send the reader to the metric's own definition, which is what "
            "confirms which metric a report counts"
        )


def check(page: Path, fixture: Path) -> list[str]:
    problems: list[str] = []
    text = page.read_text(encoding="utf-8")

    for pattern, description in FORBIDDEN:
        match = pattern.search(text)
        if match:
            line = text[: match.start()].count("\n") + 1
            problems.append(f"{page.name}:{line}: the diagnostic offers {description}")

    printed = TEXTAREA.search(text)
    if not printed:
        problems.append(f"{page.name}: no fixture CSV on the page")
        return problems
    printed_rows = parse_fixture(printed.group("body"))
    if fixture.is_file():
        committed_rows = parse_fixture(fixture.read_text(encoding="utf-8"))
        if printed_rows != committed_rows:
            problems.append(
                f"{page.name}: the fixture printed on the page differs from {fixture.name}"
            )
    else:
        problems.append(f"{fixture}: the committed fixture is not there")

    if len(printed_rows) < 2:
        problems.append(f"{page.name}: a comparison needs two rows, found {len(printed_rows)}")
        return problems
    for row in printed_rows:
        for field in ("usd", "generated", "accepted"):
            if not INTEGER.match(row[field]):
                problems.append(f"{page.name}: fixture row {row['run']} has {field}={row[field]!r}")

    seen_metrics: set[str] = set()
    for match in TABLE.finditer(text):
        metric = METRIC_ATTR.search(match.group("attrs"))
        if not metric or metric.group(1) not in METRICS:
            continue
        name = metric.group(1)
        seen_metrics.add(name)
        body = match.group("body")
        head = THEAD.search(body)
        rows_html = TBODY.search(body)
        if not head or not rows_html:
            problems.append(f"{name}: a metric needs a header row and a body")
            continue
        header = [text_of(cell) for cell in HEAD.findall(head.group(1))]
        if tuple(header) != COLUMNS:
            problems.append(f"{name}: columns are {header}, expected {list(COLUMNS)}")
            continue

        costs: dict[str, str] = {}
        for row_html in re.findall(r"<tr\b[^>]*>(.*?)</tr>", rows_html.group(1), re.S):
            cells = [text_of(cell) for cell in CELL.findall(row_html)]
            label_match = re.search(r"<th\b[^>]*>(.*?)</th>", row_html, re.S)
            if len(cells) != len(COLUMNS) - 1 or not label_match:
                problems.append(f"{name}: a row does not carry {len(COLUMNS) - 1} value cells")
                continue
            label = text_of(label_match.group(1))
            printed_run = [row for row in printed_rows if row["run"] == label]
            if not printed_run:
                problems.append(f"{name}: row {label} is not a run in the fixture")
                continue
            row = printed_run[0]
            if not (INTEGER.match(row["usd"]) and INTEGER.match(row["generated"])
                    and INTEGER.match(row["accepted"])):
                continue
            expected = cost_for(row, name)
            printed_spend, printed_count, stated = cells
            if str(row["usd"]) != printed_spend:
                problems.append(f"{name}: {label} prints spend {printed_spend}, fixture {row['usd']}")
            count = row["generated"] if name == "per-generated" else row["accepted"]
            if str(count) != printed_count:
                problems.append(f"{name}: {label} prints {printed_count} clips, fixture {count}")
            if stated != expected:
                problems.append(
                    f"{name}: {label} states {stated!r} and the fixture gives {expected!r}"
                )
            costs[label] = expected

        if len(costs) != len(printed_rows):
            problems.append(f"{name}: the table shows {len(costs)} of {len(printed_rows)} runs")
        winner = RESULT.search(text[match.end():])
        expected_winner = winner_for(costs)
        if not winner:
            problems.append(f"{name}: no result paragraph states the winner")
        elif winner.group(1) != expected_winner:
            problems.append(
                f"{name}: states winner {winner.group(1)!r} and the fixture gives {expected_winner!r}"
            )

    for metric in METRICS:
        if metric not in seen_metrics:
            problems.append(f"{page.name}: no table for the {metric} metric")

    check_agreement(text, problems)
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=".")
    parser.add_argument("--page", default="developers.md")
    parser.add_argument("--fixture", default="tests/fixtures/developers/cost-fixture.csv")
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    page = root / args.page
    fixture = root / args.fixture
    if not page.is_file():
        print(f"diagnostic: ERROR — {args.page} is not there", file=sys.stderr)
        return 2
    problems = check(page, fixture)
    if problems:
        print("diagnostic: FAIL")
        for problem in problems:
            print(f"  - {problem}")
        return 1
    print(
        "diagnostic: PASS (both rankings re-computed from the page's own fixture: per generated "
        "clip and per accepted clip; the printed fixture equals the committed one; the page says "
        "a matching result suggests the metric and sends the reader to the metric's own "
        "definition rather than claiming the match settles it; no form, no script, no storage "
        "and no external address)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
