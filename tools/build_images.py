# -*- coding: utf-8 -*-
"""从 gta6map.io 分类页提取每个条目的配图地址，输出 data/gta6map_images.json。

来源：raw/gta6map.io/pages/*.html（2026-12-23 抓取的 77 个 /location/<分类> 页面）。
产出：
  photo: {条目id: 真实配图 URL}   站点原配图（img.gta6map.io/photo/... 或 /images/card|standout-vehicle|item|vehicle|animal/...）
  thumb: {条目id: 地图缩略图 URL}  /images/map-thumb/<id>.webp（带定位点的地图小图，缺真实配图时兜底）

导出到模组时由 tools/export_lua_mod.py 读取，写入 data.json 的每条第 10 项。
条目没有条目 id（g6h_ 开头来自 GTA6Help 的事件）时没有配图。
"""
import html
import json
import re
from pathlib import Path
from urllib.parse import unquote

BASE = Path(__file__).resolve().parent.parent
RAW = BASE / "raw" / "gta6map.io" / "pages"
OUT = BASE / "data" / "gta6map_images.json"

# 站点的纯 UI 图，不是条目配图
SKIP_IMG = (
    "/images/home-link/", "/images/map-gs-icon/", "/images/map-own-icon/",
    "/images/map-markers/", "/images/logo", "/images/icon", "/images/flags/",
)
PHOTO_DIRS = {"card", "standout-vehicle", "item", "vehicle", "animal"}


def pick_photo(chunk, item):
    m = re.search(r"https://img\.gta6map\.io/photo/" + re.escape(item) + r"/[0-9a-f-]+-560\.webp", chunk)
    if m:
        return m.group(0)
    for raw in re.findall(r'<img[^>]+src="([^"]+)"', chunk):
        u = html.unescape(raw)
        if u.startswith("https://img.gta6map.io/photo/"):
            if u.endswith("-560.webp"):
                return u
        elif u.startswith("/images/"):
            if any(u.startswith(x) for x in SKIP_IMG):
                continue
            d = u.split("/images/", 1)[1].split("/", 1)[0]
            if d in PHOTO_DIRS:
                return "https://gta6map.io" + u
        elif u.startswith("/_next/image?url="):
            path = unquote(u.split("url=", 1)[1].split("&", 1)[0])
            if path.startswith("/images/"):
                if any(path.startswith(x) for x in SKIP_IMG):
                    continue
                d = path.split("/images/", 1)[1].split("/", 1)[0]
                if d in PHOTO_DIRS:
                    return "https://gta6map.io" + path
    return None


def pick_thumb(chunk):
    m = re.search(r'https://gta6map\.io/images/map-thumb/[a-z0-9]+\.webp', chunk)
    if m:
        return m.group(0)
    m = re.search(r'/images/map-thumb/[a-z0-9]+\.webp', chunk)
    if m:
        return "https://gta6map.io" + m.group(0)
    return None


def main():
    photo, thumb = {}, {}
    files = sorted(RAW.glob("*.html"))
    for fp in files:
        s = fp.read_text(encoding="utf-8", errors="replace")
        marks = [(m.start(), m.group(1)) for m in re.finditer(r'<li id="([a-z0-9]+)"', s)]
        for i, (pos, item) in enumerate(marks):
            end = marks[i + 1][0] if i + 1 < len(marks) else len(s)
            chunk = s[pos:end]
            p = pick_photo(chunk, item)
            if p and item not in photo:
                photo[item] = p
            t = pick_thumb(chunk)
            if t and item not in thumb:
                thumb[item] = t

    doc = {
        "generated": "2026-12-23",
        "source": "gta6map.io location pages (raw/gta6map.io/pages)",
        "photo": dict(sorted(photo.items())),
        "thumb": dict(sorted(thumb.items())),
    }
    OUT.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"pages {len(files)} | photo {len(photo)} | thumb {len(thumb)} | -> {OUT}")


if __name__ == "__main__":
    main()
