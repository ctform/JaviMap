"""Review-only crosswalk for local JaviMap data and Completionist style records.

No Lua is executed. Output is never approved for runtime use by this tool.
See --help for inputs. Do not redistribute source files or reports without
checking their respective licenses.
"""

import argparse
import hashlib
import json
import math
import re
from pathlib import Path


_STYLE = re.compile(r'\{\s*id\s*=\s*"style"\s*,[^\n]*spots\s*=\s*\{')
_END = re.compile(r'^\s*\}\s*\}\s*,', re.MULTILINE)
_ROW = re.compile(
    r'^\s*\{\s*"([^"]+)"\s*,\s*(-?\d+(?:\.\d+)?)\s*,'
    r'\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)'
    r'(?:\s*,\s*"(?:[^"\\]|\\.)*")?\s*,\s*key\s*=\s*'
    r'0x([0-9a-fA-F]{1,8})\s*\}\s*,?\s*$'
)


def parse_style_spots(source):
    """Parse the restricted generated style block, rejecting unexpected rows."""
    starts = list(_STYLE.finditer(source))
    if len(starts) != 1:
        raise ValueError("Expected exactly one style block")
    end = _END.search(source, starts[0].end())
    if not end:
        raise ValueError("Unterminated style block")
    spots, ids, keys = [], set(), set()
    for line in source[starts[0].end():end.start()].splitlines():
        if not line.strip():
            continue
        row = _ROW.fullmatch(line)
        if not row:
            raise ValueError("Unrecognized style row")
        ident, x, y, z, key = row.groups()
        key = f"0x{int(key, 16):08x}"
        if ident in ids or key in keys:
            raise ValueError("Duplicate style source ID or key")
        ids.add(ident)
        keys.add(key)
        spots.append({"source_id": ident, "key": key, "xyz": (float(x), float(y), float(z))})
    if not spots:
        raise ValueError("Empty style block")
    return spots


def _coordinate(value):
    return type(value) in (int, float) and math.isfinite(value)


def _digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def match_style(data, spots, radius=5.0):
    """Return mutual-unique 2D candidates, retaining all style marker outcomes."""
    if not _coordinate(radius) or radius <= 0:
        raise ValueError("Radius must be finite and positive")
    groups, tasks = data["g"], data["t"]
    indexes = [i for i, group in enumerate(groups) if group[0] == "style-magazine"]
    if len(indexes) != 1:
        raise ValueError("Expected exactly one style-magazine group")
    seen, markers = set(), []
    for row in tasks:
        if not isinstance(row, list) or len(row) < 2 or not isinstance(row[0], str) or not row[0]:
            raise ValueError("Invalid task row")
        if row[0] in seen:
            raise ValueError("Duplicate marker ID")
        seen.add(row[0])
        if row[1] == indexes[0]:
            markers.append(row)
    edges = []
    reverse = [0] * len(spots)
    for row in markers:
        valid = len(row) > 6 and _coordinate(row[5]) and _coordinate(row[6])
        candidates = []
        if valid:
            for j, spot in enumerate(spots):
                x, y, _ = spot["xyz"]
                distance = math.hypot(row[5] - x, row[6] - y)
                if distance <= radius:
                    candidates.append((j, distance))
                    reverse[j] += 1
        edges.append((valid, candidates))
    report = []
    for row, (valid, candidates) in zip(markers, edges):
        result = {"marker_id": row[0], "group": "style-magazine",
                  "status": "unmatched", "approved": False}
        if not valid:
            result["status"] = "invalid_coordinates"
        elif len(candidates) > 1 or (candidates and reverse[candidates[0][0]] > 1):
            result["status"] = "ambiguous"
        elif candidates:
            j, distance = candidates[0]
            result.update(status="candidate_review", key=spots[j]["key"],
                          source_id=spots[j]["source_id"], distance_2d=round(distance, 3))
        report.append(result)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", required=True, type=Path, help="JaviMap data.json")
    parser.add_argument("--source", required=True, type=Path, help="Local completionist_extra.luau")
    parser.add_argument("--output", required=True, type=Path, help="Review report JSON")
    parser.add_argument("--build", required=True, help="Observed game build")
    parser.add_argument("--radius", type=float, default=5.0)
    args = parser.parse_args()
    if args.output.resolve() in (args.data.resolve(), args.source.resolve()):
        parser.error("Output must not overwrite an input")
    try:
        data = json.loads(args.data.read_text(encoding="utf-8-sig"))
        spots = parse_style_spots(args.source.read_text(encoding="utf-8-sig"))
        report = match_style(data, spots, args.radius)
        output = {"schema": 1, "build": args.build, "source": "CompletionistVI local style records",
                  "input_sha256": {"javimap_data": _digest(args.data),
                                   "completionist_extra": _digest(args.source)},
                  "radius_2d": args.radius, "entries": report}
        with args.output.open("x", encoding="utf-8") as handle:
            json.dump(output, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
