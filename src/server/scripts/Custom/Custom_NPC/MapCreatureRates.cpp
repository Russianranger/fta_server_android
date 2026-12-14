#include "MapCreatureRates.h"
#include "Config.h"
#include "Log.h"
#include "ScriptMgr.h"
#include "World.h"
#include "StringConvert.h"

#include <cmath>
#include <mutex>

using std::string;

namespace
{
    struct MapKey
    {
        uint32 id;
        char const* confKey;
        char const* niceName;
        float defaultHp = 1.0f;
        float defaultOutput = 1.0f;
    };

    // Non-test, non-transport maps
    static constexpr MapKey s_maps[] =
    {
        { 0,   "EasternKingdoms",       "Eastern Kingdoms" },
        { 1,   "Kalimdor",              "Kalimdor" },
        { 30,  "AlteracValley",         "Alterac Valley" },
        { 33,  "ShadowfangKeep",        "Shadowfang Keep" },
        { 34,  "StormwindStockade",     "Stormwind Stockade" },
        { 35,  "StormwindPrisonUnused", "<unused>StormwindPrison" },
        { 36,  "Deadmines",             "Deadmines" },
        { 37,  "AzsharaCrater",         "Azshara Crater" },
        { 43,  "WailingCaverns",        "Wailing Caverns" },
        { 44,  "MonasteryUnused",       "<unused> Monastery" },
        { 47,  "RazorfenKraul",         "Razorfen Kraul" },
        { 48,  "BlackfathomDeeps",      "Blackfathom Deeps" },
        { 70,  "Uldaman",               "Uldaman" },
        { 90,  "Gnomeregan",            "Gnomeregan" },
        { 109, "SunkenTemple",          "Sunken Temple" },
        { 129, "RazorfenDowns",         "Razorfen Downs" },
        { 169, "EmeraldDream",          "Emerald Dream" },
        { 189, "ScarletMonastery",      "Scarlet Monastery" },
        { 209, "ZulFarrak",             "Zul'Farrak" },
        { 229, "BlackrockSpire",        "Blackrock Spire" },
        { 230, "BlackrockDepths",       "Blackrock Depths" },
        { 249, "OnyxiasLair",           "Onyxia's Lair" },
        { 269, "OpeningOfTheDarkPortal","Opening of the Dark Portal" },
        { 289, "Scholomance",           "Scholomance" },
        { 309, "ZulGurub",              "Zul'Gurub" },
        { 329, "Stratholme",            "Stratholme" },
        { 349, "Maraudon",              "Maraudon" },
        { 369, "DeeprunTram",           "Deeprun Tram" },
        { 389, "RagefireChasm",         "Ragefire Chasm" },
        { 409, "MoltenCore",            "Molten Core" },
        { 429, "DireMaul",              "Dire Maul" },
        { 449, "AlliancePVPBarracks",   "Alliance PVP Barracks" },
        { 450, "HordePVPBarracks",      "Horde PVP Barracks" },
        { 469, "BlackwingLair",         "Blackwing Lair" },
        { 489, "WarsongGulch",          "Warsong Gulch" },
        { 509, "RuinsOfAhnQiraj",       "Ruins of Ahn'Qiraj" },
        { 529, "ArathiBasin",           "Arathi Basin" },
        { 530, "Outland",               "Outland" },
        { 531, "AhnQirajTemple",        "Ahn'Qiraj Temple" },
        { 532, "Karazhan",              "Karazhan" },
        { 533, "Naxxramas",             "Naxxramas" },
        { 534, "BattleForMountHyjal",   "The Battle for Mount Hyjal" },
        { 540, "ShatteredHalls",        "Hellfire Citadel: The Shattered Halls" },
        { 542, "BloodFurnace",          "Hellfire Citadel: The Blood Furnace" },
        { 543, "HellfireRamparts",      "Hellfire Citadel: Ramparts" },
        { 544, "MagtheridonsLair",      "Magtheridon's Lair" },
        { 545, "Steamvault",            "Coilfang: The Steamvault" },
        { 546, "Underbog",              "Coilfang: The Underbog" },
        { 547, "SlavePens",             "Coilfang: The Slave Pens" },
        { 548, "SerpentshrineCavern",   "Coilfang: Serpentshrine Cavern" },
        { 550, "TempestKeep",           "Tempest Keep" },
        { 552, "Arcatraz",              "Tempest Keep: The Arcatraz" },
        { 553, "Botanica",              "Tempest Keep: The Botanica" },
        { 554, "Mechanar",              "Tempest Keep: The Mechanar" },
        { 555, "ShadowLabyrinth",       "Auchindoun: Shadow Labyrinth" },
        { 556, "SethekkHalls",          "Auchindoun: Sethekk Halls" },
        { 557, "ManaTombs",             "Auchindoun: Mana-Tombs" },
        { 558, "AuchenaiCrypts",        "Auchindoun: Auchenai Crypts" },
        { 559, "NagrandArena",          "Nagrand Arena" },
        { 560, "EscapeFromDurnholde",   "The Escape From Durnholde" },
        { 562, "BladesEdgeArena",       "Blade's Edge Arena" },
        { 564, "BlackTemple",           "Black Temple" },
        { 565, "GruulsLair",            "Gruul's Lair" },
        { 566, "EyeOfTheStorm",         "Eye of the Storm" },
        { 568, "ZulAman",               "Zul'Aman" },
        { 571, "Northrend",             "Northrend" },
        { 572, "RuinsOfLordaeron",      "Ruins of Lordaeron" },
        { 574, "UtgardeKeep",           "Utgarde Keep" },
        { 575, "UtgardePinnacle",       "Utgarde Pinnacle" },
        { 576, "TheNexus",              "The Nexus" },
        { 578, "TheOculus",             "The Oculus" },
        { 580, "TheSunwell",            "The Sunwell" },
        { 585, "MagistersTerrace",      "Magister's Terrace" },
        { 595, "CullingOfStratholme",   "The Culling of Stratholme" },
        { 598, "SunwellFixUnused",      "Sunwell Fix (Unused)" },
        { 599, "HallsOfStone",          "Halls of Stone" },
        { 600, "DrakTharonKeep",        "Drak'Tharon Keep" },
        { 601, "AzjolNerub",            "Azjol-Nerub" },
        { 602, "HallsOfLightning",      "Halls of Lightning" },
        { 603, "Ulduar",                "Ulduar" },
        { 604, "Gundrak",               "Gundrak" },
        { 607, "StrandOfTheAncients",   "Strand of the Ancients" },
        { 608, "VioletHold",            "Violet Hold" },
        { 609, "EbonHold",              "Ebon Hold" },
        { 615, "ObsidianSanctum",       "The Obsidian Sanctum" },
        { 616, "EyeOfEternity",         "The Eye of Eternity" },
        { 617, "DalaranSewers",         "Dalaran Sewers" },
        { 618, "RingOfValor",           "The Ring of Valor" },
        { 619, "AhnkahetOldKingdom",    "Ahn'kahet: The Old Kingdom" },
        { 624, "VaultOfArchavon",       "Vault of Archavon" },
        { 628, "IsleOfConquest",        "Isle of Conquest" },
        { 631, "IcecrownCitadel",       "Icecrown Citadel" },
        { 632, "ForgeOfSouls",          "The Forge of Souls" },
        { 649, "TrialOfTheCrusader",    "Trial of the Crusader" },
        { 650, "TrialOfTheChampion",    "Trial of the Champion" },
        { 658, "PitOfSaron",            "Pit of Saron" },
        { 668, "HallsOfReflection",     "Halls of Reflection" },
        { 723, "Stormwind",             "Stormwind" },
        { 724, "RubySanctum",           "The Ruby Sanctum" },
        { 901, "BattleForTheDarkPortal", "Battle for the Dark Portal", 1.2f, 1.1f },
        { 902, "DarkPortalVanguard",     "Dark Portal Vanguard", 1.0f, 1.0f },
        { 903, "HallOfThanes",           "Hall of Thanes" },
        { 939, "WellOfEternity",         "Well of Eternity" },
    };

    static constexpr char const* RANK_NAMES[MapCreatureRates::RANKS] =
    { "Normal", "Elite", "RareElite", "WorldBoss", "Rare" };

    static constexpr char const* KIND_NAMES[MapCreatureRates::KINDS] =
    { "HP", "Damage", "SpellDamage" };

    static constexpr char const* CFG_PREFIX = "Rate.Creature.Map.";
}

MapCreatureRates& MapCreatureRates::Instance()
{
    static MapCreatureRates s;
    return s;
}

MapCreatureRates::MapCreatureRates() : _rates{}, _enabled(true)
{
    // OnAfterConfigLoad owns the first load. Loading here as well duplicates all
    // config parsing and logging during startup.
}

void MapCreatureRates::Reload()
{
    // A config reload can overlap map-update threads. Keep readers on either the
    // complete old table or the complete new table, never a partially reset one.
    std::unique_lock<std::shared_mutex> lock(_ratesMutex);

    // Zero is reserved for creature state that has never been prepared.
    if (++_configSerial == 0)
        ++_configSerial;

    // refresh toggle
    _enabled = sConfigMgr->GetOption<bool>("Mcr.Enable", true);
    if (!_enabled)
    {
        // Reset all rates to 1.0 and announce
        for (auto& mr : _rates) mr = MapRates{};
        LOG_INFO("server.loading", "MapCreatureRates (module): disabled (Mcr.Enable=0) - skipping rates load.");
        return;
    }

    for (auto& mr : _rates) mr = MapRates{};
    LoadFromConfig();
}

void MapCreatureRates::NotifyOverrideReload()
{
    // Zero is reserved for creature state that has never been prepared.
    uint32 current = _configSerial.load(std::memory_order_relaxed);
    uint32 next;
    do
    {
        next = current + 1;
        if (!next)
            next = 1;
    } while (!_configSerial.compare_exchange_weak(current, next,
        std::memory_order_release, std::memory_order_relaxed));
}

size_t MapCreatureRates::RankToIndex(int32 rank)
{
    switch (rank)
    {
        case CREATURE_ELITE_NORMAL:     return 0;
        case CREATURE_ELITE_ELITE:      return 1;
        case CREATURE_ELITE_RAREELITE:  return 2;
        case CREATURE_ELITE_WORLDBOSS:  return 3;
        case CREATURE_ELITE_RARE:       return 4;
        default:                        return 1; // treat unknown like Elite (matches stock default)
    }
}

float MapCreatureRates::Get(uint32 mapId, int32 rank, McrKind kind) const
{
    if (mapId >= _rates.size() || static_cast<size_t>(kind) >= KINDS)
        return 1.0f;

    std::shared_lock<std::shared_mutex> lock(_ratesMutex);
    return _rates[mapId].v[RankToIndex(rank)][static_cast<size_t>(kind)];
}

void MapCreatureRates::LoadFromConfig()
{
    uint32 found = 0;
    uint32 nonDefault = 0;
    bool logEach = sConfigMgr->GetOption<bool>("Mcr.DebugConfig", false);

    for (auto const& mk : s_maps)
    {
        if (mk.id >= _rates.size())
            continue;

        for (size_t r = 0; r < RANKS; ++r)
            for (size_t k = 0; k < KINDS; ++k)
            {
                // Build key: Rate.Creature.Map.<MapName>.<Rank>.<Kind>
                std::string key = Acore::StringFormat("{}{}.{}.{}",
                    CFG_PREFIX, mk.confKey, RANK_NAMES[r], KIND_NAMES[k]);

                // The custom siege ships a tuned fallback so updating the
                // executable never requires replacing an existing active config.
                float defaultValue = k == size_t(McrKind::HP) ? mk.defaultHp : mk.defaultOutput;
                float val = sConfigMgr->GetOption<float>(key, defaultValue);
                if (!std::isfinite(val) || val <= 0.0f)
                {
                    LOG_ERROR("server.loading", "MapCreatureRates: invalid multiplier '{}' for {}; using 1.0.", val, key);
                    val = 1.0f;
                }
                _rates[mk.id].v[r][k] = val;

                if (val != 1.0f)
                    ++nonDefault;

                if (logEach)
                    LOG_INFO("server.scripts", "MCR cfg: {} = {}", key, val);
            }

        ++found;
    }

    LOG_INFO("server.loading",
        "MapCreatureRates (module): loaded {} map entries ({} fields per map, {} non-default values).",
        found, uint32(RANKS * KINDS), nonDefault);
}

// WorldScript to refresh on .reload config
class Mcr_WorldScript final : public WorldScript
{
public:
    Mcr_WorldScript() : WorldScript("Mcr_WorldScript", { WORLDHOOK_ON_AFTER_CONFIG_LOAD }) {}
    void OnAfterConfigLoad(bool /*reload*/) override
    {
        MapCreatureRates::Instance().Reload();
        LOG_INFO("server.loading", "MapCreatureRates (module): configuration reloaded.");
    }
};

void AddSC_MapCreatureRates_World() { new Mcr_WorldScript(); }
