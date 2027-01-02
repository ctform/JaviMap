"""Audit a local review catalog without changing mappings or game state."""
import argparse
import json
import math
from collections import defaultdict
from pathlib import Path


def number(value):
    if not isinstance(value, str) or not value.lower().startswith("0x"):
        raise ValueError("Expected hexadecimal identifier")
    return int(value, 16)


def signal(row):
    provider = row["provider"]
    if provider == "collectable_key":
        return ("collectable_key", number(row["key"]))
    if provider in ("stat_bool", "stat_int"):
        qualifiers = {number(row["qualifier"])}
        qualifiers.update(number(q) for q in row.get("all_qualifiers", []))
        return ("stat", number(row["base"]), number(row["owner"]), tuple(sorted(qualifiers)))
    if provider == "state_flags":
        # Different masks on the same location still share the underlying state.
        return ("state_flags", number(row["place"]))
    if provider == "burnt_ipl":
        return ("burnt_ipl", number(row["hash64"]))
    raise ValueError("Unsupported provider")


def audit(groups, tasks):
    markers, signals, grid = defaultdict(list), defaultdict(list), defaultdict(list)
    mismatches, near = [], []
    for group, rows in groups.items():
        for marker, row in rows.items():
            markers[marker].append(group)
            signals[signal(row)].append([group, marker])
            task = tasks.get(marker)
            if not task or task[0] != group:
                mismatches.append([group, marker])
            if not task:
                continue
            _, x, y = task
            gx, gy = math.floor(x / 5), math.floor(y / 5)
            for i in range(gx - 1, gx + 2):
                for j in range(gy - 1, gy + 2):
                    for other_group, other_id, ox, oy in grid[i, j]:
                        distance = math.hypot(x - ox, y - oy)
                        if group != other_group and distance <= 5:
                            near.append([group, marker, other_group, other_id, round(distance, 3)])
            grid[gx, gy].append((group, marker, x, y))
    return {
        "duplicate_markers": {k: v for k, v in markers.items() if len(v) > 1},
        "shared_signals": [{"signal": list(k), "members": v}
                           for k, v in signals.items() if len(v) > 1],
        "group_mismatches": mismatches,
        "near_cross_group": near,
        "distinct_signals": len(signals),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", required=True, type=Path)
    parser.add_argument("--data", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path, help="New local report")
    args = parser.parse_args()
    load = lambda path: json.loads(path.read_text(encoding="utf-8-sig"))
    data = load(args.data)
    tasks = {t[0]: (data["g"][t[1]][0], t[5], t[6]) for t in data["t"]}
    result = audit(load(args.catalog)["groups"], tasks)
    with args.output.open("x", encoding="utf-8") as out:
        json.dump(result, out, indent=2)
        out.write("\n")


if __name__ == "__main__":
    main()
