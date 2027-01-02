"""Build a private schema-2 preview without running any reference code."""
import argparse
import json
import re
from pathlib import Path


def parse_weapon_list(source):
    sections = re.findall(
        r'^\s*\{\s*id\s*=\s*"weapon",[^\n]*\bkind\s*=\s*5,\s*spots\s*=\s*\{\s*\n(.*?)^\s*\}\s*\},',
        source, re.MULTILINE | re.DOTALL,
    )
    if len(sections) != 1:
        raise ValueError("Expected one weapon discovery section")
    entries, names = {}, {}
    for line in sections[0].strip().splitlines():
        row = re.fullmatch(
            r'\s*\{\s*"([\w-]+)",\s*"([^"]+)",\s*keys\s*=\s*\{\s*0x([\da-fA-F]{1,8})\s*\}\s*\},\s*',
            line, re.ASCII,
        )
        if not row or row[1] in entries:
            raise ValueError("Invalid or duplicate weapon row")
        names[row[1]] = row[2]
        entries[row[1]] = "0x" + row[3].lower().zfill(8)
    if len(entries) != 72 or len(set(entries.values())) != 72:
        raise ValueError("Expected 72 distinct weapon discoveries")
    return entries, names


def parse_weapons(source):
    return parse_weapon_list(source)[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lists", type=Path)
    args = parser.parse_args()
    keys, names = parse_weapon_list(args.lists.read_text(encoding="utf-8-sig"))
    preview = Path(__file__).resolve().parents[1] / ".local-preview/weapon-discovery/auto_progress.json"
    preview.parent.mkdir(parents=True, exist_ok=True)
    config = dict(schema=2, build="1.0.2.1", story_mode_confirmed=False, build_confirmed="",
                  allow_category_crosswalks=True, categories={}, weapon_discovery=keys, weapon_names=names)
    with preview.open("x", encoding="utf-8") as output:
        json.dump(config, output, indent=2)


if __name__ == "__main__":
    main()
