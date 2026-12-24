#!/usr/bin/env python3
"""Verify retrieval from the knowledge base against a suite of questions.

Publishing a corpus proves only that the publish succeeded. Whether the knowledge base can then
answer from it — and whether it declines what the corpus does not cover — is a separate claim,
and this is the program that checks it. It is deliberately transport-agnostic: the caller
supplies the responses, either as a file of already-collected response bodies or through a
command it names itself, so nothing here hardcodes an endpoint, a profile, an account or a
credential.

Two rules run over every response, whatever the question asked:

* a returned `source_ref` must be a canonical path inside `docs/`, the prefix the bundle
  stages its documents under, so a unit from another module — or a partner's corpus — fails
  the check rather than quietly passing as an answer. Prefix alone is not enough: a
  traversal-shaped ref such as `docs/../other-module/x.md` starts with `docs/` and still
  resolves outside the staged corpus, so the ref is normalized and its segments checked,
  and anything with a `..`, a `.`, an empty segment, a leading `/` or a backslash is
  refused; and
* the `kb_name` a response reports must be the module the suite names.

Per question, the suite states what it expects: an answer citing a named staged document, an
abstention, or — for a withdrawal check — that a withdrawn document is not cited any more.

Usage:
    python3 scripts/docs/verify_kt_lab_retrieval.py --suite tests/kt-eval/<set>.json \\
        --responses responses.json
    python3 scripts/docs/verify_kt_lab_retrieval.py --suite tests/kt-eval/<set>.json \\
        --command "<transport command taking {query_id} and {query}>" [--phase before|after]
Exit codes:
    0  every question met its expectation
    1  a question did not, or the suite or a response was unreadable
    2  the arguments do not make a complete run
"""

from __future__ import annotations

import argparse
import json
import posixpath
import shlex
import subprocess
import sys
from pathlib import Path

STAGED_PREFIX = "docs/"
DEFAULT_KB = "theorycloud-docs"


def is_canonical_staged_ref(ref: str) -> bool:
    """Whether a cited ref is a canonical path inside the staged corpus.

    `STAGED_PREFIX` alone is a string prefix, and a traversal-shaped ref such as
    `docs/../other-module/x.md` starts with it while resolving outside the staged corpus.
    The ref is therefore required to be an already-normalized relative path under the
    prefix: no leading `/`, no backslash, no `.` or `..` segment and no empty segment, which
    together refuse an escape, a climb, a doubled slash and a current-directory segment.
    """
    if not isinstance(ref, str) or not ref:
        return False
    if ref.startswith("/") or "\\" in ref:
        return False
    if not ref.startswith(STAGED_PREFIX):
        return False
    if posixpath.normpath(ref) != ref:
        return False
    return not any(segment in ("", ".", "..") for segment in ref.split("/"))


def load_suite(path: Path) -> dict:
    document = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(document, dict) or not isinstance(document.get("queries"), list):
        raise ValueError(f"{path}: a suite is a mapping with a queries list")
    return document


def load_responses(path: Path) -> dict[str, dict]:
    """Read a responses file: either {id: response} or [{"id": ..., "response": ...}]."""
    document = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(document, dict):
        return {str(key): value for key, value in document.items()}
    if isinstance(document, list):
        collected: dict[str, dict] = {}
        for entry in document:
            if not isinstance(entry, dict) or "id" not in entry:
                raise ValueError(f"{path}: a response entry names no id")
            collected[str(entry["id"])] = entry.get("response", entry)
        return collected
    raise ValueError(f"{path}: a responses file is a mapping or a list")


def results_of(response: dict) -> list[dict]:
    for key in ("results", "units"):
        value = response.get(key)
        if isinstance(value, list):
            return [item for item in value if isinstance(item, dict)]
    return []


def source_refs(response: dict) -> list[str]:
    return [
        str(result.get("source_ref", ""))
        for result in results_of(response)
        if result.get("source_ref")
    ]


def response_text(response: dict) -> str:
    """Every piece of text a result carries, joined, for the expected-text rule."""
    parts: list[str] = []
    for result in results_of(response):
        for key in ("title", "summary", "snippet", "content"):
            value = result.get(key)
            if isinstance(value, str):
                parts.append(value)
    return "\n".join(parts).lower()


def check_response(query: dict, response: dict, kb_name: str) -> list[str]:
    """Every way one response fails its question, as sentences."""
    problems: list[str] = []
    identifier = str(query.get("id") or query.get("query"))
    if not isinstance(response, dict):
        return [f"{identifier}: the response is not a JSON object"]
    if response.get("error"):
        return [f"{identifier}: the response carries an error: {response['error']}"]

    reported_kb = str(response.get("kb_name") or "").strip()
    if reported_kb and reported_kb.lower() != kb_name.lower():
        problems.append(
            f"{identifier}: the response reports kb_name {reported_kb!r}; the suite is about "
            f"{kb_name!r}, so this answer came from another module's corpus"
        )

    refs = source_refs(response)
    for ref in refs:
        if not is_canonical_staged_ref(ref):
            problems.append(
                f"{identifier}: a result cites {ref!r}, which is outside the staged corpus "
                f"prefix {STAGED_PREFIX!r}"
            )

    abstained = bool(response.get("abstained"))
    expected_abstention = query.get("expect_abstention")
    expected_refs = [str(item) for item in query.get("expected_source_ref_substrings", [])]
    forbidden_refs = [str(item) for item in query.get("forbid_source_ref_substrings", [])]
    expected_text = [str(item).lower() for item in query.get("expected_text_substrings", [])]

    if expected_abstention is True and not abstained:
        problems.append(
            f"{identifier}: expected an abstention and the module answered; a corpus that "
            "answers what it does not cover cannot be trusted on what it does"
        )
    if expected_abstention is False and abstained:
        reason = response.get("abstention_reason") or "no reason given"
        problems.append(f"{identifier}: expected an answer and the module abstained ({reason})")
    if not expected_abstention and expected_refs and abstained:
        problems.append(
            f"{identifier}: expected an answer citing {expected_refs} and the module abstained"
        )

    lowered = [ref.lower() for ref in refs]
    for expected in expected_refs:
        if not any(expected.lower() in ref for ref in lowered):
            problems.append(
                f"{identifier}: no result cites {expected!r}; the module returned {refs}"
            )
    for forbidden in forbidden_refs:
        if any(forbidden.lower() in ref for ref in lowered):
            problems.append(
                f"{identifier}: a result still cites the withdrawn document {forbidden!r}"
            )

    if expected_text:
        text = response_text(response)
        for fragment in expected_text:
            if fragment not in text:
                problems.append(
                    f"{identifier}: no returned text carries {fragment!r}, so the answer the "
                    "corpus states was not what came back"
                )
    return problems


def evaluate(suite: dict, responses: dict[str, dict], phase: str | None = None) -> tuple[list[str], dict]:
    """Problems and a summary over the whole suite."""
    kb_name = str(suite.get("kb_name") or DEFAULT_KB)
    problems: list[str] = []
    checked = 0
    abstentions = 0
    for query in suite["queries"]:
        if phase is not None and query.get("phase") != phase:
            continue
        identifier = str(query.get("id") or query.get("query"))
        checked += 1
        if identifier not in responses:
            problems.append(f"{identifier}: no response was collected for this question")
            continue
        if query.get("expect_abstention") is True:
            abstentions += 1
        problems.extend(check_response(query, responses[identifier], kb_name))
    if checked == 0:
        problems.append(f"no question in the suite matches phase {phase!r}")
    return problems, {
        "suite": suite.get("name"),
        "kb_name": kb_name,
        "phase": phase,
        "questions": checked,
        "abstention_controls": abstentions,
        "responses": len(responses),
    }


def collect(suite: dict, command: str, phase: str | None = None) -> dict[str, dict]:
    """Run the caller's transport once per question and collect the JSON it prints."""
    argv = shlex.split(command)
    kb_name = str(suite.get("kb_name") or DEFAULT_KB)
    collected: dict[str, dict] = {}
    for query in suite["queries"]:
        if phase is not None and query.get("phase") != phase:
            continue
        identifier = str(query.get("id") or query.get("query"))
        filled = [
            part.replace("{query_id}", identifier)
            .replace("{query}", str(query.get("query") or ""))
            .replace("{kb_name}", str(query.get("kb_name") or kb_name))
            for part in argv
        ]
        completed = subprocess.run(filled, capture_output=True, text=True, check=False)
        if completed.returncode != 0:
            collected[identifier] = {
                "kb_name": kb_name,
                "abstained": False,
                "error": f"the transport exited {completed.returncode}: {completed.stderr.strip()}",
            }
            continue
        try:
            collected[identifier] = json.loads(completed.stdout)
        except json.JSONDecodeError as error:
            collected[identifier] = {
                "kb_name": kb_name,
                "abstained": False,
                "error": f"the transport printed no JSON: {error}",
            }
    return collected


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--suite", required=True, help="the evaluation set to check against")
    parser.add_argument("--responses", default="", help="a JSON file of collected responses")
    parser.add_argument("--command", default="", help="a transport command to run per question")
    parser.add_argument("--phase", default="", help="only the questions marked with this phase")
    parser.add_argument("--report", default="", help="optional path to write the JSON report")
    args = parser.parse_args(argv)

    if not args.responses and not args.command:
        print(
            "kt-retrieval: REFUSED — supply --responses (already-collected response bodies) or "
            "--command (a transport to run per question). This program carries no endpoint and "
            "no credential of its own.",
            file=sys.stderr,
        )
        return 2

    phase = args.phase or None
    try:
        suite = load_suite(Path(args.suite))
        if args.command:
            responses = collect(suite, args.command, phase)
        else:
            responses = load_responses(Path(args.responses))
    except (OSError, ValueError) as error:
        print(f"kt-retrieval: FAIL ({error})")
        return 1

    problems, summary = evaluate(suite, responses, phase)
    if args.report:
        Path(args.report).write_text(
            json.dumps({"problems": problems, "summary": summary}, indent=2) + "\n",
            encoding="utf-8",
        )
    if problems:
        print("kt-retrieval: FAIL")
        for problem in problems:
            print(f"  - {problem}")
        return 1
    print(
        f"kt-retrieval: PASS ({summary['questions']} question(s) checked against "
        f"{summary['kb_name']!r}"
        + (f" in phase {summary['phase']!r}" if summary["phase"] else "")
        + f", {summary['abstention_controls']} abstention control(s); every cited document is "
        "inside the staged corpus, every expected citation arrived, and every control declined)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
