import json
import unittest
from pathlib import Path

from tools.build_progress_defaults import NOCHE_TREASURES, NOCHE_COORDINATES, noche_treasures

ROOT = Path(__file__).resolve().parents[1]


class NocheTests(unittest.TestCase):
    def test_named_markers_and_keys_are_bundled(self):
        catalog = json.loads((ROOT / 'src/lua/random-event-tracker/auto_progress.defaults.json').read_text('utf8'))
        linked = catalog['collectibles']['kenton-treasure']
        self.assertEqual(len(NOCHE_TREASURES), 7)
        for marker, (name, key) in NOCHE_TREASURES.items():
            self.assertEqual(linked[marker], key)
            self.assertEqual(catalog['coordinates'][marker], NOCHE_COORDINATES[marker])

    def test_changed_name_is_rejected(self):
        rows = [[marker, 0, '', '', '', 0, 0, name] for marker, (name, _) in NOCHE_TREASURES.items()]
        self.assertEqual(len(noche_treasures({'kenton-treasure': rows})), 7)
        rows[0][7] = 'Changed'
        with self.assertRaises(ValueError):
            noche_treasures({'kenton-treasure': rows})
