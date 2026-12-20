-- Offline harness for src/mirx/dota/ability_item_usage_generic.lua (group movement hook).
--   lua5.1 tests/linux/lua_ability_harness.lua src/mirx/dota
local dir = arg[1] or "src/mirx/dota"
local moves = {}
local current = "farm"
local alive = true
LANE_MID = 1
GetScriptDirectory = function() return dir end
GetBot = function()
    return {
        IsAlive = function() return alive end,
        Action_MoveToLocation = function(self, loc) moves[#moves + 1] = loc end,
    }
end
GetTeamMember = function(n) return { GetLocation = function() return { x = 10 * n, y = 20 * n } end } end
GetLocationAlongLane = function(lane, front) return { lane = lane, front = front } end
package.loaded[dir .. "/strategy_bridge"] = { Current = function() return current end }
dofile(dir .. "/ability_item_usage_generic.lua")
AbilityUsageThink()
assert(#moves == 0, "no move when intent is not group")
current = "group"
AbilityUsageThink()
assert(#moves == 1 and moves[1].x == 10 and moves[1].y == 20, "group moves toward the first team member")
ItemUsageThink()
assert(#moves == 2, "ItemUsageThink also moves during group")
GetTeamMember = function() return nil end
AbilityUsageThink()
assert(#moves == 3 and moves[3].lane == 1 and moves[3].front == 0.5, "fallback to mid lane centre")
alive = false
AbilityUsageThink()
assert(#moves == 3, "dead bot is not moved")
print("ABILITY HOOK OK")
