# -*- coding: utf-8 -*-
"""兰迪心愿单补丁（v0.7.2）：补全 17 辆心愿车（含古罗帝义塔力 RSX 等 6 辆漏掉的刷街车型）+ 修正 Thrax 刷新说明。

原因（jav 实玩反馈）：
  原站页面标题写“17 Cars”，但列表只挂了 13 张卡片：8 辆固定车位 + Thrax + 2 辆碰巧有卡点的刷街车（吉伯力、扼喉）
  + 2 辆不在 17 辆内的任务车（玛佐路索开场、曼巴 GT '64）。其余 6 辆刷街心愿车（含古罗帝）没卡片就被漏了。
  特卢菲特拉克斯（Thrax）只在「交齐其他心愿车 → 兰迪来电」的专属任务期间才在道尔顿岛刷出，平时去不刷。
  官方完整清单见 gta6map.io/zh-CN/location/randy-wish-list 「关于兰迪的心愿单」正文。

本脚本在 export_lua_mod.py 最后阶段调用（enrich_items 与 build_triggers 之后、zh_localize 之前），
直接重写 vehicle-request-randy 组的条目与类说明，保证幂等，且保留原有条目 id（兼容老玩家 progress.json）。
"""
import json
import math
import re
from collections import defaultdict
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
DATA = BASE / "data"

# 6 辆新增刷街车型：英文、中文、详情页中英文说明与官方出没点（坐标+附近中文城区）
# 坐标均来自 gta6map.io 官方 spawn 数据（chunk 2hj-20fpynj63.js，经 HTML #loc 序号核对区域）
SPAWN_MODELS = [
    {
        "id": "randy_itali_rsx",
        "name_zh": "古罗帝义塔力RSX",
        "name_en": "Grotti Itali RSX",
        "tag": "刷街车型",
        "photo": "https://gta6map.io/images/vehicle/itali-rsx.webp",
        "fallback_img": "https://gta6map.io/images/map-thumb/randy_itali_rsx.webp",
        "points": [
            ("傍湾区", -545, 1446), ("市中心", -38, 50), ("海星岛", 929, 632),
            ("华盛顿海滩", 2018, 1440), ("加泰罗尼亚岛", 347, 1258), ("卡萨诺瓦岛", 850, 1284),
        ],
        "default_pt": 2,  # 海星岛
        "extra_tip_zh": "这车是超跑，多在豪宅区路边/车库门口出没。优先在海星岛、傍湾区、加泰罗尼亚岛一带开车兜几圈；没有就存档重读（SL）或开车离开几个街区再回来。",
    },
    {
        "id": "randy_toros",
        "name_zh": "佩嘉西奔牛",
        "name_en": "Pegassi Toros",
        "tag": "刷街车型",
        "photo": "https://gta6map.io/images/vehicle/toros.webp",
        "points": [
            ("海龟湖", -6980, 637), ("海星岛①", 639, 341), ("海星岛②", 959, 622),
            ("卡萨诺瓦岛", 838, 1283), ("外海礁岛", 1437, -7107), ("大洋海滩①", 1816, -342), ("大洋海滩②", 1851, 743),
        ],
        "default_pt": 5,
        "extra_tip_zh": "除了街头出没，大洋海滩的展厅（日出优质汽车）也可能轮换展出奔牛；海星岛和大洋海滩两处密集点优先逛。",
    },
    {
        "id": "randy_dubsta",
        "name_zh": "贝飞特迪布达",
        "name_en": "Benefactor Dubsta",
        "tag": "刷街车型",
        "photo": "https://gta6map.io/images/vehicle/dubsta.webp",
        "points": [
            ("湾畔镇", -597, 1463), ("市中心", -645, 496), ("特科斯塔", -838, -1031), ("小古巴", -1155, -198),
            ("海星岛①", 941, 628), ("大洋海滩", 1931, 1166), ("卡萨诺瓦岛", 820, 1388), ("威斯普奇岛", 451, 1433),
            ("国际机场", -1552, -609), ("兰托礁岛", -2335, -5916), ("晚宁沙地", -5, 3695),
        ],
        "default_pt": 4,
        "extra_tip_zh": "SUV 类车型，出没点很多，海星岛一带就有多处；随机车型，不保证停在某一点，没见就在相邻街区多转一圈。",
    },
    {
        "id": "randy_growler",
        "name_zh": "菲斯特嚎叫者",
        "name_en": "Pfister Growler",
        "tag": "刷街车型",
        "photo": "https://gta6map.io/images/vehicle/growler.webp",
        "points": [
            ("傍湾区", -493, 1370), ("南区", -1651, -1743), ("市中心", -36, 31), ("沃克斯曼岛", 111, 324),
        ],
        "default_pt": 1,
        "extra_tip_zh": "只有 4 处出没范围，另外日出优质汽车展厅（兰迪女妖点位）也常轮换展出嚎叫者；逛一圈最多跑 4 个点就能试完。",
    },
    {
        "id": "randy_baller_st_d",
        "name_zh": "悠游行者ST-D",
        "name_en": "Gallivanter Baller ST-D",
        "tag": "刷街车型",
        "photo": "https://gta6map.io/images/vehicle/baller-st-d.webp",
        "points": [
            ("南区①", -1610, -2369), ("南区②", -1564, -2271), ("加泰罗尼亚礁岛", -316, -2618),
            ("海星岛①", 592, 446), ("海星岛②", 603, 394), ("威斯普奇岛", 592, 1054), ("卡萨诺瓦岛", 732, 1359),
        ],
        "default_pt": 3,
        "extra_tip_zh": "SUV，出没点较集中：南区两处、海星岛两处挨得很近，先把这两个街区各绕一圈效率最高。",
    },
    {
        "id": "randy_windsor_drop",
        "name_zh": "白金汉温莎敞篷版",
        "name_en": "Buckingham Windsor Drop",
        "tag": "刷街车型",
        "photo": "https://gta6map.io/images/vehicle/windsor-drop.webp",
        "points": [
            ("傍湾区", -527, 1471), ("孔雀湾", -1109, -1685), ("市中心", -20, 23), ("海星岛①", 594, 427),
            ("海星岛②", 975, 606), ("威斯普奇岛", 450, 1391), ("卡萨诺瓦岛", 764, 1267), ("南风镇", -6299, -6480),
            ("塔拉罗科①", -1926, 6957), ("塔拉罗科②", -1971, 7037),
        ],
        "default_pt": 3,
        "extra_tip_zh": "敞篷轿车，海星岛和塔拉罗科湖一带常有同款出没（部分心愿单车位没轮换上时也会停温莎敞篷版，属正常现象）。",
    },
]

STREET_DESC = "这辆 {nm} 是兰迪 17 辆出口心愿单里「8 辆任选刷街车型」之一（任意一辆交过去都算这辆的指标，不用纠结固定点）。第 3 章完成「克隆钥匙，大赚一笔」开启心愿单、且接到兰迪找这辆车的电话后，街上的目标车才会刷出来。"
STREET_HOW = "需要钥匙克隆器，多数带警报和追踪器。刷街车不保证停在某一点，到了导航点没见车的话，把周边几个街区开车转一圈，或存档后重新读档刷新。交到巴尔塞罗的 Leonida Auto World 展厅卖给兰迪。"
STREET_HOW_EN = "Requires a Key Cloner; most have alarms and trackers. Street spawns are not guaranteed at one exact spot — circle the neighboring blocks or save and reload if none appears. Deliver it to Randy's Leonida Auto World showroom in Balsero."

# Hardcoded fixed-spot classification for existing 13 cards
EXISTING_TAGS = {
    "mk_yqsrexck": "固定车位",  # Vitello
    "mk_xen1zxjb": "固定车位",  # Infernus
    "mk_ztmt87bh": "固定车位",  # Tempesta
    "mk_gdyeg1mf": "固定车位",  # Banshee
    "mk_r4t46e0v": "固定车位",  # Hellfire
    "mk_gfdz46wm": "固定车位",  # Furia
    "mk_j4pg34gy": "刷街车型",  # Jubilee (in 17 list, one of 8 any-car)
    "mk_yrkh1z2r": "刷街车型",  # Jugular (in 17 list, one of 8 any-car)
    "mk_q8ggkdbb": "任务专属",  # Thrax
    "mk_btz2cfjv": "任务关联",  # Zorrusso opening
    "mk_drwcfd7e": "任务关联",  # Mamba mission
}

RANK = {"固定车位": 0, "刷街车型": 1, "任务专属": 2, "任务关联": 3}

TAG_EN_ADD = {"固定车位": "Fixed Spot", "刷街车型": "Street Spawn", "任务专属": "Mission Car", "任务关联": "Bonus / Side Car"}


def main():
    tasks_doc = json.loads((DATA / "tasks.json").read_text(encoding="utf-8"))
    guides_p = DATA / "guides_zh.json"
    guides = json.loads(guides_p.read_text(encoding="utf-8"))

    existing = [t for t in tasks_doc["tasks"] if t["group"] == "vehicle-request-randy"]
    by_id = {t["id"]: t for t in existing}
    by_id_lower = {t["id"].lower(): t for t in existing}
    non_randy = [t for t in tasks_doc["tasks"] if t["group"] != "vehicle-request-randy"]

    out = []

    # A) Fixed spot wishlist cars first (keep existing IDs and descriptions)
    fixed_order = ["mk_xen1zxjb", "mk_yqsrexck", "mk_ztmt87bh", "mk_gdyeg1mf", "mk_r4t46e0v", "mk_gfdz46wm", "mk_xen1zxjb"]
    # Stable order by name of the 8 fixed ones
    fixed_ids = ["mk_yqsrexck", "mk_xen1zxjb", "mk_ztmt87bh", "mk_gdyeg1mf", "mk_r4t46e0v", "mk_gfdz46wm", "mk_k14cmdg8", "mk_a3hxq38g"]
    for tid in fixed_ids:
        t = by_id.get(tid)
        if t:
            t["tag_zh"] = "固定车位"
            t["trig_zh"] = "第 3 章完成「克隆钥匙，大赚一笔」开启心愿单；要先接到兰迪找这辆车的电话，车位上的目标车才会出现（没到触发阶段时会停别的车）。"
            t["desc_zh"] = (t.get("desc_zh") or "") + "\n属于兰迪 17 辆出口心愿单的固定车位车（8 辆固定车位之一）。"
            t["note"] = "心愿单 17 辆之一（固定车位）"
            out.append(t)

    # B) 8 street spawn models (Jugular, Jubilee + 6 newly added) sorted by name
    jug = by_id.get("mk_yrkh1z2r")
    jub = by_id.get("mk_j4pg34gy")
    street = []
    if jug:
        jug["tag_zh"] = "刷街车型"
        jug["trig_zh"] = "第 3 章心愿单开启后，交给他前两辆车并和他说话（他会提到贝尔镇有人炫耀高档车）才触发；需在接到电话后才会刷。"
        jug["note"] = "心愿单 17 辆之一（刷街任选车；贝尔镇这个点常刷但不保证每次在）"
        jug["desc_zh"] = (jug.get("desc_zh") or "") + "\n属于 8 辆任选刷街车型之一，此坐标为较常见的固定出现点；不保证每次都在，可换周边街区多兜一圈或存档重读。"
        street.append(jug)
    if jub:
        jub["tag_zh"] = "刷街车型"
        jub["trig_zh"] = "第 3 章开启心愿单并接到兰迪要这辆车的电话后才会出现。"
        jub["note"] = "心愿单 17 辆之一（刷街任选车；此位置不保证每次刷新）"
        street.append(jub)

    for m in SPAWN_MODELS:
        # Representative point (x,y)
        _, rx, ry = m["points"][m["default_pt"]]
        # Build per-area coordinates block (keep under ~350 chars)
        coord_parts = [f"{a}（{x},{y}）" for a, x, y in m["points"]]
        coords_txt = "、".join(coord_parts)
        desc = (
            STREET_DESC.format(nm=m["name_zh"])
            + f"\n官方标注的出没位置（共 {len(m['points'])} 处，坐标已列出便于对照）：{coords_txt}。"
            + f"\n{m['extra_tip_zh']}"
        )
        desc_en = (
            f"{m['name_en']} is one of the 8 street-spawn models on Randy's 17-car wish list (any one you find and deliver counts). "
            f"Unlocks in Chapter 3 after 'Clonin' Keys, Makin' Gs' once Randy calls for this model. "
            f"Street spawns are not guaranteed at a fixed spot; official spawn areas include: "
            + ", ".join(f"{a} ({x},{y})" for a, x, y in m["points"][:8])
            + f". Panel waypoint points to a recommended area ({m['points'][m['default_pt']][0]}). Circle nearby blocks or save/reload if absent."
        )
        street.append({
            "id": m["id"],
            "kind": "point",
            "group": "vehicle-request-randy",
            "tag_zh": m["tag"],
            "name_zh": m["name_zh"],
            "name_en": m["name_en"],
            "area_zh": m["points"][m["default_pt"]][0],
            "desc_zh": desc,
            "_extra_desc_en": "\n" + desc_en,
            "x": rx,
            "y": ry,
            "src": "manual",
            "trig_zh": "第 3 章心愿单开启后，先接到兰迪找这辆车的电话才会在对应区域出现。",
            "note": f"心愿单 17 辆之一（刷街车型；导航点指向推荐出没区「{m['points'][m['default_pt']][0]}」）",
            "photo_override": m["photo"],
        })
    street.sort(key=lambda t: t["name_zh"])
    out.extend(street)

    # C) Thrax mission car (enhanced with GamesRadar / PowerPyx / GTAVIMap cross-verified details)
    tx = by_id.get("mk_q8ggkdbb")
    if tx:
        tx["tag_zh"] = "任务专属"
        tx["name_zh"] = "特卢菲特拉克斯"
        tx["desc_zh"] = (
            "心愿单最后一辆要的是普通版特卢菲特拉克斯（Truffade Thrax）。道尔顿岛这个坐标平时去必空跑——"
            "它不是固定车位，只在专属任务「特拉克斯豪宅（Mansion Thrax）」期间才在道尔顿岛会所（Dalton Island Club）院子里生成。\n"
            "完整开启链：第 3 章「克隆钥匙」开启心愿单 → 第 4 章推进主线到「拍/射（Photo/Shoot）」后兰迪开始点名要曼巴和 Thrax → "
            "交齐心愿单其余车，并完成曼巴支线「冲啊曼巴！（Dale Mamba，一般交够约 5 辆车后兰迪来电提及）」→ 过约 1 个游戏日，兰迪主动打电话开启特拉克斯任务。\n"
            "拿车路线：搭沃克斯曼岛渡轮（或快艇/直升机）上道尔顿岛 → 进 Dalton Island Club 到「SPA SPLENDIDO 水疗馆」拱门院子旁停车场左侧 → 先敲晕那名黑衣保安避免引来警察 → 用钥匙克隆器开门 → 开车上岛北侧渡轮上岸甩开警察 → 跟任务导航送到指定车库。任务奖励约 $31,510。\n"
            "另：未完成曼巴任务前，带高级追踪器的 Thrax 不能去喷漆室登记自用（曼巴任务奖励正是解锁高级追踪器的登记/出售）。"
        )
        tx["trig_zh"] = "必须：① 交齐其他心愿车 + ② 完成曼巴任务「冲啊曼巴！」→ ③ 等兰迪来电开启「特拉克斯豪宅」→ 车才在道尔顿岛刷出！"
        tx["note"] = "心愿单最后 1 辆（任务专属）：平时去坐标处没有车是正常的；不要拿海星岛的改装版去顶任务"
        tx["_extra_desc_en"] = (
            "\nTruffade Thrax (standard model) spawns ONLY during the 'Mansion Thrax' mission on Dalton Island (never parked there normally). "
            "Prerequisites: deliver all other wish-list cars AND complete the Mamba mission 'Dale Mamba' (Randy mentions it after ~5 deliveries, usually Ch.4 after main mission 'Photo/Shoot'), then wait ~1 in-game day for Randy's call. "
            "On Dalton Island head to the Dalton Island Club parking left of the SPA SPLENDIDO arch (knock out the guard), open with a Key Cloner, escape by ferry, and follow the mission marker. "
            "Doing the Mamba mission also unlocks registering Advanced-Tracker cars at Pay 'n' Spray."
        )
        out.append(tx)

    # C2) New practical entry: Boone Speedway trailer method to farm a standard Thrax early
    out.append({
        "id": "randy_thrax_trailer",
        "kind": "point",
        "group": "vehicle-request-randy",
        "tag_zh": "提前获取法",
        "name_zh": "布恩赛车场板车刷普通特拉克斯（备用方法）",
        "name_en": "Truffade Thrax - Boone Speedway Trailer",
        "area_zh": "哈姆雷特",
        "desc_zh": (
            "这是不等「特拉克斯豪宅」最后任务、提前刷一辆【普通版特拉克斯】的实测方法（GamesRadar / Beebom 实测）：\n"
            "到西南哈姆雷特【布恩赛车场（Boone Speedway）】南侧椭圆停车场（附近参考坐标 -3086,-3362 赛道挑战点），"
            "找停车场里的黄色斯库普集装箱（Scoop）旁卡车挂着的板车（拖车），板车随机拉的是普通特拉克斯或佩嘉西风暴。\n"
            "操作步骤：先在附近手动存档 → 看板车是不是特拉克斯 → 不是就读档重刷 → 刷出来后上车，按【十字键右（D-Pad 右）】解开拖车钩，倒车驶离板车开走（整辆卡车直接偷会报警）。\n"
            "注意事项：板车随机刷新纯看运气；这辆普通特拉克斯带【高级追踪器】，必须保持车速（开慢了会报警）。"
            "已证实可直接开去卖给兰迪交差抵清单——代价是【会跳过道尔顿岛豪宅任务（Mansion Thrax）】！所以想快点勾掉清单或只想收藏普通版就用这法；想体验豪宅偷车剧情就走「任务专属」的电话任务。"
            "另外未做完曼巴任务前这辆车不能去喷漆室登记自用（曼巴任务奖励正是解锁高级追踪器的登记）。"
        ),
        "_extra_desc_en": (
            "\nAlternative early-spawn method for a standard Truffade Thrax (tested by GamesRadar): go to the oval parking lot south of Boone Speedway (-3150,-3516), save your game, and check the trailer hauled behind trucks near the yellow Scoop container. "
            "It randomly spawns either a Thrax or a Tempesta — reload if it's not Thrax. Once found, get in and press D-Pad Right to detach the trailer hitch and drive off. "
            "Note: it has an Advanced Tracker (driving slowly triggers police); completing the Mamba mission unlocks Pay 'n' Spray registration for Advanced-Tracker cars."
        ),
        "x": -3150,
        "y": -3516,
        "src": "manual",
        "trig_zh": "无需等最后任务即可尝试：到布恩赛车场南侧停车场黄色集装箱旁找板车，存档后刷到非 Thrax 就读档；上车按【十字键右】脱离板车。",
        "note": "提前刷车法：可直接交兰迪抵清单（代价：会跳过特拉克斯豪宅任务）；普通版带高级追踪器",
        "photo_override": "https://gta6map.io/images/vehicle/thrax.webp",
    })

    # D) Extra mission-related cars (not counted in the 17) + bonus garage Thrax
    zor = by_id.get("mk_btz2cfjv")
    if zor:
        zor["tag_zh"] = "任务关联"
        zor["note"] = "不占 17 辆指标：第 3 章开启心愿单的「克隆钥匙」任务开场车，交掉它后 17 辆清单才正式开放"
        out.append(zor)
    mam = by_id.get("mk_drwcfd7e")
    if mam:
        mam["tag_zh"] = "任务关联"
        mam["note"] = "不占 17 辆指标：兰迪中途的支线任务「冲啊曼巴！」专属用车（原站说明明确不计入 17 辆）"
        out.append(mam)

    out.append({
        "id": "randy_sv_thrax",
        "kind": "point",
        "group": "vehicle-request-randy",
        "tag_zh": "收藏自用参考",
        "name_zh": "安德鲁·诺德的特拉克斯（海星岛收藏版）",
        "name_en": "Truffade Andrew Node's Thrax (Starfish Island)",
        "area_zh": "海星岛",
        "desc_zh": (
            "注意：这辆【不能替代兰迪心愿单最后 1 辆普通版特拉克斯】，放这里仅供想自己收藏这辆顶级改装超跑的玩家参考。\n"
            "这是 Thrax 的定制改装版（比任务普通版更快：速度 9.2 vs 8.7），停在海星岛南侧萨维尔环路（Savile Circle）豪宅白色车库里，车门未上锁、无警报、无追踪器。\n"
            "解锁条件：先用手机「AI 爽窥」在罪恶海滩扫满 15 个里的任意 10 个拒冲成员二维码（见「收集品 → 拒冲二维码」分类），"
            "随后按短信提示回复并等群聊通知，前往网友 CantCloneThis89 的车库据点汇合，纸条背面密码【8554013】看完线索后开启豪宅车库拿车。"
        ),
        "_extra_desc_en": (
            "\nCOLLECTION ONLY (does NOT count as Randy's mission Thrax!): 'Truffade Andrew Node's Thrax' is a faster custom variant (speed 9.2 vs 8.7) in the white garage on Savile Circle, Starfish Island — unlocked doors, no alarm, no tracker. "
            "Unlock via scanning 10 NoFlushers QR markers, following the SMS / group-chat messages, reading code 8554013 from the note at the locked garage south of the last marker on Mariposa Avenue, and checking the computer. Listed for collectors only."
        ),
        "x": 826,
        "y": 428,
        "src": "manual",
        "trig_zh": "需先扫满 10 个拒冲二维码 → 按短信群聊推进 → 读密码纸条 8554013 开电脑解锁车库（详见背景）。",
        "note": "仅供收藏自用（不能抵心愿单最后 1 辆任务 Thrax）：海星岛改装收藏版",
        "photo_override": "https://gta6map.io/images/standout-vehicle/andrew-nodes-thrax.webp",
    })

    tasks_doc["tasks"] = non_randy + out
    for g in tasks_doc["groups"]:
        if g["slug"] == "vehicle-request-randy":
            g["total"] = len(out)
            g["name_zh"] = "车辆请求 · 兰迪"

    guides["vehicle-request-randy"] = {
        "slug": "vehicle-request-randy",
        "intro_zh": "兰迪要出口的 17 辆高端车心愿清单（第 3 章「克隆钥匙，大赚一笔」任务后开启）：8 辆已知固定车位车 + 8 辆任选刷街车型（找到哪款交哪款）+ 最后 1 辆专属任务车「特卢菲特拉克斯」。列表按固定车位 → 刷街车型 → 任务专属排好，并附带 3 条不占 17 辆名额的相关任务/补充车供参考。交到巴尔塞罗的 Leonida Auto World（雷奥奈达汽车世界）展厅卖给兰迪；每天他有收购预算上限，卖满当天就不收了，之后预算会提高。集齐 17 辆奖励你改装版佩嘉西风暴。",
        "how_zh": "看条目彩色标签区分类型：①「固定车位」到指定车库/位置，但要先接到兰迪要这辆车的电话才会出现；②「刷街车型」没有绝对固定车位，导航到推荐出没区后在周边街区开车多转几圈（详情里列了全部官方出没坐标），或存档重读刷新；③「任务专属」的特卢菲特拉克斯必须先交完心愿单其他车、接到兰迪电话开启任务才会在道尔顿岛出现。所有车基本都需要钥匙克隆器偷车，偷完开回展厅交货。",
        "tip_zh": "进度打勾按车款来勾：刷街车型一款交过 1 辆就可以打勾，不用纠结标签下的某一个坐标。注意「任务关联」标签里的玛佐路索（开场任务）和曼巴 GT（支线「冲啊曼巴！」）不在 17 辆清单内，不用为了凑 17 辆去刷它们。",
    }

    (DATA / "tasks.json").write_text(json.dumps(tasks_doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (DATA / "guides_zh.json").write_text(json.dumps(guides, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"randy patch applied: {len(out)} entries in vehicle-request-randy (17 wishlist cars + 3 bonus/side cars)")


if __name__ == "__main__":
    main()
