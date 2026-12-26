# -*- coding: utf-8 -*-
"""Build the local GTA 6 events map database.

Sources:
  1. raw/gta6-leonida-data/  - GitHub snapshot of GTA6Help map data (2026-12-07)
                               10,254 places in 99 categories, CC BY 4.0 (upstream rows keep own terms)
  2. raw/gta6map.io/*.html   - scraped category pages of gta6map.io (random-event, easter-egg)
                               154 random events + 104 easter eggs with full descriptions

Outputs (in ../data):
  places.json          every place from GTA6Help, normalized
  events.json          events subset from GTA6Help: random-events + easter-eggs (with coordinates)
  gta6map_events.json  gta6map.io events + easter eggs with descriptions (no coordinates)
  categories.json      category index for places.json
"""
import html
import json
import re
import sys
from collections import Counter
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "raw"
DATA = ROOT / "data"
DATA.mkdir(exist_ok=True)

EVENT_CATEGORIES = {"random-events", "easter-eggs"}


def load_places():
    cat_dir = RAW / "gta6-leonida-data" / "data" / "map" / "categories"
    places = []
    for fp in sorted(cat_dir.glob("*.json")):
        doc = json.loads(fp.read_text(encoding="utf-8"))
        for it in doc.get("items", []):
            places.append({
                "key": it.get("key"),
                "name": it.get("name"),
                "category": it.get("category"),
                "categoryName": it.get("categoryName"),
                "group": it.get("group"),
                "x": it.get("x"),
                "y": it.get("y"),
                "area": it.get("area"),
                "near": it.get("near"),
                "note": it.get("note"),
                "mapUrl": it.get("mapUrl"),
                "source": it.get("source"),
                "verification": it.get("verification"),
                "lastChecked": it.get("lastChecked"),
            })
    return places


def clean(fragment: str) -> str:
    fragment = re.sub(r"<br\s*/?>", "\n", fragment)
    fragment = re.sub(r"<[^>]+>", "", fragment)
    fragment = html.unescape(fragment)
    return re.sub(r"[ \t]+", " ", fragment).strip()


def parse_gta6map_page(path: Path, category: str):
    text = path.read_text(encoding="utf-8", errors="ignore")
    sections = [(m.start(), m.group(1)) for m in re.finditer(r'<section id="area-([a-z0-9-]+)"', text)]

    def section_at(pos):
        cur = None
        for p, name in sections:
            if p <= pos:
                cur = name
            else:
                break
        return cur

    items = []
    for m in re.finditer(r'<li id="([a-z0-9]+)"', text):
        start = m.start()
        chunk = text[start:text.find("</li>", start)]
        title = re.search(r"<h3[^>]*>(.*?)</h3>", chunk, re.S)
        body = re.search(
            r'<p class="text-sm leading-relaxed whitespace-pre-line text-muted-foreground">(.*?)</p>',
            chunk,
            re.S,
        )
        labels = {clean(k): clean(v) for k, v in re.findall(r"<dt>(.*?)</dt><dd>(.*?)</dd>", chunk, re.S)}
        items.append({
            "id": m.group(1),
            "name": clean(title.group(1)) if title else None,
            "area": labels.get("Area"),
            "labels": labels,
            "section": section_at(start),
            "category": category,
            "description": clean(body.group(1)) if body else None,
            "url": f"https://gta6map.io/location/{category}#loc={m.group(1)}",
        })
    return items


def main():
    stamp = date.today().isoformat()

    places = load_places()
    (DATA / "places.json").write_text(
        json.dumps({
            "generated": stamp,
            "source": "GTA6Help map data (github.com/clientswebynite-blip/gta6-leonida-data, snapshot 2026-12-07)",
            "count": len(places),
            "fields": ["key", "name", "category", "categoryName", "group", "x", "y", "area", "near",
                       "note", "mapUrl", "source", "verification", "lastChecked"],
            "items": places,
        }, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )

    events = [p for p in places if p["category"] in EVENT_CATEGORIES]
    (DATA / "events.json").write_text(
        json.dumps({
            "generated": stamp,
            "source": "GTA6Help map data (snapshot 2026-12-07), categories random-events + easter-eggs",
            "count": len(events),
            "items": events,
        }, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )

    web_events = parse_gta6map_page(RAW / "gta6map.io" / "gta6map_random-events.html", "random-event")
    web_eggs = parse_gta6map_page(RAW / "gta6map.io" / "gta6map_easter-egg.html", "easter-egg")
    web_all = web_events + web_eggs

    # Simplified Chinese version of the same entries (same ids), merged in as *_zh fields
    zh_paths = (RAW / "gta6map.io" / "zh_random-events.html", RAW / "gta6map.io" / "zh_easter-egg.html")
    zh_by_id = {}
    if all(p.exists() for p in zh_paths):
        for path, cat in zip(zh_paths, ("random-event", "easter-egg")):
            for it in parse_gta6map_page(path, cat):
                zh_by_id[it["id"]] = it
    markers_path = DATA / "gta6map_markers.json"
    markers = json.loads(markers_path.read_text(encoding="utf-8")) if markers_path.exists() else {}
    for w in web_all:
        mk = markers.get(w["id"])
        w["x"] = mk["x"] if mk else None
        w["y"] = mk["y"] if mk else None
    merged = 0
    for w in web_all:
        z = zh_by_id.get(w["id"])
        w["name_zh"] = z["name"] if z else None
        w["area_zh"] = z["labels"].get("地区") if z else None
        w["description_zh"] = z["description"] if z else None
        w["url_zh"] = (
            f"https://gta6map.io/zh-CN/location/{w['category']}#loc={w['id']}"
        )
        if z:
            merged += 1
    # 多来源核对后的手工修正：原页面描述缺失/与收藏卡条目矛盾时以这里为准
    corrections = {
        "ahr2xxzg": {
            "description": ("Apartment 21 on the top floor of the brightly painted apartment block off Rialto Causeway "
                            "in Rockridge; look for the door with \"LIAR\", \"CHEAT\" and \"RAT\" sprayed around it. "
                            "The tenant has left, and words like those are sprayed on the walls outside and inside. "
                            "The Nine1Nine card Lenora (Pink) is on a table in the room, next to a moving box."),
            "description_zh": ("在岩脊区里亚托堤道旁那栋颜色鲜艳的公寓楼，顶楼的 21 号房；认门口墙上喷着“LIAR”“CHEAT”“RAT”"
                               "那间。房客已经搬走，屋外和屋里的墙上都喷着这类字眼。房间里的桌子上有九幺九舞者卡片莉诺拉（粉），"
                               "旁边有搬家纸箱。"),
        },
    }
    for w in web_all:
        fix = corrections.get(w["id"])
        if fix:
            w.update(fix)
            print("corrected:", w["id"])

    (DATA / "gta6map_events.json").write_text(
        json.dumps({
            "generated": stamp,
            "source": "gta6map.io location pages: en (scraped 2026-12-19) + zh-CN translation (same ids), plus x/y from site marker data",
            "count": len(web_all),
            "fields": ["id", "name", "name_zh", "area", "area_zh", "section", "category", "description",
                       "description_zh", "url", "url_zh", "x", "y"],
            "items": web_all,
        }, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    print("zh merged:", merged, "/", len(web_all))

    # Category index
    counter = Counter((p["category"], p["categoryName"], p["group"]) for p in places)
    categories = [
        {"slug": c, "name": n, "group": g, "count": k}
        for (c, n, g), k in sorted(counter.items(), key=lambda kv: (kv[0][2] or "", kv[0][1] or ""))
    ]
    (DATA / "categories.json").write_text(
        json.dumps({"generated": stamp, "count": len(categories), "items": categories},
                   ensure_ascii=False, indent=1),
        encoding="utf-8",
    )

    print("places:", len(places))
    print("events (gta6help):", len(events), dict(Counter(e["category"] for e in events)))
    print("gta6map.io items:", len(web_events) + len(web_eggs),
          {"random-event": len(web_events), "easter-egg": len(web_eggs)})
    print("categories:", len(categories))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
