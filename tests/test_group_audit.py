import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.audit_progress_group import audit


class AuditTests(unittest.TestCase):
    def test_coverage_and_duplicates(self):
        data = {"g": [["sample"]], "t": [["a", 0, "", "", "", 1, 2],
                                         ["a", 0, "", "", "", None, 2]]}
        result = audit(data, {}, "sample")
        self.assertEqual(result["duplicate_ids"], ["a"])
        self.assertEqual(result["missing_coordinates"], 1)
        with self.assertRaises(ValueError):
            audit(data, {}, "absent")
