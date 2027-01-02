import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.compare_progress_snapshots import compare


class SnapshotTests(unittest.TestCase):
    def test_changes_unknown_and_controls(self):
        header = {"schema": 1, "build": "test", "provider": "sample", "session": "a"}
        before = dict(header, values={"a": 0, "b": 1, "c": None, "d": 1})
        after = dict(header, values={"a": 1, "b": 1, "c": 1, "d": 0})
        result = compare(before, after)["results"]
        self.assertEqual([result[k]["status"] for k in "abcd"],
                         ["increased", "unchanged", "unknown", "decreased"])
        with self.assertRaises(ValueError):
            compare(before, dict(after, session="different"))
