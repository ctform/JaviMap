import hashlib
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.prepare_style_config import prepare


class StyleConfigTests(unittest.TestCase):
    def test_rejects_duplicates_and_ignores_distant_candidates(self):
        data = json.dumps({"g": [["style-magazine"]], "t": [["a", 0], ["b", 0]]}).encode()
        rows = [{"marker_id": "a", "key": "0x12345678", "group": "style-magazine",
                 "status": "candidate_review", "distance_2d": 1},
                {"marker_id": "b", "key": "0x12345678", "group": "style-magazine",
                 "status": "candidate_review", "distance_2d": 6}]
        report = {"schema": 1, "build": "1.0.2.1", "entries": rows,
                  "input_sha256": {"javimap_data": hashlib.sha256(data).hexdigest()}}
        self.assertEqual(prepare(report, data), {"a": "0x12345678"})
        rows[1]["distance_2d"] = 2
        with self.assertRaises(ValueError):
            prepare(report, data)
