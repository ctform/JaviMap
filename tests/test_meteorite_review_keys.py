import unittest

from tools.review_meteorites import review


class MeteoriteReviewTests(unittest.TestCase):
    def test_mutual_unique_is_still_candidate(self):
        data = {"g": [["meteorite"]], "t": [
            ["a", 0, "", "", "", 1, 1], ["b", 0, "", "", "", 20, 20]]}
        source = 'id = "meteorite", spots = {\n{ "m-0", 1, 1, 0 },\n{ "m-1", 20, 20, 0 },\n} },'
        result = review(data, source)
        self.assertEqual(result["markers"][0]["status"], "candidate_review")
        self.assertEqual(result["markers"][0]["neighbors"][0]["source_id"], "m-0")
        self.assertNotIn("key", result["markers"][0])

    def test_ambiguous_never_promotes(self):
        data = {"g": [["meteorite"]], "t": [
            ["a", 0, "", "", "", 0, 0], ["b", 0, "", "", "", 1, 0]]}
        source = 'id = "meteorite", spots = {\n{ "m-0", 0, 0, 0 },\n} },'
        result = review(data, source)
        self.assertTrue(all(m["status"] == "ambiguous" for m in result["markers"]))

    def test_missing_section_rejected(self):
        with self.assertRaises(ValueError):
            review({"g": [], "t": []}, "")
