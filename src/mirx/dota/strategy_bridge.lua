-- Mirx strategist bridge for Dota 2 bot scripts (Valve bot interface).
-- LOCAL / PRIVATE LOBBIES AND BOT MATCHES ONLY. Nothing here joins public matchmaking.
--
-- Install: copy this file and team_desires.lua into the game's custom bot folder
--   <dota>/game/dota/scripts/vscripts/bots/   (see docs/SETUP_DOTA.md)
-- Every few seconds (INTERVAL, game clock) the bot posts a compact state to the local Mirx coach
-- page and reads one team intent back:
--   push_lane | defend | farm | group | retreat | attempt_objective
-- If the bridge is slow, returns an unknown word, is down, or the script has no HTTP helper, the
-- bot keeps its previous intent (farm at start). The scripted bots keep playing; the model only
-- chooses the team intent.
--
-- Transport: Valve's bot script machine has no blocking HTTP function and no IO. It has an
-- asynchronous request object:
--   CreateRemoteHTTPRequest("http://127.0.0.1:8780/intent")  (when present)
--   CreateHTTPRequest(":8780")                               (localhost only, colon + port)
-- The request object takes headers and a raw body, then Send(callback) returns at once; the
-- callback runs later with a table { Body, StatusCode } (a plain string is accepted too).
-- One request is in flight at a time; if no callback arrives within TIMEOUT seconds of game time,
-- the request is abandoned and the next one may go out. The callback never blocks the game thread.
--
-- Verified function names against vendor/dota2bot-OpenHyperAI/bots (globals.d.ts) and
-- vendor/Dota-OpenHyperAI-Agent/bots on 2026-12-19, plus the installed bots_example folder.
-- Every getter is guarded with pcall, so a missing function never breaks the bot script.
-- Mirx never starts Dota 2, so this file has NOT been run inside the game.

local BRIDGE_URL = "http://127.0.0.1:8780/intent"
local TEAM_URL = "http://127.0.0.1:8780/team"
local CREEPS_URL = "http://127.0.0.1:8780/creeps"
local BRIDGE_HOST = ":8780"               -- CreateHTTPRequest form: localhost, colon + port
-- Same value as BOT_TOKEN in .env. Sent in the X-Bot-Token header and in the body.
local BRIDGE_TOKEN = "mirx-bot"
local INTERVAL = 5.0                      -- seconds of game clock between strategy calls
local TEAM_INTERVAL = 1.0                 -- S-P2: seconds of game clock between team feed posts
local CREEPS_INTERVAL = 0.1               -- rung 0: seconds of game clock between creep feed posts (10 a second)
local CREEPS_TIMEOUT = 1.0                -- game seconds before an unanswered creep post is abandoned
local CREEPS_RANGE = 1500                 -- creeps kept: within this distance of the human hero
local CREEPS_MAX = 12                     -- at most this many creeps a post (nearest first)
local ATTACK_INTERVAL = 1.0               -- hero attack stats refreshed once a second
local TIMEOUT = 3.0                       -- game seconds before an unanswered request is abandoned
local CHAT_INTERVAL = 20.0                -- at most one team chat line every 20 s of game clock
local VALID = { push_lane = true, defend = true, farm = true, group = true, retreat = true, attempt_objective = true }

local M = {}
local last_intent = "farm"
local last_call = -1000
local last_chat = -1000
local in_flight = false
local sent_at = 0
local req_id = 0
local last_seq = nil
-- S-P2 team feed: its own request stream (one in flight, same transport as the intent request).
local team_feed_enabled = true
local team_in_flight = false
local team_sent_at = 0
local team_req_id = 0
local last_team_call = -1000
local enemy_memory = {}                   -- player_id -> {x, y, unseen_since}
local creeps_enabled = true
local creeps_in_flight = false
local creeps_sent_at = 0
local creeps_req_id = 0
local last_creeps_call = -1000
local attack_cache = nil
local attack_cached_at = -1000
local desire_calls = {}                   -- desire function name -> calls (diagnostics in the state)
local diag = {}                           -- last values from team_desires (diagnostics in the state)

local function safe(fn, default)
    local ok, value = pcall(fn)
    if ok and value ~= nil then return value end
    return default
end

local function console(line)
    local p = safe(function() return rawget(_G, "print") end, nil)
    if type(p) == "function" then pcall(p, line) end
end

-- Game clock in seconds: DotaTime(), else GameTime(), else RealTime().
local function game_now()
    local t = safe(function() return DotaTime() end, nil)
    if t == nil then t = safe(function() return GameTime() end, nil) end
    if t == nil then t = safe(function() return RealTime() end, nil) end
    return tonumber(t) or 0
end

local function json_escape(s)
    return tostring(s):gsub('\\', '\\\\'):gsub('"', '\\"')
end

-- Count alive units returned by a getter(team, index) over 1..n.
local function count_alive(getter, team, n)
    local count = 0
    for i = 1, n do
        local unit = safe(function() return getter(team, i) end, nil)
        if unit ~= nil and safe(function() return unit:IsAlive() end, false) then
            count = count + 1
        end
    end
    return count
end

local function team_heroes_alive(team)
    local ids = safe(function() return GetTeamPlayers(team) end, nil)
    if type(ids) ~= "table" then return 0 end
    local n = 0
    for _, id in pairs(ids) do
        if safe(function() return IsHeroAlive(id) end, false) then n = n + 1 end
    end
    return n
end

local function team_sum(fn, team)
    local ids = safe(function() return GetTeamPlayers(team) end, nil)
    if type(ids) ~= "table" then return 0 end
    local total = 0
    for _, id in pairs(ids) do
        total = total + (tonumber(safe(function() return fn(id) end, 0)) or 0)
    end
    return total
end

local function lane_front(team, lane)
    local v = safe(function() return GetLaneFrontAmount(team, lane, false) end, nil)
    if v == nil then return 0 end
    return math.floor(tonumber(v) or 0)
end

-- Compact state from real Valve bot API names only. Missing getters fall back to 0.
local function build_state()
    local bot = safe(function() return GetBot() end, nil)
    local radiant = safe(function() return rawget(_G, "TEAM_RADIANT") end, nil) or 2
    local dire = safe(function() return rawget(_G, "TEAM_DIRE") end, nil) or 3
    local my_team = safe(function() return bot and bot:GetTeam() or GetTeam() end, radiant)
    local mid = safe(function() return rawget(_G, "LANE_MID") end, nil) or 1
    return {
        clock = math.floor(game_now()),
        team = (my_team == dire) and "dire" or "radiant",
        heroes_alive_radiant = team_heroes_alive(radiant),
        heroes_alive_dire = team_heroes_alive(dire),
        towers_alive_radiant = count_alive(GetTower, radiant, 11),
        towers_alive_dire = count_alive(GetTower, dire, 11),
        barracks_alive_radiant = count_alive(GetBarracks, radiant, 6),
        barracks_alive_dire = count_alive(GetBarracks, dire, 6),
        lane_front_mid_radiant = lane_front(radiant, mid),
        lane_front_mid_dire = lane_front(dire, mid),
        roshan_kill_time = math.floor(tonumber(safe(function() return GetRoshanKillTime() end, 0)) or 0),
        hero_kills_radiant = team_sum(GetHeroKills, radiant),
        hero_kills_dire = team_sum(GetHeroKills, dire),
        hero_levels_radiant = team_sum(GetHeroLevel, radiant),
        hero_levels_dire = team_sum(GetHeroLevel, dire),
    }
end

local function desire_calls_text()
    local names = {}
    for name, _ in pairs(desire_calls) do names[#names + 1] = name end
    table.sort(names)
    local parts = {}
    for i = 1, #names do
        parts[#parts + 1] = names[i] .. ":" .. tostring(desire_calls[names[i]])
    end
    return table.concat(parts, ",")
end

local function diag_text()
    local names = {}
    for name, _ in pairs(diag) do names[#names + 1] = name end
    table.sort(names)
    local parts = {}
    for i = 1, #names do parts[#parts + 1] = names[i] .. "=" .. tostring(diag[names[i]]) end
    return table.concat(parts, ",")
end

local function build_body(state)
    return string.format(
        '{"token":"%s","clock":%d,"team":"%s","heroes_alive_radiant":%d,"heroes_alive_dire":%d,' ..
        '"towers_alive_radiant":%d,"towers_alive_dire":%d,"barracks_alive_radiant":%d,' ..
        '"barracks_alive_dire":%d,"lane_front_mid_radiant":%d,"lane_front_mid_dire":%d,' ..
        '"roshan_kill_time":%d,"hero_kills_radiant":%d,"hero_kills_dire":%d,' ..
        '"hero_levels_radiant":%d,"hero_levels_dire":%d,"desire_calls":"%s","diag":"%s"}',
        json_escape(BRIDGE_TOKEN), state.clock, json_escape(state.team),
        state.heroes_alive_radiant, state.heroes_alive_dire,
        state.towers_alive_radiant, state.towers_alive_dire,
        state.barracks_alive_radiant, state.barracks_alive_dire,
        state.lane_front_mid_radiant, state.lane_front_mid_dire,
        state.roshan_kill_time, state.hero_kills_radiant, state.hero_kills_dire,
        state.hero_levels_radiant, state.hero_levels_dire, json_escape(desire_calls_text()),
        json_escape(diag_text()))
end

-- team_desires.lua calls this before each Think so the state shows which desire functions the game
-- actually calls (diagnostics; a missing getter is harmless).
function M.Note(name)
    name = tostring(name or "?")
    desire_calls[name] = (desire_calls[name] or 0) + 1
end

function M.Diag(key, value)
    diag[tostring(key or "?")] = tostring(value)
end

-- First team bot (lowest player id on its team) says the intent in team chat, rate limited.
local function announce(word)
    local bot = safe(function() return GetBot() end, nil)
    if bot == nil then return end
    local team = safe(function() return bot:GetTeam() end, nil) or safe(function() return GetTeam() end, nil)
    local ids = safe(function() return GetTeamPlayers(team) end, nil)
    local first = (type(ids) == "table") and ids[1] or nil
    local my_id = safe(function() return bot:GetPlayerID() end, nil)
    if first == nil or my_id == nil or my_id ~= first then return end
    local now = game_now()
    if now - last_chat < CHAT_INTERVAL then return end
    last_chat = now
    pcall(function() bot:ActionImmediate_Chat("Mirx: " .. word, false) end)
end

local function parse_response(result)
    if result == nil then return nil, nil end
    local body = result
    if type(result) == "table" then
        local status = result.StatusCode
        if status ~= nil and tonumber(status) ~= 200 then return nil, nil end
        body = result.Body
    end
    if type(body) ~= "string" then return nil, nil end
    local word = body:match('"intent"%s*:%s*"([a-z_]+)"')
    local seq = tonumber(body:match('"seq"%s*:%s*(%-?%d+)'))
    return word, seq
end

local function on_response(my_id, result)
    if my_id ~= req_id then return end          -- late answer for an abandoned or older request
    in_flight = false
    local word, seq = parse_response(result)
    if word == nil then
        console("[Mirx] reply ignored (unreadable or non-200), keeping " .. last_intent)
        return
    end
    if seq ~= nil and last_seq ~= nil and seq <= last_seq then
        return                                   -- stale or duplicate decision
    end
    if seq ~= nil then last_seq = seq end
    if not VALID[word] then
        console("[Mirx] unknown intent " .. tostring(word) .. ", keeping " .. last_intent)
        return
    end
    local changed = (word ~= last_intent)
    last_intent = word
    console("[Mirx] decision " .. word .. (seq and (" seq=" .. tostring(seq)) or "") ..
            (changed and " (changed)" or ""))
    if changed then announce(word) end
end

-- Open one asynchronous request object: CreateRemoteHTTPRequest(url) when present, otherwise
-- CreateHTTPRequest(":8780") (localhost only, colon + port).
local function make_request(url)
    local req = nil
    local remote = safe(function() return rawget(_G, "CreateRemoteHTTPRequest") end, nil)
    if type(remote) == "function" then
        local ok, r = pcall(remote, url)
        if ok and r ~= nil then req = r end
    end
    if req == nil then
        local local_req = safe(function() return rawget(_G, "CreateHTTPRequest") end, nil)
        if type(local_req) == "function" then
            local ok, r = pcall(local_req, BRIDGE_HOST)
            if ok and r ~= nil then req = r end
        end
    end
    return req
end

-- Send one asynchronous POST. Returns true if a request was handed to the game, false otherwise.
local function send_state(state)
    local body = build_body(state)
    local req = make_request(BRIDGE_URL)
    if req == nil then return false end
    req_id = req_id + 1
    local my_id = req_id
    local ok = pcall(function()
        req:SetHTTPRequestHeaderValue("Content-Type", "application/json")
        req:SetHTTPRequestHeaderValue("X-Bot-Token", BRIDGE_TOKEN)
        req:SetHTTPRequestRawPostBody("application/json", body)
        req:Send(function(result) on_response(my_id, result) end)
    end)
    return ok
end

-- S-P2: the team feed. Once a second of game clock, on its own request, a small table with one row
-- a player: player id, team, hero, bot/human, alive, level, kills, deaths, assists. Allies (and the
-- human) also carry x, y, health, max_health, net_worth. Visible enemies carry x, y, health,
-- max_health; unseen enemies carry visible=false, last_seen_s and last_x/last_y. Only the bot API
-- calls listed in docs/fleet/OVERNIGHT_SPARK.md S-P2 are used, each inside pcall (safe); a missing
-- getter leaves its field out. GetUnitList is called at most once a second (only from build_team_rows,
-- which runs at most once per TEAM_INTERVAL).

local function add_str(parts, key, v)
    if type(v) == "string" and v ~= "" then
        parts[#parts + 1] = '"' .. key .. '":"' .. json_escape(v) .. '"'
    end
end

local function add_bool(parts, key, v)
    if type(v) == "boolean" then
        parts[#parts + 1] = '"' .. key .. '":' .. (v and "true" or "false")
    end
end

local function add_int(parts, key, v)
    v = tonumber(v)
    if v ~= nil then parts[#parts + 1] = '"' .. key .. '":' .. string.format("%d", math.floor(v)) end
end

-- GetLocation() returns a Vector: a Lua table in the harness, a userdata with .x/.y in the real game
-- (seen in the 19 Dec match: type(loc) ~= "table" dropped every x/y). Read the fields through pcall.
local function vec_xy(loc)
    if loc == nil then return nil, nil end
    local x = safe(function() return tonumber(loc.x) end, nil)
    local y = safe(function() return tonumber(loc.y) end, nil)
    if x == nil or y == nil then return nil, nil end
    return x, y
end

local function unit_pos(unit)
    if unit == nil then return nil, nil end
    return vec_xy(safe(function() return unit:GetLocation() end, nil))
end

local function add_unit_stats(parts, unit, with_net_worth)
    if unit == nil then return nil, nil, nil end
    local x, y = unit_pos(unit)
    add_int(parts, "x", x)
    add_int(parts, "y", y)
    add_int(parts, "health", safe(function() return unit:GetHealth() end, nil))
    add_int(parts, "max_health", safe(function() return unit:GetMaxHealth() end, nil))
    if with_net_worth then
        -- GetNetWorth() on an enemy unit can return -1 (not available): leave it out instead
        local nw = tonumber(safe(function() return unit:GetNetWorth() end, nil))
        if nw ~= nil and nw >= 0 then add_int(parts, "net_worth", nw) end
    end
    local uname = safe(function() return unit:GetUnitName() end, nil)
    if type(uname) ~= "string" then uname = nil end
    return x, y, uname
end

local function has_key(parts, key)
    local prefix = '"' .. key .. '":'
    for _, p in ipairs(parts) do
        if string.sub(p, 1, #prefix) == prefix then return true end
    end
    return false
end

local function add_common(parts, pid, team_name)
    add_int(parts, "player_id", pid)
    parts[#parts + 1] = '"team":"' .. team_name .. '"'
    local hero = safe(function() return GetSelectedHeroName(pid) end, nil)
    if type(hero) == "string" and hero ~= "" then add_str(parts, "hero", hero) end
    local is_bot = safe(function() return IsPlayerBot(pid) end, nil)
    if type(is_bot) == "boolean" then
        parts[#parts + 1] = '"bot":' .. (is_bot and "true" or "false")
        parts[#parts + 1] = '"human":' .. (is_bot and "false" or "true")
    end
    add_bool(parts, "alive", safe(function() return IsHeroAlive(pid) end, nil))
    add_int(parts, "level", safe(function() return GetHeroLevel(pid) end, nil))
    add_int(parts, "kills", safe(function() return GetHeroKills(pid) end, nil))
    add_int(parts, "deaths", safe(function() return GetHeroDeaths(pid) end, nil))
    add_int(parts, "assists", safe(function() return GetHeroAssists(pid) end, nil))
end

local function last_seen_entry(pid, now, mem)
    local info = safe(function() return GetHeroLastSeenInfo(pid) end, nil)
    if type(info) == "table" and info[1] ~= nil then
        local ent = info[1]
        local tss = tonumber(safe(function() return ent.time_since_seen end, nil))
        local loc = safe(function() return ent.location end, nil)
        if tss ~= nil then
            local x, y = vec_xy(loc)
            if x ~= nil and y ~= nil and math.abs(x) < 1 and math.abs(y) < 1 then
                x, y = nil, nil        -- never seen: the game returns 0,0, not a real position
            end
            return tss, x, y
        end
    end
    if mem ~= nil and mem.unseen_since ~= nil then
        return math.max(0, now - mem.unseen_since), mem.x, mem.y
    end
    return nil, nil, nil
end

local function build_team_rows(now)
    local radiant = safe(function() return rawget(_G, "TEAM_RADIANT") end, nil) or 2
    local dire = safe(function() return rawget(_G, "TEAM_DIRE") end, nil) or 3
    local bot = safe(function() return GetBot() end, nil)
    local my_team_id = safe(function() return bot and bot:GetTeam() or GetTeam() end, radiant)
    local my_id = safe(function() return bot and bot:GetPlayerID() end, nil)
    local rows = {}

    -- Visible enemy heroes: the one GetUnitList call (at most once a second).
    local visible_enemies = {}
    local list_const = safe(function() return rawget(_G, "UNIT_LIST_ENEMY_HEROES") end, nil)
    local get_list = safe(function() return rawget(_G, "GetUnitList") end, nil)
    if list_const ~= nil and type(get_list) == "function" then
        local list = safe(function() return get_list(list_const) end, nil)
        if type(list) == "table" then
            for _, unit in pairs(list) do
                if unit ~= nil then
                    local pid = safe(function() return unit:GetPlayerID() end, nil)
                    if pid ~= nil then visible_enemies[pid] = unit end
                end
            end
        end
    end

    -- Ally handles by player id: GetTeamMember(1..#ids), and GetBot() for the bot itself.
    local ally_handles = {}
    local ally_ids = safe(function() return GetTeamPlayers(my_team_id) end, nil)
    if type(ally_ids) == "table" then
        for i = 1, #ally_ids do
            local member = safe(function() return GetTeamMember(i) end, nil)
            if member ~= nil then
                local pid = safe(function() return member:GetPlayerID() end, nil)
                if pid ~= nil then ally_handles[pid] = member end
            end
        end
    end
    if bot ~= nil and my_id ~= nil then ally_handles[my_id] = bot end

    for _, tid in ipairs({ radiant, dire }) do
        local name = (tid == dire) and "dire" or "radiant"
        local ids = safe(function() return GetTeamPlayers(tid) end, nil)
        if type(ids) == "table" then
            for _, pid in ipairs(ids) do
                local parts = {}
                add_common(parts, pid, name)
                local unit_name = nil
                if tid == my_team_id then
                    local _, _, uname = add_unit_stats(parts, ally_handles[pid], true)
                    unit_name = uname
                else
                    local unit = visible_enemies[pid]
                    local mem = enemy_memory[pid]
                    if unit ~= nil then
                        -- net worth for visible enemies too: both teams' bots post this table and the
                        -- one that arrives last wins, so without it the other team's rows read empty
                        local x, y, uname = add_unit_stats(parts, unit, true)
                        unit_name = uname
                        parts[#parts + 1] = '"visible":true'
                        -- scout (0e): the items a visible enemy hero holds
                        local eitems = {}
                        for slot = 0, 5 do
                            local it = safe(function() return unit:GetItemInSlot(slot) end, nil)
                            if it ~= nil then
                                local iname = safe(function() return it:GetName() end, nil)
                                if type(iname) == "string" and iname ~= "" then
                                    eitems[#eitems + 1] = '"' .. json_escape(iname) .. '"'
                                end
                            end
                        end
                        if #eitems > 0 then
                            parts[#parts + 1] = '"items":[' .. table.concat(eitems, ",") .. ']'
                        end
                        if mem ~= nil and mem.unseen_since ~= nil then
                            parts[#parts + 1] = '"last_seen_s":' ..
                                string.format("%.1f", math.max(0, now - mem.unseen_since))
                            if mem.x ~= nil then
                                add_int(parts, "last_x", mem.x)
                                add_int(parts, "last_y", mem.y)
                            else
                                parts[#parts + 1] = '"last_x":null'
                                parts[#parts + 1] = '"last_y":null'
                            end
                        else
                            parts[#parts + 1] = '"last_seen_s":null'
                            parts[#parts + 1] = '"last_x":null'
                            parts[#parts + 1] = '"last_y":null'
                        end
                        enemy_memory[pid] = { x = x or (mem and mem.x), y = y or (mem and mem.y),
                                              unseen_since = nil }
                    else
                        parts[#parts + 1] = '"visible":false'
                        local tss, lx, ly = last_seen_entry(pid, now, mem)
                        if mem == nil then mem = {} end
                        if tss ~= nil then
                            mem.unseen_since = now - tss     -- kept current while unseen
                            if lx ~= nil then mem.x = lx end
                            if ly ~= nil then mem.y = ly end
                        else
                            mem.unseen_since = nil
                        end
                        enemy_memory[pid] = mem
                        if tss ~= nil then
                            parts[#parts + 1] = '"last_seen_s":' .. string.format("%.1f", tss)
                            if lx ~= nil then
                                add_int(parts, "last_x", lx)
                                add_int(parts, "last_y", ly)
                            else
                                parts[#parts + 1] = '"last_x":null'
                                parts[#parts + 1] = '"last_y":null'
                            end
                        else
                            parts[#parts + 1] = '"last_seen_s":null'
                            parts[#parts + 1] = '"last_x":null'
                            parts[#parts + 1] = '"last_y":null'
                        end
                    end
                end
                if not has_key(parts, "hero") and unit_name ~= nil and unit_name ~= "" then
                    add_str(parts, "hero", unit_name)
                end
                rows[#rows + 1] = "{" .. table.concat(parts, ",") .. "}"
            end
        end
    end
    return rows
end

-- Tower landmarks (rung 2): the real positions of both teams' towers, collected once per match
-- through GetTower inside pcall and sent with every team post so the coach can name the place
-- from the nearest landmark instead of an unchecked zone table.
local TOWER_DEFS = {
    {"tier1", "top", "TOWER_TOP_1"}, {"tier1", "mid", "TOWER_MID_1"}, {"tier1", "bot", "TOWER_BOT_1"},
    {"tier2", "top", "TOWER_TOP_2"}, {"tier2", "mid", "TOWER_MID_2"}, {"tier2", "bot", "TOWER_BOT_2"},
    {"tier3", "top", "TOWER_TOP_3"}, {"tier3", "mid", "TOWER_MID_3"}, {"tier3", "bot", "TOWER_BOT_3"},
}
local towers_cache = nil

local function collect_towers()
    local out = {}
    local radiant = safe(function() return rawget(_G, "TEAM_RADIANT") end, nil) or 2
    local dire = safe(function() return rawget(_G, "TEAM_DIRE") end, nil) or 3
    local teams = {{"radiant", radiant}, {"dire", dire}}
    for _, tm in ipairs(teams) do
        for _, d in ipairs(TOWER_DEFS) do
            local entry = safe(function()
                local tid = rawget(_G, d[3])
                if tid == nil then return nil end
                local tower = GetTower(tm[2], tid)
                if tower == nil then return nil end
                local alive = safe(function() return tower:IsAlive() end, true)
                if alive == false then return nil end
                local x, y = vec_xy(safe(function() return tower:GetLocation() end, nil))
                if x == nil or y == nil then return nil end
                return string.format('{"team":"%s","tier":"%s","lane":"%s","x":%d,"y":%d}',
                    tm[1], d[1], d[2], math.floor(x + 0.5), math.floor(y + 0.5))
            end, nil)
            if entry then out[#out + 1] = entry end
        end
    end
    return out
end

local function build_team_body(rows, clock, poster_team)
    local towers = ""
    if towers_cache ~= nil and #towers_cache > 0 then
        towers = ',"towers":[' .. table.concat(towers_cache, ",") .. ']'
    end
    return '{"kind":"team","token":"' .. json_escape(BRIDGE_TOKEN) .. '","clock":' ..
        string.format("%d", math.floor(clock)) .. ',"poster_team":"' .. json_escape(poster_team) ..
        '","rows":[' .. table.concat(rows, ",") .. ']' .. towers .. '}'
end

local function my_team_name()
    local radiant = safe(function() return rawget(_G, "TEAM_RADIANT") end, nil) or 2
    local dire = safe(function() return rawget(_G, "TEAM_DIRE") end, nil) or 3
    local bot = safe(function() return GetBot() end, nil)
    local t = safe(function() return bot and bot:GetTeam() or GetTeam() end, radiant)
    return (t == dire) and "dire" or "radiant"
end

local function on_team_response(my_id, result)
    if my_id ~= team_req_id then return end
    team_in_flight = false
    if type(result) == "table" and result.StatusCode ~= nil and tonumber(result.StatusCode) ~= 200 then
        console("[Mirx] team feed reply status " .. tostring(result.StatusCode))
    end
end

local function send_team(now)
    local req = make_request(TEAM_URL)
    if req == nil then return false end
    if towers_cache == nil or #towers_cache == 0 then
        local t = safe(collect_towers, nil)
        if type(t) == "table" and #t > 0 then towers_cache = t end
    end
    local body = build_team_body(build_team_rows(now), now, my_team_name())
    team_req_id = team_req_id + 1
    local my_id = team_req_id
    local ok = pcall(function()
        req:SetHTTPRequestHeaderValue("Content-Type", "application/json")
        req:SetHTTPRequestHeaderValue("X-Bot-Token", BRIDGE_TOKEN)
        req:SetHTTPRequestRawPostBody("application/json", body)
        req:Send(function(result) on_team_response(my_id, result) end)
    end)
    return ok
end

-- Rate-limited error line: one [Mirx] console line per error (at most one every 10 s of game
-- clock); a later success prints one line so the console shows the feed is healthy again.
local last_error = {}
local last_error_at = {}
local ERROR_INTERVAL = 10.0

local function report_error(label, err, now)
    local msg = tostring(err)
    if last_error[label] ~= msg or now - (last_error_at[label] or -1000) >= ERROR_INTERVAL then
        console("[Mirx] " .. label .. " error: " .. msg)
    end
    last_error[label] = msg
    last_error_at[label] = now
end

local function report_ok(now)
    local had = false
    for k in pairs(last_error) do
        last_error[k] = nil
        had = true
    end
    if had then
        console("[Mirx] team feed ok again")
    end
end

-- The intent stream step: one request every INTERVAL s of game clock, one in flight, 3 s timeout.
local function intent_step(now)
    if in_flight and now - sent_at >= TIMEOUT then
        in_flight = false
        req_id = req_id + 1                      -- ignore the late callback
        console("[Mirx] request timed out after " .. tostring(TIMEOUT) .. " s, keeping " .. last_intent)
    end
    if not in_flight and now - last_call >= INTERVAL then
        last_call = now
        if send_state(build_state()) then
            in_flight = true
            sent_at = now
        end
    end
end

-- S-P2 team feed step: its own request, once a second of game clock, one in flight, 3 s timeout.
local function team_feed_step(now)
    if not team_feed_enabled then return end
    if team_in_flight and now - team_sent_at >= TIMEOUT then
        team_in_flight = false
        team_req_id = team_req_id + 1
        console("[Mirx] team feed timed out, resending")
    end
    if not team_in_flight and now - last_team_call >= TEAM_INTERVAL then
        last_team_call = now
        if send_team(now) then
            team_in_flight = true
            team_sent_at = now
        end
    end
end

-- Rung 0 (fast hands): the creep feed. Ten times a second while the human hero is alive, an
-- allied bot sends the lane creeps within CREEPS_RANGE of that hero (side, position, health,
-- max health, kill_now from the game's own armour math) and, once a second, the hero's attack
-- stats. Each call is inside pcall; a failure in this stream never stops the other two.
local function find_human_hero()
    local my_team = safe(function() return GetTeam() end, nil)
    local players = safe(function() return GetTeamPlayers(my_team) end, nil)
    if type(players) ~= "table" then return nil end
    for i = 1, #players do
        local pid = players[i]
        local is_bot = safe(function() return IsPlayerBot(pid) end, nil)
        if is_bot == false then
            local unit = safe(function() return GetTeamMember(i) end, nil)
            if unit ~= nil then return unit end
        end
    end
    return nil
end

local function hero_attack_stats(his, now)
    if attack_cache ~= nil and now - attack_cached_at < ATTACK_INTERVAL then
        return attack_cache
    end
    attack_cached_at = now
    local s = {}
    s.damage = tonumber(safe(function() return his:GetAttackDamage() end, nil))
    s.range = tonumber(safe(function() return his:GetAttackRange() end, nil))
    s.point = tonumber(safe(function() return his:GetAttackPoint() end, nil))
    s.spa = tonumber(safe(function() return his:GetSecondsPerAttack() end, nil))
    s.proj = tonumber(safe(function() return his:GetAttackProjectileSpeed() end, nil))
    attack_cache = s
    return s
end

local function collect_creeps(hx, hy, damage, dtype)
    local out = {}
    local lists = {
        {"enemy", safe(function() return rawget(_G, "UNIT_LIST_ENEMY_CREEPS") end, nil)},
        {"ally", safe(function() return rawget(_G, "UNIT_LIST_ALLIED_CREEPS") end, nil)},
    }
    for _, spec in ipairs(lists) do
        local side, kind = spec[1], spec[2]
        if kind ~= nil then
            local units = safe(function() return GetUnitList(kind) end, nil)
            if type(units) == "table" then
                for _, u in ipairs(units) do
                    local ent = safe(function()
                        local x, y = vec_xy(safe(function() return u:GetLocation() end, nil))
                        if x == nil or y == nil then return nil end
                        local dx, dy = x - hx, y - hy
                        local dist = math.sqrt(dx * dx + dy * dy)
                        if dist > CREEPS_RANGE then return nil end
                        local hp = tonumber(safe(function() return u:GetHealth() end, nil))
                        if hp == nil then return nil end
                        local mhp = tonumber(safe(function() return u:GetMaxHealth() end, nil))
                        local parts = {
                            '"side":"' .. side .. '"',
                            string.format('"x":%d,"y":%d,"dist":%d', math.floor(x + 0.5),
                                          math.floor(y + 0.5), math.floor(dist)),
                            string.format('"health":%d', math.floor(hp)),
                        }
                        if mhp ~= nil then
                            parts[#parts + 1] = string.format('"max_health":%d', math.floor(mhp))
                        end
                        local name = safe(function() return u:GetUnitName() end, nil)
                        if type(name) == "string" and name ~= "" then
                            parts[#parts + 1] = '"unit":"' .. json_escape(name) .. '"'
                        end
                        if damage ~= nil and dtype ~= nil then
                            local inc = tonumber(safe(function()
                                return u:GetActualIncomingDamage(damage, dtype)
                            end, nil))
                            if inc ~= nil then
                                parts[#parts + 1] = '"kill_now":' .. ((inc >= hp) and "true" or "false")
                                parts[#parts + 1] = string.format('"incoming":%d', math.floor(inc))
                            end
                        end
                        return {dist = dist, json = "{" .. table.concat(parts, ",") .. "}"}
                    end, nil)
                    if ent ~= nil then out[#out + 1] = ent end
                end
            end
        end
    end
    table.sort(out, function(a, b) return a.dist < b.dist end)
    local js = {}
    for i = 1, math.min(#out, CREEPS_MAX) do js[#js + 1] = out[i].json end
    return js
end

local function num_field(v)
    if v == nil then return "null" end
    if v == math.floor(v) then return string.format("%d", v) end
    return string.format("%.3f", v)
end

local function build_creeps_body(now)
    local his = find_human_hero()
    if his == nil then return nil end
    local alive = safe(function() return his:IsAlive() end, true)
    if alive == false then return nil end
    local hx, hy = vec_xy(safe(function() return his:GetLocation() end, nil))
    if hx == nil or hy == nil then return nil end
    local stats = hero_attack_stats(his, now)
    local dtype = safe(function() return rawget(_G, "DAMAGE_TYPE_PHYSICAL") end, nil)
    local hhp = tonumber(safe(function() return his:GetHealth() end, nil))
    local hmhp = tonumber(safe(function() return his:GetMaxHealth() end, nil))
    local creeps = collect_creeps(hx, hy, stats.damage, dtype)
    local hero = {
        string.format('"x":%d,"y":%d', math.floor(hx + 0.5), math.floor(hy + 0.5)),
        '"health":' .. num_field(hhp), '"max_health":' .. num_field(hmhp),
        '"attack_damage":' .. num_field(stats.damage), '"attack_range":' .. num_field(stats.range),
        '"attack_point":' .. num_field(stats.point), '"seconds_per_attack":' .. num_field(stats.spa),
        '"projectile_speed":' .. num_field(stats.proj),
    }
    return '{"kind":"creeps","token":"' .. json_escape(BRIDGE_TOKEN) .. '","clock":' ..
        string.format("%.2f", now) .. ',"hero":{' .. table.concat(hero, ",") ..
        '},"creeps":[' .. table.concat(creeps, ",") .. ']}'
end

local function on_creeps_response(my_id, result)
    if my_id ~= creeps_req_id then return end
    creeps_in_flight = false
    if type(result) == "table" and result.StatusCode ~= nil and tonumber(result.StatusCode) ~= 200 then
        console("[Mirx] creep feed reply status " .. tostring(result.StatusCode))
    end
end

local function send_creeps(now)
    local req = make_request(CREEPS_URL)
    if req == nil then return false end
    local body = build_creeps_body(now)
    if body == nil then return false end
    creeps_req_id = creeps_req_id + 1
    local my_id = creeps_req_id
    local ok = pcall(function()
        req:SetHTTPRequestHeaderValue("Content-Type", "application/json")
        req:SetHTTPRequestHeaderValue("X-Bot-Token", BRIDGE_TOKEN)
        req:SetHTTPRequestRawPostBody("application/json", body)
        req:Send(function(result) on_creeps_response(my_id, result) end)
    end)
    return ok
end

local function creep_feed_step(now)
    if not creeps_enabled then return end
    if creeps_in_flight and now - creeps_sent_at >= CREEPS_TIMEOUT then
        creeps_in_flight = false
        creeps_req_id = creeps_req_id + 1
    end
    if not creeps_in_flight and now - last_creeps_call >= CREEPS_INTERVAL then
        last_creeps_call = now
        if send_creeps(now) then
            creeps_in_flight = true
            creeps_sent_at = now
        end
    end
end

-- Call from the bot's think/desire functions (team_desires.lua calls it). Never blocks and never
-- raises: each request stream runs in its own pcall, so a failure in the team feed can never stop
-- the intent requests (or the game's bot script) and the other way round.
function M.Think()
    local now = game_now()
    local ok_i, err_i = pcall(intent_step, now)
    if not ok_i then
        in_flight = false                        -- try again next tick
        report_error("intent", err_i, now)
    end
    local ok_t, err_t = pcall(team_feed_step, now)
    if not ok_t then
        team_in_flight = false                   -- try again next tick
        report_error("team feed", err_t, now)
    end
    local ok_c, err_c = pcall(creep_feed_step, now)
    if not ok_c then
        creeps_in_flight = false
        report_error("creep feed", err_c, now)
    elseif ok_t and ok_i then
        report_ok(now)
    end
    return last_intent
end

-- Switch the team feed off or on (tests and debugging); it is on by default.
function M.SetTeamFeed(enabled)
    team_feed_enabled = enabled and true or false
end

-- Switch the creep feed off or on (tests and debugging); it is on by default.
function M.SetCreepFeed(enabled)
    creeps_enabled = enabled and true or false
end

-- Current intent without asking the bridge (for other bot code that wants to read it).
function M.Current()
    return last_intent
end

return M
