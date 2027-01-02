-- Read-only, frame-thread collectible probe. The caller must establish story readiness.
local M = {}
local HASH = "COLLECTABLE::_COLLECTABLE_GET_NUM_FOUND"
local BUILD = "1.0.2.1"
local SHARED_CARD_KEY = "0xd4fbc37a"
local SHARED_CARD_IDS = {mk_sb1fhd3n=true, mk_n617e2xa=true}

local function valid_key(key)
  return type(key) == "string" and key:match("^0x%x%x%x%x%x%x%x%x$") ~= nil
end

-- Unknown is nil. A successful zero is false.
function M.read_detail(api, key)
  if not valid_key(key) or type(api) ~= "table" or
      type(api.native_id) ~= "function" or type(api.native) ~= "function" then
    return nil, "invalid adapter or key"
  end
  local ok, id = pcall(api.native_id, HASH)
  if not ok or not id or id == 0 then return nil, "native unavailable" end
  local success, count = pcall(api.native, HASH, tonumber(key))
  if not success or type(count) ~= "number" or count < 0 or count == math.huge or count % 1 ~= 0 then
    return nil, "invalid native result"
  end
  return count > 0, nil, count
end

function M.read(api, key)
  local value, reason = M.read_detail(api, key)
  if value == nil then return nil, reason end
  return value
end

-- Only explicitly verified entries are eligible. No game state is written.
function M.new(map, known_ids, api)
  if type(map) == "table" and map.schema == 2 then
    return M.new_categories(map, known_ids, api)
  end
  local entries, seen_keys, duplicates = {}, {}, {}
  if type(map) ~= "table" or map.schema ~= 1 or map.build ~= BUILD or
      type(map.entries) ~= "table" or type(known_ids) ~= "table" then
    return nil, "unsupported mapping"
  end
  for id, entry in pairs(map.entries) do
    if type(id) ~= "string" or not known_ids[id] or type(entry) ~= "table" or
        entry.provider ~= "collectable_key" or not valid_key(entry.key) or
        entry.semantics ~= "individual_collected" or entry.confidence ~= "verified_live" then
      return nil, "unverified or invalid mapping"
    end
    local key = entry.key:lower()
    if seen_keys[key] then duplicates[key] = true end
    seen_keys[key] = true
    entries[#entries + 1] = { id = id, key = key }
  end
  if next(duplicates) then return nil, "duplicate collectible key" end
  table.sort(entries, function(a, b) return a.id < b.id end)
  local cursor, cache = 1, {}
  local self = {}
  function self:invalidate()
    local changed = {}
    for id, value in pairs(cache) do
      if value then changed[#changed + 1] = id end
    end
    cursor, cache = 1, {}
    return changed
  end
  function self:done(id) return cache[id] end
  -- ready must include supported game build, story mode and no load transition.
  -- A caller must invalidate on save changes, including same-process reloads.
  function self:step(ready, budget)
    if ready ~= true then return self:invalidate() end
    local changed = {}
    local limit = math.min(math.max(0, math.floor(tonumber(budget) or 8)), 16, #entries)
    for _ = 1, limit do
      local entry = entries[cursor]
      local value = M.read(api, entry.key)
      if cache[entry.id] ~= value then
        cache[entry.id] = value
        changed[#changed + 1] = entry.id
      end
      cursor = cursor % #entries + 1
    end
    return changed
  end
  return self
end

-- Readers return true, false, or nil for an unknown result. The cache never
-- persists game observations or treats a failed read as completion.
function M.new_batcher(readers, discovery, observer)
  if type(readers) ~= "table" then return nil, "invalid readers" end
  local groups, ids, categories, total = {}, {}, {}, 0
  for _, reader in ipairs(readers) do
    if type(reader) ~= "table" or type(reader.category) ~= "string" or
        reader.category == "" or categories[reader.category] or
        type(reader.entries) ~= "table" or type(reader.read) ~= "function" then
      return nil, "invalid or duplicate reader"
    end
    categories[reader.category] = true
    local group = { entries = {}, read = reader.read, cursor = 1, category = reader.category }
    for _, entry in ipairs(reader.entries) do
      if type(entry) ~= "table" or type(entry.id) ~= "string" or
          entry.id == "" or ids[entry.id] then return nil, "invalid or duplicate marker" end
      ids[entry.id] = true
      group.entries[#group.entries + 1] = entry
      total = total + 1
    end
    group.remaining = #group.entries
    if #group.entries > 0 then groups[#groups + 1] = group end
  end
  local cache, cursor, token, has_token = {}, 1, nil, false
  local remaining, discovery_credit = total, 0
  local batch = { weapon_discovery = discovery }
  local function clear(changed, reported)
    for id in pairs(cache) do
      if not reported[id] then changed[#changed + 1] = id; reported[id] = true end
    end
    remaining, discovery_credit = total, 0
    if discovery then discovery:invalidate() end
    cache, cursor, token, has_token = {}, 1, nil, false
    for _, group in ipairs(groups) do
      group.cursor, group.remaining = 1, #group.entries
    end
  end
  function batch:invalidate()
    local changed = {}
    clear(changed, {})
    return changed
  end
  function batch:tracks(id) return ids[id] == true end
  function batch:done(id) return cache[id] end
  local function begin(ready, budget, save_token, changed, reported, ceiling)
    if ready ~= true then clear(changed, reported); return 0 end
    if has_token and token ~= save_token then clear(changed, reported) end
    token, has_token = save_token, true
    local requested = tonumber(budget) or 8
    if requested ~= requested then return 0 end
    return math.min(math.max(0, math.floor(requested)), ceiling or 16)
  end
  local function sample(group, changed, reported)
    local entry = group.entries[group.cursor]
    local ok, value, reason, raw = pcall(group.read, entry)
    if not ok then reason = "reader error" end
    if not ok or type(value) ~= "boolean" then value = nil end
    if observer and group.category:match("^card%-") then
      pcall(observer, group.category, entry, value, reason, raw)
    end
    local id = entry.id
    if cache[id] ~= value then
      cache[id] = value
      if not reported[id] then
        changed[#changed + 1] = id
        reported[id] = true
      end
    end
    group.cursor = group.cursor % #group.entries + 1
    if group.remaining > 0 then
      group.remaining, remaining = group.remaining - 1, remaining - 1
    end
  end
  function batch:needs_sweep()
    return remaining > 0 or (discovery ~= nil and discovery:needs_sweep())
  end
  -- A same-save refresh keeps the last observation until its next read.
  function batch:restart_sweep()
    remaining = total
    for _, group in ipairs(groups) do group.remaining = #group.entries end
    if discovery then discovery:restart_sweep() end
  end
  -- Balance the fraction scanned across groups. Larger lists get more turns
  -- without concentrating expensive stat checks in a single frame.
  local function next_unread_group()
    local best
    for _, group in ipairs(groups) do
      if group.remaining > 0 and (not best or
          group.remaining * #best.entries > best.remaining * #group.entries) then
        best = group
      end
    end
    return best
  end
  function batch:step_burst(ready, budget, save_token, should_stop, ceiling)
    local changed, reported = {}, {}
    local limit = begin(ready, budget, save_token, changed, reported, ceiling or 16)
    local count = 0
    while count < limit and self:needs_sweep() do
      if count > 0 and should_stop and should_stop() then break end
      if discovery and discovery:needs_sweep() and (remaining == 0 or discovery_credit == 3) then
        discovery:step_burst(true, 1, save_token)
        discovery_credit = 0
      else
        sample(next_unread_group(), changed, reported)
        discovery_credit = (discovery_credit + 1) % 4
      end
      count = count + 1
    end
    return changed, count
  end
  function batch:step(ready, budget, save_token)
    local changed, reported = {}, {}
    local budget_left = begin(ready, budget, save_token, changed, reported)
    if budget_left == 0 then return changed end
    if discovery then
      -- Keep model results out of the changed marker IDs returned to the UI.
      discovery_credit = discovery_credit + budget_left
      local slots = math.max(math.floor(discovery_credit / 4), budget_left - total)
      discovery_credit = discovery_credit % 4
      discovery:step(true, slots, save_token)
      budget_left = budget_left - slots
    end
    local limit = math.min(budget_left, total)
    local sampled = {}
    for _ = 1, limit do
      while sampled[groups[cursor]] == #groups[cursor].entries do
        cursor = cursor % #groups + 1
      end
      local group = groups[cursor]
      sampled[group] = (sampled[group] or 0) + 1
      sample(group, changed, reported)
      cursor = cursor % #groups + 1
    end
    return changed
  end
  return batch
end

-- Model discovery is independent of both variant ownership and map visits.
local discovery_native = "PLAYER::_GET_HAS_PLAYER_DISCOVERED_CHARACTER_NAME_SP"
function M.read_discovery(api, kind, key)
  if (kind ~= 1 and kind ~= 3 and kind ~= 5) or not valid_key(key) or
      type(api) ~= "table" or type(api.native_id) ~= "function" or
      type(api.native) ~= "function" then return nil, "invalid discovery query" end
  local resolved, id = pcall(api.native_id, discovery_native)
  if not resolved or not id or id == 0 then return nil, "native unavailable" end
  local ok, value = pcall(api.native, discovery_native, 0, kind, tonumber(key))
  if not ok or type(value) ~= "boolean" then return nil, "invalid discovery result" end
  return { discovered = value }
end

-- Keep this batch separate so discovery IDs can never enter the pin cache.
function M.new_weapon_discovery(keys, api)
  if type(keys) ~= "table" then return nil, "invalid discovery mapping" end
  local entries, seen = {}, {}
  for id, key in pairs(keys) do
    if type(id) ~= "string" or id == "" or not valid_key(key) or seen[key:lower()] then
      return nil, "invalid or duplicate discovery entry"
    end
    seen[key:lower()] = true
    entries[#entries + 1] = { id = id, key = key }
  end
  if #entries ~= 72 then return nil, "expected 72 weapon models" end
  table.sort(entries, function(a, b) return a.id < b.id end)
  local batch = M.new_batcher({{
    category = "weapon", entries = entries,
    read = function(entry)
      local signal = M.read_discovery(api, 5, entry.key)
      return signal and signal.discovered
    end
  }})
  function batch:summary()
    local found, known = 0, 0
    for _, entry in ipairs(entries) do
      local value = self:done(entry.id)
      if value ~= nil then known = known + 1 end
      if value then found = found + 1 end
    end
    return { found = found, known = known, total = #entries }
  end
  return batch
end

local stat_natives = { stat_bool = "STATS::STAT_ID_GET_BOOL", stat_int = "STATS::STAT_ID_GET_INT" }
local function read_stat(api, provider, entry, category, diagnostics)
  local function emit(kind, status, native_ok, raw, value, err, fallback)
    if diagnostics ~= true or type(api) ~= "table" or type(api.log) ~= "function" then return end
    local msg = string.format(
      "automatic progress %s category=%s marker=%s status=%s native_ok=%s raw=%s value=%s",
      tostring(kind), tostring(category), tostring(entry and entry.id),
      tostring(status), tostring(native_ok), tostring(raw), tostring(value)
    )
    if fallback == true then msg = msg .. " fallback=true" end
    if err ~= nil then msg = msg .. " err=" .. tostring(err) end
    pcall(api.log, msg)
  end
  local name = stat_natives[provider]
  if not name or type(api) ~= "table" or type(api.native_id) ~= "function" or
      type(api.native) ~= "function" or type(api.buffer) ~= "function" then
    emit(provider, "error", nil, nil, nil, "invalid_adapter")
    return nil
  end
  local function query(kind, input, fallback)
    local native_name = stat_natives[kind]
    local native_ok, raw = nil, nil
    local ok, value = pcall(function()
      local native_id = api.native_id(native_name)
      if not native_id or native_id == 0 then
        emit(kind, "error", nil, nil, nil, "native_unavailable", fallback)
        return nil
      end
      local output = api.buffer(64)
      native_ok = api.native(native_name, input, output)
      if native_ok ~= true then
        emit(kind, "ok", native_ok, nil, nil, nil, fallback)
        return nil
      end
      if kind == "stat_bool" then
        raw = output:u8(0)
        if raw ~= 0 and raw ~= 1 then
          emit(kind, "ok", native_ok, raw, nil, nil, fallback)
          return nil
        end
      else
        raw = output:i32(0)
        if type(raw) ~= "number" or raw < 0 or raw >= math.huge or raw % 1 ~= 0 then
          emit(kind, "ok", native_ok, raw, nil, nil, fallback)
          return nil
        end
      end
      local result = raw > 0
      emit(kind, "ok", native_ok, raw, result, nil, fallback)
      return result
    end)
    if ok then return value end
    emit(kind, "error", native_ok, raw, nil, value, fallback)
    return nil
  end
  local ok_buf, input = pcall(function()
    local buf = api.buffer(64)
    buf:set_u32(0, tonumber(entry.base))
    buf:set_u32(4, tonumber(entry.qualifier))
    buf:set_u32(8, tonumber(entry.owner))
    return buf
  end)
  if not ok_buf or not input then
    emit(provider, "error", nil, nil, nil, input or "invalid_buffer")
    return nil
  end
  local primary = query(provider, input, false)
  if provider == "stat_int" and (primary == false or primary == nil) then
    local fallback = query("stat_bool", input, true)
    if fallback == true then return true end
    -- Local Weapon Variants trials can retain the installed variant-specific
    -- discovery check. Base weapon results never enter this path.
    if entry.variant_key then
      local result = M.read_discovery(api, 5, entry.variant_key)
      if result and result.discovered then return true end
    end
    if fallback ~= nil then return fallback end
  end
  return primary
end

-- Bounded, session-only observations. Summaries retain the latest result
-- per marker, including unknowns. The selected card logs changes immediately.
function M.card_diagnostics(api, target)
  local sets, last = {}, {}
  local function log(message)
    if api and type(api.log) == "function" then pcall(api.log, "card diagnostics " .. message) end
  end
  local function observe(category, entry, value, reason, raw)
    local group = sets[category] or {}
    sets[category] = group
    group[entry.id] = value == true and "found" or value == false and "missing" or "unknown"
    if entry.id == target then
      local status = group[entry.id]
      local signature = status .. ":" .. tostring(raw) .. ":" .. tostring(reason)
      if last[entry.id] ~= signature then
        last[entry.id] = signature
        log(string.format("target=%s set=%s key=%s status=%s raw=%s reason=%s",
          entry.id, category, tostring(entry.key), status, tostring(raw), tostring(reason)))
      end
    end
  end
  local function summary()
    local names = {}
    for name in pairs(sets) do names[#names+1] = name end
    table.sort(names)
    for _, name in ipairs(names) do
      local counts = {found=0, missing=0, unknown=0}
      for _, status in pairs(sets[name]) do counts[status] = counts[status]+1 end
      log(string.format("set=%s found=%d missing=%d unknown=%d",
        name, counts.found, counts.missing, counts.unknown))
    end
  end
  local function reset() sets, last = {}, {} end
  return observe, summary, reset
end

-- The shipped file contains only identities. No player status or consent
-- flags are stored in it. Expand into the same validated schema as overrides.
function M.bundled(data)
  if type(data) ~= "table" or data.build ~= BUILD then return nil end
  for _, field in ipairs({"cards","styles","variants","links","weapon_names","weapon_discovery"}) do
    if type(data[field]) ~= "table" then return nil end
  end
  local groups, variants = {}, {}
  for slug, cards in pairs(data.cards) do
    if type(slug) ~= "string" or not slug:match("^card%-") or type(cards) ~= "table" then return nil end
    local entries = {}
    for id, key in pairs(cards) do
      entries[id] = {key=key, semantics="individual_collected", confidence="catalog"}
    end
    -- Both Victor locations share one game key. Until it reports two, neither
    -- location can be identified individually.
    if slug == "card-los-santos-corkers" and cards.mk_sb1fhd3n == SHARED_CARD_KEY then
      for id in pairs(SHARED_CARD_IDS) do
        entries[id] = {key=SHARED_CARD_KEY, semantics="individual_collected",
          confidence="catalog", shared_min=2}
      end
    end
    groups[slug] = {provider="collectable_key", entries=entries}
  end
  if data.collectibles ~= nil then
    if type(data.collectibles) ~= "table" then return nil end
    local allowed = {["ahol-street-art"]=true,["noflusher-tag"]=true,mural=true,
      ["underwater-discovery"]=true,["kenton-treasure"]=true,["waink-curiosity"]=true,["waink-landmark"]=true,
      ["waink-sculpture"]=true,["gold-doubloon"]=true,meteorite=true}
    for slug, entries in pairs(data.collectibles) do
      if not allowed[slug] or type(entries) ~= "table" then return nil end
      groups[slug] = {provider="collectable_key", entries={}}
      for id,key in pairs(entries) do
        groups[slug].entries[id] = {key=key, semantics="individual_collected", confidence="catalog"}
      end
    end
  end
  for id, key in pairs(data.variants) do
    variants[id] = {base="0xbb8d6a51", owner="0x5b5eeffe", qualifier=key,
      semantics="variant_owned", confidence="candidate"}
  end
  groups["unique-weapon"] = {provider="stat_int", entries=variants}
  return {schema=2, build=BUILD, categories=groups, allow_style_candidates=true,
    style_candidates=data.styles, catalog_extra=data.collectibles, allow_weapon_candidates=true,
    reviewed_weapon_locations=data.links, variant_discovery=data.variants,
    weapon_names=data.weapon_names, weapon_discovery=data.weapon_discovery,
    coordinates=data.coordinates}
end

-- Local, bounded review only. Never promotes a source match to live verification.
function M.prepare_item_preview(map, options, known, reserved)
  if type(map) ~= "table" or type(map.categories) ~= "table" or type(known) ~= "table" or
      type(options) ~= "table" or options.schema ~= 1 or options.enabled ~= true or
      options.story_mode_confirmed ~= true or options.build_confirmed ~= BUILD or
      type(options.items) ~= "table" or #options.items < 1 or
      #options.items > (options.bulk_doubloons == true and 103 or 3) then return nil end
  local allowed = {["gold-doubloon"]=true, meteorite=true, ["underwater-discovery"]=true}
  local selected, keys = {}, {}
  for id, key in pairs(reserved or {}) do
    if type(key) == "string" then keys[key:lower()] = id end
  end
  local function coord(n) return type(n) == "number" and n == n and math.abs(n) < 100000 end
  for _, item in ipairs(options.items) do
    if type(item) ~= "table" or not allowed[item.group] or
        (options.bulk_doubloons == true and item.group ~= "gold-doubloon") or type(item.id) ~= "string" or
        known[item.id] ~= item.group or selected[item.id] or not valid_key(item.key) or
        item.key:lower() == "0x00000000" or keys[item.key:lower()] or
        not coord(item.x) or not coord(item.y) or not coord(item.z) then return nil end
    selected[item.id], keys[item.key:lower()] = item, item.id
  end
  for slug, category in pairs(map.categories) do
    if category.provider ~= "collectable_key" then
      for id in pairs(category.entries or {}) do if selected[id] then return nil end end
    end
    if category.provider == "collectable_key" then
      for id, entry in pairs(category.entries or {}) do
        if type(entry.key) == "string" then
          local key = entry.key:lower()
          if keys[key] and keys[key] ~= id then return nil end
          if selected[id] and (selected[id].group ~= slug or selected[id].key:lower() ~= key) then return nil end
        end
      end
    end
  end
  for id, key in pairs(map.style_candidates or {}) do
    if type(key) == "string" and keys[key:lower()] and keys[key:lower()] ~= id then return nil end
  end
  local result, categories = {}, {}
  for key, value in pairs(map) do result[key] = value end
  for slug, category in pairs(map.categories) do
    local entries = {}
    for id, entry in pairs(category.entries or {}) do
      if not selected[id] then entries[id] = entry end
    end
    categories[slug] = {provider=category.provider, entries=entries}
  end
  result.categories = categories
  return result, options.items
end

-- Schema 2 binds every marker to its actual group and a supported read-only
-- provider. Only the shipped catalog may use catalog confidence.
function M.new_categories(map, known_ids, api, bundled, observer)
  if type(map) ~= "table" or map.schema ~= 2 or map.build ~= BUILD or
      type(map.categories) ~= "table" or type(known_ids) ~= "table" then
    return nil, "unsupported mapping"
  end
  local readers, used, slugs = {}, {}, {}
  for slug in pairs(map.categories) do
    if type(slug) ~= "string" or slug == "" then return nil, "invalid category" end
    slugs[#slugs + 1] = slug
  end
  table.sort(slugs)
  for _, slug in ipairs(slugs) do
    local category = map.categories[slug]
    if type(category) ~= "table" or type(category.entries) ~= "table" or
        (category.provider ~= "collectable_key" and not stat_natives[category.provider]) then
      return nil, "unsupported category provider"
    end
    local provider, entries = category.provider, {}
    for id, entry in pairs(category.entries) do
      if type(id) ~= "string" or id == "" or known_ids[id] ~= slug or type(entry) ~= "table" then
        return nil, "invalid marker"
      end
      local trial = map.allow_weapon_candidates == true and slug == "unique-weapon" and
        provider == "stat_int" and entry.confidence == "candidate" and entry.semantics == "variant_owned"
      local catalog = bundled == true and provider == "collectable_key" and
        (slug:match("^card%-") or map.catalog_extra and map.catalog_extra[slug]) and entry.confidence == "catalog" and entry.semantics == "individual_collected"
      if entry.also ~= nil or (not trial and not catalog and (entry.semantics ~= "individual_collected" or
          entry.confidence ~= "verified_live")) then
        return nil, "unverified or invalid mapping"
      end
      local item, identity = { id = id, trial = trial }, nil
      if provider == "collectable_key" then
        if not valid_key(entry.key) then return nil, "invalid collectible key" end
        item.key = entry.key:lower()
        if entry.shared_min ~= nil then
          if not (bundled and slug == "card-los-santos-corkers" and SHARED_CARD_IDS[id] and
              item.key == SHARED_CARD_KEY and entry.shared_min == 2) then
            return nil, "invalid shared card threshold"
          end
          item.shared_min = 2
        end
        identity = "collectable:" .. item.key
      else
        if not valid_key(entry.base) or not valid_key(entry.qualifier) or not valid_key(entry.owner) then
          return nil, "invalid stat definition"
        end
        item.base, item.qualifier, item.owner = entry.base:lower(), entry.qualifier:lower(), entry.owner:lower()
        if slug == "unique-weapon" and provider == "stat_int" and
            type(map.variant_discovery) == "table" and map.variant_discovery[id] == item.qualifier then
          item.variant_key = item.qualifier
        end
        identity = "stat:" .. item.base .. ":" .. item.qualifier .. ":" .. item.owner
      end
      if used[identity] and not (item.shared_min == 2 and SHARED_CARD_IDS[used[identity]]) then
        return nil, "duplicate state definition"
      end
      used[identity] = item.shared_min == 2 and id or true
      entries[#entries + 1] = item
    end
    table.sort(entries, function(a, b)
      if a.trial ~= b.trial then return not a.trial end
      return a.id < b.id
    end)
    local read
    if provider == "collectable_key" then
      read = function(entry)
        local value, reason, count = M.read_detail(api, entry.key)
        if value == nil then return nil, reason end
        if entry.shared_min then return count >= entry.shared_min, nil, count end
        return value, reason, count
      end
    else
      local diagnostics = map.diagnostics == true
      read = function(entry) return read_stat(api, provider, entry, slug, diagnostics) end
    end
    readers[#readers + 1] = { category = slug, entries = entries, read = read }
  end
  -- Keep the existing provisional style opt-in separate from verified entries.
  if map.allow_style_candidates == true then
    if map.categories["style-magazine"] or type(map.style_candidates) ~= "table" then
      return nil, "invalid or conflicting style crosswalk"
    end
    local styles = {}
    for id, key in pairs(map.style_candidates) do
      if type(id) ~= "string" or known_ids[id] ~= "style-magazine" or not valid_key(key) then
        return nil, "invalid style candidate"
      end
      local identity = "collectable:" .. key:lower()
      if used[identity] then return nil, "duplicate style key" end
      used[identity] = true
      styles[#styles + 1] = {id = id, key = key}
    end
    table.sort(styles, function(a,b) return a.id < b.id end)
    readers[#readers + 1] = {category = "style-magazine", entries = styles,
      read = function(entry) return M.read_detail(api, entry.key) end}
  end
  local discovery
  if map.weapon_discovery ~= nil then
    discovery = M.new_weapon_discovery(map.weapon_discovery, api)
  end
  return M.new_batcher(readers, discovery, observer)
end


-- Category totals describe the game category, which can differ from map
-- coverage. They never identify or mark individual pins.
local total_categories = {
  { slug="cocaine-flamingo", hashes={0x66d7b9dd} },
  { slug="basketball", hashes={0xaeda7008} },
  { slug="gold-doubloon", hashes={0x2f6d591b} },
  { slug="meteorite", hashes={0x6f99fad6, 0x364e85a0} },
}

local function valid_count(n)
  return type(n) == "number" and n >= 0 and n < math.huge and n % 1 == 0
end

-- Missing counts cannot establish a mismatch.
function M.count_mismatch(snapshot, ticked)
  return type(snapshot) == "table" and valid_count(snapshot.found) and
    valid_count(ticked) and snapshot.found ~= ticked
end

function M.new_category_totals(api)
  local values, cursor, token, has_token = {}, 1, nil, false
  local totals = {}
  function totals:invalidate()
    values, cursor, token, has_token = {}, 1, nil, false
  end
  function totals:get(slug)
    local v = values[slug]
    if v then return {found=v.found, total=v.total} end
  end
  function totals:poll(ready, save_token, now)
    if ready ~= true then self:invalidate(); return end
    if has_token and token ~= save_token then self:invalidate() end
    token, has_token = save_token, true
    if type(now) ~= "number" or now ~= now then return end
    local group = total_categories[cursor]
    cursor = cursor % #total_categories + 1
    local previous = values[group.slug]
    values[group.slug] = nil
    if type(api) ~= "table" or type(api.native_id) ~= "function" or
        type(api.native) ~= "function" then return end
    local count_name = "COLLECTABLE::_COLLECTABLE_CATEGORY_GET_COUNT"
    local found_name = "COLLECTABLE::_COLLECTABLE_CATEGORY_GET_NUM_FOUND"
    for _, name in ipairs({count_name, found_name}) do
      local ok, id = pcall(api.native_id, name)
      if not ok or not id or id == 0 then return end
    end
    local found, total = 0, 0
    for _, hash in ipairs(group.hashes) do
      local ok1, n = pcall(api.native, found_name, hash, 0)
      local ok2, t = pcall(api.native, count_name, hash, 0)
      if not ok1 or not ok2 or not valid_count(n) or not valid_count(t) or
          t <= 0 or n > t then return end
      found, total = found + n, total + t
    end
    values[group.slug] = {found=found, total=total}
    if group.slug == "meteorite" and previous and previous.total == total and
        found == previous.found + 1 then
      return {slug=group.slug, found=found, total=total}
    end
  end
  return totals
end

return M
