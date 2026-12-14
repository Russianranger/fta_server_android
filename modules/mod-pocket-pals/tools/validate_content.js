#!/usr/bin/env node

// Static cross-layer audit for PocketPals content. This intentionally uses only
// Node built-ins so it can run from a normal AzerothCore checkout.
const fs = require("fs");
const path = require("path");

const root = path.resolve(__dirname, "..");
const cppPath = path.join(root, "src", "PocketPals.cpp");
const addonRoot = path.join(root, "addon", "PocketPals");
const creaturesPath = path.join(addonRoot, "Creatures.lua");
const easternKingdomsPath = path.join(addonRoot, "EasternKingdoms.lua");
const battlePath = path.join(addonRoot, "Battle.lua");
const assetsPath = path.join(addonRoot, "Assets.lua");
const backgroundsPath = path.join(addonRoot, "Backgrounds.lua");
const corePath = path.join(addonRoot, "Core.lua");
const uiPath = path.join(addonRoot, "UI.lua");
const protocolPath = path.join(addonRoot, "Protocol.lua");
const protocolMarkdownPath = path.join(addonRoot, "PROTOCOL.md");
const tocPath = path.join(addonRoot, "PocketPals.toc");
const configPath = path.join(root, "conf", "PocketPals.conf.dist");
const balancePath = path.join(root, "BALANCE.md");
const teamMigrationPath = path.join(root, "data", "sql", "db-characters", "updates", "2026_08_04_02_mod_pocket_pals_team.sql");
const resourceMigrationPath = path.join(root, "data", "sql", "db-characters", "updates", "2026_08_05_00_mod_pocket_pals_resources.sql");
const reviveMigrationPath = path.join(root, "data", "sql", "db-characters", "updates", "2026_08_05_01_mod_pocket_pals_revive_cooldown_zz_custom.sql");
const manaGrowthMigrationPath = path.join(root, "data", "sql", "db-characters", "updates", "2026_08_06_00_mod_pocket_pals_mana_growth_zz_custom.sql");
const teamRepairMigrationPath = path.join(root, "data", "sql", "db-characters", "updates", "2026_08_06_01_mod_pocket_pals_team_fk_repair_zz_custom.sql");
const battlefieldsRoot = path.join(addonRoot, "Textures", "Battlefields");
const zoneLevelsPath = path.join(root, "ZONE_LEVELS.md");

const cpp = fs.readFileSync(cppPath, "utf8");
const creaturesLua = fs.readFileSync(creaturesPath, "utf8") + "\n" + fs.readFileSync(easternKingdomsPath, "utf8");
const battleLua = fs.readFileSync(battlePath, "utf8");
const assetsLua = fs.readFileSync(assetsPath, "utf8");
const backgroundsLua = fs.readFileSync(backgroundsPath, "utf8");
const coreLua = fs.readFileSync(corePath, "utf8");
const uiLua = fs.readFileSync(uiPath, "utf8");
const protocolLua = fs.readFileSync(protocolPath, "utf8");
const protocolMarkdown = fs.readFileSync(protocolMarkdownPath, "utf8");
const toc = fs.readFileSync(tocPath, "utf8");
const config = fs.readFileSync(configPath, "utf8");
const balance = fs.readFileSync(balancePath, "utf8");
const teamMigration = fs.readFileSync(teamMigrationPath, "utf8");
const resourceMigration = fs.readFileSync(resourceMigrationPath, "utf8");
const reviveMigration = fs.readFileSync(reviveMigrationPath, "utf8");
const manaGrowthMigration = fs.readFileSync(manaGrowthMigrationPath, "utf8");
const teamRepairMigration = fs.readFileSync(teamRepairMigrationPath, "utf8");
const zoneLevelsMarkdown = fs.readFileSync(zoneLevelsPath, "utf8");

const failures = [];
const checks = [];
function check(condition, message) {
    checks.push(message);
    if (!condition) failures.push(message);
}

function unique(values) {
    return new Set(values).size === values.length;
}

function arrayBlock(type, declaredCount, name) {
    const re = new RegExp(`constexpr\\s+std::array<${type},\\s*(\\d+)>\\s+${name}\\s*=\\s*\\{\\{([\\s\\S]*?)\\n\\}\\};`);
    const match = cpp.match(re);
    check(Boolean(match), `${name} array is present`);
    if (!match) return { declared: 0, body: "" };
    check(Number(match[1]) === declaredCount, `${name} declares ${declaredCount} rows`);
    return { declared: Number(match[1]), body: match[2] };
}

const moveArray = arrayBlock("MoveDef", 261, "MOVES");
const speciesArray = arrayBlock("SpeciesDef", 224, "SPECIES");
const wildArray = arrayBlock("SpeciesId", 78, "WILD_SPECIES");
const zoneArray = arrayBlock("ZoneWildSpecies", 24, "KALIMDOR_ZONE_WILDS");
const easternZoneArray = arrayBlock("ZoneWildSpecies", 29, "EASTERN_KINGDOMS_ZONE_WILDS");
const outlandZoneArray = arrayBlock("ZoneWildSpecies", 8, "OUTLAND_ZONE_WILDS");
const northrendZoneArray = arrayBlock("ZoneWildSpecies", 13, "NORTHREND_ZONE_WILDS");
const zoneVariantArray = arrayBlock("ZoneWildVariant", 48, "ZONE_WILD_VARIANTS");
const zoneLevelArray = arrayBlock("ZoneLevelRange", 74, "ZONE_LEVEL_RANGES");
const learnsetArray = arrayBlock("LearnsetEntry", 1792, "LEARNSETS");
const evolutionArray = arrayBlock("EvolutionDef", 146, "EVOLUTIONS");

const cppMoves = [];
for (const match of moveArray.body.matchAll(/\{\s*(\d+)\s*,\s*"([^"]+)"\s*,\s*Element::(\w+)\s*,\s*MoveCategory::(\w+)\s*,/g)) {
    cppMoves.push({ id: Number(match[1]), token: match[2], type: match[3].toLowerCase(), category: match[4].toLowerCase() });
}
check(cppMoves.length === 261, "C++ parses 261 move definitions");
check(unique(cppMoves.map((move) => move.id)), "C++ move IDs are unique");
check(unique(cppMoves.map((move) => move.token)), "C++ move tokens are unique");
check(cppMoves.every((move, index) => move.id === index + 1), "C++ move IDs are contiguous from 1 through 261");
check(/using\s+MoveId\s*=\s*uint16\s*;/.test(cpp), "Runtime MoveId is 16-bit");
check(/constexpr\s+MoveId\s+MAX_MOVE_ID\s*=\s*261\s*;/.test(cpp), "Runtime move capacity reaches ID 261");
check(!/uint8\s+const\s+moveId\s*=\s*uint8\s*\(\s*fields\[\d+\]\.Get<uint16>\(\)\s*\)/.test(cpp),
    "Database move loaders do not narrow SMALLINT move IDs to uint8");
check((cpp.match(/MoveId\s+const\s+moveId\s*=\s*fields\[\d+\]\.Get<uint16>\(\)/g) || []).length >= 2,
    "Persisted move and unlock rows load through the 16-bit MoveId type");
const moveById = new Map(cppMoves.map((move) => [move.id, move]));

const cppSpecies = [];
for (const match of speciesArray.body.matchAll(/\{\s*SpeciesId::(\w+)\s*,\s*"([^"]+)"\s*,\s*Element::(\w+)\s*,\s*Passive::(\w+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\}/g)) {
    cppSpecies.push({
        enumName: match[1], token: match[2], type: match[3].toLowerCase(), passive: match[4],
        stats: [Number(match[5]), Number(match[6]), Number(match[7]), Number(match[8])]
    });
}
check(cppSpecies.length === 224, "C++ parses 224 species definitions");
check(unique(cppSpecies.map((species) => species.enumName)), "C++ species enum references are unique");
check(unique(cppSpecies.map((species) => species.token)), "C++ species tokens are unique");
check(unique(cppSpecies.map((species) => species.passive)), "Every species has a unique passive enum");
const speciesByEnum = new Map(cppSpecies.map((species) => [species.enumName, species]));
const speciesByToken = new Map(cppSpecies.map((species) => [species.token, species]));

const passiveCases = new Set([...cpp.matchAll(/case\s+Passive::(\w+)\s*:/g)].map((match) => match[1]));
check(cppSpecies.every((species) => passiveCases.has(species.passive) ||
    (cpp.match(new RegExp(`Passive::${species.passive}\\b`, "g")) || []).length >= 2),
    "Every species passive is referenced by C++ runtime logic");

const cppLearnsets = new Map();
for (const match of learnsetArray.body.matchAll(/PP_LEARNSET\(SpeciesId::(\w+)\s*,\s*([^\)]+)\)/g)) {
    const ids = match[2].split(",").map((value) => Number(value.trim()));
    cppLearnsets.set(match[1], ids);
}
check(cppLearnsets.size === 224, "C++ parses one learnset for every species");
check([...cppLearnsets.values()].every((ids) => ids.length === 8), "Every C++ learnset has eight milestones");
check([...cppLearnsets.values()].every((ids) => ids.every((id) => moveById.has(id))), "Every C++ learnset move ID exists");

const cppEvolutions = [];
for (const match of evolutionArray.body.matchAll(/\{\s*SpeciesId::(\w+)\s*,\s*SpeciesId::(\w+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\}/g)) {
    cppEvolutions.push({ base: match[1], evolved: match[2], level: Number(match[3]), signature: Number(match[4]) });
}
check(cppEvolutions.length === 146, "C++ parses 146 evolution steps");
check(unique(cppEvolutions.map((evolution) => evolution.evolved)), "Evolved targets are unique");
check(unique(cppEvolutions.map((evolution) => evolution.signature)), "Evolution signature move IDs are unique");
check(cppEvolutions.filter((evolution) => evolution.level === 28).length === 68, "Exactly 68 intermediate stages unlock at level 28");
check(cppEvolutions.filter((evolution) => evolution.level === 60).length === 68, "Exactly 68 final stages unlock at level 60");
check(cppEvolutions.filter((evolution) => evolution.level === 40).length === 10, "Exactly 10 legacy single evolutions unlock at level 40");
const sourceCounts = new Map();
for (const evolution of cppEvolutions) sourceCounts.set(evolution.base, (sourceCounts.get(evolution.base) || 0) + 1);
check([...sourceCounts.values()].every((count) => count === 1), "Every form has at most one immediate evolution");
const incomingEvolution = new Map(cppEvolutions.map((evolution) => [evolution.evolved, evolution]));
check(cppEvolutions.every((evolution) => !incomingEvolution.has(evolution.base) || evolution.level > incomingEvolution.get(evolution.base).level),
    "Every later evolution stage has a higher level threshold than its precursor");
for (const evolution of cppEvolutions) {
    const base = speciesByEnum.get(evolution.base);
    const evolved = speciesByEnum.get(evolution.evolved);
    check(Boolean(base && evolved), `${evolution.base} evolution references existing species`);
    if (!base || !evolved) continue;
    check(evolved.stats.every((value, index) => value > base.stats[index]), `${evolution.evolved} has strictly higher HP/ATK/DEF/SPD than ${evolution.base}`);
    check(cppLearnsets.get(evolution.evolved).includes(evolution.signature), `${evolution.evolved} learnset contains its signature move`);
}

const wildEnums = [...wildArray.body.matchAll(/SpeciesId::(\w+)/g)].map((match) => match[1]);
check(wildEnums.length === 78, "C++ wild pool contains 78 base species");
check(unique(wildEnums), "C++ wild pool contains no duplicates");
check(wildEnums.every((enumName) => speciesByEnum.has(enumName)), "Every C++ wild species exists");
check(wildEnums.every((enumName) => !cppEvolutions.some((evolution) => evolution.evolved === enumName)), "No evolved form enters the C++ wild pool");

function parseCppZones(block) {
    return [...block.body.matchAll(/\{\s*(\d+)\s*,\s*SpeciesId::(\w+)\s*\}\s*,?\s*\/\/\s*([^\r\n]+)/g)]
        .map((match) => ({ id: Number(match[1]), species: match[2], zone: match[3].trim() }));
}

const cppZones = [];
for (const match of zoneArray.body.matchAll(/\{\s*(\d+)\s*,\s*SpeciesId::(\w+)\s*\}\s*,?\s*\/\/\s*([^\r\n]+)/g)) {
    cppZones.push({ id: Number(match[1]), species: match[2], zone: match[3].trim() });
}
check(cppZones.length === 24, "C++ parses 24 Kalimdor zone mappings");
check(unique(cppZones.map((entry) => entry.id)), "Kalimdor zone IDs are unique");
check(unique(cppZones.map((entry) => entry.zone)), "Kalimdor zone names are unique");
check(unique(cppZones.map((entry) => entry.species)), "Each Kalimdor zone maps to a different family");
check(cppZones.every((entry) => wildEnums.includes(entry.species)), "Every zone family is capturable in the fallback pool");

const cppEasternZones = [];
for (const match of easternZoneArray.body.matchAll(/\{\s*(\d+)\s*,\s*SpeciesId::(\w+)\s*\}\s*,?\s*\/\/\s*([^\r\n]+)/g)) {
    cppEasternZones.push({ id: Number(match[1]), species: match[2], zone: match[3].trim() });
}
check(cppEasternZones.length === 29, "C++ parses 29 Eastern Kingdoms zone mappings");
check(unique(cppEasternZones.map((entry) => entry.id)), "Eastern Kingdoms zone IDs are unique");
check(unique(cppEasternZones.map((entry) => entry.zone)), "Eastern Kingdoms zone names are unique");
check(unique(cppEasternZones.map((entry) => entry.species)), "Each Eastern Kingdoms zone maps to a different family");
check(cppEasternZones.every((entry) => wildEnums.includes(entry.species)), "Every Eastern Kingdoms family is capturable in the fallback pool");

const cppOutlandZones = parseCppZones(outlandZoneArray);
const cppNorthrendZones = parseCppZones(northrendZoneArray);
check(cppOutlandZones.length === 8, "C++ parses eight Outland wild mappings");
check(cppNorthrendZones.length === 13, "C++ parses thirteen Northrend wild mappings");
check(unique(cppOutlandZones.map((entry) => entry.id)), "Outland wild zone IDs are unique");
check(unique(cppNorthrendZones.map((entry) => entry.id)), "Northrend wild zone IDs are unique");
check(cppOutlandZones.concat(cppNorthrendZones).every((entry) => wildEnums.includes(entry.species)),
    "Every Outland and Northrend common family belongs to the base wild pool");

const allCppZones = cppZones.concat(cppEasternZones, cppOutlandZones, cppNorthrendZones);
check(allCppZones.length === 74, "C++ has one common wild family for every mapped zone");
check(unique(allCppZones.map((entry) => entry.id)), "All common wild zone IDs are globally unique");
const zoneNameById = new Map(allCppZones.map((entry) => [entry.id, entry.zone]));
const cppVariants = [...zoneVariantArray.body.matchAll(/\{\s*(\d+)\s*,\s*SpeciesId::(\w+)\s*,\s*ZONE_(UNCOMMON|RARE|MYTHIC)_WEIGHT\s*,\s*WildRarity::(\w+)\s*\}/g)]
    .map((match) => ({ id: Number(match[1]), species: match[2], rarity: match[3].toLowerCase(), enumRarity: match[4].toLowerCase() }));
check(cppVariants.length === 48, "C++ parses all 48 weighted wild variants");
check(cppVariants.every((entry) => zoneNameById.has(entry.id)), "Every wild variant references a mapped zone");
check(cppVariants.every((entry) => wildEnums.includes(entry.species)), "Every wild variant is a capturable base species");
check(cppVariants.every((entry) => entry.rarity === entry.enumRarity), "Every wild variant weight matches its rarity enum");
const assignedWild = new Set(allCppZones.map((entry) => entry.species).concat(cppVariants.map((entry) => entry.species)));
check(wildEnums.every((species) => assignedWild.has(species)), "Every collectible base Pal is assigned to at least one explicit zone");
check(/ZONE_COMMON_WEIGHT\s*=\s*1000/.test(cpp) && /ZONE_UNCOMMON_WEIGHT\s*=\s*120/.test(cpp) &&
    /ZONE_RARE_WEIGHT\s*=\s*25/.test(cpp) && /ZONE_MYTHIC_WEIGHT\s*=\s*2/.test(cpp),
    "Wild rarity weights preserve the 1000/120/25/2 rarity curve");

const cppZoneLevels = [];
for (const match of zoneLevelArray.body.matchAll(/\{\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\}\s*,?\s*\/\/\s*([^\r\n]+)/g)) {
    cppZoneLevels.push({ id: Number(match[1]), min: Number(match[2]), max: Number(match[3]), zone: match[4].trim() });
}
check(cppZoneLevels.length === 74, "C++ parses 74 zone level ranges");
check(unique(cppZoneLevels.map((entry) => entry.id)), "C++ zone level IDs are unique");
check(unique(cppZoneLevels.map((entry) => entry.zone)), "C++ zone level names are unique");
check(cppZoneLevels.every((entry) => entry.min >= 1 && entry.min <= entry.max && entry.max <= 80),
    "Every C++ zone level range is ordered within levels 1-80");
check(/FindZoneLevelRange\(player->GetZoneId\(\)\)/.test(cpp),
    "Server wild starts resolve the player's current zone level range");
check(/enemyLevel\s*=\s*urand\(rangeMin,\s*rangeMax\)/.test(cpp),
    "Server wild levels roll directly inside the resolved zone range");

function callBlocks(source, functionName) {
    const blocks = [];
    const marker = `${functionName}("`;
    let cursor = 0;
    while ((cursor = source.indexOf(marker, cursor)) !== -1) {
        const tokenStart = cursor + marker.length;
        const tokenEnd = source.indexOf('"', tokenStart);
        const token = source.slice(tokenStart, tokenEnd);
        const open = source.indexOf("{", tokenEnd);
        let depth = 0;
        let quote = null;
        let escaped = false;
        let close = -1;
        for (let index = open; index < source.length; ++index) {
            const char = source[index];
            if (quote) {
                if (escaped) escaped = false;
                else if (char === "\\") escaped = true;
                else if (char === quote) quote = null;
                continue;
            }
            if (char === '"' || char === "'") { quote = char; continue; }
            if (char === "{") ++depth;
            else if (char === "}" && --depth === 0) { close = index; break; }
        }
        check(close !== -1, `${functionName} block for ${token} is balanced`);
        if (close === -1) break;
        blocks.push({ token, body: source.slice(open + 1, close) });
        cursor = close + 1;
    }
    return blocks;
}

const luaMoves = callBlocks(creaturesLua, "RegisterMove");
const luaCreatures = callBlocks(creaturesLua, "RegisterCreature");
check(luaMoves.length === 264, "Lua parses 261 server moves plus three practice utility moves");
check(luaCreatures.length === 224, "Lua parses 224 creature definitions");
check(unique(luaMoves.map((move) => move.token)), "Lua move tokens are unique");
check(unique(luaCreatures.map((creature) => creature.token)), "Lua creature tokens are unique");
const utilityMoves = new Set(["health_potion", "mana_potion", "flail"]);
const luaServerMoveTokens = luaMoves.map((move) => move.token).filter((token) => !utilityMoves.has(token));
check(luaServerMoveTokens.length === 261, "Lua contains exactly 261 server-authored moves");
check(luaServerMoveTokens.every((token) => cppMoves.some((move) => move.token === token)) && cppMoves.every((move) => luaServerMoveTokens.includes(move.token)), "C++ and Lua move token sets match");

const luaCreatureByToken = new Map();
for (const creature of luaCreatures) {
    const stats = creature.body.match(/baseStats\s*=\s*\{\s*maxHP\s*=\s*(\d+)\s*,\s*attack\s*=\s*(\d+)\s*,\s*defense\s*=\s*(\d+)\s*,\s*speed\s*=\s*(\d+)\s*\}/);
    const type = creature.body.match(/\btype\s*=\s*"([^"]+)"/);
    const zone = creature.body.match(/\bzone\s*=\s*"([^"]+)"/);
    const portrait = creature.body.match(/\bportrait\s*=\s*"([^"]+)"/);
    const evolvesFrom = creature.body.match(/\bevolvesFrom\s*=\s*"([^"]+)"/);
    const evolutionOnly = /\bevolutionOnly\s*=\s*true/.test(creature.body);
    const evolutionsMatch = creature.body.match(/\bevolutions\s*=\s*\{([^\n]+)\}/);
    const singleEvolutionMatch = creature.body.match(/\bevolution\s*=\s*\{\s*to\s*=\s*"([^"]+)"\s*,\s*level\s*=\s*(\d+)\s*\}/);
    const evolutions = evolutionsMatch
        ? [...evolutionsMatch[1].matchAll(/to\s*=\s*"([^"]+)"\s*,\s*level\s*=\s*(\d+)/g)].map((match) => ({ to: match[1], level: Number(match[2]) }))
        : (singleEvolutionMatch ? [{ to: singleEvolutionMatch[1], level: Number(singleEvolutionMatch[2]) }] : []);
    const learnsetMatch = creature.body.match(/\blearnset\s*=\s*\{([^\n]+)\}/);
    const learnset = learnsetMatch ? [...learnsetMatch[1].matchAll(/\{\s*(\d+)\s*,\s*"([^"]+)"\s*\}/g)].map((match) => ({ level: Number(match[1]), move: match[2] })) : [];
    luaCreatureByToken.set(creature.token, {
        token: creature.token,
        stats: stats ? [Number(stats[1]), Number(stats[2]), Number(stats[3]), Number(stats[4])] : null,
        type: type && type[1], zone: zone && zone[1], portrait: portrait && portrait[1],
        evolvesFrom: evolvesFrom && evolvesFrom[1], evolutionOnly, evolutions, learnset, body: creature.body
    });
}

check(luaCreatures.every((creature) => speciesByToken.has(creature.token)), "Every Lua creature exists in C++");
check(cppSpecies.every((species) => luaCreatureByToken.has(species.token)), "Every C++ species exists in Lua");
for (const species of cppSpecies) {
    const lua = luaCreatureByToken.get(species.token);
    if (!lua) continue;
    check(Boolean(lua.stats), `${species.token} has parsable Lua base stats`);
    check(Boolean(lua.stats) && lua.stats.every((value, index) => value === species.stats[index]), `${species.token} C++ and Lua stats match`);
    check(lua.type === species.type, `${species.token} C++ and Lua types match`);
    check(lua.learnset.length === 8, `${species.token} Lua learnset has eight milestones`);
    const cppIds = cppLearnsets.get(species.enumName) || [];
    const cppTokens = cppIds.map((id) => moveById.get(id) && moveById.get(id).token);
    check(lua.learnset.map((entry) => entry.move).join("|") === cppTokens.join("|"), `${species.token} C++ and Lua learnset order matches`);
    check(lua.learnset.map((entry) => entry.level).join("|") === "1|1|6|12|22|34|50|68", `${species.token} uses the standard milestone levels`);
}

const cppEvolutionTokens = new Map();
for (const evolution of cppEvolutions) {
    const base = speciesByEnum.get(evolution.base).token;
    const evolved = speciesByEnum.get(evolution.evolved).token;
    cppEvolutionTokens.set(base, { to: evolved, level: evolution.level });
}
for (const [base, step] of cppEvolutionTokens) {
    const lua = luaCreatureByToken.get(base);
    check(Boolean(lua), `${base} evolution source exists in Lua`);
    if (!lua) continue;
    check(lua.evolutions.length === 1 && lua.evolutions[0].to === step.to, `${base} C++ and Lua next evolution match`);
    check(lua.evolutions.length === 1 && lua.evolutions[0].level === step.level, `${base} C++ and Lua evolution levels match`);
    const target = luaCreatureByToken.get(step.to);
    check(Boolean(target && target.evolvesFrom === base), `${step.to} identifies ${base} as its immediate prior form`);
}

const luaBases = [...luaCreatureByToken.values()].filter((creature) => !creature.evolutionOnly);
const luaEvolved = [...luaCreatureByToken.values()].filter((creature) => creature.evolutionOnly);
check(luaBases.length === 78, "Lua has 78 collectible base species");
check(luaEvolved.length === 146, "Lua has 146 evolution-only forms");
check(luaEvolved.every((creature) => creature.evolvesFrom && luaCreatureByToken.has(creature.evolvesFrom)), "Every Lua evolved form points to an existing base");

const kalimdor = [...luaCreatureByToken.values()].filter((creature) => /\bexpansion\s*=\s*"kalimdor"/.test(creature.body));
const kalimdorBases = kalimdor.filter((creature) => !creature.evolutionOnly);
const kalimdorEvolved = kalimdor.filter((creature) => creature.evolutionOnly);
check(kalimdor.length === 72, "Lua has 72 Kalimdor forms");
check(kalimdorBases.length === 24, "Lua has 24 Kalimdor collectible bases");
check(kalimdorEvolved.length === 48, "Lua has 48 Kalimdor evolved forms");
check(kalimdor.every((creature) => creature.zone), "Every Kalimdor form has a zone label");
check(new Set(kalimdorBases.map((creature) => creature.zone)).size === 24, "Every Kalimdor base has a distinct zone");
check(kalimdorBases.every((creature) => creature.evolutions.length === 1 && creature.evolutions[0].level === 28), "Every Kalimdor base has a level-28 intermediate stage");

const eastern = [...luaCreatureByToken.values()].filter((creature) => /\bexpansion\s*=\s*"easternkingdoms"/.test(creature.body));
const easternBases = eastern.filter((creature) => !creature.evolutionOnly);
const easternEvolved = eastern.filter((creature) => creature.evolutionOnly);
check(eastern.length === 87, "Lua has 87 Eastern Kingdoms forms");
check(easternBases.length === 29, "Lua has 29 Eastern Kingdoms collectible bases");
check(easternEvolved.length === 58, "Lua has 58 Eastern Kingdoms evolved forms");
check(eastern.every((creature) => creature.zone), "Every Eastern Kingdoms form has a zone label");
check(new Set(easternBases.map((creature) => creature.zone)).size === 29, "Every Eastern Kingdoms base has a distinct zone");
check(easternBases.every((creature) => creature.evolutions.length === 1 && creature.evolutions[0].level === 28), "Every Eastern Kingdoms base has a level-28 intermediate stage");

const zoneTableMatch = battleLua.match(/local\s+KALIMDOR_ZONE_SPECIES\s*=\s*\{([\s\S]*?)\n\}/);
check(Boolean(zoneTableMatch), "Practice Kalimdor zone table exists");
const practiceZones = zoneTableMatch ? [...zoneTableMatch[1].matchAll(/\["([^"]+)"\]\s*=\s*"([^"]+)"/g)].map((match) => ({ zone: match[1], species: match[2] })) : [];
check(practiceZones.length === 24, "Practice mode maps 24 Kalimdor zones");
check(unique(practiceZones.map((entry) => entry.zone)), "Practice zone names are unique");
check(unique(practiceZones.map((entry) => entry.species)), "Practice zone species are unique");
for (const entry of practiceZones) {
    const species = luaCreatureByToken.get(entry.species);
    check(Boolean(species && !species.evolutionOnly && species.zone === entry.zone), `${entry.zone} practice mapping matches its base family`);
}
for (const entry of cppZones) {
    const species = speciesByEnum.get(entry.species);
    check(Boolean(species), `${entry.zone} C++ mapping resolves a species token`);
    if (!species) continue;
    check(practiceZones.some((practice) => practice.zone === entry.zone && practice.species === species.token), `${entry.zone} server and Practice mappings match`);
}

const easternZoneTableMatch = battleLua.match(/local\s+EASTERN_KINGDOMS_ZONE_SPECIES\s*=\s*\{([\s\S]*?)\n\}/);
check(Boolean(easternZoneTableMatch), "Practice Eastern Kingdoms zone table exists");
const practiceEasternZones = easternZoneTableMatch ? [...easternZoneTableMatch[1].matchAll(/\["([^"]+)"\]\s*=\s*"([^"]+)"/g)].map((match) => ({ zone: match[1], species: match[2] })) : [];
check(practiceEasternZones.length === 29, "Practice mode maps 29 Eastern Kingdoms zones");
check(unique(practiceEasternZones.map((entry) => entry.zone)), "Practice Eastern Kingdoms zone names are unique");
check(unique(practiceEasternZones.map((entry) => entry.species)), "Practice Eastern Kingdoms species are unique");
for (const entry of practiceEasternZones) {
    const species = luaCreatureByToken.get(entry.species);
    check(Boolean(species && !species.evolutionOnly && species.zone === entry.zone), `${entry.zone} Practice mapping matches its Eastern Kingdoms family`);
}
for (const entry of cppEasternZones) {
    const species = speciesByEnum.get(entry.species);
    check(Boolean(species), `${entry.zone} C++ mapping resolves an Eastern Kingdoms species token`);
    if (!species) continue;
    check(practiceEasternZones.some((practice) => practice.zone === entry.zone && practice.species === species.token), `${entry.zone} Eastern Kingdoms server and Practice mappings match`);
}

function parsePracticeZoneTable(name) {
    const match = battleLua.match(new RegExp(`local\\s+${name}\\s*=\\s*\\{([\\s\\S]*?)\\n\\}`));
    check(Boolean(match), `${name} Practice table exists`);
    return match ? [...match[1].matchAll(/\["([^"]+)"\]\s*=\s*"([^"]+)"/g)]
        .map((row) => ({ zone: row[1], species: row[2] })) : [];
}
const practiceOutlandZones = parsePracticeZoneTable("OUTLAND_ZONE_SPECIES");
const practiceNorthrendZones = parsePracticeZoneTable("NORTHREND_ZONE_SPECIES");
check(practiceOutlandZones.length === 8, "Practice maps eight Outland common wild families");
check(practiceNorthrendZones.length === 13, "Practice maps thirteen Northrend common wild families");
for (const entry of cppOutlandZones.concat(cppNorthrendZones)) {
    const species = speciesByEnum.get(entry.species);
    const practice = practiceOutlandZones.concat(practiceNorthrendZones)
        .find((candidate) => candidate.zone === entry.zone);
    check(Boolean(species && practice && practice.species === species.token),
        `${entry.zone} server and Practice common wild mappings match`);
}

const practiceVariantMatch = battleLua.match(/local\s+ZONE_VARIANTS\s*=\s*\{([\s\S]*?)\n\}/);
check(Boolean(practiceVariantMatch), "Practice weighted wild variant table exists");
const practiceVariants = [];
if (practiceVariantMatch) {
    for (const zoneRow of practiceVariantMatch[1].matchAll(/\["([^"]+)"\]\s*=\s*\{([^\n]+)\}/g)) {
        for (const row of zoneRow[2].matchAll(/\{\s*"([^"]+)"\s*,\s*(\d+)\s*\}/g)) {
            practiceVariants.push({ zone: zoneRow[1], species: row[1], weight: Number(row[2]) });
        }
    }
}
check(practiceVariants.length === 48, "Practice parses all 48 weighted wild variants");
const rarityWeight = { uncommon: 120, rare: 25, mythic: 2 };
for (const entry of cppVariants) {
    const zone = zoneNameById.get(entry.id);
    const species = speciesByEnum.get(entry.species);
    check(Boolean(species && practiceVariants.some((candidate) => candidate.zone === zone &&
        candidate.species === species.token && candidate.weight === rarityWeight[entry.rarity])),
        `${zone} ${species ? species.token : entry.species} wild rarity matches Practice`);
}

check(/constexpr\s+uint8\s+TEAM_SIZE\s*=\s*5/.test(cpp), "Authoritative team size is capped at five");
check(/ActionKind::Swap/.test(cpp) && /ResolveSwap\(/.test(cpp), "Server resolves swaps as battle actions");
check(/if\s*\(awaiting\)[\s\S]{0,350}ResolveSwap/.test(cpp), "Forced replacement uses the immediate no-extra-attack path");
check(/battle\.ActionB\.Kind\s*=\s*ActionKind::Move[\s\S]{0,120}ResolveRound/.test(cpp),
    "Voluntary PvE swaps schedule the opponent and consume a turn");
check(/PROTOCOL_VERSION\s*=\s*7/.test(cpp), "Turn-deadline battle protocol is version 7");
check(/VERSION\s*=\s*7/.test(protocolLua) && /^# PBAT1 protocol v7/m.test(protocolMarkdown),
    "Addon parser and protocol documentation are version 7");
check(/^## Version:\s*4\.8\.5/m.test(toc), "Addon TOC advertises PocketPals 4.8.5");
check(/local\s+CAPTURE_DURATION\s*=\s*3\.60/.test(uiLua) &&
    /local\s+CAPTURE_REVEAL_AT\s*=\s*2\.75/.test(uiLua) &&
    /function\s+UI:RenderCapture\(event, elapsed\)/.test(uiLua),
    "Capture uses the staged 3.6-second presentation with a delayed reveal");
check(/CreateFrame\("Frame", nil, UIParent\)/.test(uiLua) &&
    /animation\.driver:SetScript\("OnUpdate"/.test(uiLua),
    "Battle animations continue from a UIParent driver while the PocketPals window is hidden");
check(/function\s+Controller:OnCaptureAnimationReveal\(event\)/.test(coreLua) &&
    /event\._captureRevealed\s*=\s*true/.test(coreLua) &&
    /captureRevealAlreadyPlayed/.test(coreLua),
    "Capture result feedback is delayed, idempotent, and does not double-play at battle end");
check(!/math\.mod\(/.test(coreLua + "\n" + uiLua),
    "Addon timers avoid unavailable WoW 3.3.5 math.mod calls");
check(/EffectiveManaCost\(Combatant const& unit, MoveDef const& move\)/.test(cpp) &&
    /\(\(level - 1\) \/ 2\)/.test(cpp) && /GetMoveManaCost/.test(creaturesLua),
    "Server and addon expose the same shallow two-level move-cost curve");
check(/uint32\s+BaseMana\s*=\s*40/.test(cpp) && /uint32\s+ManaPerLevel\s*=\s*4/.test(cpp) &&
    /GetOption<uint32>\("PocketPals\.ManaPerLevel",\s*4\)/.test(cpp) &&
    /mp\s*=\s*40\s*\+\s*\(growth\s*\*\s*4\)/.test(battleLua) &&
    /maxMP\s*=\s*40\s*\+\s*\(growth\s*\*\s*4\)/.test(battleLua) &&
    /Number\(maximumMP,\s*40\s*\+\s*growth\s*\*\s*4\)/.test(coreLua) &&
    /PocketPals\.BaseMana\s*=\s*40/.test(config) &&
    /PocketPals\.ManaPerLevel\s*=\s*4/.test(config) &&
    /40\s*\+\s*4\s*\*\s*\(level\s*-\s*1\)/.test(balance),
    "Server, config, Practice, fallback, and balance docs share the 40-plus-4-per-level MP curve");
check(/UPDATE\s+`mod_pocket_pals_pet`/.test(manaGrowthMigration) &&
    /`current_mana`\s*\+\s*\(GREATEST/.test(manaGrowthMigration) &&
    /\*\s*4/.test(manaGrowthMigration) && /\*\s*3/.test(manaGrowthMigration) &&
    /WHERE\s+`current_mana`\s+IS\s+NOT\s+NULL/.test(manaGrowthMigration),
    "One-time mana-growth update preserves initialized pets' absolute missing-MP deficit");
check(/profile\._loading\s*=\s*state\.expectedPets\s*>\s*0/.test(coreLua) &&
    /if profile and profile\._loading then return end/.test(uiLua),
    "Starter selection stays frozen while a multi-row profile burst is loading");
check(/TurnTimeoutSeconds\s*=\s*15/.test(cpp) && /HandleTurnTimeout\(uint32 battleId\)/.test(cpp) &&
    /SelectTimeoutMove/.test(cpp) && /ArmTurnDeadline/.test(cpp),
    "Server enforces deterministic 15-second turn deadlines");
check(/turnClock\s*=\s*nil/.test(coreLua) && /GetTurnCountdown/.test(coreLua) &&
    /RefreshTurnTimer/.test(uiLua) && /TIME EXPIRED/.test(uiLua),
    "Addon presents and gates the authoritative live turn clock");
check(/endReason/.test(protocolMarkdown) && /event\.endReason/.test(coreLua) && /"INTERRUPTED"/.test(cpp),
    "Nonlethal battle endings carry an explicit validated reason");
check(/MoveCategory\s+const\s+attackCategory\s*=\s*flail\s*\?\s*MoveCategory::Physical\s*:\s*move->Category/.test(cpp) &&
    /EffectiveAttack\(actor,\s*attackCategory\)/.test(cpp) &&
    /else\s+if\s*\(!flail\s*&&\s*move->AppliedEffect\s*!=\s*Effect::None\)/.test(cpp),
    "Flail resolves as Physical without dereferencing its intentionally null move definition");
check(/PLAYERHOOK_ON_BEFORE_TELEPORT/.test(cpp) &&
    /OnPlayerBeforeTeleport[\s\S]{0,500}GetMapId\(\)\s*==\s*mapId[\s\S]{0,250}AbortForPlayer\(player,\s*true\)/.test(cpp) &&
    /OnPlayerMapChanged[\s\S]{0,180}AbortForPlayer\(player,\s*true\)/.test(cpp),
    "Same-map and successful cross-map teleports both interrupt battles without penalizing rejected far transfers");
check(/HELLO\|\{\}\|\{\}\|\{\}\|\{\}/.test(cpp) && /battle\s*\?\s*battle->Id\s*:\s*0/.test(cpp),
    "HELLO publishes an authoritative active battle id for reconnect reconciliation");
check(/eventFrame:RegisterEvent\("PLAYER_LEAVING_WORLD"\)/.test(coreLua) &&
    /eventFrame:RegisterEvent\("PLAYER_ENTERING_WORLD"\)/.test(coreLua) &&
    /event == "PLAYER_LEAVING_WORLD"[\s\S]{0,120}Controller:OnWorldLeaving\(\)/.test(coreLua) &&
    /event == "PLAYER_ENTERING_WORLD"[\s\S]{0,120}Controller:OnWorldEntered\(\)/.test(coreLua),
    "Addon Core handles both sides of a world transition");
check(/HandleHelloBattleStatus\(ns\.Protocol\.masterEnabled and fields\[5\] or "0"\)/.test(coreLua) &&
    /local function HandleBegin[\s\S]{0,500}state\.recoveryBattleId\s*=\s*battleId/.test(coreLua) &&
    /not state\.recoveryStateReceived or not state\.recoveryTurnReceived/.test(coreLua) &&
    /state\.recoveryStateRevision ~= state\.recoveryTurnRevision/.test(coreLua) &&
    /MaybeConfirmServerBattle\(turn\.id\)/.test(coreLua) &&
    /errorCode\s*==\s*"BATTLE"[\s\S]{0,500}ClearServerBattleState/.test(coreLua) &&
    /ClearServerBattleState\("The server is restoring the active battle\.\.\.", true,[\s\S]{0,100}state\.battle and state\.battle\.practice\)/.test(coreLua),
    "Addon reconciles missed battle endings and retains recovery until TURN");
check(/local function RebindBattleMoves\(battle\)/.test(coreLua) &&
    /RebindBattleMoves\(state\.battle\)/.test(coreLua) && /RebindBattleMoves\(state\.pendingSnapshot\)/.test(coreLua),
    "Reconstructed battles adopt persisted player move loadouts from PROFILE");
check(/state\.recoveryMovesPendingSpecies[\s\S]{0,250}not state\.recoveryProfileRetried/.test(coreLua) &&
    /The active battle's move loadout could not be recovered safely/.test(coreLua),
    "Missing reconstructed move rows get one bounded PROFILE retry before reconnect");
check(/operation == "ERR" and string\.upper\(fields\[3\] or ""\) == "DISABLED"/.test(protocolLua) &&
    /elseif not self\.masterEnabled then[\s\S]{0,300}return true/.test(protocolLua),
    "Disabled HELLO or ERR state rejects delayed non-handshake server frames");
check(/CREATE TABLE IF NOT EXISTS `mod_pocket_pals_team`/.test(teamMigration) &&
    /UNIQUE KEY `uq_pocket_pals_team_species`/.test(teamMigration) &&
    /FOREIGN KEY \(`guid`, `species`\) REFERENCES `mod_pocket_pals_pet`/.test(teamMigration),
    "Team migration enforces unique owned species with pet-row cascade safety");
check(/INNER JOIN `mod_pocket_pals_pet` AS pet/.test(teamMigration) &&
    /pet\.`guid`\s*=\s*profile\.`guid`/.test(teamMigration) &&
    /pet\.`species`\s*=\s*profile\.`active_species`/.test(teamMigration),
    "Legacy team seed inserts a lead only when its owned-pet parent exists");
const capturedPersistence = (cpp.match(/void FinishCapturedBattle\(uint32 battleId\)[\s\S]*?(?=\n    void FinishBattle\()/) || [""])[0];
const capturedRosterIndex = capturedPersistence.indexOf("AppendRosterPetStates");
const capturedPetIndex = capturedPersistence.indexOf("AppendPetState");
const capturedTeamIndex = capturedPersistence.indexOf("AppendTeam");
check(capturedRosterIndex >= 0 && capturedPetIndex > capturedRosterIndex && capturedTeamIndex > capturedPetIndex,
    "Captured pet parents and roster state are persisted before FK-dependent team rows");
check(/std::array<bool,\s*256>\s+insertedSpecies/.test(cpp) &&
    /profile\.Pets\.find\(speciesKey\)\s*==\s*profile\.Pets\.end\(\)/.test(cpp) &&
    /insertedSpecies\[speciesKey\]/.test(cpp),
    "Team persistence rejects missing owned-pet parents and duplicate species before SQL");
check(/DELETE team[\s\S]*LEFT JOIN `mod_pocket_pals_pet`/.test(teamRepairMigration) &&
    /UPDATE `mod_pocket_pals_profile` AS profile/.test(teamRepairMigration) &&
    /INNER JOIN `mod_pocket_pals_pet` AS pet/.test(teamRepairMigration),
    "Idempotent team repair removes legacy orphans and seeds only valid owned leads");
check(/TEAMSET\|req\|teamSlot\|species/.test(protocolMarkdown) &&
    /ACT\|req\|battleId\|revision\|SWAP\|teamSlot/.test(protocolMarkdown) &&
    /BTEAM\|battleId\|revision/.test(protocolMarkdown) && /FORCESWAP\|battleId\|revision/.test(protocolMarkdown),
    "Protocol v7 documents persistent teams, voluntary swaps, roster snapshots, and forced replacements");
check(/current_health/.test(resourceMigration) && /current_mana/.test(resourceMigration) &&
    /ResourcesInitialized/.test(cpp) && /POTIONUSE/.test(cpp) && /OnInnkeeperHello/.test(cpp),
    "Resource migration and authoritative potion/innkeeper recovery paths exist");
check(/information_schema/.test(resourceMigration) && /pp_health_column_exists/.test(resourceMigration) &&
    /pp_mana_column_exists/.test(resourceMigration) && /PREPARE\s+pp_health_stmt/.test(resourceMigration) &&
    /PREPARE\s+pp_mana_stmt/.test(resourceMigration),
    "Resource migration is idempotent on both upgraded and clean-install schemas");
check(/revive_available_at/.test(reviveMigration) &&
    /REVIVE_COOLDOWN_SECONDS\s*=\s*180/.test(cpp) &&
    /MarkFaintedCombatants/.test(cpp) && /ReviveSecondsRemaining/.test(cpp),
    "Persistent three-minute per-Pal revive cooldown is authoritative");
check(/information_schema/.test(reviveMigration) && /pp_revive_column_exists/.test(reviveMigration) &&
    /PREPARE\s+pp_revive_stmt/.test(reviveMigration),
    "Revive cooldown migration is idempotent on both upgraded and clean-install schemas");
check(/PET\|req\|species\|level\|xp\|form\|canEvolve\|evolutionLevel\|hp\|maxHP\|mp\|maxMP/.test(protocolMarkdown) &&
    /RECOVERED\|req\|POTION/.test(protocolMarkdown) && /features\.resources/.test(protocolLua),
    "Protocol v7 publishes persistent resources and recovery capability");
check(/reviveSeconds/.test(protocolMarkdown) && /reviveReadyAt/.test(coreLua) &&
    /ReviveSecondsRemaining/.test(uiLua) && /READY TO REVIVE/.test(uiLua),
    "Collection publishes and counts down each fainted Pal's revive readiness");
check(/kind\s*=\s*"ENTRANCE"/.test(coreLua) && /event\.kind\s*==\s*"ENTRANCE"/.test(uiLua) &&
    /playerSprite:SetTexCoord\(1,\s*0,\s*0,\s*1\)/.test(uiLua) &&
    /enemySprite:SetTexCoord\(0,\s*1,\s*0,\s*1\)/.test(uiLua),
    "Addon stages battle entrances and makes both battle portraits face inward");
check(/function Controller:SetTeamSlot/.test(coreLua) && /function Controller:SwapPal/.test(coreLua) &&
    /operation == "BTEAM"/.test(coreLua) && /operation == "FORCESWAP"/.test(coreLua),
    "Addon controller implements all server team and battle-swap paths");
check(/case\s+1:\s+return\s+78;/.test(cpp) && /case\s+7:\s+return\s+145;/.test(cpp),
    "Server move progression spans 78% Basic through 145% Ultimate");
check(/name\s*=\s*"Basic"\s*,\s*powerPercent\s*=\s*78/.test(creaturesLua) &&
    /name\s*=\s*"Ultimate"\s*,\s*powerPercent\s*=\s*145/.test(creaturesLua),
    "Addon move progression matches the server's Basic and Ultimate magnitudes");
check(/function UI:RenderMoveAftershock/.test(uiLua) && /event\._visualScale/.test(uiLua) &&
    /local count = math\.min\(9, 2 \+ tier\)/.test(uiLua),
    "Move presentation scales charge density, motion, impact, and aftershock by technique tier");

const assetMap = new Map([...assetsLua.matchAll(/\b(Portrait_\w+)\s*=\s*ROOT\s*\.\.\s*"([^"]+)"/g)].map((match) => [match[1], match[2]]));
check(assetMap.size === 224, "Assets.lua maps all 224 creature portraits exactly once");
for (const creature of luaCreatureByToken.values()) {
    check(Boolean(creature.portrait && assetMap.has(creature.portrait)), `${creature.token} portrait key exists in Assets.lua`);
    if (!creature.portrait || !assetMap.has(creature.portrait)) continue;
    check(fs.existsSync(path.join(addonRoot, "Textures", assetMap.get(creature.portrait))), `${creature.token} portrait file exists`);
}

const battlefieldCatalogMatch = backgroundsLua.match(/local\s+zoneCatalog\s*=\s*\{([\s\S]*?)\n\}/);
check(Boolean(battlefieldCatalogMatch), "Battlefield zone catalog exists");
const battlefieldCatalog = battlefieldCatalogMatch
    ? [...battlefieldCatalogMatch[1].matchAll(/\["([^"]+)"\]\s*=\s*\{\s*"([^"]+)"\s*,\s*"([^"]+)"\s*\}/g)]
        .map((match) => ({ zone: match[1], continent: match[2], asset: match[3] }))
    : [];
check(battlefieldCatalog.length === 74, "Battlefield catalog maps 74 zones");
check(unique(battlefieldCatalog.map((entry) => entry.zone)), "Battlefield zone names are unique");
check(unique(battlefieldCatalog.map((entry) => entry.asset)), "Battlefield asset names are unique");
check(battlefieldCatalog.filter((entry) => entry.continent === "EasternKingdoms").length === 29,
    "Battlefield catalog maps 29 Eastern Kingdoms zones");
check(battlefieldCatalog.filter((entry) => entry.continent === "Kalimdor").length === 24,
    "Battlefield catalog maps 24 Kalimdor zones");
const outlandBattlefields = battlefieldCatalog.filter((entry) => entry.continent === "Outland");
check(outlandBattlefields.length === 8, "Battlefield catalog maps all eight Outland zones");
check(outlandBattlefields.map((entry) => entry.zone).join("|") ===
    "Hellfire Peninsula|Zangarmarsh|Terokkar Forest|Nagrand|Blade's Edge Mountains|Netherstorm|Shadowmoon Valley|Shattrath City",
    "Outland battlefield zone order and names match the 3.3.5 client");
const northrendBattlefields = battlefieldCatalog.filter((entry) => entry.continent === "Northrend");
check(northrendBattlefields.length === 13, "Battlefield catalog maps all thirteen Northrend root zones");
check(northrendBattlefields.map((entry) => entry.zone).join("|") ===
    "Borean Tundra|Crystalsong Forest|Dragonblight|Grizzly Hills|Howling Fjord|Icecrown|Sholazar Basin|The Storm Peaks|The Frozen Sea|Wintergrasp|Zul'Drak|Hrothgar's Landing|Dalaran",
    "Northrend battlefield zone order and names match the 3.3.5 AreaTable");

const wildLevelRangeMatch = backgroundsLua.match(/local\s+wildLevelRanges\s*=\s*\{([\s\S]*?)\n\}/);
check(Boolean(wildLevelRangeMatch), "Practice wild-level range table exists");
const practiceZoneLevels = wildLevelRangeMatch
    ? [...wildLevelRangeMatch[1].matchAll(/\["([^"]+)"\]\s*=\s*\{\s*(\d+)\s*,\s*(\d+)\s*\}/g)]
        .map((match) => ({ zone: match[1], min: Number(match[2]), max: Number(match[3]) }))
    : [];
check(practiceZoneLevels.length === 74, "Practice parses 74 zone level ranges");
check(unique(practiceZoneLevels.map((entry) => entry.zone)), "Practice zone level names are unique");
check(practiceZoneLevels.every((entry) => entry.min >= 1 && entry.min <= entry.max && entry.max <= 80),
    "Every Practice zone level range is ordered within levels 1-80");
check(battlefieldCatalog.every((battlefield) => practiceZoneLevels.some((entry) => entry.zone === battlefield.zone)),
    "Every battlefield zone has a Practice wild-level range");
check(practiceZoneLevels.every((entry) => battlefieldCatalog.some((battlefield) => battlefield.zone === entry.zone)),
    "Practice wild-level ranges contain no non-battlefield zones");
for (const entry of cppZoneLevels) {
    const practice = practiceZoneLevels.find((candidate) => candidate.zone === entry.zone);
    check(Boolean(practice), `${entry.zone} C++ level range exists in Practice`);
    if (practice) check(practice.min === entry.min && practice.max === entry.max,
        `${entry.zone} server and Practice level ranges match`);
}
check(/mode\s*==\s*"WILD"\s+and\s+RandomWildLevel\(playerLevel\)/.test(battleLua),
    "Practice wild starts use the zone-level roller");
const documentedZoneLevels = [...zoneLevelsMarkdown.matchAll(/^\|\s*([^|]+?)\s*\|\s*(\d+)(?:-(\d+))?\s*\|\s*$/gm)]
    .map((match) => ({ zone: match[1].trim(), min: Number(match[2]), max: Number(match[3] || match[2]) }));
check(documentedZoneLevels.length === 74, "ZONE_LEVELS.md documents all 74 zone ranges");
check(unique(documentedZoneLevels.map((entry) => entry.zone)), "Documented zone level names are unique");
for (const entry of practiceZoneLevels) {
    const documented = documentedZoneLevels.find((candidate) => candidate.zone === entry.zone);
    check(Boolean(documented), `${entry.zone} level range is documented`);
    if (documented) check(documented.min === entry.min && documented.max === entry.max,
        `${entry.zone} documentation matches the runtime range`);
}
for (const entry of battlefieldCatalog) {
    check(fs.existsSync(path.join(battlefieldsRoot, `Battlefield_${entry.asset}.tga`)),
        `${entry.zone} battlefield file exists`);
}

const outlandAssetNames = [...outlandBattlefields.map((entry) => entry.asset), "Outland"];
for (const asset of outlandAssetNames) {
    const file = path.join(battlefieldsRoot, `Battlefield_${asset}.tga`);
    check(fs.existsSync(file), `${asset} Outland battlefield asset exists`);
    if (!fs.existsSync(file)) continue;
    const header = fs.readFileSync(file).subarray(0, 18);
    check(header.length === 18, `${asset} Outland battlefield has a complete TGA header`);
    if (header.length !== 18) continue;
    check(header.readUInt16LE(12) === 1024 && header.readUInt16LE(14) === 512,
        `${asset} Outland battlefield is 1024x512`);
    check(header[2] === 2 && header[16] === 24,
        `${asset} Outland battlefield is opaque uncompressed 24-bit TrueColor TGA`);
}

const northrendAssetNames = [...northrendBattlefields.map((entry) => entry.asset), "Northrend"];
for (const asset of northrendAssetNames) {
    const file = path.join(battlefieldsRoot, `Battlefield_${asset}.tga`);
    check(fs.existsSync(file), `${asset} Northrend battlefield asset exists`);
    if (!fs.existsSync(file)) continue;
    const header = fs.readFileSync(file).subarray(0, 18);
    check(header.length === 18, `${asset} Northrend battlefield has a complete TGA header`);
    if (header.length !== 18) continue;
    check(header.readUInt16LE(12) === 1024 && header.readUInt16LE(14) === 512,
        `${asset} Northrend battlefield is 1024x512`);
    check(header[2] === 2 && header[16] === 24,
        `${asset} Northrend battlefield is opaque uncompressed 24-bit TrueColor TGA`);
}

const battlefieldFallbackMatch = backgroundsLua.match(/local\s+fallbackZones\s*=\s*\{([\s\S]*?)\n\}/);
check(Boolean(battlefieldFallbackMatch), "Battlefield instance fallback catalog exists");
const battlefieldFallbacks = battlefieldFallbackMatch
    ? [...battlefieldFallbackMatch[1].matchAll(/\["([^"]+)"\]\s*=\s*"([^"]+)"/g)]
        .map((match) => ({ zone: match[1], continent: match[2] }))
    : [];
check(battlefieldFallbacks.length === 82, "Battlefield catalog maps 82 known instance and battleground fallbacks");
check(unique(battlefieldFallbacks.map((entry) => entry.zone)), "Battlefield fallback zone names are unique");
check(battlefieldFallbacks.every((entry) => ["EasternKingdoms", "Kalimdor", "Outland", "Northrend"].includes(entry.continent)),
    "Every battlefield fallback uses a supported continent");
check(battlefieldFallbacks.every((entry) => fs.existsSync(path.join(battlefieldsRoot, `Battlefield_${entry.continent}.tga`))),
    "Every battlefield fallback continent asset exists");
const requiredNorthrendFallbacks = [
    "Utgarde Keep", "Utgarde Pinnacle", "The Nexus", "The Oculus", "Azjol-Nerub",
    "Ahn'kahet: The Old Kingdom", "Drak'Tharon Keep", "Gundrak", "The Violet Hold",
    "Halls of Stone", "Halls of Lightning", "Trial of the Champion", "The Forge of Souls",
    "Pit of Saron", "Halls of Reflection", "Naxxramas", "The Obsidian Sanctum",
    "The Eye of Eternity", "Vault of Archavon", "Ulduar", "Trial of the Crusader",
    "Icecrown Citadel", "The Ruby Sanctum", "Strand of the Ancients", "Isle of Conquest",
    "Dalaran Arena", "Dalaran Sewers"
];
const northrendFallbacks = battlefieldFallbacks.filter((entry) => entry.continent === "Northrend");
check(northrendFallbacks.length === requiredNorthrendFallbacks.length,
    "Battlefield catalog maps all 27 Northrend instance and battleground fallbacks");
check(requiredNorthrendFallbacks.every((zone) => northrendFallbacks.some((entry) => entry.zone === zone)),
    "Northrend fallback names match the supported 3.3.5 instances and battlegrounds");

const practiceProfileKeys = new Set();
for (const match of battleLua.matchAll(/(?:profile|actorProfile|targetProfile)\.([A-Za-z_]\w*)/g)) practiceProfileKeys.add(match[1]);
for (const creature of luaCreatureByToken.values()) {
    const profileMatch = creature.body.match(/\bprofile\s*=\s*\{([^\n]+)\}/);
    if (!profileMatch) continue;
    for (const match of profileMatch[1].matchAll(/\b([A-Za-z_]\w*)\s*=/g)) {
        check(practiceProfileKeys.has(match[1]), `${creature.token} passive key ${match[1]} is implemented in Practice mode`);
    }
}

if (failures.length) {
    console.error(`PocketPals content validation failed: ${failures.length} of ${checks.length} checks failed.`);
    for (const failure of failures) console.error(`- ${failure}`);
    process.exit(1);
}

console.log(`PocketPals content validation passed (${checks.length} checks).`);
console.log("Moves: 261 server + 3 practice utilities");
console.log("Species: 78 collectible + 146 evolved = 224");
console.log("Kalimdor: 24 zone families, 48 evolution stages, 72 portraits");
console.log("Eastern Kingdoms: 29 zone families, 58 evolution stages, 87 portraits");
console.log("Battlefields: 74 mapped zones + 4 continent fallbacks");
console.log("Wild levels: 74 server-authoritative zone ranges with Practice parity");
console.log("Wild rarity: 74 common zone anchors + 48 weighted variants; all 78 base species assigned");
console.log("Teams: five persistent slots with voluntary and forced battle swaps");
console.log("Move progression: Basic 78% through Ultimate 145% with tiered VFX");
