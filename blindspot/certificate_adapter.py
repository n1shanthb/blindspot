"""Adapt direct assessments to the existing investigation representation."""
from dataclasses import asdict


def evidence_atom(span, question_id, role=None):
    return dict(asdict(span), atom_id=span.span_id, claim_id=question_id,
                quote_span=span.source_text, matched_text=span.source_text,
                verified=True, role=role, verification_kind=span.verification_kind,
                length=len(span.source_text), offset_norm=span.raw_start)


def build_certificate(question, assessment, store, execution, error=None, flags=()):
    accepted = assessment if execution == "COMPLETED" else {}
    status = accepted.get("status")
    reason = accepted.get("reasoning_summary", "")
    def evidence(field):
        return [store.get_span(key).source_text for key in accepted.get(field, [])]

    audit = [row for row in store.audit if row["question_id"] == question.question_id]
    fields = dict(supporting_evidence=evidence("supporting_span_ids"),
                  contradictory_evidence=evidence("opposing_span_ids"),
                  missing_evidence=accepted.get("missing_evidence", []))
    roles = {link.span_id: link.discovery_role.lower() for link in store.all_links()
             if link.question_id == question.question_id}
    return dict(
        case_id=question.original_label or question.question_id, question_id=question.question_id,
        claim_under_investigation=question.original_text,
        entity_and_software_version_scope=" / ".join(filter(None, (question.entity_scope, question.version_scope))),
        relevant_time_interval=question.time_scope, execution_state=execution, error=error,
        integrity_state=("FAILED" if execution == "INTEGRITY_ERROR" else
                         "VERIFIED" if execution == "COMPLETED" else "NOT_EVALUATED"),
        candidate_assessment=assessment, review_flags=list(flags),
        final_epistemic_status=status, reasoning_summary=reason,
        decisive_distinction=accepted.get("decisive_distinction", ""),
        remaining_uncertainty=accepted.get("remaining_uncertainty", ""),
        alternative_explanations=accepted.get("alternative_explanations", []),
        semantic_classifications=[], proof_obligation_ledger=[], structured_challenges=[],
        evidence_atoms=[evidence_atom(s, question.question_id, roles[s.span_id])
                        for s in store.spans_for_question(question.question_id)],
        quotations_audit=audit, **fields,
        stage_cd_review=dict(derived_status=status, status_change_reason=reason,
                             review_mode="none", review_incomplete=False,
                             dimensions={}, structured_challenges=[], adversarial_challenges=[],
                             quotations_audit=audit, **fields))
