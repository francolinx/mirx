-- Mirx hero selection for Dota 2 bot scripts (Valve bot interface).
-- LOCAL / PRIVATE LOBBIES AND BOT MATCHES ONLY. Nothing here joins public matchmaking.
--
-- Replaces the game's bots/hero_selection.lua (dota_install.py --apply installs it). Same example
-- roster as Valve's bots_example/hero_selection.lua, with one rule added: a hero is picked only for
-- a bot slot (IsPlayerBot(playerId) is true). A human player's slot is never touched, so the player
-- picks their own hero (Morphling mid) instead of having Anti-Mage selected for them.
--
-- Function names checked against vendor/dota2bot-OpenHyperAI/bots/hero_selection.lua and
-- vendor/d2ai/src-client/bots/hero_selection.lua on 2026-12-19 (IsPlayerBot, GetSelectedHeroName,
-- SelectHero, GetTeam, TEAM_RADIANT, TEAM_DIRE). Every call is inside pcall; if IsPlayerBot is
-- missing or fails, no hero is selected for that slot (a human slot is never picked for).

local RADIANT_PICKS = {
    { 0, "npc_dota_hero_antimage" },
    { 1, "npc_dota_hero_axe" },
    { 2, "npc_dota_hero_bane" },
    { 3, "npc_dota_hero_bloodseeker" },
    { 4, "npc_dota_hero_crystal_maiden" },
}

local DIRE_PICKS = {
    { 5, "npc_dota_hero_drow_ranger" },
    { 6, "npc_dota_hero_earthshaker" },
    { 7, "npc_dota_hero_juggernaut" },
    { 8, "npc_dota_hero_mirana" },
    { 9, "npc_dota_hero_nevermore" },
}

local function safe(fn, default)
    local ok, value = pcall(fn)
    if ok and value ~= nil then return value end
    return default
end

-- rawget(_G, name) without trusting _G to exist.
local function global_get(name)
    return safe(function() return rawget(_G, name) end, nil)
end

local function console(line)
    local p = global_get("print")
    if type(p) == "function" then pcall(p, line) end
end

-- True only when the game says this slot is a bot. Missing or failing getter -> false.
local function is_bot(player_id)
    return safe(function() return IsPlayerBot(player_id) end, nil) == true
end

-- True when the slot already has a hero (picked or assigned); skip it.
local function already_picked(player_id)
    local name = safe(function() return GetSelectedHeroName(player_id) end, nil)
    return type(name) == "string" and name ~= ""
end

local function pick_for_team(picks)
    for _, pick in ipairs(picks) do
        local id, hero = pick[1], pick[2]
        if is_bot(id) and not already_picked(id) then
            safe(function() SelectHero(id, hero) end, nil)
        end
    end
end

function Think()
    local ok, err = pcall(function()
        local team = safe(function() return GetTeam() end, nil)
        local radiant = global_get("TEAM_RADIANT") or 2
        local dire = global_get("TEAM_DIRE") or 3
        if team == radiant then
            pick_for_team(RADIANT_PICKS)
        elseif team == dire then
            pick_for_team(DIRE_PICKS)
        end
    end)
    if not ok then
        console("[Mirx] hero_selection error: " .. tostring(err))
    end
end
