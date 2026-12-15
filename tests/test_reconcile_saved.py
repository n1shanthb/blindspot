import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "benchmark" / "scripts")]
import unittest

from blindspot.reasoning_prompts import obj, validate_schema
from reconcile_saved import prepare, normalize


class ReconciliationTests(unittest.TestCase):
    def setUp(self):
        self.groups = {"Q001": {"P1": [], "P2": []}, "Q002": {"P3": []}}
        index = {pid: ("doc", 0, 4, "text", "sha") for pid in ("P1", "P2", "P3")}
        questions = [dict(question_id=q, question="What happened?") for q in self.groups]
        _, self.schema = prepare(questions, self.groups, index)

    def test_scoped_pairs(self):
        for target in ("P2", "P1", "P3", "Q001", "doc:P2"):
            result = {"Q001": [dict(from_passage_id="P1", to_passage_id=target,
                                    type="QUALIFIES", explanation="Evidence limits the finding.")],
                      "Q002": []}
            self.assertEqual(validate_schema(result, obj(**self.schema)), target in ("P1", "P2"))
            accepted, rejected = normalize(result, self.groups)
            self.assertEqual(bool(accepted), target == "P2")
            self.assertEqual(bool(rejected), target != "P2")

    def test_missing_question(self):
        self.assertFalse(validate_schema({"Q001": []}, obj(**self.schema)))
        self.assertTrue(validate_schema({"Q001": [], "Q002": []}, obj(**self.schema)))
