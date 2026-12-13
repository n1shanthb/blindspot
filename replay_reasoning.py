"""Replay historical GridPulse and Horizon inference artifacts without network access."""
import argparse
import json
from pathlib import Path

from blindspot.recovery_pipeline import (VerifiedEvidenceRegistry, _admit_claim_entry,
                                        build_claim_contract_from_dict, validate_compilation_coverage)
from blindspot.semantic_ledger import adjudicate_obligation_ledger
from run_phase8_oracle import map_v2_case_to_contract
from run_reasoning_diagnostics import GRID, RUNS, gridpulse, horizon, read
from verifier_v2 import load_corpus_records, verify_quote_span_strict


def optional_response(prefix, stage, cid):
    path = RUNS / f"{prefix}_{stage}_{cid}.json"
    return read(path) if path.exists() else {}


def output(response):
    if response.get("status") == "completed" and response.get("finish_reason") == "completed":
        return json.loads(response["output"])
    return {}


def replay(kind):
    if kind == "gridpulse":
        questions, docs, expected = gridpulse()
        saved = read(RUNS / "investigations" / f"{GRID}.json")
        finals = {c["case_id"]: c["stage_cd_review"]["derived_status"] for c in saved["certificates"]}
        prefix = GRID
        contracts = [build_claim_contract_from_dict(row)
                     for row in output(read(RUNS / f"{GRID}_contracts.json"))["contracts"]]
        legacy_docs = {key: dict(doc, norm_lower=doc["norm"].lower()) for key, doc in docs.items()}
    else:
        questions, docs, expected = horizon()
        prefix = "phase8_oracle_recovery"
        summary = read(RUNS / "phase8_oracle_summary.json")
        finals = {row["case_id"]: row["final"] for row in summary["per_case"]}
        contracts = list(map(map_v2_case_to_contract, expected))
        legacy_docs = load_corpus_records()
    registry = VerifiedEvidenceRegistry(legacy_docs)
    compiled = {}
    for index in range(2):
        batch = output(read(RUNS / f"{prefix}_compile_{index}.json"))
        compiled.update(batch["claims_by_id"])
    for cid, entry in compiled.items():
        _admit_claim_entry(cid, entry, registry)
    coverage = validate_compilation_coverage(contracts, compiled, registry)
    rows = []
    for q, contract, gold in zip(questions, contracts, expected):
        cid = q.original_label
        assessment_result = optional_response(prefix, "assess", cid)
        assessment = output(assessment_result)
        challenge = output(optional_response(prefix, "chal", cid))
        state = coverage[cid]["state"]
        for extra in assessment.get("additional_evidence_atoms", []):
            registry.admit_atom(cid, extra, extra.get("role", "supporting"), "claim_assess")
        atoms = registry.atoms_for_claim(cid)
        def verdict(review):
            if not assessment:
                return "EXECUTION_ERROR"
            return adjudicate_obligation_ledger(
                contract, assessment, review, atoms, coverage_state=state)[0]
        original_obligations = {row["obligation_id"]: row["assessment"]
                                for row in assessment.get("proof_obligation_ledger", [])}
        changes = [dict(obligation_id=c["obligation_id"],
                        original=original_obligations.get(c["obligation_id"]),
                        proposed=c.get("proposed_obligation_assessment"),
                        premise=c.get("missing_or_flawed_premise"), dispute_type=c.get("dispute_type"))
                   for c in challenge.get("challenges", []) if c.get("invalidates_inference")]
        reversed_review = dict(challenge, challenges=list(reversed(challenge.get("challenges", []))))
        strict = {a["atom_id"]: verify_quote_span_strict(docs[a["doc_id"]]["raw"], a["quote_span"])
                  for a in atoms if a["doc_id"] in docs}
        proposed = assessment.get("proposed_status", "EXECUTION_ERROR")
        r4 = proposed
        if proposed in ("SATISFIED", "CONTRADICTED"):
            field = ("supports_original_proposition" if proposed == "SATISFIED" else
                     "refutes_original_proposition")
            references = assessment.get("support_vs_refutation", {}).get(field, [])
            if not any(strict.get(ref, {}).get("verified") for ref in references):
                r4 = "INTEGRITY_ERROR"
        rows.append(dict(case_id=cid, original_question=q.original_text,
                         generated_proposition=contract.proposition,
                         frozen_status=gold.get("expected", gold.get("derived_status")),
                         r0=proposed, r1=verdict(None), r2=verdict(challenge),
                         r3=finals[cid], r4=r4, r2_reversed=verdict(reversed_review),
                         challenge_order_sensitive=(verdict(challenge) != verdict(reversed_review)),
                         challenge_proposals=changes, verified_span_count=sum(a["verified"] for a in atoms),
                         unverified_span_count=sum(not a["verified"] for a in atoms),
                         execution_state=assessment_result.get("status"),
                         execution_error=assessment_result.get("error")))
    scores = {arm: sum(row[arm] == row["frozen_status"] for row in rows)
              for arm in ("r0", "r1", "r2", "r3", "r4")}
    effects = {}
    for before, after in (("r0", "r1"), ("r1", "r2"), ("r0", "r3")):
        changed = [row for row in rows if row[before] != row[after]]
        effects[f"{before}_to_{after}"] = dict(
            beneficial=[row["case_id"] for row in changed if row[after] == row["frozen_status"]],
            harmful=[row["case_id"] for row in changed if row[before] == row["frozen_status"]],
            other=[row["case_id"] for row in changed if row["frozen_status"] not in
                   (row[before], row[after])],
        )
    return dict(scores=scores, total=len(rows), effects=effects, per_case=rows)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("gridpulse", "horizon_oracle", "all"))
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args(argv)
    modes = ("gridpulse", "horizon_oracle") if args.mode == "all" else (args.mode,)
    result = {mode: replay(mode) for mode in modes}
    report = json.dumps(result, indent=2, ensure_ascii=True)
    if args.output_dir:
        target = args.output_dir.resolve()
        if target == RUNS.resolve() or RUNS.resolve() in target.parents:
            parser.error("Choose an output directory outside historical runs.")
        target.mkdir(parents=True, exist_ok=False)
        (target / "replay.json").write_text(report, encoding="utf-8")
    else:
        print(report)


if __name__ == "__main__":
    main()
