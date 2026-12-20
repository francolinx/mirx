-- Offline harness for src/mirx/dota/hero_selection.lua.
-- Run with a Lua interpreter and the folder holding the file:
--   lua5.1 tests/linux/lua_hero_selection_harness.lua src/mirx/dota
-- Checks the one Mirx rule: a hero is picked only for bot slots; a human player's slot is left
-- alone so the player can pick their own hero. Every failure mode never raises.

local dir = arg[1] or "src/mirx/dota"
local real_print = print
local logs = {}
print = function(...)
    local parts = {}
    for i = 1, select("#", ...) do parts[#parts + 1] = tostring(select(i, ...)) end
    logs[#logs + 1] = table.concat(parts, " ")
end

TEAM_RADIANT, TEAM_DIRE = 2, 3
local team = TEAM_RADIANT
local human_ids = { [0] = true }
local picked_names = {}
local selects = {}
local bot_throws_for = nil
local select_throws = false

GetTeam = function() return team end
IsPlayerBot = function(id)
    if bot_throws_for ~= nil and id == bot_throws_for then error("IsPlayerBot failed") end
    return not human_ids[id]
end
GetSelectedHeroName = function(id) return picked_names[id] or "" end
SelectHero = function(id, hero)
    if select_throws then error("SelectHero failed") end
    selects[#selects + 1] = { id = id, hero = hero }
end

dofile(dir .. "/hero_selection.lua")

local function eq(a, b, what)
    if a ~= b then error(string.format("%s: got %s, want %s", what, tostring(a), tostring(b))) end
end
local function has_select(id, hero, what)
    for _, s in ipairs(selects) do
        if s.id == id and s.hero == hero then return end
    end
    error(string.format("%s: no SelectHero(%s, %s)", what, tostring(id), tostring(hero)))
end
local function no_select_for(id, what)
    for _, s in ipairs(selects) do
        if s.id == id then error(string.format("%s: SelectHero called for %s (%s)", what, tostring(id), tostring(s.hero))) end
    end
end

-- 1. Radiant: human in slot 0 (Morphling mid) is never picked for; bots 1-4 are.
selects = {}
team = TEAM_RADIANT
Think()
eq(#selects, 4, "radiant: four bot slots picked")
no_select_for(0, "radiant human slot")
has_select(1, "npc_dota_hero_axe", "radiant slot 1")
has_select(2, "npc_dota_hero_bane", "radiant slot 2")
has_select(3, "npc_dota_hero_bloodseeker", "radiant slot 3")
has_select(4, "npc_dota_hero_crystal_maiden", "radiant slot 4")

-- 2. Dire: human in slot 5 (the opponent's human, if any) is never picked for; bots 6-9 are.
selects = {}
human_ids = { [5] = true }
team = TEAM_DIRE
Think()
eq(#selects, 4, "dire: four bot slots picked")
no_select_for(5, "dire human slot")
has_select(6, "npc_dota_hero_earthshaker", "dire slot 6")
has_select(7, "npc_dota_hero_juggernaut", "dire slot 7")
has_select(8, "npc_dota_hero_mirana", "dire slot 8")
has_select(9, "npc_dota_hero_nevermore", "dire slot 9")

-- 3. A slot that already has a hero is skipped (no repeat SelectHero).
selects = {}
human_ids = { [0] = true }
team = TEAM_RADIANT
picked_names = { [1] = "npc_dota_hero_axe" }
Think()
eq(#selects, 3, "already-picked slot skipped")
has_select(2, "npc_dota_hero_bane", "slot 2 still picked")
picked_names = {}

-- 4. IsPlayerBot missing: nobody is picked (never guesses a human slot is a bot), never raises.
selects = {}
local saved_is_bot = IsPlayerBot
IsPlayerBot = nil
assert(pcall(Think), "missing IsPlayerBot raised")
eq(#selects, 0, "no picks without IsPlayerBot")
IsPlayerBot = saved_is_bot

-- 5. IsPlayerBot throws for one slot: that slot is skipped, the others still picked.
selects = {}
bot_throws_for = 2
assert(pcall(Think), "throwing IsPlayerBot raised")
eq(#selects, 3, "other bot slots still picked")
no_select_for(2, "slot whose IsPlayerBot threw")
bot_throws_for = nil

-- 6. SelectHero throws: never raises.
selects = {}
select_throws = true
assert(pcall(Think), "throwing SelectHero raised")
select_throws = false

-- 7. GetTeam missing or unknown: nothing picked, never raises.
selects = {}
local saved_team = GetTeam
GetTeam = nil
assert(pcall(Think), "missing GetTeam raised")
eq(#selects, 0, "no picks without GetTeam")
GetTeam = saved_team

-- 8. An unexpected error inside Think is caught, printed as one [Mirx] line, never raised.
selects = {}
local saved_ipairs = ipairs
ipairs = function() error("forced failure") end
assert(pcall(Think), "forced failure escaped Think")
ipairs = saved_ipairs
local saw_error = false
for _, line in ipairs(logs) do
    if string.find(line, "[Mirx] hero_selection error:", 1, true) then saw_error = true end
end
assert(saw_error, "expected [Mirx] hero_selection error console line")

print = real_print
real_print("HERO SELECTION OK: human slots never picked, bots picked, errors caught, " .. _VERSION)
