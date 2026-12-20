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
-- Tower ids as the bot script sees them (TOWER_TOP_1 .. TOWER_BOT_3).
TOWER_TOP_1, TOWER_TOP_2, TOWER_TOP_3 = 1, 2, 3
TOWER_MID_1, TOWER_MID_2, TOWER_MID_3 = 4, 5, 6
TOWER_BOT_1, TOWER_BOT_2, TOWER_BOT_3 = 7, 8, 9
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
    if tower_throws then error("forced GetTower failure", 0) end
    return { IsAlive = function() return i <= (tower_count[t] or 0) end,
             GetLocation = function() return { x = (t == 2 and -4000 or 4000) + i * 100, y = i * 200 } end }
end
GetBarracks = function(t, i)
    return { IsAlive = function() return i <= (barracks_count[t] or 0) end }
end
GetLaneFrontAmount = function(t, lane, roam) return t == 2 and (100 + lane) or 200 end
GetRoshanKillTime = function() return 0 end
GetHeroKills = function(id) return id % 4 end
GetHeroLevel = function(id) return 1 + (id % 5) end
local moves = {}
local enemy_units = {}                    -- visible enemy pid -> unit
local last_seen = {}                      -- pid -> { location = {x,y}, time_since_seen = s }
-- S-P2 team feed stubs: hero units with the bot API getters listed in OVERNIGHT_SPARK.md.
local HERO_BY_ID = { [2] = "npc_dota_hero_void_spirit", [3] = "npc_dota_hero_axe",
                     [4] = "npc_dota_hero_lina", [5] = "npc_dota_hero_sven",
                     [6] = "npc_dota_hero_morphling", [7] = "npc_dota_hero_drow_ranger",
                     [8] = "npc_dota_hero_earthshaker", [9] = "npc_dota_hero_juggernaut",
                     [10] = "npc_dota_hero_mirana", [11] = "npc_dota_hero_nevermore" }
local function make_hero_unit(pid, opts)
    opts = opts or {}
    local x = opts.x or (pid * 100)
    local y = opts.y or (pid * 50)
    local hp = opts.hp or 500
    return {
        GetPlayerID = function() return pid end,
        GetUnitName = function() return opts.name or HERO_BY_ID[pid] or "npc_dota_hero_axe" end,
        GetLocation = function()
            if opts.loc then return opts.loc() end
            return { x = x, y = y, z = 0, who = opts.who }
        end,
        GetHealth = function() return hp end,
        GetMaxHealth = function() return opts.max_hp or 900 end,
        GetLevel = function() return opts.level or 3 end,
        GetNetWorth = function() return opts.net_worth or 1500 end,
        IsAlive = function() return opts.alive ~= false end,
        GetAttackDamage = function() return opts.damage or 60 end,
        GetAttackRange = function() return opts.range or 500 end,
        GetAttackPoint = function() return opts.point or 0.3 end,
        GetSecondsPerAttack = function() return opts.spa or 1.5 end,
        GetAttackProjectileSpeed = function() return opts.proj or 1150 end,
        GetActualIncomingDamage = function(self, dmg, dtype) return opts.incoming or dmg end,
    }
end
GetTeamMember = function(n)
    return make_hero_unit(1 + n, { x = 10 * n, y = 20 * n, who = "ally", alive = (n <= 4),
                                   hp = 100 * n, max_hp = 700, level = 2, net_worth = 1200 })
end
GetLocationAlongLane = function(lane, front) return { lane = lane, front = front, who = "lane" } end
-- pid 3 is the human on Radiant: IsPlayerBot false, GetSelectedHeroName empty (unit name fallback)
IsPlayerBot = function(pid) return pid ~= 3 end
GetSelectedHeroName = function(pid) if pid == 3 then return "" end return HERO_BY_ID[pid] or "" end
GetHeroDeaths = function(pid) return pid % 3 end
GetHeroAssists = function(pid) return pid % 2 end
local creep_units_enemy = {}
local creep_units_ally = {}
local creep_list_throws = false
GetUnitList = function(kind)
    local out = {}
    if creep_list_throws and (kind == UNIT_LIST_ENEMY_CREEPS or kind == UNIT_LIST_ALLIED_CREEPS) then
        error("forced creep list failure", 0)
    end
    if kind == UNIT_LIST_ENEMY_HEROES then
        for _, u in pairs(enemy_units) do out[#out + 1] = u end
    elseif kind == UNIT_LIST_ENEMY_CREEPS then
        for _, u in ipairs(creep_units_enemy) do out[#out + 1] = u end
    elseif kind == UNIT_LIST_ALLIED_CREEPS then
        for _, u in ipairs(creep_units_ally) do out[#out + 1] = u end
    end
    return out
end
UNIT_LIST_ENEMY_HEROES = 64
UNIT_LIST_ENEMY_CREEPS = 9
UNIT_LIST_ALLIED_CREEPS = 3
DAMAGE_TYPE_PHYSICAL = 1
local function make_creep(x, y, hp, opts)
    opts = opts or {}
    return {
        GetLocation = function() return { x = x, y = y } end,
        GetHealth = function() return hp end,
        GetMaxHealth = function() return opts.max_hp or 550 end,
        GetUnitName = function() return opts.name or "npc_dota_creep_badguys_melee" end,
        GetActualIncomingDamage = function(self, dmg, dtype) return opts.incoming or dmg end,
    }
end
GetHeroLastSeenInfo = function(pid)
    local e = last_seen[pid]
    if e then
        local tss = e.time_since_seen
        if e.since ~= nil then tss = now - e.since end
        return { { location = e.location, time_since_seen = tss } }
    end
    return {}
end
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
        GetLocation = function() return { x = 10, y = 20, z = 0 } end,
        GetHealth = function() return 100 end,
        GetMaxHealth = function() return 700 end,
        GetLevel = function() return 2 end,
        GetNetWorth = function() return 1200 end,
        IsAlive = function() return true end,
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
Mirx.SetTeamFeed(false)                   -- old sections 1-17 test the intent stream only
Mirx.SetCreepFeed(false)                  -- rung 0 creep feed is tested in section 18e only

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
local moves_before_group = #moves
near(UpdateRoamDesire()[1], 1.0, "group applied after late-callback test")
eq(#moves, moves_before_group + 1, "group issues a move order toward the first team member")
near(UpdatePushLaneDesires()[1], 0.0, "group lowers push top desire")
near(UpdatePushLaneDesires()[2], 1.0, "group sends push to mid lane")
near(UpdateFarmLaneDesires()[2], 1.0, "group sends farm to mid lane")
near(UpdateDefendLaneDesires()[2], 1.0, "group sends defend to mid lane")
near(UpdateRoshanDesire(), 0.0, "group lowers roshan desire")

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
fresh_bridge.SetCreepFeed(false)          -- section 14 tests the intent clock only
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
Mirx.SetTeamFeed(true)                    -- fuzz both request streams (intent and team feed)
enemy_units = { [7] = make_hero_unit(7, { x = 100, y = 200 }), [8] = make_hero_unit(8) }
last_seen = { [9] = { location = { x = 10, y = 20 }, time_since_seen = 5 },
              [10] = { location = { x = 30, y = 40 }, time_since_seen = 12 } }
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
Mirx.SetTeamFeed(false)                   -- intent-only section
clear_pending()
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

-- 18. S-P2 team feed: once a second, own request, shape, edge cases
Mirx.SetTeamFeed(true)
team, bot_id = 2, 2
mode_remote, mode_local, send_mode = "function", "function", "ok"
clear_pending()
enemy_units = { [7] = make_hero_unit(7, { x = 700, y = -300, hp = 400, max_hp = 800 }),
                [8] = make_hero_unit(8, { x = 800, y = -200, hp = 500, max_hp = 850 }) }
last_seen = { [9] = { location = { x = -100, y = 200 }, since = 200000 - 7.5 },
              [10] = { location = { x = -200, y = 300 }, since = 200000 - 12 } }
local unit_list_calls = 0
local real_get_unit_list = GetUnitList
GetUnitList = function(kind) unit_list_calls = unit_list_calls + 1 return real_get_unit_list(kind) end
local function team_requests()
    local out = {}
    for _, r in ipairs(requests) do
        if r.url == "http://127.0.0.1:8780/team" or (r.body and string.find(r.body, '"kind":"team"', 1, true)) then
            out[#out + 1] = r
        end
    end
    return out
end
local function fire_all_team()
    local keep = {}
    for _, r in ipairs(pending) do
        if r.body and string.find(r.body, '"kind":"team"', 1, true) then
            if r.cb then r.cb({ StatusCode = 200, Body = '{"ok":true}' }) end
        else keep[#keep + 1] = r end
    end
    pending = keep
end

local n_team0 = #team_requests()
now = 200000
UpdateFarmLaneDesires()
local tr = team_requests()
eq(#tr, n_team0 + 1, "one team request sent")
local r = tr[#tr]
eq(r.url, "http://127.0.0.1:8780/team", "team url")
eq(r.headers["X-Bot-Token"], "mirx-bot", "team token header")
has(r.body, '"kind":"team"', "team body kind")
has(r.body, '"token":"mirx-bot"', "team token in body")
has(r.body, '"clock":200000', "team clock")
local _, row_count = string.gsub(r.body, '{"player_id":', "")
eq(row_count, 10, "ten rows in the team table")
has(r.body, '"player_id":2,"team":"radiant","hero":"npc_dota_hero_void_spirit","bot":true,"human":false,"alive":true,"level":3,"kills":2,"deaths":2,"assists":0,"x":10,"y":20,"health":100,"max_health":700,"net_worth":1200', "ally row with coords, health and net worth")
has(r.body, '"player_id":3,"team":"radiant","bot":false,"human":true', "human row")
has(r.body, '"player_id":3,"team":"radiant","bot":false,"human":true,"alive":true,"level":4,"kills":3,"deaths":0,"assists":1,"x":20,"y":40,"health":200,"max_health":700,"net_worth":1200,"hero":"npc_dota_hero_axe"', "human hero falls back to the unit name")
has(r.body, '"player_id":7,"team":"dire","hero":"npc_dota_hero_drow_ranger","bot":true,"human":false,"alive":true,"level":3,"kills":3,"deaths":1,"assists":1,"x":700,"y":-300,"health":400,"max_health":800,"net_worth":1500,"visible":true,"last_seen_s":null,"last_x":null,"last_y":null', "visible enemy row")
has(r.body, '"player_id":9,"team":"dire","hero":"npc_dota_hero_juggernaut","bot":true,"human":false,"alive":true,"level":5,"kills":1,"deaths":0,"assists":1,"visible":false,"last_seen_s":7.5,"last_x":-100,"last_y":200', "unseen enemy row")
has(r.body, '"player_id":11,"team":"dire","hero":"npc_dota_hero_nevermore","bot":true,"human":false,"alive":false,"level":2,"kills":3,"deaths":2,"assists":1,"visible":false,"last_seen_s":null,"last_x":null,"last_y":null', "never-seen enemy row has nulls")

-- one team request in flight; nothing else while it waits
local n_team_before = #team_requests()
now = 200000.5
UpdateFarmLaneDesires()
eq(#team_requests(), n_team_before, "one team request in flight")
-- callback fires, one second passes: next team request goes out; one GetUnitList per table
fire_all_team()
now = 200001.1
UpdateFarmLaneDesires()
eq(#team_requests(), n_team_before + 1, "team request after one second")
eq(unit_list_calls, 2, "one GetUnitList call per team table")
-- enemy 9 comes back into sight: last_seen_s still says how long it was unseen
enemy_units[9] = make_hero_unit(9, { x = -90, y = 210, hp = 300, max_hp = 700 })
fire_all_team()
now = 200002.2
UpdateFarmLaneDesires()
local r2 = team_requests()[#team_requests()]
has(r2.body, '"player_id":9,"team":"dire","hero":"npc_dota_hero_juggernaut","bot":true,"human":false,"alive":true,"level":5,"kills":1,"deaths":0,"assists":1,"x":-90,"y":210,"health":300,"max_health":700,"net_worth":1500,"visible":true,"last_seen_s":9.7,"last_x":-100,"last_y":200', "returning enemy keeps the unseen time")

-- getter missing: fields left out, never raises
local saved_team = { GetHeroDeaths, GetHeroAssists, GetHeroLastSeenInfo, GetSelectedHeroName,
                     GetUnitList, IsPlayerBot, GetTeamMember }
GetHeroDeaths, GetHeroAssists, GetHeroLastSeenInfo, GetSelectedHeroName,
    GetUnitList, IsPlayerBot, GetTeamMember = nil, nil, nil, nil, nil, nil, nil
fire_all_team()
now = 200010
assert(pcall(UpdateFarmLaneDesires), "team feed raises without optional getters")
local r3 = team_requests()[#team_requests()]
has(r3.body, '"player_id":2,"team":"radiant"', "row still sent without getters")
has(r3.body, '"visible":false', "enemy still listed without GetUnitList")
local row3 = r3.body:match('{"player_id":3,[^}]*}')
assert(row3 ~= nil, "human row present without getters")
if string.find(row3, '"deaths":', 1, true) then error("deaths should be omitted when the getter is missing") end
if string.find(row3, '"net_worth":', 1, true) then error("net_worth should be omitted without a handle") end
GetHeroDeaths, GetHeroAssists, GetHeroLastSeenInfo, GetSelectedHeroName,
    GetUnitList, IsPlayerBot, GetTeamMember =
    saved_team[1], saved_team[2], saved_team[3], saved_team[4], saved_team[5], saved_team[6], saved_team[7]

-- nil handle: ally row still present without coordinates
local saved_gtm = GetTeamMember
GetTeamMember = function() return nil end
fire_all_team()
now = 200020
assert(pcall(UpdateFarmLaneDesires), "nil ally handle never raises")
local r4 = team_requests()[#team_requests()]
has(r4.body, '"player_id":3,"team":"radiant","bot":false,"human":true,"alive":true,"level":4,"kills":3,"deaths":0,"assists":1}', "ally row with nil handle omits coords and hero")
GetTeamMember = saved_gtm

-- callback never comes: abandoned after 3 s of game clock, a new one goes out; late callback ignored
fire_all_team()
now = 200030
local n_t = #team_requests()
UpdateFarmLaneDesires()
eq(#team_requests(), n_t + 1, "team request at 200030")
local lost = pending[#pending]
now = 200032.5
UpdateFarmLaneDesires()
eq(#team_requests(), n_t + 1, "still waiting under 3 s")
now = 200033.5
UpdateFarmLaneDesires()
eq(#team_requests(), n_t + 2, "team request after the 3 s timeout")
assert(pcall(lost.cb, { StatusCode = 500, Body = "nope" }), "late team callback never raises")
eq(Mirx.Current(), "farm", "intent kept across team feed trouble")

-- neither transport exists: never raises, bots keep playing
fire_all_team()
mode_remote, mode_local = "nil", "nil"
now = 200040
local n_t2 = #team_requests()
assert(pcall(UpdateFarmLaneDesires), "no transport never raises with the team feed")
eq(#team_requests(), n_t2, "no request without a transport")
mode_remote, mode_local = "function", "function"
GetUnitList = real_get_unit_list

-- 18b. Real-game guard: a team feed error never raises out of Think, prints one [Mirx] line, and
-- the intent requests keep going whatever the feed does.
local function count_intent()
    local n = 0
    for _, r in ipairs(requests) do
        if not (r.body and string.find(r.body, '"kind":"team"', 1, true)) then n = n + 1 end
    end
    return n
end
local function count_logs(needle)
    local n = 0
    for _, line in ipairs(logs) do
        if string.find(line, needle, 1, true) then n = n + 1 end
    end
    return n
end
team, bot_id = 2, 2
mode_remote, mode_local, send_mode = "function", "function", "ok"
Mirx.SetTeamFeed(true)
clear_pending()
now = 210000
UpdateFarmLaneDesires()
fire_all({ StatusCode = 200, Body = '{"intent":"farm","seq":50000,"age_s":0.1}' })
now = 210001.5
local errs_before = count_logs("[Mirx] team feed error:")
local t_before = #team_requests()
local i_before = count_intent()
local real_ipairs = ipairs
ipairs = function() error("forced team feed failure", 0) end
assert(pcall(UpdateFarmLaneDesires), "team feed error must not escape Think")
ipairs = real_ipairs
eq(count_intent(), i_before, "intent not due inside its interval")
eq(#team_requests(), t_before, "no team request while build_team_rows throws")
eq(count_logs("[Mirx] team feed error:") , errs_before + 1, "one [Mirx] team feed error line")
local saw_text = false
for _, line in ipairs(logs) do
    if string.find(line, "forced team feed failure", 1, true) then saw_text = true end
end
assert(saw_text, "error line carries the error text")
eq(Mirx.Current(), "farm", "intent kept across a team feed error")
-- feed still broken when the next intent is due: the intent request still goes out, and the same
-- error inside 10 s does not spam the console
ipairs = function() error("forced team feed failure", 0) end
now = 210010
UpdateFarmLaneDesires()
ipairs = real_ipairs
eq(count_intent(), i_before + 1, "intent request still sent while the team feed throws")
eq(count_logs("[Mirx] team feed error:"), errs_before + 1, "same error within 10 s not repeated")
fire_all({ StatusCode = 200, Body = '{"intent":"push_lane","seq":50001,"age_s":0.1}' })
eq(Mirx.Current(), "push_lane", "intent applied while the team feed is broken")
-- after 10 s the same error prints again (rate limit, not silence forever)
ipairs = function() error("forced team feed failure", 0) end
now = 210020.5
UpdateFarmLaneDesires()
ipairs = real_ipairs
eq(count_logs("[Mirx] team feed error:"), errs_before + 2, "error printed again after 10 s")
-- feed recovers: a new team request goes out and one [Mirx] line says it is healthy again
local t_after = #team_requests()
now = 210021.5
UpdateFarmLaneDesires()
eq(#team_requests(), t_after + 1, "team feed resumes after the error clears")
eq(count_logs("[Mirx] team feed ok again"), 1, "one recovery line")
fire_all_team()
clear_pending()

-- 18c. Real game 19 Dec: GetLocation() returns a userdata Vector (type() == "userdata"), not a
-- table, so every x/y/last_x/last_y was missing; and the team table that arrived last had no
-- net_worth for the other team's rows. Both must be filled now.
local function ud_vector(x, y)
    local ud = newproxy(true)
    getmetatable(ud).__index = function(_, k)
        if k == "x" then return x elseif k == "y" then return y end
        return nil
    end
    return ud
end
team, bot_id = 2, 2
mode_remote, mode_local, send_mode = "function", "function", "ok"
Mirx.SetTeamFeed(true)
clear_pending()
enemy_units = { [7] = make_hero_unit(7, { loc = function() return ud_vector(700, -300) end,
                                          hp = 400, max_hp = 800, net_worth = 3333 }) }
last_seen = { [9] = { location = ud_vector(-100, 200), time_since_seen = 7.5 } }
local real_gtm = GetTeamMember
GetTeamMember = function(n)
    if n == 2 then return make_hero_unit(3, { loc = function() return ud_vector(11, 22) end,
                                              hp = 300, max_hp = 600, net_worth = 1800 }) end
    return real_gtm(n)
end
now = 220000
UpdateFarmLaneDesires()
local r_ud = team_requests()[#team_requests()]
has(r_ud.body, '"player_id":7,"team":"dire","hero":"npc_dota_hero_drow_ranger","bot":true,"human":false,"alive":true,"level":3,"kills":3,"deaths":1,"assists":1,"x":700,"y":-300,"health":400,"max_health":800,"net_worth":3333,"visible":true', "userdata Vector gives x/y and visible enemies carry net_worth")
has(r_ud.body, '"player_id":9,"team":"dire","hero":"npc_dota_hero_juggernaut","bot":true,"human":false,"alive":true,"level":5,"kills":1,"deaths":0,"assists":1,"visible":false,"last_seen_s":7.5,"last_x":-100,"last_y":200', "userdata Vector gives last_x/last_y")
has(r_ud.body, '"player_id":3,"team":"radiant","bot":false,"human":true,"alive":true,"level":4,"kills":3,"deaths":0,"assists":1,"x":11,"y":22,"health":300,"max_health":600,"net_worth":1800', "ally userdata Vector gives x/y/health/net_worth")
GetTeamMember = real_gtm
fire_all_team()
clear_pending()

-- 18d. Rung 2: real tower landmarks sent once with the team body; GetTower errors never break
-- the feed, and a dead or missing tower is left out.
tower_count = { [2] = 3, [3] = 1 }        -- radiant TOP_1..3 (ids 1,2,3), dire TOP_1 (id 1)
tower_throws = false
clear_pending()
now = 200100
UpdateFarmLaneDesires()
local tr2 = team_requests()
local r2 = tr2[#tr2]
has(r2.body, '"towers":[', "towers array in the team body")
has(r2.body, '{"team":"radiant","tier":"tier1","lane":"top","x":-3900,"y":200}', "radiant top tier-1 tower position")
has(r2.body, '{"team":"radiant","tier":"tier3","lane":"top","x":-3700,"y":600}', "radiant top tier-3 tower position (id 3)")
has(r2.body, '{"team":"dire","tier":"tier1","lane":"top","x":4100,"y":200}', "dire top tier-1 tower position")
local _, ntowers = string.gsub(r2.body, '{"team":"', "")
eq(ntowers, 4, "only alive towers are sent (3 radiant + 1 dire)")
has(r2.body, '"rows":[', "rows still in the body with towers")
fire_all_team()
tower_throws = true
now = 200102
UpdateFarmLaneDesires()
local tr3 = team_requests()
local r3 = tr3[#tr3]
has(r3.body, '"rows":[', "team body still sent when GetTower throws")
has(r3.body, '"towers":[', "cached towers kept when GetTower throws")
tower_throws = false

-- 18e. Rung 0: the creep feed, ten a second, creeps within 1500 of the human hero (pid 3,
-- GetTeamMember(2) at (20,40)), kill_now from the game's own armour math, 12 at most.
local function creep_requests()
    local out = {}
    for _, r in ipairs(requests) do
        if r.url == "http://127.0.0.1:8780/creeps" then out[#out + 1] = r end
    end
    return out
end
creep_units_enemy = {
    make_creep(300, 40, 40),                                  -- 280 away, dies to one 60 hit
    make_creep(600, 40, 200),                                 -- 580 away, survives one hit
    make_creep(5000, 5000, 10),                               -- far outside 1500: left out
}
creep_units_ally = { make_creep(-200, 40, 300) }
Mirx.SetCreepFeed(true)
clear_pending()
now = 200200.0
UpdateFarmLaneDesires()
local cr = creep_requests()
eq(#cr, 1, "one creep request sent")
local c1 = cr[#cr]
eq(c1.headers["X-Bot-Token"], "mirx-bot", "creep token header")
has(c1.body, '"kind":"creeps"', "creep body kind")
has(c1.body, '"clock":200200.00', "creep clock")
has(c1.body, '"hero":{"x":20,"y":40,"health":200,"max_health":700', "hero position and health")
has(c1.body, '"attack_damage":60', "hero attack damage")
has(c1.body, '"attack_range":500', "hero attack range")
has(c1.body, '"attack_point":0.3', "hero attack point")
has(c1.body, '"seconds_per_attack":1.5', "hero seconds per attack")
has(c1.body, '"projectile_speed":1150', "hero projectile speed")
has(c1.body, '{"side":"enemy","x":300,"y":40,"dist":280,"health":40,"max_health":550,"unit":"npc_dota_creep_badguys_melee","kill_now":true,"incoming":60}', "enemy creep kill_now true")
has(c1.body, '"x":600,"y":40,"dist":580,"health":200,"max_health":550', "second enemy creep")
has(c1.body, '"kill_now":false,"incoming":60', "enemy creep that survives one hit")
has(c1.body, '{"side":"ally","x":-200,"y":40,"dist":220,"health":300', "ally creep")
has(c1.body, '"dist":220', "nearest creep first")
local _, ncreep = string.gsub(c1.body, '"side":"', "")
eq(ncreep, 3, "far creep left out, three kept")
-- ten a second: 0.05 s later no new request; 0.11 s later one
now = 200200.05
UpdateFarmLaneDesires()
eq(#creep_requests(), 1, "no creep request inside 0.1 s")
-- the first reply lands; 0.12 s after the first post the next one goes out
for _, r in ipairs(pending) do
    if r.url == "http://127.0.0.1:8780/creeps" and r.cb then r.cb({ StatusCode = 200, Body = '{"ok":true}' }) end
end
pending = {}
now = 200200.12
UpdateFarmLaneDesires()
eq(#creep_requests(), 2, "next creep request after 0.1 s")
-- 12 at most: 20 creeps in reach
local many = {}
for i = 1, 20 do many[#many + 1] = make_creep(100 + i * 10, 40, 100) end
creep_units_enemy = many
for _, r in ipairs(pending) do
    if r.url == "http://127.0.0.1:8780/creeps" and r.cb then r.cb({ StatusCode = 200, Body = '{"ok":true}' }) end
end
pending = {}
now = 200200.30
UpdateFarmLaneDesires()
local cr2 = creep_requests()
local _, nmany = string.gsub(cr2[#cr2].body, '"side":"', "")
eq(nmany, 12, "at most 12 creeps in a post")
-- a throwing GetUnitList for creeps never breaks Think: intent and team streams still work
for _, r in ipairs(pending) do
    if r.url == "http://127.0.0.1:8780/creeps" and r.cb then r.cb({ StatusCode = 200, Body = '{"ok":true}' }) end
end
pending = {}
for _, r in ipairs(pending) do
    if r.url == "http://127.0.0.1:8780/creeps" and r.cb then r.cb({ StatusCode = 200, Body = '{"ok":true}' }) end
end
pending = {}
creep_list_throws = true
now = 200200.50
UpdateFarmLaneDesires()
creep_list_throws = false
local cr3 = creep_requests()
has(cr3[#cr3].body, '"creeps":[]', "a throwing creep list sends an empty creep list, never breaks Think")
eq(count_logs("[Mirx] creep feed error:"), 0, "a guarded creep getter prints no error line")
creep_units_enemy = {}
creep_units_ally = {}
for _, r in ipairs(pending) do
    if r.url == "http://127.0.0.1:8780/creeps" and r.cb then r.cb({ StatusCode = 200, Body = '{"ok":true}' }) end
end
pending = {}
Mirx.SetCreepFeed(false)

-- 19. Timing: one Think with the team feed on vs off (stub getters, callback each step)
team, bot_id = 2, 2
enemy_units = { [7] = make_hero_unit(7), [8] = make_hero_unit(8) }
last_seen = { [9] = { location = { x = 1, y = 2 }, time_since_seen = 5 } }
clear_pending()
local function bench_think(feed_on, steps)
    Mirx.SetTeamFeed(feed_on)
    clear_pending()
    local t0 = os.clock()
    local base = 50000
    for i = 1, steps do
        now = base + i * 1.01
        UpdateFarmLaneDesires()
        fire_all({ StatusCode = 200, Body = '{"intent":"farm","seq":' .. i .. ',"age_s":0.1}' })
    end
    local dt = os.clock() - t0
    Mirx.SetTeamFeed(true)
    return dt * 1000 / steps
end
local ms_on = bench_think(true, 2000)
local ms_off = bench_think(false, 2000)

print = real_print
real_print(string.format("TEAM FEED TIMING: Think feed_on=%.4f ms feed_off=%.4f ms (n=2000 each, %s)",
                         ms_on, ms_off, _VERSION))
real_print("LUA BRIDGE OK: " .. #requests .. " HTTP requests, " .. #chats .. " chat lines, 2 mode files checked, team feed checked, fuzz seed " .. tostring(fuzz_seed) .. " x " .. tostring(fuzz_steps) .. " on " .. _VERSION)
