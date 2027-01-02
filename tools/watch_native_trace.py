"""Watch an existing local ViceTrace log. Does not start or control tracing."""
import argparse
import json
import re
import time
from pathlib import Path

if __package__:
    from .review_native_trace import observations, review
else:
    from review_native_trace import observations, review


def new_events(line, ids, seen):
    found = observations([line], ids)
    events = []
    stamp = re.search(r'\[(\d\d:\d\d:\d\d\.\d+)\]', line)
    for key, values in found.items():
        for native, location, result in sorted(values):
            event = (key, native, location, result)
            if event not in seen:
                seen.add(event)
                events.append(dict(time=stamp.group(1) if stamp else None, id=key, native=native, location=location, result=result,
                                   confidence='candidate_review'))
    return events


def watch(trace, ids, out, from_start=False):
    review([], [], ids)  # Validate IDs before opening files.
    ids = [key.lower() for key in ids]
    seen = set()
    with trace.open('rb') as source, out.open('x', encoding='utf-8') as dest:
        if not from_start:
            source.seek(0, 2)
        pending = b''
        while True:
            line = source.readline()
            if line:
                pending += line
                if not pending.endswith(b'\n'):
                    continue
                for event in new_events(pending.decode('utf-8-sig', errors='replace'), ids, seen):
                    dest.write(json.dumps(event) + '\n')
                    dest.flush()
                pending = b''
            else:
                if trace.stat().st_size < source.tell():
                    source.seek(0)
                    pending = b''
                time.sleep(0.25)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--trace', type=Path, required=True)
    parser.add_argument('--ids', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True, help='New local JSONL file')
    parser.add_argument('--from-start', action='store_true')
    args = parser.parse_args()
    ids = args.ids.read_text(encoding='utf-8-sig').split()
    try:
        watch(args.trace, ids, args.output, args.from_start)
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
