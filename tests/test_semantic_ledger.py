"""Phase 1 (Adjudication-Only Oracle) & Phase 10 (Offline Regression Suite) for Semantic Ledger & Controlled Adjudicator."""
import sys
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

from blindspot.recovery_pipeline import build_claim_contract_from_dict
from blindspot.semantic_ledger import adjudicate_obligation_ledger


class SemanticLedgerTests(unittest.TestCase):
    def _contract(self, cid="C_TEST", ctype="requirement_fulfillment", prop="Test proposition"):
        return build_claim_contract_from_dict({
            "claim_id": cid,
            "proposition": prop,
            "subject_entity": "Target Entity",
            "predicate": "tests",
            "asserted_condition": prop,
            "time_scope": "2024",
            "claim_type": ctype,
            "quantifiers": "timestamp_event",
        })

    def _ob(self, oid, assessment, quantifier="single_event", necessary=True, app_ids=None, refuting=None):
        return {
            "obligation_id": oid,
            "claim_id": "C_TEST",
            "proposition": f"Obligation {oid}",
            "required_quantifier": quantifier,
            "entity_time_scope": "Target / 2024",
            "applicable_evidence_ids": app_ids or ["A1"],
            "supporting_evidence": ["evidence"] if assessment == "ESTABLISHED" else [],
            "refuting_evidence": refuting or (["refutation"] if assessment == "REFUTED" else []),
            "unresolved_uncertainty": "",
            "assessment": assessment,
            "necessary": necessary,
        }

    def _assess(self, obligations, sem=None, svr=None, ent="SUPPORTED", tmp="SUPPORTED", caus="UNKNOWN", missing=None):
        return {
            "claim_id": "C_TEST",
            "evaluated_proposition": "Test proposition",
            "semantic_classifications": sem or [{"atom_id": "A1", "semantic_class": "direct_observation", "asserted_by": "log", "epistemic_basis": "directly_observed", "underlying_evidence_present": True, "justification": "verified"}],
            "support_vs_refutation": svr or {"supports_original_proposition": [], "refutes_original_proposition": [], "alternative_explanations": [], "insufficient_relevant_records": []},
            "proof_obligation_ledger": obligations,
            "entity_scope_applicable": ent,
            "temporal_applicable": tmp,
            "causal_attribution": caus,
            "missing_evidence": missing or [],
            "proposed_status": "UNRESOLVED",
        }

    def test_phase1_adjudication_only_oracle_horizon_8_cases(self):
        # Independently annotated correct premises for Horizon C1..C8 -> must yield 8/8
        cases = [
            ("C1", "requirement_fulfillment", [self._ob("O1", "REFUTED")], {}, "CONTRADICTED"),
            ("C2", "requirement_fulfillment", [self._ob("O1", "REFUTED")], {}, "CONTRADICTED"),
            ("C3", "requirement_fulfillment", [self._ob("O1", "REFUTED")], {}, "CONTRADICTED"),
            ("C4", "requirement_fulfillment", [self._ob("O1", "CONFLICTING")], {}, "UNRESOLVED"),
            ("C5", "requirement_fulfillment", [self._ob("O1", "ESTABLISHED")], {
                "sem": [{"atom_id": "A1", "semantic_class": "administrative_conclusion", "asserted_by": "helpline", "epistemic_basis": "administratively_recorded", "underlying_evidence_present": False, "justification": "No fault in product"}],
                "svr": {"supports_original_proposition": ["Closed No fault"], "refutes_original_proposition": [], "alternative_explanations": ["Helpline advice / remming error"], "insufficient_relevant_records": []},
            }, "UNRESOLVED"),
            ("C6", "missing_evidence", [self._ob("O1", "NOT_ESTABLISHED")], {"missing": ["Runtime reconciliation operation logs"]}, "INSUFFICIENT_CORPUS"),
            ("C7", "missing_evidence", [self._ob("O1", "NOT_ESTABLISHED")], {"missing": ["Runtime TC delivery logs"]}, "INSUFFICIENT_CORPUS"),
            ("C8", "missing_evidence", [self._ob("O1", "NOT_ESTABLISHED")], {"missing": ["Marine Drive ARQ and PEAK logs"]}, "INSUFFICIENT_CORPUS"),
        ]
        for cid, ctype, obs, extra, exp in cases:
            c = self._contract(cid=cid, ctype=ctype)
            a = self._assess(obs, **extra)
            st, _, _ = adjudicate_obligation_ledger(c, a, None, [{"doc_id": "D1", "verified": True}])
            self.assertEqual(st, exp, f"Failed adjudication-only oracle on {cid}")

    def test_phase1_adjudication_only_oracle_gridpulse_8_cases(self):
        # Independently annotated correct premises for GridPulse V1..V8 -> must yield 8/8
        cases = [
            ("V1", "event_occurrence", [self._ob("O1", "ESTABLISHED", "existential")], {}, "SATISFIED"),
            ("V2", "requirement_fulfillment", [self._ob("O1", "ESTABLISHED", "single_event")], {}, "SATISFIED"),
            ("V3", "requirement_fulfillment", [self._ob("O1", "REFUTED")], {}, "CONTRADICTED"),
            ("V4", "requirement_fulfillment", [self._ob("O1", "REFUTED")], {}, "CONTRADICTED"),
            ("V5", "existence", [self._ob("O1", "NOT_ESTABLISHED")], {"missing": ["2024 standby generator runtime test logs"]}, "INSUFFICIENT_CORPUS"),
            ("V6", "temporal_applicability", [self._ob("O1", "ESTABLISHED")], {"ent": "CONTRADICTED"}, "UNRESOLVED"),
            ("V7", "comparative", [self._ob("O1", "CONFLICTING")], {}, "UNRESOLVED"),
            ("V8", "causal_attribution", [self._ob("O1", "ESTABLISHED"), self._ob("O2", "NOT_ESTABLISHED")], {"caus": "UNKNOWN"}, "UNRESOLVED"),
        ]
        for cid, ctype, obs, extra, exp in cases:
            c = self._contract(cid=cid, ctype=ctype)
            a = self._assess(obs, **extra)
            st, _, _ = adjudicate_obligation_ledger(c, a, None, [{"doc_id": "D1", "verified": True}])
            self.assertEqual(st, exp, f"Failed adjudication-only oracle on {cid}")

    def test_recorded_assertion_vs_established_fact(self):
        c = self._contract()
        a = self._assess(
            [self._ob("O1", "ESTABLISHED")],
            sem=[{"atom_id": "A1", "semantic_class": "recorded_assertion", "asserted_by": "vendor", "epistemic_basis": "administratively_recorded", "underlying_evidence_present": False, "justification": "Unverified closure"}],
        )
        st, _, flags = adjudicate_obligation_ledger(c, a, None, [{"doc_id": "D1", "verified": True}])
        self.assertEqual(st, "UNRESOLVED")
        self.assertTrue(any("assertion_without_backing" in f for f in flags))

    def test_existential_vs_universal_quantifier_rejects_overreach(self):
        c = self._contract(ctype="event_occurrence")
        a = self._assess([self._ob("O1", "ESTABLISHED", quantifier="existential")])
        chal = {"challenges": [{"obligation_id": "O1", "disputed_inference": "Missing 6 snapshots", "verified_supporting_doc_id": "D1", "dispute_type": "quantification", "missing_or_flawed_premise": "Full month / 6 snapshots missing", "proposed_obligation_assessment": "NOT_ESTABLISHED", "invalidates_inference": True}]}
        st, _, flags = adjudicate_obligation_ledger(c, a, chal, [{"doc_id": "D1", "verified": True}])
        self.assertEqual(st, "SATISFIED")
        self.assertTrue(any("rejected_quantifier_overreach" in f for f in flags))

    def test_cadence_compliance_missing_observations_without_refutation(self):
        c = self._contract(ctype="requirement_fulfillment")
        a = self._assess([self._ob("O1", "NOT_ESTABLISHED", quantifier="cadence")], missing=["Missing off-peak intervals"])
        st, _, _ = adjudicate_obligation_ledger(c, a, None, [{"doc_id": "D1", "verified": True}])
        self.assertEqual(st, "INSUFFICIENT_CORPUS")

    def test_alternative_explanation_vs_direct_refutation(self):
        c = self._contract(ctype="comparative")
        a = self._assess(
            [self._ob("O1", "NOT_ESTABLISHED")],
            svr={"supports_original_proposition": ["Shift log A asserts tree contact"], "refutes_original_proposition": [], "alternative_explanations": ["Protection memo B asserts flashover"], "insufficient_relevant_records": []},
        )
        st, _, _ = adjudicate_obligation_ledger(c, a, None, [{"doc_id": "D1", "verified": True}])
        self.assertEqual(st, "UNRESOLVED")

    def test_compound_claim_one_established_one_not_established(self):
        c = self._contract(ctype="requirement_fulfillment")
        a = self._assess([self._ob("O1", "ESTABLISHED", necessary=True), self._ob("O2", "NOT_ESTABLISHED", necessary=True)], missing=["Missing O2 log"])
        st, _, _ = adjudicate_obligation_ledger(c, a, None, [{"doc_id": "D1", "verified": True}])
        self.assertEqual(st, "INSUFFICIENT_CORPUS")

    def test_optional_not_applicable_obligation_ignored(self):
        c = self._contract(ctype="requirement_fulfillment")
        a = self._assess([self._ob("O1", "ESTABLISHED", necessary=True), self._ob("O2", "NOT_ESTABLISHED", necessary=False)])
        st, _, _ = adjudicate_obligation_ledger(c, a, None, [{"doc_id": "D1", "verified": True}])
        self.assertEqual(st, "SATISFIED")

    def test_reviewer_failure_does_not_crash_or_drop_spans(self):
        c = self._contract()
        a = self._assess([self._ob("O1", "REFUTED")])
        st, _, _ = adjudicate_obligation_ledger(c, a, {"challenges": []}, [{"doc_id": "D1", "verified": True}], review_incomplete=True)
        self.assertEqual(st, "CONTRADICTED")


if __name__ == "__main__":
    unittest.main()
