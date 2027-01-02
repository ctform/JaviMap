"""Compare read-only diagnostic snapshots using opaque checklist IDs."""
import argparse
import json
from pathlib import Path


def compare(before, after):
    for field in ("schema", "build", "provider", "session"):
        if field not in before or before[field] != after.get(field):
            raise ValueError(f"Snapshot {field} mismatch")
    if before["schema"] != 1:
        raise ValueError("Unsupported snapshot schema")
    left, right = before.get("values"), after.get("values")
    if not isinstance(left, dict) or not isinstance(right, dict):
        raise ValueError("Expected values keyed by opaque checklist ID")
    results = {}
    for ident in sorted(left.keys() | right.keys()):
        a, b = left.get(ident), right.get(ident)
        valid = lambda v: type(v) in (bool, int) and v >= 0
        if not valid(a) or not valid(b) or type(a) is not type(b):
            status = "unknown"
        elif a == b:
            status = "unchanged"
        elif b > a:
            status = "increased"
        else:
            status = "decreased"
        results[ident] = {"before": a, "after": b, "status": status}
    return {"provider": before["provider"], "results": results,
            "note": "Changes are evidence only. No checklist state was modified."}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    args = parser.parse_args()
    print(json.dumps(compare(json.loads(args.before.read_text(encoding="utf-8-sig")),
                             json.loads(args.after.read_text(encoding="utf-8-sig"))), indent=2))
