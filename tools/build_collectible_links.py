"""Review additional collectible links against the pinned CompletionistVI source."""
import argparse
import json
import math
import re
from collections import Counter
from pathlib import Path

from .build_progress_defaults import DIGESTS, OUTPUT, pinned

FAMILIES = {
    "art": ("ahol-street-art",),
    "tag": ("noflusher-tag",),
    "mural": ("mural",),
    "underwater": ("underwater-discovery",),
    "waink": ("waink-curiosity", "waink-landmark", "waink-sculpture"),
}


def source_keys(source):
    result = {}
    for family, slugs in FAMILIES.items():
        parts = source.split('id = "' + family + '"')
        if len(parts) != 2:
            raise ValueError("Missing or repeated source family " + family)
        section = parts[1].split('} },', 1)[0]
        pattern = r'^\{ "[^"]+", ([-.\d]+), ([-.\d]+), [-.\d]+, (?:\"([^\"]*)\", )?key = 0x([a-fA-F0-9]{1,8})'
        rows = re.findall(pattern, section, re.M)
        if not rows:
            raise ValueError("No source keys for " + family)
        keys = {}
        for x, y, name, key in rows:
            key = "0x" + key.lower().zfill(8)
            if key in keys:
                raise ValueError("Duplicate source key")
            keys[key] = (float(x), float(y))
        for slug in slugs:
            result[slug] = keys
    return result


def extend(config, data, candidates, source, radius=25):
    if not math.isfinite(radius) or radius <= 0:
        raise ValueError("Invalid radius")
    keys = source_keys(source)
    pins = {r[0]: (data["g"][r[1]][0], r) for r in data["t"]}
    output = {slug: dict(rows) for slug, rows in config["collectibles"].items()}
    used = {k.lower(): ident for rows in config["cards"].values() for ident, k in rows.items()}
    for rows in output.values():
        used.update({k.lower(): ident for ident, k in rows.items()})
    accepted, rejected = [], Counter()
    proposed = []
    for ident, row in candidates.items():
        slug = row.get("group")
        if slug not in keys:
            continue
        key = str(row.get("key", "")).lower()
        pin = pins.get(ident)
        pos = keys[slug].get(key)
        if not pin or pin[0] != slug or not pos or key == "0x00000000":
            rejected[slug] += 1
            continue
        distance = math.hypot(pin[1][5] - pos[0], pin[1][6] - pos[1])
        if not math.isfinite(distance) or distance > radius:
            rejected[slug] += 1
            continue
        proposed.append((slug, ident, key))
    frequency = Counter(key for _, _, key in proposed)
    for slug, ident, key in proposed:
        if frequency[key] != 1 or (key in used and used[key] != ident):
            rejected[slug] += 1
            continue
        rows = output.setdefault(slug, {})
        if ident in rows and rows[ident].lower() != key:
            rejected[slug] += 1
            continue
        rows[ident] = key
        used[key] = ident
        accepted.append(slug)
    return dict(config, collectibles=output), Counter(accepted), rejected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", required=True, type=Path)
    parser.add_argument("--candidates", required=True, type=Path)
    parser.add_argument("--sources", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    source = pinned(args.sources / "completionist_extra.luau", DIGESTS["completionist_extra.luau"])
    read = lambda p: json.loads(p.read_text(encoding="utf-8-sig"))
    result, accepted, rejected = extend(read(OUTPUT), read(args.data), read(args.candidates)["candidates"], source)
    with args.output.open("x", encoding="utf8") as out:
        out.write(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"accepted": accepted, "rejected": rejected}, indent=2))


if __name__ == "__main__":
    main()
