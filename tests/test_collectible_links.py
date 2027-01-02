import unittest
from tools.build_collectible_links import FAMILIES, extend, source_keys


def source():
    return "\n".join(
        '{ id = "' + family + '"\n{ "k1", 1.0, 2.0, 0.0, key = 0x00000001 },\n} },'
        for family in FAMILIES
    )


class CollectibleLinkTests(unittest.TestCase):
    def test_source_and_marker_validation(self):
        config = {"cards": {}, "collectibles": {}}
        data = {"g": [["ahol-street-art"]], "t": [["mk_a", 0, "", "", "", 1, 2]]}
        candidates = {"mk_a": {"group": "ahol-street-art", "key": "0x00000001"},
                      "mk_b": {"group": "ahol-street-art", "key": "0x00000001"}}
        result, accepted, rejected = extend(config, data, candidates, source())
        self.assertEqual(result["collectibles"]["ahol-street-art"]["mk_a"], "0x00000001")
        self.assertEqual(accepted["ahol-street-art"], 1)
        self.assertEqual(rejected["ahol-street-art"], 1)
        self.assertEqual(config["collectibles"], {})

    def test_missing_source_and_invalid_radius(self):
        with self.assertRaises(ValueError):
            source_keys("")
        with self.assertRaises(ValueError):
            extend({}, {}, {}, "", 0)
