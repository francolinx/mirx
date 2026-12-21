-- Mirx group movement hook for Valve's bot script (local bot lobbies only).
-- Valve's bot script loads this file from the bots folder and calls AbilityUsageThink /
-- ItemUsageThink for each bot every frame, with GetBot() set to that bot. While the strategist or
-- the captain picked "group", the bot is told to walk to the first team member (or the middle of
-- the mid lane) every frame, so the team gathers even though GetBot() is nil in team_desires.lua.
-- Every call is wrapped in pcall; a missing getter never breaks the bot script.

_G._savedEnv = getfenv()
module( "ability_item_usage_generic", package.seeall )

local Mirx = require(GetScriptDirectory() .. "/strategy_bridge")

local function safe(fn, default)
	local ok, value = pcall(fn)
	if ok and value ~= nil then return value end
	return default
end

local function group_move()
	if Mirx.Current() ~= "group" then return end
	local bot = safe(function() return GetBot() end, nil)
	if bot == nil or not safe(function() return bot:IsAlive() end, true) then return end
	local ally = safe(function() return GetTeamMember( 1 ) end, nil)
	local loc = ally ~= nil and safe(function() return ally:GetLocation() end, nil) or nil
	if loc == nil then
		local lane = safe(function() return rawget(_G, "LANE_MID") end, nil) or 1
		loc = safe(function() return GetLocationAlongLane( lane, 0.5 ) end, nil)
	end
	if loc ~= nil then
		safe(function() bot:Action_MoveToLocation( loc ) end, nil)
	end
end

function AbilityUsageThink()
	group_move()
end

function ItemUsageThink()
	group_move()
end

for k,v in pairs( ability_item_usage_generic ) do	_G._savedEnv[k] = v end
