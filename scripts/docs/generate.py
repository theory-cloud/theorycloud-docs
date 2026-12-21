#!/usr/bin/env python3
"""Generate the machine-readable outputs from the contract's ingestible set.

Four files are written from the same corpus:

    llms.txt        the index: one line per document, title, path and summary
    llms-full.txt   the corpus itself, in full, in path order
    search.json     the documents with their titles, summaries and headings
    faq.json        the questions the documents answer in their own Questions sections

Nothing here reads the clock, the environment or a random source: the same corpus produces the
same bytes, so `--check` can fail a build whose committed outputs do not match their sources.
Nobody edits these four files by hand.

The FAQ is the one output whose source is an author's convention rather than a file listing:
a document contributes questions only from a `## Questions` section whose `###` headings are
the questions and whose following paragraph is the answer. While no document has one, the FAQ
is legitimately empty and says so — an empty answer is not invented to fill a schema.

Usage:
    python3 scripts/docs/generate.py --write [--root DIR]
    python3 scripts/docs/generate.py --check [--root DIR]
Exit codes:
    0  written, or every committed output already matches
    1  a committed output is missing or stale, or the corpus is unusable
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import yamlish  # noqa: E402

GENERATED = ("faq.json", "llms-full.txt", "llms.txt", "search.json")
QUESTION_SECTIONS = ("questions", "faq", "frequently asked questions")
SCHEMA = "theorycloud_docs_machine_readable.v1"


def output_paths(root: Path) -> list[Path]:
    return [root / name for name in GENERATED]


def contract(root: Path) -> dict:
    return yamlish.load(root / "docs" / "_contract.yaml")


def ingestible_paths(root: Path, contract_document: dict) -> list[Path]:
    """The fixed ingestible set plus anything a sanctioned pattern matches, in path order."""
    paths: dict[str, Path] = {}
    for entry in contract_document.get("fixed_ingestible") or []:
        path = root / entry
        if not path.is_file():
            raise SystemExit(
                f"generate: FAIL (fixed_ingestible names {entry}, which is not a file)"
            )
        paths[entry] = path
    for pattern in contract_document.get("sanctioned_optional_ingestible") or []:
        for path in sorted(root.glob(pattern)):
            if path.is_file() and "__pycache__" not in path.parts:
                paths.setdefault(str(path.relative_to(root)), path)
    return [paths[key] for key in sorted(paths)]


def title_of(text: str, fallback: str) -> str:
    for line in text.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return fallback


def summary_of(text: str) -> str:
    paragraph: list[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            if paragraph:
                break
            continue
        if not stripped:
            if paragraph:
                break
            continue
        paragraph.append(stripped)
    return " ".join(paragraph)


def headings_of(text: str) -> list[str]:
    return [line.lstrip("#").strip() for line in text.splitlines() if re.match(r"^#{2,6}\s", line)]


def questions_of(text: str) -> list[dict]:
    """Questions from a document's own Questions section, in the order they appear."""
    found: list[dict] = []
    in_section = False
    question: str | None = None
    answer: list[str] = []

    def flush() -> None:
        nonlocal question, answer
        if question is not None:
            found.append({"question": question, "answer": " ".join(answer).strip()})
        question = None
        answer = []

    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("## "):
            flush()
            in_section = stripped[3:].strip().lower() in QUESTION_SECTIONS
            continue
        if stripped.startswith("### ") and in_section:
            flush()
            question = stripped[4:].strip()
            continue
        if question is not None and stripped and not stripped.startswith("#"):
            answer.append(stripped)
    flush()
    return found


def digest(text: str) -> str:
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


def render(root: Path) -> dict[str, str]:
    contract_document = contract(root)
    documents = []
    for path in ingestible_paths(root, contract_document):
        relative = str(path.relative_to(root))
        text = path.read_text(encoding="utf-8")
        documents.append(
            {
                "path": relative,
                "title": title_of(text, relative),
                "summary": summary_of(text),
                "headings": headings_of(text),
                "text": text,
                "questions": questions_of(text),
            }
        )

    index_lines = [
        "# Theory Cloud documentation",
        "",
        "> The machine-readable index of the documentation corpus.",
        "",
        "Every entry is a document named in docs/_contract.yaml as ingestible. The full text of",
        "each one is in llms-full.txt; the structure is in search.json and the questions the",
        "documents answer are in faq.json.",
        "",
        "## Documents",
        "",
    ]
    for document in documents:
        index_lines.append(f"- [{document['title']}]({document['path']}): {document['summary']}")
    index_lines.append("")
    llms_index = "\n".join(index_lines)

    full_parts = [
        "# Theory Cloud documentation — full corpus",
        "",
        "The complete text of every ingestible document, in path order. Generated from the",
        "same corpus as llms.txt; do not edit by hand.",
        "",
    ]
    for document in documents:
        full_parts.append(f"## {document['path']}")
        full_parts.append("")
        full_parts.append(document["text"].rstrip("\n"))
        full_parts.append("")
    llms_full = "\n".join(full_parts)

    search = {
        "schema": SCHEMA,
        "contractVersion": contract_document.get("contract_version"),
        "documents": [
            {
                "path": document["path"],
                "title": document["title"],
                "summary": document["summary"],
                "headings": document["headings"],
                "digest": digest(document["text"]),
            }
            for document in documents
        ],
    }

    questions = []
    for document in documents:
        for item in document["questions"]:
            questions.append(
                {
                    "question": item["question"],
                    "answer": item["answer"],
                    "source": document["path"],
                }
            )
    faq = {
        "schema": SCHEMA,
        "contractVersion": contract_document.get("contract_version"),
        "source": "the Questions section of each ingestible document",
        "questions": questions,
        "note": "An empty list means no ingestible document answers a question in its own Questions section yet.",
    }

    return {
        "faq.json": json.dumps(faq, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        "llms-full.txt": llms_full,
        "llms.txt": llms_index,
        "search.json": json.dumps(search, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=".")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true", help="write the outputs")
    mode.add_argument("--check", action="store_true", help="fail when a committed output is stale")
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    rendered = render(root)

    if args.write:
        for name, content in sorted(rendered.items()):
            (root / name).write_text(content, encoding="utf-8")
            print(f"generate: wrote {name} ({len(content.encode('utf-8'))} bytes)")
        return 0

    stale: list[str] = []
    for name, content in sorted(rendered.items()):
        path = root / name
        if not path.is_file():
            stale.append(f"{name}: missing; run python3 scripts/docs/generate.py --write")
            continue
        if path.read_text(encoding="utf-8") != content:
            stale.append(
                f"{name}: the committed file does not match its sources; "
                "run python3 scripts/docs/generate.py --write"
            )
    if stale:
        print("generate: FAIL")
        for item in stale:
            print(f"  - {item}")
        return 1
    print(f"generate: PASS ({len(rendered)} outputs match their sources)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
