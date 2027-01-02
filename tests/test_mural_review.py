import hashlib
import json
import unittest

from tools.build_mural_review import review_murals
from tools.build_progress_preview import preview_config


def data(*rows):
    return {"g": [["mural"]], "t": [[ident, 0, "", "", "", x, y, name]
                                      for ident, x, y, name in rows]}


def source(*rows):
    return '{ id = "mural", spots = {\n' + "\n".join(
        '{ "k%s", %s, %s, 0, "%s", key = 0x%s },' % (key, x, y, name, key)
        for key, x, y, name in rows) + "\n} },"


class MuralReviewTests(unittest.TestCase):
    def test_mural_preview_starts_disabled(self):
        raw = json.dumps(data(("one", 0, 0, "Example"))).encode()
        report = dict(schema=1, build="1.0.2.1",
                      input_sha256={"javimap_data": hashlib.sha256(raw).hexdigest()},
                      entries=[dict(marker_id="one", group="mural", status="candidate_review",
                                    key="0x12345678")])
        config = preview_config(report, raw, ["one"])
        self.assertFalse(config["enabled"])
        self.assertFalse(config["story_confirmed"])
        report["entries"][0]["group"] = "safe"
        with self.assertRaises(ValueError):
            preview_config(report, raw, ["one"])

    def test_name_and_mutual_unique_required(self):
        rows = data(("one", 0, 0, "Mural: Example"), ("two", 20, 0, "Other"))
        result = review_murals(rows, source(("12345678", 6, 0, "Example"),
                                            ("abcdef01", 20, 0, "Wrong")))
        self.assertEqual(result[0]["status"], "candidate_review")
        self.assertEqual(result[0]["key"], "0x12345678")
        self.assertFalse(result[0]["approved"])
        self.assertEqual(result[1]["status"], "name_mismatch")

    def test_ambiguous_and_duplicate_keys_are_rejected(self):
        rows = data(("one", 0, 0, "Example"), ("two", 1, 0, "Example"))
        result = review_murals(rows, source(("12345678", 0, 0, "Example")))
        self.assertTrue(all(r["status"] == "ambiguous" for r in result))
        with self.assertRaises(ValueError):
            review_murals(rows, source(("12345678", 0, 0, "Example"),
                                       ("12345678", 20, 0, "Other")))

    def test_radius_is_review_only_and_invalid_coordinates_fail_closed(self):
        result = review_murals(data(("one", None, 0, "Example")),
                               source(("12345678", 0, 0, "Example")))
        self.assertEqual(result[0]["status"], "invalid_coordinates")
