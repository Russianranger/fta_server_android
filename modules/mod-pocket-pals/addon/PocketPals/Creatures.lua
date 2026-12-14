local ADDON_NAME, ns = ...

ns.Creatures = {}
ns.CreatureOrder = {}
ns.StarterOrder = {}
ns.Moves = {}

local function RegisterMove(id, data)
    data.id = id
    data.visual = data.visual or {}
    local seed = 0
    for index = 1, string.len(id) do
        seed = ((seed * 33) + string.byte(id, index)) % 9973
    end
    data.visual.seed = data.visual.seed or seed
    if not data.visual.sound then
        local sounds = {
            fire = "Sound\\Spells\\fireballimpacta.ogg",
            water = "Sound\\Spells\\waterelemental_impact_base.ogg",
            nature = "Sound\\Spells\\natureimpact.ogg",
            earth = "Sound\\Spells\\earthshield_impact_base.ogg",
            storm = "Sound\\Spells\\lightningboltimpact.ogg",
            neutral = "Sound\\Spells\\thunderclap.ogg",
        }
        data.visual.sound = sounds[data.type] or sounds.neutral
    end
    ns.Moves[id] = data
end

local function RegisterCreature(id, data)
    data.id = id
    data.moves = data.moves or {}
    data.learnset = data.learnset or {}
    ns.Creatures[id] = data
    if not data.evolutionOnly then ns.CreatureOrder[#ns.CreatureOrder + 1] = id end
    if data.starter then ns.StarterOrder[#ns.StarterOrder + 1] = id end
end

-- Regional content files use the same registries without duplicating the
-- collection-order and evolution-only safeguards above.
ns.RegisterMove = RegisterMove
ns.RegisterCreature = RegisterCreature

function ns.GetMove(id)
    return id and ns.Moves[id]
end

-- Move definitions store their level 1-2 MP cost. Costs rise by one point for
-- every completed two-level band, matching the authoritative server formula.
function ns.GetMoveManaCost(moveOrId, level)
    local move = type(moveOrId) == "table" and moveOrId or ns.GetMove(moveOrId)
    local baseCost = math.max(0, math.floor(tonumber(move and move.manaCost) or 0))
    local palLevel = math.max(1, math.min(80, math.floor(tonumber(level) or 1)))
    return baseCost + math.floor((palLevel - 1) / 2)
end

function ns.GetCreature(id)
    return id and ns.Creatures[id]
end

function ns.GetCreatureIds()
    return ns.CreatureOrder
end

function ns.GetStarterIds()
    return ns.StarterOrder
end

function ns.GetDisplaySpeciesId(baseSpeciesId, record)
    local form = record and record.form
    if form and ns.GetCreature(form) then return form end
    return baseSpeciesId
end

function ns.GetDisplayCreature(baseSpeciesId, record)
    return ns.GetCreature(ns.GetDisplaySpeciesId(baseSpeciesId, record))
end

function ns.GetEvolutions(speciesId)
    local species = ns.GetCreature(speciesId)
    if not species then return {} end
    if species.evolutions then return species.evolutions end
    if species.evolution then return { species.evolution } end
    return {}
end

function ns.GetEvolution(speciesId, targetSpeciesId)
    local choices = ns.GetEvolutions(speciesId)
    if targetSpeciesId then
        for _, evolution in ipairs(choices) do
            if evolution.to == targetSpeciesId then return evolution end
        end
        return nil
    end
    return #choices == 1 and choices[1] or nil
end

-- Return the authored progression from this species onward. Sequential
-- families normally produce two entries (level 28 and level 60); legacy
-- single-step species still produce one. A malformed cycle is cut off rather
-- than locking the collection UI.
function ns.GetEvolutionChain(speciesId)
    local chain, seen = {}, {}
    local current = speciesId
    while current and not seen[current] do
        seen[current] = true
        local choices = ns.GetEvolutions(current)
        if #choices ~= 1 then
            for _, evolution in ipairs(choices) do chain[#chain + 1] = evolution end
            break
        end
        local evolution = choices[1]
        chain[#chain + 1] = evolution
        current = evolution.to
    end
    return chain
end

function ns.GetDefaultMoves(speciesId)
    local species = ns.GetCreature(speciesId)
    if not species then return {} end
    local result = {}
    for index = 1, 4 do result[index] = species.moves[index] end
    return result
end

function ns.GetLearnset(speciesId)
    local species = ns.GetCreature(speciesId)
    return species and species.learnset or {}
end

local MOVE_PROGRESSIONS = {
    { maxLevel = 1,  name = "Basic",      powerPercent = 78,  effectBonus = 0 },
    { maxLevel = 6,  name = "Trained",    powerPercent = 88,  effectBonus = 0 },
    { maxLevel = 12, name = "Reliable",   powerPercent = 100, effectBonus = 0 },
    { maxLevel = 22, name = "Advanced",   powerPercent = 110, effectBonus = 3 },
    { maxLevel = 34, name = "Signature",  powerPercent = 120, effectBonus = 5 },
    { maxLevel = 50, name = "Masterwork", powerPercent = 132, effectBonus = 8 },
    { maxLevel = 80, name = "Ultimate",   powerPercent = 145, effectBonus = 12 },
}

-- Resolve move strength from the current form's authored learn order. This is
-- intentionally computed after all regional files load, so imported regional
-- species use the same progression rules without another generated table.
function ns.GetMoveProgression(moveId, speciesId)
    local learnLevel
    local function Scan(species)
        for _, entry in ipairs((species and species.learnset) or {}) do
            local entryMove = entry.move or entry.id or entry[2]
            local entryLevel = tonumber(entry.level or entry[1])
            if entryMove == moveId and entryLevel and (not learnLevel or entryLevel < learnLevel) then
                learnLevel = entryLevel
            end
        end
    end
    if speciesId then Scan(ns.GetCreature(speciesId)) end
    if not learnLevel then
        for _, species in pairs(ns.Creatures) do Scan(species) end
    end
    learnLevel = learnLevel or 12
    for tier, progression in ipairs(MOVE_PROGRESSIONS) do
        if learnLevel <= progression.maxLevel then return progression, learnLevel, tier end
    end
    return MOVE_PROGRESSIONS[#MOVE_PROGRESSIONS], learnLevel, #MOVE_PROGRESSIONS
end

function ns.GetEffectiveMovePower(moveId, speciesId)
    local move = ns.GetMove(moveId)
    if not move or not move.power then return nil end
    local progression = ns.GetMoveProgression(moveId, speciesId)
    return math.max(1, math.floor(move.power * progression.powerPercent / 100 + 0.5))
end

RegisterMove("ember_peck", {
    name = "Ember Peck", type = "fire", category = "physical", power = 22, accuracy = 95, manaCost = 4,
    description = "A quick jab with a burning beak.",
    visual = { charge = { style = "ember", duration = 0.22 }, style = "projectile", motion = "lunge", projectile = "FX_Fireball", impact = "Impact_Fire", travel = 0.28, arc = 18 },
})

RegisterMove("lava_lob", {
    name = "Lava Lob", type = "fire", category = "special", power = 26, accuracy = 90, manaCost = 7,
    description = "Throws a glowing chunk of lava that may ignite the target.",
    effect = "burn", effectChance = 0.28, effectTurns = 3,
    visual = { charge = { style = "magma", duration = 0.52 }, style = "projectile", projectile = "FX_Fireball", impact = "Impact_Fire", travel = 0.32, arc = 26 },
})

RegisterMove("foam_dart", {
    name = "Foam Dart", type = "water", category = "special", power = 22, accuracy = 100, manaCost = 4,
    description = "A slick burst of water with surprising sting.",
    visual = { charge = { style = "bubbles", duration = 0.28 }, style = "projectile", projectile = "FX_Foam", impact = "Impact_Water", travel = 0.26, arc = 10 },
})

RegisterMove("tide_slap", {
    name = "Tide Slap", type = "water", category = "physical", power = 25, accuracy = 92, manaCost = 6,
    description = "A broad smack of river-force.",
    effect = "speed_down", effectChance = 0.25, effectTurns = 2,
    visual = { charge = { style = "ripple", duration = 0.38 }, style = "projectile", motion = "lunge", projectile = "FX_WaterArc", impact = "Impact_Water", travel = 0.30, arc = 22 },
})

RegisterMove("sap_sling", {
    name = "Sap Sling", type = "nature", category = "special", power = 20, accuracy = 100, manaCost = 5,
    description = "Sticky sap that slows the foe.",
    effect = "speed_down", effectChance = 0.45, effectTurns = 2,
    visual = { charge = { style = "sap", duration = 0.40 }, style = "projectile", projectile = "FX_Sap", impact = "Impact_Nature", travel = 0.28, arc = 16 },
})

RegisterMove("spore_puff", {
    name = "Spore Puff", type = "nature", category = "special", power = 18, accuracy = 96, manaCost = 7,
    description = "A cloud of spores that may leave the foe dazed.",
    effect = "stun", effectChance = 0.20, effectTurns = 1,
    visual = { charge = { style = "spores", duration = 0.50 }, style = "projectile", projectile = "FX_Spores", impact = "Impact_Nature", travel = 0.34, arc = 22 },
})

RegisterMove("pebble_bash", {
    name = "Pebble Bash", type = "earth", category = "physical", power = 24, accuracy = 95, manaCost = 5,
    description = "A head-first body check backed by bad geology.",
    visual = { charge = { style = "stones", duration = 0.30 }, style = "contact", motion = "lunge", impact = "Impact_Earth", travel = 0.20, arc = 0 },
})

RegisterMove("mud_buck", {
    name = "Mud Buck", type = "earth", category = "special", power = 23, accuracy = 92, manaCost = 6,
    description = "A muddy shoulder rush that saps momentum.",
    effect = "speed_down", effectChance = 0.35, effectTurns = 2,
    visual = { charge = { style = "mud", duration = 0.42 }, style = "contact", motion = "lunge", impact = "Impact_Earth", travel = 0.20, arc = 0 },
})

RegisterMove("spark_snap", {
    name = "Spark Snap", type = "storm", category = "physical", power = 21, accuracy = 100, manaCost = 4,
    description = "A crackling bite with static cling.",
    visual = { charge = { style = "static", duration = 0.16 }, style = "contact", motion = "lunge", impact = "Impact_Storm", travel = 0.20, arc = 0 },
})

RegisterMove("volt_jolt", {
    name = "Volt Jolt", type = "storm", category = "special", power = 24, accuracy = 94, manaCost = 6,
    description = "A compressed shock orb that may briefly stun.",
    effect = "stun", effectChance = 0.18, effectTurns = 1,
    visual = { charge = { style = "prism", duration = 0.46 }, style = "projectile", projectile = "FX_ShockOrb", impact = "Impact_Storm", travel = 0.26, arc = 14 },
})

RegisterMove("guard_curl", {
    name = "Guard Curl", type = "earth", category = "status", accuracy = 100, manaCost = 5,
    description = "Tenses up and forms a damage-reducing shell.",
    effect = "shield", effectTurns = 2,
    visual = { charge = { style = "stones", duration = 0.52 }, style = "self", motion = "self", aura = "FX_Shield", duration = 0.42 },
})

RegisterMove("rally_howl", {
    name = "Rally Howl", type = "storm", category = "status", accuracy = 100, manaCost = 4,
    description = "A noisy little war cry that boosts attack.",
    effect = "attack_buff", effectTurns = 2,
    visual = { charge = { style = "static", duration = 0.46 }, style = "self", motion = "self", aura = "FX_Howl", duration = 0.46 },
})

RegisterMove("spring_mend", {
    name = "Spring Mend", type = "water", category = "status", accuracy = 100, manaCost = 8,
    description = "Draws in cool mist to recover health.",
    effect = "heal", healPower = 24,
    visual = { charge = { style = "ripple", duration = 0.56 }, style = "self", motion = "self", aura = "FX_Heal", duration = 0.44 },
})

RegisterMove("ember_sip", {
    name = "Ember Sip", type = "fire", category = "special", power = 18, accuracy = 96, manaCost = 6,
    description = "Siphons heat from the enemy and restores some health.",
    effect = "drain", drainPercent = 0.50,
    visual = { charge = { style = "magma", duration = 0.42 }, style = "projectile", projectile = "FX_Steam", impact = "Impact_Fire", travel = 0.28, arc = 16 },
})

-- Expansion learnset. The server owns the actual numbers and mechanics; these
-- records give the 3.3.5 client stable names, tooltips, icons, VFX, and sounds.
RegisterMove("smoke_veil", {
    name = "Smoke Veil", type = "fire", category = "status", accuracy = 100, manaCost = 5,
    description = "Kicks up hot smoke and lowers the foe's accuracy.", effect = "accuracy_down",
    visual = { style = "self", motion = "self", aura = "FX_Steam", duration = 0.48, sound = "Sound\\Spells\\moltenblastimpact.ogg" },
})
RegisterMove("scorch_pounce", {
    name = "Scorch Pounce", type = "fire", category = "physical", power = 24, accuracy = 96, manaCost = 6,
    description = "A blazing pounce with a 25% chance to burn.", effect = "burn", effectChance = 0.25,
    visual = { charge = { style = "ember", duration = 0.24 }, style = "contact", motion = "lunge", impact = "Impact_Fire", sound = "Sound\\Spells\\fireballimpacta.ogg" },
})
RegisterMove("last_spark", {
    name = "Last Spark", type = "fire", category = "special", power = 52, accuracy = 90, manaCost = 14,
    description = "A desperate blast that lowers the user's attack and speed.", effect = "self_debuff",
    visual = { charge = { style = "magma", duration = 0.64 }, style = "projectile", projectile = "FX_Fireball", impact = "Impact_Fire", travel = 0.34, arc = 24, sound = "Sound\\Spells\\moltenblastimpact.ogg" },
})
RegisterMove("ember_ward", {
    name = "Ember Ward", type = "fire", category = "status", accuracy = 100, manaCost = 8,
    description = "Raises a guard that can burn attackers making contact.", effect = "ember_ward",
    visual = { charge = { style = "ember", duration = 0.48 }, style = "self", motion = "self", aura = "FX_Shield", duration = 0.50, sound = "Sound\\Spells\\earthshield_impact_base.ogg" },
})
RegisterMove("backdraft", {
    name = "Backdraft", type = "fire", category = "special", power = 20, accuracy = 97, manaCost = 7,
    description = "Power rises to 32 against a burned target.", effect = "burn_bonus",
    visual = { charge = { style = "magma", duration = 0.38 }, style = "projectile", projectile = "FX_Steam", impact = "Impact_Fire", travel = 0.28, arc = 12, sound = "Sound\\Spells\\fireballimpacta.ogg" },
})
RegisterMove("inferno_snap", {
    name = "Inferno Snap", type = "fire", category = "physical", power = 44, accuracy = 90, manaCost = 13,
    description = "A savage fiery snap with burn chance and recoil.", effect = "burn_recoil", effectChance = 0.40,
    visual = { charge = { style = "magma", duration = 0.56 }, style = "contact", motion = "lunge", impact = "Impact_Fire", sound = "Sound\\Spells\\moltenblastimpact.ogg" },
})
RegisterMove("ice_needle", {
    name = "Ice Needle", type = "water", category = "special", power = 24, accuracy = 98, manaCost = 5,
    description = "A needle of ice with a 35% chance to slow.", effect = "slow", effectChance = 0.35,
    visual = { charge = { style = "ripple", duration = 0.30 }, style = "projectile", projectile = "FX_WaterArc", impact = "Impact_Water", travel = 0.27, arc = 8, sound = "Sound\\Spells\\icenuke_impact.ogg" },
})
RegisterMove("flash_freeze", {
    name = "Flash Freeze", type = "water", category = "status", accuracy = 92, manaCost = 10,
    description = "A sudden chill with a 25% chance to freeze.", effect = "freeze", effectChance = 0.25,
    visual = { charge = { style = "ripple", duration = 0.58 }, style = "projectile", projectile = "FX_Foam", impact = "Impact_Water", travel = 0.30, arc = 16, sound = "Sound\\Spells\\icenuke_impact.ogg" },
})
RegisterMove("frost_shock", {
    name = "Frost Shock", type = "water", category = "special", power = 30, accuracy = 95, manaCost = 9,
    description = "A freezing impact that always slows on hit.", effect = "slow", effectChance = 1,
    visual = { charge = { style = "bubbles", duration = 0.40 }, style = "projectile", projectile = "FX_ShockOrb", impact = "Impact_Water", travel = 0.26, arc = 10, sound = "Sound\\Spells\\icenuke_impact.ogg" },
})
RegisterMove("deep_current", {
    name = "Deep Current", type = "water", category = "special", power = 46, accuracy = 91, manaCost = 14,
    description = "A crushing undertow that drains 25% of damage dealt.", effect = "drain", drainPercent = 0.25,
    visual = { charge = { style = "ripple", duration = 0.62 }, style = "projectile", projectile = "FX_WaterArc", impact = "Impact_Water", travel = 0.36, arc = 28, sound = "Sound\\Spells\\waterelemental_impact_base.ogg" },
})
RegisterMove("bubble_nap", {
    name = "Bubble Nap", type = "water", category = "status", accuracy = 100, manaCost = 10,
    description = "Restores 25% health, then puts the user to sleep for one turn.", effect = "heal_sleep",
    visual = { charge = { style = "bubbles", duration = 0.54 }, style = "self", motion = "self", aura = "FX_Heal", duration = 0.54, sound = "Sound\\Spells\\sleepimpact.ogg" },
})
RegisterMove("geyser", {
    name = "Geyser", type = "water", category = "special", power = 34, accuracy = 94, manaCost = 10,
    description = "A pressurized burst from below.",
    visual = { charge = { style = "bubbles", duration = 0.46 }, style = "projectile", projectile = "FX_WaterArc", impact = "Impact_Water", travel = 0.31, arc = 34, sound = "Sound\\Spells\\waterelemental_impact_base.ogg" },
})
RegisterMove("water_ward", {
    name = "Water Ward", type = "water", category = "status", accuracy = 100, manaCost = 8,
    description = "Raises a shield and cures burn.", effect = "shield_cure_burn",
    visual = { charge = { style = "ripple", duration = 0.46 }, style = "self", motion = "self", aura = "FX_Shield", duration = 0.50, sound = "Sound\\Spells\\earthshield_impact_base.ogg" },
})
RegisterMove("tidal_crash", {
    name = "Tidal Crash", type = "water", category = "physical", power = 46, accuracy = 90, manaCost = 14,
    description = "A heavy wave strike with a 25% stun chance.", effect = "stun", effectChance = 0.25,
    visual = { charge = { style = "ripple", duration = 0.56 }, style = "contact", motion = "lunge", impact = "Impact_Water", sound = "Sound\\Spells\\waterelemental_impact_base.ogg" },
})
RegisterMove("toxic_needle", {
    name = "Toxic Needle", type = "nature", category = "physical", power = 18, accuracy = 98, manaCost = 5,
    description = "A venomous jab with a 45% poison chance.", effect = "poison", effectChance = 0.45,
    visual = { charge = { style = "sap", duration = 0.32 }, style = "projectile", projectile = "FX_Sap", impact = "Impact_Nature", travel = 0.25, arc = 6, sound = "Sound\\Spells\\bestowdiseaseimpact.ogg" },
})
RegisterMove("shed_skin", {
    name = "Shed Skin", type = "nature", category = "status", accuracy = 100, manaCost = 8,
    description = "Cures the user's major status and raises a shield.", effect = "cure_shield",
    visual = { charge = { style = "spores", duration = 0.52 }, style = "self", motion = "self", aura = "FX_Shield", duration = 0.48, sound = "Sound\\Spells\\entanglingroots.ogg" },
})
RegisterMove("venom_bloom", {
    name = "Venom Bloom", type = "nature", category = "special", power = 30, accuracy = 94, manaCost = 10,
    description = "Power rises to 42 against a poisoned target.", effect = "poison_bonus",
    visual = { charge = { style = "spores", duration = 0.54 }, style = "projectile", projectile = "FX_Spores", impact = "Impact_Nature", travel = 0.30, arc = 18, sound = "Sound\\Spells\\natureimpact.ogg" },
})
RegisterMove("life_leech", {
    name = "Life Leech", type = "nature", category = "special", power = 38, accuracy = 92, manaCost = 13,
    description = "Drains 60% of damage dealt as health.", effect = "drain", drainPercent = 0.60,
    visual = { charge = { style = "sap", duration = 0.54 }, style = "projectile", projectile = "FX_Sap", impact = "Impact_Nature", travel = 0.31, arc = 14, sound = "Sound\\Spells\\entanglingroots.ogg" },
})
RegisterMove("dream_dust", {
    name = "Dream Dust", type = "nature", category = "status", accuracy = 84, manaCost = 10,
    description = "Puts the target to sleep for one to three turns.", effect = "sleep",
    visual = { charge = { style = "spores", duration = 0.64 }, style = "projectile", projectile = "FX_Spores", impact = "Impact_Nature", travel = 0.36, arc = 25, sound = "Sound\\Spells\\sleepimpact.ogg" },
})
RegisterMove("nightmare_nectar", {
    name = "Nightmare Nectar", type = "nature", category = "special", power = 20, accuracy = 96, manaCost = 8,
    description = "Against sleepers, power rises to 32 and the drain rises from 50% to 75%.", effect = "sleep_drain",
    visual = { charge = { style = "spores", duration = 0.48 }, style = "projectile", projectile = "FX_Sap", impact = "Impact_Nature", travel = 0.30, arc = 20, sound = "Sound\\Spells\\sleepimpact.ogg" },
})
RegisterMove("moon_spore", {
    name = "Moon Spore", type = "nature", category = "special", power = 30, accuracy = 94, manaCost = 10,
    description = "May cause sleep when the target already has an ailment.", effect = "conditional_sleep", effectChance = 0.25,
    visual = { charge = { style = "prism", duration = 0.58 }, style = "projectile", projectile = "FX_Spores", impact = "Impact_Nature", travel = 0.33, arc = 30, sound = "Sound\\Spells\\natureimpact.ogg" },
})
RegisterMove("lucid_burst", {
    name = "Lucid Burst", type = "nature", category = "special", power = 45, accuracy = 91, manaCost = 14,
    description = "Ignores shields against a sleeping target.", effect = "sleep_pierce",
    visual = { charge = { style = "prism", duration = 0.62 }, style = "projectile", projectile = "FX_ShockOrb", impact = "Impact_Nature", travel = 0.32, arc = 22, sound = "Sound\\Spells\\arcanemissileimpact1a.ogg" },
})
RegisterMove("sand_blast", {
    name = "Sand Blast", type = "earth", category = "special", power = 20, accuracy = 98, manaCost = 6,
    description = "Blasts grit into the foe's eyes and lowers accuracy.", effect = "accuracy_down",
    visual = { charge = { style = "mud", duration = 0.38 }, style = "projectile", projectile = "FX_Mud", impact = "Impact_Earth", travel = 0.27, arc = 8, sound = "Sound\\Spells\\earthshield_impact_base.ogg" },
})
RegisterMove("burrow_ambush", {
    name = "Burrow Ambush", type = "earth", category = "physical", power = 30, accuracy = 100, manaCost = 10,
    description = "Protects on the first turn, then ambushes on the next.", effect = "two_turn_protect",
    visual = { charge = { style = "stones", duration = 0.56 }, style = "contact", motion = "lunge", impact = "Impact_Earth", sound = "Sound\\Spells\\earthshield_impact_base.ogg" },
})
RegisterMove("stone_spikes", {
    name = "Stone Spikes", type = "earth", category = "status", accuracy = 100, manaCost = 9,
    description = "Raises sharp armor that punishes contact attacks.", effect = "contact_recoil",
    visual = { charge = { style = "stones", duration = 0.60 }, style = "self", motion = "self", aura = "FX_Shield", duration = 0.50, sound = "Sound\\Spells\\earthshield_impact_base.ogg" },
})
RegisterMove("quaking_charge", {
    name = "Quaking Charge", type = "earth", category = "physical", power = 47, accuracy = 88, manaCost = 14,
    description = "A stunning charge that slows its user afterward.", effect = "stun_self_slow", effectChance = 0.25,
    visual = { charge = { style = "stones", duration = 0.58 }, style = "contact", motion = "lunge", impact = "Impact_Earth", sound = "Sound\\Spells\\thunderclap.ogg" },
})
RegisterMove("magnet_drain", {
    name = "Magnet Drain", type = "earth", category = "special", power = 18, accuracy = 98, manaCost = 5,
    description = "Pulls up to 8 MP from the target.", effect = "mana_steal",
    visual = { charge = { style = "static", duration = 0.42 }, style = "projectile", projectile = "FX_ShockOrb", impact = "Impact_Earth", travel = 0.28, arc = 12, sound = "Sound\\Spells\\arcanemissileimpact1a.ogg" },
})
RegisterMove("overclock", {
    name = "Overclock", type = "earth", category = "status", accuracy = 100, manaCost = 9,
    description = "Raises attack and speed, but costs health each round.", effect = "overclock",
    visual = { charge = { style = "static", duration = 0.52 }, style = "self", motion = "self", aura = "FX_Howl", duration = 0.48, sound = "Sound\\Spells\\lightningboltimpact.ogg" },
})
RegisterMove("repair_cycle", {
    name = "Repair Cycle", type = "earth", category = "status", accuracy = 100, manaCost = 11,
    description = "Repairs 30% health and slows the user.", effect = "heal_self_slow",
    visual = { charge = { style = "stones", duration = 0.60 }, style = "self", motion = "self", aura = "FX_Heal", duration = 0.56, sound = "Sound\\Spells\\earthshield_impact_base.ogg" },
})
RegisterMove("gear_grind", {
    name = "Gear Grind", type = "earth", category = "physical", power = 14, accuracy = 92, manaCost = 12,
    description = "A three-hit mechanical assault.", effect = "multi_hit_3",
    visual = { charge = { style = "stones", duration = 0.34 }, style = "contact", motion = "flail", impact = "Impact_Earth", sound = "Sound\\Spells\\thunderclap.ogg" },
})
RegisterMove("mana_siphon", {
    name = "Mana Siphon", type = "storm", category = "special", power = 14, accuracy = 100, manaCost = 3,
    description = "Steals 6 MP, or 10% of the target's maximum MP when larger.", effect = "mana_steal",
    visual = { charge = { style = "prism", duration = 0.44 }, style = "projectile", projectile = "FX_ShockOrb", impact = "Impact_Storm", travel = 0.29, arc = 16, sound = "Sound\\Spells\\arcanemissileimpact1a.ogg" },
})
RegisterMove("arcane_surge", {
    name = "Arcane Surge", type = "storm", category = "special", power = 18, accuracy = 98, manaCost = 7,
    description = "Power scales from 18 to 34 with the user's current MP.", effect = "mana_power",
    visual = { charge = { style = "prism", duration = 0.50 }, style = "projectile", projectile = "FX_ShockOrb", impact = "Impact_Storm", travel = 0.30, arc = 24, sound = "Sound\\Spells\\arcanemissileimpact1a.ogg" },
})
RegisterMove("prism_burst", {
    name = "Prism Burst", type = "storm", category = "special", power = 38, accuracy = 94, manaCost = 12,
    description = "Shifts to an advantageous damage type.", effect = "adaptive_type",
    visual = { charge = { style = "prism", duration = 0.62 }, style = "projectile", projectile = "FX_ShockOrb", impact = "Impact_Storm", travel = 0.34, arc = 28, sound = "Sound\\Spells\\arcanemissileimpact1a.ogg" },
})
RegisterMove("overflow", {
    name = "Overflow", type = "storm", category = "special", power = 54, accuracy = 88, manaCost = 16,
    description = "A huge discharge that refunds 5 MP while the user remains above half MP.", effect = "mana_refund",
    visual = { charge = { style = "prism", duration = 0.72 }, style = "projectile", projectile = "FX_ShockOrb", impact = "Impact_Storm", travel = 0.34, arc = 30, sound = "Sound\\Spells\\lightningboltimpact.ogg" },
})
RegisterMove("static_net", {
    name = "Static Net", type = "storm", category = "special", power = 16, accuracy = 98, manaCost = 6,
    description = "A crackling snare with a 40% paralysis chance.", effect = "paralysis", effectChance = 0.40,
    visual = { charge = { style = "static", duration = 0.44 }, style = "projectile", projectile = "FX_Spark", impact = "Impact_Storm", travel = 0.27, arc = 10, sound = "Sound\\Spells\\lightningboltimpact.ogg" },
})
RegisterMove("tailwind", {
    name = "Tailwind", type = "storm", category = "status", accuracy = 100, manaCost = 7,
    description = "Raises speed and grants priority to the next action.", effect = "speed_priority",
    visual = { charge = { style = "static", duration = 0.38 }, style = "self", motion = "self", aura = "FX_Howl", duration = 0.44, sound = "Sound\\Spells\\natureimpact.ogg" },
})
RegisterMove("storm_dive", {
    name = "Storm Dive", type = "storm", category = "physical", power = 40, accuracy = 94, manaCost = 12,
    description = "Becomes untargetable, then dives on the following beat.", effect = "two_turn_evade",
    visual = { charge = { style = "static", duration = 0.58 }, style = "contact", motion = "lunge", impact = "Impact_Storm", sound = "Sound\\Spells\\lightningboltimpact.ogg" },
})
RegisterMove("tempest_call", {
    name = "Tempest Call", type = "storm", category = "special", power = 46, accuracy = 90, manaCost = 14,
    description = "Calls a violent storm with a 30% paralysis chance.", effect = "paralysis", effectChance = 0.30,
    visual = { charge = { style = "static", duration = 0.68 }, style = "projectile", projectile = "FX_ShockOrb", impact = "Impact_Storm", travel = 0.34, arc = 32, sound = "Sound\\Spells\\thunderclap.ogg" },
})


-- Evolution signatures. Each uses a distinct charge/motion/impact sequence so an
-- evolved form's defining move is visually recognizable in battle.
RegisterMove("solar_pounce", {
    name = "Solar Pounce", type = "fire", category = "physical", power = 48, accuracy = 94, manaCost = 15,
    description = "Crosses the field in a solar flare with a 45% burn chance.", effect = "burn", effectChance = 0.45,
    visual = { charge = { style = "magma", duration = 0.72 }, style = "contact", motion = "lunge", impact = "Impact_Fire", duration = 0.92, sound = "Sound\\Spells\\moltenblastimpact.ogg" },
})
RegisterMove("caldera_burst", {
    name = "Caldera Burst", type = "fire", category = "special", power = 56, accuracy = 89, manaCost = 17,
    description = "A volcanic blast with a 55% burn chance that also wounds its user.", effect = "burn_recoil", effectChance = 0.55,
    visual = { charge = { style = "magma", duration = 0.84 }, style = "projectile", projectile = "FX_Fireball", impact = "Impact_Fire", travel = 0.38, arc = 38, duration = 1.04, sound = "Sound\\Spells\\moltenblastimpact.ogg" },
})
RegisterMove("permafrost_lance", {
    name = "Permafrost Lance", type = "water", category = "special", power = 48, accuracy = 93, manaCost = 15,
    description = "A compressed ice lance with a 50% chance to freeze for one turn.", effect = "freeze", effectChance = 0.50, effectTurns = 1,
    visual = { charge = { style = "bubbles", duration = 0.74 }, style = "projectile", projectile = "FX_WaterArc", impact = "Impact_Water", travel = 0.34, arc = 5, duration = 0.96, sound = "Sound\\Spells\\icenuke_impact.ogg" },
})
RegisterMove("monsoon_bulwark", {
    name = "Monsoon Bulwark", type = "water", category = "status", accuracy = 100, manaCost = 14,
    description = "Cures burn and raises a reinforced shield for three turns.", effect = "shield_cure_burn", effectTurns = 3,
    visual = { charge = { style = "ripple", duration = 0.80 }, style = "self", motion = "self", aura = "FX_Foam", duration = 0.96, sound = "Sound\\Spells\\waterelemental_impact_base.ogg" },
})
RegisterMove("toxic_crescendo", {
    name = "Toxic Crescendo", type = "nature", category = "physical", power = 18, accuracy = 94, manaCost = 15,
    description = "A blinding three-strike mantis combination.", effect = "multi_hit_3",
    visual = { charge = { style = "sap", duration = 0.46 }, style = "contact", motion = "flail", impact = "Impact_Nature", duration = 1.02, sound = "Sound\\Spells\\bestowdiseaseimpact.ogg" },
})
RegisterMove("eclipse_dream", {
    name = "Eclipse Dream", type = "nature", category = "special", power = 52, accuracy = 92, manaCost = 16,
    description = "Moonlit dreamfire that pierces shields while the target sleeps.", effect = "sleep_pierce",
    visual = { charge = { style = "prism", duration = 0.86 }, style = "projectile", projectile = "FX_Spores", impact = "Impact_Nature", travel = 0.42, arc = 42, duration = 1.08, sound = "Sound\\Spells\\sleepimpact.ogg" },
})
RegisterMove("dune_cataclysm", {
    name = "Dune Cataclysm", type = "earth", category = "physical", power = 58, accuracy = 87, manaCost = 17,
    description = "A fortress-breaking charge with a 40% stun chance that slows the user.", effect = "stun_self_slow", effectChance = 0.40,
    visual = { charge = { style = "stones", duration = 0.90 }, style = "contact", motion = "lunge", impact = "Impact_Earth", duration = 1.10, sound = "Sound\\Spells\\thunderclap.ogg" },
})
RegisterMove("rewind_cycle", {
    name = "Rewind Cycle", type = "earth", category = "status", accuracy = 100, manaCost = 14,
    description = "Rewinds ailments and raises a reinforced shield for three turns.", effect = "cure_shield", effectTurns = 3,
    visual = { charge = { style = "static", duration = 0.88 }, style = "self", motion = "self", aura = "FX_Shield", duration = 1.04, sound = "Sound\\Spells\\arcanemissileimpact1a.ogg" },
})
RegisterMove("prismatic_nova", {
    name = "Prismatic Nova", type = "storm", category = "special", power = 54, accuracy = 93, manaCost = 17,
    description = "A nova that changes element to exploit its target's weakness.", effect = "adaptive_type",
    visual = { charge = { style = "prism", duration = 0.94 }, style = "projectile", projectile = "FX_ShockOrb", impact = "Impact_Storm", travel = 0.40, arc = 48, duration = 1.14, sound = "Sound\\Spells\\arcanemissileimpact1a.ogg" },
})
RegisterMove("skybreaker", {
    name = "Skybreaker", type = "storm", category = "physical", power = 52, accuracy = 92, manaCost = 16,
    description = "Vanishes into the cloud layer, then crashes down on the following turn.", effect = "two_turn_evade",
    visual = { charge = { style = "static", duration = 0.90 }, style = "contact", motion = "lunge", impact = "Impact_Storm", duration = 1.08, sound = "Sound\\Spells\\lightningboltimpact.ogg" },
})

-- Evolution-stage signatures. Each form has its own combat role, move,
-- presentation sequence, and permanent passive rather than being a cosmetic fork.
RegisterMove("magma_aegis", {
    name = "Magma Aegis", type = "fire", category = "status", accuracy = 100, manaCost = 14,
    description = "Raises a molten shield for three turns; contact may burn the attacker.", effect = "ember_ward", effectTurns = 3,
    visual = { charge = { style = "magma", duration = 0.86 }, style = "self", motion = "self", aura = "FX_Shield", duration = 1.04, sound = "Sound\\Spells\\moltenblastimpact.ogg" },
})
RegisterMove("wildfire_rend", {
    name = "Wildfire Rend", type = "fire", category = "physical", power = 50, accuracy = 93, manaCost = 15,
    description = "A racing flame-claw strike with a 50% burn chance.", effect = "burn", effectChance = 0.50, effectTurns = 3,
    visual = { charge = { style = "ember", duration = 0.58 }, style = "contact", motion = "flail", impact = "Impact_Fire", duration = 0.98, sound = "Sound\\Spells\\fireballimpacta.ogg" },
})
RegisterMove("riptide_reversal", {
    name = "Riptide Reversal", type = "water", category = "special", power = 46, accuracy = 94, manaCost = 15,
    description = "Turns the foe's force into a riptide and drains 50% of damage dealt.", effect = "drain", drainPercent = 0.50,
    visual = { charge = { style = "ripple", duration = 0.76 }, style = "projectile", projectile = "FX_WaterArc", impact = "Impact_Water", travel = 0.40, arc = 46, duration = 1.06, sound = "Sound\\Spells\\waterelemental_impact_base.ogg" },
})
RegisterMove("reef_restoration", {
    name = "Reef Restoration", type = "water", category = "status", accuracy = 100, manaCost = 14,
    description = "Calls restorative reefwater to recover 42 health.", effect = "heal", healPower = 42,
    visual = { charge = { style = "bubbles", duration = 0.84 }, style = "self", motion = "self", aura = "FX_Heal", duration = 1.04, sound = "Sound\\Spells\\waterelemental_impact_base.ogg" },
})
RegisterMove("bramble_stampede", {
    name = "Bramble Stampede", type = "nature", category = "physical", power = 48, accuracy = 94, manaCost = 15,
    description = "A thorn-wreathed rush with a 55% poison chance.", effect = "poison", effectChance = 0.55,
    visual = { charge = { style = "sap", duration = 0.70 }, style = "contact", motion = "lunge", impact = "Impact_Nature", duration = 1.02, sound = "Sound\\Spells\\bestowdiseaseimpact.ogg" },
})
RegisterMove("verdant_renewal", {
    name = "Verdant Renewal", type = "nature", category = "status", accuracy = 100, manaCost = 14,
    description = "Cleanses ailments and grows a protective canopy for three turns.", effect = "cure_shield", effectTurns = 3,
    visual = { charge = { style = "spores", duration = 0.88 }, style = "self", motion = "self", aura = "FX_Heal", duration = 1.08, sound = "Sound\\Spells\\entanglingroots.ogg" },
})
RegisterMove("monolith_crush", {
    name = "Monolith Crush", type = "earth", category = "physical", power = 60, accuracy = 86, manaCost = 17,
    description = "A mountain-heavy impact with a 45% stun chance that slows its user.", effect = "stun_self_slow", effectChance = 0.45,
    visual = { charge = { style = "stones", duration = 0.94 }, style = "contact", motion = "lunge", impact = "Impact_Earth", duration = 1.14, sound = "Sound\\Spells\\thunderclap.ogg" },
})
RegisterMove("faultline_flurry", {
    name = "Faultline Flurry", type = "earth", category = "physical", power = 18, accuracy = 94, manaCost = 15,
    description = "Splits the ground with three rapid fault-line strikes.", effect = "multi_hit_3",
    visual = { charge = { style = "mud", duration = 0.56 }, style = "contact", motion = "flail", impact = "Impact_Earth", duration = 1.04, sound = "Sound\\Spells\\earthshield_impact_base.ogg" },
})
RegisterMove("thunder_maul", {
    name = "Thunder Maul", type = "storm", category = "physical", power = 50, accuracy = 93, manaCost = 16,
    description = "A lightning-charged maul with a 50% paralysis chance.", effect = "paralysis", effectChance = 0.50,
    visual = { charge = { style = "static", duration = 0.74 }, style = "contact", motion = "lunge", impact = "Impact_Storm", duration = 1.02, sound = "Sound\\Spells\\lightningboltimpact.ogg" },
})
RegisterMove("ion_tempest", {
    name = "Ion Tempest", type = "storm", category = "special", power = 56, accuracy = 90, manaCost = 17,
    description = "Releases a focused ion storm and refunds 8 MP while cast above half mana.", effect = "mana_refund", manaRestore = 8,
    visual = { charge = { style = "prism", duration = 0.92 }, style = "projectile", projectile = "FX_ShockOrb", impact = "Impact_Storm", travel = 0.42, arc = 52, duration = 1.14, sound = "Sound\\Spells\\lightningboltimpact.ogg" },
})

-- Classic family signatures.
RegisterMove("moonlit_pounce", {
    name = "Moonlit Pounce", type = "nature", category = "physical", power = 30, accuracy = 96, manaCost = 8,
    description = "A silver-green hunting leap guided by moonlight.",
    visual = { charge = { style = "prism", duration = 0.34 }, style = "contact", motion = "lunge", impact = "Impact_Nature", travel = 0.22, arc = 8, sound = "Sound\\Spells\\natureimpact.ogg" },
})
RegisterMove("obsidian_cinder", {
    name = "Obsidian Cinder", type = "fire", category = "special", power = 28, accuracy = 93, manaCost = 8,
    description = "Spits volcanic glass with a 35% chance to burn.", effect = "burn", effectChance = 0.35,
    visual = { charge = { style = "magma", duration = 0.46 }, style = "projectile", projectile = "FX_Rock", impact = "Impact_Fire", travel = 0.31, arc = 28, sound = "Sound\\Spells\\moltenblastimpact.ogg" },
})
RegisterMove("plague_bite", {
    name = "Plague Bite", type = "nature", category = "physical", power = 25, accuracy = 96, manaCost = 7,
    description = "An infected bite with a 40% chance to poison.", effect = "poison", effectChance = 0.40,
    visual = { charge = { style = "spores", duration = 0.30 }, style = "contact", motion = "lunge", impact = "Impact_Nature", travel = 0.20, arc = 0, sound = "Sound\\Spells\\bestowdiseaseimpact.ogg" },
})
RegisterMove("shell_surge", {
    name = "Shell Surge", type = "water", category = "physical", power = 28, accuracy = 95, manaCost = 8,
    description = "A foam-wreathed charge with a 40% chance to slow.", effect = "slow", effectChance = 0.40, effectTurns = 2,
    visual = { charge = { style = "bubbles", duration = 0.38 }, style = "contact", motion = "lunge", impact = "Impact_Water", travel = 0.24, arc = 4, sound = "Sound\\Spells\\waterelemental_impact_base.ogg" },
})
RegisterMove("starfall_rend", {
    name = "Starfall Rend", type = "storm", category = "physical", power = 52, accuracy = 92, manaCost = 16,
    description = "Rends through falling starlight with a 40% paralysis chance.", effect = "paralysis", effectChance = 0.40,
    visual = { charge = { style = "prism", duration = 0.70 }, style = "contact", motion = "lunge", projectile = "FX_ShockOrb", impact = "Impact_Storm", travel = 0.26, arc = 42, sound = "Sound\\Spells\\lightningboltimpact.ogg" },
})
RegisterMove("eclipse_stalk", {
    name = "Eclipse Stalk", type = "nature", category = "physical", power = 44, accuracy = 100, manaCost = 14,
    description = "Vanishes for one turn, then strikes from the eclipsed dark.", effect = "two_turn_evade",
    visual = { charge = { style = "spores", duration = 0.78 }, style = "contact", motion = "lunge", impact = "Impact_Nature", travel = 0.18, arc = 0, sound = "Sound\\Spells\\sleepimpact.ogg" },
})
RegisterMove("blackrock_aegis", {
    name = "Blackrock Aegis", type = "earth", category = "status", accuracy = 100, manaCost = 14,
    description = "Cleanses ailments and raises a three-turn volcanic shield.", effect = "cure_shield", effectTurns = 3,
    visual = { charge = { style = "stones", duration = 0.72 }, style = "self", motion = "self", aura = "FX_Shield", duration = 0.72, sound = "Sound\\Spells\\earthshield_impact_base.ogg" },
})
RegisterMove("dragonfire_dive", {
    name = "Dragonfire Dive", type = "fire", category = "physical", power = 54, accuracy = 92, manaCost = 16,
    description = "A blazing aerial dive with a 55% burn chance.", effect = "burn", effectChance = 0.55, effectTurns = 3,
    visual = { charge = { style = "ember", duration = 0.62 }, style = "contact", motion = "lunge", projectile = "FX_Fireball", impact = "Impact_Fire", travel = 0.30, arc = 56, sound = "Sound\\Spells\\fireballimpacta.ogg" },
})
RegisterMove("blightstorm", {
    name = "Blightstorm", type = "nature", category = "special", power = 48, accuracy = 93, manaCost = 15,
    description = "A spiraling plague cloud with a 60% poison chance.", effect = "poison", effectChance = 0.60,
    visual = { charge = { style = "spores", duration = 0.74 }, style = "projectile", projectile = "FX_Spores", impact = "Impact_Nature", travel = 0.40, arc = 48, sound = "Sound\\Spells\\bestowdiseaseimpact.ogg" },
})
RegisterMove("carrion_feast", {
    name = "Carrion Feast", type = "nature", category = "special", power = 44, accuracy = 94, manaCost = 15,
    description = "Consumes lingering life and drains 75% of damage dealt.", effect = "drain", drainPercent = 0.75,
    visual = { charge = { style = "sap", duration = 0.66 }, style = "projectile", projectile = "FX_Sap", impact = "Impact_Nature", travel = 0.34, arc = 10, sound = "Sound\\Spells\\entanglingroots.ogg" },
})
RegisterMove("abyssal_pincer", {
    name = "Abyssal Pincer", type = "water", category = "physical", power = 55, accuracy = 90, manaCost = 16,
    description = "A crushing deep-sea grip with a 35% stun chance.", effect = "stun", effectChance = 0.35, effectTurns = 1,
    visual = { charge = { style = "ripple", duration = 0.68 }, style = "contact", motion = "lunge", impact = "Impact_Water", travel = 0.24, arc = 0, sound = "Sound\\Spells\\waterelemental_impact_base.ogg" },
})
RegisterMove("thunder_carapace", {
    name = "Thunder Carapace", type = "storm", category = "status", accuracy = 100, manaCost = 14,
    description = "Raises a crackling shell that punishes contact for three turns.", effect = "contact_recoil", effectTurns = 3,
    visual = { charge = { style = "static", duration = 0.70 }, style = "self", motion = "self", aura = "FX_Shield", duration = 0.66, sound = "Sound\\Spells\\lightningboltimpact.ogg" },
})

-- The Burning Crusade family signatures.
RegisterMove("nether_claw", {
    name = "Nether Claw", type = "storm", category = "special", power = 24, accuracy = 97, manaCost = 7,
    description = "A phase-cut that steals up to 8 MP.", effect = "mana_steal", manaRestore = 8,
    visual = { charge = { style = "prism", duration = 0.42 }, style = "projectile", projectile = "FX_ShockOrb", impact = "Impact_Storm", travel = 0.24, arc = 6, sound = "Sound\\Spells\\arcanemissileimpact1a.ogg" },
})
RegisterMove("soporific_spores", {
    name = "Soporific Spores", type = "nature", category = "status", accuracy = 88, manaCost = 10,
    description = "Drifts over the foe and puts it to sleep for one to three turns.", effect = "sleep",
    visual = { charge = { style = "spores", duration = 0.68 }, style = "projectile", projectile = "FX_Spores", impact = "Impact_Nature", travel = 0.38, arc = 36, sound = "Sound\\Spells\\sleepimpact.ogg" },
})
RegisterMove("fel_gore", {
    name = "Fel Gore", type = "fire", category = "physical", power = 34, accuracy = 91, manaCost = 10,
    description = "A fel-charged gore with burn chance and recoil.", effect = "burn_recoil", effectChance = 0.35,
    visual = { charge = { style = "magma", duration = 0.50 }, style = "contact", motion = "lunge", impact = "Impact_Fire", travel = 0.22, arc = 0, sound = "Sound\\Spells\\moltenblastimpact.ogg" },
})
RegisterMove("netherstep", {
    name = "Netherstep", type = "storm", category = "physical", power = 48, accuracy = 100, manaCost = 15,
    description = "Phases away for one turn before striking from behind.", effect = "two_turn_evade",
    visual = { charge = { style = "prism", duration = 0.82 }, style = "contact", motion = "lunge", impact = "Impact_Storm", travel = 0.16, arc = 0, sound = "Sound\\Spells\\arcanemissileimpact1a.ogg" },
})
RegisterMove("void_siphon", {
    name = "Void Siphon", type = "storm", category = "special", power = 42, accuracy = 95, manaCost = 14,
    description = "Tears open a void thread and steals up to 14 MP.", effect = "mana_steal", manaRestore = 14,
    visual = { charge = { style = "prism", duration = 0.76 }, style = "projectile", projectile = "FX_ShockOrb", impact = "Impact_Storm", travel = 0.40, arc = 18, sound = "Sound\\Spells\\arcanemissileimpact1a.ogg" },
})
RegisterMove("fungal_rebirth", {
    name = "Fungal Rebirth", type = "nature", category = "status", accuracy = 100, manaCost = 15,
    description = "Sheds old growth, cleanses ailments, and raises a three-turn shield.", effect = "cure_shield", effectTurns = 3,
    visual = { charge = { style = "spores", duration = 0.82 }, style = "self", motion = "self", aura = "FX_Heal", duration = 0.74, sound = "Sound\\Spells\\natureimpact.ogg" },
})
RegisterMove("phosphor_dream", {
    name = "Phosphor Dream", type = "nature", category = "special", power = 45, accuracy = 92, manaCost = 15,
    description = "May turn an existing ailment into sleep.", effect = "conditional_sleep", effectChance = 0.40,
    visual = { charge = { style = "prism", duration = 0.78 }, style = "projectile", projectile = "FX_Spores", impact = "Impact_Nature", travel = 0.36, arc = 44, sound = "Sound\\Spells\\sleepimpact.ogg" },
})
RegisterMove("felstorm_charge", {
    name = "Felstorm Charge", type = "fire", category = "physical", power = 58, accuracy = 88, manaCost = 17,
    description = "A brutal fel charge that may stun and always slows its user.", effect = "stun_self_slow", effectChance = 0.45, effectTurns = 1,
    visual = { charge = { style = "magma", duration = 0.74 }, style = "contact", motion = "lunge", projectile = "FX_Fireball", impact = "Impact_Fire", travel = 0.28, arc = 18, sound = "Sound\\Spells\\thunderclap.ogg" },
})
RegisterMove("adamant_guard", {
    name = "Adamant Guard", type = "earth", category = "status", accuracy = 100, manaCost = 14,
    description = "Locks into an adamant stance and shields for four turns.", effect = "shield", effectTurns = 4,
    visual = { charge = { style = "stones", duration = 0.78 }, style = "self", motion = "self", aura = "FX_Shield", duration = 0.78, sound = "Sound\\Spells\\earthshield_impact_base.ogg" },
})

-- Wrath of the Lich King family signatures.
RegisterMove("frostbreath", {
    name = "Frostbreath", type = "water", category = "special", power = 30, accuracy = 94, manaCost = 9,
    description = "A proto-drake exhale with a 30% freeze chance.", effect = "freeze", effectChance = 0.30, effectTurns = 1,
    visual = { charge = { style = "bubbles", duration = 0.52 }, style = "projectile", projectile = "FX_Steam", impact = "Impact_Water", travel = 0.34, arc = 22, sound = "Sound\\Spells\\icenuke_impact.ogg" },
})
RegisterMove("rune_slam", {
    name = "Rune Slam", type = "earth", category = "physical", power = 32, accuracy = 93, manaCost = 9,
    description = "A runic paw-slam with a 25% stun chance.", effect = "stun", effectChance = 0.25, effectTurns = 1,
    visual = { charge = { style = "prism", duration = 0.48 }, style = "contact", motion = "lunge", impact = "Impact_Earth", travel = 0.22, arc = 0, sound = "Sound\\Spells\\thunderclap.ogg" },
})
RegisterMove("grave_chill", {
    name = "Grave Chill", type = "water", category = "special", power = 28, accuracy = 96, manaCost = 8,
    description = "A deathly gust that always slows for two turns.", effect = "slow", effectChance = 1, effectTurns = 2,
    visual = { charge = { style = "spores", duration = 0.46 }, style = "projectile", projectile = "FX_Steam", impact = "Impact_Water", travel = 0.32, arc = 30, sound = "Sound\\Spells\\icenuke_impact.ogg" },
})
RegisterMove("rime_tempest", {
    name = "Rime Tempest", type = "water", category = "special", power = 54, accuracy = 92, manaCost = 17,
    description = "A spiraling blizzard with a 55% freeze chance.", effect = "freeze", effectChance = 0.55, effectTurns = 1,
    visual = { charge = { style = "bubbles", duration = 0.82 }, style = "projectile", projectile = "FX_WaterArc", impact = "Impact_Water", travel = 0.42, arc = 58, sound = "Sound\\Spells\\icenuke_impact.ogg" },
})
RegisterMove("glacial_fortress", {
    name = "Glacial Fortress", type = "water", category = "status", accuracy = 100, manaCost = 15,
    description = "Cures burn and raises a four-turn wall of ice.", effect = "shield_cure_burn", effectTurns = 4,
    visual = { charge = { style = "ripple", duration = 0.82 }, style = "self", motion = "self", aura = "FX_Shield", duration = 0.80, sound = "Sound\\Spells\\icenuke_impact.ogg" },
})
RegisterMove("runequake", {
    name = "Runequake", type = "earth", category = "physical", power = 58, accuracy = 89, manaCost = 17,
    description = "Detonates carved runes with a 45% stun chance.", effect = "stun", effectChance = 0.45, effectTurns = 1,
    visual = { charge = { style = "prism", duration = 0.78 }, style = "contact", motion = "lunge", projectile = "FX_Rock", impact = "Impact_Earth", travel = 0.26, arc = 12, sound = "Sound\\Spells\\thunderclap.ogg" },
})
RegisterMove("stormscript", {
    name = "Stormscript", type = "storm", category = "special", power = 50, accuracy = 94, manaCost = 16,
    description = "Writes a lightning rune and refunds 8 MP when cast from a healthy mana reserve.", effect = "mana_refund", manaRestore = 8,
    visual = { charge = { style = "static", duration = 0.86 }, style = "projectile", projectile = "FX_ShockOrb", impact = "Impact_Storm", travel = 0.38, arc = 54, sound = "Sound\\Spells\\lightningboltimpact.ogg" },
})
RegisterMove("soul_harvest", {
    name = "Soul Harvest", type = "nature", category = "special", power = 48, accuracy = 93, manaCost = 16,
    description = "Reaps loose spirit and drains 80% of damage dealt.", effect = "drain", drainPercent = 0.80,
    visual = { charge = { style = "prism", duration = 0.80 }, style = "projectile", projectile = "FX_Sap", impact = "Impact_Nature", travel = 0.38, arc = 40, sound = "Sound\\Spells\\bestowdiseaseimpact.ogg" },
})
RegisterMove("tomb_ward", {
    name = "Tomb Ward", type = "earth", category = "status", accuracy = 100, manaCost = 15,
    description = "Cleanses ailments and raises a four-turn funerary ward.", effect = "cure_shield", effectTurns = 4,
    visual = { charge = { style = "stones", duration = 0.84 }, style = "self", motion = "self", aura = "FX_Shield", duration = 0.82, sound = "Sound\\Spells\\earthshield_impact_base.ogg" },
})

-- Kalimdor zone-family signatures. Every registered battlefield zone owns one
-- base family, level-28 intermediate form, and level-60 final form.
RegisterMove("forest_glimmer", {
    name = "Forest Glimmer", type = "nature", category = "special", power = 26, accuracy = 97, manaCost = 7,
    description = "A Ashenvale signature that slows the target.", effect = "speed_down", effectChance = 0.35, effectTurns = 2,
    visual = { charge = { style = "spores", duration = 0.34 }, style = "projectile", projectile = "FX_Sap", impact = "Impact_Nature", travel = 0.22, arc = 8, sound = "Sound\\Spells\\natureimpact.ogg" },
})
RegisterMove("astral_barrage", {
    name = "Astral Barrage", type = "storm", category = "special", power = 50, accuracy = 93, manaCost = 16,
    description = "A Ashenvale signature that returns mana while cast from a healthy reserve.", effect = "mana_refund", manaRestore = 6,
    visual = { charge = { style = "static", duration = 0.40 }, style = "projectile", projectile = "FX_ShockOrb", impact = "Impact_Storm", travel = 0.25, arc = 16, sound = "Sound\\Spells\\lightningboltimpact.ogg" },
})
RegisterMove("sentinel_grove", {
    name = "Sentinel Grove", type = "nature", category = "status", accuracy = 100, manaCost = 15,
    description = "A Ashenvale signature that cleanses ailments and raises a protective ward.", effect = "cure_shield", effectTurns = 4,
    visual = { charge = { style = "spores", duration = 0.46 }, style = "self", motion = "self", aura = "FX_Shield", duration = 0.62, sound = "Sound\\Spells\\natureimpact.ogg" },
})
RegisterMove("ley_surge", {
    name = "Ley Surge", type = "storm", category = "special", power = 28, accuracy = 96, manaCost = 8,
    description = "A Azshara signature that steals mana from the target.", effect = "mana_steal", manaRestore = 6,
    visual = { charge = { style = "static", duration = 0.52 }, style = "projectile", projectile = "FX_ShockOrb", impact = "Impact_Storm", travel = 0.31, arc = 32, sound = "Sound\\Spells\\lightningboltimpact.ogg" },
})
RegisterMove("arcane_undertow", {
    name = "Arcane Undertow", type = "water", category = "special", power = 50, accuracy = 93, manaCost = 16,
    description = "A Azshara signature that drains part of the damage as health.", effect = "drain", drainPercent = 0.60,
    visual = { charge = { style = "ripple", duration = 0.58 }, style = "projectile", projectile = "FX_WaterArc", impact = "Impact_Water", travel = 0.34, arc = 40, sound = "Sound\\Spells\\watershieldimpact.ogg" },
})
RegisterMove("shattered_leyline", {
    name = "Shattered Leyline", type = "storm", category = "special", power = 54, accuracy = 91, manaCost = 17,
    description = "A Azshara signature that changes element to exploit the target.", effect = "adaptive_type",
    visual = { charge = { style = "static", duration = 0.64 }, style = "projectile", projectile = "FX_ShockOrb", impact = "Impact_Storm", travel = 0.22, arc = 48, sound = "Sound\\Spells\\lightningboltimpact.ogg" },
})
RegisterMove("naaru_prism", {
    name = "Naaru Prism", type = "earth", category = "status", accuracy = 100, manaCost = 10,
    description = "A Azuremyst Isle signature that cures Burn and raises a shield.", effect = "shield_cure_burn", effectTurns = 2,
    visual = { charge = { style = "stones", duration = 0.70 }, style = "self", motion = "self", aura = "FX_Shield", duration = 0.62, sound = "Sound\\Spells\\earthshield_impact_base.ogg" },
})
RegisterMove("exodar_radiance", {
    name = "Exodar Radiance", type = "nature", category = "status", accuracy = 100, manaCost = 15,
    description = "A Azuremyst Isle signature that restores health.", effect = "heal", healPower = 44,
    visual = { charge = { style = "spores", duration = 0.34 }, style = "self", motion = "self", aura = "FX_Heal", duration = 0.62, sound = "Sound\\Spells\\natureimpact.ogg" },
})
RegisterMove("crystal_bastion", {
    name = "Crystal Bastion", type = "earth", category = "status", accuracy = 100, manaCost = 15,
    description = "A Azuremyst Isle signature that cures Burn and raises a shield.", effect = "shield_cure_burn", effectTurns = 4,
    visual = { charge = { style = "stones", duration = 0.40 }, style = "self", motion = "self", aura = "FX_Shield", duration = 0.62, sound = "Sound\\Spells\\earthshield_impact_base.ogg" },
})
RegisterMove("crimson_spores", {
    name = "Crimson Spores", type = "nature", category = "special", power = 25, accuracy = 95, manaCost = 8,
    description = "A Bloodmyst Isle signature that may inflict Poison.", effect = "poison", effectChance = 0.45,
    visual = { charge = { style = "spores", duration = 0.46 }, style = "projectile", projectile = "FX_Sap", impact = "Impact_Nature", travel = 0.34, arc = 32, sound = "Sound\\Spells\\natureimpact.ogg" },
})
RegisterMove("corruption_bloom", {
    name = "Corruption Bloom", type = "nature", category = "special", power = 46, accuracy = 94, manaCost = 15,
    description = "A Bloodmyst Isle signature that surges in power against Poison.", effect = "poison_bonus",
    visual = { charge = { style = "spores", duration = 0.52 }, style = "projectile", projectile = "FX_Sap", impact = "Impact_Nature", travel = 0.22, arc = 40, sound = "Sound\\Spells\\natureimpact.ogg" },
})
RegisterMove("bloodmyst_frenzy", {
    name = "Bloodmyst Frenzy", type = "fire", category = "physical", power = 50, accuracy = 91, manaCost = 16,
    description = "A Bloodmyst Isle signature that may Burn but carries recoil.", effect = "burn_recoil", effectChance = 0.40,
    visual = { charge = { style = "magma", duration = 0.58 }, style = "contact", motion = "lunge", impact = "Impact_Fire", travel = 0.25, arc = 48, sound = "Sound\\Spells\\moltenblastimpact.ogg" },
})
RegisterMove("moonfall_ambush", {
    name = "Moonfall Ambush", type = "nature", category = "physical", power = 29, accuracy = 96, manaCost = 8,
    description = "A Darkshore signature that slows the target.", effect = "speed_down", effectChance = 0.35, effectTurns = 2,
    visual = { charge = { style = "spores", duration = 0.64 }, style = "contact", motion = "lunge", impact = "Impact_Nature", travel = 0.28, arc = 8, sound = "Sound\\Spells\\natureimpact.ogg" },
})
RegisterMove("blackshore_pounce", {
    name = "Blackshore Pounce", type = "nature", category = "physical", power = 46, accuracy = 94, manaCost = 15,
    description = "A Darkshore signature that evades while preparing its strike.", effect = "two_turn_evade", effectTurns = 1,
    visual = { charge = { style = "spores", duration = 0.70 }, style = "contact", motion = "lunge", impact = "Impact_Nature", travel = 0.31, arc = 16, sound = "Sound\\Spells\\natureimpact.ogg" },
})
RegisterMove("lunar_riptide", {
    name = "Lunar Riptide", type = "water", category = "special", power = 48, accuracy = 93, manaCost = 15,
    description = "A Darkshore signature that drains part of the damage as health.", effect = "drain", drainPercent = 0.55,
    visual = { charge = { style = "ripple", duration = 0.34 }, style = "projectile", projectile = "FX_WaterArc", impact = "Impact_Water", travel = 0.34, arc = 24, sound = "Sound\\Spells\\watershieldimpact.ogg" },
})
RegisterMove("dust_trample", {
    name = "Dust Trample", type = "earth", category = "physical", power = 30, accuracy = 94, manaCost = 8,
    description = "A Desolace signature that slows the target.", effect = "speed_down", effectChance = 0.45, effectTurns = 2,
    visual = { charge = { style = "stones", duration = 0.40 }, style = "contact", motion = "lunge", impact = "Impact_Earth", travel = 0.22, arc = 32, sound = "Sound\\Spells\\earthshield_impact_base.ogg" },
})
RegisterMove("desolation_quake", {
    name = "Desolation Quake", type = "earth", category = "physical", power = 58, accuracy = 88, manaCost = 17,
    description = "A Desolace signature that may Stun but slows the user.", effect = "stun_self_slow", effectChance = 0.45, effectTurns = 1,
    visual = { charge = { style = "stones", duration = 0.46 }, style = "contact", motion = "lunge", impact = "Impact_Earth", travel = 0.25, arc = 40, sound = "Sound\\Spells\\earthshield_impact_base.ogg" },
})
RegisterMove("ancestral_stampede", {
    name = "Ancestral Stampede", type = "nature", category = "physical", power = 48, accuracy = 93, manaCost = 15,
    description = "A Desolace signature that drains part of the damage as health.", effect = "drain", drainPercent = 0.45,
    visual = { charge = { style = "spores", duration = 0.52 }, style = "contact", motion = "lunge", impact = "Impact_Nature", travel = 0.28, arc = 48, sound = "Sound\\Spells\\natureimpact.ogg" },
})
RegisterMove("durotar_sting", {
    name = "Durotar Sting", type = "earth", category = "physical", power = 27, accuracy = 97, manaCost = 7,
    description = "A Durotar signature that may inflict Poison.", effect = "poison", effectChance = 0.40,
    visual = { charge = { style = "stones", duration = 0.58 }, style = "contact", motion = "lunge", impact = "Impact_Earth", travel = 0.31, arc = 8, sound = "Sound\\Spells\\earthshield_impact_base.ogg" },
})
RegisterMove("razorwind_sting", {
    name = "Razorwind Sting", type = "earth", category = "physical", power = 17, accuracy = 94, manaCost = 15,
    description = "A Durotar signature that hits up to three times.", effect = "multi_hit_3",
    visual = { charge = { style = "stones", duration = 0.64 }, style = "contact", motion = "lunge", impact = "Impact_Earth", travel = 0.34, arc = 16, sound = "Sound\\Spells\\earthshield_impact_base.ogg" },
})
RegisterMove("red_dust_venom", {
    name = "Red Dust Venom", type = "nature", category = "special", power = 45, accuracy = 94, manaCost = 15,
    description = "A Durotar signature that surges in power against Poison.", effect = "poison_bonus",
    visual = { charge = { style = "spores", duration = 0.70 }, style = "projectile", projectile = "FX_Sap", impact = "Impact_Nature", travel = 0.22, arc = 24, sound = "Sound\\Spells\\natureimpact.ogg" },
})
RegisterMove("bog_belch", {
    name = "Bog Belch", type = "water", category = "special", power = 24, accuracy = 97, manaCost = 7,
    description = "A Dustwallow Marsh signature that lowers the target's accuracy.", effect = "accuracy_down", effectTurns = 2,
    visual = { charge = { style = "ripple", duration = 0.34 }, style = "projectile", projectile = "FX_WaterArc", impact = "Impact_Water", travel = 0.25, arc = 32, sound = "Sound\\Spells\\watershieldimpact.ogg" },
})
RegisterMove("witch_hill_wave", {
    name = "Witch Hill Wave", type = "water", category = "special", power = 44, accuracy = 94, manaCost = 15,
    description = "A Dustwallow Marsh signature that drains more effectively through Sleep.", effect = "sleep_drain", drainPercent = 0.50,
    visual = { charge = { style = "ripple", duration = 0.40 }, style = "projectile", projectile = "FX_WaterArc", impact = "Impact_Water", travel = 0.28, arc = 40, sound = "Sound\\Spells\\watershieldimpact.ogg" },
})
RegisterMove("theramore_mire", {
    name = "Theramore Mire", type = "nature", category = "status", accuracy = 100, manaCost = 15,
    description = "A Dustwallow Marsh signature that cleanses ailments and raises a protective ward.", effect = "cure_shield", effectTurns = 4,
    visual = { charge = { style = "spores", duration = 0.46 }, style = "self", motion = "self", aura = "FX_Shield", duration = 0.62, sound = "Sound\\Spells\\natureimpact.ogg" },
})
RegisterMove("fel_sap", {
    name = "Fel Sap", type = "nature", category = "special", power = 26, accuracy = 96, manaCost = 8,
    description = "A Felwood signature that drains part of the damage as health.", effect = "drain", drainPercent = 0.40,
    visual = { charge = { style = "spores", duration = 0.52 }, style = "projectile", projectile = "FX_Sap", impact = "Impact_Nature", travel = 0.34, arc = 8, sound = "Sound\\Spells\\natureimpact.ogg" },
})
RegisterMove("demonic_overgrowth", {
    name = "Demonic Overgrowth", type = "fire", category = "special", power = 48, accuracy = 93, manaCost = 16,
    description = "A Felwood signature that surges in power against Burn.", effect = "burn_bonus",
    visual = { charge = { style = "magma", duration = 0.58 }, style = "projectile", projectile = "FX_Fireball", impact = "Impact_Fire", travel = 0.22, arc = 16, sound = "Sound\\Spells\\moltenblastimpact.ogg" },
})
RegisterMove("cenarion_purge", {
    name = "Cenarion Purge", type = "nature", category = "status", accuracy = 100, manaCost = 15,
    description = "A Felwood signature that cleanses ailments and raises a protective ward.", effect = "cure_shield", effectTurns = 4,
    visual = { charge = { style = "spores", duration = 0.64 }, style = "self", motion = "self", aura = "FX_Shield", duration = 0.62, sound = "Sound\\Spells\\natureimpact.ogg" },
})
RegisterMove("faerie_blink", {
    name = "Faerie Blink", type = "storm", category = "special", power = 25, accuracy = 98, manaCost = 7,
    description = "A Feralas signature that lowers the target's accuracy.", effect = "accuracy_down", effectTurns = 2,
    visual = { charge = { style = "static", duration = 0.70 }, style = "projectile", projectile = "FX_ShockOrb", impact = "Impact_Storm", travel = 0.28, arc = 32, sound = "Sound\\Spells\\lightningboltimpact.ogg" },
})
RegisterMove("emerald_dreamdust", {
    name = "Emerald Dreamdust", type = "nature", category = "status", accuracy = 86, manaCost = 15,
    description = "A Feralas signature that may inflict Sleep.", effect = "sleep",
    visual = { charge = { style = "spores", duration = 0.34 }, style = "projectile", projectile = "FX_Sap", impact = "Impact_Nature", travel = 0.31, arc = 40, sound = "Sound\\Spells\\natureimpact.ogg" },
})
RegisterMove("dire_maul_prism", {
    name = "Dire Maul Prism", type = "storm", category = "special", power = 55, accuracy = 92, manaCost = 17,
    description = "A Feralas signature that changes element to exploit the target.", effect = "adaptive_type",
    visual = { charge = { style = "static", duration = 0.40 }, style = "projectile", projectile = "FX_ShockOrb", impact = "Impact_Storm", travel = 0.34, arc = 48, sound = "Sound\\Spells\\lightningboltimpact.ogg" },
})
RegisterMove("moonfire_peck", {
    name = "Moonfire Peck", type = "nature", category = "special", power = 28, accuracy = 96, manaCost = 8,
    description = "A Moonglade signature that may inflict Burn.", effect = "burn", effectChance = 0.35, effectTurns = 3,
    visual = { charge = { style = "spores", duration = 0.46 }, style = "projectile", projectile = "FX_Sap", impact = "Impact_Nature", travel = 0.22, arc = 8, sound = "Sound\\Spells\\natureimpact.ogg" },
})
RegisterMove("cenarion_moonward", {
    name = "Cenarion Moonward", type = "earth", category = "status", accuracy = 100, manaCost = 15,
    description = "A Moonglade signature that raises a damage-reducing shield.", effect = "shield", effectTurns = 4,
    visual = { charge = { style = "stones", duration = 0.52 }, style = "self", motion = "self", aura = "FX_Shield", duration = 0.62, sound = "Sound\\Spells\\earthshield_impact_base.ogg" },
})
RegisterMove("elune_starfall", {
    name = "Elune Starfall", type = "storm", category = "special", power = 18, accuracy = 94, manaCost = 16,
    description = "A Moonglade signature that hits up to three times.", effect = "multi_hit_3",
    visual = { charge = { style = "static", duration = 0.58 }, style = "projectile", projectile = "FX_ShockOrb", impact = "Impact_Storm", travel = 0.28, arc = 24, sound = "Sound\\Spells\\lightningboltimpact.ogg" },
})
RegisterMove("prairie_kick", {
    name = "Prairie Kick", type = "nature", category = "physical", power = 30, accuracy = 97, manaCost = 7,
    description = "A Mulgore signature that strikes with concentrated local power.",
    visual = { charge = { style = "spores", duration = 0.64 }, style = "contact", motion = "lunge", impact = "Impact_Nature", travel = 0.31, arc = 32, sound = "Sound\\Spells\\natureimpact.ogg" },
})
RegisterMove("sunwalk_charge", {
    name = "Sunwalk Charge", type = "fire", category = "physical", power = 49, accuracy = 94, manaCost = 15,
    description = "A Mulgore signature that may inflict Burn.", effect = "burn", effectChance = 0.45, effectTurns = 3,
    visual = { charge = { style = "magma", duration = 0.70 }, style = "contact", motion = "lunge", impact = "Impact_Fire", travel = 0.34, arc = 40, sound = "Sound\\Spells\\moltenblastimpact.ogg" },
})
RegisterMove("mesa_thunder", {
    name = "Mesa Thunder", type = "storm", category = "special", power = 50, accuracy = 93, manaCost = 16,
    description = "A Mulgore signature that may inflict Paralysis.", effect = "paralysis", effectChance = 0.45,
    visual = { charge = { style = "static", duration = 0.34 }, style = "projectile", projectile = "FX_ShockOrb", impact = "Impact_Storm", travel = 0.22, arc = 48, sound = "Sound\\Spells\\lightningboltimpact.ogg" },
})
RegisterMove("hive_nibble", {
    name = "Hive Nibble", type = "earth", category = "physical", power = 27, accuracy = 96, manaCost = 7,
    description = "A Silithus signature that may inflict Poison.", effect = "poison", effectChance = 0.35,
    visual = { charge = { style = "stones", duration = 0.40 }, style = "contact", motion = "lunge", impact = "Impact_Earth", travel = 0.25, arc = 8, sound = "Sound\\Spells\\earthshield_impact_base.ogg" },
})
RegisterMove("silithid_frenzy", {
    name = "Silithid Frenzy", type = "nature", category = "physical", power = 18, accuracy = 94, manaCost = 16,
    description = "A Silithus signature that hits up to three times.", effect = "multi_hit_3",
    visual = { charge = { style = "spores", duration = 0.46 }, style = "contact", motion = "lunge", impact = "Impact_Nature", travel = 0.28, arc = 16, sound = "Sound\\Spells\\natureimpact.ogg" },
})
RegisterMove("aqir_bulwark", {
    name = "Aqir Bulwark", type = "earth", category = "status", accuracy = 100, manaCost = 15,
    description = "A Silithus signature that burrows into protection before striking.", effect = "two_turn_protect", effectTurns = 1,
    visual = { charge = { style = "stones", duration = 0.52 }, style = "projectile", projectile = "FX_Rock", impact = "Impact_Earth", travel = 0.31, arc = 24, sound = "Sound\\Spells\\earthshield_impact_base.ogg" },
})
RegisterMove("crag_swoop", {
    name = "Crag Swoop", type = "storm", category = "physical", power = 29, accuracy = 96, manaCost = 8,
    description = "A Stonetalon Mountains signature that slows the target.", effect = "speed_down", effectChance = 0.35, effectTurns = 2,
    visual = { charge = { style = "static", duration = 0.58 }, style = "contact", motion = "lunge", impact = "Impact_Storm", travel = 0.34, arc = 32, sound = "Sound\\Spells\\lightningboltimpact.ogg" },
})
RegisterMove("talon_faultline", {
    name = "Talon Faultline", type = "earth", category = "physical", power = 54, accuracy = 90, manaCost = 17,
    description = "A Stonetalon Mountains signature that may Stun but slows the user.", effect = "stun_self_slow", effectChance = 0.40, effectTurns = 1,
    visual = { charge = { style = "stones", duration = 0.64 }, style = "contact", motion = "lunge", impact = "Impact_Earth", travel = 0.22, arc = 40, sound = "Sound\\Spells\\earthshield_impact_base.ogg" },
})
RegisterMove("peak_tempest", {
    name = "Peak Tempest", type = "storm", category = "special", power = 53, accuracy = 92, manaCost = 17,
    description = "A Stonetalon Mountains signature that may inflict Paralysis.", effect = "paralysis", effectChance = 0.45,
    visual = { charge = { style = "static", duration = 0.70 }, style = "projectile", projectile = "FX_ShockOrb", impact = "Impact_Storm", travel = 0.25, arc = 48, sound = "Sound\\Spells\\lightningboltimpact.ogg" },
})
RegisterMove("mirage_feint", {
    name = "Mirage Feint", type = "earth", category = "status", accuracy = 100, manaCost = 8,
    description = "A Tanaris signature that lowers the target's accuracy.", effect = "accuracy_down", effectTurns = 2,
    visual = { charge = { style = "stones", duration = 0.34 }, style = "projectile", projectile = "FX_Rock", impact = "Impact_Earth", travel = 0.28, arc = 8, sound = "Sound\\Spells\\earthshield_impact_base.ogg" },
})
RegisterMove("timeworn_mirage", {
    name = "Timeworn Mirage", type = "storm", category = "special", power = 46, accuracy = 94, manaCost = 15,
    description = "A Tanaris signature that evades while preparing its strike.", effect = "two_turn_evade", effectTurns = 1,
    visual = { charge = { style = "static", duration = 0.40 }, style = "projectile", projectile = "FX_ShockOrb", impact = "Impact_Storm", travel = 0.31, arc = 16, sound = "Sound\\Spells\\lightningboltimpact.ogg" },
})
RegisterMove("gadgetzan_ambush", {
    name = "Gadgetzan Ambush", type = "earth", category = "physical", power = 50, accuracy = 93, manaCost = 16,
    description = "A Tanaris signature that burrows into protection before striking.", effect = "two_turn_protect", effectTurns = 1,
    visual = { charge = { style = "stones", duration = 0.46 }, style = "contact", motion = "lunge", impact = "Impact_Earth", travel = 0.34, arc = 24, sound = "Sound\\Spells\\earthshield_impact_base.ogg" },
})
RegisterMove("bough_dive", {
    name = "Bough Dive", type = "nature", category = "physical", power = 29, accuracy = 97, manaCost = 7,
    description = "A Teldrassil signature that strikes with concentrated local power.",
    visual = { charge = { style = "spores", duration = 0.52 }, style = "contact", motion = "lunge", impact = "Impact_Nature", travel = 0.22, arc = 32, sound = "Sound\\Spells\\natureimpact.ogg" },
})
RegisterMove("shadowglen_watch", {
    name = "Shadowglen Watch", type = "nature", category = "status", accuracy = 100, manaCost = 13,
    description = "A Teldrassil signature that raises attack.", effect = "attack_buff", effectTurns = 3,
    visual = { charge = { style = "spores", duration = 0.58 }, style = "self", motion = "self", aura = "FX_Howl", duration = 0.62, sound = "Sound\\Spells\\natureimpact.ogg" },
})
RegisterMove("worldtree_dream", {
    name = "Worldtree Dream", type = "storm", category = "special", power = 52, accuracy = 93, manaCost = 16,
    description = "A Teldrassil signature that pierces shields while the target sleeps.", effect = "sleep_pierce",
    visual = { charge = { style = "static", duration = 0.64 }, style = "projectile", projectile = "FX_ShockOrb", impact = "Impact_Storm", travel = 0.28, arc = 48, sound = "Sound\\Spells\\lightningboltimpact.ogg" },
})
RegisterMove("stripe_charge", {
    name = "Stripe Charge", type = "storm", category = "physical", power = 30, accuracy = 96, manaCost = 8,
    description = "A The Barrens signature that strikes with concentrated local power.",
    visual = { charge = { style = "static", duration = 0.70 }, style = "contact", motion = "lunge", impact = "Impact_Storm", travel = 0.31, arc = 8, sound = "Sound\\Spells\\lightningboltimpact.ogg" },
})
RegisterMove("crossroads_gallop", {
    name = "Crossroads Gallop", type = "storm", category = "physical", power = 50, accuracy = 93, manaCost = 16,
    description = "A The Barrens signature that may inflict Paralysis.", effect = "paralysis", effectChance = 0.45,
    visual = { charge = { style = "static", duration = 0.34 }, style = "contact", motion = "lunge", impact = "Impact_Storm", travel = 0.34, arc = 16, sound = "Sound\\Spells\\lightningboltimpact.ogg" },
})
RegisterMove("savanna_stampede", {
    name = "Savanna Stampede", type = "earth", category = "physical", power = 54, accuracy = 91, manaCost = 17,
    description = "A The Barrens signature that may Stun the target.", effect = "stun", effectChance = 0.40, effectTurns = 1,
    visual = { charge = { style = "stones", duration = 0.40 }, style = "contact", motion = "lunge", impact = "Impact_Earth", travel = 0.22, arc = 24, sound = "Sound\\Spells\\earthshield_impact_base.ogg" },
})
RegisterMove("needle_dive", {
    name = "Needle Dive", type = "storm", category = "physical", power = 30, accuracy = 98, manaCost = 8,
    description = "A Thousand Needles signature that grants speed and action priority.", effect = "speed_priority", effectTurns = 2,
    visual = { charge = { style = "static", duration = 0.46 }, style = "contact", motion = "lunge", impact = "Impact_Storm", travel = 0.25, arc = 32, sound = "Sound\\Spells\\lightningboltimpact.ogg" },
})
RegisterMove("sky_lash", {
    name = "Sky Lash", type = "storm", category = "special", power = 49, accuracy = 94, manaCost = 15,
    description = "A Thousand Needles signature that may inflict Paralysis.", effect = "paralysis", effectChance = 0.45,
    visual = { charge = { style = "static", duration = 0.52 }, style = "projectile", projectile = "FX_ShockOrb", impact = "Impact_Storm", travel = 0.28, arc = 40, sound = "Sound\\Spells\\lightningboltimpact.ogg" },
})
RegisterMove("canyon_cyclone", {
    name = "Canyon Cyclone", type = "nature", category = "special", power = 18, accuracy = 94, manaCost = 16,
    description = "A Thousand Needles signature that hits up to three times.", effect = "multi_hit_3",
    visual = { charge = { style = "spores", duration = 0.58 }, style = "projectile", projectile = "FX_Sap", impact = "Impact_Nature", travel = 0.31, arc = 48, sound = "Sound\\Spells\\natureimpact.ogg" },
})
RegisterMove("crater_claw", {
    name = "Crater Claw", type = "nature", category = "physical", power = 29, accuracy = 96, manaCost = 8,
    description = "A Un'Goro Crater signature that may inflict Poison.", effect = "poison", effectChance = 0.40,
    visual = { charge = { style = "spores", duration = 0.64 }, style = "contact", motion = "lunge", impact = "Impact_Nature", travel = 0.34, arc = 8, sound = "Sound\\Spells\\natureimpact.ogg" },
})
RegisterMove("devilsaur_toxin", {
    name = "Devilsaur Toxin", type = "nature", category = "physical", power = 47, accuracy = 93, manaCost = 15,
    description = "A Un'Goro Crater signature that surges in power against Poison.", effect = "poison_bonus",
    visual = { charge = { style = "spores", duration = 0.70 }, style = "contact", motion = "lunge", impact = "Impact_Nature", travel = 0.22, arc = 16, sound = "Sound\\Spells\\natureimpact.ogg" },
})
RegisterMove("primordial_rend", {
    name = "Primordial Rend", type = "earth", category = "physical", power = 56, accuracy = 90, manaCost = 17,
    description = "A Un'Goro Crater signature that may Burn but carries recoil.", effect = "burn_recoil", effectChance = 0.35,
    visual = { charge = { style = "stones", duration = 0.34 }, style = "contact", motion = "lunge", impact = "Impact_Earth", travel = 0.25, arc = 24, sound = "Sound\\Spells\\earthshield_impact_base.ogg" },
})
RegisterMove("snow_pounce", {
    name = "Snow Pounce", type = "water", category = "physical", power = 29, accuracy = 96, manaCost = 8,
    description = "A Winterspring signature that may inflict Freeze.", effect = "freeze", effectChance = 0.30, effectTurns = 1,
    visual = { charge = { style = "ripple", duration = 0.40 }, style = "contact", motion = "lunge", impact = "Impact_Water", travel = 0.28, arc = 32, sound = "Sound\\Spells\\watershieldimpact.ogg" },
})
RegisterMove("everlook_blizzard", {
    name = "Everlook Blizzard", type = "water", category = "special", power = 52, accuracy = 92, manaCost = 17,
    description = "A Winterspring signature that may inflict Freeze.", effect = "freeze", effectChance = 0.55, effectTurns = 1,
    visual = { charge = { style = "ripple", duration = 0.46 }, style = "projectile", projectile = "FX_WaterArc", impact = "Impact_Water", travel = 0.31, arc = 40, sound = "Sound\\Spells\\watershieldimpact.ogg" },
})
RegisterMove("aurora_hunt", {
    name = "Aurora Hunt", type = "storm", category = "physical", power = 48, accuracy = 95, manaCost = 15,
    description = "A Winterspring signature that evades while preparing its strike.", effect = "two_turn_evade", effectTurns = 1,
    visual = { charge = { style = "static", duration = 0.52 }, style = "contact", motion = "lunge", impact = "Impact_Storm", travel = 0.34, arc = 48, sound = "Sound\\Spells\\lightningboltimpact.ogg" },
})
RegisterMove("temple_prowl", {
    name = "Temple Prowl", type = "nature", category = "physical", power = 30, accuracy = 97, manaCost = 8,
    description = "A Darnassus signature that strikes with concentrated local power.",
    visual = { charge = { style = "spores", duration = 0.58 }, style = "contact", motion = "lunge", impact = "Impact_Nature", travel = 0.22, arc = 8, sound = "Sound\\Spells\\natureimpact.ogg" },
})
RegisterMove("priestess_ambush", {
    name = "Priestess Ambush", type = "nature", category = "physical", power = 49, accuracy = 94, manaCost = 15,
    description = "A Darnassus signature that can turn an existing ailment into Sleep.", effect = "conditional_sleep", effectChance = 0.25,
    visual = { charge = { style = "spores", duration = 0.64 }, style = "contact", motion = "lunge", impact = "Impact_Nature", travel = 0.25, arc = 16, sound = "Sound\\Spells\\natureimpact.ogg" },
})
RegisterMove("darnassian_eclipse", {
    name = "Darnassian Eclipse", type = "storm", category = "special", power = 52, accuracy = 93, manaCost = 16,
    description = "A Darnassus signature that pierces shields while the target sleeps.", effect = "sleep_pierce",
    visual = { charge = { style = "static", duration = 0.70 }, style = "projectile", projectile = "FX_ShockOrb", impact = "Impact_Storm", travel = 0.28, arc = 24, sound = "Sound\\Spells\\lightningboltimpact.ogg" },
})
RegisterMove("horde_howl", {
    name = "Horde Howl", type = "fire", category = "status", accuracy = 100, manaCost = 8,
    description = "A Orgrimmar signature that raises attack.", effect = "attack_buff", effectTurns = 2,
    visual = { charge = { style = "magma", duration = 0.34 }, style = "self", motion = "self", aura = "FX_Howl", duration = 0.62, sound = "Sound\\Spells\\moltenblastimpact.ogg" },
})
RegisterMove("warsong_rush", {
    name = "Warsong Rush", type = "fire", category = "physical", power = 51, accuracy = 93, manaCost = 16,
    description = "A Orgrimmar signature that may inflict Burn.", effect = "burn", effectChance = 0.50, effectTurns = 3,
    visual = { charge = { style = "magma", duration = 0.40 }, style = "contact", motion = "lunge", impact = "Impact_Fire", travel = 0.34, arc = 40, sound = "Sound\\Spells\\moltenblastimpact.ogg" },
})
RegisterMove("doomhammer_echo", {
    name = "Doomhammer Echo", type = "earth", category = "physical", power = 54, accuracy = 91, manaCost = 17,
    description = "A Orgrimmar signature that may Stun the target.", effect = "stun", effectChance = 0.45, effectTurns = 1,
    visual = { charge = { style = "stones", duration = 0.46 }, style = "contact", motion = "lunge", impact = "Impact_Earth", travel = 0.22, arc = 48, sound = "Sound\\Spells\\earthshield_impact_base.ogg" },
})
RegisterMove("totem_nudge", {
    name = "Totem Nudge", type = "earth", category = "physical", power = 28, accuracy = 97, manaCost = 7,
    description = "A Thunder Bluff signature that strikes with concentrated local power.",
    visual = { charge = { style = "stones", duration = 0.52 }, style = "contact", motion = "lunge", impact = "Impact_Earth", travel = 0.25, arc = 8, sound = "Sound\\Spells\\earthshield_impact_base.ogg" },
})
RegisterMove("elder_highmount", {
    name = "Elder Highmount", type = "earth", category = "status", accuracy = 100, manaCost = 15,
    description = "A Thunder Bluff signature that raises a damage-reducing shield.", effect = "shield", effectTurns = 4,
    visual = { charge = { style = "stones", duration = 0.58 }, style = "self", motion = "self", aura = "FX_Shield", duration = 0.62, sound = "Sound\\Spells\\earthshield_impact_base.ogg" },
})
RegisterMove("sky_spirit_charge", {
    name = "Sky Spirit Charge", type = "storm", category = "physical", power = 49, accuracy = 94, manaCost = 16,
    description = "A Thunder Bluff signature that evades while preparing its strike.", effect = "two_turn_evade", effectTurns = 1,
    visual = { charge = { style = "static", duration = 0.64 }, style = "contact", motion = "lunge", impact = "Impact_Storm", travel = 0.31, arc = 24, sound = "Sound\\Spells\\lightningboltimpact.ogg" },
})
RegisterMove("crystal_tusk", {
    name = "Crystal Tusk", type = "storm", category = "physical", power = 29, accuracy = 96, manaCost = 8,
    description = "A The Exodar signature that steals mana from the target.", effect = "mana_steal", manaRestore = 5,
    visual = { charge = { style = "static", duration = 0.70 }, style = "contact", motion = "lunge", impact = "Impact_Storm", travel = 0.34, arc = 32, sound = "Sound\\Spells\\lightningboltimpact.ogg" },
})
RegisterMove("vindicator_charge", {
    name = "Vindicator Charge", type = "earth", category = "physical", power = 55, accuracy = 90, manaCost = 17,
    description = "A The Exodar signature that may Stun the target.", effect = "stun", effectChance = 0.45, effectTurns = 1,
    visual = { charge = { style = "stones", duration = 0.34 }, style = "contact", motion = "lunge", impact = "Impact_Earth", travel = 0.22, arc = 40, sound = "Sound\\Spells\\earthshield_impact_base.ogg" },
})
RegisterMove("gift_of_azure", {
    name = "Gift of Azure", type = "storm", category = "status", accuracy = 100, manaCost = 15,
    description = "A The Exodar signature that restores health.", effect = "heal", healPower = 48,
    visual = { charge = { style = "static", duration = 0.40 }, style = "self", motion = "self", aura = "FX_Heal", duration = 0.62, sound = "Sound\\Spells\\lightningboltimpact.ogg" },
})

RegisterMove("health_potion", { name = "Health Potion", type = "neutral", category = "status", accuracy = 100, manaCost = 0, description = "An inventory potion restores your pal's health.", visual = { style = "self", motion = "self", aura = "FX_Heal", duration = 0.44 } })
RegisterMove("mana_potion", { name = "Mana Potion", type = "neutral", category = "status", accuracy = 100, manaCost = 0, description = "An inventory potion restores your pal's mana.", visual = { style = "self", motion = "self", aura = "FX_Howl", duration = 0.44 } })
-- Flail is unavailable during normal turns. The server enables it only when a pal
-- cannot afford any equipped move, and it damages both combatants.
RegisterMove("flail", {
    name = "Flail", type = "neutral", category = "physical", power = 16, accuracy = 100, manaCost = 0,
    description = "A desperate, uncontrolled strike that also hurts the user.",
    visual = { charge = { style = "flail", duration = 0.12 }, style = "contact", motion = "flail", impact = "Impact_Normal", travel = 0.18, arc = 0 },
})

RegisterCreature("lavapup", {
    name = "Lavapup", type = "fire", portrait = "Portrait_Lavapup",
    starter = true,
    evolutions = { { to = "magmahound", level = 28 } },
    description = "A cheerful problem with paws and very bad temperature control.",
    baseStats = { maxHP = 116, attack = 26, defense = 18, speed = 23 },
    moves = { "ember_peck", "lava_lob", "guard_curl", "ember_sip" },
    learnset = { { 1, "ember_peck" }, { 1, "guard_curl" }, { 6, "smoke_veil" }, { 12, "scorch_pounce" }, { 22, "lava_lob" }, { 34, "rally_howl" }, { 50, "ember_sip" }, { 68, "inferno_snap" } },
    passive = { name = "Fire Heart", description = "Fire-type drains restore an additional 15% of damage dealt." },
})

RegisterCreature("brookfin", {
    name = "Brookfin", type = "water", portrait = "Portrait_Brookfin",
    starter = true,
    evolutions = { { to = "torrentail", level = 28 } },
    description = "A river-slick trickster that fights like a thrown bucket.",
    baseStats = { maxHP = 114, attack = 24, defense = 18, speed = 22 },
    moves = { "tide_slap", "foam_dart", "spring_mend", "sap_sling" },
    learnset = { { 1, "foam_dart" }, { 1, "tide_slap" }, { 6, "guard_curl" }, { 12, "ice_needle" }, { 22, "spring_mend" }, { 34, "water_ward" }, { 50, "geyser" }, { 68, "deep_current" } },
    passive = { name = "Water Flow", description = "Direct healing moves restore 10% more health." },
})

RegisterCreature("mossbite", {
    name = "Mossbite", type = "nature", portrait = "Portrait_Mossbite",
    starter = true,
    evolutions = { { to = "briarhowl", level = 28 } },
    description = "A grinning briar-pup that heals while pretending it is not smug.",
    baseStats = { maxHP = 118, attack = 23, defense = 19, speed = 20 },
    moves = { "sap_sling", "spore_puff", "guard_curl", "pebble_bash" },
    learnset = { { 1, "sap_sling" }, { 1, "pebble_bash" }, { 6, "toxic_needle" }, { 12, "spore_puff" }, { 22, "spring_mend" }, { 34, "shed_skin" }, { 50, "venom_bloom" }, { 68, "life_leech" } },
    passive = { name = "Natural Recovery", description = "Recovers 1/32 maximum health after each round unless poisoned." },
})

RegisterCreature("pebblit", {
    name = "Pebblit", type = "earth", portrait = "Portrait_Pebblit",
    starter = true,
    evolutions = { { to = "monolithon", level = 28 } },
    description = "A stubborn stone critter. Not bright. Very committed.",
    baseStats = { maxHP = 124, attack = 25, defense = 23, speed = 16 },
    moves = { "pebble_bash", "mud_buck", "guard_curl", "rally_howl" },
    learnset = { { 1, "pebble_bash" }, { 1, "mud_buck" }, { 6, "guard_curl" }, { 12, "sand_blast" }, { 22, "rally_howl" }, { 34, "stone_spikes" }, { 50, "burrow_ambush" }, { 68, "quaking_charge" } },
    passive = { name = "Stonewall", description = "Recoil damage taken is reduced by 25%." },
})

RegisterCreature("voltuff", {
    name = "Voltuff", type = "storm", portrait = "Portrait_Voltuff",
    starter = true,
    evolutions = { { to = "thundermaw", level = 28 } },
    description = "A little thunder-hound that considers sparks a personality.",
    baseStats = { maxHP = 108, attack = 22, defense = 17, speed = 28 },
    moves = { "spark_snap", "volt_jolt", "guard_curl", "rally_howl" },
    learnset = { { 1, "spark_snap" }, { 1, "rally_howl" }, { 6, "static_net" }, { 12, "volt_jolt" }, { 22, "tailwind" }, { 34, "arcane_surge" }, { 50, "storm_dive" }, { 68, "tempest_call" } },
    passive = { name = "Storm Charge", description = "Physical attackers have a 20% chance to be slowed for two turns." },
})

RegisterCreature("ashkit", {
    name = "Ashkit", type = "fire", portrait = "Portrait_Ashkit",
    evolution = { to = "pyrelion", level = 40 },
    description = "A soot-footed hunter that is never where the first strike lands.",
    baseStats = { maxHP = 106, attack = 28, defense = 16, speed = 31 },
    moves = { "ember_peck", "smoke_veil", "scorch_pounce", "last_spark" },
    learnset = { { 1, "ember_peck" }, { 1, "rally_howl" }, { 6, "smoke_veil" }, { 12, "scorch_pounce" }, { 22, "lava_lob" }, { 34, "guard_curl" }, { 50, "ember_sip" }, { 68, "last_spark" } },
    passive = { name = "Kindled Reflex", description = "Speed is increased by 20% during round one." },
})

RegisterCreature("cinderimp", {
    name = "Cinderimp", type = "fire", portrait = "Portrait_Cinderimp",
    evolution = { to = "infernodrake", level = 40 },
    description = "A spiteful coal-sprite that fights better when everything is already burning.",
    baseStats = { maxHP = 112, attack = 29, defense = 17, speed = 25 },
    moves = { "ember_ward", "backdraft", "lava_lob", "inferno_snap" },
    learnset = { { 1, "ember_peck" }, { 1, "ember_sip" }, { 6, "guard_curl" }, { 12, "ember_ward" }, { 22, "backdraft" }, { 34, "lava_lob" }, { 50, "rally_howl" }, { 68, "inferno_snap" } },
    passive = { name = "Fuel Fire", description = "Burn does not lower attack; deals 10% more damage while burned." },
})

RegisterCreature("rimefin", {
    name = "Rimefin", type = "water", portrait = "Portrait_Rimefin",
    evolution = { to = "glacifin", level = 40 },
    description = "A cold-water dart whose thoughts travel faster than its heartbeat.",
    baseStats = { maxHP = 120, attack = 23, defense = 22, speed = 19 },
    moves = { "ice_needle", "flash_freeze", "frost_shock", "deep_current" },
    learnset = { { 1, "foam_dart" }, { 1, "tide_slap" }, { 6, "guard_curl" }, { 12, "ice_needle" }, { 22, "flash_freeze" }, { 34, "spring_mend" }, { 50, "frost_shock" }, { 68, "deep_current" } },
    passive = { name = "Cold Blooded", description = "Immune to paralysis." },
})

RegisterCreature("bubbletoad", {
    name = "Bubbletoad", type = "water", portrait = "Portrait_Bubbletoad",
    evolution = { to = "delugetoad", level = 40 },
    description = "A round marsh guardian with excellent manners and alarming pressure.",
    baseStats = { maxHP = 128, attack = 22, defense = 24, speed = 14 },
    moves = { "bubble_nap", "geyser", "water_ward", "tidal_crash" },
    learnset = { { 1, "foam_dart" }, { 1, "guard_curl" }, { 6, "spring_mend" }, { 12, "bubble_nap" }, { 22, "geyser" }, { 34, "tide_slap" }, { 50, "water_ward" }, { 68, "tidal_crash" } },
    passive = { name = "Cushion", description = "The first damaging hit taken is reduced by 30%." },
})

RegisterCreature("venomling", {
    name = "Venomling", type = "nature", portrait = "Portrait_Venomling",
    evolution = { to = "thornmantis", level = 40 },
    description = "A tiny bramble-stalker that weaponizes every surface it touches.",
    baseStats = { maxHP = 110, attack = 25, defense = 17, speed = 30 },
    moves = { "toxic_needle", "shed_skin", "venom_bloom", "life_leech" },
    learnset = { { 1, "sap_sling" }, { 1, "pebble_bash" }, { 6, "toxic_needle" }, { 12, "shed_skin" }, { 22, "spore_puff" }, { 34, "guard_curl" }, { 50, "venom_bloom" }, { 68, "life_leech" } },
    passive = { name = "Toxic Hide", description = "Immune to poison; contact attackers have a 20% poison chance." },
})

RegisterCreature("dreamoth", {
    name = "Dreamoth", type = "nature", portrait = "Portrait_Dreamoth",
    evolution = { to = "lunamora", level = 40 },
    description = "A moonlit moth that treats waking life as an optional suggestion.",
    baseStats = { maxHP = 115, attack = 22, defense = 18, speed = 28 },
    moves = { "dream_dust", "nightmare_nectar", "moon_spore", "lucid_burst" },
    learnset = { { 1, "sap_sling" }, { 1, "spore_puff" }, { 6, "dream_dust" }, { 12, "nightmare_nectar" }, { 22, "spring_mend" }, { 34, "guard_curl" }, { 50, "moon_spore" }, { 68, "lucid_burst" } },
    passive = { name = "Lucid", description = "Immune to sleep and deals 20% more damage to sleeping targets." },
})

RegisterCreature("sandscarab", {
    name = "Sandscarab", type = "earth", portrait = "Portrait_Sandscarab",
    evolution = { to = "scarabastion", level = 40 },
    description = "A plated ambusher that can turn a patch of dirt into a tactical problem.",
    baseStats = { maxHP = 126, attack = 25, defense = 25, speed = 13 },
    moves = { "sand_blast", "burrow_ambush", "stone_spikes", "quaking_charge" },
    learnset = { { 1, "pebble_bash" }, { 1, "mud_buck" }, { 6, "guard_curl" }, { 12, "sand_blast" }, { 22, "burrow_ambush" }, { 34, "rally_howl" }, { 50, "stone_spikes" }, { 68, "quaking_charge" } },
    passive = { name = "Carapace", description = "Defense rises by 20% below half health." },
})

RegisterCreature("gearmite", {
    name = "Gearmite", type = "earth", portrait = "Portrait_Gearmite",
    evolution = { to = "chronoclaw", level = 40 },
    description = "A pocket-sized machine with three settings: click, bite, and concerning smoke.",
    baseStats = { maxHP = 118, attack = 27, defense = 24, speed = 16 },
    moves = { "magnet_drain", "overclock", "repair_cycle", "gear_grind" },
    learnset = { { 1, "pebble_bash" }, { 1, "spark_snap" }, { 6, "guard_curl" }, { 12, "magnet_drain" }, { 22, "overclock" }, { 34, "mud_buck" }, { 50, "repair_cycle" }, { 68, "gear_grind" } },
    passive = { name = "Clockwork", description = "Negative effect durations are reduced by one turn." },
})

RegisterCreature("manawyrm", {
    name = "Manawyrm", type = "storm", portrait = "Portrait_Manawyrm",
    evolution = { to = "prismwyrm", level = 40 },
    description = "An arcane ribbon-drake that considers spare mana a public resource.",
    baseStats = { maxHP = 104, attack = 29, defense = 15, speed = 34 },
    moves = { "mana_siphon", "arcane_surge", "prism_burst", "overflow" },
    learnset = { { 1, "spark_snap" }, { 1, "volt_jolt" }, { 6, "rally_howl" }, { 12, "mana_siphon" }, { 22, "arcane_surge" }, { 34, "guard_curl" }, { 50, "prism_burst" }, { 68, "overflow" } },
    passive = { name = "Mana Eater", description = "Restores 2 MP when struck by a special move." },
})

RegisterCreature("cloudray", {
    name = "Cloudray", type = "storm", portrait = "Portrait_Cloudray",
    evolution = { to = "tempestray", level = 40 },
    description = "A high-air glider that rides thunderheads and refuses to acknowledge gravity.",
    baseStats = { maxHP = 111, attack = 25, defense = 18, speed = 30 },
    moves = { "static_net", "tailwind", "storm_dive", "tempest_call" },
    learnset = { { 1, "spark_snap" }, { 1, "rally_howl" }, { 6, "static_net" }, { 12, "tailwind" }, { 22, "volt_jolt" }, { 34, "tide_slap" }, { 50, "storm_dive" }, { 68, "tempest_call" } },
    passive = { name = "Groundless", description = "Earth damage taken is reduced by 25%." },
})

-- Classic families.
RegisterCreature("mooncub", {
    name = "Mooncub", type = "nature", expansion = "classic", portrait = "Portrait_Mooncub",
    evolutions = { { to = "starclaw", level = 28 } },
    description = "An Ashenvale saber cub that learns its hunting routes from moonbeams.",
    baseStats = { maxHP = 110, attack = 25, defense = 18, speed = 31 },
    moves = { "sap_sling", "rally_howl", "tailwind", "moonlit_pounce" },
    learnset = { { 1, "sap_sling" }, { 1, "rally_howl" }, { 6, "tailwind" }, { 12, "moon_spore" }, { 22, "spring_mend" }, { 34, "moonlit_pounce" }, { 50, "dream_dust" }, { 68, "lucid_burst" } },
    passive = { name = "Moonlit Step", description = "Round-one speed rises 15%, and accuracy rises 5%.", profile = { firstRoundSpeedBonus = 15, accuracyBonus = 5 } },
})
RegisterCreature("cinderwhelp", {
    name = "Cinderwhelp", type = "fire", expansion = "classic", portrait = "Portrait_Cinderwhelp",
    evolutions = { { to = "obsidrake", level = 28 } },
    description = "A Blackrock hatchling whose scales still smell of forge smoke.",
    baseStats = { maxHP = 120, attack = 27, defense = 22, speed = 21 },
    moves = { "ember_peck", "lava_lob", "smoke_veil", "obsidian_cinder" },
    learnset = { { 1, "ember_peck" }, { 1, "lava_lob" }, { 6, "smoke_veil" }, { 12, "ember_ward" }, { 22, "scorch_pounce" }, { 34, "obsidian_cinder" }, { 50, "inferno_snap" }, { 68, "last_spark" } },
    passive = { name = "Cinder Scales", description = "Takes 10% less physical damage and deals 8% more Fire damage.", profile = { physicalReduction = 10, bonusElement = "fire", elementDamageBonus = 8 } },
})
RegisterCreature("plaguegrub", {
    name = "Plaguegrub", type = "nature", expansion = "classic", portrait = "Portrait_Plaguegrub",
    evolutions = { { to = "blightmoth", level = 28 } },
    description = "A Plaguelands grub that treats blight as breakfast rather than a warning.",
    baseStats = { maxHP = 122, attack = 24, defense = 21, speed = 18 },
    moves = { "sap_sling", "toxic_needle", "spore_puff", "plague_bite" },
    learnset = { { 1, "sap_sling" }, { 1, "toxic_needle" }, { 6, "spore_puff" }, { 12, "sand_blast" }, { 22, "shed_skin" }, { 34, "plague_bite" }, { 50, "venom_bloom" }, { 68, "life_leech" } },
    passive = { name = "Plagueborn", description = "Immune to poison; poison chances rise by 5%.", profile = { immunity = "poison", poisonChanceBonus = 5 } },
})
RegisterCreature("tidecrawler", {
    name = "Tidecrawler", type = "water", expansion = "classic", portrait = "Portrait_Tidecrawler",
    evolutions = { { to = "deepclaw", level = 28 } },
    description = "A shoreline crawler that carries half the Great Sea in its shell.",
    baseStats = { maxHP = 128, attack = 25, defense = 25, speed = 15 },
    moves = { "foam_dart", "tide_slap", "guard_curl", "shell_surge" },
    learnset = { { 1, "foam_dart" }, { 1, "tide_slap" }, { 6, "guard_curl" }, { 12, "water_ward" }, { 22, "geyser" }, { 34, "shell_surge" }, { 50, "tidal_crash" }, { 68, "deep_current" } },
    passive = { name = "Coastal Armor", description = "Takes 10% less physical damage and resists ailments by 5%.", profile = { physicalReduction = 10, statusResistance = 5 } },
})

-- The Burning Crusade families.
RegisterCreature("netherkit", {
    name = "Netherkit", type = "storm", expansion = "tbc", portrait = "Portrait_Netherkit",
    evolutions = { { to = "netherlynx", level = 28 } },
    description = "A Netherstorm prowler kitten that purrs at unstable mana currents.",
    baseStats = { maxHP = 106, attack = 29, defense = 16, speed = 33 },
    moves = { "spark_snap", "mana_siphon", "arcane_surge", "nether_claw" },
    learnset = { { 1, "spark_snap" }, { 1, "mana_siphon" }, { 6, "arcane_surge" }, { 12, "tailwind" }, { 22, "prism_burst" }, { 34, "nether_claw" }, { 50, "overflow" }, { 68, "tempest_call" } },
    passive = { name = "Nether Attunement", description = "Special damage rises 5%; taking a special hit restores 2 MP.", profile = { specialDamageBonus = 5, manaOnSpecialHit = 2 } },
})
RegisterCreature("sporebud", {
    name = "Sporebud", type = "nature", expansion = "tbc", portrait = "Portrait_Sporebud",
    evolutions = { { to = "fungalord", level = 28 } },
    description = "A Zangarmarsh sprout with a helpful glow and deeply suspicious pollen.",
    baseStats = { maxHP = 124, attack = 21, defense = 23, speed = 17 },
    moves = { "sap_sling", "spore_puff", "spring_mend", "soporific_spores" },
    learnset = { { 1, "sap_sling" }, { 1, "spore_puff" }, { 6, "spring_mend" }, { 12, "shed_skin" }, { 22, "dream_dust" }, { 34, "soporific_spores" }, { 50, "moon_spore" }, { 68, "lucid_burst" } },
    passive = { name = "Spore Symbiosis", description = "Healing rises 5%; recovers 1/40 health each round unless poisoned.", profile = { healingBonus = 5, recoveryDivisor = 40, recoveryBlockedByPoison = true } },
})
RegisterCreature("felboarlet", {
    name = "Felboarlet", type = "fire", expansion = "tbc", portrait = "Portrait_Felboarlet",
    evolutions = { { to = "felravager", level = 28 } },
    description = "A Hellfire Peninsula boarlet fueled by felgrass and poor decisions.",
    baseStats = { maxHP = 126, attack = 30, defense = 20, speed = 24 },
    moves = { "ember_peck", "pebble_bash", "scorch_pounce", "fel_gore" },
    learnset = { { 1, "ember_peck" }, { 1, "pebble_bash" }, { 6, "scorch_pounce" }, { 12, "ember_ward" }, { 22, "lava_lob" }, { 34, "fel_gore" }, { 50, "inferno_snap" }, { 68, "quaking_charge" } },
    passive = { name = "Fel Rush", description = "Physical damage rises 10%, and speed rises 5%.", profile = { physicalDamageBonus = 10, speedBonus = 5 } },
})

-- Wrath of the Lich King families.
RegisterCreature("frostbroodling", {
    name = "Frostbroodling", type = "water", expansion = "wotlk", portrait = "Portrait_Frostbroodling",
    evolutions = { { to = "rimewing", level = 28 } },
    description = "A Northrend proto-whelp with hoarfrost between every scale.",
    baseStats = { maxHP = 118, attack = 25, defense = 22, speed = 25 },
    moves = { "foam_dart", "ice_needle", "flash_freeze", "frostbreath" },
    learnset = { { 1, "foam_dart" }, { 1, "ice_needle" }, { 6, "guard_curl" }, { 12, "frost_shock" }, { 22, "flash_freeze" }, { 34, "frostbreath" }, { 50, "deep_current" }, { 68, "permafrost_lance" } },
    passive = { name = "Frost Hide", description = "Immune to freeze, with 8% more defense.", profile = { immunity = "freeze", defenseBonus = 8 } },
})
RegisterCreature("runecub", {
    name = "Runecub", type = "earth", expansion = "wotlk", portrait = "Portrait_Runecub",
    evolutions = { { to = "runebear", level = 28 } },
    description = "A Storm Peaks cub whose fur holds half-finished titan runes.",
    baseStats = { maxHP = 130, attack = 25, defense = 26, speed = 16 },
    moves = { "pebble_bash", "guard_curl", "sand_blast", "rune_slam" },
    learnset = { { 1, "pebble_bash" }, { 1, "guard_curl" }, { 6, "sand_blast" }, { 12, "stone_spikes" }, { 22, "burrow_ambush" }, { 34, "rune_slam" }, { 50, "quaking_charge" }, { 68, "rewind_cycle" } },
    passive = { name = "Runic Ward", description = "Shortens negative effects by one turn and strengthens shields to 40% reduction.", profile = { negativeDurationReduction = 1, shieldReduction = 40 } },
})
RegisterCreature("geistling", {
    name = "Geistling", type = "water", expansion = "wotlk", portrait = "Portrait_Geistling",
    evolutions = { { to = "soulreaper", level = 28 } },
    description = "A tiny Icecrown scavenger that has forgotten to stay dead.",
    baseStats = { maxHP = 112, attack = 27, defense = 18, speed = 29 },
    moves = { "ice_needle", "smoke_veil", "dream_dust", "grave_chill" },
    learnset = { { 1, "ice_needle" }, { 1, "smoke_veil" }, { 6, "dream_dust" }, { 12, "nightmare_nectar" }, { 22, "deep_current" }, { 34, "grave_chill" }, { 50, "lucid_burst" }, { 68, "life_leech" } },
    passive = { name = "Restless Dead", description = "Immune to sleep; drains restore an additional 10% of damage.", profile = { immunity = "sleep", drainBonus = 10 } },
})

RegisterCreature("pyrelion", {
    name = "Pyrelion", type = "fire", portrait = "Portrait_Pyrelion", evolutionOnly = true, evolvesFrom = "ashkit",
    description = "An Ashkit whose hunting spark matured into a blazing solar mane.",
    baseStats = { maxHP = 132, attack = 36, defense = 22, speed = 38 },
    moves = { "scorch_pounce", "lava_lob", "solar_pounce", "last_spark" },
    learnset = { { 1, "ember_peck" }, { 1, "rally_howl" }, { 6, "smoke_veil" }, { 12, "scorch_pounce" }, { 22, "lava_lob" }, { 34, "solar_pounce" }, { 50, "ember_sip" }, { 68, "last_spark" } },
    passive = { name = "Searing Momentum", description = "Speed rises 15%, and physical attacks deal 15% more damage." },
})
RegisterCreature("infernodrake", {
    name = "Infernodrake", type = "fire", portrait = "Portrait_Infernodrake", evolutionOnly = true, evolvesFrom = "cinderimp",
    description = "A Cinderimp grown into a compact volcanic drake with a living furnace core.",
    baseStats = { maxHP = 142, attack = 38, defense = 24, speed = 31 },
    moves = { "ember_ward", "backdraft", "caldera_burst", "inferno_snap" },
    learnset = { { 1, "ember_peck" }, { 1, "ember_sip" }, { 6, "ember_ward" }, { 12, "backdraft" }, { 22, "lava_lob" }, { 34, "caldera_burst" }, { 50, "rally_howl" }, { 68, "inferno_snap" } },
    passive = { name = "Caldera Core", description = "Fire attacks deal 15% more damage; its fire body remains burn-immune." },
})
RegisterCreature("glacifin", {
    name = "Glacifin", type = "water", portrait = "Portrait_Glacifin", evolutionOnly = true, evolvesFrom = "rimefin",
    description = "A deep-water Rimefin armored in ageless plates of blue ice.",
    baseStats = { maxHP = 152, attack = 31, defense = 31, speed = 25 },
    moves = { "flash_freeze", "frost_shock", "permafrost_lance", "deep_current" },
    learnset = { { 1, "foam_dart" }, { 1, "tide_slap" }, { 6, "ice_needle" }, { 12, "flash_freeze" }, { 22, "spring_mend" }, { 34, "permafrost_lance" }, { 50, "frost_shock" }, { 68, "deep_current" } },
    passive = { name = "Permafrost", description = "Defense rises 15%; immune to paralysis and freeze." },
})
RegisterCreature("delugetoad", {
    name = "Delugetoad", type = "water", portrait = "Portrait_Delugetoad", evolutionOnly = true, evolvesFrom = "bubbletoad",
    description = "A venerable marsh titan whose shell stores the pressure of a monsoon.",
    baseStats = { maxHP = 166, attack = 29, defense = 34, speed = 18 },
    moves = { "bubble_nap", "geyser", "monsoon_bulwark", "tidal_crash" },
    learnset = { { 1, "foam_dart" }, { 1, "guard_curl" }, { 6, "spring_mend" }, { 12, "bubble_nap" }, { 22, "geyser" }, { 34, "monsoon_bulwark" }, { 50, "water_ward" }, { 68, "tidal_crash" } },
    passive = { name = "Deep Reservoir", description = "Recovers 1/24 maximum health after every round spent shielded." },
})
RegisterCreature("thornmantis", {
    name = "Thornmantis", type = "nature", portrait = "Portrait_Thornmantis", evolutionOnly = true, evolvesFrom = "venomling",
    description = "A silent apex ambusher with leaf-blades and venom in every joint.",
    baseStats = { maxHP = 136, attack = 34, defense = 23, speed = 38 },
    moves = { "toxic_needle", "shed_skin", "toxic_crescendo", "life_leech" },
    learnset = { { 1, "sap_sling" }, { 1, "pebble_bash" }, { 6, "toxic_needle" }, { 12, "shed_skin" }, { 22, "spore_puff" }, { 34, "toxic_crescendo" }, { 50, "venom_bloom" }, { 68, "life_leech" } },
    passive = { name = "Apex Toxin", description = "Immune to poison, deals 25% more damage to poisoned foes, and may poison contact attackers." },
})
RegisterCreature("lunamora", {
    name = "Lunamora", type = "nature", portrait = "Portrait_Lunamora", evolutionOnly = true, evolvesFrom = "dreamoth",
    description = "A lunar dream-moth whose wings blur the boundary between sleep and waking.",
    baseStats = { maxHP = 143, attack = 31, defense = 24, speed = 35 },
    moves = { "dream_dust", "nightmare_nectar", "eclipse_dream", "lucid_burst" },
    learnset = { { 1, "sap_sling" }, { 1, "spore_puff" }, { 6, "dream_dust" }, { 12, "nightmare_nectar" }, { 22, "spring_mend" }, { 34, "eclipse_dream" }, { 50, "moon_spore" }, { 68, "lucid_burst" } },
    passive = { name = "Dream Sovereign", description = "Immune to sleep and deals 30% more damage to sleeping targets." },
})
RegisterCreature("scarabastion", {
    name = "Scarabastion", type = "earth", portrait = "Portrait_Scarabastion", evolutionOnly = true, evolvesFrom = "sandscarab",
    description = "A walking desert fortress whose carapace hardens as the battle turns dire.",
    baseStats = { maxHP = 166, attack = 32, defense = 37, speed = 16 },
    moves = { "burrow_ambush", "stone_spikes", "dune_cataclysm", "quaking_charge" },
    learnset = { { 1, "pebble_bash" }, { 1, "mud_buck" }, { 6, "guard_curl" }, { 12, "sand_blast" }, { 22, "burrow_ambush" }, { 34, "dune_cataclysm" }, { 50, "stone_spikes" }, { 68, "quaking_charge" } },
    passive = { name = "Living Bastion", description = "Defense rises 30% while below half health." },
})
RegisterCreature("chronoclaw", {
    name = "Chronoclaw", type = "earth", portrait = "Portrait_Chronoclaw", evolutionOnly = true, evolvesFrom = "gearmite",
    description = "A clockwork predator that winds damage and ailments backward one tooth at a time.",
    baseStats = { maxHP = 150, attack = 36, defense = 34, speed = 22 },
    moves = { "overclock", "repair_cycle", "rewind_cycle", "gear_grind" },
    learnset = { { 1, "pebble_bash" }, { 1, "spark_snap" }, { 6, "magnet_drain" }, { 12, "overclock" }, { 22, "repair_cycle" }, { 34, "rewind_cycle" }, { 50, "mud_buck" }, { 68, "gear_grind" } },
    passive = { name = "Rewind Spring", description = "Shortens negative effects by one turn and regenerates 1/48 health while ailment-free." },
})
RegisterCreature("prismwyrm", {
    name = "Prismwyrm", type = "storm", portrait = "Portrait_Prismwyrm", evolutionOnly = true, evolvesFrom = "manawyrm",
    description = "A mature arcane wyrm whose scales split spells into hungry bands of color.",
    baseStats = { maxHP = 130, attack = 39, defense = 21, speed = 42 },
    moves = { "mana_siphon", "arcane_surge", "prismatic_nova", "overflow" },
    learnset = { { 1, "spark_snap" }, { 1, "volt_jolt" }, { 6, "mana_siphon" }, { 12, "arcane_surge" }, { 22, "prism_burst" }, { 34, "prismatic_nova" }, { 50, "overflow" }, { 68, "rally_howl" } },
    passive = { name = "Prismatic Feast", description = "Special attacks deal 10% more damage; taking one restores 4 MP." },
})
RegisterCreature("tempestray", {
    name = "Tempestray", type = "storm", portrait = "Portrait_Tempestray", evolutionOnly = true, evolvesFrom = "cloudray",
    description = "A vast thunder-ray that glides on jetstream currents above the reach of earthbound foes.",
    baseStats = { maxHP = 140, attack = 34, defense = 25, speed = 39 },
    moves = { "static_net", "tailwind", "skybreaker", "tempest_call" },
    learnset = { { 1, "spark_snap" }, { 1, "rally_howl" }, { 6, "static_net" }, { 12, "tailwind" }, { 22, "volt_jolt" }, { 34, "skybreaker" }, { 50, "storm_dive" }, { 68, "tempest_call" } },
    passive = { name = "Jetstream", description = "Speed rises 10%, and Earth damage taken is reduced by 50%." },
})

RegisterCreature("magmahound", {
    name = "Magmahound", type = "fire", portrait = "Portrait_Magmahound", evolutionOnly = true, evolvesFrom = "lavapup", evolutions = { { to = "emberfang", level = 60 } },
    description = "A Lavapup tempered into a broad volcanic guardian with armor that bites back.",
    baseStats = { maxHP = 158, attack = 34, defense = 35, speed = 28 },
    moves = { "lava_lob", "ember_ward", "magma_aegis", "inferno_snap" },
    learnset = { { 1, "ember_peck" }, { 1, "guard_curl" }, { 6, "smoke_veil" }, { 12, "ember_ward" }, { 22, "lava_lob" }, { 34, "magma_aegis" }, { 50, "ember_sip" }, { 68, "inferno_snap" } },
    passive = { name = "Molten Bulwark", description = "Takes 15% less physical damage; contact attackers have a 25% burn chance." },
})
RegisterCreature("emberfang", {
    name = "Emberfang", type = "fire", portrait = "Portrait_Emberfang", evolutionOnly = true, evolvesFrom = "magmahound",
    description = "A lean wildfire hunter that turns any ailment into an opening for a killing sprint.",
    baseStats = { maxHP = 174, attack = 39, defense = 39, speed = 38 },
    moves = { "scorch_pounce", "rally_howl", "wildfire_rend", "ember_sip" },
    learnset = { { 1, "ember_peck" }, { 1, "rally_howl" }, { 6, "smoke_veil" }, { 12, "scorch_pounce" }, { 22, "lava_lob" }, { 34, "wildfire_rend" }, { 50, "ember_sip" }, { 68, "inferno_snap" } },
    passive = { name = "Wildfire Pursuit", description = "Speed rises 15%; damage rises 20% against a target with a major ailment." },
})
RegisterCreature("torrentail", {
    name = "Torrentail", type = "water", portrait = "Portrait_Torrentail", evolutionOnly = true, evolvesFrom = "brookfin", evolutions = { { to = "reefwarden", level = 60 } },
    description = "A river-quick predator that folds incoming momentum into restorative undertows.",
    baseStats = { maxHP = 140, attack = 34, defense = 25, speed = 39 },
    moves = { "tide_slap", "geyser", "riptide_reversal", "deep_current" },
    learnset = { { 1, "foam_dart" }, { 1, "tide_slap" }, { 6, "ice_needle" }, { 12, "geyser" }, { 22, "spring_mend" }, { 34, "riptide_reversal" }, { 50, "deep_current" }, { 68, "tidal_crash" } },
    passive = { name = "River Renewal", description = "Healing moves restore 20% more; Water drains restore an additional 15% of damage." },
})
RegisterCreature("reefwarden", {
    name = "Reefwarden", type = "water", portrait = "Portrait_Reefwarden", evolutionOnly = true, evolvesFrom = "torrentail",
    description = "A coral-plated keeper whose patient current shelters the whole tide pool.",
    baseStats = { maxHP = 162, attack = 38, defense = 36, speed = 43 },
    moves = { "water_ward", "spring_mend", "reef_restoration", "tidal_crash" },
    learnset = { { 1, "foam_dart" }, { 1, "guard_curl" }, { 6, "spring_mend" }, { 12, "water_ward" }, { 22, "geyser" }, { 34, "reef_restoration" }, { 50, "deep_current" }, { 68, "tidal_crash" } },
    passive = { name = "Reef Armor", description = "Takes 15% less special damage and recovers 1/32 maximum health after shielded rounds." },
})
RegisterCreature("briarhowl", {
    name = "Briarhowl", type = "nature", portrait = "Portrait_Briarhowl", evolutionOnly = true, evolvesFrom = "mossbite", evolutions = { { to = "groveguard", level = 60 } },
    description = "A thorn-maned ambusher whose hide answers every careless strike with venom.",
    baseStats = { maxHP = 143, attack = 37, defense = 26, speed = 35 },
    moves = { "toxic_needle", "spore_puff", "bramble_stampede", "life_leech" },
    learnset = { { 1, "sap_sling" }, { 1, "pebble_bash" }, { 6, "toxic_needle" }, { 12, "spore_puff" }, { 22, "spring_mend" }, { 34, "bramble_stampede" }, { 50, "venom_bloom" }, { 68, "life_leech" } },
    passive = { name = "Briar Reprisal", description = "Immune to poison; physical attackers have a 30% chance to be poisoned." },
})
RegisterCreature("groveguard", {
    name = "Groveguard", type = "nature", portrait = "Portrait_Groveguard", evolutionOnly = true, evolvesFrom = "briarhowl",
    description = "An old-grove sentinel that grows shelter from wounds and patience from every round.",
    baseStats = { maxHP = 164, attack = 41, defense = 36, speed = 39 },
    moves = { "spring_mend", "shed_skin", "verdant_renewal", "life_leech" },
    learnset = { { 1, "sap_sling" }, { 1, "guard_curl" }, { 6, "spring_mend" }, { 12, "shed_skin" }, { 22, "spore_puff" }, { 34, "verdant_renewal" }, { 50, "venom_bloom" }, { 68, "life_leech" } },
    passive = { name = "Grove Soul", description = "Healing rises 10%; recovers 1/24 maximum health each round unless poisoned." },
})
RegisterCreature("monolithon", {
    name = "Monolithon", type = "earth", portrait = "Portrait_Monolithon", evolutionOnly = true, evolvesFrom = "pebblit", evolutions = { { to = "cragcharger", level = 60 } },
    description = "A patient walking monolith that becomes hardest when the battle turns against it.",
    baseStats = { maxHP = 176, attack = 32, defense = 41, speed = 20 },
    moves = { "guard_curl", "stone_spikes", "monolith_crush", "burrow_ambush" },
    learnset = { { 1, "pebble_bash" }, { 1, "mud_buck" }, { 6, "guard_curl" }, { 12, "sand_blast" }, { 22, "stone_spikes" }, { 34, "monolith_crush" }, { 50, "burrow_ambush" }, { 68, "quaking_charge" } },
    passive = { name = "Mountain Heart", description = "Defense rises 30% while below half health." },
})
RegisterCreature("cragcharger", {
    name = "Cragcharger", type = "earth", portrait = "Portrait_Cragcharger", evolutionOnly = true, evolvesFrom = "monolithon",
    description = "A breakneck crag-beast that spends stone like momentum and refuses to slow down.",
    baseStats = { maxHP = 192, attack = 39, defense = 45, speed = 32 },
    moves = { "rally_howl", "burrow_ambush", "faultline_flurry", "quaking_charge" },
    learnset = { { 1, "pebble_bash" }, { 1, "mud_buck" }, { 6, "rally_howl" }, { 12, "sand_blast" }, { 22, "burrow_ambush" }, { 34, "faultline_flurry" }, { 50, "stone_spikes" }, { 68, "quaking_charge" } },
    passive = { name = "Faultline Force", description = "Physical damage rises 15%, and recoil damage taken is reduced by 40%." },
})
RegisterCreature("thundermaw", {
    name = "Thundermaw", type = "storm", portrait = "Portrait_Thundermaw", evolutionOnly = true, evolvesFrom = "voltuff", evolutions = { { to = "stormseer", level = 60 } },
    description = "A broad-shouldered storm hound whose charged coat punishes close contact.",
    baseStats = { maxHP = 143, attack = 38, defense = 25, speed = 42 },
    moves = { "spark_snap", "static_net", "thunder_maul", "storm_dive" },
    learnset = { { 1, "spark_snap" }, { 1, "rally_howl" }, { 6, "static_net" }, { 12, "volt_jolt" }, { 22, "tailwind" }, { 34, "thunder_maul" }, { 50, "storm_dive" }, { 68, "tempest_call" } },
    passive = { name = "Thundercoat", description = "Physical attackers have a 30% chance to be paralyzed." },
})
RegisterCreature("stormseer", {
    name = "Stormseer", type = "storm", portrait = "Portrait_Stormseer", evolutionOnly = true, evolvesFrom = "thundermaw",
    description = "A sharp-eyed tempest mystic that catches spell-current in its mane and sends it back amplified.",
    baseStats = { maxHP = 159, attack = 42, defense = 29, speed = 46 },
    moves = { "mana_siphon", "arcane_surge", "ion_tempest", "overflow" },
    learnset = { { 1, "spark_snap" }, { 1, "volt_jolt" }, { 6, "mana_siphon" }, { 12, "arcane_surge" }, { 22, "prism_burst" }, { 34, "ion_tempest" }, { 50, "overflow" }, { 68, "tailwind" } },
    passive = { name = "Storm Mind", description = "Special damage rises 15%; being hit by a special move restores 3 MP." },
})

-- Classic evolution stages.
RegisterCreature("starclaw", {
    name = "Starclaw", type = "storm", expansion = "classic", portrait = "Portrait_Starclaw", evolutionOnly = true, evolvesFrom = "mooncub", evolutions = { { to = "duskmane", level = 60 } },
    description = "A celestial saber whose claws strike with Ashenvale starlight.",
    baseStats = { maxHP = 138, attack = 38, defense = 24, speed = 42 },
    moves = { "spark_snap", "moonlit_pounce", "starfall_rend", "storm_dive" },
    learnset = { { 1, "spark_snap" }, { 1, "rally_howl" }, { 6, "tailwind" }, { 12, "moonlit_pounce" }, { 22, "static_net" }, { 34, "starfall_rend" }, { 50, "storm_dive" }, { 68, "tempest_call" } },
    passive = { name = "Astral Predator", description = "Speed rises 15%; damage rises 20% against sleeping foes.", profile = { speedBonus = 15, conditionalStatus = "sleep", conditionalDamageBonus = 20 } },
})
RegisterCreature("duskmane", {
    name = "Duskmane", type = "nature", expansion = "classic", portrait = "Portrait_Duskmane", evolutionOnly = true, evolvesFrom = "starclaw",
    description = "A shadowed saber that crosses moonlit cover without stirring a leaf.",
    baseStats = { maxHP = 154, attack = 42, defense = 29, speed = 46 },
    moves = { "smoke_veil", "moonlit_pounce", "eclipse_stalk", "lucid_burst" },
    learnset = { { 1, "sap_sling" }, { 1, "rally_howl" }, { 6, "smoke_veil" }, { 12, "moonlit_pounce" }, { 22, "dream_dust" }, { 34, "eclipse_stalk" }, { 50, "moon_spore" }, { 68, "lucid_burst" } },
    passive = { name = "Shadowmeld", description = "Speed rises 10%; the first damaging hit is reduced by 30%.", profile = { speedBonus = 10, firstDamageGuard = true } },
})
RegisterCreature("obsidrake", {
    name = "Obsidrake", type = "earth", expansion = "classic", portrait = "Portrait_Obsidrake", evolutionOnly = true, evolvesFrom = "cinderwhelp", evolutions = { { to = "flamewing", level = 60 } },
    description = "A Blackrock drake plated in glassy stone over a furnace heart.",
    baseStats = { maxHP = 170, attack = 33, defense = 39, speed = 25 },
    moves = { "obsidian_cinder", "stone_spikes", "blackrock_aegis", "quaking_charge" },
    learnset = { { 1, "pebble_bash" }, { 1, "guard_curl" }, { 6, "ember_ward" }, { 12, "obsidian_cinder" }, { 22, "stone_spikes" }, { 34, "blackrock_aegis" }, { 50, "monolith_crush" }, { 68, "quaking_charge" } },
    passive = { name = "Obsidian Core", description = "Takes 20% less physical damage; contact attackers have a 15% burn chance.", profile = { physicalReduction = 20, contactStatus = "burn", contactStatusChance = 15 } },
})
RegisterCreature("flamewing", {
    name = "Flamewing", type = "fire", expansion = "classic", portrait = "Portrait_Flamewing", evolutionOnly = true, evolvesFrom = "obsidrake",
    description = "A swift drake that hunts above Blackrock's chimneys on burning wings.",
    baseStats = { maxHP = 186, attack = 40, defense = 43, speed = 36 },
    moves = { "scorch_pounce", "obsidian_cinder", "dragonfire_dive", "caldera_burst" },
    learnset = { { 1, "ember_peck" }, { 1, "rally_howl" }, { 6, "scorch_pounce" }, { 12, "obsidian_cinder" }, { 22, "lava_lob" }, { 34, "dragonfire_dive" }, { 50, "inferno_snap" }, { 68, "caldera_burst" } },
    passive = { name = "Dragonfire Instinct", description = "Fire damage rises 20%, and speed rises 10%.", profile = { bonusElement = "fire", elementDamageBonus = 20, speedBonus = 10 } },
})
RegisterCreature("blightmoth", {
    name = "Blightmoth", type = "nature", expansion = "classic", portrait = "Portrait_Blightmoth", evolutionOnly = true, evolvesFrom = "plaguegrub", evolutions = { { to = "carrionguard", level = 60 } },
    description = "A plague moth whose wingbeats spread an intelligent, hungry blight.",
    baseStats = { maxHP = 146, attack = 37, defense = 25, speed = 35 },
    moves = { "plague_bite", "dream_dust", "blightstorm", "life_leech" },
    learnset = { { 1, "sap_sling" }, { 1, "toxic_needle" }, { 6, "dream_dust" }, { 12, "plague_bite" }, { 22, "venom_bloom" }, { 34, "blightstorm" }, { 50, "moon_spore" }, { 68, "life_leech" } },
    passive = { name = "Blight Sovereign", description = "Immune to poison; deals 25% more to poisoned foes and may poison contact attackers.", profile = { immunity = "poison", conditionalStatus = "poison", conditionalDamageBonus = 25, contactStatus = "poison", contactStatusChance = 20 } },
})
RegisterCreature("carrionguard", {
    name = "Carrionguard", type = "nature", expansion = "classic", portrait = "Portrait_Carrionguard", evolutionOnly = true, evolvesFrom = "blightmoth",
    description = "A heavy carrion beetle that converts disease and decay into new shell.",
    baseStats = { maxHP = 168, attack = 41, defense = 36, speed = 39 },
    moves = { "guard_curl", "plague_bite", "carrion_feast", "verdant_renewal" },
    learnset = { { 1, "sap_sling" }, { 1, "guard_curl" }, { 6, "shed_skin" }, { 12, "plague_bite" }, { 22, "spring_mend" }, { 34, "carrion_feast" }, { 50, "life_leech" }, { 68, "verdant_renewal" } },
    passive = { name = "Carrion Renewal", description = "Drains restore 25% more; periodic damage is reduced by 20%.", profile = { drainBonus = 25, periodicReduction = 20 } },
})
RegisterCreature("deepclaw", {
    name = "Deepclaw", type = "water", expansion = "classic", portrait = "Portrait_Deepclaw", evolutionOnly = true, evolvesFrom = "tidecrawler", evolutions = { { to = "stormshell", level = 60 } },
    description = "An abyssal crawler whose shell has endured pressure that crushes ships.",
    baseStats = { maxHP = 176, attack = 34, defense = 41, speed = 20 },
    moves = { "water_ward", "shell_surge", "abyssal_pincer", "deep_current" },
    learnset = { { 1, "foam_dart" }, { 1, "guard_curl" }, { 6, "water_ward" }, { 12, "shell_surge" }, { 22, "burrow_ambush" }, { 34, "abyssal_pincer" }, { 50, "tidal_crash" }, { 68, "deep_current" } },
    passive = { name = "Abyssal Plate", description = "Takes 20% less physical damage; defense rises 20% below half health.", profile = { physicalReduction = 20, lowHealthDefenseBonus = 20 } },
})
RegisterCreature("stormshell", {
    name = "Stormshell", type = "storm", expansion = "classic", portrait = "Portrait_Stormshell", evolutionOnly = true, evolvesFrom = "deepclaw",
    description = "A sea crawler whose shell traps squalls and releases them through its claws.",
    baseStats = { maxHP = 192, attack = 38, defense = 45, speed = 33 },
    moves = { "static_net", "shell_surge", "thunder_carapace", "tempest_call" },
    learnset = { { 1, "spark_snap" }, { 1, "guard_curl" }, { 6, "static_net" }, { 12, "shell_surge" }, { 22, "tailwind" }, { 34, "thunder_carapace" }, { 50, "tempest_call" }, { 68, "tidal_crash" } },
    passive = { name = "Tempest Shell", description = "Takes 15% less special damage; contact attackers have a 20% paralysis chance.", profile = { specialReduction = 15, contactStatus = "paralysis", contactStatusChance = 20 } },
})

-- The Burning Crusade evolution stages.
RegisterCreature("netherlynx", {
    name = "Netherlynx", type = "storm", expansion = "tbc", portrait = "Portrait_Netherlynx", evolutionOnly = true, evolvesFrom = "netherkit", evolutions = { { to = "voidmaw", level = 60 } },
    description = "A phase-stalking lynx that hunts between Netherstorm's broken seconds.",
    baseStats = { maxHP = 136, attack = 40, defense = 22, speed = 45 },
    moves = { "mana_siphon", "nether_claw", "netherstep", "storm_dive" },
    learnset = { { 1, "spark_snap" }, { 1, "mana_siphon" }, { 6, "tailwind" }, { 12, "nether_claw" }, { 22, "prism_burst" }, { 34, "netherstep" }, { 50, "storm_dive" }, { 68, "skybreaker" } },
    passive = { name = "Phase Hunter", description = "Earth damage is reduced by 35%; round-one speed rises 20%.", profile = { earthReduction = 35, firstRoundSpeedBonus = 20 } },
})
RegisterCreature("voidmaw", {
    name = "Voidmaw", type = "storm", expansion = "tbc", portrait = "Portrait_Voidmaw", evolutionOnly = true, evolvesFrom = "netherlynx",
    description = "A void-swollen predator that drinks spells before they finish landing.",
    baseStats = { maxHP = 152, attack = 44, defense = 27, speed = 49 },
    moves = { "arcane_surge", "nether_claw", "void_siphon", "prismatic_nova" },
    learnset = { { 1, "spark_snap" }, { 1, "mana_siphon" }, { 6, "arcane_surge" }, { 12, "nether_claw" }, { 22, "overflow" }, { 34, "void_siphon" }, { 50, "prismatic_nova" }, { 68, "ion_tempest" } },
    passive = { name = "Void Hunger", description = "Special damage rises 15%; taking a special hit restores 4 MP.", profile = { specialDamageBonus = 15, manaOnSpecialHit = 4 } },
})
RegisterCreature("fungalord", {
    name = "Fungalord", type = "nature", expansion = "tbc", portrait = "Portrait_Fungalord", evolutionOnly = true, evolvesFrom = "sporebud", evolutions = { { to = "glowcap", level = 60 } },
    description = "A walking mushroom colony that regrows faster than most foes can wound it.",
    baseStats = { maxHP = 174, attack = 30, defense = 38, speed = 22 },
    moves = { "spring_mend", "shed_skin", "fungal_rebirth", "life_leech" },
    learnset = { { 1, "sap_sling" }, { 1, "spring_mend" }, { 6, "shed_skin" }, { 12, "soporific_spores" }, { 22, "venom_bloom" }, { 34, "fungal_rebirth" }, { 50, "life_leech" }, { 68, "verdant_renewal" } },
    passive = { name = "Mycelial Heart", description = "Healing rises 25%; recovers 1/24 health each round unless poisoned.", profile = { healingBonus = 25, recoveryDivisor = 24, recoveryBlockedByPoison = true } },
})
RegisterCreature("glowcap", {
    name = "Glowcap", type = "nature", expansion = "tbc", portrait = "Portrait_Glowcap", evolutionOnly = true, evolvesFrom = "fungalord",
    description = "A luminous spore sage whose colors lull hostile thoughts into dreams.",
    baseStats = { maxHP = 190, attack = 36, defense = 42, speed = 36 },
    moves = { "dream_dust", "soporific_spores", "phosphor_dream", "eclipse_dream" },
    learnset = { { 1, "sap_sling" }, { 1, "spore_puff" }, { 6, "dream_dust" }, { 12, "soporific_spores" }, { 22, "moon_spore" }, { 34, "phosphor_dream" }, { 50, "lucid_burst" }, { 68, "eclipse_dream" } },
    passive = { name = "Luminous Dream", description = "Immune to sleep; special damage rises 15% and ailment resistance rises 10%.", profile = { immunity = "sleep", specialDamageBonus = 15, statusResistance = 10 } },
})
RegisterCreature("felravager", {
    name = "Felravager", type = "fire", expansion = "tbc", portrait = "Portrait_Felravager", evolutionOnly = true, evolvesFrom = "felboarlet", evolutions = { { to = "ironhide", level = 60 } },
    description = "A fel-fed ravager that turns every wound into another step of its charge.",
    baseStats = { maxHP = 150, attack = 43, defense = 27, speed = 37 },
    moves = { "scorch_pounce", "fel_gore", "felstorm_charge", "wildfire_rend" },
    learnset = { { 1, "ember_peck" }, { 1, "rally_howl" }, { 6, "scorch_pounce" }, { 12, "fel_gore" }, { 22, "lava_lob" }, { 34, "felstorm_charge" }, { 50, "inferno_snap" }, { 68, "wildfire_rend" } },
    passive = { name = "Fel Overdrive", description = "Physical damage rises 20%, burn chances rise 10%, and recoil falls 25%.", profile = { physicalDamageBonus = 20, burnChanceBonus = 10, recoilReduction = 25 } },
})
RegisterCreature("ironhide", {
    name = "Ironhide", type = "earth", expansion = "tbc", portrait = "Portrait_Ironhide", evolutionOnly = true, evolvesFrom = "felravager",
    description = "A Hellfire boar whose fel rage cooled into nearly unbreakable armor.",
    baseStats = { maxHP = 182, attack = 47, defense = 43, speed = 41 },
    moves = { "guard_curl", "fel_gore", "adamant_guard", "magma_aegis" },
    learnset = { { 1, "pebble_bash" }, { 1, "guard_curl" }, { 6, "ember_ward" }, { 12, "fel_gore" }, { 22, "stone_spikes" }, { 34, "adamant_guard" }, { 50, "quaking_charge" }, { 68, "magma_aegis" } },
    passive = { name = "Adamant Hide", description = "Defense rises 35% below half health; ailment resistance rises 15%.", profile = { lowHealthDefenseBonus = 35, statusResistance = 15 } },
})

-- Wrath of the Lich King evolution stages.
RegisterCreature("rimewing", {
    name = "Rimewing", type = "water", expansion = "wotlk", portrait = "Portrait_Rimewing", evolutionOnly = true, evolvesFrom = "frostbroodling", evolutions = { { to = "glaciguard", level = 60 } },
    description = "A swift frost proto-drake that pulls a blizzard behind every wingbeat.",
    baseStats = { maxHP = 146, attack = 39, defense = 27, speed = 41 },
    moves = { "flash_freeze", "frostbreath", "rime_tempest", "permafrost_lance" },
    learnset = { { 1, "foam_dart" }, { 1, "ice_needle" }, { 6, "flash_freeze" }, { 12, "frostbreath" }, { 22, "frost_shock" }, { 34, "rime_tempest" }, { 50, "permafrost_lance" }, { 68, "deep_current" } },
    passive = { name = "Rime Sovereign", description = "Water damage rises 20%, freeze chance rises 10%, and speed rises 10%.", profile = { bonusElement = "water", elementDamageBonus = 20, freezeChanceBonus = 10, speedBonus = 10 } },
})
RegisterCreature("glaciguard", {
    name = "Glaciguard", type = "water", expansion = "wotlk", portrait = "Portrait_Glaciguard", evolutionOnly = true, evolvesFrom = "rimewing",
    description = "A glacial proto-drake built like a fortress and just as patient.",
    baseStats = { maxHP = 180, attack = 43, defense = 45, speed = 45 },
    moves = { "guard_curl", "frostbreath", "glacial_fortress", "monsoon_bulwark" },
    learnset = { { 1, "foam_dart" }, { 1, "guard_curl" }, { 6, "water_ward" }, { 12, "frostbreath" }, { 22, "spring_mend" }, { 34, "glacial_fortress" }, { 50, "monsoon_bulwark" }, { 68, "permafrost_lance" } },
    passive = { name = "Glacier Soul", description = "Defense rises 20%, freeze cannot land, and shielded rounds restore 1/32 health.", profile = { defenseBonus = 20, immunity = "freeze", recoveryDivisor = 32, recoveryRequiresShield = true } },
})
RegisterCreature("runebear", {
    name = "Runebear", type = "earth", expansion = "wotlk", portrait = "Portrait_Runebear", evolutionOnly = true, evolvesFrom = "runecub", evolutions = { { to = "stormursine", level = 60 } },
    description = "A titan-marked bear that turns carved runes into earthshaking force.",
    baseStats = { maxHP = 178, attack = 40, defense = 40, speed = 24 },
    moves = { "stone_spikes", "rune_slam", "runequake", "monolith_crush" },
    learnset = { { 1, "pebble_bash" }, { 1, "guard_curl" }, { 6, "stone_spikes" }, { 12, "rune_slam" }, { 22, "burrow_ambush" }, { 34, "runequake" }, { 50, "monolith_crush" }, { 68, "quaking_charge" } },
    passive = { name = "Titan Runes", description = "Physical damage rises 15%, stun chances rise 10%, and recoil falls 40%.", profile = { physicalDamageBonus = 15, stunChanceBonus = 10, recoilReduction = 40 } },
})
RegisterCreature("stormursine", {
    name = "Stormursine", type = "storm", expansion = "wotlk", portrait = "Portrait_Stormursine", evolutionOnly = true, evolvesFrom = "runebear",
    description = "A rune bear that learned to read the language written inside thunder.",
    baseStats = { maxHP = 194, attack = 44, defense = 44, speed = 39 },
    moves = { "static_net", "rune_slam", "stormscript", "ion_tempest" },
    learnset = { { 1, "spark_snap" }, { 1, "rally_howl" }, { 6, "static_net" }, { 12, "rune_slam" }, { 22, "arcane_surge" }, { 34, "stormscript" }, { 50, "thunder_maul" }, { 68, "ion_tempest" } },
    passive = { name = "Storm Script", description = "Special damage rises 20%, paralysis chance rises 10%, and taking special hits restores 3 MP.", profile = { specialDamageBonus = 20, paralysisChanceBonus = 10, manaOnSpecialHit = 3 } },
})
RegisterCreature("soulreaper", {
    name = "Soulreaper", type = "nature", expansion = "wotlk", portrait = "Portrait_Soulreaper", evolutionOnly = true, evolvesFrom = "geistling", evolutions = { { to = "gravewarden", level = 60 } },
    description = "An Icecrown reaper that scents weakness in both flesh and spirit.",
    baseStats = { maxHP = 144, attack = 41, defense = 25, speed = 40 },
    moves = { "nightmare_nectar", "grave_chill", "soul_harvest", "eclipse_dream" },
    learnset = { { 1, "sap_sling" }, { 1, "toxic_needle" }, { 6, "nightmare_nectar" }, { 12, "grave_chill" }, { 22, "life_leech" }, { 34, "soul_harvest" }, { 50, "eclipse_dream" }, { 68, "lucid_burst" } },
    passive = { name = "Soul Reaper", description = "Damage rises 20% against any ailing foe; drains restore 30% more.", profile = { conditionalAnyMajor = true, conditionalDamageBonus = 20, drainBonus = 30 } },
})
RegisterCreature("gravewarden", {
    name = "Gravewarden", type = "earth", expansion = "wotlk", portrait = "Portrait_Gravewarden", evolutionOnly = true, evolvesFrom = "soulreaper",
    description = "A funerary sentinel assembled from frost, bone, and stubborn unfinished duty.",
    baseStats = { maxHP = 184, attack = 45, defense = 44, speed = 44 },
    moves = { "guard_curl", "grave_chill", "tomb_ward", "rewind_cycle" },
    learnset = { { 1, "pebble_bash" }, { 1, "guard_curl" }, { 6, "shed_skin" }, { 12, "grave_chill" }, { 22, "stone_spikes" }, { 34, "tomb_ward" }, { 50, "rewind_cycle" }, { 68, "verdant_renewal" } },
    passive = { name = "Grave Aegis", description = "Periodic damage falls 25%, defense rises 30% below half, and clear rounds restore 1/48 health.", profile = { periodicReduction = 25, lowHealthDefenseBonus = 30, recoveryDivisor = 48, recoveryRequiresClearMajor = true } },
})

-- Kalimdor zone families. The stable base token remains the ownership key;
-- evolution forms are presentation/combat forms and are never independently captured.
RegisterCreature("wispseed", {
    name = "Wispseed", type = "nature", expansion = "kalimdor", zone = "Ashenvale", portrait = "Portrait_Wispseed", evolutions = { { to = "starbough", level = 28 } },
    description = "A young native of Ashenvale, shaped around Forest Glimmer.",
    baseStats = { maxHP = 110, attack = 24, defense = 18, speed = 30 },
    moves = { "sap_sling", "toxic_needle", "spore_puff", "forest_glimmer" },
    learnset = { { 1, "sap_sling" }, { 1, "toxic_needle" }, { 6, "spore_puff" }, { 12, "spring_mend" }, { 22, "shed_skin" }, { 34, "forest_glimmer" }, { 50, "venom_bloom" }, { 68, "life_leech" } },
    passive = { name = "Grove Spark", description = "Moonlit forest magic sharpens accuracy and healing.", profile = { accuracyBonus = 5, healingBonus = 5 } },
})
RegisterCreature("starbough", {
    name = "Starbough", type = "storm", expansion = "kalimdor", zone = "Ashenvale", portrait = "Portrait_Starbough", evolutionOnly = true, evolvesFrom = "wispseed", evolutions = { { to = "sentinelroot", level = 60 } },
    description = "A evolved guardian of Ashenvale, shaped around Astral Barrage.",
    baseStats = { maxHP = 142, attack = 37, defense = 25, speed = 42 },
    moves = { "spark_snap", "static_net", "volt_jolt", "astral_barrage" },
    learnset = { { 1, "spark_snap" }, { 1, "static_net" }, { 6, "volt_jolt" }, { 12, "mana_siphon" }, { 22, "arcane_surge" }, { 34, "astral_barrage" }, { 50, "tailwind" }, { 68, "tempest_call" } },
    passive = { name = "Astral Canopy", description = "Special damage rises 15%; taking special hits restores 2 MP.", profile = { specialDamageBonus = 15, manaOnSpecialHit = 2 } },
})
RegisterCreature("sentinelroot", {
    name = "Sentinelroot", type = "nature", expansion = "kalimdor", zone = "Ashenvale", portrait = "Portrait_Sentinelroot", evolutionOnly = true, evolvesFrom = "starbough",
    description = "A evolved guardian of Ashenvale, shaped around Sentinel Grove.",
    baseStats = { maxHP = 168, attack = 41, defense = 39, speed = 46 },
    moves = { "sap_sling", "toxic_needle", "spore_puff", "sentinel_grove" },
    learnset = { { 1, "sap_sling" }, { 1, "toxic_needle" }, { 6, "spore_puff" }, { 12, "spring_mend" }, { 22, "shed_skin" }, { 34, "sentinel_grove" }, { 50, "venom_bloom" }, { 68, "life_leech" } },
    passive = { name = "Sentinel Bark", description = "Physical damage falls 18% and healing rises 15%.", profile = { physicalReduction = 18, healingBonus = 15 } },
})
RegisterCreature("runescale", {
    name = "Runescale", type = "storm", expansion = "kalimdor", zone = "Azshara", portrait = "Portrait_Runescale", evolutions = { { to = "tiderune", level = 28 } },
    description = "A young native of Azshara, shaped around Ley Surge.",
    baseStats = { maxHP = 106, attack = 28, defense = 16, speed = 33 },
    moves = { "spark_snap", "static_net", "volt_jolt", "ley_surge" },
    learnset = { { 1, "spark_snap" }, { 1, "static_net" }, { 6, "volt_jolt" }, { 12, "mana_siphon" }, { 22, "arcane_surge" }, { 34, "ley_surge" }, { 50, "tailwind" }, { 68, "tempest_call" } },
    passive = { name = "Ley Drinker", description = "Taking special hits restores 2 MP; special damage rises 5%.", profile = { manaOnSpecialHit = 2, specialDamageBonus = 5 } },
})
RegisterCreature("tiderune", {
    name = "Tiderune", type = "water", expansion = "kalimdor", zone = "Azshara", portrait = "Portrait_Tiderune", evolutionOnly = true, evolvesFrom = "runescale", evolutions = { { to = "tempestcoil", level = 60 } },
    description = "A evolved guardian of Azshara, shaped around Arcane Undertow.",
    baseStats = { maxHP = 150, attack = 37, defense = 28, speed = 38 },
    moves = { "foam_dart", "tide_slap", "ice_needle", "arcane_undertow" },
    learnset = { { 1, "foam_dart" }, { 1, "tide_slap" }, { 6, "ice_needle" }, { 12, "spring_mend" }, { 22, "water_ward" }, { 34, "arcane_undertow" }, { 50, "tidal_crash" }, { 68, "deep_current" } },
    passive = { name = "Tidal Syntax", description = "Special damage falls 12%; drain healing rises 20 points.", profile = { specialReduction = 12, drainBonus = 20 } },
})
RegisterCreature("tempestcoil", {
    name = "Tempestcoil", type = "storm", expansion = "kalimdor", zone = "Azshara", portrait = "Portrait_Tempestcoil", evolutionOnly = true, evolvesFrom = "tiderune",
    description = "A evolved guardian of Azshara, shaped around Shattered Leyline.",
    baseStats = { maxHP = 166, attack = 41, defense = 32, speed = 45 },
    moves = { "spark_snap", "static_net", "volt_jolt", "shattered_leyline" },
    learnset = { { 1, "spark_snap" }, { 1, "static_net" }, { 6, "volt_jolt" }, { 12, "mana_siphon" }, { 22, "arcane_surge" }, { 34, "shattered_leyline" }, { 50, "tailwind" }, { 68, "tempest_call" } },
    passive = { name = "Arcane Rupture", description = "Special damage rises 20% and paralysis chances rise 10%.", profile = { specialDamageBonus = 20, paralysisChanceBonus = 10 } },
})
RegisterCreature("crystalhorn", {
    name = "Crystalhorn", type = "earth", expansion = "kalimdor", zone = "Azuremyst Isle", portrait = "Portrait_Crystalhorn", evolutions = { { to = "lightstride", level = 28 } },
    description = "A young native of Azuremyst Isle, shaped around Naaru Prism.",
    baseStats = { maxHP = 122, attack = 23, defense = 24, speed = 19 },
    moves = { "pebble_bash", "mud_buck", "guard_curl", "naaru_prism" },
    learnset = { { 1, "pebble_bash" }, { 1, "mud_buck" }, { 6, "guard_curl" }, { 12, "sand_blast" }, { 22, "stone_spikes" }, { 34, "naaru_prism" }, { 50, "burrow_ambush" }, { 68, "quaking_charge" } },
    passive = { name = "Resonant Hide", description = "Ailment resistance rises 10%; shields reduce 38% damage.", profile = { statusResistance = 10, shieldReduction = 38 } },
})
RegisterCreature("lightstride", {
    name = "Lightstride", type = "nature", expansion = "kalimdor", zone = "Azuremyst Isle", portrait = "Portrait_Lightstride", evolutionOnly = true, evolvesFrom = "crystalhorn", evolutions = { { to = "gemcrown", level = 60 } },
    description = "A evolved guardian of Azuremyst Isle, shaped around Exodar Radiance.",
    baseStats = { maxHP = 160, attack = 34, defense = 33, speed = 31 },
    moves = { "sap_sling", "toxic_needle", "spore_puff", "exodar_radiance" },
    learnset = { { 1, "sap_sling" }, { 1, "toxic_needle" }, { 6, "spore_puff" }, { 12, "spring_mend" }, { 22, "shed_skin" }, { 34, "exodar_radiance" }, { 50, "venom_bloom" }, { 68, "life_leech" } },
    passive = { name = "Naaru Grace", description = "Healing rises 25%; each round restores 1/36 maximum health.", profile = { healingBonus = 25, recoveryDivisor = 36 } },
})
RegisterCreature("gemcrown", {
    name = "Gemcrown", type = "earth", expansion = "kalimdor", zone = "Azuremyst Isle", portrait = "Portrait_Gemcrown", evolutionOnly = true, evolvesFrom = "lightstride",
    description = "A evolved guardian of Azuremyst Isle, shaped around Crystal Bastion.",
    baseStats = { maxHP = 176, attack = 38, defense = 43, speed = 35 },
    moves = { "pebble_bash", "mud_buck", "guard_curl", "crystal_bastion" },
    learnset = { { 1, "pebble_bash" }, { 1, "mud_buck" }, { 6, "guard_curl" }, { 12, "sand_blast" }, { 22, "stone_spikes" }, { 34, "crystal_bastion" }, { 50, "burrow_ambush" }, { 68, "quaking_charge" } },
    passive = { name = "Exodar Crystal", description = "Defense rises 20% and physical damage falls 10%.", profile = { defenseBonus = 20, physicalReduction = 10 } },
})
RegisterCreature("bloodspore", {
    name = "Bloodspore", type = "nature", expansion = "kalimdor", zone = "Bloodmyst Isle", portrait = "Portrait_Bloodspore", evolutions = { { to = "corruptbloom", level = 28 } },
    description = "A young native of Bloodmyst Isle, shaped around Crimson Spores.",
    baseStats = { maxHP = 120, attack = 25, defense = 20, speed = 21 },
    moves = { "sap_sling", "toxic_needle", "spore_puff", "crimson_spores" },
    learnset = { { 1, "sap_sling" }, { 1, "toxic_needle" }, { 6, "spore_puff" }, { 12, "spring_mend" }, { 22, "shed_skin" }, { 34, "crimson_spores" }, { 50, "venom_bloom" }, { 68, "life_leech" } },
    passive = { name = "Mutated Sap", description = "Poison chances rise 10%; drains restore 5 points more.", profile = { poisonChanceBonus = 10, drainBonus = 5 } },
})
RegisterCreature("corruptbloom", {
    name = "Corruptbloom", type = "nature", expansion = "kalimdor", zone = "Bloodmyst Isle", portrait = "Portrait_Corruptbloom", evolutionOnly = true, evolvesFrom = "bloodspore", evolutions = { { to = "ravagecap", level = 60 } },
    description = "A evolved guardian of Bloodmyst Isle, shaped around Corruption Bloom.",
    baseStats = { maxHP = 150, attack = 38, defense = 27, speed = 34 },
    moves = { "sap_sling", "toxic_needle", "spore_puff", "corruption_bloom" },
    learnset = { { 1, "sap_sling" }, { 1, "toxic_needle" }, { 6, "spore_puff" }, { 12, "spring_mend" }, { 22, "shed_skin" }, { 34, "corruption_bloom" }, { 50, "venom_bloom" }, { 68, "life_leech" } },
    passive = { name = "Blood Bloom", description = "Damage rises 20% against Poison; drains restore 15 points more.", profile = { conditionalStatus = "poison", conditionalDamageBonus = 20, drainBonus = 15 } },
})
RegisterCreature("ravagecap", {
    name = "Ravagecap", type = "fire", expansion = "kalimdor", zone = "Bloodmyst Isle", portrait = "Portrait_Ravagecap", evolutionOnly = true, evolvesFrom = "corruptbloom",
    description = "A evolved guardian of Bloodmyst Isle, shaped around Bloodmyst Frenzy.",
    baseStats = { maxHP = 166, attack = 42, defense = 31, speed = 38 },
    moves = { "ember_peck", "lava_lob", "smoke_veil", "bloodmyst_frenzy" },
    learnset = { { 1, "ember_peck" }, { 1, "lava_lob" }, { 6, "smoke_veil" }, { 12, "scorch_pounce" }, { 22, "ember_ward" }, { 34, "bloodmyst_frenzy" }, { 50, "ember_sip" }, { 68, "inferno_snap" } },
    passive = { name = "Unstable Carapace", description = "Physical damage rises 15%; contact attackers risk Poison.", profile = { physicalDamageBonus = 15, contactStatus = "poison", contactStatusChance = 25 } },
})
RegisterCreature("gloomcub", {
    name = "Gloomcub", type = "nature", expansion = "kalimdor", zone = "Darkshore", portrait = "Portrait_Gloomcub", evolutions = { { to = "shadowstalker", level = 28 } },
    description = "A young native of Darkshore, shaped around Moonfall Ambush.",
    baseStats = { maxHP = 108, attack = 26, defense = 17, speed = 32 },
    moves = { "sap_sling", "toxic_needle", "spore_puff", "moonfall_ambush" },
    learnset = { { 1, "sap_sling" }, { 1, "toxic_needle" }, { 6, "spore_puff" }, { 12, "spring_mend" }, { 22, "shed_skin" }, { 34, "moonfall_ambush" }, { 50, "venom_bloom" }, { 68, "life_leech" } },
    passive = { name = "Twilight Pelt", description = "Round-one speed rises 12% and accuracy rises 4%.", profile = { firstRoundSpeedBonus = 12, accuracyBonus = 4 } },
})
RegisterCreature("shadowstalker", {
    name = "Shadowstalker", type = "nature", expansion = "kalimdor", zone = "Darkshore", portrait = "Portrait_Shadowstalker", evolutionOnly = true, evolvesFrom = "gloomcub", evolutions = { { to = "moontide", level = 60 } },
    description = "A evolved guardian of Darkshore, shaped around Blackshore Pounce.",
    baseStats = { maxHP = 142, attack = 40, defense = 24, speed = 45 },
    moves = { "sap_sling", "toxic_needle", "spore_puff", "blackshore_pounce" },
    learnset = { { 1, "sap_sling" }, { 1, "toxic_needle" }, { 6, "spore_puff" }, { 12, "spring_mend" }, { 22, "shed_skin" }, { 34, "blackshore_pounce" }, { 50, "venom_bloom" }, { 68, "life_leech" } },
    passive = { name = "Night Hunter", description = "Speed rises 15%; the first damaging hit is reduced 30%.", profile = { speedBonus = 15, firstDamageGuard = true } },
})
RegisterCreature("moontide", {
    name = "Moontide", type = "water", expansion = "kalimdor", zone = "Darkshore", portrait = "Portrait_Moontide", evolutionOnly = true, evolvesFrom = "shadowstalker",
    description = "A evolved guardian of Darkshore, shaped around Lunar Riptide.",
    baseStats = { maxHP = 158, attack = 44, defense = 29, speed = 49 },
    moves = { "foam_dart", "tide_slap", "ice_needle", "lunar_riptide" },
    learnset = { { 1, "foam_dart" }, { 1, "tide_slap" }, { 6, "ice_needle" }, { 12, "spring_mend" }, { 22, "water_ward" }, { 34, "lunar_riptide" }, { 50, "tidal_crash" }, { 68, "deep_current" } },
    passive = { name = "Darkshore Tide", description = "Healing rises 15%; drains restore 20 points more.", profile = { healingBonus = 15, drainBonus = 20 } },
})
RegisterCreature("kodocalf", {
    name = "Kodocalf", type = "earth", expansion = "kalimdor", zone = "Desolace", portrait = "Portrait_Kodocalf", evolutions = { { to = "rumbleback", level = 28 } },
    description = "A young native of Desolace, shaped around Dust Trample.",
    baseStats = { maxHP = 132, attack = 25, defense = 27, speed = 14 },
    moves = { "pebble_bash", "mud_buck", "guard_curl", "dust_trample" },
    learnset = { { 1, "pebble_bash" }, { 1, "mud_buck" }, { 6, "guard_curl" }, { 12, "sand_blast" }, { 22, "stone_spikes" }, { 34, "dust_trample" }, { 50, "burrow_ambush" }, { 68, "quaking_charge" } },
    passive = { name = "Kodo Endurance", description = "Physical damage falls 10% and ailment resistance rises 5%.", profile = { physicalReduction = 10, statusResistance = 5 } },
})
RegisterCreature("rumbleback", {
    name = "Rumbleback", type = "earth", expansion = "kalimdor", zone = "Desolace", portrait = "Portrait_Rumbleback", evolutionOnly = true, evolvesFrom = "kodocalf", evolutions = { { to = "spiritback", level = 60 } },
    description = "A evolved guardian of Desolace, shaped around Desolation Quake.",
    baseStats = { maxHP = 188, attack = 40, defense = 45, speed = 22 },
    moves = { "pebble_bash", "mud_buck", "guard_curl", "desolation_quake" },
    learnset = { { 1, "pebble_bash" }, { 1, "mud_buck" }, { 6, "guard_curl" }, { 12, "sand_blast" }, { 22, "stone_spikes" }, { 34, "desolation_quake" }, { 50, "burrow_ambush" }, { 68, "quaking_charge" } },
    passive = { name = "Centaur Breaker", description = "Physical damage rises 20%, stun chances 10%, recoil falls 25%.", profile = { physicalDamageBonus = 20, stunChanceBonus = 10, recoilReduction = 25 } },
})
RegisterCreature("spiritback", {
    name = "Spiritback", type = "nature", expansion = "kalimdor", zone = "Desolace", portrait = "Portrait_Spiritback", evolutionOnly = true, evolvesFrom = "rumbleback",
    description = "A evolved guardian of Desolace, shaped around Ancestral Stampede.",
    baseStats = { maxHP = 204, attack = 44, defense = 49, speed = 29 },
    moves = { "sap_sling", "toxic_needle", "spore_puff", "ancestral_stampede" },
    learnset = { { 1, "sap_sling" }, { 1, "toxic_needle" }, { 6, "spore_puff" }, { 12, "spring_mend" }, { 22, "shed_skin" }, { 34, "ancestral_stampede" }, { 50, "venom_bloom" }, { 68, "life_leech" } },
    passive = { name = "Ancestral Echo", description = "Clear rounds restore health; damage rises 15% against ailing foes.", profile = { recoveryDivisor = 36, recoveryRequiresClearMajor = true, conditionalAnyMajor = true, conditionalDamageBonus = 15 } },
})
RegisterCreature("scorpidling", {
    name = "Scorpidling", type = "earth", expansion = "kalimdor", zone = "Durotar", portrait = "Portrait_Scorpidling", evolutions = { { to = "razorclaw", level = 28 } },
    description = "A young native of Durotar, shaped around Durotar Sting.",
    baseStats = { maxHP = 118, attack = 27, defense = 23, speed = 20 },
    moves = { "pebble_bash", "mud_buck", "guard_curl", "durotar_sting" },
    learnset = { { 1, "pebble_bash" }, { 1, "mud_buck" }, { 6, "guard_curl" }, { 12, "sand_blast" }, { 22, "stone_spikes" }, { 34, "durotar_sting" }, { 50, "burrow_ambush" }, { 68, "quaking_charge" } },
    passive = { name = "Red Carapace", description = "Physical damage falls 8%; contact attackers risk Poison.", profile = { physicalReduction = 8, contactStatus = "poison", contactStatusChance = 10 } },
})
RegisterCreature("razorclaw", {
    name = "Razorclaw", type = "earth", expansion = "kalimdor", zone = "Durotar", portrait = "Portrait_Razorclaw", evolutionOnly = true, evolvesFrom = "scorpidling", evolutions = { { to = "venomplate", level = 60 } },
    description = "A evolved guardian of Durotar, shaped around Razorwind Sting.",
    baseStats = { maxHP = 152, attack = 42, defense = 31, speed = 35 },
    moves = { "pebble_bash", "mud_buck", "guard_curl", "razorwind_sting" },
    learnset = { { 1, "pebble_bash" }, { 1, "mud_buck" }, { 6, "guard_curl" }, { 12, "sand_blast" }, { 22, "stone_spikes" }, { 34, "razorwind_sting" }, { 50, "burrow_ambush" }, { 68, "quaking_charge" } },
    passive = { name = "Razor Frenzy", description = "Physical damage rises 20% and speed rises 10%.", profile = { physicalDamageBonus = 20, speedBonus = 10 } },
})
RegisterCreature("venomplate", {
    name = "Venomplate", type = "nature", expansion = "kalimdor", zone = "Durotar", portrait = "Portrait_Venomplate", evolutionOnly = true, evolvesFrom = "razorclaw",
    description = "A evolved guardian of Durotar, shaped around Red Dust Venom.",
    baseStats = { maxHP = 172, attack = 46, defense = 42, speed = 39 },
    moves = { "sap_sling", "toxic_needle", "spore_puff", "red_dust_venom" },
    learnset = { { 1, "sap_sling" }, { 1, "toxic_needle" }, { 6, "spore_puff" }, { 12, "spring_mend" }, { 22, "shed_skin" }, { 34, "red_dust_venom" }, { 50, "venom_bloom" }, { 68, "life_leech" } },
    passive = { name = "Scorpid Sovereign", description = "Poison immune; defense rises below half health; Poison chance +10%.", profile = { immunity = "poison", lowHealthDefenseBonus = 25, poisonChanceBonus = 10 } },
})
RegisterCreature("mirecroaker", {
    name = "Mirecroaker", type = "water", expansion = "kalimdor", zone = "Dustwallow Marsh", portrait = "Portrait_Mirecroaker", evolutions = { { to = "dreadcroak", level = 28 } },
    description = "A young native of Dustwallow Marsh, shaped around Bog Belch.",
    baseStats = { maxHP = 128, attack = 22, defense = 25, speed = 15 },
    moves = { "foam_dart", "tide_slap", "ice_needle", "bog_belch" },
    learnset = { { 1, "foam_dart" }, { 1, "tide_slap" }, { 6, "ice_needle" }, { 12, "spring_mend" }, { 22, "water_ward" }, { 34, "bog_belch" }, { 50, "tidal_crash" }, { 68, "deep_current" } },
    passive = { name = "Bogskin", description = "Periodic damage falls 10% and ailment resistance rises 5%.", profile = { periodicReduction = 10, statusResistance = 5 } },
})
RegisterCreature("dreadcroak", {
    name = "Dreadcroak", type = "water", expansion = "kalimdor", zone = "Dustwallow Marsh", portrait = "Portrait_Dreadcroak", evolutionOnly = true, evolvesFrom = "mirecroaker", evolutions = { { to = "marshwarden", level = 60 } },
    description = "A evolved guardian of Dustwallow Marsh, shaped around Witch Hill Wave.",
    baseStats = { maxHP = 166, attack = 36, defense = 34, speed = 27 },
    moves = { "foam_dart", "tide_slap", "ice_needle", "witch_hill_wave" },
    learnset = { { 1, "foam_dart" }, { 1, "tide_slap" }, { 6, "ice_needle" }, { 12, "spring_mend" }, { 22, "water_ward" }, { 34, "witch_hill_wave" }, { 50, "tidal_crash" }, { 68, "deep_current" } },
    passive = { name = "Dread Chorus", description = "Damage rises 25% against Sleep; special damage rises 10%.", profile = { conditionalStatus = "sleep", conditionalDamageBonus = 25, specialDamageBonus = 10 } },
})
RegisterCreature("marshwarden", {
    name = "Marshwarden", type = "nature", expansion = "kalimdor", zone = "Dustwallow Marsh", portrait = "Portrait_Marshwarden", evolutionOnly = true, evolvesFrom = "dreadcroak",
    description = "A evolved guardian of Dustwallow Marsh, shaped around Theramore Mire.",
    baseStats = { maxHP = 184, attack = 40, defense = 44, speed = 31 },
    moves = { "sap_sling", "toxic_needle", "spore_puff", "theramore_mire" },
    learnset = { { 1, "sap_sling" }, { 1, "toxic_needle" }, { 6, "spore_puff" }, { 12, "spring_mend" }, { 22, "shed_skin" }, { 34, "theramore_mire" }, { 50, "venom_bloom" }, { 68, "life_leech" } },
    passive = { name = "Marsh Mender", description = "Healing rises 25%; recovers 1/28 health unless poisoned.", profile = { healingBonus = 25, recoveryDivisor = 28, recoveryBlockedByPoison = true } },
})
RegisterCreature("taintseed", {
    name = "Taintseed", type = "nature", expansion = "kalimdor", zone = "Felwood", portrait = "Portrait_Taintseed", evolutions = { { to = "felbloom", level = 28 } },
    description = "A young native of Felwood, shaped around Fel Sap.",
    baseStats = { maxHP = 116, attack = 25, defense = 19, speed = 23 },
    moves = { "sap_sling", "toxic_needle", "spore_puff", "fel_sap" },
    learnset = { { 1, "sap_sling" }, { 1, "toxic_needle" }, { 6, "spore_puff" }, { 12, "spring_mend" }, { 22, "shed_skin" }, { 34, "fel_sap" }, { 50, "venom_bloom" }, { 68, "life_leech" } },
    passive = { name = "Fel Osmosis", description = "Drains restore 15 points more and Poison chances rise 5%.", profile = { drainBonus = 15, poisonChanceBonus = 5 } },
})
RegisterCreature("felbloom", {
    name = "Felbloom", type = "fire", expansion = "kalimdor", zone = "Felwood", portrait = "Portrait_Felbloom", evolutionOnly = true, evolvesFrom = "taintseed", evolutions = { { to = "cleansprout", level = 60 } },
    description = "A evolved guardian of Felwood, shaped around Demonic Overgrowth.",
    baseStats = { maxHP = 148, attack = 40, defense = 26, speed = 36 },
    moves = { "ember_peck", "lava_lob", "smoke_veil", "demonic_overgrowth" },
    learnset = { { 1, "ember_peck" }, { 1, "lava_lob" }, { 6, "smoke_veil" }, { 12, "scorch_pounce" }, { 22, "ember_ward" }, { 34, "demonic_overgrowth" }, { 50, "ember_sip" }, { 68, "inferno_snap" } },
    passive = { name = "Corruption Heart", description = "Fire damage rises 20% and Burn chances rise 10%.", profile = { bonusElement = "fire", elementDamageBonus = 20, burnChanceBonus = 10 } },
})
RegisterCreature("cleansprout", {
    name = "Cleansprout", type = "nature", expansion = "kalimdor", zone = "Felwood", portrait = "Portrait_Cleansprout", evolutionOnly = true, evolvesFrom = "felbloom",
    description = "A evolved guardian of Felwood, shaped around Cenarion Purge.",
    baseStats = { maxHP = 172, attack = 44, defense = 40, speed = 40 },
    moves = { "sap_sling", "toxic_needle", "spore_puff", "cenarion_purge" },
    learnset = { { 1, "sap_sling" }, { 1, "toxic_needle" }, { 6, "spore_puff" }, { 12, "spring_mend" }, { 22, "shed_skin" }, { 34, "cenarion_purge" }, { 50, "venom_bloom" }, { 68, "life_leech" } },
    passive = { name = "Cleansed Roots", description = "Poison immune; healing rises 20%; recovers 1/32 health.", profile = { immunity = "poison", healingBonus = 20, recoveryDivisor = 32 } },
})
RegisterCreature("faedart", {
    name = "Faedart", type = "storm", expansion = "kalimdor", zone = "Feralas", portrait = "Portrait_Faedart", evolutions = { { to = "dreamwing", level = 28 } },
    description = "A young native of Feralas, shaped around Faerie Blink.",
    baseStats = { maxHP = 104, attack = 27, defense = 16, speed = 35 },
    moves = { "spark_snap", "static_net", "volt_jolt", "faerie_blink" },
    learnset = { { 1, "spark_snap" }, { 1, "static_net" }, { 6, "volt_jolt" }, { 12, "mana_siphon" }, { 22, "arcane_surge" }, { 34, "faerie_blink" }, { 50, "tailwind" }, { 68, "tempest_call" } },
    passive = { name = "Phase Dust", description = "Earth damage falls 25% and accuracy rises 5%.", profile = { earthReduction = 25, accuracyBonus = 5 } },
})
RegisterCreature("dreamwing", {
    name = "Dreamwing", type = "nature", expansion = "kalimdor", zone = "Feralas", portrait = "Portrait_Dreamwing", evolutionOnly = true, evolvesFrom = "faedart", evolutions = { { to = "prismtail", level = 60 } },
    description = "A evolved guardian of Feralas, shaped around Emerald Dreamdust.",
    baseStats = { maxHP = 138, attack = 38, defense = 24, speed = 46 },
    moves = { "sap_sling", "toxic_needle", "spore_puff", "emerald_dreamdust" },
    learnset = { { 1, "sap_sling" }, { 1, "toxic_needle" }, { 6, "spore_puff" }, { 12, "spring_mend" }, { 22, "shed_skin" }, { 34, "emerald_dreamdust" }, { 50, "venom_bloom" }, { 68, "life_leech" } },
    passive = { name = "Dream Traveler", description = "Sleep immune; special damage rises 15% and speed rises 10%.", profile = { immunity = "sleep", specialDamageBonus = 15, speedBonus = 10 } },
})
RegisterCreature("prismtail", {
    name = "Prismtail", type = "storm", expansion = "kalimdor", zone = "Feralas", portrait = "Portrait_Prismtail", evolutionOnly = true, evolvesFrom = "dreamwing",
    description = "A evolved guardian of Feralas, shaped around Dire Maul Prism.",
    baseStats = { maxHP = 154, attack = 42, defense = 28, speed = 50 },
    moves = { "spark_snap", "static_net", "volt_jolt", "dire_maul_prism" },
    learnset = { { 1, "spark_snap" }, { 1, "static_net" }, { 6, "volt_jolt" }, { 12, "mana_siphon" }, { 22, "arcane_surge" }, { 34, "dire_maul_prism" }, { 50, "tailwind" }, { 68, "tempest_call" } },
    passive = { name = "Prismatic Hide", description = "Ailment resistance rises 15%; taking special hits restores 3 MP.", profile = { statusResistance = 15, manaOnSpecialHit = 3 } },
})
RegisterCreature("moonkinling", {
    name = "Moonkinling", type = "nature", expansion = "kalimdor", zone = "Moonglade", portrait = "Portrait_Moonkinling", evolutions = { { to = "lunaguard", level = 28 } },
    description = "A young native of Moonglade, shaped around Moonfire Peck.",
    baseStats = { maxHP = 124, attack = 24, defense = 22, speed = 20 },
    moves = { "sap_sling", "toxic_needle", "spore_puff", "moonfire_peck" },
    learnset = { { 1, "sap_sling" }, { 1, "toxic_needle" }, { 6, "spore_puff" }, { 12, "spring_mend" }, { 22, "shed_skin" }, { 34, "moonfire_peck" }, { 50, "venom_bloom" }, { 68, "life_leech" } },
    passive = { name = "Elune's Favor", description = "Healing rises 8% and accuracy rises 5%.", profile = { healingBonus = 8, accuracyBonus = 5 } },
})
RegisterCreature("lunaguard", {
    name = "Lunaguard", type = "earth", expansion = "kalimdor", zone = "Moonglade", portrait = "Portrait_Lunaguard", evolutionOnly = true, evolvesFrom = "moonkinling", evolutions = { { to = "starseer", level = 60 } },
    description = "A evolved guardian of Moonglade, shaped around Cenarion Moonward.",
    baseStats = { maxHP = 180, attack = 33, defense = 44, speed = 26 },
    moves = { "pebble_bash", "mud_buck", "guard_curl", "cenarion_moonward" },
    learnset = { { 1, "pebble_bash" }, { 1, "mud_buck" }, { 6, "guard_curl" }, { 12, "sand_blast" }, { 22, "stone_spikes" }, { 34, "cenarion_moonward" }, { 50, "burrow_ambush" }, { 68, "quaking_charge" } },
    passive = { name = "Moon Ward", description = "Defense rises 15%; shields reduce 42% damage.", profile = { defenseBonus = 15, shieldReduction = 42 } },
})
RegisterCreature("starseer", {
    name = "Starseer", type = "storm", expansion = "kalimdor", zone = "Moonglade", portrait = "Portrait_Starseer", evolutionOnly = true, evolvesFrom = "lunaguard",
    description = "A evolved guardian of Moonglade, shaped around Elune Starfall.",
    baseStats = { maxHP = 196, attack = 39, defense = 48, speed = 38 },
    moves = { "spark_snap", "static_net", "volt_jolt", "elune_starfall" },
    learnset = { { 1, "spark_snap" }, { 1, "static_net" }, { 6, "volt_jolt" }, { 12, "mana_siphon" }, { 22, "arcane_surge" }, { 34, "elune_starfall" }, { 50, "tailwind" }, { 68, "tempest_call" } },
    passive = { name = "Star Wisdom", description = "Special damage rises 20%; taking special hits restores 3 MP.", profile = { specialDamageBonus = 20, manaOnSpecialHit = 3 } },
})
RegisterCreature("plainstrider", {
    name = "Plainstrider", type = "nature", expansion = "kalimdor", zone = "Mulgore", portrait = "Portrait_Plainstrider", evolutions = { { to = "sunrunner", level = 28 } },
    description = "A young native of Mulgore, shaped around Prairie Kick.",
    baseStats = { maxHP = 112, attack = 27, defense = 18, speed = 30 },
    moves = { "sap_sling", "toxic_needle", "spore_puff", "prairie_kick" },
    learnset = { { 1, "sap_sling" }, { 1, "toxic_needle" }, { 6, "spore_puff" }, { 12, "spring_mend" }, { 22, "shed_skin" }, { 34, "prairie_kick" }, { 50, "venom_bloom" }, { 68, "life_leech" } },
    passive = { name = "Open Plains", description = "Speed rises 10% and accuracy rises 3%.", profile = { speedBonus = 10, accuracyBonus = 3 } },
})
RegisterCreature("sunrunner", {
    name = "Sunrunner", type = "fire", expansion = "kalimdor", zone = "Mulgore", portrait = "Portrait_Sunrunner", evolutionOnly = true, evolvesFrom = "plainstrider", evolutions = { { to = "thunderplume", level = 60 } },
    description = "A evolved guardian of Mulgore, shaped around Sunwalk Charge.",
    baseStats = { maxHP = 146, attack = 41, defense = 25, speed = 44 },
    moves = { "ember_peck", "lava_lob", "smoke_veil", "sunwalk_charge" },
    learnset = { { 1, "ember_peck" }, { 1, "lava_lob" }, { 6, "smoke_veil" }, { 12, "scorch_pounce" }, { 22, "ember_ward" }, { 34, "sunwalk_charge" }, { 50, "ember_sip" }, { 68, "inferno_snap" } },
    passive = { name = "Sunstrider", description = "Physical damage rises 15% and speed rises 15%.", profile = { physicalDamageBonus = 15, speedBonus = 15 } },
})
RegisterCreature("thunderplume", {
    name = "Thunderplume", type = "storm", expansion = "kalimdor", zone = "Mulgore", portrait = "Portrait_Thunderplume", evolutionOnly = true, evolvesFrom = "sunrunner",
    description = "A evolved guardian of Mulgore, shaped around Mesa Thunder.",
    baseStats = { maxHP = 162, attack = 45, defense = 29, speed = 48 },
    moves = { "spark_snap", "static_net", "volt_jolt", "mesa_thunder" },
    learnset = { { 1, "spark_snap" }, { 1, "static_net" }, { 6, "volt_jolt" }, { 12, "mana_siphon" }, { 22, "arcane_surge" }, { 34, "mesa_thunder" }, { 50, "tailwind" }, { 68, "tempest_call" } },
    passive = { name = "Sky Father's Voice", description = "Special damage rises 15% and paralysis chances rise 10%.", profile = { specialDamageBonus = 15, paralysisChanceBonus = 10 } },
})
RegisterCreature("qirajilarva", {
    name = "Qirajilarva", type = "earth", expansion = "kalimdor", zone = "Silithus", portrait = "Portrait_Qirajilarva", evolutions = { { to = "hivereaver", level = 28 } },
    description = "A young native of Silithus, shaped around Hive Nibble.",
    baseStats = { maxHP = 126, attack = 26, defense = 26, speed = 13 },
    moves = { "pebble_bash", "mud_buck", "guard_curl", "hive_nibble" },
    learnset = { { 1, "pebble_bash" }, { 1, "mud_buck" }, { 6, "guard_curl" }, { 12, "sand_blast" }, { 22, "stone_spikes" }, { 34, "hive_nibble" }, { 50, "burrow_ambush" }, { 68, "quaking_charge" } },
    passive = { name = "Hive Instinct", description = "Poison chances and ailment resistance rise 5%.", profile = { poisonChanceBonus = 5, statusResistance = 5 } },
})
RegisterCreature("hivereaver", {
    name = "Hivereaver", type = "nature", expansion = "kalimdor", zone = "Silithus", portrait = "Portrait_Hivereaver", evolutionOnly = true, evolvesFrom = "qirajilarva", evolutions = { { to = "obsidrone", level = 60 } },
    description = "A evolved guardian of Silithus, shaped around Silithid Frenzy.",
    baseStats = { maxHP = 158, attack = 42, defense = 34, speed = 31 },
    moves = { "sap_sling", "toxic_needle", "spore_puff", "silithid_frenzy" },
    learnset = { { 1, "sap_sling" }, { 1, "toxic_needle" }, { 6, "spore_puff" }, { 12, "spring_mend" }, { 22, "shed_skin" }, { 34, "silithid_frenzy" }, { 50, "venom_bloom" }, { 68, "life_leech" } },
    passive = { name = "Swarm Apex", description = "Physical damage rises 20%; another 20% against poisoned foes.", profile = { physicalDamageBonus = 20, conditionalStatus = "poison", conditionalDamageBonus = 20 } },
})
RegisterCreature("obsidrone", {
    name = "Obsidrone", type = "earth", expansion = "kalimdor", zone = "Silithus", portrait = "Portrait_Obsidrone", evolutionOnly = true, evolvesFrom = "hivereaver",
    description = "A evolved guardian of Silithus, shaped around Aqir Bulwark.",
    baseStats = { maxHP = 188, attack = 46, defense = 46, speed = 35 },
    moves = { "pebble_bash", "mud_buck", "guard_curl", "aqir_bulwark" },
    learnset = { { 1, "pebble_bash" }, { 1, "mud_buck" }, { 6, "guard_curl" }, { 12, "sand_blast" }, { 22, "stone_spikes" }, { 34, "aqir_bulwark" }, { 50, "burrow_ambush" }, { 68, "quaking_charge" } },
    passive = { name = "Obsidian Chitin", description = "Physical and periodic damage fall 20%.", profile = { physicalReduction = 20, periodicReduction = 20 } },
})
RegisterCreature("wyvernpup", {
    name = "Wyvernpup", type = "storm", expansion = "kalimdor", zone = "Stonetalon Mountains", portrait = "Portrait_Wyvernpup", evolutions = { { to = "cragwing", level = 28 } },
    description = "A young native of Stonetalon Mountains, shaped around Crag Swoop.",
    baseStats = { maxHP = 110, attack = 27, defense = 18, speed = 32 },
    moves = { "spark_snap", "static_net", "volt_jolt", "crag_swoop" },
    learnset = { { 1, "spark_snap" }, { 1, "static_net" }, { 6, "volt_jolt" }, { 12, "mana_siphon" }, { 22, "arcane_surge" }, { 34, "crag_swoop" }, { 50, "tailwind" }, { 68, "tempest_call" } },
    passive = { name = "Updraft", description = "Earth damage falls 20%; round-one speed rises 8%.", profile = { earthReduction = 20, firstRoundSpeedBonus = 8 } },
})
RegisterCreature("cragwing", {
    name = "Cragwing", type = "earth", expansion = "kalimdor", zone = "Stonetalon Mountains", portrait = "Portrait_Cragwing", evolutionOnly = true, evolvesFrom = "wyvernpup", evolutions = { { to = "stormtalon", level = 60 } },
    description = "A evolved guardian of Stonetalon Mountains, shaped around Talon Faultline.",
    baseStats = { maxHP = 154, attack = 41, defense = 31, speed = 43 },
    moves = { "pebble_bash", "mud_buck", "guard_curl", "talon_faultline" },
    learnset = { { 1, "pebble_bash" }, { 1, "mud_buck" }, { 6, "guard_curl" }, { 12, "sand_blast" }, { 22, "stone_spikes" }, { 34, "talon_faultline" }, { 50, "burrow_ambush" }, { 68, "quaking_charge" } },
    passive = { name = "Cliff Hunter", description = "Physical damage rises 15%; round-one speed rises 15%.", profile = { physicalDamageBonus = 15, firstRoundSpeedBonus = 15 } },
})
RegisterCreature("stormtalon", {
    name = "Stormtalon", type = "storm", expansion = "kalimdor", zone = "Stonetalon Mountains", portrait = "Portrait_Stormtalon", evolutionOnly = true, evolvesFrom = "cragwing",
    description = "A evolved guardian of Stonetalon Mountains, shaped around Peak Tempest.",
    baseStats = { maxHP = 170, attack = 45, defense = 35, speed = 47 },
    moves = { "spark_snap", "static_net", "volt_jolt", "peak_tempest" },
    learnset = { { 1, "spark_snap" }, { 1, "static_net" }, { 6, "volt_jolt" }, { 12, "mana_siphon" }, { 22, "arcane_surge" }, { 34, "peak_tempest" }, { 50, "tailwind" }, { 68, "tempest_call" } },
    passive = { name = "Storm Peak", description = "Special damage rises 20% and speed rises 10%.", profile = { specialDamageBonus = 20, speedBonus = 10 } },
})
RegisterCreature("sandkit", {
    name = "Sandkit", type = "earth", expansion = "kalimdor", zone = "Tanaris", portrait = "Portrait_Sandkit", evolutions = { { to = "miragefang", level = 28 } },
    description = "A young native of Tanaris, shaped around Mirage Feint.",
    baseStats = { maxHP = 106, attack = 25, defense = 17, speed = 34 },
    moves = { "pebble_bash", "mud_buck", "guard_curl", "mirage_feint" },
    learnset = { { 1, "pebble_bash" }, { 1, "mud_buck" }, { 6, "guard_curl" }, { 12, "sand_blast" }, { 22, "stone_spikes" }, { 34, "mirage_feint" }, { 50, "burrow_ambush" }, { 68, "quaking_charge" } },
    passive = { name = "Heat Haze", description = "Accuracy rises 5%; the first damaging hit is reduced 30%.", profile = { accuracyBonus = 5, firstDamageGuard = true } },
})
RegisterCreature("miragefang", {
    name = "Miragefang", type = "storm", expansion = "kalimdor", zone = "Tanaris", portrait = "Portrait_Miragefang", evolutionOnly = true, evolvesFrom = "sandkit", evolutions = { { to = "dunestalker", level = 60 } },
    description = "A evolved guardian of Tanaris, shaped around Timeworn Mirage.",
    baseStats = { maxHP = 138, attack = 39, defense = 24, speed = 48 },
    moves = { "spark_snap", "static_net", "volt_jolt", "timeworn_mirage" },
    learnset = { { 1, "spark_snap" }, { 1, "static_net" }, { 6, "volt_jolt" }, { 12, "mana_siphon" }, { 22, "arcane_surge" }, { 34, "timeworn_mirage" }, { 50, "tailwind" }, { 68, "tempest_call" } },
    passive = { name = "Mirage Body", description = "Round-one speed rises 20% and Earth damage falls 20%.", profile = { firstRoundSpeedBonus = 20, earthReduction = 20 } },
})
RegisterCreature("dunestalker", {
    name = "Dunestalker", type = "earth", expansion = "kalimdor", zone = "Tanaris", portrait = "Portrait_Dunestalker", evolutionOnly = true, evolvesFrom = "miragefang",
    description = "A evolved guardian of Tanaris, shaped around Gadgetzan Ambush.",
    baseStats = { maxHP = 160, attack = 43, defense = 36, speed = 52 },
    moves = { "pebble_bash", "mud_buck", "guard_curl", "gadgetzan_ambush" },
    learnset = { { 1, "pebble_bash" }, { 1, "mud_buck" }, { 6, "guard_curl" }, { 12, "sand_blast" }, { 22, "stone_spikes" }, { 34, "gadgetzan_ambush" }, { 50, "burrow_ambush" }, { 68, "quaking_charge" } },
    passive = { name = "Dune Burrow", description = "Physical damage falls 15%; defense rises 25% below half health.", profile = { physicalReduction = 15, lowHealthDefenseBonus = 25 } },
})
RegisterCreature("owlet", {
    name = "Owlet", type = "nature", expansion = "kalimdor", zone = "Teldrassil", portrait = "Portrait_Owlet", evolutions = { { to = "sentinelowl", level = 28 } },
    description = "A young native of Teldrassil, shaped around Bough Dive.",
    baseStats = { maxHP = 108, attack = 24, defense = 18, speed = 31 },
    moves = { "sap_sling", "toxic_needle", "spore_puff", "bough_dive" },
    learnset = { { 1, "sap_sling" }, { 1, "toxic_needle" }, { 6, "spore_puff" }, { 12, "spring_mend" }, { 22, "shed_skin" }, { 34, "bough_dive" }, { 50, "venom_bloom" }, { 68, "life_leech" } },
    passive = { name = "Keen Eyes", description = "Accuracy rises 10%; round-one speed rises 5%.", profile = { accuracyBonus = 10, firstRoundSpeedBonus = 5 } },
})
RegisterCreature("sentinelowl", {
    name = "Sentinelowl", type = "nature", expansion = "kalimdor", zone = "Teldrassil", portrait = "Portrait_Sentinelowl", evolutionOnly = true, evolvesFrom = "owlet", evolutions = { { to = "dreamfeather", level = 60 } },
    description = "A evolved guardian of Teldrassil, shaped around Shadowglen Watch.",
    baseStats = { maxHP = 150, attack = 38, defense = 29, speed = 43 },
    moves = { "sap_sling", "toxic_needle", "spore_puff", "shadowglen_watch" },
    learnset = { { 1, "sap_sling" }, { 1, "toxic_needle" }, { 6, "spore_puff" }, { 12, "spring_mend" }, { 22, "shed_skin" }, { 34, "shadowglen_watch" }, { 50, "venom_bloom" }, { 68, "life_leech" } },
    passive = { name = "Sentinel Vigil", description = "The first hit is reduced 30%; ailment resistance rises 10%.", profile = { firstDamageGuard = true, statusResistance = 10 } },
})
RegisterCreature("dreamfeather", {
    name = "Dreamfeather", type = "storm", expansion = "kalimdor", zone = "Teldrassil", portrait = "Portrait_Dreamfeather", evolutionOnly = true, evolvesFrom = "sentinelowl",
    description = "A evolved guardian of Teldrassil, shaped around Worldtree Dream.",
    baseStats = { maxHP = 166, attack = 42, defense = 33, speed = 47 },
    moves = { "spark_snap", "static_net", "volt_jolt", "worldtree_dream" },
    learnset = { { 1, "spark_snap" }, { 1, "static_net" }, { 6, "volt_jolt" }, { 12, "mana_siphon" }, { 22, "arcane_surge" }, { 34, "worldtree_dream" }, { 50, "tailwind" }, { 68, "tempest_call" } },
    passive = { name = "Dreaming Bough", description = "Sleep immune and special damage rises 20%.", profile = { immunity = "sleep", specialDamageBonus = 20 } },
})
RegisterCreature("zhevrafoal", {
    name = "Zhevrafoal", type = "storm", expansion = "kalimdor", zone = "The Barrens", portrait = "Portrait_Zhevrafoal", evolutions = { { to = "thunderhoof", level = 28 } },
    description = "A young native of The Barrens, shaped around Stripe Charge.",
    baseStats = { maxHP = 114, attack = 28, defense = 19, speed = 30 },
    moves = { "spark_snap", "static_net", "volt_jolt", "stripe_charge" },
    learnset = { { 1, "spark_snap" }, { 1, "static_net" }, { 6, "volt_jolt" }, { 12, "mana_siphon" }, { 22, "arcane_surge" }, { 34, "stripe_charge" }, { 50, "tailwind" }, { 68, "tempest_call" } },
    passive = { name = "Long Run", description = "Speed rises 10% and recoil falls 10%.", profile = { speedBonus = 10, recoilReduction = 10 } },
})
RegisterCreature("thunderhoof", {
    name = "Thunderhoof", type = "storm", expansion = "kalimdor", zone = "The Barrens", portrait = "Portrait_Thunderhoof", evolutionOnly = true, evolvesFrom = "zhevrafoal", evolutions = { { to = "duststripe", level = 60 } },
    description = "A evolved guardian of The Barrens, shaped around Crossroads Gallop.",
    baseStats = { maxHP = 154, attack = 42, defense = 27, speed = 44 },
    moves = { "spark_snap", "static_net", "volt_jolt", "crossroads_gallop" },
    learnset = { { 1, "spark_snap" }, { 1, "static_net" }, { 6, "volt_jolt" }, { 12, "mana_siphon" }, { 22, "arcane_surge" }, { 34, "crossroads_gallop" }, { 50, "tailwind" }, { 68, "tempest_call" } },
    passive = { name = "Storm Hooves", description = "Physical damage rises 15%; contact attackers risk Paralysis.", profile = { physicalDamageBonus = 15, contactStatus = "paralysis", contactStatusChance = 20 } },
})
RegisterCreature("duststripe", {
    name = "Duststripe", type = "earth", expansion = "kalimdor", zone = "The Barrens", portrait = "Portrait_Duststripe", evolutionOnly = true, evolvesFrom = "thunderhoof",
    description = "A evolved guardian of The Barrens, shaped around Savanna Stampede.",
    baseStats = { maxHP = 170, attack = 46, defense = 36, speed = 48 },
    moves = { "pebble_bash", "mud_buck", "guard_curl", "savanna_stampede" },
    learnset = { { 1, "pebble_bash" }, { 1, "mud_buck" }, { 6, "guard_curl" }, { 12, "sand_blast" }, { 22, "stone_spikes" }, { 34, "savanna_stampede" }, { 50, "burrow_ambush" }, { 68, "quaking_charge" } },
    passive = { name = "Barrens Hardened", description = "Physical damage falls 15% and recoil falls 40%.", profile = { physicalReduction = 15, recoilReduction = 40 } },
})
RegisterCreature("windserpent", {
    name = "Windserpent", type = "storm", expansion = "kalimdor", zone = "Thousand Needles", portrait = "Portrait_Windserpent", evolutions = { { to = "cloudcoil", level = 28 } },
    description = "A young native of Thousand Needles, shaped around Needle Dive.",
    baseStats = { maxHP = 104, attack = 27, defense = 15, speed = 36 },
    moves = { "spark_snap", "static_net", "volt_jolt", "needle_dive" },
    learnset = { { 1, "spark_snap" }, { 1, "static_net" }, { 6, "volt_jolt" }, { 12, "mana_siphon" }, { 22, "arcane_surge" }, { 34, "needle_dive" }, { 50, "tailwind" }, { 68, "tempest_call" } },
    passive = { name = "Thermal Rider", description = "Earth damage falls 25% and speed rises 5%.", profile = { earthReduction = 25, speedBonus = 5 } },
})
RegisterCreature("cloudcoil", {
    name = "Cloudcoil", type = "storm", expansion = "kalimdor", zone = "Thousand Needles", portrait = "Portrait_Cloudcoil", evolutionOnly = true, evolvesFrom = "windserpent", evolutions = { { to = "skyfang", level = 60 } },
    description = "A evolved guardian of Thousand Needles, shaped around Sky Lash.",
    baseStats = { maxHP = 138, attack = 40, defense = 23, speed = 49 },
    moves = { "spark_snap", "static_net", "volt_jolt", "sky_lash" },
    learnset = { { 1, "spark_snap" }, { 1, "static_net" }, { 6, "volt_jolt" }, { 12, "mana_siphon" }, { 22, "arcane_surge" }, { 34, "sky_lash" }, { 50, "tailwind" }, { 68, "tempest_call" } },
    passive = { name = "Highwind", description = "Speed and special damage rise 15%.", profile = { speedBonus = 15, specialDamageBonus = 15 } },
})
RegisterCreature("skyfang", {
    name = "Skyfang", type = "nature", expansion = "kalimdor", zone = "Thousand Needles", portrait = "Portrait_Skyfang", evolutionOnly = true, evolvesFrom = "cloudcoil",
    description = "A evolved guardian of Thousand Needles, shaped around Canyon Cyclone.",
    baseStats = { maxHP = 154, attack = 44, defense = 27, speed = 53 },
    moves = { "sap_sling", "toxic_needle", "spore_puff", "canyon_cyclone" },
    learnset = { { 1, "sap_sling" }, { 1, "toxic_needle" }, { 6, "spore_puff" }, { 12, "spring_mend" }, { 22, "shed_skin" }, { 34, "canyon_cyclone" }, { 50, "venom_bloom" }, { 68, "life_leech" } },
    passive = { name = "Needle Gale", description = "Accuracy and paralysis chances rise 10%.", profile = { accuracyBonus = 10, paralysisChanceBonus = 10 } },
})
RegisterCreature("ravasaur", {
    name = "Ravasaur", type = "nature", expansion = "kalimdor", zone = "Un'Goro Crater", portrait = "Portrait_Ravasaur", evolutions = { { to = "venomjaw", level = 28 } },
    description = "A young native of Un'Goro Crater, shaped around Crater Claw.",
    baseStats = { maxHP = 116, attack = 29, defense = 18, speed = 29 },
    moves = { "sap_sling", "toxic_needle", "spore_puff", "crater_claw" },
    learnset = { { 1, "sap_sling" }, { 1, "toxic_needle" }, { 6, "spore_puff" }, { 12, "spring_mend" }, { 22, "shed_skin" }, { 34, "crater_claw" }, { 50, "venom_bloom" }, { 68, "life_leech" } },
    passive = { name = "Primal Blood", description = "Physical damage rises 10% and Poison chances rise 5%.", profile = { physicalDamageBonus = 10, poisonChanceBonus = 5 } },
})
RegisterCreature("venomjaw", {
    name = "Venomjaw", type = "nature", expansion = "kalimdor", zone = "Un'Goro Crater", portrait = "Portrait_Venomjaw", evolutionOnly = true, evolvesFrom = "ravasaur", evolutions = { { to = "primeclaw", level = 60 } },
    description = "A evolved guardian of Un'Goro Crater, shaped around Devilsaur Toxin.",
    baseStats = { maxHP = 148, attack = 43, defense = 25, speed = 42 },
    moves = { "sap_sling", "toxic_needle", "spore_puff", "devilsaur_toxin" },
    learnset = { { 1, "sap_sling" }, { 1, "toxic_needle" }, { 6, "spore_puff" }, { 12, "spring_mend" }, { 22, "shed_skin" }, { 34, "devilsaur_toxin" }, { 50, "venom_bloom" }, { 68, "life_leech" } },
    passive = { name = "Apex Venom", description = "Poison immune; damage rises 25% against poisoned foes.", profile = { immunity = "poison", conditionalStatus = "poison", conditionalDamageBonus = 25 } },
})
RegisterCreature("primeclaw", {
    name = "Primeclaw", type = "earth", expansion = "kalimdor", zone = "Un'Goro Crater", portrait = "Portrait_Primeclaw", evolutionOnly = true, evolvesFrom = "venomjaw",
    description = "A evolved guardian of Un'Goro Crater, shaped around Primordial Rend.",
    baseStats = { maxHP = 164, attack = 47, defense = 31, speed = 46 },
    moves = { "pebble_bash", "mud_buck", "guard_curl", "primordial_rend" },
    learnset = { { 1, "pebble_bash" }, { 1, "mud_buck" }, { 6, "guard_curl" }, { 12, "sand_blast" }, { 22, "stone_spikes" }, { 34, "primordial_rend" }, { 50, "burrow_ambush" }, { 68, "quaking_charge" } },
    passive = { name = "Ancient Predator", description = "Physical damage rises 20% and recoil falls 25%.", profile = { physicalDamageBonus = 20, recoilReduction = 25 } },
})
RegisterCreature("frostsabercub", {
    name = "Frostsabercub", type = "water", expansion = "kalimdor", zone = "Winterspring", portrait = "Portrait_Frostsabercub", evolutions = { { to = "shiverfang", level = 28 } },
    description = "A young native of Winterspring, shaped around Snow Pounce.",
    baseStats = { maxHP = 114, attack = 26, defense = 20, speed = 30 },
    moves = { "foam_dart", "tide_slap", "ice_needle", "snow_pounce" },
    learnset = { { 1, "foam_dart" }, { 1, "tide_slap" }, { 6, "ice_needle" }, { 12, "spring_mend" }, { 22, "water_ward" }, { 34, "snow_pounce" }, { 50, "tidal_crash" }, { 68, "deep_current" } },
    passive = { name = "Winter Coat", description = "Freeze immune; ailment resistance rises 5%.", profile = { immunity = "freeze", statusResistance = 5 } },
})
RegisterCreature("shiverfang", {
    name = "Shiverfang", type = "water", expansion = "kalimdor", zone = "Winterspring", portrait = "Portrait_Shiverfang", evolutionOnly = true, evolvesFrom = "frostsabercub", evolutions = { { to = "auroraprowler", level = 60 } },
    description = "A evolved guardian of Winterspring, shaped around Everlook Blizzard.",
    baseStats = { maxHP = 150, attack = 40, defense = 28, speed = 43 },
    moves = { "foam_dart", "tide_slap", "ice_needle", "everlook_blizzard" },
    learnset = { { 1, "foam_dart" }, { 1, "tide_slap" }, { 6, "ice_needle" }, { 12, "spring_mend" }, { 22, "water_ward" }, { 34, "everlook_blizzard" }, { 50, "tidal_crash" }, { 68, "deep_current" } },
    passive = { name = "Rime Hunter", description = "Water damage rises 20% and speed rises 10%.", profile = { bonusElement = "water", elementDamageBonus = 20, speedBonus = 10 } },
})
RegisterCreature("auroraprowler", {
    name = "Auroraprowler", type = "storm", expansion = "kalimdor", zone = "Winterspring", portrait = "Portrait_Auroraprowler", evolutionOnly = true, evolvesFrom = "shiverfang",
    description = "A evolved guardian of Winterspring, shaped around Aurora Hunt.",
    baseStats = { maxHP = 166, attack = 44, defense = 32, speed = 47 },
    moves = { "spark_snap", "static_net", "volt_jolt", "aurora_hunt" },
    learnset = { { 1, "spark_snap" }, { 1, "static_net" }, { 6, "volt_jolt" }, { 12, "mana_siphon" }, { 22, "arcane_surge" }, { 34, "aurora_hunt" }, { 50, "tailwind" }, { 68, "tempest_call" } },
    passive = { name = "Aurora Pelt", description = "Special damage rises 15%; round-one speed rises 20%.", profile = { specialDamageBonus = 15, firstRoundSpeedBonus = 20 } },
})
RegisterCreature("templekit", {
    name = "Templekit", type = "nature", expansion = "kalimdor", zone = "Darnassus", portrait = "Portrait_Templekit", evolutions = { { to = "sentinelprowler", level = 28 } },
    description = "A young native of Darnassus, shaped around Temple Prowl.",
    baseStats = { maxHP = 110, attack = 25, defense = 18, speed = 31 },
    moves = { "sap_sling", "toxic_needle", "spore_puff", "temple_prowl" },
    learnset = { { 1, "sap_sling" }, { 1, "toxic_needle" }, { 6, "spore_puff" }, { 12, "spring_mend" }, { 22, "shed_skin" }, { 34, "temple_prowl" }, { 50, "venom_bloom" }, { 68, "life_leech" } },
    passive = { name = "Temple Grace", description = "Ailment resistance rises 10% and healing rises 5%.", profile = { statusResistance = 10, healingBonus = 5 } },
})
RegisterCreature("sentinelprowler", {
    name = "Sentinelprowler", type = "nature", expansion = "kalimdor", zone = "Darnassus", portrait = "Portrait_Sentinelprowler", evolutionOnly = true, evolvesFrom = "templekit", evolutions = { { to = "moonwarden", level = 60 } },
    description = "A evolved guardian of Darnassus, shaped around Priestess Ambush.",
    baseStats = { maxHP = 150, attack = 39, defense = 27, speed = 44 },
    moves = { "sap_sling", "toxic_needle", "spore_puff", "priestess_ambush" },
    learnset = { { 1, "sap_sling" }, { 1, "toxic_needle" }, { 6, "spore_puff" }, { 12, "spring_mend" }, { 22, "shed_skin" }, { 34, "priestess_ambush" }, { 50, "venom_bloom" }, { 68, "life_leech" } },
    passive = { name = "Sentinel Training", description = "Physical damage rises 15% and accuracy rises 5%.", profile = { physicalDamageBonus = 15, accuracyBonus = 5 } },
})
RegisterCreature("moonwarden", {
    name = "Moonwarden", type = "storm", expansion = "kalimdor", zone = "Darnassus", portrait = "Portrait_Moonwarden", evolutionOnly = true, evolvesFrom = "sentinelprowler",
    description = "A evolved guardian of Darnassus, shaped around Darnassian Eclipse.",
    baseStats = { maxHP = 166, attack = 43, defense = 34, speed = 48 },
    moves = { "spark_snap", "static_net", "volt_jolt", "darnassian_eclipse" },
    learnset = { { 1, "spark_snap" }, { 1, "static_net" }, { 6, "volt_jolt" }, { 12, "mana_siphon" }, { 22, "arcane_surge" }, { 34, "darnassian_eclipse" }, { 50, "tailwind" }, { 68, "tempest_call" } },
    passive = { name = "Moonwell Blessing", description = "Healing rises 20%; each round restores 1/32 maximum health.", profile = { healingBonus = 20, recoveryDivisor = 32 } },
})
RegisterCreature("redwolfpup", {
    name = "Redwolfpup", type = "fire", expansion = "kalimdor", zone = "Orgrimmar", portrait = "Portrait_Redwolfpup", evolutions = { { to = "warsongworg", level = 28 } },
    description = "A young native of Orgrimmar, shaped around Horde Howl.",
    baseStats = { maxHP = 116, attack = 28, defense = 19, speed = 28 },
    moves = { "ember_peck", "lava_lob", "smoke_veil", "horde_howl" },
    learnset = { { 1, "ember_peck" }, { 1, "lava_lob" }, { 6, "smoke_veil" }, { 12, "scorch_pounce" }, { 22, "ember_ward" }, { 34, "horde_howl" }, { 50, "ember_sip" }, { 68, "inferno_snap" } },
    passive = { name = "Blood Fury", description = "Physical damage rises 10% and Burn chances rise 5%.", profile = { physicalDamageBonus = 10, burnChanceBonus = 5 } },
})
RegisterCreature("warsongworg", {
    name = "Warsongworg", type = "fire", expansion = "kalimdor", zone = "Orgrimmar", portrait = "Portrait_Warsongworg", evolutionOnly = true, evolvesFrom = "redwolfpup", evolutions = { { to = "doomhowler", level = 60 } },
    description = "A evolved guardian of Orgrimmar, shaped around Warsong Rush.",
    baseStats = { maxHP = 150, attack = 43, defense = 26, speed = 42 },
    moves = { "ember_peck", "lava_lob", "smoke_veil", "warsong_rush" },
    learnset = { { 1, "ember_peck" }, { 1, "lava_lob" }, { 6, "smoke_veil" }, { 12, "scorch_pounce" }, { 22, "ember_ward" }, { 34, "warsong_rush" }, { 50, "ember_sip" }, { 68, "inferno_snap" } },
    passive = { name = "Warsong Pursuit", description = "Physical damage rises 20% and speed rises 10%.", profile = { physicalDamageBonus = 20, speedBonus = 10 } },
})
RegisterCreature("doomhowler", {
    name = "Doomhowler", type = "earth", expansion = "kalimdor", zone = "Orgrimmar", portrait = "Portrait_Doomhowler", evolutionOnly = true, evolvesFrom = "warsongworg",
    description = "A evolved guardian of Orgrimmar, shaped around Doomhammer Echo.",
    baseStats = { maxHP = 170, attack = 47, defense = 38, speed = 46 },
    moves = { "pebble_bash", "mud_buck", "guard_curl", "doomhammer_echo" },
    learnset = { { 1, "pebble_bash" }, { 1, "mud_buck" }, { 6, "guard_curl" }, { 12, "sand_blast" }, { 22, "stone_spikes" }, { 34, "doomhammer_echo" }, { 50, "burrow_ambush" }, { 68, "quaking_charge" } },
    passive = { name = "Orgrimmar Grit", description = "Defense rises 30% below half health; ailment resistance rises 15%.", profile = { lowHealthDefenseBonus = 30, statusResistance = 15 } },
})
RegisterCreature("spiritcalf", {
    name = "Spiritcalf", type = "earth", expansion = "kalimdor", zone = "Thunder Bluff", portrait = "Portrait_Spiritcalf", evolutions = { { to = "totemhoof", level = 28 } },
    description = "A young native of Thunder Bluff, shaped around Totem Nudge.",
    baseStats = { maxHP = 130, attack = 23, defense = 26, speed = 16 },
    moves = { "pebble_bash", "mud_buck", "guard_curl", "totem_nudge" },
    learnset = { { 1, "pebble_bash" }, { 1, "mud_buck" }, { 6, "guard_curl" }, { 12, "sand_blast" }, { 22, "stone_spikes" }, { 34, "totem_nudge" }, { 50, "burrow_ambush" }, { 68, "quaking_charge" } },
    passive = { name = "Earthmother's Gift", description = "Clear rounds restore 1/48 maximum health.", profile = { recoveryDivisor = 48, recoveryRequiresClearMajor = true } },
})
RegisterCreature("totemhoof", {
    name = "Totemhoof", type = "earth", expansion = "kalimdor", zone = "Thunder Bluff", portrait = "Portrait_Totemhoof", evolutionOnly = true, evolvesFrom = "spiritcalf", evolutions = { { to = "windwalker", level = 60 } },
    description = "A evolved guardian of Thunder Bluff, shaped around Elder Highmount.",
    baseStats = { maxHP = 186, attack = 34, defense = 45, speed = 24 },
    moves = { "pebble_bash", "mud_buck", "guard_curl", "elder_highmount" },
    learnset = { { 1, "pebble_bash" }, { 1, "mud_buck" }, { 6, "guard_curl" }, { 12, "sand_blast" }, { 22, "stone_spikes" }, { 34, "elder_highmount" }, { 50, "burrow_ambush" }, { 68, "quaking_charge" } },
    passive = { name = "Totemic Ward", description = "Defense rises 20%; shields reduce 42% damage.", profile = { defenseBonus = 20, shieldReduction = 42 } },
})
RegisterCreature("windwalker", {
    name = "Windwalker", type = "storm", expansion = "kalimdor", zone = "Thunder Bluff", portrait = "Portrait_Windwalker", evolutionOnly = true, evolvesFrom = "totemhoof",
    description = "A evolved guardian of Thunder Bluff, shaped around Sky Spirit Charge.",
    baseStats = { maxHP = 202, attack = 38, defense = 49, speed = 38 },
    moves = { "spark_snap", "static_net", "volt_jolt", "sky_spirit_charge" },
    learnset = { { 1, "spark_snap" }, { 1, "static_net" }, { 6, "volt_jolt" }, { 12, "mana_siphon" }, { 22, "arcane_surge" }, { 34, "sky_spirit_charge" }, { 50, "tailwind" }, { 68, "tempest_call" } },
    passive = { name = "Wind Spirit", description = "Earth damage falls 35% and speed rises 15%.", profile = { earthReduction = 35, speedBonus = 15 } },
})
RegisterCreature("elekkcalf", {
    name = "Elekkcalf", type = "storm", expansion = "kalimdor", zone = "The Exodar", portrait = "Portrait_Elekkcalf", evolutions = { { to = "vindicatorelekk", level = 28 } },
    description = "A young native of The Exodar, shaped around Crystal Tusk.",
    baseStats = { maxHP = 128, attack = 25, defense = 25, speed = 17 },
    moves = { "spark_snap", "static_net", "volt_jolt", "crystal_tusk" },
    learnset = { { 1, "spark_snap" }, { 1, "static_net" }, { 6, "volt_jolt" }, { 12, "mana_siphon" }, { 22, "arcane_surge" }, { 34, "crystal_tusk" }, { 50, "tailwind" }, { 68, "tempest_call" } },
    passive = { name = "Resonant Memory", description = "Ailment resistance rises 8%; special hits restore 1 MP.", profile = { statusResistance = 8, manaOnSpecialHit = 1 } },
})
RegisterCreature("vindicatorelekk", {
    name = "Vindicatorelekk", type = "earth", expansion = "kalimdor", zone = "The Exodar", portrait = "Portrait_Vindicatorelekk", evolutionOnly = true, evolvesFrom = "elekkcalf", evolutions = { { to = "naaruelekk", level = 60 } },
    description = "A evolved guardian of The Exodar, shaped around Vindicator Charge.",
    baseStats = { maxHP = 188, attack = 40, defense = 44, speed = 26 },
    moves = { "pebble_bash", "mud_buck", "guard_curl", "vindicator_charge" },
    learnset = { { 1, "pebble_bash" }, { 1, "mud_buck" }, { 6, "guard_curl" }, { 12, "sand_blast" }, { 22, "stone_spikes" }, { 34, "vindicator_charge" }, { 50, "burrow_ambush" }, { 68, "quaking_charge" } },
    passive = { name = "Vindicator Armor", description = "Physical damage falls 20%; ailment resistance rises 10%.", profile = { physicalReduction = 20, statusResistance = 10 } },
})
RegisterCreature("naaruelekk", {
    name = "Naaruelekk", type = "storm", expansion = "kalimdor", zone = "The Exodar", portrait = "Portrait_Naaruelekk", evolutionOnly = true, evolvesFrom = "vindicatorelekk",
    description = "A evolved guardian of The Exodar, shaped around Gift of Azure.",
    baseStats = { maxHP = 204, attack = 44, defense = 48, speed = 32 },
    moves = { "spark_snap", "static_net", "volt_jolt", "gift_of_azure" },
    learnset = { { 1, "spark_snap" }, { 1, "static_net" }, { 6, "volt_jolt" }, { 12, "mana_siphon" }, { 22, "arcane_surge" }, { 34, "gift_of_azure" }, { 50, "tailwind" }, { 68, "tempest_call" } },
    passive = { name = "Naaru Light", description = "Healing rises 30% and Sleep cannot land.", profile = { healingBonus = 30, immunity = "sleep" } },
})
