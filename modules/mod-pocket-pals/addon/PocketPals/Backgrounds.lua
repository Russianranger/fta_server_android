local ADDON_NAME, ns = ...

-- PocketPals battlefields use the player's real outdoor zone, not the sub-zone.
-- This keeps a battle visually stable while moving between named landmarks inside
-- the same zone and avoids touching the World Map state to discover a continent.
local ROOT = "Interface\\AddOns\\PocketPals\\Textures\\Battlefields\\"

local zoneCatalog = {
    -- Eastern Kingdoms
    ["Alterac Mountains"] = { "EasternKingdoms", "AlteracMountains" },
    ["Arathi Highlands"] = { "EasternKingdoms", "ArathiHighlands" },
    ["Badlands"] = { "EasternKingdoms", "Badlands" },
    ["Blasted Lands"] = { "EasternKingdoms", "BlastedLands" },
    ["Burning Steppes"] = { "EasternKingdoms", "BurningSteppes" },
    ["Deadwind Pass"] = { "EasternKingdoms", "DeadwindPass" },
    ["Dun Morogh"] = { "EasternKingdoms", "DunMorogh" },
    ["Duskwood"] = { "EasternKingdoms", "Duskwood" },
    ["Eastern Plaguelands"] = { "EasternKingdoms", "EasternPlaguelands" },
    ["Elwynn Forest"] = { "EasternKingdoms", "ElwynnForest" },
    ["Eversong Woods"] = { "EasternKingdoms", "EversongWoods" },
    ["Ghostlands"] = { "EasternKingdoms", "Ghostlands" },
    ["Hillsbrad Foothills"] = { "EasternKingdoms", "HillsbradFoothills" },
    ["Isle of Quel'Danas"] = { "EasternKingdoms", "IsleOfQuelDanas" },
    ["Loch Modan"] = { "EasternKingdoms", "LochModan" },
    ["Redridge Mountains"] = { "EasternKingdoms", "RedridgeMountains" },
    ["Searing Gorge"] = { "EasternKingdoms", "SearingGorge" },
    ["Silverpine Forest"] = { "EasternKingdoms", "SilverpineForest" },
    ["Stranglethorn Vale"] = { "EasternKingdoms", "StranglethornVale" },
    ["Swamp of Sorrows"] = { "EasternKingdoms", "SwampOfSorrows" },
    ["The Hinterlands"] = { "EasternKingdoms", "TheHinterlands" },
    ["Tirisfal Glades"] = { "EasternKingdoms", "TirisfalGlades" },
    ["Western Plaguelands"] = { "EasternKingdoms", "WesternPlaguelands" },
    ["Westfall"] = { "EasternKingdoms", "Westfall" },
    ["Wetlands"] = { "EasternKingdoms", "Wetlands" },

    -- Kalimdor
    ["Ashenvale"] = { "Kalimdor", "Ashenvale" },
    ["Azshara"] = { "Kalimdor", "Azshara" },
    ["Azuremyst Isle"] = { "Kalimdor", "AzuremystIsle" },
    ["Bloodmyst Isle"] = { "Kalimdor", "BloodmystIsle" },
    ["Darkshore"] = { "Kalimdor", "Darkshore" },
    ["Desolace"] = { "Kalimdor", "Desolace" },
    ["Durotar"] = { "Kalimdor", "Durotar" },
    ["Dustwallow Marsh"] = { "Kalimdor", "DustwallowMarsh" },
    ["Felwood"] = { "Kalimdor", "Felwood" },
    ["Feralas"] = { "Kalimdor", "Feralas" },
    ["Moonglade"] = { "Kalimdor", "Moonglade" },
    ["Mulgore"] = { "Kalimdor", "Mulgore" },
    ["Silithus"] = { "Kalimdor", "Silithus" },
    ["Stonetalon Mountains"] = { "Kalimdor", "StonetalonMountains" },
    ["Tanaris"] = { "Kalimdor", "Tanaris" },
    ["Teldrassil"] = { "Kalimdor", "Teldrassil" },
    ["The Barrens"] = { "Kalimdor", "TheBarrens" },
    ["Thousand Needles"] = { "Kalimdor", "ThousandNeedles" },
    ["Un'Goro Crater"] = { "Kalimdor", "UnGoroCrater" },
    ["Winterspring"] = { "Kalimdor", "Winterspring" },

    -- Outland
    ["Hellfire Peninsula"] = { "Outland", "HellfirePeninsula" },
    ["Zangarmarsh"] = { "Outland", "Zangarmarsh" },
    ["Terokkar Forest"] = { "Outland", "TerokkarForest" },
    ["Nagrand"] = { "Outland", "Nagrand" },
    ["Blade's Edge Mountains"] = { "Outland", "BladesEdgeMountains" },
    ["Netherstorm"] = { "Outland", "Netherstorm" },
    ["Shadowmoon Valley"] = { "Outland", "ShadowmoonValley" },
    ["Shattrath City"] = { "Outland", "ShattrathCity" },

    -- Northrend root zones reported by the 3.3.5 AreaTable.
    ["Borean Tundra"] = { "Northrend", "BoreanTundra" },
    ["Crystalsong Forest"] = { "Northrend", "CrystalsongForest" },
    ["Dragonblight"] = { "Northrend", "Dragonblight" },
    ["Grizzly Hills"] = { "Northrend", "GrizzlyHills" },
    ["Howling Fjord"] = { "Northrend", "HowlingFjord" },
    ["Icecrown"] = { "Northrend", "Icecrown" },
    ["Sholazar Basin"] = { "Northrend", "SholazarBasin" },
    ["The Storm Peaks"] = { "Northrend", "TheStormPeaks" },
    ["The Frozen Sea"] = { "Northrend", "TheFrozenSea" },
    ["Wintergrasp"] = { "Northrend", "Wintergrasp" },
    ["Zul'Drak"] = { "Northrend", "ZulDrak" },
    ["Hrothgar's Landing"] = { "Northrend", "HrothgarsLanding" },
    ["Dalaran"] = { "Northrend", "Dalaran" },

    -- Capital zones reported by the 3.3.5 client.
    ["Stormwind City"] = { "EasternKingdoms", "StormwindCity" },
    ["Ironforge"] = { "EasternKingdoms", "Ironforge" },
    ["Undercity"] = { "EasternKingdoms", "Undercity" },
    ["Silvermoon City"] = { "EasternKingdoms", "SilvermoonCity" },
    ["Darnassus"] = { "Kalimdor", "Darnassus" },
    ["Orgrimmar"] = { "Kalimdor", "Orgrimmar" },
    ["Thunder Bluff"] = { "Kalimdor", "ThunderBluff" },
    ["The Exodar"] = { "Kalimdor", "TheExodar" },
}

-- Practice mode mirrors the server's player-facing 3.3.5 questing bands.
-- The server remains authoritative outside Practice; keeping this table beside
-- the battlefield catalog lets validation prove that every visual zone has one
-- and only one wild-level range.
local wildLevelRanges = {
    -- Eastern Kingdoms
    ["Alterac Mountains"] = { 30, 40 },
    ["Arathi Highlands"] = { 30, 40 },
    ["Badlands"] = { 35, 45 },
    ["Blasted Lands"] = { 45, 55 },
    ["Burning Steppes"] = { 50, 58 },
    ["Deadwind Pass"] = { 50, 60 },
    ["Dun Morogh"] = { 1, 10 },
    ["Duskwood"] = { 20, 30 },
    ["Eastern Plaguelands"] = { 53, 60 },
    ["Elwynn Forest"] = { 1, 10 },
    ["Eversong Woods"] = { 1, 10 },
    ["Ghostlands"] = { 10, 20 },
    ["Hillsbrad Foothills"] = { 20, 30 },
    ["Isle of Quel'Danas"] = { 70, 70 },
    ["Loch Modan"] = { 10, 20 },
    ["Redridge Mountains"] = { 15, 25 },
    ["Searing Gorge"] = { 43, 50 },
    ["Silverpine Forest"] = { 10, 20 },
    ["Stranglethorn Vale"] = { 30, 45 },
    ["Swamp of Sorrows"] = { 35, 45 },
    ["The Hinterlands"] = { 40, 50 },
    ["Tirisfal Glades"] = { 1, 10 },
    ["Western Plaguelands"] = { 51, 58 },
    ["Westfall"] = { 10, 20 },
    ["Wetlands"] = { 20, 30 },
    ["Stormwind City"] = { 1, 10 },
    ["Ironforge"] = { 1, 10 },
    ["Undercity"] = { 1, 10 },
    ["Silvermoon City"] = { 1, 10 },

    -- Kalimdor
    ["Ashenvale"] = { 18, 30 },
    ["Azshara"] = { 45, 55 },
    ["Azuremyst Isle"] = { 1, 10 },
    ["Bloodmyst Isle"] = { 10, 20 },
    ["Darkshore"] = { 10, 20 },
    ["Desolace"] = { 30, 40 },
    ["Durotar"] = { 1, 10 },
    ["Dustwallow Marsh"] = { 35, 45 },
    ["Felwood"] = { 48, 55 },
    ["Feralas"] = { 40, 50 },
    ["Moonglade"] = { 46, 60 },
    ["Mulgore"] = { 1, 10 },
    ["Silithus"] = { 55, 60 },
    ["Stonetalon Mountains"] = { 15, 27 },
    ["Tanaris"] = { 40, 50 },
    ["Teldrassil"] = { 1, 10 },
    ["The Barrens"] = { 10, 25 },
    ["Thousand Needles"] = { 25, 35 },
    ["Un'Goro Crater"] = { 48, 55 },
    ["Winterspring"] = { 55, 60 },
    ["Darnassus"] = { 1, 10 },
    ["Orgrimmar"] = { 1, 10 },
    ["Thunder Bluff"] = { 1, 10 },
    ["The Exodar"] = { 1, 10 },

    -- Outland
    ["Hellfire Peninsula"] = { 58, 63 },
    ["Zangarmarsh"] = { 60, 64 },
    ["Terokkar Forest"] = { 62, 65 },
    ["Nagrand"] = { 64, 67 },
    ["Blade's Edge Mountains"] = { 65, 68 },
    ["Netherstorm"] = { 67, 70 },
    ["Shadowmoon Valley"] = { 67, 70 },
    ["Shattrath City"] = { 58, 70 },

    -- Northrend
    ["Borean Tundra"] = { 68, 72 },
    ["Crystalsong Forest"] = { 77, 80 },
    ["Dragonblight"] = { 71, 74 },
    ["Grizzly Hills"] = { 73, 75 },
    ["Howling Fjord"] = { 68, 72 },
    ["Icecrown"] = { 77, 80 },
    ["Sholazar Basin"] = { 76, 78 },
    ["The Storm Peaks"] = { 77, 80 },
    ["The Frozen Sea"] = { 68, 80 },
    ["Wintergrasp"] = { 77, 80 },
    ["Zul'Drak"] = { 74, 77 },
    ["Hrothgar's Landing"] = { 80, 80 },
    ["Dalaran"] = { 74, 80 },
}

local aliases = {
    -- Later client data sometimes supplies the split Cataclysm names even when
    -- the playable world remains the 3.3.5 map.
    ["Northern Stranglethorn"] = "Stranglethorn Vale",
    ["The Cape of Stranglethorn"] = "Stranglethorn Vale",
    ["Exodar"] = "The Exodar",
    ["Shattrath"] = "Shattrath City",
    ["Frozen Sea"] = "The Frozen Sea",
    ["Icecrown Glacier"] = "Icecrown",
    ["Dalaran City"] = "Dalaran",
}

-- Known instances and battlegrounds use a continent-specific fallback. Truly
-- unknown or custom zones retain the universal field.
local fallbackZones = {
    -- Eastern Kingdoms
    ["Blackrock Depths"] = "EasternKingdoms",
    ["Blackrock Spire"] = "EasternKingdoms",
    ["Blackwing Lair"] = "EasternKingdoms",
    ["Molten Core"] = "EasternKingdoms",
    ["The Deadmines"] = "EasternKingdoms",
    ["The Stockade"] = "EasternKingdoms",
    ["Gnomeregan"] = "EasternKingdoms",
    ["Scarlet Monastery"] = "EasternKingdoms",
    ["Scholomance"] = "EasternKingdoms",
    ["Stratholme"] = "EasternKingdoms",
    ["The Temple of Atal'Hakkar"] = "EasternKingdoms",
    ["Sunken Temple"] = "EasternKingdoms",
    ["Zul'Gurub"] = "EasternKingdoms",
    ["Karazhan"] = "EasternKingdoms",
    ["Zul'Aman"] = "EasternKingdoms",
    ["Magisters' Terrace"] = "EasternKingdoms",
    ["Sunwell Plateau"] = "EasternKingdoms",
    ["Alterac Valley"] = "EasternKingdoms",
    ["Arathi Basin"] = "EasternKingdoms",

    -- Kalimdor
    ["Blackfathom Deeps"] = "Kalimdor",
    ["Wailing Caverns"] = "Kalimdor",
    ["Razorfen Kraul"] = "Kalimdor",
    ["Razorfen Downs"] = "Kalimdor",
    ["Maraudon"] = "Kalimdor",
    ["Dire Maul"] = "Kalimdor",
    ["Zul'Farrak"] = "Kalimdor",
    ["Onyxia's Lair"] = "Kalimdor",
    ["Ruins of Ahn'Qiraj"] = "Kalimdor",
    ["Temple of Ahn'Qiraj"] = "Kalimdor",
    ["The Black Morass"] = "Kalimdor",
    ["Old Hillsbrad Foothills"] = "Kalimdor",
    ["Hyjal Summit"] = "Kalimdor",
    ["Warsong Gulch"] = "Kalimdor",

    -- Outland
    ["Hellfire Citadel"] = "Outland",
    ["Hellfire Ramparts"] = "Outland",
    ["The Blood Furnace"] = "Outland",
    ["The Shattered Halls"] = "Outland",
    ["Magtheridon's Lair"] = "Outland",
    ["Coilfang Reservoir"] = "Outland",
    ["The Slave Pens"] = "Outland",
    ["The Underbog"] = "Outland",
    ["The Steamvault"] = "Outland",
    ["Serpentshrine Cavern"] = "Outland",
    ["Auchindoun"] = "Outland",
    ["Mana-Tombs"] = "Outland",
    ["Auchenai Crypts"] = "Outland",
    ["Sethekk Halls"] = "Outland",
    ["Shadow Labyrinth"] = "Outland",
    ["Gruul's Lair"] = "Outland",
    ["The Mechanar"] = "Outland",
    ["The Botanica"] = "Outland",
    ["The Arcatraz"] = "Outland",
    ["Tempest Keep"] = "Outland",
    ["The Eye"] = "Outland",
    ["Black Temple"] = "Outland",

    -- Northrend
    ["Utgarde Keep"] = "Northrend",
    ["Utgarde Pinnacle"] = "Northrend",
    ["The Nexus"] = "Northrend",
    ["The Oculus"] = "Northrend",
    ["Azjol-Nerub"] = "Northrend",
    ["Ahn'kahet: The Old Kingdom"] = "Northrend",
    ["Drak'Tharon Keep"] = "Northrend",
    ["Gundrak"] = "Northrend",
    ["The Violet Hold"] = "Northrend",
    ["Halls of Stone"] = "Northrend",
    ["Halls of Lightning"] = "Northrend",
    ["Trial of the Champion"] = "Northrend",
    ["The Forge of Souls"] = "Northrend",
    ["Pit of Saron"] = "Northrend",
    ["Halls of Reflection"] = "Northrend",
    ["Naxxramas"] = "Northrend",
    ["The Obsidian Sanctum"] = "Northrend",
    ["The Eye of Eternity"] = "Northrend",
    ["Vault of Archavon"] = "Northrend",
    ["Ulduar"] = "Northrend",
    ["Trial of the Crusader"] = "Northrend",
    ["Icecrown Citadel"] = "Northrend",
    ["The Ruby Sanctum"] = "Northrend",
    ["Strand of the Ancients"] = "Northrend",
    ["Isle of Conquest"] = "Northrend",
    ["Dalaran Arena"] = "Northrend",
    ["Dalaran Sewers"] = "Northrend",
}

local function NormalizeZoneName(value)
    value = string.lower(tostring(value or ""))
    value = string.gsub(value, "[%p%s]+", "")
    return value
end

local zoneLookup = {}
for displayName, entry in pairs(zoneCatalog) do
    local levelRange = wildLevelRanges[displayName]
    zoneLookup[NormalizeZoneName(displayName)] = {
        displayName = displayName,
        continent = entry[1],
        asset = entry[2],
        minWildLevel = levelRange and levelRange[1],
        maxWildLevel = levelRange and levelRange[2],
    }
end

for alias, canonical in pairs(aliases) do
    zoneLookup[NormalizeZoneName(alias)] = zoneLookup[NormalizeZoneName(canonical)]
end

local fallbackLookup = {}
for displayName, continent in pairs(fallbackZones) do
    fallbackLookup[NormalizeZoneName(displayName)] = continent
end

ns.BattlefieldZoneCatalog = zoneCatalog
ns.WildLevelRanges = wildLevelRanges

function ns.GetWildLevelRange(zoneName)
    local reportedZone = zoneName
    if not reportedZone or reportedZone == "" then
        reportedZone = (GetRealZoneText and GetRealZoneText()) or (GetZoneText and GetZoneText()) or ""
    end

    local entry = zoneLookup[NormalizeZoneName(reportedZone)]
    if not entry or not entry.minWildLevel or not entry.maxWildLevel then
        return nil
    end
    return entry.minWildLevel, entry.maxWildLevel, entry.displayName
end

function ns.GetBattlefieldBackground(zoneName)
    local reportedZone = zoneName
    if not reportedZone or reportedZone == "" then
        reportedZone = (GetRealZoneText and GetRealZoneText()) or (GetZoneText and GetZoneText()) or ""
    end

    local entry = zoneLookup[NormalizeZoneName(reportedZone)]
    if entry then
        return ROOT .. "Battlefield_" .. entry.asset .. ".tga", entry.displayName, entry.continent, "zone"
    end

    local continent = fallbackLookup[NormalizeZoneName(reportedZone)]
    if continent then
        return ROOT .. "Battlefield_" .. continent .. ".tga", tostring(reportedZone), continent, "continent"
    end

    return ns.GetAsset("Battlefield"), tostring(reportedZone or "Unknown"), nil, "default"
end

local eventFrame = CreateFrame("Frame")
eventFrame:RegisterEvent("PLAYER_ENTERING_WORLD")
eventFrame:RegisterEvent("ZONE_CHANGED_NEW_AREA")
eventFrame:RegisterEvent("ZONE_CHANGED")
eventFrame:RegisterEvent("ZONE_CHANGED_INDOORS")
eventFrame:SetScript("OnEvent", function()
    if ns.UI and ns.UI.RefreshBattlefieldBackground then
        ns.UI:RefreshBattlefieldBackground()
    end
end)
