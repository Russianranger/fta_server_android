local ADDON_NAME, ns = ...

-- Eastern Kingdoms regional content is kept separate from the original and
-- Kalimdor catalogs so future zone-family work remains reviewable.
local RegisterMove = assert(ns.RegisterMove, "PocketPals creature registry is unavailable")
local RegisterCreature = assert(ns.RegisterCreature, "PocketPals creature registry is unavailable")

-- One unique signature for every base form and evolution.
RegisterMove("snowshoe_kick", {
    name = "Snowshoe Kick", type = "water", category = "physical", power = 29, accuracy = 97, manaCost = 8, effect = "speed_down", effectChance = 0.40, effectTurns = 2,
    description = "A Alterac Mountains signature that slows the target.",
    visual = { charge = { style = "ripple", duration = 0.46 }, style = "contact", motion = "lunge", impact = "Impact_Water", travel = 0.28, arc = 12, sound = "Sound\\Spells\\waterelemental_impact_base.ogg" },
})

RegisterMove("avalanche_bound", {
    name = "Avalanche Bound", type = "water", category = "special", power = 52, accuracy = 92, manaCost = 16, effect = "freeze", effectChance = 0.45, effectTurns = 1,
    description = "A Alterac Mountains signature that may Freeze the target.",
    visual = { charge = { style = "ripple", duration = 0.58 }, style = "projectile", projectile = "FX_WaterArc", impact = "Impact_Water", travel = 0.31, arc = 36, sound = "Sound\\Spells\\waterelemental_impact_base.ogg" },
})

RegisterMove("cragline_sprint", {
    name = "Cragline Sprint", type = "earth", category = "physical", power = 49, accuracy = 95, manaCost = 15, effect = "two_turn_evade", effectTurns = 1,
    description = "A Alterac Mountains signature that evades while preparing its strike.",
    visual = { charge = { style = "stones", duration = 0.46 }, style = "contact", motion = "lunge", impact = "Impact_Earth", travel = 0.28, arc = 28, sound = "Sound\\Spells\\earthshield_impact_base.ogg" },
})

RegisterMove("highland_ram", {
    name = "Highland Ram", type = "earth", category = "physical", power = 29, accuracy = 97, manaCost = 8, effect = "stun", effectChance = 0.20, effectTurns = 1,
    description = "A Arathi Highlands signature that may Stun the target.",
    visual = { charge = { style = "stones", duration = 0.46 }, style = "contact", motion = "lunge", impact = "Impact_Earth", travel = 0.28, arc = 12, sound = "Sound\\Spells\\earthshield_impact_base.ogg" },
})

RegisterMove("stromgarde_charge", {
    name = "Stromgarde Charge", type = "earth", category = "physical", power = 52, accuracy = 92, manaCost = 16, effect = "stun", effectChance = 0.40, effectTurns = 1,
    description = "A Arathi Highlands signature that may Stun the target.",
    visual = { charge = { style = "stones", duration = 0.46 }, style = "contact", motion = "lunge", impact = "Impact_Earth", travel = 0.28, arc = 28, sound = "Sound\\Spells\\earthshield_impact_base.ogg" },
})

RegisterMove("league_standard", {
    name = "League Standard", type = "storm", category = "status", accuracy = 100, manaCost = 15, effect = "shield", effectTurns = 4,
    description = "A Arathi Highlands signature that raises a lasting shield.",
    visual = { charge = { style = "static", duration = 0.54 }, style = "self", motion = "self", aura = "FX_Shield", duration = 0.56, sound = "Sound\\Spells\\lightningboltimpact.ogg" },
})

RegisterMove("carrion_gust", {
    name = "Carrion Gust", type = "earth", category = "physical", power = 29, accuracy = 97, manaCost = 8, effect = "stun", effectChance = 0.20, effectTurns = 1,
    description = "A Badlands signature that may Stun the target.",
    visual = { charge = { style = "stones", duration = 0.46 }, style = "contact", motion = "lunge", impact = "Impact_Earth", travel = 0.28, arc = 12, sound = "Sound\\Spells\\earthshield_impact_base.ogg" },
})

RegisterMove("dustbowl_dive", {
    name = "Dustbowl Dive", type = "earth", category = "physical", power = 52, accuracy = 92, manaCost = 16, effect = "stun", effectChance = 0.40, effectTurns = 1,
    description = "A Badlands signature that may Stun the target.",
    visual = { charge = { style = "stones", duration = 0.46 }, style = "contact", motion = "lunge", impact = "Impact_Earth", travel = 0.28, arc = 28, sound = "Sound\\Spells\\earthshield_impact_base.ogg" },
})

RegisterMove("fossil_screech", {
    name = "Fossil Screech", type = "nature", category = "special", power = 50, accuracy = 92, manaCost = 15, effect = "poison", effectChance = 0.50,
    description = "A Badlands signature that may Poison the target.",
    visual = { charge = { style = "spores", duration = 0.58 }, style = "projectile", projectile = "FX_Sap", impact = "Impact_Nature", travel = 0.31, arc = 36, sound = "Sound\\Spells\\natureimpact.ogg" },
})

RegisterMove("rift_bite", {
    name = "Rift Bite", type = "storm", category = "physical", power = 29, accuracy = 97, manaCost = 8, effect = "paralysis", effectChance = 0.30,
    description = "A Blasted Lands signature that may Paralyze the target.",
    visual = { charge = { style = "static", duration = 0.46 }, style = "contact", motion = "lunge", impact = "Impact_Storm", travel = 0.28, arc = 12, sound = "Sound\\Spells\\lightningboltimpact.ogg" },
})

RegisterMove("doomfire_rend", {
    name = "Doomfire Rend", type = "fire", category = "special", power = 52, accuracy = 92, manaCost = 16, effect = "burn", effectChance = 0.50,
    description = "A Blasted Lands signature that may Burn the target.",
    visual = { charge = { style = "magma", duration = 0.58 }, style = "projectile", projectile = "FX_Fireball", impact = "Impact_Fire", travel = 0.31, arc = 36, sound = "Sound\\Spells\\moltenblastimpact.ogg" },
})

RegisterMove("netherstep_ambush", {
    name = "Netherstep Ambush", type = "storm", category = "special", power = 49, accuracy = 95, manaCost = 15, effect = "two_turn_evade", effectTurns = 1,
    description = "A Blasted Lands signature that evades while preparing its strike.",
    visual = { charge = { style = "static", duration = 0.58 }, style = "projectile", projectile = "FX_ShockOrb", impact = "Impact_Storm", travel = 0.31, arc = 36, sound = "Sound\\Spells\\lightningboltimpact.ogg" },
})

RegisterMove("ember_carapace", {
    name = "Ember Carapace", type = "fire", category = "physical", power = 29, accuracy = 97, manaCost = 8, effect = "burn", effectChance = 0.35,
    description = "A Burning Steppes signature that may Burn the target.",
    visual = { charge = { style = "magma", duration = 0.46 }, style = "contact", motion = "lunge", impact = "Impact_Fire", travel = 0.28, arc = 12, sound = "Sound\\Spells\\moltenblastimpact.ogg" },
})

RegisterMove("cinderwall", {
    name = "Cinderwall", type = "earth", category = "status", accuracy = 100, manaCost = 16, effect = "shield", effectTurns = 4,
    description = "A Burning Steppes signature that raises a lasting shield.",
    visual = { charge = { style = "stones", duration = 0.54 }, style = "self", motion = "self", aura = "FX_Shield", duration = 0.56, sound = "Sound\\Spells\\earthshield_impact_base.ogg" },
})

RegisterMove("blackrock_eruption", {
    name = "Blackrock Eruption", type = "fire", category = "special", power = 50, accuracy = 92, manaCost = 15, effect = "burn", effectChance = 0.50,
    description = "A Burning Steppes signature that may Burn the target.",
    visual = { charge = { style = "magma", duration = 0.58 }, style = "projectile", projectile = "FX_Fireball", impact = "Impact_Fire", travel = 0.31, arc = 36, sound = "Sound\\Spells\\moltenblastimpact.ogg" },
})

RegisterMove("tower_echolocation", {
    name = "Tower Echolocation", type = "nature", category = "physical", power = 29, accuracy = 97, manaCost = 8, effect = "poison", effectChance = 0.35,
    description = "A Deadwind Pass signature that may Poison the target.",
    visual = { charge = { style = "spores", duration = 0.46 }, style = "contact", motion = "lunge", impact = "Impact_Nature", travel = 0.28, arc = 12, sound = "Sound\\Spells\\natureimpact.ogg" },
})

RegisterMove("crypt_drain", {
    name = "Crypt Drain", type = "nature", category = "special", power = 48, accuracy = 94, manaCost = 16, effect = "drain", drainPercent = 0.55,
    description = "A Deadwind Pass signature that drains health.",
    visual = { charge = { style = "spores", duration = 0.58 }, style = "projectile", projectile = "FX_Sap", impact = "Impact_Nature", travel = 0.31, arc = 36, sound = "Sound\\Spells\\natureimpact.ogg" },
})

RegisterMove("leyblood_burst", {
    name = "Leyblood Burst", type = "storm", category = "special", power = 50, accuracy = 92, manaCost = 15, effect = "paralysis", effectChance = 0.45,
    description = "A Deadwind Pass signature that may Paralyze the target.",
    visual = { charge = { style = "static", duration = 0.58 }, style = "projectile", projectile = "FX_ShockOrb", impact = "Impact_Storm", travel = 0.31, arc = 36, sound = "Sound\\Spells\\lightningboltimpact.ogg" },
})

RegisterMove("snowbank_pounce", {
    name = "Snowbank Pounce", type = "water", category = "physical", power = 29, accuracy = 97, manaCost = 8, effect = "speed_down", effectChance = 0.40, effectTurns = 2,
    description = "A Dun Morogh signature that slows the target.",
    visual = { charge = { style = "ripple", duration = 0.46 }, style = "contact", motion = "lunge", impact = "Impact_Water", travel = 0.28, arc = 12, sound = "Sound\\Spells\\waterelemental_impact_base.ogg" },
})

RegisterMove("iceclaw_maul", {
    name = "Iceclaw Maul", type = "water", category = "special", power = 52, accuracy = 92, manaCost = 16, effect = "freeze", effectChance = 0.45, effectTurns = 1,
    description = "A Dun Morogh signature that may Freeze the target.",
    visual = { charge = { style = "ripple", duration = 0.58 }, style = "projectile", projectile = "FX_WaterArc", impact = "Impact_Water", travel = 0.31, arc = 36, sound = "Sound\\Spells\\waterelemental_impact_base.ogg" },
})

RegisterMove("kegbreaker_rush", {
    name = "Kegbreaker Rush", type = "earth", category = "physical", power = 50, accuracy = 92, manaCost = 15, effect = "stun", effectChance = 0.40, effectTurns = 1,
    description = "A Dun Morogh signature that may Stun the target.",
    visual = { charge = { style = "stones", duration = 0.46 }, style = "contact", motion = "lunge", impact = "Impact_Earth", travel = 0.28, arc = 28, sound = "Sound\\Spells\\earthshield_impact_base.ogg" },
})

RegisterMove("nightweb_snare", {
    name = "Nightweb Snare", type = "nature", category = "physical", power = 28, accuracy = 94, manaCost = 8, effect = "poison", effectChance = 0.40,
    description = "A Duskwood signature that may Poison the target.",
    visual = { charge = { style = "spores", duration = 0.46 }, style = "contact", motion = "lunge", impact = "Impact_Nature", travel = 0.28, arc = 12, sound = "Sound\\Spells\\natureimpact.ogg" },
})

RegisterMove("widowshade_venom", {
    name = "Widowshade Venom", type = "nature", category = "special", power = 50, accuracy = 94, manaCost = 16, effect = "poison_bonus",
    description = "A Duskwood signature that surges against a poisoned target.",
    visual = { charge = { style = "spores", duration = 0.58 }, style = "projectile", projectile = "FX_Sap", impact = "Impact_Nature", travel = 0.31, arc = 36, sound = "Sound\\Spells\\natureimpact.ogg" },
})

RegisterMove("grave_silk", {
    name = "Grave Silk", type = "earth", category = "physical", power = 50, accuracy = 92, manaCost = 15, effect = "stun", effectChance = 0.40, effectTurns = 1,
    description = "A Duskwood signature that may Stun the target.",
    visual = { charge = { style = "stones", duration = 0.46 }, style = "contact", motion = "lunge", impact = "Impact_Earth", travel = 0.28, arc = 28, sound = "Sound\\Spells\\earthshield_impact_base.ogg" },
})

RegisterMove("plague_trail", {
    name = "Plague Trail", type = "nature", category = "physical", power = 28, accuracy = 94, manaCost = 8, effect = "poison", effectChance = 0.40,
    description = "A Eastern Plaguelands signature that may Poison the target.",
    visual = { charge = { style = "spores", duration = 0.46 }, style = "contact", motion = "lunge", impact = "Impact_Nature", travel = 0.28, arc = 12, sound = "Sound\\Spells\\natureimpact.ogg" },
})

RegisterMove("rotfang_fever", {
    name = "Rotfang Fever", type = "nature", category = "special", power = 50, accuracy = 94, manaCost = 16, effect = "poison_bonus",
    description = "A Eastern Plaguelands signature that surges against a poisoned target.",
    visual = { charge = { style = "spores", duration = 0.58 }, style = "projectile", projectile = "FX_Sap", impact = "Impact_Nature", travel = 0.31, arc = 36, sound = "Sound\\Spells\\natureimpact.ogg" },
})

RegisterMove("argent_rally", {
    name = "Argent Rally", type = "storm", category = "status", accuracy = 100, manaCost = 15, effect = "attack_buff", effectTurns = 3,
    description = "A Eastern Plaguelands signature that raises attack.",
    visual = { charge = { style = "static", duration = 0.54 }, style = "self", motion = "self", aura = "FX_Howl", duration = 0.56, sound = "Sound\\Spells\\lightningboltimpact.ogg" },
})

RegisterMove("meadow_leap", {
    name = "Meadow Leap", type = "nature", category = "physical", power = 29, accuracy = 97, manaCost = 8, effect = "poison", effectChance = 0.35,
    description = "A Elwynn Forest signature that may Poison the target.",
    visual = { charge = { style = "spores", duration = 0.46 }, style = "contact", motion = "lunge", impact = "Impact_Nature", travel = 0.28, arc = 12, sound = "Sound\\Spells\\natureimpact.ogg" },
})

RegisterMove("oakheart_mend", {
    name = "Oakheart Mend", type = "nature", category = "status", accuracy = 100, manaCost = 16, effect = "heal", healPower = 48,
    description = "A Elwynn Forest signature that restores health.",
    visual = { charge = { style = "spores", duration = 0.54 }, style = "self", motion = "self", aura = "FX_Heal", duration = 0.56, sound = "Sound\\Spells\\natureimpact.ogg" },
})

RegisterMove("lionguard_stand", {
    name = "Lionguard Stand", type = "earth", category = "status", accuracy = 100, manaCost = 15, effect = "shield", effectTurns = 4,
    description = "A Elwynn Forest signature that raises a lasting shield.",
    visual = { charge = { style = "stones", duration = 0.54 }, style = "self", motion = "self", aura = "FX_Shield", duration = 0.56, sound = "Sound\\Spells\\earthshield_impact_base.ogg" },
})

RegisterMove("golden_pounce", {
    name = "Golden Pounce", type = "fire", category = "physical", power = 29, accuracy = 97, manaCost = 8, effect = "burn", effectChance = 0.35,
    description = "A Eversong Woods signature that may Burn the target.",
    visual = { charge = { style = "magma", duration = 0.46 }, style = "contact", motion = "lunge", impact = "Impact_Fire", travel = 0.28, arc = 12, sound = "Sound\\Spells\\moltenblastimpact.ogg" },
})

RegisterMove("sunstrider_flare", {
    name = "Sunstrider Flare", type = "fire", category = "special", power = 52, accuracy = 92, manaCost = 16, effect = "burn", effectChance = 0.50,
    description = "A Eversong Woods signature that may Burn the target.",
    visual = { charge = { style = "magma", duration = 0.58 }, style = "projectile", projectile = "FX_Fireball", impact = "Impact_Fire", travel = 0.31, arc = 36, sound = "Sound\\Spells\\moltenblastimpact.ogg" },
})

RegisterMove("arcane_whisker", {
    name = "Arcane Whisker", type = "storm", category = "special", power = 50, accuracy = 92, manaCost = 15, effect = "paralysis", effectChance = 0.45,
    description = "A Eversong Woods signature that may Paralyze the target.",
    visual = { charge = { style = "static", duration = 0.58 }, style = "projectile", projectile = "FX_ShockOrb", impact = "Impact_Storm", travel = 0.31, arc = 36, sound = "Sound\\Spells\\lightningboltimpact.ogg" },
})

RegisterMove("restless_claw", {
    name = "Restless Claw", type = "water", category = "physical", power = 29, accuracy = 97, manaCost = 8, effect = "speed_down", effectChance = 0.40, effectTurns = 2,
    description = "A Ghostlands signature that slows the target.",
    visual = { charge = { style = "ripple", duration = 0.46 }, style = "contact", motion = "lunge", impact = "Impact_Water", travel = 0.28, arc = 12, sound = "Sound\\Spells\\waterelemental_impact_base.ogg" },
})

RegisterMove("banshee_wail", {
    name = "Banshee Wail", type = "nature", category = "special", power = 52, accuracy = 92, manaCost = 16, effect = "poison", effectChance = 0.50,
    description = "A Ghostlands signature that may Poison the target.",
    visual = { charge = { style = "spores", duration = 0.58 }, style = "projectile", projectile = "FX_Sap", impact = "Impact_Nature", travel = 0.31, arc = 36, sound = "Sound\\Spells\\natureimpact.ogg" },
})

RegisterMove("tranquil_dawn", {
    name = "Tranquil Dawn", type = "storm", category = "status", accuracy = 100, manaCost = 15, effect = "heal", healPower = 48,
    description = "A Ghostlands signature that restores health.",
    visual = { charge = { style = "static", duration = 0.54 }, style = "self", motion = "self", aura = "FX_Heal", duration = 0.56, sound = "Sound\\Spells\\lightningboltimpact.ogg" },
})

RegisterMove("furrow_dash", {
    name = "Furrow Dash", type = "nature", category = "physical", power = 29, accuracy = 97, manaCost = 8, effect = "poison", effectChance = 0.35,
    description = "A Hillsbrad Foothills signature that may Poison the target.",
    visual = { charge = { style = "spores", duration = 0.46 }, style = "contact", motion = "lunge", impact = "Impact_Nature", travel = 0.28, arc = 12, sound = "Sound\\Spells\\natureimpact.ogg" },
})

RegisterMove("harvest_pursuit", {
    name = "Harvest Pursuit", type = "nature", category = "physical", power = 49, accuracy = 95, manaCost = 16, effect = "two_turn_evade", effectTurns = 1,
    description = "A Hillsbrad Foothills signature that evades while preparing its strike.",
    visual = { charge = { style = "spores", duration = 0.46 }, style = "contact", motion = "lunge", impact = "Impact_Nature", travel = 0.28, arc = 28, sound = "Sound\\Spells\\natureimpact.ogg" },
})

RegisterMove("foothill_thunder", {
    name = "Foothill Thunder", type = "storm", category = "special", power = 50, accuracy = 92, manaCost = 15, effect = "paralysis", effectChance = 0.45,
    description = "A Hillsbrad Foothills signature that may Paralyze the target.",
    visual = { charge = { style = "static", duration = 0.58 }, style = "projectile", projectile = "FX_ShockOrb", impact = "Impact_Storm", travel = 0.31, arc = 36, sound = "Sound\\Spells\\lightningboltimpact.ogg" },
})

RegisterMove("sunwell_spark", {
    name = "Sunwell Spark", type = "storm", category = "physical", power = 29, accuracy = 97, manaCost = 8, effect = "paralysis", effectChance = 0.30,
    description = "A Isle of Quel'Danas signature that may Paralyze the target.",
    visual = { charge = { style = "static", duration = 0.46 }, style = "contact", motion = "lunge", impact = "Impact_Storm", travel = 0.28, arc = 12, sound = "Sound\\Spells\\lightningboltimpact.ogg" },
})

RegisterMove("dawnfire_nova", {
    name = "Dawnfire Nova", type = "fire", category = "special", power = 52, accuracy = 92, manaCost = 16, effect = "burn", effectChance = 0.50,
    description = "A Isle of Quel'Danas signature that may Burn the target.",
    visual = { charge = { style = "magma", duration = 0.58 }, style = "projectile", projectile = "FX_Fireball", impact = "Impact_Fire", travel = 0.31, arc = 36, sound = "Sound\\Spells\\moltenblastimpact.ogg" },
})

RegisterMove("plateau_radiance", {
    name = "Plateau Radiance", type = "storm", category = "status", accuracy = 100, manaCost = 15, effect = "heal", healPower = 48,
    description = "A Isle of Quel'Danas signature that restores health.",
    visual = { charge = { style = "static", duration = 0.54 }, style = "self", motion = "self", aura = "FX_Heal", duration = 0.56, sound = "Sound\\Spells\\lightningboltimpact.ogg" },
})

RegisterMove("loch_snap", {
    name = "Loch Snap", type = "water", category = "physical", power = 29, accuracy = 97, manaCost = 8, effect = "speed_down", effectChance = 0.40, effectTurns = 2,
    description = "A Loch Modan signature that slows the target.",
    visual = { charge = { style = "ripple", duration = 0.46 }, style = "contact", motion = "lunge", impact = "Impact_Water", travel = 0.28, arc = 12, sound = "Sound\\Spells\\waterelemental_impact_base.ogg" },
})

RegisterMove("deepwater_crush", {
    name = "Deepwater Crush", type = "water", category = "special", power = 52, accuracy = 92, manaCost = 16, effect = "freeze", effectChance = 0.45, effectTurns = 1,
    description = "A Loch Modan signature that may Freeze the target.",
    visual = { charge = { style = "ripple", duration = 0.58 }, style = "projectile", projectile = "FX_WaterArc", impact = "Impact_Water", travel = 0.31, arc = 36, sound = "Sound\\Spells\\waterelemental_impact_base.ogg" },
})

RegisterMove("damstone_guard", {
    name = "Damstone Guard", type = "earth", category = "status", accuracy = 100, manaCost = 15, effect = "shield", effectTurns = 4,
    description = "A Loch Modan signature that raises a lasting shield.",
    visual = { charge = { style = "stones", duration = 0.54 }, style = "self", motion = "self", aura = "FX_Shield", duration = 0.56, sound = "Sound\\Spells\\earthshield_impact_base.ogg" },
})

RegisterMove("kindled_peck", {
    name = "Kindled Peck", type = "fire", category = "physical", power = 29, accuracy = 97, manaCost = 8, effect = "burn", effectChance = 0.35,
    description = "A Redridge Mountains signature that may Burn the target.",
    visual = { charge = { style = "magma", duration = 0.46 }, style = "contact", motion = "lunge", impact = "Impact_Fire", travel = 0.28, arc = 12, sound = "Sound\\Spells\\moltenblastimpact.ogg" },
})

RegisterMove("lakeshire_blaze", {
    name = "Lakeshire Blaze", type = "fire", category = "special", power = 52, accuracy = 92, manaCost = 16, effect = "burn", effectChance = 0.50,
    description = "A Redridge Mountains signature that may Burn the target.",
    visual = { charge = { style = "magma", duration = 0.58 }, style = "projectile", projectile = "FX_Fireball", impact = "Impact_Fire", travel = 0.31, arc = 36, sound = "Sound\\Spells\\moltenblastimpact.ogg" },
})

RegisterMove("canyon_draft", {
    name = "Canyon Draft", type = "storm", category = "special", power = 49, accuracy = 95, manaCost = 15, effect = "two_turn_evade", effectTurns = 1,
    description = "A Redridge Mountains signature that evades while preparing its strike.",
    visual = { charge = { style = "static", duration = 0.58 }, style = "projectile", projectile = "FX_ShockOrb", impact = "Impact_Storm", travel = 0.31, arc = 36, sound = "Sound\\Spells\\lightningboltimpact.ogg" },
})

RegisterMove("slag_spit", {
    name = "Slag Spit", type = "fire", category = "physical", power = 29, accuracy = 97, manaCost = 8, effect = "burn", effectChance = 0.35,
    description = "A Searing Gorge signature that may Burn the target.",
    visual = { charge = { style = "magma", duration = 0.46 }, style = "contact", motion = "lunge", impact = "Impact_Fire", travel = 0.28, arc = 12, sound = "Sound\\Spells\\moltenblastimpact.ogg" },
})

RegisterMove("furnace_crush", {
    name = "Furnace Crush", type = "earth", category = "physical", power = 52, accuracy = 92, manaCost = 16, effect = "stun", effectChance = 0.40, effectTurns = 1,
    description = "A Searing Gorge signature that may Stun the target.",
    visual = { charge = { style = "stones", duration = 0.46 }, style = "contact", motion = "lunge", impact = "Impact_Earth", travel = 0.28, arc = 28, sound = "Sound\\Spells\\earthshield_impact_base.ogg" },
})

RegisterMove("dark_iron_heat", {
    name = "Dark Iron Heat", type = "fire", category = "special", power = 50, accuracy = 92, manaCost = 15, effect = "burn", effectChance = 0.50,
    description = "A Searing Gorge signature that may Burn the target.",
    visual = { charge = { style = "magma", duration = 0.58 }, style = "projectile", projectile = "FX_Fireball", impact = "Impact_Fire", travel = 0.31, arc = 36, sound = "Sound\\Spells\\moltenblastimpact.ogg" },
})

RegisterMove("moonsonar", {
    name = "Moonsonar", type = "nature", category = "physical", power = 29, accuracy = 97, manaCost = 8, effect = "poison", effectChance = 0.35,
    description = "A Silverpine Forest signature that may Poison the target.",
    visual = { charge = { style = "spores", duration = 0.46 }, style = "contact", motion = "lunge", impact = "Impact_Nature", travel = 0.28, arc = 12, sound = "Sound\\Spells\\natureimpact.ogg" },
})

RegisterMove("shadowflight", {
    name = "Shadowflight", type = "nature", category = "physical", power = 49, accuracy = 95, manaCost = 16, effect = "two_turn_evade", effectTurns = 1,
    description = "A Silverpine Forest signature that evades while preparing its strike.",
    visual = { charge = { style = "spores", duration = 0.46 }, style = "contact", motion = "lunge", impact = "Impact_Nature", travel = 0.28, arc = 28, sound = "Sound\\Spells\\natureimpact.ogg" },
})

RegisterMove("plague_siphon", {
    name = "Plague Siphon", type = "water", category = "special", power = 48, accuracy = 94, manaCost = 15, effect = "drain", drainPercent = 0.55,
    description = "A Silverpine Forest signature that drains health.",
    visual = { charge = { style = "ripple", duration = 0.58 }, style = "projectile", projectile = "FX_WaterArc", impact = "Impact_Water", travel = 0.31, arc = 36, sound = "Sound\\Spells\\waterelemental_impact_base.ogg" },
})

RegisterMove("jungle_pounce", {
    name = "Jungle Pounce", type = "nature", category = "physical", power = 29, accuracy = 97, manaCost = 8, effect = "poison", effectChance = 0.35,
    description = "A Stranglethorn Vale signature that may Poison the target.",
    visual = { charge = { style = "spores", duration = 0.46 }, style = "contact", motion = "lunge", impact = "Impact_Nature", travel = 0.28, arc = 12, sound = "Sound\\Spells\\natureimpact.ogg" },
})

RegisterMove("blood_hunt", {
    name = "Blood Hunt", type = "nature", category = "special", power = 52, accuracy = 92, manaCost = 16, effect = "poison", effectChance = 0.50,
    description = "A Stranglethorn Vale signature that may Poison the target.",
    visual = { charge = { style = "spores", duration = 0.58 }, style = "projectile", projectile = "FX_Sap", impact = "Impact_Nature", travel = 0.31, arc = 36, sound = "Sound\\Spells\\natureimpact.ogg" },
})

RegisterMove("gurubashi_roar", {
    name = "Gurubashi Roar", type = "earth", category = "status", accuracy = 100, manaCost = 15, effect = "attack_buff", effectTurns = 3,
    description = "A Stranglethorn Vale signature that raises attack.",
    visual = { charge = { style = "stones", duration = 0.54 }, style = "self", motion = "self", aura = "FX_Howl", duration = 0.56, sound = "Sound\\Spells\\earthshield_impact_base.ogg" },
})

RegisterMove("murk_slap", {
    name = "Murk Slap", type = "nature", category = "physical", power = 29, accuracy = 97, manaCost = 8, effect = "poison", effectChance = 0.35,
    description = "A Swamp of Sorrows signature that may Poison the target.",
    visual = { charge = { style = "spores", duration = 0.46 }, style = "contact", motion = "lunge", impact = "Impact_Nature", travel = 0.28, arc = 12, sound = "Sound\\Spells\\natureimpact.ogg" },
})

RegisterMove("sorrowmire_drain", {
    name = "Sorrowmire Drain", type = "water", category = "special", power = 48, accuracy = 94, manaCost = 16, effect = "drain", drainPercent = 0.55,
    description = "A Swamp of Sorrows signature that drains health.",
    visual = { charge = { style = "ripple", duration = 0.58 }, style = "projectile", projectile = "FX_WaterArc", impact = "Impact_Water", travel = 0.31, arc = 36, sound = "Sound\\Spells\\waterelemental_impact_base.ogg" },
})

RegisterMove("temple_regrowth", {
    name = "Temple Regrowth", type = "nature", category = "status", accuracy = 100, manaCost = 15, effect = "heal", healPower = 48,
    description = "A Swamp of Sorrows signature that restores health.",
    visual = { charge = { style = "spores", duration = 0.54 }, style = "self", motion = "self", aura = "FX_Heal", duration = 0.56, sound = "Sound\\Spells\\natureimpact.ogg" },
})

RegisterMove("aerie_swoop", {
    name = "Aerie Swoop", type = "storm", category = "physical", power = 29, accuracy = 97, manaCost = 8, effect = "paralysis", effectChance = 0.30,
    description = "A The Hinterlands signature that may Paralyze the target.",
    visual = { charge = { style = "static", duration = 0.46 }, style = "contact", motion = "lunge", impact = "Impact_Storm", travel = 0.28, arc = 12, sound = "Sound\\Spells\\lightningboltimpact.ogg" },
})

RegisterMove("wildhammer_guard", {
    name = "Wildhammer Guard", type = "earth", category = "status", accuracy = 100, manaCost = 16, effect = "shield", effectTurns = 4,
    description = "A The Hinterlands signature that raises a lasting shield.",
    visual = { charge = { style = "stones", duration = 0.54 }, style = "self", motion = "self", aura = "FX_Shield", duration = 0.56, sound = "Sound\\Spells\\earthshield_impact_base.ogg" },
})

RegisterMove("stormfeather_bolt", {
    name = "Stormfeather Bolt", type = "storm", category = "special", power = 50, accuracy = 92, manaCost = 15, effect = "paralysis", effectChance = 0.45,
    description = "A The Hinterlands signature that may Paralyze the target.",
    visual = { charge = { style = "static", duration = 0.58 }, style = "projectile", projectile = "FX_ShockOrb", impact = "Impact_Storm", travel = 0.31, arc = 36, sound = "Sound\\Spells\\lightningboltimpact.ogg" },
})

RegisterMove("grave_burrow", {
    name = "Grave Burrow", type = "nature", category = "physical", power = 29, accuracy = 97, manaCost = 8, effect = "poison", effectChance = 0.35,
    description = "A Tirisfal Glades signature that may Poison the target.",
    visual = { charge = { style = "spores", duration = 0.46 }, style = "contact", motion = "lunge", impact = "Impact_Nature", travel = 0.28, arc = 12, sound = "Sound\\Spells\\natureimpact.ogg" },
})

RegisterMove("blight_digestion", {
    name = "Blight Digestion", type = "nature", category = "special", power = 48, accuracy = 94, manaCost = 16, effect = "drain", drainPercent = 0.55,
    description = "A Tirisfal Glades signature that drains health.",
    visual = { charge = { style = "spores", duration = 0.58 }, style = "projectile", projectile = "FX_Sap", impact = "Impact_Nature", travel = 0.31, arc = 36, sound = "Sound\\Spells\\natureimpact.ogg" },
})

RegisterMove("cryptstone_shell", {
    name = "Cryptstone Shell", type = "earth", category = "status", accuracy = 100, manaCost = 15, effect = "shield", effectTurns = 4,
    description = "A Tirisfal Glades signature that raises a lasting shield.",
    visual = { charge = { style = "stones", duration = 0.54 }, style = "self", motion = "self", aura = "FX_Shield", duration = 0.56, sound = "Sound\\Spells\\earthshield_impact_base.ogg" },
})

RegisterMove("cauldron_gnaw", {
    name = "Cauldron Gnaw", type = "nature", category = "physical", power = 29, accuracy = 97, manaCost = 8, effect = "poison", effectChance = 0.35,
    description = "A Western Plaguelands signature that may Poison the target.",
    visual = { charge = { style = "spores", duration = 0.46 }, style = "contact", motion = "lunge", impact = "Impact_Nature", travel = 0.28, arc = 12, sound = "Sound\\Spells\\natureimpact.ogg" },
})

RegisterMove("plague_feast", {
    name = "Plague Feast", type = "nature", category = "special", power = 48, accuracy = 94, manaCost = 16, effect = "drain", drainPercent = 0.55,
    description = "A Western Plaguelands signature that drains health.",
    visual = { charge = { style = "spores", duration = 0.58 }, style = "projectile", projectile = "FX_Sap", impact = "Impact_Nature", travel = 0.31, arc = 36, sound = "Sound\\Spells\\natureimpact.ogg" },
})

RegisterMove("dawnwatch_flash", {
    name = "Dawnwatch Flash", type = "storm", category = "status", accuracy = 100, manaCost = 15, effect = "heal", healPower = 48,
    description = "A Western Plaguelands signature that restores health.",
    visual = { charge = { style = "static", duration = 0.54 }, style = "self", motion = "self", aura = "FX_Heal", duration = 0.56, sound = "Sound\\Spells\\lightningboltimpact.ogg" },
})

RegisterMove("field_spark", {
    name = "Field Spark", type = "earth", category = "physical", power = 29, accuracy = 97, manaCost = 8, effect = "stun", effectChance = 0.20, effectTurns = 1,
    description = "A Westfall signature that may Stun the target.",
    visual = { charge = { style = "stones", duration = 0.46 }, style = "contact", motion = "lunge", impact = "Impact_Earth", travel = 0.28, arc = 12, sound = "Sound\\Spells\\earthshield_impact_base.ogg" },
})

RegisterMove("harvest_protocol", {
    name = "Harvest Protocol", type = "earth", category = "status", accuracy = 100, manaCost = 16, effect = "attack_buff", effectTurns = 3,
    description = "A Westfall signature that raises attack.",
    visual = { charge = { style = "stones", duration = 0.54 }, style = "self", motion = "self", aura = "FX_Howl", duration = 0.56, sound = "Sound\\Spells\\earthshield_impact_base.ogg" },
})

RegisterMove("peoples_bulwark", {
    name = "People's Bulwark", type = "nature", category = "status", accuracy = 100, manaCost = 15, effect = "shield", effectTurns = 4,
    description = "A Westfall signature that raises a lasting shield.",
    visual = { charge = { style = "spores", duration = 0.54 }, style = "self", motion = "self", aura = "FX_Shield", duration = 0.56, sound = "Sound\\Spells\\natureimpact.ogg" },
})

RegisterMove("marsh_pincer", {
    name = "Marsh Pincer", type = "water", category = "physical", power = 29, accuracy = 97, manaCost = 8, effect = "speed_down", effectChance = 0.40, effectTurns = 2,
    description = "A Wetlands signature that slows the target.",
    visual = { charge = { style = "ripple", duration = 0.46 }, style = "contact", motion = "lunge", impact = "Impact_Water", travel = 0.28, arc = 12, sound = "Sound\\Spells\\waterelemental_impact_base.ogg" },
})

RegisterMove("thandol_crush", {
    name = "Thandol Crush", type = "earth", category = "physical", power = 52, accuracy = 92, manaCost = 16, effect = "stun", effectChance = 0.40, effectTurns = 1,
    description = "A Wetlands signature that may Stun the target.",
    visual = { charge = { style = "stones", duration = 0.46 }, style = "contact", motion = "lunge", impact = "Impact_Earth", travel = 0.28, arc = 28, sound = "Sound\\Spells\\earthshield_impact_base.ogg" },
})

RegisterMove("menethil_tempest", {
    name = "Menethil Tempest", type = "storm", category = "special", power = 50, accuracy = 92, manaCost = 15, effect = "paralysis", effectChance = 0.45,
    description = "A Wetlands signature that may Paralyze the target.",
    visual = { charge = { style = "static", duration = 0.58 }, style = "projectile", projectile = "FX_ShockOrb", impact = "Impact_Storm", travel = 0.31, arc = 36, sound = "Sound\\Spells\\lightningboltimpact.ogg" },
})

RegisterMove("lionheart_paw", {
    name = "Lionheart Paw", type = "earth", category = "physical", power = 29, accuracy = 97, manaCost = 8, effect = "stun", effectChance = 0.20, effectTurns = 1,
    description = "A Stormwind City signature that may Stun the target.",
    visual = { charge = { style = "stones", duration = 0.46 }, style = "contact", motion = "lunge", impact = "Impact_Earth", travel = 0.28, arc = 12, sound = "Sound\\Spells\\earthshield_impact_base.ogg" },
})

RegisterMove("kings_charge", {
    name = "King's Charge", type = "earth", category = "physical", power = 52, accuracy = 92, manaCost = 16, effect = "stun", effectChance = 0.40, effectTurns = 1,
    description = "A Stormwind City signature that may Stun the target.",
    visual = { charge = { style = "stones", duration = 0.46 }, style = "contact", motion = "lunge", impact = "Impact_Earth", travel = 0.28, arc = 28, sound = "Sound\\Spells\\earthshield_impact_base.ogg" },
})

RegisterMove("mage_quarter_surge", {
    name = "Mage Quarter Surge", type = "storm", category = "special", power = 50, accuracy = 92, manaCost = 15, effect = "paralysis", effectChance = 0.45,
    description = "A Stormwind City signature that may Paralyze the target.",
    visual = { charge = { style = "static", duration = 0.58 }, style = "projectile", projectile = "FX_ShockOrb", impact = "Impact_Storm", travel = 0.31, arc = 36, sound = "Sound\\Spells\\lightningboltimpact.ogg" },
})

RegisterMove("forge_headbutt", {
    name = "Forge Headbutt", type = "earth", category = "physical", power = 29, accuracy = 97, manaCost = 8, effect = "stun", effectChance = 0.20, effectTurns = 1,
    description = "A Ironforge signature that may Stun the target.",
    visual = { charge = { style = "stones", duration = 0.46 }, style = "contact", motion = "lunge", impact = "Impact_Earth", travel = 0.28, arc = 12, sound = "Sound\\Spells\\earthshield_impact_base.ogg" },
})

RegisterMove("anvil_drop", {
    name = "Anvil Drop", type = "earth", category = "physical", power = 52, accuracy = 92, manaCost = 16, effect = "stun", effectChance = 0.40, effectTurns = 1,
    description = "A Ironforge signature that may Stun the target.",
    visual = { charge = { style = "stones", duration = 0.46 }, style = "contact", motion = "lunge", impact = "Impact_Earth", travel = 0.28, arc = 28, sound = "Sound\\Spells\\earthshield_impact_base.ogg" },
})

RegisterMove("deeprun_current", {
    name = "Deeprun Current", type = "storm", category = "special", power = 50, accuracy = 92, manaCost = 15, effect = "paralysis", effectChance = 0.45,
    description = "A Ironforge signature that may Paralyze the target.",
    visual = { charge = { style = "static", duration = 0.58 }, style = "projectile", projectile = "FX_ShockOrb", impact = "Impact_Storm", travel = 0.31, arc = 36, sound = "Sound\\Spells\\lightningboltimpact.ogg" },
})

RegisterMove("sewer_bite", {
    name = "Sewer Bite", type = "nature", category = "physical", power = 29, accuracy = 97, manaCost = 8, effect = "poison", effectChance = 0.35,
    description = "A Undercity signature that may Poison the target.",
    visual = { charge = { style = "spores", duration = 0.46 }, style = "contact", motion = "lunge", impact = "Impact_Nature", travel = 0.28, arc = 12, sound = "Sound\\Spells\\natureimpact.ogg" },
})

RegisterMove("apothecary_mix", {
    name = "Apothecary Mix", type = "nature", category = "special", power = 48, accuracy = 94, manaCost = 16, effect = "drain", drainPercent = 0.55,
    description = "A Undercity signature that drains health.",
    visual = { charge = { style = "spores", duration = 0.58 }, style = "projectile", projectile = "FX_Sap", impact = "Impact_Nature", travel = 0.31, arc = 36, sound = "Sound\\Spells\\natureimpact.ogg" },
})

RegisterMove("royal_blight", {
    name = "Royal Blight", type = "water", category = "special", power = 50, accuracy = 94, manaCost = 15, effect = "poison_bonus",
    description = "A Undercity signature that surges against a poisoned target.",
    visual = { charge = { style = "ripple", duration = 0.58 }, style = "projectile", projectile = "FX_WaterArc", impact = "Impact_Water", travel = 0.31, arc = 36, sound = "Sound\\Spells\\waterelemental_impact_base.ogg" },
})

RegisterMove("sunfeather_peck", {
    name = "Sunfeather Peck", type = "fire", category = "physical", power = 29, accuracy = 97, manaCost = 8, effect = "burn", effectChance = 0.35,
    description = "A Silvermoon City signature that may Burn the target.",
    visual = { charge = { style = "magma", duration = 0.46 }, style = "contact", motion = "lunge", impact = "Impact_Fire", travel = 0.28, arc = 12, sound = "Sound\\Spells\\moltenblastimpact.ogg" },
})

RegisterMove("phoenix_hunt", {
    name = "Phoenix Hunt", type = "fire", category = "physical", power = 49, accuracy = 95, manaCost = 16, effect = "two_turn_evade", effectTurns = 1,
    description = "A Silvermoon City signature that evades while preparing its strike.",
    visual = { charge = { style = "magma", duration = 0.46 }, style = "contact", motion = "lunge", impact = "Impact_Fire", travel = 0.28, arc = 28, sound = "Sound\\Spells\\moltenblastimpact.ogg" },
})

RegisterMove("magister_flow", {
    name = "Magister Flow", type = "storm", category = "status", accuracy = 100, manaCost = 15, effect = "heal", healPower = 48,
    description = "A Silvermoon City signature that restores health.",
    visual = { charge = { style = "static", duration = 0.54 }, style = "self", motion = "self", aura = "FX_Heal", duration = 0.56, sound = "Sound\\Spells\\lightningboltimpact.ogg" },
})

-- Twenty-nine collectible zone families, each with level-28 and level-60 stages.
RegisterCreature("snowhare", {
    name = "Snowhare", type = "water", expansion = "easternkingdoms", zone = "Alterac Mountains", portrait = "Portrait_Snowhare", evolutions = { { to = "frostjack", level = 28 } },
    description = "A young native of Alterac Mountains, shaped around Snowshoe Kick.",
    baseStats = { maxHP = 120, attack = 24, defense = 23, speed = 20 },
    moves = { "foam_dart", "tide_slap", "ice_needle", "snowshoe_kick" },
    learnset = { { 1, "foam_dart" }, { 1, "tide_slap" }, { 6, "ice_needle" }, { 12, "spring_mend" }, { 22, "water_ward" }, { 34, "snowshoe_kick" }, { 50, "tidal_crash" }, { 68, "deep_current" } },
    passive = { name = "Snowbound Reflex", description = "Ailment resistance rises 8%, and healing rises 5%.", profile = { statusResistance = 8, healingBonus = 5 } },
})

RegisterCreature("frostjack", {
    name = "Frostjack", type = "water", expansion = "easternkingdoms", zone = "Alterac Mountains", portrait = "Portrait_Frostjack", evolutionOnly = true, evolvesFrom = "snowhare", evolutions = { { to = "cragrunner", level = 60 } },
    description = "An evolved guardian of Alterac Mountains, shaped around Avalanche Bound.",
    baseStats = { maxHP = 154, attack = 39, defense = 33, speed = 33 },
    moves = { "foam_dart", "tide_slap", "ice_needle", "avalanche_bound" },
    learnset = { { 1, "foam_dart" }, { 1, "tide_slap" }, { 6, "ice_needle" }, { 12, "spring_mend" }, { 22, "water_ward" }, { 34, "avalanche_bound" }, { 50, "tidal_crash" }, { 68, "deep_current" } },
    passive = { name = "Avalanche Legs", description = "Water damage rises 20%, and drains restore 15 points more.", profile = { bonusElement = "water", elementDamageBonus = 20, drainBonus = 15 } },
})

RegisterCreature("cragrunner", {
    name = "Cragrunner", type = "earth", expansion = "easternkingdoms", zone = "Alterac Mountains", portrait = "Portrait_Cragrunner", evolutionOnly = true, evolvesFrom = "frostjack",
    description = "An evolved guardian of Alterac Mountains, shaped around Cragline Sprint.",
    baseStats = { maxHP = 170, attack = 43, defense = 43, speed = 37 },
    moves = { "pebble_bash", "mud_buck", "guard_curl", "cragline_sprint" },
    learnset = { { 1, "pebble_bash" }, { 1, "mud_buck" }, { 6, "guard_curl" }, { 12, "sand_blast" }, { 22, "stone_spikes" }, { 34, "cragline_sprint" }, { 50, "burrow_ambush" }, { 68, "quaking_charge" } },
    passive = { name = "Cragline Escape", description = "Defense rises 20%; shields reduce damage by 42%.", profile = { defenseBonus = 20, shieldReduction = 42 } },
})

RegisterCreature("highlandram", {
    name = "Highlandram", type = "earth", expansion = "easternkingdoms", zone = "Arathi Highlands", portrait = "Portrait_Highlandram", evolutions = { { to = "warhorn", level = 28 } },
    description = "A young native of Arathi Highlands, shaped around Highland Ram.",
    baseStats = { maxHP = 130, attack = 27, defense = 27, speed = 18 },
    moves = { "pebble_bash", "mud_buck", "guard_curl", "highland_ram" },
    learnset = { { 1, "pebble_bash" }, { 1, "mud_buck" }, { 6, "guard_curl" }, { 12, "sand_blast" }, { 22, "stone_spikes" }, { 34, "highland_ram" }, { 50, "burrow_ambush" }, { 68, "quaking_charge" } },
    passive = { name = "Highland Resolve", description = "Physical damage falls 8%, and ailment resistance rises 5%.", profile = { physicalReduction = 8, statusResistance = 5 } },
})

RegisterCreature("warhorn", {
    name = "Warhorn", type = "earth", expansion = "easternkingdoms", zone = "Arathi Highlands", portrait = "Portrait_Warhorn", evolutionOnly = true, evolvesFrom = "highlandram", evolutions = { { to = "stormcharger", level = 60 } },
    description = "An evolved guardian of Arathi Highlands, shaped around Stromgarde Charge.",
    baseStats = { maxHP = 164, attack = 42, defense = 37, speed = 31 },
    moves = { "pebble_bash", "mud_buck", "guard_curl", "stromgarde_charge" },
    learnset = { { 1, "pebble_bash" }, { 1, "mud_buck" }, { 6, "guard_curl" }, { 12, "sand_blast" }, { 22, "stone_spikes" }, { 34, "stromgarde_charge" }, { 50, "burrow_ambush" }, { 68, "quaking_charge" } },
    passive = { name = "Stromgarde Charge", description = "Physical damage rises 15%, Stun chances rise 10%, and recoil falls 25%.", profile = { physicalDamageBonus = 15, stunChanceBonus = 10, recoilReduction = 25 } },
})

RegisterCreature("stormcharger", {
    name = "Stormcharger", type = "storm", expansion = "easternkingdoms", zone = "Arathi Highlands", portrait = "Portrait_Stormcharger", evolutionOnly = true, evolvesFrom = "warhorn",
    description = "An evolved guardian of Arathi Highlands, shaped around League Standard.",
    baseStats = { maxHP = 180, attack = 46, defense = 47, speed = 35 },
    moves = { "spark_snap", "static_net", "volt_jolt", "league_standard" },
    learnset = { { 1, "spark_snap" }, { 1, "static_net" }, { 6, "volt_jolt" }, { 12, "mana_siphon" }, { 22, "arcane_surge" }, { 34, "league_standard" }, { 50, "tailwind" }, { 68, "tempest_call" } },
    passive = { name = "League Standard", description = "Paralysis chances rise 10%, and special damage falls 15%.", profile = { paralysisChanceBonus = 10, specialReduction = 15 } },
})

RegisterCreature("rockvulture", {
    name = "Rockvulture", type = "earth", expansion = "easternkingdoms", zone = "Badlands", portrait = "Portrait_Rockvulture", evolutions = { { to = "dustreaver", level = 28 } },
    description = "A young native of Badlands, shaped around Carrion Gust.",
    baseStats = { maxHP = 132, attack = 28, defense = 28, speed = 19 },
    moves = { "pebble_bash", "mud_buck", "guard_curl", "carrion_gust" },
    learnset = { { 1, "pebble_bash" }, { 1, "mud_buck" }, { 6, "guard_curl" }, { 12, "sand_blast" }, { 22, "stone_spikes" }, { 34, "carrion_gust" }, { 50, "burrow_ambush" }, { 68, "quaking_charge" } },
    passive = { name = "Carrion Current", description = "Physical damage falls 8%, and ailment resistance rises 5%.", profile = { physicalReduction = 8, statusResistance = 5 } },
})

RegisterCreature("dustreaver", {
    name = "Dustreaver", type = "earth", expansion = "easternkingdoms", zone = "Badlands", portrait = "Portrait_Dustreaver", evolutionOnly = true, evolvesFrom = "rockvulture", evolutions = { { to = "bonescreecher", level = 60 } },
    description = "An evolved guardian of Badlands, shaped around Dustbowl Dive.",
    baseStats = { maxHP = 166, attack = 43, defense = 38, speed = 32 },
    moves = { "pebble_bash", "mud_buck", "guard_curl", "dustbowl_dive" },
    learnset = { { 1, "pebble_bash" }, { 1, "mud_buck" }, { 6, "guard_curl" }, { 12, "sand_blast" }, { 22, "stone_spikes" }, { 34, "dustbowl_dive" }, { 50, "burrow_ambush" }, { 68, "quaking_charge" } },
    passive = { name = "Duststorm Wings", description = "Physical damage rises 15%, Stun chances rise 10%, and recoil falls 25%.", profile = { physicalDamageBonus = 15, stunChanceBonus = 10, recoilReduction = 25 } },
})

RegisterCreature("bonescreecher", {
    name = "Bonescreecher", type = "nature", expansion = "easternkingdoms", zone = "Badlands", portrait = "Portrait_Bonescreecher", evolutionOnly = true, evolvesFrom = "dustreaver",
    description = "An evolved guardian of Badlands, shaped around Fossil Screech.",
    baseStats = { maxHP = 182, attack = 47, defense = 48, speed = 36 },
    moves = { "sap_sling", "toxic_needle", "spore_puff", "fossil_screech" },
    learnset = { { 1, "sap_sling" }, { 1, "toxic_needle" }, { 6, "spore_puff" }, { 12, "spring_mend" }, { 22, "shed_skin" }, { 34, "fossil_screech" }, { 50, "venom_bloom" }, { 68, "life_leech" } },
    passive = { name = "Fossil Feast", description = "Healing rises 20%; recovers 1/32 health unless poisoned.", profile = { healingBonus = 20, recoveryDivisor = 32, recoveryBlockedByPoison = true } },
})

RegisterCreature("rifthound", {
    name = "Rifthound", type = "storm", expansion = "easternkingdoms", zone = "Blasted Lands", portrait = "Portrait_Rifthound", evolutions = { { to = "doomfang", level = 28 } },
    description = "A young native of Blasted Lands, shaped around Rift Bite.",
    baseStats = { maxHP = 114, attack = 27, defense = 20, speed = 35 },
    moves = { "spark_snap", "static_net", "volt_jolt", "rift_bite" },
    learnset = { { 1, "spark_snap" }, { 1, "static_net" }, { 6, "volt_jolt" }, { 12, "mana_siphon" }, { 22, "arcane_surge" }, { 34, "rift_bite" }, { 50, "tailwind" }, { 68, "tempest_call" } },
    passive = { name = "Rift Scent", description = "Accuracy rises 5%; special hits restore 1 MP.", profile = { accuracyBonus = 5, manaOnSpecialHit = 1 } },
})

RegisterCreature("doomfang", {
    name = "Doomfang", type = "fire", expansion = "easternkingdoms", zone = "Blasted Lands", portrait = "Portrait_Doomfang", evolutionOnly = true, evolvesFrom = "rifthound", evolutions = { { to = "riftstalker", level = 60 } },
    description = "An evolved guardian of Blasted Lands, shaped around Doomfire Rend.",
    baseStats = { maxHP = 148, attack = 42, defense = 30, speed = 48 },
    moves = { "ember_peck", "lava_lob", "smoke_veil", "doomfire_rend" },
    learnset = { { 1, "ember_peck" }, { 1, "lava_lob" }, { 6, "smoke_veil" }, { 12, "scorch_pounce" }, { 22, "ember_ward" }, { 34, "doomfire_rend" }, { 50, "ember_sip" }, { 68, "inferno_snap" } },
    passive = { name = "Doomfire Maw", description = "Physical damage rises 20%, and speed rises 10%.", profile = { physicalDamageBonus = 20, speedBonus = 10 } },
})

RegisterCreature("riftstalker", {
    name = "Riftstalker", type = "storm", expansion = "easternkingdoms", zone = "Blasted Lands", portrait = "Portrait_Riftstalker", evolutionOnly = true, evolvesFrom = "doomfang",
    description = "An evolved guardian of Blasted Lands, shaped around Netherstep Ambush.",
    baseStats = { maxHP = 164, attack = 46, defense = 40, speed = 52 },
    moves = { "spark_snap", "static_net", "volt_jolt", "netherstep_ambush" },
    learnset = { { 1, "spark_snap" }, { 1, "static_net" }, { 6, "volt_jolt" }, { 12, "mana_siphon" }, { 22, "arcane_surge" }, { 34, "netherstep_ambush" }, { 50, "tailwind" }, { 68, "tempest_call" } },
    passive = { name = "Netherstep", description = "Paralysis chances rise 10%, and special damage falls 15%.", profile = { paralysisChanceBonus = 10, specialReduction = 15 } },
})

RegisterCreature("flamebeetle", {
    name = "Flamebeetle", type = "fire", expansion = "easternkingdoms", zone = "Burning Steppes", portrait = "Portrait_Flamebeetle", evolutions = { { to = "cinderplate", level = 28 } },
    description = "A young native of Burning Steppes, shaped around Ember Carapace.",
    baseStats = { maxHP = 124, attack = 29, defense = 19, speed = 30 },
    moves = { "ember_peck", "lava_lob", "smoke_veil", "ember_carapace" },
    learnset = { { 1, "ember_peck" }, { 1, "lava_lob" }, { 6, "smoke_veil" }, { 12, "scorch_pounce" }, { 22, "ember_ward" }, { 34, "ember_carapace" }, { 50, "ember_sip" }, { 68, "inferno_snap" } },
    passive = { name = "Ember Shell", description = "Physical damage rises 8%, and Burn chances rise 5%.", profile = { physicalDamageBonus = 8, burnChanceBonus = 5 } },
})

RegisterCreature("cinderplate", {
    name = "Cinderplate", type = "earth", expansion = "easternkingdoms", zone = "Burning Steppes", portrait = "Portrait_Cinderplate", evolutionOnly = true, evolvesFrom = "flamebeetle", evolutions = { { to = "magmawing", level = 60 } },
    description = "An evolved guardian of Burning Steppes, shaped around Cinderwall.",
    baseStats = { maxHP = 158, attack = 44, defense = 29, speed = 43 },
    moves = { "pebble_bash", "mud_buck", "guard_curl", "cinderwall" },
    learnset = { { 1, "pebble_bash" }, { 1, "mud_buck" }, { 6, "guard_curl" }, { 12, "sand_blast" }, { 22, "stone_spikes" }, { 34, "cinderwall" }, { 50, "burrow_ambush" }, { 68, "quaking_charge" } },
    passive = { name = "Cinder Fortress", description = "Physical damage rises 15%, Stun chances rise 10%, and recoil falls 25%.", profile = { physicalDamageBonus = 15, stunChanceBonus = 10, recoilReduction = 25 } },
})

RegisterCreature("magmawing", {
    name = "Magmawing", type = "fire", expansion = "easternkingdoms", zone = "Burning Steppes", portrait = "Portrait_Magmawing", evolutionOnly = true, evolvesFrom = "cinderplate",
    description = "An evolved guardian of Burning Steppes, shaped around Blackrock Eruption.",
    baseStats = { maxHP = 174, attack = 48, defense = 39, speed = 47 },
    moves = { "ember_peck", "lava_lob", "smoke_veil", "blackrock_eruption" },
    learnset = { { 1, "ember_peck" }, { 1, "lava_lob" }, { 6, "smoke_veil" }, { 12, "scorch_pounce" }, { 22, "ember_ward" }, { 34, "blackrock_eruption" }, { 50, "ember_sip" }, { 68, "inferno_snap" } },
    passive = { name = "Blackrock Furnace", description = "Physical damage falls 15%; contact attackers risk Burn.", profile = { physicalReduction = 15, contactStatus = "burn", contactStatusChance = 20 } },
})

RegisterCreature("manorbat", {
    name = "Manorbat", type = "nature", expansion = "easternkingdoms", zone = "Deadwind Pass", portrait = "Portrait_Manorbat", evolutions = { { to = "cryptwing", level = 28 } },
    description = "A young native of Deadwind Pass, shaped around Tower Echolocation.",
    baseStats = { maxHP = 116, attack = 27, defense = 21, speed = 25 },
    moves = { "sap_sling", "toxic_needle", "spore_puff", "tower_echolocation" },
    learnset = { { 1, "sap_sling" }, { 1, "toxic_needle" }, { 6, "spore_puff" }, { 12, "spring_mend" }, { 22, "shed_skin" }, { 34, "tower_echolocation" }, { 50, "venom_bloom" }, { 68, "life_leech" } },
    passive = { name = "Echo Hearing", description = "Poison chances and healing rise 5%.", profile = { poisonChanceBonus = 5, healingBonus = 5 } },
})

RegisterCreature("cryptwing", {
    name = "Cryptwing", type = "nature", expansion = "easternkingdoms", zone = "Deadwind Pass", portrait = "Portrait_Cryptwing", evolutionOnly = true, evolvesFrom = "manorbat", evolutions = { { to = "leyvamp", level = 60 } },
    description = "An evolved guardian of Deadwind Pass, shaped around Crypt Drain.",
    baseStats = { maxHP = 150, attack = 42, defense = 31, speed = 38 },
    moves = { "sap_sling", "toxic_needle", "spore_puff", "crypt_drain" },
    learnset = { { 1, "sap_sling" }, { 1, "toxic_needle" }, { 6, "spore_puff" }, { 12, "spring_mend" }, { 22, "shed_skin" }, { 34, "crypt_drain" }, { 50, "venom_bloom" }, { 68, "life_leech" } },
    passive = { name = "Crypt Thirst", description = "Physical damage rises 15%, with another 20% against poisoned foes.", profile = { physicalDamageBonus = 15, conditionalStatus = "poison", conditionalDamageBonus = 20 } },
})

RegisterCreature("leyvamp", {
    name = "Leyvamp", type = "storm", expansion = "easternkingdoms", zone = "Deadwind Pass", portrait = "Portrait_Leyvamp", evolutionOnly = true, evolvesFrom = "cryptwing",
    description = "An evolved guardian of Deadwind Pass, shaped around Leyblood Burst.",
    baseStats = { maxHP = 166, attack = 46, defense = 41, speed = 42 },
    moves = { "spark_snap", "static_net", "volt_jolt", "leyblood_burst" },
    learnset = { { 1, "spark_snap" }, { 1, "static_net" }, { 6, "volt_jolt" }, { 12, "mana_siphon" }, { 22, "arcane_surge" }, { 34, "leyblood_burst" }, { 50, "tailwind" }, { 68, "tempest_call" } },
    passive = { name = "Leyblood", description = "Paralysis chances rise 10%, and special damage falls 15%.", profile = { paralysisChanceBonus = 10, specialReduction = 15 } },
})

RegisterCreature("snowcub", {
    name = "Snowcub", type = "water", expansion = "easternkingdoms", zone = "Dun Morogh", portrait = "Portrait_Snowcub", evolutions = { { to = "iceclaw", level = 28 } },
    description = "A young native of Dun Morogh, shaped around Snowbank Pounce.",
    baseStats = { maxHP = 122, attack = 24, defense = 25, speed = 21 },
    moves = { "foam_dart", "tide_slap", "ice_needle", "snowbank_pounce" },
    learnset = { { 1, "foam_dart" }, { 1, "tide_slap" }, { 6, "ice_needle" }, { 12, "spring_mend" }, { 22, "water_ward" }, { 34, "snowbank_pounce" }, { 50, "tidal_crash" }, { 68, "deep_current" } },
    passive = { name = "Snowdrift Fur", description = "Ailment resistance rises 8%, and healing rises 5%.", profile = { statusResistance = 8, healingBonus = 5 } },
})

RegisterCreature("iceclaw", {
    name = "Iceclaw", type = "water", expansion = "easternkingdoms", zone = "Dun Morogh", portrait = "Portrait_Iceclaw", evolutionOnly = true, evolvesFrom = "snowcub", evolutions = { { to = "brewmaul", level = 60 } },
    description = "An evolved guardian of Dun Morogh, shaped around Iceclaw Maul.",
    baseStats = { maxHP = 156, attack = 39, defense = 35, speed = 34 },
    moves = { "foam_dart", "tide_slap", "ice_needle", "iceclaw_maul" },
    learnset = { { 1, "foam_dart" }, { 1, "tide_slap" }, { 6, "ice_needle" }, { 12, "spring_mend" }, { 22, "water_ward" }, { 34, "iceclaw_maul" }, { 50, "tidal_crash" }, { 68, "deep_current" } },
    passive = { name = "Icebound Claw", description = "Water damage rises 20%, and drains restore 15 points more.", profile = { bonusElement = "water", elementDamageBonus = 20, drainBonus = 15 } },
})

RegisterCreature("brewmaul", {
    name = "Brewmaul", type = "earth", expansion = "easternkingdoms", zone = "Dun Morogh", portrait = "Portrait_Brewmaul", evolutionOnly = true, evolvesFrom = "iceclaw",
    description = "An evolved guardian of Dun Morogh, shaped around Kegbreaker Rush.",
    baseStats = { maxHP = 172, attack = 43, defense = 45, speed = 38 },
    moves = { "pebble_bash", "mud_buck", "guard_curl", "kegbreaker_rush" },
    learnset = { { 1, "pebble_bash" }, { 1, "mud_buck" }, { 6, "guard_curl" }, { 12, "sand_blast" }, { 22, "stone_spikes" }, { 34, "kegbreaker_rush" }, { 50, "burrow_ambush" }, { 68, "quaking_charge" } },
    passive = { name = "Brewer's Courage", description = "Defense rises 20%; shields reduce damage by 42%.", profile = { defenseBonus = 20, shieldReduction = 42 } },
})

RegisterCreature("nightspider", {
    name = "Nightspider", type = "nature", expansion = "easternkingdoms", zone = "Duskwood", portrait = "Portrait_Nightspider", evolutions = { { to = "widowshade", level = 28 } },
    description = "A young native of Duskwood, shaped around Nightweb Snare.",
    baseStats = { maxHP = 120, attack = 26, defense = 23, speed = 27 },
    moves = { "sap_sling", "toxic_needle", "spore_puff", "nightweb_snare" },
    learnset = { { 1, "sap_sling" }, { 1, "toxic_needle" }, { 6, "spore_puff" }, { 12, "spring_mend" }, { 22, "shed_skin" }, { 34, "nightweb_snare" }, { 50, "venom_bloom" }, { 68, "life_leech" } },
    passive = { name = "Nightweb", description = "Poison chances and healing rise 5%.", profile = { poisonChanceBonus = 5, healingBonus = 5 } },
})

RegisterCreature("widowshade", {
    name = "Widowshade", type = "nature", expansion = "easternkingdoms", zone = "Duskwood", portrait = "Portrait_Widowshade", evolutionOnly = true, evolvesFrom = "nightspider", evolutions = { { to = "graveweb", level = 60 } },
    description = "An evolved guardian of Duskwood, shaped around Widowshade Venom.",
    baseStats = { maxHP = 154, attack = 41, defense = 33, speed = 40 },
    moves = { "sap_sling", "toxic_needle", "spore_puff", "widowshade_venom" },
    learnset = { { 1, "sap_sling" }, { 1, "toxic_needle" }, { 6, "spore_puff" }, { 12, "spring_mend" }, { 22, "shed_skin" }, { 34, "widowshade_venom" }, { 50, "venom_bloom" }, { 68, "life_leech" } },
    passive = { name = "Widow's Patience", description = "Physical damage rises 15%, with another 20% against poisoned foes.", profile = { physicalDamageBonus = 15, conditionalStatus = "poison", conditionalDamageBonus = 20 } },
})

RegisterCreature("graveweb", {
    name = "Graveweb", type = "earth", expansion = "easternkingdoms", zone = "Duskwood", portrait = "Portrait_Graveweb", evolutionOnly = true, evolvesFrom = "widowshade",
    description = "An evolved guardian of Duskwood, shaped around Grave Silk.",
    baseStats = { maxHP = 170, attack = 45, defense = 43, speed = 44 },
    moves = { "pebble_bash", "mud_buck", "guard_curl", "grave_silk" },
    learnset = { { 1, "pebble_bash" }, { 1, "mud_buck" }, { 6, "guard_curl" }, { 12, "sand_blast" }, { 22, "stone_spikes" }, { 34, "grave_silk" }, { 50, "burrow_ambush" }, { 68, "quaking_charge" } },
    passive = { name = "Grave Silk", description = "Defense rises 20%; shields reduce damage by 42%.", profile = { defenseBonus = 20, shieldReduction = 42 } },
})

RegisterCreature("plaguehound", {
    name = "Plaguehound", type = "nature", expansion = "easternkingdoms", zone = "Eastern Plaguelands", portrait = "Portrait_Plaguehound", evolutions = { { to = "rotfang", level = 28 } },
    description = "A young native of Eastern Plaguelands, shaped around Plague Trail.",
    baseStats = { maxHP = 122, attack = 27, defense = 20, speed = 28 },
    moves = { "sap_sling", "toxic_needle", "spore_puff", "plague_trail" },
    learnset = { { 1, "sap_sling" }, { 1, "toxic_needle" }, { 6, "spore_puff" }, { 12, "spring_mend" }, { 22, "shed_skin" }, { 34, "plague_trail" }, { 50, "venom_bloom" }, { 68, "life_leech" } },
    passive = { name = "Plague Trail", description = "Poison chances and healing rise 5%.", profile = { poisonChanceBonus = 5, healingBonus = 5 } },
})

RegisterCreature("rotfang", {
    name = "Rotfang", type = "nature", expansion = "easternkingdoms", zone = "Eastern Plaguelands", portrait = "Portrait_Rotfang", evolutionOnly = true, evolvesFrom = "plaguehound", evolutions = { { to = "argentmastiff", level = 60 } },
    description = "An evolved guardian of Eastern Plaguelands, shaped around Rotfang Fever.",
    baseStats = { maxHP = 156, attack = 42, defense = 30, speed = 41 },
    moves = { "sap_sling", "toxic_needle", "spore_puff", "rotfang_fever" },
    learnset = { { 1, "sap_sling" }, { 1, "toxic_needle" }, { 6, "spore_puff" }, { 12, "spring_mend" }, { 22, "shed_skin" }, { 34, "rotfang_fever" }, { 50, "venom_bloom" }, { 68, "life_leech" } },
    passive = { name = "Rotbane", description = "Physical damage rises 15%, with another 20% against poisoned foes.", profile = { physicalDamageBonus = 15, conditionalStatus = "poison", conditionalDamageBonus = 20 } },
})

RegisterCreature("argentmastiff", {
    name = "Argentmastiff", type = "storm", expansion = "easternkingdoms", zone = "Eastern Plaguelands", portrait = "Portrait_Argentmastiff", evolutionOnly = true, evolvesFrom = "rotfang",
    description = "An evolved guardian of Eastern Plaguelands, shaped around Argent Rally.",
    baseStats = { maxHP = 172, attack = 46, defense = 40, speed = 45 },
    moves = { "spark_snap", "static_net", "volt_jolt", "argent_rally" },
    learnset = { { 1, "spark_snap" }, { 1, "static_net" }, { 6, "volt_jolt" }, { 12, "mana_siphon" }, { 22, "arcane_surge" }, { 34, "argent_rally" }, { 50, "tailwind" }, { 68, "tempest_call" } },
    passive = { name = "Argent Resolve", description = "Paralysis chances rise 10%, and special damage falls 15%.", profile = { paralysisChanceBonus = 10, specialReduction = 15 } },
})

RegisterCreature("fawn", {
    name = "Fawn", type = "nature", expansion = "easternkingdoms", zone = "Elwynn Forest", portrait = "Portrait_Fawn", evolutions = { { to = "oakheart", level = 28 } },
    description = "A young native of Elwynn Forest, shaped around Meadow Leap.",
    baseStats = { maxHP = 124, attack = 25, defense = 21, speed = 29 },
    moves = { "sap_sling", "toxic_needle", "spore_puff", "meadow_leap" },
    learnset = { { 1, "sap_sling" }, { 1, "toxic_needle" }, { 6, "spore_puff" }, { 12, "spring_mend" }, { 22, "shed_skin" }, { 34, "meadow_leap" }, { 50, "venom_bloom" }, { 68, "life_leech" } },
    passive = { name = "Forest Grace", description = "Poison chances and healing rise 5%.", profile = { poisonChanceBonus = 5, healingBonus = 5 } },
})

RegisterCreature("oakheart", {
    name = "Oakheart", type = "nature", expansion = "easternkingdoms", zone = "Elwynn Forest", portrait = "Portrait_Oakheart", evolutionOnly = true, evolvesFrom = "fawn", evolutions = { { to = "lionguard", level = 60 } },
    description = "An evolved guardian of Elwynn Forest, shaped around Oakheart Mend.",
    baseStats = { maxHP = 158, attack = 40, defense = 31, speed = 42 },
    moves = { "sap_sling", "toxic_needle", "spore_puff", "oakheart_mend" },
    learnset = { { 1, "sap_sling" }, { 1, "toxic_needle" }, { 6, "spore_puff" }, { 12, "spring_mend" }, { 22, "shed_skin" }, { 34, "oakheart_mend" }, { 50, "venom_bloom" }, { 68, "life_leech" } },
    passive = { name = "Ancient Oak", description = "Physical damage rises 15%, with another 20% against poisoned foes.", profile = { physicalDamageBonus = 15, conditionalStatus = "poison", conditionalDamageBonus = 20 } },
})

RegisterCreature("lionguard", {
    name = "Lionguard", type = "earth", expansion = "easternkingdoms", zone = "Elwynn Forest", portrait = "Portrait_Lionguard", evolutionOnly = true, evolvesFrom = "oakheart",
    description = "An evolved guardian of Elwynn Forest, shaped around Lionguard Stand.",
    baseStats = { maxHP = 174, attack = 44, defense = 41, speed = 46 },
    moves = { "pebble_bash", "mud_buck", "guard_curl", "lionguard_stand" },
    learnset = { { 1, "pebble_bash" }, { 1, "mud_buck" }, { 6, "guard_curl" }, { 12, "sand_blast" }, { 22, "stone_spikes" }, { 34, "lionguard_stand" }, { 50, "burrow_ambush" }, { 68, "quaking_charge" } },
    passive = { name = "Lion's Duty", description = "Defense rises 20%; shields reduce damage by 42%.", profile = { defenseBonus = 20, shieldReduction = 42 } },
})

RegisterCreature("lynxcub", {
    name = "Lynxcub", type = "fire", expansion = "easternkingdoms", zone = "Eversong Woods", portrait = "Portrait_Lynxcub", evolutions = { { to = "sunprowler", level = 28 } },
    description = "A young native of Eversong Woods, shaped around Golden Pounce.",
    baseStats = { maxHP = 116, attack = 29, defense = 21, speed = 26 },
    moves = { "ember_peck", "lava_lob", "smoke_veil", "golden_pounce" },
    learnset = { { 1, "ember_peck" }, { 1, "lava_lob" }, { 6, "smoke_veil" }, { 12, "scorch_pounce" }, { 22, "ember_ward" }, { 34, "golden_pounce" }, { 50, "ember_sip" }, { 68, "inferno_snap" } },
    passive = { name = "Golden Pelt", description = "Physical damage rises 8%, and Burn chances rise 5%.", profile = { physicalDamageBonus = 8, burnChanceBonus = 5 } },
})

RegisterCreature("sunprowler", {
    name = "Sunprowler", type = "fire", expansion = "easternkingdoms", zone = "Eversong Woods", portrait = "Portrait_Sunprowler", evolutionOnly = true, evolvesFrom = "lynxcub", evolutions = { { to = "arcanelinx", level = 60 } },
    description = "An evolved guardian of Eversong Woods, shaped around Sunstrider Flare.",
    baseStats = { maxHP = 150, attack = 44, defense = 31, speed = 39 },
    moves = { "ember_peck", "lava_lob", "smoke_veil", "sunstrider_flare" },
    learnset = { { 1, "ember_peck" }, { 1, "lava_lob" }, { 6, "smoke_veil" }, { 12, "scorch_pounce" }, { 22, "ember_ward" }, { 34, "sunstrider_flare" }, { 50, "ember_sip" }, { 68, "inferno_snap" } },
    passive = { name = "Sunstrider Hunt", description = "Physical damage rises 20%, and speed rises 10%.", profile = { physicalDamageBonus = 20, speedBonus = 10 } },
})

RegisterCreature("arcanelinx", {
    name = "Arcanelinx", type = "storm", expansion = "easternkingdoms", zone = "Eversong Woods", portrait = "Portrait_Arcanelinx", evolutionOnly = true, evolvesFrom = "sunprowler",
    description = "An evolved guardian of Eversong Woods, shaped around Arcane Whisker.",
    baseStats = { maxHP = 166, attack = 48, defense = 41, speed = 43 },
    moves = { "spark_snap", "static_net", "volt_jolt", "arcane_whisker" },
    learnset = { { 1, "spark_snap" }, { 1, "static_net" }, { 6, "volt_jolt" }, { 12, "mana_siphon" }, { 22, "arcane_surge" }, { 34, "arcane_whisker" }, { 50, "tailwind" }, { 68, "tempest_call" } },
    passive = { name = "Arcane Whiskers", description = "Paralysis chances rise 10%, and special damage falls 15%.", profile = { paralysisChanceBonus = 10, specialReduction = 15 } },
})

RegisterCreature("ghostclaw", {
    name = "Ghostclaw", type = "water", expansion = "easternkingdoms", zone = "Ghostlands", portrait = "Portrait_Ghostclaw", evolutions = { { to = "bansheefang", level = 28 } },
    description = "A young native of Ghostlands, shaped around Restless Claw.",
    baseStats = { maxHP = 122, attack = 26, defense = 26, speed = 21 },
    moves = { "foam_dart", "tide_slap", "ice_needle", "restless_claw" },
    learnset = { { 1, "foam_dart" }, { 1, "tide_slap" }, { 6, "ice_needle" }, { 12, "spring_mend" }, { 22, "water_ward" }, { 34, "restless_claw" }, { 50, "tidal_crash" }, { 68, "deep_current" } },
    passive = { name = "Restless Prowl", description = "Ailment resistance rises 8%, and healing rises 5%.", profile = { statusResistance = 8, healingBonus = 5 } },
})

RegisterCreature("bansheefang", {
    name = "Bansheefang", type = "nature", expansion = "easternkingdoms", zone = "Ghostlands", portrait = "Portrait_Bansheefang", evolutionOnly = true, evolvesFrom = "ghostclaw", evolutions = { { to = "tranquilspirit", level = 60 } },
    description = "An evolved guardian of Ghostlands, shaped around Banshee Wail.",
    baseStats = { maxHP = 156, attack = 41, defense = 36, speed = 34 },
    moves = { "sap_sling", "toxic_needle", "spore_puff", "banshee_wail" },
    learnset = { { 1, "sap_sling" }, { 1, "toxic_needle" }, { 6, "spore_puff" }, { 12, "spring_mend" }, { 22, "shed_skin" }, { 34, "banshee_wail" }, { 50, "venom_bloom" }, { 68, "life_leech" } },
    passive = { name = "Banshee Hunger", description = "Physical damage rises 15%, with another 20% against poisoned foes.", profile = { physicalDamageBonus = 15, conditionalStatus = "poison", conditionalDamageBonus = 20 } },
})

RegisterCreature("tranquilspirit", {
    name = "Tranquilspirit", type = "storm", expansion = "easternkingdoms", zone = "Ghostlands", portrait = "Portrait_Tranquilspirit", evolutionOnly = true, evolvesFrom = "bansheefang",
    description = "An evolved guardian of Ghostlands, shaped around Tranquil Dawn.",
    baseStats = { maxHP = 172, attack = 45, defense = 46, speed = 38 },
    moves = { "spark_snap", "static_net", "volt_jolt", "tranquil_dawn" },
    learnset = { { 1, "spark_snap" }, { 1, "static_net" }, { 6, "volt_jolt" }, { 12, "mana_siphon" }, { 22, "arcane_surge" }, { 34, "tranquil_dawn" }, { 50, "tailwind" }, { 68, "tempest_call" } },
    passive = { name = "Tranquil Dawn", description = "Paralysis chances rise 10%, and special damage falls 15%.", profile = { paralysisChanceBonus = 10, specialReduction = 15 } },
})

RegisterCreature("farmfox", {
    name = "Farmfox", type = "nature", expansion = "easternkingdoms", zone = "Hillsbrad Foothills", portrait = "Portrait_Farmfox", evolutions = { { to = "harvesttail", level = 28 } },
    description = "A young native of Hillsbrad Foothills, shaped around Furrow Dash.",
    baseStats = { maxHP = 120, attack = 25, defense = 20, speed = 27 },
    moves = { "sap_sling", "toxic_needle", "spore_puff", "furrow_dash" },
    learnset = { { 1, "sap_sling" }, { 1, "toxic_needle" }, { 6, "spore_puff" }, { 12, "spring_mend" }, { 22, "shed_skin" }, { 34, "furrow_dash" }, { 50, "venom_bloom" }, { 68, "life_leech" } },
    passive = { name = "Fieldcraft", description = "Poison chances and healing rise 5%.", profile = { poisonChanceBonus = 5, healingBonus = 5 } },
})

RegisterCreature("harvesttail", {
    name = "Harvesttail", type = "nature", expansion = "easternkingdoms", zone = "Hillsbrad Foothills", portrait = "Portrait_Harvesttail", evolutionOnly = true, evolvesFrom = "farmfox", evolutions = { { to = "stormpelt", level = 60 } },
    description = "An evolved guardian of Hillsbrad Foothills, shaped around Harvest Pursuit.",
    baseStats = { maxHP = 154, attack = 40, defense = 30, speed = 40 },
    moves = { "sap_sling", "toxic_needle", "spore_puff", "harvest_pursuit" },
    learnset = { { 1, "sap_sling" }, { 1, "toxic_needle" }, { 6, "spore_puff" }, { 12, "spring_mend" }, { 22, "shed_skin" }, { 34, "harvest_pursuit" }, { 50, "venom_bloom" }, { 68, "life_leech" } },
    passive = { name = "Harvest Sprint", description = "Physical damage rises 15%, with another 20% against poisoned foes.", profile = { physicalDamageBonus = 15, conditionalStatus = "poison", conditionalDamageBonus = 20 } },
})

RegisterCreature("stormpelt", {
    name = "Stormpelt", type = "storm", expansion = "easternkingdoms", zone = "Hillsbrad Foothills", portrait = "Portrait_Stormpelt", evolutionOnly = true, evolvesFrom = "harvesttail",
    description = "An evolved guardian of Hillsbrad Foothills, shaped around Foothill Thunder.",
    baseStats = { maxHP = 170, attack = 44, defense = 40, speed = 44 },
    moves = { "spark_snap", "static_net", "volt_jolt", "foothill_thunder" },
    learnset = { { 1, "spark_snap" }, { 1, "static_net" }, { 6, "volt_jolt" }, { 12, "mana_siphon" }, { 22, "arcane_surge" }, { 34, "foothill_thunder" }, { 50, "tailwind" }, { 68, "tempest_call" } },
    passive = { name = "Foothill Thunder", description = "Paralysis chances rise 10%, and special damage falls 15%.", profile = { paralysisChanceBonus = 10, specialReduction = 15 } },
})

RegisterCreature("sunmote", {
    name = "Sunmote", type = "storm", expansion = "easternkingdoms", zone = "Isle of Quel'Danas", portrait = "Portrait_Sunmote", evolutions = { { to = "dawnspark", level = 28 } },
    description = "A young native of Isle of Quel'Danas, shaped around Sunwell Spark.",
    baseStats = { maxHP = 114, attack = 28, defense = 18, speed = 35 },
    moves = { "spark_snap", "static_net", "volt_jolt", "sunwell_spark" },
    learnset = { { 1, "spark_snap" }, { 1, "static_net" }, { 6, "volt_jolt" }, { 12, "mana_siphon" }, { 22, "arcane_surge" }, { 34, "sunwell_spark" }, { 50, "tailwind" }, { 68, "tempest_call" } },
    passive = { name = "Sunwell Spark", description = "Accuracy rises 5%; special hits restore 1 MP.", profile = { accuracyBonus = 5, manaOnSpecialHit = 1 } },
})

RegisterCreature("dawnspark", {
    name = "Dawnspark", type = "fire", expansion = "easternkingdoms", zone = "Isle of Quel'Danas", portrait = "Portrait_Dawnspark", evolutionOnly = true, evolvesFrom = "sunmote", evolutions = { { to = "sunwellseraph", level = 60 } },
    description = "An evolved guardian of Isle of Quel'Danas, shaped around Dawnfire Nova.",
    baseStats = { maxHP = 148, attack = 43, defense = 28, speed = 48 },
    moves = { "ember_peck", "lava_lob", "smoke_veil", "dawnfire_nova" },
    learnset = { { 1, "ember_peck" }, { 1, "lava_lob" }, { 6, "smoke_veil" }, { 12, "scorch_pounce" }, { 22, "ember_ward" }, { 34, "dawnfire_nova" }, { 50, "ember_sip" }, { 68, "inferno_snap" } },
    passive = { name = "Dawnfire", description = "Physical damage rises 20%, and speed rises 10%.", profile = { physicalDamageBonus = 20, speedBonus = 10 } },
})

RegisterCreature("sunwellseraph", {
    name = "Sunwellseraph", type = "storm", expansion = "easternkingdoms", zone = "Isle of Quel'Danas", portrait = "Portrait_Sunwellseraph", evolutionOnly = true, evolvesFrom = "dawnspark",
    description = "An evolved guardian of Isle of Quel'Danas, shaped around Plateau Radiance.",
    baseStats = { maxHP = 164, attack = 47, defense = 38, speed = 52 },
    moves = { "spark_snap", "static_net", "volt_jolt", "plateau_radiance" },
    learnset = { { 1, "spark_snap" }, { 1, "static_net" }, { 6, "volt_jolt" }, { 12, "mana_siphon" }, { 22, "arcane_surge" }, { 34, "plateau_radiance" }, { 50, "tailwind" }, { 68, "tempest_call" } },
    passive = { name = "Plateau Radiance", description = "Paralysis chances rise 10%, and special damage falls 15%.", profile = { paralysisChanceBonus = 10, specialReduction = 15 } },
})

RegisterCreature("lochling", {
    name = "Lochling", type = "water", expansion = "easternkingdoms", zone = "Loch Modan", portrait = "Portrait_Lochling", evolutions = { { to = "lochjaw", level = 28 } },
    description = "A young native of Loch Modan, shaped around Loch Snap.",
    baseStats = { maxHP = 128, attack = 26, defense = 25, speed = 24 },
    moves = { "foam_dart", "tide_slap", "ice_needle", "loch_snap" },
    learnset = { { 1, "foam_dart" }, { 1, "tide_slap" }, { 6, "ice_needle" }, { 12, "spring_mend" }, { 22, "water_ward" }, { 34, "loch_snap" }, { 50, "tidal_crash" }, { 68, "deep_current" } },
    passive = { name = "Lakeside Scales", description = "Ailment resistance rises 8%, and healing rises 5%.", profile = { statusResistance = 8, healingBonus = 5 } },
})

RegisterCreature("lochjaw", {
    name = "Lochjaw", type = "water", expansion = "easternkingdoms", zone = "Loch Modan", portrait = "Portrait_Lochjaw", evolutionOnly = true, evolvesFrom = "lochling", evolutions = { { to = "damwarden", level = 60 } },
    description = "An evolved guardian of Loch Modan, shaped around Deepwater Crush.",
    baseStats = { maxHP = 162, attack = 41, defense = 35, speed = 37 },
    moves = { "foam_dart", "tide_slap", "ice_needle", "deepwater_crush" },
    learnset = { { 1, "foam_dart" }, { 1, "tide_slap" }, { 6, "ice_needle" }, { 12, "spring_mend" }, { 22, "water_ward" }, { 34, "deepwater_crush" }, { 50, "tidal_crash" }, { 68, "deep_current" } },
    passive = { name = "Deepwater Jaw", description = "Water damage rises 20%, and drains restore 15 points more.", profile = { bonusElement = "water", elementDamageBonus = 20, drainBonus = 15 } },
})

RegisterCreature("damwarden", {
    name = "Damwarden", type = "earth", expansion = "easternkingdoms", zone = "Loch Modan", portrait = "Portrait_Damwarden", evolutionOnly = true, evolvesFrom = "lochjaw",
    description = "An evolved guardian of Loch Modan, shaped around Damstone Guard.",
    baseStats = { maxHP = 178, attack = 45, defense = 45, speed = 41 },
    moves = { "pebble_bash", "mud_buck", "guard_curl", "damstone_guard" },
    learnset = { { 1, "pebble_bash" }, { 1, "mud_buck" }, { 6, "guard_curl" }, { 12, "sand_blast" }, { 22, "stone_spikes" }, { 34, "damstone_guard" }, { 50, "burrow_ambush" }, { 68, "quaking_charge" } },
    passive = { name = "Damstone Plate", description = "Defense rises 20%; shields reduce damage by 42%.", profile = { defenseBonus = 20, shieldReduction = 42 } },
})

RegisterCreature("emberwhelp", {
    name = "Emberwhelp", type = "fire", expansion = "easternkingdoms", zone = "Redridge Mountains", portrait = "Portrait_Emberwhelp", evolutions = { { to = "embercrest", level = 28 } },
    description = "A young native of Redridge Mountains, shaped around Kindled Peck.",
    baseStats = { maxHP = 116, attack = 28, defense = 22, speed = 26 },
    moves = { "ember_peck", "lava_lob", "smoke_veil", "kindled_peck" },
    learnset = { { 1, "ember_peck" }, { 1, "lava_lob" }, { 6, "smoke_veil" }, { 12, "scorch_pounce" }, { 22, "ember_ward" }, { 34, "kindled_peck" }, { 50, "ember_sip" }, { 68, "inferno_snap" } },
    passive = { name = "Kindled Crest", description = "Physical damage rises 8%, and Burn chances rise 5%.", profile = { physicalDamageBonus = 8, burnChanceBonus = 5 } },
})

RegisterCreature("embercrest", {
    name = "Embercrest", type = "fire", expansion = "easternkingdoms", zone = "Redridge Mountains", portrait = "Portrait_Embercrest", evolutionOnly = true, evolvesFrom = "emberwhelp", evolutions = { { to = "canyonwing", level = 60 } },
    description = "An evolved guardian of Redridge Mountains, shaped around Lakeshire Blaze.",
    baseStats = { maxHP = 150, attack = 43, defense = 32, speed = 39 },
    moves = { "ember_peck", "lava_lob", "smoke_veil", "lakeshire_blaze" },
    learnset = { { 1, "ember_peck" }, { 1, "lava_lob" }, { 6, "smoke_veil" }, { 12, "scorch_pounce" }, { 22, "ember_ward" }, { 34, "lakeshire_blaze" }, { 50, "ember_sip" }, { 68, "inferno_snap" } },
    passive = { name = "Lakeshire Flame", description = "Physical damage rises 20%, and speed rises 10%.", profile = { physicalDamageBonus = 20, speedBonus = 10 } },
})

RegisterCreature("canyonwing", {
    name = "Canyonwing", type = "storm", expansion = "easternkingdoms", zone = "Redridge Mountains", portrait = "Portrait_Canyonwing", evolutionOnly = true, evolvesFrom = "embercrest",
    description = "An evolved guardian of Redridge Mountains, shaped around Canyon Draft.",
    baseStats = { maxHP = 166, attack = 47, defense = 42, speed = 43 },
    moves = { "spark_snap", "static_net", "volt_jolt", "canyon_draft" },
    learnset = { { 1, "spark_snap" }, { 1, "static_net" }, { 6, "volt_jolt" }, { 12, "mana_siphon" }, { 22, "arcane_surge" }, { 34, "canyon_draft" }, { 50, "tailwind" }, { 68, "tempest_call" } },
    passive = { name = "Canyon Draft", description = "Paralysis chances rise 10%, and special damage falls 15%.", profile = { paralysisChanceBonus = 10, specialReduction = 15 } },
})

RegisterCreature("slagling", {
    name = "Slagling", type = "fire", expansion = "easternkingdoms", zone = "Searing Gorge", portrait = "Portrait_Slagling", evolutions = { { to = "furnacecore", level = 28 } },
    description = "A young native of Searing Gorge, shaped around Slag Spit.",
    baseStats = { maxHP = 118, attack = 29, defense = 19, speed = 27 },
    moves = { "ember_peck", "lava_lob", "smoke_veil", "slag_spit" },
    learnset = { { 1, "ember_peck" }, { 1, "lava_lob" }, { 6, "smoke_veil" }, { 12, "scorch_pounce" }, { 22, "ember_ward" }, { 34, "slag_spit" }, { 50, "ember_sip" }, { 68, "inferno_snap" } },
    passive = { name = "Slag Coat", description = "Physical damage rises 8%, and Burn chances rise 5%.", profile = { physicalDamageBonus = 8, burnChanceBonus = 5 } },
})

RegisterCreature("furnacecore", {
    name = "Furnacecore", type = "earth", expansion = "easternkingdoms", zone = "Searing Gorge", portrait = "Portrait_Furnacecore", evolutionOnly = true, evolvesFrom = "slagling", evolutions = { { to = "darkironbeast", level = 60 } },
    description = "An evolved guardian of Searing Gorge, shaped around Furnace Crush.",
    baseStats = { maxHP = 152, attack = 44, defense = 29, speed = 40 },
    moves = { "pebble_bash", "mud_buck", "guard_curl", "furnace_crush" },
    learnset = { { 1, "pebble_bash" }, { 1, "mud_buck" }, { 6, "guard_curl" }, { 12, "sand_blast" }, { 22, "stone_spikes" }, { 34, "furnace_crush" }, { 50, "burrow_ambush" }, { 68, "quaking_charge" } },
    passive = { name = "Furnace Frame", description = "Physical damage rises 15%, Stun chances rise 10%, and recoil falls 25%.", profile = { physicalDamageBonus = 15, stunChanceBonus = 10, recoilReduction = 25 } },
})

RegisterCreature("darkironbeast", {
    name = "Darkironbeast", type = "fire", expansion = "easternkingdoms", zone = "Searing Gorge", portrait = "Portrait_Darkironbeast", evolutionOnly = true, evolvesFrom = "furnacecore",
    description = "An evolved guardian of Searing Gorge, shaped around Dark Iron Heat.",
    baseStats = { maxHP = 168, attack = 48, defense = 39, speed = 44 },
    moves = { "ember_peck", "lava_lob", "smoke_veil", "dark_iron_heat" },
    learnset = { { 1, "ember_peck" }, { 1, "lava_lob" }, { 6, "smoke_veil" }, { 12, "scorch_pounce" }, { 22, "ember_ward" }, { 34, "dark_iron_heat" }, { 50, "ember_sip" }, { 68, "inferno_snap" } },
    passive = { name = "Dark Iron Heat", description = "Physical damage falls 15%; contact attackers risk Burn.", profile = { physicalReduction = 15, contactStatus = "burn", contactStatusChance = 20 } },
})

RegisterCreature("moonbat", {
    name = "Moonbat", type = "nature", expansion = "easternkingdoms", zone = "Silverpine Forest", portrait = "Portrait_Moonbat", evolutions = { { to = "shadowwing", level = 28 } },
    description = "A young native of Silverpine Forest, shaped around Moonsonar.",
    baseStats = { maxHP = 120, attack = 27, defense = 21, speed = 27 },
    moves = { "sap_sling", "toxic_needle", "spore_puff", "moonsonar" },
    learnset = { { 1, "sap_sling" }, { 1, "toxic_needle" }, { 6, "spore_puff" }, { 12, "spring_mend" }, { 22, "shed_skin" }, { 34, "moonsonar" }, { 50, "venom_bloom" }, { 68, "life_leech" } },
    passive = { name = "Moonlit Sonar", description = "Poison chances and healing rise 5%.", profile = { poisonChanceBonus = 5, healingBonus = 5 } },
})

RegisterCreature("shadowwing", {
    name = "Shadowwing", type = "nature", expansion = "easternkingdoms", zone = "Silverpine Forest", portrait = "Portrait_Shadowwing", evolutionOnly = true, evolvesFrom = "moonbat", evolutions = { { to = "plagueech", level = 60 } },
    description = "An evolved guardian of Silverpine Forest, shaped around Shadowflight.",
    baseStats = { maxHP = 154, attack = 42, defense = 31, speed = 40 },
    moves = { "sap_sling", "toxic_needle", "spore_puff", "shadowflight" },
    learnset = { { 1, "sap_sling" }, { 1, "toxic_needle" }, { 6, "spore_puff" }, { 12, "spring_mend" }, { 22, "shed_skin" }, { 34, "shadowflight" }, { 50, "venom_bloom" }, { 68, "life_leech" } },
    passive = { name = "Shadowflight", description = "Physical damage rises 15%, with another 20% against poisoned foes.", profile = { physicalDamageBonus = 15, conditionalStatus = "poison", conditionalDamageBonus = 20 } },
})

RegisterCreature("plagueech", {
    name = "Plagueech", type = "water", expansion = "easternkingdoms", zone = "Silverpine Forest", portrait = "Portrait_Plagueech", evolutionOnly = true, evolvesFrom = "shadowwing",
    description = "An evolved guardian of Silverpine Forest, shaped around Plague Siphon.",
    baseStats = { maxHP = 170, attack = 46, defense = 41, speed = 44 },
    moves = { "foam_dart", "tide_slap", "ice_needle", "plague_siphon" },
    learnset = { { 1, "foam_dart" }, { 1, "tide_slap" }, { 6, "ice_needle" }, { 12, "spring_mend" }, { 22, "water_ward" }, { 34, "plague_siphon" }, { 50, "tidal_crash" }, { 68, "deep_current" } },
    passive = { name = "Plague Thirst", description = "Defense rises 15%, and Freeze cannot land.", profile = { defenseBonus = 15, immunity = "freeze" } },
})

RegisterCreature("panthercub", {
    name = "Panthercub", type = "nature", expansion = "easternkingdoms", zone = "Stranglethorn Vale", portrait = "Portrait_Panthercub", evolutions = { { to = "bloodstalker", level = 28 } },
    description = "A young native of Stranglethorn Vale, shaped around Jungle Pounce.",
    baseStats = { maxHP = 122, attack = 25, defense = 22, speed = 28 },
    moves = { "sap_sling", "toxic_needle", "spore_puff", "jungle_pounce" },
    learnset = { { 1, "sap_sling" }, { 1, "toxic_needle" }, { 6, "spore_puff" }, { 12, "spring_mend" }, { 22, "shed_skin" }, { 34, "jungle_pounce" }, { 50, "venom_bloom" }, { 68, "life_leech" } },
    passive = { name = "Jungle Prowl", description = "Poison chances and healing rise 5%.", profile = { poisonChanceBonus = 5, healingBonus = 5 } },
})

RegisterCreature("bloodstalker", {
    name = "Bloodstalker", type = "nature", expansion = "easternkingdoms", zone = "Stranglethorn Vale", portrait = "Portrait_Bloodstalker", evolutionOnly = true, evolvesFrom = "panthercub", evolutions = { { to = "jungleking", level = 60 } },
    description = "An evolved guardian of Stranglethorn Vale, shaped around Blood Hunt.",
    baseStats = { maxHP = 156, attack = 40, defense = 32, speed = 41 },
    moves = { "sap_sling", "toxic_needle", "spore_puff", "blood_hunt" },
    learnset = { { 1, "sap_sling" }, { 1, "toxic_needle" }, { 6, "spore_puff" }, { 12, "spring_mend" }, { 22, "shed_skin" }, { 34, "blood_hunt" }, { 50, "venom_bloom" }, { 68, "life_leech" } },
    passive = { name = "Blood Hunt", description = "Physical damage rises 15%, with another 20% against poisoned foes.", profile = { physicalDamageBonus = 15, conditionalStatus = "poison", conditionalDamageBonus = 20 } },
})

RegisterCreature("jungleking", {
    name = "Jungleking", type = "earth", expansion = "easternkingdoms", zone = "Stranglethorn Vale", portrait = "Portrait_Jungleking", evolutionOnly = true, evolvesFrom = "bloodstalker",
    description = "An evolved guardian of Stranglethorn Vale, shaped around Gurubashi Roar.",
    baseStats = { maxHP = 172, attack = 44, defense = 42, speed = 45 },
    moves = { "pebble_bash", "mud_buck", "guard_curl", "gurubashi_roar" },
    learnset = { { 1, "pebble_bash" }, { 1, "mud_buck" }, { 6, "guard_curl" }, { 12, "sand_blast" }, { 22, "stone_spikes" }, { 34, "gurubashi_roar" }, { 50, "burrow_ambush" }, { 68, "quaking_charge" } },
    passive = { name = "Gurubashi Might", description = "Defense rises 20%; shields reduce damage by 42%.", profile = { defenseBonus = 20, shieldReduction = 42 } },
})

RegisterCreature("bogling", {
    name = "Bogling", type = "nature", expansion = "easternkingdoms", zone = "Swamp of Sorrows", portrait = "Portrait_Bogling", evolutions = { { to = "boglurker", level = 28 } },
    description = "A young native of Swamp of Sorrows, shaped around Murk Slap.",
    baseStats = { maxHP = 124, attack = 26, defense = 23, speed = 29 },
    moves = { "sap_sling", "toxic_needle", "spore_puff", "murk_slap" },
    learnset = { { 1, "sap_sling" }, { 1, "toxic_needle" }, { 6, "spore_puff" }, { 12, "spring_mend" }, { 22, "shed_skin" }, { 34, "murk_slap" }, { 50, "venom_bloom" }, { 68, "life_leech" } },
    passive = { name = "Murkbody", description = "Poison chances and healing rise 5%.", profile = { poisonChanceBonus = 5, healingBonus = 5 } },
})

RegisterCreature("boglurker", {
    name = "Boglurker", type = "water", expansion = "easternkingdoms", zone = "Swamp of Sorrows", portrait = "Portrait_Boglurker", evolutionOnly = true, evolvesFrom = "bogling", evolutions = { { to = "templemoss", level = 60 } },
    description = "An evolved guardian of Swamp of Sorrows, shaped around Sorrowmire Drain.",
    baseStats = { maxHP = 158, attack = 41, defense = 33, speed = 42 },
    moves = { "foam_dart", "tide_slap", "ice_needle", "sorrowmire_drain" },
    learnset = { { 1, "foam_dart" }, { 1, "tide_slap" }, { 6, "ice_needle" }, { 12, "spring_mend" }, { 22, "water_ward" }, { 34, "sorrowmire_drain" }, { 50, "tidal_crash" }, { 68, "deep_current" } },
    passive = { name = "Sorrowmire", description = "Water damage rises 20%, and drains restore 15 points more.", profile = { bonusElement = "water", elementDamageBonus = 20, drainBonus = 15 } },
})

RegisterCreature("templemoss", {
    name = "Templemoss", type = "nature", expansion = "easternkingdoms", zone = "Swamp of Sorrows", portrait = "Portrait_Templemoss", evolutionOnly = true, evolvesFrom = "boglurker",
    description = "An evolved guardian of Swamp of Sorrows, shaped around Temple Regrowth.",
    baseStats = { maxHP = 174, attack = 45, defense = 43, speed = 46 },
    moves = { "sap_sling", "toxic_needle", "spore_puff", "temple_regrowth" },
    learnset = { { 1, "sap_sling" }, { 1, "toxic_needle" }, { 6, "spore_puff" }, { 12, "spring_mend" }, { 22, "shed_skin" }, { 34, "temple_regrowth" }, { 50, "venom_bloom" }, { 68, "life_leech" } },
    passive = { name = "Temple Regrowth", description = "Healing rises 20%; recovers 1/32 health unless poisoned.", profile = { healingBonus = 20, recoveryDivisor = 32, recoveryBlockedByPoison = true } },
})

RegisterCreature("gryphlet", {
    name = "Gryphlet", type = "storm", expansion = "easternkingdoms", zone = "The Hinterlands", portrait = "Portrait_Gryphlet", evolutions = { { to = "aerieguard", level = 28 } },
    description = "A young native of The Hinterlands, shaped around Aerie Swoop.",
    baseStats = { maxHP = 108, attack = 29, defense = 17, speed = 32 },
    moves = { "spark_snap", "static_net", "volt_jolt", "aerie_swoop" },
    learnset = { { 1, "spark_snap" }, { 1, "static_net" }, { 6, "volt_jolt" }, { 12, "mana_siphon" }, { 22, "arcane_surge" }, { 34, "aerie_swoop" }, { 50, "tailwind" }, { 68, "tempest_call" } },
    passive = { name = "Aerie Instinct", description = "Accuracy rises 5%; special hits restore 1 MP.", profile = { accuracyBonus = 5, manaOnSpecialHit = 1 } },
})

RegisterCreature("aerieguard", {
    name = "Aerieguard", type = "earth", expansion = "easternkingdoms", zone = "The Hinterlands", portrait = "Portrait_Aerieguard", evolutionOnly = true, evolvesFrom = "gryphlet", evolutions = { { to = "stormbeak", level = 60 } },
    description = "An evolved guardian of The Hinterlands, shaped around Wildhammer Guard.",
    baseStats = { maxHP = 142, attack = 44, defense = 27, speed = 45 },
    moves = { "pebble_bash", "mud_buck", "guard_curl", "wildhammer_guard" },
    learnset = { { 1, "pebble_bash" }, { 1, "mud_buck" }, { 6, "guard_curl" }, { 12, "sand_blast" }, { 22, "stone_spikes" }, { 34, "wildhammer_guard" }, { 50, "burrow_ambush" }, { 68, "quaking_charge" } },
    passive = { name = "Wildhammer Ward", description = "Physical damage rises 15%, Stun chances rise 10%, and recoil falls 25%.", profile = { physicalDamageBonus = 15, stunChanceBonus = 10, recoilReduction = 25 } },
})

RegisterCreature("stormbeak", {
    name = "Stormbeak", type = "storm", expansion = "easternkingdoms", zone = "The Hinterlands", portrait = "Portrait_Stormbeak", evolutionOnly = true, evolvesFrom = "aerieguard",
    description = "An evolved guardian of The Hinterlands, shaped around Stormfeather Bolt.",
    baseStats = { maxHP = 158, attack = 48, defense = 37, speed = 49 },
    moves = { "spark_snap", "static_net", "volt_jolt", "stormfeather_bolt" },
    learnset = { { 1, "spark_snap" }, { 1, "static_net" }, { 6, "volt_jolt" }, { 12, "mana_siphon" }, { 22, "arcane_surge" }, { 34, "stormfeather_bolt" }, { 50, "tailwind" }, { 68, "tempest_call" } },
    passive = { name = "Stormfeather", description = "Paralysis chances rise 10%, and special damage falls 15%.", profile = { paralysisChanceBonus = 10, specialReduction = 15 } },
})

RegisterCreature("graveworm", {
    name = "Graveworm", type = "nature", expansion = "easternkingdoms", zone = "Tirisfal Glades", portrait = "Portrait_Graveworm", evolutions = { { to = "blightcoil", level = 28 } },
    description = "A young native of Tirisfal Glades, shaped around Grave Burrow.",
    baseStats = { maxHP = 118, attack = 25, defense = 21, speed = 26 },
    moves = { "sap_sling", "toxic_needle", "spore_puff", "grave_burrow" },
    learnset = { { 1, "sap_sling" }, { 1, "toxic_needle" }, { 6, "spore_puff" }, { 12, "spring_mend" }, { 22, "shed_skin" }, { 34, "grave_burrow" }, { 50, "venom_bloom" }, { 68, "life_leech" } },
    passive = { name = "Grave Soil", description = "Poison chances and healing rise 5%.", profile = { poisonChanceBonus = 5, healingBonus = 5 } },
})

RegisterCreature("blightcoil", {
    name = "Blightcoil", type = "nature", expansion = "easternkingdoms", zone = "Tirisfal Glades", portrait = "Portrait_Blightcoil", evolutionOnly = true, evolvesFrom = "graveworm", evolutions = { { to = "cryptburrower", level = 60 } },
    description = "An evolved guardian of Tirisfal Glades, shaped around Blight Digestion.",
    baseStats = { maxHP = 152, attack = 40, defense = 31, speed = 39 },
    moves = { "sap_sling", "toxic_needle", "spore_puff", "blight_digestion" },
    learnset = { { 1, "sap_sling" }, { 1, "toxic_needle" }, { 6, "spore_puff" }, { 12, "spring_mend" }, { 22, "shed_skin" }, { 34, "blight_digestion" }, { 50, "venom_bloom" }, { 68, "life_leech" } },
    passive = { name = "Blight Digestion", description = "Physical damage rises 15%, with another 20% against poisoned foes.", profile = { physicalDamageBonus = 15, conditionalStatus = "poison", conditionalDamageBonus = 20 } },
})

RegisterCreature("cryptburrower", {
    name = "Cryptburrower", type = "earth", expansion = "easternkingdoms", zone = "Tirisfal Glades", portrait = "Portrait_Cryptburrower", evolutionOnly = true, evolvesFrom = "blightcoil",
    description = "An evolved guardian of Tirisfal Glades, shaped around Cryptstone Shell.",
    baseStats = { maxHP = 168, attack = 44, defense = 41, speed = 43 },
    moves = { "pebble_bash", "mud_buck", "guard_curl", "cryptstone_shell" },
    learnset = { { 1, "pebble_bash" }, { 1, "mud_buck" }, { 6, "guard_curl" }, { 12, "sand_blast" }, { 22, "stone_spikes" }, { 34, "cryptstone_shell" }, { 50, "burrow_ambush" }, { 68, "quaking_charge" } },
    passive = { name = "Cryptstone", description = "Defense rises 20%; shields reduce damage by 42%.", profile = { defenseBonus = 20, shieldReduction = 42 } },
})

RegisterCreature("cauldronrat", {
    name = "Cauldronrat", type = "nature", expansion = "easternkingdoms", zone = "Western Plaguelands", portrait = "Portrait_Cauldronrat", evolutions = { { to = "plaguegnaw", level = 28 } },
    description = "A young native of Western Plaguelands, shaped around Cauldron Gnaw.",
    baseStats = { maxHP = 120, attack = 26, defense = 22, speed = 27 },
    moves = { "sap_sling", "toxic_needle", "spore_puff", "cauldron_gnaw" },
    learnset = { { 1, "sap_sling" }, { 1, "toxic_needle" }, { 6, "spore_puff" }, { 12, "spring_mend" }, { 22, "shed_skin" }, { 34, "cauldron_gnaw" }, { 50, "venom_bloom" }, { 68, "life_leech" } },
    passive = { name = "Cauldron Sneak", description = "Poison chances and healing rise 5%.", profile = { poisonChanceBonus = 5, healingBonus = 5 } },
})

RegisterCreature("plaguegnaw", {
    name = "Plaguegnaw", type = "nature", expansion = "easternkingdoms", zone = "Western Plaguelands", portrait = "Portrait_Plaguegnaw", evolutionOnly = true, evolvesFrom = "cauldronrat", evolutions = { { to = "dawnwhisker", level = 60 } },
    description = "An evolved guardian of Western Plaguelands, shaped around Plague Feast.",
    baseStats = { maxHP = 154, attack = 41, defense = 32, speed = 40 },
    moves = { "sap_sling", "toxic_needle", "spore_puff", "plague_feast" },
    learnset = { { 1, "sap_sling" }, { 1, "toxic_needle" }, { 6, "spore_puff" }, { 12, "spring_mend" }, { 22, "shed_skin" }, { 34, "plague_feast" }, { 50, "venom_bloom" }, { 68, "life_leech" } },
    passive = { name = "Plague Feast", description = "Physical damage rises 15%, with another 20% against poisoned foes.", profile = { physicalDamageBonus = 15, conditionalStatus = "poison", conditionalDamageBonus = 20 } },
})

RegisterCreature("dawnwhisker", {
    name = "Dawnwhisker", type = "storm", expansion = "easternkingdoms", zone = "Western Plaguelands", portrait = "Portrait_Dawnwhisker", evolutionOnly = true, evolvesFrom = "plaguegnaw",
    description = "An evolved guardian of Western Plaguelands, shaped around Dawnwatch Flash.",
    baseStats = { maxHP = 170, attack = 45, defense = 42, speed = 44 },
    moves = { "spark_snap", "static_net", "volt_jolt", "dawnwatch_flash" },
    learnset = { { 1, "spark_snap" }, { 1, "static_net" }, { 6, "volt_jolt" }, { 12, "mana_siphon" }, { 22, "arcane_surge" }, { 34, "dawnwatch_flash" }, { 50, "tailwind" }, { 68, "tempest_call" } },
    passive = { name = "Dawnwatch", description = "Paralysis chances rise 10%, and special damage falls 15%.", profile = { paralysisChanceBonus = 10, specialReduction = 15 } },
})

RegisterCreature("harvestling", {
    name = "Harvestling", type = "earth", expansion = "easternkingdoms", zone = "Westfall", portrait = "Portrait_Harvestling", evolutions = { { to = "reaperbot", level = 28 } },
    description = "A young native of Westfall, shaped around Field Spark.",
    baseStats = { maxHP = 134, attack = 28, defense = 29, speed = 20 },
    moves = { "pebble_bash", "mud_buck", "guard_curl", "field_spark" },
    learnset = { { 1, "pebble_bash" }, { 1, "mud_buck" }, { 6, "guard_curl" }, { 12, "sand_blast" }, { 22, "stone_spikes" }, { 34, "field_spark" }, { 50, "burrow_ambush" }, { 68, "quaking_charge" } },
    passive = { name = "Field Salvage", description = "Physical damage falls 8%, and ailment resistance rises 5%.", profile = { physicalReduction = 8, statusResistance = 5 } },
})

RegisterCreature("reaperbot", {
    name = "Reaperbot", type = "earth", expansion = "easternkingdoms", zone = "Westfall", portrait = "Portrait_Reaperbot", evolutionOnly = true, evolvesFrom = "harvestling", evolutions = { { to = "haywarden", level = 60 } },
    description = "An evolved guardian of Westfall, shaped around Harvest Protocol.",
    baseStats = { maxHP = 168, attack = 43, defense = 39, speed = 33 },
    moves = { "pebble_bash", "mud_buck", "guard_curl", "harvest_protocol" },
    learnset = { { 1, "pebble_bash" }, { 1, "mud_buck" }, { 6, "guard_curl" }, { 12, "sand_blast" }, { 22, "stone_spikes" }, { 34, "harvest_protocol" }, { 50, "burrow_ambush" }, { 68, "quaking_charge" } },
    passive = { name = "Harvest Protocol", description = "Physical damage rises 15%, Stun chances rise 10%, and recoil falls 25%.", profile = { physicalDamageBonus = 15, stunChanceBonus = 10, recoilReduction = 25 } },
})

RegisterCreature("haywarden", {
    name = "Haywarden", type = "nature", expansion = "easternkingdoms", zone = "Westfall", portrait = "Portrait_Haywarden", evolutionOnly = true, evolvesFrom = "reaperbot",
    description = "An evolved guardian of Westfall, shaped around People's Bulwark.",
    baseStats = { maxHP = 184, attack = 47, defense = 49, speed = 37 },
    moves = { "sap_sling", "toxic_needle", "spore_puff", "peoples_bulwark" },
    learnset = { { 1, "sap_sling" }, { 1, "toxic_needle" }, { 6, "spore_puff" }, { 12, "spring_mend" }, { 22, "shed_skin" }, { 34, "peoples_bulwark" }, { 50, "venom_bloom" }, { 68, "life_leech" } },
    passive = { name = "People's Bulwark", description = "Healing rises 20%; recovers 1/32 health unless poisoned.", profile = { healingBonus = 20, recoveryDivisor = 32, recoveryBlockedByPoison = true } },
})

RegisterCreature("mirecrab", {
    name = "Mirecrab", type = "water", expansion = "easternkingdoms", zone = "Wetlands", portrait = "Portrait_Mirecrab", evolutions = { { to = "thandolclaw", level = 28 } },
    description = "A young native of Wetlands, shaped around Marsh Pincer.",
    baseStats = { maxHP = 128, attack = 24, defense = 23, speed = 24 },
    moves = { "foam_dart", "tide_slap", "ice_needle", "marsh_pincer" },
    learnset = { { 1, "foam_dart" }, { 1, "tide_slap" }, { 6, "ice_needle" }, { 12, "spring_mend" }, { 22, "water_ward" }, { 34, "marsh_pincer" }, { 50, "tidal_crash" }, { 68, "deep_current" } },
    passive = { name = "Marsh Shell", description = "Ailment resistance rises 8%, and healing rises 5%.", profile = { statusResistance = 8, healingBonus = 5 } },
})

RegisterCreature("thandolclaw", {
    name = "Thandolclaw", type = "earth", expansion = "easternkingdoms", zone = "Wetlands", portrait = "Portrait_Thandolclaw", evolutionOnly = true, evolvesFrom = "mirecrab", evolutions = { { to = "stormpincer", level = 60 } },
    description = "An evolved guardian of Wetlands, shaped around Thandol Crush.",
    baseStats = { maxHP = 162, attack = 39, defense = 33, speed = 37 },
    moves = { "pebble_bash", "mud_buck", "guard_curl", "thandol_crush" },
    learnset = { { 1, "pebble_bash" }, { 1, "mud_buck" }, { 6, "guard_curl" }, { 12, "sand_blast" }, { 22, "stone_spikes" }, { 34, "thandol_crush" }, { 50, "burrow_ambush" }, { 68, "quaking_charge" } },
    passive = { name = "Thandol Stone", description = "Physical damage rises 15%, Stun chances rise 10%, and recoil falls 25%.", profile = { physicalDamageBonus = 15, stunChanceBonus = 10, recoilReduction = 25 } },
})

RegisterCreature("stormpincer", {
    name = "Stormpincer", type = "storm", expansion = "easternkingdoms", zone = "Wetlands", portrait = "Portrait_Stormpincer", evolutionOnly = true, evolvesFrom = "thandolclaw",
    description = "An evolved guardian of Wetlands, shaped around Menethil Tempest.",
    baseStats = { maxHP = 178, attack = 43, defense = 43, speed = 41 },
    moves = { "spark_snap", "static_net", "volt_jolt", "menethil_tempest" },
    learnset = { { 1, "spark_snap" }, { 1, "static_net" }, { 6, "volt_jolt" }, { 12, "mana_siphon" }, { 22, "arcane_surge" }, { 34, "menethil_tempest" }, { 50, "tailwind" }, { 68, "tempest_call" } },
    passive = { name = "Menethil Storm", description = "Paralysis chances rise 10%, and special damage falls 15%.", profile = { paralysisChanceBonus = 10, specialReduction = 15 } },
})

RegisterCreature("lioncub", {
    name = "Lioncub", type = "earth", expansion = "easternkingdoms", zone = "Stormwind City", portrait = "Portrait_Lioncub", evolutions = { { to = "kingsmane", level = 28 } },
    description = "A young native of Stormwind City, shaped around Lionheart Paw.",
    baseStats = { maxHP = 128, attack = 27, defense = 27, speed = 17 },
    moves = { "pebble_bash", "mud_buck", "guard_curl", "lionheart_paw" },
    learnset = { { 1, "pebble_bash" }, { 1, "mud_buck" }, { 6, "guard_curl" }, { 12, "sand_blast" }, { 22, "stone_spikes" }, { 34, "lionheart_paw" }, { 50, "burrow_ambush" }, { 68, "quaking_charge" } },
    passive = { name = "City Courage", description = "Physical damage falls 8%, and ailment resistance rises 5%.", profile = { physicalReduction = 8, statusResistance = 5 } },
})

RegisterCreature("kingsmane", {
    name = "Kingsmane", type = "earth", expansion = "easternkingdoms", zone = "Stormwind City", portrait = "Portrait_Kingsmane", evolutionOnly = true, evolvesFrom = "lioncub", evolutions = { { to = "magequarterlynx", level = 60 } },
    description = "An evolved guardian of Stormwind City, shaped around King's Charge.",
    baseStats = { maxHP = 162, attack = 42, defense = 37, speed = 30 },
    moves = { "pebble_bash", "mud_buck", "guard_curl", "kings_charge" },
    learnset = { { 1, "pebble_bash" }, { 1, "mud_buck" }, { 6, "guard_curl" }, { 12, "sand_blast" }, { 22, "stone_spikes" }, { 34, "kings_charge" }, { 50, "burrow_ambush" }, { 68, "quaking_charge" } },
    passive = { name = "King's Guard", description = "Physical damage rises 15%, Stun chances rise 10%, and recoil falls 25%.", profile = { physicalDamageBonus = 15, stunChanceBonus = 10, recoilReduction = 25 } },
})

RegisterCreature("magequarterlynx", {
    name = "Magequarterlynx", type = "storm", expansion = "easternkingdoms", zone = "Stormwind City", portrait = "Portrait_Magequarterlynx", evolutionOnly = true, evolvesFrom = "kingsmane",
    description = "An evolved guardian of Stormwind City, shaped around Mage Quarter Surge.",
    baseStats = { maxHP = 178, attack = 46, defense = 47, speed = 34 },
    moves = { "spark_snap", "static_net", "volt_jolt", "mage_quarter_surge" },
    learnset = { { 1, "spark_snap" }, { 1, "static_net" }, { 6, "volt_jolt" }, { 12, "mana_siphon" }, { 22, "arcane_surge" }, { 34, "mage_quarter_surge" }, { 50, "tailwind" }, { 68, "tempest_call" } },
    passive = { name = "Mage Quarter Spark", description = "Paralysis chances rise 10%, and special damage falls 15%.", profile = { paralysisChanceBonus = 10, specialReduction = 15 } },
})

RegisterCreature("forgegoat", {
    name = "Forgegoat", type = "earth", expansion = "easternkingdoms", zone = "Ironforge", portrait = "Portrait_Forgegoat", evolutions = { { to = "anvilhorn", level = 28 } },
    description = "A young native of Ironforge, shaped around Forge Headbutt.",
    baseStats = { maxHP = 130, attack = 28, defense = 28, speed = 18 },
    moves = { "pebble_bash", "mud_buck", "guard_curl", "forge_headbutt" },
    learnset = { { 1, "pebble_bash" }, { 1, "mud_buck" }, { 6, "guard_curl" }, { 12, "sand_blast" }, { 22, "stone_spikes" }, { 34, "forge_headbutt" }, { 50, "burrow_ambush" }, { 68, "quaking_charge" } },
    passive = { name = "Forgehide", description = "Physical damage falls 8%, and ailment resistance rises 5%.", profile = { physicalReduction = 8, statusResistance = 5 } },
})

RegisterCreature("anvilhorn", {
    name = "Anvilhorn", type = "earth", expansion = "easternkingdoms", zone = "Ironforge", portrait = "Portrait_Anvilhorn", evolutionOnly = true, evolvesFrom = "forgegoat", evolutions = { { to = "deeprunram", level = 60 } },
    description = "An evolved guardian of Ironforge, shaped around Anvil Drop.",
    baseStats = { maxHP = 164, attack = 43, defense = 38, speed = 31 },
    moves = { "pebble_bash", "mud_buck", "guard_curl", "anvil_drop" },
    learnset = { { 1, "pebble_bash" }, { 1, "mud_buck" }, { 6, "guard_curl" }, { 12, "sand_blast" }, { 22, "stone_spikes" }, { 34, "anvil_drop" }, { 50, "burrow_ambush" }, { 68, "quaking_charge" } },
    passive = { name = "Anvil Charge", description = "Physical damage rises 15%, Stun chances rise 10%, and recoil falls 25%.", profile = { physicalDamageBonus = 15, stunChanceBonus = 10, recoilReduction = 25 } },
})

RegisterCreature("deeprunram", {
    name = "Deeprunram", type = "storm", expansion = "easternkingdoms", zone = "Ironforge", portrait = "Portrait_Deeprunram", evolutionOnly = true, evolvesFrom = "anvilhorn",
    description = "An evolved guardian of Ironforge, shaped around Deeprun Current.",
    baseStats = { maxHP = 180, attack = 47, defense = 48, speed = 35 },
    moves = { "spark_snap", "static_net", "volt_jolt", "deeprun_current" },
    learnset = { { 1, "spark_snap" }, { 1, "static_net" }, { 6, "volt_jolt" }, { 12, "mana_siphon" }, { 22, "arcane_surge" }, { 34, "deeprun_current" }, { 50, "tailwind" }, { 68, "tempest_call" } },
    passive = { name = "Deeprun Current", description = "Paralysis chances rise 10%, and special damage falls 15%.", profile = { paralysisChanceBonus = 10, specialReduction = 15 } },
})

RegisterCreature("sewerrat", {
    name = "Sewerrat", type = "nature", expansion = "easternkingdoms", zone = "Undercity", portrait = "Portrait_Sewerrat", evolutions = { { to = "apothecaryfang", level = 28 } },
    description = "A young native of Undercity, shaped around Sewer Bite.",
    baseStats = { maxHP = 120, attack = 25, defense = 23, speed = 27 },
    moves = { "sap_sling", "toxic_needle", "spore_puff", "sewer_bite" },
    learnset = { { 1, "sap_sling" }, { 1, "toxic_needle" }, { 6, "spore_puff" }, { 12, "spring_mend" }, { 22, "shed_skin" }, { 34, "sewer_bite" }, { 50, "venom_bloom" }, { 68, "life_leech" } },
    passive = { name = "Sewerwise", description = "Poison chances and healing rise 5%.", profile = { poisonChanceBonus = 5, healingBonus = 5 } },
})

RegisterCreature("apothecaryfang", {
    name = "Apothecaryfang", type = "nature", expansion = "easternkingdoms", zone = "Undercity", portrait = "Portrait_Apothecaryfang", evolutionOnly = true, evolvesFrom = "sewerrat", evolutions = { { to = "royalplague", level = 60 } },
    description = "An evolved guardian of Undercity, shaped around Apothecary Mix.",
    baseStats = { maxHP = 154, attack = 40, defense = 33, speed = 40 },
    moves = { "sap_sling", "toxic_needle", "spore_puff", "apothecary_mix" },
    learnset = { { 1, "sap_sling" }, { 1, "toxic_needle" }, { 6, "spore_puff" }, { 12, "spring_mend" }, { 22, "shed_skin" }, { 34, "apothecary_mix" }, { 50, "venom_bloom" }, { 68, "life_leech" } },
    passive = { name = "Apothecary Mix", description = "Physical damage rises 15%, with another 20% against poisoned foes.", profile = { physicalDamageBonus = 15, conditionalStatus = "poison", conditionalDamageBonus = 20 } },
})

RegisterCreature("royalplague", {
    name = "Royalplague", type = "water", expansion = "easternkingdoms", zone = "Undercity", portrait = "Portrait_Royalplague", evolutionOnly = true, evolvesFrom = "apothecaryfang",
    description = "An evolved guardian of Undercity, shaped around Royal Blight.",
    baseStats = { maxHP = 170, attack = 44, defense = 43, speed = 44 },
    moves = { "foam_dart", "tide_slap", "ice_needle", "royal_blight" },
    learnset = { { 1, "foam_dart" }, { 1, "tide_slap" }, { 6, "ice_needle" }, { 12, "spring_mend" }, { 22, "water_ward" }, { 34, "royal_blight" }, { 50, "tidal_crash" }, { 68, "deep_current" } },
    passive = { name = "Royal Blight", description = "Defense rises 15%, and Freeze cannot land.", profile = { defenseBonus = 15, immunity = "freeze" } },
})

RegisterCreature("sunhawklet", {
    name = "Sunhawklet", type = "fire", expansion = "easternkingdoms", zone = "Silvermoon City", portrait = "Portrait_Sunhawklet", evolutions = { { to = "sunhawk", level = 28 } },
    description = "A young native of Silvermoon City, shaped around Sunfeather Peck.",
    baseStats = { maxHP = 122, attack = 29, defense = 19, speed = 29 },
    moves = { "ember_peck", "lava_lob", "smoke_veil", "sunfeather_peck" },
    learnset = { { 1, "ember_peck" }, { 1, "lava_lob" }, { 6, "smoke_veil" }, { 12, "scorch_pounce" }, { 22, "ember_ward" }, { 34, "sunfeather_peck" }, { 50, "ember_sip" }, { 68, "inferno_snap" } },
    passive = { name = "Sunfeather", description = "Physical damage rises 8%, and Burn chances rise 5%.", profile = { physicalDamageBonus = 8, burnChanceBonus = 5 } },
})

RegisterCreature("sunhawk", {
    name = "Sunhawk", type = "fire", expansion = "easternkingdoms", zone = "Silvermoon City", portrait = "Portrait_Sunhawk", evolutionOnly = true, evolvesFrom = "sunhawklet", evolutions = { { to = "magisterwing", level = 60 } },
    description = "An evolved guardian of Silvermoon City, shaped around Phoenix Hunt.",
    baseStats = { maxHP = 156, attack = 44, defense = 29, speed = 42 },
    moves = { "ember_peck", "lava_lob", "smoke_veil", "phoenix_hunt" },
    learnset = { { 1, "ember_peck" }, { 1, "lava_lob" }, { 6, "smoke_veil" }, { 12, "scorch_pounce" }, { 22, "ember_ward" }, { 34, "phoenix_hunt" }, { 50, "ember_sip" }, { 68, "inferno_snap" } },
    passive = { name = "Phoenix Hunt", description = "Physical damage rises 20%, and speed rises 10%.", profile = { physicalDamageBonus = 20, speedBonus = 10 } },
})

RegisterCreature("magisterwing", {
    name = "Magisterwing", type = "storm", expansion = "easternkingdoms", zone = "Silvermoon City", portrait = "Portrait_Magisterwing", evolutionOnly = true, evolvesFrom = "sunhawk",
    description = "An evolved guardian of Silvermoon City, shaped around Magister Flow.",
    baseStats = { maxHP = 172, attack = 48, defense = 39, speed = 46 },
    moves = { "spark_snap", "static_net", "volt_jolt", "magister_flow" },
    learnset = { { 1, "spark_snap" }, { 1, "static_net" }, { 6, "volt_jolt" }, { 12, "mana_siphon" }, { 22, "arcane_surge" }, { 34, "magister_flow" }, { 50, "tailwind" }, { 68, "tempest_call" } },
    passive = { name = "Magister's Flow", description = "Paralysis chances rise 10%, and special damage falls 15%.", profile = { paralysisChanceBonus = 10, specialReduction = 15 } },
})
