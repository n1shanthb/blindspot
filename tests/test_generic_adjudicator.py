"""Offline regression tests for domain-independent evidence assessment & generic adjudication."""
import json
import sys
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

from blindspot.generic_adjudicator import derive_generic_status, rescore_legacy_aquavault_cert


class GenericAdjudicatorTests(unittest.TestCase):
    def _dims(self, **overrides):
        base = {
            "entity_scope_applicable": "SUPPORTED",
            "temporal_applicable": "SUPPORTED",
            "event_or_condition_established": "SUPPORTED",
            "requirement_fulfilled": "SUPPORTED",
            "observed_consequence": "NOT_APPLICABLE",
            "causal_attribution": "NOT_APPLICABLE",
            "evidence_sufficiency": "SUPPORTED",
        }
        base.update(overrides)
        return base

    def test_physical_equipment_inspection_contradiction(self):
        st, reason = derive_generic_status(
            self._dims(
                event_or_condition_established="CONTRADICTED",
                requirement_fulfilled="CONTRADICTED",
                observed_consequence="NOT_APPLICABLE",
                causal_attribution="NOT_APPLICABLE",
            ),
            stage_a_status="CONTRADICTED",
        )
        self.assertEqual(st, "CONTRADICTED")
        self.assertIn("refuted", reason.lower())

    def test_software_defect_contradiction(self):
        st, _ = derive_generic_status(
            self._dims(
                requirement_fulfilled="CONTRADICTED",
                observed_consequence="SUPPORTED",
                causal_attribution="UNKNOWN",
            ),
            stage_a_status="CONTRADICTED",
        )
        self.assertEqual(st, "CONTRADICTED")

    def test_documented_vs_operated_control(self):
        # Documented control exists, but runtime operation evidence is absent
        st, _ = derive_generic_status(
            self._dims(
                event_or_condition_established="UNKNOWN",
                requirement_fulfilled="UNKNOWN",
                evidence_sufficiency="UNKNOWN",
            ),
            stage_a_status="INSUFFICIENT_CORPUS",
        )
        self.assertEqual(st, "INSUFFICIENT_CORPUS")

    def test_specific_event_evidence_not_over_conservatively_downgraded(self):
        st, reason = derive_generic_status(
            self._dims(),
            stage_a_status="SATISFIED",
            reviewer_status="UNRESOLVED",
            concrete_defect_found=False,
            downgrade_reason="",
        )
        self.assertEqual(st, "SATISFIED")
        self.assertIn("supported", reason.lower())

    def test_concrete_reviewer_defect_allows_downgrade(self):
        st, reason = derive_generic_status(
            self._dims(),
            stage_a_status="SATISFIED",
            reviewer_status="UNRESOLVED",
            concrete_defect_found=True,
            downgrade_reason="Telemetry timestamp predates the contracted valve installation.",
        )
        self.assertEqual(st, "UNRESOLVED")
        self.assertIn("Telemetry timestamp", reason)

    def test_entity_mismatch(self):
        st, reason = derive_generic_status(
            self._dims(entity_scope_applicable="CONTRADICTED"),
            stage_a_status="SATISFIED",
        )
        self.assertEqual(st, "UNRESOLVED")
        self.assertIn("entity", reason.lower())

    def test_temporal_mismatch(self):
        st, reason = derive_generic_status(
            self._dims(temporal_applicable="CONTRADICTED"),
            stage_a_status="SATISFIED",
        )
        self.assertEqual(st, "UNRESOLVED")
        self.assertIn("temporal", reason.lower())

    def test_legitimate_uncertainty(self):
        st, _ = derive_generic_status(
            self._dims(
                event_or_condition_established="UNKNOWN",
                requirement_fulfilled="UNKNOWN",
                evidence_sufficiency="UNKNOWN",
            ),
            stage_a_status="INSUFFICIENT_CORPUS",
        )
        self.assertEqual(st, "INSUFFICIENT_CORPUS")

    def test_unsupported_causal_attribution_preserves_contradiction(self):
        st, _ = derive_generic_status(
            self._dims(
                requirement_fulfilled="CONTRADICTED",
                causal_attribution="UNKNOWN",
            ),
            stage_a_status="CONTRADICTED",
        )
        self.assertEqual(st, "CONTRADICTED")

    def test_irrelevant_dimensions_not_applicable(self):
        st, _ = derive_generic_status(
            self._dims(
                observed_consequence="NOT_APPLICABLE",
                causal_attribution="NOT_APPLICABLE",
            ),
            stage_a_status="SATISFIED",
        )
        self.assertEqual(st, "SATISFIED")

    def test_saved_aquavault_rescore_offline(self):
        saved_path = BASE / "runs" / "investigations" / "live_1797154279_7e8bf0.json"
        if not saved_path.exists():
            self.skipTest("Saved AquaVault run not present in clean checkout")
        data = json.loads(saved_path.read_text(encoding="utf-8"))
        rescored = [rescore_legacy_aquavault_cert(c) for c in data["certificates"]]
        by_id = {r["case_id"]: r for r in rescored}
        self.assertEqual(by_id["CLAIM_3"]["derived_status"], "CONTRADICTED")
        self.assertEqual(by_id["CLAIM_4"]["derived_status"], "INSUFFICIENT_CORPUS")


if __name__ == "__main__":
    unittest.main()
