"""Build a disabled, local-only preview of unique doubloon candidates."""
import argparse
import json
import math
import re
from pathlib import Path


def build(catalog):
    if catalog.get('schema') != 1 or catalog.get('build') != '1.0.2.1':
        raise ValueError('Unsupported catalog')
    group = catalog['groups']['gold-doubloon']
    items, keys, sources = [], set(), set()
    for marker, row in sorted(group['links'].items()):
        label = group.get('map_labels', {}).get(marker, {})
        if 'ocio' in str(label.get('name', '')).lower():
            continue
        key = str(row.get('key', '')).lower()
        source = row.get('id')
        if (not re.fullmatch(r'mk_[a-z0-9]+', marker) or
                not re.fullmatch(r'0x[0-9a-f]{8}', key) or key == '0x00000000' or
                row.get('confidence') != 'candidate_review' or not isinstance(source, str) or
                not source or key in keys or source in sources):
            raise ValueError('Invalid or duplicate candidate')
        coords = [row.get(axis) for axis in ('x', 'y', 'z')]
        if any(type(n) not in (int, float) or not math.isfinite(n) or abs(n) >= 100000 for n in coords):
            raise ValueError('Invalid coordinates')
        keys.add(key)
        sources.add(source)
        items.append(dict(id=marker, group='gold-doubloon', key=key, source_id=source,
                          x=coords[0], y=coords[1], z=coords[2]))
    if not 1 <= len(items) <= 103:
        raise ValueError('Invalid candidate count')
    return dict(schema=1, enabled=False, story_mode_confirmed=False, build_confirmed='',
                bulk_doubloons=True, items=items)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--catalog', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = build(json.loads(args.catalog.read_text(encoding='utf-8-sig')))
    with args.output.open('x', encoding='utf-8') as out:
        json.dump(result, out, indent=2)
        out.write('\n')


if __name__ == '__main__':
    main()
