"""Phase 7: Offline recovery replay and 11 regression tests for ClaimContract & adjudication."""
import json
import sys
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

from blindspot.recovery_pipeline import (
    ClaimContract,
    VerifiedEvidenceRegistry,
    adjudicate_claim_contract,
    build_claim_contract_from_dict,
    build_claim_indexed_compile_schema,
    validate_claim_contract_preservation,
    validate_compilation_coverage,
)


class RecoveryOfflineTests(unittest.TestCase):
    def _contract(self, **kw):
        base = {
            "claim_id": "C_TEST",
            "proposition": "Operator error caused the shipment weight discrepancy.",
            "subject_entity": "Shipment AC-919",
            "predicate": "caused_by",
            "asserted_condition": "operator error",
            "time_scope": "2024-09-02",
            "polarity": "negative_attribution",
            "quantifiers": "timestamp_event",
            "claim_type": "requirement_fulfillment",
            "applicable_requirements": "Accurate scale weight recording",
            "proof_obligations": ["Verify whether operator error or system defect caused discrepancy"],
        }
        base.update(kw)
        return build_claim_contract_from_dict(base)

    def _assess(self, **kw):
        base = {
            "claim_id": "C_TEST",
            "evaluated_proposition": "Operator error caused the shipment weight discrepancy.",
            "subject_used": "Shipment AC-919",
            "time_used": "2024-09-02",
            "obligation_answers": [{"obligation": "Verify cause", "finding_kind": "established_fact", "answer": "ok", "cited_doc_ids": ["D1"]}],
            "dimensions": {
                "entity_scope_applicable": "SUPPORTED",
                "temporal_applicable": "SUPPORTED",
                "event_or_condition_established": "SUPPORTED",
                "requirement_fulfilled": "SUPPORTED",
                "observed_consequence": "NOT_APPLICABLE",
                "causal_attribution": "NOT_APPLICABLE",
                "evidence_sufficiency": "SUPPORTED",
            },
            "proposed_status": "SATISFIED",
        }
        base.update(kw)
        return base

    def test_01_claim_polarity_inversion_detected(self):
        c = self._contract()
        flags = validate_claim_contract_preservation(c, "Firmware bug BUG-SC19 caused the discrepancy.", "Shipment AC-919", "2024-09-02")
        self.assertTrue(any("polarity_or_proposition_drift" in f for f in flags))

    def test_02_reviewer_proposition_drift_rejected(self):
        c = self._contract()
        a = self._assess(evaluated_proposition="Firmware bug BUG-SC19 explanation is supported.")
        st, _, flags = adjudicate_claim_contract(c, a, {"challenges": []}, [])
        self.assertTrue(flags)
        self.assertNotEqual(st, "SATISFIED")

    def test_03_incorrect_alternative_explanation_satisfaction_prevented(self):
        c = self._contract()
        a = self._assess(
            dimensions={
                "entity_scope_applicable": "SUPPORTED",
                "temporal_applicable": "SUPPORTED",
                "event_or_condition_established": "CONTRADICTED",
                "requirement_fulfilled": "CONTRADICTED",
                "observed_consequence": "SUPPORTED",
                "causal_attribution": "UNKNOWN",
                "evidence_sufficiency": "SUPPORTED",
            },
            obligation_answers=[{"obligation": "Verify cause", "finding_kind": "contradicted_proposition", "answer": "Firmware defect refutes operator-error-only claim", "cited_doc_ids": ["INC-05"]}],
            proposed_status="CONTRADICTED",
        )
        st, _, _ = adjudicate_claim_contract(c, a, {"challenges": []}, [{"verified": True, "role": "contradictory"}])
        self.assertEqual(st, "CONTRADICTED")

    def test_04_timestamp_specific_evidence_rejects_full_month_challenge(self):
        c = self._contract(proposition="AC-904 maintained 2C-8C on 2024-08-15", quantifiers="timestamp_event", claim_type="event_occurrence")
        a = self._assess(evaluated_proposition="AC-904 maintained 2C-8C on 2024-08-15", proposed_status="SATISFIED")
        chal = {"challenges": [{"evidence_atom_id": "A1", "specific_defect": "Full month August hourly logs are missing", "supporting_doc_id": "LOG-02", "affected_obligation": "O1", "proposed_correction": "Downgrade to INSUFFICIENT_CORPUS", "remaining_uncertainty": "none", "invalidates_inference": True}]}
        st, _, flags = adjudicate_claim_contract(c, a, chal, [{"verified": True, "role": "supporting"}])
        self.assertEqual(st, "SATISFIED")
        self.assertIn("rejected_challenge_full_month_overreach", flags)

    def test_05_entity_mismatch(self):
        c = self._contract()
        a = self._assess(dimensions={"entity_scope_applicable": "CONTRADICTED", "temporal_applicable": "SUPPORTED", "event_or_condition_established": "SUPPORTED", "requirement_fulfilled": "SUPPORTED", "observed_consequence": "NOT_APPLICABLE", "causal_attribution": "NOT_APPLICABLE", "evidence_sufficiency": "SUPPORTED"})
        st, _, _ = adjudicate_claim_contract(c, a, {"challenges": []}, [])
        self.assertEqual(st, "UNRESOLVED")

    def test_06_temporal_mismatch(self):
        c = self._contract()
        a = self._assess(dimensions={"entity_scope_applicable": "SUPPORTED", "temporal_applicable": "CONTRADICTED", "event_or_condition_established": "SUPPORTED", "requirement_fulfilled": "SUPPORTED", "observed_consequence": "NOT_APPLICABLE", "causal_attribution": "NOT_APPLICABLE", "evidence_sufficiency": "SUPPORTED"})
        st, _, _ = adjudicate_claim_contract(c, a, {"challenges": []}, [])
        self.assertEqual(st, "UNRESOLVED")

    def test_07_unsupported_causal_attribution(self):
        c = self._contract(claim_type="causal_attribution")
        a = self._assess(dimensions={"entity_scope_applicable": "SUPPORTED", "temporal_applicable": "SUPPORTED", "event_or_condition_established": "SUPPORTED", "requirement_fulfilled": "NOT_APPLICABLE", "observed_consequence": "SUPPORTED", "causal_attribution": "UNKNOWN", "evidence_sufficiency": "SUPPORTED"})
        st, _, _ = adjudicate_claim_contract(c, a, {"challenges": []}, [])
        self.assertEqual(st, "UNRESOLVED")

    def test_08_local_absence_vs_corpus_wide_absence(self):
        c = self._contract(claim_type="missing_evidence")
        a = self._assess(dimensions={"entity_scope_applicable": "SUPPORTED", "temporal_applicable": "SUPPORTED", "event_or_condition_established": "UNKNOWN", "requirement_fulfilled": "UNKNOWN", "observed_consequence": "NOT_APPLICABLE", "causal_attribution": "NOT_APPLICABLE", "evidence_sufficiency": "UNKNOWN"})
        st, _, _ = adjudicate_claim_contract(c, a, {"challenges": []}, [])
        self.assertEqual(st, "INSUFFICIENT_CORPUS")

    def test_09_evidence_registry_preserves_verified_and_challenged_atoms(self):
        doc_map = {"D1": {"norm": "Exact text of D1 showing 4.2C at 06:00Z", "norm_lower": "exact text of d1 showing 4.2c at 06:00z", "meta": {"sha256": "abc"}}}
        reg = VerifiedEvidenceRegistry(doc_map)
        a1 = reg.admit_atom("C1", {"atom_id": "A1", "doc_id": "D1", "quote_span": "4.2C at 06:00Z"}, "supporting")
        a2 = reg.admit_atom("C1", {"atom_id": "A2", "doc_id": "BAD", "quote_span": "x"}, "supporting")
        reg.mark_challenge("C1", "A1", "Semantic relevance challenged")
        self.assertTrue(a1["verified"])
        self.assertFalse(a2["verified"])
        atoms = reg.atoms_for_claim("C1")
        self.assertEqual(len(atoms), 2)
        self.assertTrue(atoms[0]["semantic_challenged"])

    def test_12_claim_indexed_schema_and_coverage_validator(self):
        c1 = self._contract(claim_id="V1")
        c2 = self._contract(claim_id="V2")
        schema = build_claim_indexed_compile_schema([c1, c2])
        self.assertEqual(schema["claims_by_id"]["required"], ["V1", "V2"])
        reg = VerifiedEvidenceRegistry({"D1": {"norm": "Exact text of D1 4.2C at 06:00Z", "norm_lower": "exact text of d1 4.2c at 06:00z", "meta": {}}})
        reg.admit_atom("V1", {"atom_id": "A1", "doc_id": "D1", "quote_span": "4.2C at 06:00Z"}, "supporting")
        cov = validate_compilation_coverage([c1, c2], {"V1": {"evidence_discovery_status": "EVIDENCE_FOUND"}}, reg)
        self.assertEqual(cov["V1"]["state"], "COMPLETE_WITH_EVIDENCE")
        self.assertEqual(cov["V2"]["state"], "MISSING_COMPILER_OUTPUT")
        st, _, _ = adjudicate_claim_contract(c2, self._assess(), {"challenges": []}, [], coverage_state=cov["V2"]["state"])
        self.assertEqual(st, "UNRESOLVED")

    def test_10_insufficient_vs_unresolved_classification(self):
        c = self._contract(claim_type="existence")
        a_ins = self._assess(dimensions={"entity_scope_applicable": "SUPPORTED", "temporal_applicable": "SUPPORTED", "event_or_condition_established": "UNKNOWN", "requirement_fulfilled": "NOT_APPLICABLE", "observed_consequence": "NOT_APPLICABLE", "causal_attribution": "NOT_APPLICABLE", "evidence_sufficiency": "UNKNOWN"})
        st1, _, _ = adjudicate_claim_contract(c, a_ins, {"challenges": []}, [])
        self.assertEqual(st1, "INSUFFICIENT_CORPUS")

    def test_11_documented_vs_operated_controls(self):
        c = self._contract(claim_type="requirement_fulfillment")
        a = self._assess(dimensions={"entity_scope_applicable": "SUPPORTED", "temporal_applicable": "SUPPORTED", "event_or_condition_established": "UNKNOWN", "requirement_fulfilled": "UNKNOWN", "observed_consequence": "NOT_APPLICABLE", "causal_attribution": "NOT_APPLICABLE", "evidence_sufficiency": "UNKNOWN"})
        st, _, _ = adjudicate_claim_contract(c, a, {"challenges": []}, [])
        self.assertEqual(st, "INSUFFICIENT_CORPUS")


if __name__ == "__main__":
    unittest.main()
