"""Verified source spans and per-question associations."""
from dataclasses import dataclass, asdict
from hashlib import sha256
import re

from blindspot.verifier_v2 import verify_quote_span_strict


@dataclass(frozen=True)
class SourceSpan:
    span_id: str
    doc_id: str
    doc_sha256: str
    raw_start: int
    raw_end: int
    source_text: str
    verification_kind: str


@dataclass(frozen=True)
class EvidenceLink:
    question_id: str
    span_id: str
    discovery_role: str
    source_stage: str


class EvidenceStore:
    def __init__(self, docs):
        self.docs = docs
        self._spans = {}
        self._links = {}
        self.audit = []

    def admit_candidate(self, question_id, doc_id, quote, role, stage):
        doc = self.docs.get(doc_id)
        check = (verify_quote_span_strict(doc["raw"], quote) if doc else
                 {"verified": False, "kind": "UNKNOWN_DOCUMENT"})
        span = None
        if check["verified"]:
            digest = doc.get("meta", {}).get("sha256") or sha256(doc["raw"].encode()).hexdigest()
            start, end = check["raw_start"], check["raw_end"]
            key = sha256(repr((doc_id, digest, start, end)).encode()).hexdigest()
            span = self._spans.setdefault(key, SourceSpan(
                key, doc_id, digest, start, end, check["matched_text"], check["kind"]))
            self._links[EvidenceLink(question_id, key, role, stage)] = None
        normalized_start = -1
        normalized_length = 0
        if span:
            raw = doc["raw"]
            norm = doc.get("norm", "")
            normalized_body = re.sub(r"\s+", " ", raw)
            prefix_size = len(norm) - len(normalized_body) if norm.endswith(normalized_body) else 0
            normalized_start = prefix_size + len(re.sub(r"\s+", " ", raw[:span.raw_start]))
            normalized_length = len(re.sub(r"\s+", " ", span.source_text))
        self.audit.append(dict(check, question_id=question_id, doc_id=doc_id, quote=quote,
                               atom_id=span.span_id if span else None, source_stage=stage,
                               offset_norm=normalized_start, length=normalized_length))
        return span

    def get_span(self, span_id):
        return self._spans[span_id]

    def all_spans(self):
        return tuple(self._spans.values())

    def all_links(self):
        return tuple(self._links)

    def spans_for_question(self, question_id):
        return [self.get_span(key) for key in dict.fromkeys(
            link.span_id for link in self._links if link.question_id == question_id)]

    def build_source_packet(self, question_id, fits, count_tokens):
        spans = self.spans_for_question(question_id)
        references = [asdict(span) for span in spans]
        by_doc = {}
        for span in spans:
            by_doc.setdefault(span.doc_id, []).append(span)

        for padding in (1200, 600, 0):
            windows = []
            for doc_id, items in by_doc.items():
                raw = self.docs[doc_id]["raw"]
                if padding == 1200 and count_tokens(raw) <= 2500:
                    ranges = [(0, len(raw))]
                elif padding:
                    ranges = sorted((max(0, s.raw_start-padding),
                                     min(len(raw), s.raw_end+padding)) for s in items)
                else:
                    ranges = []
                merged = []
                for start, end in ranges:
                    if merged and start <= merged[-1][1]:
                        merged[-1][1] = max(merged[-1][1], end)
                    else:
                        merged.append([start, end])
                windows.extend(dict(doc_id=doc_id, start=a, end=b, text=raw[a:b])
                               for a, b in merged)
            packet = dict(spans=references, windows=windows)
            if fits(packet):
                return packet
        return None
