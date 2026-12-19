-- Offline harness for src/mirx/dota/strategy_bridge.lua and team_desires.lua.
-- Run with a Lua interpreter and the folder holding the two files:
--   lua5.1 tests/linux/lua_bridge_harness.lua src/mirx/dota
-- Stubs the real Valve bot API names used by the game's bots and the asynchronous request object
-- (CreateRemoteHTTPRequest / CreateHTTPRequest, SetHTTPRequestHeaderValue,
-- SetHTTPRequestRawPostBody, Send(callback)); callbacks fire on a later simulated tick.
-- Lua 5.1-compatible syntax (the game's Lua is 5.1).

local dir = arg[1] or "src/mirx/dota"
package.path = dir .. "/?.lua;" .. package.path

local real_print = print
local logs = {}
print = function(...)
    local parts = {}
    for i = 1, select("#", ...) do parts[#parts + 1] = tostring(select(i, ...)) end
    logs[#logs + 1] = table.concat(parts, " ")
end

local now = 100
local team = 2
local bot_id = 2
local first_team_bot = 2
local requests = {}
local pending = {}
local chats = {}
local heroes_alive = { [2] = true, [3] = true, [4] = true, [5] = true, [6] = true,
                       [7] = true, [8] = true, [9] = true }
local tower_count = { [2] = 3, [3] = 1 }
local barracks_count = { [2] = 4, [3] = 2 }
local mode_remote = "function"      -- "function" | "nil" | "throws" | "returns_nil"
local mode_local = "function"
local send_mode = "ok"              -- "ok" | "throws"

TEAM_RADIANT, TEAM_DIRE = 2, 3
LANE_MID = 1
DotaTime = function() return now end
GameTime = function() return now end
RealTime = function() return now end
GetTeam = function() return team end
GetOpposingTeam = nil
GetOpposingTeam = function() return team == 2 and 3 or 2 end
GetTeamPlayers = function(t)
    if t == 2 then return { 2, 3, 4, 5, 6 } end
    return { 7, 8, 9, 10, 11 }
end
IsHeroAlive = function(id) return heroes_alive[id] == true end
GetTower = function(t, i)
    return { IsAlive = function() return i <= (tower_count[t] or 0) end }
end
GetBarracks = function(t, i)
    return { IsAlive = function() return i <= (barracks_count[t] or 0) end }
end
GetLaneFrontAmount = function(t, lane, roam) return t == 2 and (100 + lane) or 200 end
GetRoshanKillTime = function() return 0 end
GetHeroKills = function(id) return id % 4 end
GetHeroLevel = function(id) return 1 + (id % 5) end
local moves = {}
GetTeamMember = function(n)
    return { IsAlive = function() return n <= 4 end, GetPlayerID = function() return 1 + n end,
             GetLocation = function() return { x = 10 * n, y = 20 * n, who = "ally" } end }
end
GetLocationAlongLane = function(lane, front) return { lane = lane, front = front, who = "lane" } end
BOT_MODE_DESIRE_NONE = 0
BOT_MODE_DESIRE_ABSOLUTE = 1
GetNearbyHeroes = function(self, radius, enemies, mode) return {} end
GetScriptDirectory = function() return dir end
GetBot = function()
    return {
        GetTeam = function() return team end,
        GetPlayerID = function() return bot_id end,
        ActionImmediate_Chat = function(self, msg, all)
            chats[#chats + 1] = { msg = msg, all = all, at = now, bot = bot_id }
        end,
        GetUnitName = function() return "npc_dota_hero_void_spirit" end,
        GetNearbyHeroes = function(self, radius, enemies, mode) return GetNearbyHeroes(self, radius, enemies, mode) end,
        Action_MoveToLocation = function(self, loc) moves[#moves + 1] = loc end,
    }
end

local function make_request(url)
    local req = { url = url, headers = {} }
    function req:SetHTTPRequestHeaderValue(k, v) self.headers[k] = v end
    function req:SetHTTPRequestRawPostBody(content_type, body)
        self.content_type = content_type
        self.body = body
    end
    function req:Send(cb)
        if send_mode == "throws" then error("send failed") end
        self.cb = cb
        requests[#requests + 1] = self
        pending[#pending + 1] = self
    end
    return req
end

CreateRemoteHTTPRequest = function(url)
    if mode_remote == "nil" then return nil end
    if mode_remote == "throws" then error("remote unavailable") end
    if mode_remote == "returns_nil" then return nil end
    return make_request(url)
end
CreateHTTPRequest = function(url)
    if mode_local == "nil" then return nil end
    if mode_local == "throws" then error("local unavailable") end
    return make_request(url)
end

-- Fire the oldest pending callback with a result (table or plain string).
local function fire_oldest(result)
    local req = table.remove(pending, 1)
    if req and req.cb then req.cb(result) end
    return req
end
local function fire_all(result)
    while #pending > 0 do fire_oldest(result) end
end
local function clear_pending() pending = {} end
local function body_with(intent, seq)
    return '{"intent":"' .. intent .. '","seq":' .. tostring(seq or 1) .. ',"age_s":0.2}'
end
local function table_result(intent, seq, status)
    return { StatusCode = status or 200, Body = body_with(intent, seq) }
end

-- Dota's Lua resolves require(GetScriptDirectory() .. "/name") to the bots folder; emulate that,
-- caching like the game does (a required module is loaded once per team).
local real_require = require
local module_cache = {}
function require(name)
    local base = name:match("([^/\\]+)$")
    if module_cache[base] then return module_cache[base] end
    local f = loadfile(dir .. "/" .. base .. ".lua")
    if f then
        local m = f()
        module_cache[base] = m
        return m
    end
    return real_require(name)
end

dofile(dir .. "/team_desires.lua")
local Mirx = require(GetScriptDirectory() .. "/strategy_bridge")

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
local function no_request(what)
    eq(#requests, 0, what .. ": no request should have been sent")
end

-- 1. First call: asynchronous, answers immediately with last intent; callback applies later.
replies_first = nil
local before = #requests
local d = UpdatePushLaneDesires()
eq(#requests, before + 1, "one async request sent")
local r1 = requests[#requests]
eq(r1.url, "http://127.0.0.1:8780/intent", "remote url")
eq(r1.headers["X-Bot-Token"], "mirx-bot", "token header")
eq(r1.headers["Content-Type"], "application/json", "content type")
eq(r1.content_type, "application/json", "raw body content type")
has(r1.body, '"token":"mirx-bot"', "token in body")
has(r1.body, '"clock":100', "state clock")
has(r1.body, '"team":"radiant"', "state team")
has(r1.body, '"heroes_alive_radiant":5', "radiant alive from GetTeamPlayers+IsHeroAlive")
has(r1.body, '"heroes_alive_dire":3', "dire alive")
has(r1.body, '"towers_alive_radiant":3', "radiant towers from GetTower")
has(r1.body, '"towers_alive_dire":1', "dire towers")
has(r1.body, '"barracks_alive_radiant":4', "radiant barracks")
has(r1.body, '"barracks_alive_dire":2', "dire barracks")
has(r1.body, '"lane_front_mid_radiant":101', "lane front radiant")
has(r1.body, '"lane_front_mid_dire":200', "lane front dire")
has(r1.body, '"roshan_kill_time":0', "roshan kill time")
has(r1.body, '"hero_kills_radiant":', "hero kills radiant")
has(r1.body, '"hero_levels_dire":', "hero levels dire")
-- before the callback, the bot keeps its previous intent (farm)
near(d[1], 0.0, "push default before callback")
near(UpdateFarmLaneDesires()[1], 1.0, "farm default before callback")
eq(#requests, before + 1, "one request in flight; no second while pending")

-- callback fires on a later tick
now = 101
fire_oldest(table_result("push_lane", 1))
near(UpdatePushLaneDesires()[1], 1.0, "push raised after callback")
near(UpdatePushLaneDesires()[3], 1.0, "push raised lane 3")
near(UpdateFarmLaneDesires()[1], 0.5, "farm back to default")
eq(#requests, before + 1, "cached inside the 5 s interval")

-- 2. Callback arrives as a plain string, and a new request after 5 s of game clock
now = 110
local dd = UpdateDefendLaneDesires()
eq(#requests, before + 2, "new request after 5 s")
now = 111
fire_oldest(body_with("defend", 2))
near(UpdateDefendLaneDesires()[1], 1.0, "defend raised after string callback")
near(UpdatePushLaneDesires()[1], 0.0, "push back to default")

-- 3. Unknown intent keeps the previous one
now = 120
UpdateDefendLaneDesires()
now = 121
fire_oldest(table_result("buy_moonshard_now", 3))
near(UpdateDefendLaneDesires()[1], 1.0, "unknown keeps defend")

-- 4. Status other than 200 is ignored
now = 130
UpdateDefendLaneDesires()
now = 131
fire_oldest(table_result("retreat", 4, 500))
near(UpdateDefendLaneDesires()[1], 1.0, "non-200 keeps defend")

-- 5. Broken body is ignored
now = 140
UpdateDefendLaneDesires()
now = 141
fire_oldest({ StatusCode = 200, Body = "{not json at all" })
near(UpdateDefendLaneDesires()[1], 1.0, "broken body keeps defend")

-- 6. Callback never comes: abandoned after 3 s of game clock, new request allowed
now = 150
local n150 = #requests
UpdateDefendLaneDesires()
eq(#requests, n150 + 1, "request sent at 150")
local stale_req = pending[#pending]
now = 152
UpdateDefendLaneDesires()
eq(#requests, n150 + 1, "still waiting under 3 s")
now = 153.5
UpdateDefendLaneDesires()
eq(#requests, n150 + 1, "abandoned at 3 s; interval not yet passed")
near(UpdateDefendLaneDesires()[1], 1.0, "timeout keeps last intent")
local abandoned = table.remove(pending, 1)         -- callback that never came
now = 155.5
UpdateDefendLaneDesires()
eq(#requests, n150 + 2, "new request after timeout and interval")
-- late callback from the abandoned request is ignored
abandoned.cb(table_result("retreat", 5))
near(UpdateDefendLaneDesires()[1], 1.0, "late callback ignored")
-- the new request's callback applies
now = 156.5
fire_oldest(table_result("group", 6))
near(UpdateRoamDesire()[1], 1.0, "group applied after late-callback test")

-- 7. Stale seq (older or equal) is dropped
now = 160
UpdateRoamDesire()
now = 161
fire_oldest(table_result("retreat", 5))            -- seq 5 < last_seq 6
eq(Mirx.Current(), "group", "stale seq dropped")
now = 170
UpdateRoamDesire()
now = 171
fire_oldest(table_result("defend", 6))             -- seq 6 == last_seq 6
eq(Mirx.Current(), "group", "duplicate seq dropped")

-- 8. CreateRemoteHTTPRequest absent: falls back to CreateHTTPRequest(":8780")
mode_remote = "nil"
now = 180
local n180 = #requests
UpdateDefendLaneDesires()
eq(#requests, n180 + 1, "local request sent")
eq(requests[#requests].url, ":8780", "CreateHTTPRequest gets colon + port")
now = 181
fire_oldest(table_result("attempt_objective", 7))
near(UpdateRoshanDesire(), 1.0, "objective roshan via CreateHTTPRequest")

-- 9. CreateRemoteHTTPRequest returns nil / throws: falls back too
mode_remote = "returns_nil"
now = 190
UpdateRoshanDesire()
eq(requests[#requests].url, ":8780", "fallback when remote returns nil")
now = 191
fire_oldest(table_result("push_lane", 8))
near(UpdatePushLaneDesires()[1], 1.0, "push via fallback")
mode_remote = "throws"
now = 200
UpdatePushLaneDesires()
eq(requests[#requests].url, ":8780", "fallback when remote throws")
now = 201
fire_oldest(table_result("farm", 9))
near(UpdateFarmLaneDesires()[1], 1.0, "farm via fallback")

-- 10. Neither function exists: keeps previous intent, never raises
mode_remote = "nil"
mode_local = "nil"
now = 210
near(UpdateFarmLaneDesires()[1], 1.0, "no transport keeps farm")
now = 220
near(UpdatePushLaneDesires()[1], 0.0, "no transport keeps farm on push")
near(UpdateRoshanDesire(), 0.8, "no transport keeps farm roshan default")

-- 11. Send throws: never raises, keeps intent
mode_local = "function"
send_mode = "throws"
now = 230
near(UpdateFarmLaneDesires()[1], 1.0, "send error keeps intent")
send_mode = "ok"
mode_remote = "function"

-- 12. Missing Valve getters: no error, defaults used, still posts
local saved = { GetTower, GetBarracks, GetTeamPlayers, GetHeroKills, GetHeroLevel,
                GetLaneFrontAmount, GetRoshanKillTime, IsHeroAlive }
GetTower, GetBarracks, GetTeamPlayers, GetHeroKills, GetHeroLevel,
    GetLaneFrontAmount, GetRoshanKillTime, IsHeroAlive = nil, nil, nil, nil, nil, nil, nil, nil
now = 240
local n240 = #requests
UpdateFarmLaneDesires()
eq(#requests, n240 + 1, "still posts without optional getters")
has(requests[#requests].body, '"heroes_alive_radiant":0', "default heroes alive")
has(requests[#requests].body, '"towers_alive_radiant":0', "default towers")
has(requests[#requests].body, '"lane_front_mid_radiant":0', "default lane front")
GetTower, GetBarracks, GetTeamPlayers, GetHeroKills, GetHeroLevel,
    GetLaneFrontAmount, GetRoshanKillTime, IsHeroAlive =
    saved[1], saved[2], saved[3], saved[4], saved[5], saved[6], saved[7], saved[8]
now = 241
fire_oldest(table_result("retreat", 10))
near(UpdateFarmLaneDesires()[1], 0.8, "retreat farm raised")
near(UpdatePushLaneDesires()[1], 0.0, "retreat push low")
near(UpdateRoshanDesire(), 0.0, "retreat roshan low")
near(UpdateRoamDesire()[1], 0.0, "retreat roam low")
near(UpdateDefendLaneDesires()[1], 0.1, "retreat defend default")

-- 13. Dire team: team name flips
team = 3
bot_id = 7
now = 250
UpdateFarmLaneDesires()
has(requests[#requests].body, '"team":"dire"', "dire team")
now = 251
fire_oldest(table_result("attempt_objective", 11))
near(UpdateRoshanDesire(), 1.0, "objective roshan")
near(UpdatePushLaneDesires()[1], 0.0, "objective push default")

-- 14. Clock fallbacks: DotaTime -> GameTime -> RealTime -> 0
team, bot_id = 2, 2
local real_dota, real_game, real_real = DotaTime, GameTime, RealTime
DotaTime = nil
GameTime = function() return 300 end
now = 300
UpdatePushLaneDesires()
has(requests[#requests].body, '"clock":300', "GameTime fallback")
now = 301
fire_oldest(table_result("farm", 12))
DotaTime, GameTime = nil, nil
RealTime = function() return 310 end
now = 310
UpdatePushLaneDesires()
has(requests[#requests].body, '"clock":310', "RealTime fallback")
now = 311
fire_oldest(table_result("farm", 13))
DotaTime, GameTime, RealTime = nil, nil, nil
local fresh_bridge = loadfile(dir .. "/strategy_bridge.lua")()
fresh_bridge.Think()
has(requests[#requests].body, '"clock":0', "no clock -> 0")
DotaTime, GameTime, RealTime = real_dota, real_game, real_real
clear_pending()

-- 15. Team chat: first team bot says "Mirx: <intent>" when the intent changes, at most every 20 s
local nchats = #chats
now = 330
bot_id = 2                                 -- first Radiant player
UpdatePushLaneDesires()
now = 331
fire_oldest(table_result("group", 14))
eq(#chats, nchats + 1, "first bot chats on change")
eq(chats[#chats].msg, "Mirx: group", "chat text")
eq(chats[#chats].all, false, "team chat only")
-- intent changes again within 20 s: no second chat
now = 340
UpdateRoamDesire()
now = 341
fire_oldest(table_result("retreat", 15))
eq(#chats, nchats + 1, "chat rate limited to 20 s")
-- non-first bot never chats
now = 360
bot_id = 3
UpdateRoamDesire()
now = 361
fire_oldest(table_result("group", 16))
eq(#chats, nchats + 1, "non-first bot does not chat")
-- first bot chats again after 20 s
now = 380
bot_id = 2
UpdateRoamDesire()
now = 381
fire_oldest(table_result("retreat", 17))
eq(#chats, nchats + 2, "chat after 20 s")
-- console lines start with [Mirx]
local saw_decision, saw_chat = false, false
for _, line in ipairs(logs) do
    if string.find(line, "[Mirx] decision", 1, true) then saw_decision = true end
end
assert(saw_decision, "console print [Mirx] decision missing")
assert(#logs > 5, "expected console lines for decisions/timeouts")

-- 16. Random callback timing fuzz: never raises, intent stays valid, at most one in flight
local VALID = { push_lane = true, defend = true, farm = true, group = true, retreat = true, attempt_objective = true }
local fuzz_seed = tonumber(arg[2] or "") or 12345
local fuzz_steps = tonumber(arg[3] or "") or 300
math.randomseed(fuzz_seed)
local words = { "push_lane", "defend", "farm", "group", "retreat", "attempt_objective", "bogus" }
local fuzz_now = 500
local function set_now(t) now = t; DotaTime = function() return t end end
set_now(fuzz_now)
for step = 1, fuzz_steps do
    fuzz_now = fuzz_now + math.random() * 2.5
    set_now(fuzz_now)
    local ok = pcall(function()
        UpdatePushLaneDesires()
        UpdateDefendLaneDesires()
        UpdateFarmLaneDesires()
        UpdateRoamDesire()
        UpdateRoshanDesire()
    end)
    assert(ok, "fuzz: Think/desire raised")
    assert(VALID[Mirx.Current()], "fuzz: invalid intent")
    -- randomly fire one pending callback with random status / body shape
    if #pending > 0 and math.random() < 0.45 then
        local roll = math.random(1, 6)
        local result
        if roll == 1 then result = { StatusCode = 200, Body = body_with(words[math.random(#words)], math.random(1, 400)) }
        elseif roll == 2 then result = { StatusCode = 500, Body = body_with("group", 999) }
        elseif roll == 3 then result = "{broken"
        elseif roll == 4 then result = body_with(words[math.random(#words)], math.random(1, 400))
        elseif roll == 5 then result = nil
        else result = { StatusCode = 200, Body = "" } end
        local ok2 = pcall(fire_oldest, result)
        assert(ok2, "fuzz: callback raised")
    end
end
clear_pending()
assert(#requests > 20, "fuzz: expected many requests")

-- 17. Optional stronger mode desire files (ships off): read Mirx.Current(), strong when matching.
_G._savedEnv = _G
dofile(dir .. "/modes/mode_mirx_roam.lua")
local roam_desire, roam_think = GetDesire, Think
dofile(dir .. "/modes/mode_mirx_push.lua")
local push_desire, push_think = GetDesire, Think
assert(roam_desire and roam_think and push_desire and push_think, "mode functions missing")
now = 9000
DotaTime = function() return now end
UpdateFarmLaneDesires()                       -- sends a request
now = 9001
fire_oldest(table_result("group", 10000))
eq(Mirx.Current(), "group", "intent group before roam mode test")
eq(roam_desire(), BOT_MODE_DESIRE_ABSOLUTE, "roam mode desire strong on group")
eq(push_desire(), BOT_MODE_DESIRE_NONE, "push mode desire off on group")
local nmoves = #moves
roam_think()
assert(#moves == nmoves + 1, "roam Think moved the bot")
eq(moves[#moves].who, "ally", "roam Think moves toward team member when no enemies nearby")
GetNearbyHeroes = function() return { { GetLocation = function() return { who = "enemy" } end } } end
roam_think()
eq(moves[#moves].who, "enemy", "roam Think moves toward nearby enemy hero")
GetNearbyHeroes = function() return {} end
now = 9010
UpdateFarmLaneDesires()
now = 9011
fire_oldest(table_result("push_lane", 10001))
eq(Mirx.Current(), "push_lane", "intent push_lane")
eq(push_desire(), BOT_MODE_DESIRE_ABSOLUTE, "push mode desire strong on push_lane")
eq(roam_desire(), BOT_MODE_DESIRE_NONE, "roam mode desire off on push_lane")
local nm2 = #moves
push_think()
assert(#moves == nm2 + 1, "push Think moved the bot")
eq(moves[#moves].who, "lane", "push Think moves to the middle lane front")
eq(moves[#moves].lane, LANE_MID, "push Think uses LANE_MID")
-- missing helpers never raise
local saved_la = GetLocationAlongLane
GetLocationAlongLane = nil
assert(pcall(push_think), "push Think raises without GetLocationAlongLane")
GetLocationAlongLane = saved_la
now = 9020
UpdateFarmLaneDesires()
now = 9021
fire_oldest(table_result("farm", 10002))
eq(roam_desire(), BOT_MODE_DESIRE_NONE, "roam mode off on farm")
eq(push_desire(), BOT_MODE_DESIRE_NONE, "push mode off on farm")

print = real_print
real_print("LUA BRIDGE OK: " .. #requests .. " HTTP requests, " .. #chats .. " chat lines, 2 mode files checked, fuzz seed " .. tostring(fuzz_seed) .. " x " .. tostring(fuzz_steps) .. " on " .. _VERSION)
