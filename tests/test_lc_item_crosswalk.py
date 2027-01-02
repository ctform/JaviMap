import unittest

from tools.build_lc_item_crosswalk import map_labels, match_items, match_precise_items, parse_spots
from tools.build_lc_item_preview import preview


class ItemCrosswalkTests(unittest.TestCase):
    def test_precise_mutual_matches_can_resolve_close_neighbors(self):
        items = [{"id": "a", "x": 0.1, "y": 0, "key": "0x12345678"},
                 {"id": "b", "x": 7.1, "y": 0, "key": "0x87654321"}]
        result = match_precise_items(items, {"m": (0, 0), "n": (7, 0), "excluded": (20, 0)},
                                     excluded={"excluded"})
        self.assertEqual({m: r["id"] for m, r in result["links"].items()}, {"m": "a", "n": "b"})
        self.assertEqual(result["unmatched_markers"], ["excluded"])

    def test_precise_rejects_ties_and_shared_keys(self):
        items = [{"id": "a", "x": -0.5, "y": 0, "key": "0x12345678"},
                 {"id": "b", "x": 0.5, "y": 0, "key": "0x87654321"}]
        self.assertEqual(match_precise_items(items, {"m": (0, 0)})["links"], {})
        items[1]["key"] = items[0]["key"]
        self.assertEqual(match_precise_items(items, {"m": (-0.5, 0)})["links"], {})

    def test_named_location_context_is_preserved(self):
        row = ["marker", 0, "", "", "", 1, 2, "Gold Doubloon: Island", "", "", "", "", "",
               "", "Beside the wreck", "Island"]
        self.assertEqual(map_labels([row])["marker"],
                         {"name": "Gold Doubloon: Island", "description": "Beside the wreck", "area": "Island"})

    def test_preview_is_disabled_and_bounded(self):
        catalog = {"schema": 1, "build": "1.0.2.1", "groups": {
            "meteorite": {"links": {"m": {"id": "source", "key": "0x12345678",
                "x": 1, "y": 2, "z": -3, "confidence": "candidate_review"}}}}}
        result = preview(catalog, ["m"])
        self.assertFalse(result["enabled"])
        self.assertFalse(result["story_mode_confirmed"])
        self.assertEqual(result["items"][0]["z"], -3)
        with self.assertRaises(ValueError):
            preview(catalog, ["m", "m"])

    def test_parse_uses_category_and_real_key(self):
        source = '''{ id = "meteorite", spots = {
{ "m-1", 1.0, 2.0, -3.0 },
} },
{ id = "ocio", spots = {
{ "o-0", 4.0, 5.0, -6.0, key = 0x12345678 },
} },'''
        self.assertEqual(parse_spots(source, "meteorite", {"m-1": "0x87654321"})[0]["key"],
                         "0x87654321")
        self.assertEqual(parse_spots(source, "ocio", {})[0]["key"], "0x12345678")

    def test_ambiguous_and_unkeyed_items_never_link(self):
        items = [{"id": "a", "x": 0, "y": 0, "key": "0x12345678"},
                 {"id": "b", "x": 2, "y": 0, "key": "0x87654321"},
                 {"id": "c", "x": 100, "y": 0, "key": None}]
        markers = {"m": (1, 0), "n": (100, 0)}
        result = match_items(items, markers, radius=5)
        self.assertEqual(result["links"], {})
        self.assertEqual(result["unmatched_markers"], ["m", "n"])
