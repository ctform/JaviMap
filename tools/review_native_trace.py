"""Compare local ViceHook trace-find observations. Never verifies a mapping."""
import argparse
import json
import re
from pathlib import Path


LINE = re.compile(r'\bfind\s+(arg\d+|\*arg\d+=([0-9a-fA-F]{8})|ret)\s+thread\s+\d+\s+'
                  r'([A-Za-z0-9_]+)\((.*)\)\s*->\s*(\S+)')


def scalar(value):
    if value.lower() in ('true', 'false'):
        return value.lower()
    try:
        return f'0x{int(value, 0) & 0xffffffff:08x}'
    except ValueError:
        return None


def arguments(text):
    parts, start, depth = [], 0, 0
    for i, ch in enumerate(text):
        if ch in '([{': depth += 1
        elif ch in ')]}': depth -= 1
        elif ch == ',' and depth == 0:
            parts.append(text[start:i].strip())
            start = i + 1
    return parts + [text[start:].strip()]


def observations(lines, ids):
    found = {key: set() for key in ids}
    for line in lines:
        match = LINE.search(line)
        if not match:
            continue
        where, pointer, native, args, result = match.groups()
        if pointer:
            key = '0x' + pointer.lower()
        elif where == 'ret':
            key = scalar(result)
        else:
            index = int(where[3:])
            parts = arguments(args)
            key = scalar(parts[index]) if index < len(parts) else None
        if key in found:
            found[key].add((native, where.split('=')[0], result))
    return found


def review(before, after, ids):
    keys = [key.lower() for key in ids]
    if not keys or len(set(keys)) != len(keys) or any(not re.fullmatch(r'0x[0-9a-f]{8}', k) for k in keys):
        raise ValueError('Provide distinct 32-bit hex IDs')
    first, second = observations(before, keys), observations(after, keys)
    return {key: {'baseline_observations': len(first[key]), 'capture_observations': len(second[key]),
                  'new_observations': [dict(native=n, location=w, result=r) for n, w, r in sorted(second[key] - first[key])],
                  'confidence': 'candidate_review'} for key in keys}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('baseline', 'capture', 'ids', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    ids = args.ids.read_text(encoding='utf-8-sig').split()
    with args.baseline.open(encoding='utf-8-sig', errors='replace') as before, args.capture.open(encoding='utf-8-sig', errors='replace') as after:
        result = review(before, after, ids)
    with args.output.open('x', encoding='utf-8') as out:
        json.dump(result, out, indent=2)
        out.write('\n')


if __name__ == '__main__':
    main()
