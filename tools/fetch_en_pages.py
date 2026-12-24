# -*- coding: utf-8 -*-
"""Fetch English pages from gta6map.io matching our zh caches, for native English in-game UI."""
import concurrent.futures as cf
import time
import urllib.request
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
RAW = BASE / "raw" / "gta6map.io"

JOBS = [
    ("zh_pages", "en_pages", "location"),
    ("weapon_pages_zh", "weapon_pages_en", "weapon"),
    ("sv_vehicle_zh", "sv_vehicle_en", "vehicle"),
]

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"


def fetch_one(kind, slug, out_dir):
    out = RAW / out_dir / f"{slug}.html"
    if out.exists() and out.stat().st_size > 20000:
        return True
    url = f"https://gta6map.io/{kind}/{slug}"
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=20) as r:
                b = r.read()
            if len(b) > 10000:
                out.parent.mkdir(parents=True, exist_ok=True)
                tmp = out.with_suffix(".tmp")
                tmp.write_bytes(b)
                tmp.replace(out)
                return True
        except Exception:
            time.sleep(0.8 * (attempt + 1))
    return False


def main():
    tasks = []
    for zh_dir, en_dir, kind in JOBS:
        slugs = sorted(p.stem for p in (RAW / zh_dir).glob("*.html"))
        for s in slugs:
            tasks.append((kind, s, en_dir))
        print(f"{zh_dir}: {len(slugs)} slugs -> {en_dir}", flush=True)
    ok, fail = 0, 0
    with cf.ThreadPoolExecutor(max_workers=16) as ex:
        futs = [ex.submit(fetch_one, *t) for t in tasks]
        for i, f in enumerate(cf.as_completed(futs), 1):
            if f.result():
                ok += 1
            else:
                fail += 1
            if i % 50 == 0 or i == len(tasks):
                print(f"progress {i}/{len(tasks)} ok={ok} fail={fail}", flush=True)
    print(f"DONE ok={ok} fail={fail}", flush=True)


if __name__ == "__main__":
    main()
