-- Mirx team desires for Valve's bot interface (drop-in replacement for bots_example/team_desires.lua).
-- LOCAL / PRIVATE LOBBIES AND BOT MATCHES ONLY.
--
-- Install beside strategy_bridge.lua in the game's custom bot folder (see docs/SETUP_DOTA.md).
-- The desire functions keep the shapes of Valve's example file (three lane numbers for
-- push/defend/farm, {desire, player} for roam, one number for Roshan) and raise the one the
-- Mirx strategist picked. "retreat" lowers push/roam/Roshan so the bot script's own retreat logic
-- (low health) takes over; Valve's example desires have no retreat hook of their own.
--
-- NOT run inside the game (Mirx never starts Dota 2); shapes follow the installed
-- game/dota/scripts/vscripts/bots_example/team_desires.lua of 2026-12-18.

local Mirx = require(GetScriptDirectory() .. "/strategy_bridge")

local function safe(fn, default)
	local ok, value = pcall(fn)
	if ok and value ~= nil then return value end
	return default
end

-- "group": every bot prefers the mid lane (the game's LANE_MID constant, else 1) and also walks
-- toward the first team member, so the team gathers in mid instead of staying split across the lanes.
local function group_move()
	local bot = safe(function() return GetBot() end, nil)
	local ally = safe(function() return GetTeamMember( 1 ) end, nil)
	local loc = ally ~= nil and safe(function() return ally:GetLocation() end, nil) or nil
	if loc == nil then
		local lane = safe(function() return rawget(_G, "LANE_MID") end, nil) or 1   -- fallback: lane 1
		loc = safe(function() return GetLocationAlongLane( lane, 0.5 ) end, nil)
	end
	local moved = false
	if bot ~= nil and loc ~= nil then
		moved = safe(function() bot:Action_MoveToLocation( loc ) end, false) ~= false
	end
	safe(function() Mirx.Diag("grp_bot", bot ~= nil and 1 or 0) end, nil)
	safe(function() Mirx.Diag("grp_ally", ally ~= nil and 1 or 0) end, nil)
	safe(function() Mirx.Diag("grp_loc", loc ~= nil and 1 or 0) end, nil)
	safe(function() Mirx.Diag("grp_moved", moved and 1 or 0) end, nil)
end

----------------------------------------------------------------------------------------------------

function UpdatePushLaneDesires()
	Mirx.Note("push")
	local intent = Mirx.Think()
	if intent == "group" then return { 0.0, 1.0, 0.0 } end
	if intent == "push_lane" then return { 1.0, 1.0, 1.0 } end
	if intent == "retreat" then return { 0.0, 0.0, 0.0 } end
	return { 0.0, 0.5, 1.0 }
end

----------------------------------------------------------------------------------------------------

function UpdateDefendLaneDesires()
	Mirx.Note("defend")
	local intent = Mirx.Think()
	if intent == "group" then return { 0.0, 1.0, 0.0 } end
	if intent == "defend" then return { 1.0, 1.0, 1.0 } end
	return { 0.1, 0.2, 0.3 }
end

----------------------------------------------------------------------------------------------------

function UpdateFarmLaneDesires()
	Mirx.Note("farm")
	local intent = Mirx.Think()
	if intent == "group" then return { 0.0, 1.0, 0.0 } end
	if intent == "farm" then return { 1.0, 1.0, 1.0 } end
	if intent == "retreat" then return { 0.8, 0.8, 0.8 } end
	return { 0.5, 0.6, 0.7 }
end

----------------------------------------------------------------------------------------------------

function UpdateRoamDesire()
	Mirx.Note("roam")
	local intent = Mirx.Think()
	if intent == "group" then
		group_move()
		return { 1.0, GetTeamMember( 1 ) }
	end
	if intent == "retreat" then return { 0.0, GetTeamMember( 1 ) } end
	return { 0.5, GetTeamMember( 1 ) }
end

----------------------------------------------------------------------------------------------------

function UpdateRoshanDesire()
	Mirx.Note("roshan")
	local intent = Mirx.Think()
	if intent == "attempt_objective" then return 1.0 end
	if intent == "retreat" or intent == "group" then return 0.0 end
	return 0.8
end
