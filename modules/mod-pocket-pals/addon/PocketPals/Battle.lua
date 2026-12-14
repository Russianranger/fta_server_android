local ADDON_NAME, ns = ...

-- Practice mode deliberately lives only in memory. The server owns every persistent
-- pet, level, win, capture, and currency value when PBAT1 is available.
local Local = {
    profile = {
        active = nil,
        wins = 0,
        losses = 0,
        captures = 0,
        seals = 5,
        rank = 1,
        owned = {},
        team = {},
        practice = true,
    },
    battle = nil,
    battleCounter = 0,
}
ns.LocalBattle = Local

local TYPE_MODIFIERS = {
    fire = { nature = 1.25, earth = 0.85, water = 0.85 },
    water = { fire = 1.25, earth = 1.20, nature = 0.85, storm = 0.85 },
    nature = { water = 1.25, earth = 1.15, fire = 0.85 },
    earth = { storm = 1.25, fire = 1.15, water = 0.85, nature = 0.85 },
    storm = { water = 1.20, fire = 1.10, earth = 0.85 },
}

local function CopyStatuses(source)
    source = source or {}
    return {
        major = string.lower(tostring(source.major or "none")),
        majorTurns = tonumber(source.majorTurns) or 0,
        stun = tonumber(source.stun) or 0,
        shield = tonumber(source.shield) or 0,
        buff = tonumber(source.buff) or 0,
        slow = tonumber(source.slow) or 0,
        accuracyDown = tonumber(source.accuracyDown) or 0,
        attackDown = tonumber(source.attackDown) or 0,
        haste = tonumber(source.haste) or 0,
        thorns = tonumber(source.thorns) or 0,
        emberWard = tonumber(source.emberWard) or 0,
        overclock = tonumber(source.overclock) or 0,
        protected = tonumber(source.protected) or 0,
        evading = tonumber(source.evading) or 0,
    }
end

local function MovesForLevel(species, level)
    local eligible = {}
    for _, row in ipairs(species.learnset or {}) do
        if (tonumber(row[1]) or 1) <= level and ns.GetMove(row[2]) then
            eligible[#eligible + 1] = row[2]
        end
    end
    if #eligible == 0 then
        for _, moveId in ipairs(species.moves or {}) do eligible[#eligible + 1] = moveId end
    end
    while #eligible > 4 do table.remove(eligible, 1) end
    return eligible
end

local function CopyMoves(source, fallback)
    local result = {}
    local selected = source and #source > 0 and source or fallback
    for slot = 1, 4 do
        local moveId = selected and selected[slot]
        if moveId and ns.GetMove(moveId) then result[#result + 1] = moveId end
    end
    return result
end

local function BuildCombatant(speciesId, owner, level, record)
    local displaySpeciesId = ns.GetDisplaySpeciesId and ns.GetDisplaySpeciesId(speciesId, record) or speciesId
    local species = ns.GetCreature(displaySpeciesId)
    if not species then
        return nil
    end
    level = math.max(1, math.min(80, tonumber(level) or 1))
    local growth = level - 1
    local stats = species.baseStats
    local maximum = stats.maxHP + (growth * 6)
    local unit = {
        owner = owner,
        id = displaySpeciesId,
        baseId = speciesId,
        name = species.name,
        type = species.type,
        level = level,
        hp = maximum,
        maxHP = maximum,
        mp = 40 + (growth * 4),
        maxMP = 40 + (growth * 4),
        attack = stats.attack + (growth * 2),
        defense = stats.defense + (growth * 2),
        speed = stats.speed + growth,
        moves = CopyMoves(record and record.moves, MovesForLevel(species, level)),
        passive = species.passive,
        passiveProfile = species.passive and species.passive.profile or {},
        firstDamageGuard = displaySpeciesId == "bubbletoad" or (species.passive and species.passive.profile and species.passive.profile.firstDamageGuard == true),
        round = 1,
        statuses = CopyStatuses(),
    }
    local profile = unit.passiveProfile
    if (profile.defenseBonus or 0) > 0 then
        unit.defense = math.max(1, math.floor(unit.defense * (100 + profile.defenseBonus) / 100 + 0.5))
    end
    return unit
end

local KALIMDOR_ZONE_SPECIES = {
    ["Ashenvale"] = "wispseed",
    ["Azshara"] = "runescale",
    ["Azuremyst Isle"] = "crystalhorn",
    ["Bloodmyst Isle"] = "bloodspore",
    ["Darkshore"] = "gloomcub",
    ["Desolace"] = "kodocalf",
    ["Durotar"] = "scorpidling",
    ["Dustwallow Marsh"] = "mirecroaker",
    ["Felwood"] = "taintseed",
    ["Feralas"] = "faedart",
    ["Moonglade"] = "moonkinling",
    ["Mulgore"] = "plainstrider",
    ["Silithus"] = "qirajilarva",
    ["Stonetalon Mountains"] = "wyvernpup",
    ["Tanaris"] = "sandkit",
    ["Teldrassil"] = "owlet",
    ["The Barrens"] = "zhevrafoal",
    ["Thousand Needles"] = "windserpent",
    ["Un'Goro Crater"] = "ravasaur",
    ["Winterspring"] = "frostsabercub",
    ["Darnassus"] = "templekit",
    ["Orgrimmar"] = "redwolfpup",
    ["Thunder Bluff"] = "spiritcalf",
    ["The Exodar"] = "elekkcalf",
}

local EASTERN_KINGDOMS_ZONE_SPECIES = {
    ["Alterac Mountains"] = "snowhare",
    ["Arathi Highlands"] = "highlandram",
    ["Badlands"] = "rockvulture",
    ["Blasted Lands"] = "rifthound",
    ["Burning Steppes"] = "flamebeetle",
    ["Deadwind Pass"] = "manorbat",
    ["Dun Morogh"] = "snowcub",
    ["Duskwood"] = "nightspider",
    ["Eastern Plaguelands"] = "plaguehound",
    ["Elwynn Forest"] = "fawn",
    ["Eversong Woods"] = "lynxcub",
    ["Ghostlands"] = "ghostclaw",
    ["Hillsbrad Foothills"] = "farmfox",
    ["Isle of Quel'Danas"] = "sunmote",
    ["Loch Modan"] = "lochling",
    ["Redridge Mountains"] = "emberwhelp",
    ["Searing Gorge"] = "slagling",
    ["Silverpine Forest"] = "moonbat",
    ["Stranglethorn Vale"] = "panthercub",
    ["Swamp of Sorrows"] = "bogling",
    ["The Hinterlands"] = "gryphlet",
    ["Tirisfal Glades"] = "graveworm",
    ["Western Plaguelands"] = "cauldronrat",
    ["Westfall"] = "harvestling",
    ["Wetlands"] = "mirecrab",
    ["Stormwind City"] = "lioncub",
    ["Ironforge"] = "forgegoat",
    ["Undercity"] = "sewerrat",
    ["Silvermoon City"] = "sunhawklet",
}

local OUTLAND_ZONE_SPECIES = {
    ["Hellfire Peninsula"] = "rifthound", ["Zangarmarsh"] = "mirecroaker",
    ["Terokkar Forest"] = "gryphlet", ["Nagrand"] = "plainstrider",
    ["Blade's Edge Mountains"] = "wyvernpup", ["Netherstorm"] = "runescale",
    ["Shadowmoon Valley"] = "ghostclaw", ["Shattrath City"] = "sunmote",
}

local NORTHREND_ZONE_SPECIES = {
    ["Borean Tundra"] = "snowhare", ["Crystalsong Forest"] = "faedart",
    ["Dragonblight"] = "emberwhelp", ["Grizzly Hills"] = "snowcub",
    ["Howling Fjord"] = "highlandram", ["Icecrown"] = "graveworm",
    ["Sholazar Basin"] = "ravasaur", ["The Storm Peaks"] = "frostsabercub",
    ["The Frozen Sea"] = "lochling", ["Wintergrasp"] = "slagling",
    ["Zul'Drak"] = "plaguehound", ["Hrothgar's Landing"] = "frostsabercub",
    ["Dalaran"] = "sunmote",
}

local ZONE_VARIANTS = {
    ["Burning Steppes"] = { { "lavapup", 120 }, { "cinderwhelp", 2 } },
    ["Searing Gorge"] = { { "lavapup", 120 }, { "cinderwhelp", 2 } },
    ["Hellfire Peninsula"] = { { "lavapup", 120 }, { "cinderimp", 25 }, { "felboarlet", 2 } },
    ["Wetlands"] = { { "brookfin", 120 } },
    ["Zangarmarsh"] = { { "brookfin", 120 }, { "bubbletoad", 25 }, { "sporebud", 2 } },
    ["Borean Tundra"] = { { "brookfin", 120 }, { "rimefin", 25 } },
    ["Ashenvale"] = { { "mossbite", 120 } },
    ["Feralas"] = { { "mossbite", 120 } },
    ["Grizzly Hills"] = { { "mossbite", 120 } },
    ["Badlands"] = { { "pebblit", 120 } },
    ["Loch Modan"] = { { "pebblit", 120 } },
    ["The Storm Peaks"] = { { "pebblit", 120 }, { "voltuff", 120 } },
    ["Thousand Needles"] = { { "voltuff", 120 } },
    ["Netherstorm"] = { { "voltuff", 120 }, { "gearmite", 25 }, { "manawyrm", 25 }, { "netherkit", 2 } },
    ["Eversong Woods"] = { { "ashkit", 25 }, { "manawyrm", 25 } },
    ["Ghostlands"] = { { "ashkit", 25 } },
    ["Durotar"] = { { "cinderimp", 25 } },
    ["Winterspring"] = { { "rimefin", 25 } },
    ["Swamp of Sorrows"] = { { "bubbletoad", 25 } },
    ["Un'Goro Crater"] = { { "venomling", 25 } },
    ["Silithus"] = { { "venomling", 25 }, { "sandscarab", 25 } },
    ["Moonglade"] = { { "dreamoth", 25 }, { "mooncub", 2 } },
    ["Teldrassil"] = { { "dreamoth", 25 } },
    ["Tanaris"] = { { "sandscarab", 25 } },
    ["Ironforge"] = { { "gearmite", 25 } },
    ["Nagrand"] = { { "cloudray", 25 } },
    ["Blade's Edge Mountains"] = { { "cloudray", 25 } },
    ["Darnassus"] = { { "mooncub", 2 } },
    ["Eastern Plaguelands"] = { { "plaguegrub", 2 } },
    ["Western Plaguelands"] = { { "plaguegrub", 2 } },
    ["The Frozen Sea"] = { { "tidecrawler", 2 } },
    ["Dragonblight"] = { { "frostbroodling", 2 } },
    ["Crystalsong Forest"] = { { "runecub", 2 } },
    ["Icecrown"] = { { "geistling", 2 } },
}

local function RandomEnemy(excludeId)
    local zoneName = (GetRealZoneText and GetRealZoneText()) or (GetZoneText and GetZoneText()) or ""
    local zoneSpecies = KALIMDOR_ZONE_SPECIES[zoneName] or EASTERN_KINGDOMS_ZONE_SPECIES[zoneName] or
        OUTLAND_ZONE_SPECIES[zoneName] or NORTHREND_ZONE_SPECIES[zoneName]
    if zoneSpecies and ns.GetCreature(zoneSpecies) then
        local variants = ZONE_VARIANTS[zoneName] or {}
        local total = 1000
        for _, row in ipairs(variants) do total = total + row[2] end
        local roll = math.random(1, total)
        if roll <= 1000 then return zoneSpecies end
        roll = roll - 1000
        for _, row in ipairs(variants) do
            if roll <= row[2] then return row[1] end
            roll = roll - row[2]
        end
        return zoneSpecies
    end
    local candidates = {}
    for _, speciesId in ipairs(ns.GetCreatureIds()) do
        if speciesId ~= excludeId then
            candidates[#candidates + 1] = speciesId
        end
    end
    return candidates[math.random(1, #candidates)]
end

local function RandomWildLevel(activeLevel)
    local minimum, maximum = ns.GetWildLevelRange and ns.GetWildLevelRange()
    if minimum and maximum then
        minimum = math.max(1, math.min(80, math.floor(minimum)))
        maximum = math.max(minimum, math.min(80, math.floor(maximum)))
        return math.random(minimum, maximum)
    end
    return math.max(1, math.min(80, activeLevel + math.random(-1, 1)))
end

local function EffectiveSpeed(unit)
    local speed = unit.speed
    if unit.statuses.slow > 0 then
        speed = math.max(1, speed - 4)
    end
    if unit.statuses.haste > 0 then speed = math.floor(speed * 1.25 + 0.5) end
    if unit.id == "ashkit" and unit.round == 1 then speed = math.floor(speed * 1.20 + 0.5) end
    if unit.id == "pyrelion" then speed = math.floor(speed * 1.15 + 0.5) end
    if unit.id == "tempestray" then speed = math.floor(speed * 1.10 + 0.5) end
    if unit.id == "emberfang" then speed = math.floor(speed * 1.15 + 0.5) end
    local profile = unit.passiveProfile or {}
    if (profile.speedBonus or 0) > 0 then speed = math.floor(speed * (100 + profile.speedBonus) / 100 + 0.5) end
    if unit.round == 1 and (profile.firstRoundSpeedBonus or 0) > 0 then
        speed = math.floor(speed * (100 + profile.firstRoundSpeedBonus) / 100 + 0.5)
    end
    if unit.statuses.major == "paralysis" then speed = math.max(1, math.floor(speed * 0.5)) end
    return speed
end

local function TypeModifier(moveType, targetType)
    local row = TYPE_MODIFIERS[moveType]
    return row and row[targetType] or 1
end

local function NextSequence(battle)
    battle.sequence = (battle.sequence or 0) + 1
    return battle.sequence
end

local function Queue(event)
    if ns.Controller and ns.Controller.QueueBattleEvent then
        ns.Controller:QueueBattleEvent(event)
    end
end

local function Log(text)
    if ns.UI and ns.UI.AddBattleLog then
        ns.UI:AddBattleLog(text, Local.battle and Local.battle.id)
    elseif ns.UI and ns.UI.AddLog then
        ns.UI:AddLog(text)
    end
end

local function CheckWinner(battle)
    if battle.player then battle.player.fainted = battle.player.hp <= 0 end
    if battle.enemy then battle.enemy.fainted = battle.enemy.hp <= 0 end
    local hasReserve = false
    for slot, member in ipairs((battle.teams and battle.teams.P) or {}) do
        if slot ~= battle.activeSlot and member.hp > 0 then hasReserve = true break end
    end
    if battle.player.hp <= 0 and battle.enemy.hp <= 0 and not hasReserve then
        return "DRAW"
    elseif battle.enemy.hp <= 0 then
        return "WIN"
    elseif battle.player.hp <= 0 and not hasReserve then
        return "LOSS"
    elseif battle.player.hp <= 0 then
        battle.forcedSwap = true
        battle.locked = false
    end
    return nil
end

local function Finish(result)
    local battle = Local.battle
    if not battle or battle.over or battle.pendingEnd then
        return
    end
    battle.pendingEnd = true
    battle.locked = true
    battle.result = result

    if result == "WIN" then
        Local.profile.wins = Local.profile.wins + 1
    elseif result == "LOSS" then
        Local.profile.losses = Local.profile.losses + 1
    end

    Queue({
        kind = "END",
        battleId = battle.id,
        revision = battle.revision,
        sequence = NextSequence(battle),
        result = result,
        practice = true,
    })

    if ns.Controller and ns.Controller.OnLocalBattleEnded then
        ns.Controller:OnLocalBattleEnded(result)
    end
end


local function ManaCost(move, unitOrLevel)
    local level = type(unitOrLevel) == "table" and unitOrLevel.level or unitOrLevel
    if ns.GetMoveManaCost then return ns.GetMoveManaCost(move, level) end
    return math.max(0, tonumber(move and move.manaCost) or 0)
end

local function HasAffordableMove(unit)
    if not unit or not unit.moves then return false end
    for _, moveId in ipairs(unit.moves) do
        local move = ns.GetMove(moveId)
        if move and (tonumber(unit.mp) or 0) >= ManaCost(move, unit) then
            return true
        end
    end
    return false
end

local function SelectAIMove(unit)
    if not unit or not unit.moves then return "flail" end
    local candidates = {}
    if unit.hp * 3 <= unit.maxHP then
        for _, moveId in ipairs(unit.moves) do
            local move = ns.GetMove(moveId)
            if move and (move.effect == "heal" or move.effect == "heal_sleep" or move.effect == "heal_self_slow") and
                unit.mp >= ManaCost(move, unit) then
                return moveId
            end
        end
    end
    for _, moveId in ipairs(unit.moves) do
        local move = ns.GetMove(moveId)
        if move and unit.mp >= ManaCost(move, unit) and move.power and move.power > 0 then
            candidates[#candidates + 1] = moveId
        end
    end
    if #candidates > 0 then
        return candidates[math.random(1, #candidates)]
    end
    for _, moveId in ipairs(unit.moves) do
        local move = ns.GetMove(moveId)
        if move and unit.mp >= ManaCost(move, unit) then
            return moveId
        end
    end
    return "flail"
end

local function ClearMajor(unit)
    unit.statuses.major = "none"
    unit.statuses.majorTurns = 0
end

local function IsMajorImmune(unit, status)
    local profile = unit.passiveProfile or {}
    if profile.immunity == status then return true end
    if status == "burn" and unit.type == "fire" and unit.id ~= "cinderimp" then return true end
    if status == "paralysis" and (unit.type == "storm" or unit.id == "rimefin") then return true end
    if (status == "paralysis" or status == "freeze") and unit.id == "glacifin" then return true end
    if status == "poison" and (unit.id == "venomling" or unit.id == "thornmantis" or unit.id == "briarhowl") then return true end
    if status == "sleep" and (unit.id == "dreamoth" or unit.id == "lunamora") then return true end
    return false
end

local function ApplyMajorStatus(unit, status, turns)
    status = string.lower(tostring(status or "none"))
    local profile = unit.passiveProfile or {}
    if status == "none" or unit.hp <= 0 or unit.statuses.major ~= "none" or IsMajorImmune(unit, status) or
        ((profile.statusResistance or 0) > 0 and math.random(1, 100) <= profile.statusResistance) then
        return false
    end
    local duration = tonumber(turns) or 0
    if status == "sleep" or status == "freeze" then
        if duration <= 0 then duration = math.random(1, 3) end
        local reduction = (unit.id == "gearmite" or unit.id == "chronoclaw") and 1 or 0
        reduction = reduction + (profile.negativeDurationReduction or 0)
        if reduction > 0 then duration = math.max(1, duration - reduction) end
        duration = math.max(1, math.min(3, duration))
    else
        duration = 0
    end
    unit.statuses.major = status
    unit.statuses.majorTurns = duration
    return true
end

local function FillEventState(event, actor, target)
    event.actorHP = actor.hp
    event.targetHP = target.hp
    event.actorMP = actor.mp
    event.targetMP = target.mp
end

local function LoseActionForStatus(actor, event)
    if actor.statuses.stun > 0 then
        actor.statuses.stun = actor.statuses.stun - 1
        event.effect = "stunned"
        return true, actor.name .. " is stunned and cannot move!"
    end
    if actor.statuses.major == "sleep" then
        actor.statuses.majorTurns = math.max(0, actor.statuses.majorTurns - 1)
        if actor.statuses.majorTurns == 0 then ClearMajor(actor) end
        event.effect = "sleep"
        return true, actor.name .. " is asleep."
    end
    if actor.statuses.major == "freeze" then
        local turns = math.max(1, tonumber(actor.statuses.majorTurns) or 0)
        local thawed = math.random(1, 100) <= 20
        if not thawed then
            turns = turns - 1
            actor.statuses.majorTurns = turns
            thawed = turns == 0
        end
        if thawed then
            ClearMajor(actor)
            Log(actor.name .. " thaws out!")
        else
            event.effect = "freeze"
            return true, actor.name .. " is frozen solid!"
        end
    end
    if actor.statuses.major == "paralysis" and math.random(1, 100) <= 25 then
        event.effect = "paralysis"
        return true, actor.name .. " is fully paralyzed!"
    end
    return false
end

local function BestAdaptiveType(targetType)
    local bestType, bestModifier = "storm", 0
    for _, typeName in ipairs({ "fire", "water", "nature", "earth", "storm" }) do
        local modifier = TypeModifier(typeName, targetType)
        if modifier > bestModifier then bestType, bestModifier = typeName, modifier end
    end
    return bestType, bestModifier
end

local function ExecuteMove(battle, actorKey, targetKey, moveId)
    local actor = battle[actorKey]
    local target = battle[targetKey]
    local delayed = actor and actor.pendingMove
    if delayed then
        moveId = delayed
    end
    local move = ns.GetMove(moveId)
    if not actor or not target or actor.hp <= 0 then
        return
    end

    local forcedFlail = not delayed and (moveId == "flail" or not HasAffordableMove(actor))
    if forcedFlail then move = ns.GetMove("flail") end
    if not move then return end

    local event = {
        kind = "MOVE",
        battleId = battle.id,
        revision = battle.revision,
        sequence = NextSequence(battle),
        actor = actorKey == "player" and "P" or "E",
        move = move.id,
        hit = true,
        damage = 0,
        heal = 0,
        effect = "none",
        turns = 0,
        manaCost = forcedFlail and 0 or ManaCost(move, actor),
        recoil = 0,
    }

    if actor.statuses.major == "freeze" and move.type == "fire" then
        ClearMajor(actor)
        Log(actor.name .. " thaws itself with fire!")
    end

    local blocked, blockedText = LoseActionForStatus(actor, event)
    if blocked then
        if delayed then
            -- End-of-round decay consumes one turn. Refresh to two so a delayed
            -- release blocked by sleep, freeze, paralysis, or stun retains its
            -- defensive phase through the following round, like the server.
            if move.effect == "two_turn_protect" then
                actor.statuses.protected = math.max(actor.statuses.protected, 2)
            elseif move.effect == "two_turn_evade" then
                actor.statuses.evading = math.max(actor.statuses.evading, 2)
            end
        end
        event.hit = false
        FillEventState(event, actor, target)
        Log(blockedText)
        Queue(event)
        return
    end

    if delayed then
        actor.pendingMove = nil
        if move.effect == "two_turn_protect" then
            actor.statuses.protected = 0
        elseif move.effect == "two_turn_evade" then
            actor.statuses.evading = 0
        end
    end

    if not forcedFlail and not delayed then
        if actor.mp < event.manaCost then
            return
        end
        actor.mp = actor.mp - event.manaCost
        Log(actor.name .. " uses " .. move.name .. "!")
    elseif delayed then
        event.manaCost = 0
        Log(actor.name .. " completes " .. move.name .. "!")
    else
        Log(actor.name .. " has no MP left and flails wildly!")
    end

    if (move.effect == "two_turn_protect" or move.effect == "two_turn_evade") and not delayed then
        actor.pendingMove = move.id
        if move.effect == "two_turn_protect" then
            actor.statuses.protected = math.max(actor.statuses.protected, 2)
        else
            actor.statuses.evading = math.max(actor.statuses.evading, 2)
        end
        event.damage = 0
        event.effect = "charging"
        event.turns = 1
        FillEventState(event, actor, target)
        Log(actor.name .. (move.effect == "two_turn_evade" and " rises out of reach!" or " disappears beneath the ground!"))
        Queue(event)
        return
    end

    local accuracyPenalty = actor.statuses.accuracyDown > 0 and 15 or 0
    local actorProfile = actor.passiveProfile or {}
    local targetProfile = target.passiveProfile or {}
    local accuracy = math.max(5, math.min(100, (move.accuracy or 100) + (actorProfile.accuracyBonus or 0) - accuracyPenalty))
    local successfulHits = 1
    if not forcedFlail and move.effect == "multi_hit_3" then
        successfulHits = 0
        for _ = 1, 3 do
            if math.random(1, 100) <= accuracy then successfulHits = successfulHits + 1 end
        end
        if successfulHits == 0 then
            event.hit = false
            event.effect = "multi_hit_0"
            FillEventState(event, actor, target)
            Log("Every hit missed!")
            Queue(event)
            return
        end
        event.effect = "multi_hit_3"
        event.turns = successfulHits
    elseif math.random(1, 100) > accuracy then
        event.hit = false
        FillEventState(event, actor, target)
        Log("It missed!")
        Queue(event)
        return
    end

    local power = tonumber(move.power) or 0
    local progression = ns.GetMoveProgression and ns.GetMoveProgression(move.id, actor.id) or
        { powerPercent = 100, effectBonus = 0 }
    local damageType = move.type
    if move.effect == "burn_bonus" and target.statuses.major == "burn" then power = 32 end
    if move.effect == "poison_bonus" and target.statuses.major == "poison" then power = 42 end
    if move.effect == "sleep_drain" and target.statuses.major == "sleep" then power = 32 end
    if move.effect == "mana_power" then power = math.min(34, 18 + math.floor(actor.mp / 10)) end
    if move.effect == "multi_hit_3" then power = power * successfulHits end
    if not forcedFlail and power > 0 then
        power = math.max(1, math.floor(power * (progression.powerPercent or 100) / 100 + 0.5))
    end
    local modifier
    if move.effect == "adaptive_type" then damageType, modifier = BestAdaptiveType(target.type) end

    if power > 0 and target.statuses.evading > 0 then
        target.statuses.evading = 0
        event.hit = false
        event.effect = "evaded"
        FillEventState(event, actor, target)
        Log(target.name .. " evades the attack!")
        Queue(event)
        return
    end

    if power > 0 then
        local attack = actor.attack * (actor.statuses.buff > 0 and 1.25 or 1)
        if actor.statuses.attackDown > 0 then attack = attack * 0.75 end
        if actor.statuses.major == "burn" and move.category == "physical" and actor.id ~= "cinderimp" then attack = attack * 0.5 end
        if actor.id == "cinderimp" and actor.statuses.major == "burn" then attack = attack * 1.10 end
        if actor.id == "dreamoth" and target.statuses.major == "sleep" then attack = attack * 1.20 end
        if actor.id == "pyrelion" and move.category == "physical" then attack = attack * 1.15 end
        if actor.id == "infernodrake" and damageType == "fire" then attack = attack * 1.15 end
        if actor.id == "thornmantis" and target.statuses.major == "poison" then attack = attack * 1.25 end
        if actor.id == "lunamora" and target.statuses.major == "sleep" then attack = attack * 1.30 end
        if actor.id == "prismwyrm" and move.category == "special" then attack = attack * 1.10 end
        if actor.id == "emberfang" and target.statuses.major ~= "none" then attack = attack * 1.20 end
        if actor.id == "cragcharger" and move.category == "physical" then attack = attack * 1.15 end
        if actor.id == "stormseer" and move.category == "special" then attack = attack * 1.15 end
        if move.category == "physical" and (actorProfile.physicalDamageBonus or 0) > 0 then
            attack = attack * (100 + actorProfile.physicalDamageBonus) / 100
        elseif move.category == "special" and (actorProfile.specialDamageBonus or 0) > 0 then
            attack = attack * (100 + actorProfile.specialDamageBonus) / 100
        end
        if (actorProfile.conditionalDamageBonus or 0) > 0 and
            ((actorProfile.conditionalAnyMajor and target.statuses.major ~= "none") or
             (actorProfile.conditionalStatus and actorProfile.conditionalStatus == target.statuses.major)) then
            attack = attack * (100 + actorProfile.conditionalDamageBonus) / 100
        end
        if actorProfile.bonusElement == damageType and (actorProfile.elementDamageBonus or 0) > 0 then
            attack = attack * (100 + actorProfile.elementDamageBonus) / 100
        end
        local defense = target.defense
        if target.id == "sandscarab" and target.hp * 2 < target.maxHP then defense = defense * 1.20 end
        if target.id == "scarabastion" and target.hp * 2 < target.maxHP then defense = defense * 1.30 end
        if target.id == "glacifin" then defense = defense * 1.15 end
        if target.id == "monolithon" and target.hp * 2 < target.maxHP then defense = defense * 1.30 end
        if (targetProfile.lowHealthDefenseBonus or 0) > 0 and target.hp * 2 < target.maxHP then
            defense = defense * (100 + targetProfile.lowHealthDefenseBonus) / 100
        end
        defense = math.max(1, defense)
        modifier = modifier or (forcedFlail and 1 or TypeModifier(damageType, target.type))
        local variance = math.random(90, 110) / 100
        local damage = math.max(1, math.floor(power * (attack / defense) * modifier * variance + 0.5))
        if target.id == "cloudray" and damageType == "earth" then damage = math.max(1, math.floor(damage * 0.75 + 0.5)) end
        if target.id == "tempestray" and damageType == "earth" then damage = math.max(1, math.floor(damage * 0.50 + 0.5)) end
        local piercesShield = move.effect == "sleep_pierce" and target.statuses.major == "sleep"
        if target.statuses.shield > 0 and not piercesShield then
            local shieldReduction = math.max(0, math.min(90, targetProfile.shieldReduction or 35))
            damage = math.max(1, math.floor(damage * (100 - shieldReduction) / 100 + 0.5))
        end
        if target.statuses.protected > 0 then
            damage = math.max(1, math.floor(damage * 0.30 + 0.5))
            target.statuses.protected = 0
        end
        if target.id == "magmahound" and move.category == "physical" then
            damage = math.max(1, math.floor(damage * 0.85 + 0.5))
        end
        if target.id == "reefwarden" and move.category == "special" then
            damage = math.max(1, math.floor(damage * 0.85 + 0.5))
        end
        if move.category == "physical" and (targetProfile.physicalReduction or 0) > 0 then
            damage = math.max(1, math.floor(damage * (100 - targetProfile.physicalReduction) / 100 + 0.5))
        elseif move.category == "special" and (targetProfile.specialReduction or 0) > 0 then
            damage = math.max(1, math.floor(damage * (100 - targetProfile.specialReduction) / 100 + 0.5))
        end
        if damageType == "earth" and (targetProfile.earthReduction or 0) > 0 then
            damage = math.max(1, math.floor(damage * (100 - targetProfile.earthReduction) / 100 + 0.5))
        end
        if target.firstDamageGuard then
            damage = math.max(1, math.floor(damage * 0.70 + 0.5))
            target.firstDamageGuard = false
        end
        damage = math.min(damage, target.hp)
        target.hp = math.max(0, target.hp - damage)
        event.damage = damage
        if target.statuses.major == "freeze" and damageType == "fire" then
            ClearMajor(target)
            Log(target.name .. " thaws from the fiery hit!")
        end
        if target.id == "manawyrm" and move.category == "special" then
            target.mp = math.min(target.maxMP, target.mp + 2)
        end
        if target.id == "prismwyrm" and move.category == "special" then
            target.mp = math.min(target.maxMP, target.mp + 4)
        end
        if target.id == "stormseer" and move.category == "special" then
            target.mp = math.min(target.maxMP, target.mp + 3)
        end
        if move.category == "special" and (targetProfile.manaOnSpecialHit or 0) > 0 then
            target.mp = math.min(target.maxMP, target.mp + targetProfile.manaOnSpecialHit)
        end
        if not forcedFlail then
            if modifier > 1 then
                Log("It's super effective!")
            elseif modifier < 1 then
                Log("It's not very effective.")
            end
        end
    end

    local function EffectLands(effectName)
        local chance = (move.effectChance or 1) + (progression.effectBonus or 0) / 100
        if effectName == "burn" then chance = chance + (actorProfile.burnChanceBonus or 0) / 100 end
        if effectName == "poison" then chance = chance + (actorProfile.poisonChanceBonus or 0) / 100 end
        if effectName == "freeze" then chance = chance + (actorProfile.freezeChanceBonus or 0) / 100 end
        if effectName == "paralysis" then chance = chance + (actorProfile.paralysisChanceBonus or 0) / 100 end
        if effectName == "stun" then chance = chance + (actorProfile.stunChanceBonus or 0) / 100 end
        return math.random() <= math.min(1, chance)
    end

    if forcedFlail and actor.hp > 0 then
        event.recoil = math.min(actor.hp, math.max(1, math.floor(actor.maxHP / 12)))
        if actor.id == "cragcharger" then event.recoil = math.max(1, math.floor(event.recoil * 0.60 + 0.5)) end
        if (actorProfile.recoilReduction or 0) > 0 then
            event.recoil = math.max(1, math.floor(event.recoil * (100 - actorProfile.recoilReduction) / 100 + 0.5))
        end
        actor.hp = actor.hp - event.recoil
        Log(actor.name .. " is hurt by the wild swing!")
    elseif (move.effect == "burn" or move.effect == "burn_recoil") and target.hp > 0 and EffectLands("burn") and ApplyMajorStatus(target, "burn", 0) then
        event.effect, event.turns = "burn", 0
        Log(target.name .. " was burned!")
    elseif move.effect == "stun" and target.hp > 0 and EffectLands("stun") then
        target.statuses.stun = move.effectTurns or 1
        event.effect = "stun"
        event.turns = target.statuses.stun
        Log(target.name .. " was stunned!")
    elseif move.effect == "stun_self_slow" then
        -- The self-slow is the guaranteed cost of the move. Only the enemy
        -- stun is rolled, matching the authoritative server implementation.
        actor.statuses.slow = math.max(actor.statuses.slow, 2)
        event.effect, event.turns = "stun_self_slow", 2
        if target.hp > 0 and EffectLands("stun") then
            target.statuses.stun = move.effectTurns or 1
            event.effect = "stun"
            event.turns = target.statuses.stun
            Log(target.name .. " was stunned!")
        end
    elseif move.effect == "shield" then
        actor.statuses.shield = move.effectTurns or 2
        event.effect = "shield"
        event.turns = actor.statuses.shield
        Log(actor.name .. " braces behind a shield!")
    elseif move.effect == "attack_buff" then
        actor.statuses.buff = move.effectTurns or 2
        event.effect = "buff"
        event.turns = actor.statuses.buff
        Log(actor.name .. " is fired up!")
    elseif move.effect == "heal" then
        local before = actor.hp
        local healing = math.max(1, math.floor((move.healPower or 20) *
            (progression.powerPercent or 100) / 100 + 0.5))
        if actor.id == "brookfin" then healing = math.floor(healing * 1.10 + 0.5) end
        if actor.id == "torrentail" then healing = math.floor(healing * 1.20 + 0.5) end
        if actor.id == "groveguard" then healing = math.floor(healing * 1.10 + 0.5) end
        if (actorProfile.healingBonus or 0) > 0 then healing = math.floor(healing * (100 + actorProfile.healingBonus) / 100 + 0.5) end
        actor.hp = math.min(actor.maxHP, actor.hp + healing)
        event.heal = actor.hp - before
        event.effect = "heal"
        Log(actor.name .. " recovers " .. event.heal .. " HP!")
    elseif move.effect == "drain" and event.damage > 0 then
        local before = actor.hp
        local drain = move.drainPercent or 0.5
        if actor.id == "lavapup" and move.type == "fire" then drain = drain + 0.15 end
        if actor.id == "torrentail" and move.type == "water" then drain = drain + 0.15 end
        drain = drain + (actorProfile.drainBonus or 0) / 100
        actor.hp = math.min(actor.maxHP, actor.hp + math.max(1, math.floor(event.damage * drain)))
        event.heal = actor.hp - before
        event.effect = "drain"
        Log(actor.name .. " drains " .. event.heal .. " HP!")
    elseif move.effect == "speed_down" and target.hp > 0 and EffectLands("slow") then
        target.statuses.slow = move.effectTurns or 2
        event.effect = "slow"
        event.turns = target.statuses.slow
        Log(target.name .. " was slowed!")
    elseif move.effect == "slow" and target.hp > 0 and EffectLands("slow") then
        target.statuses.slow = math.max(target.statuses.slow, 2)
        event.effect, event.turns = "slow", target.statuses.slow
    elseif move.effect == "accuracy_down" and target.hp > 0 then
        target.statuses.accuracyDown = math.max(target.statuses.accuracyDown, 3)
        event.effect, event.turns = "accuracy_down", 3
    elseif move.effect == "self_debuff" then
        actor.statuses.attackDown = math.max(actor.statuses.attackDown, 2)
        actor.statuses.slow = math.max(actor.statuses.slow, 2)
        event.effect, event.turns = "self_debuff", 2
    elseif move.effect == "ember_ward" then
        local turns = move.effectTurns or 2
        actor.statuses.shield = math.max(actor.statuses.shield, turns)
        actor.statuses.emberWard = math.max(actor.statuses.emberWard, turns)
        event.effect, event.turns = "shield", turns
    elseif move.effect == "freeze" and EffectLands("freeze") and ApplyMajorStatus(target, "freeze", 0) then
        event.effect, event.turns = "freeze", target.statuses.majorTurns
    elseif move.effect == "heal_sleep" then
        local before = actor.hp
        local healing = math.max(1, math.floor(actor.maxHP * 0.25 *
            (progression.powerPercent or 100) / 100 + 0.5))
        if (actorProfile.healingBonus or 0) > 0 then healing = math.floor(healing * (100 + actorProfile.healingBonus) / 100 + 0.5) end
        actor.hp = math.min(actor.maxHP, actor.hp + healing)
        event.heal = actor.hp - before
        ClearMajor(actor)
        ApplyMajorStatus(actor, "sleep", 1)
        event.effect, event.turns = "sleep", 1
    elseif move.effect == "shield_cure_burn" then
        local turns = move.effectTurns or 2
        actor.statuses.shield = math.max(actor.statuses.shield, turns)
        if actor.statuses.major == "burn" then ClearMajor(actor) end
        event.effect, event.turns = "shield", turns
    elseif move.effect == "poison" and EffectLands("poison") and ApplyMajorStatus(target, "poison", 0) then
        event.effect, event.turns = "poison", 0
    elseif move.effect == "cure_shield" then
        ClearMajor(actor)
        actor.statuses.shield = math.max(actor.statuses.shield, move.effectTurns or 1)
        event.effect, event.turns = "shield", move.effectTurns or 1
    elseif move.effect == "sleep" and ApplyMajorStatus(target, "sleep", math.random(1, 3)) then
        event.effect, event.turns = "sleep", target.statuses.majorTurns
    elseif move.effect == "sleep_drain" and event.damage > 0 then
        local before = actor.hp
        local fraction = (target.statuses.major == "sleep" and 0.75 or 0.50) + (actorProfile.drainBonus or 0) / 100
        actor.hp = math.min(actor.maxHP, actor.hp + math.max(1, math.floor(event.damage * fraction)))
        event.heal, event.effect = actor.hp - before, "drain"
    elseif move.effect == "conditional_sleep" and target.statuses.major ~= "none" and target.statuses.major ~= "sleep" and EffectLands("sleep") then
        ClearMajor(target)
        if ApplyMajorStatus(target, "sleep", math.random(1, 3)) then
            event.effect, event.turns = "sleep", target.statuses.majorTurns
        end
    elseif move.effect == "contact_recoil" then
        actor.statuses.thorns = math.max(actor.statuses.thorns, 3)
        event.effect, event.turns = "thorns", 3
    elseif move.effect == "mana_steal" and target.mp > 0 then
        local amount = move.id == "mana_siphon" and math.max(6, math.floor(target.maxMP / 10)) or (move.manaRestore or 8)
        amount = math.max(1, math.floor(amount * (progression.powerPercent or 100) / 100 + 0.5))
        amount = math.min(amount, target.mp)
        target.mp = target.mp - amount
        actor.mp = math.min(actor.maxMP, actor.mp + amount)
        event.effect = "mana_steal"
    elseif move.effect == "overclock" then
        actor.statuses.buff = math.max(actor.statuses.buff, 3)
        actor.statuses.haste = math.max(actor.statuses.haste, 3)
        actor.statuses.overclock = math.max(actor.statuses.overclock, 3)
        event.effect, event.turns = "overclock", 3
    elseif move.effect == "heal_self_slow" then
        local before = actor.hp
        local healing = math.max(1, math.floor(actor.maxHP * 0.30 *
            (progression.powerPercent or 100) / 100 + 0.5))
        if (actorProfile.healingBonus or 0) > 0 then healing = math.floor(healing * (100 + actorProfile.healingBonus) / 100 + 0.5) end
        actor.hp = math.min(actor.maxHP, actor.hp + healing)
        actor.statuses.slow = math.max(actor.statuses.slow, 2)
        event.heal, event.effect, event.turns = actor.hp - before, "heal", 2
    elseif move.effect == "mana_refund" and actor.mp + event.manaCost >= actor.maxMP / 2 then
        local refund = math.max(1, math.floor((move.manaRestore or 5) *
            (progression.powerPercent or 100) / 100 + 0.5))
        actor.mp = math.min(actor.maxMP, actor.mp + refund)
        event.effect = "mana_refund"
    elseif move.effect == "paralysis" and EffectLands("paralysis") and ApplyMajorStatus(target, "paralysis", 0) then
        event.effect, event.turns = "paralysis", 0
    elseif move.effect == "speed_priority" then
        actor.statuses.haste = math.max(actor.statuses.haste, 3)
        actor.priority = 1
        event.effect, event.turns = "haste", 3
    end

    -- Inferno Snap always has recoil when it is successfully executed; the
    -- recoil is not conditional on its Burn roll or the target's immunity.
    if not forcedFlail and move.effect == "burn_recoil" and actor.hp > 0 then
        local recoil = math.min(actor.hp, math.max(1, math.floor(actor.maxHP / 16)))
        if actor.id == "cragcharger" then recoil = math.max(1, math.floor(recoil * 0.60 + 0.5)) end
        if (actorProfile.recoilReduction or 0) > 0 then
            recoil = math.max(1, math.floor(recoil * (100 - actorProfile.recoilReduction) / 100 + 0.5))
        end
        actor.hp = actor.hp - recoil
        event.recoil = event.recoil + recoil
    end

    if event.damage > 0 and move.category == "physical" then
        if target.statuses.thorns > 0 and actor.hp > 0 then
            local reflected = math.min(actor.hp, math.max(1, math.floor(actor.maxHP / 12)))
            actor.hp = actor.hp - reflected
            event.recoil = event.recoil + reflected
        end
        if target.statuses.emberWard > 0 and actor.statuses.major == "none" and math.random(1, 100) <= 20 then
            ApplyMajorStatus(actor, "burn", 0)
        end
        if target.id == "venomling" and actor.statuses.major == "none" and math.random(1, 100) <= 20 then
            ApplyMajorStatus(actor, "poison", 0)
        end
        if target.id == "thornmantis" and actor.statuses.major == "none" and math.random(1, 100) <= 35 then
            ApplyMajorStatus(actor, "poison", 0)
        end
        if target.id == "briarhowl" and actor.statuses.major == "none" and math.random(1, 100) <= 30 then
            ApplyMajorStatus(actor, "poison", 0)
        end
        if target.id == "voltuff" and math.random(1, 100) <= 20 then actor.statuses.slow = math.max(actor.statuses.slow, 1) end
        if target.id == "thundermaw" and actor.statuses.major == "none" and math.random(1, 100) <= 30 then
            ApplyMajorStatus(actor, "paralysis", 0)
        end
        if target.id == "magmahound" and actor.statuses.major == "none" and math.random(1, 100) <= 25 then
            ApplyMajorStatus(actor, "burn", 0)
        end
        if targetProfile.contactStatus and (targetProfile.contactStatusChance or 0) > 0 and
            actor.statuses.major == "none" and math.random(1, 100) <= targetProfile.contactStatusChance then
            ApplyMajorStatus(actor, targetProfile.contactStatus, 0)
        end
    end

    FillEventState(event, actor, target)
    Queue(event)
end

local function ApplyMajorTick(battle, unitKey)
    local unit = battle[unitKey]
    if not unit or unit.hp <= 0 then return end
    local status = unit.statuses.major
    local function ApplyTick(tickStatus, damage)
        if unit.hp <= 0 or damage <= 0 then return end
        local profile = unit.passiveProfile or {}
        if (profile.periodicReduction or 0) > 0 then
            damage = math.max(1, math.floor(damage * (100 - profile.periodicReduction) / 100 + 0.5))
        end
        damage = math.min(unit.hp, damage)
        unit.hp = unit.hp - damage
        Log(unit.name .. " takes " .. damage .. " " .. tickStatus .. " damage!")
        Queue({
            kind = "TICK",
            battleId = battle.id,
            revision = battle.revision,
            sequence = NextSequence(battle),
            target = unitKey == "player" and "P" or "E",
            status = tickStatus,
            damage = damage,
            hp = unit.hp,
        })
    end

    if status == "burn" then
        ApplyTick("burn", math.max(1, math.floor(unit.maxHP / 16)))
    elseif status == "poison" then
        ApplyTick("poison", math.max(1, math.floor(unit.maxHP / 8)))
    end
    if unit.statuses.overclock > 0 then
        ApplyTick("overclock", math.max(1, math.floor(unit.maxHP / 16)))
    end
    -- Natural Recovery happens after all periodic damage and is suppressed only
    -- by poison. Burn and Overclock therefore still permit recovery if Mossbite
    -- survives their ticks.
    if unit.hp > 0 and unit.id == "mossbite" and status ~= "poison" then
        unit.hp = math.min(unit.maxHP, unit.hp + math.max(1, math.floor(unit.maxHP / 32)))
    end
    if unit.hp > 0 and unit.id == "delugetoad" and unit.statuses.shield > 0 then
        unit.hp = math.min(unit.maxHP, unit.hp + math.max(1, math.floor(unit.maxHP / 24)))
    end
    if unit.hp > 0 and unit.id == "chronoclaw" and status == "none" then
        unit.hp = math.min(unit.maxHP, unit.hp + math.max(1, math.floor(unit.maxHP / 48)))
    end
    if unit.hp > 0 and unit.id == "reefwarden" and unit.statuses.shield > 0 then
        unit.hp = math.min(unit.maxHP, unit.hp + math.max(1, math.floor(unit.maxHP / 32)))
    end
    if unit.hp > 0 and unit.id == "groveguard" and status ~= "poison" then
        unit.hp = math.min(unit.maxHP, unit.hp + math.max(1, math.floor(unit.maxHP / 24)))
    end
    local profile = unit.passiveProfile or {}
    local canRecover = unit.hp > 0 and (profile.recoveryDivisor or 0) > 0
    if canRecover and profile.recoveryRequiresShield and unit.statuses.shield <= 0 then canRecover = false end
    if canRecover and profile.recoveryRequiresClearMajor and status ~= "none" then canRecover = false end
    if canRecover and profile.recoveryBlockedByPoison and status == "poison" then canRecover = false end
    if canRecover then
        unit.hp = math.min(unit.maxHP, unit.hp + math.max(1, math.floor(unit.maxHP / profile.recoveryDivisor)))
    end
end

local function DecayStatuses(unit)
    if unit.statuses.shield > 0 then
        unit.statuses.shield = unit.statuses.shield - 1
    end
    if unit.statuses.buff > 0 then
        unit.statuses.buff = unit.statuses.buff - 1
    end
    if unit.statuses.slow > 0 then
        unit.statuses.slow = unit.statuses.slow - 1
    end
    if unit.statuses.accuracyDown > 0 then unit.statuses.accuracyDown = unit.statuses.accuracyDown - 1 end
    if unit.statuses.attackDown > 0 then unit.statuses.attackDown = unit.statuses.attackDown - 1 end
    if unit.statuses.haste > 0 then unit.statuses.haste = unit.statuses.haste - 1 end
    if unit.statuses.thorns > 0 then unit.statuses.thorns = unit.statuses.thorns - 1 end
    if unit.statuses.emberWard > 0 then unit.statuses.emberWard = unit.statuses.emberWard - 1 end
    if unit.statuses.overclock > 0 then unit.statuses.overclock = unit.statuses.overclock - 1 end
    if unit.statuses.protected > 0 then unit.statuses.protected = unit.statuses.protected - 1 end
    if unit.statuses.evading > 0 then unit.statuses.evading = unit.statuses.evading - 1 end
    unit.round = (unit.round or 1) + 1
end

function Local:GetProfile()
    return self.profile
end

function Local:GetBattle()
    return self.battle
end

function Local:ChooseStarter(speciesId)
    local allowed = false
    for _, starterId in ipairs(ns.GetStarterIds()) do
        if starterId == speciesId then
            allowed = true
            break
        end
    end
    if not allowed or not ns.GetCreature(speciesId) then
        return false
    end
    if not self.profile.owned[speciesId] then
        local species = ns.GetCreature(speciesId)
        self.profile.owned[speciesId] = {
            id = speciesId,
            level = 1,
            xp = 0,
            moves = MovesForLevel(species, 1),
        }
    end
    self.profile.active = speciesId
    self.profile.team[1] = speciesId
    return true
end

function Local:SetActive(speciesId)
    if not self.profile.owned[speciesId] then
        return false
    end
    self.profile.active = speciesId
    local existing
    for slot = 1, 5 do if self.profile.team[slot] == speciesId then existing = slot break end end
    if existing then
        self.profile.team[1], self.profile.team[existing] = self.profile.team[existing], self.profile.team[1]
    else
        self.profile.team[1] = speciesId
    end
    return true
end

function Local:SetTeamSlot(slot, speciesId)
    slot = math.floor(tonumber(slot) or 0)
    if slot < 1 or slot > 5 or not self.profile.owned[speciesId] then return false end
    local existing
    for index = 1, 5 do if self.profile.team[index] == speciesId then existing = index break end end
    if existing then
        self.profile.team[slot], self.profile.team[existing] = self.profile.team[existing], self.profile.team[slot]
    else
        self.profile.team[slot] = speciesId
    end
    local compact = {}
    for index = 1, 5 do
        if self.profile.team[index] then compact[#compact + 1] = self.profile.team[index] end
    end
    self.profile.team = compact
    self.profile.active = self.profile.team[1]
    return true
end

function Local:Evolve(speciesId, targetSpeciesId)
    local record = self.profile.owned[speciesId]
    local currentSpeciesId = ns.GetDisplaySpeciesId and ns.GetDisplaySpeciesId(speciesId, record) or speciesId
    local evolution = ns.GetEvolution and ns.GetEvolution(currentSpeciesId, targetSpeciesId)
    if not record or not evolution or (record.level or 1) < (evolution.level or 40) then
        return false
    end
    local fromSpecies = currentSpeciesId
    record.form = evolution.to
    record.canEvolve = false
    local evolved = ns.GetCreature(evolution.to)
    if evolved then
        local signature = evolved.learnset and evolved.learnset[6] and evolved.learnset[6][2]
        if signature and ns.GetMove(signature) then
            local knows = false
            for _, moveId in ipairs(record.moves or {}) do if moveId == signature then knows = true break end end
            if not knows then
                record.moves = record.moves or {}
                if #record.moves < 4 then record.moves[#record.moves + 1] = signature else record.moves[4] = signature end
            end
        end
    end
    return true, fromSpecies, evolution.to
end

function Local:Start(mode)
    local active = self.profile.active
    if not active or not self.profile.owned[active] then
        return false, "Choose a starter first."
    end

    mode = string.upper(mode or "WILD")
    local enemyId = RandomEnemy(active)
    local playerLevel = self.profile.owned[active].level or 1
    local enemyLevel = mode == "WILD" and RandomWildLevel(playerLevel)
        or math.max(1, math.min(80, playerLevel + math.random(-1, 1)))
    local playerTeam = {}
    for slot = 1, 5 do
        local speciesId = self.profile.team[slot]
        local record = speciesId and self.profile.owned[speciesId]
        if record then
            local member = BuildCombatant(speciesId, "P", record.level or 1, record)
            member.slot = #playerTeam + 1
            member.active = #playerTeam == 0
            member.fainted = false
            playerTeam[#playerTeam + 1] = member
        end
    end
    local player = playerTeam[1]
    local enemy = BuildCombatant(enemyId, "E", enemyLevel)
    if not player or not enemy then
        return false, "A creature definition is missing."
    end
    enemy.slot, enemy.active, enemy.fainted = 1, true, false

    self.battleCounter = self.battleCounter + 1
    self.battle = {
        id = "practice-" .. self.battleCounter,
        mode = mode,
        revision = 1,
        sequence = 0,
        player = player,
        enemy = enemy,
        teams = { P = playerTeam, E = { enemy } },
        activeSlot = 1,
        forcedSwap = false,
        locked = false,
        over = false,
        practice = true,
        deadline = 0,
    }
    Log("A " .. (mode == "TRAINER" and "trainer's " or "wild ") .. enemy.name .. " appears!")
    return true, self.battle
end

function Local:UseMove(slot)
    local battle = self.battle
    slot = tonumber(slot)
    if not battle or battle.over or battle.locked or slot == nil or slot < 0 or slot > 4 then
        return false
    end
    local playerMove = slot == 0 and "flail" or battle.player.moves[slot]
    if not playerMove then return false end
    if playerMove ~= "flail" and battle.player.mp < ManaCost(ns.GetMove(playerMove), battle.player) then
        if HasAffordableMove(battle.player) then return false end
        playerMove = "flail"
    end

    battle.locked = true
    battle.sequence = 0
    local enemyMove = SelectAIMove(battle.enemy)
    local playerSpeed = EffectiveSpeed(battle.player)
    local enemySpeed = EffectiveSpeed(battle.enemy)
    local playerPriority = tonumber(battle.player.priority) or 0
    local enemyPriority = tonumber(battle.enemy.priority) or 0
    local playerFirst
    if playerPriority ~= enemyPriority then
        playerFirst = playerPriority > enemyPriority
    else
        playerFirst = playerSpeed > enemySpeed or (playerSpeed == enemySpeed and math.random(0, 1) == 1)
    end
    -- Priority is consumed when the round is scheduled. Tailwind applied during
    -- this round therefore correctly affects the following round.
    battle.player.priority = 0
    battle.enemy.priority = 0
    local firstActor = playerFirst and "player" or "enemy"
    local firstTarget = playerFirst and "enemy" or "player"
    local firstMove = playerFirst and playerMove or enemyMove
    local secondActor = playerFirst and "enemy" or "player"
    local secondTarget = playerFirst and "player" or "enemy"
    local secondMove = playerFirst and enemyMove or playerMove

    ExecuteMove(battle, firstActor, firstTarget, firstMove)
    local result = CheckWinner(battle)
    if not result and not battle.forcedSwap then
        ExecuteMove(battle, secondActor, secondTarget, secondMove)
        result = CheckWinner(battle)
    end

    if not result and not battle.forcedSwap then
        ApplyMajorTick(battle, "player")
        ApplyMajorTick(battle, "enemy")
        result = CheckWinner(battle)
    end

    if result then
        Finish(result)
    else
        DecayStatuses(battle.player)
        DecayStatuses(battle.enemy)
        battle.revision = battle.revision + 1
        battle.locked = false
    end

    if ns.Controller and ns.Controller.OnLocalRoundResolved then
        ns.Controller:OnLocalRoundResolved()
    end
    return true
end

function Local:Swap(slot)
    local battle = self.battle
    slot = math.floor(tonumber(slot) or 0)
    local incoming = battle and battle.teams and battle.teams.P and battle.teams.P[slot]
    if not battle or battle.over or battle.locked or slot < 1 or slot == battle.activeSlot or not incoming or incoming.hp <= 0 then
        return false
    end

    battle.player.active = false
    battle.player = incoming
    battle.activeSlot = slot
    battle.player.active = true
    battle.player.fainted = false
    Queue({ kind = "SWAP", battleId = battle.id, revision = battle.revision,
        sequence = NextSequence(battle), actor = "P", speciesId = incoming.id, slot = slot, practice = true })

    if battle.forcedSwap then
        battle.forcedSwap = false
        battle.revision = battle.revision + 1
        battle.locked = false
    else
        battle.locked = true
        ExecuteMove(battle, "enemy", "player", SelectAIMove(battle.enemy))
        local result = CheckWinner(battle)
        if not result and not battle.forcedSwap then
            ApplyMajorTick(battle, "player")
            ApplyMajorTick(battle, "enemy")
            result = CheckWinner(battle)
        end
        if result then
            Finish(result)
        else
            DecayStatuses(battle.player)
            DecayStatuses(battle.enemy)
            battle.revision = battle.revision + 1
            battle.locked = false
        end
    end
    if ns.Controller and ns.Controller.OnLocalRoundResolved then ns.Controller:OnLocalRoundResolved() end
    return true
end

function Local:Capture()
    local battle = self.battle
    if not battle or battle.over or battle.locked or battle.mode ~= "WILD" then
        return false, "You can only capture a living wild pal."
    end
    if self.profile.seals <= 0 then
        return false, "You have no Capture Seals left."
    end
    if battle.enemy.hp <= 0 then
        return false, "That pal has already fainted."
    end
    if self.profile.owned[battle.enemy.id] then
        return false, "That species is already in your collection."
    end

    self.profile.seals = self.profile.seals - 1
    battle.locked = true
    battle.sequence = 0
    local missingHealth = battle.enemy.maxHP - battle.enemy.hp
    local chance = 20 + math.floor(missingHealth * 65 / battle.enemy.maxHP)
    local major = battle.enemy.statuses.major
    if major ~= "none" then
        chance = chance + ((major == "sleep" or major == "freeze") and 10 or 5)
    end
    local active = self.profile.owned[self.profile.active]
    if active and battle.enemy.level > active.level then
        chance = chance - ((battle.enemy.level - active.level) * 5)
    end
    chance = math.max(5, math.min(90, chance))
    local roll = math.random(1, 100)
    local success = roll <= chance

    Queue({
        kind = "CAPTURE",
        battleId = battle.id,
        revision = battle.revision,
        sequence = NextSequence(battle),
        actor = "P",
        success = success,
        chance = chance,
        roll = roll,
        speciesId = battle.enemy.id,
        seals = self.profile.seals,
    })

    if success then
        if not self.profile.owned[battle.enemy.id] then
            local species = ns.GetCreature(battle.enemy.id)
            self.profile.owned[battle.enemy.id] = {
                id = battle.enemy.id,
                level = battle.enemy.level,
                xp = 0,
                moves = MovesForLevel(species, battle.enemy.level),
            }
            for slot = 1, 5 do
                if not self.profile.team[slot] then self.profile.team[slot] = battle.enemy.id break end
            end
        end
        self.profile.captures = self.profile.captures + 1
        Finish("CAPTURE")
    else
        local enemyMove = SelectAIMove(battle.enemy)
        ExecuteMove(battle, "enemy", "player", enemyMove)
        if battle.player.hp > 0 then
            ApplyMajorTick(battle, "player")
            ApplyMajorTick(battle, "enemy")
        end
        local result = CheckWinner(battle)
        if result then
            Finish(result)
        else
            DecayStatuses(battle.player)
            DecayStatuses(battle.enemy)
            battle.revision = battle.revision + 1
            battle.locked = false
        end
    end

    if ns.Controller and ns.Controller.OnLocalRoundResolved then
        ns.Controller:OnLocalRoundResolved()
    end
    return true
end

function Local:Forfeit()
    if not self.battle or self.battle.over then
        return false
    end
    Log("You forfeited the practice battle.")
    Finish("FORFEIT")
    if ns.Controller and ns.Controller.OnLocalRoundResolved then
        ns.Controller:OnLocalRoundResolved()
    end
    return true
end
