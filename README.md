# JaviMap — GTA6 内置地图 (GTA6 Built-in Map Assistant)

An in-game interactive map & checklist overlay for **GTA6 PC Story Mode (offline single-player only)** on **ViceHook 0.31.0+** (LMB / larp style environments, with ViceMenu or ViceLua).
Built with a Lua overlay + a self-contained Rust `.asi` helper plugin (static CRT, no Python, no external downloader `.exe`, no VC++ runtime install required).

> **ONLY for offline Story Mode. NEVER use in GTA Online / multiplayer.**

## Download / 下载

- **Official download page & AI one-click installer (中文/EN)**: https://javimap.app.workbuddy.host/?sharecode=EHDGGNS66O
- **Mod listing (English community)**: https://gta6-mods.io/mods/javimap-built-in-map-assistant-5-199-spots-gps-waypoints-en
- **Direct zip (GitHub Release v0.7.2)**: https://github.com/ctform/JaviMap/releases/download/v0.7.2/javimap-v0.7.2.zip
- Archive: `javimap-v0.7.2.zip` (~6.3 MB), version **0.7.2**

### AI one-click install
Paste to any AI agent that can operate files on your PC:

> 请帮我安装 GTA6 内置地图（JaviMap）：先下载并解压这个安装包：
> https://github.com/ctform/JaviMap/releases/download/v0.7.2/javimap-v0.7.2.zip
> 解压后读取包里的 AI_INSTALL.md 并严格按它装到我的 GTA6 游戏目录（保留已有 progress.json）。下载失败或找不到游戏目录就先问我，不要猜。备用下载页：https://javimap.app.workbuddy.host/?sharecode=EHDGGNS66O

## What's new in v0.7.2 / 更新内容

1. **任务与收车清单全面核对 / Mission & vehicle-quest audit**:
   - **Randy's 17-car wish list fully completed**: adds **Grotti Itali RSX** and 5 other missing street-spawn models with all official spawn coordinates (tagged Fixed Spot / Street Spawn / Mission Car), plus a verified **Boone Speedway trailer trick** for spawning a standard Thrax early. Explains exactly why Dalton Island (Truffade Thrax) is empty until the Mansion Thrax chain conditions are met.
   - **Moses's jobs**: separates the **6-car chain** (keypad 2727) from the **bonus motorcycle** request (requires main mission Afternoon Delight), and lists reward car coordinates.
   - **Wyman's 15 locations are PARTS, not cars!** Renamed and tagged by restoration model with Ultimate Edition & order notes.
   - Corrected **NoFlushers QR codes** (15 markers, scan 10), **1010 Murals** (Snapmatic contract + regular camera photo), **Kitty Litter Labs** (explosion rules & Tyrone's W-10 reward chain), and removed a stray mis-placed Kenton marker (41 official items).
2. **UX upgrades**: reopening the panel jumps straight back to your **active destination's list entry** (even after pressing B or hiding); **left stick** scrolls lists too; lists and category grids **wrap around** end-to-start.
3. **Data & localization**: **4,984 spots in 66 categories** (random events 238, easter eggs 171, collectibles 3,482 / 46 categories, activities 1,093 / 18 categories). Complete Chinese localization with zero empty Chinese backgrounds and verified weapon caliber strings; smart English search.

![Randy 17-car wishlist](screenshots/zh-randy-wishlist.png)
![v0.7.2 home](screenshots/zh-home.png)
![English search](screenshots/en-search.png)

## Highlights / 功能亮点

- One-click native GPS waypoint (press again to cancel); completion checkmarks saved in `progress.json` (never overwritten on upgrade).
- Bilingual UI (`Auto` follows Windows display language); English search ranking + Chinese pinyin IME.
- Colored tags & series grouping; full controller/mouse input isolation (**START cannot be intercepted**).
