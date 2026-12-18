-- Mirx strategist bridge for Dota 2 bot scripts (Valve bot interface).
-- LOCAL / PRIVATE LOBBIES AND BOT MATCHES ONLY. Nothing here joins public matchmaking.
--
-- Install: copy this file and team_desires.lua into the game's custom bot folder
--   <dota>/game/dota/scripts/vscripts/bots/   (see docs/SETUP_DOTA.md, step 3)
-- Every few seconds (INTERVAL, game clock) the bot posts a compact state to the local Mirx coach
-- page and reads one team intent back:
--   push_lane | defend | farm | group | retreat | attempt_objective
-- If the bridge is slow, returns an unknown word, is down, or the script has no HTTP helper, the
-- bot keeps its previous intent (farm at start). The scripted bots keep playing; the model only
-- chooses the team intent.
--
-- Tested on 2026-12-18 against the simulator (scripts/linux/dota_sim_e2e.py) and the HTTP API only.
-- Mirx never starts Dota 2, so this file has NOT been run inside the game. The getters below are
-- written against the Valve bot API used by the game's own examples
-- (game/dota/scripts/vscripts/bots_example/, found on the Spark on 2026-12-18): GetBot(),
-- GetTeam(), GetTeamMember(), GetGameTime(). Each getter is guarded with pcall, so a missing
-- function never breaks the bot script; adapt the marked lines to your bot script if needed.

local BRIDGE_URL = "http://127.0.0.1:8780/intent"
-- Same value as BOT_TOKEN in .env. The default matches the coach page default; if you changed
-- BOT_TOKEN, paste the same value here (this file lives in your game folder, not in the repo).
local BRIDGE_TOKEN = "mirx-bot"
local INTERVAL = 5.0                      -- seconds between strategy calls (matches --strategy-interval 5)
-- [ADAPT] fallback when the bot script has no HTTP helper: the coach page also writes the latest
-- intent to runs/dota_intent.json on every decision. Absolute path on the machine running the
-- coach page; leave "" to disable. The game process must be allowed to read the file.
local INTENT_FILE = "/home/darkstar/mirx/runs/dota_intent.json"
local VALID = { push_lane = true, defend = true, farm = true, group = true, retreat = true, attempt_objective = true }

local M = {}
local last_intent = "farm"
local last_call = -1000

local function safe(fn, default)
    local ok, value = pcall(fn)
    if ok and value ~= nil then return value end
    return default
end

-- Game clock in seconds: GetGameTime(), else the bot's own clock, else wall time if the script has os.time.
local function game_now()
    local t = safe(function() return GetGameTime() end, nil)
    if t == nil then
        local bot = safe(function() return GetBot() end, nil)
        t = safe(function() return bot:GetGameTime() end, nil)
    end
    if t == nil then
        local os_lib = rawget(_G, "os")
        if type(os_lib) == "table" and type(os_lib.time) == "function" then
            t = safe(function() return os_lib.time() end, nil)
        end
    end
    return tonumber(t) or 0
end

local function json_escape(s)
    return tostring(s):gsub('\\', '\\\\'):gsub('"', '\\"')
end

-- [ADAPT] build the compact state from the bot API. Every getter is optional; missing ones use 0/5.
local function build_state()
    local bot = safe(function() return GetBot() end, nil)
    local radiant = rawget(_G, "TEAM_RADIANT") or 2
    local dire = rawget(_G, "TEAM_DIRE") or 3
    local my_team = safe(function() return bot and bot:GetTeam() or GetTeam() end, radiant)
    local enemy = (my_team == dire) and radiant or dire

    local clock = math.floor(game_now())
    local function alive(team)
        local v = safe(function() return GetTeamPlayersAlive(team) end, 5)
        if type(v) == "table" then return #v end
        return tonumber(v) or 5
    end
    local function towers(team)
        local n = 0
        for i = 1, 11 do
            local t = safe(function() return GetTower(team, i) end, nil)
            if t ~= nil and safe(function() return t:IsAlive() end, false) then n = n + 1 end
        end
        return n
    end
    local gold_r = safe(function() return GetTeamGold(radiant) end, 0)
    local gold_d = safe(function() return GetTeamGold(dire) end, 0)
    local mine, theirs = gold_r, gold_d
    if my_team == dire then mine, theirs = gold_d, gold_r end
    return {
        clock = clock,
        team = (my_team == dire) and "dire" or "radiant",
        heroes_alive_radiant = alive(radiant),
        heroes_alive_dire = alive(dire),
        gold_advantage = (mine or 0) - (theirs or 0),
        towers_alive_radiant = towers(radiant),
        towers_alive_dire = towers(dire),
    }
end

-- [ADAPT] transport: post body to url with headers and return the response body, or nil.
-- Valve's example bot scripts ship no HTTP helper; if your script has one (for example a global
-- HTTPRequest(url, method, body, headers) or an async helper), call it here. Without one the
-- function returns nil, post_state falls back to reading INTENT_FILE (written by the coach page),
-- and if that is unavailable too the bots keep their previous intent.
local function transport(url, body, headers)
    local http = rawget(_G, "HTTPRequest")
    if type(http) ~= "function" then return nil end
    local ok, response = pcall(function() return http(url, "POST", body, headers) end)
    if not ok or type(response) ~= "string" then return nil end
    return response
end

-- Fallback transport: read the latest intent file written by the coach page. Returns its text or nil.
local function read_intent_file()
    local path = rawget(_G, "MIRX_INTENT_FILE")
    if path == nil then path = INTENT_FILE end
    if path == "" then return nil end
    local io_lib = rawget(_G, "io")
    if type(io_lib) ~= "table" or type(io_lib.open) ~= "function" then return nil end
    local ok, data = pcall(function()
        local fh = io_lib.open(path, "r")
        if not fh then return nil end
        local text = fh:read("*a")
        fh:close()
        return text
    end)
    if ok and type(data) == "string" then return data end
    return nil
end

local function post_state(state)
    local body = string.format(
        '{"clock":%d,"team":"%s","heroes_alive_radiant":%d,"heroes_alive_dire":%d,"gold_advantage":%d,"towers_alive_radiant":%d,"towers_alive_dire":%d}',
        state.clock, json_escape(state.team), state.heroes_alive_radiant, state.heroes_alive_dire,
        state.gold_advantage, state.towers_alive_radiant, state.towers_alive_dire)
    local response = transport(BRIDGE_URL, body,
        { ["Content-Type"] = "application/json", ["X-Bot-Token"] = BRIDGE_TOKEN })
    if not response then response = read_intent_file() end
    if not response then return nil end
    return response:match('"intent"%s*:%s*"([a-z_]+)"')
end

-- Call from the bot's think/desire functions (team_desires.lua calls it). Rate-limited by game clock.
function M.Think()
    local now = game_now()
    if now - last_call < INTERVAL then return last_intent end
    last_call = now
    local word = post_state(build_state())
    if word and VALID[word] then last_intent = word end
    return last_intent
end

-- Current intent without asking the bridge (for other bot code that wants to read it).
function M.Current()
    return last_intent
end

return M
