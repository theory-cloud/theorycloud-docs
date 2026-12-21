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
  ``CLAIM_PATTERNS`` below;
* a statement that touches a restricted shape (host support, cost, availability, support path)
  carrying any label other than ``unavailable`` while the operator's dated claim inventory is
  not accepted.

Text inside a ``<pre>`` block is quoted material — the Ethos, the fixture, a take-away — and
is not scanned for capability claims; quoted text asserts nothing of its own.

Usage:
    python3 scripts/docs/lint_claims.py [--root DIR]
Exit codes:
    0  every capability claim is labelled, dated, evidenced and recorded
    1  an unlabelled claim, a label or evidence mismatch, or an inventory disagreement
    2  the claim inventory is missing or unreadable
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
PRE_BLOCK = re.compile(r"<pre\b.*?</pre>", re.DOTALL)
FRONT_MATTER = re.compile(r"\A---\r?\n.*?\r?\n---\r?\n", re.DOTALL)
TAG = re.compile(r"<[^>]+>")
ISO_DATE = re.compile(r"\A\d{4}-\d{2}-\d{2}\Z")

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
        "an availability claim",
        re.compile(r"\bis (?:now )?available\b", re.IGNORECASE),
    ),
    (
        "a cost or pricing claim",
        re.compile(
            r"\b(?:free trial|free tier|pricing|per month|per seat|starts at \$|from \$|costs \$)",
            re.IGNORECASE,
        ),
    ),
    (
        "a host-support claim",
        re.compile(
            r"\bworks with (?:claude|chatgpt|cursor|copilot|gemini|windsurf)\b"
            r"|\b(?:supported|compatible) (?:host|assistant|client|model)s?\b",
            re.IGNORECASE,
        ),
    ),
    (
        "a service-level claim",
        re.compile(r"\b(?:uptime|sla|99\.9|guaranteed)\b", re.IGNORECASE),
    ),
    (
        "a support-path claim",
        re.compile(
            r"\b(?:contact|email|reach|call) (?:us|support|sales)\b"
            r"|\bsupport (?:is )?available\b",
            re.IGNORECASE,
        ),
    ),
)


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


def pages(root: Path) -> list[Path]:
    """The pages the site serves: every tracked Markdown file with Jekyll front matter."""
    found = []
    for path in sorted(root.rglob("*.md")):
        relative = path.relative_to(root).as_posix()
        if relative.startswith((".git/", "_site/", "vendor/", "node_modules/")):
            continue
        if relative.startswith("tests/") or relative.startswith("gov-infra/"):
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


def prose(text: str) -> str:
    """The page's own visible prose: no front matter, no quoted block, no markup."""
    text = FRONT_MATTER.sub("", text)
    text = PRE_BLOCK.sub(" ", text)
    text = TAG.sub(" ", text)
    return re.sub(r"[ \t]+", " ", text)


def check(root: Path) -> tuple[list[str], dict]:
    inventory = load_inventory(root)
    problems: list[str] = []
    recorded = {entry["id"]: entry for entry in inventory["claims"]}
    seen: dict[str, str] = {}
    carried: set[str] = set()
    unaccepted = not inventory["operator_claim_inventory_accepted"]

    for path in pages(root):
        relative = path.relative_to(root).as_posix()
        text = path.read_text(encoding="utf-8")

        # Unlabelled capability statements: blank every claim region's *markup* out of the
        # prose first, so a claim inside its own region is never reported as unlabelled.
        without_regions = REGION.sub(" ", text)
        visible = prose(without_regions)
        for reason, pattern in CLAIM_PATTERNS:
            for hit in pattern.finditer(visible):
                snippet = " ".join(visible[max(0, hit.start() - 40) : hit.end() + 40].split())
                problems.append(
                    f"{relative}: an unlabelled capability claim ({reason}): …{snippet}… "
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
            if unaccepted:
                for shape in shapes:
                    if region["labels"] and region["labels"][0] != RESTRICTED_LABEL:
                        problems.append(
                            f"{relative}: claim {claim_id} touches the restricted shape {shape} "
                            f"and carries {region['labels'][0]!r}; while the operator's dated "
                            f"claim inventory is not accepted it may carry {RESTRICTED_LABEL!r} "
                            "only"
                        )

    for claim_id, entry in sorted(recorded.items()):
        if claim_id not in carried:
            problems.append(
                f"docs/claims.yaml records {claim_id} against {entry['page']}, and no page "
                "carries that claim region"
            )

    summary = {
        "pages": [path.relative_to(root).as_posix() for path in pages(root)],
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
        print("claims: the claim inventory is missing or unreadable")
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
        f"{str(summary['operator_claim_inventory_accepted']).lower()}; "
        "no capability statement outside a labelled region)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
