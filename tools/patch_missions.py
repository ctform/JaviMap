# -*- coding: utf-8 -*-
"""任务/解锁关联分类专项审查修正（jav 2026-12-26 要求全面审核，找错与漏）。

在 export_lua_mod.py 中位于 patch_randy 之后、zh_localize 之前执行。
审查依据：gta6map.io 官方位置页「关于」正文、官方任务列表卡片（Steal Vehicles for Moses 等）、车型详情页。

修正内容：
1. 摩西要车（7 辆保留并解释“官方任务卡写 6 辆”矛盾）：短信分批要车（瓦魔狮第 5 辆、密码 2727），
   西部夜刃为需先完成主线「偷欢快感」的追加摩托委托；全交完奖励「摩西的王者」（已在特色车辆，给出坐标）。
2. 怀曼的车（15 个其实是零件点，不是整车！）：按 4 款车系（不羁3/利雅塔3/曼巴4/组装车5）加 tag、改标题、
   重写背景说明（注明这是零件备选点不是整车、同款零件取1个即可），类说明写清终极版专属、按顺序修 4 辆、奖励车与成品车位置。
3. 「不冲水贴纸」正名为「拒冲二维码」：15 个标记是拒冲成员二维码/标记，扫 10 个即可解锁海星岛 Thrax。
4. 肯顿宝藏：剔除 1 个误标内陆孤点 ng1a5m7x（不在官方 7 组 41 件海底古物列表内，离所有沉船点超 10km），
   恢复官方 41 件；类说明写明 7 组完成任意 5 组即计入 100% 完成度。
5. 1010 壁画：分类名「壁画」→「1010 壁画」，错字标题「痛苦私担福利公享」修正，补齐 5 条触发条件（第3章 Snapmatic 接委托 + 普通相机拍）与 1010 密码车库奖励。
6. 「猫砂实验室」正名「喵砂实验室」：补全 20 条触发条件（粉色烟/洗衣面包车 → 引爆油桶煤气罐）与泰龙奖励链（W-10 冲锋枪）。
7. 皮威广告牌：4 条补齐 Snapmatic 打开挑战帖前置。
8. 枪械收集：把误挂「任务获取」的 2 个猎人随机事件掉枪改为「特殊条件」。
"""
import json
import re
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
DATA = BASE / "data"


def main():
    d = json.loads((DATA / "tasks.json").read_text(encoding="utf-8"))
    guides_p = DATA / "guides_zh.json"
    guides = json.loads(guides_p.read_text(encoding="utf-8"))
    tasks = d["tasks"]
    by_id = {t["id"]: t for t in tasks}
    gmap = {g["slug"]: g for g in d["groups"]}

    # ---- 1. 摩西要车 ----
    moses_ids = [
        "mk_ajzws1g9",  # Futo 85 (deliver early)
        "mk_wxw0xgrm",  # Crawler 82
        "mk_b0v8gy95",  # Yosemite 1500
        "mk_erctcy1y",  # Hellion 95
        "mk_dgwj8fhd",  # Vamos 74 (explicitly 5th, keypad 2727)
        "mk_d17gps5z",  # Bandito 77
        "mk_f6k20812",  # Nightblade (follow-up after main mission Afternoon Delight)
    ]
    moses_list = []
    for i, mid in enumerate(moses_ids, 1):
        t = by_id.get(mid)
        if not t:
            continue
        if mid == "mk_f6k20812":
            t["tag_zh"] = "追加摩托委托"
            t["trig_zh"] = "需先完成第 2 章主线「偷欢快感（Afternoon Delight）」，并收到摩西要这辆摩托车的消息后才出现（部分玩家反馈的前提）。"
            t["note"] = "摩西的后续追加委托（西部夜刃摩托）：需先完成主线「偷欢快感」；不在 6 辆汽车基础清单计数内"
            t["_extra_desc_en"] = "\nWestern Nightblade motorcycle: a follow-up Moses request reported to require completing the main mission 'Afternoon Delight' first. Located inside Irons Building Supply on Birch St, Ambrosia."
        else:
            t["tag_zh"] = "6辆汽车序列"
            if mid == "mk_dgwj8fhd":
                t["note"] = "摩西 6 辆汽车序列第 5 辆（侧门密码 2727）"
                t["trig_zh"] = "第 5 辆指定车；收到摩西短信要这辆车后才在车库刷出。侧门密码 2727（钥匙键盘在拖车旁墙上）。"
            else:
                t["note"] = f"摩西 6 辆汽车序列之一（短信按固定顺序逐辆指定）"
                t["trig_zh"] = "第 2 章解锁摩西委托，需收到摩西短信/电话指定要这辆车后才会刷出；没刷就存档重读或稍后再来。"
            t["_extra_desc_en"] = f"\nMoses's 6-car request sequence (target cars spawn after Moses texts for them; reward 'Moses' Gift' car delivered after completing his chain)."
        moses_list.append(t)
    # Remove them from old positions and re-append in clean sequence (keep group position by sorting later)
    moses_ids_set = {t["id"] for t in moses_list}
    tasks = [t for t in tasks if t["group"] != "vehicle-request-moses"] + moses_list
    gmap["vehicle-request-moses"]["total"] = len(moses_list)
    guides["vehicle-request-moses"] = {
        "slug": "vehicle-request-moses",
        "intro_zh": "摩西·沃特金斯（Moses）的收车委托，第 2 章解锁（第 1 章任务「摩西」认识后获得撬锁 Slim Jim）。官方任务「给摩西偷载具」基础清单为 **6 辆汽车**，按短信固定顺序一辆辆指定（本列表前 6 条，已知的瓦魔狮 '74 是第 5 辆），6 辆共报酬约 $18,610 另有车况奖励。地图上另标了第 7 辆「西部夜刃」摩托车——它是需要主线推进后才出现的后续追加委托，所以原站位置页有 7 个点位而任务写 6 辆，并不矛盾。",
        "how_zh": "收到摩西短信指定要哪辆，就去对应点位找车（车库侧门密码键盘 2727，部分车要先制服看守或引开看门狗，按条目说明操作），偷到后按指引送交摩西；拖车键盘密码也是 2727。白天黑夜和读档可以刷新没出现的车。注意有些车要求“摩西先提过”才刷，别提前跑去蹲。",
        "tip_zh": "全部交完后在摩西店旁的小车库领奖励车【摩西的王者】（Emperor Moses' Sultan）——这辆奖励车已收录在「可玩活动 → 特色车辆」分类里（搜索“摩西的王者”即可直达，坐标 -6433, 3276，位于摩西车库南边）。另外完成第 1 章认识摩西后，没有追踪器的车也可以找他登记销赃。",
    }

    # ---- 2. 怀曼的车（15 个零件点） ----
    wyman = [t for t in tasks if t["group"] == "wyman-car"]
    w_cat_map = {
        "Transgressor Project": ("不羁零件", "不羁项目零件（'67 天狼星不羁）", "第 1 组要修的车（共需 3 个零件）。原车为「天狼星不羁 '67」"),
        "Riata Project": ("利雅塔零件", "利雅塔零件（'70 威皮利雅塔）", "第 2 组要修的车（共需 3 个零件）。原车为「威皮利雅塔 '70」"),
        "Mamba GT Project": ("曼巴零件", "曼巴 GT 零件（'64 曼巴 GT）", "第 3 组要修的车（共需 4 个零件，曼巴是怀曼要的第 3 辆）"),
        "Kit Car Project": ("组装零件", "组装车零件（雷诺兹组装车）", "第 4 组要修的车（共需 5 个零件，组装车排在最后）"),
    }
    order_rank = {"不羁零件": 0, "利雅塔零件": 1, "曼巴零件": 2, "组装零件": 3}
    grouped = {k: [] for k in order_rank}
    for t in wyman:
        en = (t.get("name_en") or "").strip()
        tag, title, sub = w_cat_map.get(en, ("不羁零件", "怀曼零件", ""))
        grouped[tag].append(t)

    w_out = []
    for tag, arr in sorted(grouped.items(), key=lambda kv: order_rank[kv[0]]):
        # preserve clean original position order within same tag by base card order (i/n from old name or sort by old id order)
        arr.sort(key=lambda t: (t.get("name_zh", "")))
        n = len(arr)
        for i, t in enumerate(arr, 1):
            clean_base = re.sub(r"（\d+/\d+）", "", t["name_zh"])
            t["tag_zh"] = tag
            t["name_zh"] = f"{clean_base}（{i}/{n}）"
            en_desc = (t.get("desc_zh") or "").strip()
            t["note"] = "这里是找修车的【零件】点位，不是直接开走整车（同款零件有多个刷新位置，找到 1 个即可）"
            t["desc_zh"] = (
                f"【怀曼找车零件 · {tag}】{en_desc}\n"
                f"说明：怀曼需要的是修复用的零件堆（4 辆车分别需 3 / 3 / 4 / 5 个零件，同款零件在多个位置都有备选刷新点，不是每个点都要拿！任一处拿到该零件即可，具体看现场模型与任务标记）。"
            )
            t["trig_zh"] = "仅限终极版（Ultimate Edition）。需先开始「帮怀曼找车」支线任务（去沃森湾天堂车库拿怀曼的 '67 公路霸者巴吉版解锁），且推进到怀曼当前要修的这一款车时零件才正常出现；部分零件要切割工具（第 3 章露西娅拿到后）才能开箱。"
            t["_extra_desc_en"] = (
                f"\nWyman's car project PART spawn ({tag}, item {i} of {n} spawn options for this part): this is a PARTS pickup for Wyman's restoration, not a drivable car to steal. Only Ultimate Edition. Unlocks via 'Help Wyman' mission chain (pick up Wyman's '67 Dominator Buggy at Paradise Garage in Watson Bay). Once you collect the needed part, you can mark done."
            )
            w_out.append(t)
    tasks = [t for t in tasks if t["group"] != "wyman-car"] + w_out
    gmap["wyman-car"]["total"] = len(w_out)
    gmap["wyman-car"]["name_zh"] = "怀曼找车零件"
    guides["wyman-car"] = {
        "slug": "wyman-car",
        "intro_zh": "【仅限终极版 Ultimate Edition】修车匠兼收藏家怀曼的找零件支线「帮怀曼找车」。注意：**这 15 个点位里放的是修车的零件，不是可以直接开走的成品车**！怀曼要修 4 辆经典车，分别需要：'67 不羁 3 个零件 → '70 利雅塔 3 个 → '64 曼巴 GT 4 个 → 雷诺兹组装车 5 个。",
        "how_zh": "先去沃森湾的天堂车库领取/解锁怀曼的车（怀曼的 '67 公路霸者巴吉版），开启「帮怀曼找车」任务。怀曼会**按顺序一辆一辆**要零件（先修不羁，再利雅塔，再曼巴 GT，最后组装车）。每款车只需要在它给定的刷新位置里找到所需数量的零件（本列表同一标签下的多条是不同备选位置，凑齐零件数即可，不用全跑）。有些箱子需第 3 章切割工具。",
        "tip_zh": "修好的成品车和最终奖励都在马里亚纳郡卡普里怀曼的废车场一带，已全部收录在「特色车辆」分类中（直接搜索车名可设导航）：修好不羁得【色亏不羁】，修利雅塔得【幸存者利雅塔】，修曼巴得【耐力曼巴 GT】，修组装车得【翻新组装车】；完成全部找车支线后，最终大奖【色亏不羁】归你（同时初始的【怀曼的'67公路霸者巴吉版】也可到沃森湾车库领取）。",
    }

    # ---- 3. 「不冲水贴纸」正名为「拒冲二维码」 ----
    nf_ids = {"mk_" + mid for mid in [
        # find from current group items directly below
    ]}
    nf_list = [t for t in tasks if t["group"] == "noflusher-tag"]
    # Sort by area/name to group identical names adjacently for clean numbering
    def base_nf_name(t):
        zh = t.get("name_zh") or t.get("name_en") or ""
        # Prefer official card zh name already set in build_pool (拒冲成员标记：XX)
        return re.sub(r"（\d+/\d+）", "", zh)
    nf_list.sort(key=lambda t: (base_nf_name(t), t["x"]))
    from collections import Counter
    cnt_map = Counter(base_nf_name(t) for t in nf_list)
    seen_map = Counter()
    for t in nf_list:
        b = base_nf_name(t)
        seen_map[b] += 1
        t["name_zh"] = f"{b}（{seen_map[b]}/{cnt_map[b]}）" if cnt_map[b] > 1 else b
        t["tag_zh"] = "扫10个解锁"
        # Clean note that earlier zh_localize left
        t["note"] = "全图共 15 个拒冲标记，扫满 10 个即完成任务（剩下 5 个就不能再扫）"
        t["trig_zh"] = "直接用手机「AI 爽窥」对准地面的二维码/蓝色标记扫描（无需 Snapmatic 任务，见面就能扫）。扫满 10 个开始解锁海星岛车库。"
        desc = (t.get("desc_zh") or "").replace("它只有地上有蓝色粉笔图案", "它是地上的蓝色粉笔图案")
        t["desc_zh"] = desc + ("\n提示：" if "15 个" not in desc else "") + ("地图上共有 15 个拒冲标记，只需扫描 10 个即可触发任务；扫满后剩余标记无法继续扫描。" if "15 个" not in desc else "")
        t["_extra_desc_en"] = "\nNoFlushers marker: scan with the phone's AI-sukui scanner (use AI scan mode). There are 15 markers on the map, you only need to scan ANY 10 of them to unlock the Thrax garage on Starfish Island (remaining markers lock after 10)."
    gmap["noflusher-tag"]["name_zh"] = "拒冲二维码"
    guides["noflusher-tag"] = {
        "slug": "noflusher-tag",
        "intro_zh": "拒冲成员（NoFlushers）的秘密标记（多为墙上的二维码海报，少量是地面蓝色粉笔标记）。原名曾被误译为“不冲水贴纸”。集齐扫描是解锁海星岛超级跑车【安德鲁·诺德的特拉克斯】的前置条件。",
        "how_zh": "到标记位置找到二维码或地面蓝色标记，打开手机里的「AI 爽窥」扫描仪对准扫一下即可（和 WAiNK 地标不同，直接用扫描功能扫）。全图共 15 个标记，**只需任意扫满 10 个**就会开启后续任务；有玩家反馈扫满 10 个后剩下的 5 个就不能再扫了（属正常机制，不影响拿车）。",
        "tip_zh": "扫完 10 个后，到海星岛豪宅车库取【安德鲁·诺德的特拉克斯】（这辆车已在「特色车辆」分类里，坐标 826, 428，可直接搜索“安德鲁”导航过去）。",
    }

    # ---- 4. 肯顿宝藏：剔除误标的第 42 个内陆孤点，保留官方 41 件 ----
    bad_kenton = by_id.get("mk_ng1a5m7x")
    if bad_kenton:
        tasks = [t for t in tasks if t["id"] != "mk_ng1a5m7x"]
    kenton_n = sum(1 for t in tasks if t["group"] == "kenton-treasure")
    gmap["kenton-treasure"]["total"] = kenton_n
    guides["kenton-treasure"] = {
        "slug": "kenton-treasure",
        "intro_zh": f"肯顿的宝藏：寻宝人肯顿（位于兰托礁岛）沉在海底的古董，共 **7 处水下地点（5 艘沉船 + 山猫潜水点 + 贝尔岬海峡）合计 {kenton_n} 件古物**（按每组：圣母 5 / 暗夜 7 / 辛科 6 / 情欲 6 / 贝尔岬海峡 5 / 圣塞拉 6 / 山猫潜水点 6）。",
        "how_zh": "潜到标记位置的水下（沉船甲板/船舱内或海底礁石旁）找到发光/可交互的古董并拾取。注意同一沉船里的几件古物相距只有十几二十米，上船前在船上先深呼吸/备好潜水装备，下潜一次把整组找齐最省事。",
        "tip_zh": "不用找全所有古物——官方规则是 **7 组里任意完成其中 5 组（集齐一套 5~7 件即算完成一组），就会计入 100% 游戏完成度**。优先挑离得近、水深浅的 5 组做即可。",
    }

    # ---- 5. 1010 壁画 ----
    gmap["mural"]["name_zh"] = "1010 壁画"
    for t in tasks:
        if t["group"] == "mural":
            t["name_zh"] = t["name_zh"].replace("痛苦私担福利公享", "私有痛苦，公众收益")
            if "（" in t["name_zh"]:
                t["name_zh"] = re.sub(r"（\d+/\d+）", "", t["name_zh"])
            t["tag_zh"] = "1010委托"
            t["trig_zh"] = "需第 3 章初期在 Snapmatic 上看到 @1010 发的帖子并接下 1010 壁画委托后，到标记站位点用手机【普通相机】拍照才算完成（AI 爽窥扫描无效，委托前拍也不算）。"
            t["note"] = "集齐全部 5 幅奖励密码 1010，可开南区仓储车库领【1010猎豹】"
    guides["mural"] = {
        "slug": "mural",
        "intro_zh": "1010 壁画拍摄委托（5 幅大型涂鸦艺术，分布在罪恶海滩、穿城区、岩脊区、市中心）。全部找到并拍下后，会获得密码【1010】，用来打开南区仓储车库领取隐藏跑车【1010猎豹】。",
        "how_zh": "第一步：第 3 章开始后留意手机 Snapmatic 上 @1010 发的帖子，接下 1010 壁画委托（没接委托提前拍，有玩家反馈不算完成）。第二步：开车到条目坐标（就是画家给你划好的**站位点**，在地面人行道或相邻屋顶，不是在壁画跟前乱拍），按条目说明对准那幅壁画，用手机【普通相机】拍下即可。",
        "tip_zh": "全部拍完后得到密码 **1010**：到特色车辆里的【1010猎豹】点位（坐标 -1410, -1277，可直接在「特色车辆」里搜“1010”导航，或者就在萨尔顿南区仓储车库）输入密码 1010 打开车库，车和车库就归你了。",
    }

    # ---- 6. 「猫砂实验室」正名「喵砂实验室」 ----
    gmap["kitty-litter-lab"]["name_zh"] = "喵砂实验室"
    for t in tasks:
        if t["group"] == "kitty-litter-lab":
            t["trig_zh"] = "第 3 章主线「过来，小猫咪」后从杜克处获得第一批线索，开启泰龙支线「端掉喵砂」。找到冒粉色烟的藏毒房（或附近停放的洗衣店面包车），进屋点燃燃油桶或打爆煤气罐，立刻在爆炸前撤出。"
            t["note"] = "泰龙支线「端掉喵砂」摧毁目标（需炸毁/清除，不只是进来看一眼）"
    guides["kitty-litter-lab"] = {
        "slug": "kitty-litter-lab",
        "intro_zh": "喵砂（Kitty Litter）合成毒品实验室——名字里的“喵砂”是一种便宜易上瘾的新毒品，不是猫砂。这是泰龙（Tyrone）支线「端掉喵砂」要摧毁的 20 处制毒窝点（公寓、仓库、拖车里）。",
        "how_zh": "解锁：第 3 章做完主线「过来，小猫咪」后，杜克会提供第一批实验室线索，泰龙的「端掉喵砂」支线随之开启。识别方法：现场认准**冒着粉色烟的房子**和门口停着的**洗衣店面包车**。进去后**点燃油桶或打爆煤气罐**，触发连锁爆炸前迅速撤出来即算端掉。",
        "tip_zh": "全图 20 个窝点清完后，会接上格里森汽车旅馆的任务【甩一甩】；做完甩一甩，杰森会接到支线【收取泰龙的礼物】，去泰龙位于珍珠区的公寓领取专属奖励枪【泰龙的W-10冲锋枪】（这把枪在「收集品 → 枪械收集」里也能搜到详情）。",
    }

    # ---- 7. 皮威广告牌 4 条补触发前置 ----
    for t in tasks:
        if t["group"] == "peewee-billboard":
            t["trig_zh"] = "必须先在手机 Snapmatic 里打开皮威（PeeWees / 脾胃好）发布的挑战帖子后，广告牌才会变成可扫描状态；随后站在广告牌下用「AI 爽窥」扫描指定那一面（看条目说明标的是西面还是北面）。"

    # ---- 8. 枪械收集：猎人随机事件掉枪改 tag「特殊条件」 ----
    for t in tasks:
        if t["id"] in ("mk_v75qxnyr", "mk_qaercnm7") and t.get("tag_zh") == "任务获取":
            t["tag_zh"] = "特殊条件"
            t["trig_zh"] = "通过“两名猎人路边对峙”随机事件获得：帮忙把受伤猎人送到医院急诊入口，他送枪答谢（也可直接击杀两名猎人拾取）。随机事件不保证每次都在，找不到就换时间再来。"

    d["tasks"] = tasks
    (DATA / "tasks.json").write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (DATA / "guides_zh.json").write_text(json.dumps(guides, ensure_ascii=False, indent=2), encoding="utf-8")
    print("mission audit patch applied OK")


if __name__ == "__main__":
    main()
