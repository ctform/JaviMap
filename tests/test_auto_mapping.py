import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.build_auto_mapping import parse_style_spots, match_style


class MappingTests(unittest.TestCase):
    def setUp(self):
        self.source = '''{ id = "style", name = "Magazines", one = "Magazine", spots = {
{ "k00000001", 1.0, 2.0, 3.0, "Style, Lucia", key = 0x00000001 },
{ "k00000002", 20.0, 2.0, 3.0, key = 0x00000002 },
} },'''
        self.data = {"g": [["style-magazine"]], "t": [
            ["a", 0, "", "", "", 1, 2],
            ["b", 0, "", "", "", 20, 2],
        ]}

    def test_unique_matches_are_candidates_only(self):
        report = match_style(self.data, parse_style_spots(self.source))
        self.assertEqual([r["status"] for r in report], ["candidate_review"] * 2)
        self.assertEqual(report[0]["key"], "0x00000001")

    def test_reverse_ambiguity_blocks_both(self):
        self.data["t"].append(["c", 0, "", "", "", 2, 2])
        report = match_style(self.data, parse_style_spots(self.source))
        self.assertEqual([r["status"] for r in report],
                         ["ambiguous", "candidate_review", "ambiguous"])

    def test_duplicate_keys_and_ids_fail(self):
        with self.assertRaises(ValueError):
            parse_style_spots(self.source.replace("key = 0x00000002", "key = 0x00000001"))
        self.data["t"].append(self.data["t"][0])
        with self.assertRaises(ValueError):
            match_style(self.data, parse_style_spots(self.source))

    def test_missing_and_malformed_coordinates(self):
        self.data["t"][0][5] = None
        report = match_style(self.data, parse_style_spots(self.source))
        self.assertEqual(report[0]["status"], "invalid_coordinates")

    def test_wrong_group_never_matches(self):
        self.data["g"][0][0] = "magazine"
        with self.assertRaises(ValueError):
            match_style(self.data, parse_style_spots(self.source))

    def test_malformed_key_rejected(self):
        with self.assertRaises(ValueError):
            parse_style_spots(self.source.replace("0x00000002", "0x100000000"))


if __name__ == "__main__":
    unittest.main()
