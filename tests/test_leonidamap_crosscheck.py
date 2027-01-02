import unittest

from tools.crosscheck_leonidamap import parse_bindings, compare, parse_meteorite_pool, compare_pool


class LeonidaMapCrosscheckTests(unittest.TestCase):
    def test_meteorite_pool_and_difference(self):
        pool = parse_meteorite_pool("12345678 p meteorite\n87654321 p other\n12345678 p meteorite")
        self.assertEqual(pool, {"0x12345678"})
        self.assertEqual(compare_pool(pool, {"0x87654321"}),
                         {"shared": [], "map_only": ["0x12345678"], "lc_only": ["0x87654321"]})

    def test_direct_bindings_only(self):
        bindings = parse_bindings("12345678 c mg:10\n87654321 c mg:11\n= alias mg:12\n")
        self.assertEqual(bindings, {"10": ["0x12345678"], "11": ["0x87654321"]})

    def test_compare_preserves_conflicts_and_duplicate_bindings(self):
        markers = [{"id": 10, "wx": 1, "wy": 2}, {"id": 11, "wx": 3, "wy": 4},
                   {"id": 12, "wx": 0, "wy": 0}]
        bindings = {"10": ["0x12345678"], "11": ["0x87654321"],
                    "12": ["0x12345678", "0x87654321"]}
        links = {"m": {"key": "0x12345678", "x": 1, "y": 2}}
        result = compare(markers, bindings, links)
        self.assertEqual(result["summary"]["shared_keys"], 1)
        self.assertEqual(result["summary"]["ambiguous_bindings"], 1)
        self.assertEqual(result["rows"][0]["marker"], "m")
