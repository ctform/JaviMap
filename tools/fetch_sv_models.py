# -*- coding: utf-8 -*-
"""抓取特色车辆详情页（/zh-CN/vehicle/<slug>），提取官方「基础车型」「组别」「基本信息」缓存到本地，
用于 enrich_items.py 把同款车型的不同特色版本排在一起，不重复请求网络。"""
import concurrent.futures
import json
import re
import time
import urllib.request
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
OUT = BASE / "raw" / "gta6map.io" / "sv_vehicle_zh"
OUT.mkdir(parents=True, exist_ok=True)


def fetch(slug):
    p = OUT / f"{slug}.html"
    if p.exists() and p.stat().st_size > 10000:
        return slug, True, "cached"
    url = f"https://gta6map.io/zh-CN/vehicle/{slug}"
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=25) as r:
                data = r.read()
            if len(data) > 10000:
                p.write_bytes(data)
                return slug, True, len(data)
        except Exception as e:
            err = str(e)
            time.sleep(1.0 + attempt * 2)
    return slug, False, err


def main():
    import re as _re
    s = (BASE / "raw" / "gta6map.io" / "zh_pages" / "standout-vehicle.html").read_text(encoding="utf-8")
    slugs = sorted(set(_re.findall(r'href="/zh-CN/vehicle/([^"]+)"', s)))
    print("slugs:", len(slugs), flush=True)
    ok, fail = 0, []
    t0 = time.time()
    with concurrent.futures.ThreadPoolExecutor(max_workers=16) as ex:
        for slug, good, info in ex.map(fetch, slugs):
            if good:
                ok += 1
            else:
                fail.append(slug)
            if (ok + len(fail)) % 25 == 0:
                print(f"progress {ok + len(fail)}/{len(slugs)} ok={ok} elapsed={time.time()-t0:.0f}s", flush=True)
    print(f"done ok={ok} fail={len(fail)} elapsed={time.time()-t0:.1f}s fails={fail[:10]}", flush=True)


if __name__ == "__main__":
    main()
