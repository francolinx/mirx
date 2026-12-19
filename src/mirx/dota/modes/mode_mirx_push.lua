-- Mirx stronger push desire (optional, ships OFF). Valve bot interface, local bot lobbies only.
-- Same shape as bots_example/mode_defend_ally_generic.lua (module(), OnStart, OnEnd, Think,
-- GetDesire). GetDesire reads Mirx.Current(); on "push_lane" it asks for
-- BOT_MODE_DESIRE_ABSOLUTE so the bots push the middle lane front harder than team_desires.lua.
-- Install only with `dota_install.py --apply --stronger-desires` (off by default); --undo removes it.
-- Verified names on 2026-12-19: GetLocationAlongLane, GetLaneFrontAmount, LANE_MID,
-- Action_MoveToLocation, BOT_MODE_DESIRE_ABSOLUTE, BOT_MODE_DESIRE_NONE. Never run in game.

_G._savedEnv = _savedEnv or _G
module( "mode_mirx_push", package.seeall )

local Mirx = require(GetScriptDirectory() .. "/strategy_bridge")

local function safe(fn, default)
	local ok, value = pcall(fn)
	if ok and value ~= nil then return value end
	return default
end

function OnStart()
end

function OnEnd()
end

function GetDesire()
	if Mirx.Current() == "push_lane" then
		return BOT_MODE_DESIRE_ABSOLUTE
	end
	return BOT_MODE_DESIRE_NONE
end

function Think()
	if Mirx.Current() ~= "push_lane" then return end
	local bot = safe(function() return GetBot() end, nil)
	if bot == nil then return end
	local team = safe(function() return bot:GetTeam() end, nil) or safe(function() return GetTeam() end, nil)
	local lane = rawget(_G, "LANE_MID") or 1
	local front = safe(function() return GetLaneFrontAmount( team, lane, false ) end, nil)
	if front == nil then return end
	local loc = safe(function() return GetLocationAlongLane( lane, front ) end, nil)
	if loc ~= nil then
		safe(function() bot:Action_MoveToLocation( loc ) end, nil)
	end
end

for k,v in pairs( mode_mirx_push ) do _G._savedEnv[k] = v end
