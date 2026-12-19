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
local BRIDGE_HOST = ":8780"               -- CreateHTTPRequest form: localhost, colon + port
-- Same value as BOT_TOKEN in .env. Sent in the X-Bot-Token header and in the body.
local BRIDGE_TOKEN = "mirx-bot"
local INTERVAL = 5.0                      -- seconds of game clock between strategy calls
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

local function safe(fn, default)
    local ok, value = pcall(fn)
    if ok and value ~= nil then return value end
    return default
end

local function console(line)
    local p = rawget(_G, "print")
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
    local radiant = rawget(_G, "TEAM_RADIANT") or 2
    local dire = rawget(_G, "TEAM_DIRE") or 3
    local my_team = safe(function() return bot and bot:GetTeam() or GetTeam() end, radiant)
    local mid = rawget(_G, "LANE_MID") or 1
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

local function build_body(state)
    return string.format(
        '{"token":"%s","clock":%d,"team":"%s","heroes_alive_radiant":%d,"heroes_alive_dire":%d,' ..
        '"towers_alive_radiant":%d,"towers_alive_dire":%d,"barracks_alive_radiant":%d,' ..
        '"barracks_alive_dire":%d,"lane_front_mid_radiant":%d,"lane_front_mid_dire":%d,' ..
        '"roshan_kill_time":%d,"hero_kills_radiant":%d,"hero_kills_dire":%d,' ..
        '"hero_levels_radiant":%d,"hero_levels_dire":%d}',
        json_escape(BRIDGE_TOKEN), state.clock, json_escape(state.team),
        state.heroes_alive_radiant, state.heroes_alive_dire,
        state.towers_alive_radiant, state.towers_alive_dire,
        state.barracks_alive_radiant, state.barracks_alive_dire,
        state.lane_front_mid_radiant, state.lane_front_mid_dire,
        state.roshan_kill_time, state.hero_kills_radiant, state.hero_kills_dire,
        state.hero_levels_radiant, state.hero_levels_dire)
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

-- Send one asynchronous POST. Returns true if a request was handed to the game, false otherwise.
local function send_state(state)
    local body = build_body(state)
    local req = nil
    local remote = rawget(_G, "CreateRemoteHTTPRequest")
    if type(remote) == "function" then
        local ok, r = pcall(remote, BRIDGE_URL)
        if ok and r ~= nil then req = r end
    end
    if req == nil then
        local local_req = rawget(_G, "CreateHTTPRequest")
        if type(local_req) == "function" then
            local ok, r = pcall(local_req, BRIDGE_HOST)
            if ok and r ~= nil then req = r end
        end
    end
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

-- Call from the bot's think/desire functions (team_desires.lua calls it). Never blocks.
function M.Think()
    local now = game_now()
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
    return last_intent
end

-- Current intent without asking the bridge (for other bot code that wants to read it).
function M.Current()
    return last_intent
end

return M
