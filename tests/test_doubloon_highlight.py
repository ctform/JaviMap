import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "src/lua/random-event-tracker"


class DoubloonHighlightTests(unittest.TestCase):
    def test_debug_identifiers_and_lc_filter_are_absent(self):
        main = (ROOT / 'main.lua').read_text(encoding='utf-8-sig')
        self.assertNotIn('function D.load_doubloon_review', main)
        self.assertNotIn('D.doubloon_review', main)
        self.assertNotIn('D.doubloon_refs', main)
        self.assertNotIn('D.doubloon_slots', main)
        self.assertNotIn('LC unmatched', main)
        self.assertNotIn('LC candidate', main)
        self.assertNotIn('lc_item_preview.json', main)
        self.assertNotIn('lc_doubloon_references.json', main)
        self.assertIn('local FILTERS = { { label = "全部" }, { label = "未完成" }, { label = "已完成" } }', main)

    def test_catalog_coordinates_replace_jm_positions(self):
        import json
        data = json.loads((ROOT / 'auto_progress.defaults.json').read_text(encoding='utf-8'))
        coords = data['coordinates']
        for slug in ('gold-doubloon', 'underwater-discovery'):
            entries = data['collectibles'][slug]
            self.assertEqual(set(entries), {m for m in coords
                                            if m in entries})
            self.assertEqual(len(set(entries.values())), len(entries))
            for key in entries.values():
                self.assertRegex(key, r'^0x[0-9a-f]{8}$')
        for c in coords.values():
            self.assertEqual(set(c), {'x', 'y', 'z'})
        self.assertEqual(len(data['collectibles']['gold-doubloon']), 103)
        self.assertEqual(len(data['collectibles']['underwater-discovery']), 33)
        self.assertEqual(len(coords), 220)
        from tools.build_progress_defaults import LAXA_COORDINATES, LAXA_TREASURES
        for marker, (_, key) in LAXA_TREASURES.items():
            self.assertEqual(data['collectibles']['kenton-treasure'][marker], key)
            self.assertEqual(coords[marker], LAXA_COORDINATES[marker])
