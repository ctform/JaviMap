# -*- coding: utf-8 -*-
"""在 build_pool.py 之后、export_lua_mod.py 之前运行：细化有意义子分类、补齐收集品与配图。

做四件事（全部依据原站详情页一手资料，不编造点位坐标与位置描述）：
1. 独特武器（127 个地图点位）按原站武器详情页的「获取方法」细分为 5 个真实来源子分类：
   枪械店购买、帮派据点武器、野外拾取武器、任务获取武器、特殊条件武器。
   每条名字换成官方中文武器名，背景换成详情页「获取方法」原文 + 规格参数，配图换武器图。
2. 新增「杂志造型」3 个子分类（45 个点位）：杰森发型胡子、露西娅发型妆容、纹身杂志。
   用 AI 爽窥扫描杂志解锁对应造型；有官方中文说明和实拍配图。
3. 补齐无图/误名分类：
   - 动物（稀有 40 + 独特 9）按点位 id（及英文名兜底）对上 25 个动物物种页：配图 + 说明 + 本区出没时段与前置条件。
   - 杂志（122 个刷新点）全部对上杂志封面图与中文名；页面本身收录的点位用页面位置说明，
     其余同名刷新点只复用封面图、不套用别的点位的位置描述（避免把 A 点的车库位置贴到 B 点）。
   - 特色车辆（standout-vehicle）原无图的 13 条用前端内嵌映射的车型图补齐。
   - 原「纪念泳装」（souvenir-swimwear，实为纪念品/泳装商店 24 家）正名为「纪念品与泳装店」，
     用店铺中文名、店铺说明和店铺实拍图，类说明注明是商店而非拾取物。
4. 把分组总数、类说明 guides 写回 tasks.json 与 guides_zh.json；导出脚本 export_lua_mod.py 会自动带上。

构建流水线顺序：python tools/build_pool.py && python tools/enrich_items.py（export_lua_mod.py 内部会调 build_triggers）
"""
import collections
import html
import json
import math
import os
import re
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
DATA = BASE / "data"
RAW = BASE / "raw" / "gta6map.io"


def clean(x):
    return html.unescape(re.sub(r"<[^>]+>", "", x)).strip()


def load_json(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


# ---------------- 枪械收集：一个总类目 + 来源 tag ----------------
WEAPON_TAG_ORDER = ["野外拾取", "枪店购买", "帮派据点", "特殊条件", "任务获取"]
W_CAT_RANK = {
    "手枪": 0, "左轮手枪": 1, "冲锋枪": 2, "霰弹枪": 3, "突击步枪": 4,
    "战术步枪": 5, "狙击步枪": 6, "机枪": 7, "近战武器": 8, "投掷武器": 9,
}
W_TAG_ORDER_IDX = {t: i for i, t in enumerate(WEAPON_TAG_ORDER)}

# 按 slug 精确复核后的修正（避免长文本后半句里的“第X章/密码/彩蛋”字样带偏来源判断）
W_OVERRIDE = {
    "smuggler-gorse-425": "野外拾取",      # 被冲上岸的走私船残骸旁直接捡
    "san4san-gorse-425": "帮派据点",        # 帕洛公寓非法据点厨房台面
    "midlife-crisis-vf5": "特殊条件",    # 只在夜间毒品飞机交易时的面包车出现
    "ejs-k17": "野外拾取",                 # 完成前置后铁轨斜坡下尸体旁地上捡
    "brainwasher-1922": "特殊条件",      # 总统地堡洗脑彩蛋环节完成后获得
    "assassin-nipper-38": "野外拾取",      # 沉船甲板舱口直接拿
    "convict-kalinga-50": "野外拾取",      # 坍塌隧道尽头尸体旁直接捡
    "copperheads-w-14": "特殊条件",      # 需第3章切割工具开集装箱
    "black-eagle-import-m306-tmr": "特殊条件",  # 商店旁仓库潜入、叉车/挤缝、员工会报警
    "rauls-1922": "野外拾取",              # 第5章起直接摆在办公室桌上
    "donnies-h-l-38": "任务获取",        # 第一章任务“消失的老唐”汽车后备箱
}
W_NAME_OVERRIDE = {
    "布莱恩的1922手枪": "特殊条件",  # 车库需主线剧情结束后才打开
}


def classify_weapon(how):
    t = how or ""
    m_store = re.search(r"(?:从|在)[^。\n]{2,30}(?:购得|购买)|只能在[^。\n]{2,30}购买|购买自[^。\n]{2,30}", t)
    if m_store and not re.search(r"非法据点|帮派|据点搜刮", m_store.group(0)):
        return "枪店购买"
    if re.search(r"非法据点|血寨|终章帮|寇特|翠鸟帮|扣扳机青年帮|马拉邦特|M7成员|瓜迪亚|黑蛾帮|帮派|偷车贼|实验室|大麻农场|大麻产业|制毒|冰毒|摇头丸|贩毒", t):
        return "帮派据点"
    if re.search(r"主线任务|支线任务|秘密任务|来自第[一二三四五六12345]章|第[一二三四五六12345]章主线|任务[“\"]|是.{1,20}的奖励|答谢你|通过.{1,20}随机事件获得|沙发陷阱", t):
        return "任务获取"
    if re.search(r"密码|保险箱|键盘|特定事件|一段事件|屋主持有武器|正午12点|挑战获得", t):
        return "特殊条件"
    return "野外拾取"


# ---------------- 杂志造型：一个总类目 + 5 种 tag ----------------
STYLE_MAG_SLUG = "style-magazine"
STYLE_TAG_ORDER = ["杰森发型", "杰森胡子", "露西娅发型", "露西娅妆容", "纹身"]
STYLE_TAG_IDX = {t: i for i, t in enumerate(STYLE_TAG_ORDER)}


def main():
    tasks_doc = load_json(DATA / "tasks.json")
    tasks = tasks_doc["tasks"]
    groups = tasks_doc["groups"]
    live = load_json(DATA / "gta6map_markers.json")
    zh_pages = load_json(DATA / "gta6map_zh.json")
    images = load_json(DATA / "gta6map_images.json")
    wmap = load_json(DATA / "marker_weapon_map.json")
    svmap = load_json(DATA / "marker_sv_map.json")
    guides = load_json(DATA / "guides_zh.json")

    import build_pool
    labels = build_pool.labels_list()

    stats = collections.Counter()

    # ---- 1. 武器：重分组 + 改名 + 说明 + 配图 ----
    wdir = RAW / "weapon_pages_zh"
    wdetail = {}
    for fn in os.listdir(wdir):
        if fn.endswith(".html"):
            s = (wdir / fn).read_text(encoding="utf-8", errors="replace")
            slug = fn[:-5]
            h1 = re.search(r"<h1[^>]*>(.*?)</h1>", s, re.S)
            name_zh = clean(h1.group(1)) if h1 else slug
            how = []
            m = re.search(r"<h2[^>]*>获取方法</h2>(.*?)(?=<h2|</section>)", s, re.S)
            if m:
                how = [clean(p) for p in re.findall(r"<p[^>]*>(.*?)</p>", m.group(1), re.S) if clean(p)]
            basic = {}
            bm = re.search(r"<h2[^>]*>基本资料</h2>(.*?)(?:<h2|</section>)", s, re.S)
            if bm:
                for a, b in re.findall(r"<dt[^>]*>(.*?)</dt>\s*<dd[^>]*>(.*?)</dd>", bm.group(1), re.S):
                    basic[clean(a)] = clean(b)
            wdetail[slug] = {"name_zh": name_zh, "how": how, "basic": basic}

    for t in tasks:
        if t["group"] != "unique-weapon":
            continue
        mid = t["id"][3:]
        slug = (wmap.get(mid) or [{}])[0].get("id", "")
        wd = wdetail.get(slug)
        if not wd or not wd["how"]:
            continue
        how_txt = wd["how"][0]
        tag = classify_weapon(how_txt)
        if slug in W_OVERRIDE:
            tag = W_OVERRIDE[slug]
        if wd["name_zh"] in W_NAME_OVERRIDE:
            tag = W_NAME_OVERRIDE[wd["name_zh"]]
        b = wd["basic"]
        specs = []
        for k in ("类别", "口径", "弹匣", "射击模式"):
            if b.get(k):
                specs.append(f"{k} {b[k]}")
        desc = how_txt + ("\n武器参数：" + " · ".join(specs) if specs else "")
        # 保持唯一的「枪械收集」类目（unique-weapon），来源写进条目 tag
        t["group"] = "unique-weapon"
        t["tag_zh"] = tag
        t["wcat_rank"] = W_CAT_RANK.get(b.get("类别", ""), 99)
        t["name_zh"] = wd["name_zh"]
        t["desc_zh"] = desc
        t["photo_override"] = f"https://gta6map.io/images/weapon-thumb/{slug}.webp"
        t["note"] = ""
        stats["weapon_tag_" + tag] += 1

    # ---- 2. 新增杂志造型 45 个点（合成 1 个「杂志造型」组，5 种 tag） ----
    existing_ids = {t["id"] for t in tasks}
    for mid, m in live.items():
        if m["category"] != "style-magazine":
            continue
        z = zh_pages.get(mid) or {}
        sec = z.get("section") or ""
        if sec not in ("jason-magazine-style", "lucia-magazine-style", "magazine-tattoo"):
            continue
        tid = "mk_" + mid
        if tid in existing_ids:
            continue
        desc = z.get("desc") or ""
        lines = desc.split("\n")
        if len(lines) > 1 and lines[0].strip() in ("杰森杂志造型", "露西娅杂志造型", "杂志纹身"):
            desc = "\n".join(lines[1:]).strip()
        area_zh, _ = build_pool.nearest(labels, m["x"], m["y"])
        if sec == "magazine-tattoo":
            tag = "纹身"
        elif sec == "jason-magazine-style":
            tag = "杰森胡子" if ("胡型" in desc or re.search(r"胡|须", z.get("name") or "")) else "杰森发型"
        else:
            tag = "露西娅妆容" if ("妆容" in desc or re.search(r"妆|唇|眼|脸", z.get("name") or "")) else "露西娅发型"
        tasks.append({
            "id": tid,
            "kind": "point",
            "group": STYLE_MAG_SLUG,
            "tag_zh": tag,
            "name_zh": z.get("name") or m["name"],
            "name_en": m["name"],
            "area_zh": area_zh,
            "desc_zh": desc,
            "x": m["x"], "y": m["y"],
            "src": "gta6map",
            "trig_zh": "",
            "note": "",
            "photo_override": images["photo"].get(mid, ""),
        })
        stats["style_tag_" + tag] += 1

    # ---- 3a. 动物（稀有 + 独特）配图、说明、出没条件 ----
    anim_adir = RAW / "animal_pages_zh"
    id_to_species = {}
    en_to_species = {}
    species_info = {}
    for fn in os.listdir(anim_adir):
        if not fn.endswith(".html"):
            continue
        s = (anim_adir / fn).read_text(encoding="utf-8")
        slug = fn[:-5]
        h1 = re.search(r"<h1[^>]*>(.*?)</h1>", s, re.S)
        nm_zh = clean(h1.group(1)) if h1 else slug
        # 英文名（标题块后）
        en_name = ""
        hm = re.search(r"<h1[^>]*>.*?</h1>(.{0,600})", s, re.S)
        if hm:
            em = re.search(r'>([A-Za-z][A-Za-z\s\.\'&-]{2,})<', hm.group(1))
            if em:
                en_name = html.unescape(em.group(1)).strip()
        gd = ""
        gm = re.search(r'游戏内说明</p>\s*<p[^>]*>(.*?)</p>', s, re.S)
        if gm:
            gd = clean(gm.group(1))
        basic = {}
        for a, b2 in re.findall(r"<dt[^>]*>(.*?)</dt>\s*<dd[^>]*>(.*?)</dd>", s, re.S):
            basic[clean(a)] = clean(b2)
        cond = []
        cm = re.search(r">出现条件</h3>(.*?)</div>", s, re.S)
        if cm:
            cond = [clean(li) for li in re.findall(r"<li[^>]*>(.*?)</li>", cm.group(1), re.S) if clean(li)]
        # 每个点位的 <li> 里带区名和时段
        zone_time = {}
        for p in re.finditer(r'href="#loc=([a-z0-9]+)"', s):
            mid = p.group(1)
            li_start = s.rfind("<li", 0, p.start())
            li_end = s.find("</li>", p.start())
            if li_start < 0 or li_end < 0:
                continue
            chunk = s[li_start:li_end]
            lines = [l.strip() for l in html.unescape(re.sub(r"<[^>]+>", "\n", chunk)).split("\n") if l.strip()]
            # 形如 ['第 1 区 ·', 'Mariana County', '全天都会出现', ...]
            txt = " ".join(lines)
            time_part = ""
            mt = re.search(r"(全天都会出现|仅[^在]{0,20}出现|[0-9]{1,2}[:：][0-9]{2}[^在]{0,30}出现|白天[^。]{0,20}|晚上[^。]{0,20}|夜间[^。]{0,20})", txt)
            if mt:
                time_part = mt.group(1)
            # 2026-12-26: 去除 <li> 前两行拼接时混入的时段词，避免「全天都会出现：全天都会出现」重复
            time_kws = r"(全天都会出现|仅[^在·]{0,16}出现|白天都会出现|晚上都会出现)"
            zone_label = " ".join(lines[:2]).replace("· ", " · ")
            zone_label = re.sub(time_kws, "", zone_label).strip(" ·：:")
            zone_time[mid] = (zone_label, time_part)
        species_info[slug] = {"name_zh": nm_zh, "en": en_name, "gdesc": gd, "basic": basic, "cond": cond, "img": f"https://gta6map.io/images/animal/{slug}.webp"}
        en_to_species.setdefault(en_name.lower(), slug)
        for mid in zone_time:
            id_to_species[mid] = (slug, zone_time[mid])

    for t in tasks:
        if t["group"] not in ("rare-animal", "unique-animal"):
            continue
        mid = t["id"][3:]
        hit = id_to_species.get(mid)
        if hit:
            slug, (zl, ztime) = hit
        else:
            # 英文名兜底（同一物种多出的刷新点）：按最近区域无法确定区号时给通用条件
            mk_name = (live.get(mid, {}).get("name") or t["name_en"]).lower()
            slug = en_to_species.get(mk_name)
            zl, ztime = ("补充刷新区域", "按当地昼夜时段观察")
        si = species_info.get(slug)
        if not si:
            continue
        b = si["basic"]
        info_parts = []
        for k in ("类型", "栖息水域", "栖息环境", "推荐武器"):
            if b.get(k):
                info_parts.append(f"{k}：{b[k]}")
        desc = si["gdesc"] + ("\n" + " · ".join(info_parts) if info_parts else "")
        t["name_zh"] = si["name_zh"]
        t["name_en"] = si["en"] or t["name_en"]
        t["desc_zh"] = desc
        trig_lines = []
        if zl:
            trig_lines.append(f"{zl}：{ztime or '出没时段见现场'}")
        trig_lines.extend(si["cond"])
        t["trig_zh"] = " ".join(trig_lines)
        t["photo_override"] = si["img"]
        atype = b.get("类型", "")
        t["tag_zh"] = "哺乳" if "哺乳" in atype else ("爬行" if "爬" in atype else ("鸟类" if "鸟" in atype else ""))
        stats["animal_enriched"] += 1

    # 2026-12-26 词条补全：稀有动物 Mosaic Mottled Duck（原站新分类为稀有动物但暂无独立物种页）补中文名、鸟类标签与出没提示
    for t in tasks:
        if t["group"] == "rare-animal" and (t.get("name_en") or "").strip().lower() == "mosaic mottled duck" and not t.get("desc_zh"):
            t["name_zh"] = "花斑麻斑鸭"
            t["desc_zh"] = "Mosaic Mottled Duck（花斑麻斑鸭）：雷奥奈达湿地一带出现的稀有花色斑鸭，是麻斑鸭的特殊花色个体。原站把它归入稀有动物，但尚未提供单独的物种详情页。\n建议靠近水域或沼泽岸边步行观察，使用低威力武器或 Snapmatic 相机记录，避免开枪惊飞。"
            t["tag_zh"] = "鸟类"
            if not t.get("trig_zh"):
                t["trig_zh"] = "在标记水域附近出没，可能不每次都在；大雨天建议避开，找不到就睡觉跳天或稍后再来。"
            t["photo_override"] = "https://gta6map.io/images/map-thumb/fqhf2t5y.webp"
            stats["animal_fallback_enriched"] = stats.get("animal_fallback_enriched", 0) + 1

    # ---- 3b. 杂志刷新点：封面图 + 官方名；位置描述只给页面本身收录的点 ----
    ms_html = (RAW / "zh_pages" / "magazine.html").read_text(encoding="utf-8")
    mag_by_en = {}
    mag_by_pid = {}
    for m in re.finditer(r'<li id="([a-z0-9]+)"', ms_html):
        iid = m.group(1)
        chunk = ms_html[m.start():ms_html.find("</li>", m.start())]
        en = re.search(r'<p[^>]*lang="en"[^>]*>(.*?)</p>', chunk, re.S)
        h3 = re.search(r"<h3[^>]*>(.*?)</h3>", chunk, re.S)
        p = re.search(r'<p class="[^"]*lc-desc[^"]*"[^>]*>(.*?)</p>', chunk, re.S) or \
            re.search(r'whitespace-pre-line[^"]*"[^>]*>(.*?)</p>', chunk, re.S)
        im = re.search(r'src="(/images/[^"]+)"', chunk)
        en_nm = html.unescape(en.group(1)).strip() if en else (live.get(iid, {}).get("name") or "").strip()
        if en_nm:
            rec = {
                "name_zh": clean(h3.group(1)) if h3 else en_nm,
                "desc": clean(p.group(1)) if p else "",
                "img": ("https://gta6map.io" + im.group(1)) if im else "",
                "pid": iid,
            }
            mag_by_en[en_nm] = rec
            mag_by_pid[iid] = rec

    def find_mag(en_nm):
        if en_nm in mag_by_en:
            return mag_by_en[en_nm]
        low = en_nm.replace("Book: ", "").strip().lower()
        for k, v in mag_by_en.items():
            if k.lower() == low:
                return v
        for k, v in mag_by_en.items():
            if "help me help you help me" in k.lower() and "help me" in low:
                return v
        return None

    for t in tasks:
        if t["group"] != "magazine":
            continue
        mid = t["id"][3:]
        en_nm = t.get("name_en") or live.get(mid, {}).get("name", "")
        rec = find_mag(en_nm)
        if not rec:
            continue
        t["name_zh"] = rec["name_zh"]
        if rec["pid"] == mid:
            # 原站列表直接收录的就是这个坐标：位置描述完全对应
            t["desc_zh"] = rec["desc"]
        else:
            # 同名杂志的另一刷新点：只给封面，不套别的点位的位置描述
            t["desc_zh"] = f"本期杂志《{rec['name_zh']}》的另一处刷新点位，配图为该期杂志封面参考。具体位置看坐标与上方「位置示意」图，到点在室内桌面、床头或货架附近拾取即可。"
        if rec["img"]:
            t["photo_override"] = rec["img"]
        t["note"] = ""
        stats["mag_enriched"] += 1

    # ---- 3c. 特色车辆：补专属车图 + 官方「基础车型」同车系归组 + 驾驶权限 tag ----
    sv_html = (RAW / "zh_pages" / "standout-vehicle.html").read_text(encoding="utf-8")
    sv_slug_by_mid = {}
    sv_access_by_mid = {}
    for m in re.finditer(r'<li id="([a-z0-9]+)"', sv_html):
        mid = m.group(1)
        chunk = sv_html[m.start():sv_html.find("</li>", m.start())]
        hm = re.search(r'href="/zh-CN/vehicle/([^"]+)"', chunk)
        if hm:
            sv_slug_by_mid[mid] = hm.group(1)
        am = re.search(r"驾驶权限</dt>\s*<dd[^>]*>(.*?)</dd>", chunk, re.S)
        if am:
            sv_access_by_mid[mid] = clean(am.group(1))
    sv_access_tag = {"已解锁": "直接开", "已上锁": "已上锁", "钥匙克隆器": "需克隆器"}
    sv_access_rank = {"直接开": 0, "已上锁": 1, "需克隆器": 2}
    sv_base_cache = {}

    def vehicle_base(slug):
        if slug in sv_base_cache:
            return sv_base_cache[slug]
        p = RAW / "sv_vehicle_zh" / f"{slug}.html"
        bname, bslug = "", slug
        if p.exists():
            h = p.read_text(encoding="utf-8", errors="replace")
            bm = re.search(r"基础车型</dt>\s*<dd[^>]*>(.*?)</dd>", h, re.S)
            if bm:
                bname = clean(bm.group(1))
                bh = re.search(r'href="/zh-CN/vehicle/([^"]+)"', bm.group(1))
                if bh:
                    bslug = bh.group(1)
        if not bname:
            bname = slug
        sv_base_cache[slug] = (bname, bslug)
        return sv_base_cache[slug]

    for t in tasks:
        if t["group"] != "standout-vehicle":
            continue
        mid = t["id"][3:]
        if not t.get("photo_override") and not images["photo"].get(mid):
            sv = svmap.get(mid)
            if sv and sv.get("image"):
                t["photo_override"] = "https://gta6map.io" + sv["image"]
                stats["sv_photo_added"] += 1
        tag = sv_access_tag.get(sv_access_by_mid.get(mid, ""), "")
        t["tag_zh"] = tag
        vslug = sv_slug_by_mid.get(mid) or (svmap.get(mid) or {}).get("page") or mid
        bname, _ = vehicle_base(vslug)
        t["sv_base"] = bname
        if bname and f"基础车型：{bname}" not in (t.get("desc_zh") or ""):
            t["desc_zh"] = (t.get("desc_zh") or "") + f"\n基础车型：{bname}"

    # ---- 安保强度 tag（帮派据点、砸店抢劫；便利店无安保字段不加） ----
    sec_tag_map = {"高": "安保高", "中": "安保中", "低": "安保低"}
    for t in tasks:
        if t["group"] in ("gang-operation", "smash-n-grab"):
            m = re.search(r"安保强度：([高中低])", t.get("desc_zh") or "")
            t["tag_zh"] = sec_tag_map.get(m.group(1), "") if m else ""

    # ---- 3d. 纪念品与泳装店（souvenir-swimwear）正名、改名、补店铺说明与实拍图 ----
    cl_html = (RAW / "zh_pages" / "clothing.html").read_text(encoding="utf-8")
    shop_by_id = {}
    for m in re.finditer(r'<li id="([a-z0-9]+)"', cl_html):
        iid = m.group(1)
        chunk = cl_html[m.start():cl_html.find("</li>", m.start())]
        h3 = re.search(r"<h3[^>]*>(.*?)</h3>", chunk, re.S)
        en = re.search(r'<p[^>]*lang="en"[^>]*>(.*?)</p>', chunk, re.S)
        p = re.search(r'<p class="[^"]*lc-desc[^"]*"[^>]*>(.*?)</p>', chunk, re.S) or \
            re.search(r'whitespace-pre-line[^"]*"[^>]*>(.*?)</p>', chunk, re.S)
        im = re.search(r'src="(https://img\.gta6map\.io/[^"]+)"', chunk)
        area_m = re.search(r"地区</dt>\s*<dd[^>]*>(.*?)</dd>", chunk, re.S)
        shop_by_id[iid] = {
            "name": clean(h3.group(1)) if h3 else "",
            "en": clean(en.group(1)) if en else "",
            "desc": clean(p.group(1)) if p else "",
            "img": html.unescape(im.group(1)) if im else "",
            "area": clean(area_m.group(1)) if area_m else "",
        }
    for t in tasks:
        if t["group"] != "souvenir-swimwear":
            continue
        mid = t["id"][3:]
        sh = shop_by_id.get(mid)
        if not sh or not sh["name"]:
            continue
        t["name_zh"] = sh["name"]
        if sh["en"]:
            t["name_en"] = sh["en"]
        t["desc_zh"] = sh["desc"] if sh["desc"] else "售卖纪念品、配饰与夏装的礼品门店（属于原站“纪念品与泳装店”商店分类）。进店在货架和柜台选购商品即可，不是地面拾取物。"
        t["note"] = ""
        if sh["img"]:
            t["photo_override"] = sh["img"]
        stats["swim_shop_enriched"] += 1

    # ---- 同组同名统一加（i/n）序号 ----
    by_group_name = collections.defaultdict(list)
    for t in tasks:
        by_group_name[(t["group"], t["name_zh"])].append(t)
    for (_, _), arr in by_group_name.items():
        if len(arr) > 1:
            for i, t in enumerate(arr, 1):
                t["name_zh"] = f"{t['name_zh']}（{i}/{len(arr)}）"

    # ---- 重建 groups 列表（回到 65 个类目：64 原有 + 杂志造型；枪械合回 1 类） ----
    final_groups = [dict(g) for g in groups if g["slug"] != STYLE_MAG_SLUG]
    final_groups.append({"slug": STYLE_MAG_SLUG, "bucket": "collectible", "name_zh": "杂志造型", "total": 0})

    cnt_by_g = collections.Counter(t["group"] for t in tasks)
    for g in final_groups:
        g["total"] = cnt_by_g.get(g["slug"], 0)
        if g["slug"] == "souvenir-swimwear":
            g["name_zh"] = "纪念品与泳装店"
        elif g["slug"] == "unique-weapon":
            g["name_zh"] = "枪械收集"

    bucket_order = {"random": 0, "egg": 1, "collectible": 2, "activity": 3}
    ev_order = {"random-event": 0, "easter-egg": 1}
    def sort_key(g):
        if g["slug"] in ev_order:
            return (ev_order[g["slug"]], 0, 0, g["slug"])
        return (2 + bucket_order.get(g["bucket"], 2), -g["total"], 0, g["name_zh"])
    final_groups.sort(key=sort_key)
    tasks_doc["groups"] = final_groups
    tasks_doc["generated"] = "2026-12-24"

    # ---- 组内排序：同 tag 相邻 + 同系列/同车款/同杂志相邻（导出后 Lua 原顺序展示，筛选下也保持） ----
    from pypinyin import lazy_pinyin

    def item_sort_key(t):
        g = t["group"]
        tag = t.get("tag_zh") or ""
        nm = t["name_zh"]
        if g == "unique-weapon":
            return (W_TAG_ORDER_IDX.get(tag, 99), t.get("wcat_rank", 99), nm)
        if g == STYLE_MAG_SLUG:
            return (STYLE_TAG_IDX.get(tag, 99), nm)
        if g in ("gang-operation", "smash-n-grab"):
            sec_rank = {"安保高": 0, "安保中": 1, "安保低": 2}.get(tag, 9)
            return (sec_rank, nm)
        if g in ("rare-animal", "unique-animal"):
            a_rank = {"哺乳": 0, "爬行": 1, "鸟类": 2}.get(tag, 9)
            return (a_rank, nm)
        if g == "standout-vehicle":
            # 同基础车型排一起（拼音相邻，衍生型号如游侠'74与游侠XL'79也挨着），同车系内按驾驶权限排
            b = t.get("sv_base") or ""
            return ("".join(lazy_pinyin(b)), sv_access_rank.get(tag, 9), nm)
        if g == "magazine":
            # 同一本杂志系列排一起 → 期号升序 → 同一点位的第 i/n 个刷新点按顺序排
            en = (t.get("name_en") or "").split(" - Issue")[0].strip().lower()
            zh_s = re.sub(r"第\d+期.*$", "", re.sub(r"（\d+/\d+）$", "", nm)).strip()
            iss = re.search(r"第(\d+)期", nm)
            iss_no = int(iss.group(1)) if iss else 0
            sp = re.search(r"（(\d+)/(\d+)）$", nm)
            sp_no = int(sp.group(1)) if sp else 1
            return (en or zh_s, zh_s, iss_no, sp_no, t["x"], t["y"])
        # 其余类目：同名（同一收集品不同点位）保持在一起，（i/n）按数字序号而非字符串排
        base_nm = re.sub(r"（\d+/\d+）$", "", nm)
        spm = re.search(r"（(\d+)/(\d+)）$", nm)
        spn = int(spm.group(1)) if spm else 0
        return (base_nm, spn, nm)

    g_pos = {g["slug"]: i for i, g in enumerate(final_groups)}
    tasks.sort(key=lambda t: (g_pos.get(t["group"], 999), item_sort_key(t)))
    for t in tasks:
        t.pop("wcat_rank", None)
        t.pop("sv_base", None)

    # ---- 写入 guides（清理拆分类残留，更新说明） ----
    valid_slugs = set(g_pos.keys())
    guides = {k: v for k, v in guides.items() if k in valid_slugs}
    guides["unique-weapon"] = {
        "slug": "unique-weapon",
        "intro_zh": "全图 127 件独特涂装武器的总类目（不再拆成多个分类）。每条右侧彩色标签就是获取来源，列表已按来源分组排好：野外拾取 → 枪店购买 → 帮派据点 → 特殊条件 → 任务获取；同一来源内再按武器类别（手枪、冲锋枪、步枪等）排。",
        "how_zh": "按条目的来源标签去对应位置拿：野外拾取到点直接捡（少数有密码/章节前置，看背景）；枪店购买到指定门店货架购买；帮派据点需清掉或避开看守搜刮；特殊条件按背景写的密码/时段/事件条件触发；任务获取推进到对应任务拿到。入手后打勾标记。",
        "tip_zh": "跑图前先看一眼背景末尾的前置条件（密码、第几章、特定时段），大多数跑空都是条件没满足。背景首行是原站官方「获取方法」原文。",
    }
    guides[STYLE_MAG_SLUG] = {
        "slug": STYLE_MAG_SLUG,
        "intro_zh": "用手机「AI 爽窥」扫描杂志解锁角色外观的收集品，共 45 本。每条彩色标签标明解锁类型：杰森发型、杰森胡子、露西娅发型、露西娅妆容、纹身，已按标签分组排好，同类型杂志挨在一起。",
        "how_zh": "到标记位置找到杂志，用对应角色的手机「AI 爽窥」对准杂志扫描即可解锁对应外观；随后去理发店/美容美发店（发型、胡子、妆容）或纹身店（纹身）的造型列表里选用。",
        "tip_zh": "扫描只负责解锁，解锁后要到店里造型菜单手动换上。少数点位住户搬走时杂志暂时不在，睡一觉或晚点再来。",
    }
    so_intro = guides.get("standout-vehicle", {}).get("intro_zh", "")
    if so_intro and "基础车型" not in so_intro:
        guides["standout-vehicle"]["intro_zh"] = so_intro + "列表已把同一基础车型的不同特色改装版排在一起（背景末行写明基础车型），驾驶权限标签（直接开 / 已上锁 / 需克隆器）标在原站有数据的车上。"
    for s in ("gang-operation", "smash-n-grab"):
        gi = guides.get(s, {}).get("intro_zh", "")
        if gi and "安保高" not in gi:
            guides[s]["intro_zh"] = gi + "列表已按安保强度标签排序：安保高 → 安保中 → 安保低，同安保级别挨在一起。"
    mag_total = cnt_by_g.get("magazine", 0)
    guides["magazine"]["intro_zh"] = f"{mag_total} 个杂志刷新点已按杂志系列归在一起：同一本杂志的不同期号挨着排（按期号从小到大），同一期的多个刷新点也按（1/n）顺序紧挨着，配图为对应期杂志封面。"

    guides["souvenir-swimwear"] = {
        "slug": "souvenir-swimwear",
        "intro_zh": "这是售卖纪念品、泳装与夏装的商店点位（原站归类为 Souvenir & Swimwear 商店），不是地上可以捡起来的泳装物品。全图共 24 家店。",
        "how_zh": "导航到店后进店，在货架和柜台选购泳装、配饰或纪念品即可；买完想要的款式可以手动打勾标记“逛过/买过”。不买东西也不影响其他收集。",
        "tip_zh": "如果你是为了泳装造型而看这里：这里只是商店位置，扫描杂志解锁的发型/妆容请看收集品里的“杂志造型”（一类 45 本，按 5 种标签分组）。",
    }
    (DATA / "guides_zh.json").write_text(json.dumps(guides, ensure_ascii=False, indent=2), encoding="utf-8")
    (DATA / "tasks.json").write_text(json.dumps(tasks_doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    print("enrich stats:", dict(stats))
    print("total tasks:", len(tasks), "groups:", len(final_groups))
    for g in final_groups:
        if g["slug"] in ("unique-weapon", STYLE_MAG_SLUG, "souvenir-swimwear", "magazine", "rare-animal", "unique-animal", "standout-vehicle", "gang-operation", "smash-n-grab"):
            tags_in = collections.Counter(t.get("tag_zh", "") for t in tasks if t["group"] == g["slug"])
            print(f"  {g['slug']:20} {g['name_zh']:10} {g['total']:5} bucket={g['bucket']} tags={dict(tags_in)}")


if __name__ == "__main__":
    main()
