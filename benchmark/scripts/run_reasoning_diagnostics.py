"""Explicit, budgeted diagnostics. The default is an offline dry run."""
import argparse
from dataclasses import dataclass
import json
from collections import Counter
from math import log
from pathlib import Path
import re
from threading import Lock

from blindspot import transport
from blindspot import direct_reasoning as reasoning
from blindspot.ingest import ID_PAT, token_estimate_method
from blindspot.verifier_v2 import GT_V2_PATH, load_corpus_records
from score_reasoning import score_reasoning

BASE = Path(__file__).resolve().parent.parent.parent
RUNS = BASE / "runs"
GRID = "live_1797176101_42771f"
MODES = ("gridpulse-direct", "horizon-case-oracle", "gridpulse-saved-packets",
         "horizon-saved-packets", "gridpulse-global", "horizon-global",
         "matched-retrieval", "matched-map")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def frozen_docs():
    return {key: dict(doc, raw=doc["raw"].partition("\n")[2])
            for key, doc in load_corpus_records().items()}


def gridpulse():
    saved = read(RUNS / "investigations" / f"{GRID}.json")
    docs = read(RUNS / "investigations" / f"{GRID}_docs.json")
    expected = read(BASE / "examples" / "gridpulse" / "frozen_expected_outcomes.json")["cases"]
    questions = reasoning.prepare_questions(saved["objective"])
    if len(docs) != 16 or len(questions) != 8:
        raise ValueError("GridPulse artifacts do not contain the expected document and question counts")
    return questions, docs, expected


def horizon():
    expected = read(GT_V2_PATH)["cases"]
    questions = [
        reasoning.InvestigationQuestion(f"Q{i:03d}", case["claim_under_investigation"],
                                        case["entity_scope"], case["software_version_scope"],
                                        case["time_interval"], case["case_id"])
        for i, case in enumerate(expected, 1)
    ]
    return questions, frozen_docs(), expected


def case_sources(questions, docs, expected):
    return {q.question_id: {key: docs[key] for key in case["required_doc_ids"]}
            for q, case in zip(questions, expected)}


def saved_candidates(prefix, questions):
    id_map = {q.original_label: q.question_id for q in questions}
    coverage = []
    passages = []
    for index in range(2):
        response = read(RUNS / f"{prefix}_compile_{index}.json")
        for key, entry in json.loads(response["output"])["claims_by_id"].items():
            qid = id_map[key]
            coverage.append(dict(question_id=qid, search_result=(
                "NONE_LOCATED" if entry["evidence_discovery_status"] == "EXPLICIT_NO_EVIDENCE_FOUND"
                else "FOUND")))
            for field, role in (("supporting_atoms", "SUPPORT"), ("contradictory_atoms", "OPPOSE"),
                                ("requirement_atoms", "REQUIREMENT"), ("context_atoms", "CONTEXT"),
                                ("qualifying_atoms", "QUALIFICATION")):
                passages.extend(dict(question_ids=[qid], doc_id=row["doc_id"],
                                     quote=row["quote_span"], role=role)
                                for row in entry.get(field, []))
            # Preserve passages in legacy buckets beyond the common roles.
            handled = {"supporting_atoms", "contradictory_atoms", "requirement_atoms",
                       "context_atoms", "qualifying_atoms"}
            for field in entry.keys() - handled:
                if field.endswith("_atoms"):
                    passages.extend(dict(question_ids=[qid], doc_id=row["doc_id"],
                                         quote=row["quote_span"], role="QUALIFICATION")
                                    for row in entry[field])
    return dict(coverage=coverage, passages=passages)


def lexical(text):
    return re.findall(r"[a-z0-9]+(?:[-.][a-z0-9]+)*", text.lower())


def matched_retrieval(questions, docs):
    terms = {key: Counter(lexical(doc["raw"])) for key, doc in docs.items()}
    lengths = {key: sum(row.values()) for key, row in terms.items()}
    mean = sum(lengths.values()) / len(terms) or 1
    df = Counter(term for row in terms.values() for term in row)
    def rank(query):
        def score(key):
            return sum(log(1 + (len(terms)-df[t]+0.5)/(df[t]+0.5)) *
                       (terms[key][t]*2.2)/(terms[key][t]+1.2*(0.25+0.75*lengths[key]/mean))
                       for t in query if terms[key][t])
        return sorted(terms, key=lambda key: (-score(key), key))
    pooled = set()
    for q in questions:
        initial = rank(set(lexical(" ".join((q.original_text, q.entity_scope, q.version_scope, q.time_scope)))))[:8]
        refs = {token for key in initial for match in ID_PAT.finditer(docs[key]["raw"])
                for token in lexical(match.group()) if any(ch.isdigit() for ch in token)}
        extra = [key for key in rank(refs) if key not in initial and refs.intersection(terms[key])][:8]
        pooled.update(initial + extra)
    return {key: doc for key, doc in docs.items() if key in pooled}


def map_archives(docs, limit=180000):
    batches, batch, size = [], {}, 0
    for key, doc in docs.items():
        tokens = reasoning.token_count(reasoning.archive_for({key: doc})) + 2
        if batch and size + tokens > limit:
            batches.append(batch)
            batch, size = {}, 0
        batch[key], size = doc, size + tokens
    if batch:
        batches.append(batch)
    return batches


@dataclass
class Plan:
    questions: list
    docs: dict
    expected: list
    config: reasoning.ReasoningConfig
    options: dict
    requests: list
    pending_assessments: int = 0


def plan_mode(mode):
    questions, docs, expected = gridpulse() if mode.startswith("gridpulse") else horizon()
    options, requests = {}, []
    pending = 0
    if mode == "gridpulse-direct":
        kind = "direct"
        requests = [reasoning.direct_request(questions, reasoning.archive_for(docs))]
    elif mode == "horizon-case-oracle":
        kind = "oracle_direct"
        sources = case_sources(questions, docs, expected)
        options["oracle_docs"] = sources
        docs = {key: doc for subset in sources.values() for key, doc in subset.items()}
        requests = [reasoning.direct_request([q], reasoning.archive_for(sources[q.question_id]),
                                             oracle=True) for q in questions]
    elif mode.endswith("saved-packets"):
        kind = "saved_evidence_direct"
        options["saved_discovery"] = saved_candidates(
            GRID if mode.startswith("gridpulse") else "phase8_oracle_recovery", questions)
    else:
        kind = "global_direct"
        if mode == "horizon-global":
            docs = {key: doc for subset in case_sources(questions, docs, expected).values()
                    for key, doc in subset.items()}
        elif mode == "matched-retrieval":
            docs = matched_retrieval(questions, docs)
        elif mode == "matched-map":
            options["discovery_archives"] = map_archives(docs)
        limit = 8000 if mode == "gridpulse-global" else 12000
        requests = [reasoning.discovery_request(questions, archive, limit) for archive in
                    ([reasoning.archive_for(batch) for batch in options["discovery_archives"]]
                     if "discovery_archives" in options else [reasoning.archive_for(docs)])]
        pending = len(questions)
    config = reasoning.ReasoningConfig(kind, discovery_output_tokens=8000 if mode == "gridpulse-global" else 12000)
    if kind == "saved_evidence_direct":
        store = reasoning.EvidenceStore(docs)
        coverage = reasoning.discovery_coverage(questions, options["saved_discovery"], store)
        for q in questions:
            state = coverage[q.question_id]
            if state == "INVALID_COVERAGE":
                continue
            def prompt(packet):
                return reasoning.prompts.build_assessment_prompt(q, packet, ["Discovery result: " + state])
            packet = store.build_source_packet(q.question_id, lambda item:
                reasoning.token_count(prompt(item)) <= config.max_assessment_input_tokens, reasoning.token_count)
            if packet is not None:
                requests.append(reasoning.Request(f"assess_{q.question_id}", prompt(packet),
                                                  reasoning.prompts.ASSESS_PROPS, 6000, 300))
    return Plan(questions, docs, expected, config, options, requests, pending)


def estimate(plan):
    rows = [dict(request=r.suffix, input_estimate=reasoning.token_count(r.prompt),
                 output_limit=r.limit, deadline_seconds=r.hard) for r in plan.requests]
    return dict(cases=len(plan.questions), documents=len(plan.docs), document_ids=list(plan.docs),
                token_estimate_method=token_estimate_method(), requests=rows,
                pending_assessment_upper_bound=plan.pending_assessments,
                calls=len(rows)+plan.pending_assessments,
                input_estimate=sum(r["input_estimate"] for r in rows)
                + plan.pending_assessments*plan.config.max_assessment_input_tokens,
                output_allocation=sum(r["output_limit"] for r in rows)+plan.pending_assessments*6000)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=MODES)
    parser.add_argument("--output-dir", type=Path)
    execute = parser.add_mutually_exclusive_group()
    execute.add_argument("--dry-run", action="store_true")
    execute.add_argument("--allow-api", action="store_true")
    for flag in ("calls", "input-tokens", "output-tokens"):
        parser.add_argument(f"--max-{flag}", type=int)
    args = parser.parse_args(argv)
    plan = plan_mode(args.mode)
    preflight = estimate(plan)
    if not args.allow_api:
        print(json.dumps(preflight, indent=2))
        return
    limits = (args.max_calls, args.max_input_tokens, args.max_output_tokens)
    planned = (preflight["calls"], preflight["input_estimate"], preflight["output_allocation"])
    if not args.output_dir or any(limit is None or limit < cost for limit, cost in zip(limits, planned)):
        parser.error("Execution requires a new --output-dir and explicit budgets covering the preflight.")
    directory = args.output_dir.resolve()
    if directory == RUNS.resolve() or RUNS.resolve() in directory.parents or directory.exists():
        parser.error("Use a new output directory outside the historical runs directory.")
    directory.mkdir(parents=True)
    (directory / "preflight.json").write_text(json.dumps(preflight, indent=2), encoding="utf-8")
    usage = [0, 0, 0]
    lock = Lock()
    def reserve(request):
        with lock:
            costs = (1, reasoning.token_count(request.prompt), request.limit)
            proposed = [current+cost for current, cost in zip(usage, costs)]
            if any(cost > limit for cost, limit in zip(proposed, limits)):
                raise RuntimeError("Diagnostic budget exhausted before request")
            usage[:] = proposed
    result = reasoning.run_evidence_investigation(
        plan.questions, reasoning.archive_for(plan.docs), plan.docs, transport.getkey(),
        args.mode, directory, plan.config, before_request=reserve, **plan.options)
    result["score"] = score_reasoning(plan.expected, result["certificates"], investigation=result)
    (directory / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(result["score"], indent=2))


if __name__ == "__main__":
    main()
