# -*- coding: utf-8 -*-
"""构建统一任务池 data/tasks.json

来源：
  - data/gta6map_events.json   中文随机事件 / 彩蛋（154 + 104，部分无坐标）
  - data/events.json           GTA6Help 英文事件（501 + 31，全有坐标）
  - data/gta6map_markers.json  收集品 44 类 + 可玩活动 18 类（全部有坐标）
  - data/labels_zh.json        113 条中文地名

规则：
  - 事件：GTA6Help 作骨架；gta6map 有坐标条目按 距离<=12m 或 (距离<=120m 且名称相似>=0.6) 一对一匹配，补中文名/描述
  - 未匹配的 GTA6Help 条目保留英文；未匹配的 gta6map 条目保留中文；无坐标条目不入池
  - markers 仅取收集品/活动，每点一条，id 加 mk_ 前缀；名称 = 中文类名 + 后缀地名（labels_zh 翻译，未命中保留英文）
  - 最近中文地名预计算为 area_zh
"""
import difflib
import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "data"
OUT = DATA / "tasks.json"

GROUP_ZH = {
    # 收集品 44
    "yellow-loot-box": "黄色战利品箱",
    "meteorite": "陨石",
    "scoop-container": "斯库普收集箱",
    "safe": "保险箱",
    "cocaine-flamingo": "可卡因火烈鸟",
    "ahol-street-art": "街头艺术",
    "gold-doubloon": "金币",
    "unique-weapon": "独特武器",
    "magazine": "杂志",
    "kenton-treasure": "肯顿宝藏",
    "rare-animal": "稀有动物",
    "unique-animal": "独特动物",
    "other-animal": "其他动物",
    "waink-curiosity": "维恩克奇物",
    "waink-landmark": "维恩克地标",
    "waink-sculpture": "维恩克雕塑",
    "underwater-discovery": "水下发现",
    "luxury-watch": "奢侈手表",
    "souvenir-swimwear": "纪念泳装",
    "kitty-litter-lab": "猫砂实验室",
    "noflusher-tag": "不冲水贴纸",
    "wyman-car": "怀曼的车",
    "book-swap": "图书交换",
    "mural": "壁画",
    "peewee-billboard": "皮威广告牌",
    "playlist": "歌单",
    "card-jack-of-hearts": "卡牌 · 红心杰克",
    "card-ed-comics": "卡牌 · 埃德漫画",
    "card-right-wing": "卡牌 · 右翼",
    "card-legends-of-ratface": "卡牌 · 鼠脸传奇",
    "card-nine1nine": "卡牌 · 九一九",
    "card-vice-city-club-de-futbol": "卡牌 · 罪恶城足球俱乐部",
    "card-americas-next-top-hooker": "卡牌 · 全美超模",
    "card-liberty-city-swingers": "卡牌 · 自由城摇摆者",
    "card-los-santos-pounders": "卡牌 · 洛圣都重炮",
    "card-los-santos-corkers": "卡牌 · 洛圣都软木塞",
    "card-liberty-city-wrath": "卡牌 · 自由城狂怒",
    "card-vice-city-flamingos": "卡牌 · 罪恶城火烈鸟",
    "card-liberty-city-penetrators": "卡牌 · 自由城穿透者",
    "card-vice-city-narcos": "卡牌 · 罪恶城毒枭",
    "card-los-santos-panic": "卡牌 · 洛圣都恐慌",
    "card-vice-city-manatees": "卡牌 · 罪恶城海牛",
    "card-delights": "卡牌 · 欢乐",
    "card-backyard-wrestling": "卡牌 · 后院摔跤",
    "hidden-package": "隐藏包裹",
    # 可玩活动 18
    "standout-vehicle": "特色车辆",
    "under-the-bridge": "桥下穿越",
    "stunt-jump": "特技跳跃",
    "basketball": "篮球",
    "knife-flight": "低空飞行",
    "fishing": "钓鱼点",
    "smash-n-grab": "砸店抢劫",
    "gang-operation": "帮派据点",
    "race": "赛车",
    "base-jump": "跳伞",
    "pool": "台球",
    "drone-race": "无人机竞速",
    "shooting-range": "射击场",
    "arcade": "街机",
    "vehicle-request-randy": "车辆请求 · 兰迪",
    "meditation": "冥想",
    "vehicle-request-moses": "车辆请求 · 摩西",
    "golf": "高尔夫",
    # 事件
    "random-event": "随机事件",
    "easter-egg": "彩蛋",
}

COLLECT_PLAY = set(GROUP_ZH) - {"random-event", "easter-egg"}
ACTIVITY = {
    "standout-vehicle", "under-the-bridge", "stunt-jump", "basketball", "knife-flight",
    "fishing", "smash-n-grab", "gang-operation", "race", "base-jump", "pool",
    "drone-race", "shooting-range", "arcade", "vehicle-request-randy", "meditation",
    "vehicle-request-moses", "golf",
}
COLLECT = COLLECT_PLAY - ACTIVITY


def load(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def norm(s):
    return re.sub(r"[^a-z0-9 ]", "", (s or "").lower())


def ratio(a, b):
    return difflib.SequenceMatcher(None, norm(a), norm(b)).ratio()


def labels_list():
    labels = load("gta6map_labels.json")
    zh = load("labels_zh.json")
    out = []
    for lb in labels:
        n = lb.get("n")
        out.append((zh.get(n) or n, lb["x"], lb["y"]))
    return out


def nearest(labels, x, y):
    best = None
    for z, lx, ly in labels:
        d = math.hypot(lx - x, ly - y)
        if best is None or d < best[0]:
            best = (d, z)
    return (best[1] if best else ""), (best[0] if best else 0)


def strip_prefix(name, zh_name):
    n = name.strip()
    if ":" in n:
        n = n.split(":", 1)[1].strip()
    elif " - " in n:
        n = n.split(" - ", 1)[1].strip()
    return n


def zh_place(suffix, zh_map):
    if not suffix:
        return ""
    if suffix in zh_map:
        return zh_map[suffix]
    low = {k.lower(): v for k, v in zh_map.items()}
    if suffix.lower() in low:
        return low[suffix.lower()]
    return suffix


def build_events(labels):
    g = load("gta6map_events.json")["items"]
    e = load("events.json")["items"]
    zh_map = load("labels_zh.json")

    gcoord = [x for x in g if x.get("x") is not None and x.get("y") is not None]
    nocoord = [x for x in g if x.get("x") is None or x.get("y") is None]

    def bucket_of(cat):
        return "egg" if cat in ("easter-egg", "easter-eggs") else "random"

    # 候选对：同桶，dist<=12 或 (dist<=120 且 ratio>=0.6)
    cand = []
    for gi, x in enumerate(gcoord):
        for ei, y in enumerate(e):
            if bucket_of(x["category"]) != bucket_of(y["category"]):
                continue
            d = math.hypot(y["x"] - x["x"], y["y"] - x["y"])
            r = ratio(x["name"], y["name"])
            if d <= 12 or (d <= 120 and r >= 0.6):
                cand.append((d - r * 60, gi, ei))
    cand.sort()
    used_g, used_e, match = set(), set(), {}
    for _, gi, ei in cand:
        if gi in used_g or ei in used_e:
            continue
        used_g.add(gi)
        used_e.add(ei)
        match[gi] = ei

    tasks = []
    # 1) gta6map 有坐标：匹配上的取中文，GTA6Help 坐标为准（全量骨架优先）；未匹配独立成条
    for gi, x in enumerate(gcoord):
        ei = match.get(gi)
        area_zh = x.get("area_zh") or ""
        multi_note = ""
        if re.search(r"可在.*地点发生", area_zh or ""):
            multi_note = area_zh
            area_zh = ""
        if not area_zh and x.get("area_fix"):
            area_zh = x["area_fix"]
        if not area_zh and x.get("area") and not re.search(r"places", str(x.get("area"))):
            area_zh = zh_map.get(x["area"], "")
        if not area_zh:
            area_zh, _ = nearest(labels, x["x"], x["y"])
        tasks.append({
            "id": x["id"],
            "kind": "single",
            "group": "easter-egg" if x["category"] == "easter-egg" else "random-event",
            "name_zh": x.get("name_zh") or x.get("name"),
            "name_en": x.get("name") or "",
            "area_zh": area_zh,
            "desc_zh": x.get("description_zh") or "",
            "x": x["x"], "y": x["y"],
            "src": "gta6map",
            "note": multi_note,
        })

    # 2) GTA6Help 未匹配条目：保留英文，用 near 派生中文区域
    for ei, y in enumerate(e):
        if ei in used_e:
            continue
        near_zh = ""
        if y.get("near"):
            parts = [p.strip() for p in y["near"].split(",")]
            parts = [zh_map.get(p, p) for p in parts if p]
            near_zh = " · ".join(parts)
        if not near_zh:
            near_zh, _ = nearest(labels, y["x"], y["y"])
        tasks.append({
            "id": "g6h_" + y["key"].replace("game:", "").replace(":", "_"),
            "kind": "single",
            "group": "easter-egg" if y["category"] == "easter-eggs" else "random-event",
            "name_zh": y["name"],
            "name_en": y["name"],
            "area_zh": near_zh,
            "desc_zh": y.get("note") or "",
            "x": y["x"], "y": y["y"],
            "src": "gta6help",
            "note": "此条来自 GTA6Help，原始资料未提供中文，显示为英文。",
        })

    stats = {
        "gta6map_coord": len(gcoord),
        "gta6map_nocoord": len(nocoord),
        "gta6help": len(e),
        "matched": len(match),
    }
    return tasks, stats


def build_markers(labels):
    markers = load("gta6map_markers.json").values()
    zh_map = load("labels_zh.json")
    zh_items = load("gta6map_zh.json") if (DATA / "gta6map_zh.json").exists() else {}
    # 特色车辆逐条中文说明（旧数据兜底，键为 gta6map marker id）
    standout_zh = load("standout_zh.json") if (DATA / "standout_zh.json").exists() else {}
    pool = [m for m in markers if m["category"] in COLLECT_PLAY]
    tasks = []
    for m in pool:
        raw_name = m["name"].replace("\\'", "'")
        z = zh_items.get(m["id"]) or {}
        suffix = strip_prefix(raw_name, GROUP_ZH[m["category"]])
        area_zh, _ = nearest(labels, m["x"], m["y"])
        zl = z.get("labels") or {}
        # 区域统一用最近地名（卡片上的“地区”有时是郡名，同组不统一）
        # 中文说明：站点中文页正文 + 卡片附带的驾驶权限/防盗/追踪器等键值
        desc = (z.get("desc") or standout_zh.get(m["id"], "")) if m["category"] != "standout-vehicle" else (z.get("desc") or standout_zh.get(m["id"], ""))
        extra = [f"{k}：{v}" for k, v in zl.items() if k != "地区" and v]
        if extra:
            desc = (desc + "\n" + " · ".join(extra)) if desc else " · ".join(extra)
        zh_name = z.get("name") or ""
        if not zh_name:
            # 站点中文页没有该条目：按旧办法合成（类名 · 地名/英文核心名），后面 apply_zh_names 再翻核心名
            base_suffix = zh_place(suffix, zh_map) if suffix else ""
            zh_name = GROUP_ZH[m["category"]] + ((" · " + base_suffix) if base_suffix else "")
        tasks.append({
            "id": "mk_" + m["id"],
            "kind": "point",
            "group": m["category"],
            "name_zh": zh_name,
            "name_en": raw_name,
            "area_zh": area_zh,
            "desc_zh": desc,
            "x": m["x"], "y": m["y"],
            "src": "gta6map",
            "_suffix": "",
            "note": "",
        })
    # 同类同名去序号：按 (group, 名称) 统计
    cnt = Counter((t["group"], t["name_zh"]) for t in tasks)
    seen = defaultdict(int)
    for t in tasks:
        key = (t["group"], t["name_zh"])
        base = t["name_zh"]
        if cnt[key] > 1:
            seen[key] += 1
            t["name_zh"] = f"{base}（{seen[key]}/{cnt[key]}）"
        del t["_suffix"]
    return tasks


def write_gta6map_events():
    """用最新中文分类页重建 data/gta6map_events.json（随机事件 + 彩蛋），坐标从最新标记表按 id 关联。"""
    zh_items = load("gta6map_zh.json")
    markers = load("gta6map_markers.json")
    path = DATA / "gta6map_events.json"
    old = {}
    if path.exists():
        for it in json.loads(path.read_text(encoding="utf-8")).get("items", []):
            old[it["id"]] = it
    items = []
    for iid, z in zh_items.items():
        cat = z.get("cat")
        if cat not in ("random-event", "easter-egg"):
            continue
        mk = markers.get(iid) or {}
        labels = z.get("labels") or {}
        items.append({
            "id": iid,
            "name": z.get("name_en") or mk.get("name") or z["name"],
            "name_zh": z["name"],
            "name_en": z.get("name_en") or mk.get("name") or "",
            "description_zh": z.get("desc") or "",
            "area_zh": labels.get("地区", ""),
            "labels": labels,
            "section": z.get("section", ""),
            "category": cat,
            "x": mk.get("x", old.get(iid, {}).get("x")),
            "y": mk.get("y", old.get(iid, {}).get("y")),
            "url": f"https://gta6map.io/location/{cat}#loc={iid}",
        })
    seen = {it["id"] for it in items}
    # 2026-12-26：上游已删除/换 id 的事件不再作为“残留”硬塞回池子（避免僵尸坐标）；
    # 只保留仍存在于最新 markers 但暂缺详情卡片的点（用 old 里的中文/旧信息兜底）。
    for iid, it in old.items():
        if iid not in seen and iid in markers:
            items.append(it)
    doc = {
        "generated": "2026-12-24",
        "source": "gta6map.io zh-CN location pages (raw/gta6map.io/zh_pages) + live markers",
        "count": len(items),
        "fields": ["id", "name", "name_zh", "name_en", "description_zh", "area_zh", "labels", "section",
                   "category", "x", "y", "url"],
        "items": items,
    }
    path.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("gta6map_events rebuilt:", len(items))


def apply_zh_names(tasks):
    """把 data/names_zh.json 里的英文核心名换成中文（保留类名前缀与（n/m）副本号）。"""
    path = DATA / "names_zh.json"
    if not path.exists():
        return 0
    names = json.loads(path.read_text(encoding="utf-8"))
    low = {k.lower(): v for k, v in names.items()}
    hit = 0
    for t in tasks:
        name = t["name_zh"]
        pre = GROUP_ZH.get(t["group"], "")
        mcopy = re.search(r"（\d+/\d+）$", name)
        tail = mcopy.group(0) if mcopy else ""
        base = name[:len(name) - len(tail)]
        cand = []
        if pre and base.startswith(pre):
            rest = base[len(pre):]
            sep = ""
            if rest.startswith(" · "):
                sep = " · "
                rest = rest[3:]
            cand.append((pre + sep, rest))
        cand.append(("", base))
        for head, key in cand:
            zh = names.get(key) or low.get(key.lower())
            if zh:
                t["name_zh"] = head + zh + tail
                hit += 1
                break
        if t["name_zh"] == name:
            t["name_en"] = t["name_en"]  # 未命中保持原样
    return hit


def _norm_event_key(name_en):
    s = (name_en or "").strip()
    s = re.sub(r"\s*\(\d+\)\s*$", "", s)
    return re.sub(r"[^a-z0-9 ]", "", s.lower()).strip()


def _clean_group_name(name_zh, name_en):
    base = re.sub(r"（\d+/\d+）$", "", (name_zh or "").strip())
    names_zh_map = {}
    p = DATA / "names_zh.json"
    if p.exists():
        names_zh_map = load("names_zh.json")
    # Prefer canonical translation from names_zh.json for the English event name
    if name_en and names_zh_map:
        low_map = {k.lower(): v for k, v in names_zh_map.items()}
        if name_en.lower() in low_map and low_map[name_en.lower()]:
            return low_map[name_en.lower()]
    return base


def consolidate_random_events(tasks, labels):
    """2026-12-26 方案1（jav 拍板）：全地图多点可触发的普遍性随机事件按“事件种类”合并成 1 条（一类一条）。

    背景：GTA6Help/GTAVIMap 把同一随机事件在全图每个潜在触发区块坐标都单独列一条（如劫车未遂 43 个区块、
    M七帮入会仪式 6 个区块），原站则 1 种事件只给 1 篇攻略。按距离 ≤120m 硬配对失败后，副点被当成独立事件
    塞进来，编号成（1/43）…（43/43）且没有说明。
    规则：
      - 只作用于随机事件组（random-event），彩蛋与收集/活动不动（彩蛋里原站多点条目各有独立攻略）。
      - 官方 gta6map 条目全部保留；GTA6Help 副点按规范化英文名匹配到最近的同名官方主条目（主条目正文不动，追加区块分布摘要）。
      - 无官方主条目的纯 GTA6Help 同名区块群合并成 1 条：代表坐标取离区块质心最近的真实点位，正文写中文机制说明与按地区的区块分布统计。
      - 同时输出 data/event_merge_map.json（被合并掉的旧 id -> 保留的条目 id），供 progress.json 无损迁移。
    """
    zh_l = load("labels_zh.json")
    en_rev = {v: k for k, v in zh_l.items()}

    def area_of(x, y):
        return nearest(labels, x, y)[0]

    rand_items = [t for t in tasks if t["group"] == "random-event"]
    others = [t for t in tasks if t["group"] != "random-event"]
    buckets = defaultdict(list)
    for t in rand_items:
        k = _norm_event_key(t.get("name_en"))
        buckets[k].append(t)

    kept = []
    merge_map = {}
    merged_away = 0
    extra_desc_en = {}

    for k, items in buckets.items():
        if not k:
            kept.extend(items)
            for t in items:
                merge_map[t["id"]] = t["id"]
            continue
        officials = [t for t in items if t.get("src") == "gta6map"]
        helps = [t for t in items if t.get("src") != "gta6map"]

        if officials:
            # Keep every official item untouched in its own slot, attach helps to the nearest official
            attached = defaultdict(list)
            for h in helps:
                best_o = min(officials, key=lambda o: math.hypot(o["x"] - h["x"], o["y"] - h["y"]))
                attached[best_o["id"]].append(h)
            for o in officials:
                hs = attached.get(o["id"], [])
                if hs:
                    cnt_by_area = Counter(area_of(h["x"], h["y"]) for h in hs)
                    total_other = len(hs)
                    top_areas = "、".join(f"{a} {n} 处" for a, n in cnt_by_area.most_common(4) if a)
                    zh_note = f"\n\n上游游戏数据还在其他区域标出了 {total_other} 处同类潜在触发区块（主要分布在 {top_areas} 等），属于同一事件的不同刷新位置，遇到相同情形均可计入。"
                    en_note = f"\n\nUpstream game data also marks {total_other} additional potential trigger zones in other areas for this same encounter."
                    if o.get("desc_zh") and "上游游戏数据还在其他区域标出了" not in o["desc_zh"]:
                        o["desc_zh"] = o["desc_zh"] + zh_note
                    o["_extra_desc_en"] = en_note
                    o["note"] = f"已合并该事件的其余 {total_other} 处上游触发坐标，统一展示在 1 条内。" if not (o.get("note") or "").strip() else o["note"]
                    # remove misleading note if it says English-only while desc is Chinese
                    if o.get("note", "").find("原始资料未提供中文") >= 0:
                        o["note"] = f"已合并该事件的其余 {total_other} 处上游触发坐标，统一展示在 1 条内。"
                kept.append(o)
                merge_map[o["id"]] = o["id"]
                for h in hs:
                    merge_map[h["id"]] = o["id"]
                    merged_away += 1
        else:
            # Pure GTA6Help trigger-zone clusters -> collapse to 1 entry
            canon_name = Counter(_clean_group_name(h.get("name_zh"), h.get("name_en")) for h in helps).most_common(1)[0][0]
            # pick medoid (real coordinate point closest to mean centroid)
            cx = sum(h["x"] for h in helps) / len(helps)
            cy = sum(h["y"] for h in helps) / len(helps)
            rep = min(helps, key=lambda h: math.hypot(h["x"] - cx, h["y"] - cy))
            n_total = len(helps)
            area_counts = Counter(area_of(h["x"], h["y"]) for h in helps)
            dist_top = " · ".join(f"{a} {n} 处" for a, n in area_counts.most_common(5) if a)

            # reuse any non-empty source note from upstream items if present
            upstream_notes = []
            for h in helps:
                nd = (h.get("desc_zh") or "").strip()
                if nd and nd not in upstream_notes:
                    upstream_notes.append(nd)

            if n_total > 1:
                base_desc = (
                    f"{canon_name}：全地图多处区域都可能刷出的随机遭遇，并非只在一个固定点出现。"
                    f"上游触发数据（GTAVIMap / GTA6Help）共标出了 {n_total} 处潜在触发区块。\n"
                    f"触发区块主要分布：{dist_top}" + (" 等。" if len(area_counts) > 5 else "。") + "\n"
                    "玩法提示：不必按区块逐个点跑，在上方分布的任一区域开车沿路行驶、留意路边这类突发情形即可触发；面板导航点已放在触发区块较集中的位置。"
                )
                en_title = (rep.get("name_en") or "").strip() or "This encounter"
                en_desc = (
                    f"{en_title} is a widespread random encounter with no single fixed spawn point. "
                    f"Upstream trigger data (GTAVIMap / GTA6Help) lists {n_total} potential trigger zones across Leonida. "
                    "The panel waypoint points to a representative spot near the center of the known zones — drive around any of these areas and watch the roadside for this encounter."
                )
            else:
                # single lone GTA6Help point without official counterpart
                base_desc = upstream_notes[0] if upstream_notes else (
                    f"{canon_name}：随机事件，到这处区域开车沿路观察、留意路边对应情形即可触发；刷出位置可能在这附近浮动。"
                )
                en_desc = ""

            rep["name_zh"] = canon_name
            rep["desc_zh"] = base_desc
            rep["area_zh"] = area_of(rep["x"], rep["y"])
            rep["note"] = (f"已合并上游同类随机事件的 {n_total} 处触发区块，列表仅保留 1 条。" if n_total > 1 else "")
            rep["trig_zh"] = ""
            rep["_extra_desc_en"] = ("\n" if en_desc and upstream_notes else "") + (en_desc or "")
            kept.append(rep)
            merge_map[rep["id"]] = rep["id"]
            for h in helps:
                merge_map[h["id"]] = rep["id"]
                if h["id"] != rep["id"]:
                    merged_away += 1

    (DATA / "event_merge_map.json").write_text(json.dumps(merge_map, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"random events consolidated: {len(rand_items)} -> {len(kept)} (merged away {merged_away} zone duplicates)")
    return others + kept


def main():
    labels = labels_list()
    if (DATA / "gta6map_zh.json").exists():
        write_gta6map_events()
    ev, ev_stats = build_events(labels)
    mk = build_markers(labels)
    tasks = ev + mk
    hit = apply_zh_names(tasks)
    print("names_zh applied:", hit)
    tasks = consolidate_random_events(tasks, labels)
    # id 唯一性
    dup = [k for k, v in Counter(t["id"] for t in tasks).items() if v > 1]
    if dup:
        raise SystemExit(f"duplicate ids: {dup[:10]}")

    buckets = {"random": "随机事件", "egg": "彩蛋", "collectible": "收集品", "activity": "可玩活动"}
    bucket_of_group = {}
    for t in tasks:
        if t["group"] == "random-event":
            bucket_of_group[t["group"]] = "random"
        elif t["group"] == "easter-egg":
            bucket_of_group[t["group"]] = "egg"
        else:
            bucket_of_group[t["group"]] = "collectible" if t["group"] in COLLECT else "activity"

    gmap = {}
    for t in tasks:
        gmap.setdefault(t["group"], []).append(t)
    groups = []
    for slug in ("random-event", "easter-egg") + tuple(sorted(
            [g for g in gmap if g not in ("random-event", "easter-egg")],
            key=lambda s: (-len(gmap[s]), GROUP_ZH.get(s, s)))):
        groups.append({
            "slug": slug,
            "bucket": bucket_of_group[slug],
            "name_zh": GROUP_ZH.get(slug, slug),
            "total": len(gmap[slug]),
        })

    out = {
        "version": 2,
        "generated": "2026-12-24",
        "buckets": [{"slug": k, "name_zh": v} for k, v in buckets.items()],
        "groups": groups,
        "tasks": tasks,
    }
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    # 校验报告
    print("== 校验 ==")
    print("事件来源:", ev_stats)
    print("任务总数:", len(tasks), " 分组数:", len(groups))
    bc = Counter(bucket_of_group[t["group"]] for t in tasks)
    print("按桶:", dict(bc))
    gc = Counter(t["group"] for t in tasks)
    for b in buckets:
        print(f"[{buckets[b]}]", sum(1 for g in groups if g["bucket"] == b), "类",
              sum(n for g, n in gc.items() if bucket_of_group[g] == b), "点")
    total_ev = gc.get("random-event", 0) + gc.get("easter-egg", 0)
    print("随机事件", gc.get("random-event", 0), "彩蛋", gc.get("easter-egg", 0), "事件合计", total_ev)
    missing_zh = sum(1 for t in tasks if not t["name_zh"])
    print("无中文名:", missing_zh)
    print("无描述:", sum(1 for t in tasks if not t["desc_zh"]))


if __name__ == "__main__":
    main()
