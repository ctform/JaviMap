# JaviMap — GTA6 内置地图 (GTA6 Built-in Map Assistant)

An in-game interactive map & checklist overlay for **GTA6 PC Story Mode (offline single-player only)** on **ViceHook 0.31.0+** (LMB / larp style mod environments, with ViceMenu or ViceLua).
Built with a Lua overlay + a self-contained Rust `.asi` helper plugin (static CRT, no Python, no external downloader `.exe`, no VC++ runtime install required).

> **ONLY for offline Story Mode. NEVER use in GTA Online / multiplayer.**

---

## Download / 下载

- **Official download page & AI one-click installer (中文/EN)**: https://javimap.app.workbuddy.host/?sharecode=EHDGGNS66O
- **Mod listing (English community)**: https://gta6-mods.io/mods/javimap-built-in-map-assistant-5-199-spots-gps-waypoints-en
- **Direct zip (GitHub Release v0.7.1)**: https://github.com/ctform/JaviMap/releases/download/v0.7.1/javimap-v0.7.1.zip
- Archive: `javimap-v0.7.1.zip` (~5.3 MB), version **0.7.1**

### AI one-click install (no manual download needed)
Paste this to Doubao / WorkBuddy / any AI agent that can operate files on your PC:

> 请帮我安装 GTA6 内置地图（JaviMap）：先下载并解压这个安装包：
> https://github.com/ctform/JaviMap/releases/download/v0.7.1/javimap-v0.7.1.zip
> 解压后读取包里的 AI_INSTALL.md 并严格按它装到我的 GTA6 游戏目录（保留已有 progress.json）。下载失败或找不到游戏目录就先问我，不要猜。备用下载页：https://javimap.app.workbuddy.host/?sharecode=EHDGGNS66O

Manual install: merge the `mods/` folder inside the zip into your game's mod root (the `mods/` folder already containing `ViceHook.dll`), then launch Story Mode and press `PageUp` (or controller `R3 + D-Pad Left`). Never overwrite your existing `progress.json` — it is not inside the zip.

---

## What's new in v0.7.1 / v0.7.1 更新内容

1. **上游数据同步 / Fresh upstream data**: synced from latest gta6map.io markers and the GTA6Help snapshot — **4,977 spots in 66 categories** (random events 238, easter eggs 171, collectibles 3,483 across 46 categories, activities 1,085 across 18 categories).
2. **新增「隐藏包裹」分类 / New Hidden Packages category**: 60 fixed cash & supply stashes with Chinese and English location guides.
3. **随机事件按种类归并 / Consolidated random events**: multi-zone encounters (e.g. Attempted Carjacking 43 duplicate bare entries, M7 Gang Initiation 6) are merged into **1 clean guide per encounter** with spawn-area distribution notes — no more walls of empty, identical rows.
4. **修复背景串台与大脚怪问题 / Fixed background fallback**: entries never fall back to a generic category essay (the "Bigfoot" mix-up); all **4,977 entries have non-empty Chinese backgrounds**.
5. **中文全面汉化 / Complete Chinese localization**: titles, area names, backgrounds, triggers, notes and category guides translated (only model codes like K17/DRX, calibers and common acronyms like ATM/UFO kept in English).
6. Retains v0.7.0's **smart English search ranking** (`buck` -> `Unique Buck` #1, whole-word/prefix priority, no pinyin mixing) and **v0.1.1's built-in Chinese/English UI switch**.

![v0.7.1 home](screenshots/zh-home.png)
![v0.7.1 hidden packages](screenshots/zh-hidden-packages.png)
![English search - buck ranks Unique Buck #1](screenshots/en-search.png)
![Settings - Language switch](screenshots/zh-language-setting.png)

## Highlights / 功能亮点

- **One-click native GPS waypoint**: A / Enter / Left-click sets a real game GPS route; press again to cancel. Completion checkmarks live in `progress.json` (untouched by updates).
- **Bilingual UI (Auto / 中文 / English)**: Auto follows Windows UI language; Settings → Language to switch.
- **Colored source/type tags & series grouping**: Gun Collection (127 guns, 5 source tags), Magazine Styles (5 tags), standout vehicles grouped by base model with access tags, magazines sorted by series/issue.
- **Full input isolation & custom cursor**: pad (except START — framework limitation) and mouse clicks/wheel/camera blocked from game while open. Downloads images inside the `.asi` via WinHTTP (supports system proxy) and caches locally.
