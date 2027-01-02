"""Export one to three selected LC crosswalk candidates as a disabled local preview."""
import argparse
import json
from pathlib import Path


def preview(catalog, markers):
    if catalog.get("schema") != 1 or catalog.get("build") != "1.0.2.1":
        raise ValueError("Unsupported catalog")
    if not 1 <= len(markers) <= 3 or len(set(markers)) != len(markers):
        raise ValueError("Select one to three distinct markers")
    items, keys = [], set()
    for marker in markers:
        matches = [(group, rows["links"][marker]) for group, rows in catalog["groups"].items()
                   if marker in rows["links"]]
        if len(matches) != 1:
            raise ValueError("Marker has no unique source match")
        group, row = matches[0]
        key = row["key"].lower()
        if row["confidence"] != "candidate_review" or key in keys:
            raise ValueError("Invalid or duplicate candidate")
        keys.add(key)
        items.append({"id": marker, "group": group, "key": key, "source_id": row["id"],
                      "x": row["x"], "y": row["y"], "z": row["z"]})
    return {"schema": 1, "enabled": False, "story_mode_confirmed": False,
            "build_confirmed": "", "items": items}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--id", action="append", required=True, dest="ids")
    parser.add_argument("--output", type=Path, required=True, help="New local preview file")
    args = parser.parse_args()
    result = preview(json.loads(args.catalog.read_text(encoding="utf-8-sig")), args.ids)
    with args.output.open("x", encoding="utf-8") as out:
        json.dump(result, out, indent=2)
        out.write("\n")


if __name__ == "__main__":
    main()
