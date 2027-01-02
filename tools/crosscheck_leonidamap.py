"""Compare local LeonidaMap direct collectible bindings with a local LC review."""
import argparse
import json
import math
import re
from collections import defaultdict
from pathlib import Path

from .build_lc_item_crosswalk import CODE, parse_spots

DIRECT = re.compile(r"^([0-9a-fA-F]{8})\s+c\s+mg:(\d+)\b")
METEORITE = re.compile(r"^([0-9a-fA-F]{8})\s+p\s+meteorite\b")


def parse_meteorite_pool(text):
    return {"0x" + m[1].lower() for line in text.splitlines() if (m := METEORITE.match(line))}


def compare_pool(map_keys, lc_keys):
    return {"shared": sorted(map_keys & lc_keys), "map_only": sorted(map_keys - lc_keys),
            "lc_only": sorted(lc_keys - map_keys)}


def parse_bindings(text):
    result = defaultdict(list)
    for line in text.splitlines():
        match = DIRECT.match(line)
        if match:
            result[match[2]].append("0x" + match[1].lower())
    return dict(result)


def compare(markers, bindings, links):
    by_key = defaultdict(list)
    for marker, row in links.items():
        by_key[row["key"].lower()].append((marker, row))
    rows, ambiguous, shared = [], 0, set()
    for item in markers:
        keys = bindings.get(str(item["id"]), [])
        if len(keys) != 1:
            ambiguous += 1
            continue
        matches = by_key.get(keys[0], [])
        if len(matches) > 1:
            shared.add(keys[0])
        if len(matches) != 1:
            continue
        marker, lc = matches[0]
        distance = math.hypot(float(item["wx"]) - lc["x"], float(item["wy"]) - lc["y"])
        rows.append({"leonidamap_marker": str(item["id"]), "marker": marker, "key": keys[0],
                     "distance_to_lc_m": round(distance, 3)})
    return {"summary": {"map_markers": len(markers), "shared_keys": len(rows),
                        "ambiguous_bindings": ambiguous, "ambiguous_lc_keys": len(shared)},
            "rows": rows,
            "note": "Key-set agreement is source agreement only. Sources share upstream data; "
                    "map coordinates differ and live identity remains unverified."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--map-data", required=True, type=Path, help="LeonidaMap data directory")
    parser.add_argument("--review", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path, help="New local report")
    parser.add_argument("--lc-lib", type=Path, help="Optional local LC source directory for meteorite pool comparison")
    args = parser.parse_args()
    data = json.loads((args.map_data / "mapgenie-en.json").read_text(encoding="utf-8-sig"))
    categories = [c for g in data["groups"] for c in g["categories"]
                  if c["name"].casefold() == "gold doubloon"]
    if len(categories) != 1:
        raise ValueError("Expected one Gold Doubloon category")
    category = str(categories[0]["id"])
    markers = [m for m in data["markers"] if str(m["catId"]) == category]
    bindings = parse_bindings((args.map_data / "game_items.txt").read_text(encoding="utf-8-sig"))
    review = json.loads(args.review.read_text(encoding="utf-8-sig"))
    if review.get("build") != "1.0.2.1":
        raise ValueError("Unsupported review build")
    result = compare(markers, bindings, review["groups"]["gold-doubloon"]["links"])
    if args.lc_lib:
        codes = dict(CODE.findall((args.lc_lib / "completionist_codes.luau").read_text(encoding="utf-8-sig")))
        spots = parse_spots((args.lc_lib / "completionist_data.luau").read_text(encoding="utf-8-sig"),
                            "meteorite", codes)
        pool = compare_pool(parse_meteorite_pool((args.map_data / "game_items.txt").read_text(encoding="utf-8-sig")),
                            {s["key"] for s in spots if s["key"]})
        result["meteorite_pool"] = pool
        result["summary"]["meteorite_pool_counts"] = {k: len(v) for k, v in pool.items()}
    with args.output.open("x", encoding="utf-8") as out:
        json.dump(result, out, indent=2)
        out.write("\n")
    print(json.dumps(result["summary"]))


if __name__ == "__main__":
    main()
