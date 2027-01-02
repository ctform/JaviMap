import unittest
from tools.build_bulk_doubloon_preview import build

class BulkBuilderTests(unittest.TestCase):
    def test_keeps_unique_candidates_and_excludes_ocio(self):
        row = dict(id='d-one', key='0x12345678', x=1, y=2, z=3, confidence='candidate_review')
        catalog = dict(schema=1, build='1.0.2.1', groups={'gold-doubloon': {
            'links': {'mk_one': row, 'mk_ocio': dict(row, key='0x87654321')},
            'map_labels': {'mk_ocio': {'name':'Gold Doubloon: Ocio'}}}})
        result = build(catalog)
        self.assertFalse(result['enabled'])
        self.assertTrue(result['bulk_doubloons'])
        self.assertEqual([x['id'] for x in result['items']], ['mk_one'])

    def test_rejects_duplicate_keys(self):
        row = dict(id='d-one', key='0x12345678', x=1, y=2, z=3, confidence='candidate_review')
        catalog = dict(schema=1, build='1.0.2.1', groups={'gold-doubloon': {
            'links': {'mk_one': row, 'mk_two': dict(row, id='d-two')}, 'map_labels': {}}})
        with self.assertRaises(ValueError): build(catalog)
