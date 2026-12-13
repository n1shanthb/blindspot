"""Domain-independent evidence assessment schema and deterministic adjudicator for live investigations."""
from __future__ import annotations

DIM_ENUM = ["SUPPORTED", "CONTRADICTED", "UNKNOWN", "NOT_APPLICABLE"]
STATUS_ENUM = ["SATISFIED", "CONTRADICTED", "UNRESOLVED", "INSUFFICIENT_CORPUS"]

GENERIC_STAGE_A_PROPS = {
    "certificates": {
        "type": "array",
        "items": {
            "type": "object",
            "additionalProperties": False,
            "required": [
                "case_id",
                "claim_under_investigation",
                "claim_type",
                "applicable_requirement",
                "entity_and_software_version_scope",
                "relevant_time_interval",
                "supporting_evidence",
                "contradictory_evidence",
                "missing_evidence",
                "alternative_explanations",
                "exact_source_quotations_and_locations",
                "dimensions",
                "final_epistemic_status",
            ],
            "properties": {
                "case_id": {"type": "string"},
                "claim_under_investigation": {"type": "string"},
                "claim_type": {
                    "type": "string",
                    "enum": [
                        "control_operation",
                        "contractual_completion",
                        "equipment_inspection",
                        "system_defect_discrepancy",
                        "reconciliation_audit",
                        "general_claim",
                    ],
                },
                "applicable_requirement": {"type": "string"},
                "entity_and_software_version_scope": {"type": "string"},
                "relevant_time_interval": {"type": "string"},
                "supporting_evidence": {"type": "array", "items": {"type": "string"}},
                "contradictory_evidence": {"type": "array", "items": {"type": "string"}},
                "missing_evidence": {"type": "array", "items": {"type": "string"}},
                "alternative_explanations": {"type": "array", "items": {"type": "string"}},
                "exact_source_quotations_and_locations": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "additionalProperties": False,
                        "required": ["doc_id", "quote"],
                        "properties": {
                            "doc_id": {"type": "string"},
                            "quote": {"type": "string"},
                        },
                    },
                },
                "dimensions": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": [
                        "entity_scope_applicable",
                        "temporal_applicable",
                        "event_or_condition_established",
                        "requirement_fulfilled",
                        "observed_consequence",
                        "causal_attribution",
                        "evidence_sufficiency",
                    ],
                    "properties": {
                        "entity_scope_applicable": {"type": "string", "enum": DIM_ENUM},
                        "temporal_applicable": {"type": "string", "enum": DIM_ENUM},
                        "event_or_condition_established": {"type": "string", "enum": DIM_ENUM},
                        "requirement_fulfilled": {"type": "string", "enum": DIM_ENUM},
                        "observed_consequence": {"type": "string", "enum": DIM_ENUM},
                        "causal_attribution": {"type": "string", "enum": DIM_ENUM},
                        "evidence_sufficiency": {"type": "string", "enum": DIM_ENUM},
                    },
                },
                "final_epistemic_status": {"type": "string", "enum": STATUS_ENUM},
            },
        },
    }
}

GENERIC_STAGE_CD_SCHEMA = {
    "certificates": {
        "type": "array",
        "items": {
            "type": "object",
            "additionalProperties": False,
            "required": [
                "case_id",
                "adversarial_challenges",
                "concrete_defect_found",
                "downgrade_reason",
                "revised_or_rejected_notes",
                "entity_and_software_version_scope",
                "relevant_time_interval",
                "dimensions",
                "supporting_evidence",
                "contradictory_evidence",
                "missing_evidence",
                "alternative_explanations",
                "exact_source_quotations_and_locations",
                "reviewer_recommended_status",
            ],
            "properties": {
                "case_id": {"type": "string"},
                "adversarial_challenges": {"type": "array", "items": {"type": "string"}},
                "concrete_defect_found": {"type": "boolean"},
                "downgrade_reason": {"type": "string"},
                "revised_or_rejected_notes": {"type": "string"},
                "entity_and_software_version_scope": {"type": "string"},
                "relevant_time_interval": {"type": "string"},
                "dimensions": GENERIC_STAGE_A_PROPS["certificates"]["items"]["properties"]["dimensions"],
                "supporting_evidence": {"type": "array", "items": {"type": "string"}},
                "contradictory_evidence": {"type": "array", "items": {"type": "string"}},
                "missing_evidence": {"type": "array", "items": {"type": "string"}},
                "alternative_explanations": {"type": "array", "items": {"type": "string"}},
                "exact_source_quotations_and_locations": GENERIC_STAGE_A_PROPS["certificates"]["items"]["properties"]["exact_source_quotations_and_locations"],
                "reviewer_recommended_status": {"type": "string", "enum": STATUS_ENUM},
            },
        },
    }
}


def derive_generic_status(
    dimensions: dict,
    stage_a_status: str = "UNRESOLVED",
    reviewer_status: str | None = None,
    concrete_defect_found: bool = False,
    downgrade_reason: str = "",
) -> tuple[str, str]:
    """Deterministically adjudicate any operational claim without Horizon-specific assumptions."""
    ent = dimensions.get("entity_scope_applicable", "UNKNOWN")
    tmp = dimensions.get("temporal_applicable", "UNKNOWN")
    evt = dimensions.get("event_or_condition_established", "UNKNOWN")
    req = dimensions.get("requirement_fulfilled", "UNKNOWN")
    suf = dimensions.get("evidence_sufficiency", "UNKNOWN")

    # 1. Entity or temporal mismatch prevents valid claim resolution
    if ent == "CONTRADICTED" or tmp == "CONTRADICTED":
        return "UNRESOLVED", "Cited evidence conflicts on entity scope or temporal applicability."

    if suf == "UNKNOWN" and req != "CONTRADICTED" and evt != "CONTRADICTED":
        return "INSUFFICIENT_CORPUS", "Evidence sufficiency is UNKNOWN and no verified contradiction was established."

    # 2. Direct contradiction of requirement or asserted event/condition (with applicable entity & time)
    scope_ok = ent in ("SUPPORTED", "NOT_APPLICABLE")
    time_ok = tmp in ("SUPPORTED", "NOT_APPLICABLE")
    if scope_ok and time_ok and (req == "CONTRADICTED" or evt == "CONTRADICTED"):
        if reviewer_status == "UNRESOLVED" and concrete_defect_found and downgrade_reason.strip():
            return "UNRESOLVED", f"Downgraded by reviewer: {downgrade_reason.strip()}"
        return "CONTRADICTED", "Contradicted by applicable contemporaneous evidence (requirement or asserted condition refuted)."

    # 3. Satisfied / supported claim (all applicable core dimensions supported, none contradicted)
    core_vals = [v for v in (ent, tmp, evt, req) if v != "NOT_APPLICABLE"]
    if core_vals and all(v == "SUPPORTED" for v in core_vals) and suf == "SUPPORTED":
        if reviewer_status in ("UNRESOLVED", "INSUFFICIENT_CORPUS") and concrete_defect_found and downgrade_reason.strip():
            return reviewer_status, f"Downgraded by reviewer: {downgrade_reason.strip()}"
        return "SATISFIED", "Applicable entity, period, event/condition, and requirement fulfillment are all supported."

    # 4. Prevent excessive conservatism when Stage A already reached a clear verdict and reviewer found no concrete defect
    if reviewer_status and not concrete_defect_found and stage_a_status in ("SATISFIED", "CONTRADICTED"):
        if suf in ("SUPPORTED", "CONTRADICTED") and ent != "UNKNOWN" and tmp != "UNKNOWN":
            return stage_a_status, f"Retained Stage A {stage_a_status}: reviewer identified no concrete defect."

    if suf == "CONTRADICTED":
        return "INSUFFICIENT_CORPUS", "Required supporting records are absent from the supplied corpus."

    return "UNRESOLVED", downgrade_reason.strip() or "Conflicting or incomplete operational dimensions remain unresolved."


def rescore_legacy_aquavault_cert(cert: dict) -> dict:
    """Map a saved v1 AquaVault certificate onto the generic assessment model without API calls."""
    scd = cert.get("stage_cd_review") or {}
    dims_old = scd.get("dimensions") or {}
    cid = cert.get("case_id", "")
    sup = scd.get("supporting_evidence") or cert.get("supporting_evidence") or []
    con = scd.get("contradictory_evidence") or cert.get("contradictory_evidence") or []

    # Derive domain-independent dimensions from the saved evidence lists & legacy dimensions
    has_contra = len(con) > 0 and (
        cert.get("final_epistemic_status") == "CONTRADICTED"
        or dims_old.get("software_defect_established") == "SUPPORTED"
        or "broken" in " ".join(con).lower()
        or "never submitted" in " ".join(con).lower()
        or "contradict" in " ".join(con).lower()
    )
    is_missing_only = cert.get("final_epistemic_status") == "INSUFFICIENT_CORPUS" and not has_contra

    generic_dims = {
        "entity_scope_applicable": "SUPPORTED" if (sup or con) else "UNKNOWN",
        "temporal_applicable": "SUPPORTED" if (sup or con) else "UNKNOWN",
        "event_or_condition_established": "CONTRADICTED" if (has_contra and "never submitted" in " ".join(con).lower()) else ("SUPPORTED" if sup else "UNKNOWN"),
        "requirement_fulfilled": "CONTRADICTED" if has_contra else ("SUPPORTED" if dims_old.get("control_operation_verified") == "SUPPORTED" else ("UNKNOWN" if is_missing_only else dims_old.get("control_documented", "UNKNOWN"))),
        "observed_consequence": "SUPPORTED" if dims_old.get("actual_accounting_impact") == "SUPPORTED" else dims_old.get("actual_accounting_impact", "NOT_APPLICABLE"),
        "causal_attribution": dims_old.get("individual_causation_established", "UNKNOWN"),
        "evidence_sufficiency": "CONTRADICTED" if is_missing_only else ("SUPPORTED" if (sup or con) else "UNKNOWN"),
    }
    status, reason = derive_generic_status(
        generic_dims,
        stage_a_status=cert.get("final_epistemic_status", "UNRESOLVED"),
        reviewer_status=scd.get("derived_status"),
        concrete_defect_found=False,
        downgrade_reason="",
    )
    return {
        "case_id": cid,
        "dimensions": generic_dims,
        "derived_status": status,
        "status_change_reason": reason,
    }
