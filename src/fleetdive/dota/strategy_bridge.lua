-- Fleetdive strategist stub for a Dota 2 bot script.
-- LOCAL / PRIVATE LOBBIES AND BOT MATCHES ONLY. Nothing here joins public matchmaking.
--
-- Drop this file into the bot script's Lua folder (see docs/SETUP_DOTA.md). Every 10 seconds the
-- bot posts a compact state to the local Fleetdive bridge and reads one team intent back:
--   push_lane | defend | farm | group | retreat | attempt_objective
-- If the bridge is slow, returns an unknown word, or is down, the bot keeps its previous intent.
--
-- The exact getters differ between bot scripts (OpenHyperAI, the reference dota2bot layout, ...):
-- adapt the four functions marked [ADAPT] to the API of the script you run.

local BRIDGE_URL = "http://127.0.0.1:8761/intent"
local BRIDGE_TOKEN = os.getenv("BOT_TOKEN") or "fleetdive-bot"
local INTERVAL = 10.0
local VALID = { push_lane = true, defend = true, farm = true, group = true, retreat = true, attempt_objective = true }

local last_intent = "farm"
local last_call = -1000

local function json_escape(s) return tostring(s):gsub('"', '\\"') end

-- [ADAPT] build a compact state table from the bot script's own API
local function build_state()
    return {
        clock = math.floor(GetGameTime()),
        team = "radiant",
        heroes_alive_radiant = #GetTeamPlayersAlive(TEAM_RADIANT),
        heroes_alive_dire = #GetTeamPlayersAlive(TEAM_DIRE),
        gold_advantage = GetTeamGold(TEAM_RADIANT) - GetTeamGold(TEAM_DIRE),
        towers_alive_radiant = CountAliveTowers(TEAM_RADIANT),
        towers_alive_dire = CountAliveTowers(TEAM_DIRE),
    }
end

-- [ADAPT] post and read back synchronously; return nil on any error
local function post_state(state)
    local body = string.format(
        '{"clock":%d,"team":"%s","heroes_alive_radiant":%d,"heroes_alive_dire":%d,"gold_advantage":%d,"towers_alive_radiant":%d,"towers_alive_dire":%d}',
        state.clock, json_escape(state.team), state.heroes_alive_radiant, state.heroes_alive_dire,
        state.gold_advantage, state.towers_alive_radiant, state.towers_alive_dire)
    -- The bot API usually offers an async HTTP helper; a blocking call in the bot's think loop is
    -- fine because the bridge answers in about a second and the scripted layer keeps playing.
    local ok, response = pcall(function()
        return HTTPRequest(BRIDGE_URL, "POST", body, { ["Content-Type"] = "application/json", ["X-Bot-Token"] = BRIDGE_TOKEN })
    end)
    if not ok or not response then return nil end
    return response:match('"intent"%s*:%s*"([a-z_]+)"')
end

-- Call this from the bot's think function. Returns the current team intent.
function FleetdiveThink()
    local now = GetGameTime()
    if now - last_call < INTERVAL then return last_intent end
    last_call = now
    local word = post_state(build_state())
    if word and VALID[word] then last_intent = word end
    return last_intent
end
