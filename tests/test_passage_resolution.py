import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "benchmark" / "scripts")]
import unittest
from passage_resolution import validate_discovery


class TestCoverage(unittest.TestCase):
    def test_coverage_independent_of_passage_validity(self):
        index = {"P1": ("doc",), "P2": ("other",)}
        data = dict(coverage=[dict(question_id=q, search_result="NONE_LOCATED")
                              for q in ("A", "C", "C")],
                    passages=[dict(question_id=q, passage_id=p) for q,p in [
                        ("A","P1"), ("B","[P1]"), ("C","doc [P1]"), ("D","P1"),
                        ("A","other [P1]"), ("B","P2"), ("A",""), ("C","invented")]])
        good, bad, issues = validate_discovery(data, {"A","B","C"}, {"P1"}, index)
        self.assertEqual([row["question_id"] for row in good], ["A","B","C"])
        self.assertEqual(len(bad),5)
        self.assertEqual(issues,dict(A="INCONSISTENT_COVERAGE",B="MISSING_COVERAGE",
                                     C="DUPLICATE_COVERAGE"))

    def test_missing_coverage_does_not_fabricate_sources(self):
        good,bad,issues = validate_discovery(dict(coverage=[],passages=[]),{"A"},set(),{})
        self.assertEqual((good,bad,issues),([],[],{"A":"MISSING_COVERAGE"}))
