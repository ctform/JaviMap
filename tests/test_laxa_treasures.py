import json
import unittest
from pathlib import Path
from tools.build_progress_defaults import LAXA_TREASURES, laxa_treasures

ROOT = Path(__file__).resolve().parents[1]


class LaxaTests(unittest.TestCase):
    def test_named_markers_and_keys_match_bundled_catalog(self):
        catalog = json.loads((ROOT / "src/lua/random-event-tracker/auto_progress.defaults.json").read_text("utf8"))
        linked = catalog["collectibles"]["kenton-treasure"]
        for marker, (_, key) in LAXA_TREASURES.items():
            self.assertEqual(linked[marker], key)
        self.assertEqual(len({linked[marker] for marker in LAXA_TREASURES}), 5)

    def test_builder_rejects_changed_marker_names(self):
        rows = [[marker, 0, "", "", "", 0, 0, pair[0]]
                for marker, pair in LAXA_TREASURES.items()]
        self.assertEqual(len(laxa_treasures({"kenton-treasure": rows})), 5)
        rows[0][7] = "Changed"
        with self.assertRaises(ValueError):
            laxa_treasures({"kenton-treasure": rows})
