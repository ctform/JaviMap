"""Build a standalone, disabled diagnostic mod from a private review report."""

import argparse
import hashlib
import json
import re
import shutil
from pathlib import Path

TEMPLATE = Path(__file__).resolve().parent / "progress_preview"


def preview_config(report, data_bytes, marker_ids):
    if report.get("schema") != 1 or report.get("build") != "1.0.2.1":
        raise ValueError("Expected schema 1 report for build 1.0.2.1")
    digest = hashlib.sha256(data_bytes).hexdigest()
    if report.get("input_sha256", {}).get("javimap_data") != digest:
        raise ValueError("JaviMap data does not match the report")
    if not 1 <= len(marker_ids) <= 3 or len(set(marker_ids)) != len(marker_ids):
        raise ValueError("Select one to three distinct marker IDs")
    data = json.loads(data_bytes.decode("utf-8-sig"))
    tasks = {row[0]: row for row in data["t"]}
    candidates = {}
    for entry in report["entries"]:
        ident = entry["marker_id"]
        if ident in candidates:
            raise ValueError("Duplicate report marker")
        candidates[ident] = entry
    entries, keys = [], set()
    for ident in marker_ids:
        entry, task = candidates.get(ident), tasks.get(ident)
        if not entry or not task or entry.get("status") != "candidate_review":
            raise ValueError(f"No review candidate for {ident}")
        group = data["g"][task[1]][0]
        if group not in {"style-magazine", "mural"} or entry.get("group") != group:
            raise ValueError("Unsupported or mismatched preview group")
        key = entry.get("key", "")
        if not re.fullmatch(r"0x[0-9a-fA-F]{8}", key) or key.lower() in keys:
            raise ValueError("Invalid or duplicate key")
        if not re.fullmatch(r"[\w-]+", ident, flags=re.ASCII):
            raise ValueError("Invalid marker ID")
        keys.add(key.lower())
        entries.append({"id": ident, "key": key, "name": task[7], "xy": task[5:7]})
    return {"enabled": False, "story_confirmed": False, "build_confirmed": "",
            "entries": entries}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", required=True, type=Path)
    parser.add_argument("--data", required=True, type=Path)
    parser.add_argument("--id", action="append", required=True, dest="ids")
    parser.add_argument("--output", required=True, type=Path, help="New directory")
    args = parser.parse_args()
    try:
        report = json.loads(args.report.read_text(encoding="utf-8-sig"))
        config = preview_config(report, args.data.read_bytes(), args.ids)
        args.output.mkdir(parents=True, exist_ok=False)
        for name in ("main.lua", "manifest.ini"):
            shutil.copyfile(TEMPLATE / name, args.output / name)
        (args.output / "preview.json").write_text(
            json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except (OSError, ValueError, KeyError, TypeError, IndexError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
