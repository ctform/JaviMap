"""Create a local-only, category-aware LC/JaviMap item review catalog."""
import argparse
import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path

HEADER = re.compile(r'^\s*\{\s*id\s*=\s*"([^"]+)"')
SPOT = re.compile(r'^\s*\{\s*"([^"]+)",\s*(-?[\d.]+),\s*(-?[\d.]+),\s*(-?[\d.]+)')
INLINE = re.compile(r'\bkey\s*=\s*(0x[0-9a-fA-F]{1,8})\b')
CODE = re.compile(r'\["([^"]+)"\]\s*=\s*(0x[0-9a-fA-F]{1,8})\b')


def parse_spots(source, category, codes):
    active, rows = False, []
    for line in source.splitlines():
        header = HEADER.match(line)
        if header:
            active = header.group(1) == category
            continue
        if not active:
            continue
        spot = SPOT.match(line)
        if not spot:
            continue
        ident, x, y, z = spot.groups()
        inline = INLINE.search(line)
        key = inline.group(1) if inline else codes.get(ident)
        rows.append({"id": ident, "x": float(x), "y": float(y), "z": float(z),
                     "key": f"0x{int(key, 16):08x}" if key else None})
    return rows


def match_items(items, markers, radius=10):
    if radius <= 0:
        raise ValueError("Radius must be positive")
    forward, reverse = defaultdict(list), defaultdict(list)
    for item in items:
        for marker, (x, y) in markers.items():
            distance = math.hypot(item["x"] - x, item["y"] - y)
            if distance <= radius:
                forward[item["id"]].append((marker, distance))
                reverse[marker].append(item["id"])
    key_counts = Counter(item["key"] for item in items if item.get("key"))
    links = {}
    for item in items:
        neighbors = forward[item["id"]]
        if not item.get("key") or key_counts[item["key"]] != 1 or len(neighbors) != 1:
            continue
        marker, distance = neighbors[0]
        if len(reverse[marker]) == 1:
            links[marker] = dict(item, distance_m=round(distance, 3), confidence="candidate_review")
    return {"links": links, "unmatched_markers": sorted(set(markers) - set(links)),
            "unlinked_items": sorted(item["id"] for item in items
                                     if item["id"] not in {v["id"] for v in links.values()})}


def match_precise_items(items, markers, excluded=(), radius=1, margin=3):
    """Require a close mutual nearest neighbor with a clear second-place gap."""
    if radius <= 0 or margin <= 0:
        raise ValueError("Radius and margin must be positive")
    ids = Counter(item["id"] for item in items)
    keys = Counter(item.get("key") for item in items if item.get("key"))
    forward, reverse = defaultdict(list), defaultdict(list)
    for marker, (x, y) in markers.items():
        for item in items:
            distance = math.hypot(item["x"] - x, item["y"] - y)
            forward[marker].append((distance, item))
            reverse[item["id"]].append((distance, marker))

    def clear(ranked):
        return ranked and ranked[0][0] <= radius and (
            len(ranked) == 1 or ranked[1][0] - ranked[0][0] >= margin)

    links = {}
    for marker, ranked in forward.items():
        ranked.sort(key=lambda pair: pair[0])
        if marker in excluded or not clear(ranked):
            continue
        distance, item = ranked[0]
        if not item.get("key") or keys[item["key"]] != 1 or ids[item["id"]] != 1:
            continue
        back = sorted(reverse[item["id"]], key=lambda pair: pair[0])
        if not clear(back) or back[0][1] != marker:
            continue
        links[marker] = dict(item, distance_m=round(distance, 3), confidence="candidate_review",
                             match_method="mutual_nearest_with_margin")
    linked = {item["id"] for item in links.values()}
    return {"links": links, "unmatched_markers": sorted(set(markers) - set(links)),
            "unlinked_items": sorted(item["id"] for item in items if item["id"] not in linked)}


def map_labels(rows):
    return {t[0]: {"name": t[7] if len(t) > 7 else "",
                   "description": t[14] if len(t) > 14 else "",
                   "area": t[15] if len(t) > 15 else ""} for t in rows}


def coverage(review):
    if review.get("schema") != 1 or review.get("build") != "1.0.2.1":
        raise ValueError("Unsupported review")
    markers = review["groups"]["gold-doubloon"]["unmatched_markers"]
    if len(markers) != len(set(markers)) or any(not re.fullmatch(r"mk_[a-z0-9]+", m) for m in markers):
        raise ValueError("Invalid marker IDs")
    return {"schema": 1, "build": "1.0.2.1", "group": "gold-doubloon",
            "markers": sorted(markers)}


def build(data, lib, radius=10):
    codes = dict(CODE.findall((lib / "completionist_codes.luau").read_text(encoding="utf-8-sig")))
    codes.update(CODE.findall((lib / "completionist_linked.luau").read_text(encoding="utf-8-sig")))
    base = (lib / "completionist_data.luau").read_text(encoding="utf-8-sig")
    extra = (lib / "completionist_extra.luau").read_text(encoding="utf-8-sig")
    groups = {}
    for slug, categories, source in (
        ("gold-doubloon", ("doubloon",), base),
        ("meteorite", ("meteorite",), base),
        ("underwater-discovery", ("underwater",), extra),
    ):
        items = [item for category in categories for item in parse_spots(source, category, codes)]
        rows = [t for t in data["t"] if data["g"][t[1]][0] == slug]
        markers = {t[0]: (t[5], t[6]) for t in rows}
        labels = map_labels(rows)
        if slug == "gold-doubloon":
            excluded = {m for m, label in labels.items() if "ocio" in label["name"].casefold()}
            matches = match_precise_items(items, markers, excluded=excluded)
        else:
            matches = match_items(items, markers, radius)
        groups[slug] = dict(matches, source_items=items, map_labels=labels)
    return {"schema": 1, "build": "1.0.2.1", "radius_m": radius, "groups": groups,
            "note": "Local review only. Coordinates and source keys do not prove live marker identity."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--lc-lib", type=Path, required=True)
    parser.add_argument("--group", choices=("gold-doubloon", "meteorite", "underwater-discovery"),
                        help="Limit the local review to one existing JaviMap group")
    parser.add_argument("--output", type=Path, required=True, help="New local review file")
    parser.add_argument("--coverage-output", type=Path, help="New local highlight file")
    args = parser.parse_args()
    result = build(json.loads(args.data.read_text(encoding="utf-8-sig")), args.lc_lib)
    if args.group:
        result["groups"] = {args.group: result["groups"][args.group]}
    highlights = coverage(result) if args.coverage_output else None
    with args.output.open("x", encoding="utf-8") as out:
        json.dump(result, out, indent=2)
        out.write("\n")
    if args.coverage_output:
        with args.coverage_output.open("x", encoding="utf-8") as out:
            json.dump(highlights, out, indent=2)
            out.write("\n")


if __name__ == "__main__":
    main()
