# JaviMap — GTA6 内置地图 (GTA6 Built-in Map Assistant)

An in-game interactive map & checklist overlay for **GTA6 PC Story Mode (offline single-player only)** on **ViceHook 0.31.0+** (LMB / larp / VODKA style mod environments).
Built with a Lua overlay and a Rust `.asi` helper plugin. VODKA uses the accompanying `javimap-raw-reader.exe` for mouse input. Both are built from the included Rust source.

> **ONLY for offline Story Mode. NEVER use in GTA Online / multiplayer.**

---

## Download / 下载

- **Official download page & AI one-click installer (中文/EN)**: https://javimap.app.workbuddy.host/?sharecode=EHDGGNS66O
- **Mod listing (English community)**: https://gta6-mods.io/mods/javimap-built-in-map-assistant-5-199-spots-gps-waypoints-en
- **Direct zip (GitHub Release)**: https://github.com/ctform/JaviMap/releases/download/v0.7.0/javimap-v0.7.0.zip
- Archive: `javimap-v0.7.0.zip` (~5.6 MB), version **0.7.0**

### AI one-click install (no manual download needed)
Paste this to Doubao / WorkBuddy / any AI agent that can operate files on your PC:

> 请帮我安装 GTA6 内置地图（JaviMap）：先下载并解压这个安装包：
> https://github.com/ctform/JaviMap/releases/download/v0.7.0/javimap-v0.7.0.zip
> 解压后读取包里的 AI_INSTALL.md 并严格按它装到我的 GTA6 游戏目录。下载失败或找不到游戏目录就先问我，不要猜。备用下载页：https://javimap.app.workbuddy.host/?sharecode=EHDGGNS66O

Manual install: merge the `mods/` folder inside the zip into your game's mod root (the folder already containing `ViceHook.dll` / `mods/scripts`), then launch Story Mode and press `PageUp` (or controller `R3 + D-Pad Left`).

---

## Highlights / 功能亮点

1. **One-click in-game GPS waypoint / 游戏内一键设地图目的地**: pick any entry and press A / Enter / Left-click — it places a native game GPS waypoint (press again to cancel). Manual completion checkmarks, filter by To do / Done, progress saved in `progress.json` (independent of game saves).
2. **Bilingual in-game UI (中文 / English)**: **Settings → Language** cycles `Auto → 中文 → English`. **Auto follows your Windows display language**. English mode translates UI, 65 categories, guides, colored tags, hints and uses official English item names & descriptions.
3. **Smart English search & Chinese pinyin IME (v0.7.0 improved)**: English search ranks whole-word and title-prefix matches in English names first (searching `buck` puts `Unique Buck` right at the top, not 20 `Buckingham` cars), deduplicates repeated names across top slots, shows English-only hints, and supports direct keyboard typing or **Ctrl+V paste**. Chinese mode has built-in pinyin candidate selection + Ctrl+V paste.
4. **Full content library**: **5,199** entries in **65** categories — 635 random events, 142 easter eggs, 3,340 collectibles, 1,082 activities; 4,734 entries with images (cached locally on first view via WinHTTP inside the plugin).
5. **Colored source/type tags & series grouping**: Gun Collection is one category (127 guns) with 5 source tags; Magazine Styles is one category (45 magazines) with 5 cosmetic tags; same car base models and same magazine issues sit next to each other.
6. **Full input isolation & mouse support**: while open, game pad buttons (except START) and mouse clicks/wheel/camera are blocked from the game — no accidental gunshots. Custom cursor with left-click, right-click back, wheel scroll. Xbox / PlayStation button prompts auto-switch.

![English search - buck ranks Unique Buck #1](screenshots/en-search.png)
![English UI - Gun Collection source tags](screenshots/en-gun-tags.png)
![English UI - Home](screenshots/en-home.png)
![Settings - Language switch](screenshots/zh-language-setting.png)

## Controls / 操作

| Action | Keyboard | Controller | Mouse |
| --- | --- | --- | --- |
| Toggle panel | `PageUp` (or configured chord) | `R3 + D-Pad Left` (`rs+left`, default) | — |
| Navigate | `Arrows` / `Q E` tabs | D-Pad / Left stick, `LB RB` tabs | Left-click |
| Set / clear GPS waypoint | `Enter` | `A` | Left-click entry |
| Mark done / undo | `Space` | Hold `A` / `Space` or detail button | Detail Done button |
| Search | `F` (English letters directly in English mode; pinyin IME in Chinese) | `X` / button | Click search box |
| Random pick | `R` | `Y` | Random Pick tab |
| Back / close | `Esc` / `PageUp` | `B` | Right-click |

Known limits: controller `START` is not interceptable by the framework and opens the game's pause menu (use `PageUp` or `R3 + D-Pad Left` to close). 465 GTA6Help-sourced entries have English text only (source site has no location images for them).

## Compatibility & Runtime

- Requires **ViceHook ≥ 0.31.0**. Built and tested on **0.31.0**.
- For VODKA, keep `javimap-raw-reader.exe` beside `gta6-map-pad-hold.asi`. See [my VODKA input notes](docs/vodka-mouse-input.md) for installation, limitations and testing.
- Menu folder `mods/scripts/random-event-tracker` and task IDs are stable across versions so existing `progress.json` is preserved on upgrades.

## Source Layout / 目录结构

- `src/lua/random-event-tracker/` — `main.lua` (all panel logic, UI, IME, i18n, search), `manifest.ini`, `panel_cfg.json`
- `src/padhold/` — Rust `.asi` plugin source (gamepad hold, mouse input isolation, Raw Input cursor thread, WinHTTP image cache worker, clipboard & system locale bridge)
- `tools/` — data pipeline & Lua/JSON export scripts (reference)

Data compiled from public community resources (gta6map.io, GTA6Help data, GTAVIMap, GTA VI Landmarks Data) with Chinese translation and manual curation. Unofficial fan project, not affiliated with Rockstar Games.
