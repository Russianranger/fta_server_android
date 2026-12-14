#include "DBMFTABotCallouts.h"

#include "DBMFTABridge.h"

#include "Chat.h"
#include "Config.h"
#include "Creature.h"
#include "GameTime.h"
#include "Log.h"
#include "Map.h"
#include "Player.h"
#include "StringFormat.h"
#include "Unit.h"

#include <algorithm>
#include <cstring>
#include <string>
#include <unordered_map>

namespace DBMFTABotCallouts
{
namespace
{
    constexpr uint32 MAP_SSC_SERVER = 548;
    constexpr uint32 MAP_SSC_DBM = 781;
    constexpr uint32 NPC_LADY_VASHJ = 21212;
    constexpr uint32 SPELL_STATIC_CHARGE = 38280;
    constexpr uint32 MAP_SUNWELL_SERVER = 580;
    constexpr uint32 MAP_SUNWELL_DBM = 790;
    constexpr uint32 NPC_BRUTALLUS = 24882;
    constexpr uint32 SPELL_BRUTALLUS_BURN = 46394;
    constexpr uint32 MAP_TEMPEST_KEEP_SERVER = 550;
    constexpr uint32 MAP_TEMPEST_KEEP_DBM = 783;
    constexpr uint32 NPC_HIGH_ASTROMANCER_SOLARIAN = 18805;
    constexpr uint32 NPC_VOID_REAVER = 19516;
    constexpr uint32 SPELL_SOLARIAN_WRATH_OF_THE_ASTROMANCER = 42783;
    constexpr uint32 SPELL_VOID_REAVER_ARCANE_ORB = 34172;
    constexpr uint32 MAP_MC_SERVER = 409;
    constexpr uint32 MAP_MC_DBM = 697;
    constexpr uint32 NPC_MAGMADAR = 11982;
    constexpr uint32 NPC_GEHENNAS = 12259;
    constexpr uint32 NPC_BARON_GEDDON = 12056;
    constexpr uint32 SPELL_IGNITE_MANA = 19659;
    constexpr uint32 SPELL_LIVING_BOMB = 20475;
    constexpr uint32 SPELL_LAVA_BOMB = 19411;
    constexpr uint32 SPELL_LAVA_BOMB_RANGED = 20474;
    constexpr uint32 SPELL_RAIN_OF_FIRE = 19717;
    constexpr uint32 MAP_KARAZHAN_SERVER = 532;
    constexpr uint32 MAP_KARAZHAN_DBM = 800;
    constexpr uint32 NPC_SHADE_OF_ARAN = 16524;
    constexpr uint32 NPC_TERESTIAN_ILLHOOF = 15688;
    constexpr uint32 SPELL_FLAME_WREATH_RING = 29946;
    constexpr uint32 SPELL_SACRIFICE = 30115;
    constexpr uint32 MAP_BWL_SERVER = 469;
    constexpr uint32 MAP_BWL_DBM = 756;
    constexpr uint32 NPC_VAELASTRASZ = 13020;
    constexpr uint32 SPELL_BURNING_ADRENALINE = 18173;
    constexpr uint32 MAP_AQ40_SERVER = 531;
    constexpr uint32 MAP_AQ40_DBM = 767;
    constexpr uint32 NPC_FANKRISS = 15510;
    constexpr uint32 SPELL_ENTANGLE_LEFT = 1121;
    constexpr uint32 SPELL_ENTANGLE_RIGHT = 720;
    constexpr uint32 SPELL_ENTANGLE_CENTER = 731;
    constexpr uint32 MAP_NAXX40_SERVER = 533;
    constexpr uint32 MAP_NAXX40_DBM = 536;
    constexpr uint32 NPC_MAEXXNA_40 = 351006;
    constexpr uint32 NPC_SAPPHIRON_40 = 351018;
    constexpr uint32 NPC_KELTHUZAD_40 = 351019;
    constexpr uint32 SPELL_WEB_WRAP = 28622;
    constexpr uint32 SPELL_ICE_BLOCK = 28522;
    constexpr uint32 SPELL_SHADOW_FISSURE = 27810;
    constexpr uint32 SPELL_FROST_BLAST = 27808;
    constexpr uint32 SPELL_CHAINS_OF_KELTHUZAD = 300352;
    constexpr uint32 SPELL_DETONATE_MANA = 27819;
    constexpr uint32 MAP_HELLFIRE_RAMPARTS_SERVER = 543;
    constexpr uint32 MAP_HELLFIRE_RAMPARTS_DBM = 723;
    constexpr uint32 NPC_OMOR = 17308;
    constexpr uint32 SPELL_TREACHEROUS_AURA = 30695;
    constexpr uint32 MAP_BLOOD_FURNACE_SERVER = 542;
    constexpr uint32 MAP_BLOOD_FURNACE_DBM = 798;
    constexpr uint32 NPC_THE_MAKER = 17381;
    constexpr uint32 SPELL_MAKER_TRANSMOGRIFY = 118;
    constexpr uint32 SPELL_VOLATILE_CLOUD = 300371;
    constexpr uint32 MAP_AUCHENAI_CRYPTS_SERVER = 558;
    constexpr uint32 MAP_AUCHENAI_CRYPTS_DBM = 711;
    constexpr uint32 NPC_SHIRRAK = 18371;
    constexpr uint32 NPC_MALADAAR = 18373;
    constexpr uint32 SPELL_CHAIN_BEAM = 502617;
    constexpr uint32 SPELL_STOLEN_SOUL = 32346;
    constexpr uint32 MAP_MANA_TOMBS_SERVER = 557;
    constexpr uint32 MAP_MANA_TOMBS_DBM = 724;
    constexpr uint32 NPC_PANDEMONIUS = 18341;
    constexpr uint32 NPC_TAVAROK = 18343;
    constexpr uint32 SPELL_VEIL_OF_SHADOW = 300392;
    constexpr uint32 SPELL_CRYSTAL_PRISON = 32361;
    constexpr uint32 MAP_SETHEKK_HALLS_SERVER = 556;
    constexpr uint32 MAP_SETHEKK_HALLS_DBM = 729;
    constexpr uint32 NPC_ANZU = 23035;
    constexpr uint32 NPC_IKISS = 18473;
    constexpr uint32 SPELL_SPELL_BOMB = 40303;
    constexpr uint32 SPELL_CYCLONE = 40321;
    constexpr uint32 SPELL_POLYMORPH_IKISS = 38245;
    constexpr uint32 MAP_SHADOW_LABYRINTH_SERVER = 555;
    constexpr uint32 MAP_SHADOW_LABYRINTH_DBM = 732;
    constexpr uint32 NPC_MURMUR = 18708;
    constexpr uint32 SPELL_MURMURS_TOUCH = 33711;
    constexpr uint32 MAP_UNDERBOG_SERVER = 546;
    constexpr uint32 MAP_UNDERBOG_DBM = 727;
    constexpr uint32 NPC_BLACK_STALKER = 17882;
    constexpr uint32 SPELL_UNDERBOG_STATIC_CHARGE = 31715;
    constexpr uint32 MAP_STEAMVAULT_SERVER = 545;
    constexpr uint32 MAP_STEAMVAULT_DBM = 728;
    constexpr uint32 NPC_THESPIA = 17797;
    constexpr uint32 NPC_STEAMRIGGER = 17796;
    constexpr uint32 SPELL_ENVELOPING_WINDS = 31718;
    constexpr uint32 SPELL_LUNG_BURST = 31481;
    constexpr uint32 SPELL_ELECTRIFIED_NET = 35107;
    constexpr uint32 MAP_MECHANAR_SERVER = 554;
    constexpr uint32 MAP_MECHANAR_DBM = 731;
    constexpr uint32 NPC_PATHALEON = 19220;
    constexpr uint32 SPELL_PATHALEON_POLYMORPH = 118;
    constexpr uint32 SPELL_PATHALEON_DOMINATION = 35280;
    constexpr uint32 MAP_BOTANICA_SERVER = 553;
    constexpr uint32 MAP_BOTANICA_DBM = 735;
    constexpr uint32 NPC_THORNGRIN = 17978;
    constexpr uint32 SPELL_THORNGRIN_SACRIFICE = 34661;
    constexpr uint32 MAP_ARCATRAZ_SERVER = 552;
    constexpr uint32 MAP_ARCATRAZ_DBM = 799;
    constexpr uint32 NPC_SKYRISS = 20912;
    constexpr uint32 SPELL_SKYRISS_DOMINATION = 37162;
    constexpr uint32 SPELL_SKYRISS_MIND_REND = 36924;
    constexpr uint32 MAP_HYJAL_SERVER = 534;
    constexpr uint32 MAP_HYJAL_DBM = 776;
    constexpr uint32 NPC_ANETHERON = 17808;
    constexpr uint32 NPC_AZGALOR = 17842;
    constexpr uint32 NPC_ARCHIMONDE = 17968;
    constexpr uint32 SPELL_ANETHERON_INFERNO = 31299;
    constexpr uint32 SPELL_AZGALOR_DOOM = 31347;
    constexpr uint32 SPELL_ARCHIMONDE_AIR_BURST = 32014;
    constexpr float ADDON_MIRROR_RANGE = 120.0f;

    struct BotCalloutConfig
    {
        bool Enabled = true;
        bool Debug = false;
        bool UseSay = true;
        bool UseYell = false;
        bool SendAddonMirror = true;
        uint32 CooldownMs = 5000;
        uint32 MaxPerBotPerMinute = 12;
        uint32 MaxPerEncounterPerMinute = 60;
    };

    struct MechanicRecord
    {
        uint32 SpellId = 0;
        uint32 ServerMapId = 0;
        uint32 ClientMapId = 0;
        uint32 BossEntry = 0;
        char const* ModuleFolder = nullptr;
        char const* ModuleId = nullptr;
        char const* MechanicName = nullptr;
        char const* DefaultMessage = nullptr;
        char const* DefaultCalloutType = nullptr;
        uint32 CooldownMs = 5000;
        bool SendAddonMirror = true;
        bool Enabled = true;
    };

    struct WindowCounter
    {
        uint32 WindowStartMs = 0;
        uint32 Count = 0;
    };

    struct BotSpellKey
    {
        uint64 BotGuid = 0;
        uint32 SpellId = 0;

        bool operator==(BotSpellKey const& other) const
        {
            return BotGuid == other.BotGuid && SpellId == other.SpellId;
        }
    };

    struct BotSpellKeyHash
    {
        std::size_t operator()(BotSpellKey const& key) const
        {
            std::size_t seed = std::hash<uint64>{}(key.BotGuid);
            seed ^= std::hash<uint32>{}(key.SpellId) + 0x9e3779b9 + (seed << 6) + (seed >> 2);
            return seed;
        }
    };

    BotCalloutConfig s_config;
    std::unordered_map<BotSpellKey, uint32, BotSpellKeyHash> s_lastBotSpell;
    std::unordered_map<uint64, WindowCounter> s_botMinuteWindows;
    std::unordered_map<MechanicRecord const*, WindowCounter> s_encounterMinuteWindows;
    WindowCounter s_globalMinuteWindow;

    MechanicRecord const s_mechanics[] =
    {
        {
            SPELL_STATIC_CHARGE,
            MAP_SSC_SERVER,
            MAP_SSC_DBM,
            NPC_LADY_VASHJ,
            "DBM-Serpentshrine",
            "Vashj",
            "Static Charge",
            "Static Charge on me!",
            "MOVE_AWAY_FROM_ME",
            5000,
            true,
            true
        },
        {
            SPELL_BRUTALLUS_BURN,
            MAP_SUNWELL_SERVER,
            MAP_SUNWELL_DBM,
            NPC_BRUTALLUS,
            "DBM-Sunwell",
            "Brutallus",
            "Burn",
            "Burn on me!",
            "MOVE_AWAY_FROM_ME",
            5000,
            true,
            true
        },
        {
            SPELL_VOID_REAVER_ARCANE_ORB,
            MAP_TEMPEST_KEEP_SERVER,
            MAP_TEMPEST_KEEP_DBM,
            NPC_VOID_REAVER,
            "DBM-TheEye",
            "VoidReaver",
            "Arcane Orb",
            "Arcane Orb on me!",
            "MOVE_AWAY_FROM_ME",
            5000,
            true,
            true
        },
        {
            SPELL_SOLARIAN_WRATH_OF_THE_ASTROMANCER,
            MAP_TEMPEST_KEEP_SERVER,
            MAP_TEMPEST_KEEP_DBM,
            NPC_HIGH_ASTROMANCER_SOLARIAN,
            "DBM-TheEye",
            "Solarian",
            "Wrath of the Astromancer",
            "Wrath of the Astromancer on me!",
            "BOMB_ON_ME",
            5000,
            true,
            true
        },
        {
            SPELL_LIVING_BOMB,
            MAP_MC_SERVER,
            MAP_MC_DBM,
            NPC_BARON_GEDDON,
            "DBM-MC",
            "Geddon",
            "Living Bomb",
            "Living Bomb on me!",
            "BOMB_ON_ME",
            5000,
            true,
            true
        },
        {
            SPELL_IGNITE_MANA,
            MAP_MC_SERVER,
            MAP_MC_DBM,
            NPC_BARON_GEDDON,
            "DBM-MC",
            "Geddon",
            "Ignite Mana",
            "I need a dispel: Ignite Mana!",
            "DISPEL_ME",
            5000,
            true,
            true
        },
        {
            SPELL_LAVA_BOMB,
            MAP_MC_SERVER,
            MAP_MC_DBM,
            NPC_MAGMADAR,
            "DBM-MC",
            "Magmadar",
            "Lava Bomb",
            "Lava Bomb on me!",
            "MOVE_AWAY_FROM_ME",
            5000,
            true,
            true
        },
        {
            SPELL_LAVA_BOMB_RANGED,
            MAP_MC_SERVER,
            MAP_MC_DBM,
            NPC_MAGMADAR,
            "DBM-MC",
            "Magmadar",
            "Ranged Lava Bomb",
            "Lava Bomb on me!",
            "MOVE_AWAY_FROM_ME",
            5000,
            true,
            true
        },
        {
            SPELL_RAIN_OF_FIRE,
            MAP_MC_SERVER,
            MAP_MC_DBM,
            NPC_GEHENNAS,
            "DBM-MC",
            "Gehennas",
            "Rain of Fire",
            "Rain of Fire on me!",
            "MOVE_AWAY_FROM_ME",
            5000,
            true,
            true
        },
        {
            SPELL_FLAME_WREATH_RING,
            MAP_KARAZHAN_SERVER,
            MAP_KARAZHAN_DBM,
            NPC_SHADE_OF_ARAN,
            "DBM-Karazhan",
            "Aran",
            "Flame Wreath",
            "Flame Wreath on me!",
            "MOVE_AWAY_FROM_ME",
            5000,
            true,
            true
        },
        {
            SPELL_SACRIFICE,
            MAP_KARAZHAN_SERVER,
            MAP_KARAZHAN_DBM,
            NPC_TERESTIAN_ILLHOOF,
            "DBM-Karazhan",
            "TerestianIllhoof",
            "Sacrifice",
            "Sacrifice on me!",
            "CUSTOM_CALLOUT",
            5000,
            true,
            true
        },
        {
            SPELL_BURNING_ADRENALINE,
            MAP_BWL_SERVER,
            MAP_BWL_DBM,
            NPC_VAELASTRASZ,
            "DBM-BWL",
            "Vaelastrasz",
            "Burning Adrenaline",
            "Burning Adrenaline on me!",
            "BOMB_ON_ME",
            5000,
            true,
            true
        },
        {
            SPELL_ENTANGLE_LEFT,
            MAP_AQ40_SERVER,
            MAP_AQ40_DBM,
            NPC_FANKRISS,
            "DBM-AQ40",
            "Fankriss",
            "Entangle",
            "Entangle on me!",
            "DEBUFF_ON_ME",
            5000,
            true,
            true
        },
        {
            SPELL_ENTANGLE_RIGHT,
            MAP_AQ40_SERVER,
            MAP_AQ40_DBM,
            NPC_FANKRISS,
            "DBM-AQ40",
            "Fankriss",
            "Entangle",
            "Entangle on me!",
            "DEBUFF_ON_ME",
            5000,
            true,
            true
        },
        {
            SPELL_ENTANGLE_CENTER,
            MAP_AQ40_SERVER,
            MAP_AQ40_DBM,
            NPC_FANKRISS,
            "DBM-AQ40",
            "Fankriss",
            "Entangle",
            "Entangle on me!",
            "DEBUFF_ON_ME",
            5000,
            true,
            true
        },
        {
            SPELL_WEB_WRAP,
            MAP_NAXX40_SERVER,
            MAP_NAXX40_DBM,
            NPC_MAEXXNA_40,
            "DBM-VanillaNaxx",
            "Maexxna-Vanilla",
            "Web Wrap",
            "Web Wrap on me!",
            "CUSTOM_CALLOUT",
            5000,
            true,
            true
        },
        {
            SPELL_ICE_BLOCK,
            MAP_NAXX40_SERVER,
            MAP_NAXX40_DBM,
            NPC_SAPPHIRON_40,
            "DBM-VanillaNaxx",
            "Sapphiron-Vanilla",
            "Ice Block",
            "Ice Block on me!",
            "DEBUFF_ON_ME",
            5000,
            true,
            true
        },
        {
            SPELL_SHADOW_FISSURE,
            MAP_NAXX40_SERVER,
            MAP_NAXX40_DBM,
            NPC_KELTHUZAD_40,
            "DBM-VanillaNaxx",
            "Kel'Thuzad-Vanilla",
            "Shadow Fissure",
            "Shadow Fissure on me!",
            "MOVE_AWAY_FROM_ME",
            5000,
            true,
            true
        },
        {
            SPELL_FROST_BLAST,
            MAP_NAXX40_SERVER,
            MAP_NAXX40_DBM,
            NPC_KELTHUZAD_40,
            "DBM-VanillaNaxx",
            "Kel'Thuzad-Vanilla",
            "Frost Blast",
            "Frost Blast on me, heal me!",
            "CUSTOM_CALLOUT",
            5000,
            true,
            true
        },
        {
            SPELL_CHAINS_OF_KELTHUZAD,
            MAP_NAXX40_SERVER,
            MAP_NAXX40_DBM,
            NPC_KELTHUZAD_40,
            "DBM-VanillaNaxx",
            "Kel'Thuzad-Vanilla",
            "Chains of Kel'Thuzad",
            "Chains on me!",
            "CUSTOM_CALLOUT",
            5000,
            true,
            true
        },
        {
            SPELL_DETONATE_MANA,
            MAP_NAXX40_SERVER,
            MAP_NAXX40_DBM,
            NPC_KELTHUZAD_40,
            "DBM-VanillaNaxx",
            "Kel'Thuzad-Vanilla",
            "Detonate Mana",
            "Detonate Mana on me!",
            "MOVE_AWAY_FROM_ME",
            5000,
            true,
            true
        },
        {
            SPELL_TREACHEROUS_AURA,
            MAP_HELLFIRE_RAMPARTS_SERVER,
            MAP_HELLFIRE_RAMPARTS_DBM,
            NPC_OMOR,
            "DBM-Party-BC",
            "528",
            "Treacherous Aura",
            "Treacherous Aura on me!",
            "MOVE_AWAY_FROM_ME",
            5000,
            true,
            true
        },
        {
            SPELL_MAKER_TRANSMOGRIFY,
            MAP_BLOOD_FURNACE_SERVER,
            MAP_BLOOD_FURNACE_DBM,
            NPC_THE_MAKER,
            "DBM-Party-BC",
            "555",
            "Transmogrify",
            "Transmogrify on me!",
            "DEBUFF_ON_ME",
            5000,
            true,
            true
        },
        {
            SPELL_VOLATILE_CLOUD,
            MAP_BLOOD_FURNACE_SERVER,
            MAP_BLOOD_FURNACE_DBM,
            NPC_THE_MAKER,
            "DBM-Party-BC",
            "555",
            "Volatile Cloud",
            "Volatile Cloud on me!",
            "MOVE_AWAY_FROM_ME",
            5000,
            true,
            true
        },
        {
            SPELL_CHAIN_BEAM,
            MAP_AUCHENAI_CRYPTS_SERVER,
            MAP_AUCHENAI_CRYPTS_DBM,
            NPC_SHIRRAK,
            "DBM-Party-BC",
            "523",
            "Chain Beam",
            "Chain Beam on me!",
            "MOVE_AWAY_FROM_ME",
            5000,
            true,
            true
        },
        {
            SPELL_STOLEN_SOUL,
            MAP_AUCHENAI_CRYPTS_SERVER,
            MAP_AUCHENAI_CRYPTS_DBM,
            NPC_MALADAAR,
            "DBM-Party-BC",
            "524",
            "Stolen Soul",
            "Stolen Soul on me!",
            "CUSTOM_CALLOUT",
            5000,
            true,
            true
        },
        {
            SPELL_VEIL_OF_SHADOW,
            MAP_MANA_TOMBS_SERVER,
            MAP_MANA_TOMBS_DBM,
            NPC_PANDEMONIUS,
            "DBM-Party-BC",
            "534",
            "Veil of Shadow",
            "Veil of Shadow on me!",
            "DEBUFF_ON_ME",
            5000,
            true,
            true
        },
        {
            SPELL_CRYSTAL_PRISON,
            MAP_MANA_TOMBS_SERVER,
            MAP_MANA_TOMBS_DBM,
            NPC_TAVAROK,
            "DBM-Party-BC",
            "535",
            "Crystal Prison",
            "Crystal Prison on me!",
            "DEBUFF_ON_ME",
            5000,
            true,
            true
        },
        {
            SPELL_CYCLONE,
            MAP_SETHEKK_HALLS_SERVER,
            MAP_SETHEKK_HALLS_DBM,
            NPC_ANZU,
            "DBM-Party-BC",
            "542",
            "Cyclone",
            "Cyclone on me!",
            "DEBUFF_ON_ME",
            5000,
            true,
            true
        },
        {
            SPELL_SPELL_BOMB,
            MAP_SETHEKK_HALLS_SERVER,
            MAP_SETHEKK_HALLS_DBM,
            NPC_ANZU,
            "DBM-Party-BC",
            "542",
            "Spell Bomb",
            "Spell Bomb on me!",
            "DEBUFF_ON_ME",
            5000,
            true,
            true
        },
        {
            SPELL_POLYMORPH_IKISS,
            MAP_SETHEKK_HALLS_SERVER,
            MAP_SETHEKK_HALLS_DBM,
            NPC_IKISS,
            "DBM-Party-BC",
            "543",
            "Polymorph",
            "Polymorph on me!",
            "DEBUFF_ON_ME",
            5000,
            true,
            true
        },
        {
            SPELL_MURMURS_TOUCH,
            MAP_SHADOW_LABYRINTH_SERVER,
            MAP_SHADOW_LABYRINTH_DBM,
            NPC_MURMUR,
            "DBM-Party-BC",
            "547",
            "Murmur's Touch",
            "Murmur's Touch on me!",
            "MOVE_AWAY_FROM_ME",
            5000,
            true,
            true
        },
        {
            SPELL_UNDERBOG_STATIC_CHARGE,
            MAP_UNDERBOG_SERVER,
            MAP_UNDERBOG_DBM,
            NPC_BLACK_STALKER,
            "DBM-Party-BC",
            "579",
            "Static Charge",
            "Static Charge on me!",
            "MOVE_AWAY_FROM_ME",
            5000,
            true,
            true
        },
        {
            SPELL_ENVELOPING_WINDS,
            MAP_STEAMVAULT_SERVER,
            MAP_STEAMVAULT_DBM,
            NPC_THESPIA,
            "DBM-Party-BC",
            "573",
            "Enveloping Winds",
            "Enveloping Winds on me!",
            "DEBUFF_ON_ME",
            5000,
            true,
            true
        },
        {
            SPELL_LUNG_BURST,
            MAP_STEAMVAULT_SERVER,
            MAP_STEAMVAULT_DBM,
            NPC_THESPIA,
            "DBM-Party-BC",
            "573",
            "Lung Burst",
            "Lung Burst on me!",
            "DEBUFF_ON_ME",
            5000,
            true,
            true
        },
        {
            SPELL_ELECTRIFIED_NET,
            MAP_STEAMVAULT_SERVER,
            MAP_STEAMVAULT_DBM,
            NPC_STEAMRIGGER,
            "DBM-Party-BC",
            "574",
            "Electrified Net",
            "Electrified Net on me!",
            "DEBUFF_ON_ME",
            5000,
            true,
            true
        },
        {
            SPELL_PATHALEON_POLYMORPH,
            MAP_MECHANAR_SERVER,
            MAP_MECHANAR_DBM,
            NPC_PATHALEON,
            "DBM-Party-BC",
            "565",
            "Polymorph",
            "Polymorph on me!",
            "DEBUFF_ON_ME",
            5000,
            true,
            true
        },
        {
            SPELL_PATHALEON_DOMINATION,
            MAP_MECHANAR_SERVER,
            MAP_MECHANAR_DBM,
            NPC_PATHALEON,
            "DBM-Party-BC",
            "565",
            "Domination",
            "Domination on me!",
            "CUSTOM_CALLOUT",
            5000,
            true,
            true
        },
        {
            SPELL_THORNGRIN_SACRIFICE,
            MAP_BOTANICA_SERVER,
            MAP_BOTANICA_DBM,
            NPC_THORNGRIN,
            "DBM-Party-BC",
            "560",
            "Sacrifice",
            "Sacrifice on me!",
            "CUSTOM_CALLOUT",
            5000,
            true,
            true
        },
        {
            SPELL_SKYRISS_DOMINATION,
            MAP_ARCATRAZ_SERVER,
            MAP_ARCATRAZ_DBM,
            NPC_SKYRISS,
            "DBM-Party-BC",
            "551",
            "Domination",
            "Domination on me!",
            "CUSTOM_CALLOUT",
            5000,
            true,
            true
        },
        {
            SPELL_SKYRISS_MIND_REND,
            MAP_ARCATRAZ_SERVER,
            MAP_ARCATRAZ_DBM,
            NPC_SKYRISS,
            "DBM-Party-BC",
            "551",
            "Mind Rend",
            "Mind Rend on me!",
            "DEBUFF_ON_ME",
            5000,
            true,
            true
        },
        {
            SPELL_ANETHERON_INFERNO,
            MAP_HYJAL_SERVER,
            MAP_HYJAL_DBM,
            NPC_ANETHERON,
            "DBM-Hyjal",
            "Anetheron",
            "Inferno",
            "Inferno on me!",
            "MOVE_AWAY_FROM_ME",
            5000,
            true,
            true
        },
        {
            SPELL_AZGALOR_DOOM,
            MAP_HYJAL_SERVER,
            MAP_HYJAL_DBM,
            NPC_AZGALOR,
            "DBM-Hyjal",
            "Azgalor",
            "Doom",
            "Doom on me!",
            "DEBUFF_ON_ME",
            5000,
            true,
            true
        },
        {
            SPELL_ARCHIMONDE_AIR_BURST,
            MAP_HYJAL_SERVER,
            MAP_HYJAL_DBM,
            NPC_ARCHIMONDE,
            "DBM-Hyjal",
            "Archimonde",
            "Air Burst",
            "Air Burst on me!",
            "MOVE_AWAY_FROM_ME",
            5000,
            true,
            true
        }
    };

    bool SameString(char const* left, char const* right)
    {
        return left && right && std::strcmp(left, right) == 0;
    }

    std::unordered_multimap<uint32, MechanicRecord const*>& MechanicIndex()
    {
        static std::unordered_multimap<uint32, MechanicRecord const*> index;
        if (!index.empty())
            return index;

        for (MechanicRecord const& mechanic : s_mechanics)
        {
            if (mechanic.Enabled)
                index.emplace(mechanic.SpellId, &mechanic);
        }

        return index;
    }

    MechanicRecord const* FindWhitelistedMechanic(uint32 spellId, char const* moduleFolder = nullptr, char const* moduleId = nullptr)
    {
        auto const range = MechanicIndex().equal_range(spellId);
        if (range.first == range.second)
            return nullptr;

        MechanicRecord const* firstSpellMatch = nullptr;
        bool const needsModuleMatch = moduleFolder && moduleId;

        for (auto itr = range.first; itr != range.second; ++itr)
        {
            MechanicRecord const* mechanic = itr->second;
            if (!mechanic)
                continue;

            if (needsModuleMatch && SameString(mechanic->ModuleFolder, moduleFolder) && SameString(mechanic->ModuleId, moduleId))
                return mechanic;

            if (!firstSpellMatch)
                firstSpellMatch = mechanic;
        }

        return firstSpellMatch;
    }

    std::string SanitizeField(std::string value, std::size_t maxLength = 128)
    {
        for (char& ch : value)
        {
            if (ch == '|' || ch == '\t' || ch == '\r' || ch == '\n')
                ch = ' ';
        }

        if (value.size() > maxLength)
            value.resize(maxLength);

        return value;
    }

    bool ConsumeWindow(WindowCounter& window, uint32 maxPerMinute, uint32 now)
    {
        if (maxPerMinute == 0)
            return true;

        if (!window.WindowStartMs || now - window.WindowStartMs >= 60000)
        {
            window.WindowStartMs = now;
            window.Count = 0;
        }

        if (window.Count >= maxPerMinute)
            return false;

        ++window.Count;
        return true;
    }

    bool IsValidBot(Creature* bot)
    {
        return bot && bot->IsInWorld() && bot->IsAlive() && IsNPCBot(bot);
    }

    bool IsThrottled(Creature* bot, MechanicRecord const& mechanic, uint32 cooldownMs)
    {
        uint32 const now = GameTime::GetGameTimeMS().count();
        uint64 const botGuid = bot->GetGUID().GetRawValue();
        BotSpellKey const botSpellKey{ botGuid, mechanic.SpellId };

        auto lastItr = s_lastBotSpell.find(botSpellKey);
        if (lastItr != s_lastBotSpell.end() && now - lastItr->second < cooldownMs)
            return true;

        if (!ConsumeWindow(s_botMinuteWindows[botGuid], s_config.MaxPerBotPerMinute, now))
            return true;

        if (!ConsumeWindow(s_encounterMinuteWindows[&mechanic], s_config.MaxPerEncounterPerMinute, now))
            return true;

        if (!ConsumeWindow(s_globalMinuteWindow, s_config.MaxPerEncounterPerMinute, now))
            return true;

        s_lastBotSpell[botSpellKey] = now;
        return false;
    }

    void Speak(Creature* bot, std::string const& message)
    {
        if (s_config.UseSay)
        {
            bot->Say(message, LANG_UNIVERSAL);
            return;
        }

        if (s_config.UseYell)
            bot->Yell(message, LANG_UNIVERSAL);
    }

    void SendAddonMirror(Creature* bot, MechanicRecord const& mechanic, std::string const& mechanicName, std::string const& message, std::string const& calloutType)
    {
        if (!s_config.SendAddonMirror || !mechanic.SendAddonMirror || !bot || !bot->GetMap())
            return;

        Map* map = bot->GetMap();
        uint64 const botGuid = bot->GetGUID().GetRawValue();
        std::string const payload = Acore::StringFormat("BOT_CALLOUT|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}",
            mechanic.ClientMapId,
            mechanic.BossEntry,
            mechanic.ModuleFolder,
            mechanic.ModuleId,
            botGuid,
            SanitizeField(std::string(bot->GetName()), 64),
            mechanic.SpellId,
            SanitizeField(mechanicName, 64),
            SanitizeField(message, 128),
            SanitizeField(calloutType, 32),
            mechanic.ServerMapId,
            mechanic.ClientMapId);

        map->DoForAllPlayers([&](Player* player)
        {
            if (!player || !player->GetSession())
                return;

            if (map->IsDungeon() || bot->IsWithinDistInMap(player, ADDON_MIRROR_RANGE))
                DBMFTABridge::SendPayloadToPlayer(player, payload);
        });
    }

    void Announce(Creature* bot, Unit* /*source*/, uint32 spellId, char const* moduleFolder, char const* moduleId, std::string const& mechanicName, std::string const& message, std::string const& calloutType, uint32 cooldownMs, MechanicRecord const* preselectedMechanic = nullptr)
    {
        if (!IsEnabled() || !IsValidBot(bot))
            return;

        MechanicRecord const* mechanic = preselectedMechanic ? preselectedMechanic : FindWhitelistedMechanic(spellId, moduleFolder, moduleId);
        if (!mechanic)
            return;

        uint32 const mechanicCooldownMs = mechanic->CooldownMs ? mechanic->CooldownMs : s_config.CooldownMs;
        uint32 const effectiveCooldownMs = std::max<uint32>(1, cooldownMs ? cooldownMs : mechanicCooldownMs);
        if (IsThrottled(bot, *mechanic, effectiveCooldownMs))
            return;

        std::string const resolvedMechanic = mechanicName.empty() ? mechanic->MechanicName : mechanicName;
        std::string const resolvedMessage = message.empty() ? mechanic->DefaultMessage : message;
        std::string const resolvedCalloutType = calloutType.empty() ? mechanic->DefaultCalloutType : calloutType;

        Speak(bot, resolvedMessage);
        SendAddonMirror(bot, *mechanic, resolvedMechanic, resolvedMessage, resolvedCalloutType);

        if (s_config.Debug)
            LOG_INFO("module", "DBM-FTA BotCallouts: {} announced spell {} ({}) as {}.", bot->GetName(), spellId, resolvedMechanic, resolvedCalloutType);
    }
}

void LoadConfig()
{
    s_config.Enabled = sConfigMgr->GetOption<bool>("DBMFTABridge.BotCallouts.Enable", true);
    s_config.Debug = sConfigMgr->GetOption<bool>("DBMFTABridge.BotCallouts.Debug", false);
    s_config.UseSay = sConfigMgr->GetOption<bool>("DBMFTABridge.BotCallouts.UseSay", true);
    s_config.UseYell = sConfigMgr->GetOption<bool>("DBMFTABridge.BotCallouts.UseYell", false);
    s_config.SendAddonMirror = sConfigMgr->GetOption<bool>("DBMFTABridge.BotCallouts.SendAddonMirror", true);
    s_config.CooldownMs = std::max<uint32>(1, sConfigMgr->GetOption<uint32>("DBMFTABridge.BotCallouts.DefaultCooldownMs", 5000u));
    s_config.MaxPerBotPerMinute = sConfigMgr->GetOption<uint32>("DBMFTABridge.BotCallouts.MaxPerBotPerMinute", 12u);
    s_config.MaxPerEncounterPerMinute = sConfigMgr->GetOption<uint32>("DBMFTABridge.BotCallouts.MaxPerEncounterPerMinute", 60u);

    if (s_config.Debug)
        LOG_INFO("module", "DBM-FTA BotCallouts config loaded. Enabled: {}, Say: {}, Yell: {}, Mirror: {}, Cooldown: {}ms",
            IsEnabled() ? "yes" : "no",
            s_config.UseSay ? "yes" : "no",
            s_config.UseYell ? "yes" : "no",
            s_config.SendAddonMirror ? "yes" : "no",
            s_config.CooldownMs);
}

bool IsEnabled()
{
    return DBMFTABridge::IsEnabled() && s_config.Enabled;
}

bool IsDebugEnabled()
{
    return s_config.Debug;
}

bool GetUseSay()
{
    return s_config.UseSay;
}

bool GetUseYell()
{
    return s_config.UseYell;
}

bool GetSendAddonMirror()
{
    return s_config.SendAddonMirror;
}

uint32 GetCooldownMs()
{
    return s_config.CooldownMs;
}

uint32 GetMaxPerBotPerMinute()
{
    return s_config.MaxPerBotPerMinute;
}

uint32 GetMaxPerEncounterPerMinute()
{
    return s_config.MaxPerEncounterPerMinute;
}

Creature* AsNPCBotCreature(Unit* unit)
{
    Creature* creature = unit ? unit->ToCreature() : nullptr;
    return creature && creature->IsNPCBot() ? creature : nullptr;
}

bool IsNPCBot(Unit* unit)
{
    return AsNPCBotCreature(unit) != nullptr;
}

void AnnounceDebuffOnMe(Creature* bot, uint32 spellId, std::string const& mechanicName, uint32 cooldownMs)
{
    MechanicRecord const* mechanic = FindWhitelistedMechanic(spellId);
    Announce(bot, nullptr, spellId, nullptr, nullptr, mechanicName, mechanic ? mechanic->DefaultMessage : mechanicName + " on me!", mechanic ? mechanic->DefaultCalloutType : "DEBUFF_ON_ME", cooldownMs, mechanic);
}

void AnnounceDispelMe(Creature* bot, uint32 spellId, std::string const& mechanicName, uint32 cooldownMs)
{
    Announce(bot, nullptr, spellId, nullptr, nullptr, mechanicName, "I need a dispel: " + mechanicName + "!", "DISPEL_ME", cooldownMs);
}

void AnnounceFixateOnMe(Creature* bot, Unit* source, uint32 spellId, std::string const& mechanicName, uint32 cooldownMs)
{
    MechanicRecord const* mechanic = FindWhitelistedMechanic(spellId);
    Announce(bot, source, spellId, nullptr, nullptr, mechanicName, mechanic ? mechanic->DefaultMessage : mechanicName + " on me!", mechanic ? mechanic->DefaultCalloutType : "FIXATE_ON_ME", cooldownMs, mechanic);
}

void AnnounceStackOnMe(Creature* bot, uint32 spellId, std::string const& mechanicName, uint32 cooldownMs)
{
    MechanicRecord const* mechanic = FindWhitelistedMechanic(spellId);
    Announce(bot, nullptr, spellId, nullptr, nullptr, mechanicName, mechanic ? mechanic->DefaultMessage : "Stack on me: " + mechanicName + "!", mechanic ? mechanic->DefaultCalloutType : "STACK_ON_ME", cooldownMs, mechanic);
}

void AnnounceMoveAwayFromMe(Creature* bot, uint32 spellId, std::string const& mechanicName, uint32 cooldownMs)
{
    MechanicRecord const* mechanic = FindWhitelistedMechanic(spellId);
    Announce(bot, nullptr, spellId, nullptr, nullptr, mechanicName, mechanic ? mechanic->DefaultMessage : "Move away from me: " + mechanicName + "!", mechanic ? mechanic->DefaultCalloutType : "MOVE_AWAY_FROM_ME", cooldownMs, mechanic);
}

void AnnounceBombOnMe(Creature* bot, uint32 spellId, std::string const& mechanicName, uint32 cooldownMs)
{
    MechanicRecord const* mechanic = FindWhitelistedMechanic(spellId);
    Announce(bot, nullptr, spellId, nullptr, nullptr, mechanicName, mechanic ? mechanic->DefaultMessage : mechanicName + " on me!", mechanic ? mechanic->DefaultCalloutType : "BOMB_ON_ME", cooldownMs, mechanic);
}

void AnnounceCustom(Creature* bot, uint32 spellId, std::string const& message, uint32 cooldownMs)
{
    MechanicRecord const* mechanic = FindWhitelistedMechanic(spellId);
    Announce(bot, nullptr, spellId, nullptr, nullptr, mechanic ? mechanic->MechanicName : "", message, mechanic ? mechanic->DefaultCalloutType : "CUSTOM_CALLOUT", cooldownMs, mechanic);
}

void AnnounceDebuffOnMeForModule(Creature* bot, uint32 spellId, char const* moduleFolder, char const* moduleId, std::string const& mechanicName, uint32 cooldownMs)
{
    MechanicRecord const* mechanic = FindWhitelistedMechanic(spellId, moduleFolder, moduleId);
    Announce(bot, nullptr, spellId, moduleFolder, moduleId, mechanicName, mechanic ? mechanic->DefaultMessage : mechanicName + " on me!", mechanic ? mechanic->DefaultCalloutType : "DEBUFF_ON_ME", cooldownMs, mechanic);
}

void AnnounceMoveAwayFromMeForModule(Creature* bot, uint32 spellId, char const* moduleFolder, char const* moduleId, std::string const& mechanicName, uint32 cooldownMs)
{
    MechanicRecord const* mechanic = FindWhitelistedMechanic(spellId, moduleFolder, moduleId);
    Announce(bot, nullptr, spellId, moduleFolder, moduleId, mechanicName, mechanic ? mechanic->DefaultMessage : "Move away from me: " + mechanicName + "!", mechanic ? mechanic->DefaultCalloutType : "MOVE_AWAY_FROM_ME", cooldownMs, mechanic);
}

void AnnounceCustomForModule(Creature* bot, uint32 spellId, char const* moduleFolder, char const* moduleId, std::string const& message, uint32 cooldownMs)
{
    MechanicRecord const* mechanic = FindWhitelistedMechanic(spellId, moduleFolder, moduleId);
    Announce(bot, nullptr, spellId, moduleFolder, moduleId, mechanic ? mechanic->MechanicName : "", message, mechanic ? mechanic->DefaultCalloutType : "CUSTOM_CALLOUT", cooldownMs, mechanic);
}
}
