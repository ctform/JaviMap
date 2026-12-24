# -*- coding: utf-8 -*-
"""生成面板中文输入法用的字词索引 ime.json。

c: {拼音: 汉字串}      单字候选：GB2312 全部汉字 + 内容库出现过的字；多音字每个读音都收，
                        同一拼音内按内容库字频、再按 GB 顺序排
w: [[拼音, 词, 权重], ...]  词组候选：jieba 开源词频表的高频词 + 内容库文本切出的词 +
                        条目名称里的 2~4 字片段；按权重从高到低，Lua 侧每个拼音最多取前几个

词频表 tools/jieba_dict.txt 来自 jieba（MIT）的 dict.txt；缺失时只用内容库自身生成。
"""
import json
import re
from collections import Counter
from pathlib import Path

from pypinyin import Style, lazy_pinyin, pinyin

BASE = Path(__file__).resolve().parent.parent
DATA = BASE / "data"
TOOLS = BASE / "tools"
MOD = Path(r"D:/game/gta/GAME/LMB/mods/scripts/random-event-tracker")

CJK = re.compile(r"[\u4e00-\u9fff]+")
STOP_EDGE = set("的里了在是与和之及或等个一这那为是有中上下后前内外时")
GEN_WORDS = 8000      # 通用高频词最多取多少
MAX_WORDS_PER_PY = 6  # 每个拼音最多保留几个词
MAX_WORDS = 26000     # 词条总数上限


def clean_py(s):
    return "".join(c for c in s.lower() if "a" <= c <= "z")


def gb_chars():
    out = []
    for hi in range(0xB0, 0xF8):
        for lo in range(0xA1, 0xFF):
            try:
                ch = bytes([hi, lo]).decode("gb2312")
            except UnicodeDecodeError:
                continue
            if "\u4e00" <= ch <= "\u9fff":
                out.append(ch)
    return out


def load_jieba():
    p = TOOLS / "jieba_dict.txt"
    freq = {}
    if not p.exists():
        return freq
    for line in p.read_text(encoding="utf-8", errors="ignore").splitlines():
        parts = line.split()
        if len(parts) < 2:
            continue
        w, f = parts[0], parts[1]
        if not (2 <= len(w) <= 6) or not CJK.fullmatch(w) or not f.isdigit():
            continue
        freq[w] = int(f)
    return freq


def main():
    d = json.loads((DATA / "tasks.json").read_text(encoding="utf-8"))
    buckets = d.get("buckets", [])
    groups = d.get("groups", [])
    tasks = d["tasks"]

    # 文本与权重
    texts = []
    for t in tasks:
        texts.append((t.get("name_zh", ""), 3))
        if t.get("area_zh"):
            texts.append((t["area_zh"], 2))
        if t.get("desc_zh"):
            texts.append((t["desc_zh"], 1))
        if t.get("note"):
            texts.append((t["note"], 1))
    for g in groups:
        texts.append((g.get("name_zh", ""), 2))
    for b in buckets:
        texts.append((b.get("name_zh", ""), 2))

    jieba = load_jieba()
    max_word_len = 6

    char_freq = Counter()
    word_data = Counter()
    for text, w in texts:
        for ch in text:
            if "\u4e00" <= ch <= "\u9fff":
                char_freq[ch] += w
        for seg in CJK.findall(text):
            # 正向最大匹配切 jieba 词
            i, n = 0, len(seg)
            while i < n:
                hit = None
                for ln in range(min(max_word_len, n - i), 1, -1):
                    sub = seg[i:i + ln]
                    if sub in jieba:
                        hit = sub
                        break
                if hit:
                    word_data[hit] += w
                    i += len(hit)
                else:
                    i += 1

    # 条目名称 / 区域 / 分类名里的 2~4 字片段（专有名词补缺，如"特警""突袭"）
    frag = Counter()
    for t in tasks:
        for key, w in (("name_zh", 3), ("area_zh", 2)):
            val = t.get(key, "")
            if not val:
                continue
            for seg in CJK.findall(val):
                for ln in (2, 3, 4):
                    for i in range(len(seg) - ln + 1):
                        sub = seg[i:i + ln]
                        if sub[0] in STOP_EDGE or sub[-1] in STOP_EDGE:
                            continue
                        frag[sub] += w
    for g in groups:
        for seg in CJK.findall(g.get("name_zh", "")):
            for ln in (2, 3, 4):
                for i in range(len(seg) - ln + 1):
                    sub = seg[i:i + ln]
                    if sub[0] in STOP_EDGE or sub[-1] in STOP_EDGE:
                        continue
                    frag[sub] += 2
    for b in buckets:
        for seg in CJK.findall(b.get("name_zh", "")):
            for ln in (2, 3, 4):
                for i in range(len(seg) - ln + 1):
                    sub = seg[i:i + ln]
                    if sub[0] in STOP_EDGE or sub[-1] in STOP_EDGE:
                        continue
                    frag[sub] += 2

    # 合并词表：优先数据相关词，通用高频词只保留分数很低的一层
    word_score = {}
    for w, c in word_data.items():
        word_score[w] = c * 100 + min(jieba.get(w, 0), 99)
    for w, c in frag.items():
        s = c * 40 + (200 if w in jieba else 0)
        if s > word_score.get(w, 0):
            word_score[w] = s
    gen = sorted(jieba.items(), key=lambda kv: -kv[1])[:GEN_WORDS]
    for w, f in gen:
        s = min(f, 99)
        if s > word_score.get(w, 0):
            word_score[w] = s

    # 转拼音、去重、按拼音分组限量
    by_py = {}
    seen = set()
    for w, sc in word_score.items():
        if not (2 <= len(w) <= 6) or not CJK.fullmatch(w):
            continue
        py = clean_py("".join(lazy_pinyin(w)))
        if not py:
            continue
        key = (py, w)
        if key in seen:
            continue
        seen.add(key)
        by_py.setdefault(py, []).append((sc, w))
    words = []
    for py, arr in by_py.items():
        arr.sort(key=lambda x: (-x[0], -len(x[1]), x[1]))
        for sc, w in arr[:MAX_WORDS_PER_PY]:
            words.append((py, w, sc))
    words.sort(key=lambda x: (-x[2], x[0], x[1]))
    words = words[:MAX_WORDS]

    # 单字表：GB2312 全部汉字 + 数据出现的汉字
    gb = gb_chars()
    gb_rank = {ch: i for i, ch in enumerate(gb)}
    chars = set(gb) | set(char_freq)
    by_char_py = {}
    for ch in chars:
        if not ("\u4e00" <= ch <= "\u9fff"):
            continue
        readings = pinyin(ch, style=Style.NORMAL, heteronym=True, errors="ignore")
        rs = []
        if readings:
            for r in readings[0]:
                r = clean_py(r)
                if r and r not in rs:
                    rs.append(r)
        for r in rs:
            by_char_py.setdefault(r, []).append(ch)
    c_out = {}
    for py, arr in by_char_py.items():
        arr.sort(key=lambda ch: (-char_freq.get(ch, 0), gb_rank.get(ch, 99999)))
        c_out[py] = "".join(arr)

    out = {
        "c": c_out,
        "w": [[py, w, sc] for py, w, sc in words],
    }
    text = json.dumps(out, ensure_ascii=False, separators=(",", ":"))
    for dest in (MOD / "ime.json", BASE / "tracker" / "ime.json"):
        dest.write_text(text, encoding="utf-8")
        print("wrote", dest, len(text), "bytes", "chars", sum(len(v) for v in c_out.values()), "words", len(words))
    # 自检
    for probe in ("te", "tejing", "gongyu", "shouji"):
        cs = c_out.get(probe, "")
        ws = [w for py, w, _ in words if py == probe][:6]
        pref = [w for py, w, _ in words if py.startswith(probe)][:6]
        print("  probe", probe, "chars=", cs[:12], "exact=", ws, "prefix=", pref)


if __name__ == "__main__":
    main()
