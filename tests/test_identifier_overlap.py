import unittest

from tools.audit_identifier_overlap import signal, audit


class OverlapTests(unittest.TestCase):
    def test_stat_type_does_not_hide_shared_storage(self):
        a = {"provider": "stat_bool", "base": "0x01", "qualifier": "0x02", "owner": "0x03"}
        b = dict(a, provider="stat_int", base="0x00000001")
        self.assertEqual(signal(a), signal(b))

    def test_shared_key_and_group_mismatch(self):
        row = {"provider": "collectable_key", "key": "0x123"}
        result = audit({"a": {"m1": row}, "b": {"m2": row}},
                       {"m1": ("a", 0, 0), "m2": ("a", 3, 0)})
        self.assertEqual(len(result["shared_signals"]), 1)
        self.assertEqual(result["group_mismatches"], [["b", "m2"]])
        self.assertEqual(len(result["near_cross_group"]), 1)
