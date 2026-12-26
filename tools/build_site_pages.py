# -*- coding: utf-8 -*-
"""解析 gta6map.io 的简体中文分类页，输出 data/gta6map_zh.json。

来源：raw/gta6map.io/zh_pages/*.html（2026-12-24 抓取的 77 个 /zh-CN/location/<分类> 页面）。
产出：{条目id: {cat, name, name_en, desc, labels, section}}
  cat     页面 slug（与站点地图分类大致同名，个别不同：randy-wish-list / vehicle-for-moses 等）
  name    中文名（页面 h3）
  name_en 英文名（页面 p[lang=en]）
  desc    中文说明（页面正文 <p class="... whitespace-pre-line ...">）
  labels  卡片附带的键值（地区 / 驾驶权限 / 防盗 / 追踪器 / 财物价值 等）
  section 页面分区（area-<slug>，对应大区域）
"""
import html
import json
import re
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
RAW = BASE / "raw" / "gta6map.io" / "zh_pages"
OUT = BASE / "data" / "gta6map_zh.json"


def clean(x):
    return html.unescape(re.sub(r"<[^>]+>", "", x)).strip()


def main():
    items = {}
    files = sorted(RAW.glob("*.html"))
    for fp in files:
        slug = fp.stem
        s = fp.read_text(encoding="utf-8", errors="replace")
        # 分区边界：每个 <section id="area-..."> 之前最近的即所属区域
        secs = [(m.start(), m.group(1)) for m in re.finditer(r'<section id="area-([a-z0-9-]+)"', s)]

        def section_at(pos):
            cur = ""
            for p, name in secs:
                if p <= pos:
                    cur = name
                else:
                    break
            return cur

        for m in re.finditer(r'<li id="([a-z0-9]+)"', s):
            iid = m.group(1)
            start = m.start()
            end = s.find("</li>", start)
            chunk = s[start:end if end > 0 else len(s)]
            h = re.search(r"<h3[^>]*>(.*?)</h3>", chunk, re.S)
            en = re.search(r'<p lang="en"[^>]*>(.*?)</p>', chunk, re.S)
            de = re.search(r'<p class="[^"]*lc-desc[^"]*"[^>]*>(.*?)</p>', chunk, re.S) or \
                re.search(r'<p class="[^"]*whitespace-pre-line[^"]*"[^>]*>(.*?)</p>', chunk, re.S)
            labels = {clean(a): clean(b) for a, b in
                      re.findall(r"<dt[^>]*>(.*?)</dt>\s*<dd[^>]*>(.*?)</dd>", chunk, re.S)}
            am = re.search(r'<span class="lc-area"[^>]*>(.*?)</span>', chunk, re.S)
            if am:
                area_txt = re.sub(r"\s+", " ", clean(am.group(1))).strip()
                if area_txt:
                    labels.setdefault("地区", area_txt)
            items[iid] = {
                "cat": slug,
                "name": clean(h.group(1)) if h else "",
                "name_en": clean(en.group(1)) if en else "",
                "desc": clean(de.group(1)) if de else "",
                "labels": labels,
                "section": section_at(start),
            }
    OUT.write_text(json.dumps(items, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"zh pages {len(files)} | items {len(items)} | no desc {sum(1 for v in items.values() if not v['desc'])} -> {OUT}")


if __name__ == "__main__":
    main()
