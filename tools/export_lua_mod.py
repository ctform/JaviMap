# -*- coding: utf-8 -*-
"""把内容库导出成纯 Lua 模组用的紧凑 data.json（mod 只能读自己目录内的文件）。

输出到 mods/scripts/random-event-tracker/data.json：
  b: [[slug, name_zh], ...]               大类
  g: [[slug, 大类下标, name_zh, total], ...]  分类
  t: [[id, 分类下标, name_zh, area_zh, desc_zh, x, y, name_en, note, img, trig, thumb, tag_zh], ...] 条目（img 实拍/卡面配图地址；thumb 无实拍时的地图位置示意图地址；空串表示没有；trig 逐条触发条件，空串表示用分类级；tag_zh 条目彩色来源/类型标签）
  u: {分类slug: {intro_zh/how_zh/tip_zh}}  类说明
  l: [[中文地名, x, y], ...]               附近地名参考点

同时导出 pinyin.json（搜索用拼音索引）：
  g: {分类/大类slug: [全拼, 首字母]}
  t: [[名称全拼, 名称首字母, 区域全拼, 区域首字母], ...] 与 data.json 的 t 一一对应

最后调用 tools/build_ime.py 生成面板中文输入法用的字词索引 ime.json。
"""
import json
from pathlib import Path

from pypinyin import Style, lazy_pinyin

BASE = Path(__file__).resolve().parent.parent
DATA = BASE / "data"
MOD = Path(r"D:/game/gta/GAME/LMB/mods/scripts/random-event-tracker")


def py(text):
    """中文转小写全拼与首字母，只保留 a-z0-9。"""
    if not text:
        return ["", ""]
    full = "".join(lazy_pinyin(text))
    ini = "".join(lazy_pinyin(text, style=Style.FIRST_LETTER))
    clean = lambda s: "".join(c for c in s.lower() if c.isascii() and c.isalnum())
    return [clean(full), clean(ini)]


def main():
    # 每次导出前按 tools/build_triggers.py 重新写入逐条触发条件与分类级触发方式
    import build_triggers
    build_triggers.main()
    import patch_randy
    patch_randy.main()
    import patch_missions
    patch_missions.main()
    import zh_localize
    zh_localize.main()
    d = json.loads((DATA / "tasks.json").read_text(encoding="utf-8"))
    guides = json.loads((DATA / "guides_zh.json").read_text(encoding="utf-8"))
    buckets = d.get("buckets", [])
    groups = d.get("groups", [])
    bi = {b["slug"]: i for i, b in enumerate(buckets)}
    gi = {g["slug"]: i for i, g in enumerate(groups)}
    images = json.loads((DATA / "gta6map_images.json").read_text(encoding="utf-8"))
    img_photo = images.get("photo", {})
    img_thumb = images.get("thumb", {})

    # 配图来源是 gta6map.io 的 location 页：photo 是实拍/卡面图，thumb 是同一位置的地图截图。
    # 所有分类都导出：有实拍用实拍；没有实拍的用地图缩略图当“位置示意”；两者都没有就留空（不画图框）。
    # mk_<id> 和 gta6map 事件 id 直接用条目 id；g6h_ 来自 GTA6Help，原站没有对应图。
    def img_key(task):
        tid = task["id"]
        if tid.startswith("g6h_"):
            return ""
        if tid.startswith("mk_"):
            return tid[3:]
        return tid

    def img_of(task):
        if task.get("photo_override"):
            return task["photo_override"]
        key = img_key(task)
        return (img_photo.get(key) or "") if key else ""

    def thumb_of(task):
        if task.get("thumb_override"):
            return task["thumb_override"]
        if img_of(task):
            return ""
        key = img_key(task)
        # 非 g6h 地图点位在原站都有按标记 id 生成的地图缩略图，作为最后兜底（实测非列表页点位也存在）
        return (img_thumb.get(key) or f"https://gta6map.io/images/map-thumb/{key}.webp") if key else ""

    labels = json.loads((DATA / "gta6map_labels.json").read_text(encoding="utf-8"))
    lzh = json.loads((DATA / "labels_zh.json").read_text(encoding="utf-8"))
    lab = [[lzh[lb["n"]], round(lb["x"]), round(lb["y"]), lb["n"]] for lb in labels if lb.get("n") in lzh]
    # 英文版补充：英文名/地区英文/英文正文/英文分类说明（t[13]=desc_en, t[14]=area_en）
    en_path = DATA / "english_extra.json"
    en_extra = json.loads(en_path.read_text(encoding="utf-8")) if en_path.exists() else {}
    en_g = en_extra.get("g_en", {})
    en_u = en_extra.get("u_en", {})
    en_desc = en_extra.get("t_desc_en", {})
    en_area_map = {v: k for k, v in lzh.items()}
    guides_out = {}
    for k, v in guides.items():
        item = dict(v)
        item.update(en_u.get(k, {}))
        guides_out[k] = item
    out = {
        "b": [[b["slug"], b["name_zh"]] for b in buckets],
        "g": [[g["slug"], bi.get(g.get("bucket"), 0), g["name_zh"], g.get("total", 0), en_g.get(g["slug"], "")] for g in groups],
        "t": [[t["id"], gi[t["group"]], t["name_zh"], t.get("area_zh", ""), t.get("desc_zh", ""),
               round(t["x"]), round(t["y"]), t.get("name_en", ""), t.get("note", ""), img_of(t),
               t.get("trig_zh", ""), thumb_of(t), t.get("tag_zh", ""),
               en_desc.get(t["id"], ""), en_extra.get("t_area_en", {}).get(t["id"], "") or en_area_map.get(t.get("area_zh", ""), "")]
               for t in d["tasks"]],
        "u": guides_out,
        "l": lab,
    }
    text = json.dumps(out, ensure_ascii=False, separators=(",", ":"))
    for dest in (MOD / "data.json", BASE / "tracker" / "data.json"):
        dest.write_text(text, encoding="utf-8")
        print("wrote", dest, len(text), "bytes")

    pygroups = {g["slug"]: py(g["name_zh"]) for g in groups}
    pygroups.update({b["slug"]: py(b["name_zh"]) for b in buckets})
    pyout = {
        "g": pygroups,
        "t": [py(t["name_zh"]) + py(t.get("area_zh", "")) for t in d["tasks"]],
    }
    pytext = json.dumps(pyout, ensure_ascii=False, separators=(",", ":"))
    for dest in (MOD / "pinyin.json", BASE / "tracker" / "pinyin.json"):
        dest.write_text(pytext, encoding="utf-8")
        print("wrote", dest, len(pytext), "bytes")

    # 顺带生成面板中文输入法字词索引 ime.json（tools/build_ime.py）
    import build_ime
    build_ime.main()


if __name__ == "__main__":
    main()
