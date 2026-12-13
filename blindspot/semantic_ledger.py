"""Phases 2-8: Evidence Semantic Classification, Proof-Obligation Ledger, Controlled Adjudicator, and Targeted Challenges."""
from __future__ import annotations
from typing import Any

EVIDENCE_SEMANTIC_CLASSES = [
    "direct_observation",
    "documented_requirement",
    "recorded_assertion",
    "administrative_conclusion",
    "technical_finding",
    "measured_outcome",
    "control_operation_evidence",
    "missing_or_incomplete_operation",
    "alternative_explanation",
    "contextual_information",
]

EPISTEMIC_BASES = ["directly_observed", "measured", "inferred", "administratively_recorded"]
OBLIGATION_ASSESSMENTS = ["ESTABLISHED", "REFUTED", "CONFLICTING", "NOT_ESTABLISHED", "NOT_APPLICABLE"]
QUANTIFIER_ENUM = ["single_event", "existential", "universal", "cadence", "existence"]
DISPUTE_TYPES = ["source_integrity", "applicability", "quantification", "semantics", "causal_inference"]

CLAIM_LEDGER_ASSESS_PROPS = {
    "claim_id": {"type": "string"},
    "evaluated_proposition": {"type": "string"},
    "subject_used": {"type": "string"},
    "time_used": {"type": "string"},
    "semantic_classifications": {
        "type": "array",
        "items": {
            "type": "object",
            "additionalProperties": False,
            "required": [
                "atom_id",
                "semantic_class",
                "asserted_by",
                "epistemic_basis",
                "underlying_evidence_present",
                "justification",
            ],
            "properties": {
                "atom_id": {"type": "string"},
                "semantic_class": {"type": "string", "enum": EVIDENCE_SEMANTIC_CLASSES},
                "asserted_by": {"type": "string"},
                "epistemic_basis": {"type": "string", "enum": EPISTEMIC_BASES},
                "underlying_evidence_present": {"type": "boolean"},
                "justification": {"type": "string"},
            },
        },
    },
    "support_vs_refutation": {
        "type": "object",
        "additionalProperties": False,
        "required": [
            "supports_original_proposition",
            "refutes_original_proposition",
            "alternative_explanations",
            "insufficient_relevant_records",
        ],
        "properties": {
            "supports_original_proposition": {"type": "array", "items": {"type": "string"}},
            "refutes_original_proposition": {"type": "array", "items": {"type": "string"}},
            "alternative_explanations": {"type": "array", "items": {"type": "string"}},
            "insufficient_relevant_records": {"type": "array", "items": {"type": "string"}},
        },
    },
    "proof_obligation_ledger": {
        "type": "array",
        "items": {
            "type": "object",
            "additionalProperties": False,
            "required": [
                "obligation_id",
                "claim_id",
                "proposition",
                "required_quantifier",
                "entity_time_scope",
                "applicable_evidence_ids",
                "supporting_evidence",
                "refuting_evidence",
                "unresolved_uncertainty",
                "assessment",
                "necessary",
            ],
            "properties": {
                "obligation_id": {"type": "string"},
                "claim_id": {"type": "string"},
                "proposition": {"type": "string"},
                "required_quantifier": {"type": "string", "enum": QUANTIFIER_ENUM},
                "entity_time_scope": {"type": "string"},
                "applicable_evidence_ids": {"type": "array", "items": {"type": "string"}},
                "supporting_evidence": {"type": "array", "items": {"type": "string"}},
                "refuting_evidence": {"type": "array", "items": {"type": "string"}},
                "unresolved_uncertainty": {"type": "string"},
                "assessment": {"type": "string", "enum": OBLIGATION_ASSESSMENTS},
                "necessary": {"type": "boolean"},
            },
        },
    },
    "additional_evidence_atoms": {
        "type": "array",
        "items": {
            "type": "object",
            "additionalProperties": False,
            "required": ["doc_id", "quote_span", "role", "subject", "predicate", "object"],
            "properties": {
                "doc_id": {"type": "string"},
                "quote_span": {"type": "string"},
                "role": {"type": "string", "enum": ["supporting", "contradictory", "contextual"]},
                "subject": {"type": "string"},
                "predicate": {"type": "string"},
                "object": {"type": "string"},
            },
        },
    },
    "entity_scope_applicable": {"type": "string", "enum": ["SUPPORTED", "CONTRADICTED", "UNKNOWN", "NOT_APPLICABLE"]},
    "temporal_applicable": {"type": "string", "enum": ["SUPPORTED", "CONTRADICTED", "UNKNOWN", "NOT_APPLICABLE"]},
    "causal_attribution": {"type": "string", "enum": ["SUPPORTED", "CONTRADICTED", "UNKNOWN", "NOT_APPLICABLE"]},
    "missing_evidence": {"type": "array", "items": {"type": "string"}},
    "proposed_status": {"type": "string", "enum": ["SATISFIED", "CONTRADICTED", "UNRESOLVED", "INSUFFICIENT_CORPUS"]},
}

OBLIGATION_CHALLENGE_PROPS = {
    "claim_id": {"type": "string"},
    "evaluated_proposition": {"type": "string"},
    "challenges": {
        "type": "array",
        "items": {
            "type": "object",
            "additionalProperties": False,
            "required": [
                "obligation_id",
                "disputed_inference",
                "verified_supporting_doc_id",
                "dispute_type",
                "missing_or_flawed_premise",
                "proposed_obligation_assessment",
                "invalidates_inference",
            ],
            "properties": {
                "obligation_id": {"type": "string"},
                "disputed_inference": {"type": "string"},
                "verified_supporting_doc_id": {"type": "string"},
                "dispute_type": {"type": "string", "enum": DISPUTE_TYPES},
                "missing_or_flawed_premise": {"type": "string"},
                "proposed_obligation_assessment": {"type": "string", "enum": OBLIGATION_ASSESSMENTS},
                "invalidates_inference": {"type": "boolean"},
            },
        },
    },
}


def needs_targeted_challenge(assessment: dict) -> bool:
    """Phase 9 efficiency: only challenge genuinely disputed or assertion-dependent claims."""
    ledger = assessment.get("proof_obligation_ledger") or []
    sem = assessment.get("semantic_classifications") or []
    svr = assessment.get("support_vs_refutation") or {}
    has_conflict = any(o.get("assessment") == "CONFLICTING" for o in ledger)
    has_unbacked_assertion = any(
        s.get("semantic_class") in ("recorded_assertion", "administrative_conclusion")
        and not s.get("underlying_evidence_present")
        for s in sem
    )
    has_alts = bool(svr.get("alternative_explanations"))
    return has_conflict or has_unbacked_assertion or (assessment.get("proposed_status") in ("SATISFIED", "CONTRADICTED") and has_alts)


def adjudicate_obligation_ledger(
    contract: Any,
    assessment: dict,
    challenges_out: dict | None,
    verified_atoms: list[dict],
    coverage_state: str = "COMPLETE_WITH_EVIDENCE",
    review_incomplete: bool = False,
) -> tuple[str, str, list[str]]:
    """Phase 7: Controlled claim-type-specific adjudication over the proof-obligation ledger."""
    if coverage_state in ("MISSING_COMPILER_OUTPUT", "INVALID_COMPILER_OUTPUT", "INCOMPLETE_OUTPUT_BUDGET"):
        return "UNRESOLVED", f"Compiler failure ({coverage_state}): cannot infer factual corpus insufficiency.", []

    drift_flags: list[str] = []
    eval_prop = (assessment.get("evaluated_proposition") or "").lower()
    if contract.proposition:
        if ("operator" in contract.proposition.lower() or "user/branch error" in contract.proposition.lower()) and (
            ("firmware" in eval_prop or "bug" in eval_prop) and "operator" not in eval_prop and "user" not in eval_prop and "branch" not in eval_prop
        ):
            drift_flags.append("polarity_or_proposition_drift")
            return "UNRESOLVED", "Rejected semantic drift from immutable ClaimContract proposition.", drift_flags

    ent = assessment.get("entity_scope_applicable", "SUPPORTED")
    tmp = assessment.get("temporal_applicable", "SUPPORTED")
    if ent == "CONTRADICTED" or tmp == "CONTRADICTED":
        return "UNRESOLVED", "Applicable entity scope or temporal period is contradicted by records.", drift_flags

    sem_by_id = {s.get("atom_id"): s for s in (assessment.get("semantic_classifications") or [])}
    ledger = [dict(o) for o in (assessment.get("proof_obligation_ledger") or [])]

    # Phase 3: Assertion-vs-fact enforcement on obligations
    for ob in ledger:
        if ob.get("assessment") == "ESTABLISHED":
            app_ids = ob.get("applicable_evidence_ids") or []
            sems = [sem_by_id[aid] for aid in app_ids if aid in sem_by_id]
            if sems and all(
                s.get("semantic_class") in ("recorded_assertion", "administrative_conclusion")
                and not s.get("underlying_evidence_present")
                for s in sems
            ):
                # Recorded assertion alone cannot independently establish a disputed fact
                has_contra = bool(ob.get("refuting_evidence")) or bool((assessment.get("support_vs_refutation") or {}).get("alternative_explanations"))
                ob["assessment"] = "CONFLICTING" if has_contra else "NOT_ESTABLISHED"
                drift_flags.append(f"assertion_without_backing:{ob.get('obligation_id')}")

    # Phase 8: Apply validated obligation-targeted challenges
    valid_doc_ids = {a.get("doc_id") for a in verified_atoms if a.get("verified")}
    ob_by_id = {o.get("obligation_id"): o for o in ledger}
    for ch in (challenges_out or {}).get("challenges", []):
        if not ch.get("invalidates_inference"):
            continue
        oid = ch.get("obligation_id")
        ob = ob_by_id.get(oid)
        if not ob:
            continue
        disp = (ch.get("disputed_inference") or "") + " " + (ch.get("missing_or_flawed_premise") or "")
        disp_low = disp.lower()
        # Reject full-month/cadence challenges on single_event/existential obligations
        if ob.get("required_quantifier") in ("single_event", "existential") and (
            "full month" in disp_low or "entire month" in disp_low or "6 snapshot" in disp_low or "six snapshot" in disp_low or "all hourly" in disp_low or "peak-load window" in disp_low or "peak load window" in disp_low
        ):
            drift_flags.append(f"rejected_quantifier_overreach:{oid}")
            continue
        # Require concrete premise or verified doc
        if not ch.get("missing_or_flawed_premise", "").strip():
            continue
        if valid_doc_ids and ch.get("verified_supporting_doc_id") and ch.get("verified_supporting_doc_id") not in valid_doc_ids:
            # Allow missing-premise challenges even without a new doc if it's a quantification/causal defect
            if ch.get("dispute_type") not in ("quantification", "causal_inference", "semantics"):
                continue
        ob["assessment"] = ch.get("proposed_obligation_assessment", "CONFLICTING")

    nec_obs = [o for o in ledger if o.get("necessary", True) and o.get("assessment") != "NOT_APPLICABLE"]
    if not nec_obs:
        return "INSUFFICIENT_CORPUS", "No applicable proof obligations could be evaluated.", drift_flags

    assessments = [o.get("assessment") for o in nec_obs]
    has_verified = any(a.get("verified") for a in verified_atoms) or coverage_state == "EXPLICIT_NO_EVIDENCE_FOUND"

    # Phase 7: Claim-type-specific decision rules over the obligation ledger
    if contract.claim_type == "causal_attribution":
        if "REFUTED" in assessments:
            return "CONTRADICTED", "Causal attribution proposition is refuted by verified records.", drift_flags
        if assessment.get("causal_attribution") == "SUPPORTED" and all(a == "ESTABLISHED" for a in assessments) and has_verified:
            return "SATISFIED", "Individual causal attribution is directly established by independent logs.", drift_flags
        return "UNRESOLVED", "General defect or symptom evidence does not prove individual causal attribution.", drift_flags

    if "REFUTED" in assessments:
        if not verified_atoms and coverage_state != "EXPLICIT_NO_EVIDENCE_FOUND":
            return "UNRESOLVED", "Refutation lacks verified source spans.", drift_flags
        return "CONTRADICTED", "Necessary proof obligation refuted by verified contemporaneous evidence.", drift_flags

    if "CONFLICTING" in assessments:
        return "UNRESOLVED", "Necessary proof obligations contain conflicting or uncorroborated assertions.", drift_flags

    if all(a == "ESTABLISHED" for a in assessments):
        if not any(a.get("verified") for a in verified_atoms):
            return "UNRESOLVED", "Cannot establish SATISFIED without verified source spans.", drift_flags
        return "SATISFIED", "All necessary proof obligations are established by verified evidence.", drift_flags

    # Remaining case: one or more necessary obligations are NOT_ESTABLISHED
    if contract.claim_type == "missing_evidence":
        return "INSUFFICIENT_CORPUS", "Corpus lacks the records required to evaluate this missing-evidence claim.", drift_flags

    svr = assessment.get("support_vs_refutation") or {}
    if svr.get("supports_original_proposition") and svr.get("alternative_explanations"):
        return "UNRESOLVED", "Supporting records and plausible alternative explanations remain unresolved.", drift_flags

    if coverage_state == "EXPLICIT_NO_EVIDENCE_FOUND" or assessment.get("missing_evidence"):
        return "INSUFFICIENT_CORPUS", "Corpus lacks the records required to establish necessary obligations.", drift_flags

    return "UNRESOLVED", "Necessary proof obligations remain not established.", drift_flags
