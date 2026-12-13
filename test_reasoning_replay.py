import unittest
from unittest.mock import patch

from replay_reasoning import replay
from run_reasoning_diagnostics import RUNS, read


class ReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch("transport.invoke", side_effect=AssertionError("Replay called the provider")):
            cls.grid = replay("gridpulse")
            cls.horizon = replay("horizon_oracle")

    def test_gridpulse_baselines(self):
        self.assertEqual(self.grid["scores"], dict(r0=5, r1=4, r2=2, r3=2, r4=5))
        rows = {row["case_id"]: row for row in self.grid["per_case"]}
        self.assertGreater(rows["V1"]["verified_span_count"], 0)
        self.assertEqual(rows["V3"]["r4"], "CONTRADICTED")
        self.assertIn("(no firmware defect)", rows["V4"]["original_question"])
        self.assertIn("vs", rows["V7"]["original_question"])

    def test_horizon_historical_failures(self):
        self.assertEqual(self.horizon["scores"]["r2"], 4)
        self.assertEqual(self.horizon["scores"]["r3"], 4)
        rows = self.horizon["per_case"]
        self.assertTrue(rows[4]["challenge_order_sensitive"])
        self.assertEqual(rows[7]["execution_error"], "hard deadline")
        self.assertEqual(rows[7]["r2"], "EXECUTION_ERROR")

    def test_c1_witness(self):
        audit = read(RUNS / "c1_c6_c7_audit.json")
        quotes = audit["arm_A_C1"]["exact_source_quotations_and_locations"]
        self.assertTrue({"POL00001313", "POL00028898"} <= {q["doc_id"] for q in quotes})
        self.assertTrue(any("Cancel button" in q["quote"] for q in quotes))


if __name__ == "__main__":
    unittest.main()
