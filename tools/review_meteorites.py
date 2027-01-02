"""Review meteorite position matches locally. Distances never prove identity."""
import argparse
import json
import math
import re
from collections import Counter
from pathlib import Path

ROW = re.compile(r'^\{\s*"([^"]+)",\s*(-?[\d.]+),\s*(-?[\d.]+),\s*(-?[\d.]+)([^\n]*)', re.M)


def review(data, source, radius=10):
    if not math.isfinite(radius) or not 0 < radius <= 25:
        raise ValueError("Review radius must be between 0 and 25 metres")
    sections = source.split('id = "meteorite"')
    if len(sections) != 2:
        raise ValueError("Expected one meteorite section")
    rows = [(name, float(x), float(y), float(z), bool(re.search(r"\bkey\s*=", tail)))
            for name, x, y, z, tail in ROW.findall(sections[1].split("} },", 1)[0])]
    if not rows or len({r[0] for r in rows}) != len(rows):
        raise ValueError("Invalid meteorite source rows")
    groups = {g[0]: i for i, g in enumerate(data["g"])}
    if "meteorite" not in groups:
        raise ValueError("Missing map group")
    pins = [t for t in data["t"] if t[1] == groups["meteorite"]]
    edges = [[(i, math.hypot(t[5] - r[1], t[6] - r[2]))
              for i, r in enumerate(rows)
              if math.hypot(t[5] - r[1], t[6] - r[2]) <= radius] for t in pins]
    uses = Counter(i for neighbors in edges for i, _ in neighbors)
    markers = []
    for pin, neighbors in zip(pins, edges):
        unique = len(neighbors) == 1 and uses[neighbors[0][0]] == 1
        status = "candidate_review" if unique else "ambiguous" if neighbors else "unmatched"
        markers.append(dict(id=pin[0], status=status, neighbors=[
            dict(source_id=rows[i][0], distance_m=round(distance, 2),
                 source_has_key=rows[i][4]) for i, distance in neighbors]))
    return dict(schema=1, radius_m=radius, source_rows=len(rows),
                source_keyed=sum(r[4] for r in rows), markers=markers)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", required=True, type=Path)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--radius", type=float, default=10)
    args = parser.parse_args()
    result = review(json.loads(args.data.read_text(encoding="utf-8-sig")),
                    args.source.read_text(encoding="utf-8-sig"), args.radius)
    with args.output.open("x", encoding="utf-8") as out:
        json.dump(result, out, indent=2)
        out.write("\n")


if __name__ == "__main__":
    main()
