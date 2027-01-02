-- Standalone read-only diagnostic. No checklist or game state is written.
local PREFIX = "progress preview "
local function log(message) vh.log(PREFIX .. message) end

local function clean(value)
  return tostring(value):gsub("[\r\n]", " "):gsub("[%a]:[\\/][^ ]+", "<path>"):sub(1, 160)
end

local function start()
  log("startup diagnostic=v2")
  local raw = vh.read_file("preview.json")
  if not raw then log("disabled: preview.json unavailable"); return end
  local ok, cfg = pcall(vh.json.decode, raw)
  if not ok or type(cfg) ~= "table" then log("disabled: invalid configuration"); return end
  if cfg.enabled ~= true then log("disabled: enabled=false"); return end
  if cfg.story_confirmed ~= true or cfg.build_confirmed ~= "1.0.2.1" then
    log("disabled: story/build not confirmed by operator")
    return
  end
  if type(cfg.entries) ~= "table" or #cfg.entries < 1 or #cfg.entries > 3 then
    log("disabled: expected one to three entries")
    return
  end
  local entries, keys, ids = {}, {}, {}
  for _, e in ipairs(cfg.entries) do
    if type(e) ~= "table" or type(e.id) ~= "string" or not e.id:match("^[%w_%-]+$") or
        type(e.key) ~= "string" or not e.key:match("^0x%x%x%x%x%x%x%x%x$") or
        keys[e.key:lower()] or ids[e.id] then
      log("disabled: invalid or duplicate entry")
      return
    end
    keys[e.key:lower()], ids[e.id] = true, true
    entries[#entries + 1] = { id = e.id, key = tonumber(e.key), hex = e.key }
  end
  local names = {
    "DLC::GET_IS_LOADING_SCREEN_ACTIVE", "STREAMING::IS_PLAYER_SWITCH_IN_PROGRESS",
    "PLAYER::IS_PLAYER_PLAYING",
    "COLLECTABLE::_COLLECTABLE_GET_NUM_FOUND"
  }
  local missing = false
  for _, name in ipairs(names) do
    local resolved, id = pcall(vh.native_id, name)
    if not resolved or not id or id == 0 then
      log("disabled: native unavailable " .. name)
      missing = true
    end
  end
  if missing then return end
  if type(vh.on_frame) ~= "function" then log("disabled: frame callback unavailable"); return end

  -- vh.ticks is the millisecond clock used by JaviMap. CPU time is a fallback.
  local function ticks()
    if type(vh.ticks) == "function" then
      local success, t = pcall(vh.ticks)
      if success and type(t) == "number" then return t, "ticks_ms" end
    end
    return os.clock() * 1000, "cpu_ms"
  end
  local _, clock_kind = ticks()
  local next_at, last_heartbeat, state, stopped = 0, os.time(), nil, false
  local last, samples = {}, {}
  local snapshot_session = tostring(os.time())
  local snapshot_started, snapshot_failed = false, false
  local function snapshot(values)
    if cfg.capture_snapshots ~= true or snapshot_failed then return end
    local record = { schema = 1, build = cfg.build_confirmed,
      provider = "collectable_key", session = snapshot_session, values = values }
    local success, result = pcall(function()
      local encoded = vh.json.encode(record)
      if not snapshot_started then
        local first = vh.write_file("snapshot_first.json", encoded)
        if first == false then error("initial write failed") end
        snapshot_started = true
      end
      local latest = vh.write_file("snapshot_latest.json", encoded)
      if latest == false then error("latest write failed") end
    end)
    if not success then
      snapshot_failed = true
      log("snapshot capture disabled: " .. clean(result))
    end
  end
  local attempts, reads, changes, waits, errors = 0, 0, 0, 0, 0
  local total_ms, max_ms = 0, 0
  local function summary(reason)
    local sorted = {}
    for i, value in ipairs(samples) do sorted[i] = value end
    table.sort(sorted)
    local p95 = #sorted > 0 and sorted[math.ceil(#sorted * 0.95)] or 0
    log(string.format("summary reason=%s attempts=%d reads=%d changes=%d waits=%d errors=%d clock=%s mean_ms=%.3f p95_recent_ms=%.3f max_ms=%.3f recent_n=%d",
      reason, attempts, reads, changes, waits, errors, clock_kind,
      reads > 0 and total_ms / reads or 0, p95, max_ms, #sorted))
  end
  local function readiness(value)
    if state ~= value then
      state = value
      log("readiness=" .. value)
      if value ~= "ready" then last = {} end
    end
  end
  local function call(name, ...)
    local success, value = pcall(vh.native, name, ...)
    if not success then error(name .. ": " .. clean(value), 0) end
    return value
  end
  local function sample()
    attempts = attempts + 1
    if call(names[1]) ~= false then readiness("loading_or_unknown"); waits = waits + 1; return end
    if call(names[2]) ~= false then readiness("switching_or_unknown"); waits = waits + 1; return end
    -- Story-mode player slot. This is checked before any collectible reads.
    local player = 0
    if call(names[3], player) ~= true then readiness("player_not_playing"); waits = waits + 1; return end
    readiness("ready")
    local values, changed = {}, not snapshot_started
    for _, e in ipairs(entries) do
      local before, kind = ticks()
      local count = call(names[4], e.key)
      local after, end_kind = ticks()
      if type(count) ~= "number" or count < 0 or count == math.huge or count % 1 ~= 0 then
        error("invalid count id=" .. e.id .. " type=" .. type(count), 0)
      end
      local elapsed = kind == end_kind and kind == clock_kind and math.max(0, after - before) or 0
      reads = reads + 1
      total_ms, max_ms = total_ms + elapsed, math.max(max_ms, elapsed)
      samples[(reads - 1) % 256 + 1] = elapsed
      if last[e.id] ~= count then
        changed = true
        local previous = last[e.id]
        if previous ~= nil then changes = changes + 1 end
        log(string.format("id=%s key=%s count=%s previous=%s read_ms=%.3f",
          e.id, e.hex, tostring(count), previous == nil and "initial" or tostring(previous), elapsed))
        last[e.id] = count
      end
      values[e.id] = count
    end
    if changed then snapshot(values) end
  end
  log("armed build=1.0.2.1 story=operator_confirmed clock=" .. clock_kind ..
      " natives_resolved=" .. #names .. " entries=" .. #entries)
  for _, e in ipairs(entries) do log("candidate id=" .. e.id .. " key=" .. e.hex) end
  vh.on_frame(function()
    if stopped then return end
    local now = os.time()
    if now < next_at then return end
    next_at = now + 2
    local success, err = pcall(sample)
    if not success then
      stopped, errors = true, errors + 1
      log("stopped error=" .. clean(err))
      summary("error")
      return
    end
    if now - last_heartbeat >= 30 or now < last_heartbeat then
      summary("heartbeat")
      last_heartbeat = now
    end
  end)
  if type(vh.on_unload) == "function" then
    vh.on_unload(function() summary("unload") end)
  end
end
start()
