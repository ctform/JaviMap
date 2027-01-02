import unittest
from tools.review_native_trace import review
from tools.watch_native_trace import new_events


class TraceReviewTests(unittest.TestCase):
    def test_compares_distinct_find_calls_without_claiming_completion(self):
        before = ['[10:00:00.000] find arg0 thread 2 NATIVE_A(0x12345678) -> 0x00000000']
        after = before + ['[10:00:01.000] find *arg1=87654321 thread 3 NATIVE_B(0, 0x87654321) -> true']
        result = review(before, after, ['0x12345678', '0x87654321'])
        self.assertEqual(result['0x12345678']['new_observations'], [])
        self.assertEqual(result['0x87654321']['new_observations'][0]['native'], 'NATIVE_B')
        self.assertEqual(result['0x87654321']['new_observations'][0]['result'], 'true')

    def test_rejects_short_or_duplicate_ids(self):
        for ids in (['0x1'], ['0x12345678', '0x12345678']):
            with self.assertRaises(ValueError): review([], [], ids)

    def test_watcher_deduplicates_observations(self):
        line = '[10:00:00.000] find arg0 thread 2 NATIVE_A(0x12345678) -> true'
        seen = set()
        self.assertEqual(len(new_events(line, ['0x12345678'], seen)), 1)
        self.assertEqual(new_events(line, ['0x12345678'], seen), [])
