"""Build a local-only, source-checked JaviMap identifier review catalog.

This does not certify live marker identity or enable native calls.
"""
import argparse
import json
import re
from collections import defaultdict
from pathlib import Path

FILES = (
    "completionist_codes.luau", "completionist_linked.luau",
    "completionist_data.luau", "completionist_extra.luau",
    "completionist_more.luau", "completionist_activities.luau",
    "completionist_marks.luau",
)
HEX = re.compile(r"0x[0-9a-fA-F]{1,16}")
ID = re.compile(r'(?:\["([^"]+)"\]|\{\s*"([^"]+)")')
KEY = re.compile(r'(?:\["[^"]+"\]\s*=\s*|\bkey\s*=\s*)(0x[0-9a-fA-F]{1,8})\b')


def joaat(text):
    h = 0
    for c in text.lower().encode("ascii"):
        h = (h + c) & 0xffffffff
        h = (h + (h << 10)) & 0xffffffff
        h ^= h >> 6
    h = (h + (h << 3)) & 0xffffffff
    h ^= h >> 11
    return (h + (h << 15)) & 0xffffffff


def number(value):
    try:
        return int(value, 16) if isinstance(value, str) and value.startswith("0x") else None
    except ValueError:
        return None


def source_index(files):
    by_id, keys = defaultdict(list), defaultdict(list)
    for filename, text in files.items():
        done = None
        for line_number, line in enumerate(text.splitlines(), 1):
            header = re.search(r'\bdone\s*=\s*"([A-Za-z0-9_]+)"', line)
            if header:
                done = joaat(header.group(1))
            match = ID.search(line)
            if not match:
                continue
            ident = match.group(1) or match.group(2)
            tokens = {int(h, 16) for h in HEX.findall(line)}
            tokens.update(joaat(s) for s in re.findall(r'"([A-Za-z_][A-Za-z_0-9]*)"', line))
            tokens.add(joaat("story000"))
            if done is not None:
                tokens.add(done)
            line_keys = {int(k, 16) for k in KEY.findall(line)}
            for key in line_keys:
                keys[key].append((filename, line_number))
            by_id[ident].append((tokens, line_keys, filename, line_number))
    return by_id, keys


def source_matches(entry, index, bundled_key=None):
    by_id, keys = index
    provider, ident = entry.get("provider"), entry.get("lc_id")
    records = by_id.get(ident, [])
    if provider == "collectable_key":
        key = number(entry.get("key"))
        if key is None or key == 0 or key > 0xffffffff:
            return False
        if bundled_key == entry.get("key") and key in keys:
            return True
        return any(key in line_keys for _, line_keys, _, _ in records)
    fields = {
        "stat_bool": ("base", "qualifier", "owner"),
        "stat_int": ("base", "qualifier", "owner"),
        "state_flags": ("place",),
        "burnt_ipl": ("hash64",),
    }.get(provider)
    if not fields:
        return False
    required = [number(entry.get(field)) for field in fields]
    required += [number(q) for q in entry.get("all_qualifiers", [])]
    if any(v is None for v in required):
        return False
    return any(set(required).issubset(tokens) for tokens, _, _, _ in records)


def source_refs(entry, index, bundled_key=None):
    by_id, keys = index
    if entry["provider"] == "collectable_key":
        key = number(entry.get("key"))
        if bundled_key == entry.get("key"):
            return sorted(set(keys.get(key, [])))
        return sorted({(name, line) for _, found, name, line
                       in by_id.get(entry.get("lc_id"), []) if key in found})
    fields = {
        "stat_bool": ("base", "qualifier", "owner"),
        "stat_int": ("base", "qualifier", "owner"),
        "state_flags": ("place",), "burnt_ipl": ("hash64",),
    }[entry["provider"]]
    required = {number(entry.get(field)) for field in fields}
    required.update(number(q) for q in entry.get("all_qualifiers", []))
    return sorted({(name, line) for tokens, _, name, line
                   in by_id.get(entry.get("lc_id"), []) if required <= tokens})


def build_review(candidates, index, defaults):
    groups, rejected = {}, {}
    for marker, entry in candidates["candidates"].items():
        group = entry.get("group")
        if entry.get("confidence") != "candidate_review" or not isinstance(group, str):
            rejected["unexpected_status"] = rejected.get("unexpected_status", 0) + 1
            continue
        bundled = defaults.get("cards", {}).get(group, {}).get(marker)
        if not source_matches(entry, index, bundled):
            provider = entry.get("provider", "unknown")
            rejected[provider] = rejected.get(provider, 0) + 1
            continue
        # Preserve all required qualifiers and shared-key warnings.
        fields = ("provider", "key", "base", "qualifier", "owner", "min",
                  "all_qualifiers", "place", "mask", "all_bits", "hash64",
                  "output", "shared_key", "shared_key_members", "lc_id")
        record = {k: entry[k] for k in fields if k in entry}
        record["confidence"] = "candidate_review"
        record["evidence"] = ("source_place_only" if entry["provider"] == "state_flags"
                              else "source_match_only")
        record["source_refs"] = source_refs(entry, index, bundled)
        groups.setdefault(group, {})[marker] = record
    return {"schema": 1, "build": "1.0.2.1", "groups": groups,
            "rejected_by_provider": rejected,
            "note": "Local review only. Source agreement does not verify live marker identity."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lc-lib", required=True, type=Path)
    parser.add_argument("--candidates", required=True, type=Path)
    parser.add_argument("--defaults", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    files = {name: (args.lc_lib / name).read_text(encoding="utf-8-sig") for name in FILES}
    load = lambda path: json.loads(path.read_text(encoding="utf-8-sig"))
    result = build_review(load(args.candidates), source_index(files), load(args.defaults))
    with args.output.open("x", encoding="utf-8") as out:
        json.dump(result, out, indent=2, sort_keys=True)
        out.write("\n")


if __name__ == "__main__":
    main()
