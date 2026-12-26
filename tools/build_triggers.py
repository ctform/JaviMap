# -*- coding: utf-8 -*-
"""给条目补触发条件（trig_zh），并给 64 个分类写分类级触发方式（guides_zh.json 的 how_zh）。

范围：随机事件（594）和彩蛋（86）逐条补；其余分类用分类级规则。
逐条条件只从条目已有描述里挑明写的章节/时段/角色/前置条件，不额外臆造；
没有明写条件的条目留空，面板回退显示分类级触发方式。
"""
import json
import re
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
DATA = BASE / "data"

# 逐条触发条件（id -> 文案），取自条目自身描述
TRIG = {
    # 随机事件
    "c914xdx5": "第3章起才会出现。",
    "vyac8ddn": "第3章起的晚上才会出现。",
    "k5c37v9t": "第3章起可进行。",
    "wd2yqv7c": "午夜过后才会出现。",
    "r80t2c9d": "深夜前往：坐电梯到停车场 5 楼，等狙击手开枪后对面大楼上空会出现 UFO。",
    "xm91w6gk": "晚上抢劫这家店时触发。",
    "xhrqrmv5": "有来源说第3章起才会出现；也有玩家第1章就遇到过，可以提前去碰碰运气。",
    "yagv33sz": "深夜才会出现。",
    "cb23qa81": "只在夜间出现；要先看过 Skunk Ape 的传单才会开始。",
    "n51pt1e2": "只有 VR 玩家在家时，才能开走车库里的独特载具。",
    "k3rcz56n": "通常在晚上出现；也有玩家在白天见过。",
    "j6yjkkh4": "第1章起可进行。",
    "newwnzs5": "白天才摆摊。",
    "z682jbfj": "只有晚上才出现。",
    "xtx2dy5d": "第2章起可进行。",
    "qzg55qe0": "有玩家晚上没见到人，白天再去试试。",
    "mrtqgrg1": "通常在晚上出现。",
    "pmrpj380": "晚上才会出现。",
    "qkx76f8n": "有玩家报告晚上才会遇到。",
    "mz4f84gw": "第2章起可进行。",
    "c7cm6kav": "玩家报告只在午夜（00:00）之后出现。",
    "nfgxayba": "晚上 9 点到午夜之间出现。",
    "vst6yd78": "第 2 章任务「稳操“邓”券」完成后才会发生。",
    "r5bws4g4": "第1章起可进行。",
    "js0vb562": "第2章起可进行。",
    "wavj5n6w": "晚上开车经过才会触发。",
    "dqv6rnx5": "晚上前往。",
    # 彩蛋
    "mxg3t7cj": "只在夜间、且只有使用杰森时才会开门；白天或用露西娅时卷帘门关着。",
    "b173se11": "不一定出现；玩家反馈要单个主角独自行动（两人先分开）才有。",
    "aehfh0w8": "通常晚上在家；有玩家白天也遇到过，另有玩家说要先完成主线里 Cal 的警方扣押场任务。",
    "va38spnn": "第2章起可遇到。",
    "y2fffdbx": "可能只在晚上、且柯克的直升机坠毁之后才出现。",
    "ak1e1fdb": "白天才有（盖尔霍恩港的庭院旧货摊）。",
    "g45bmf3p": "深夜坐到雷达天线前的椅子上仰望天空，几秒后 UFO 飞过。",
    "mapfa4ht": "晚上出现（玩家报告约凌晨 4 点）：路边车门敞开、车灯闪烁、收音机有杂音。",
    "yqgtzazd": "深夜出现：弃车对着树林、车灯闪烁、收音机噼啪响。",
    "gjvzzr7c": "晚上 11 点到凌晨 4 点走进高草丛；有玩家在凌晨 2:30–4:30、开着手电筒时听到。",
    "ngcn19fb": "午夜过后、独自一人时才会出现（玩家反馈）。",
    "w9wyscwj": "午夜过后、独自一人时才会出现（玩家反馈）。",
    "ak51qbrx": "午夜过后、独自一人时才会出现；要先在别处开始这一系列，这里才算第 3 名。",
    "d8zrfbfb": "午夜过后、独自一人前往。",
    "q1dah7wy": "第2章起可进行。",
    "wfv5ph4m": "蹲下才能钻进岩石间的低矮入口。",
    "e8v01r4a": "有人在夜间看到过；白天可能也有，不确定。",
    "pk2cb6zm": "只在夜里出现，且不是每晚都有（很多玩家只看到烧焦痕迹）。",
}

# 分类级触发方式（guides_zh.json 的 how_zh）
CARD_HOW = "到标记位置找这张卡牌（多在桌面、角落、箱子里，有的要先进室内），靠近即可拾取；17 个系列共 {cards} 张。"
GUIDES = {
    "random-event": "动态事件：不是随时都在，开车到标记位置附近转转才会刷出。上面写明的章节、时段、前置条件优先；没写条件就多去附近跑几趟，处理完（拿完东西或完成互动）即算完成。",
    "easter-egg": "彩蛋：多数是固定地点触发，走到位置或按条目说明的步骤做即可；有章节、时段、角色或前置任务限制的，以本条触发条件为准，没写就白天晚上各去一次。",
    "yellow-loot-box": "到标记位置找到黄色战利品箱，靠近打开即可拿走里面的东西。全图 {yellow} 个，到点就能拿，没有时间或章节限制。",
    "meteorite": "到标记位置捡起掉落的陨石即可；点位固定，到了就能拿。",
    "scoop-container": "到标记位置找到斯库普收集箱（冰淇淋主题的箱子），靠近打开拿取。",
    "under-the-bridge": "开车（摩托车更好钻）从标记的桥下穿过，贴近桥底通过即算完成；没有时间限制。",
    "stunt-jump": "在标记点找到坡道，开速度够的车冲上坡道起跳，成功落地即算完成。",
    "safe": "到标记位置找到保险箱；不少保险箱要先在附近找到密码或线索才能打开。",
    "cocaine-flamingo": "到标记位置找到可卡因火烈鸟（粉色火烈鸟装饰），靠近互动收走/破坏即可。",
    "ahol-street-art": "到标记位置找到这幅街头涂鸦，靠近即可收集。",
    "gold-doubloon": "到标记位置捡起金币即可；多在水边或礁石一带，游泳或潜水靠近。",
    "unique-weapon": "按条目的来源标签去对应位置拿：野外拾取到点直接捡（少数有密码/章节前置，看背景）；枪店购买到指定门店货架购买；帮派据点需清掉或避开看守搜刮；特殊条件按背景写的密码/时段/事件条件触发；任务获取推进到对应任务拿到。入手后打勾标记。",
    "basketball": "到标记位置找到篮球，靠近拾取或互动。",
    "magazine": "到标记位置找到杂志，靠近拾取。",
    "knife-flight": "低空飞行挑战：到标记点起飞，按提示低空穿过检查点，注意高度限制、别撞毁。",
    "rare-animal": "按条目给出的本区出没时段前往，大雨天不会出现（可睡觉跳天）；动物会在出没范围内走动，推荐武器与狩猎要点见条目说明。",
    "kenton-treasure": "肯顿宝藏：按线索到标记位置找到并拾取宝藏物品。",
    "fishing": "到标记的水边钓点，用鱼竿钓鱼，钓到目标鱼种即算完成。",
    "smash-n-grab": "到标记的店铺，砸开或闯入后拿走东西；会招来警察。",
    "waink-curiosity": "到标记位置找到这件奇物，用手机里的 WAiNK 扫描或拍摄完成收录。",
    "underwater-discovery": "潜入标记的水下位置，靠近发现点即可收录；带好潜水装备、注意氧气。",
    "luxury-watch": "到标记位置找到这只手表，靠近拾取。",
    "gang-operation": "到标记的帮派据点，把里面的帮派成员清掉即算完成。",
    "race": "到标记位置报名参加这场街头赛车，跑完比赛即算完成。",
    "waink-landmark": "到标记位置找到这处地标，用手机里的 WAiNK 扫描或拍摄收录。",
    "waink-sculpture": "到标记位置找到这座雕塑，用手机里的 WAiNK 扫描或拍摄收录。",
    "souvenir-swimwear": "这是纪念品/泳装商店点位，进店货架选购即可，不是地面拾取物。",
    "kitty-litter-lab": "到标记位置找到猫砂实验室点位，靠近互动探索。",
    "noflusher-tag": "到标记位置找到这张不冲水贴纸，靠近拾取或拍摄。",
    "base-jump": "到标记的高处跳伞点，起跳并降落到指定区域完成跳伞。",
    "pool": "到标记的台球桌，和对手打一局台球并赢下。",
    "shooting-range": "到标记的射击场，参加并完成对应的靶场挑战。",
    "drone-race": "到标记位置参加无人机竞速，按赛道飞完。",
    "wyman-car": "到标记位置找到怀曼的车，靠近互动完成这一阶段。",
    "arcade": "到标记的街机厅，找到对应街机并完成游戏。",
    "meditation": "到标记的冥想点，坐下互动完成冥想。",
    "unique-animal": "先在布雷特目标清单过程中收到他的手机线索后独特动物才会出现；大雨不出现。不要直接打死——大型猎物用建议武器打弱点或拍 Snapmatic 照片发给布雷特收。",
    "book-swap": "到标记的图书交换站，靠近互动（交换或留下书）即算完成。",
    "other-animal": "到标记位置找到这只动物，靠近观察或拍摄收录。",
    "vehicle-request-randy": "兰迪的心愿单在第 3 章「Clonin' Keys, Makin' Gs」后开启，共 17 辆车。地图上能固定找到的点位都列在这里（含任务开场车与曼巴、特拉克斯）；心愿单里其余刷街车没有固定点，需在车型出没地寻找。偷车需要钥匙克隆器，多数带警报和高级追踪器；要接到兰迪的电话车才出现。交到巴尔塞罗的 Leonida Auto World 展厅（兰迪每天有收购预算），集齐奖励改装版佩嘉西风暴。",
    "vehicle-request-moses": "摩西的要车委托在第 2 章解锁：接到电话后按条目找到指定车辆并交付；车位、车锁密码和进入方式见条目说明，没接到委托前到点不会触发。",
    "mural": "到标记位置找到这幅壁画，靠近拍摄收录。",
    "peewee-billboard": "到标记位置找到这块皮威广告牌，靠近拍摄收录。",
    "golf": "到标记的高尔夫球场，打一场高尔夫（完成球洞）即算完成。",
    "playlist": "到标记位置找到这份歌单物品，靠近拾取。",
    "hidden-package": "到标记位置进屋/翻找黑色钱箱或藏货箱，拿走里面的现金与物资。官方已确认的固定点位没有时间和章节限制，找不到就看条目的室内楼层/具体家具位置描述（部分点位离开再回来会补货，但物品可能随机）。",
}


def main():
    tasks_doc = json.loads((DATA / "tasks.json").read_text(encoding="utf-8"))
    tasks = tasks_doc["tasks"]
    groups = tasks_doc["groups"]

    for t in tasks:
        if t["group"] in ("random-event", "easter-egg"):
            t["trig_zh"] = TRIG.get(t["id"], t.get("trig_zh", ""))
        else:
            # 保留 enrich_items.py 写入的逐条条件（例如动物的出没时段与天气前置）
            t["trig_zh"] = t.get("trig_zh", "")

    (DATA / "tasks.json").write_text(json.dumps(tasks_doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    guides_path = DATA / "guides_zh.json"
    guides = json.loads(guides_path.read_text(encoding="utf-8"))
    for g in groups:
        slug = g["slug"]
        entry = guides.get(slug) or {"slug": slug}
        if slug.startswith("card-"):
            card_total = sum(x["total"] for x in groups if x["slug"].startswith("card-"))
            entry["how_zh"] = CARD_HOW.format(cards=card_total)
        elif slug in GUIDES:
            card_total = sum(x["total"] for x in groups if x["slug"].startswith("card-"))
            yellow_total = next((x["total"] for x in groups if x["slug"] == "yellow-loot-box"), 0)
            entry["how_zh"] = GUIDES[slug].format(cards=card_total, yellow=yellow_total)
        elif not entry.get("how_zh"):
            raise SystemExit("missing guide for " + slug)
        guides[slug] = entry
    so_total = next((x["total"] for x in groups if x["slug"] == "standout-vehicle"), 0)
    if so_total and guides.get("standout-vehicle", {}).get("intro_zh"):
        guides["standout-vehicle"]["intro_zh"] = re.sub(r"全图共 \d+ 个点位", f"全图共 {so_total} 个点位", guides["standout-vehicle"]["intro_zh"])

    # 2026-12-26 词条优化：从最新官方分类页「关于 XXX」补全缺失的官方中文类说明 intro_zh（不覆盖已定制的详细说明）
    import html as _html
    zh_dir = BASE / "raw" / "gta6map.io" / "zh_pages"
    added_intro = 0
    for g in groups:
        slug = g["slug"]
        fp = zh_dir / f"{slug}.html"
        if not fp.exists():
            continue
        cur = guides.get(slug) or {"slug": slug}
        if cur.get("intro_zh"):
            guides[slug] = cur
            continue
        hs = fp.read_text(encoding="utf-8", errors="replace")
        m = re.search(r"<h2[^>]*>关于[^<]{0,20}</h2>\s*<p[^>]*>(.*?)</p>", hs, re.S)
        if m:
            intro = _html.unescape(re.sub(r"<[^>]+>", "", m.group(1))).strip()
            if intro:
                cur["intro_zh"] = intro
                guides[slug] = cur
                added_intro += 1
    print("official intro_zh filled for empty groups:", added_intro)
    guides_path.write_text(json.dumps(guides, ensure_ascii=False, indent=2), encoding="utf-8")

    n = sum(1 for t in tasks if t.get("trig_zh"))
    print("trig_zh set:", n, "| guides:", len(guides), "| tasks:", len(tasks))


if __name__ == "__main__":
    main()
