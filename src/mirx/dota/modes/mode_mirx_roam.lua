-- Mirx stronger roam desire (optional, ships OFF). Valve bot interface, local bot lobbies only.
-- A custom mode in the shape of the installed bots_example/mode_defend_ally_generic.lua:
-- module(), OnStart, OnEnd, Think, GetDesire, copied into _savedEnv at the end.
-- GetDesire reads Mirx.Current(); when the strategist or the captain picked "group" this mode
-- asks for BOT_MODE_DESIRE_ABSOLUTE, much stronger than team_desires.lua's roam desire.
-- Install only with `dota_install.py --apply --stronger-desires` (off by default); --undo removes it.
-- Function names verified against vendor/dota2bot-OpenHyperAI and Dota-OpenHyperAI-Agent bots
-- on 2026-12-19 (Action_MoveToLocation, GetNearbyHeroes, GetLocation, BOT_MODE_DESIRE_ABSOLUTE,
-- BOT_MODE_DESIRE_NONE). Never run inside the game; harness-tested only.

_G._savedEnv = _savedEnv or _G
module( "mode_mirx_roam", package.seeall )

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
	if Mirx.Current() == "group" then
		return BOT_MODE_DESIRE_ABSOLUTE
	end
	return BOT_MODE_DESIRE_NONE
end

function Think()
	if Mirx.Current() ~= "group" then return end
	local bot = safe(function() return GetBot() end, nil)
	if bot == nil then return end
	local target = nil
	local enemies = safe(function() return bot:GetNearbyHeroes( 1600, true, BOT_MODE_NONE ) end, nil)
	if type(enemies) == "table" and #enemies > 0 then
		target = safe(function() return enemies[1]:GetLocation() end, nil)
	end
	if target == nil then
		local ally = safe(function() return GetTeamMember( 1 ) end, nil)
		if ally ~= nil then target = safe(function() return ally:GetLocation() end, nil) end
	end
	if target ~= nil then
		safe(function() bot:Action_MoveToLocation( target ) end, nil)
	end
end

for k,v in pairs( mode_mirx_roam ) do _G._savedEnv[k] = v end
