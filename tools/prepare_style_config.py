"""Prepare an opt-in private configuration from a reviewed style report."""
import argparse
import hashlib
import json
import re
from pathlib import Path


def prepare(report, data_bytes):
    if report.get("schema") != 1 or report.get("build") != "1.0.2.1":
        raise ValueError("Unsupported report")
    if report.get("input_sha256", {}).get("javimap_data") != hashlib.sha256(data_bytes).hexdigest():
        raise ValueError("Data hash mismatch")
    data = json.loads(data_bytes.decode("utf-8-sig"))
    tasks = {r[0]: r for r in data["t"]}
    candidates, keys = {}, set()
    for row in report["entries"]:
        if row.get("status") != "candidate_review" or row.get("distance_2d", float("inf")) > 5:
            continue
        ident, key = row["marker_id"], row["key"].lower()
        task = tasks.get(ident)
        if not task or data["g"][task[1]][0] != "style-magazine" or row.get("group") != "style-magazine":
            raise ValueError("Unexpected group or marker")
        if not re.fullmatch(r"0x[0-9a-f]{8}", key) or ident in candidates or key in keys:
            raise ValueError("Invalid or duplicate mapping")
        candidates[ident] = key
        keys.add(key)
    return candidates


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    candidates = prepare(json.loads(args.report.read_text(encoding="utf-8-sig")), args.data.read_bytes())
    config = {"story_mode_confirmed": True, "build_confirmed": "1.0.2.1",
              "diagnostics": True, "allow_style_candidates": True, "style_candidates": candidates}
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump(config, handle, indent=2)
