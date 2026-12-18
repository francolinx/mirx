-- Offline harness for src/mirx/dota/strategy_bridge.lua and team_desires.lua.
-- Run with a Lua interpreter and the folder holding the two files:
--   lua5.4 tests/linux/lua_bridge_harness.lua src/mirx/dota
-- Stubs the Valve bot API functions used by the game's bots_example and a fake HTTPRequest.
-- Lua 5.1-compatible syntax (the game's Lua is 5.1; run on 5.1.5 and 5.4 on 2026-12-18).

local dir = arg[1] or "src/mirx/dota"
package.path = dir .. "/?.lua;" .. package.path

local now = 100
local team = 2
local calls = {}
local replies = {}
local http_mode = "reply"          -- "reply" | "nil" | "error"
local function next_reply()
    local r = table.remove(replies, 1)
    return r or '{"intent":"farm"}'
end

-- Tests 1-10 exercise the HTTP transport only; the intent-file fallback is tested in 11-12.
MIRX_INTENT_FILE = ""

TEAM_RADIANT, TEAM_DIRE = 2, 3
GetGameTime = function() return now end
GetTeam = function() return team end
GetBot = function()
    return { GetTeam = function() return team end, GetGameTime = function() return now end }
end
GetTeamPlayersAlive = function(t) return t == 2 and 5 or 3 end
GetTower = function(t, i) return { IsAlive = function() return i <= (t == 2 and 3 or 1) end } end
GetTeamGold = function(t) return t == 2 and 1000 or 400 end
GetTeamMember = function(n) return 100 + n end
GetScriptDirectory = function() return dir end
HTTPRequest = function(url, method, body, headers)
    calls[#calls + 1] = { url = url, method = method, body = body, headers = headers }
    if http_mode == "error" then error("network down") end
    if http_mode == "nil" then return nil end
    return next_reply()
end

local http_stub = HTTPRequest

-- Dota's Lua resolves require(GetScriptDirectory() .. "/name") to the bots folder; emulate that.
local real_require = require
function require(name)
    local base = name:match("([^/\\]+)$")
    local f = loadfile(dir .. "/" .. base .. ".lua")
    if f then return f() end
    return real_require(name)
end

dofile(dir .. "/team_desires.lua")

local function eq(a, b, what)
    if a ~= b then error(string.format("%s: got %s, want %s", what, tostring(a), tostring(b))) end
end
local function near(a, b, what)
    if math.abs(a - b) > 1e-9 then error(string.format("%s: got %s, want %s", what, tostring(a), tostring(b))) end
end
local function has(body, needle, what)
    if not string.find(body, needle, 1, true) then
        error(string.format("%s: body %q lacks %q", what, body, needle))
    end
end

-- 1. push_lane at t=100: one HTTP call with the compact state, desire raised
replies = { '{"intent":"push_lane","source":"model","latency_s":0.9}' }
local d = UpdatePushLaneDesires and nil
d = UpdatePushLaneDesires()
eq(#calls, 1, "one call")
eq(calls[1].url, "http://127.0.0.1:8780/intent", "bridge url")
eq(calls[1].method, "POST", "method")
eq(calls[1].headers["X-Bot-Token"], "mirx-bot", "token header")
eq(calls[1].headers["Content-Type"], "application/json", "content type")
local body = calls[1].body
has(body, '"clock":100', "state clock")
has(body, '"team":"radiant"', "state team")
has(body, '"heroes_alive_radiant":5', "state radiant alive")
has(body, '"heroes_alive_dire":3', "state dire alive")
has(body, '"gold_advantage":600', "state gold advantage")
has(body, '"towers_alive_radiant":3', "state radiant towers")
has(body, '"towers_alive_dire":1', "state dire towers")
near(d[1], 1.0, "push raised")
near(d[2], 1.0, "push raised lane 2")
local f = UpdateFarmLaneDesires()
near(f[1], 0.5, "farm default lane 1")
eq(#calls, 1, "cached inside interval")
local r = UpdateRoamDesire()
near(r[1], 0.5, "roam default")
eq(r[2], 101, "roam player from GetTeamMember")

-- 2. defend at t=110
now = 110
replies = { '{"intent":"defend"}' }
local dd = UpdateDefendLaneDesires()
near(dd[1], 1.0, "defend raised")
near(UpdatePushLaneDesires()[1], 0.0, "push back to default")

-- 3. unknown intent keeps the previous one
now = 120
replies = { '{"intent":"buy_moonshard_now"}' }
near(UpdateDefendLaneDesires()[1], 1.0, "unknown keeps defend")

-- 4. HTTP returns nil: keeps previous, no error
now = 130
http_mode = "nil"
near(UpdateDefendLaneDesires()[1], 1.0, "nil response keeps defend")

-- 5. HTTP throws: pcall keeps previous, no error
now = 140
http_mode = "error"
near(UpdateDefendLaneDesires()[1], 1.0, "http error keeps defend")

-- 6. retreat lowers push/roam/roshan, raises farm/defend a little
now = 150
http_mode = "reply"
replies = { '{"intent":"retreat"}' }
local pr = UpdatePushLaneDesires()
eq(pr[1], 0.0, "retreat push low"); eq(pr[3], 0.0, "retreat push low lane 3")
near(UpdateRoshanDesire(), 0.0, "retreat roshan low")
near(UpdateRoamDesire()[1], 0.0, "retreat roam low")
near(UpdateFarmLaneDesires()[1], 0.8, "retreat farm")
near(UpdateDefendLaneDesires()[1], 0.1, "retreat defend default")

-- 7. attempt_objective raises Roshan
now = 160
replies = { '{"intent":"attempt_objective"}' }
near(UpdateRoshanDesire(), 1.0, "objective roshan")
near(UpdatePushLaneDesires()[1], 0.0, "objective push default")

-- 8. group raises roam
now = 170
replies = { '{"intent":"group"}' }
near(UpdateRoamDesire()[1], 1.0, "group roam")

-- 9. dire team: team name and gold advantage sign flip
now = 180
team = 3
replies = { '{"intent":"farm"}' }
local before = #calls
near(UpdateFarmLaneDesires()[1], 1.0, "farm raised for dire")
has(calls[before + 1].body, '"team":"dire"', "dire team")
has(calls[before + 1].body, '"gold_advantage":-600', "dire gold sign")

-- 10. missing Valve getters: no error, defaults used, still posts
now = 190
team = 2
GetTeamGold, GetTower, GetTeamPlayersAlive, GetBot = nil, nil, nil, nil
replies = { '{"intent":"farm"}' }
near(UpdateFarmLaneDesires()[1], 1.0, "works without optional getters")
has(calls[#calls].body, '"heroes_alive_radiant":5', "default heroes alive")
has(calls[#calls].body, '"towers_alive_radiant":0', "default towers")
has(calls[#calls].body, '"gold_advantage":0', "default gold")

-- 11. no HTTPRequest: falls back to the intent file the coach page writes
local tmp = os.tmpname()
local fh = io.open(tmp, "w")
fh:write('{"intent": "retreat", "clock": 200, "source": "model"}')
fh:close()
MIRX_INTENT_FILE = tmp
HTTPRequest = nil
now = 200
near(UpdateFarmLaneDesires()[1], 0.8, "file fallback retreat farm")
near(UpdatePushLaneDesires()[1], 0.0, "file fallback retreat push")
near(UpdateRoshanDesire(), 0.0, "file fallback retreat roshan")

-- 12. file missing: keeps previous intent, no error
MIRX_INTENT_FILE = tmp .. ".missing"
now = 210
near(UpdateFarmLaneDesires()[1], 0.8, "missing file keeps retreat")
near(UpdatePushLaneDesires()[1], 0.0, "missing file keeps retreat push")
-- 13. sandboxed Lua without io: keeps previous intent, no error
local fh2 = io.open(tmp, "w")
fh2:write('{"intent": "group"}')
fh2:close()
MIRX_INTENT_FILE = tmp
local io_saved = io
io = nil
now = 220
near(UpdateRoamDesire()[1], 0.0, "no io keeps retreat roam")
near(UpdateFarmLaneDesires()[1], 0.8, "no io keeps retreat farm")
io = io_saved
os.remove(tmp)

-- 14. GetGameTime missing: the bot's own GetGameTime drives the state clock and the 5 s rate limit
HTTPRequest = http_stub
http_mode = "reply"
GetGameTime = nil
GetBot = function() return { GetGameTime = function() return now end, GetTeam = function() return team end } end
now = 230
replies = { '{"intent":"group"}' }
local before14 = #calls
near(UpdateRoamDesire()[1], 1.0, "bot clock drives the call")
eq(#calls, before14 + 1, "one call with bot clock")
has(calls[#calls].body, '"clock":230', "bot clock in state")
now = 234
UpdateRoamDesire()
eq(#calls, before14 + 1, "rate limited under 5 s with bot clock")
now = 236
UpdateRoamDesire()
eq(#calls, before14 + 2, "calls again after 5 s with bot clock")

print("LUA BRIDGE OK: " .. #calls .. " HTTP calls checked")
