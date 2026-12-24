"""The retrieval probe's own logic, checked offline.

The lab run belongs to Factory and the operator; what this repository can prove on its own is
that the probe reads a response the way it says it does, and refuses what it says it refuses —
an answer that cites a document outside the staged corpus, an abstention control that was
answered, an expected citation that never arrived, and a withdrawal that is still cited.

The suites in `tests/kt-eval/` are read here too, so a suite that drifts out of the format the
knowledge base replays fails this repository's own suite rather than the lab run.
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

from tests.support import REPO_ROOT, load_module

probe = load_module("scripts/docs/verify_kt_lab_retrieval.py")

SUITE = REPO_ROOT / "tests" / "kt-eval" / "theorycloud-docs-evaluation-set.v1.json"
WITHDRAWAL = REPO_ROOT / "tests" / "kt-eval" / "withdrawal-probe.v1.json"


def answered(*refs: str, text: str = "") -> dict:
    return {
        "kb_name": "theorycloud-docs",
        "abstained": False,
        "results": [
            {"source_ref": ref, "content": text or f"text for {ref}"} for ref in refs
        ],
    }


def abstained(reason: str = "low_confidence") -> dict:
    return {
        "kb_name": "theorycloud-docs",
        "abstained": True,
        "abstention_reason": reason,
        "results": [],
    }


class TestTheSuitesThemselves(unittest.TestCase):
    def test_the_evaluation_set_is_a_suite_the_knowledge_base_can_replay(self) -> None:
        suite = probe.load_suite(SUITE)
        self.assertEqual("theorycloud-docs", suite["kb_name"])
        self.assertGreaterEqual(len(suite["queries"]), 30)
        for query in suite["queries"]:
            self.assertTrue(query.get("query"), query)
            self.assertTrue(query.get("id"), query)
            self.assertTrue(query.get("query_class"), query)
            self.assertEqual("theorycloud-docs", query.get("kb_name"), query["id"])

    def test_every_expected_source_ref_is_a_staged_corpus_path(self) -> None:
        suite = probe.load_suite(SUITE)
        for query in suite["queries"]:
            for ref in query.get("expected_source_ref_substrings", []):
                self.assertTrue(ref.startswith("docs/"), (query["id"], ref))
                self.assertTrue(ref.endswith(".md"), (query["id"], ref))

    def test_the_set_carries_both_usage_and_abstention_controls(self) -> None:
        suite = probe.load_suite(SUITE)
        expect_abstention = [
            query for query in suite["queries"] if query.get("expect_abstention") is True
        ]
        expect_answer = [query for query in suite["queries"] if not query.get("expect_abstention")]
        self.assertGreaterEqual(len(expect_abstention), 4)
        self.assertGreaterEqual(len(expect_answer), 20)

    def test_the_guide_pages_are_all_covered_by_a_usage_question(self) -> None:
        suite = probe.load_suite(SUITE)
        cited = {
            ref
            for query in suite["queries"]
            for ref in query.get("expected_source_ref_substrings", [])
        }
        staged = {
            probe_result
            for probe_result in (
                "docs/" + path.relative_to(REPO_ROOT).as_posix()
                for path in (REPO_ROOT / "guide").glob("*.md")
            )
        }
        self.assertEqual(sorted(staged - cited), [])

    def test_the_withdrawal_probe_names_one_document_and_both_phases(self) -> None:
        suite = probe.load_suite(WITHDRAWAL)
        self.assertTrue(suite["withdrawn_source_ref"].startswith("docs/"))
        phases = {query.get("phase") for query in suite["queries"]}
        self.assertEqual({"before", "after"}, phases)
        for query in suite["queries"]:
            if query["phase"] == "after" and query.get("forbid_source_ref_substrings"):
                self.assertEqual(
                    [suite["withdrawn_source_ref"]], query["forbid_source_ref_substrings"]
                )


class TestTheEvaluator(unittest.TestCase):
    def suite(self, *queries: dict) -> dict:
        return {"name": "test", "kb_name": "theorycloud-docs", "queries": list(queries)}

    def test_an_expected_citation_passes(self) -> None:
        suite = self.suite(
            {"id": "q1", "query": "how?", "expected_source_ref_substrings": ["docs/index.md"]}
        )
        problems, summary = probe.evaluate(suite, {"q1": answered("docs/index.md#offer")})
        self.assertEqual([], problems)
        self.assertEqual(1, summary["questions"])

    def test_negative_a_missing_citation_fails(self) -> None:
        suite = self.suite(
            {"id": "q1", "query": "how?", "expected_source_ref_substrings": ["docs/index.md"]}
        )
        problems, _ = probe.evaluate(suite, {"q1": answered("docs/worksheet.md")})
        self.assertTrue(any("no result cites" in item for item in problems), problems)

    def test_negative_a_ref_outside_the_staged_corpus_fails(self) -> None:
        suite = self.suite({"id": "q1", "query": "how?", "expect_abstention": False})
        for ref in ("keybank/docs/loans.md", "apps/theorycloud/docs/index.md", "/docs/index.md"):
            problems, _ = probe.evaluate(suite, {"q1": answered(ref)})
            self.assertTrue(
                any("outside the staged corpus" in item for item in problems), (ref, problems)
            )

    def test_negative_another_modules_answer_fails(self) -> None:
        suite = self.suite({"id": "q1", "query": "how?", "expect_abstention": False})
        response = answered("docs/index.md")
        response["kb_name"] = "keybank"
        problems, _ = probe.evaluate(suite, {"q1": response})
        self.assertTrue(any("another module" in item for item in problems), problems)

    def test_negative_an_answered_abstention_control_fails(self) -> None:
        suite = self.suite({"id": "q1", "query": "how?", "expect_abstention": True})
        problems, _ = probe.evaluate(suite, {"q1": answered("docs/index.md")})
        self.assertTrue(any("expected an abstention" in item for item in problems), problems)

    def test_an_abstention_control_that_declines_passes(self) -> None:
        suite = self.suite({"id": "q1", "query": "how?", "expect_abstention": True})
        problems, summary = probe.evaluate(suite, {"q1": abstained()})
        self.assertEqual([], problems)
        self.assertEqual(1, summary["abstention_controls"])

    def test_negative_an_abstention_where_an_answer_was_expected_fails(self) -> None:
        suite = self.suite(
            {"id": "q1", "query": "how?", "expected_source_ref_substrings": ["docs/index.md"]}
        )
        problems, _ = probe.evaluate(suite, {"q1": abstained("off_topic")})
        self.assertTrue(any("the module abstained" in item for item in problems), problems)

    def test_negative_a_withdrawn_document_that_is_still_cited_fails(self) -> None:
        suite = self.suite(
            {"id": "q1", "query": "who helps?", "forbid_source_ref_substrings": ["docs/a.md"]}
        )
        problems, _ = probe.evaluate(suite, {"q1": answered("docs/a.md")})
        self.assertTrue(any("still cites the withdrawn" in item for item in problems), problems)

    def test_a_withdrawn_document_that_is_gone_passes(self) -> None:
        suite = self.suite(
            {"id": "q1", "query": "who helps?", "forbid_source_ref_substrings": ["docs/a.md"]}
        )
        problems, _ = probe.evaluate(suite, {"q1": abstained()})
        self.assertEqual([], problems)

    def test_negative_expected_text_that_did_not_come_back_fails(self) -> None:
        suite = self.suite(
            {
                "id": "q1",
                "query": "what would it cost?",
                "expected_source_ref_substrings": ["docs/a.md"],
                "expected_text_substrings": ["unknown"],
            }
        )
        problems, _ = probe.evaluate(suite, {"q1": answered("docs/a.md", text="it costs $5")})
        self.assertTrue(any("no returned text carries" in item for item in problems), problems)

    def test_expected_text_in_any_result_passes(self) -> None:
        suite = self.suite(
            {
                "id": "q1",
                "query": "what would it cost?",
                "expected_source_ref_substrings": ["docs/a.md"],
                "expected_text_substrings": ["unknown"],
            }
        )
        problems, _ = probe.evaluate(
            suite, {"q1": answered("docs/a.md", text="What hosting would cost is unknown.")}
        )
        self.assertEqual([], problems)

    def test_negative_a_question_with_no_response_fails(self) -> None:
        suite = self.suite({"id": "q1", "query": "how?"})
        problems, _ = probe.evaluate(suite, {})
        self.assertTrue(any("no response was collected" in item for item in problems), problems)

    def test_a_phase_selects_only_its_questions(self) -> None:
        suite = self.suite(
            {"id": "before", "query": "a", "phase": "before", "expect_abstention": False},
            {"id": "after", "query": "b", "phase": "after", "expect_abstention": True},
        )
        problems, summary = probe.evaluate(
            suite, {"before": answered("docs/a.md"), "after": abstained()}, phase="after"
        )
        self.assertEqual([], problems)
        self.assertEqual(1, summary["questions"])

    def test_negative_a_phase_nothing_matches_fails(self) -> None:
        suite = self.suite({"id": "before", "query": "a", "phase": "before"})
        problems, _ = probe.evaluate(suite, {}, phase="after")
        self.assertTrue(any("matches phase" in item for item in problems), problems)


class TestTheStagedRefGrammar(unittest.TestCase):
    """A citation is a canonical path inside the staged corpus, not just a prefix match.

    `docs/../other-module/x.md` starts with `docs/` and still resolves outside the staged
    corpus, so the staged-corpus rule is a path check on the ref's shape rather than a
    string prefix: no `..`, no `.`, no empty segment, no leading `/` and no backslash. The
    question here names no expected citation, so the missing-citation rule cannot be what
    catches a traversal-shaped ref — the ref rule alone has to.
    """

    QUERY = {"id": "q1", "query": "how?", "expect_abstention": False}

    def problems(self, ref: str) -> list[str]:
        return probe.check_response(self.QUERY, answered(ref), "theorycloud-docs")

    def test_the_staged_ref_helper_accepts_a_canonical_staged_document(self) -> None:
        for ref in ("docs/index.md", "docs/guide/task.md", "docs/index.md#offer"):
            self.assertTrue(probe.is_canonical_staged_ref(ref), ref)

    def test_negative_the_staged_ref_helper_refuses_a_non_canonical_path(self) -> None:
        for ref in (
            "docs/../other-module/x.md",
            "docs/guide/../../escape.md",
            "docs//index.md",
            "docs/./index.md",
            "/docs/index.md",
            "docs\\guide\\task.md",
            "docs/guide/",
            "",
            "guide/task.md",
        ):
            self.assertFalse(probe.is_canonical_staged_ref(ref), ref)

    def test_negative_a_traversal_shaped_ref_is_outside_the_staged_corpus(self) -> None:
        for ref in (
            "docs/../other-module/x.md",
            "docs/guide/../../escape.md",
            "docs//index.md",
            "docs/./index.md",
            "/docs/index.md",
        ):
            problems = self.problems(ref)
            self.assertEqual(1, len(problems), (ref, problems))
            self.assertTrue(
                any("outside the staged corpus" in item for item in problems), (ref, problems)
            )

    def test_a_canonical_staged_ref_raises_no_problem(self) -> None:
        self.assertEqual([], self.problems("docs/guide/task.md"))


class TestTheCommandTransport(unittest.TestCase):
    def test_a_command_is_run_once_per_question_with_the_query_filled_in(self) -> None:
        suite = {
            "name": "test",
            "kb_name": "theorycloud-docs",
            "queries": [
                {"id": "first", "query": "one?"},
                {"id": "second", "query": "two?"},
            ],
        }
        transport = (
            f"{sys.executable} -c "
            "\"import json,sys;print(json.dumps({'kb_name':'theorycloud-docs',"
            "'abstained':False,'results':[{'source_ref':'docs/'+sys.argv[1]+'.md'}]}))\" "
            "{query_id}"
        )
        collected = probe.collect(suite, transport)
        self.assertEqual(["first", "second"], sorted(collected))
        for identifier in ("first", "second"):
            problems, _ = probe.evaluate(
                {"name": "t", "kb_name": "theorycloud-docs", "queries": [suite["queries"][0]]},
                {identifier: collected[identifier]},
            )
            self.assertFalse(
                any("outside the staged corpus" in item for item in problems), problems
            )

    def test_negative_a_transport_that_fails_is_recorded_not_raised(self) -> None:
        suite = {"name": "test", "queries": [{"id": "q1", "query": "?"}]}
        transport = f"{sys.executable} -c \"import sys;sys.exit(4)\""
        collected = probe.collect(suite, transport)
        self.assertIn("exited 4", collected["q1"]["error"])
        problems, _ = probe.evaluate(suite, collected)
        self.assertTrue(problems, "a failed transport has to fail the check")


class TestTheCommandLine(unittest.TestCase):
    def write(self, directory: Path, name: str, payload: dict) -> Path:
        path = directory / name
        path.write_text(json.dumps(payload), encoding="utf-8")
        return path

    def test_negative_no_transport_and_no_responses_exits_two(self) -> None:
        self.assertEqual(2, probe.main(["--suite", str(SUITE)]))

    def test_a_responses_file_is_checked_and_reported(self) -> None:
        suite = probe.load_suite(WITHDRAWAL)
        responses = {
            "withdrawal-recovery-before": answered("docs/guide/recovery.md"),
            "withdrawal-recovery-after": abstained(),
            "withdrawal-unaffected-control": answered("docs/ethos.md"),
        }
        with tempfile.TemporaryDirectory() as tmp:
            path = self.write(Path(tmp), "responses.json", responses)
            report = Path(tmp) / "report.json"
            code = probe.main(["--suite", str(WITHDRAWAL), "--responses", str(path),
                               "--report", str(report)])
            self.assertEqual(0, code)
            document = json.loads(report.read_text(encoding="utf-8"))
            self.assertEqual([], document["problems"])
            self.assertEqual(suite["kb_name"], document["summary"]["kb_name"])

    def test_the_after_phase_reports_a_failure_when_the_document_is_still_cited(self) -> None:
        responses = {
            "withdrawal-recovery-after": answered("docs/guide/recovery.md"),
            "withdrawal-unaffected-control": answered("docs/ethos.md"),
        }
        with tempfile.TemporaryDirectory() as tmp:
            path = self.write(Path(tmp), "responses.json", responses)
            code = probe.main(
                ["--suite", str(WITHDRAWAL), "--responses", str(path), "--phase", "after"]
            )
            self.assertEqual(1, code)

    def test_a_list_shaped_responses_file_is_read_too(self) -> None:
        entries = [
            {"id": "withdrawal-recovery-before", "response": answered("docs/guide/recovery.md")},
            {"id": "withdrawal-recovery-after", "response": abstained()},
            {"id": "withdrawal-unaffected-control", "response": answered("docs/ethos.md")},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            path = self.write(Path(tmp), "responses.json", entries)
            self.assertEqual(
                0, probe.main(["--suite", str(WITHDRAWAL), "--responses", str(path)])
            )

    def test_negative_an_unreadable_suite_exits_one(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = self.write(Path(tmp), "suite.json", {"not": "a suite"})
            self.assertEqual(
                1, probe.main(["--suite", str(path), "--responses", str(path)])
            )


if __name__ == "__main__":
    unittest.main()
