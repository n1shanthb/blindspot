"""Expected-set scoring for direct reasoning runs."""
from collections import Counter


def score_reasoning(expected_cases, predictions, evidence_annotations=None,
                    document_manifest=None, *, investigation=None):
    expected = {c.get("case_id", c.get("id")): c for c in expected_cases}
    duplicates = Counter(p["case_id"] for p in predictions)
    predictions_by_id = {p["case_id"]: p for p in predictions}
    outcomes = {}
    counters = Counter()
    numerator = Counter()
    denominator = Counter()
    for case_id, gold in expected.items():
        p = predictions_by_id.get(case_id)
        if p is None or duplicates[case_id] != 1:
            outcomes[case_id] = {"state": "MISSING" if p is None else "DUPLICATE"}
            counters[outcomes[case_id]["state"]] += 1
            p = {}
        else:
            state = p.get("execution_state", "EXECUTION_ERROR")
            status = p.get("final_epistemic_status")
            candidate = p.get("candidate_assessment") or {}
            gold_status = gold.get("derived_status", gold.get("expected"))
            counters[state] += 1
            counters["correct"] += state == "COMPLETED" and status == gold_status
            counters["candidate_correct"] += candidate.get("status") == gold_status
            outcomes[case_id] = dict(state=state, status=status, expected=gold_status,
                                     match=state == "COMPLETED" and status == gold_status)
            if candidate.get("status") in ("SATISFIED", "CONTRADICTED"):
                counters["unsupported_definitive"] += (state == "INTEGRITY_ERROR" or
                    bool(set(p.get("review_flags", [])) &
                         {"NO_SUPPORTING_REFERENCE", "NO_OPPOSING_REFERENCE"}))
        spans = [s for s in p.get("evidence_atoms", []) if s.get("verified")]
        doc_ids = {s["doc_id"] for s in spans}
        required = set(gold.get("required_doc_ids", []))
        numerator["required_document"] += len(required & doc_ids)
        denominator["required_document"] += len(required)
        dimension_prediction = p.get("dimensions", {})
        for dimension, value in gold.get("dimensions", {}).items():
            if value != "NOT_APPLICABLE":
                denominator["dimensions"] += 1
                numerator["dimensions"] += dimension_prediction.get(dimension) == value
        annotations = (evidence_annotations or {}).get(case_id, {})
        def recovered(ref):
            return any(s["doc_id"] == ref["doc_id"] and
                       s["raw_start"] <= ref["raw_start"] < ref["raw_end"] <= s["raw_end"]
                       for s in spans)
        for key in ("decisive_spans", "opposing_spans"):
            refs = annotations.get(key, [])
            denominator[key] += len(refs)
            numerator[key] += sum(map(recovered, refs))
        chains = annotations.get("chains", [])
        denominator["chains"] += len(chains)
        numerator["chains"] += sum(all(map(recovered, chain)) for chain in chains)
        if "causal_overclaim" in annotations and p.get("execution_state") == "COMPLETED":
            denominator["causal_review"] += 1
            numerator["causal_review"] += bool(annotations["causal_overclaim"])
    audit = [quote for p in predictions for quote in p.get("quotations_audit", [])]
    investigation = investigation or {}
    return dict(
        accuracy=dict(correct=counters["correct"], total=len(expected)),
        completed_only=dict(correct=counters["correct"], total=counters["COMPLETED"]),
        candidate_accuracy=dict(correct=counters["candidate_correct"], total=len(expected)),
        execution_failures=counters["EXECUTION_ERROR"], integrity_failures=counters["INTEGRITY_ERROR"],
        cancelled=counters["CANCELLED"], missing=counters["MISSING"],
        duplicates=sorted(key for key, count in duplicates.items() if count > 1),
        unknown_case_ids=sorted(predictions_by_id.keys()-expected.keys()),
        quotes=dict(attempted=len(audit), verified=sum(bool(q.get("verified")) for q in audit)),
        unsupported_definitive=counters["unsupported_definitive"],
        causal_overclaims=numerator["causal_review"] if denominator["causal_review"] else None,
        recall={key: dict(recovered=numerator[key], total=denominator[key])
                for key in ("required_document", "decisive_spans", "opposing_spans", "chains")},
        dimensions=(dict(correct=numerator["dimensions"], total=denominator["dimensions"])
                    if any("dimensions" in p for p in predictions) else None),
        request_count=len(investigation.get("request_manifest", [])), usage=investigation.get("total_usage"),
        wall_elapsed_s=investigation.get("wall_elapsed_s"), per_case=outcomes)


def main():
    import argparse
    import json
    from pathlib import Path

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("expected", type=Path)
    parser.add_argument("result", type=Path)
    parser.add_argument("--evidence-annotations", type=Path)
    args = parser.parse_args()
    expected = json.loads(args.expected.read_text(encoding="utf-8"))
    result = json.loads(args.result.read_text(encoding="utf-8"))
    annotations = (json.loads(args.evidence_annotations.read_text(encoding="utf-8"))
                   if args.evidence_annotations else None)
    print(json.dumps(score_reasoning(expected["cases"], result["certificates"],
                                     annotations, investigation=result), indent=2))


if __name__ == "__main__":
    main()
