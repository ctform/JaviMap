import unittest
from tools.import_lc_identifiers import build_review, joaat, source_index, source_matches


class IdentifierImportTests(unittest.TestCase):
    def test_review_preserves_status_and_marks_flag_mask_unverified(self):
        idx = source_index({"marks": '["r-12345678"] = { { "robbed", 0x12345678 } },'})
        candidates = {"candidates": {"marker": {
            "group": "smash-n-grab", "provider": "state_flags",
            "lc_id": "r-12345678", "place": "0x12345678",
            "mask": "0x80080", "confidence": "candidate_review",
        }}}
        row = build_review(candidates, idx, {})["groups"]["smash-n-grab"]["marker"]
        self.assertEqual(row["confidence"], "candidate_review")
        self.assertEqual(row["evidence"], "source_place_only")
        self.assertEqual(row["source_refs"], [("marks", 1)])

    def test_key_and_stat_source_checks(self):
        idx = source_index({
            "completionist_codes.luau": '["m-1"] = 0x12345678,',
            "completionist_marks.luau": '["g-1"] = { { "completionstate", 0x12345678, 0x87654321, 1 } },',
        })
        self.assertTrue(source_matches({"provider": "collectable_key", "lc_id": "m-1",
                                        "key": "0x12345678"}, idx))
        self.assertFalse(source_matches({"provider": "collectable_key", "lc_id": "m-1",
                                         "key": "0x87654321"}, idx))
        self.assertTrue(source_matches({"provider": "stat_int", "lc_id": "g-1",
            "base": hex(joaat("completionstate")), "qualifier": "0x12345678",
            "owner": "0x87654321"}, idx))
        self.assertFalse(source_matches({"provider": "stat_int", "lc_id": "g-1",
            "base": hex(joaat("completionstate")), "qualifier": "0x12345678",
            "owner": "0x87654321", "all_qualifiers": ["0x11111111"]}, idx))
