"""Direct Savant reasoning with mechanical evidence validation."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import json
import re
import time
from threading import Lock

from blindspot import transport
from blindspot.ingest import count_tokens as token_count
from blindspot.certificate_adapter import build_certificate, evidence_atom
from blindspot.evidence_store import EvidenceStore
from blindspot import reasoning_prompts as prompts


@dataclass(frozen=True)
class InvestigationQuestion:
    question_id: str
    original_text: str
    entity_scope: str = ""
    version_scope: str = ""
    time_scope: str = ""
    original_label: str = ""


@dataclass(frozen=True)
class ReasoningConfig:
    mode: str
    model: str = "subq-savant-1.4"
    reasoning_effort: str = "low"
    max_parallel_assessments: int = 3
    max_assessment_input_tokens: int = 16000
    discovery_output_tokens: int = 12000


def prepare_questions(objective):
    matches = list(re.finditer(r"(?m)(?:^|(?<=\n)|(?<=;)|(?<=:))[ \t]*(?:\(([A-Za-z]*\d+)\)|([0-9]+)[.)])[ \t]+", objective))
    if not matches:
        return [InvestigationQuestion("Q001", objective)]
    return [
        InvestigationQuestion(f"Q{i+1:03d}",
                              objective[m.end():matches[i+1].start() if i+1 < len(matches) else len(objective)].strip().removesuffix(";").rstrip(),
                              original_label=m.group(1) or m.group(2))
        for i, m in enumerate(matches)
    ]


def archive_for(docs):
    return "\n\n".join(f"=== DOCUMENT {key} ===\n{doc['raw']}" for key, doc in docs.items())


@dataclass(frozen=True)
class Request:
    suffix: str
    prompt: str
    props: dict
    limit: int
    hard: int


def direct_request(questions, archive, limitations=(), oracle=False):
    return Request(f"oracle_{questions[0].question_id}" if oracle else "direct",
                   prompts.build_direct_prompt(questions, archive, limitations),
                   prompts.DIRECT_PROPS, 6000 if oracle else 12000, 300 if oracle else 360)


def discovery_request(questions, archive, limit):
    return Request("discovery", prompts.build_discovery_prompt(questions, archive),
                   prompts.DISCOVERY_PROPS, limit, 900)


def parse_response(response, props):
    if response.get("status") != "completed" or response.get("finish_reason") != "completed":
        return None, response.get("error") or f"Request ended as {response.get('status')}"
    try:
        output = json.loads(response.get("output") or "")
    except ValueError as exc:
        return None, f"Invalid response JSON: {exc}"
    if not prompts.validate_schema(output, prompts.obj(**props)):
        return None, "Response schema mismatch"
    return output, None


def discovery_coverage(questions, output, store):
    ids = {q.question_id for q in questions}
    counts = Counter(row["question_id"] for row in output["coverage"])
    findings = {row["question_id"]: row["search_result"] for row in output["coverage"]}
    unknown = (counts.keys() - ids or
               {qid for p in output["passages"] for qid in p["question_ids"]} - ids)
    for row in output["passages"]:
        for qid in dict.fromkeys(row["question_ids"]):
            if qid in ids:
                store.admit_candidate(qid, row["doc_id"], row["quote"], row["role"], "discovery")
    return {
        qid: ("INVALID_COVERAGE" if unknown or counts[qid] != 1 or
              (findings.get(qid) == "FOUND") != bool(store.spans_for_question(qid))
              else findings[qid])
        for qid in sorted(ids)
    }


def validate_assessment(question, assessment, eligible, store):
    if assessment["question_id"] != question.question_id:
        return build_certificate(question, assessment, store, "INTEGRITY_ERROR", "QUESTION_ID_MISMATCH")
    cited = {key for field in prompts.SPAN_FIELDS for key in assessment[field]}
    error = ("UNKNOWN_OR_INELIGIBLE_SPAN" if cited - eligible else
             "DEFINITIVE_STATUS_WITHOUT_EVIDENCE" if not cited and assessment["status"] in
             ("SATISFIED", "CONTRADICTED") else
             "MISSING_REASONING_SUMMARY" if not assessment["reasoning_summary"].strip() else None)
    if error:
        return build_certificate(question, assessment, store, "INTEGRITY_ERROR", error)
    flags = [
        flag for status, field, flag in [
            ("SATISFIED", "supporting_span_ids", "NO_SUPPORTING_REFERENCE"),
            ("CONTRADICTED", "opposing_span_ids", "NO_OPPOSING_REFERENCE"),
            ("INSUFFICIENT_CORPUS", "missing_evidence", "MISSING_LIMITATION_DESCRIPTION"),
        ] if assessment["status"] == status and not assessment[field]
    ]
    return build_certificate(question, assessment, store, "COMPLETED", flags=flags)


def sum_usage(requests):
    known = [r["usage"] for r in requests if r.get("usage")]
    result = {key: sum(u.get(key) or 0 for u in known)
              for key in ("input_tokens", "output_tokens", "total_tokens")}
    details = [u.get("output_tokens_details") or {} for u in known]
    reasoning = [d["reasoning_tokens"] for d in details if d.get("reasoning_tokens") is not None]
    result["reasoning_tokens"] = sum(reasoning) if reasoning else None
    result["requests_missing_usage"] = len(requests) - len(known)
    return result


def run_evidence_investigation(questions, context_text, doc_map, api_key, run_label,
                               run_dir, config, progress_cb=None, cancel_event=None, *,
                               oracle_docs=None, saved_discovery=None, limitations=(),
                               discovery_archives=None, before_request=None):
    started = time.monotonic()
    questions = list(questions)
    ids = {q.question_id for q in questions}
    if not questions or len(ids) != len(questions):
        raise ValueError("A nonempty set of unique question IDs is required")
    if config.mode not in {"direct", "global_direct", "oracle_direct", "saved_evidence_direct"}:
        raise ValueError(f"Unknown reasoning mode {config.mode}")
    if config.max_parallel_assessments < 1:
        raise ValueError("Assessment concurrency must be positive")
    if config.mode == "oracle_direct" and (oracle_docs is None or set(oracle_docs) != ids):
        raise ValueError("Supply one source collection for every oracle question")
    manifest = []
    store = EvidenceStore(doc_map)
    coverage = {}
    store_lock = Lock()

    def emit(stage, message):
        if progress_cb:
            progress_cb(stage, message, None)

    def invoke(request):
        if cancel_event and cancel_event.is_set():
            return None, "CANCELLED"
        if before_request:
            before_request(request)
        if cancel_event and cancel_event.is_set():
            return None, "CANCELLED"
        response = transport.invoke(f"{run_label}_{request.suffix}", request.prompt, request.props,
                                    api_key, limit=request.limit, hard=request.hard,
                                    model=config.model, reasoning_effort=config.reasoning_effort,
                                    output_dir=run_dir)
        manifest.append(dict(label=request.suffix, **{k: response.get(k) for k in
                            ("usage", "elapsed_s", "status", "finish_reason", "request_id",
                             "prompt_hash", "schema_hash", "error")}))
        return parse_response(response, request.props)

    def failed(question, error, state="EXECUTION_ERROR", candidate=None):
        if error == "CANCELLED":
            state = "CANCELLED"
        return build_certificate(question, candidate, store, state, error)

    def direct_results(selected, archive, eligible, oracle=False):
        output, error = invoke(direct_request(selected, archive, limitations, oracle))
        if error:
            return [failed(q, error) for q in selected]
        with store_lock:
            return normalize_direct(selected, eligible, output)

    def normalize_direct(selected, eligible, output):
        rows = output["assessments"]
        counts = Counter(row["question_id"] for row in rows)
        by_id = {row["question_id"]: row for row in rows}
        selected_ids = {q.question_id for q in selected}
        results = []
        for q in selected:
            row = by_id.get(q.question_id)
            if counts.keys() - selected_ids or counts[q.question_id] != 1:
                results.append(failed(q, "UNKNOWN_DUPLICATE_OR_MISSING_QUESTION", "INTEGRITY_ERROR", row))
                continue
            normalized = {key: value for key, value in row.items() if key != "citations"}
            normalized.update({field: [] for field in prompts.SPAN_FIELDS})
            invalid = False
            for citation in row["citations"]:
                doc_id = citation["doc_id"]
                role = citation["role"]
                if doc_id not in eligible:
                    store.audit.append(dict(question_id=q.question_id, doc_id=doc_id,
                                            quote=citation["quote"], verified=False,
                                            kind="INELIGIBLE_DOCUMENT", source_stage="direct"))
                    invalid = True
                    continue
                span = store.admit_candidate(q.question_id, doc_id, citation["quote"], role, "direct")
                if span is None:
                    invalid = True
                    continue
                field = {"SUPPORT": "supporting_span_ids", "OPPOSE": "opposing_span_ids"}.get(
                    role, "qualifying_span_ids")
                normalized[field].append(span.span_id)
            results.append(failed(q, "INVALID_SOURCE", "INTEGRITY_ERROR", row) if invalid else
                           validate_assessment(q, normalized,
                                               {s.span_id for s in store.spans_for_question(q.question_id)}, store))
        return results

    def assess_packet(question):
        qid = question.question_id
        state = coverage[qid]
        if state == "INVALID_COVERAGE":
            return failed(question, state, "INTEGRITY_ERROR")
        caveats = [*limitations, "Discovery result: " + state]
        def prompt_for(packet):
            return prompts.build_assessment_prompt(question, packet, caveats)
        packet = store.build_source_packet(
            qid, lambda item: token_count(prompt_for(item)) <= config.max_assessment_input_tokens,
            token_count)
        if packet is None:
            return failed(question, "PACKET_OVERFLOW")
        output, error = invoke(Request(f"assess_{qid}", prompt_for(packet), prompts.ASSESS_PROPS, 6000, 300))
        if error:
            return failed(question, error)
        return validate_assessment(question, output, {s["span_id"] for s in packet["spans"]}, store)

    if config.mode == "direct":
        emit("stage_cd_review", "Assessing questions against original documents.")
        results = direct_results(questions, context_text, doc_map)
    elif config.mode == "oracle_direct":
        emit("stage_cd_review", "Assessing each question against its supplied documents.")
        # Requests run concurrently. Source admission is serialized.
        def oracle(question):
            sources = oracle_docs[question.question_id]
            return direct_results([question], archive_for(sources), sources, oracle=True)[0]
        with ThreadPoolExecutor(max_workers=config.max_parallel_assessments) as pool:
            results = list(pool.map(oracle, questions))
    else:
        output, error = saved_discovery, None
        if config.mode == "global_direct":
            emit("stage_a_discovery", "Reading original documents and locating evidence.")
            if discovery_archives is None:
                output, error = invoke(discovery_request(questions, context_text, config.discovery_output_tokens))
            else:
                output = {"coverage": [], "passages": []}
                batches = []
                for index, chunk_docs in enumerate(discovery_archives):
                    request = discovery_request(questions, archive_for(chunk_docs), config.discovery_output_tokens)
                    result, error = invoke(Request(f"map_{index:03d}", request.prompt, request.props,
                                                   request.limit, request.hard))
                    if error:
                        break
                    if Counter(r["question_id"] for r in result["coverage"]) != Counter(ids):
                        error = "INVALID_MAP_COVERAGE"
                        break
                    if any(row["doc_id"] not in chunk_docs for row in result["passages"]):
                        error = "INELIGIBLE_MAP_DOCUMENT"
                        break
                    batches.append(result)
                for batch in batches:
                    output["passages"].extend(batch["passages"])
                output["coverage"] = [
                    dict(question_id=q.question_id, search_result="FOUND" if any(
                        row["question_id"] == q.question_id and row["search_result"] == "FOUND"
                        for batch in batches for row in batch["coverage"]) else "NONE_LOCATED")
                    for q in questions]
        if error or output is None:
            results = [failed(q, error or "MISSING_DISCOVERY") for q in questions]
        else:
            emit("stage_b_verification", "Verifying original source passages.")
            coverage = discovery_coverage(questions, output, store)
            emit("stage_cd_review", "Assessing questions against verified evidence.")
            with ThreadPoolExecutor(max_workers=config.max_parallel_assessments) as pool:
                results = list(pool.map(assess_packet, questions))
    relationships = []
    for certificate in results:
        certificate["reasoning_mode"] = config.mode
        if certificate["execution_state"] != "COMPLETED":
            continue
        for field, relation in zip(prompts.SPAN_FIELDS, ("SUPPORTS", "OPPOSES", "QUALIFIES")):
            for span_id in certificate["candidate_assessment"][field]:
                relationships.append(dict(from_id=span_id, to_id=certificate["case_id"],
                                          relation_type=relation,
                                          provenance_doc_id=store.get_span(span_id).doc_id))
    manifest.sort(key=lambda row: row["label"])
    status = ("cancelled" if cancel_event and cancel_event.is_set() else
              "completed" if all(r["execution_state"] == "COMPLETED" for r in results) else "partial")
    return dict(status=status, execution_state=status.upper(), certificates=results,
                pipeline_version="direct_reasoning_v1", reasoning_mode=config.mode,
                wall_elapsed_s=time.monotonic()-started, total_usage=sum_usage(manifest),
                request_elapsed_sum_s=sum(r["elapsed_s"] or 0 for r in manifest),
                request_manifest=manifest, compilation_coverage=coverage,
                evidence_graph=dict(evidence_atoms=[evidence_atom(s, None) for s in store.all_spans()],
                                    relationships=relationships,
                                    coverage_limitations=[*limitations, *[
                                        dict(claim_id=qid, limitation=state)
                                        for qid, state in coverage.items() if state != "FOUND"]]))
