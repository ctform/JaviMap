"""Build a private, review-only mural crosswalk from local source records."""

import argparse
import hashlib
import json
import math
import re
from pathlib import Path

ROW = re.compile(
    r'^\s*\{\s*"([^"]+)"\s*,\s*(-?[\d.]+)\s*,\s*(-?[\d.]+)\s*,'
    r'\s*(-?[\d.]+)\s*,\s*"([^"]+)"\s*,\s*key\s*=\s*0x([\da-fA-F]{1,8})\s*\}\s*,?\s*$'
)


def review_murals(data, source, radius=7):
    if not math.isfinite(radius) or radius <= 0:
        raise ValueError("Invalid review radius")
    blocks = source.split('id = "mural"')
    if len(blocks) != 2:
        raise ValueError("Expected one mural source block")
    spots, keys = [], set()
    for line in blocks[1].split('} },', 1)[0].splitlines()[1:]:
        if not line.strip():
            continue
        match = ROW.fullmatch(line)
        if not match:
            raise ValueError("Unexpected mural source row")
        ident, x, y, _, name, key = match.groups()
        key = f"0x{int(key, 16):08x}"
        if key in keys:
            raise ValueError("Duplicate mural key")
        keys.add(key)
        spots.append((float(x), float(y), name, key, ident))
    if not spots:
        raise ValueError("Empty mural source")
    groups = [i for i, group in enumerate(data["g"]) if group[0] == "mural"]
    if len(groups) != 1:
        raise ValueError("Expected one mural group")
    seen, markers, edges, reverse = set(), [], [], [0] * len(spots)
    for row in data["t"]:
        if row[0] in seen:
            raise ValueError("Duplicate marker ID")
        seen.add(row[0])
        if row[1] != groups[0]:
            continue
        valid = len(row) > 7 and all(type(v) in (int, float) and math.isfinite(v) for v in row[5:7])
        matches = [j for j, (x, y, *_rest) in enumerate(spots)
                   if valid and math.hypot(row[5] - x, row[6] - y) <= radius]
        for j in matches:
            reverse[j] += 1
        markers.append((row, valid))
        edges.append(matches)
    result = []
    for (row, valid), matches in zip(markers, edges):
        entry = dict(marker_id=row[0], group="mural", approved=False, status="unmatched")
        if not valid:
            entry["status"] = "invalid_coordinates"
        elif len(matches) > 1 or matches and reverse[matches[0]] > 1:
            entry["status"] = "ambiguous"
        elif matches:
            x, y, name, key, ident = spots[matches[0]]
            if str(row[7]).split(": ", 1)[-1].casefold() != name.casefold():
                entry["status"] = "name_mismatch"
            else:
                entry.update(status="candidate_review", key=key, source_id=ident,
                             distance_2d=round(math.hypot(row[5] - x, row[6] - y), 3))
        result.append(entry)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    data, source = args.data.read_bytes(), args.source.read_bytes()
    report = dict(schema=1, build="1.0.2.1", radius_2d=7,
                  input_sha256=dict(javimap_data=hashlib.sha256(data).hexdigest(),
                                    completionist_extra=hashlib.sha256(source).hexdigest()),
                  entries=review_murals(json.loads(data.decode("utf-8-sig")), source.decode("utf-8-sig")))
    with args.output.open("x", encoding="utf-8") as out:
        json.dump(report, out, indent=2, ensure_ascii=False)
        out.write("\n")


if __name__ == "__main__":
    main()
