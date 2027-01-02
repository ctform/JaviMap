"""Audit checklist coverage without querying or changing game state."""
import argparse
import json
from collections import Counter
from pathlib import Path


def audit(data, config, slug):
    groups = [i for i, group in enumerate(data["g"]) if group[0] == slug]
    if len(groups) != 1:
        raise ValueError("Expected exactly one matching group")
    rows = [row for row in data["t"] if row[1] == groups[0]]
    ids = [row[0] for row in rows]
    duplicates = [ident for ident, n in Counter(ids).items() if n > 1]
    mapped = config.get("style_candidates", {})
    return {"group": slug, "rows": len(rows), "unique_ids": len(set(ids)),
            "duplicate_ids": duplicates,
            "missing_coordinates": sum(len(r) < 7 or not all(
                type(v) in (int, float) for v in r[5:7]) for r in rows),
            "configured_style_crosswalk_ids": sum(i in mapped for i in set(ids)),
            "note": "No game-state queries performed. Mapping and completion require separate validation."}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--group", required=True)
    args = parser.parse_args()
    print(json.dumps(audit(json.loads(args.data.read_text(encoding="utf-8-sig")),
                           json.loads(args.config.read_text(encoding="utf-8-sig")),
                           args.group), indent=2))
