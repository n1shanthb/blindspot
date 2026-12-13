import json
from pathlib import Path
import tempfile
from threading import Event
import unittest
from unittest.mock import patch

from blindspot import direct_reasoning as dr
from blindspot.engine import load_saved_investigation, run_live_investigation
from blindspot.evidence_store import EvidenceStore
from run_reasoning_diagnostics import gridpulse, main, plan_mode
from score_reasoning import score_reasoning
from verifier_v2 import verify_quote_span_strict

QUOTE = "The machine ran at 09:00."


def completed(body):
    return dict(status="completed", finish_reason="completed", output=json.dumps(body),
                usage=dict(input_tokens=10, output_tokens=20, total_tokens=30,
                           output_tokens_details=dict(reasoning_tokens=12)), elapsed_s=10)


def direct_row(qid="Q001", status="SATISFIED", citations=None):
    return dict(question_id=qid, status=status, reasoning_summary="The runtime log records operation.",
                decisive_distinction="Runtime log", missing_evidence=[], alternative_explanations=[],
                remaining_uncertainty="", citations=[dict(doc_id="D", quote=QUOTE, role="SUPPORT")]
                if citations is None else citations)


class ReasoningTests(unittest.TestCase):
    def test_original_questions(self):
        questions, _, _ = gridpulse()
        self.assertEqual(len(questions), 8)
        self.assertIn("(no firmware defect)", questions[3].original_text)
        self.assertIn("vs insulator flashover", questions[6].original_text)
        self.assertNotIn("maximum", questions[0].original_text)
        text = " Did at least one test run, and did every test run in 2024? "
        self.assertEqual(dr.prepare_questions(text)[0].original_text, text)

    def test_source_integrity(self):
        prefix = "identical start " * 7
        first, second = prefix + "accepted", prefix + "rejected"
        store = EvidenceStore({"D": {"raw": "x " * 7000 + first + "\n" + second}})
        a = store.admit_candidate("Q1", "D", first, "SUPPORT", "discovery")
        b = store.admit_candidate("Q1", "D", second, "OPPOSE", "discovery")
        store.admit_candidate("Q2", "D", first, "QUALIFICATION", "discovery")
        store.admit_candidate("Q1", "D", first, "CONTEXT", "discovery")
        self.assertNotEqual(a.span_id, b.span_id)
        self.assertEqual(len(store.all_links()), 4)
        self.assertIsNone(store.admit_candidate("Q1", "D", prefix+"invented", "SUPPORT", "test"))
        self.assertIsNone(store.admit_candidate("Q1", "OTHER", first, "SUPPORT", "test"))
        packet = store.build_source_packet("Q1", lambda _: True, len)
        self.assertEqual(len(packet["windows"]), 1)
        self.assertGreater(packet["windows"][0]["start"], 12000)
        self.assertIsNone(store.build_source_packet("Q1", lambda _: False, len))

    def test_raw_offsets_whitespace_and_ambiguity(self):
        raw = "Intro: A\n    B is here."
        result = verify_quote_span_strict(raw, "A B is here.")
        self.assertEqual(raw[result["raw_start"]:result["raw_end"]], "A\n    B is here.")
        self.assertEqual(result["kind"], "EXACT_NORMALIZED_WHITESPACE")
        self.assertFalse(verify_quote_span_strict("=== DOCUMENT D ===", "=== DOCUMENT D ===")["verified"])
        self.assertEqual(verify_quote_span_strict("repeat repeat", "repeat")["kind"], "AMBIGUOUS_MATCH")

    def run_direct(self, reply, question_count=1, **kwargs):
        docs = {"D": {"raw": QUOTE}}
        qs = [dr.InvestigationQuestion(f"Q{i+1:03d}", "Did it run?") for i in range(question_count)]
        with patch.object(dr.transport, "invoke", return_value=reply) as invoke:
            result = dr.run_evidence_investigation(qs, dr.archive_for(docs), docs, "", "test",
                                                   Path("."), dr.ReasoningConfig("direct"), **kwargs)
        return result, invoke

    def test_preserves_all_statuses(self):
        for status in ("SATISFIED", "CONTRADICTED", "UNRESOLVED", "INSUFFICIENT_CORPUS"):
            with self.subTest(status=status):
                result, invoke = self.run_direct(completed({"assessments": [direct_row(status=status)]}))
                row = result["certificates"][0]
                self.assertEqual(row["final_epistemic_status"], status)
                self.assertEqual(row["stage_cd_review"]["derived_status"], status)
                self.assertEqual(row["structured_challenges"], [])
                self.assertNotIn("reviewer_recommended_status", row["stage_cd_review"])
                self.assertEqual(invoke.call_count, 1)

    def test_invalid_and_failed_results(self):
        for reply, expected in [
            (completed({"assessments": [direct_row(citations=[])]}), "INTEGRITY_ERROR"),
            (completed({"assessments": [direct_row(), direct_row()]}), "INTEGRITY_ERROR"),
            (completed({"assessments": []}), "INTEGRITY_ERROR"),
            (dict(completed({"assessments": [direct_row()]}), status="client_error", error="hard deadline"),
             "EXECUTION_ERROR"),
        ]:
            with self.subTest(expected=expected, reply=reply):
                result, _ = self.run_direct(reply)
                row = result["certificates"][0]
                self.assertEqual(row["execution_state"], expected)
                self.assertIsNone(row["final_epistemic_status"])
                self.assertEqual(result["status"], "partial")

    def test_global_call_count_and_accounting(self):
        docs = {"D": {"raw": QUOTE}}
        qs = [dr.InvestigationQuestion(f"Q{i+1:03d}", "Did it run?") for i in range(8)]
        def invoke(label, prompt, props, key, **kwargs):
            if label.endswith("discovery"):
                return completed(dict(coverage=[dict(question_id=q.question_id, search_result="FOUND")
                                               for q in qs],
                                      passages=[dict(question_ids=[q.question_id for q in qs],
                                                     doc_id="D", quote=QUOTE, role="SUPPORT")]))
            row = direct_row(label.rsplit("_", 1)[-1])
            row.pop("citations")
            span = EvidenceStore(docs).admit_candidate("Q", "D", QUOTE, "SUPPORT", "test")
            row.update(supporting_span_ids=[span.span_id], opposing_span_ids=[], qualifying_span_ids=[])
            return completed(row)
        with patch.object(dr.transport, "invoke", side_effect=invoke) as model:
            result = dr.run_evidence_investigation(qs, dr.archive_for(docs), docs, "", "test",
                                                   Path("."), dr.ReasoningConfig("global_direct"))
        self.assertEqual(result["status"], "completed")
        self.assertEqual(model.call_count, 9)
        self.assertEqual(result["request_elapsed_sum_s"], 90)
        self.assertLess(result["wall_elapsed_s"], 90)
        self.assertEqual(result["total_usage"]["reasoning_tokens"], 108)
        self.assertEqual(result["total_usage"]["total_tokens"], 270)

    def test_unknown_span_and_cancellation(self):
        store = EvidenceStore({"D": {"raw": QUOTE}})
        question = dr.InvestigationQuestion("Q001", "Did it run?")
        row = direct_row()
        row.update(supporting_span_ids=["UNKNOWN"], opposing_span_ids=[], qualifying_span_ids=[])
        self.assertEqual(dr.validate_assessment(question, row, set(), store)["execution_state"],
                         "INTEGRITY_ERROR")
        event = Event()
        event.set()
        result, invoke = self.run_direct({}, cancel_event=event)
        invoke.assert_not_called()
        self.assertEqual(result["status"], "cancelled")

    def test_oracle_dry_run_and_label_isolation(self):
        plan = plan_mode("horizon-case-oracle")
        for question, request, case in zip(plan.questions, plan.requests, plan.expected):
            self.assertEqual(set(plan.options["oracle_docs"][question.question_id]),
                             set(case["required_doc_ids"]))
            self.assertNotIn(case["case_id"], request.prompt)
            self.assertNotIn("required_doc_ids", request.prompt)
        with patch.object(dr.transport, "invoke") as invoke, patch.object(dr.transport, "getkey") as key:
            with patch("builtins.print"):
                main(["horizon-case-oracle"])
            invoke.assert_not_called()
            key.assert_not_called()

    def test_score_denominator(self):
        expected = [{"id": str(i), "expected": "SATISFIED"} for i in range(8)]
        predictions = [dict(case_id=str(i), final_epistemic_status="SATISFIED",
                            execution_state="COMPLETED") for i in range(7)]
        result = score_reasoning(expected, predictions)
        self.assertEqual(result["accuracy"], {"correct": 7, "total": 8})
        self.assertEqual(score_reasoning(expected, predictions + predictions[:1])["accuracy"]["correct"], 6)

    def test_live_serialization_and_legacy_read(self):
        self.assertIsNotNone(load_saved_investigation("live_1797176101_42771f"))
        with tempfile.TemporaryDirectory() as tmp, patch("blindspot.engine.INV_DIR", Path(tmp)), \
             patch.object(dr.transport, "invoke", return_value=completed({"assessments": [direct_row()]})):
            result = run_live_investigation([{"id": "D", "text": QUOTE}], "Did it run?", "",
                                            reasoning_mode="direct")
            self.assertEqual(result["status"], "completed")
            persisted = load_saved_investigation(result["id"])
            self.assertEqual(persisted["certificates"][0]["claim_under_investigation"], "Did it run?")
            self.assertEqual(len(persisted["evidence_graph"]["relationships"]), 1)


if __name__ == "__main__":
    unittest.main()
