-- GTA6 内置地图（JaviMap · 加威出品）· 单文件 Lua 模组（ViceHook overlay 自绘，不依赖外部进程）
-- 呼出键默认 R3（rs，右摇杆按下）+ 十字键左，可在 panel_cfg.json 用 {"chord":"rs+left"} 改；不要用含 Y 的组合（车内下车）或 ls+rs（特殊能力）
-- 面板打开期间用 vh.input_owner 接管输入，面板交互用十字键 / 双摇杆 / A / B / X / Y / LB / RB / LT / RT；
-- 手柄提示文字随 vh.pad().kind 实时切换（Xbox / PlayStation；其他手柄可在 panel_cfg.json 用 pad_style 指定 xbox / playstation / switch）
-- 数据：data.json（内容库 + 类说明 + 地名），进度：progress.json（都放在模组目录里）

local OWNER_NAME = "gta6-map-panel"
local OWNER_BLOCK = "keyboard,pad,mouse"
local CFG_FILE = "panel_cfg.json"
local DATA_FILE = "data.json"
local PINYIN_FILE = "pinyin.json"
local IME_FILE = "ime.json"
local CLIP_FILE = "clip.txt"
local PROGRESS_FILE = "progress.json"
-- 通知宿主插件（gta6-map-pad-hold.asi）在面板打开期间 holdGamePad 保留整个手柄；
-- Lua 侧只能挡十字键 / A / B，摇杆、LB/RB/X/Y、扳机得靠插件。
local EVENT_PANEL = "gta6map:panel"
-- 键盘开关键，取 VH 留给模组的空闲键（F5~F10 被 larp/VODKA 等占用，F1~F3、F7~F9 是 VIctory 的）
local TOGGLE_KEY = "PAGEUP"

-- ================= 颜色（0xRRGGBBAA） =================
local C = {
  BG1 = 0x1C0D31F6, BG2 = 0x120E22F5, CARD_DARK = 0x140F26D0,
  WHITE = 0xFFFFFFFF, TEXT = 0xF5F2FAFF, TEXT2 = 0xCFC8DDFF, TEXT3 = 0xA39BB8FF,
  CHAMP = 0xFFF9CBFF, PINK = 0xFD5C88FF, PINKS = 0xFFB2C6FF, ORANGE = 0xFF954CFF,
  GOLD = 0xFFC46BFF, TEAL = 0x91DFECFF, VIOLET = 0x8A3DC1FF, MAGENTA = 0xDB35BBFF,
  OCEAN = 0x3D5FCDFF, GREEN = 0x7BE08AFF, RED = 0xFF8A7AFF, LEMON = 0xFFFF7EFF,
}
local function al(c, a) return (c - (c % 256)) + a end

local BCOL = {
  random = { c1 = C.PINK, c2 = C.ORANGE, glyph = "事", sub = "路边偶遇、突发案件与限时插曲" },
  egg = { c1 = C.VIOLET, c2 = C.MAGENTA, glyph = "蛋", sub = "藏在角落里的神秘事件与彩蛋" },
  collectible = { c1 = C.OCEAN, c2 = C.TEAL, glyph = "集", sub = "散落全图的收集物与独特物品" },
  activity = { c1 = C.ORANGE, c2 = C.LEMON, glyph = "玩", sub = "小游戏、竞速、跳伞与街头挑战" },
}

local DIRS = { "北", "东北", "东", "东南", "南", "西南", "西", "西北" }

-- ================= 手柄按键提示（实时映射） =================
-- vh.pad().kind 给出 "xbox" / "playstation" / "other"（最近使用的手柄）。
-- panel_cfg.json 的 pad_style 可强制 xbox / playstation / switch（默认 auto，跟随 kind；other 按 xbox 显示）。
-- 测试钩子：控制台 lua @random-event-tracker MAP_PAD_FORCE="playstation" 可临时强制提示风格。
local PAD_STYLE_CFG = "auto"
local PAD_KIND = "xbox"
local chord_keys = { "rs", "left" }
MAP_PAD_FORCE = nil
local PAD_LABELS = {
  xbox = { a = "A", b = "B", x = "X", y = "Y", lb = "LB", rb = "RB", lt = "LT", rt = "RT",
           ls = "L3", rs = "R3", start = "菜单", back = "视图",
           up = "↑", down = "↓", left = "←", right = "→", dpad = "十字键", rstick = "右摇杆" },
  playstation = { a = "×", b = "○", x = "□", y = "△", lb = "L1", rb = "R1", lt = "L2", rt = "R2",
                  ls = "L3", rs = "R3", start = "Options", back = "Share",
                  up = "↑", down = "↓", left = "←", right = "→", dpad = "十字键", rstick = "右摇杆" },
  switch = { a = "B", b = "A", x = "Y", y = "X", lb = "L", rb = "R", lt = "ZL", rt = "ZR",
             ls = "L3", rs = "R3", start = "+", back = "−",
             up = "↑", down = "↓", left = "←", right = "→", dpad = "十字键", rstick = "右摇杆" },
}
local function pad_style_key()
  local force = MAP_PAD_FORCE
  if type(force) == "string" and PAD_LABELS[force] then return force end
  if PAD_STYLE_CFG ~= "auto" and PAD_LABELS[PAD_STYLE_CFG] then return PAD_STYLE_CFG end
  if PAD_LABELS[PAD_KIND] then return PAD_KIND end
  return "xbox"
end
local function pl(btn)
  local t = PAD_LABELS[pad_style_key()] or PAD_LABELS.xbox
  return t[btn] or tostring(btn)
end

-- ================= 画布与文字工具 =================
local DW, DH = 1180, 736
local V = { k = 1, ox = 0, oy = 0, sw = 1920, sh = 1080 }
local FT = {}

local function ensure_fonts()
  if FT.done then return end
  FT.done = true
  local function f(name, weight)
    local ok, id = pcall(vh.font, name, weight)
    if ok and type(id) == "number" then return id end
    return nil
  end
  FT.reg = f("Microsoft YaHei UI", 400) or 0
  FT.bold = f("Microsoft YaHei UI", 700) or 0
  FT.num = f("Bahnschrift", 600) or 2
end

local function layout()
  local ok, sw, sh = pcall(vh.screen)
  V.raw = tostring(ok) .. ":" .. tostring(sw) .. "x" .. tostring(sh)
  if not ok or not sw or not sh then sw, sh = 1920, 1080 end
  -- 面板占屏幕 90% 宽 / 88% 高以内，按实际游戏分辨率等比缩放并居中
  local k = math.min(sw * 0.90 / DW, sh * 0.88 / DH)
  V.sw, V.sh, V.k = sw, sh, k
  V.ox = (sw - DW * k) / 2
  V.oy = (sh - DH * k) / 2
end

local function P(px) return (V.ox + px * V.k) / V.sw end
local function Q(py) return (V.oy + py * V.k) / V.sh end
local function DX(px) return px * V.k / V.sw end
local function DY(py) return py * V.k / V.sh end
local function FS(px) return px * V.k / V.sh end

local function grad(x, y, w, h, c1, c2, across, radius, line)
  vh.draw.gradient(P(x), Q(y), DX(w), DY(h), c1, c2, across or false,
    radius and FS(radius) or 0, line and FS(line) or 0)
end

local function solid(x, y, w, h, c, radius)
  vh.draw.gradient(P(x), Q(y), DX(w), DY(h), c, c, false,
    radius and FS(radius) or 0, 0)
end

local function outline(x, y, w, h, c, radius, thick)
  vh.draw.gradient(P(x), Q(y), DX(w), DY(h), c, c, false,
    radius and FS(radius) or 0, FS(thick or 1))
end

local function txt(s, x, y, size, color, align, font)
  if s == nil then return end
  s = tostring(s)
  if s == "" then return end
  vh.draw.text(s, P(x), Q(y), FS(size), color, align or 0, font or FT.reg)
end

local function cw(cp)
  if cp < 128 then return 0.56 end
  return 1.0
end

local function units(s)
  if not s or s == "" then return 0 end
  local u = 0
  for _, cp in utf8.codes(s) do u = u + cw(cp) end
  return u
end

local function wrap_lines(text, max_units)
  local lines = {}
  if not text or text == "" then return lines end
  local src = text .. "\n"
  for para in src:gmatch("(.-)\n") do
    if para == "" then
      lines[#lines + 1] = ""
    else
      if para:find("[\228-\233][\128-\191][\128-\191]") == nil then
        -- 纯英文/ASCII：按单词在空格处折行，避免英文词中间断开
        local line, lw = "", 0
        for word in para:gmatch("%S+") do
          local ww = units(word)
          if line ~= "" and lw + 0.56 + ww > max_units then
            lines[#lines + 1] = line
            line, lw = word, ww
          else
            line = (line == "") and word or (line .. " " .. word)
            lw = lw + (lw > 0 and 0.56 or 0) + ww
          end
          while units(line) > max_units and units(line) > 4 do
            -- 极长单词兜底按字符截断，防溢出
            local cut = ""
            for _, cp in utf8.codes(line) do
              if units(cut .. utf8.char(cp)) > max_units then break end
              cut = cut .. utf8.char(cp)
            end
            lines[#lines + 1] = cut
            line = (string.sub(line, #cut + 1)):gsub("^%s+", "")
          end
        end
        if line ~= "" then lines[#lines + 1] = line end
      else
        local buf, w = {}, 0
        for _, cp in utf8.codes(para) do
          local c = cw(cp)
          if w + c > max_units and #buf > 0 then
            lines[#lines + 1] = table.concat(buf)
            buf, w = {}, 0
          end
          buf[#buf + 1] = utf8.char(cp)
          w = w + c
        end
        if #buf > 0 then lines[#lines + 1] = table.concat(buf) end
      end
    end
  end
  return lines
end

-- 画一段自动换行的文字，返回画完后的 y（设计像素）
local function draw_para(text, x, y, w, max_y, size, color, font, lh)
  if not text or text == "" then return y end
  local max_units = math.max(4, math.floor(w / size))
  local lines = wrap_lines(text, max_units)
  lh = lh or (size * 1.5)
  for _, ln in ipairs(lines) do
    if max_y and y + lh > max_y + 2 then break end
    if ln ~= "" then txt(ln, x, y, size, color, 0, font) end
    y = y + lh
  end
  return y
end

local function draw_section(title, body, x, y, w, max_y, color)
  if not body or body == "" then return y end
  if y + 22 > max_y then return max_y end
  solid(x, y + 3, 3.5, 13, color, 2)
  txt(title, x + 11, y, 13, color, 0, FT.bold)
  y = y + 23
  y = draw_para(body, x, y, w, max_y, 12.5, C.TEXT, FT.reg, 19)
  return y + 9
end

local function draw_pill(x, y, text, size, bg, fg, h)
  h = h or 24
  local w = units(text) * size + size * 1.6
  solid(x, y, w, h, bg, h / 2)
  txt(text, x + w / 2, y + (h - size) / 2 - 1, size, fg, 1, FT.bold)
  return x + w + 8
end

-- 条目 tag 配色（来源、造型类型、安保强度、动物类型、驾驶权限）
local TAG_STYLE = {
  ["野外拾取"] = { 0x7BE08A28, C.GREEN }, ["枪店购买"] = { 0xFF954C2E, C.ORANGE },
  ["帮派据点"] = { 0xFF8A7A2A, C.RED }, ["特殊条件"] = { 0xDB35BB38, 0xF0A8FFFF },
  ["任务获取"] = { 0x3D5FCD45, C.TEAL },
  ["杰森发型"] = { 0x91DFEC24, C.TEAL }, ["杰森胡子"] = { 0x7BE08A24, C.GREEN },
  ["露西娅发型"] = { 0xFD5C8832, C.PINKS }, ["露西娅妆容"] = { 0xFFC46B2A, C.GOLD },
  ["纹身"] = { 0x8A3DC145, 0xD6A8FFFF },
  ["安保高"] = { 0xFF8A7A2A, C.RED }, ["安保中"] = { 0xFF954C2E, C.ORANGE }, ["安保低"] = { 0x7BE08A28, C.GREEN },
  ["哺乳"] = { 0x91DFEC24, C.TEAL }, ["爬行"] = { 0x7BE08A24, C.GREEN }, ["鸟类"] = { 0xFFFF7E24, C.LEMON },
  ["直接开"] = { 0x7BE08A28, C.GREEN }, ["已上锁"] = { 0xFF954C2E, C.ORANGE }, ["需克隆器"] = { 0xFF8A7A2A, C.RED },
  ["固定车位"] = { 0x7BE08A28, C.GREEN }, ["刷街车型"] = { 0xFF954C2E, C.ORANGE },
  ["任务专属"] = { 0xDB35BB38, 0xF0A8FFFF }, ["任务关联"] = { 0x3D5FCD45, C.TEAL },
  ["6辆汽车序列"] = { 0x7BE08A28, C.GREEN }, ["追加摩托委托"] = { 0xFF954C2E, C.ORANGE },
  ["不羁零件"] = { 0x91DFEC24, C.TEAL }, ["利雅塔零件"] = { 0x7BE08A28, C.GREEN },
  ["曼巴零件"] = { 0xFF954C2E, C.ORANGE }, ["组装零件"] = { 0xDB35BB38, 0xF0A8FFFF },
  ["扫10个解锁"] = { 0x91DFEC24, C.TEAL }, ["1010委托"] = { 0x91DFEC24, C.TEAL },
  ["提前获取法"] = { 0x7BE08A28, C.GREEN }, ["收藏自用参考"] = { 0x3D5FCD45, C.TEAL },
}
local function tag_colors(tag)
  local st = TAG_STYLE[tag]
  if st then return st[1], st[2] end
  return al(C.OCEAN, 0x36), C.TEXT2
end

-- ================= 数据加载 =================
local D = {
  buckets = {}, bindex = {}, groups = {}, gindex = {},
  tasks = {}, byid = {}, bygroup = {}, bucket_groups = {},
  guides = {}, labels = {}, gtotal = {}, gdone = {}, btotal = {}, bdone = {},
  top_areas = {}, total = 0, total_done = 0,
}
local S = {
  version = 3, active = nil, done = {},
  prefs = { self_marker = true, auto_waypoint = true, allow_repeat = false },
  last_selected = nil, lang_mode = "auto",
}
-- ================= 中英文界面语言（单表 LOC，避免顶层 local 超 200 上限） =================
local LOC = { SYS_LANG = "zh", LANG_MODES = { "auto", "zh", "en" }, MISSING_ZH = {} }

function LOC.has_cjk(str)
  if not str then return false end
  return string.find(str, "[\228-\233][\128-\191][\128-\191]") ~= nil
end

function LOC.refresh_sys_lang()
  local ok, raw = pcall(vh.read_file, "sys_lang.txt")
  if ok and type(raw) == "string" then
    raw = raw:gsub("%s+", ""):lower()
    if raw == "zh" or raw == "en" then LOC.SYS_LANG = raw end
  end
end
LOC.refresh_sys_lang()

function LOC.is_en()
  local m = S.lang_mode or "auto"
  if m == "en" then return true end
  if m == "zh" then return false end
  return LOC.SYS_LANG ~= "zh"
end

LOC.EN = {
  ["随机事件"] = "Random Events",
  ["彩蛋"] = "Easter Eggs",
  ["收集品"] = "Collectibles",
  ["可玩活动"] = "Activities",
  ["路边偶遇、突发案件与限时插曲"] = "Street encounters & incidents",
  ["藏在角落里的神秘事件与彩蛋"] = "Hidden mysteries & secrets",
  ["散落全图的收集物与独特物品"] = "Collectibles & unique items",
  ["小游戏、竞速、跳伞与街头挑战"] = "Minigames, races & challenges",
  ["事"] = "R",
  ["蛋"] = "E",
  ["集"] = "C",
  ["玩"] = "A",
  ["概览"] = "Overview",
  ["随机来一个"] = "Random Pick",
  ["设置"] = "Settings",
  ["首"] = "H",
  ["抽"] = "P",
  ["设"] = "S",
  ["全部"] = "All",
  ["未完成"] = "To do",
  ["已完成"] = "Done",
  ["已取消完成：%s"] = "Marked incomplete: %s",
  ["已标记完成：%s"] = "Marked done: %s",
  ["已取消目的地：%s"] = "Waypoint cleared: %s",
  ["已设目的地：%s"] = "Waypoint set: %s",
  ["没有可抽取的内容：都完成了，或到设置里允许重温"] = "Nothing left to pick — all done (allow repeat in Settings)",
  ["随机抽到：%s，已设目的地"] = "Random pick: %s — waypoint set",
  ["剪贴板没有可粘贴的文字，先在游戏外用输入法复制"] = "Clipboard has no text — copy some outside the game first",
  ["进度已重置"] = "Progress reset",
  ["无法接管输入："] = "Cannot grab input: ",
  ["被其他菜单占用"] = "held by another menu",
  ["当前目的地：%s"] = "Destination: %s",
  ["尚未设置目的地"] = "No destination set",
  ["已完成 %s / %s · %d%%"] = "Done %s / %s · %d%%",
  ["左键 点选 · 右键 返回 · PgUp / %s 开关"] = "LMB select · RMB back · PgUp / %s toggle",
  ["方向键"] = "Arrows",
  ["十字键"] = "D-Pad",
  ["右摇杆"] = "RStick",
  ["十字键/右摇杆"] = "D-Pad/RStick",
  ["菜单"] = "Menu",
  ["长按A"] = "Hold A",
  ["长按×"] = "Hold ×",
  ["长按B"] = "Hold B",
  ["回车"] = "Enter",
  ["回车/空格"] = "Enter/Spc",
  ["字母/数字"] = "A-Z/0-9",
  ["1-5/空格"] = "1-5/Spc",
  ["空格"] = "Space",
  ["选择"] = "Select",
  ["进入"] = "Open",
  ["切换标签"] = "Tabs",
  ["搜索"] = "Search",
  ["随机"] = "Random",
  ["收起"] = "Close",
  ["跳头尾"] = "Top/End",
  ["返回"] = "Back",
  ["输入"] = "Type",
  ["选字上屏"] = "Commit",
  ["换候选"] = "Candidate",
  ["完成输入"] = "Finish",
  ["取消"] = "Cancel",
  ["粘贴中文"] = "Paste text",
  ["设为目的地"] = "Set WP",
  ["标记完成"] = "Done",
  ["筛选"] = "Filter",
  ["改关键词"] = "Edit query",
  ["取消目的地"] = "Clear WP",
  ["抽一个"] = "Roll one",
  ["再抽一个"] = "Roll again",
  ["切换/确认"] = "Toggle",
  ["探索莱昂尼达"] = "Explore Leonida",
  ["共 %s 个点位的内容索引：查位置、看说明、一键设为游戏目的地。"] = "%s spots indexed: find locations, read notes, set GPS waypoints in one click.",
  ["个点位"] = "spots",
  ["已完成 %s / %s"] = "Done %s / %s",
  ["当前目的地"] = "Current destination",
  ["附近："] = "Near: ",
  ["已同步到地图"] = "Synced to map",
  ["在列表中对该条目再按一次 %s 可取消"] = "Press %s again in the list to cancel",
  ["从顶部标签进入大类，选中条目后短按 %s 即可在游戏地图上设置导航点。"] = "Pick a tab above, then press %s on an entry to set a game map waypoint.",
  ["共 %s 个点位 · %d 类 · 已完成 %s"] = "%s spots · %d groups · %s done",
  ["上下选择分类 · %s 进入列表 · %s 返回"] = "Up/Down choose · %s open · %s back",
  ["共 %s 个点位"] = "%s spots",
  ["已完成 %s"] = "Done %s",
  ["第 %d / %d 类"] = "Group %d / %d",
  ["共 %s 个点位 · 已完成 %s（%d%%）"] = "%s spots · %s done (%d%%)",
  ["主要分布："] = "Main areas: ",
  ["分布：全图各地"] = "Spread across Leonida",
  ["类说明"] = "About",
  ["触发方式"] = "How to start",
  ["提示"] = "Tips",
  ["背景"] = "Details",
  ["触发条件"] = "Conditions",
  ["补充"] = "Notes",
  ["按 %s 或回车进入本类列表，逐条查看并设为目的地。"] = "Press %s or Enter to open the list and set waypoints.",
  ["到达图中标记的位置即可触发或拾取；具体条件以游戏内提示为准。"] = "Go to the marked spot to trigger or pick it up; follow in-game prompts.",
  ["「%s」类内容，全图共 %d 个点位"] = "Category %s: %d spots across the map",
  ["搜"] = "S",
  ["打拼音选字，或首字母 / 英文 / Ctrl+V 粘贴"] = "Type English keywords, or Ctrl+V to paste",
  ["按 F 搜索 · 支持拼音选字与粘贴中文"] = "Press F to search · English & Ctrl+V supported",
  ["正在输入 · 实时筛选"] = "Typing · live results",
  ["←→ 换候选 · 1-5 / 空格上屏 · 回车完成输入 · Esc 取消"] = "←→ candidate · 1-5/Space commit · Enter done",
  ["Ctrl+V 粘贴中文 · 回车完成输入 · Esc 取消"] = "Ctrl+V paste · Enter done · Esc cancel",
  ["按 %s 修改关键词"] = "Press %s to edit query",
  ["支持拼音选字 / Ctrl+V 粘贴中文 / 首字母 / 英文名"] = "Pinyin / initials / English / Ctrl+V",
  ["没有匹配结果"] = "No matches",
  ["找到 %d 条"] = "%d found",
  ["（只显示前 200 条，继续输入可缩小范围）"] = " (top 200 shown — refine search)",
  ["没有对应候选，回车按拼音/首字母搜索"] = "No candidates — press Enter to search",
  ["输入拼音选字，或 Ctrl+V 粘贴中文"] = "Type English keywords, or Ctrl+V to paste",
  ["还没有搜索关键词"] = "No search keywords yet",
  ["例：打 tejing 选 \"特警\"；Ctrl+V 粘贴中文；也可全拼/首字母/英文"] = "Try an English name or keyword; Ctrl+V to paste",
  ["没有符合条件的条目"] = "No matching entries",
  ["换个关键词或拼音再试。"] = "Try a different keyword.",
  ["左右键切换筛选看看。"] = "Use Left/Right to switch filter.",
  [" · 本类第 %s 个"] = " · #%s in group",
  ["列表"] = "List",
  ["第 %d / %d 条"] = "Item %d / %d",
  ["没有可显示的条目"] = "Nothing to show",
  ["坐标 %.0f, %.0f"] = "Coords %.0f, %.0f",
  ["位置示意"] = "Map view",
  ["位置示意图暂不可用，稍后自动重试"] = "Map preview unavailable",
  ["配图暂不可用，稍后自动重试"] = "Image unavailable, will retry",
  ["位置图加载中…"] = "Loading map view…",
  ["配图加载中…"] = "Loading image…",
  ["目的地"] = "Target",
  ["再按 %s 取消目的地"] = "%s Clear waypoint",
  [" 设为目的地"] = " Set waypoint",
  ["已完成 · 长按 %s / 空格取消"] = "Done · hold %s undo",
  ["长按 %s / 空格 标记完成"] = "Hold %s / Space to mark done",
  ["从还没完成的条目里随机抽一条，直接设成目的地并打开它的说明。"] = "Randomly pick an unfinished spot, set its waypoint and open its details.",
  ["默认不会抽到已完成的条目；可在设置里打开“允许随机重复”。"] = "Completed spots are skipped by default (enable Allow repeat in Settings).",
  [" / 回车 / 空格  抽一个"] = " / Enter / Space  Roll",
  ["抽到后会立刻设为目的地并在游戏地图上标出，同时跳到它所在的列表。"] = "It becomes your active waypoint immediately and opens in its list.",
  ["显示偏好与进度管理"] = "Display, language and progress",
  ["自动导航点"] = "Auto GPS waypoint",
  ["设目的地时在游戏地图上放置原生导航点"] = "Place native GPS waypoint when setting destination",
  ["自己画黄点标记"] = "Custom yellow pin",
  ["额外绘制一个带名称的黄色位置标记"] = "Also draw a named yellow marker on the map",
  ["允许随机重复"] = "Allow repeat in random",
  ["随机时也允许抽到已经完成的条目"] = "Random picker can also pick completed entries",
  ["重置全部进度"] = "Reset all progress",
  ["清空完成记录和目的地，操作前会二次确认"] = "Clear completion marks and destination (asks first)",
  ["返回概览"] = "Back to overview",
  ["或按 %s 回到概览"] = "Or press %s to return to overview",
  ["开"] = "ON",
  ["关"] = "OFF",
  ["完成统计"] = "Progress",
  ["总进度 %s / %s（%d%%）"] = "Total %s / %s (%d%%)",
  ["进度存在模组目录的 progress.json，和游戏存档无关；换设备前先备份这个文件。"] = "Saved in progress.json in the mod folder — separate from game saves. Back it up before moving PCs.",
  ["重置全部进度？"] = "Reset all progress?",
  ["会清空全部完成记录，并清除当前目的地。此操作不能撤销。"] = "This clears all completion marks and your current destination. It cannot be undone.",
  ["确认重置"] = "Confirm reset",
  [" 取消"] = " Cancel",
  ["语言 / Language"] = "Language",
  ["默认跟随系统语言，按 A 或左右键切换"] = "Auto follows Windows. Press A or Left/Right",
  ["跟随系统"] = "Auto",
  ["语言已设为：跟随系统"] = "Language: Auto (system)",
  ["语言已设为：中文"] = "Language: 中文",
  ["语言已设为：English"] = "Language: English"
}

LOC.TAG_EN = {
  ["野外拾取"] = "Field Pickup",
  ["枪店购买"] = "Gun Store",
  ["帮派据点"] = "Gang Compound",
  ["特殊条件"] = "Special Condition",
  ["任务获取"] = "Mission",
  ["杰森发型"] = "Jason Hair",
  ["杰森胡子"] = "Jason Beard",
  ["露西娅发型"] = "Lucia Hair",
  ["露西娅妆容"] = "Lucia Makeup",
  ["纹身"] = "Tattoo",
  ["安保高"] = "Sec: High",
  ["安保中"] = "Sec: Med",
  ["安保低"] = "Sec: Low",
  ["哺乳"] = "Mammal",
  ["爬行"] = "Reptile",
  ["鸟类"] = "Bird",
  ["直接开"] = "Direct Drive",
  ["已上锁"] = "Locked",
  ["需克隆器"] = "Key Cloner",
  ["固定车位"] = "Fixed Spot",
  ["刷街车型"] = "Street Spawn",
  ["任务专属"] = "Mission Car",
  ["任务关联"] = "Bonus / Side Car",
  ["6辆汽车序列"] = "6-Car Chain",
  ["追加摩托委托"] = "Bonus Bike Job",
  ["不羁零件"] = "Transgressor Part",
  ["利雅塔零件"] = "Riata Part",
  ["曼巴零件"] = "Mamba Part",
  ["组装零件"] = "Kit Car Part",
  ["扫10个解锁"] = "Scan 10",
  ["1010委托"] = "1010 Contract",
  ["提前获取法"] = "Early Spawn Trick",
  ["收藏自用参考"] = "Collector Variant"
}

LOC.GROUP_EN = {
  ["random-event"] = "Random Events",
  ["easter-egg"] = "Easter Eggs",
  ["yellow-loot-box"] = "Yellow Loot Boxes",
  ["scoop-container"] = "Scoop Containers",
  ["meteorite"] = "Meteorites",
  ["safe"] = "Safes & Codes",
  ["unique-weapon"] = "Gun Collection",
  ["cocaine-flamingo"] = "Cocaine Flamingos",
  ["magazine"] = "Magazines",
  ["ahol-street-art"] = "Ahol Street Art",
  ["gold-doubloon"] = "Gold Doubloons",
  ["style-magazine"] = "Magazine Styles",
  ["kenton-treasure"] = "Kenton's Treasure",
  ["rare-animal"] = "Rare Animals",
  ["luxury-watch"] = "Luxury Watches",
  ["card-right-wing"] = "Cards · Right Wing",
  ["card-nine1nine"] = "Cards · 919",
  ["card-ed-comics"] = "Cards · Ed Comics",
  ["card-jack-of-hearts"] = "Cards · Jack of Hearts",
  ["card-legends-of-ratface"] = "Cards · Ratface Legends",
  ["waink-curiosity"] = "Waink Curiosities",
  ["underwater-discovery"] = "Underwater Discoveries",
  ["waink-landmark"] = "Waink Landmarks",
  ["card-vice-city-club-de-futbol"] = "Cards · VC Futbol Club",
  ["card-americas-next-top-hooker"] = "Cards · America's Next Top Hooker",
  ["card-los-santos-corkers"] = "Cards · LS Corkers",
  ["card-vice-city-narcos"] = "Cards · VC Narcos",
  ["card-los-santos-panic"] = "Cards · LS Panic",
  ["card-los-santos-pounders"] = "Cards · LS Pounders",
  ["card-vice-city-manatees"] = "Cards · VC Manatees",
  ["card-vice-city-flamingos"] = "Cards · VC Flamingos",
  ["card-liberty-city-swingers"] = "Cards · LC Swingers",
  ["card-liberty-city-wrath"] = "Cards · LC Wrath",
  ["card-liberty-city-penetrators"] = "Cards · LC Penetrators",
  ["souvenir-swimwear"] = "Souvenir & Swimwear Shops",
  ["waink-sculpture"] = "Waink Sculptures",
  ["kitty-litter-lab"] = "Kitty Litter Labs",
  ["card-delights"] = "Cards · Delights",
  ["noflusher-tag"] = "No Flusher Tags",
  ["wyman-car"] = "Wyman's Car Parts",
  ["other-animal"] = "Other Animals",
  ["card-backyard-wrestling"] = "Cards · Backyard Wrestling",
  ["unique-animal"] = "Unique Animals",
  ["book-swap"] = "Book Swaps",
  ["playlist"] = "Unique Playlists",
  ["mural"] = "Murals",
  ["peewee-billboard"] = "Peewee Billboards",
  ["standout-vehicle"] = "Standout Vehicles",
  ["under-the-bridge"] = "Under the Bridges",
  ["stunt-jump"] = "Stunt Jumps",
  ["basketball"] = "Basketball Hoops",
  ["race"] = "Races",
  ["drone-race"] = "Drone Races",
  ["knife-flight"] = "Knife Flights",
  ["gang-operation"] = "Gang Compounds",
  ["smash-n-grab"] = "Smash & Grab Robberies",
  ["fishing"] = "Fishing Spots",
  ["arcade"] = "Arcade Machines",
  ["base-jump"] = "Base Jumps",
  ["pool"] = "Pool Tables",
  ["shooting-range"] = "Shooting Ranges",
  ["vehicle-request-randy"] = "Randy's Vehicle Requests",
  ["meditation"] = "Meditation Spots",
  ["vehicle-request-moses"] = "Moses's Vehicle Requests",
  ["golf"] = "Golf Courses"
}
LOC.BUCKET_EN = { random = "Random Events", egg = "Easter Eggs", collectible = "Collectibles", activity = "Activities" }
LOC.TAB_GLYPH_EN = { home = "H", random = "R", egg = "E", collectible = "C", activity = "A", pick = "P", settings = "S" }
LOC.DIRS_EN = { "N", "NE", "E", "SE", "S", "SW", "W", "NW" }

function LOC.T(s0)
  if not s0 then return s0 end
  if not LOC.is_en() then return s0 end
  local v = LOC.EN[s0]
  if v then return v end
  if string.sub(s0, 1, 6) == "长按" then return "Hold " .. string.sub(s0, 7) end
  if LOC.has_cjk(s0) then LOC.MISSING_ZH[s0] = (LOC.MISSING_ZH[s0] or 0) + 1 end
  return s0
end

function LOC.TF(fmt, ...)
  return string.format(LOC.T(fmt), ...)
end

function LOC.L_tname(t)
  if not t then return "" end
  if LOC.is_en() and t.en and t.en ~= "" then return t.en end
  return t.name or ""
end

function LOC.L_area(t)
  if not t then return "" end
  if LOC.is_en() then
    if t.area_en and t.area_en ~= "" then return t.area_en end
    if t.area and not LOC.has_cjk(t.area) then return t.area end
    return ""
  end
  return t.area or ""
end

function LOC.L_gname(g)
  if not g then return "" end
  if LOC.is_en() then
    if g.name_en and g.name_en ~= "" then return g.name_en end
    local e = LOC.GROUP_EN[g.slug]
    if e then return e end
  end
  return g.name or g.slug or ""
end

function LOC.L_bname(b)
  if not b then return "" end
  if LOC.is_en() and LOC.BUCKET_EN[b.slug] then return LOC.BUCKET_EN[b.slug] end
  return b.name or b.slug or ""
end

function LOC.tag_txt(tag)
  if LOC.is_en() and tag then return LOC.TAG_EN[tag] or tag end
  return tag or ""
end

function LOC.gfield(guide, key)
  if not guide then return "" end
  if LOC.is_en() then
    local ev = guide[key .. "_en"]
    if ev and ev ~= "" then return ev end
  end
  return guide[key .. "_zh"] or ""
end

local T, TF, is_en = LOC.T, LOC.TF, LOC.is_en

-- ================= 中文输入法索引（ime.json） =================
local IME = { c1 = {}, c2 = {}, w1 = {}, w2 = {} }
local IME_MAX_CANDS = 5

local function ime_bucket(tbl, key, item)
  if not tbl[key] then tbl[key] = {} end
  local b = tbl[key]
  b[#b + 1] = item
end

local function build_ime_index(raw)
  IME = { c1 = {}, c2 = {}, w1 = {}, w2 = {} }
  if type(raw.c) == "table" then
    for py, str in pairs(raw.c) do
      if type(py) == "string" and py ~= "" and type(str) == "string" then
        local rank = 0
        for _, cp in utf8.codes(str) do
          rank = rank + 1
          local item = { py = py, ch = utf8.char(cp), rank = rank }
          ime_bucket(IME.c1, string.sub(py, 1, 1), item)
          if #py >= 2 then ime_bucket(IME.c2, string.sub(py, 1, 2), item) end
        end
      end
    end
  end
  if type(raw.w) == "table" then
    for _, arr in ipairs(raw.w) do
      local py, w, sc = arr[1], arr[2], arr[3]
      if type(py) == "string" and py ~= "" and type(w) == "string" and w ~= "" then
        local item = { py = py, w = w, score = tonumber(sc) or 0 }
        ime_bucket(IME.w1, string.sub(py, 1, 1), item)
        if #py >= 2 then ime_bucket(IME.w2, string.sub(py, 1, 2), item) end
      end
    end
  end
end

local function ime_short(s, n)
  local out, cnt = {}, 0
  for _, cp in utf8.codes(s or "") do
    cnt = cnt + 1
    if cnt > n then return table.concat(out) .. "…" end
    out[#out + 1] = utf8.char(cp)
  end
  return table.concat(out)
end

-- 按当前输入中的拼音串给出候选：拼音完全相等的排最前，其次前缀匹配的词，再前缀匹配的字
local function ime_candidates(comp)
  comp = string.lower(comp or "")
  if comp == "" then return {} end
  local out, seen = {}, {}
  local function take(item, is_word)
    if #comp > #item.py then return end
    if string.sub(item.py, 1, #comp) ~= comp then return end
    local text = is_word and item.w or item.ch
    if seen[text] then return end
    seen[text] = true
    local exact = (#item.py == #comp)
    local score
    if is_word then
      score = (exact and 100000 or 0) + 3000 + #item.w * 300 + math.min(item.score, 5000)
    else
      score = (exact and 90000 or 0) + 1500 - math.min(item.rank, 1000)
    end
    out[#out + 1] = { text = text, py = item.py, score = score, is_word = is_word }
  end
  local key2 = string.sub(comp, 1, 2)
  local key1 = string.sub(comp, 1, 1)
  local wb = (#comp >= 2) and IME.w2[key2] or IME.w1[key1]
  local cb = (#comp >= 2) and IME.c2[key2] or IME.c1[key1]
  if wb then for _, it in ipairs(wb) do take(it, true) end end
  if cb then for _, it in ipairs(cb) do take(it, false) end end
  table.sort(out, function(a, b)
    if a.score ~= b.score then return a.score > b.score end
    return a.text < b.text
  end)
  local res = {}
  for i = 1, math.min(IME_MAX_CANDS, #out) do res[i] = out[i] end
  return res
end

local function load_data()
  local raw = vh.read_file(DATA_FILE)
  if not raw or raw == "" then
    vh.log("data.json missing")
    return false
  end
  local ok, data = pcall(vh.json.decode, raw)
  if not ok or type(data) ~= "table" then
    vh.log("data.json decode failed: " .. tostring(data))
    return false
  end
  for i, b in ipairs(data.b or {}) do
    D.buckets[i] = { slug = b[1], name = b[2] }
    D.bindex[b[1]] = i
  end
  for i, g in ipairs(data.g or {}) do
    local b = D.buckets[(g[2] or 0) + 1] or {}
    D.groups[i] = { slug = g[1], bucket = b.slug or "", bi = (g[2] or 0) + 1, name = g[3], total = g[4] or 0, name_en = g[5] or "" }
    D.gindex[g[1]] = i
    if b.slug then
      if not D.bucket_groups[b.slug] then D.bucket_groups[b.slug] = {} end
      local bg = D.bucket_groups[b.slug]
      bg[#bg + 1] = g[1]
    end
  end
  for _, t in ipairs(data.t or {}) do
    local task = {
      id = t[1], gi = (t[2] or 0) + 1, name = t[3] or "", area = t[4] or "",
      desc = t[5] or "", x = t[6] or 0, y = t[7] or 0, en = t[8] or "", note = t[9] or "",
      img = t[10] or "", trig = t[11] or "", thumb = t[12] or "", tag = t[13] or "",
      desc_en = t[14] or "", area_en = t[15] or "",
    }
    D.tasks[#D.tasks + 1] = task
    D.byid[task.id] = task
    if not D.bygroup[task.gi] then D.bygroup[task.gi] = {} end
    local bg = D.bygroup[task.gi]
    bg[#bg + 1] = task
  end
  D.guides = data.u or {}
  for _, lb in ipairs(data.l or {}) do
    D.labels[#D.labels + 1] = { lb[1], lb[2] or 0, lb[3] or 0, lb[4] or lb[1] }
  end
  D.total = #D.tasks
  D.area_en_of = {}
  for _, t in ipairs(D.tasks) do
    if t.area and t.area ~= "" and t.area_en and t.area_en ~= "" and not D.area_en_of[t.area] then D.area_en_of[t.area] = t.area_en end
  end
  for gi, arr in pairs(D.bygroup) do
    local cnt, order = {}, {}
    for _, t in ipairs(arr) do
      if t.area and t.area ~= "" then
        if not cnt[t.area] then cnt[t.area] = 0; order[#order + 1] = t.area end
        cnt[t.area] = cnt[t.area] + 1
      end
    end
    table.sort(order, function(a, b) return cnt[a] > cnt[b] end)
    local top = {}
    for i = 1, math.min(3, #order) do top[i] = order[i] end
    D.top_areas[gi] = top
  end
  -- 拼音索引（可选）：pinyin.json 与 tasks 顺序一一对应，缺失时退回纯文本搜索
  local pyraw = vh.read_file(PINYIN_FILE)
  if pyraw and pyraw ~= "" then
    local pyok, py = pcall(vh.json.decode, pyraw)
    if pyok and type(py) == "table" then
      if type(py.g) == "table" then
        for slug, arr in pairs(py.g) do
          if type(arr) == "table" then
            local gi = D.gindex[slug]
            if gi then
              D.groups[gi].pnf = arr[1] or ""
              D.groups[gi].pni = arr[2] or ""
            end
            local bi = D.bindex[slug]
            if bi then
              D.buckets[bi].pnf = arr[1] or ""
              D.buckets[bi].pni = arr[2] or ""
            end
          end
        end
      end
      if type(py.t) == "table" then
        for i, t in ipairs(D.tasks) do
          local arr = py.t[i]
          if type(arr) == "table" then
            t.nf = arr[1] or ""; t.ni = arr[2] or ""
            t.af = arr[3] or ""; t.ai = arr[4] or ""
          end
        end
      end
    else
      vh.log("pinyin.json decode failed: " .. tostring(py))
    end
  end
  -- 中文输入法字词索引（可选）：输入拼音出候选，空格/数字上屏汉字
  local imeraw = vh.read_file(IME_FILE)
  if imeraw and imeraw ~= "" then
    local iok, ime = pcall(vh.json.decode, imeraw)
    if iok and type(ime) == "table" then
      build_ime_index(ime)
    else
      vh.log("ime.json decode failed: " .. tostring(ime))
    end
  else
    vh.log("ime.json missing, pinyin IME candidates off")
  end
  return true
end

local function compute_counts()
  D.gtotal, D.gdone, D.btotal, D.bdone = {}, {}, {}, {}
  D.total_done = 0
  for _, t in ipairs(D.tasks) do
    local g = D.groups[t.gi]
    local gi = t.gi
    local b = g and g.bucket or ""
    D.gtotal[gi] = (D.gtotal[gi] or 0) + 1
    D.btotal[b] = (D.btotal[b] or 0) + 1
    if S.done[t.id] then
      D.total_done = D.total_done + 1
      D.gdone[gi] = (D.gdone[gi] or 0) + 1
      D.bdone[b] = (D.bdone[b] or 0) + 1
    end
  end
end

local function load_progress()
  local raw = vh.read_file(PROGRESS_FILE)
  if not raw or raw == "" then return end
  local ok, st = pcall(vh.json.decode, raw)
  if not ok or type(st) ~= "table" then return end
  S.version = 3
  S.active = nil
  S.done = {}
  S.last_selected = nil
  local prefs = type(st.prefs) == "table" and st.prefs or {}
  for k, v in pairs(S.prefs) do
    if type(prefs[k]) == "boolean" then S.prefs[k] = prefs[k] end
  end
  local done = type(st.done) == "table" and st.done or {}
  for id, v in pairs(done) do
    local t = D.byid[id]
    if t then
      local at = type(v) == "table" and (v.at or v.completed_at) or ""
      S.done[id] = { name = t.name, group = D.groups[t.gi].slug, at = at or "" }
    end
  end
  if type(st.active) == "string" and D.byid[st.active] then S.active = st.active end
  if type(st.last_selected) == "string" and D.byid[st.last_selected] then S.last_selected = st.last_selected end
  if type(st.ui) == "table" then S.ui = st.ui end
  if type(st.lang_mode) == "string" and (st.lang_mode == "auto" or st.lang_mode == "zh" or st.lang_mode == "en") then S.lang_mode = st.lang_mode end
end

local function save_state()
  local ok, why = pcall(vh.write_file, PROGRESS_FILE, vh.json.encode(S))
  if not ok then vh.log("save progress failed: " .. tostring(why)) end
end

local function current_task()
  if not S.active then return nil end
  return D.byid[S.active]
end

local function nearest_str(t)
  local best = nil
  for _, lb in ipairs(D.labels) do
    local dx, dy = lb[2] - t.x, lb[3] - t.y
    local d = math.sqrt(dx * dx + dy * dy)
      if not best or d < best.d then best = { d = d, name = (is_en() and lb[4]) or lb[1], dx = dx, dy = dy } end
  end
  if not best then return "" end
  local atan2 = math.atan2 or math.atan
  local ang = math.deg(atan2(best.dx, best.dy)) % 360
  local idx = math.floor(((ang + 22.5) % 360) / 45) + 1
  local direction = is_en() and (LOC.DIRS_EN[idx] or "N") or (DIRS[idx] or "北")
  local dist
  if is_en() then
    if best.d < 1000 then dist = string.format("%.0f m", best.d) else dist = string.format("%.1f km", best.d / 1000) end
  elseif best.d < 1000 then dist = string.format("%.0f 米", best.d) else dist = string.format("%.1f 公里", best.d / 1000) end
  return best.name .. " · " .. direction .. " " .. dist
end

-- 千分位数字（5,154），只用于界面展示
local function fmtnum(n)
  local str = tostring(math.floor(tonumber(n) or 0))
  local out = ""
  while #str > 3 do
    out = "," .. string.sub(str, -3) .. out
    str = string.sub(str, 1, -4)
  end
  return str .. out
end

local function generic_group_intro(gi)
  local g = D.groups[gi]
  local total = D.gtotal[gi] or 0
  local areas = D.top_areas[gi] or {}
  if is_en() then return string.format("Category %s: %d spots across Leonida.", LOC.L_gname(g), total) end
  local s = string.format("「%s」类内容，全图共 %d 个点位", g and g.name or "", total)
  if #areas > 0 then s = s .. "，主要分布在" .. table.concat(areas, "、") .. "等地。" else s = s .. "。" end
  return s
end

-- ================= 导航点与黄点 =================
local marker = nil
local last_key = nil
local active_target = nil

local function precise_z(x, y)
  local ok, z = pcall(function()
    local zb = vh.buffer(16)
    local nb = vh.buffer(16)
    local got = vh.native("MISC::GET_GROUND_Z_AND_NORMAL_FOR_3D_COORD", { x = x, y = y, z = 800.0 }, zb, nb)
    if not got then return nil end
    return zb:f32(0)
  end)
  if ok and type(z) == "number" and z ~= 0 and z == z then return z end
  return nil
end

local function approx_z(x, y)
  local ok, az = pcall(function()
    return vh.native("PATHFIND::GET_APPROX_HEIGHT_FOR_POINT", x + 0.0, y + 0.0)
  end)
  if ok and type(az) == "number" and az == az then
    if az < 0 then return 0.0 end
    return az
  end
  return 0.0
end

local function ground_z(x, y)
  return precise_z(x, y) or approx_z(x, y)
end

local function set_native_waypoint(x, y, z)
  vh.native("TASK::_0x43D5F41AED047FF0", x + 0.0, y + 0.0, z + 0.0, 0)
  vh.log(string.format("waypoint -> x=%.0f y=%.0f z=%.1f", x, y, z))
end

local function remove_marker()
  if marker then
    pcall(vh.marker_remove, marker)
    marker = nil
  end
end

local function clear_waypoint_and_marker()
  remove_marker()
  if last_key then
    pcall(vh.native, "HUD::SET_WAYPOINT_OFF")
    vh.log("waypoint cleared")
  end
  last_key = nil
  active_target = nil
end

local function apply_destination()
  local t = current_task()
  if not t then
    clear_waypoint_and_marker()
    return
  end
  local key = t.id .. ":" .. tostring(t.x) .. "," .. tostring(t.y)
  if key == last_key then return end
  local auto_wp = S.prefs.auto_waypoint ~= false
  local self_mark = S.prefs.self_marker ~= false
  local z = ground_z(t.x, t.y)
  active_target = { x = t.x, y = t.y, z = z }
  local p = { x = t.x, y = t.y, z = z }
  if self_mark then
    if marker then
      local ok = pcall(vh.marker_move, marker, p)
      if not ok then remove_marker() end
    end
    if not marker then
      marker = vh.marker_add(p, "waypoint")
      if marker then
        pcall(vh.marker_colour, marker, "yellow")
        pcall(vh.marker_scale, marker, 1.2)
      end
    end
    if marker then pcall(vh.marker_name, marker, LOC.L_tname(t)) end
  else
    remove_marker()
  end
  if auto_wp then
    local ok, why = pcall(set_native_waypoint, t.x, t.y, z)
    if not ok then vh.log("waypoint error: " .. tostring(why)) end
    last_key = key
  else
    if last_key then pcall(vh.native, "HUD::SET_WAYPOINT_OFF") end
    last_key = key
  end
end

local function refine_marker()
  if not active_target or not marker then return end
  local pz = precise_z(active_target.x, active_target.y)
  if not pz or math.abs(pz - active_target.z) < 1.5 then return end
  local old = active_target.z
  active_target.z = pz
  pcall(vh.marker_move, marker, { x = active_target.x, y = active_target.y, z = pz })
  vh.log(string.format("marker z refined %.1f -> %.1f", old, pz))
end

-- ================= 界面状态 =================
local ui = {
  open = false, view = "home", tab = "home", card = 1,
  bucket_slug = nil, bucket_focus = 1, bucket_scroll = 1, prev_bucket_focus = 1,
  group_slug = nil, list_origin = "home", list_filter = 1,
  list_focus = 1, list_scroll = 1,
  search_q = "", search_comp = "", search_cands = {}, search_sel = 1,
  search_items = {}, search_trunc = false, search_back_tab = "home", search_active = false,
  settings_focus = 1,
  notice = "", notice_until = 0,
  confirm = nil, gate = false,
  recent = {},
}

local FILTERS = { { label = "全部" }, { label = "未完成" }, { label = "已完成" } }

-- 顶部横排标签：概览 | 四大类 | 随机来一个 | 设置
local TABS = {
  { key = "home", label = "概览", glyph = "首" },
  { key = "random", label = "随机事件", glyph = "事" },
  { key = "egg", label = "彩蛋", glyph = "蛋" },
  { key = "collectible", label = "收集品", glyph = "集" },
  { key = "activity", label = "可玩活动", glyph = "玩" },
  { key = "pick", label = "随机来一个", glyph = "抽" },
  { key = "settings", label = "设置", glyph = "设" },
}

local function tab_index(key)
  for i, tb in ipairs(TABS) do
    if tb.key == key then return i end
  end
  return 1
end

local function current_list()
  if ui.view == "search" then return ui.search_items end
  local gi = D.gindex[ui.group_slug]
  if not gi then return {} end
  local arr = D.bygroup[gi] or {}
  local f = ui.list_filter
  if f == 1 then return arr end
  local out = {}
  for _, t in ipairs(arr) do
    local done = S.done[t.id] ~= nil
    if (f == 2 and not done) or (f == 3 and done) then out[#out + 1] = t end
  end
  return out
end

local function focused_task()
  local items = current_list()
  if #items == 0 then return nil end
  return items[ui.list_focus]
end

local function notice(msg)
  ui.notice = msg or ""
  ui.notice_until = ((vh.ticks and vh.ticks()) or 0) + 3600
end

-- ================= 视图切换与动作 =================
local function open_home()
  ui.view = "home"
  ui.tab = "home"
  ui.confirm = nil
  if ui.card < 1 or ui.card > 4 then ui.card = 1 end
end

local function open_settings()
  ui.view = "settings"
  ui.tab = "settings"
  ui.settings_focus = 1
  ui.confirm = nil
end

local function open_pick()
  ui.view = "pick"
  ui.tab = "pick"
  ui.confirm = nil
end

local function open_group(gslug, origin, focus_id)
  local gi = D.gindex[gslug]
  if not gi then return end
  ui.group_slug = gslug
  ui.tab = D.groups[gi].bucket
  ui.prev_bucket_focus = ui.bucket_focus
  ui.view = "list"
  ui.list_origin = origin or "bucket"
  ui.list_filter = 1
  ui.list_focus = 1
  ui.list_scroll = 1
  if focus_id then
    local arr = current_list()
    for i, t in ipairs(arr) do
      if t.id == focus_id then
        ui.list_focus = i
        ui.list_scroll = math.max(1, i - 4)
        break
      end
    end
  end
end

local function open_bucket(slug)
  if not D.bindex[slug] then return end
  ui.bucket_slug = slug
  ui.tab = slug
  local gs = D.bucket_groups[slug] or {}
  if #gs == 1 then
    ui.bucket_focus = 1
    open_group(gs[1], "tab")
    return
  end
  ui.view = "bucket"
  ui.bucket_focus = 1
  ui.bucket_scroll = 1
  ui.confirm = nil
end

local function open_tab(key)
  if key == "home" then
    open_home()
  elseif key == "settings" then
    open_settings()
  elseif key == "pick" then
    open_pick()
  else
    local gs = D.bucket_groups[key] or {}
    if #gs <= 1 then
      ui.bucket_slug = key
      ui.bucket_focus = 1
      if gs[1] then open_group(gs[1], "tab") end
    else
      open_bucket(key)
    end
  end
end

local function switch_tab(delta)
  if ui.confirm then return end
  local base = ui.tab
  if ui.view == "search" then base = ui.search_back_tab or "home" end
  local i = tab_index(base)
  local n = #TABS
  i = ((i - 1 + delta) % n) + 1
  open_tab(TABS[i].key)
end

local function toggle_done(t)
  if not t then return end
  if S.done[t.id] then
    S.done[t.id] = nil
    notice(TF("已取消完成：%s", LOC.L_tname(t)))
  else
    S.done[t.id] = { name = t.name, group = D.groups[t.gi].slug, at = os.date("%Y-%m-%d %H:%M:%S") }
    notice(TF("已标记完成：%s", LOC.L_tname(t)))
  end
  compute_counts()
  save_state()
  local items = current_list()
  if #items == 0 then
    ui.list_focus = 1
    ui.list_scroll = 1
  elseif ui.list_focus > #items then
    ui.list_focus = #items
  end
end

local function set_destination(t)
  if not t then return end
  if S.active == t.id then
    S.active = nil
    S.last_selected = t.id
    save_state()
    clear_waypoint_and_marker()
    notice(TF("已取消目的地：%s", LOC.L_tname(t)))
    pcall(vh.notify, TF("已取消目的地：%s", LOC.L_tname(t)))
    return
  end
  S.active = t.id
  S.last_selected = t.id
  save_state()
  apply_destination()
  notice(TF("已设目的地：%s", LOC.L_tname(t)))
  pcall(vh.notify, TF("已设目的地：%s", LOC.L_tname(t)))
end

local function random_task()
  local allow = S.prefs.allow_repeat == true
  local active = S.active
  local pool = {}
  for _, t in ipairs(D.tasks) do
    if (allow or not S.done[t.id]) and t.id ~= active then pool[#pool + 1] = t end
  end
  if #pool == 0 then return nil end
  local recent = {}
  for _, id in ipairs(ui.recent) do recent[id] = true end
  local filtered = {}
  for _, t in ipairs(pool) do
    if not recent[t.id] then filtered[#filtered + 1] = t end
  end
  if #filtered > 0 then pool = filtered end
  local by_bucket = {}
  for _, t in ipairs(pool) do
    local b = D.groups[t.gi].bucket
    if not by_bucket[b] then by_bucket[b] = {} end
    local bb = by_bucket[b]
    bb[#bb + 1] = t
  end
  local buckets = {}
  for b in pairs(by_bucket) do buckets[#buckets + 1] = b end
  if #buckets == 0 then return nil end
  local b = buckets[math.random(#buckets)]
  local by_group = {}
  for _, t in ipairs(by_bucket[b]) do
    if not by_group[t.gi] then by_group[t.gi] = {} end
    local gg = by_group[t.gi]
    gg[#gg + 1] = t
  end
  local gids = {}
  for gi in pairs(by_group) do gids[#gids + 1] = gi end
  local gi = gids[math.random(#gids)]
  local arr = by_group[gi]
  local t = arr[math.random(#arr)]
  ui.recent[#ui.recent + 1] = t.id
  while #ui.recent > 24 do table.remove(ui.recent, 1) end
  return t
end

local function act_random()
  local t = random_task()
  if not t then
    notice(T("没有可抽取的内容：都完成了，或到设置里允许重温"))
    return
  end
  local g = D.groups[t.gi]
  local b = g.bucket
  local multi = #(D.bucket_groups[b] or {}) > 1
  ui.bucket_slug = b
  ui.bucket_focus = 1
  S.active = t.id
  S.last_selected = t.id
  save_state()
  apply_destination()
  open_group(g.slug, multi and "bucket" or "tab", t.id)
  notice(TF("随机抽到：%s，已设目的地", LOC.L_tname(t)))
  pcall(vh.notify, TF("已设目的地：%s", LOC.L_tname(t)))
end

-- 搜索框实际内容：已上屏的文字 + 还没选字的拼音
local function search_text()
  local q = ui.search_q or ""
  local comp = ui.search_comp or ""
  if comp ~= "" then
    if q ~= "" and string.sub(q, -1) ~= " " then q = q .. " " end
    q = q .. comp
  end
  return q
end

local function has_whole_word(text, term)
  if text == "" or term == "" then return false end
  local pos = 1
  while true do
    local p = string.find(text, term, pos, true)
    if not p then return false end
    local before_ch = p > 1 and string.sub(text, p - 1, p - 1) or " "
    local after_ch = string.sub(text, p + #term, p + #term)
    if (p + #term > #text) and not before_ch:match("[%w]") then return true end
    if after_ch ~= "" and not before_ch:match("[%w]") and not after_ch:match("[%w]") then return true end
    pos = p + 1
  end
end

local function run_search()
  local q = string.lower(search_text())
  local terms = {}
  for w in q:gmatch("%S+") do terms[#terms + 1] = w end
  if #terms == 0 then
    ui.search_items = {}
    ui.search_trunc = false
    if ui.view ~= "search" then ui.search_back_tab = ui.tab end
    ui.view = "search"
    ui.tab = "search"
    ui.list_filter = 1
    ui.list_focus = 1
    ui.list_scroll = 1
    return
  end
  local scored = {}
  local en_mode = is_en()
  for _, t in ipairs(D.tasks) do
    local name = string.lower(t.name or "")
    local en = string.lower(t.en or "")
    local area = string.lower(t.area or "") .. " " .. string.lower(t.area_en or "")
    local g = D.groups[t.gi] or {}
    local b = D.buckets[D.bindex[g.bucket] or 0] or {}
    local gname = string.lower((g.name_en or "") ~= "" and (g.name or "") .. " " .. g.name_en or g.name or "")
    local bname = string.lower((b.slug and LOC.BUCKET_EN[b.slug]) and (LOC.BUCKET_EN[b.slug] .. " " .. (b.name or "")) or (b.name or ""))
    local desc = string.lower(t.desc or "") .. " " .. string.lower(t.desc_en or "")
    local hay = name .. " " .. en .. " " .. area .. " " .. bname .. " " .. gname .. " " .. desc
    -- 拼音字段：名称/区域/分类/大类的全拼与首字母
    local nf, ni = t.nf or "", t.ni or ""
    local af, ai = t.af or "", t.ai or ""
    local gnf, gni = g.pnf or "", g.pni or ""
    local bnf, bni = b.pnf or "", b.pni or ""
    local pyhay = nf .. " " .. ni .. " " .. af .. " " .. ai .. " " .. gnf .. " " .. gni .. " " .. bnf .. " " .. bni
    local okall = true
    for _, term in ipairs(terms) do
      if not string.find(hay, term, 1, true) then
        -- 输入只可能是字母数字，查不到原文就再查拼音（英文界面下不混拼音首字母，避免单字母误匹配）
        if not ((not is_en()) and term:match("^[a-z0-9]+$") and string.find(pyhay, term, 1, true)) then
          okall = false; break
        end
      end
    end
    if okall then
      local score = 0
      if en_mode then
        -- 英文模式：标题命中只取标题档位分（不混描述/分类零头以免同名条目互相压位）；未命中标题才看分类/区域/正文
        local g_en = string.lower((g.name_en and g.name_en ~= "") and g.name_en or "")
        local b_en = string.lower((b.slug and LOC.BUCKET_EN[b.slug]) or "")
        local ar_en = string.lower(t.area_en or "")
        local d_en = nil
        for _, term in ipairs(terms) do
          local p_en = string.find(en, term, 1, true)
          if p_en then
            if en == term then
              score = score + 240
            elseif has_whole_word(en, term) then
              score = score + 185
            elseif string.sub(en, 1, #term) == term then
              score = score + 140
            else
              local prev = p_en > 1 and string.sub(en, p_en - 1, p_en - 1) or " "
              if not prev:match("[%w]") then score = score + 120 else score = score + 90 end
            end
          else
            if g_en ~= "" and string.find(g_en, term, 1, true) then score = score + 22 end
            if b_en ~= "" and string.find(b_en, term, 1, true) then score = score + 16 end
            if ar_en ~= "" and string.find(ar_en, term, 1, true) then score = score + 16 end
            if d_en == nil then d_en = string.lower(t.desc_en or "") end
            if d_en ~= "" and string.find(d_en, term, 1, true) then score = score + 4 end
          end
        end
        -- 多词完整查询命中英文全名或全名前缀时额外加权（如 unique buck 直接排第一）
        local full_q = q:match("^%s*(.-)%s*$") or q
        if #terms > 1 and en ~= "" and full_q ~= "" then
          if en == full_q then score = score + 400
          elseif string.sub(en, 1, #full_q) == full_q then score = score + 90 end
        end
      else
        for _, term in ipairs(terms) do
          if string.sub(name, 1, #term) == term then score = score + 100
          elseif string.find(name, term, 1, true) then score = score + 70 end
          if string.find(en, term, 1, true) then score = score + 40 end
          if string.find(gname, term, 1, true) then score = score + 30 end
          if string.find(bname, term, 1, true) then score = score + 26 end
          if string.find(area, term, 1, true) then score = score + 20 end
          if string.find(desc, term, 1, true) then score = score + 10 end
          if term:match("^[a-z0-9]+$") then
            -- 全拼：前缀 > 包含；首字母分值低一些，避免单字母把无关条目顶上来
            if nf ~= "" then
              if string.sub(nf, 1, #term) == term then score = score + 88
              elseif string.find(nf, term, 1, true) then score = score + 62 end
            end
            if ni ~= "" then
              if string.sub(ni, 1, #term) == term then score = score + 50
              elseif string.find(ni, term, 1, true) then score = score + 32 end
            end
            if gnf ~= "" and string.find(gnf, term, 1, true) then score = score + 28 end
            if gni ~= "" and string.find(gni, term, 1, true) then score = score + 14 end
            if bnf ~= "" and string.find(bnf, term, 1, true) then score = score + 24 end
            if bni ~= "" and string.find(bni, term, 1, true) then score = score + 12 end
            if af ~= "" and string.find(af, term, 1, true) then score = score + 18 end
            if ai ~= "" and string.find(ai, term, 1, true) then score = score + 9 end
          end
        end
      end
      if S.done[t.id] then score = score - 5 end
      scored[#scored + 1] = { score = score, t = t, k = en_mode and en or name }
    end
  end
  table.sort(scored, function(a, b)
    if a.score ~= b.score then return a.score > b.score end
    if en_mode and #a.k ~= #b.k then return #a.k < #b.k end
    return (a.k or "") < (b.k or "")
  end)
  local out = {}
  if en_mode and #terms == 1 then
    -- 单关键词英文结果：同名条目前排最多放 2 个位置，其余同名副本移到后面，避免一页全是同一个名字
    local seen = {}
    local tail = {}
    for i = 1, #scored do
      local item = scored[i]
      local cnt = seen[item.k] or 0
      if cnt < 2 then
        seen[item.k] = cnt + 1
        if #out < 200 then out[#out + 1] = item.t end
      else
        tail[#tail + 1] = item.t
      end
    end
    for i = 1, #tail do
      if #out >= 200 then break end
      out[#out + 1] = tail[i]
    end
  else
    for i = 1, math.min(200, #scored) do out[i] = scored[i].t end
  end
  ui.search_items = out
  ui.search_trunc = #scored > 200
  if ui.view ~= "search" then ui.search_back_tab = ui.tab end
  ui.view = "search"
  ui.tab = "search"
  ui.list_filter = 1
  ui.list_focus = 1
  ui.list_scroll = 1
end

local function ime_clear_comp()
  ui.search_comp = ""
  ui.search_cands = {}
  ui.search_sel = 1
end

local function ime_refresh()
  ui.search_cands = ime_candidates(ui.search_comp or "")
  ui.search_sel = 1
end

local function ime_push_text(text, keep_space)
  local base = ui.search_q or ""
  if base ~= "" and string.sub(base, -1) ~= " " then base = base .. " " end
  ui.search_q = base .. text .. (keep_space and " " or "")
  ime_clear_comp()
  run_search()
end

local function ime_commit(idx)
  local c = ui.search_cands and ui.search_cands[idx]
  if not c then return end
  ime_push_text(c.text, false)
end

-- 没选字就把拼音留在搜索词里（回车/切出输入时用）
local function ime_flush_comp(keep_space)
  local comp = ui.search_comp or ""
  if comp == "" then return end
  ime_push_text(comp, keep_space)
end

local function utf8_drop_last(s)
  if not s or s == "" then return "" end
  local off = utf8.offset(s, -1)
  if not off then return "" end
  return string.sub(s, 1, off - 1)
end

-- 剪贴板文本：去掉换行和多余空格，限宽约 28 个汉字/56 个字母
local function clean_clip(raw)
  if type(raw) ~= "string" or raw == "" then return "" end
  if utf8.len(raw) == nil then return "" end
  local s = raw:gsub("[\r\n\t]+", " ")
  s = s:gsub("^%s+", ""):gsub("%s+$", "")
  s = s:gsub("%s+", " ")
  local out, u = {}, 0
  for _, cp in utf8.codes(s) do
    local w = (cp < 128) and 0.56 or 1.0
    if u + w > 28 then break end
    out[#out + 1] = utf8.char(cp)
    u = u + w
  end
  return table.concat(out)
end

-- Ctrl+V：把面板目录里的 clip.txt（插件 gta6-map-pad-hold 从系统剪贴板同步过来）贴进搜索框
local function paste_clipboard()
  if ui.view ~= "search" then
    ui.search_back_tab = ui.tab
    ui.search_q = ""
    ui.search_items = {}
    ui.search_trunc = false
    ui.view = "search"
    ui.tab = "search"
    ui.list_filter = 1
    ui.list_focus = 1
    ui.list_scroll = 1
  end
  ui.search_active = true
  if (ui.search_comp or "") ~= "" then ime_flush_comp(false) end
  local txt = clean_clip(vh.read_file(CLIP_FILE))
  if txt == "" then
    notice(T("剪贴板没有可粘贴的文字，先在游戏外用输入法复制"))
    return
  end
  local base = ui.search_q or ""
  if base ~= "" and string.sub(base, -1) ~= " " then base = base .. " " end
  -- 已经快满时整体替换为剪贴板内容，避免越贴越长
  if units(base .. txt) > 28 then base = "" end
  ui.search_q = base .. txt
  ime_clear_comp()
  run_search()
end

local function act_search()
  if ui.confirm or ui.search_active then return end
  if ui.view ~= "search" then
    ui.search_back_tab = ui.tab
    ui.search_q = ""
    ui.search_items = {}
    ui.search_trunc = false
    ui.view = "search"
    ui.tab = "search"
    ui.list_filter = 1
    ui.list_focus = 1
    ui.list_scroll = 1
  end
  ime_clear_comp()
  ui.search_active = true
end

-- ================= 记住上次界面 =================
local function valid_tab(key)
  for _, tb in ipairs(TABS) do
    if tb.key == key then return key end
  end
  return nil
end

local function clamp_int(v, lo, hi, def)
  v = tonumber(v)
  if not v then return def end
  if v < lo then return lo end
  if v > hi then return hi end
  return math.floor(v)
end

local function snapshot_ui()
  S.ui = {
    tab = ui.tab, view = ui.view, card = ui.card,
    bucket_slug = ui.bucket_slug, bucket_focus = ui.bucket_focus,
    bucket_scroll = ui.bucket_scroll, prev_bucket_focus = ui.prev_bucket_focus,
    group_slug = ui.group_slug, list_origin = ui.list_origin, list_filter = ui.list_filter,
    list_focus = ui.list_focus, list_scroll = ui.list_scroll,
    search_q = ui.search_q, search_back_tab = ui.search_back_tab,
    settings_focus = ui.settings_focus,
  }
end

local function persist_ui()
  snapshot_ui()
  save_state()
end

local function restore_ui()
  local su = S.ui
  if type(su) ~= "table" then return end
  local view = su.view
  if view == "list" and type(su.group_slug) == "string" and D.gindex[su.group_slug] then
    local gi = D.gindex[su.group_slug]
    ui.group_slug = su.group_slug
    ui.tab = D.groups[gi].bucket
    ui.bucket_slug = ui.tab
    ui.view = "list"
    ui.list_origin = (su.list_origin == "bucket") and "bucket" or "tab"
    ui.bucket_focus = clamp_int(su.bucket_focus, 1, 64, 1)
    ui.prev_bucket_focus = clamp_int(su.prev_bucket_focus, 1, 64, 1)
    ui.list_filter = clamp_int(su.list_filter, 1, 3, 1)
    local n = #current_list()
    ui.list_focus = clamp_int(su.list_focus, 1, math.max(1, n), 1)
    ui.list_scroll = clamp_int(su.list_scroll, 1, math.max(1, n - 9), 1)
    ui.confirm = nil
    return
  elseif view == "bucket" and type(su.bucket_slug) == "string" and D.bindex[su.bucket_slug] then
    local gs = D.bucket_groups[su.bucket_slug] or {}
    if #gs > 1 then
      ui.bucket_slug = su.bucket_slug
      ui.tab = su.bucket_slug
      ui.view = "bucket"
      ui.bucket_focus = clamp_int(su.bucket_focus, 1, #gs, 1)
      ui.bucket_scroll = clamp_int(su.bucket_scroll, 1, math.max(1, #gs - 6), 1)
      ui.confirm = nil
      return
    end
  elseif view == "search" then
    local q = type(su.search_q) == "string" and su.search_q or ""
    if q ~= "" then
      ui.search_back_tab = valid_tab(su.search_back_tab) or "home"
      ui.search_q = q
      ui.search_active = false
      ime_clear_comp()
      run_search()
      local n = #ui.search_items
      ui.list_focus = clamp_int(su.list_focus, 1, math.max(1, n), 1)
      ui.list_scroll = clamp_int(su.list_scroll, 1, math.max(1, n - 9), 1)
      return
    end
  elseif view == "settings" then
    open_settings()
    ui.settings_focus = clamp_int(su.settings_focus, 1, 6, 1)
    return
  elseif view == "pick" then
    open_pick()
    return
  elseif view == "home" then
    open_home()
    ui.card = clamp_int(su.card, 1, 4, 1)
    return
  end
  local tab = type(su.tab) == "string" and valid_tab(su.tab) or nil
  if tab then open_tab(tab) else open_home() end
end

local function do_reset()
  S.done = {}
  S.active = nil
  compute_counts()
  save_state()
  clear_waypoint_and_marker()
  ui.confirm = nil
  notice(T("进度已重置"))
end

function LOC.cycle_lang(step)
  local cur = S.lang_mode or "auto"
  local idx = 1
  for i, m in ipairs(LOC.LANG_MODES) do if m == cur then idx = i end end
  idx = ((idx - 1 + (step or 1)) % #LOC.LANG_MODES) + 1
  S.lang_mode = LOC.LANG_MODES[idx]
  if S.lang_mode == "en" then
    ui.search_comp = ""
    ui.search_cands = {}
  end
  save_state()
  local label = S.lang_mode == "zh" and LOC.T("语言已设为：中文") or (S.lang_mode == "en" and LOC.T("语言已设为：English") or T("语言已设为：跟随系统"))
  notice(label)
end

local function settings_activate()
  local f = ui.settings_focus
  if f == 1 then
    LOC.cycle_lang(1)
  elseif f == 2 then
    S.prefs.auto_waypoint = not (S.prefs.auto_waypoint ~= false)
    save_state(); apply_destination()
  elseif f == 3 then
    S.prefs.self_marker = not (S.prefs.self_marker ~= false)
    save_state(); apply_destination()
  elseif f == 4 then
    S.prefs.allow_repeat = not (S.prefs.allow_repeat == true)
    save_state()
  elseif f == 5 then
    ui.confirm = "reset"
  elseif f == 6 then
    open_home()
  end
end

local function confirm_action()
  if ui.confirm then
    if ui.confirm == "reset" then do_reset() end
    return
  end
  local v = ui.view
  if v == "home" then
    local b = D.buckets[ui.card]
    if not b then return end
    local gs = D.bucket_groups[b.slug] or {}
    if #gs <= 1 then
      ui.bucket_slug = b.slug
      ui.bucket_focus = 1
      if gs[1] then open_group(gs[1], "tab") end
    else
      open_bucket(b.slug)
    end
  elseif v == "pick" then
    act_random()
  elseif v == "bucket" then
    local gs = D.bucket_groups[ui.bucket_slug] or {}
    local gslug = gs[ui.bucket_focus]
    if gslug then open_group(gslug, "bucket") end
  elseif v == "list" or v == "search" then
    set_destination(focused_task())
  elseif v == "settings" then
    settings_activate()
  end
end

local function back_action()
  if ui.confirm then ui.confirm = nil; return end
  local v = ui.view
  if v == "home" then
    return "close"
  elseif v == "pick" then
    open_home()
  elseif v == "bucket" then
    open_home()
  elseif v == "list" then
    if ui.list_origin == "bucket" and ui.bucket_slug then
      local gs = D.bucket_groups[ui.bucket_slug] or {}
      if #gs > 1 then
        ui.view = "bucket"
        ui.tab = ui.bucket_slug
        ui.bucket_focus = math.max(1, math.min(#gs, ui.prev_bucket_focus or 1))
        ui.bucket_scroll = math.max(1, ui.bucket_focus - 6)
        return
      end
    end
    open_home()
  elseif v == "search" then
    open_tab(ui.search_back_tab or "home")
  elseif v == "settings" then
    open_home()
  end
end

local function space_action()
  if ui.confirm then do_reset(); return end
  local v = ui.view
  if v == "list" or v == "search" then
    toggle_done(focused_task())
  elseif v == "settings" then
    settings_activate()
  elseif v == "pick" then
    act_random()
  elseif v == "home" then
    local cur = current_task()
    if cur then toggle_done(cur) end
  end
end

local function page_action(delta)
  local v = ui.view
  if v ~= "list" and v ~= "search" then return end
  local items = current_list()
  local n = #items
  if n == 0 then return end
  ui.list_focus = math.max(1, math.min(n, ui.list_focus + delta * 9))
  local visible = 9
  if ui.list_focus < ui.list_scroll then ui.list_scroll = ui.list_focus end
  if ui.list_focus >= ui.list_scroll + visible then ui.list_scroll = ui.list_focus - visible + 1 end
end

local function jump_action(which)
  if ui.confirm then return end
  local v = ui.view
  if v == "home" then
    ui.card = (which == "top") and 1 or 4
  elseif v == "bucket" then
    local gs = D.bucket_groups[ui.bucket_slug] or {}
    local n = #gs
    if n == 0 then return end
    ui.bucket_focus = (which == "top") and 1 or n
  elseif v == "list" or v == "search" then
    local n = #current_list()
    if n == 0 then return end
    if which == "top" then
      ui.list_focus = 1
      ui.list_scroll = 1
    else
      ui.list_focus = n
      ui.list_scroll = math.max(1, n - 9)
    end
  elseif v == "settings" then
    ui.settings_focus = (which == "top") and 1 or 6
  end
end

local function move_action(dir)
  local v = ui.view
  if ui.confirm then return end
  if v == "home" then
    local c = ui.card
    if dir == "left" then
      if c % 2 == 0 then ui.card = c - 1 end
    elseif dir == "right" then
      if c % 2 == 1 then ui.card = c + 1 end
    elseif dir == "up" then
      if c > 2 then ui.card = c - 2 end
    elseif dir == "down" then
      if c <= 2 then ui.card = c + 2 end
    end
  elseif v == "pick" then
    -- 单按钮页，无移动
  elseif v == "bucket" then
    local gs = D.bucket_groups[ui.bucket_slug] or {}
    local n = #gs
    if n == 0 then return end
    if dir == "up" then
      ui.bucket_focus = (ui.bucket_focus <= 1) and n or (ui.bucket_focus - 1)
    elseif dir == "down" then
      ui.bucket_focus = (ui.bucket_focus >= n) and 1 or (ui.bucket_focus + 1)
    elseif dir == "left" then ui.bucket_focus = math.max(1, ui.bucket_focus - 5)
    elseif dir == "right" then ui.bucket_focus = math.min(n, ui.bucket_focus + 5) end
    if ui.bucket_focus < ui.bucket_scroll then ui.bucket_scroll = ui.bucket_focus end
    if ui.bucket_focus >= ui.bucket_scroll + 10 then ui.bucket_scroll = ui.bucket_focus - 9 end
    if ui.bucket_scroll < 1 then ui.bucket_scroll = 1 end
  elseif v == "list" or v == "search" then
    local items = current_list()
    local n = #items
    if n == 0 then return end
    if dir == "up" then
      ui.list_focus = (ui.list_focus <= 1) and n or (ui.list_focus - 1)
    elseif dir == "down" then
      ui.list_focus = (ui.list_focus >= n) and 1 or (ui.list_focus + 1)
    elseif (dir == "left" or dir == "right") and v == "list" then
      local cur = items[ui.list_focus]
      local step = dir == "left" and -1 or 1
      ui.list_filter = ((ui.list_filter - 1 + step) % 3) + 1
      ui.list_focus = 1
      ui.list_scroll = 1
      if cur then
        local arr = current_list()
        for i, t in ipairs(arr) do
          if t.id == cur.id then
            ui.list_focus = i
            ui.list_scroll = math.max(1, i - 4)
            break
          end
        end
      end
    end
  elseif v == "settings" then
    if dir == "up" then ui.settings_focus = math.max(1, ui.settings_focus - 1)
    elseif dir == "down" then ui.settings_focus = math.min(6, ui.settings_focus + 1)
    elseif ui.settings_focus == 1 and (dir == "left" or dir == "right") then LOC.cycle_lang(dir == "right" and 1 or -1) end
  end
end

-- ================= 鼠标支持（点击 / 悬停 / 滚轮 / 自绘指针） =================
-- 面板打开时宿主插件拦截鼠标点击/滚轮/视角移动（VH_BLOCK_MOUSE_POINTER），并每帧发
-- "gta6map:mouse" 事件（x、y、滚轮增量 d、左右键 l/r）。插件事件过期时回退 vh.mouse()。
local MOUSE = {
  px = 590, py = 368, left = false, right = false, pl = true, pr = true,
  wheel = 0, ext_x = 0, ext_y = 0, ext_t = 0, ext_l = false, ext_r = false, ext_ok = false,
  hover = 0, last_move_t = 0, active = false, pending = {}, seen_lc = nil, seen_rc = nil,
}
local HITS = {}

-- 注册一个可点击区域（返回是否悬停），绘制方据此画悬停高亮；modal=true 只给弹窗按钮用
local function hot(x, y, w, h, fn, modal)
  if ui.confirm and not modal then return false end
  HITS[#HITS + 1] = { x = x, y = y, w = w, h = h, fn = fn }
  return MOUSE.active and MOUSE.hover == #HITS
end

local function find_hit(px, py)
  for i = #HITS, 1, -1 do
    local r = HITS[i]
    if px >= r.x and px <= r.x + r.w and py >= r.y and py <= r.y + r.h then return i end
  end
  return 0
end

local function draw_mouse_cursor()
  local cx, cy = MOUSE.px, MOUSE.py
  -- 面板外到屏幕边缘的遮罩区域也允许显示指针（位置超出屏幕一点才不画）
  local sx = (V.ox + cx * V.k) / V.sw
  local sy = (V.oy + cy * V.k) / V.sh
  if sx < -0.02 or sy < -0.02 or sx > 1.02 or sy > 1.02 then return end
  local segs = {
    {0, 0, 0, 20}, {0, 20, 5, 15.2}, {5, 15.2, 8.4, 22}, {8.4, 22, 11.2, 20.4},
    {11.2, 20.4, 7.8, 13.8}, {7.8, 13.8, 13.8, 13.8}, {13.8, 13.8, 0, 0},
  }
  local function pass(w, c)
    for _, sg in ipairs(segs) do
      vh.draw.line(P(cx + sg[1]), Q(cy + sg[2]), P(cx + sg[3]), Q(cy + sg[4]), FS(w), c)
    end
  end
  pass(4.6, 0x0B0718F2)
  pass(2.4, 0xFFFFFFFF)
end

-- ================= 绘制 =================
local X0, X1 = 28, 1152
local CW = X1 - X0

local function truncate(s, max_units)
  if not s then return "" end
  if units(s) <= max_units then return s end
  local out, w = {}, 0
  for _, cp in utf8.codes(s) do
    local c = cw(cp)
    if w + c > max_units - 1 then break end
    out[#out + 1] = utf8.char(cp)
    w = w + c
  end
  return table.concat(out) .. "…"
end

local function draw_backdrop()
  vh.draw.rect(0, 0, 1, 1, 0x05030966)
  pcall(vh.draw.blur, P(0), Q(0), DX(DW), DY(DH), 0.010, 0x160B2AD8)
  grad(0, 0, DW, DH, C.BG1, C.BG2, false, 26, 0)
  -- 地图纹理：淡网格 + 等高环
  for gx = 96, 1100, 76 do solid(gx, 0, 1, DH, 0xFFFFFF08) end
  for gy = 70, 700, 70 do solid(0, gy, DW, 1, 0xFFFFFF07) end
  outline(760, -120, 360, 360, 0xFFFFFF10, 180, 1.2)
  outline(820, -60, 240, 240, 0xFFFFFF0C, 120, 1.2)
  outline(60, 500, 200, 200, 0xFFFFFF0C, 40, 1.2)
  outline(-40, 420, 260, 260, 0xFFFFFF09, 48, 1.2)
  txt("VI", 946, 520, 210, 0xFFFFFF12, 0, FT.num)
  outline(0.6, 0.6, DW - 1.2, DH - 1.2, 0xFFFFFF3D, 26, 1.2)
  grad(30, 10, DW - 60, 2.4, C.OCEAN, C.ORANGE, true, 1.2, 0)
end

local function draw_header()
  grad(28, 12, 40, 40, C.OCEAN, C.MAGENTA, true, 12, 0)
  txt("JM", 48, 21, 18, C.WHITE, 1, FT.num)
  txt(is_en() and "JaviMap · GTA6 Map" or "GTA6 内置地图", 78, 13, 19, C.CHAMP, 0, FT.bold)
  txt(is_en() and "by jav · JaviMap" or "加威出品 · JaviMap", 78, 39, 11.5, C.TEXT2, 0, FT.reg)

  local cur = current_task()
  if cur then
    txt(TF("当前目的地：%s", truncate(LOC.L_tname(cur), is_en() and 34 or 18)), X1, 13, 12.5, C.CHAMP, 2, FT.bold)
  else
    txt(T("尚未设置目的地"), X1, 13, 12, C.TEXT3, 2, FT.reg)
  end
  local pct = D.total > 0 and math.floor(D.total_done / D.total * 100 + 0.5) or 0
  txt(TF("已完成 %s / %s · %d%%", fmtnum(D.total_done), fmtnum(D.total), pct), X1, 38, 11, C.TEXT2, 2, FT.reg)
end

local function draw_tabs()
  solid(X0, 62, CW, 46, 0xFFFFFF0D, 15)
  outline(X0, 62, CW, 46, 0xFFFFFF16, 15, 1.0)
  local n = #TABS
  local pad = 6
  local w = (CW - pad * 2) / n
  local y, h = 67, 36
  local active_key = ui.tab
  if active_key == "search" then active_key = ui.search_back_tab or "home" end
  for i, tb in ipairs(TABS) do
    local x = X0 + pad + (i - 1) * w
    local active = (active_key == tb.key)
    local tb_key = tb.key
    local hov = hot(x + 1, y, w - 2, h, function() open_tab(tb_key) end)
    local c1, c2 = C.OCEAN, C.TEAL
    if tb.key == "random" then c1, c2 = BCOL.random.c1, BCOL.random.c2
    elseif tb.key == "egg" then c1, c2 = BCOL.egg.c1, BCOL.egg.c2
    elseif tb.key == "collectible" then c1, c2 = BCOL.collectible.c1, BCOL.collectible.c2
    elseif tb.key == "activity" then c1, c2 = BCOL.activity.c1, BCOL.activity.c2
    elseif tb.key == "pick" then c1, c2 = C.PINK, C.ORANGE
    elseif tb.key == "settings" then c1, c2 = C.VIOLET, C.MAGENTA
    end
    if active then
      grad(x + 1, y, w - 2, h, al(c1, 0x55), al(c2, 0x1E), true, 11, 0)
      outline(x + 1, y, w - 2, h, al(c1, 0xE0), 11, 1.4)
      grad(x + 22, y + h - 4, w - 44, 2.6, c1, c2, true, 1.3, 0)
    elseif hov then
      solid(x + 1, y, w - 2, h, 0xFFFFFF1A, 11)
    end
    local gx = x + 13
    grad(gx, y + 7, 22, 22, active and c1 or al(c1, 0x99), active and c2 or al(c2, 0x66), true, 7, 0)
    txt(is_en() and (LOC.TAB_GLYPH_EN[tb.key] or "·") or tb.glyph, gx + 11, y + 11, 11.5, C.WHITE, 1, FT.bold)
    txt(truncate(T(tb.label), 18), gx + 30, y + 10, is_en() and 12 or 13.5, active and C.CHAMP or C.TEXT2, 0, FT.bold)
  end
end

local function hint_chip_w(str)
  return math.max(18, units(str) * 10.2 + 10)
end

local function hint_width(h)
  local w = 0
  if h.p then w = w + hint_chip_w(h.p) + 4 end
  if h.k then w = w + hint_chip_w(h.k) + 4 end
  w = w + units(h.l) * 10.8
  return w
end

local function draw_chip(x, str, is_pad, y)
  local w = hint_chip_w(str)
  if is_pad then
    grad(x, y, w, 20, al(C.PINK, 0x3C), al(C.ORANGE, 0x22), true, 6, 0)
    outline(x, y, w, 20, al(C.PINK, 0x78), 6, 1.0)
  else
    solid(x, y, w, 20, 0xFFFFFF1C, 6)
    outline(x, y, w, 20, 0xFFFFFF30, 6, 1.0)
  end
  txt(str, x + w / 2, y + 4, 10.2, is_pad and C.WHITE or C.TEXT, 1, FT.bold)
  return x + w
end

local function chord_text()
  local out = {}
  for i, k in ipairs(chord_keys) do out[i] = pl(k) end
  return table.concat(out, "+")
end

local function footer_hints()
  local v = ui.view
  local A, B, X, Y = pl("a"), pl("b"), pl("x"), pl("y")
  local LB_RB = pl("lb") .. "/" .. pl("rb")
  local LT_RT = pl("lt") .. "/" .. pl("rt")
  local DP, RSTICK = pl("dpad"), pl("rstick")
  local LR = pl("left") .. pl("right")
  if v == "home" then
    return {
      { p = DP, k = "方向键", l = "选择" },
      { p = A, k = "回车", l = "进入" },
      { p = LB_RB, k = "Q/E", l = "切换标签", opt = true },
      { p = X, k = "F", l = "搜索" },
      { p = Y, k = "R", l = "随机", opt = true },
      { p = B, k = "Esc", l = "收起" },
    }
  elseif v == "bucket" then
    return {
      { p = DP, k = "方向键", l = "选择" },
      { p = LT_RT, k = "Home/End", l = "跳头尾", opt = true },
      { p = A, k = "回车", l = "进入" },
      { p = LB_RB, k = "Q/E", l = "切换标签", opt = true },
      { p = X, k = "F", l = "搜索", opt = true },
      { p = B, k = "Esc", l = "返回" },
    }
  elseif v == "search" then
    if ui.search_active then
      if is_en() then
        return {
          { k = "A-Z/0-9", l = "输入" },
          { p = A, k = "Enter", l = "完成输入" },
          { p = B, k = "Esc", l = "取消" },
          { k = "Ctrl+V", l = "粘贴中文", opt = true },
        }
      end
      return {
        { k = "字母/数字", l = "输入" },
        { k = "1-5/空格", l = "选字上屏" },
        { k = "←→/Tab", l = "换候选", opt = true },
        { p = A, k = "回车", l = "完成输入" },
        { p = B, k = "Esc", l = "取消" },
        { k = "Ctrl+V", l = "粘贴中文", opt = true },
      }
    end
    return {
      { p = DP .. "/" .. RSTICK, k = "方向键", l = "选择" },
      { p = LT_RT, k = "Home/End", l = "跳头尾", opt = true },
      { p = A, k = "回车", l = "设为目的地" },
      { p = "长按" .. A, k = "空格", l = "标记完成" },
      { p = LR, k = "←→", l = "筛选", opt = true },
      { p = LB_RB, k = "Q/E", l = "切换标签" },
      { p = X, k = "F", l = "改关键词", opt = true },
      { p = B, k = "Esc", l = "返回" },
    }
  elseif v == "list" then
    local cur = focused_task()
    local active = cur and S.active == cur.id
    return {
      { p = DP .. "/" .. RSTICK, k = "方向键", l = "选择" },
      { p = LT_RT, k = "Home/End", l = "跳头尾", opt = true },
      { p = A, k = "回车", l = active and "取消目的地" or "设为目的地" },
      { p = "长按" .. A, k = "空格", l = "标记完成" },
      { p = LR, k = "←→", l = "筛选" },
      { p = LB_RB, k = "Q/E", l = "切换标签" },
      { p = X, k = "F", l = "搜索", opt = true },
      { p = Y, k = "R", l = "随机", opt = true },
      { p = B, k = "Esc", l = "返回" },
    }
  elseif v == "pick" then
    return {
      { p = A, k = "回车/空格", l = "抽一个" },
      { p = Y, k = "R", l = "再抽一个", opt = true },
      { p = LB_RB, k = "Q/E", l = "切换标签" },
      { p = B, k = "Esc", l = "返回" },
    }
  elseif v == "settings" then
    return {
      { p = DP, k = "方向键", l = "选择" },
      { p = A, k = "回车", l = "切换/确认" },
      { p = LB_RB, k = "Q/E", l = "切换标签", opt = true },
      { p = B, k = "Esc", l = "返回" },
    }
  end
  return {}
end

local function draw_footer()
  solid(X0, 686, CW, 1, 0xFFFFFF1A)
  local hints = footer_hints()
  for _, h in ipairs(hints) do
    if h.p then h.p = T(h.p) end
    if h.k then h.k = T(h.k) end
    if h.l then h.l = T(h.l) end
  end
  local right = TF("左键 点选 · 右键 返回 · PgUp / %s 开关", chord_text())
  local reserve = units(right) * 10.5 + 18
  local function total(list)
    local w = 0
    for i, h in ipairs(list) do w = w + hint_width(h) + (i > 1 and 13 or 0) end
    return w
  end
  local avail = (X1 - X0) - reserve
  while #hints > 0 and total(hints) > avail do
    local dropped = false
    for i = #hints, 1, -1 do
      if hints[i].opt then table.remove(hints, i); dropped = true; break end
    end
    if not dropped then break end
  end
  local x, y = X0, 696
  for i, h in ipairs(hints) do
    if i > 1 then x = x + 13 end
    if h.p then x = draw_chip(x, h.p, true, y) + 4 end
    if h.k then x = draw_chip(x, h.k, false, y) + 4 end
    txt(h.l, x, y + 4, 10.8, C.TEXT2, 0, FT.reg)
    x = x + units(h.l) * 10.8
  end
  txt(right, X1, y + 4, 10.5, C.TEXT3, 2, FT.reg)
end

local function draw_home()
  txt(T("探索莱昂尼达"), X0, 116, 20, C.CHAMP, 0, FT.bold)
  txt(TF("共 %s 个点位的内容索引：查位置、看说明、一键设为游戏目的地。", fmtnum(D.total)), X0, 148, 12, C.TEXT2, 0, FT.reg)
  local cw2, ch, gx, gy = 553, 172, 18, 16
  local x0, y0 = X0, 174
  for i, b in ipairs(D.buckets) do
    local ri = math.floor((i - 1) / 2)
    local ci = (i - 1) % 2
    local x, y = x0 + ci * (cw2 + gx), y0 + ri * (ch + gy)
    local bc = BCOL[b.slug] or {}
    local c1, c2 = bc.c1 or C.PINK, bc.c2 or C.ORANGE
    local focused = (ui.card == i)
    local hov = hot(x, y, cw2, ch, function() ui.card = i; confirm_action() end)
    if hov and not focused then solid(x, y, cw2, ch, 0xFFFFFF12, 18) end
    if focused then
      grad(x, y, cw2, ch, al(c1, 0x5E), al(c2, 0x18), true, 18, 0)
      outline(x, y, cw2, ch, al(C.PINK, 0xF0), 18, 2.2)
      solid(x + 1, y + 18, 4, ch - 36, C.PINK, 2)
    else
      grad(x, y, cw2, ch, al(c1, 0x2A), al(c2, 0x0E), true, 18, 0)
      outline(x, y, cw2, ch, 0xFFFFFF20, 18, 1.2)
    end
    grad(x + 24, y + 22, 48, 48, c1, c2, true, 13, 0)
    txt(is_en() and ({ "R", "E", "C", "A" })[i] or (bc.glyph or "·"), x + 48, y + 32, 20, C.WHITE, 1, FT.bold)
    txt(LOC.L_bname(b), x + 86, y + 20, 20, C.CHAMP, 0, FT.bold)
    txt(truncate(T(bc.sub or ""), 44), x + 86, y + 50, 11.5, C.TEXT2, 0, FT.reg)
    local total = D.btotal[b.slug] or 0
    local done = D.bdone[b.slug] or 0
    local cnt = fmtnum(total)
    txt(cnt, x + 24, y + 86, 36, C.WHITE, 0, FT.num)
    txt(T("个点位"), x + 30 + #cnt * 20, y + 102, 12, C.TEXT2, 0, FT.reg)
    txt(TF("已完成 %s / %s", fmtnum(done), fmtnum(total)), x + cw2 - 26, y + 26, 12, C.GREEN, 2, FT.reg)
    txt("›", x + cw2 - 30, y + 92, 24, al(C.CHAMP, 0xCC), 2, FT.bold)
    local ratio = total > 0 and done / total or 0
    solid(x + 24, y + ch - 22, cw2 - 48, 5, 0xFFFFFF26, 2.5)
    if ratio > 0 then grad(x + 24, y + ch - 22, math.max(3, (cw2 - 48) * ratio), 5, c1, c2, true, 2.5, 0) end
  end

  local dy, dx, dw, dh = 552, X0, CW, 120
  grad(dx, dy, dw, dh, 0x201342E6, 0x140F26E6, true, 18, 0)
  outline(dx, dy, dw, dh, 0xFFFFFF1F, 18, 1.2)
  grad(dx + 1, dy + 16, 4, dh - 32, C.PINK, C.ORANGE, true, 2, 0)
  local t = current_task()
  if t then
    local hov_d = hot(dx, dy, dw, dh, function()
      local gg = D.groups[t.gi]
      if gg then open_group(gg.slug, "home", t.id) end
    end)
    if hov_d then outline(dx, dy, dw, dh, al(C.PINK, 0xAA), 18, 1.6) end
    local g = D.groups[t.gi]
    local b = D.buckets[D.bindex[g.bucket] or 0] or {}
    txt(T("当前目的地"), dx + 28, dy + 16, 11.5, C.PINKS, 0, FT.bold)
    txt(LOC.L_tname(t), dx + 28, dy + 38, 17, C.CHAMP, 0, FT.bold)
    local subline = LOC.L_bname(b)
    if LOC.L_gname(g) ~= "" and LOC.L_gname(g) ~= LOC.L_bname(b) then subline = subline .. " · " .. LOC.L_gname(g) end
    if LOC.L_area(t) ~= "" then subline = subline .. " · " .. LOC.L_area(t) end
    txt(truncate(subline, 72), dx + 28, dy + 68, 11.5, C.TEXT2, 0, FT.reg)
    txt(T("附近：") .. nearest_str(t), dx + 28, dy + 90, 11.5, C.TEAL, 0, FT.reg)
    txt(T("已同步到地图"), dx + dw - 26, dy + 18, 11.5, C.GREEN, 2, FT.reg)
    txt(TF("在列表中对该条目再按一次 %s 可取消", pl("a")), dx + dw - 26, dy + 90, 11, C.TEXT3, 2, FT.reg)
  else
    txt(T("尚未设置目的地"), dx + 28, dy + 28, 14, C.TEXT2, 0, FT.bold)
    txt(TF("从顶部标签进入大类，选中条目后短按 %s 即可在游戏地图上设置导航点。", pl("a")), dx + 28, dy + 64, 12, C.TEXT3, 0, FT.reg)
  end
end

local function draw_bucket()
  local slug = ui.bucket_slug
  local b = D.buckets[D.bindex[slug] or 0] or { name = slug or "" }
  local gs = D.bucket_groups[slug] or {}
  local n = #gs
  if n == 0 then return end
  local ROWS = 10
  if ui.bucket_focus < 1 then ui.bucket_focus = 1 end
  if ui.bucket_focus > n then ui.bucket_focus = n end
  if ui.bucket_focus < ui.bucket_scroll then ui.bucket_scroll = ui.bucket_focus end
  if ui.bucket_focus >= ui.bucket_scroll + ROWS then ui.bucket_scroll = ui.bucket_focus - ROWS + 1 end
  if ui.bucket_scroll < 1 then ui.bucket_scroll = 1 end
  local maxs = math.max(1, n - ROWS + 1)
  if ui.bucket_scroll > maxs then ui.bucket_scroll = maxs end

  local bc = BCOL[slug] or {}
  local c1, c2 = bc.c1 or C.PINK, bc.c2 or C.ORANGE
  txt(LOC.L_bname(b), X0, 116, 20, C.CHAMP, 0, FT.bold)
  txt(TF("共 %s 个点位 · %d 类 · 已完成 %s", fmtnum(D.btotal[slug]), n, fmtnum(D.bdone[slug])), X0, 148, 11.5, C.TEXT2, 0, FT.reg)
  txt(TF("上下选择分类 · %s 进入列表 · %s 返回", pl("a"), pl("b")), X1, 122, 11, C.TEXT3, 2, FT.reg)

  local x, y0, w, h, step = X0, 174, 470, 45, 49
  vh.draw.clip(P(x), Q(y0), DX(w), DY(ROWS * step))
  for r = 1, ROWS do
    local idx = ui.bucket_scroll + r - 1
    local gslug = gs[idx]
    if not gslug then break end
    local gi = D.gindex[gslug]
    local g = D.groups[gi]
    local yy = y0 + (r - 1) * step
    local focused = (idx == ui.bucket_focus)
    local hov = hot(x, yy, w, h, function() ui.bucket_focus = idx; confirm_action() end)
    if focused then
      grad(x, yy, w, h, al(C.PINK, 0x4C), 0x8A3DC116, true, 11, 0)
      outline(x, yy, w, h, al(C.PINK, 0xD8), 11, 1.6)
      solid(x + 1, yy + 10, 3.5, h - 20, C.PINK, 2)
    else
      if hov then solid(x, yy, w, h, 0xFFFFFF1C, 11) else solid(x, yy, w, h, 0xFFFFFF10, 11) end
    end
    txt(truncate(LOC.L_gname(g), 30), x + 18, yy + 6, 13.5, focused and C.CHAMP or C.TEXT, 0, FT.bold)
    local total = D.gtotal[gi] or 0
    local done = D.gdone[gi] or 0
    txt(TF("共 %s 个点位", fmtnum(total)), x + 18, yy + 25, 10.5, C.TEXT2, 0, FT.reg)
    local ratio = total > 0 and done / total or 0
    solid(x + w - 134, yy + 13, 116, 5, 0xFFFFFF26, 2.5)
    if ratio > 0 then grad(x + w - 134, yy + 13, math.max(3, 116 * ratio), 5, C.PINK, C.ORANGE, true, 2.5, 0) end
    txt(TF("已完成 %s", fmtnum(done)), x + w - 18, yy + 25, 10.5, C.GREEN, 2, FT.reg)
  end
  vh.draw.clip()
  txt(TF("第 %d / %d 类", ui.bucket_focus, n), x, 670, 11, C.TEXT3, 0, FT.reg)

  local dx, dy, dw, dh = 514, 174, 638, 498
  solid(dx, dy, dw, dh, C.CARD_DARK, 18)
  outline(dx, dy, dw, dh, 0xFFFFFF1F, 18, 1.2)
  grad(dx + 26, dy + 18, 36, 4, c1, c2, true, 2, 0)
  local gslug = gs[ui.bucket_focus]
  if gslug then
    local gi = D.gindex[gslug]
    local g = D.groups[gi]
    txt(LOC.L_gname(g), dx + 26, dy + 32, 18, C.CHAMP, 0, FT.bold)
    local total = D.gtotal[gi] or 0
    local done = D.gdone[gi] or 0
    local pct = total > 0 and math.floor(done / total * 100 + 0.5) or 0
    txt(TF("共 %s 个点位 · 已完成 %s（%d%%）", fmtnum(total), fmtnum(done), pct), dx + 26, dy + 62, 11.5, C.TEXT2, 0, FT.reg)
    local areas = D.top_areas[gi] or {}
    local disp_areas = areas
    if is_en() and D.area_en_of then
      disp_areas = {}
      local n = 0
      for _, a in ipairs(areas) do local ea = D.area_en_of[a] or (not LOC.has_cjk(a) and a or ""); if ea ~= "" then n = n + 1; disp_areas[n] = ea end end
    end
    local area_txt = #disp_areas > 0 and (T("主要分布：") .. table.concat(disp_areas, is_en() and ", " or "、")) or T("分布：全图各地")
    local y = dy + 86
    y = draw_para(area_txt, dx + 26, y, dw - 52, nil, 11.5, C.TEAL, FT.reg, 17) + 8
    solid(dx + 26, y, dw - 52, 1, 0xFFFFFF22)
    y = y + 14
    local guide = D.guides[gslug] or {}
    local max_y = dy + dh - 44
    y = draw_section(T("类说明"), (LOC.gfield(guide, "intro") ~= "") and LOC.gfield(guide, "intro") or generic_group_intro(gi), dx + 26, y, dw - 52, max_y, C.PINK)
    y = draw_section(T("触发方式"), (LOC.gfield(guide, "how") ~= "") and LOC.gfield(guide, "how") or T("到达图中标记的位置即可触发或拾取；具体条件以游戏内提示为准。"), dx + 26, y, dw - 52, max_y, C.ORANGE)
    local gtip = LOC.gfield(guide, "tip")
    if gtip ~= "" then
      y = draw_section(T("提示"), gtip, dx + 26, y, dw - 52, max_y, C.TEAL)
    end
    if y + 18 < max_y then
      txt(TF("按 %s 或回车进入本类列表，逐条查看并设为目的地。", pl("a")), dx + 26, max_y + 12, 11, C.TEXT3, 0, FT.reg)
    end
  end
end

local function draw_search_bar()
  local bx, by, bw, bh = X0, 110, 560, 40
  local active = ui.search_active
  local hov_box = hot(bx, by, bw, bh, function()
    ui.search_active = true
    ui.search_sel = ui.search_sel or 1
  end)
  if hov_box and not active then outline(bx, by, bw, bh, al(C.PINK, 0x88), 13, 1.4) end
  local q = search_text()
  local comp = ui.search_comp or ""
  local cands = ui.search_cands or {}
  if active then
    grad(bx, by, bw, bh, al(C.PINK, 0x42), 0x8A3DC118, true, 13, 0)
    outline(bx, by, bw, bh, al(C.PINK, 0xE8), 13, 1.8)
  else
    solid(bx, by, bw, bh, 0xFFFFFF10, 13)
    outline(bx, by, bw, bh, 0xFFFFFF26, 13, 1.2)
  end
  grad(bx + 8, by + 7, 26, 26, al(C.PINK, 0xCC), al(C.ORANGE, 0xCC), true, 8, 0)
  txt(T("搜"), bx + 21, by + 12, 11.5, C.WHITE, 1, FT.bold)
  local qx = bx + 44
  local shown = truncate(q, 29)
  if q == "" then
    txt(is_en() and (active and "Type English name or keywords" or "Press F to search · English / Ctrl+V") or (active and T("打拼音选字，或首字母 / 英文 / Ctrl+V 粘贴") or T("按 F 搜索 · 支持拼音选字与粘贴中文")), qx, by + 11, 13, C.TEXT3, 0, FT.reg)
  else
    txt(shown, qx, by + 8, 15, C.CHAMP, 0, FT.bold)
  end
  if active then
    local ok, now = pcall(vh.ticks)
    if not ok or type(now) ~= "number" then now = 0 end
    if math.floor(now / 450) % 2 == 0 then
      local cx = qx + units(shown) * 15 + 2
      if cx > bx + bw - 12 then cx = bx + bw - 12 end
      solid(cx, by + 9, 2, 22, C.CHAMP, 1)
    end
  end
  local rx = bx + bw + 18
  local has_cands = active and comp ~= "" and #cands > 0
  if active then
    txt(is_en() and "Typing · live results" or T("正在输入 · 实时筛选"), rx, 111, 12, C.PINKS, 0, FT.bold)
    if has_cands then
      txt(is_en() and "Enter finish · Esc cancel · Ctrl+V paste" or T("←→ 换候选 · 1-5 / 空格上屏 · 回车完成输入 · Esc 取消"), rx, 130, 10.5, C.TEXT3, 0, FT.reg)
    else
      txt(is_en() and "Ctrl+V paste · Enter done · Esc cancel" or T("Ctrl+V 粘贴中文 · 回车完成输入 · Esc 取消"), rx, 130, 10.5, C.TEXT3, 0, FT.reg)
    end
  else
    txt(is_en() and ("Press F / " .. pl("x") .. " to edit query") or ("按 F 或手柄 " .. pl("x") .. " 修改关键词"), rx, 111, 12, C.PINKS, 0, FT.bold)
    txt(is_en() and "English name / keyword / Ctrl+V paste" or T("支持拼音选字 / Ctrl+V 粘贴中文 / 首字母 / 英文名"), rx, 130, 10.5, C.TEXT3, 0, FT.reg)
  end
  if q ~= "" then
    local n = #ui.search_items
    local status
    if n == 0 then status = T("没有匹配结果")
    else status = TF("找到 %d 条", n) .. (ui.search_trunc and T("（只显示前 200 条，继续输入可缩小范围）") or "") end
    txt(status, rx, 149, 10.5, C.TEXT3, 0, FT.reg)
  end
  -- 候选条：搜索框正下方，最多 5 个，数字序号对应数字键
  if active and comp ~= "" then
    local cy = by + bh + 6
    if #cands > 0 then
      local cx = bx
      for i, c in ipairs(cands) do
        local label = ime_short(c.text, 5)
        local w = 30 + units(label) * 12.5
        local on = (i == (ui.search_sel or 1))
        local hov = hot(cx, cy, w, 30, function() ui.search_sel = i; ime_commit(i) end)
        if hov and not on then outline(cx, cy, w, 30, al(C.PINK, 0xAA), 9, 1.4) end
        if on then
          grad(cx, cy, w, 30, C.PINK, C.ORANGE, true, 9, 0)
        else
          solid(cx, cy, w, 30, 0xFFFFFF16, 9)
          outline(cx, cy, w, 30, 0xFFFFFF26, 9, 1.0)
        end
        txt(tostring(i), cx + 10, cy + 8, 11.5, on and C.WHITE or C.TEXT3, 0, FT.bold)
        txt(label, cx + 22, cy + 6, 12.5, on and C.WHITE or C.CHAMP, 0, FT.bold)
        cx = cx + w + 5
        if cx > bx + bw then break end
      end
    else
      txt(T("没有对应候选，回车按拼音/首字母搜索"), bx + 2, cy + 8, 11.5, C.TEXT3, 0, FT.reg)
    end
  end
end

-- ================= 条目配图（按需下载 + 本地缓存） =================
-- 配图文件名 i_<id>.jpg 放在模组目录根下（vh.texture 只认模组目录里的文件名，不接受子目录）。
-- 当前条目没有本地图时，写 img_req.txt 请宿主插件调 gta6-map-img.exe 下载并转码；
-- 这里每 0.3 秒试一次 vh.texture，文件出现就显示；等 25 秒还没有就标记失败，不再重试。
local IMG = { loaded = {}, failed = {}, seq = 0, pending_id = nil, pending_at = 0, poll_at = 0 }
local IMG_POLL_MS = 300
local IMG_WAIT_MS = 25000
local IMG_RETRY_MS = 15000   -- 失败后 15 秒允许再次聚焦时自动重试（不等同于整局卡死）

local function img_ticks()
  local ok, now = pcall(vh.ticks)
  if ok and type(now) == "number" then return now end
  return 0
end

local function img_info(t)
  if not t then return nil, false end
  if t.img and t.img ~= "" then return t.img, false end
  if t.thumb and t.thumb ~= "" then return t.thumb, true end
  return nil, false
end

-- 返回 texture, 状态(ok/wait/idle/failed/none), 是否位置示意图
local function img_texture(t)
  local url, is_thumb = img_info(t)
  if not url then return nil, "none", false end
  local tex = IMG.loaded[t.id]
  if tex then return tex, "ok", is_thumb end
  local now = img_ticks()
  if IMG.failed[t.id] then
    if now - IMG.failed[t.id] < IMG_RETRY_MS then return nil, "failed", is_thumb end
    IMG.failed[t.id] = nil
  end
  if now < IMG.poll_at then
    return nil, (IMG.pending_id == t.id) and "wait" or "idle", is_thumb
  end
  IMG.poll_at = now + IMG_POLL_MS
  tex = vh.texture("i_" .. t.id .. ".jpg")
  if tex then
    IMG.loaded[t.id] = tex
    if IMG.pending_id == t.id then IMG.pending_id = nil end
    return tex, "ok", is_thumb
  end
  if IMG.pending_id == t.id then
    if now - IMG.pending_at > IMG_WAIT_MS then
      IMG.failed[t.id] = now
      IMG.pending_id = nil
      pcall(vh.write_file, "img_req.txt", "")
      return nil, "failed", is_thumb
    end
    return nil, "wait", is_thumb
  end
  -- 第一次见到这个条目且本地没有图：发下载请求（带时间戳序号，保证宿主插件能识别出新请求）
  IMG.seq = IMG.seq + 1
  IMG.pending_id = t.id
  IMG.pending_at = now
  pcall(vh.write_file, "img_req.txt", string.format("%s %s #%d-%d", t.id, url, IMG.seq, now))
  return nil, "wait", is_thumb
end

local function draw_list(is_search)
  local items = current_list()
  local n = #items
  if is_search then
    draw_search_bar()
  else
    local gi = D.gindex[ui.group_slug]
    local g = D.groups[gi] or { name = "列表", slug = "", bucket = "" }
    local title = LOC.L_gname(g)
    local b = D.buckets[D.bindex[g.bucket] or 0] or {}
    local subtitle = LOC.L_bname(b) .. " · " .. TF("共 %s 个点位", fmtnum(D.gtotal[gi]))
    txt(title, X0, 116, 20, C.CHAMP, 0, FT.bold)
    txt(subtitle, X0, 148, 11.5, C.TEXT2, 0, FT.reg)

    local fw, gap = is_en() and 74 or 62, 5
    local fx = X1 - (#FILTERS * (fw + gap) - gap)
    for i, f in ipairs(FILTERS) do
      local on = (ui.list_filter == i)
      local hov = hot(fx, 118, fw, 26, function() ui.list_filter = i; ui.list_focus = 1; ui.list_scroll = 1 end)
      if hov and not on then outline(fx, 118, fw, 26, al(C.PINK, 0xAA), 13, 1.4) end
      if on then grad(fx, 118, fw, 26, C.PINK, C.ORANGE, true, 13, 0)
      else solid(fx, 118, fw, 26, 0xFFFFFF1A, 13) end
      txt(T(f.label), fx + fw / 2, 123, 11.5, on and C.WHITE or C.TEXT2, 1, on and FT.bold or FT.reg)
      fx = fx + fw + gap
    end
  end

  local ROWS = is_search and 9 or 10
  if n == 0 then
    ui.list_focus = 1
    ui.list_scroll = 1
  else
    if ui.list_focus < 1 then ui.list_focus = 1 end
    if ui.list_focus > n then ui.list_focus = n end
    if ui.list_focus < ui.list_scroll then ui.list_scroll = ui.list_focus end
    if ui.list_focus >= ui.list_scroll + ROWS then ui.list_scroll = ui.list_focus - ROWS + 1 end
    local maxs = math.max(1, n - ROWS + 1)
    if ui.list_scroll > maxs then ui.list_scroll = maxs end
    if ui.list_scroll < 1 then ui.list_scroll = 1 end
  end
  local x, y0, w, h, step = X0, is_search and 196 or 174, 480, 45, 49
  if n == 0 then
    local et, es
    if is_search then
      if search_text() == "" then
        et = is_en() and (ui.search_active and "Type English keywords" or "No search query") or (ui.search_active and T("输入拼音选字，或 Ctrl+V 粘贴中文") or T("还没有搜索关键词"))
        es = is_en() and "Search by English name, type or tag. Ctrl+V to paste." or T("例：打 tejing 选 \"特警\"；Ctrl+V 粘贴中文；也可全拼/首字母/英文")
      else
        et = T("没有符合条件的条目")
        es = T("换个关键词或拼音再试。")
      end
    else
      et = T("没有符合条件的条目")
      es = T("左右键切换筛选看看。")
    end
    txt(et, x + 8, y0 + 30, 14, C.TEXT2, 0, FT.bold)
    txt(es, x + 8, y0 + 58, 11.5, C.TEXT3, 0, FT.reg)
  end
  vh.draw.clip(P(x), Q(y0), DX(w), DY(ROWS * step))
  for r = 1, ROWS do
    local idx = ui.list_scroll + r - 1
    local t = items[idx]
    if not t then break end
    local yy = y0 + (r - 1) * step
    local focused = (idx == ui.list_focus)
    local hov = hot(x, yy, w, h, function() ui.list_focus = idx; confirm_action() end)
    if focused then
      grad(x, yy, w, h, al(C.PINK, 0x4A), 0x8A3DC116, true, 11, 0)
      outline(x, yy, w, h, al(C.PINK, 0xD8), 11, 1.6)
      solid(x + 1, yy + 10, 3.5, h - 20, C.PINK, 2)
    else
      if hov then solid(x, yy, w, h, 0xFFFFFF1C, 11) else solid(x, yy, w, h, 0xFFFFFF10, 11) end
    end
    local done = S.done[t.id] ~= nil
    txt(done and "✓" or "○", x + 16, yy + 12, 14, done and C.GREEN or C.TEXT3, 0, FT.bold)
    txt(truncate(LOC.L_tname(t), 42), x + 40, yy + 5, 14, focused and C.CHAMP or C.TEXT, 0, FT.bold)
    local sub, tail
    if is_search then
      local g = D.groups[t.gi]
      sub = LOC.L_gname(g) .. " · " .. LOC.L_area(t)
      tail = ""
    else
      local pos = nil
      local arr = D.bygroup[t.gi] or {}
      for i, it in ipairs(arr) do
        if it.id == t.id then pos = i; break end
      end
      sub = LOC.L_area(t)
      tail = TF(" · 本类第 %s 个", tostring(pos or idx))
    end
    local sub_s = truncate(sub, is_en() and 26 or 30)
    local sx = x + 40
    txt(sub_s, sx, yy + 25, 11, C.TEXT2, 0, FT.reg)
    sx = sx + units(sub_s) * 11
    if t.tag and t.tag ~= "" then
      local bg, fg = tag_colors(t.tag)
      local ttag = LOC.tag_txt(t.tag)
      local pw = units(ttag) * 10 + 16
      if sx + 14 + pw < x + w - 96 then
        sx = draw_pill(sx + 6, yy + 23, ttag, 10, bg, fg, 19)
      end
    end
    if tail ~= "" and (sx + units(tail) * 10 + 18) < (x + w - (S.active == t.id and 88 or 6)) then
      txt(tail, sx + 2, yy + 25, 10.5, C.TEXT3, 0, FT.reg)
    end
    if S.active == t.id then
      solid(x + w - 84, yy + 11, 70, 22, al(C.PINK, 0x38), 11)
      outline(x + w - 84, yy + 11, 70, 22, al(C.PINK, 0xAA), 11, 1.2)
      txt(T("目的地"), x + w - 49, yy + 15, 11, C.CHAMP, 1, FT.bold)
    end
  end
  vh.draw.clip()
  if n > 0 then
    txt(TF("第 %d / %d 条", ui.list_focus, n), x, 670, 11, C.TEXT3, 0, FT.reg)
  end

  local dx, dy, dw, dh = 524, 174, 628, 500
  solid(dx, dy, dw, dh, C.CARD_DARK, 18)
  outline(dx, dy, dw, dh, 0xFFFFFF1F, 18, 1.2)
  grad(dx + 26, dy + 16, 36, 4, C.PINK, C.ORANGE, true, 2, 0)
  local t = items[ui.list_focus]
  if not t then
    txt(T("没有可显示的条目"), dx + 26, dy + 150, 14, C.TEXT3, 0, FT.bold)
  else
    local g = D.groups[t.gi]
    local tx = dx + 26
    local img_url, is_thumb = img_info(t)
    local has_img = img_url ~= nil
    local img_tex, img_st = nil, "none"
    if has_img then img_tex, img_st = img_texture(t) end
    local iw, ih = 224, 126
    local ix, iy = dx + dw - 26 - iw, dy + 24
    local head_w = has_img and (dw - 52 - iw - 18) or (dw - 52)
    local px = tx
    px = draw_pill(px, dy + 26, truncate(LOC.L_gname(g), is_en() and 20 or 40), 11, al(C.PINK, 0x3A), C.PINKS, 22)
    if (not is_en()) and t.area and t.area ~= "" then
      px = draw_pill(px, dy + 26, t.area, 11, al(C.TEAL, 0x20), C.TEAL, 22)
    end
    if t.tag and t.tag ~= "" then
      local tbg, tfg = tag_colors(t.tag)
      px = draw_pill(px, dy + 26, truncate(LOC.tag_txt(t.tag), 18), 11, tbg, tfg, 22)
    end
    local ty = dy + 56
    local title_lines = wrap_lines(LOC.L_tname(t), math.floor(head_w / 17))
    for i = 1, math.min(#title_lines, 2) do
      txt(title_lines[i], tx, ty, 17, C.CHAMP, 0, FT.bold)
      ty = ty + 24
    end
    txt(TF("坐标 %.0f, %.0f", t.x, t.y), tx, ty + 2, 11, C.TEXT3, 0, FT.reg)
    txt(T("附近：") .. nearest_str(t), tx, ty + 19, 11.5, C.TEAL, 0, FT.reg)
    ty = ty + 44
    if has_img then
      solid(ix, iy, iw, ih, 0x0D0718FF, 12)
      if img_tex then
        vh.draw.image(img_tex, P(ix), Q(iy), DX(iw), DY(ih), 1.0)
        if is_thumb then
          solid(ix + iw - 60, iy + ih - 22, 54, 17, 0x140F26D8, 5)
          txt(T("位置示意"), ix + iw - 33, iy + ih - 19, 9.5, C.TEAL, 1, FT.reg)
        end
      else
        local ph
        if img_st == "failed" then
          ph = is_en() and "Image unavailable right now" or (is_thumb and T("位置示意图暂不可用，稍后自动重试") or T("配图暂不可用，稍后自动重试"))
        else
          ph = is_en() and "Loading image…" or (is_thumb and T("位置图加载中…") or T("配图加载中…"))
        end
        txt(ph, ix + iw / 2, iy + ih / 2 - 8, 11.5, C.TEXT3, 1, FT.reg)
      end
      outline(ix, iy, iw, ih, 0xFFFFFF2E, 12, 1.2)
      if iy + ih + 8 > ty then ty = iy + ih + 8 end
    end
    solid(tx, ty, dw - 52, 1, 0xFFFFFF22)
    ty = ty + 13
    local body_max = dy + dh - 58
    local guide = D.guides[g.slug] or {}
    local desc = ""
    if is_en() then
      desc = (t.desc_en and t.desc_en ~= "") and t.desc_en or generic_group_intro(t.gi)
    else
      desc = (t.desc and t.desc ~= "") and t.desc or generic_group_intro(t.gi)
    end
    local how = LOC.gfield(guide, "how")
    local trigger = is_en() and ((how ~= "") and how or T("到达图中标记的位置即可触发或拾取；具体条件以游戏内提示为准。"))
      or ((t.trig and t.trig ~= "") and t.trig or ((how ~= "") and how or T("到达图中标记的位置即可触发或拾取；具体条件以游戏内提示为准。")))
    vh.draw.clip(P(tx - 2), Q(ty - 2), DX(dw - 48), DY(body_max - ty + 4))
    ty = draw_section(T("背景"), desc, tx, ty, dw - 52, body_max, C.PINK)
    ty = draw_section(T("触发条件"), trigger, tx, ty, dw - 52, body_max, C.ORANGE)
    local tip = LOC.gfield(guide, "tip")
    if tip ~= "" then
      ty = draw_section(T("提示"), tip, tx, ty, dw - 52, body_max, C.TEAL)
    end
    if t.note and t.note ~= "" and not (is_en() and LOC.has_cjk(t.note)) then
      ty = draw_section(T("补充"), t.note, tx, ty, dw - 52, body_max, C.TEXT3)
    end
    vh.draw.clip()

    local by = dy + dh - 44
    local active = (S.active == t.id)
    local bw1, bw2 = 200, 236
    if hot(tx, by, bw1, 32, function() set_destination(t) end) then
      outline(tx, by, bw1, 32, 0xFFFFFFFF, 11, 2.0)
    end
    if hot(tx + bw1 + 12, by, bw2, 32, function() toggle_done(t) end) then
      outline(tx + bw1 + 12, by, bw2, 32, 0xFFFFFFFF, 11, 2.0)
    end
    if active then
      solid(tx, by, bw1, 32, al(C.TEAL, 0x22), 11)
      outline(tx, by, bw1, 32, al(C.TEAL, 0x99), 11, 1.4)
      txt(TF("再按 %s 取消目的地", pl("a")), tx + bw1 / 2, by + 8, 12, C.TEAL, 1, FT.bold)
    else
      grad(tx, by, bw1, 32, C.PINK, C.ORANGE, true, 11, 0)
      txt(pl("a") .. T(" 设为目的地"), tx + bw1 / 2, by + 8, 12.5, C.WHITE, 1, FT.bold)
    end
    local bx2 = tx + bw1 + 12
    local done = S.done[t.id] ~= nil
    if done then
      solid(bx2, by, bw2, 32, al(C.GREEN, 0x22), 11)
      outline(bx2, by, bw2, 32, al(C.GREEN, 0x88), 11, 1.4)
      txt(TF("已完成 · 长按 %s / 空格取消", pl("a")), bx2 + bw2 / 2, by + 8, 12, C.GREEN, 1, FT.reg)
    else
      solid(bx2, by, bw2, 32, 0xFFFFFF1C, 11)
      txt(TF("长按 %s / 空格 标记完成", pl("a")), bx2 + bw2 / 2, by + 8, 12, C.TEXT2, 1, FT.reg)
    end
  end
end

local function draw_pick()
  txt(T("随机来一个"), X0, 116, 20, C.CHAMP, 0, FT.bold)
  txt(T("从还没完成的条目里随机抽一条，直接设成目的地并打开它的说明。"), X0, 148, 11.5, C.TEXT2, 0, FT.reg)
  local w, h = 720, 344
  local x, y = (DW - w) / 2, 208
  grad(x, y, w, h, al(C.PINK, 0x2E), 0x140F26E6, false, 20, 0)
  outline(x, y, w, h, al(C.PINK, 0x88), 20, 1.6)
  grad(x + w / 2 - 38, y + 34, 76, 76, C.PINK, C.ORANGE, true, 22, 0)
  txt(is_en() and "?" or "抽", x + w / 2, y + 52, 34, C.WHITE, 1, FT.bold)
  txt(T("随机来一个"), x + w / 2, y + 130, 24, C.CHAMP, 1, FT.bold)
  txt(T("默认不会抽到已完成的条目；可在设置里打开“允许随机重复”。"), x + w / 2, y + 170, 12, C.TEXT2, 1, FT.reg)
  grad(x + w / 2 - 150, y + 204, 300, 44, C.PINK, C.ORANGE, true, 14, 0)
  txt(is_en() and (pl("a") .. " / Enter / Space  Roll") or (pl("a") .. " / 回车 / 空格  抽一个"), x + w / 2, y + 216, 14.5, C.WHITE, 1, FT.bold)
  if hot(x + w / 2 - 150, y + 204, 300, 44, function() act_random() end) then
    outline(x + w / 2 - 150, y + 204, 300, 44, 0xFFFFFFFF, 14, 2.0)
  end
  txt(T("抽到后会立刻设为目的地并在游戏地图上标出，同时跳到它所在的列表。"), x + w / 2, y + 268, 11.5, C.TEXT3, 1, FT.reg)
end

local function draw_settings()
  txt(T("设置"), X0, 116, 20, C.CHAMP, 0, FT.bold)
  txt(T("显示偏好与进度管理"), X0, 148, 11.5, C.TEXT2, 0, FT.reg)
  local rows = {
    { title = T("语言 / Language"), sub = T("默认跟随系统语言，按 A 或左右键切换"), lang = true },
    { title = T("自动导航点"), sub = T("设目的地时在游戏地图上放置原生导航点"), pref = "auto_waypoint" },
    { title = T("自己画黄点标记"), sub = T("额外绘制一个带名称的黄色位置标记"), pref = "self_marker" },
    { title = T("允许随机重复"), sub = T("随机时也允许抽到已经完成的条目"), pref = "allow_repeat" },
    { title = T("重置全部进度"), sub = T("清空完成记录和目的地，操作前会二次确认"), danger = true },
    { title = T("返回概览"), sub = TF("或按 %s 回到概览", pl("b")) },
  }
  local x, y0, w, h, step = X0, 176, 620, 52, 60
  for i, row in ipairs(rows) do
    local yy = y0 + (i - 1) * step
    local focused = (ui.settings_focus == i)
    local hov = hot(x, yy, w, h, function() ui.settings_focus = i; settings_activate() end)
    if hov and not focused then outline(x, yy, w, h, al(C.PINK, 0x88), 13, 1.4) end
    if focused then
      grad(x, yy, w, h, al(C.PINK, 0x4A), 0x8A3DC116, true, 13, 0)
      outline(x, yy, w, h, al(C.PINK, 0xD8), 13, 1.8)
      solid(x + 1, yy + 12, 3.5, h - 24, C.PINK, 2)
    else
      solid(x, yy, w, h, 0xFFFFFF10, 13)
    end
    local tc = row.danger and C.RED or (focused and C.CHAMP or C.TEXT)
    txt(row.title, x + 22, yy + 7, 14.5, tc, 0, FT.bold)
    txt(row.sub, x + 22, yy + 30, 10.8, C.TEXT2, 0, FT.reg)
    if row.lang then
      local cur_lbl = (S.lang_mode == "zh") and "中文" or ((S.lang_mode == "en") and "English" or T("跟随系统"))
      local lx, lw = x + w - 136, 112
      solid(lx, yy + 14, lw, 24, al(C.TEAL, 0x2C), 12)
      outline(lx, yy + 14, lw, 24, al(C.TEAL, 0x88), 12, 1.0)
      txt("‹ " .. cur_lbl .. " ›", lx + lw / 2, yy + 19, 11.5, C.TEAL, 1, FT.bold)
    elseif row.pref then
      local on
      if row.pref == "allow_repeat" then on = S.prefs.allow_repeat == true else on = S.prefs[row.pref] ~= false end
      txt(on and T("开") or T("关"), x + w - 96, yy + 18, 11.5, on and C.GREEN or C.TEXT3, 2, FT.bold)
      local sx, sy = x + w - 82, yy + 14
      if on then
        grad(sx, sy, 48, 24, C.PINK, C.ORANGE, true, 12, 0)
        solid(sx + 26, sy + 3, 18, 18, C.WHITE, 9)
      else
        solid(sx, sy, 48, 24, 0xFFFFFF33, 12)
        solid(sx + 4, sy + 3, 18, 18, 0xD8D2E2, 9)
      end
    else
      txt("›", x + w - 26, yy + 12, 20, row.danger and al(C.RED, 0xDD) or C.TEXT3, 2, FT.bold)
    end
  end

  local dx, dy, dw, dh = 676, 176, 476, 430
  solid(dx, dy, dw, dh, C.CARD_DARK, 18)
  outline(dx, dy, dw, dh, 0xFFFFFF1F, 18, 1.2)
  txt(T("完成统计"), dx + 24, dy + 18, 14, C.CHAMP, 0, FT.bold)
  local pct = D.total > 0 and math.floor(D.total_done / D.total * 100 + 0.5) or 0
  txt(TF("总进度 %s / %s（%d%%）", fmtnum(D.total_done), fmtnum(D.total), pct), dx + 24, dy + 46, 11.5, C.TEXT2, 0, FT.reg)
  local yy = dy + 80
  for _, b in ipairs(D.buckets) do
    local bc = BCOL[b.slug] or {}
    local total = D.btotal[b.slug] or 0
    local done = D.bdone[b.slug] or 0
    txt(LOC.L_bname(b), dx + 24, yy, 12, C.TEXT, 0, FT.reg)
    txt(string.format("%s / %s", fmtnum(done), fmtnum(total)), dx + dw - 24, yy, 11.5, C.GREEN, 2, FT.reg)
    solid(dx + 24, yy + 20, dw - 48, 4, 0xFFFFFF26, 2)
    local ratio = total > 0 and done / total or 0
    if ratio > 0 then grad(dx + 24, yy + 20, math.max(3, (dw - 48) * ratio), 4, bc.c1 or C.PINK, bc.c2 or C.ORANGE, true, 2, 0) end
    yy = yy + 44
  end
  draw_para(T("进度存在模组目录的 progress.json，和游戏存档无关；换设备前先备份这个文件。"),
    dx + 24, dy + dh - 58, dw - 48, dy + dh - 8, 10.5, C.TEXT3, FT.reg, 16)
end

local function draw_notice()
  if not ui.notice or ui.notice == "" then return end
  local now = (vh.ticks and vh.ticks()) or 0
  if now > ui.notice_until then
    ui.notice = ""
    return
  end
  local w = math.min(760, units(ui.notice) * 12 + 52)
  local x = (DW - w) / 2
  solid(x, 16, w, 34, 0x1A1030EE, 17)
  outline(x, 16, w, 34, al(C.PINK, 0x99), 17, 1.4)
  txt(ui.notice, DW / 2, 24, 12.5, C.CHAMP, 1, FT.bold)
end

local function draw_confirm()
  vh.draw.rect(0, 0, 1, 1, 0x06040CAA)
  local x, y, w, h = 350, 252, 480, 232
  grad(x, y, w, h, C.BG1, C.BG2, false, 20, 0)
  outline(x, y, w, h, al(C.PINK, 0xCC), 20, 1.6)
  txt(T("重置全部进度？"), x + 32, y + 30, 19, C.CHAMP, 0, FT.bold)
  draw_para(T("会清空全部完成记录，并清除当前目的地。此操作不能撤销。"), x + 32, y + 72, w - 64, y + h - 80, 12.5, C.TEXT2, FT.reg, 19)
  local by = y + h - 64
  grad(x + 32, by, 196, 40, C.PINK, C.ORANGE, true, 12, 0)
  txt(pl("a") .. " / " .. T("确认重置"), x + 32 + 98, by + 12, 13, C.WHITE, 1, FT.bold)
  solid(x + 244, by, 204, 40, 0xFFFFFF20, 12)
  txt(pl("b") .. " / Esc" .. T(" 取消"), x + 244 + 102, by + 12, 13, C.TEXT, 1, FT.reg)
  if hot(x + 32, by, 196, 40, function() do_reset() end, true) then
    outline(x + 32, by, 196, 40, 0xFFFFFFFF, 12, 2.0)
  end
  if hot(x + 244, by, 204, 40, function() ui.confirm = nil end, true) then
    outline(x + 244, by, 204, 40, al(C.PINK, 0xFF), 12, 2.0)
  end
end

local function draw()
  if not ui.open then return end
  ensure_fonts()
  layout()
  HITS = {}
  if not ui.layout_logged then
    ui.layout_logged = true
    vh.log(string.format("layout screen=%s sw=%.0f sh=%.0f k=%.3f ox=%.1f oy=%.1f panel=%.0fx%.0f",
      tostring(V.raw), V.sw, V.sh, V.k, V.ox, V.oy, DW * V.k, DH * V.k))
  end
  draw_backdrop()
  draw_header()
  draw_tabs()
  if ui.view == "home" then draw_home()
  elseif ui.view == "bucket" then draw_bucket()
  elseif ui.view == "list" then draw_list(false)
  elseif ui.view == "search" then draw_list(true)
  elseif ui.view == "pick" then draw_pick()
  elseif ui.view == "settings" then draw_settings() end
  draw_footer()
  draw_notice()
  if ui.confirm then draw_confirm() end
  MOUSE.hover = find_hit(MOUSE.px, MOUSE.py)
  draw_mouse_cursor()
end

local draw_error_logged = false
local function draw_safe()
  local ok, err = pcall(draw)
  if not ok and not draw_error_logged then
    draw_error_logged = true
    vh.log("draw error: " .. tostring(err))
  end
end

-- ================= 输入 =================
local owner = nil
local prev_chord = false
local pad_prev = {}
local a_down_ticks = nil
local a_long = false
local a_view = nil
local a_swallow = false
-- 右摇杆滚动状态：rs_dir 为 -1 上 / 1 下 / 0 回中；左摇杆同理用 ls_dir
local rs_dir = 0
local rs_next = 0
local ls_dir = 0
local ls_next = 0
local RS_ON, RS_OFF = 0.58, 0.35
local RS_DELAY_MS, RS_REPEAT_MS = 380, 85
local RS_TRIGGER_ON = 0.5
local PAD_KEYS = { "a", "b", "x", "y", "lb", "rb", "lt", "rt", "up", "down", "left", "right", "start", "back", "ls", "rs" }

local function tick_now()
  local ok, t = pcall(vh.ticks)
  if ok and type(t) == "number" then return t end
  return os.time() * 1000
end

local function kp(name)
  local ok, r = pcall(vh.key_pressed, name)
  return ok and r
end

local function chord_held(pad, keys)
  if not pad then return false end
  for i = 1, #keys do
    if not pad[keys[i]] then return false end
  end
  return true
end

local function load_chord()
  local keys = nil
  local text = vh.read_file(CFG_FILE)
  if text and text ~= "" then
    local ok, cfg = pcall(vh.json.decode, text)
    if ok and type(cfg) == "table" then
      if type(cfg.pad_style) == "string" then PAD_STYLE_CFG = string.lower(cfg.pad_style) end
      if type(cfg.chord) == "string" then
        keys = {}
        for k in string.gmatch(cfg.chord, "[^+,%s]+") do
          keys[#keys + 1] = string.lower(k)
        end
      end
    end
  end
  if not keys or #keys == 0 then keys = { "rs", "left" } end
  return keys
end

local function pad_snap(pad)
  local s = {}
  if pad then
    for _, k in ipairs(PAD_KEYS) do
      if k == "lt" or k == "rt" then
        s[k] = tonumber(pad[k]) or 0
      else
        s[k] = pad[k] and true or false
      end
    end
  end
  return s
end

local function pad_any(pad)
  if not pad then return false end
  for _, k in ipairs(PAD_KEYS) do
    if k ~= "lt" and k ~= "rt" and pad[k] then return true end
  end
  if math.abs(pad.lx or 0) > 0.55 or math.abs(pad.ly or 0) > 0.55 then return true end
  if math.abs(pad.rx or 0) > 0.55 or math.abs(pad.ry or 0) > 0.55 then return true end
  if (pad.lt or 0) > 0.3 or (pad.rt or 0) > 0.3 then return true end
  return false
end

local function emit_panel_open(is_open)
  if vh.emit then pcall(vh.emit, EVENT_PANEL, { open = is_open and true or false }) end
end

local function open_panel()
  LOC.refresh_sys_lang()
  if ui.open then return end
  if not owner then
    local o, why = vh.input_owner(OWNER_NAME, OWNER_BLOCK)
    if not o then
      vh.log("input_owner failed: " .. tostring(why))
      pcall(vh.notify, T("无法接管输入：") .. tostring(why or T("被其他菜单占用")))
      return
    end
    owner = o
  end
  ui.open = true
  -- 面板关闭时插件会杀掉未完成的下载；重开时清掉旧的等待/失败标记，让条目重新尝试
  IMG.pending_id = nil
  IMG.pending_at = 0
  IMG.failed = {}
  pcall(vh.write_file, "img_req.txt", "")
  ui.gate = true
  ui.confirm = nil
  MOUSE.pl, MOUSE.pr = true, true
  MOUSE.wheel = 0
  MOUSE.ext_ok = false
  MOUSE.pending = {}
  MOUSE.seen_lc = nil
  MOUSE.seen_rc = nil
  if MOUSE.px < 0 or MOUSE.py < 0 or MOUSE.px > DW or MOUSE.py > DH then
    MOUSE.px, MOUSE.py = DW / 2, DH / 2
  end
  pad_prev = {}
  a_down_ticks = nil
  a_long = false
  a_swallow = false
  rs_dir = 0
  rs_next = 0
  ui.layout_logged = false
  ui.search_active = false
  ime_clear_comp()
  ls_dir = 0
  ls_next = 0
  restore_ui()
  -- 重开定位：设过目的地（或上次选过条目）时，直接进该条目所在列表页并选中它，不回到主界面
  local jump_t = (S.active and D.byid[S.active]) or (S.last_selected and D.byid[S.last_selected]) or nil
  if jump_t and jump_t.gi and D.groups[jump_t.gi] then
    local g = D.groups[jump_t.gi]
    ui.group_slug = g.slug
    ui.tab = g.bucket
    ui.bucket_slug = g.bucket
    local gs = D.bucket_groups[g.bucket] or {}
    ui.prev_bucket_focus = 1
    for bi, bslug in ipairs(gs) do if bslug == g.slug then ui.prev_bucket_focus = bi; break end end
    ui.list_origin = (#gs > 1) and "bucket" or "tab"
    ui.view = "list"
    ui.list_filter = 1
    ui.confirm = nil
    local arr = current_list()
    for idx, it in ipairs(arr) do
      if it.id == jump_t.id then
        ui.list_focus = idx
        ui.list_scroll = math.max(1, idx - 4)
        break
      end
    end
  end
  pcall(vh.perf, "reset")
  emit_panel_open(true)
  vh.log("panel open (" .. tostring(ui.view) .. ")")
end

local function close_panel(reason)
  if not ui.open and not owner then return end
  ui.search_active = false
  ime_clear_comp()
  snapshot_ui()
  save_state()
  if owner then pcall(vh.input_owner_close, owner); owner = nil end
  ui.open = false
  ui.gate = false
  ui.confirm = nil
  pad_prev = {}
  a_down_ticks = nil
  a_long = false
  a_swallow = false
  rs_dir = 0
  rs_next = 0
  ls_dir = 0
  ls_next = 0
  emit_panel_open(false)
  local okp, avg, most = pcall(vh.perf)
  if okp and type(avg) == "number" then
    vh.log(string.format("panel close (%s) perf avg=%.2fms most=%.2fms", tostring(reason), avg, tonumber(most) or 0))
  else
    vh.log("panel close (" .. tostring(reason) .. ")")
  end
end

local function handle_mouse()
  if not ui.open then
    MOUSE.pending = {}
    MOUSE.wheel = 0
    return
  end
  local now = tick_now()
  if MOUSE.ext_ok then
    local wx, wy = MOUSE.ext_x, MOUSE.ext_y
    local k = (V.k and V.k > 0) and V.k or 1
    local px = (wx * (V.sw or 1920) - (V.ox or 0)) / k
    local py = (wy * (V.sh or 1080) - (V.oy or 0)) / k
    if math.abs(px - MOUSE.px) > 1.0 or math.abs(py - MOUSE.py) > 1.0 then MOUSE.last_move_t = now end
    MOUSE.px, MOUSE.py = px, py
    MOUSE.active = (now - (MOUSE.last_move_t or 0)) < 3000
    MOUSE.hover = find_hit(px, py)
  end

  local w = MOUSE.wheel
  MOUSE.wheel = 0
  if w ~= 0 and not ui.confirm and not ui.search_active then
    local steps = math.max(1, math.min(10, math.floor(math.abs(w) / 120 + 0.5)))
    local dir = (w > 0) and "up" or "down"
    for _ = 1, steps do move_action(dir) end
  end

  local q = MOUSE.pending
  MOUSE.pending = {}
  for _, c in ipairs(q) do
    local k = (V.k and V.k > 0) and V.k or 1
    local cpx = (c.wx * (V.sw or 1920) - (V.ox or 0)) / k
    local cpy = (c.wy * (V.sh or 1080) - (V.oy or 0)) / k
    if c.btn == "r" then
      if ui.search_active then
        if (ui.search_comp or "") ~= "" then ime_flush_comp(false) end
        ui.search_active = false
      else
        if back_action() == "close" then close_panel("mouse right"); return end
      end
    elseif c.btn == "l" then
      if ui.search_active then
        local in_box = (cpx >= X0 and cpx <= X0 + 560 and cpy >= 110 and cpy <= 186)
        if not in_box then
          if (ui.search_comp or "") ~= "" then ime_flush_comp(false) end
          ui.search_active = false
        else
          local idx = find_hit(cpx, cpy)
          if idx > 0 and HITS[idx].fn then pcall(HITS[idx].fn) end
        end
      else
        local idx = find_hit(cpx, cpy)
        if idx > 0 and HITS[idx].fn then
          local ok, err = pcall(HITS[idx].fn)
          if not ok then vh.log("mouse action error: " .. tostring(err)) end
        end
      end
    end
    if not ui.open then break end
  end
end

local function handle_pad(pad)
  if ui.gate then
    if not pad_any(pad) then ui.gate = false end
    rs_dir = 0
    ls_dir = 0
    return
  end
  if not pad then return end
  local now = tick_now()
  local pr = pad_prev or {}
  if ui.search_active then
    if (pad.a and not pr.a) or (pad.b and not pr.b) then
      if (ui.search_comp or "") ~= "" then ime_flush_comp(false) end
      ui.search_active = false
    end
    return
  end
  if pad.lb and not pr.lb then switch_tab(-1) end
  if pad.rb and not pr.rb then switch_tab(1) end
  if pad.x and not pr.x and not ui.confirm then act_search() end
  if pad.y and not pr.y and not ui.confirm then act_random() end
  if pad.up and not pr.up then move_action("up") end
  if pad.down and not pr.down then move_action("down") end
  if pad.left and not pr.left then move_action("left") end
  if pad.right and not pr.right then move_action("right") end
  if (pad.lt or 0) > RS_TRIGGER_ON and (pr.lt or 0) <= RS_TRIGGER_ON then jump_action("top") end
  if (pad.rt or 0) > RS_TRIGGER_ON and (pr.rt or 0) <= RS_TRIGGER_ON then jump_action("bottom") end
  -- 右摇杆上下：推一下走一格，按住连滚（带迟滞，避免临界抖动）
  local ry = pad.ry or 0
  local rdir = 0
  if rs_dir == -1 then
    if ry > RS_OFF then rdir = -1 end
  elseif rs_dir == 1 then
    if ry < -RS_OFF then rdir = 1 end
  elseif ry > RS_ON then
    rdir = -1
  elseif ry < -RS_ON then
    rdir = 1
  end
  if rdir == 0 then
    rs_dir = 0
  elseif rdir ~= rs_dir then
    rs_dir = rdir
    rs_next = now + RS_DELAY_MS
    move_action(rdir < 0 and "up" or "down")
  elseif now >= rs_next then
    rs_next = now + RS_REPEAT_MS
    move_action(rdir < 0 and "up" or "down")
  end
  -- 左摇杆上下：与右摇杆同逻辑（推一下一格，按住连滚，带迟滞）
  local ly = pad.ly or 0
  local ldir = 0
  if ls_dir == -1 then
    if ly > RS_OFF then ldir = -1 end
  elseif ls_dir == 1 then
    if ly < -RS_OFF then ldir = 1 end
  elseif ly > RS_ON then
    ldir = -1
  elseif ly < -RS_ON then
    ldir = 1
  end
  if ldir == 0 then
    ls_dir = 0
  elseif ldir ~= ls_dir then
    ls_dir = ldir
    ls_next = now + RS_DELAY_MS
    move_action(ldir < 0 and "up" or "down")
  elseif now >= ls_next then
    ls_next = now + RS_REPEAT_MS
    move_action(ldir < 0 and "up" or "down")
  end
  if pad.b and not pr.b then
    if back_action() == "close" then close_panel("b") end
  end
  local in_list = (ui.view == "list" or ui.view == "search")
  if pad.a then
    if a_swallow then
      -- 这次按压用在进入下级/切换/弹窗上，按住到松开期间不再触发列表的短按/长按
    elseif in_list and not ui.confirm then
      if not a_down_ticks then
        a_down_ticks = now
        a_long = false
        a_view = ui.view
      end
      if not a_long and a_down_ticks and (now - a_down_ticks) >= 520 then
        a_long = true
        if ui.view == "list" or ui.view == "search" then toggle_done(focused_task()) end
      end
    elseif not pr.a then
      a_swallow = true
      if ui.confirm then
        if ui.confirm == "reset" then do_reset() end
      else
        confirm_action()
      end
    end
  else
    if a_swallow then
      a_swallow = false
      a_down_ticks = nil
      a_long = false
    elseif a_down_ticks then
      local was_long = a_long
      local view = a_view
      a_down_ticks = nil
      a_long = false
      if not was_long and not ui.confirm and view == ui.view and (ui.view == "list" or ui.view == "search") then
        set_destination(focused_task())
      end
    end
  end
end

local SEARCH_LETTERS = {}
for c in ("ABCDEFGHIJKLMNOPQRSTUVWXYZ"):gmatch(".") do
  SEARCH_LETTERS[#SEARCH_LETTERS + 1] = c
end
local SEARCH_DIGITS = {}
for c in ("0123456789"):gmatch(".") do
  SEARCH_DIGITS[#SEARCH_DIGITS + 1] = c
end

local function ctrl_down()
  local ok, r = pcall(vh.key_down, "0x11")
  return ok and r
end

local function handle_search_keys()
  -- Ctrl 按着时只认 Ctrl+V，避免 Ctrl+A 之类误当作输入字母
  if ctrl_down() then
    if kp("V") then paste_clipboard() end
    return
  end
  if is_en() then
    if kp("RETURN") then ui.search_active = false; return end
    if kp("ESCAPE") then
      ui.search_active = false
      if (ui.search_q or "") == "" then open_tab(ui.search_back_tab or "home") end
      return
    end
    local sq = ui.search_q or ""
    local nq = sq
    if kp("BACK") then
      if #sq > 0 then nq = utf8_drop_last(sq) end
    else
      for _, k in ipairs(SEARCH_LETTERS) do if kp(k) then nq = nq .. string.lower(k) end end
      if #nq < 80 then
        if kp("SPACE") then nq = nq .. " " end
        for _, k in ipairs(SEARCH_DIGITS) do if kp(k) then nq = nq .. k end end
      end
    end
    if #nq > 80 then nq = string.sub(nq, 1, 80) end
    if nq ~= sq then ui.search_q = nq; run_search() end
    return
  end
  local comp = ui.search_comp or ""
  local cands = ui.search_cands or {}
  if kp("RETURN") then
    if comp ~= "" then ime_flush_comp(false) end
    ui.search_active = false
    return
  end
  if kp("ESCAPE") then
    if comp ~= "" then
      ime_clear_comp()
      run_search()
      return
    end
    ui.search_active = false
    if (ui.search_q or "") == "" then open_tab(ui.search_back_tab or "home") end
    return
  end
  if kp("BACK") then
    if comp ~= "" then
      ui.search_comp = string.sub(comp, 1, -2)
      ime_refresh()
      run_search()
      return
    end
    local q = ui.search_q or ""
    if q ~= "" then
      ui.search_q = utf8_drop_last(q)
      run_search()
    else
      ui.search_active = false
      open_tab(ui.search_back_tab or "home")
    end
    return
  end
  -- 有拼音串时：左右/Tab 换候选，空格选当前，数字键直接选对应候选
  if comp ~= "" then
    if #cands > 0 then
      if kp("SPACE") then ime_commit(ui.search_sel or 1) return end
      for i = 1, #cands do
        if kp(tostring(i)) then ime_commit(i) return end
      end
      if kp("LEFT") then
        ui.search_sel = ((ui.search_sel or 1) - 2) % #cands + 1
        return
      end
      if kp("RIGHT") or kp("TAB") then
        ui.search_sel = (ui.search_sel or 1) % #cands + 1
        return
      end
    elseif kp("SPACE") then
      ime_flush_comp(true)
      return
    end
  end
  -- 字母加入拼音串；没有拼音时数字和空格直接进搜索词
  local changed = false
  for _, k in ipairs(SEARCH_LETTERS) do
    if #comp < 40 and kp(k) then comp = comp .. string.lower(k); changed = true end
  end
  if changed then
    ui.search_comp = comp
    ime_refresh()
    run_search()
    return
  end
  if comp == "" then
    local sq = ui.search_q or ""
    if #sq < 60 then
      if kp("SPACE") then
        ui.search_q = sq .. " "
        run_search()
        return
      end
      for _, k in ipairs(SEARCH_DIGITS) do
        if kp(k) then
          ui.search_q = sq .. k
          run_search()
          return
        end
      end
    end
  end
end

local function handle_keys()
  if kp(TOGGLE_KEY) then
    close_panel("key")
    return
  end
  if ui.confirm then
    if kp("RETURN") or kp("SPACE") then do_reset() end
    if kp("BACK") or kp("ESCAPE") then ui.confirm = nil end
    return
  end
  if ctrl_down() then
    if kp("V") then paste_clipboard() end
    return
  end
  if ui.view == "search" and ui.search_active then
    handle_search_keys()
    return
  end
  if kp("UP") then move_action("up") end
  if kp("DOWN") then move_action("down") end
  if kp("LEFT") then move_action("left") end
  if kp("RIGHT") then move_action("right") end
  if kp("HOME") then jump_action("top") end
  if kp("END") then jump_action("bottom") end
  if kp("BACK") or kp("ESCAPE") then
    if back_action() == "close" then close_panel("key") end
    return
  end
  if kp("RETURN") then confirm_action() end
  if kp("SPACE") then space_action() end
  if kp("R") then act_random() end
  if kp("F") then act_search() end
  if kp("Q") then switch_tab(-1) end
  if kp("E") then switch_tab(1) end
end

-- ================= 启动 =================
math.randomseed(os.time())
ensure_fonts()
local data_ok = load_data()
if data_ok then
  load_progress()
  compute_counts()
end
chord_keys = load_chord()
pcall(apply_destination)

vh.every(2000, function()
  pcall(refine_marker)
end)

-- 保活：插件重载或错过一次事件时，每秒补发一次面板状态，宿主插件据此更新保留开关
vh.every(1000, function()
  emit_panel_open(ui.open)
end)

vh.after(1500, function()
  if data_ok and S.active then
    last_key = nil
    pcall(apply_destination)
  end
end)

vh.on_unload(function(reason)
  if ui.open then
    pcall(function() snapshot_ui(); save_state() end)
  end
  if owner then
    pcall(vh.input_owner_close, owner)
    owner = nil
  end
  ui.open = false
  emit_panel_open(false)
  vh.log("content map unloaded (" .. tostring(reason) .. ")")
end)

local function handle_chord(pad)
  local held = chord_held(pad, chord_keys)
  -- 呼出组合是开关：面板关着时呼出，开着时隐藏。
  -- 在 handle_pad 之前调用，抢先于方向键的滚动，避免 ↓ 被面板吃掉。
  if held and not prev_chord then
    if ui.open then
      close_panel("chord")
    else
      open_panel()
    end
  end
  prev_chord = held
end

if vh.on then
  pcall(vh.on, "gta6map:mouse", function(_, val)
    local t = val
    if type(t) == "string" and vh.json then
      local ok, d = pcall(vh.json.decode, t)
      if ok then t = d end
    end
    if type(t) == "table" then
      local wx, wy = tonumber(t.x) or 0, tonumber(t.y) or 0
      MOUSE.ext_x, MOUSE.ext_y = wx, wy
      MOUSE.ext_l = (tonumber(t.l) == 1)
      MOUSE.ext_r = (tonumber(t.r) == 1)
      local d = tonumber(t.d) or 0
      if d ~= 0 then MOUSE.wheel = MOUSE.wheel + d end
      local lc, rc = tonumber(t.lc), tonumber(t.rc)
      if lc then
        if MOUSE.seen_lc and lc ~= MOUSE.seen_lc then
          MOUSE.pending[#MOUSE.pending + 1] = { wx = wx, wy = wy, btn = "l" }
        end
        MOUSE.seen_lc = lc
      end
      if rc then
        if MOUSE.seen_rc and rc ~= MOUSE.seen_rc then
          MOUSE.pending[#MOUSE.pending + 1] = { wx = wx, wy = wy, btn = "r" }
        end
        MOUSE.seen_rc = rc
      end
      MOUSE.ext_t = tick_now()
      MOUSE.ext_ok = true
    end
  end)
end

local input_err_logged = false
local mouse_err_logged = false
vh.on_frame(function()
  local pad = vh.pad()
  if pad and type(pad.kind) == "string" and pad.kind ~= "" and pad.kind ~= PAD_KIND then
    PAD_KIND = pad.kind
    vh.log("pad kind -> " .. tostring(pad.kind))
  end
  handle_chord(pad)

  if ui.open then
    if not (vh.asking and vh.asking()) then
      local okm, errm = pcall(handle_mouse)
      if not okm and not mouse_err_logged then
        mouse_err_logged = true
        vh.log("mouse error: " .. tostring(errm))
      end
      local okp, errp = pcall(handle_pad, pad)
      if not okp and not input_err_logged then
        input_err_logged = true
        vh.log("pad error: " .. tostring(errp))
      end
      local okk, errk = pcall(handle_keys)
      if not okk and not input_err_logged then
        input_err_logged = true
        vh.log("key error: " .. tostring(errk))
      end
    end
    pcall(vh.block_input, "keyboard")
    pcall(vh.block_input, "pad")
    pcall(vh.block_input, "mouse")
    draw_safe()
  else
    if kp(TOGGLE_KEY) then open_panel() end
  end
  pad_prev = pad_snap(pad)
end)

-- 自检钩子：panel_cfg.json 里加 "debug_open_ms": 4000，加载后自动开面板几秒并打性能日志
do
  local auto_ms = 0
  local text = vh.read_file(CFG_FILE)
  if text and text ~= "" then
    local ok, cfg = pcall(vh.json.decode, text)
    if ok and type(cfg) == "table" and type(cfg.debug_open_ms) == "number" then auto_ms = cfg.debug_open_ms end
  end
  if auto_ms > 0 and data_ok then
    local step = math.max(400, math.floor(auto_ms / 8))
    local at = 600
    vh.after(at, function()
      if not ui.open then open_panel() end
    end)
    local function next_step(fn)
      at = at + step
      vh.after(at, fn)
    end
    next_step(function() open_bucket("collectible") end)
    next_step(function()
      local gs = D.bucket_groups["collectible"] or {}
      ui.bucket_focus = math.min(#gs, 8)
      if gs[2] then open_group(gs[2], "bucket") end
    end)
    next_step(function()
      local t = focused_task()
      if t then toggle_done(t); toggle_done(t) end
    end)
    next_step(function()
      ui.search_q = "卡"
      run_search()
    end)
    next_step(function()
      open_settings()
      ui.settings_focus = 4
      ui.confirm = "reset"
    end)
    next_step(function()
      ui.confirm = nil
      open_home()
    end)
    vh.after(at + step, function()
      if ui.open then close_panel("debug") end
    end)
  end
end

if data_ok then
  vh.log(string.format("content map lua ready: %d tasks, %d groups, %d done", D.total, #D.groups, D.total_done))
else
  vh.log("content map lua: data not loaded")
end

