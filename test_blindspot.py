"""Automated tests for Blindspot ingestion, v2 verifier, recorded/live API, and UI."""
import json
import threading
import unittest
import urllib.request
from pathlib import Path
from http.server import ThreadingHTTPServer

import sys
BASE = Path(r"e:\avent\blindspot_gate")
sys.path.insert(0, str(BASE))

from blindspot.ingest import assemble_global_context, ingest_documents
from blindspot.engine import load_recorded_investigation
from blindspot.server import Handler
from verifier_v2 import load_corpus_records, verify_quote_span


class BlindspotTests(unittest.TestCase):
    def test_ingest_dedup_and_token_count(self):
        docs = [
            {"id": "D1", "title": "PEAK 1", "text": "Branch 106129 PC0153498 in 2008. " * 20},
            {"id": "D2", "title": "PEAK 1 dup", "text": "Branch 106129 PC0153498 in 2008. " * 20},
            {"id": "D3", "title": "PEAK 2", "text": "FAD138824 HNG-X 01.00 PC0204765 in 2010. " * 15},
        ]
        res = ingest_documents(docs)
        self.assertEqual(res["accepted_count"], 2)
        self.assertEqual(res["duplicate_count"], 1)
        self.assertGreater(res["total_o200k_tokens"], 50)
        packed, meta = assemble_global_context(res["documents"])
        self.assertIn("DOCUMENT D1", packed)
        self.assertEqual(len(meta), 2)

    def test_span_verifier_positive_and_negative(self):
        docs = load_corpus_records()
        pol1313 = docs["POL00001313"]
        ok = verify_quote_span(pol1313, "known software problem (PC0153498) which causes a non-zero trading position")
        self.assertTrue(ok["verified"])
        self.assertGreater(ok["offset_norm"], 0)
        bad = verify_quote_span(pol1313, "this fabricated sentence does not appear anywhere in the document")
        self.assertFalse(bad["verified"])

    def test_recorded_investigation_integrity(self):
        rec = load_recorded_investigation()
        self.assertEqual(rec["mode"], "recorded")
        self.assertEqual(rec["corpus_summary"]["frozen_doc_count"], 434)
        self.assertEqual(len(rec["certificates"]), 8)
        c1 = next(c for c in rec["certificates"] if c["case_id"] == "C1_RPM_BRANCH_106129_HNGX")
        self.assertEqual(c1["final_epistemic_status"], "CONTRADICTED")
        self.assertEqual(c1["v2_ground_truth"]["dimensions"]["individual_causation_established"], "UNKNOWN")

    def test_http_server_endpoints(self):
        srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        port = srv.server_address[1]
        th = threading.Thread(target=srv.serve_forever, daemon=True)
        th.start()
        try:
            health = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health").read())
            self.assertTrue(health["ok"])
            doc = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{port}/api/doc?id=POL00001313").read())
            self.assertEqual(doc["id"], "POL00001313")
            export = urllib.request.urlopen(f"http://127.0.0.1:{port}/api/export").read().decode("utf-8")
            self.assertIn("Blindspot Evidence Integrity Report", export)
        finally:
            srv.shutdown()
            srv.server_close()


if __name__ == "__main__":
    unittest.main()
