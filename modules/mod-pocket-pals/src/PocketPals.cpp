#include "Bag.h"
#include "Chat.h"
#include "Config.h"
#include "Creature.h"
#include "DatabaseEnv.h"
#include "GameTime.h"
#include "Item.h"
#include "Log.h"
#include "ObjectAccessor.h"
#include "ObjectMgr.h"
#include "Player.h"
#include "Random.h"
#include "ScriptMgr.h"
#include "StringFormat.h"
#include "Unit.h"
#include "WorldPacket.h"
#include "WorldSession.h"

#include <algorithm>
#include <array>
#include <charconv>
#include <cstdint>
#include <limits>
#include <map>
#include <string>
#include <string_view>
#include <system_error>
#include <unordered_map>
#include <utility>
#include <vector>

namespace PocketPals
{
namespace
{
constexpr char ADDON_PREFIX[] = "PBAT1";
constexpr char LOG_CATEGORY[] = "module.PocketPals";
constexpr std::size_t MAX_PAYLOAD_LENGTH = 230;
constexpr uint8 PROTOCOL_VERSION = 7;
constexpr char FLAIL_MOVE_TOKEN[] = "flail";
constexpr uint8 MOVE_SLOT_COUNT = 4;
constexpr uint8 EQUIPMENT_SLOT_COUNT = 3;
constexpr uint8 TEAM_SIZE = 5;
constexpr uint8 TRAINER_COUNT = 15;
constexpr uint8 MAX_PAL_LEVEL = 80;
constexpr uint32 REVIVE_COOLDOWN_SECONDS = 180;
using MoveId = uint16;
constexpr MoveId MAX_MOVE_ID = 261;

enum class SpeciesId : uint8
{
    None = 0,
    Lavapup = 1,
    Brookfin = 2,
    Mossbite = 3,
    Pebblit = 4,
    Voltuff = 5,
    Ashkit = 6,
    Cinderimp = 7,
    Rimefin = 8,
    Bubbletoad = 9,
    Venomling = 10,
    Dreamoth = 11,
    Sandscarab = 12,
    Gearmite = 13,
    Manawyrm = 14,
    Cloudray = 15,
    Pyrelion = 16,
    Infernodrake = 17,
    Glacifin = 18,
    Delugetoad = 19,
    Thornmantis = 20,
    Lunamora = 21,
    Scarabastion = 22,
    Chronoclaw = 23,
    Prismwyrm = 24,
    Tempestray = 25,
    Magmahound = 26,
    Emberfang = 27,
    Torrentail = 28,
    Reefwarden = 29,
    Briarhowl = 30,
    Groveguard = 31,
    Monolithon = 32,
    Cragcharger = 33,
    Thundermaw = 34,
    Stormseer = 35,
    Mooncub = 36,
    Cinderwhelp = 37,
    Plaguegrub = 38,
    Tidecrawler = 39,
    Netherkit = 40,
    Sporebud = 41,
    Felboarlet = 42,
    Frostbroodling = 43,
    Runecub = 44,
    Geistling = 45,
    Starclaw = 46,
    Duskmane = 47,
    Obsidrake = 48,
    Flamewing = 49,
    Blightmoth = 50,
    Carrionguard = 51,
    Deepclaw = 52,
    Stormshell = 53,
    Netherlynx = 54,
    Voidmaw = 55,
    Fungalord = 56,
    Glowcap = 57,
    Felravager = 58,
    Ironhide = 59,
    Rimewing = 60,
    Glaciguard = 61,
    Runebear = 62,
    Stormursine = 63,
    Soulreaper = 64,
    Gravewarden = 65,
    Wispseed = 66,
    Runescale = 67,
    Crystalhorn = 68,
    Bloodspore = 69,
    Gloomcub = 70,
    Kodocalf = 71,
    Scorpidling = 72,
    Mirecroaker = 73,
    Taintseed = 74,
    Faedart = 75,
    Moonkinling = 76,
    Plainstrider = 77,
    Qirajilarva = 78,
    Wyvernpup = 79,
    Sandkit = 80,
    Owlet = 81,
    Zhevrafoal = 82,
    Windserpent = 83,
    Ravasaur = 84,
    Frostsabercub = 85,
    Templekit = 86,
    Redwolfpup = 87,
    Spiritcalf = 88,
    Elekkcalf = 89,
    Starbough = 90,
    Sentinelroot = 91,
    Tiderune = 92,
    Tempestcoil = 93,
    Lightstride = 94,
    Gemcrown = 95,
    Corruptbloom = 96,
    Ravagecap = 97,
    Shadowstalker = 98,
    Moontide = 99,
    Rumbleback = 100,
    Spiritback = 101,
    Razorclaw = 102,
    Venomplate = 103,
    Dreadcroak = 104,
    Marshwarden = 105,
    Felbloom = 106,
    Cleansprout = 107,
    Dreamwing = 108,
    Prismtail = 109,
    Lunaguard = 110,
    Starseer = 111,
    Sunrunner = 112,
    Thunderplume = 113,
    Hivereaver = 114,
    Obsidrone = 115,
    Cragwing = 116,
    Stormtalon = 117,
    Miragefang = 118,
    Dunestalker = 119,
    Sentinelowl = 120,
    Dreamfeather = 121,
    Thunderhoof = 122,
    Duststripe = 123,
    Cloudcoil = 124,
    Skyfang = 125,
    Venomjaw = 126,
    Primeclaw = 127,
    Shiverfang = 128,
    Auroraprowler = 129,
    Sentinelprowler = 130,
    Moonwarden = 131,
    Warsongworg = 132,
    Doomhowler = 133,
    Totemhoof = 134,
    Windwalker = 135,
    Vindicatorelekk = 136,
    Naaruelekk = 137,
    Snowhare = 138,
    Highlandram = 139,
    Rockvulture = 140,
    Rifthound = 141,
    Flamebeetle = 142,
    Manorbat = 143,
    Snowcub = 144,
    Nightspider = 145,
    Plaguehound = 146,
    Fawn = 147,
    Lynxcub = 148,
    Ghostclaw = 149,
    Farmfox = 150,
    Sunmote = 151,
    Lochling = 152,
    Emberwhelp = 153,
    Slagling = 154,
    Moonbat = 155,
    Panthercub = 156,
    Bogling = 157,
    Gryphlet = 158,
    Graveworm = 159,
    Cauldronrat = 160,
    Harvestling = 161,
    Mirecrab = 162,
    Lioncub = 163,
    Forgegoat = 164,
    Sewerrat = 165,
    Sunhawklet = 166,
    Frostjack = 167,
    Cragrunner = 168,
    Warhorn = 169,
    Stormcharger = 170,
    Dustreaver = 171,
    Bonescreecher = 172,
    Doomfang = 173,
    Riftstalker = 174,
    Cinderplate = 175,
    Magmawing = 176,
    Cryptwing = 177,
    Leyvamp = 178,
    Iceclaw = 179,
    Brewmaul = 180,
    Widowshade = 181,
    Graveweb = 182,
    Rotfang = 183,
    Argentmastiff = 184,
    Oakheart = 185,
    Lionguard = 186,
    Sunprowler = 187,
    Arcanelinx = 188,
    Bansheefang = 189,
    Tranquilspirit = 190,
    Harvesttail = 191,
    Stormpelt = 192,
    Dawnspark = 193,
    Sunwellseraph = 194,
    Lochjaw = 195,
    Damwarden = 196,
    Embercrest = 197,
    Canyonwing = 198,
    Furnacecore = 199,
    Darkironbeast = 200,
    Shadowwing = 201,
    Plagueech = 202,
    Bloodstalker = 203,
    Jungleking = 204,
    Boglurker = 205,
    Templemoss = 206,
    Aerieguard = 207,
    Stormbeak = 208,
    Blightcoil = 209,
    Cryptburrower = 210,
    Plaguegnaw = 211,
    Dawnwhisker = 212,
    Reaperbot = 213,
    Haywarden = 214,
    Thandolclaw = 215,
    Stormpincer = 216,
    Kingsmane = 217,
    Magequarterlynx = 218,
    Anvilhorn = 219,
    Deeprunram = 220,
    Apothecaryfang = 221,
    Royalplague = 222,
    Sunhawk = 223,
    Magisterwing = 224
};

enum class Element : uint8
{
    Fire,
    Water,
    Nature,
    Earth,
    Storm
};

enum class Effect : uint8
{
    None,
    Burn,
    Poison,
    Paralysis,
    Stun,
    Sleep,
    Freeze,
    Slow,
    Shield,
    AttackBuff,
    Heal,
    Drain,
    AccuracyDown,
    SelfDebuff,
    EmberWard,
    BurnBonus,
    BurnRecoil,
    HealSleep,
    ShieldCureBurn,
    CleanseShield,
    PoisonBonus,
    SleepDrain,
    ConditionalSleep,
    SleepPierce,
    TwoTurnProtect,
    ContactRecoil,
    StunSelfSlow,
    ManaSteal,
    Overclock,
    HealSelfSlow,
    MultiHitThree,
    ManaPower,
    AdaptiveType,
    ManaRefund,
    SpeedPriority,
    TwoTurnEvade
};

enum class MoveCategory : uint8
{
    Physical,
    Special,
    Status
};

enum class MajorStatus : uint8
{
    None,
    Burn,
    Poison,
    Paralysis,
    Sleep,
    Freeze
};

enum class Passive : uint8
{
    None,
    FireHeart,
    WaterFlow,
    NaturalRecovery,
    Stonewall,
    StormCharge,
    FirstRoundHaste,
    BurnFury,
    ParalysisImmune,
    FirstHitGuard,
    VenomContact,
    DreamWalker,
    LastStand,
    Clockwork,
    ManaFeed,
    EarthGlide,
    SearingMomentum,
    CalderaCore,
    Permafrost,
    DeepReservoir,
    ApexToxin,
    DreamSovereign,
    LivingBastion,
    RewindSpring,
    PrismaticFeast,
    Jetstream,
    MoltenBulwark,
    WildfirePursuit,
    RiverRenewal,
    ReefArmor,
    BriarReprisal,
    GroveSoul,
    MountainHeart,
    FaultlineForce,
    Thundercoat,
    StormMind,
    MoonlitStep,
    CinderScales,
    Plagueborn,
    CoastalArmor,
    NetherAttunement,
    SporeSymbiosis,
    FelRush,
    FrostHide,
    RunicWard,
    RestlessDead,
    AstralPredator,
    Shadowmeld,
    ObsidianCore,
    DragonfireInstinct,
    BlightSovereign,
    CarrionRenewal,
    AbyssalPlate,
    TempestShell,
    PhaseHunter,
    VoidHunger,
    MycelialHeart,
    LuminousDream,
    FelOverdrive,
    AdamantHide,
    RimeSovereign,
    GlacierSoul,
    TitanRunes,
    StormScript,
    SoulReaper,
    GraveAegis,
    GroveSpark,
    AstralCanopy,
    SentinelBark,
    LeyDrinker,
    TidalSyntax,
    ArcaneRupture,
    ResonantHide,
    NaaruGrace,
    ExodarCrystal,
    MutatedSap,
    BloodBloom,
    UnstableCarapace,
    TwilightPelt,
    NightHunter,
    DarkshoreTide,
    KodoEndurance,
    CentaurBreaker,
    AncestralEcho,
    RedCarapace,
    RazorFrenzy,
    ScorpidSovereign,
    Bogskin,
    DreadChorus,
    MarshMender,
    FelOsmosis,
    CorruptionHeart,
    CleansedRoots,
    PhaseDust,
    DreamTraveler,
    PrismaticHide,
    ElunesFavor,
    MoonWard,
    StarWisdom,
    OpenPlains,
    Sunstrider,
    SkyFather,
    HiveInstinct,
    SwarmApex,
    ObsidianChitin,
    Updraft,
    CliffHunter,
    StormPeak,
    HeatHaze,
    MirageBody,
    DuneBurrow,
    KeenEyes,
    SentinelVigil,
    DreamingBough,
    LongRun,
    StormHooves,
    BarrensHardened,
    ThermalRider,
    Highwind,
    NeedleGale,
    PrimalBlood,
    ApexVenom,
    AncientPredator,
    WinterCoat,
    RimeHunter,
    AuroraPelt,
    TempleGrace,
    SentinelTraining,
    MoonwellBlessing,
    BloodFury,
    WarsongPursuit,
    OrgrimmarGrit,
    EarthmothersGift,
    TotemicWard,
    WindSpirit,
    ResonantMemory,
    VindicatorArmor,
    NaaruLight,
    SnowboundReflex,
    AvalancheLegs,
    CraglineEscape,
    HighlandResolve,
    StromgardeCharge,
    LeagueStandard,
    CarrionCurrent,
    DuststormWings,
    FossilFeast,
    RiftScent,
    DoomfireMaw,
    Netherstep,
    EmberShell,
    CinderFortress,
    BlackrockFurnace,
    EchoHearing,
    CryptThirst,
    Leyblood,
    SnowdriftFur,
    IceboundClaw,
    BrewersCourage,
    Nightweb,
    WidowsPatience,
    GraveSilk,
    PlagueTrail,
    Rotbane,
    ArgentResolve,
    ForestGrace,
    AncientOak,
    LionsDuty,
    GoldenPelt,
    SunstriderHunt,
    ArcaneWhiskers,
    RestlessProwl,
    BansheeHunger,
    TranquilDawn,
    Fieldcraft,
    HarvestSprint,
    FoothillThunder,
    SunwellSpark,
    Dawnfire,
    PlateauRadiance,
    LakesideScales,
    DeepwaterJaw,
    DamstonePlate,
    KindledCrest,
    LakeshireFlame,
    CanyonDraft,
    SlagCoat,
    FurnaceFrame,
    DarkIronHeat,
    MoonlitSonar,
    Shadowflight,
    PlagueThirst,
    JungleProwl,
    BloodHunt,
    GurubashiMight,
    Murkbody,
    Sorrowmire,
    TempleRegrowth,
    AerieInstinct,
    WildhammerWard,
    Stormfeather,
    GraveSoil,
    BlightDigestion,
    Cryptstone,
    CauldronSneak,
    PlagueFeast,
    Dawnwatch,
    FieldSalvage,
    HarvestProtocol,
    PeoplesBulwark,
    MarshShell,
    ThandolStone,
    MenethilStorm,
    CityCourage,
    KingsGuard,
    MageQuarterSpark,
    Forgehide,
    AnvilCharge,
    DeeprunCurrent,
    Sewerwise,
    ApothecaryMix,
    RoyalBlight,
    Sunfeather,
    PhoenixHunt,
    MagistersFlow
};

enum class BattleMode : uint8
{
    Wild,
    Trainer,
    PvP
};

enum class Side : uint8
{
    A,
    B
};

struct RuntimeConfig
{
    bool Enabled = true;
    bool PvPEnabled = true;
    bool Debug = false;
    uint32 StartingCaptureSeals = 5;
    uint32 MaxLevel = MAX_PAL_LEVEL;
    uint32 WildCooldownMs = 5000;
    uint32 InviteTimeoutSeconds = 30;
    uint32 TurnTimeoutSeconds = 15;
    uint32 MaxMissedPvPTurns = 3;
    float ChallengeDistance = 30.0f;
    uint32 CaptureBaseChance = 20;
    uint32 CaptureMissingHealthBonus = 65;
    uint32 CaptureLevelPenalty = 5;
    uint32 BaseMana = 40;
    uint32 ManaPerLevel = 4;
    uint32 FlailPower = 16;
    uint32 FlailRecoilPercent = 9;
};

struct MoveDef
{
    MoveId Id;
    char const* Token;
    Element Type;
    MoveCategory Category;
    uint16 Power;
    uint8 Accuracy;
    uint8 ManaCost;
    Effect AppliedEffect;
    uint8 EffectChance;
    uint8 EffectTurns;
    uint16 HealPower;
    uint8 DrainPercent;
};

struct PotionDef
{
    uint32 ItemId;
    uint16 Health;
    uint16 Mana;
    uint8 FallbackRequiredLevel;
};

// Curated, ordinary 3.3.5 consumables only. Zone/BG-only, quest, injector, and Endless
// variants are intentionally excluded because PocketPals bypasses normal item-use restrictions.
// Restoration is deliberately fixed per item entry. Pet level only controls maximum
// resources and eligibility; it never rescales an eligible potion into a level band.
constexpr std::array<PotionDef, 8> HEALTH_POTIONS = {{
    { 118,   45,   0,  1 }, // Minor
    { 858,   85,   0,  3 }, // Lesser
    { 929,  130,   0, 12 }, // Healing
    { 1710, 185,   0, 21 }, // Greater
    { 3928, 245,   0, 35 }, // Superior
    { 13446,310,   0, 45 }, // Major
    { 22829,380,   0, 55 }, // Super
    { 33447,460,   0, 70 }  // Runic
}};

constexpr std::array<PotionDef, 8> MANA_POTIONS = {{
    { 2455,   0,  16,  5 }, // Minor
    { 3385,   0,  30, 14 }, // Lesser
    { 3827,   0,  46, 22 }, // Mana
    { 6149,   0,  64, 31 }, // Greater
    { 13443,  0,  84, 41 }, // Superior
    { 13444,  0, 106, 49 }, // Major
    { 22832,  0, 132, 55 }, // Super
    { 33448,  0, 160, 70 }  // Runic
}};

constexpr std::array<PotionDef, 4> REJUVENATION_POTIONS = {{
    { 2456,  32,  12,  5 }, // Minor Rejuvenation
    { 18253,150,  58, 50 }, // Major Rejuvenation
    { 22850,220,  88, 65 }, // Super Rejuvenation
    { 40087,280, 112, 70 }  // Powerful Rejuvenation
}};

template <std::size_t N>
constexpr bool HasStrictlyIncreasingHealth(std::array<PotionDef, N> const& potions)
{
    for (std::size_t index = 1; index < N; ++index)
        if (potions[index - 1].Health >= potions[index].Health)
            return false;
    return true;
}

template <std::size_t N>
constexpr bool HasStrictlyIncreasingMana(std::array<PotionDef, N> const& potions)
{
    for (std::size_t index = 1; index < N; ++index)
        if (potions[index - 1].Mana >= potions[index].Mana)
            return false;
    return true;
}

static_assert(HasStrictlyIncreasingHealth(HEALTH_POTIONS), "Health potion entries must have strictly increasing fixed healing.");
static_assert(HasStrictlyIncreasingMana(MANA_POTIONS), "Mana potion entries must have strictly increasing fixed mana restoration.");
static_assert(HasStrictlyIncreasingHealth(REJUVENATION_POTIONS), "Rejuvenation entries must have strictly increasing fixed healing.");
static_assert(HasStrictlyIncreasingMana(REJUVENATION_POTIONS), "Rejuvenation entries must have strictly increasing fixed mana restoration.");

enum class EquipmentSlot : uint8
{
    Charm = 1,
    Guard = 2,
    Relic = 3
};

struct EquipmentDef
{
    uint32 ItemId;
    EquipmentSlot Slot;
    uint8 RequiredLevel;
};

constexpr EquipmentDef EQUIPMENT[] = {
    { 3300, EquipmentSlot::Charm, 1 }, { 5134, EquipmentSlot::Charm, 1 },
    { 4582, EquipmentSlot::Charm, 10 }, { 1288, EquipmentSlot::Charm, 20 },
    { 5637, EquipmentSlot::Charm, 25 },
    { 8165, EquipmentSlot::Guard, 40 }, { 8170, EquipmentSlot::Guard, 45 },
    { 15415, EquipmentSlot::Guard, 50 }, { 15417, EquipmentSlot::Guard, 50 },
    { 15416, EquipmentSlot::Guard, 55 }, { 19767, EquipmentSlot::Guard, 60 },
    { 7068, EquipmentSlot::Relic, 20 }, { 7070, EquipmentSlot::Relic, 20 },
    { 7075, EquipmentSlot::Relic, 40 }, { 7082, EquipmentSlot::Relic, 50 },
    { 19726, EquipmentSlot::Relic, 60 }, { 37700, EquipmentSlot::Relic, 70 },
    { 37701, EquipmentSlot::Relic, 70 }, { 37702, EquipmentSlot::Relic, 70 },
    { 37704, EquipmentSlot::Relic, 70 }, { 37705, EquipmentSlot::Relic, 70 }
};
struct SpeciesDef
{
    SpeciesId Id;
    char const* Token;
    Element Type;
    Passive Ability;
    uint16 BaseHealth;
    uint16 BaseAttack;
    uint16 BaseDefense;
    uint16 BaseSpeed;
};

struct LearnsetEntry
{
    SpeciesId Species;
    uint8 Level;
    MoveId MoveId;
};

struct EvolutionDef
{
    SpeciesId Base;
    SpeciesId Evolved;
    uint8 RequiredLevel;
    MoveId SignatureMove;
};

struct TrainerDef
{
    uint8 Rank;
    SpeciesId Species;
    uint8 Level;
};

constexpr std::array<MoveDef, 261> MOVES = {{
    { 1,  "ember_peck",       Element::Fire,   MoveCategory::Physical, 22,  95,  4, Effect::None,             0,   0,  0,  0 },
    { 2,  "lava_lob",         Element::Fire,   MoveCategory::Special,  26,  90,  7, Effect::Burn,            28,   3,  0,  0 },
    { 3,  "foam_dart",        Element::Water,  MoveCategory::Special,  22, 100,  4, Effect::None,             0,   0,  0,  0 },
    { 4,  "tide_slap",        Element::Water,  MoveCategory::Physical, 25,  92,  6, Effect::Slow,            25,   2,  0,  0 },
    { 5,  "sap_sling",        Element::Nature, MoveCategory::Special,  20, 100,  5, Effect::Slow,            45,   2,  0,  0 },
    { 6,  "spore_puff",       Element::Nature, MoveCategory::Special,  18,  96,  7, Effect::Stun,            20,   1,  0,  0 },
    { 7,  "pebble_bash",      Element::Earth,  MoveCategory::Physical, 24,  95,  5, Effect::None,             0,   0,  0,  0 },
    { 8,  "mud_buck",         Element::Earth,  MoveCategory::Special,  23,  92,  6, Effect::Slow,            35,   2,  0,  0 },
    { 9,  "spark_snap",       Element::Storm,  MoveCategory::Physical, 21, 100,  4, Effect::None,             0,   0,  0,  0 },
    { 10, "volt_jolt",        Element::Storm,  MoveCategory::Special,  24,  94,  6, Effect::Stun,            18,   1,  0,  0 },
    { 11, "guard_curl",       Element::Earth,  MoveCategory::Status,    0, 100,  5, Effect::Shield,         100,   2,  0,  0 },
    { 12, "rally_howl",       Element::Storm,  MoveCategory::Status,    0, 100,  4, Effect::AttackBuff,     100,   2,  0,  0 },
    { 13, "spring_mend",      Element::Water,  MoveCategory::Status,    0, 100,  8, Effect::Heal,           100,   0, 24,  0 },
    { 14, "ember_sip",        Element::Fire,   MoveCategory::Special,  18,  96,  6, Effect::Drain,          100,   0,  0, 50 },
    { 15, "smoke_veil",       Element::Fire,   MoveCategory::Status,    0, 100,  5, Effect::AccuracyDown,   100,   2,  0,  0 },
    { 16, "scorch_pounce",    Element::Fire,   MoveCategory::Physical, 24,  96,  6, Effect::Burn,            25,   0,  0,  0 },
    { 17, "last_spark",       Element::Fire,   MoveCategory::Special,  52,  90, 14, Effect::SelfDebuff,     100,   2,  0,  0 },
    { 18, "ember_ward",       Element::Fire,   MoveCategory::Status,    0, 100,  8, Effect::EmberWard,      100,   2,  0,  0 },
    { 19, "backdraft",        Element::Fire,   MoveCategory::Special,  20,  97,  7, Effect::BurnBonus,      100,   0,  0,  0 },
    { 20, "inferno_snap",     Element::Fire,   MoveCategory::Physical, 44,  90, 13, Effect::BurnRecoil,      40,   0,  0,  0 },
    { 21, "ice_needle",       Element::Water,  MoveCategory::Special,  24,  98,  5, Effect::Slow,            35,   2,  0,  0 },
    { 22, "flash_freeze",     Element::Water,  MoveCategory::Status,    0,  92, 10, Effect::Freeze,          25,   0,  0,  0 },
    { 23, "frost_shock",      Element::Water,  MoveCategory::Special,  30,  95,  9, Effect::Slow,           100,   2,  0,  0 },
    { 24, "deep_current",     Element::Water,  MoveCategory::Special,  46,  91, 14, Effect::Drain,          100,   0,  0, 25 },
    { 25, "bubble_nap",       Element::Water,  MoveCategory::Status,    0, 100, 10, Effect::HealSleep,      100,   1,  0,  0 },
    { 26, "geyser",           Element::Water,  MoveCategory::Special,  34,  94, 10, Effect::None,             0,   0,  0,  0 },
    { 27, "water_ward",       Element::Water,  MoveCategory::Status,    0, 100,  8, Effect::ShieldCureBurn, 100,   2,  0,  0 },
    { 28, "tidal_crash",      Element::Water,  MoveCategory::Physical, 46,  90, 14, Effect::Stun,            25,   1,  0,  0 },
    { 29, "toxic_needle",     Element::Nature, MoveCategory::Physical, 18,  98,  5, Effect::Poison,          45,   0,  0,  0 },
    { 30, "shed_skin",        Element::Nature, MoveCategory::Status,    0, 100,  8, Effect::CleanseShield,  100,   2,  0,  0 },
    { 31, "venom_bloom",      Element::Nature, MoveCategory::Special,  30,  94, 10, Effect::PoisonBonus,    100,   0,  0,  0 },
    { 32, "life_leech",       Element::Nature, MoveCategory::Special,  38,  92, 13, Effect::Drain,          100,   0,  0, 60 },
    { 33, "dream_dust",       Element::Nature, MoveCategory::Status,    0,  84, 10, Effect::Sleep,          100,   0,  0,  0 },
    { 34, "nightmare_nectar", Element::Nature, MoveCategory::Special,  20,  96,  8, Effect::SleepDrain,     100,   0,  0, 50 },
    { 35, "moon_spore",       Element::Nature, MoveCategory::Special,  30,  94, 10, Effect::ConditionalSleep,25,  0,  0,  0 },
    { 36, "lucid_burst",      Element::Nature, MoveCategory::Special,  45,  91, 14, Effect::SleepPierce,    100,   0,  0,  0 },
    { 37, "sand_blast",       Element::Earth,  MoveCategory::Special,  20,  98,  6, Effect::AccuracyDown,   100,   2,  0,  0 },
    { 38, "burrow_ambush",    Element::Earth,  MoveCategory::Physical, 30, 100, 10, Effect::TwoTurnProtect, 100,   1,  0,  0 },
    { 39, "stone_spikes",     Element::Earth,  MoveCategory::Status,    0, 100,  9, Effect::ContactRecoil,  100,   3,  0,  0 },
    { 40, "quaking_charge",   Element::Earth,  MoveCategory::Physical, 47,  88, 14, Effect::StunSelfSlow,    25,   1,  0,  0 },
    { 41, "magnet_drain",     Element::Earth,  MoveCategory::Special,  18,  98,  5, Effect::ManaSteal,      100,   0,  8,  0 },
    { 42, "overclock",        Element::Earth,  MoveCategory::Status,    0, 100,  9, Effect::Overclock,      100,   3,  0,  0 },
    { 43, "repair_cycle",     Element::Earth,  MoveCategory::Status,    0, 100, 11, Effect::HealSelfSlow,   100,   2, 30,  0 },
    { 44, "gear_grind",       Element::Earth,  MoveCategory::Physical, 14,  92, 12, Effect::MultiHitThree,  100,   0,  0,  0 },
    { 45, "mana_siphon",      Element::Storm,  MoveCategory::Special,  14, 100,  3, Effect::ManaSteal,      100,   0,  6,  0 },
    { 46, "arcane_surge",     Element::Storm,  MoveCategory::Special,  18,  98,  7, Effect::ManaPower,      100,   0,  0,  0 },
    { 47, "prism_burst",      Element::Storm,  MoveCategory::Special,  38,  94, 12, Effect::AdaptiveType,   100,   0,  0,  0 },
    { 48, "overflow",         Element::Storm,  MoveCategory::Special,  54,  88, 16, Effect::ManaRefund,     100,   0,  5,  0 },
    { 49, "static_net",       Element::Storm,  MoveCategory::Special,  16,  98,  6, Effect::Paralysis,      40,   0,  0,  0 },
    { 50, "tailwind",         Element::Storm,  MoveCategory::Status,    0, 100,  7, Effect::SpeedPriority,  100,   2,  0,  0 },
    { 51, "storm_dive",       Element::Storm,  MoveCategory::Physical, 40,  94, 12, Effect::TwoTurnEvade,   100,   1,  0,  0 },
    { 52, "tempest_call",     Element::Storm,  MoveCategory::Special,  46,  90, 14, Effect::Paralysis,      30,   0,  0,  0 },
    { 53, "solar_pounce",     Element::Fire,   MoveCategory::Physical, 48,  94, 15, Effect::Burn,            45,   0,  0,  0 },
    { 54, "caldera_burst",    Element::Fire,   MoveCategory::Special,  56,  89, 17, Effect::BurnRecoil,      55,   0,  0,  0 },
    { 55, "permafrost_lance", Element::Water,  MoveCategory::Special,  48,  93, 15, Effect::Freeze,          50,   1,  0,  0 },
    { 56, "monsoon_bulwark",  Element::Water,  MoveCategory::Status,    0, 100, 14, Effect::ShieldCureBurn, 100,   3,  0,  0 },
    { 57, "toxic_crescendo",  Element::Nature, MoveCategory::Physical, 18,  94, 15, Effect::MultiHitThree,  100,   0,  0,  0 },
    { 58, "eclipse_dream",    Element::Nature, MoveCategory::Special,  52,  92, 16, Effect::SleepPierce,    100,   0,  0,  0 },
    { 59, "dune_cataclysm",   Element::Earth,  MoveCategory::Physical, 58,  87, 17, Effect::StunSelfSlow,    40,   1,  0,  0 },
    { 60, "rewind_cycle",     Element::Earth,  MoveCategory::Status,    0, 100, 14, Effect::CleanseShield,  100,   3,  0,  0 },
    { 61, "prismatic_nova",   Element::Storm,  MoveCategory::Special,  54,  93, 17, Effect::AdaptiveType,   100,   0,  0,  0 },
    { 62, "skybreaker",       Element::Storm,  MoveCategory::Physical, 52,  92, 16, Effect::TwoTurnEvade,   100,   1,  0,  0 },
    { 63, "magma_aegis",      Element::Fire,   MoveCategory::Status,    0, 100, 14, Effect::EmberWard,      100,   3,  0,  0 },
    { 64, "wildfire_rend",    Element::Fire,   MoveCategory::Physical, 50,  93, 15, Effect::Burn,            50,   3,  0,  0 },
    { 65, "riptide_reversal", Element::Water,  MoveCategory::Special,  46,  94, 15, Effect::Drain,           100,   0,  0, 50 },
    { 66, "reef_restoration", Element::Water,  MoveCategory::Status,    0, 100, 14, Effect::Heal,            100,   0, 42,  0 },
    { 67, "bramble_stampede", Element::Nature, MoveCategory::Physical, 48,  94, 15, Effect::Poison,           55,   0,  0,  0 },
    { 68, "verdant_renewal",  Element::Nature, MoveCategory::Status,    0, 100, 14, Effect::CleanseShield,  100,   3,  0,  0 },
    { 69, "monolith_crush",   Element::Earth,  MoveCategory::Physical, 60,  86, 17, Effect::StunSelfSlow,     45,   1,  0,  0 },
    { 70, "faultline_flurry", Element::Earth,  MoveCategory::Physical, 18,  94, 15, Effect::MultiHitThree,   100,   0,  0,  0 },
    { 71, "thunder_maul",     Element::Storm,  MoveCategory::Physical, 50,  93, 16, Effect::Paralysis,        50,   0,  0,  0 },
    { 72, "ion_tempest",      Element::Storm,  MoveCategory::Special,  56,  90, 17, Effect::ManaRefund,      100,   0,  8,  0 },
    { 73, "moonlit_pounce",   Element::Nature, MoveCategory::Physical, 30,  96,  8, Effect::None,               0,   0,  0,  0 },
    { 74, "obsidian_cinder",  Element::Fire,   MoveCategory::Special,  28,  93,  8, Effect::Burn,              35,   0,  0,  0 },
    { 75, "plague_bite",      Element::Nature, MoveCategory::Physical, 25,  96,  7, Effect::Poison,            40,   0,  0,  0 },
    { 76, "shell_surge",      Element::Water,  MoveCategory::Physical, 28,  95,  8, Effect::Slow,              40,   2,  0,  0 },
    { 77, "nether_claw",      Element::Storm,  MoveCategory::Special,  24,  97,  7, Effect::ManaSteal,        100,   0,  8,  0 },
    { 78, "soporific_spores", Element::Nature, MoveCategory::Status,    0,  88, 10, Effect::Sleep,            100,   0,  0,  0 },
    { 79, "fel_gore",         Element::Fire,   MoveCategory::Physical, 34,  91, 10, Effect::BurnRecoil,        35,   0,  0,  0 },
    { 80, "frostbreath",      Element::Water,  MoveCategory::Special,  30,  94,  9, Effect::Freeze,            30,   1,  0,  0 },
    { 81, "rune_slam",        Element::Earth,  MoveCategory::Physical, 32,  93,  9, Effect::Stun,              25,   1,  0,  0 },
    { 82, "grave_chill",      Element::Water,  MoveCategory::Special,  28,  96,  8, Effect::Slow,             100,   2,  0,  0 },
    { 83, "starfall_rend",    Element::Storm,  MoveCategory::Physical, 52,  92, 16, Effect::Paralysis,         40,   0,  0,  0 },
    { 84, "eclipse_stalk",    Element::Nature, MoveCategory::Physical, 44, 100, 14, Effect::TwoTurnEvade,     100,   1,  0,  0 },
    { 85, "blackrock_aegis",  Element::Earth,  MoveCategory::Status,    0, 100, 14, Effect::CleanseShield,    100,   3,  0,  0 },
    { 86, "dragonfire_dive",  Element::Fire,   MoveCategory::Physical, 54,  92, 16, Effect::Burn,              55,   3,  0,  0 },
    { 87, "blightstorm",      Element::Nature, MoveCategory::Special,  48,  93, 15, Effect::Poison,            60,   0,  0,  0 },
    { 88, "carrion_feast",    Element::Nature, MoveCategory::Special,  44,  94, 15, Effect::Drain,            100,   0,  0, 75 },
    { 89, "abyssal_pincer",   Element::Water,  MoveCategory::Physical, 55,  90, 16, Effect::Stun,              35,   1,  0,  0 },
    { 90, "thunder_carapace", Element::Storm,  MoveCategory::Status,    0, 100, 14, Effect::ContactRecoil,    100,   3,  0,  0 },
    { 91, "netherstep",       Element::Storm,  MoveCategory::Physical, 48, 100, 15, Effect::TwoTurnEvade,     100,   1,  0,  0 },
    { 92, "void_siphon",      Element::Storm,  MoveCategory::Special,  42,  95, 14, Effect::ManaSteal,        100,   0, 14,  0 },
    { 93, "fungal_rebirth",   Element::Nature, MoveCategory::Status,    0, 100, 15, Effect::CleanseShield,    100,   3,  0,  0 },
    { 94, "phosphor_dream",   Element::Nature, MoveCategory::Special,  45,  92, 15, Effect::ConditionalSleep, 40,   0,  0,  0 },
    { 95, "felstorm_charge",  Element::Fire,   MoveCategory::Physical, 58,  88, 17, Effect::StunSelfSlow,      45,   1,  0,  0 },
    { 96, "adamant_guard",    Element::Earth,  MoveCategory::Status,    0, 100, 14, Effect::Shield,           100,   4,  0,  0 },
    { 97, "rime_tempest",     Element::Water,  MoveCategory::Special,  54,  92, 17, Effect::Freeze,            55,   1,  0,  0 },
    { 98, "glacial_fortress", Element::Water,  MoveCategory::Status,    0, 100, 15, Effect::ShieldCureBurn,   100,   4,  0,  0 },
    { 99, "runequake",        Element::Earth,  MoveCategory::Physical, 58,  89, 17, Effect::Stun,              45,   1,  0,  0 },
    {100, "stormscript",      Element::Storm,  MoveCategory::Special,  50,  94, 16, Effect::ManaRefund,       100,   0,  8,  0 },
    {101, "soul_harvest",     Element::Nature, MoveCategory::Special,  48,  93, 16, Effect::Drain,            100,   0,  0, 80 },
    {102, "tomb_ward",        Element::Earth,  MoveCategory::Status,    0, 100, 15, Effect::CleanseShield,    100,   4,  0,  0 },
    {103, "forest_glimmer", Element::Nature, MoveCategory::Special, 26,  97,  7, Effect::Slow,  35,  2,  0,  0 },
    {104, "astral_barrage", Element::Storm, MoveCategory::Special, 50,  93, 16, Effect::ManaRefund, 100,  0,  6,  0 },
    {105, "sentinel_grove", Element::Nature, MoveCategory::Status,  0, 100, 15, Effect::CleanseShield, 100,  4,  0,  0 },
    {106, "ley_surge", Element::Storm, MoveCategory::Special, 28,  96,  8, Effect::ManaSteal, 100,  0,  6,  0 },
    {107, "arcane_undertow", Element::Water, MoveCategory::Special, 50,  93, 16, Effect::Drain, 100,  0,  0, 60 },
    {108, "shattered_leyline", Element::Storm, MoveCategory::Special, 54,  91, 17, Effect::AdaptiveType, 100,  0,  0,  0 },
    {109, "naaru_prism", Element::Earth, MoveCategory::Status,  0, 100, 10, Effect::ShieldCureBurn, 100,  2,  0,  0 },
    {110, "exodar_radiance", Element::Nature, MoveCategory::Status,  0, 100, 15, Effect::Heal, 100,  0, 44,  0 },
    {111, "crystal_bastion", Element::Earth, MoveCategory::Status,  0, 100, 15, Effect::ShieldCureBurn, 100,  4,  0,  0 },
    {112, "crimson_spores", Element::Nature, MoveCategory::Special, 25,  95,  8, Effect::Poison,  45,  0,  0,  0 },
    {113, "corruption_bloom", Element::Nature, MoveCategory::Special, 46,  94, 15, Effect::PoisonBonus, 100,  0,  0,  0 },
    {114, "bloodmyst_frenzy", Element::Fire, MoveCategory::Physical, 50,  91, 16, Effect::BurnRecoil,  40,  0,  0,  0 },
    {115, "moonfall_ambush", Element::Nature, MoveCategory::Physical, 29,  96,  8, Effect::Slow,  35,  2,  0,  0 },
    {116, "blackshore_pounce", Element::Nature, MoveCategory::Physical, 46,  94, 15, Effect::TwoTurnEvade, 100,  1,  0,  0 },
    {117, "lunar_riptide", Element::Water, MoveCategory::Special, 48,  93, 15, Effect::Drain, 100,  0,  0, 55 },
    {118, "dust_trample", Element::Earth, MoveCategory::Physical, 30,  94,  8, Effect::Slow,  45,  2,  0,  0 },
    {119, "desolation_quake", Element::Earth, MoveCategory::Physical, 58,  88, 17, Effect::StunSelfSlow,  45,  1,  0,  0 },
    {120, "ancestral_stampede", Element::Nature, MoveCategory::Physical, 48,  93, 15, Effect::Drain, 100,  0,  0, 45 },
    {121, "durotar_sting", Element::Earth, MoveCategory::Physical, 27,  97,  7, Effect::Poison,  40,  0,  0,  0 },
    {122, "razorwind_sting", Element::Earth, MoveCategory::Physical, 17,  94, 15, Effect::MultiHitThree, 100,  0,  0,  0 },
    {123, "red_dust_venom", Element::Nature, MoveCategory::Special, 45,  94, 15, Effect::PoisonBonus, 100,  0,  0,  0 },
    {124, "bog_belch", Element::Water, MoveCategory::Special, 24,  97,  7, Effect::AccuracyDown, 100,  2,  0,  0 },
    {125, "witch_hill_wave", Element::Water, MoveCategory::Special, 44,  94, 15, Effect::SleepDrain, 100,  0,  0, 50 },
    {126, "theramore_mire", Element::Nature, MoveCategory::Status,  0, 100, 15, Effect::CleanseShield, 100,  4,  0,  0 },
    {127, "fel_sap", Element::Nature, MoveCategory::Special, 26,  96,  8, Effect::Drain, 100,  0,  0, 40 },
    {128, "demonic_overgrowth", Element::Fire, MoveCategory::Special, 48,  93, 16, Effect::BurnBonus, 100,  0,  0,  0 },
    {129, "cenarion_purge", Element::Nature, MoveCategory::Status,  0, 100, 15, Effect::CleanseShield, 100,  4,  0,  0 },
    {130, "faerie_blink", Element::Storm, MoveCategory::Special, 25,  98,  7, Effect::AccuracyDown, 100,  2,  0,  0 },
    {131, "emerald_dreamdust", Element::Nature, MoveCategory::Status,  0,  86, 15, Effect::Sleep, 100,  0,  0,  0 },
    {132, "dire_maul_prism", Element::Storm, MoveCategory::Special, 55,  92, 17, Effect::AdaptiveType, 100,  0,  0,  0 },
    {133, "moonfire_peck", Element::Nature, MoveCategory::Special, 28,  96,  8, Effect::Burn,  35,  3,  0,  0 },
    {134, "cenarion_moonward", Element::Earth, MoveCategory::Status,  0, 100, 15, Effect::Shield, 100,  4,  0,  0 },
    {135, "elune_starfall", Element::Storm, MoveCategory::Special, 18,  94, 16, Effect::MultiHitThree, 100,  0,  0,  0 },
    {136, "prairie_kick", Element::Nature, MoveCategory::Physical, 30,  97,  7, Effect::None,   0,  0,  0,  0 },
    {137, "sunwalk_charge", Element::Fire, MoveCategory::Physical, 49,  94, 15, Effect::Burn,  45,  3,  0,  0 },
    {138, "mesa_thunder", Element::Storm, MoveCategory::Special, 50,  93, 16, Effect::Paralysis,  45,  0,  0,  0 },
    {139, "hive_nibble", Element::Earth, MoveCategory::Physical, 27,  96,  7, Effect::Poison,  35,  0,  0,  0 },
    {140, "silithid_frenzy", Element::Nature, MoveCategory::Physical, 18,  94, 16, Effect::MultiHitThree, 100,  0,  0,  0 },
    {141, "aqir_bulwark", Element::Earth, MoveCategory::Status,  0, 100, 15, Effect::TwoTurnProtect, 100,  1,  0,  0 },
    {142, "crag_swoop", Element::Storm, MoveCategory::Physical, 29,  96,  8, Effect::Slow,  35,  2,  0,  0 },
    {143, "talon_faultline", Element::Earth, MoveCategory::Physical, 54,  90, 17, Effect::StunSelfSlow,  40,  1,  0,  0 },
    {144, "peak_tempest", Element::Storm, MoveCategory::Special, 53,  92, 17, Effect::Paralysis,  45,  0,  0,  0 },
    {145, "mirage_feint", Element::Earth, MoveCategory::Status,  0, 100,  8, Effect::AccuracyDown, 100,  2,  0,  0 },
    {146, "timeworn_mirage", Element::Storm, MoveCategory::Special, 46,  94, 15, Effect::TwoTurnEvade, 100,  1,  0,  0 },
    {147, "gadgetzan_ambush", Element::Earth, MoveCategory::Physical, 50,  93, 16, Effect::TwoTurnProtect, 100,  1,  0,  0 },
    {148, "bough_dive", Element::Nature, MoveCategory::Physical, 29,  97,  7, Effect::None,   0,  0,  0,  0 },
    {149, "shadowglen_watch", Element::Nature, MoveCategory::Status,  0, 100, 13, Effect::AttackBuff, 100,  3,  0,  0 },
    {150, "worldtree_dream", Element::Storm, MoveCategory::Special, 52,  93, 16, Effect::SleepPierce, 100,  0,  0,  0 },
    {151, "stripe_charge", Element::Storm, MoveCategory::Physical, 30,  96,  8, Effect::None,   0,  0,  0,  0 },
    {152, "crossroads_gallop", Element::Storm, MoveCategory::Physical, 50,  93, 16, Effect::Paralysis,  45,  0,  0,  0 },
    {153, "savanna_stampede", Element::Earth, MoveCategory::Physical, 54,  91, 17, Effect::Stun,  40,  1,  0,  0 },
    {154, "needle_dive", Element::Storm, MoveCategory::Physical, 30,  98,  8, Effect::SpeedPriority, 100,  2,  0,  0 },
    {155, "sky_lash", Element::Storm, MoveCategory::Special, 49,  94, 15, Effect::Paralysis,  45,  0,  0,  0 },
    {156, "canyon_cyclone", Element::Nature, MoveCategory::Special, 18,  94, 16, Effect::MultiHitThree, 100,  0,  0,  0 },
    {157, "crater_claw", Element::Nature, MoveCategory::Physical, 29,  96,  8, Effect::Poison,  40,  0,  0,  0 },
    {158, "devilsaur_toxin", Element::Nature, MoveCategory::Physical, 47,  93, 15, Effect::PoisonBonus, 100,  0,  0,  0 },
    {159, "primordial_rend", Element::Earth, MoveCategory::Physical, 56,  90, 17, Effect::BurnRecoil,  35,  0,  0,  0 },
    {160, "snow_pounce", Element::Water, MoveCategory::Physical, 29,  96,  8, Effect::Freeze,  30,  1,  0,  0 },
    {161, "everlook_blizzard", Element::Water, MoveCategory::Special, 52,  92, 17, Effect::Freeze,  55,  1,  0,  0 },
    {162, "aurora_hunt", Element::Storm, MoveCategory::Physical, 48,  95, 15, Effect::TwoTurnEvade, 100,  1,  0,  0 },
    {163, "temple_prowl", Element::Nature, MoveCategory::Physical, 30,  97,  8, Effect::None,   0,  0,  0,  0 },
    {164, "priestess_ambush", Element::Nature, MoveCategory::Physical, 49,  94, 15, Effect::ConditionalSleep,  25,  0,  0,  0 },
    {165, "darnassian_eclipse", Element::Storm, MoveCategory::Special, 52,  93, 16, Effect::SleepPierce, 100,  0,  0,  0 },
    {166, "horde_howl", Element::Fire, MoveCategory::Status,  0, 100,  8, Effect::AttackBuff, 100,  2,  0,  0 },
    {167, "warsong_rush", Element::Fire, MoveCategory::Physical, 51,  93, 16, Effect::Burn,  50,  3,  0,  0 },
    {168, "doomhammer_echo", Element::Earth, MoveCategory::Physical, 54,  91, 17, Effect::Stun,  45,  1,  0,  0 },
    {169, "totem_nudge", Element::Earth, MoveCategory::Physical, 28,  97,  7, Effect::None,   0,  0,  0,  0 },
    {170, "elder_highmount", Element::Earth, MoveCategory::Status,  0, 100, 15, Effect::Shield, 100,  4,  0,  0 },
    {171, "sky_spirit_charge", Element::Storm, MoveCategory::Physical, 49,  94, 16, Effect::TwoTurnEvade, 100,  1,  0,  0 },
    {172, "crystal_tusk", Element::Storm, MoveCategory::Physical, 29,  96,  8, Effect::ManaSteal, 100,  0,  5,  0 },
    {173, "vindicator_charge", Element::Earth, MoveCategory::Physical, 55,  90, 17, Effect::Stun,  45,  1,  0,  0 },
    {174, "gift_of_azure", Element::Storm, MoveCategory::Status,  0, 100, 15, Effect::Heal, 100,  0, 48,  0 },
    {175, "snowshoe_kick", Element::Water, MoveCategory::Physical, 29,  97,  8, Effect::Slow,  40,  2,  0,  0 },
    {176, "avalanche_bound", Element::Water, MoveCategory::Special, 52,  92, 16, Effect::Freeze,  45,  1,  0,  0 },
    {177, "cragline_sprint", Element::Earth, MoveCategory::Physical, 49,  95, 15, Effect::TwoTurnEvade, 100,  1,  0,  0 },
    {178, "highland_ram", Element::Earth, MoveCategory::Physical, 29,  97,  8, Effect::Stun,  20,  1,  0,  0 },
    {179, "stromgarde_charge", Element::Earth, MoveCategory::Physical, 52,  92, 16, Effect::Stun,  40,  1,  0,  0 },
    {180, "league_standard", Element::Storm, MoveCategory::Status,  0, 100, 15, Effect::Shield, 100,  4,  0,  0 },
    {181, "carrion_gust", Element::Earth, MoveCategory::Physical, 29,  97,  8, Effect::Stun,  20,  1,  0,  0 },
    {182, "dustbowl_dive", Element::Earth, MoveCategory::Physical, 52,  92, 16, Effect::Stun,  40,  1,  0,  0 },
    {183, "fossil_screech", Element::Nature, MoveCategory::Special, 50,  92, 15, Effect::Poison,  50,  0,  0,  0 },
    {184, "rift_bite", Element::Storm, MoveCategory::Physical, 29,  97,  8, Effect::Paralysis,  30,  0,  0,  0 },
    {185, "doomfire_rend", Element::Fire, MoveCategory::Special, 52,  92, 16, Effect::Burn,  50,  0,  0,  0 },
    {186, "netherstep_ambush", Element::Storm, MoveCategory::Special, 49,  95, 15, Effect::TwoTurnEvade, 100,  1,  0,  0 },
    {187, "ember_carapace", Element::Fire, MoveCategory::Physical, 29,  97,  8, Effect::Burn,  35,  0,  0,  0 },
    {188, "cinderwall", Element::Earth, MoveCategory::Status,  0, 100, 16, Effect::Shield, 100,  4,  0,  0 },
    {189, "blackrock_eruption", Element::Fire, MoveCategory::Special, 50,  92, 15, Effect::Burn,  50,  0,  0,  0 },
    {190, "tower_echolocation", Element::Nature, MoveCategory::Physical, 29,  97,  8, Effect::Poison,  35,  0,  0,  0 },
    {191, "crypt_drain", Element::Nature, MoveCategory::Special, 48,  94, 16, Effect::Drain, 100,  0,  0, 55 },
    {192, "leyblood_burst", Element::Storm, MoveCategory::Special, 50,  92, 15, Effect::Paralysis,  45,  0,  0,  0 },
    {193, "snowbank_pounce", Element::Water, MoveCategory::Physical, 29,  97,  8, Effect::Slow,  40,  2,  0,  0 },
    {194, "iceclaw_maul", Element::Water, MoveCategory::Special, 52,  92, 16, Effect::Freeze,  45,  1,  0,  0 },
    {195, "kegbreaker_rush", Element::Earth, MoveCategory::Physical, 50,  92, 15, Effect::Stun,  40,  1,  0,  0 },
    {196, "nightweb_snare", Element::Nature, MoveCategory::Physical, 28,  94,  8, Effect::Poison,  40,  0,  0,  0 },
    {197, "widowshade_venom", Element::Nature, MoveCategory::Special, 50,  94, 16, Effect::PoisonBonus, 100,  0,  0,  0 },
    {198, "grave_silk", Element::Earth, MoveCategory::Physical, 50,  92, 15, Effect::Stun,  40,  1,  0,  0 },
    {199, "plague_trail", Element::Nature, MoveCategory::Physical, 28,  94,  8, Effect::Poison,  40,  0,  0,  0 },
    {200, "rotfang_fever", Element::Nature, MoveCategory::Special, 50,  94, 16, Effect::PoisonBonus, 100,  0,  0,  0 },
    {201, "argent_rally", Element::Storm, MoveCategory::Status,  0, 100, 15, Effect::AttackBuff, 100,  3,  0,  0 },
    {202, "meadow_leap", Element::Nature, MoveCategory::Physical, 29,  97,  8, Effect::Poison,  35,  0,  0,  0 },
    {203, "oakheart_mend", Element::Nature, MoveCategory::Status,  0, 100, 16, Effect::Heal, 100,  0, 48,  0 },
    {204, "lionguard_stand", Element::Earth, MoveCategory::Status,  0, 100, 15, Effect::Shield, 100,  4,  0,  0 },
    {205, "golden_pounce", Element::Fire, MoveCategory::Physical, 29,  97,  8, Effect::Burn,  35,  0,  0,  0 },
    {206, "sunstrider_flare", Element::Fire, MoveCategory::Special, 52,  92, 16, Effect::Burn,  50,  0,  0,  0 },
    {207, "arcane_whisker", Element::Storm, MoveCategory::Special, 50,  92, 15, Effect::Paralysis,  45,  0,  0,  0 },
    {208, "restless_claw", Element::Water, MoveCategory::Physical, 29,  97,  8, Effect::Slow,  40,  2,  0,  0 },
    {209, "banshee_wail", Element::Nature, MoveCategory::Special, 52,  92, 16, Effect::Poison,  50,  0,  0,  0 },
    {210, "tranquil_dawn", Element::Storm, MoveCategory::Status,  0, 100, 15, Effect::Heal, 100,  0, 48,  0 },
    {211, "furrow_dash", Element::Nature, MoveCategory::Physical, 29,  97,  8, Effect::Poison,  35,  0,  0,  0 },
    {212, "harvest_pursuit", Element::Nature, MoveCategory::Physical, 49,  95, 16, Effect::TwoTurnEvade, 100,  1,  0,  0 },
    {213, "foothill_thunder", Element::Storm, MoveCategory::Special, 50,  92, 15, Effect::Paralysis,  45,  0,  0,  0 },
    {214, "sunwell_spark", Element::Storm, MoveCategory::Physical, 29,  97,  8, Effect::Paralysis,  30,  0,  0,  0 },
    {215, "dawnfire_nova", Element::Fire, MoveCategory::Special, 52,  92, 16, Effect::Burn,  50,  0,  0,  0 },
    {216, "plateau_radiance", Element::Storm, MoveCategory::Status,  0, 100, 15, Effect::Heal, 100,  0, 48,  0 },
    {217, "loch_snap", Element::Water, MoveCategory::Physical, 29,  97,  8, Effect::Slow,  40,  2,  0,  0 },
    {218, "deepwater_crush", Element::Water, MoveCategory::Special, 52,  92, 16, Effect::Freeze,  45,  1,  0,  0 },
    {219, "damstone_guard", Element::Earth, MoveCategory::Status,  0, 100, 15, Effect::Shield, 100,  4,  0,  0 },
    {220, "kindled_peck", Element::Fire, MoveCategory::Physical, 29,  97,  8, Effect::Burn,  35,  0,  0,  0 },
    {221, "lakeshire_blaze", Element::Fire, MoveCategory::Special, 52,  92, 16, Effect::Burn,  50,  0,  0,  0 },
    {222, "canyon_draft", Element::Storm, MoveCategory::Special, 49,  95, 15, Effect::TwoTurnEvade, 100,  1,  0,  0 },
    {223, "slag_spit", Element::Fire, MoveCategory::Physical, 29,  97,  8, Effect::Burn,  35,  0,  0,  0 },
    {224, "furnace_crush", Element::Earth, MoveCategory::Physical, 52,  92, 16, Effect::Stun,  40,  1,  0,  0 },
    {225, "dark_iron_heat", Element::Fire, MoveCategory::Special, 50,  92, 15, Effect::Burn,  50,  0,  0,  0 },
    {226, "moonsonar", Element::Nature, MoveCategory::Physical, 29,  97,  8, Effect::Poison,  35,  0,  0,  0 },
    {227, "shadowflight", Element::Nature, MoveCategory::Physical, 49,  95, 16, Effect::TwoTurnEvade, 100,  1,  0,  0 },
    {228, "plague_siphon", Element::Water, MoveCategory::Special, 48,  94, 15, Effect::Drain, 100,  0,  0, 55 },
    {229, "jungle_pounce", Element::Nature, MoveCategory::Physical, 29,  97,  8, Effect::Poison,  35,  0,  0,  0 },
    {230, "blood_hunt", Element::Nature, MoveCategory::Special, 52,  92, 16, Effect::Poison,  50,  0,  0,  0 },
    {231, "gurubashi_roar", Element::Earth, MoveCategory::Status,  0, 100, 15, Effect::AttackBuff, 100,  3,  0,  0 },
    {232, "murk_slap", Element::Nature, MoveCategory::Physical, 29,  97,  8, Effect::Poison,  35,  0,  0,  0 },
    {233, "sorrowmire_drain", Element::Water, MoveCategory::Special, 48,  94, 16, Effect::Drain, 100,  0,  0, 55 },
    {234, "temple_regrowth", Element::Nature, MoveCategory::Status,  0, 100, 15, Effect::Heal, 100,  0, 48,  0 },
    {235, "aerie_swoop", Element::Storm, MoveCategory::Physical, 29,  97,  8, Effect::Paralysis,  30,  0,  0,  0 },
    {236, "wildhammer_guard", Element::Earth, MoveCategory::Status,  0, 100, 16, Effect::Shield, 100,  4,  0,  0 },
    {237, "stormfeather_bolt", Element::Storm, MoveCategory::Special, 50,  92, 15, Effect::Paralysis,  45,  0,  0,  0 },
    {238, "grave_burrow", Element::Nature, MoveCategory::Physical, 29,  97,  8, Effect::Poison,  35,  0,  0,  0 },
    {239, "blight_digestion", Element::Nature, MoveCategory::Special, 48,  94, 16, Effect::Drain, 100,  0,  0, 55 },
    {240, "cryptstone_shell", Element::Earth, MoveCategory::Status,  0, 100, 15, Effect::Shield, 100,  4,  0,  0 },
    {241, "cauldron_gnaw", Element::Nature, MoveCategory::Physical, 29,  97,  8, Effect::Poison,  35,  0,  0,  0 },
    {242, "plague_feast", Element::Nature, MoveCategory::Special, 48,  94, 16, Effect::Drain, 100,  0,  0, 55 },
    {243, "dawnwatch_flash", Element::Storm, MoveCategory::Status,  0, 100, 15, Effect::Heal, 100,  0, 48,  0 },
    {244, "field_spark", Element::Earth, MoveCategory::Physical, 29,  97,  8, Effect::Stun,  20,  1,  0,  0 },
    {245, "harvest_protocol", Element::Earth, MoveCategory::Status,  0, 100, 16, Effect::AttackBuff, 100,  3,  0,  0 },
    {246, "peoples_bulwark", Element::Nature, MoveCategory::Status,  0, 100, 15, Effect::Shield, 100,  4,  0,  0 },
    {247, "marsh_pincer", Element::Water, MoveCategory::Physical, 29,  97,  8, Effect::Slow,  40,  2,  0,  0 },
    {248, "thandol_crush", Element::Earth, MoveCategory::Physical, 52,  92, 16, Effect::Stun,  40,  1,  0,  0 },
    {249, "menethil_tempest", Element::Storm, MoveCategory::Special, 50,  92, 15, Effect::Paralysis,  45,  0,  0,  0 },
    {250, "lionheart_paw", Element::Earth, MoveCategory::Physical, 29,  97,  8, Effect::Stun,  20,  1,  0,  0 },
    {251, "kings_charge", Element::Earth, MoveCategory::Physical, 52,  92, 16, Effect::Stun,  40,  1,  0,  0 },
    {252, "mage_quarter_surge", Element::Storm, MoveCategory::Special, 50,  92, 15, Effect::Paralysis,  45,  0,  0,  0 },
    {253, "forge_headbutt", Element::Earth, MoveCategory::Physical, 29,  97,  8, Effect::Stun,  20,  1,  0,  0 },
    {254, "anvil_drop", Element::Earth, MoveCategory::Physical, 52,  92, 16, Effect::Stun,  40,  1,  0,  0 },
    {255, "deeprun_current", Element::Storm, MoveCategory::Special, 50,  92, 15, Effect::Paralysis,  45,  0,  0,  0 },
    {256, "sewer_bite", Element::Nature, MoveCategory::Physical, 29,  97,  8, Effect::Poison,  35,  0,  0,  0 },
    {257, "apothecary_mix", Element::Nature, MoveCategory::Special, 48,  94, 16, Effect::Drain, 100,  0,  0, 55 },
    {258, "royal_blight", Element::Water, MoveCategory::Special, 50,  94, 15, Effect::PoisonBonus, 100,  0,  0,  0 },
    {259, "sunfeather_peck", Element::Fire, MoveCategory::Physical, 29,  97,  8, Effect::Burn,  35,  0,  0,  0 },
    {260, "phoenix_hunt", Element::Fire, MoveCategory::Physical, 49,  95, 16, Effect::TwoTurnEvade, 100,  1,  0,  0 },
    {261, "magister_flow", Element::Storm, MoveCategory::Status,  0, 100, 15, Effect::Heal, 100,  0, 48,  0 }
}};

static_assert(MOVES.size() == MAX_MOVE_ID && MOVES[MAX_MOVE_ID - 1].Id == MAX_MOVE_ID,
    "MoveId capacity must cover the complete contiguous PocketPals move catalog.");

constexpr std::array<SpeciesDef, 224> SPECIES = {{
    { SpeciesId::Lavapup,    "lavapup",    Element::Fire,   Passive::FireHeart,          116, 26, 18, 23 },
    { SpeciesId::Brookfin,   "brookfin",   Element::Water,  Passive::WaterFlow,          114, 24, 18, 22 },
    { SpeciesId::Mossbite,   "mossbite",   Element::Nature, Passive::NaturalRecovery,    118, 23, 19, 20 },
    { SpeciesId::Pebblit,    "pebblit",    Element::Earth,  Passive::Stonewall,          124, 25, 23, 16 },
    { SpeciesId::Voltuff,    "voltuff",    Element::Storm,  Passive::StormCharge,        108, 22, 17, 28 },
    { SpeciesId::Ashkit,     "ashkit",     Element::Fire,   Passive::FirstRoundHaste,    106, 28, 16, 31 },
    { SpeciesId::Cinderimp,  "cinderimp",  Element::Fire,   Passive::BurnFury,           112, 29, 17, 25 },
    { SpeciesId::Rimefin,    "rimefin",    Element::Water,  Passive::ParalysisImmune,    120, 23, 22, 19 },
    { SpeciesId::Bubbletoad, "bubbletoad", Element::Water,  Passive::FirstHitGuard,      128, 22, 24, 14 },
    { SpeciesId::Venomling,  "venomling",  Element::Nature, Passive::VenomContact,       110, 25, 17, 30 },
    { SpeciesId::Dreamoth,   "dreamoth",   Element::Nature, Passive::DreamWalker,        115, 22, 18, 28 },
    { SpeciesId::Sandscarab, "sandscarab", Element::Earth,  Passive::LastStand,          126, 25, 25, 13 },
    { SpeciesId::Gearmite,   "gearmite",   Element::Earth,  Passive::Clockwork,          118, 27, 24, 16 },
    { SpeciesId::Manawyrm,   "manawyrm",   Element::Storm,  Passive::ManaFeed,           104, 29, 15, 34 },
    { SpeciesId::Cloudray,   "cloudray",   Element::Storm,  Passive::EarthGlide,         111, 25, 18, 30 },
    { SpeciesId::Pyrelion,   "pyrelion",   Element::Fire,   Passive::SearingMomentum,    132, 36, 22, 38 },
    { SpeciesId::Infernodrake,"infernodrake",Element::Fire, Passive::CalderaCore,        142, 38, 24, 31 },
    { SpeciesId::Glacifin,   "glacifin",   Element::Water,  Passive::Permafrost,         152, 31, 31, 25 },
    { SpeciesId::Delugetoad, "delugetoad", Element::Water,  Passive::DeepReservoir,      166, 29, 34, 18 },
    { SpeciesId::Thornmantis,"thornmantis",Element::Nature, Passive::ApexToxin,          136, 34, 23, 38 },
    { SpeciesId::Lunamora,   "lunamora",   Element::Nature, Passive::DreamSovereign,     143, 31, 24, 35 },
    { SpeciesId::Scarabastion,"scarabastion",Element::Earth,Passive::LivingBastion,      166, 32, 37, 16 },
    { SpeciesId::Chronoclaw, "chronoclaw", Element::Earth,  Passive::RewindSpring,       150, 36, 34, 22 },
    { SpeciesId::Prismwyrm,  "prismwyrm",  Element::Storm,  Passive::PrismaticFeast,     130, 39, 21, 42 },
    { SpeciesId::Tempestray, "tempestray", Element::Storm,  Passive::Jetstream,          140, 34, 25, 39 },
    { SpeciesId::Magmahound, "magmahound", Element::Fire,   Passive::MoltenBulwark,      158, 34, 35, 28 },
    { SpeciesId::Emberfang,  "emberfang",  Element::Fire,   Passive::WildfirePursuit,    174, 39, 39, 38 },
    { SpeciesId::Torrentail, "torrentail", Element::Water,  Passive::RiverRenewal,       140, 34, 25, 39 },
    { SpeciesId::Reefwarden,"reefwarden",  Element::Water,  Passive::ReefArmor,          162, 38, 36, 43 },
    { SpeciesId::Briarhowl,  "briarhowl",  Element::Nature, Passive::BriarReprisal,      143, 37, 26, 35 },
    { SpeciesId::Groveguard,"groveguard",  Element::Nature, Passive::GroveSoul,          164, 41, 36, 39 },
    { SpeciesId::Monolithon,"monolithon",  Element::Earth,  Passive::MountainHeart,      176, 32, 41, 20 },
    { SpeciesId::Cragcharger,"cragcharger",Element::Earth,  Passive::FaultlineForce,     192, 39, 45, 32 },
    { SpeciesId::Thundermaw,"thundermaw",  Element::Storm,  Passive::Thundercoat,        143, 38, 25, 42 },
    { SpeciesId::Stormseer,  "stormseer",  Element::Storm,  Passive::StormMind,          159, 42, 29, 46 },
    { SpeciesId::Mooncub,    "mooncub",    Element::Nature, Passive::MoonlitStep,        110, 25, 18, 31 },
    { SpeciesId::Cinderwhelp,"cinderwhelp",Element::Fire,   Passive::CinderScales,       120, 27, 22, 21 },
    { SpeciesId::Plaguegrub, "plaguegrub", Element::Nature, Passive::Plagueborn,         122, 24, 21, 18 },
    { SpeciesId::Tidecrawler,"tidecrawler",Element::Water,  Passive::CoastalArmor,       128, 25, 25, 15 },
    { SpeciesId::Netherkit,  "netherkit",  Element::Storm,  Passive::NetherAttunement,   106, 29, 16, 33 },
    { SpeciesId::Sporebud,   "sporebud",   Element::Nature, Passive::SporeSymbiosis,     124, 21, 23, 17 },
    { SpeciesId::Felboarlet, "felboarlet", Element::Fire,   Passive::FelRush,             126, 30, 20, 24 },
    { SpeciesId::Frostbroodling,"frostbroodling",Element::Water,Passive::FrostHide,      118, 25, 22, 25 },
    { SpeciesId::Runecub,    "runecub",    Element::Earth,  Passive::RunicWard,           130, 25, 26, 16 },
    { SpeciesId::Geistling,  "geistling",  Element::Water,  Passive::RestlessDead,        112, 27, 18, 29 },
    { SpeciesId::Starclaw,   "starclaw",   Element::Storm,  Passive::AstralPredator,      138, 38, 24, 42 },
    { SpeciesId::Duskmane,   "duskmane",   Element::Nature, Passive::Shadowmeld,          154, 42, 29, 46 },
    { SpeciesId::Obsidrake,  "obsidrake",  Element::Earth,  Passive::ObsidianCore,        170, 33, 39, 25 },
    { SpeciesId::Flamewing,  "flamewing",  Element::Fire,   Passive::DragonfireInstinct,  186, 40, 43, 36 },
    { SpeciesId::Blightmoth, "blightmoth", Element::Nature, Passive::BlightSovereign,     146, 37, 25, 35 },
    { SpeciesId::Carrionguard,"carrionguard",Element::Nature,Passive::CarrionRenewal,     168, 41, 36, 39 },
    { SpeciesId::Deepclaw,   "deepclaw",   Element::Water,  Passive::AbyssalPlate,        176, 34, 41, 20 },
    { SpeciesId::Stormshell, "stormshell", Element::Storm,  Passive::TempestShell,        192, 38, 45, 33 },
    { SpeciesId::Netherlynx, "netherlynx", Element::Storm,  Passive::PhaseHunter,         136, 40, 22, 45 },
    { SpeciesId::Voidmaw,    "voidmaw",    Element::Storm,  Passive::VoidHunger,          152, 44, 27, 49 },
    { SpeciesId::Fungalord,  "fungalord",  Element::Nature, Passive::MycelialHeart,       174, 30, 38, 22 },
    { SpeciesId::Glowcap,    "glowcap",    Element::Nature, Passive::LuminousDream,       190, 36, 42, 36 },
    { SpeciesId::Felravager, "felravager", Element::Fire,   Passive::FelOverdrive,        150, 43, 27, 37 },
    { SpeciesId::Ironhide,   "ironhide",   Element::Earth,  Passive::AdamantHide,         182, 47, 43, 41 },
    { SpeciesId::Rimewing,   "rimewing",   Element::Water,  Passive::RimeSovereign,       146, 39, 27, 41 },
    { SpeciesId::Glaciguard, "glaciguard", Element::Water,  Passive::GlacierSoul,         180, 43, 45, 45 },
    { SpeciesId::Runebear,   "runebear",   Element::Earth,  Passive::TitanRunes,          178, 40, 40, 24 },
    { SpeciesId::Stormursine,"stormursine",Element::Storm,  Passive::StormScript,         194, 44, 44, 39 },
    { SpeciesId::Soulreaper, "soulreaper", Element::Nature, Passive::SoulReaper,          144, 41, 25, 40 },
    { SpeciesId::Gravewarden,"gravewarden",Element::Earth,  Passive::GraveAegis,          184, 45, 44, 44 },
    { SpeciesId::Wispseed, "wispseed", Element::Nature, Passive::GroveSpark, 110, 24, 18, 30 },
    { SpeciesId::Runescale, "runescale", Element::Storm, Passive::LeyDrinker, 106, 28, 16, 33 },
    { SpeciesId::Crystalhorn, "crystalhorn", Element::Earth, Passive::ResonantHide, 122, 23, 24, 19 },
    { SpeciesId::Bloodspore, "bloodspore", Element::Nature, Passive::MutatedSap, 120, 25, 20, 21 },
    { SpeciesId::Gloomcub, "gloomcub", Element::Nature, Passive::TwilightPelt, 108, 26, 17, 32 },
    { SpeciesId::Kodocalf, "kodocalf", Element::Earth, Passive::KodoEndurance, 132, 25, 27, 14 },
    { SpeciesId::Scorpidling, "scorpidling", Element::Earth, Passive::RedCarapace, 118, 27, 23, 20 },
    { SpeciesId::Mirecroaker, "mirecroaker", Element::Water, Passive::Bogskin, 128, 22, 25, 15 },
    { SpeciesId::Taintseed, "taintseed", Element::Nature, Passive::FelOsmosis, 116, 25, 19, 23 },
    { SpeciesId::Faedart, "faedart", Element::Storm, Passive::PhaseDust, 104, 27, 16, 35 },
    { SpeciesId::Moonkinling, "moonkinling", Element::Nature, Passive::ElunesFavor, 124, 24, 22, 20 },
    { SpeciesId::Plainstrider, "plainstrider", Element::Nature, Passive::OpenPlains, 112, 27, 18, 30 },
    { SpeciesId::Qirajilarva, "qirajilarva", Element::Earth, Passive::HiveInstinct, 126, 26, 26, 13 },
    { SpeciesId::Wyvernpup, "wyvernpup", Element::Storm, Passive::Updraft, 110, 27, 18, 32 },
    { SpeciesId::Sandkit, "sandkit", Element::Earth, Passive::HeatHaze, 106, 25, 17, 34 },
    { SpeciesId::Owlet, "owlet", Element::Nature, Passive::KeenEyes, 108, 24, 18, 31 },
    { SpeciesId::Zhevrafoal, "zhevrafoal", Element::Storm, Passive::LongRun, 114, 28, 19, 30 },
    { SpeciesId::Windserpent, "windserpent", Element::Storm, Passive::ThermalRider, 104, 27, 15, 36 },
    { SpeciesId::Ravasaur, "ravasaur", Element::Nature, Passive::PrimalBlood, 116, 29, 18, 29 },
    { SpeciesId::Frostsabercub, "frostsabercub", Element::Water, Passive::WinterCoat, 114, 26, 20, 30 },
    { SpeciesId::Templekit, "templekit", Element::Nature, Passive::TempleGrace, 110, 25, 18, 31 },
    { SpeciesId::Redwolfpup, "redwolfpup", Element::Fire, Passive::BloodFury, 116, 28, 19, 28 },
    { SpeciesId::Spiritcalf, "spiritcalf", Element::Earth, Passive::EarthmothersGift, 130, 23, 26, 16 },
    { SpeciesId::Elekkcalf, "elekkcalf", Element::Storm, Passive::ResonantMemory, 128, 25, 25, 17 },
    { SpeciesId::Starbough, "starbough", Element::Storm, Passive::AstralCanopy, 142, 37, 25, 42 },
    { SpeciesId::Sentinelroot, "sentinelroot", Element::Nature, Passive::SentinelBark, 168, 41, 39, 46 },
    { SpeciesId::Tiderune, "tiderune", Element::Water, Passive::TidalSyntax, 150, 37, 28, 38 },
    { SpeciesId::Tempestcoil, "tempestcoil", Element::Storm, Passive::ArcaneRupture, 166, 41, 32, 45 },
    { SpeciesId::Lightstride, "lightstride", Element::Nature, Passive::NaaruGrace, 160, 34, 33, 31 },
    { SpeciesId::Gemcrown, "gemcrown", Element::Earth, Passive::ExodarCrystal, 176, 38, 43, 35 },
    { SpeciesId::Corruptbloom, "corruptbloom", Element::Nature, Passive::BloodBloom, 150, 38, 27, 34 },
    { SpeciesId::Ravagecap, "ravagecap", Element::Fire, Passive::UnstableCarapace, 166, 42, 31, 38 },
    { SpeciesId::Shadowstalker, "shadowstalker", Element::Nature, Passive::NightHunter, 142, 40, 24, 45 },
    { SpeciesId::Moontide, "moontide", Element::Water, Passive::DarkshoreTide, 158, 44, 29, 49 },
    { SpeciesId::Rumbleback, "rumbleback", Element::Earth, Passive::CentaurBreaker, 188, 40, 45, 22 },
    { SpeciesId::Spiritback, "spiritback", Element::Nature, Passive::AncestralEcho, 204, 44, 49, 29 },
    { SpeciesId::Razorclaw, "razorclaw", Element::Earth, Passive::RazorFrenzy, 152, 42, 31, 35 },
    { SpeciesId::Venomplate, "venomplate", Element::Nature, Passive::ScorpidSovereign, 172, 46, 42, 39 },
    { SpeciesId::Dreadcroak, "dreadcroak", Element::Water, Passive::DreadChorus, 166, 36, 34, 27 },
    { SpeciesId::Marshwarden, "marshwarden", Element::Nature, Passive::MarshMender, 184, 40, 44, 31 },
    { SpeciesId::Felbloom, "felbloom", Element::Fire, Passive::CorruptionHeart, 148, 40, 26, 36 },
    { SpeciesId::Cleansprout, "cleansprout", Element::Nature, Passive::CleansedRoots, 172, 44, 40, 40 },
    { SpeciesId::Dreamwing, "dreamwing", Element::Nature, Passive::DreamTraveler, 138, 38, 24, 46 },
    { SpeciesId::Prismtail, "prismtail", Element::Storm, Passive::PrismaticHide, 154, 42, 28, 50 },
    { SpeciesId::Lunaguard, "lunaguard", Element::Earth, Passive::MoonWard, 180, 33, 44, 26 },
    { SpeciesId::Starseer, "starseer", Element::Storm, Passive::StarWisdom, 196, 39, 48, 38 },
    { SpeciesId::Sunrunner, "sunrunner", Element::Fire, Passive::Sunstrider, 146, 41, 25, 44 },
    { SpeciesId::Thunderplume, "thunderplume", Element::Storm, Passive::SkyFather, 162, 45, 29, 48 },
    { SpeciesId::Hivereaver, "hivereaver", Element::Nature, Passive::SwarmApex, 158, 42, 34, 31 },
    { SpeciesId::Obsidrone, "obsidrone", Element::Earth, Passive::ObsidianChitin, 188, 46, 46, 35 },
    { SpeciesId::Cragwing, "cragwing", Element::Earth, Passive::CliffHunter, 154, 41, 31, 43 },
    { SpeciesId::Stormtalon, "stormtalon", Element::Storm, Passive::StormPeak, 170, 45, 35, 47 },
    { SpeciesId::Miragefang, "miragefang", Element::Storm, Passive::MirageBody, 138, 39, 24, 48 },
    { SpeciesId::Dunestalker, "dunestalker", Element::Earth, Passive::DuneBurrow, 160, 43, 36, 52 },
    { SpeciesId::Sentinelowl, "sentinelowl", Element::Nature, Passive::SentinelVigil, 150, 38, 29, 43 },
    { SpeciesId::Dreamfeather, "dreamfeather", Element::Storm, Passive::DreamingBough, 166, 42, 33, 47 },
    { SpeciesId::Thunderhoof, "thunderhoof", Element::Storm, Passive::StormHooves, 154, 42, 27, 44 },
    { SpeciesId::Duststripe, "duststripe", Element::Earth, Passive::BarrensHardened, 170, 46, 36, 48 },
    { SpeciesId::Cloudcoil, "cloudcoil", Element::Storm, Passive::Highwind, 138, 40, 23, 49 },
    { SpeciesId::Skyfang, "skyfang", Element::Nature, Passive::NeedleGale, 154, 44, 27, 53 },
    { SpeciesId::Venomjaw, "venomjaw", Element::Nature, Passive::ApexVenom, 148, 43, 25, 42 },
    { SpeciesId::Primeclaw, "primeclaw", Element::Earth, Passive::AncientPredator, 164, 47, 31, 46 },
    { SpeciesId::Shiverfang, "shiverfang", Element::Water, Passive::RimeHunter, 150, 40, 28, 43 },
    { SpeciesId::Auroraprowler, "auroraprowler", Element::Storm, Passive::AuroraPelt, 166, 44, 32, 47 },
    { SpeciesId::Sentinelprowler, "sentinelprowler", Element::Nature, Passive::SentinelTraining, 150, 39, 27, 44 },
    { SpeciesId::Moonwarden, "moonwarden", Element::Storm, Passive::MoonwellBlessing, 166, 43, 34, 48 },
    { SpeciesId::Warsongworg, "warsongworg", Element::Fire, Passive::WarsongPursuit, 150, 43, 26, 42 },
    { SpeciesId::Doomhowler, "doomhowler", Element::Earth, Passive::OrgrimmarGrit, 170, 47, 38, 46 },
    { SpeciesId::Totemhoof, "totemhoof", Element::Earth, Passive::TotemicWard, 186, 34, 45, 24 },
    { SpeciesId::Windwalker, "windwalker", Element::Storm, Passive::WindSpirit, 202, 38, 49, 38 },
    { SpeciesId::Vindicatorelekk, "vindicatorelekk", Element::Earth, Passive::VindicatorArmor, 188, 40, 44, 26 },
    { SpeciesId::Naaruelekk, "naaruelekk", Element::Storm, Passive::NaaruLight, 204, 44, 48, 32 },
    { SpeciesId::Snowhare, "snowhare", Element::Water, Passive::SnowboundReflex, 120, 24, 23, 20 },
    { SpeciesId::Frostjack, "frostjack", Element::Water, Passive::AvalancheLegs, 154, 39, 33, 33 },
    { SpeciesId::Cragrunner, "cragrunner", Element::Earth, Passive::CraglineEscape, 170, 43, 43, 37 },
    { SpeciesId::Highlandram, "highlandram", Element::Earth, Passive::HighlandResolve, 130, 27, 27, 18 },
    { SpeciesId::Warhorn, "warhorn", Element::Earth, Passive::StromgardeCharge, 164, 42, 37, 31 },
    { SpeciesId::Stormcharger, "stormcharger", Element::Storm, Passive::LeagueStandard, 180, 46, 47, 35 },
    { SpeciesId::Rockvulture, "rockvulture", Element::Earth, Passive::CarrionCurrent, 132, 28, 28, 19 },
    { SpeciesId::Dustreaver, "dustreaver", Element::Earth, Passive::DuststormWings, 166, 43, 38, 32 },
    { SpeciesId::Bonescreecher, "bonescreecher", Element::Nature, Passive::FossilFeast, 182, 47, 48, 36 },
    { SpeciesId::Rifthound, "rifthound", Element::Storm, Passive::RiftScent, 114, 27, 20, 35 },
    { SpeciesId::Doomfang, "doomfang", Element::Fire, Passive::DoomfireMaw, 148, 42, 30, 48 },
    { SpeciesId::Riftstalker, "riftstalker", Element::Storm, Passive::Netherstep, 164, 46, 40, 52 },
    { SpeciesId::Flamebeetle, "flamebeetle", Element::Fire, Passive::EmberShell, 124, 29, 19, 30 },
    { SpeciesId::Cinderplate, "cinderplate", Element::Earth, Passive::CinderFortress, 158, 44, 29, 43 },
    { SpeciesId::Magmawing, "magmawing", Element::Fire, Passive::BlackrockFurnace, 174, 48, 39, 47 },
    { SpeciesId::Manorbat, "manorbat", Element::Nature, Passive::EchoHearing, 116, 27, 21, 25 },
    { SpeciesId::Cryptwing, "cryptwing", Element::Nature, Passive::CryptThirst, 150, 42, 31, 38 },
    { SpeciesId::Leyvamp, "leyvamp", Element::Storm, Passive::Leyblood, 166, 46, 41, 42 },
    { SpeciesId::Snowcub, "snowcub", Element::Water, Passive::SnowdriftFur, 122, 24, 25, 21 },
    { SpeciesId::Iceclaw, "iceclaw", Element::Water, Passive::IceboundClaw, 156, 39, 35, 34 },
    { SpeciesId::Brewmaul, "brewmaul", Element::Earth, Passive::BrewersCourage, 172, 43, 45, 38 },
    { SpeciesId::Nightspider, "nightspider", Element::Nature, Passive::Nightweb, 120, 26, 23, 27 },
    { SpeciesId::Widowshade, "widowshade", Element::Nature, Passive::WidowsPatience, 154, 41, 33, 40 },
    { SpeciesId::Graveweb, "graveweb", Element::Earth, Passive::GraveSilk, 170, 45, 43, 44 },
    { SpeciesId::Plaguehound, "plaguehound", Element::Nature, Passive::PlagueTrail, 122, 27, 20, 28 },
    { SpeciesId::Rotfang, "rotfang", Element::Nature, Passive::Rotbane, 156, 42, 30, 41 },
    { SpeciesId::Argentmastiff, "argentmastiff", Element::Storm, Passive::ArgentResolve, 172, 46, 40, 45 },
    { SpeciesId::Fawn, "fawn", Element::Nature, Passive::ForestGrace, 124, 25, 21, 29 },
    { SpeciesId::Oakheart, "oakheart", Element::Nature, Passive::AncientOak, 158, 40, 31, 42 },
    { SpeciesId::Lionguard, "lionguard", Element::Earth, Passive::LionsDuty, 174, 44, 41, 46 },
    { SpeciesId::Lynxcub, "lynxcub", Element::Fire, Passive::GoldenPelt, 116, 29, 21, 26 },
    { SpeciesId::Sunprowler, "sunprowler", Element::Fire, Passive::SunstriderHunt, 150, 44, 31, 39 },
    { SpeciesId::Arcanelinx, "arcanelinx", Element::Storm, Passive::ArcaneWhiskers, 166, 48, 41, 43 },
    { SpeciesId::Ghostclaw, "ghostclaw", Element::Water, Passive::RestlessProwl, 122, 26, 26, 21 },
    { SpeciesId::Bansheefang, "bansheefang", Element::Nature, Passive::BansheeHunger, 156, 41, 36, 34 },
    { SpeciesId::Tranquilspirit, "tranquilspirit", Element::Storm, Passive::TranquilDawn, 172, 45, 46, 38 },
    { SpeciesId::Farmfox, "farmfox", Element::Nature, Passive::Fieldcraft, 120, 25, 20, 27 },
    { SpeciesId::Harvesttail, "harvesttail", Element::Nature, Passive::HarvestSprint, 154, 40, 30, 40 },
    { SpeciesId::Stormpelt, "stormpelt", Element::Storm, Passive::FoothillThunder, 170, 44, 40, 44 },
    { SpeciesId::Sunmote, "sunmote", Element::Storm, Passive::SunwellSpark, 114, 28, 18, 35 },
    { SpeciesId::Dawnspark, "dawnspark", Element::Fire, Passive::Dawnfire, 148, 43, 28, 48 },
    { SpeciesId::Sunwellseraph, "sunwellseraph", Element::Storm, Passive::PlateauRadiance, 164, 47, 38, 52 },
    { SpeciesId::Lochling, "lochling", Element::Water, Passive::LakesideScales, 128, 26, 25, 24 },
    { SpeciesId::Lochjaw, "lochjaw", Element::Water, Passive::DeepwaterJaw, 162, 41, 35, 37 },
    { SpeciesId::Damwarden, "damwarden", Element::Earth, Passive::DamstonePlate, 178, 45, 45, 41 },
    { SpeciesId::Emberwhelp, "emberwhelp", Element::Fire, Passive::KindledCrest, 116, 28, 22, 26 },
    { SpeciesId::Embercrest, "embercrest", Element::Fire, Passive::LakeshireFlame, 150, 43, 32, 39 },
    { SpeciesId::Canyonwing, "canyonwing", Element::Storm, Passive::CanyonDraft, 166, 47, 42, 43 },
    { SpeciesId::Slagling, "slagling", Element::Fire, Passive::SlagCoat, 118, 29, 19, 27 },
    { SpeciesId::Furnacecore, "furnacecore", Element::Earth, Passive::FurnaceFrame, 152, 44, 29, 40 },
    { SpeciesId::Darkironbeast, "darkironbeast", Element::Fire, Passive::DarkIronHeat, 168, 48, 39, 44 },
    { SpeciesId::Moonbat, "moonbat", Element::Nature, Passive::MoonlitSonar, 120, 27, 21, 27 },
    { SpeciesId::Shadowwing, "shadowwing", Element::Nature, Passive::Shadowflight, 154, 42, 31, 40 },
    { SpeciesId::Plagueech, "plagueech", Element::Water, Passive::PlagueThirst, 170, 46, 41, 44 },
    { SpeciesId::Panthercub, "panthercub", Element::Nature, Passive::JungleProwl, 122, 25, 22, 28 },
    { SpeciesId::Bloodstalker, "bloodstalker", Element::Nature, Passive::BloodHunt, 156, 40, 32, 41 },
    { SpeciesId::Jungleking, "jungleking", Element::Earth, Passive::GurubashiMight, 172, 44, 42, 45 },
    { SpeciesId::Bogling, "bogling", Element::Nature, Passive::Murkbody, 124, 26, 23, 29 },
    { SpeciesId::Boglurker, "boglurker", Element::Water, Passive::Sorrowmire, 158, 41, 33, 42 },
    { SpeciesId::Templemoss, "templemoss", Element::Nature, Passive::TempleRegrowth, 174, 45, 43, 46 },
    { SpeciesId::Gryphlet, "gryphlet", Element::Storm, Passive::AerieInstinct, 108, 29, 17, 32 },
    { SpeciesId::Aerieguard, "aerieguard", Element::Earth, Passive::WildhammerWard, 142, 44, 27, 45 },
    { SpeciesId::Stormbeak, "stormbeak", Element::Storm, Passive::Stormfeather, 158, 48, 37, 49 },
    { SpeciesId::Graveworm, "graveworm", Element::Nature, Passive::GraveSoil, 118, 25, 21, 26 },
    { SpeciesId::Blightcoil, "blightcoil", Element::Nature, Passive::BlightDigestion, 152, 40, 31, 39 },
    { SpeciesId::Cryptburrower, "cryptburrower", Element::Earth, Passive::Cryptstone, 168, 44, 41, 43 },
    { SpeciesId::Cauldronrat, "cauldronrat", Element::Nature, Passive::CauldronSneak, 120, 26, 22, 27 },
    { SpeciesId::Plaguegnaw, "plaguegnaw", Element::Nature, Passive::PlagueFeast, 154, 41, 32, 40 },
    { SpeciesId::Dawnwhisker, "dawnwhisker", Element::Storm, Passive::Dawnwatch, 170, 45, 42, 44 },
    { SpeciesId::Harvestling, "harvestling", Element::Earth, Passive::FieldSalvage, 134, 28, 29, 20 },
    { SpeciesId::Reaperbot, "reaperbot", Element::Earth, Passive::HarvestProtocol, 168, 43, 39, 33 },
    { SpeciesId::Haywarden, "haywarden", Element::Nature, Passive::PeoplesBulwark, 184, 47, 49, 37 },
    { SpeciesId::Mirecrab, "mirecrab", Element::Water, Passive::MarshShell, 128, 24, 23, 24 },
    { SpeciesId::Thandolclaw, "thandolclaw", Element::Earth, Passive::ThandolStone, 162, 39, 33, 37 },
    { SpeciesId::Stormpincer, "stormpincer", Element::Storm, Passive::MenethilStorm, 178, 43, 43, 41 },
    { SpeciesId::Lioncub, "lioncub", Element::Earth, Passive::CityCourage, 128, 27, 27, 17 },
    { SpeciesId::Kingsmane, "kingsmane", Element::Earth, Passive::KingsGuard, 162, 42, 37, 30 },
    { SpeciesId::Magequarterlynx, "magequarterlynx", Element::Storm, Passive::MageQuarterSpark, 178, 46, 47, 34 },
    { SpeciesId::Forgegoat, "forgegoat", Element::Earth, Passive::Forgehide, 130, 28, 28, 18 },
    { SpeciesId::Anvilhorn, "anvilhorn", Element::Earth, Passive::AnvilCharge, 164, 43, 38, 31 },
    { SpeciesId::Deeprunram, "deeprunram", Element::Storm, Passive::DeeprunCurrent, 180, 47, 48, 35 },
    { SpeciesId::Sewerrat, "sewerrat", Element::Nature, Passive::Sewerwise, 120, 25, 23, 27 },
    { SpeciesId::Apothecaryfang, "apothecaryfang", Element::Nature, Passive::ApothecaryMix, 154, 40, 33, 40 },
    { SpeciesId::Royalplague, "royalplague", Element::Water, Passive::RoyalBlight, 170, 44, 43, 44 },
    { SpeciesId::Sunhawklet, "sunhawklet", Element::Fire, Passive::Sunfeather, 122, 29, 19, 29 },
    { SpeciesId::Sunhawk, "sunhawk", Element::Fire, Passive::PhoenixHunt, 156, 44, 29, 42 },
    { SpeciesId::Magisterwing, "magisterwing", Element::Storm, Passive::MagistersFlow, 172, 48, 39, 46 }
}};

// Capturable ownership keys are intentionally explicit. Evolution forms are
// stored separately in form_species and must never be selected as wild pals.
constexpr std::array<SpeciesId, 78> WILD_SPECIES = {{
    SpeciesId::Lavapup, SpeciesId::Brookfin, SpeciesId::Mossbite, SpeciesId::Pebblit, SpeciesId::Voltuff,
    SpeciesId::Ashkit, SpeciesId::Cinderimp, SpeciesId::Rimefin, SpeciesId::Bubbletoad, SpeciesId::Venomling,
    SpeciesId::Dreamoth, SpeciesId::Sandscarab, SpeciesId::Gearmite, SpeciesId::Manawyrm, SpeciesId::Cloudray,
    SpeciesId::Mooncub, SpeciesId::Cinderwhelp, SpeciesId::Plaguegrub, SpeciesId::Tidecrawler, SpeciesId::Netherkit,
    SpeciesId::Sporebud, SpeciesId::Felboarlet, SpeciesId::Frostbroodling, SpeciesId::Runecub, SpeciesId::Geistling,
    SpeciesId::Wispseed,
    SpeciesId::Runescale,
    SpeciesId::Crystalhorn,
    SpeciesId::Bloodspore,
    SpeciesId::Gloomcub,
    SpeciesId::Kodocalf,
    SpeciesId::Scorpidling,
    SpeciesId::Mirecroaker,
    SpeciesId::Taintseed,
    SpeciesId::Faedart,
    SpeciesId::Moonkinling,
    SpeciesId::Plainstrider,
    SpeciesId::Qirajilarva,
    SpeciesId::Wyvernpup,
    SpeciesId::Sandkit,
    SpeciesId::Owlet,
    SpeciesId::Zhevrafoal,
    SpeciesId::Windserpent,
    SpeciesId::Ravasaur,
    SpeciesId::Frostsabercub,
    SpeciesId::Templekit,
    SpeciesId::Redwolfpup,
    SpeciesId::Spiritcalf,
    SpeciesId::Elekkcalf,
    SpeciesId::Snowhare,
    SpeciesId::Highlandram,
    SpeciesId::Rockvulture,
    SpeciesId::Rifthound,
    SpeciesId::Flamebeetle,
    SpeciesId::Manorbat,
    SpeciesId::Snowcub,
    SpeciesId::Nightspider,
    SpeciesId::Plaguehound,
    SpeciesId::Fawn,
    SpeciesId::Lynxcub,
    SpeciesId::Ghostclaw,
    SpeciesId::Farmfox,
    SpeciesId::Sunmote,
    SpeciesId::Lochling,
    SpeciesId::Emberwhelp,
    SpeciesId::Slagling,
    SpeciesId::Moonbat,
    SpeciesId::Panthercub,
    SpeciesId::Bogling,
    SpeciesId::Gryphlet,
    SpeciesId::Graveworm,
    SpeciesId::Cauldronrat,
    SpeciesId::Harvestling,
    SpeciesId::Mirecrab,
    SpeciesId::Lioncub,
    SpeciesId::Forgegoat,
    SpeciesId::Sewerrat,
    SpeciesId::Sunhawklet
}};

struct ZoneWildSpecies
{
    uint32 ZoneId;
    SpeciesId Species;
};

enum class WildRarity : uint8
{
    Uncommon,
    Rare,
    Mythic
};

struct ZoneWildVariant
{
    uint32 ZoneId;
    SpeciesId Species;
    uint16 Weight;
    WildRarity Rarity;
};

constexpr uint16 ZONE_COMMON_WEIGHT = 1000;
constexpr uint16 ZONE_UNCOMMON_WEIGHT = 120;
constexpr uint16 ZONE_RARE_WEIGHT = 25;
constexpr uint16 ZONE_MYTHIC_WEIGHT = 2;

struct ZoneLevelRange
{
    uint32 ZoneId;
    uint8 MinLevel;
    uint8 MaxLevel;
};

// GetZoneId() returns the parent outdoor/capital zone even while the player is
// inside a named sub-zone. Every Kalimdor and Eastern Kingdoms battlefield in
// Backgrounds.lua has one dedicated family; other zones retain the fallback pool.
constexpr std::array<ZoneWildSpecies, 24> KALIMDOR_ZONE_WILDS = {{
    { 331, SpeciesId::Wispseed }, // Ashenvale
    { 16, SpeciesId::Runescale }, // Azshara
    { 3524, SpeciesId::Crystalhorn }, // Azuremyst Isle
    { 3525, SpeciesId::Bloodspore }, // Bloodmyst Isle
    { 148, SpeciesId::Gloomcub }, // Darkshore
    { 405, SpeciesId::Kodocalf }, // Desolace
    { 14, SpeciesId::Scorpidling }, // Durotar
    { 15, SpeciesId::Mirecroaker }, // Dustwallow Marsh
    { 361, SpeciesId::Taintseed }, // Felwood
    { 357, SpeciesId::Faedart }, // Feralas
    { 493, SpeciesId::Moonkinling }, // Moonglade
    { 215, SpeciesId::Plainstrider }, // Mulgore
    { 1377, SpeciesId::Qirajilarva }, // Silithus
    { 406, SpeciesId::Wyvernpup }, // Stonetalon Mountains
    { 440, SpeciesId::Sandkit }, // Tanaris
    { 141, SpeciesId::Owlet }, // Teldrassil
    { 17, SpeciesId::Zhevrafoal }, // The Barrens
    { 400, SpeciesId::Windserpent }, // Thousand Needles
    { 490, SpeciesId::Ravasaur }, // Un'Goro Crater
    { 618, SpeciesId::Frostsabercub }, // Winterspring
    { 1657, SpeciesId::Templekit }, // Darnassus
    { 1637, SpeciesId::Redwolfpup }, // Orgrimmar
    { 1638, SpeciesId::Spiritcalf }, // Thunder Bluff
    { 3557, SpeciesId::Elekkcalf } // The Exodar
}};

constexpr std::array<ZoneWildSpecies, 29> EASTERN_KINGDOMS_ZONE_WILDS = {{
    { 36, SpeciesId::Snowhare }, // Alterac Mountains
    { 45, SpeciesId::Highlandram }, // Arathi Highlands
    { 3, SpeciesId::Rockvulture }, // Badlands
    { 4, SpeciesId::Rifthound }, // Blasted Lands
    { 46, SpeciesId::Flamebeetle }, // Burning Steppes
    { 41, SpeciesId::Manorbat }, // Deadwind Pass
    { 1, SpeciesId::Snowcub }, // Dun Morogh
    { 10, SpeciesId::Nightspider }, // Duskwood
    { 139, SpeciesId::Plaguehound }, // Eastern Plaguelands
    { 12, SpeciesId::Fawn }, // Elwynn Forest
    { 3430, SpeciesId::Lynxcub }, // Eversong Woods
    { 3433, SpeciesId::Ghostclaw }, // Ghostlands
    { 267, SpeciesId::Farmfox }, // Hillsbrad Foothills
    { 4080, SpeciesId::Sunmote }, // Isle of Quel'Danas
    { 38, SpeciesId::Lochling }, // Loch Modan
    { 44, SpeciesId::Emberwhelp }, // Redridge Mountains
    { 51, SpeciesId::Slagling }, // Searing Gorge
    { 130, SpeciesId::Moonbat }, // Silverpine Forest
    { 33, SpeciesId::Panthercub }, // Stranglethorn Vale
    { 8, SpeciesId::Bogling }, // Swamp of Sorrows
    { 47, SpeciesId::Gryphlet }, // The Hinterlands
    { 85, SpeciesId::Graveworm }, // Tirisfal Glades
    { 28, SpeciesId::Cauldronrat }, // Western Plaguelands
    { 40, SpeciesId::Harvestling }, // Westfall
    { 11, SpeciesId::Mirecrab }, // Wetlands
    { 1519, SpeciesId::Lioncub }, // Stormwind City
    { 1537, SpeciesId::Forgegoat }, // Ironforge
    { 1497, SpeciesId::Sewerrat }, // Undercity
    { 3487, SpeciesId::Sunhawklet }, // Silvermoon City
}};

// Outland and Northrend previously used the global fallback pool. Giving every
// supported battlefield a common anchor prevents a rare family from becoming
// common merely because it is the only explicit candidate in that zone.
constexpr std::array<ZoneWildSpecies, 8> OUTLAND_ZONE_WILDS = {{
    { 3483, SpeciesId::Rifthound }, // Hellfire Peninsula
    { 3521, SpeciesId::Mirecroaker }, // Zangarmarsh
    { 3519, SpeciesId::Gryphlet }, // Terokkar Forest
    { 3518, SpeciesId::Plainstrider }, // Nagrand
    { 3522, SpeciesId::Wyvernpup }, // Blade's Edge Mountains
    { 3523, SpeciesId::Runescale }, // Netherstorm
    { 3520, SpeciesId::Ghostclaw }, // Shadowmoon Valley
    { 3703, SpeciesId::Sunmote } // Shattrath City
}};

constexpr std::array<ZoneWildSpecies, 13> NORTHREND_ZONE_WILDS = {{
    { 3537, SpeciesId::Snowhare }, // Borean Tundra
    { 2817, SpeciesId::Faedart }, // Crystalsong Forest
    { 65, SpeciesId::Emberwhelp }, // Dragonblight
    { 394, SpeciesId::Snowcub }, // Grizzly Hills
    { 495, SpeciesId::Highlandram }, // Howling Fjord
    { 210, SpeciesId::Graveworm }, // Icecrown
    { 3711, SpeciesId::Ravasaur }, // Sholazar Basin
    { 67, SpeciesId::Frostsabercub }, // The Storm Peaks
    { 3979, SpeciesId::Lochling }, // The Frozen Sea
    { 4197, SpeciesId::Slagling }, // Wintergrasp
    { 66, SpeciesId::Plaguehound }, // Zul'Drak
    { 4742, SpeciesId::Frostsabercub }, // Hrothgar's Landing
    { 4395, SpeciesId::Sunmote } // Dalaran
}};

// Every base family that is not a zone's common identity is assigned here.
// The weights are deliberately steep: in a zone containing all three extra
// tiers, uncommon is roughly 10%, rare roughly 2%, and mythic below 0.2%.
// Evolution forms remain excluded from WILD_SPECIES and cannot be rolled.
constexpr std::array<ZoneWildVariant, 48> ZONE_WILD_VARIANTS = {{
    // Accessible starter families (uncommon)
    { 46, SpeciesId::Lavapup, ZONE_UNCOMMON_WEIGHT, WildRarity::Uncommon },
    { 51, SpeciesId::Lavapup, ZONE_UNCOMMON_WEIGHT, WildRarity::Uncommon },
    { 3483, SpeciesId::Lavapup, ZONE_UNCOMMON_WEIGHT, WildRarity::Uncommon },
    { 11, SpeciesId::Brookfin, ZONE_UNCOMMON_WEIGHT, WildRarity::Uncommon },
    { 3521, SpeciesId::Brookfin, ZONE_UNCOMMON_WEIGHT, WildRarity::Uncommon },
    { 3537, SpeciesId::Brookfin, ZONE_UNCOMMON_WEIGHT, WildRarity::Uncommon },
    { 331, SpeciesId::Mossbite, ZONE_UNCOMMON_WEIGHT, WildRarity::Uncommon },
    { 357, SpeciesId::Mossbite, ZONE_UNCOMMON_WEIGHT, WildRarity::Uncommon },
    { 394, SpeciesId::Mossbite, ZONE_UNCOMMON_WEIGHT, WildRarity::Uncommon },
    { 3, SpeciesId::Pebblit, ZONE_UNCOMMON_WEIGHT, WildRarity::Uncommon },
    { 38, SpeciesId::Pebblit, ZONE_UNCOMMON_WEIGHT, WildRarity::Uncommon },
    { 67, SpeciesId::Pebblit, ZONE_UNCOMMON_WEIGHT, WildRarity::Uncommon },
    { 400, SpeciesId::Voltuff, ZONE_UNCOMMON_WEIGHT, WildRarity::Uncommon },
    { 3523, SpeciesId::Voltuff, ZONE_UNCOMMON_WEIGHT, WildRarity::Uncommon },
    { 67, SpeciesId::Voltuff, ZONE_UNCOMMON_WEIGHT, WildRarity::Uncommon },

    // Specialist families (rare)
    { 3430, SpeciesId::Ashkit, ZONE_RARE_WEIGHT, WildRarity::Rare },
    { 3433, SpeciesId::Ashkit, ZONE_RARE_WEIGHT, WildRarity::Rare },
    { 14, SpeciesId::Cinderimp, ZONE_RARE_WEIGHT, WildRarity::Rare },
    { 3483, SpeciesId::Cinderimp, ZONE_RARE_WEIGHT, WildRarity::Rare },
    { 618, SpeciesId::Rimefin, ZONE_RARE_WEIGHT, WildRarity::Rare },
    { 3537, SpeciesId::Rimefin, ZONE_RARE_WEIGHT, WildRarity::Rare },
    { 8, SpeciesId::Bubbletoad, ZONE_RARE_WEIGHT, WildRarity::Rare },
    { 3521, SpeciesId::Bubbletoad, ZONE_RARE_WEIGHT, WildRarity::Rare },
    { 490, SpeciesId::Venomling, ZONE_RARE_WEIGHT, WildRarity::Rare },
    { 1377, SpeciesId::Venomling, ZONE_RARE_WEIGHT, WildRarity::Rare },
    { 493, SpeciesId::Dreamoth, ZONE_RARE_WEIGHT, WildRarity::Rare },
    { 141, SpeciesId::Dreamoth, ZONE_RARE_WEIGHT, WildRarity::Rare },
    { 440, SpeciesId::Sandscarab, ZONE_RARE_WEIGHT, WildRarity::Rare },
    { 1377, SpeciesId::Sandscarab, ZONE_RARE_WEIGHT, WildRarity::Rare },
    { 1537, SpeciesId::Gearmite, ZONE_RARE_WEIGHT, WildRarity::Rare },
    { 3523, SpeciesId::Gearmite, ZONE_RARE_WEIGHT, WildRarity::Rare },
    { 3430, SpeciesId::Manawyrm, ZONE_RARE_WEIGHT, WildRarity::Rare },
    { 3523, SpeciesId::Manawyrm, ZONE_RARE_WEIGHT, WildRarity::Rare },
    { 3518, SpeciesId::Cloudray, ZONE_RARE_WEIGHT, WildRarity::Rare },
    { 3522, SpeciesId::Cloudray, ZONE_RARE_WEIGHT, WildRarity::Rare },

    // Apex wild finds (mythic)
    { 493, SpeciesId::Mooncub, ZONE_MYTHIC_WEIGHT, WildRarity::Mythic },
    { 1657, SpeciesId::Mooncub, ZONE_MYTHIC_WEIGHT, WildRarity::Mythic },
    { 46, SpeciesId::Cinderwhelp, ZONE_MYTHIC_WEIGHT, WildRarity::Mythic },
    { 51, SpeciesId::Cinderwhelp, ZONE_MYTHIC_WEIGHT, WildRarity::Mythic },
    { 139, SpeciesId::Plaguegrub, ZONE_MYTHIC_WEIGHT, WildRarity::Mythic },
    { 28, SpeciesId::Plaguegrub, ZONE_MYTHIC_WEIGHT, WildRarity::Mythic },
    { 3979, SpeciesId::Tidecrawler, ZONE_MYTHIC_WEIGHT, WildRarity::Mythic },
    { 3523, SpeciesId::Netherkit, ZONE_MYTHIC_WEIGHT, WildRarity::Mythic },
    { 3521, SpeciesId::Sporebud, ZONE_MYTHIC_WEIGHT, WildRarity::Mythic },
    { 3483, SpeciesId::Felboarlet, ZONE_MYTHIC_WEIGHT, WildRarity::Mythic },
    { 65, SpeciesId::Frostbroodling, ZONE_MYTHIC_WEIGHT, WildRarity::Mythic },
    { 2817, SpeciesId::Runecub, ZONE_MYTHIC_WEIGHT, WildRarity::Mythic },
    { 210, SpeciesId::Geistling, ZONE_MYTHIC_WEIGHT, WildRarity::Mythic }
}};

// Player-facing 3.3.5 questing bands. Mapped wild encounters roll directly
// inside these bounds rather than following the active Pal's level. Capitals
// use their adjacent starter/expansion band; unusual endgame travel zones use
// the full player band in which they are normally reached.
constexpr std::array<ZoneLevelRange, 74> ZONE_LEVEL_RANGES = {{
    // Eastern Kingdoms
    { 36, 30, 40 }, // Alterac Mountains
    { 45, 30, 40 }, // Arathi Highlands
    { 3, 35, 45 }, // Badlands
    { 4, 45, 55 }, // Blasted Lands
    { 46, 50, 58 }, // Burning Steppes
    { 41, 50, 60 }, // Deadwind Pass
    { 1, 1, 10 }, // Dun Morogh
    { 10, 20, 30 }, // Duskwood
    { 139, 53, 60 }, // Eastern Plaguelands
    { 12, 1, 10 }, // Elwynn Forest
    { 3430, 1, 10 }, // Eversong Woods
    { 3433, 10, 20 }, // Ghostlands
    { 267, 20, 30 }, // Hillsbrad Foothills
    { 4080, 70, 70 }, // Isle of Quel'Danas
    { 38, 10, 20 }, // Loch Modan
    { 44, 15, 25 }, // Redridge Mountains
    { 51, 43, 50 }, // Searing Gorge
    { 130, 10, 20 }, // Silverpine Forest
    { 33, 30, 45 }, // Stranglethorn Vale
    { 8, 35, 45 }, // Swamp of Sorrows
    { 47, 40, 50 }, // The Hinterlands
    { 85, 1, 10 }, // Tirisfal Glades
    { 28, 51, 58 }, // Western Plaguelands
    { 40, 10, 20 }, // Westfall
    { 11, 20, 30 }, // Wetlands
    { 1519, 1, 10 }, // Stormwind City
    { 1537, 1, 10 }, // Ironforge
    { 1497, 1, 10 }, // Undercity
    { 3487, 1, 10 }, // Silvermoon City

    // Kalimdor
    { 331, 18, 30 }, // Ashenvale
    { 16, 45, 55 }, // Azshara
    { 3524, 1, 10 }, // Azuremyst Isle
    { 3525, 10, 20 }, // Bloodmyst Isle
    { 148, 10, 20 }, // Darkshore
    { 405, 30, 40 }, // Desolace
    { 14, 1, 10 }, // Durotar
    { 15, 35, 45 }, // Dustwallow Marsh
    { 361, 48, 55 }, // Felwood
    { 357, 40, 50 }, // Feralas
    { 493, 46, 60 }, // Moonglade
    { 215, 1, 10 }, // Mulgore
    { 1377, 55, 60 }, // Silithus
    { 406, 15, 27 }, // Stonetalon Mountains
    { 440, 40, 50 }, // Tanaris
    { 141, 1, 10 }, // Teldrassil
    { 17, 10, 25 }, // The Barrens
    { 400, 25, 35 }, // Thousand Needles
    { 490, 48, 55 }, // Un'Goro Crater
    { 618, 55, 60 }, // Winterspring
    { 1657, 1, 10 }, // Darnassus
    { 1637, 1, 10 }, // Orgrimmar
    { 1638, 1, 10 }, // Thunder Bluff
    { 3557, 1, 10 }, // The Exodar

    // Outland
    { 3483, 58, 63 }, // Hellfire Peninsula
    { 3521, 60, 64 }, // Zangarmarsh
    { 3519, 62, 65 }, // Terokkar Forest
    { 3518, 64, 67 }, // Nagrand
    { 3522, 65, 68 }, // Blade's Edge Mountains
    { 3523, 67, 70 }, // Netherstorm
    { 3520, 67, 70 }, // Shadowmoon Valley
    { 3703, 58, 70 }, // Shattrath City

    // Northrend
    { 3537, 68, 72 }, // Borean Tundra
    { 2817, 77, 80 }, // Crystalsong Forest
    { 65, 71, 74 }, // Dragonblight
    { 394, 73, 75 }, // Grizzly Hills
    { 495, 68, 72 }, // Howling Fjord
    { 210, 77, 80 }, // Icecrown
    { 3711, 76, 78 }, // Sholazar Basin
    { 67, 77, 80 }, // The Storm Peaks
    { 3979, 68, 80 }, // The Frozen Sea
    { 4197, 77, 80 }, // Wintergrasp
    { 66, 74, 77 }, // Zul'Drak
    { 4742, 80, 80 }, // Hrothgar's Landing
    { 4395, 74, 80 }, // Dalaran
}};

#define PP_LEARNSET(species, a, b, c, d, e, f, g, h) \
    LearnsetEntry{ species, 1, a }, LearnsetEntry{ species, 1, b }, \
    LearnsetEntry{ species, 6, c }, LearnsetEntry{ species, 12, d }, \
    LearnsetEntry{ species, 22, e }, LearnsetEntry{ species, 34, f }, \
    LearnsetEntry{ species, 50, g }, LearnsetEntry{ species, 68, h }

constexpr std::array<LearnsetEntry, 1792> LEARNSETS = {{
    PP_LEARNSET(SpeciesId::Lavapup,    1, 11, 15, 16,  2, 12, 14, 20),
    PP_LEARNSET(SpeciesId::Brookfin,   3,  4, 11, 21, 13, 27, 26, 24),
    PP_LEARNSET(SpeciesId::Mossbite,   5,  7, 29,  6, 13, 30, 31, 32),
    PP_LEARNSET(SpeciesId::Pebblit,    7,  8, 11, 37, 12, 39, 38, 40),
    PP_LEARNSET(SpeciesId::Voltuff,    9, 12, 49, 10, 50, 46, 51, 52),
    PP_LEARNSET(SpeciesId::Ashkit,     1, 12, 15, 16,  2, 11, 14, 17),
    PP_LEARNSET(SpeciesId::Cinderimp,  1, 14, 11, 18, 19,  2, 12, 20),
    PP_LEARNSET(SpeciesId::Rimefin,    3,  4, 11, 21, 22, 13, 23, 24),
    PP_LEARNSET(SpeciesId::Bubbletoad, 3, 11, 13, 25, 26,  4, 27, 28),
    PP_LEARNSET(SpeciesId::Venomling,  5,  7, 29, 30,  6, 11, 31, 32),
    PP_LEARNSET(SpeciesId::Dreamoth,   5,  6, 33, 34, 13, 11, 35, 36),
    PP_LEARNSET(SpeciesId::Sandscarab, 7,  8, 11, 37, 38, 12, 39, 40),
    PP_LEARNSET(SpeciesId::Gearmite,   7,  9, 11, 41, 42,  8, 43, 44),
    PP_LEARNSET(SpeciesId::Manawyrm,   9, 10, 12, 45, 46, 11, 47, 48),
    PP_LEARNSET(SpeciesId::Cloudray,   9, 12, 49, 50, 10,  4, 51, 52),
    PP_LEARNSET(SpeciesId::Pyrelion,    1, 12, 15, 16,  2, 53, 14, 17),
    PP_LEARNSET(SpeciesId::Infernodrake,1, 14, 18, 19,  2, 54, 12, 20),
    PP_LEARNSET(SpeciesId::Glacifin,    3,  4, 21, 22, 13, 55, 23, 24),
    PP_LEARNSET(SpeciesId::Delugetoad,  3, 11, 13, 25, 26, 56, 27, 28),
    PP_LEARNSET(SpeciesId::Thornmantis, 5,  7, 29, 30,  6, 57, 31, 32),
    PP_LEARNSET(SpeciesId::Lunamora,    5,  6, 33, 34, 13, 58, 35, 36),
    PP_LEARNSET(SpeciesId::Scarabastion,7,  8, 11, 37, 38, 59, 39, 40),
    PP_LEARNSET(SpeciesId::Chronoclaw,  7,  9, 41, 42, 43, 60,  8, 44),
    PP_LEARNSET(SpeciesId::Prismwyrm,   9, 10, 45, 46, 47, 61, 48, 12),
    PP_LEARNSET(SpeciesId::Tempestray,  9, 12, 49, 50, 10, 62, 51, 52),
    PP_LEARNSET(SpeciesId::Magmahound,  1, 11, 15, 18,  2, 63, 14, 20),
    PP_LEARNSET(SpeciesId::Emberfang,   1, 12, 15, 16,  2, 64, 14, 20),
    PP_LEARNSET(SpeciesId::Torrentail,  3,  4, 21, 26, 13, 65, 24, 28),
    PP_LEARNSET(SpeciesId::Reefwarden,  3, 11, 13, 27, 26, 66, 24, 28),
    PP_LEARNSET(SpeciesId::Briarhowl,   5,  7, 29,  6, 13, 67, 31, 32),
    PP_LEARNSET(SpeciesId::Groveguard,  5, 11, 13, 30,  6, 68, 31, 32),
    PP_LEARNSET(SpeciesId::Monolithon,  7,  8, 11, 37, 39, 69, 38, 40),
    PP_LEARNSET(SpeciesId::Cragcharger, 7,  8, 12, 37, 38, 70, 39, 40),
    PP_LEARNSET(SpeciesId::Thundermaw,  9, 12, 49, 10, 50, 71, 51, 52),
    PP_LEARNSET(SpeciesId::Stormseer,   9, 10, 45, 46, 47, 72, 48, 50),
    PP_LEARNSET(SpeciesId::Mooncub,      5, 12, 50, 35, 13, 73, 33, 36),
    PP_LEARNSET(SpeciesId::Cinderwhelp,  1,  2, 15, 18, 16, 74, 20, 17),
    PP_LEARNSET(SpeciesId::Plaguegrub,   5, 29,  6, 37, 30, 75, 31, 32),
    PP_LEARNSET(SpeciesId::Tidecrawler,  3,  4, 11, 27, 26, 76, 28, 24),
    PP_LEARNSET(SpeciesId::Netherkit,    9, 45, 46, 50, 47, 77, 48, 52),
    PP_LEARNSET(SpeciesId::Sporebud,     5,  6, 13, 30, 33, 78, 35, 36),
    PP_LEARNSET(SpeciesId::Felboarlet,   1,  7, 16, 18,  2, 79, 20, 40),
    PP_LEARNSET(SpeciesId::Frostbroodling,3,21, 11, 23, 22, 80, 24, 55),
    PP_LEARNSET(SpeciesId::Runecub,      7, 11, 37, 39, 38, 81, 40, 60),
    PP_LEARNSET(SpeciesId::Geistling,   21, 15, 33, 34, 24, 82, 36, 32),
    PP_LEARNSET(SpeciesId::Starclaw,     9, 12, 50, 73, 49, 83, 51, 52),
    PP_LEARNSET(SpeciesId::Duskmane,     5, 12, 15, 73, 33, 84, 35, 36),
    PP_LEARNSET(SpeciesId::Obsidrake,    7, 11, 18, 74, 39, 85, 69, 40),
    PP_LEARNSET(SpeciesId::Flamewing,    1, 12, 16, 74,  2, 86, 20, 54),
    PP_LEARNSET(SpeciesId::Blightmoth,   5, 29, 33, 75, 31, 87, 35, 32),
    PP_LEARNSET(SpeciesId::Carrionguard, 5, 11, 30, 75, 13, 88, 32, 68),
    PP_LEARNSET(SpeciesId::Deepclaw,     3, 11, 27, 76, 38, 89, 28, 24),
    PP_LEARNSET(SpeciesId::Stormshell,   9, 11, 49, 76, 50, 90, 52, 28),
    PP_LEARNSET(SpeciesId::Netherlynx,   9, 45, 50, 77, 47, 91, 51, 62),
    PP_LEARNSET(SpeciesId::Voidmaw,      9, 45, 46, 77, 48, 92, 61, 72),
    PP_LEARNSET(SpeciesId::Fungalord,    5, 13, 30, 78, 31, 93, 32, 68),
    PP_LEARNSET(SpeciesId::Glowcap,      5,  6, 33, 78, 35, 94, 36, 58),
    PP_LEARNSET(SpeciesId::Felravager,   1, 12, 16, 79,  2, 95, 20, 64),
    PP_LEARNSET(SpeciesId::Ironhide,     7, 11, 18, 79, 39, 96, 40, 63),
    PP_LEARNSET(SpeciesId::Rimewing,     3, 21, 22, 80, 23, 97, 55, 24),
    PP_LEARNSET(SpeciesId::Glaciguard,   3, 11, 27, 80, 13, 98, 56, 55),
    PP_LEARNSET(SpeciesId::Runebear,     7, 11, 39, 81, 38, 99, 69, 40),
    PP_LEARNSET(SpeciesId::Stormursine,  9, 12, 49, 81, 46,100, 71, 72),
    PP_LEARNSET(SpeciesId::Soulreaper,   5, 29, 34, 82, 32,101, 58, 36),
    PP_LEARNSET(SpeciesId::Gravewarden,  7, 11, 30, 82, 39,102, 60, 68),
    PP_LEARNSET(SpeciesId::Wispseed,   5, 29,  6, 13, 30,103, 31, 32),
    PP_LEARNSET(SpeciesId::Starbough,   9, 49, 10, 45, 46,104, 50, 52),
    PP_LEARNSET(SpeciesId::Sentinelroot,   5, 29,  6, 13, 30,105, 31, 32),
    PP_LEARNSET(SpeciesId::Runescale,   9, 49, 10, 45, 46,106, 50, 52),
    PP_LEARNSET(SpeciesId::Tiderune,   3,  4, 21, 13, 27,107, 28, 24),
    PP_LEARNSET(SpeciesId::Tempestcoil,   9, 49, 10, 45, 46,108, 50, 52),
    PP_LEARNSET(SpeciesId::Crystalhorn,   7,  8, 11, 37, 39,109, 38, 40),
    PP_LEARNSET(SpeciesId::Lightstride,   5, 29,  6, 13, 30,110, 31, 32),
    PP_LEARNSET(SpeciesId::Gemcrown,   7,  8, 11, 37, 39,111, 38, 40),
    PP_LEARNSET(SpeciesId::Bloodspore,   5, 29,  6, 13, 30,112, 31, 32),
    PP_LEARNSET(SpeciesId::Corruptbloom,   5, 29,  6, 13, 30,113, 31, 32),
    PP_LEARNSET(SpeciesId::Ravagecap,   1,  2, 15, 16, 18,114, 14, 20),
    PP_LEARNSET(SpeciesId::Gloomcub,   5, 29,  6, 13, 30,115, 31, 32),
    PP_LEARNSET(SpeciesId::Shadowstalker,   5, 29,  6, 13, 30,116, 31, 32),
    PP_LEARNSET(SpeciesId::Moontide,   3,  4, 21, 13, 27,117, 28, 24),
    PP_LEARNSET(SpeciesId::Kodocalf,   7,  8, 11, 37, 39,118, 38, 40),
    PP_LEARNSET(SpeciesId::Rumbleback,   7,  8, 11, 37, 39,119, 38, 40),
    PP_LEARNSET(SpeciesId::Spiritback,   5, 29,  6, 13, 30,120, 31, 32),
    PP_LEARNSET(SpeciesId::Scorpidling,   7,  8, 11, 37, 39,121, 38, 40),
    PP_LEARNSET(SpeciesId::Razorclaw,   7,  8, 11, 37, 39,122, 38, 40),
    PP_LEARNSET(SpeciesId::Venomplate,   5, 29,  6, 13, 30,123, 31, 32),
    PP_LEARNSET(SpeciesId::Mirecroaker,   3,  4, 21, 13, 27,124, 28, 24),
    PP_LEARNSET(SpeciesId::Dreadcroak,   3,  4, 21, 13, 27,125, 28, 24),
    PP_LEARNSET(SpeciesId::Marshwarden,   5, 29,  6, 13, 30,126, 31, 32),
    PP_LEARNSET(SpeciesId::Taintseed,   5, 29,  6, 13, 30,127, 31, 32),
    PP_LEARNSET(SpeciesId::Felbloom,   1,  2, 15, 16, 18,128, 14, 20),
    PP_LEARNSET(SpeciesId::Cleansprout,   5, 29,  6, 13, 30,129, 31, 32),
    PP_LEARNSET(SpeciesId::Faedart,   9, 49, 10, 45, 46,130, 50, 52),
    PP_LEARNSET(SpeciesId::Dreamwing,   5, 29,  6, 13, 30,131, 31, 32),
    PP_LEARNSET(SpeciesId::Prismtail,   9, 49, 10, 45, 46,132, 50, 52),
    PP_LEARNSET(SpeciesId::Moonkinling,   5, 29,  6, 13, 30,133, 31, 32),
    PP_LEARNSET(SpeciesId::Lunaguard,   7,  8, 11, 37, 39,134, 38, 40),
    PP_LEARNSET(SpeciesId::Starseer,   9, 49, 10, 45, 46,135, 50, 52),
    PP_LEARNSET(SpeciesId::Plainstrider,   5, 29,  6, 13, 30,136, 31, 32),
    PP_LEARNSET(SpeciesId::Sunrunner,   1,  2, 15, 16, 18,137, 14, 20),
    PP_LEARNSET(SpeciesId::Thunderplume,   9, 49, 10, 45, 46,138, 50, 52),
    PP_LEARNSET(SpeciesId::Qirajilarva,   7,  8, 11, 37, 39,139, 38, 40),
    PP_LEARNSET(SpeciesId::Hivereaver,   5, 29,  6, 13, 30,140, 31, 32),
    PP_LEARNSET(SpeciesId::Obsidrone,   7,  8, 11, 37, 39,141, 38, 40),
    PP_LEARNSET(SpeciesId::Wyvernpup,   9, 49, 10, 45, 46,142, 50, 52),
    PP_LEARNSET(SpeciesId::Cragwing,   7,  8, 11, 37, 39,143, 38, 40),
    PP_LEARNSET(SpeciesId::Stormtalon,   9, 49, 10, 45, 46,144, 50, 52),
    PP_LEARNSET(SpeciesId::Sandkit,   7,  8, 11, 37, 39,145, 38, 40),
    PP_LEARNSET(SpeciesId::Miragefang,   9, 49, 10, 45, 46,146, 50, 52),
    PP_LEARNSET(SpeciesId::Dunestalker,   7,  8, 11, 37, 39,147, 38, 40),
    PP_LEARNSET(SpeciesId::Owlet,   5, 29,  6, 13, 30,148, 31, 32),
    PP_LEARNSET(SpeciesId::Sentinelowl,   5, 29,  6, 13, 30,149, 31, 32),
    PP_LEARNSET(SpeciesId::Dreamfeather,   9, 49, 10, 45, 46,150, 50, 52),
    PP_LEARNSET(SpeciesId::Zhevrafoal,   9, 49, 10, 45, 46,151, 50, 52),
    PP_LEARNSET(SpeciesId::Thunderhoof,   9, 49, 10, 45, 46,152, 50, 52),
    PP_LEARNSET(SpeciesId::Duststripe,   7,  8, 11, 37, 39,153, 38, 40),
    PP_LEARNSET(SpeciesId::Windserpent,   9, 49, 10, 45, 46,154, 50, 52),
    PP_LEARNSET(SpeciesId::Cloudcoil,   9, 49, 10, 45, 46,155, 50, 52),
    PP_LEARNSET(SpeciesId::Skyfang,   5, 29,  6, 13, 30,156, 31, 32),
    PP_LEARNSET(SpeciesId::Ravasaur,   5, 29,  6, 13, 30,157, 31, 32),
    PP_LEARNSET(SpeciesId::Venomjaw,   5, 29,  6, 13, 30,158, 31, 32),
    PP_LEARNSET(SpeciesId::Primeclaw,   7,  8, 11, 37, 39,159, 38, 40),
    PP_LEARNSET(SpeciesId::Frostsabercub,   3,  4, 21, 13, 27,160, 28, 24),
    PP_LEARNSET(SpeciesId::Shiverfang,   3,  4, 21, 13, 27,161, 28, 24),
    PP_LEARNSET(SpeciesId::Auroraprowler,   9, 49, 10, 45, 46,162, 50, 52),
    PP_LEARNSET(SpeciesId::Templekit,   5, 29,  6, 13, 30,163, 31, 32),
    PP_LEARNSET(SpeciesId::Sentinelprowler,   5, 29,  6, 13, 30,164, 31, 32),
    PP_LEARNSET(SpeciesId::Moonwarden,   9, 49, 10, 45, 46,165, 50, 52),
    PP_LEARNSET(SpeciesId::Redwolfpup,   1,  2, 15, 16, 18,166, 14, 20),
    PP_LEARNSET(SpeciesId::Warsongworg,   1,  2, 15, 16, 18,167, 14, 20),
    PP_LEARNSET(SpeciesId::Doomhowler,   7,  8, 11, 37, 39,168, 38, 40),
    PP_LEARNSET(SpeciesId::Spiritcalf,   7,  8, 11, 37, 39,169, 38, 40),
    PP_LEARNSET(SpeciesId::Totemhoof,   7,  8, 11, 37, 39,170, 38, 40),
    PP_LEARNSET(SpeciesId::Windwalker,   9, 49, 10, 45, 46,171, 50, 52),
    PP_LEARNSET(SpeciesId::Elekkcalf,   9, 49, 10, 45, 46,172, 50, 52),
    PP_LEARNSET(SpeciesId::Vindicatorelekk,   7,  8, 11, 37, 39,173, 38, 40),
    PP_LEARNSET(SpeciesId::Naaruelekk,   9, 49, 10, 45, 46,174, 50, 52),
    PP_LEARNSET(SpeciesId::Snowhare,   3,   4,  21,  13,  27, 175,  28,  24),
    PP_LEARNSET(SpeciesId::Frostjack,   3,   4,  21,  13,  27, 176,  28,  24),
    PP_LEARNSET(SpeciesId::Cragrunner,   7,   8,  11,  37,  39, 177,  38,  40),
    PP_LEARNSET(SpeciesId::Highlandram,   7,   8,  11,  37,  39, 178,  38,  40),
    PP_LEARNSET(SpeciesId::Warhorn,   7,   8,  11,  37,  39, 179,  38,  40),
    PP_LEARNSET(SpeciesId::Stormcharger,   9,  49,  10,  45,  46, 180,  50,  52),
    PP_LEARNSET(SpeciesId::Rockvulture,   7,   8,  11,  37,  39, 181,  38,  40),
    PP_LEARNSET(SpeciesId::Dustreaver,   7,   8,  11,  37,  39, 182,  38,  40),
    PP_LEARNSET(SpeciesId::Bonescreecher,   5,  29,   6,  13,  30, 183,  31,  32),
    PP_LEARNSET(SpeciesId::Rifthound,   9,  49,  10,  45,  46, 184,  50,  52),
    PP_LEARNSET(SpeciesId::Doomfang,   1,   2,  15,  16,  18, 185,  14,  20),
    PP_LEARNSET(SpeciesId::Riftstalker,   9,  49,  10,  45,  46, 186,  50,  52),
    PP_LEARNSET(SpeciesId::Flamebeetle,   1,   2,  15,  16,  18, 187,  14,  20),
    PP_LEARNSET(SpeciesId::Cinderplate,   7,   8,  11,  37,  39, 188,  38,  40),
    PP_LEARNSET(SpeciesId::Magmawing,   1,   2,  15,  16,  18, 189,  14,  20),
    PP_LEARNSET(SpeciesId::Manorbat,   5,  29,   6,  13,  30, 190,  31,  32),
    PP_LEARNSET(SpeciesId::Cryptwing,   5,  29,   6,  13,  30, 191,  31,  32),
    PP_LEARNSET(SpeciesId::Leyvamp,   9,  49,  10,  45,  46, 192,  50,  52),
    PP_LEARNSET(SpeciesId::Snowcub,   3,   4,  21,  13,  27, 193,  28,  24),
    PP_LEARNSET(SpeciesId::Iceclaw,   3,   4,  21,  13,  27, 194,  28,  24),
    PP_LEARNSET(SpeciesId::Brewmaul,   7,   8,  11,  37,  39, 195,  38,  40),
    PP_LEARNSET(SpeciesId::Nightspider,   5,  29,   6,  13,  30, 196,  31,  32),
    PP_LEARNSET(SpeciesId::Widowshade,   5,  29,   6,  13,  30, 197,  31,  32),
    PP_LEARNSET(SpeciesId::Graveweb,   7,   8,  11,  37,  39, 198,  38,  40),
    PP_LEARNSET(SpeciesId::Plaguehound,   5,  29,   6,  13,  30, 199,  31,  32),
    PP_LEARNSET(SpeciesId::Rotfang,   5,  29,   6,  13,  30, 200,  31,  32),
    PP_LEARNSET(SpeciesId::Argentmastiff,   9,  49,  10,  45,  46, 201,  50,  52),
    PP_LEARNSET(SpeciesId::Fawn,   5,  29,   6,  13,  30, 202,  31,  32),
    PP_LEARNSET(SpeciesId::Oakheart,   5,  29,   6,  13,  30, 203,  31,  32),
    PP_LEARNSET(SpeciesId::Lionguard,   7,   8,  11,  37,  39, 204,  38,  40),
    PP_LEARNSET(SpeciesId::Lynxcub,   1,   2,  15,  16,  18, 205,  14,  20),
    PP_LEARNSET(SpeciesId::Sunprowler,   1,   2,  15,  16,  18, 206,  14,  20),
    PP_LEARNSET(SpeciesId::Arcanelinx,   9,  49,  10,  45,  46, 207,  50,  52),
    PP_LEARNSET(SpeciesId::Ghostclaw,   3,   4,  21,  13,  27, 208,  28,  24),
    PP_LEARNSET(SpeciesId::Bansheefang,   5,  29,   6,  13,  30, 209,  31,  32),
    PP_LEARNSET(SpeciesId::Tranquilspirit,   9,  49,  10,  45,  46, 210,  50,  52),
    PP_LEARNSET(SpeciesId::Farmfox,   5,  29,   6,  13,  30, 211,  31,  32),
    PP_LEARNSET(SpeciesId::Harvesttail,   5,  29,   6,  13,  30, 212,  31,  32),
    PP_LEARNSET(SpeciesId::Stormpelt,   9,  49,  10,  45,  46, 213,  50,  52),
    PP_LEARNSET(SpeciesId::Sunmote,   9,  49,  10,  45,  46, 214,  50,  52),
    PP_LEARNSET(SpeciesId::Dawnspark,   1,   2,  15,  16,  18, 215,  14,  20),
    PP_LEARNSET(SpeciesId::Sunwellseraph,   9,  49,  10,  45,  46, 216,  50,  52),
    PP_LEARNSET(SpeciesId::Lochling,   3,   4,  21,  13,  27, 217,  28,  24),
    PP_LEARNSET(SpeciesId::Lochjaw,   3,   4,  21,  13,  27, 218,  28,  24),
    PP_LEARNSET(SpeciesId::Damwarden,   7,   8,  11,  37,  39, 219,  38,  40),
    PP_LEARNSET(SpeciesId::Emberwhelp,   1,   2,  15,  16,  18, 220,  14,  20),
    PP_LEARNSET(SpeciesId::Embercrest,   1,   2,  15,  16,  18, 221,  14,  20),
    PP_LEARNSET(SpeciesId::Canyonwing,   9,  49,  10,  45,  46, 222,  50,  52),
    PP_LEARNSET(SpeciesId::Slagling,   1,   2,  15,  16,  18, 223,  14,  20),
    PP_LEARNSET(SpeciesId::Furnacecore,   7,   8,  11,  37,  39, 224,  38,  40),
    PP_LEARNSET(SpeciesId::Darkironbeast,   1,   2,  15,  16,  18, 225,  14,  20),
    PP_LEARNSET(SpeciesId::Moonbat,   5,  29,   6,  13,  30, 226,  31,  32),
    PP_LEARNSET(SpeciesId::Shadowwing,   5,  29,   6,  13,  30, 227,  31,  32),
    PP_LEARNSET(SpeciesId::Plagueech,   3,   4,  21,  13,  27, 228,  28,  24),
    PP_LEARNSET(SpeciesId::Panthercub,   5,  29,   6,  13,  30, 229,  31,  32),
    PP_LEARNSET(SpeciesId::Bloodstalker,   5,  29,   6,  13,  30, 230,  31,  32),
    PP_LEARNSET(SpeciesId::Jungleking,   7,   8,  11,  37,  39, 231,  38,  40),
    PP_LEARNSET(SpeciesId::Bogling,   5,  29,   6,  13,  30, 232,  31,  32),
    PP_LEARNSET(SpeciesId::Boglurker,   3,   4,  21,  13,  27, 233,  28,  24),
    PP_LEARNSET(SpeciesId::Templemoss,   5,  29,   6,  13,  30, 234,  31,  32),
    PP_LEARNSET(SpeciesId::Gryphlet,   9,  49,  10,  45,  46, 235,  50,  52),
    PP_LEARNSET(SpeciesId::Aerieguard,   7,   8,  11,  37,  39, 236,  38,  40),
    PP_LEARNSET(SpeciesId::Stormbeak,   9,  49,  10,  45,  46, 237,  50,  52),
    PP_LEARNSET(SpeciesId::Graveworm,   5,  29,   6,  13,  30, 238,  31,  32),
    PP_LEARNSET(SpeciesId::Blightcoil,   5,  29,   6,  13,  30, 239,  31,  32),
    PP_LEARNSET(SpeciesId::Cryptburrower,   7,   8,  11,  37,  39, 240,  38,  40),
    PP_LEARNSET(SpeciesId::Cauldronrat,   5,  29,   6,  13,  30, 241,  31,  32),
    PP_LEARNSET(SpeciesId::Plaguegnaw,   5,  29,   6,  13,  30, 242,  31,  32),
    PP_LEARNSET(SpeciesId::Dawnwhisker,   9,  49,  10,  45,  46, 243,  50,  52),
    PP_LEARNSET(SpeciesId::Harvestling,   7,   8,  11,  37,  39, 244,  38,  40),
    PP_LEARNSET(SpeciesId::Reaperbot,   7,   8,  11,  37,  39, 245,  38,  40),
    PP_LEARNSET(SpeciesId::Haywarden,   5,  29,   6,  13,  30, 246,  31,  32),
    PP_LEARNSET(SpeciesId::Mirecrab,   3,   4,  21,  13,  27, 247,  28,  24),
    PP_LEARNSET(SpeciesId::Thandolclaw,   7,   8,  11,  37,  39, 248,  38,  40),
    PP_LEARNSET(SpeciesId::Stormpincer,   9,  49,  10,  45,  46, 249,  50,  52),
    PP_LEARNSET(SpeciesId::Lioncub,   7,   8,  11,  37,  39, 250,  38,  40),
    PP_LEARNSET(SpeciesId::Kingsmane,   7,   8,  11,  37,  39, 251,  38,  40),
    PP_LEARNSET(SpeciesId::Magequarterlynx,   9,  49,  10,  45,  46, 252,  50,  52),
    PP_LEARNSET(SpeciesId::Forgegoat,   7,   8,  11,  37,  39, 253,  38,  40),
    PP_LEARNSET(SpeciesId::Anvilhorn,   7,   8,  11,  37,  39, 254,  38,  40),
    PP_LEARNSET(SpeciesId::Deeprunram,   9,  49,  10,  45,  46, 255,  50,  52),
    PP_LEARNSET(SpeciesId::Sewerrat,   5,  29,   6,  13,  30, 256,  31,  32),
    PP_LEARNSET(SpeciesId::Apothecaryfang,   5,  29,   6,  13,  30, 257,  31,  32),
    PP_LEARNSET(SpeciesId::Royalplague,   3,   4,  21,  13,  27, 258,  28,  24),
    PP_LEARNSET(SpeciesId::Sunhawklet,   1,   2,  15,  16,  18, 259,  14,  20),
    PP_LEARNSET(SpeciesId::Sunhawk,   1,   2,  15,  16,  18, 260,  14,  20),
    PP_LEARNSET(SpeciesId::Magisterwing,   9,  49,  10,  45,  46, 261,  50,  52)
}};

#undef PP_LEARNSET

constexpr std::array<EvolutionDef, 146> EVOLUTIONS = {{
    { SpeciesId::Lavapup,    SpeciesId::Magmahound, 28, 63 },
    { SpeciesId::Magmahound,    SpeciesId::Emberfang, 60, 64 },
    { SpeciesId::Brookfin,   SpeciesId::Torrentail, 28, 65 },
    { SpeciesId::Torrentail,   SpeciesId::Reefwarden, 60, 66 },
    { SpeciesId::Mossbite,   SpeciesId::Briarhowl, 28, 67 },
    { SpeciesId::Briarhowl,   SpeciesId::Groveguard, 60, 68 },
    { SpeciesId::Pebblit,    SpeciesId::Monolithon, 28, 69 },
    { SpeciesId::Monolithon,    SpeciesId::Cragcharger, 60, 70 },
    { SpeciesId::Voltuff,    SpeciesId::Thundermaw, 28, 71 },
    { SpeciesId::Thundermaw,    SpeciesId::Stormseer, 60, 72 },
    { SpeciesId::Ashkit,     SpeciesId::Pyrelion,      40, 53 },
    { SpeciesId::Cinderimp,  SpeciesId::Infernodrake,  40, 54 },
    { SpeciesId::Rimefin,    SpeciesId::Glacifin,      40, 55 },
    { SpeciesId::Bubbletoad, SpeciesId::Delugetoad,    40, 56 },
    { SpeciesId::Venomling,  SpeciesId::Thornmantis,   40, 57 },
    { SpeciesId::Dreamoth,   SpeciesId::Lunamora,      40, 58 },
    { SpeciesId::Sandscarab, SpeciesId::Scarabastion,  40, 59 },
    { SpeciesId::Gearmite,   SpeciesId::Chronoclaw,    40, 60 },
    { SpeciesId::Manawyrm,   SpeciesId::Prismwyrm,     40, 61 },
    { SpeciesId::Cloudray,   SpeciesId::Tempestray,    40, 62 },
    { SpeciesId::Mooncub,    SpeciesId::Starclaw, 28, 83 },
    { SpeciesId::Starclaw,    SpeciesId::Duskmane, 60, 84 },
    { SpeciesId::Cinderwhelp,SpeciesId::Obsidrake, 28, 85 },
    { SpeciesId::Obsidrake,SpeciesId::Flamewing, 60, 86 },
    { SpeciesId::Plaguegrub, SpeciesId::Blightmoth, 28, 87 },
    { SpeciesId::Blightmoth, SpeciesId::Carrionguard, 60, 88 },
    { SpeciesId::Tidecrawler,SpeciesId::Deepclaw, 28, 89 },
    { SpeciesId::Deepclaw,SpeciesId::Stormshell, 60, 90 },
    { SpeciesId::Netherkit,  SpeciesId::Netherlynx, 28, 91 },
    { SpeciesId::Netherlynx,  SpeciesId::Voidmaw, 60, 92 },
    { SpeciesId::Sporebud,   SpeciesId::Fungalord, 28, 93 },
    { SpeciesId::Fungalord,   SpeciesId::Glowcap, 60, 94 },
    { SpeciesId::Felboarlet, SpeciesId::Felravager, 28, 95 },
    { SpeciesId::Felravager, SpeciesId::Ironhide, 60, 96 },
    { SpeciesId::Frostbroodling,SpeciesId::Rimewing, 28, 97 },
    { SpeciesId::Rimewing,SpeciesId::Glaciguard, 60, 98 },
    { SpeciesId::Runecub,    SpeciesId::Runebear, 28, 99 },
    { SpeciesId::Runebear,    SpeciesId::Stormursine, 60,100 },
    { SpeciesId::Geistling,  SpeciesId::Soulreaper, 28,101 },
    { SpeciesId::Soulreaper,  SpeciesId::Gravewarden, 60,102 },
    { SpeciesId::Wispseed, SpeciesId::Starbough, 28, 104 },
    { SpeciesId::Starbough, SpeciesId::Sentinelroot, 60, 105 },
    { SpeciesId::Runescale, SpeciesId::Tiderune, 28, 107 },
    { SpeciesId::Tiderune, SpeciesId::Tempestcoil, 60, 108 },
    { SpeciesId::Crystalhorn, SpeciesId::Lightstride, 28, 110 },
    { SpeciesId::Lightstride, SpeciesId::Gemcrown, 60, 111 },
    { SpeciesId::Bloodspore, SpeciesId::Corruptbloom, 28, 113 },
    { SpeciesId::Corruptbloom, SpeciesId::Ravagecap, 60, 114 },
    { SpeciesId::Gloomcub, SpeciesId::Shadowstalker, 28, 116 },
    { SpeciesId::Shadowstalker, SpeciesId::Moontide, 60, 117 },
    { SpeciesId::Kodocalf, SpeciesId::Rumbleback, 28, 119 },
    { SpeciesId::Rumbleback, SpeciesId::Spiritback, 60, 120 },
    { SpeciesId::Scorpidling, SpeciesId::Razorclaw, 28, 122 },
    { SpeciesId::Razorclaw, SpeciesId::Venomplate, 60, 123 },
    { SpeciesId::Mirecroaker, SpeciesId::Dreadcroak, 28, 125 },
    { SpeciesId::Dreadcroak, SpeciesId::Marshwarden, 60, 126 },
    { SpeciesId::Taintseed, SpeciesId::Felbloom, 28, 128 },
    { SpeciesId::Felbloom, SpeciesId::Cleansprout, 60, 129 },
    { SpeciesId::Faedart, SpeciesId::Dreamwing, 28, 131 },
    { SpeciesId::Dreamwing, SpeciesId::Prismtail, 60, 132 },
    { SpeciesId::Moonkinling, SpeciesId::Lunaguard, 28, 134 },
    { SpeciesId::Lunaguard, SpeciesId::Starseer, 60, 135 },
    { SpeciesId::Plainstrider, SpeciesId::Sunrunner, 28, 137 },
    { SpeciesId::Sunrunner, SpeciesId::Thunderplume, 60, 138 },
    { SpeciesId::Qirajilarva, SpeciesId::Hivereaver, 28, 140 },
    { SpeciesId::Hivereaver, SpeciesId::Obsidrone, 60, 141 },
    { SpeciesId::Wyvernpup, SpeciesId::Cragwing, 28, 143 },
    { SpeciesId::Cragwing, SpeciesId::Stormtalon, 60, 144 },
    { SpeciesId::Sandkit, SpeciesId::Miragefang, 28, 146 },
    { SpeciesId::Miragefang, SpeciesId::Dunestalker, 60, 147 },
    { SpeciesId::Owlet, SpeciesId::Sentinelowl, 28, 149 },
    { SpeciesId::Sentinelowl, SpeciesId::Dreamfeather, 60, 150 },
    { SpeciesId::Zhevrafoal, SpeciesId::Thunderhoof, 28, 152 },
    { SpeciesId::Thunderhoof, SpeciesId::Duststripe, 60, 153 },
    { SpeciesId::Windserpent, SpeciesId::Cloudcoil, 28, 155 },
    { SpeciesId::Cloudcoil, SpeciesId::Skyfang, 60, 156 },
    { SpeciesId::Ravasaur, SpeciesId::Venomjaw, 28, 158 },
    { SpeciesId::Venomjaw, SpeciesId::Primeclaw, 60, 159 },
    { SpeciesId::Frostsabercub, SpeciesId::Shiverfang, 28, 161 },
    { SpeciesId::Shiverfang, SpeciesId::Auroraprowler, 60, 162 },
    { SpeciesId::Templekit, SpeciesId::Sentinelprowler, 28, 164 },
    { SpeciesId::Sentinelprowler, SpeciesId::Moonwarden, 60, 165 },
    { SpeciesId::Redwolfpup, SpeciesId::Warsongworg, 28, 167 },
    { SpeciesId::Warsongworg, SpeciesId::Doomhowler, 60, 168 },
    { SpeciesId::Spiritcalf, SpeciesId::Totemhoof, 28, 170 },
    { SpeciesId::Totemhoof, SpeciesId::Windwalker, 60, 171 },
    { SpeciesId::Elekkcalf, SpeciesId::Vindicatorelekk, 28, 173 },
    { SpeciesId::Vindicatorelekk, SpeciesId::Naaruelekk, 60, 174 },
    { SpeciesId::Snowhare, SpeciesId::Frostjack, 28, 176 },
    { SpeciesId::Frostjack, SpeciesId::Cragrunner, 60, 177 },
    { SpeciesId::Highlandram, SpeciesId::Warhorn, 28, 179 },
    { SpeciesId::Warhorn, SpeciesId::Stormcharger, 60, 180 },
    { SpeciesId::Rockvulture, SpeciesId::Dustreaver, 28, 182 },
    { SpeciesId::Dustreaver, SpeciesId::Bonescreecher, 60, 183 },
    { SpeciesId::Rifthound, SpeciesId::Doomfang, 28, 185 },
    { SpeciesId::Doomfang, SpeciesId::Riftstalker, 60, 186 },
    { SpeciesId::Flamebeetle, SpeciesId::Cinderplate, 28, 188 },
    { SpeciesId::Cinderplate, SpeciesId::Magmawing, 60, 189 },
    { SpeciesId::Manorbat, SpeciesId::Cryptwing, 28, 191 },
    { SpeciesId::Cryptwing, SpeciesId::Leyvamp, 60, 192 },
    { SpeciesId::Snowcub, SpeciesId::Iceclaw, 28, 194 },
    { SpeciesId::Iceclaw, SpeciesId::Brewmaul, 60, 195 },
    { SpeciesId::Nightspider, SpeciesId::Widowshade, 28, 197 },
    { SpeciesId::Widowshade, SpeciesId::Graveweb, 60, 198 },
    { SpeciesId::Plaguehound, SpeciesId::Rotfang, 28, 200 },
    { SpeciesId::Rotfang, SpeciesId::Argentmastiff, 60, 201 },
    { SpeciesId::Fawn, SpeciesId::Oakheart, 28, 203 },
    { SpeciesId::Oakheart, SpeciesId::Lionguard, 60, 204 },
    { SpeciesId::Lynxcub, SpeciesId::Sunprowler, 28, 206 },
    { SpeciesId::Sunprowler, SpeciesId::Arcanelinx, 60, 207 },
    { SpeciesId::Ghostclaw, SpeciesId::Bansheefang, 28, 209 },
    { SpeciesId::Bansheefang, SpeciesId::Tranquilspirit, 60, 210 },
    { SpeciesId::Farmfox, SpeciesId::Harvesttail, 28, 212 },
    { SpeciesId::Harvesttail, SpeciesId::Stormpelt, 60, 213 },
    { SpeciesId::Sunmote, SpeciesId::Dawnspark, 28, 215 },
    { SpeciesId::Dawnspark, SpeciesId::Sunwellseraph, 60, 216 },
    { SpeciesId::Lochling, SpeciesId::Lochjaw, 28, 218 },
    { SpeciesId::Lochjaw, SpeciesId::Damwarden, 60, 219 },
    { SpeciesId::Emberwhelp, SpeciesId::Embercrest, 28, 221 },
    { SpeciesId::Embercrest, SpeciesId::Canyonwing, 60, 222 },
    { SpeciesId::Slagling, SpeciesId::Furnacecore, 28, 224 },
    { SpeciesId::Furnacecore, SpeciesId::Darkironbeast, 60, 225 },
    { SpeciesId::Moonbat, SpeciesId::Shadowwing, 28, 227 },
    { SpeciesId::Shadowwing, SpeciesId::Plagueech, 60, 228 },
    { SpeciesId::Panthercub, SpeciesId::Bloodstalker, 28, 230 },
    { SpeciesId::Bloodstalker, SpeciesId::Jungleking, 60, 231 },
    { SpeciesId::Bogling, SpeciesId::Boglurker, 28, 233 },
    { SpeciesId::Boglurker, SpeciesId::Templemoss, 60, 234 },
    { SpeciesId::Gryphlet, SpeciesId::Aerieguard, 28, 236 },
    { SpeciesId::Aerieguard, SpeciesId::Stormbeak, 60, 237 },
    { SpeciesId::Graveworm, SpeciesId::Blightcoil, 28, 239 },
    { SpeciesId::Blightcoil, SpeciesId::Cryptburrower, 60, 240 },
    { SpeciesId::Cauldronrat, SpeciesId::Plaguegnaw, 28, 242 },
    { SpeciesId::Plaguegnaw, SpeciesId::Dawnwhisker, 60, 243 },
    { SpeciesId::Harvestling, SpeciesId::Reaperbot, 28, 245 },
    { SpeciesId::Reaperbot, SpeciesId::Haywarden, 60, 246 },
    { SpeciesId::Mirecrab, SpeciesId::Thandolclaw, 28, 248 },
    { SpeciesId::Thandolclaw, SpeciesId::Stormpincer, 60, 249 },
    { SpeciesId::Lioncub, SpeciesId::Kingsmane, 28, 251 },
    { SpeciesId::Kingsmane, SpeciesId::Magequarterlynx, 60, 252 },
    { SpeciesId::Forgegoat, SpeciesId::Anvilhorn, 28, 254 },
    { SpeciesId::Anvilhorn, SpeciesId::Deeprunram, 60, 255 },
    { SpeciesId::Sewerrat, SpeciesId::Apothecaryfang, 28, 257 },
    { SpeciesId::Apothecaryfang, SpeciesId::Royalplague, 60, 258 },
    { SpeciesId::Sunhawklet, SpeciesId::Sunhawk, 28, 260 },
    { SpeciesId::Sunhawk, SpeciesId::Magisterwing, 60, 261 }
}};

constexpr SpeciesDef const* FindSpeciesDefinition(SpeciesId id)
{
    for (SpeciesDef const& species : SPECIES)
        if (species.Id == id)
            return &species;
    return nullptr;
}

constexpr SpeciesId FindZoneWildSpecies(uint32 zoneId)
{
    for (ZoneWildSpecies const& entry : KALIMDOR_ZONE_WILDS)
        if (entry.ZoneId == zoneId)
            return entry.Species;
    for (ZoneWildSpecies const& entry : EASTERN_KINGDOMS_ZONE_WILDS)
        if (entry.ZoneId == zoneId)
            return entry.Species;
    for (ZoneWildSpecies const& entry : OUTLAND_ZONE_WILDS)
        if (entry.ZoneId == zoneId)
            return entry.Species;
    for (ZoneWildSpecies const& entry : NORTHREND_ZONE_WILDS)
        if (entry.ZoneId == zoneId)
            return entry.Species;
    return SpeciesId::None;
}

SpeciesId SelectZoneWildSpecies(uint32 zoneId)
{
    SpeciesId const common = FindZoneWildSpecies(zoneId);
    if (common == SpeciesId::None)
        return SpeciesId::None;

    uint32 totalWeight = ZONE_COMMON_WEIGHT;
    for (ZoneWildVariant const& candidate : ZONE_WILD_VARIANTS)
        if (candidate.ZoneId == zoneId)
            totalWeight += candidate.Weight;

    uint32 roll = urand(1, totalWeight);
    if (roll <= ZONE_COMMON_WEIGHT)
        return common;
    roll -= ZONE_COMMON_WEIGHT;

    for (ZoneWildVariant const& candidate : ZONE_WILD_VARIANTS)
    {
        if (candidate.ZoneId != zoneId)
            continue;
        if (roll <= candidate.Weight)
            return candidate.Species;
        roll -= candidate.Weight;
    }
    return common;
}

constexpr ZoneLevelRange const* FindZoneLevelRange(uint32 zoneId)
{
    for (ZoneLevelRange const& entry : ZONE_LEVEL_RANGES)
        if (entry.ZoneId == zoneId)
            return &entry;
    return nullptr;
}

constexpr bool HasValidZoneLevelRanges()
{
    for (std::size_t index = 0; index < ZONE_LEVEL_RANGES.size(); ++index)
    {
        ZoneLevelRange const& entry = ZONE_LEVEL_RANGES[index];
        if (!entry.ZoneId || !entry.MinLevel || entry.MinLevel > entry.MaxLevel || entry.MaxLevel > MAX_PAL_LEVEL)
            return false;
        for (std::size_t other = index + 1; other < ZONE_LEVEL_RANGES.size(); ++other)
            if (ZONE_LEVEL_RANGES[other].ZoneId == entry.ZoneId)
                return false;
    }
    return true;
}

static_assert(HasValidZoneLevelRanges(),
    "Every PocketPals zone level range must have a unique zone ID and valid level 1-80 bounds.");

constexpr bool HasValidEvolutionDefinitions()
{
    for (std::size_t index = 0; index < EVOLUTIONS.size(); ++index)
    {
        EvolutionDef const& evolution = EVOLUTIONS[index];
        SpeciesDef const* base = FindSpeciesDefinition(evolution.Base);
        SpeciesDef const* evolved = FindSpeciesDefinition(evolution.Evolved);
        if (!base || !evolved || evolution.RequiredLevel == 0 || evolution.SignatureMove == 0)
            return false;
        if (evolved->BaseHealth <= base->BaseHealth || evolved->BaseAttack <= base->BaseAttack ||
            evolved->BaseDefense <= base->BaseDefense || evolved->BaseSpeed <= base->BaseSpeed)
            return false;

        bool signatureExists = false;
        for (MoveDef const& move : MOVES)
            if (move.Id == evolution.SignatureMove)
                signatureExists = true;
        if (!signatureExists)
            return false;

        std::size_t sourceCount = 0;
        for (EvolutionDef const& candidate : EVOLUTIONS)
            if (candidate.Base == evolution.Base)
                ++sourceCount;
        if (sourceCount > 1 || evolution.Base == evolution.Evolved)
            return false;

        for (EvolutionDef const& precursor : EVOLUTIONS)
            if (precursor.Evolved == evolution.Base && evolution.RequiredLevel <= precursor.RequiredLevel)
                return false;

        for (std::size_t other = index + 1; other < EVOLUTIONS.size(); ++other)
            if (EVOLUTIONS[other].Evolved == evolution.Evolved ||
                EVOLUTIONS[other].SignatureMove == evolution.SignatureMove)
                return false;
    }
    return true;
}

static_assert(HasValidEvolutionDefinitions(),
    "Every PocketPals evolution step must be unique, linear, level-increasing, and strictly improve base stats.");

EvolutionDef const* FindEvolution(SpeciesId base, SpeciesId evolved = SpeciesId::None);
uint8 EvolutionChoiceCount(SpeciesId base);
uint8 MinimumEvolutionLevel(SpeciesId base);

bool IsEvolutionFormForCollection(SpeciesId collectionSpecies, SpeciesId formSpecies)
{
    SpeciesId current = collectionSpecies;
    // Current data has at most two steps, but keep a bounded walk so corrupted
    // data can never create an infinite traversal during login/profile builds.
    for (uint8 depth = 0; depth < 8; ++depth)
    {
        EvolutionDef const* evolution = FindEvolution(current);
        if (!evolution)
            return false;
        if (evolution->Evolved == formSpecies)
            return true;
        current = evolution->Evolved;
    }
    return false;
}

constexpr std::array<TrainerDef, TRAINER_COUNT> TRAINERS = {{
    { 1,  SpeciesId::Mossbite,    3  }, { 2,  SpeciesId::Brookfin,   6  },
    { 3,  SpeciesId::Pebblit,     9  }, { 4,  SpeciesId::Voltuff,    13 },
    { 5,  SpeciesId::Lavapup,     17 }, { 6,  SpeciesId::Ashkit,     22 },
    { 7,  SpeciesId::Cinderimp,   28 }, { 8,  SpeciesId::Rimefin,    34 },
    { 9,  SpeciesId::Delugetoad,   40 }, { 10, SpeciesId::Thornmantis, 46 },
    { 11, SpeciesId::Lunamora,     52 }, { 12, SpeciesId::Scarabastion,58 },
    { 13, SpeciesId::Chronoclaw,   64 }, { 14, SpeciesId::Prismwyrm,   72 },
    { 15, SpeciesId::Tempestray,   80 }
}};

struct PetRecord
{
    SpeciesId Species = SpeciesId::None;
    SpeciesId FormSpecies = SpeciesId::None;
    uint8 Level = 1;
    uint32 Experience = 0;
    uint32 Health = 0;
    uint32 Mana = 0;
    uint32 ReviveAvailableAt = 0;
    bool ResourcesInitialized = false;
    std::array<MoveId, MOVE_SLOT_COUNT> Moves{};
    std::array<uint32, EQUIPMENT_SLOT_COUNT> Equipment{};
    std::array<bool, MAX_MOVE_ID + 1> OfferedMoves{};
};

struct PendingLearn
{
    SpeciesId Species = SpeciesId::None;
    MoveId MoveId = 0;
    uint8 LearnLevel = 1;
};

struct Profile
{
    uint32 Guid = 0;
    SpeciesId ActiveSpecies = SpeciesId::None;
    uint32 Wins = 0;
    uint32 Losses = 0;
    uint32 Captures = 0;
    uint32 CaptureSeals = 0;
    uint8 TrainerRank = 1;
    std::map<uint8, PetRecord> Pets;
    std::vector<PendingLearn> PendingMoves;
    std::array<SpeciesId, TEAM_SIZE> Team{};
};

SpeciesId EffectiveSpecies(PetRecord const& pet)
{
    if (pet.FormSpecies != SpeciesId::None)
    {
        if (IsEvolutionFormForCollection(pet.Species, pet.FormSpecies))
            return pet.FormSpecies;
    }
    return pet.Species;
}

struct PlayerRuntime
{
    Profile Data;
    bool Loaded = false;
    bool Hello = false;
    uint32 LastRequestId = 0;
    uint32 LastWildStartMs = 0;
};

struct StatusState
{
    MajorStatus Major = MajorStatus::None;
    uint8 MajorTurns = 0;
    uint8 Shield = 0;
    uint8 AttackBuff = 0;
    uint8 AttackDebuff = 0;
    uint8 SpeedBuff = 0;
    uint8 Slow = 0;
    uint8 AccuracyDown = 0;
    uint8 Stun = 0;
    uint8 EmberWard = 0;
    uint8 Spikes = 0;
    uint8 Overclock = 0;
    uint8 Protected = 0;
    uint8 Evading = 0;
    uint8 Priority = 0;
};

struct Combatant
{
    // CollectionSpecies remains the stable ownership/XP key after evolution.
    SpeciesId CollectionSpecies = SpeciesId::None;
    SpeciesId Species = SpeciesId::None;
    uint8 Level = 1;
    uint32 Health = 1;
    uint32 MaxHealth = 1;
    uint32 Mana = 1;
    uint32 MaxMana = 1;
    uint32 ReviveAvailableAt = 0;
    uint32 Attack = 1;
    uint32 Defense = 1;
    uint32 Speed = 1;
    std::array<MoveId, MOVE_SLOT_COUNT> Moves{};
    Passive Ability = Passive::None;
    uint8 AccuracyBonus = 0;
    uint8 CriticalBonus = 0;
    uint8 StatusResistance = 0;
    uint8 PeriodicReduction = 0;
    uint8 HealingBonus = 0;
    uint8 DrainBonus = 0;
    uint8 BurnChanceBonus = 0;
    uint8 PoisonChanceBonus = 0;
    uint8 ParalysisChanceBonus = 0;
    uint8 ShieldReduction = 35;
    uint8 NegativeDurationReduction = 0;
    uint8 FreezeDurationReduction = 0;
    uint8 ElementDamageBonus = 0;
    Element BonusElement = Element::Fire;
    // Keep equipment and innate immunities separate so a Guard imprint cannot
    // be overwritten when an evolved species applies its own passive.
    MajorStatus EquipmentImmunity = MajorStatus::None;
    MajorStatus Immunity = MajorStatus::None;
    uint8 PhysicalDamageBonus = 0;
    uint8 SpecialDamageBonus = 0;
    uint8 ConditionalDamageBonus = 0;
    MajorStatus ConditionalTargetStatus = MajorStatus::None;
    bool ConditionalAnyMajorStatus = false;
    uint8 PhysicalReduction = 0;
    uint8 SpecialReduction = 0;
    uint8 EarthReduction = 0;
    uint8 LowHealthDefenseBonus = 0;
    uint8 SpeedBonus = 0;
    uint8 FirstRoundSpeedBonus = 0;
    uint8 RecoilReduction = 0;
    uint8 ManaOnSpecialHit = 0;
    MajorStatus ContactStatus = MajorStatus::None;
    uint8 ContactStatusChance = 0;
    uint8 RecoveryDivisor = 0;
    bool RecoveryRequiresShield = false;
    bool RecoveryRequiresClearMajor = false;
    bool RecoveryBlockedByPoison = false;
    uint8 FreezeChanceBonus = 0;
    uint8 StunChanceBonus = 0;
    bool FirstDamageGuardAvailable = false;
    MoveId DelayedMoveId = 0;
    uint8 Round = 1;
    StatusState Status;
};

enum class ActionKind : uint8
{
    Move,
    Potion,
    Swap
};

struct PendingAction
{
    bool Set = false;
    ActionKind Kind = ActionKind::Move;
    uint8 MoveSlot = 1;
    uint8 SwapSlot = 0;
    uint32 PotionItemId = 0;
    uint32 RequestId = 0;
};

struct Battle
{
    uint32 Id = 0;
    BattleMode Mode = BattleMode::Wild;
    uint32 Revision = 1;
    uint32 EventSequence = 0;
    ObjectGuid PlayerA;
    ObjectGuid PlayerB;
    Combatant UnitA;
    Combatant UnitB;
    std::array<Combatant, TEAM_SIZE> RosterA{};
    std::array<Combatant, TEAM_SIZE> RosterB{};
    uint8 TeamCountA = 0;
    uint8 TeamCountB = 0;
    uint8 ActiveTeamA = 0;
    uint8 ActiveTeamB = 0;
    bool AwaitingSwapA = false;
    bool AwaitingSwapB = false;
    std::array<bool, TEAM_SIZE> ParticipatedA{};
    std::array<bool, TEAM_SIZE> ParticipatedB{};
    uint8 TrainerRank = 0;
    PendingAction ActionA;
    PendingAction ActionB;
    uint8 MissedTurnsA = 0;
    uint8 MissedTurnsB = 0;
    uint32 TurnDeadlineMs = 0;
    uint32 AutoResolveAtMs = 0;
};

struct ChallengeInvite
{
    uint32 Id = 0;
    ObjectGuid Challenger;
    ObjectGuid Target;
    uint32 ExpiresMs = 0;
};

struct MoveEvent
{
    Side Actor = Side::A;
    char const* MoveToken = "none";
    bool Hit = false;
    uint32 Damage = 0;
    uint32 Heal = 0;
    char const* EffectToken = "none";
    uint8 EffectTurns = 0;
    uint32 ActorHealth = 0;
    uint32 TargetHealth = 0;
    uint32 ActorMana = 0;
    uint32 TargetMana = 0;
    uint8 ManaCost = 0;
    uint32 Recoil = 0;
    uint32 ItemEntry = 0;
    uint32 ManaRestore = 0;
    uint32 BaseHealthRestore = 0;
    uint32 BaseManaRestore = 0;
    uint32 HealthWaste = 0;
    uint32 ManaWaste = 0;
};

struct TickEvent
{
    Side Target = Side::A;
    char const* StatusToken = "none";
    uint32 Damage = 0;
    uint32 Health = 0;
};

MoveDef const* FindMove(MoveId id)
{
    for (MoveDef const& move : MOVES)
        if (move.Id == id)
            return &move;
    return nullptr;
}

MoveDef const* FindMove(std::string_view token)
{
    for (MoveDef const& move : MOVES)
        if (token == move.Token)
            return &move;
    return nullptr;
}

// Moves deliberately grow into their role over a Pal's level curve.  The
// earliest techniques are dependable but modest; late signature techniques
// receive materially stronger damage/healing and a small reliability bonus.
// Resolve this against the combatant's current form first so evolutions keep
// their authored learn order.  The global fallback only protects imported or
// legacy loadouts whose species-specific row is no longer present.
uint8 MoveLearnLevel(SpeciesId species, MoveId moveId)
{
    uint8 level = 0;
    for (LearnsetEntry const& entry : LEARNSETS)
    {
        if (entry.Species != species || entry.MoveId != moveId)
            continue;
        level = level ? std::min(level, entry.Level) : entry.Level;
    }
    if (level)
        return level;

    for (LearnsetEntry const& entry : LEARNSETS)
    {
        if (entry.MoveId != moveId)
            continue;
        level = level ? std::min(level, entry.Level) : entry.Level;
    }
    return level ? level : 12;
}

uint8 MoveProgressionTier(SpeciesId species, MoveId moveId)
{
    uint8 const level = MoveLearnLevel(species, moveId);
    if (level <= 1)  return 1; // Basic
    if (level <= 6)  return 2; // Trained
    if (level <= 12) return 3; // Reliable
    if (level <= 22) return 4; // Advanced
    if (level <= 34) return 5; // Signature
    if (level <= 50) return 6; // Masterwork
    return 7;                  // Ultimate
}

uint32 MoveProgressionPercent(uint8 tier)
{
    switch (tier)
    {
        case 1: return 78;
        case 2: return 88;
        case 3: return 100;
        case 4: return 110;
        case 5: return 120;
        case 6: return 132;
        case 7: return 145;
        default: return 100;
    }
}

uint32 MoveEffectChanceBonus(uint8 tier)
{
    switch (tier)
    {
        case 4: return 3;
        case 5: return 5;
        case 6: return 8;
        case 7: return 12;
        default: return 0;
    }
}

uint32 ScaleMoveMagnitude(uint32 value, uint8 tier)
{
    return std::max<uint32>(1, (value * MoveProgressionPercent(tier) + 50) / 100);
}

char const* MoveToken(MoveId id)
{
    if (MoveDef const* move = FindMove(id))
        return move->Token;
    return "none";
}

PotionDef const* FindPotion(uint32 itemId)
{
    auto find = [itemId](auto const& potions) -> PotionDef const*
    {
        for (PotionDef const& potion : potions)
            if (potion.ItemId == itemId)
                return &potion;
        return nullptr;
    };
    if (PotionDef const* potion = find(HEALTH_POTIONS)) return potion;
    if (PotionDef const* potion = find(MANA_POTIONS)) return potion;
    if (PotionDef const* potion = find(REJUVENATION_POTIONS)) return potion;
    return nullptr;
}

EquipmentDef const* FindEquipment(uint32 itemId)
{
    for (EquipmentDef const& item : EQUIPMENT)
        if (item.ItemId == itemId)
            return &item;
    return nullptr;
}

SpeciesDef const* FindSpecies(SpeciesId id)
{
    for (SpeciesDef const& species : SPECIES)
        if (species.Id == id)
            return &species;
    return nullptr;
}

SpeciesDef const* FindSpecies(std::string_view token)
{
    for (SpeciesDef const& species : SPECIES)
        if (token == species.Token)
            return &species;
    return nullptr;
}

EvolutionDef const* FindEvolution(SpeciesId base, SpeciesId evolved)
{
    for (EvolutionDef const& evolution : EVOLUTIONS)
        if (evolution.Base == base && (evolved == SpeciesId::None || evolution.Evolved == evolved))
            return &evolution;
    return nullptr;
}

uint8 EvolutionChoiceCount(SpeciesId base)
{
    return uint8(std::count_if(EVOLUTIONS.begin(), EVOLUTIONS.end(),
        [base](EvolutionDef const& evolution) { return evolution.Base == base; }));
}

uint8 MinimumEvolutionLevel(SpeciesId base)
{
    uint8 level = 0;
    for (EvolutionDef const& evolution : EVOLUTIONS)
        if (evolution.Base == base && (!level || evolution.RequiredLevel < level))
            level = evolution.RequiredLevel;
    return level;
}

bool IsEvolutionForm(SpeciesId species)
{
    return std::any_of(EVOLUTIONS.begin(), EVOLUTIONS.end(),
        [species](EvolutionDef const& evolution) { return evolution.Evolved == species; });
}

char const* SpeciesToken(SpeciesId id)
{
    if (SpeciesDef const* species = FindSpecies(id))
        return species->Token;
    return "none";
}

char const* ModeToken(BattleMode mode)
{
    switch (mode)
    {
        case BattleMode::Wild: return "WILD";
        case BattleMode::Trainer: return "TRAINER";
        case BattleMode::PvP: return "PVP";
    }
    return "UNKNOWN";
}

char const* EffectToken(Effect effect)
{
    switch (effect)
    {
        case Effect::Burn: return "burn";
        case Effect::Poison: return "poison";
        case Effect::Paralysis: return "paralysis";
        case Effect::Stun: return "stun";
        case Effect::Sleep: return "sleep";
        case Effect::Freeze: return "freeze";
        case Effect::Slow: return "slow";
        case Effect::Shield: return "shield";
        case Effect::AttackBuff: return "buff";
        case Effect::Heal: return "heal";
        case Effect::Drain: return "drain";
        case Effect::AccuracyDown: return "accuracy_down";
        case Effect::SelfDebuff: return "self_debuff";
        case Effect::EmberWard: return "ember_ward";
        case Effect::BurnBonus: return "burn_bonus";
        case Effect::BurnRecoil: return "burn_recoil";
        case Effect::HealSleep: return "heal_sleep";
        case Effect::ShieldCureBurn: return "shield_cure_burn";
        case Effect::CleanseShield: return "cure_shield";
        case Effect::PoisonBonus: return "poison_bonus";
        case Effect::SleepDrain: return "sleep_drain";
        case Effect::ConditionalSleep: return "conditional_sleep";
        case Effect::SleepPierce: return "sleep_pierce";
        case Effect::TwoTurnProtect: return "two_turn_protect";
        case Effect::ContactRecoil: return "contact_recoil";
        case Effect::StunSelfSlow: return "stun_self_slow";
        case Effect::ManaSteal: return "mana_steal";
        case Effect::Overclock: return "overclock";
        case Effect::HealSelfSlow: return "heal_self_slow";
        case Effect::MultiHitThree: return "multi_hit_3";
        case Effect::ManaPower: return "mana_power";
        case Effect::AdaptiveType: return "adaptive_type";
        case Effect::ManaRefund: return "mana_refund";
        case Effect::SpeedPriority: return "speed_priority";
        case Effect::TwoTurnEvade: return "two_turn_evade";
        case Effect::None: break;
    }
    return "none";
}

char const* MajorStatusToken(MajorStatus status)
{
    switch (status)
    {
        case MajorStatus::Burn: return "burn";
        case MajorStatus::Poison: return "poison";
        case MajorStatus::Paralysis: return "paralysis";
        case MajorStatus::Sleep: return "sleep";
        case MajorStatus::Freeze: return "freeze";
        case MajorStatus::None: break;
    }
    return "none";
}

MajorStatus EffectMajorStatus(Effect effect)
{
    switch (effect)
    {
        case Effect::Burn: return MajorStatus::Burn;
        case Effect::Poison: return MajorStatus::Poison;
        case Effect::Paralysis: return MajorStatus::Paralysis;
        case Effect::Sleep: return MajorStatus::Sleep;
        case Effect::Freeze: return MajorStatus::Freeze;
        default: return MajorStatus::None;
    }
}

char const* EquipmentSlotToken(EquipmentSlot slot)
{
    switch (slot)
    {
        case EquipmentSlot::Charm: return "CHARM";
        case EquipmentSlot::Guard: return "GUARD";
        case EquipmentSlot::Relic: return "RELIC";
    }
    return "UNKNOWN";
}

EquipmentSlot ParseEquipmentSlot(std::string_view token)
{
    if (token == "CHARM") return EquipmentSlot::Charm;
    if (token == "GUARD") return EquipmentSlot::Guard;
    if (token == "RELIC") return EquipmentSlot::Relic;
    return EquipmentSlot(0);
}

char const* EquipmentSummary(uint32 itemId)
{
    switch (itemId)
    {
        case 3300: return "+3 accuracy and critical";
        case 5134: return "+5 speed";
        case 4582: return "+10 speed";
        case 1288: return "+5 poison chance";
        case 5637: return "+8 attack";
        case 8165: return "+10 defense and 10 percent periodic resistance";
        case 8170: return "+35 health";
        case 15415: return "+15 defense and shorter freeze";
        case 15417: return "+10 attack and +5 speed";
        case 15416: return "+12 defense and burn immunity";
        case 19767: return "+45 health and +8 speed";
        case 7068: return "+10 percent fire damage and +5 burn chance";
        case 7070: return "+10 percent water damage and healing";
        case 7075: return "+10 percent earth damage and stronger shield";
        case 7082: return "+10 percent storm damage and +5 paralysis chance";
        case 19726: return "+10 percent nature damage and +15 drain";
        case 37700: return "+15 percent storm damage";
        case 37701: return "+15 percent earth damage";
        case 37702: return "+15 percent fire damage";
        case 37704: return "+15 percent nature damage";
        case 37705: return "+15 percent water damage";
        default: return "none";
    }
}

uint32 NowMs()
{
    return uint32(GameTime::GetGameTimeMS().count());
}

uint32 NowSeconds()
{
    return uint32(GameTime::GetGameTime().count());
}

uint32 ReviveSecondsRemaining(uint32 reviveAvailableAt)
{
    if (!reviveAvailableAt)
        return 0;

    uint32 const now = NowSeconds();
    return reviveAvailableAt > now ? reviveAvailableAt - now : 0;
}

std::string ReviveCooldownText(uint32 seconds)
{
    return Acore::StringFormat("{}m {}s", seconds / 60, seconds % 60);
}

bool DeadlineReached(uint32 now, uint32 deadline)
{
    return int32(now - deadline) >= 0;
}

uint32 SecondsRemaining(uint32 deadline)
{
    if (!deadline)
        return 0;

    uint32 const now = NowMs();
    if (DeadlineReached(now, deadline))
        return 0;
    return (deadline - now + 999) / 1000;
}

bool ParseUInt32(std::string_view text, uint32& value)
{
    if (text.empty())
        return false;

    value = 0;
    auto result = std::from_chars(text.data(), text.data() + text.size(), value);
    return result.ec == std::errc() && result.ptr == text.data() + text.size();
}

std::vector<std::string_view> Split(std::string_view text)
{
    std::vector<std::string_view> fields;
    fields.reserve(16);

    std::size_t start = 0;
    while (start <= text.size() && fields.size() < 32)
    {
        std::size_t const end = text.find('|', start);
        if (end == std::string_view::npos)
        {
            fields.emplace_back(text.substr(start));
            break;
        }

        fields.emplace_back(text.substr(start, end - start));
        start = end + 1;
    }
    return fields;
}

std::string SanitizeText(std::string text, std::size_t maxLength = 100)
{
    for (char& c : text)
    {
        unsigned char const u = static_cast<unsigned char>(c);
        if (c == '|' || c == '\t' || u < 0x20)
            c = ' ';
    }

    if (text.size() > maxLength)
        text.resize(maxLength);
    return text;
}

uint32 TypeModifierPercent(Element attack, Element defense)
{
    if (attack == Element::Fire)
    {
        if (defense == Element::Nature) return 125;
        if (defense == Element::Earth || defense == Element::Water) return 85;
    }
    else if (attack == Element::Water)
    {
        if (defense == Element::Fire) return 125;
        if (defense == Element::Earth) return 120;
        if (defense == Element::Nature || defense == Element::Storm) return 85;
    }
    else if (attack == Element::Nature)
    {
        if (defense == Element::Water) return 125;
        if (defense == Element::Earth) return 115;
        if (defense == Element::Fire) return 85;
    }
    else if (attack == Element::Earth)
    {
        if (defense == Element::Storm) return 125;
        if (defense == Element::Fire) return 115;
        if (defense == Element::Water || defense == Element::Nature) return 85;
    }
    else if (attack == Element::Storm)
    {
        if (defense == Element::Water) return 120;
        if (defense == Element::Fire) return 110;
        if (defense == Element::Earth) return 85;
    }
    return 100;
}

} // namespace

class PocketPalsMgr
{
public:
    static PocketPalsMgr* Instance()
    {
        static PocketPalsMgr instance;
        return &instance;
    }

    void LoadConfig(bool reload)
    {
        bool const wasEnabled = _config.Enabled;
        _config.Enabled = sConfigMgr->GetOption<bool>("PocketPals.Enable", true);
        _config.PvPEnabled = sConfigMgr->GetOption<bool>("PocketPals.PvP.Enable", true);
        _config.Debug = sConfigMgr->GetOption<bool>("PocketPals.Debug", false);
        _config.StartingCaptureSeals = std::min<uint32>(1000, sConfigMgr->GetOption<uint32>("PocketPals.StartingCaptureSeals", 5));
        _config.MaxLevel = std::clamp<uint32>(sConfigMgr->GetOption<uint32>("PocketPals.MaxLevel", MAX_PAL_LEVEL), 1, MAX_PAL_LEVEL);
        _config.WildCooldownMs = std::clamp<uint32>(sConfigMgr->GetOption<uint32>("PocketPals.WildCooldownMs", 5000), 1000, 60000);
        _config.InviteTimeoutSeconds = std::clamp<uint32>(sConfigMgr->GetOption<uint32>("PocketPals.InviteTimeoutSeconds", 30), 10, 120);
        _config.TurnTimeoutSeconds = std::clamp<uint32>(sConfigMgr->GetOption<uint32>("PocketPals.TurnTimeoutSeconds", 15), 10, 120);
        _config.MaxMissedPvPTurns = std::clamp<uint32>(sConfigMgr->GetOption<uint32>("PocketPals.MaxMissedPvPTurns", 3), 1, 10);
        _config.ChallengeDistance = std::clamp<float>(sConfigMgr->GetOption<float>("PocketPals.ChallengeDistance", 30.0f), 5.0f, 100.0f);
        _config.CaptureBaseChance = std::clamp<uint32>(sConfigMgr->GetOption<uint32>("PocketPals.CaptureBaseChance", 20), 0, 100);
        _config.CaptureMissingHealthBonus = std::clamp<uint32>(sConfigMgr->GetOption<uint32>("PocketPals.CaptureMissingHealthBonus", 65), 0, 100);
        _config.CaptureLevelPenalty = std::clamp<uint32>(sConfigMgr->GetOption<uint32>("PocketPals.CaptureLevelPenalty", 5), 0, 25);
        _config.BaseMana = std::clamp<uint32>(sConfigMgr->GetOption<uint32>("PocketPals.BaseMana", 40), 1, 500);
        _config.ManaPerLevel = std::clamp<uint32>(sConfigMgr->GetOption<uint32>("PocketPals.ManaPerLevel", 4), 0, 50);
        _config.FlailPower = std::clamp<uint32>(sConfigMgr->GetOption<uint32>("PocketPals.FlailPower", 16), 1, 100);
        _config.FlailRecoilPercent = std::clamp<uint32>(sConfigMgr->GetOption<uint32>("PocketPals.FlailRecoilPercent", 9), 1, 50);

        LOG_INFO(LOG_CATEGORY, "PocketPals config {}. Enabled={}, PvP={}, MaxLevel={}, TurnTimeout={}s.",
            reload ? "reloaded" : "loaded", _config.Enabled, _config.PvPEnabled, _config.MaxLevel, _config.TurnTimeoutSeconds);

        if (reload && wasEnabled && !_config.Enabled)
        {
            // Finish from a stable id list because FinishBattle erases both the
            // battle and its participant indexes. Disabling is administrative,
            // so neither PvE nor PvP participants receive a competitive result.
            std::vector<uint32> battleIds;
            battleIds.reserve(_battles.size());
            for (auto const& pair : _battles)
                battleIds.push_back(pair.first);
            for (uint32 battleId : battleIds)
                FinishBattle(battleId, Side::A, true, false, true);
        }
    }

    void OnStartup()
    {
        LOG_INFO(LOG_CATEGORY, "PocketPals loaded with {} species, {} moves, and {} trainer ranks.", SPECIES.size(), MOVES.size(), TRAINERS.size());
    }

    bool HandleAddonMessage(Player* player, std::string_view payload)
    {
        if (!player)
            return true;

        if (payload.size() > MAX_PAYLOAD_LENGTH)
        {
            SendError(player, 0, "SIZE", "PBAT1 payload exceeds 230 characters.");
            return true;
        }

        std::vector<std::string_view> const fields = Split(payload);
        if (fields.size() < 2)
        {
            SendError(player, 0, "FORMAT", "Malformed PBAT1 request.");
            return true;
        }

        uint32 requestId = 0;
        if (!ParseUInt32(fields[1], requestId))
        {
            SendError(player, 0, "REQUEST", "Request id must be numeric.");
            return true;
        }

        PlayerRuntime& runtime = GetRuntime(player);
        std::string_view const opcode = fields[0];

        if (_config.Debug)
            LOG_DEBUG(LOG_CATEGORY, "PBAT1 opcode={} guid={} request={}.", opcode,
                player->GetGUID().GetCounter(), requestId);

        if (opcode == "HELLO")
        {
            if (fields.size() != 2)
            {
                SendError(player, requestId, "FORMAT", "HELLO expects no arguments.");
                return true;
            }

            LoadProfile(player, runtime);
            runtime.Hello = true;
            runtime.LastRequestId = requestId;
            // Q advertises identity-checked queued move replacement, B explicit
            // branching-evolution targets, S the five-Pal team/swap contract,
            // and R persistent resources plus out-of-battle recovery.
            Battle* battle = FindActiveBattleForPlayer(player->GetGUID());
            if (!_config.Enabled && battle)
            {
                // Defensive recovery for any battle that escaped a disabled
                // config transition (for example, unusual startup ordering).
                uint32 const battleId = battle->Id;
                FinishBattle(battleId, Side::A, true, false, true);
                battle = nullptr;
            }

            char const* const features = !_config.Enabled ? "-" : (_config.PvPEnabled ? "WTPELSIVQBSR" : "WTELSIVQBSR");
            // The fifth field is backward-compatible and lets reconnecting or
            // zoning clients distinguish authoritative idle state from a BEGIN
            // packet that has merely not arrived yet.
            Send(player, Acore::StringFormat("HELLO|{}|{}|{}|{}", requestId, uint32(PROTOCOL_VERSION),
                features, battle ? battle->Id : 0));

            if (_config.Enabled && battle)
            {
                Send(player, Acore::StringFormat("BEGIN|{}|{}|{}", battle->Id, ModeToken(battle->Mode), battle->Revision));
                SendStateAndTurn(player, *battle);
            }
            return true;
        }

        if (!_config.Enabled)
        {
            SendError(player, requestId, "DISABLED", "PocketPals is disabled on this server.");
            return true;
        }

        if (!runtime.Hello)
        {
            SendError(player, requestId, "HELLO", "Send HELLO before other requests.");
            return true;
        }

        if (requestId <= runtime.LastRequestId)
        {
            SendError(player, requestId, "REPLAY", "Request id was already used.");
            return true;
        }
        runtime.LastRequestId = requestId;

        if (opcode == "PROFILE")
        {
            if (fields.size() != 2)
                SendError(player, requestId, "FORMAT", "PROFILE expects no arguments.");
            else
                SendProfile(player, runtime, requestId);
            return true;
        }

        if (opcode == "POTIONS")
        {
            if (fields.size() != 2 && fields.size() != 3)
                SendError(player, requestId, "FORMAT", "POTIONS expects an optional owned species.");
            else
                SendPotions(player, runtime, requestId, fields.size() == 3 ? fields[2] : std::string_view{});
            return true;
        }

        if (opcode == "POTIONUSE")
        {
            uint32 itemEntry = 0;
            if (fields.size() != 4 || !ParseUInt32(fields[3], itemEntry))
                SendError(player, requestId, "FORMAT", "POTIONUSE expects species and item entry.");
            else
                UsePotionOutsideBattle(player, runtime, requestId, fields[2], itemEntry);
            return true;
        }

        if (opcode == "STARTER")
        {
            if (fields.size() != 3)
                SendError(player, requestId, "FORMAT", "STARTER expects a species id.");
            else
                ChooseStarter(player, runtime, requestId, fields[2]);
            return true;
        }

        if (opcode == "ACTIVE")
        {
            if (fields.size() != 3)
                SendError(player, requestId, "FORMAT", "ACTIVE expects a species id.");
            else
                SetActive(player, runtime, requestId, fields[2]);
            return true;
        }

        if (opcode == "TEAMSET")
        {
            uint32 slot = 0;
            if (fields.size() != 4 || !ParseUInt32(fields[2], slot) || slot < 1 || slot > TEAM_SIZE)
                SendError(player, requestId, "FORMAT", "TEAMSET expects a team slot from 1 through 5 and a species.");
            else
                SetTeamSlot(player, runtime, requestId, uint8(slot), fields[3]);
            return true;
        }

        if (opcode == "EVOLVE")
        {
            if (fields.size() != 3 && fields.size() != 4)
                SendError(player, requestId, "FORMAT", "EVOLVE expects a base species and optional target form.");
            else
                EvolvePet(player, runtime, requestId, fields[2], fields.size() == 4 ? fields[3] : std::string_view{});
            return true;
        }

        if (opcode == "EQUIP")
        {
            uint32 itemEntry = 0;
            if (fields.size() != 5 || !ParseUInt32(fields[4], itemEntry))
                SendError(player, requestId, "FORMAT", "EQUIP expects species, slot, and item entry.");
            else
                EquipItem(player, runtime, requestId, fields[2], fields[3], itemEntry);
            return true;
        }

        if (opcode == "GEARITEMS")
        {
            if (fields.size() != 4)
                SendError(player, requestId, "FORMAT", "GEARITEMS expects species and slot.");
            else
                SendEquipmentItems(player, runtime, requestId, fields[2], fields[3]);
            return true;
        }

        if (opcode == "LEARN")
        {
            uint32 slot = 0;
            bool const identityChecked = fields.size() == 6;
            std::size_t const slotField = identityChecked ? 4 : 3;
            if ((fields.size() != 4 && !identityChecked) || !ParseUInt32(fields[slotField], slot) || slot > MOVE_SLOT_COUNT)
                SendError(player, requestId, "FORMAT",
                    "LEARN expects species and slot, or species, offered move, slot, and displayed old move.");
            else
                ResolvePendingLearn(player, runtime, requestId, fields[2], uint8(slot),
                    identityChecked ? fields[3] : std::string_view{},
                    identityChecked ? fields[5] : std::string_view{}, identityChecked);
            return true;
        }

        if (opcode == "START")
        {
            if (fields.size() == 3 && fields[2] == "WILD")
                StartWild(player, runtime, requestId);
            else if (fields.size() == 4 && fields[2] == "TRAINER")
            {
                uint32 rank = 0;
                if (!ParseUInt32(fields[3], rank) || rank < 1 || rank > TRAINER_COUNT)
                    SendError(player, requestId, "RANK", "Trainer rank must be 1 through 15.");
                else
                    StartTrainer(player, runtime, requestId, uint8(rank));
            }
            else
                SendError(player, requestId, "FORMAT", "START expects WILD or TRAINER and a rank.");
            return true;
        }

        if (opcode == "CHALLENGE")
        {
            if (fields.size() != 2)
                SendError(player, requestId, "FORMAT", "CHALLENGE expects no arguments.");
            else
                CreateChallenge(player, runtime, requestId);
            return true;
        }

        if (opcode == "ACCEPT" || opcode == "DECLINE")
        {
            uint32 inviteId = 0;
            if (fields.size() != 3 || !ParseUInt32(fields[2], inviteId))
                SendError(player, requestId, "FORMAT", "Challenge response requires a numeric offer id.");
            else if (opcode == "ACCEPT")
                AcceptChallenge(player, runtime, requestId, inviteId);
            else
                DeclineChallenge(player, requestId, inviteId);
            return true;
        }

        if (opcode == "ACT")
        {
            HandleAction(player, runtime, requestId, fields);
            return true;
        }

        if (opcode == "FORFEIT")
        {
            HandleForfeit(player, requestId, fields);
            return true;
        }

        if (opcode == "SYNC")
        {
            uint32 battleId = 0;
            if (fields.size() != 3 || !ParseUInt32(fields[2], battleId))
                SendError(player, requestId, "FORMAT", "SYNC requires a numeric battle id.");
            else
                SyncBattle(player, requestId, battleId);
            return true;
        }

        SendError(player, requestId, "OPCODE", "Unknown PBAT1 request.");
        return true;
    }

    void Update(uint32 diff)
    {
        _updateAccumulator += diff;
        if (_updateAccumulator < 500)
            return;
        _updateAccumulator = 0;

        uint32 const now = NowMs();

        std::vector<uint32> expiredInvites;
        for (auto const& pair : _invites)
            if (DeadlineReached(now, pair.second.ExpiresMs))
                expiredInvites.push_back(pair.first);

        for (uint32 inviteId : expiredInvites)
        {
            auto itr = _invites.find(inviteId);
            if (itr == _invites.end())
                continue;

            if (Player* challenger = FindPlayer(itr->second.Challenger))
                SendError(challenger, 0, "EXPIRED", "PocketPals challenge expired.");
            if (Player* target = FindPlayer(itr->second.Target))
                SendError(target, 0, "EXPIRED", "PocketPals challenge expired.");
            _invites.erase(itr);
        }

        struct TimeoutWork
        {
            uint32 BattleId;
            uint8 Kind;
        };
        std::vector<TimeoutWork> work;

        for (auto const& pair : _battles)
        {
            Battle const& battle = pair.second;
            if (battle.Mode != BattleMode::PvP)
            {
                if (battle.AutoResolveAtMs && DeadlineReached(now, battle.AutoResolveAtMs))
                    work.push_back({ battle.Id, 5 });
                else if (battle.TurnDeadlineMs && DeadlineReached(now, battle.TurnDeadlineMs))
                    work.push_back({ battle.Id, 4 });
                continue;
            }

            Player* playerA = FindPlayer(battle.PlayerA);
            Player* playerB = FindPlayer(battle.PlayerB);
            bool const validA = IsPvPParticipantValid(playerA);
            bool const validB = IsPvPParticipantValid(playerB);

            if (!validA && !validB)
                work.push_back({ battle.Id, 3 });
            else if (!validA)
                work.push_back({ battle.Id, 1 });
            else if (!validB)
                work.push_back({ battle.Id, 2 });
            else if (battle.AutoResolveAtMs && DeadlineReached(now, battle.AutoResolveAtMs))
                work.push_back({ battle.Id, 5 });
            else if (battle.TurnDeadlineMs && DeadlineReached(now, battle.TurnDeadlineMs))
                work.push_back({ battle.Id, 4 });
        }

        for (TimeoutWork const& item : work)
        {
            auto itr = _battles.find(item.BattleId);
            if (itr == _battles.end())
                continue;

            if (item.Kind == 1)
                FinishBattle(item.BattleId, Side::B, false, true, false);
            else if (item.Kind == 2)
                FinishBattle(item.BattleId, Side::A, false, true, false);
            else if (item.Kind == 3)
                FinishBattle(item.BattleId, Side::A, true, false, false);
            else if (item.Kind == 4)
                HandleTurnTimeout(item.BattleId);
            else
                ResolveRound(item.BattleId);
        }
    }

    void AbortForPlayer(Player* player, bool interruptPvE)
    {
        if (!player)
            return;

        Battle const* activeBattle = FindActiveBattleForPlayer(player->GetGUID());
        if (!activeBattle)
            return;

        // FinishBattle removes the live battle before persistence and outbound
        // messages, so do not retain a pointer into _battles across the call.
        uint32 const battleId = activeBattle->Id;
        BattleMode const mode = activeBattle->Mode;
        Side const playerSide = activeBattle->PlayerA == player->GetGUID() ? Side::A : Side::B;
        if (mode == BattleMode::PvP)
            FinishBattle(battleId, OtherSide(playerSide), false, true, false);
        else if (interruptPvE)
            FinishBattle(battleId, Side::A, true, false, true);
        else
            FinishBattle(battleId, Side::B, false, true, false);
    }

    void OnLogout(Player* player)
    {
        if (!player)
            return;

        AbortForPlayer(player, false);
        uint32 const guid = player->GetGUID().GetCounter();
        _players.erase(guid);

        for (auto itr = _invites.begin(); itr != _invites.end();)
        {
            if (itr->second.Challenger == player->GetGUID() || itr->second.Target == player->GetGUID())
                itr = _invites.erase(itr);
            else
                ++itr;
        }
    }

    void OnInnkeeperHello(Player* player)
    {
        if (!_config.Enabled || !player)
            return;

        if (FindActiveBattleForPlayer(player->GetGUID()))
        {
            ChatHandler(player->GetSession()).SendNotification(
                "Finish the current PocketPals battle before resting your team.");
            return;
        }

        PlayerRuntime& runtime = GetRuntime(player);
        LoadProfile(player, runtime);
        if (runtime.Data.Pets.empty())
            return;

        uint32 restored = 0;
        uint32 reviveBlocked = 0;
        uint32 longestReviveSeconds = 0;
        CharacterDatabaseTransaction transaction = CharacterDatabase.BeginTransaction();
        for (auto& pair : runtime.Data.Pets)
        {
            PetRecord& pet = pair.second;
            Combatant const unit = BuildCombatant(pet);
            uint32 const reviveSeconds = unit.Health == 0 ? ReviveSecondsRemaining(pet.ReviveAvailableAt) : 0;
            if (reviveSeconds)
            {
                ++reviveBlocked;
                longestReviveSeconds = std::max(longestReviveSeconds, reviveSeconds);
                continue;
            }
            bool const changed = !pet.ResourcesInitialized || pet.Health != unit.MaxHealth || pet.Mana != unit.MaxMana;
            pet.Health = unit.MaxHealth;
            pet.Mana = unit.MaxMana;
            pet.ReviveAvailableAt = 0;
            pet.ResourcesInitialized = true;
            if (changed)
                ++restored;
            // Resting changes only persistent resources. Avoid rewriting every
            // move and equipment row when a collector opens innkeeper gossip.
            AppendPet(transaction, runtime.Data.Guid, pet);
        }
        CharacterDatabase.CommitTransaction(transaction);

        if (reviveBlocked)
        {
            std::string const message = Acore::StringFormat(
                "The innkeeper restored {} PocketPal(s); {} fainted Pal(s) still need up to {} before revival.",
                restored, reviveBlocked, ReviveCooldownText(longestReviveSeconds));
            ChatHandler(player->GetSession()).SendNotification(message.c_str());
        }
        else
        {
            ChatHandler(player->GetSession()).SendNotification(restored ?
                "Your PocketPals rested at the inn and recovered all HP and MP." :
                "Your PocketPals are already fully rested.");
        }
        if (runtime.Hello)
        {
            Send(player, Acore::StringFormat("RECOVERED|0|INNKEEPER|{}|{}|{}",
                restored, reviveBlocked, longestReviveSeconds));
            SendProfile(player, runtime, 0);
        }
    }

private:
    RuntimeConfig _config;
    std::unordered_map<uint32, PlayerRuntime> _players;
    std::unordered_map<uint32, Battle> _battles;
    std::unordered_map<uint32, uint32> _battleByPlayer;
    std::unordered_map<uint32, ChallengeInvite> _invites;
    uint32 _nextBattleId = 100000;
    uint32 _nextInviteId = 1000;
    uint32 _updateAccumulator = 0;

    PocketPalsMgr() = default;

    static Side OtherSide(Side side)
    {
        return side == Side::A ? Side::B : Side::A;
    }

    static Player* FindPlayer(ObjectGuid guid)
    {
        return guid.IsEmpty() ? nullptr : ObjectAccessor::FindConnectedPlayer(guid);
    }

    Battle* FindActiveBattleForPlayer(ObjectGuid guid)
    {
        if (guid.IsEmpty())
            return nullptr;

        uint32 const playerId = guid.GetCounter();
        auto mappedItr = _battleByPlayer.find(playerId);
        if (mappedItr != _battleByPlayer.end())
        {
            auto battleItr = _battles.find(mappedItr->second);
            if (battleItr != _battles.end() && IsParticipant(battleItr->second, guid))
                return &battleItr->second;

            LOG_WARN(LOG_CATEGORY, "Removing stale PocketPals player battle index guid={} battle={}.",
                playerId, mappedItr->second);
            _battleByPlayer.erase(mappedItr);
        }

        // Recover an orphaned reverse index instead of allowing a duplicate
        // battle to start and leaving the original battle alive indefinitely.
        for (auto& pair : _battles)
        {
            if (!IsParticipant(pair.second, guid))
                continue;

            LOG_WARN(LOG_CATEGORY, "Recovering missing PocketPals player battle index guid={} battle={}.",
                playerId, pair.first);
            _battleByPlayer[playerId] = pair.first;
            return &pair.second;
        }

        return nullptr;
    }

    static bool IsPvPParticipantValid(Player const* player)
    {
        return player && player->IsInWorld() && player->IsAlive() && !player->IsInCombat();
    }

    bool HasPendingInvite(ObjectGuid guid) const
    {
        for (auto const& pair : _invites)
            if (!DeadlineReached(NowMs(), pair.second.ExpiresMs) &&
                (pair.second.Challenger == guid || pair.second.Target == guid))
                return true;
        return false;
    }

    PlayerRuntime& GetRuntime(Player* player)
    {
        uint32 const guid = player->GetGUID().GetCounter();
        PlayerRuntime& runtime = _players[guid];
        runtime.Data.Guid = guid;
        return runtime;
    }

    void LoadProfile(Player* player, PlayerRuntime& runtime)
    {
        if (runtime.Loaded)
            return;

        uint32 const guid = player->GetGUID().GetCounter();
        runtime.Data = Profile{};
        runtime.Data.Guid = guid;
        runtime.Data.CaptureSeals = _config.StartingCaptureSeals;
        runtime.Data.TrainerRank = 1;

        bool profileFound = false;
        if (QueryResult result = CharacterDatabase.Query(
            "SELECT active_species, wins, losses, captures, capture_seals, trainer_rank "
            "FROM mod_pocket_pals_profile WHERE guid = {}", guid))
        {
            Field* fields = result->Fetch();
            runtime.Data.ActiveSpecies = SpeciesId(fields[0].Get<uint8>());
            runtime.Data.Wins = fields[1].Get<uint32>();
            runtime.Data.Losses = fields[2].Get<uint32>();
            runtime.Data.Captures = fields[3].Get<uint32>();
            runtime.Data.CaptureSeals = fields[4].Get<uint32>();
            runtime.Data.TrainerRank = std::clamp<uint8>(fields[5].Get<uint8>(), 1, TRAINER_COUNT);
            profileFound = true;
        }

        bool repairedPetState = false;
        if (QueryResult result = CharacterDatabase.Query(
            "SELECT species, level, xp, form_species, current_health, current_mana, revive_available_at "
            "FROM mod_pocket_pals_pet WHERE guid = {} ORDER BY species", guid))
        {
            do
            {
                Field* fields = result->Fetch();
                SpeciesId const speciesId = SpeciesId(fields[0].Get<uint8>());
                if (!FindSpecies(speciesId))
                    continue;

                PetRecord pet;
                pet.Species = speciesId;
                uint32 const storedLevel = fields[1].Get<uint8>();
                pet.Level = uint8(std::clamp<uint32>(storedLevel, 1, _config.MaxLevel));
                pet.Experience = fields[2].Get<uint32>();
                SpeciesId const storedForm = SpeciesId(fields[3].Get<uint8>());
                if (IsEvolutionFormForCollection(speciesId, storedForm))
                    pet.FormSpecies = storedForm;
                else if (storedForm != SpeciesId::None)
                    repairedPetState = true;
                if (!fields[4].IsNull() && !fields[5].IsNull())
                {
                    pet.Health = fields[4].Get<uint32>();
                    pet.Mana = fields[5].Get<uint32>();
                    pet.ReviveAvailableAt = fields[6].Get<uint32>();
                    pet.ResourcesInitialized = true;
                    if (pet.Health == 0 && !pet.ReviveAvailableAt)
                    {
                        pet.ReviveAvailableAt = NowSeconds() + REVIVE_COOLDOWN_SECONDS;
                        repairedPetState = true;
                    }
                    else if (pet.Health > 0 && pet.ReviveAvailableAt)
                    {
                        pet.ReviveAvailableAt = 0;
                        repairedPetState = true;
                    }
                }
                if (storedLevel != pet.Level)
                {
                    pet.Experience = 0;
                    repairedPetState = true;
                }
                runtime.Data.Pets[uint8(speciesId)] = pet;
            }
            while (result->NextRow());
        }

        if (QueryResult result = CharacterDatabase.Query(
            "SELECT species, slot, move_id FROM mod_pocket_pals_pet_move WHERE guid = {} ORDER BY species, slot", guid))
        {
            do
            {
                Field* fields = result->Fetch();
                uint8 const species = fields[0].Get<uint8>();
                uint8 const slot = fields[1].Get<uint8>();
                MoveId const moveId = fields[2].Get<uint16>();
                auto petItr = runtime.Data.Pets.find(species);
                if (petItr != runtime.Data.Pets.end() && slot >= 1 && slot <= MOVE_SLOT_COUNT && FindMove(moveId))
                {
                    petItr->second.Moves[slot - 1] = moveId;
                    petItr->second.OfferedMoves[moveId] = true;
                }
            }
            while (result->NextRow());
        }

        if (QueryResult result = CharacterDatabase.Query(
            "SELECT species, move_id FROM mod_pocket_pals_pet_unlock WHERE guid = {} ORDER BY species, move_id", guid))
        {
            do
            {
                Field* fields = result->Fetch();
                uint8 const species = fields[0].Get<uint8>();
                MoveId const moveId = fields[1].Get<uint16>();
                auto petItr = runtime.Data.Pets.find(species);
                if (petItr != runtime.Data.Pets.end() && FindMove(moveId))
                    petItr->second.OfferedMoves[moveId] = true;
            }
            while (result->NextRow());
        }

        if (QueryResult result = CharacterDatabase.Query(
            "SELECT species, slot, item_entry FROM mod_pocket_pals_pet_equipment WHERE guid = {} ORDER BY species, slot", guid))
        {
            do
            {
                Field* fields = result->Fetch();
                uint8 const species = fields[0].Get<uint8>();
                uint8 const slot = fields[1].Get<uint8>();
                uint32 const itemEntry = fields[2].Get<uint32>();
                auto petItr = runtime.Data.Pets.find(species);
                EquipmentDef const* item = FindEquipment(itemEntry);
                if (petItr != runtime.Data.Pets.end() && item && slot == uint8(item->Slot) && slot >= 1 && slot <= EQUIPMENT_SLOT_COUNT)
                    petItr->second.Equipment[slot - 1] = itemEntry;
            }
            while (result->NextRow());
        }

        if (QueryResult result = CharacterDatabase.Query(
            "SELECT species, move_id, learn_level FROM mod_pocket_pals_pending_move "
            "WHERE guid = {} ORDER BY species, queue_order", guid))
        {
            do
            {
                Field* fields = result->Fetch();
                PendingLearn pending;
                pending.Species = SpeciesId(fields[0].Get<uint8>());
                pending.MoveId = fields[1].Get<uint16>();
                uint32 const storedLearnLevel = fields[2].Get<uint8>();
                pending.LearnLevel = uint8(std::clamp<uint32>(storedLearnLevel, 1, _config.MaxLevel));
                auto petItr = runtime.Data.Pets.find(uint8(pending.Species));
                if (petItr != runtime.Data.Pets.end() && FindMove(pending.MoveId))
                {
                    PetRecord& pet = petItr->second;
                    bool const alreadyKnown = std::find(pet.Moves.begin(), pet.Moves.end(), pending.MoveId) != pet.Moves.end();
                    bool const alreadyQueued = std::any_of(runtime.Data.PendingMoves.begin(), runtime.Data.PendingMoves.end(),
                        [&pending](PendingLearn const& queued)
                        {
                            return queued.Species == pending.Species && queued.MoveId == pending.MoveId;
                        });
                    pet.OfferedMoves[pending.MoveId] = true;
                    if (!alreadyKnown && !alreadyQueued)
                        runtime.Data.PendingMoves.push_back(pending);
                    else
                        repairedPetState = true;
                    if (storedLearnLevel != pending.LearnLevel)
                        repairedPetState = true;
                }
            }
            while (result->NextRow());
        }

        std::array<bool, 256> teamSpeciesSeen{};
        if (QueryResult result = CharacterDatabase.Query(
            "SELECT slot, species FROM mod_pocket_pals_team WHERE guid = {} ORDER BY slot", guid))
        {
            do
            {
                Field* fields = result->Fetch();
                uint8 const slot = fields[0].Get<uint8>();
                SpeciesId const species = SpeciesId(fields[1].Get<uint8>());
                uint8 const speciesKey = uint8(species);
                if (slot < 1 || slot > TEAM_SIZE || species == SpeciesId::None ||
                    runtime.Data.Pets.find(speciesKey) == runtime.Data.Pets.end() || teamSpeciesSeen[speciesKey])
                {
                    repairedPetState = true;
                    continue;
                }
                runtime.Data.Team[slot - 1] = species;
                teamSpeciesSeen[speciesKey] = true;
            }
            while (result->NextRow());
        }

        for (auto& pair : runtime.Data.Pets)
        {
            PetRecord& pet = pair.second;
            bool const hasStoredMove = std::any_of(pet.Moves.begin(), pet.Moves.end(),
                [](MoveId moveId) { return moveId != 0; });
            if (!hasStoredMove && uint8(pet.Species) <= uint8(SpeciesId::Voltuff))
            {
                SeedLegacyMoves(pet);
                repairedPetState = true;
            }
            if (InitializePetMoves(runtime.Data, pet))
                repairedPetState = true;
        }

        if (runtime.Data.ActiveSpecies != SpeciesId::None &&
            runtime.Data.Pets.find(uint8(runtime.Data.ActiveSpecies)) == runtime.Data.Pets.end())
        {
            runtime.Data.ActiveSpecies = SpeciesId::None;
        }

        if (runtime.Data.ActiveSpecies == SpeciesId::None && !runtime.Data.Pets.empty())
            runtime.Data.ActiveSpecies = runtime.Data.Pets.begin()->second.Species;

        // Existing profiles predate teams. Seed their lead from active_species,
        // then fill remaining positions in stable collection order. Gaps in a
        // saved team are preserved after the first load so players control it.
        bool const hadStoredTeam = std::any_of(runtime.Data.Team.begin(), runtime.Data.Team.end(),
            [](SpeciesId species) { return species != SpeciesId::None; });
        if (!hadStoredTeam && runtime.Data.ActiveSpecies != SpeciesId::None)
        {
            runtime.Data.Team[0] = runtime.Data.ActiveSpecies;
            teamSpeciesSeen[uint8(runtime.Data.ActiveSpecies)] = true;
            uint8 slot = 1;
            for (auto const& pair : runtime.Data.Pets)
            {
                SpeciesId const species = pair.second.Species;
                if (teamSpeciesSeen[uint8(species)] || slot >= TEAM_SIZE)
                    continue;
                runtime.Data.Team[slot++] = species;
                teamSpeciesSeen[uint8(species)] = true;
            }
            repairedPetState = true;
        }
        else if (hadStoredTeam)
        {
            // Compact a damaged/gapped team without changing its relative order.
            std::array<SpeciesId, TEAM_SIZE> compact{};
            uint8 slot = 0;
            for (SpeciesId species : runtime.Data.Team)
                if (species != SpeciesId::None)
                    compact[slot++] = species;
            if (compact != runtime.Data.Team)
            {
                runtime.Data.Team = compact;
                repairedPetState = true;
            }
            for (SpeciesId species : runtime.Data.Team)
                if (species != SpeciesId::None)
                    teamSpeciesSeen[uint8(species)] = true;
            for (auto const& pair : runtime.Data.Pets)
            {
                if (teamSpeciesSeen[pair.first])
                    continue;
                auto empty = std::find(runtime.Data.Team.begin(), runtime.Data.Team.end(), SpeciesId::None);
                if (empty == runtime.Data.Team.end())
                    break;
                *empty = pair.second.Species;
                teamSpeciesSeen[pair.first] = true;
                repairedPetState = true;
            }
        }

        runtime.Data.ActiveSpecies = runtime.Data.Team[0];

        runtime.Loaded = true;

        if (!profileFound && !runtime.Data.Pets.empty())
            SaveProfile(runtime.Data);
        if (repairedPetState)
        {
            SaveProfile(runtime.Data);
            for (auto const& pair : runtime.Data.Pets)
                SavePetState(runtime.Data, pair.second);
        }
    }

    void AppendProfile(CharacterDatabaseTransaction const& transaction, Profile const& profile)
    {
        transaction->Append(
            "INSERT INTO mod_pocket_pals_profile "
            "(guid, active_species, wins, losses, captures, capture_seals, trainer_rank) "
            "VALUES ({}, {}, {}, {}, {}, {}, {}) "
            "ON DUPLICATE KEY UPDATE active_species=VALUES(active_species), wins=VALUES(wins), "
            "losses=VALUES(losses), captures=VALUES(captures), capture_seals=VALUES(capture_seals), "
            "trainer_rank=VALUES(trainer_rank)",
            profile.Guid, uint32(profile.ActiveSpecies), profile.Wins, profile.Losses,
            profile.Captures, profile.CaptureSeals, uint32(profile.TrainerRank));
    }

    void AppendTeam(CharacterDatabaseTransaction const& transaction, Profile const& profile)
    {
        transaction->Append("DELETE FROM mod_pocket_pals_team WHERE guid = {}", profile.Guid);
        std::array<bool, 256> insertedSpecies{};
        for (uint8 slot = 0; slot < TEAM_SIZE; ++slot)
        {
            SpeciesId const species = profile.Team[slot];
            if (species == SpeciesId::None)
                continue;

            uint8 const speciesKey = uint8(species);
            if (profile.Pets.find(speciesKey) == profile.Pets.end())
            {
                LOG_ERROR(LOG_CATEGORY,
                    "Skipping invalid PocketPals team row guid={} slot={} species={}: the owned-pet parent is missing.",
                    profile.Guid, uint32(slot + 1), uint32(species));
                continue;
            }
            if (insertedSpecies[speciesKey])
            {
                LOG_ERROR(LOG_CATEGORY,
                    "Skipping duplicate PocketPals team row guid={} slot={} species={}.",
                    profile.Guid, uint32(slot + 1), uint32(species));
                continue;
            }
            insertedSpecies[speciesKey] = true;

            // Any newly owned pet must be appended to this transaction before
            // AppendTeam. InnoDB checks the child FK immediately, not at commit.
            transaction->Append(
                "INSERT INTO mod_pocket_pals_team (guid, slot, species) VALUES ({}, {}, {})",
                profile.Guid, uint32(slot + 1), uint32(species));
        }
    }

    void AppendPet(CharacterDatabaseTransaction const& transaction, uint32 guid, PetRecord const& pet)
    {
        if (pet.ResourcesInitialized)
        {
            transaction->Append(
                "INSERT INTO mod_pocket_pals_pet "
                "(guid, species, level, xp, form_species, current_health, current_mana, revive_available_at) "
                "VALUES ({}, {}, {}, {}, {}, {}, {}, {}) "
                "ON DUPLICATE KEY UPDATE level=VALUES(level), xp=VALUES(xp), form_species=VALUES(form_species), "
                "current_health=VALUES(current_health), current_mana=VALUES(current_mana), "
                "revive_available_at=VALUES(revive_available_at)",
                guid, uint32(pet.Species), uint32(pet.Level), pet.Experience, uint32(pet.FormSpecies),
                pet.Health, pet.Mana, pet.ReviveAvailableAt);
        }
        else
        {
            transaction->Append(
                "INSERT INTO mod_pocket_pals_pet "
                "(guid, species, level, xp, form_species, current_health, current_mana, revive_available_at) "
                "VALUES ({}, {}, {}, {}, {}, NULL, NULL, 0) "
                "ON DUPLICATE KEY UPDATE level=VALUES(level), xp=VALUES(xp), form_species=VALUES(form_species), "
                "current_health=NULL, current_mana=NULL, revive_available_at=0",
                guid, uint32(pet.Species), uint32(pet.Level), pet.Experience, uint32(pet.FormSpecies));
        }
    }

    void AppendPetState(CharacterDatabaseTransaction const& transaction, Profile const& profile, PetRecord const& pet)
    {
        AppendPet(transaction, profile.Guid, pet);
        transaction->Append("DELETE FROM mod_pocket_pals_pet_move WHERE guid = {} AND species = {}",
            profile.Guid, uint32(pet.Species));
        for (uint8 slot = 0; slot < MOVE_SLOT_COUNT; ++slot)
        {
            if (!pet.Moves[slot])
                continue;
            transaction->Append(
                "INSERT INTO mod_pocket_pals_pet_move (guid, species, slot, move_id) VALUES ({}, {}, {}, {})",
                profile.Guid, uint32(pet.Species), uint32(slot + 1), uint32(pet.Moves[slot]));
        }

        transaction->Append("DELETE FROM mod_pocket_pals_pet_equipment WHERE guid = {} AND species = {}",
            profile.Guid, uint32(pet.Species));
        for (uint8 slot = 0; slot < EQUIPMENT_SLOT_COUNT; ++slot)
        {
            if (!pet.Equipment[slot])
                continue;
            transaction->Append(
                "INSERT INTO mod_pocket_pals_pet_equipment (guid, species, slot, item_entry) VALUES ({}, {}, {}, {})",
                profile.Guid, uint32(pet.Species), uint32(slot + 1), pet.Equipment[slot]);
        }

        transaction->Append("DELETE FROM mod_pocket_pals_pet_unlock WHERE guid = {} AND species = {}",
            profile.Guid, uint32(pet.Species));
        for (uint16 moveId = 1; moveId < pet.OfferedMoves.size(); ++moveId)
        {
            if (!pet.OfferedMoves[moveId] || !FindMove(moveId))
                continue;
            transaction->Append(
                "INSERT INTO mod_pocket_pals_pet_unlock (guid, species, move_id) VALUES ({}, {}, {})",
                profile.Guid, uint32(pet.Species), uint32(moveId));
        }

        transaction->Append("DELETE FROM mod_pocket_pals_pending_move WHERE guid = {} AND species = {}",
            profile.Guid, uint32(pet.Species));
        uint8 queueOrder = 0;
        for (PendingLearn const& pending : profile.PendingMoves)
        {
            if (pending.Species != pet.Species)
                continue;
            transaction->Append(
                "INSERT INTO mod_pocket_pals_pending_move "
                "(guid, species, queue_order, move_id, learn_level) VALUES ({}, {}, {}, {}, {})",
                profile.Guid, uint32(pending.Species), uint32(++queueOrder), uint32(pending.MoveId), uint32(pending.LearnLevel));
        }
    }

    void SaveProfile(Profile const& profile)
    {
        CharacterDatabaseTransaction transaction = CharacterDatabase.BeginTransaction();
        AppendProfile(transaction, profile);
        AppendTeam(transaction, profile);
        CharacterDatabase.CommitTransaction(transaction);
    }

    void SaveProfileAndPet(Profile const& profile, PetRecord const& pet)
    {
        CharacterDatabaseTransaction transaction = CharacterDatabase.BeginTransaction();
        AppendProfile(transaction, profile);
        AppendPetState(transaction, profile, pet);
        AppendTeam(transaction, profile);
        CharacterDatabase.CommitTransaction(transaction);
    }

    void SavePetState(Profile const& profile, PetRecord const& pet)
    {
        CharacterDatabaseTransaction transaction = CharacterDatabase.BeginTransaction();
        AppendPetState(transaction, profile, pet);
        CharacterDatabase.CommitTransaction(transaction);
    }

    void Send(Player* player, std::string const& payload) const
    {
        if (!player || !player->GetSession())
            return;

        if (payload.size() > MAX_PAYLOAD_LENGTH)
        {
            LOG_ERROR(LOG_CATEGORY, "Refusing oversized PBAT1 server payload ({} bytes): {}", payload.size(), payload.substr(0, 80));
            return;
        }

        std::string const message = std::string(ADDON_PREFIX) + "\t" + payload;
        WorldPacket packet;
        ChatHandler::BuildChatPacket(packet, CHAT_MSG_WHISPER, LANG_ADDON, player, player, message);
        player->GetSession()->SendPacket(&packet);
    }

    void SendError(Player* player, uint32 requestId, std::string const& code, std::string const& text) const
    {
        Send(player, Acore::StringFormat("ERR|{}|{}|{}", requestId, SanitizeText(code, 20), SanitizeText(text, 150)));
    }

    void SendProfile(Player* player, PlayerRuntime const& runtime, uint32 requestId) const
    {
        Profile const& profile = runtime.Data;
        Send(player, Acore::StringFormat("PROFILE|{}|{}|{}|{}|{}|{}|{}|{}|{}",
            requestId, SpeciesToken(profile.ActiveSpecies), profile.Wins, profile.Losses,
            profile.Captures, profile.CaptureSeals, uint32(profile.TrainerRank), profile.Pets.size(), profile.PendingMoves.size()));

        for (auto const& pair : profile.Pets)
        {
            PetRecord const& pet = pair.second;
            Combatant const unit = BuildCombatant(pet);
            SpeciesId const evolutionSource = EffectiveSpecies(pet);
            uint8 const evolutionLevel = MinimumEvolutionLevel(evolutionSource);
            bool canEvolve = false;
            for (EvolutionDef const& evolution : EVOLUTIONS)
                if (evolution.Base == evolutionSource && pet.Level >= evolution.RequiredLevel)
                    canEvolve = true;
            Send(player, Acore::StringFormat("PET|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}", requestId,
                SpeciesToken(pet.Species), uint32(pet.Level), pet.Experience,
                SpeciesToken(EffectiveSpecies(pet)), canEvolve ? 1 : 0,
                uint32(evolutionLevel), unit.Health, unit.MaxHealth, unit.Mana, unit.MaxMana,
                unit.Health == 0 ? ReviveSecondsRemaining(pet.ReviveAvailableAt) : 0));
            for (EvolutionDef const& evolution : EVOLUTIONS)
            {
                if (evolution.Base != evolutionSource)
                    continue;
                bool const eligible = pet.Level >= evolution.RequiredLevel;
                Send(player, Acore::StringFormat("EVOCHOICE|{}|{}|{}|{}|{}", requestId,
                    SpeciesToken(pet.Species), SpeciesToken(evolution.Evolved),
                    uint32(evolution.RequiredLevel), eligible ? 1 : 0));
            }
            Send(player, Acore::StringFormat("MOVES|{}|{}|{}|{}|{}|{}", requestId,
                SpeciesToken(pet.Species), MoveToken(pet.Moves[0]), MoveToken(pet.Moves[1]),
                MoveToken(pet.Moves[2]), MoveToken(pet.Moves[3])));
            for (uint8 slot = 0; slot < EQUIPMENT_SLOT_COUNT; ++slot)
                Send(player, Acore::StringFormat("GEAR|{}|{}|{}|{}|{}", requestId,
                    SpeciesToken(pet.Species), EquipmentSlotToken(EquipmentSlot(slot + 1)), pet.Equipment[slot],
                    EquipmentSummary(pet.Equipment[slot])));
        }

        for (uint8 slot = 0; slot < TEAM_SIZE; ++slot)
            Send(player, Acore::StringFormat("TEAM|{}|{}|{}", requestId, uint32(slot + 1),
                SpeciesToken(profile.Team[slot])));


        for (PendingLearn const& pending : profile.PendingMoves)
            Send(player, Acore::StringFormat("LEARN|{}|{}|{}|{}", requestId,
                SpeciesToken(pending.Species), MoveToken(pending.MoveId), uint32(pending.LearnLevel)));
    }

    uint32 CountCarriedItem(Player* player, uint32 itemEntry) const
    {
        if (!player || !itemEntry)
            return 0;

        uint32 count = 0;
        for (uint8 slot = INVENTORY_SLOT_ITEM_START; slot < INVENTORY_SLOT_ITEM_END; ++slot)
            if (Item* item = player->GetItemByPos(INVENTORY_SLOT_BAG_0, slot))
                if (!item->IsInTrade() && item->GetEntry() == itemEntry)
                    count += item->GetCount();

        for (uint8 bagSlot = INVENTORY_SLOT_BAG_START; bagSlot < INVENTORY_SLOT_BAG_END; ++bagSlot)
        {
            Bag* bag = player->GetBagByPos(bagSlot);
            if (!bag)
                continue;
            for (uint32 slot = 0; slot < bag->GetBagSize(); ++slot)
                if (Item* item = player->GetItemByPos(bagSlot, slot))
                    if (!item->IsInTrade() && item->GetEntry() == itemEntry)
                        count += item->GetCount();
        }
        return count;
    }

    Item* FindCarriedItem(Player* player, uint32 itemEntry) const
    {
        if (!player || !itemEntry)
            return nullptr;

        for (uint8 slot = INVENTORY_SLOT_ITEM_START; slot < INVENTORY_SLOT_ITEM_END; ++slot)
            if (Item* item = player->GetItemByPos(INVENTORY_SLOT_BAG_0, slot))
                if (!item->IsInTrade() && item->GetEntry() == itemEntry)
                    return item;

        for (uint8 bagSlot = INVENTORY_SLOT_BAG_START; bagSlot < INVENTORY_SLOT_BAG_END; ++bagSlot)
        {
            Bag* bag = player->GetBagByPos(bagSlot);
            if (!bag)
                continue;
            for (uint32 slot = 0; slot < bag->GetBagSize(); ++slot)
                if (Item* item = player->GetItemByPos(bagSlot, slot))
                    if (!item->IsInTrade() && item->GetEntry() == itemEntry)
                        return item;
        }
        return nullptr;
    }

    bool ConsumeCarriedItem(Player* player, uint32 itemEntry) const
    {
        Item* item = FindCarriedItem(player, itemEntry);
        if (!item)
            return false;
        uint32 count = 1;
        player->DestroyItemCount(item, count, true);
        return count == 0;
    }

    uint8 RequiredPotionLevel(PotionDef const& potion) const
    {
        if (ItemTemplate const* item = sObjectMgr->GetItemTemplate(potion.ItemId))
            return uint8(std::clamp<uint32>(std::max<uint32>(1, item->RequiredLevel), 1, MAX_PAL_LEVEL));
        return potion.FallbackRequiredLevel;
    }

    struct PotionPreview
    {
        uint32 HealthReceived = 0;
        uint32 ManaReceived = 0;
        uint32 HealthWasted = 0;
        uint32 ManaWasted = 0;

        bool HasRestoration() const { return HealthReceived || ManaReceived; }
    };

    static PotionPreview PreviewPotion(Combatant const& unit, PotionDef const& potion)
    {
        PotionPreview preview;
        uint32 const missingHealth = unit.MaxHealth > unit.Health ? unit.MaxHealth - unit.Health : 0;
        uint32 const missingMana = unit.MaxMana > unit.Mana ? unit.MaxMana - unit.Mana : 0;
        preview.HealthReceived = std::min<uint32>(potion.Health, missingHealth);
        preview.ManaReceived = std::min<uint32>(potion.Mana, missingMana);
        preview.HealthWasted = uint32(potion.Health) - preview.HealthReceived;
        preview.ManaWasted = uint32(potion.Mana) - preview.ManaReceived;
        return preview;
    }

    static bool CanPotionRestore(Combatant const& unit, PotionDef const& potion)
    {
        return PreviewPotion(unit, potion).HasRestoration();
    }

    void SendPotions(Player* player, PlayerRuntime const& runtime, uint32 requestId,
        std::string_view requestedSpecies = {})
    {
        SpeciesId targetSpecies = runtime.Data.ActiveSpecies;
        if (!requestedSpecies.empty())
        {
            SpeciesDef const* requested = FindSpecies(requestedSpecies);
            if (!requested)
            {
                SendError(player, requestId, "SPECIES", "That PocketPal species is unknown.");
                return;
            }
            targetSpecies = requested->Id;
        }

        auto petItr = runtime.Data.Pets.find(uint8(targetSpecies));
        if (petItr == runtime.Data.Pets.end())
        {
            SendError(player, requestId, "OWNERSHIP", "Choose an owned PocketPal before selecting a potion.");
            return;
        }

        Combatant const* battleUnit = nullptr;
        if (Battle const* battle = FindActiveBattleForPlayer(player->GetGUID()))
        {
            battleUnit = battle->PlayerA == player->GetGUID() ? &battle->UnitA : &battle->UnitB;
            if (!requestedSpecies.empty() && battleUnit->CollectionSpecies != targetSpecies)
            {
                SendError(player, requestId, "ACTIVE", "Only the active battling PocketPal can use an item.");
                return;
            }
        }

        Combatant const profileUnit = battleUnit ? Combatant{} : BuildCombatant(petItr->second);
        Combatant const& previewUnit = battleUnit ? *battleUnit : profileUnit;
        uint8 const petLevel = previewUnit.Level;
        uint32 const reviveSeconds = previewUnit.Health == 0 ?
            ReviveSecondsRemaining(previewUnit.ReviveAvailableAt) : 0;
        if (reviveSeconds)
        {
            SendError(player, requestId, "REVIVE_COOLDOWN", Acore::StringFormat(
                "That PocketPal can be revived in {}.", ReviveCooldownText(reviveSeconds)));
            return;
        }

        auto sendPotion = [&](PotionDef const& potion)
        {
            if (previewUnit.Health == 0 && !potion.Health)
                return;
            uint8 const requiredLevel = RequiredPotionLevel(potion);
            PotionPreview const preview = PreviewPotion(previewUnit, potion);
            if (petLevel < requiredLevel || !preview.HasRestoration())
                return;
            uint32 const count = CountCarriedItem(player, potion.ItemId);
            if (!count)
                return;
            char const kind = potion.Health && potion.Mana ? 'R' : (potion.Health ? 'H' : 'M');
            // hp/mp are base values; the final four fields are this battle state's actual
            // restoration and unavoidable overfill, calculated by the authoritative server.
            Send(player, Acore::StringFormat("POTION|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}", requestId,
                potion.ItemId, kind, uint32(potion.Health), uint32(potion.Mana), count, uint32(requiredLevel),
                preview.HealthReceived, preview.ManaReceived, preview.HealthWasted, preview.ManaWasted));
        };
        for (PotionDef const& potion : HEALTH_POTIONS) sendPotion(potion);
        for (PotionDef const& potion : MANA_POTIONS) sendPotion(potion);
        for (PotionDef const& potion : REJUVENATION_POTIONS) sendPotion(potion);
        Send(player, Acore::StringFormat("POTIONS_END|{}", requestId));
    }

    void UsePotionOutsideBattle(Player* player, PlayerRuntime& runtime, uint32 requestId,
        std::string_view speciesToken, uint32 itemEntry)
    {
        if (FindActiveBattleForPlayer(player->GetGUID()))
        {
            SendError(player, requestId, "BUSY", "Use the battle item buttons while a PocketPals battle is active.");
            return;
        }

        SpeciesDef const* species = FindSpecies(speciesToken);
        auto petItr = species ? runtime.Data.Pets.find(uint8(species->Id)) : runtime.Data.Pets.end();
        if (!species || petItr == runtime.Data.Pets.end())
        {
            SendError(player, requestId, "OWNERSHIP", "That PocketPal is not in your collection.");
            return;
        }

        PotionDef const* potion = FindPotion(itemEntry);
        if (!potion || !sObjectMgr->GetItemTemplate(itemEntry))
        {
            SendError(player, requestId, "ITEM", "That item is not a supported PocketPals potion.");
            return;
        }

        PetRecord& pet = petItr->second;
        Combatant unit = BuildCombatant(pet);
        uint32 const reviveSeconds = unit.Health == 0 ? ReviveSecondsRemaining(pet.ReviveAvailableAt) : 0;
        if (reviveSeconds)
        {
            SendError(player, requestId, "REVIVE_COOLDOWN", Acore::StringFormat(
                "That PocketPal can be revived in {}.", ReviveCooldownText(reviveSeconds)));
            return;
        }
        if (unit.Health == 0 && !potion->Health)
        {
            SendError(player, requestId, "REVIVE_ITEM", "A fainted PocketPal requires a health-restoring potion.");
            return;
        }
        if (unit.Level < RequiredPotionLevel(*potion))
        {
            SendError(player, requestId, "LEVEL", Acore::StringFormat(
                "That PocketPal must reach level {} to use this potion.", uint32(RequiredPotionLevel(*potion))));
            return;
        }

        PotionPreview const preview = PreviewPotion(unit, *potion);
        if (!preview.HasRestoration())
        {
            SendError(player, requestId, "NO_EFFECT", "That PocketPal's matching resources are already full.");
            return;
        }
        if (!ConsumeCarriedItem(player, itemEntry))
        {
            SendError(player, requestId, "ITEM", "The selected potion is no longer in your carried inventory.");
            return;
        }

        unit.Health += preview.HealthReceived;
        unit.Mana += preview.ManaReceived;
        pet.Health = unit.Health;
        pet.Mana = unit.Mana;
        if (pet.Health > 0)
            pet.ReviveAvailableAt = 0;
        pet.ResourcesInitialized = true;
        SavePetState(runtime.Data, pet);

        Send(player, Acore::StringFormat("RECOVERED|{}|POTION|{}|{}|{}|{}|{}|{}|{}|{}",
            requestId, SpeciesToken(pet.Species), itemEntry, preview.HealthReceived, preview.ManaReceived,
            unit.Health, unit.MaxHealth, unit.Mana, unit.MaxMana));
        SendProfile(player, runtime, requestId);
    }

    void SendEquipmentItems(Player* player, PlayerRuntime const& runtime, uint32 requestId,
        std::string_view speciesToken, std::string_view slotToken) const
    {
        SpeciesDef const* species = FindSpecies(speciesToken);
        EquipmentSlot const slot = ParseEquipmentSlot(slotToken);
        if (!species || runtime.Data.Pets.find(uint8(species->Id)) == runtime.Data.Pets.end())
        {
            SendError(player, requestId, "OWNERSHIP", "That PocketPal is not in your collection.");
            return;
        }
        if (uint8(slot) < 1 || uint8(slot) > EQUIPMENT_SLOT_COUNT)
        {
            SendError(player, requestId, "SLOT", "Equipment slot must be CHARM, GUARD, or RELIC.");
            return;
        }

        for (EquipmentDef const& item : EQUIPMENT)
        {
            if (item.Slot != slot)
                continue;
            uint32 const count = CountCarriedItem(player, item.ItemId);
            if (!count)
                continue;
            Send(player, Acore::StringFormat("GEARITEM|{}|{}|{}|{}|{}|{}|{}", requestId,
                species->Token, EquipmentSlotToken(slot), item.ItemId, count, uint32(item.RequiredLevel),
                EquipmentSummary(item.ItemId)));
        }
        Send(player, Acore::StringFormat("GEARITEMS_END|{}", requestId));
    }

    void EquipItem(Player* player, PlayerRuntime& runtime, uint32 requestId, std::string_view speciesToken,
        std::string_view slotToken, uint32 itemEntry)
    {
        if (FindActiveBattleForPlayer(player->GetGUID()))
        {
            SendError(player, requestId, "BUSY", "PocketPal equipment cannot change during battle.");
            return;
        }

        SpeciesDef const* species = FindSpecies(speciesToken);
        auto petItr = species ? runtime.Data.Pets.find(uint8(species->Id)) : runtime.Data.Pets.end();
        if (!species || petItr == runtime.Data.Pets.end())
        {
            SendError(player, requestId, "OWNERSHIP", "That PocketPal is not in your collection.");
            return;
        }

        EquipmentSlot const requestedSlot = ParseEquipmentSlot(slotToken);
        EquipmentDef const* item = FindEquipment(itemEntry);
        if (!item || requestedSlot != item->Slot)
        {
            SendError(player, requestId, "ITEM", "That item is not valid for the selected PocketPal slot.");
            return;
        }
        if (!sObjectMgr->GetItemTemplate(itemEntry))
        {
            SendError(player, requestId, "ITEM", "That equipment item does not exist on this server.");
            return;
        }
        if (petItr->second.Level < item->RequiredLevel)
        {
            SendError(player, requestId, "LEVEL", "That PocketPal is not high enough level for this imprint.");
            return;
        }
        if (petItr->second.Equipment[uint8(item->Slot) - 1] == itemEntry)
        {
            SendError(player, requestId, "UNCHANGED", "That exact item is already imprinted in this slot; no item was consumed.");
            return;
        }
        if (!ConsumeCarriedItem(player, itemEntry))
        {
            SendError(player, requestId, "ITEM", "The selected item is not in your carried inventory.");
            return;
        }

        PetRecord& pet = petItr->second;
        Combatant const beforeEquipment = BuildCombatant(pet);
        pet.Equipment[uint8(item->Slot) - 1] = itemEntry;
        PreserveResourceDeficits(pet, beforeEquipment);
        SavePetState(runtime.Data, pet);
        Send(player, Acore::StringFormat("OK|{}|EQUIP", requestId));
        SendProfile(player, runtime, requestId);
    }

    void ResolvePendingLearn(Player* player, PlayerRuntime& runtime, uint32 requestId,
        std::string_view speciesToken, uint8 replacementSlot, std::string_view offeredMoveToken,
        std::string_view displayedOldMoveToken, bool identityChecked)
    {
        if (FindActiveBattleForPlayer(player->GetGUID()))
        {
            SendError(player, requestId, "BUSY", "Moves cannot change during battle.");
            return;
        }

        SpeciesDef const* species = FindSpecies(speciesToken);
        auto petItr = species ? runtime.Data.Pets.find(uint8(species->Id)) : runtime.Data.Pets.end();
        if (!species || petItr == runtime.Data.Pets.end())
        {
            SendError(player, requestId, "OWNERSHIP", "That PocketPal is not in your collection.");
            return;
        }

        auto pendingItr = std::find_if(runtime.Data.PendingMoves.begin(), runtime.Data.PendingMoves.end(),
            [species](PendingLearn const& pending) { return pending.Species == species->Id; });
        if (pendingItr == runtime.Data.PendingMoves.end())
        {
            SendError(player, requestId, "LEARN", "That PocketPal has no pending move choice.");
            return;
        }

        if (std::find(petItr->second.Moves.begin(), petItr->second.Moves.end(), pendingItr->MoveId) !=
            petItr->second.Moves.end())
        {
            // A pre-existing/manual DB inconsistency must not permanently block
            // battles. The move is already learned, so discard only the stale
            // offer and return the authoritative queue and loadout.
            runtime.Data.PendingMoves.erase(pendingItr);
            SavePetState(runtime.Data, petItr->second);
            SendError(player, requestId, "STALE_LEARN",
                "That move was already known. The stale offer was removed.");
            SendProfile(player, runtime, requestId);
            return;
        }

        if (identityChecked)
        {
            MoveDef const* offeredMove = FindMove(offeredMoveToken);
            if (!offeredMove || offeredMove->Id != pendingItr->MoveId)
            {
                SendError(player, requestId, "STALE_LEARN",
                    "That move offer changed. The current choice has been refreshed.");
                SendProfile(player, runtime, requestId);
                return;
            }
        }

        if (replacementSlot)
        {
            if (identityChecked)
            {
                MoveDef const* displayedOldMove = FindMove(displayedOldMoveToken);
                MoveId const currentMove = petItr->second.Moves[replacementSlot - 1];
                if (!displayedOldMove || displayedOldMove->Id != currentMove)
                {
                    SendError(player, requestId, "STALE_LEARN",
                        "That move slot changed. The current choice has been refreshed.");
                    SendProfile(player, runtime, requestId);
                    return;
                }
            }
            petItr->second.Moves[replacementSlot - 1] = pendingItr->MoveId;
        }
        runtime.Data.PendingMoves.erase(pendingItr);
        SavePetState(runtime.Data, petItr->second);
        Send(player, Acore::StringFormat("OK|{}|LEARN", requestId));
        SendProfile(player, runtime, requestId);
    }

    bool PetKnowsMove(PetRecord const& pet, MoveId moveId) const
    {
        return std::find(pet.Moves.begin(), pet.Moves.end(), moveId) != pet.Moves.end();
    }

    void SeedLegacyMoves(PetRecord& pet)
    {
        switch (pet.Species)
        {
            case SpeciesId::Lavapup:  pet.Moves = {{ 1, 2, 11, 14 }}; break;
            case SpeciesId::Brookfin: pet.Moves = {{ 4, 3, 13, 5 }}; break;
            case SpeciesId::Mossbite: pet.Moves = {{ 5, 6, 11, 7 }}; break;
            case SpeciesId::Pebblit:  pet.Moves = {{ 7, 8, 11, 12 }}; break;
            case SpeciesId::Voltuff:  pet.Moves = {{ 9, 10, 11, 12 }}; break;
            default: return;
        }

        for (MoveId moveId : pet.Moves)
            pet.OfferedMoves[moveId] = true;
    }

    bool OfferLearnedMove(Profile& profile, PetRecord& pet, MoveId moveId, uint8 learnLevel)
    {
        if (!moveId || !FindMove(moveId) || pet.OfferedMoves[moveId])
            return false;
        pet.OfferedMoves[moveId] = true;
        if (PetKnowsMove(pet, moveId))
            return true;
        for (PendingLearn const& pending : profile.PendingMoves)
            if (pending.Species == pet.Species && pending.MoveId == moveId)
                return true;

        auto emptySlot = std::find(pet.Moves.begin(), pet.Moves.end(), uint8(0));
        if (emptySlot != pet.Moves.end())
            *emptySlot = moveId;
        else
            profile.PendingMoves.push_back({ pet.Species, moveId, learnLevel });
        return true;
    }

    bool InitializePetMoves(Profile& profile, PetRecord& pet)
    {
        bool changed = false;
        SpeciesId const learnsetSpecies = EffectiveSpecies(pet);
        for (LearnsetEntry const& entry : LEARNSETS)
            if (entry.Species == learnsetSpecies && entry.Level <= pet.Level)
                changed = OfferLearnedMove(profile, pet, entry.MoveId, entry.Level) || changed;
        return changed;
    }

    void InitializeCapturedMoves(Profile& profile, PetRecord& pet)
    {
        // A wild opponent fights with its newest four eligible moves. Preserve that exact loadout
        // when it is captured, and record every older eligible move as already considered so a
        // high-level capture cannot immediately produce a backlog of obsolete learn prompts.
        profile.PendingMoves.erase(std::remove_if(profile.PendingMoves.begin(), profile.PendingMoves.end(),
            [&pet](PendingLearn const& pending) { return pending.Species == pet.Species; }), profile.PendingMoves.end());
        pet.Moves.fill(0);

        std::vector<MoveId> eligible;
        eligible.reserve(8);
        for (LearnsetEntry const& entry : LEARNSETS)
        {
            if (entry.Species != pet.Species || entry.Level > pet.Level)
                continue;
            pet.OfferedMoves[entry.MoveId] = true;
            eligible.push_back(entry.MoveId);
        }

        std::size_t const start = eligible.size() > MOVE_SLOT_COUNT ? eligible.size() - MOVE_SLOT_COUNT : 0;
        for (std::size_t index = start; index < eligible.size(); ++index)
            pet.Moves[index - start] = eligible[index];
    }

    bool OfferMovesForLevelRange(Profile& profile, PetRecord& pet, uint8 oldLevel, uint8 newLevel)
    {
        bool changed = false;
        SpeciesId const learnsetSpecies = EffectiveSpecies(pet);
        for (LearnsetEntry const& entry : LEARNSETS)
            if (entry.Species == learnsetSpecies && entry.Level > oldLevel && entry.Level <= newLevel)
                changed = OfferLearnedMove(profile, pet, entry.MoveId, entry.Level) || changed;
        return changed;
    }

    void EvolvePet(Player* player, PlayerRuntime& runtime, uint32 requestId,
        std::string_view baseToken, std::string_view targetToken)
    {
        if (FindActiveBattleForPlayer(player->GetGUID()))
        {
            SendError(player, requestId, "BUSY", "A PocketPal cannot evolve during battle.");
            return;
        }

        SpeciesDef const* collectionSpecies = FindSpecies(baseToken);
        auto petItr = collectionSpecies ? runtime.Data.Pets.find(uint8(collectionSpecies->Id)) : runtime.Data.Pets.end();
        if (!collectionSpecies || petItr == runtime.Data.Pets.end())
        {
            SendError(player, requestId, "EVOLUTION", "That PocketPal is not in your collection.");
            return;
        }

        PetRecord& pet = petItr->second;
        SpeciesId const evolutionSource = EffectiveSpecies(pet);
        EvolutionDef const* evolution = nullptr;
        if (!targetToken.empty())
        {
            if (SpeciesDef const* targetSpecies = FindSpecies(targetToken))
                evolution = FindEvolution(evolutionSource, targetSpecies->Id);
        }
        else if (EvolutionChoiceCount(evolutionSource) == 1)
            evolution = FindEvolution(evolutionSource);

        if (!evolution)
        {
            if (targetToken.empty() && EvolutionChoiceCount(evolutionSource) > 1)
                SendError(player, requestId, "CHOICE", "Choose one of this PocketPal's evolution forms.");
            else
                SendError(player, requestId, "EVOLUTION", "That PocketPal cannot evolve into that form.");
            return;
        }

        if (pet.Level < evolution->RequiredLevel)
        {
            SendError(player, requestId, "LEVEL", Acore::StringFormat(
                "That PocketPal must reach level {} before evolving.", uint32(evolution->RequiredLevel)));
            return;
        }
        if (std::any_of(runtime.Data.PendingMoves.begin(), runtime.Data.PendingMoves.end(),
            [&pet](PendingLearn const& pending) { return pending.Species == pet.Species; }))
        {
            SendError(player, requestId, "LEARN", "Resolve this PocketPal's pending move choice before evolving.");
            return;
        }

        SpeciesId const previousForm = EffectiveSpecies(pet);
        Combatant const beforeEvolution = BuildCombatant(pet);
        pet.FormSpecies = evolution->Evolved;
        PreserveResourceDeficits(pet, beforeEvolution);
        OfferLearnedMove(runtime.Data, pet, evolution->SignatureMove, evolution->RequiredLevel);
        // A player may postpone evolution past later learnset milestones. Catch
        // up only the evolved-form moves crossed after the evolution level;
        // the ordinary offered-move ledger prevents duplicates and the normal
        // pending queue preserves the four-move replacement choice.
        OfferMovesForLevelRange(runtime.Data, pet, evolution->RequiredLevel, pet.Level);
        SavePetState(runtime.Data, pet);

        Send(player, Acore::StringFormat("EVOLVED|{}|{}|{}|{}|{}", requestId,
            SpeciesToken(pet.Species), SpeciesToken(previousForm), SpeciesToken(pet.FormSpecies), uint32(pet.Level)));
        SendProfile(player, runtime, requestId);
    }

    bool CanStartBattle(Player* player, PlayerRuntime const& runtime, uint32 requestId)
    {
        if (!player->IsAlive())
        {
            SendError(player, requestId, "DEAD", "You cannot battle while dead.");
            return false;
        }
        if (player->IsInCombat())
        {
            SendError(player, requestId, "COMBAT", "Leave normal combat before starting PocketPals.");
            return false;
        }
        if (FindActiveBattleForPlayer(player->GetGUID()))
        {
            SendError(player, requestId, "BUSY", "You are already in a PocketPals battle.");
            return false;
        }
        if (!runtime.Data.PendingMoves.empty())
        {
            SendError(player, requestId, "LEARN", "Resolve pending PocketPal move choices before battling.");
            return false;
        }
        if (runtime.Data.Team[0] == SpeciesId::None || runtime.Data.ActiveSpecies != runtime.Data.Team[0] ||
            runtime.Data.Pets.find(uint8(runtime.Data.ActiveSpecies)) == runtime.Data.Pets.end())
        {
            SendError(player, requestId, "ACTIVE", "Place an owned PocketPal in team slot 1 first.");
            return false;
        }
        PetRecord const& lead = runtime.Data.Pets.at(uint8(runtime.Data.ActiveSpecies));
        if (BuildCombatant(lead).Health == 0)
        {
            uint32 const reviveSeconds = ReviveSecondsRemaining(lead.ReviveAvailableAt);
            if (reviveSeconds)
            {
                SendError(player, requestId, "FAINTED", Acore::StringFormat(
                    "Your lead PocketPal has fainted and can be revived in {}. Move a conscious Pal to team slot 1.",
                    ReviveCooldownText(reviveSeconds)));
            }
            else
            {
                SendError(player, requestId, "FAINTED",
                    "Your lead PocketPal has fainted and is ready to revive. Use a health potion, visit an innkeeper, or move a conscious Pal to slot 1.");
            }
            return false;
        }
        return true;
    }

    void ChooseStarter(Player* player, PlayerRuntime& runtime, uint32 requestId, std::string_view token)
    {
        SpeciesDef const* species = FindSpecies(token);
        if (!species || uint8(species->Id) > uint8(SpeciesId::Voltuff))
        {
            SendError(player, requestId, "SPECIES", "Choose one of the five starter PocketPals.");
            return;
        }
        if (!runtime.Data.Pets.empty())
        {
            SendError(player, requestId, "STARTER", "A starter has already been claimed.");
            return;
        }

        PetRecord pet;
        pet.Species = species->Id;
        pet.Level = 1;
        runtime.Data.Pets[uint8(pet.Species)] = pet;
        runtime.Data.ActiveSpecies = pet.Species;
        runtime.Data.Team[0] = pet.Species;
        PetRecord& storedPet = runtime.Data.Pets.at(uint8(pet.Species));
        InitializePetMoves(runtime.Data, storedPet);
        Combatant const starter = BuildCombatant(storedPet);
        storedPet.Health = starter.MaxHealth;
        storedPet.Mana = starter.MaxMana;
        storedPet.ResourcesInitialized = true;
        SaveProfileAndPet(runtime.Data, storedPet);

        Send(player, Acore::StringFormat("OK|{}|STARTER", requestId));
        SendProfile(player, runtime, requestId);
    }

    void SetActive(Player* player, PlayerRuntime& runtime, uint32 requestId, std::string_view token)
    {
        if (FindActiveBattleForPlayer(player->GetGUID()))
        {
            SendError(player, requestId, "BUSY", "Active PocketPal cannot change during battle.");
            return;
        }

        SpeciesDef const* species = FindSpecies(token);
        if (!species || runtime.Data.Pets.find(uint8(species->Id)) == runtime.Data.Pets.end())
        {
            SendError(player, requestId, "OWNERSHIP", "That PocketPal is not in your collection.");
            return;
        }

        // ACTIVE remains a compatibility alias for changing the lead. If the
        // requested Pal is already elsewhere in the team, swap positions so a
        // species can never occupy two slots.
        uint8 existing = TEAM_SIZE;
        for (uint8 slot = 0; slot < TEAM_SIZE; ++slot)
            if (runtime.Data.Team[slot] == species->Id)
                existing = slot;
        if (existing < TEAM_SIZE)
            std::swap(runtime.Data.Team[0], runtime.Data.Team[existing]);
        else
            runtime.Data.Team[0] = species->Id;
        runtime.Data.ActiveSpecies = runtime.Data.Team[0];
        SaveProfile(runtime.Data);
        Send(player, Acore::StringFormat("OK|{}|ACTIVE", requestId));
        SendProfile(player, runtime, requestId);
    }

    void SetTeamSlot(Player* player, PlayerRuntime& runtime, uint32 requestId, uint8 oneBasedSlot, std::string_view token)
    {
        if (FindActiveBattleForPlayer(player->GetGUID()))
        {
            SendError(player, requestId, "BUSY", "The PocketPals team cannot be edited during battle.");
            return;
        }

        SpeciesDef const* species = FindSpecies(token);
        if (!species || runtime.Data.Pets.find(uint8(species->Id)) == runtime.Data.Pets.end())
        {
            SendError(player, requestId, "OWNERSHIP", "That PocketPal is not in your collection.");
            return;
        }

        uint8 const destination = oneBasedSlot - 1;
        uint8 existing = TEAM_SIZE;
        for (uint8 slot = 0; slot < TEAM_SIZE; ++slot)
            if (runtime.Data.Team[slot] == species->Id)
                existing = slot;

        if (existing < TEAM_SIZE)
            std::swap(runtime.Data.Team[destination], runtime.Data.Team[existing]);
        else
            runtime.Data.Team[destination] = species->Id;

        // Keep the team contiguous. Assigning into an empty slot never creates
        // an invisible hole, and the lead remains the legacy active_species.
        std::array<SpeciesId, TEAM_SIZE> compact{};
        uint8 next = 0;
        for (SpeciesId teamSpecies : runtime.Data.Team)
            if (teamSpecies != SpeciesId::None)
                compact[next++] = teamSpecies;
        runtime.Data.Team = compact;
        runtime.Data.ActiveSpecies = runtime.Data.Team[0];
        SaveProfile(runtime.Data);
        Send(player, Acore::StringFormat("OK|{}|TEAMSET", requestId));
        SendProfile(player, runtime, requestId);
    }

    void ApplyEquipmentBonuses(Combatant& unit, PetRecord const& pet) const
    {
        for (uint32 itemEntry : pet.Equipment)
        {
            switch (itemEntry)
            {
                case 3300: unit.AccuracyBonus += 3; unit.CriticalBonus += 3; break;
                case 5134: unit.Speed += 5; break;
                case 4582: unit.Speed += 10; break;
                case 1288: unit.PoisonChanceBonus += 5; break;
                case 5637: unit.Attack += 8; break;
                case 8165: unit.Defense += 10; unit.PeriodicReduction = std::max<uint8>(unit.PeriodicReduction, 10); break;
                case 8170: unit.MaxHealth += 35; unit.Health += 35; break;
                case 15415: unit.Defense += 15; unit.FreezeDurationReduction += 1; break;
                case 15417: unit.Attack += 10; unit.Speed += 5; break;
                case 15416: unit.Defense += 12; unit.EquipmentImmunity = MajorStatus::Burn; break;
                case 19767: unit.MaxHealth += 45; unit.Health += 45; unit.Speed += 8; break;
                case 7068: unit.BonusElement = Element::Fire; unit.ElementDamageBonus = 10; unit.BurnChanceBonus += 5; break;
                case 7070: unit.BonusElement = Element::Water; unit.ElementDamageBonus = 10; unit.HealingBonus += 10; break;
                case 7075: unit.BonusElement = Element::Earth; unit.ElementDamageBonus = 10; unit.ShieldReduction = 42; break;
                case 7082: unit.BonusElement = Element::Storm; unit.ElementDamageBonus = 10; unit.ParalysisChanceBonus += 5; break;
                case 19726: unit.BonusElement = Element::Nature; unit.ElementDamageBonus = 10; unit.DrainBonus += 15; break;
                case 37700: unit.BonusElement = Element::Storm; unit.ElementDamageBonus = 15; break;
                case 37701: unit.BonusElement = Element::Earth; unit.ElementDamageBonus = 15; break;
                case 37702: unit.BonusElement = Element::Fire; unit.ElementDamageBonus = 15; break;
                case 37704: unit.BonusElement = Element::Nature; unit.ElementDamageBonus = 15; break;
                case 37705: unit.BonusElement = Element::Water; unit.ElementDamageBonus = 15; break;
                default: break;
            }
        }
    }

    // New expansion families use the same battle primitives as the original
    // roster, but combine them through explicit profiles. Keeping these values
    // on Combatant makes server and Practice-mode parity straightforward while
    // avoiding another species-ID conditional at every combat hook.
    static void ApplySpeciesPassive(Combatant& unit)
    {
        switch (unit.Ability)
        {
            case Passive::MoonlitStep:
                unit.FirstRoundSpeedBonus = 15; unit.AccuracyBonus += 5; break;
            case Passive::CinderScales:
                unit.PhysicalReduction = 10; unit.BonusElement = Element::Fire; unit.ElementDamageBonus = 8; break;
            case Passive::Plagueborn:
                unit.Immunity = MajorStatus::Poison; unit.PoisonChanceBonus += 5; break;
            case Passive::CoastalArmor:
                unit.PhysicalReduction = 10; unit.StatusResistance += 5; break;
            case Passive::NetherAttunement:
                unit.ManaOnSpecialHit = 2; unit.SpecialDamageBonus = 5; break;
            case Passive::SporeSymbiosis:
                unit.HealingBonus += 5; unit.RecoveryDivisor = 40; unit.RecoveryBlockedByPoison = true; break;
            case Passive::FelRush:
                unit.PhysicalDamageBonus = 10; unit.SpeedBonus = 5; break;
            case Passive::FrostHide:
                unit.Immunity = MajorStatus::Freeze; unit.Defense = unit.Defense * 108 / 100; break;
            case Passive::RunicWard:
                unit.NegativeDurationReduction += 1; unit.ShieldReduction = std::max<uint8>(unit.ShieldReduction, 40); break;
            case Passive::RestlessDead:
                unit.Immunity = MajorStatus::Sleep; unit.DrainBonus += 10; break;
            case Passive::AstralPredator:
                unit.SpeedBonus = 15; unit.ConditionalTargetStatus = MajorStatus::Sleep; unit.ConditionalDamageBonus = 20; break;
            case Passive::Shadowmeld:
                unit.SpeedBonus = 10; unit.FirstDamageGuardAvailable = true; break;
            case Passive::ObsidianCore:
                unit.PhysicalReduction = 20; unit.ContactStatus = MajorStatus::Burn; unit.ContactStatusChance = 15; break;
            case Passive::DragonfireInstinct:
                unit.BonusElement = Element::Fire; unit.ElementDamageBonus = 20; unit.SpeedBonus = 10; break;
            case Passive::BlightSovereign:
                unit.Immunity = MajorStatus::Poison; unit.ConditionalTargetStatus = MajorStatus::Poison;
                unit.ConditionalDamageBonus = 25; unit.ContactStatus = MajorStatus::Poison; unit.ContactStatusChance = 20; break;
            case Passive::CarrionRenewal:
                unit.DrainBonus += 25; unit.PeriodicReduction = std::max<uint8>(unit.PeriodicReduction, 20); break;
            case Passive::AbyssalPlate:
                unit.PhysicalReduction = 20; unit.LowHealthDefenseBonus = 20; break;
            case Passive::TempestShell:
                unit.SpecialReduction = 15; unit.ContactStatus = MajorStatus::Paralysis; unit.ContactStatusChance = 20; break;
            case Passive::PhaseHunter:
                unit.EarthReduction = 35; unit.FirstRoundSpeedBonus = 20; break;
            case Passive::VoidHunger:
                unit.SpecialDamageBonus = 15; unit.ManaOnSpecialHit = 4; break;
            case Passive::MycelialHeart:
                unit.HealingBonus += 25; unit.RecoveryDivisor = 24; unit.RecoveryBlockedByPoison = true; break;
            case Passive::LuminousDream:
                unit.Immunity = MajorStatus::Sleep; unit.SpecialDamageBonus = 15; unit.StatusResistance += 10; break;
            case Passive::FelOverdrive:
                unit.PhysicalDamageBonus = 20; unit.BurnChanceBonus += 10; unit.RecoilReduction = 25; break;
            case Passive::AdamantHide:
                unit.LowHealthDefenseBonus = 35; unit.StatusResistance += 15; break;
            case Passive::RimeSovereign:
                unit.BonusElement = Element::Water; unit.ElementDamageBonus = 20;
                unit.FreezeChanceBonus = 10; unit.SpeedBonus = 10; break;
            case Passive::GlacierSoul:
                unit.Defense = unit.Defense * 120 / 100; unit.Immunity = MajorStatus::Freeze;
                unit.RecoveryDivisor = 32; unit.RecoveryRequiresShield = true; break;
            case Passive::TitanRunes:
                unit.PhysicalDamageBonus = 15; unit.StunChanceBonus = 10; unit.RecoilReduction = 40; break;
            case Passive::StormScript:
                unit.SpecialDamageBonus = 20; unit.ParalysisChanceBonus += 10; unit.ManaOnSpecialHit = 3; break;
            case Passive::SoulReaper:
                unit.ConditionalAnyMajorStatus = true; unit.ConditionalDamageBonus = 20; unit.DrainBonus += 30; break;
            case Passive::GraveAegis:
                unit.PeriodicReduction = std::max<uint8>(unit.PeriodicReduction, 25);
                unit.LowHealthDefenseBonus = 30; unit.RecoveryDivisor = 48; unit.RecoveryRequiresClearMajor = true; break;
            case Passive::GroveSpark:
                unit.AccuracyBonus += 5; unit.HealingBonus += 5; break;
            case Passive::AstralCanopy:
                unit.SpecialDamageBonus = 15; unit.ManaOnSpecialHit = 2; break;
            case Passive::SentinelBark:
                unit.HealingBonus += 15; unit.PhysicalReduction = 18; break;
            case Passive::LeyDrinker:
                unit.SpecialDamageBonus = 5; unit.ManaOnSpecialHit = 2; break;
            case Passive::TidalSyntax:
                unit.DrainBonus += 20; unit.SpecialReduction = 12; break;
            case Passive::ArcaneRupture:
                unit.ParalysisChanceBonus += 10; unit.SpecialDamageBonus = 20; break;
            case Passive::ResonantHide:
                unit.StatusResistance += 10; unit.ShieldReduction = std::max<uint8>(unit.ShieldReduction, 38); break;
            case Passive::NaaruGrace:
                unit.HealingBonus += 25; unit.RecoveryDivisor = 36; break;
            case Passive::ExodarCrystal:
                unit.PhysicalReduction = 10; unit.Defense = unit.Defense * 120 / 100; break;
            case Passive::MutatedSap:
                unit.DrainBonus += 5; unit.PoisonChanceBonus += 10; break;
            case Passive::BloodBloom:
                unit.DrainBonus += 15; unit.ConditionalDamageBonus = 20; unit.ConditionalTargetStatus = MajorStatus::Poison; break;
            case Passive::UnstableCarapace:
                unit.PhysicalDamageBonus = 15; unit.ContactStatus = MajorStatus::Poison; unit.ContactStatusChance = 25; break;
            case Passive::TwilightPelt:
                unit.AccuracyBonus += 4; unit.FirstRoundSpeedBonus = 12; break;
            case Passive::NightHunter:
                unit.SpeedBonus = 15; unit.FirstDamageGuardAvailable = true; break;
            case Passive::DarkshoreTide:
                unit.HealingBonus += 15; unit.DrainBonus += 20; break;
            case Passive::KodoEndurance:
                unit.StatusResistance += 5; unit.PhysicalReduction = 10; break;
            case Passive::CentaurBreaker:
                unit.PhysicalDamageBonus = 20; unit.RecoilReduction = 25; unit.StunChanceBonus = 10; break;
            case Passive::AncestralEcho:
                unit.ConditionalDamageBonus = 15; unit.ConditionalAnyMajorStatus = true; unit.RecoveryDivisor = 36; unit.RecoveryRequiresClearMajor = true; break;
            case Passive::RedCarapace:
                unit.PhysicalReduction = 8; unit.ContactStatus = MajorStatus::Poison; unit.ContactStatusChance = 10; break;
            case Passive::RazorFrenzy:
                unit.PhysicalDamageBonus = 20; unit.SpeedBonus = 10; break;
            case Passive::ScorpidSovereign:
                unit.PoisonChanceBonus += 10; unit.Immunity = MajorStatus::Poison; unit.LowHealthDefenseBonus = 25; break;
            case Passive::Bogskin:
                unit.StatusResistance += 5; unit.PeriodicReduction = std::max<uint8>(unit.PeriodicReduction, 10); break;
            case Passive::DreadChorus:
                unit.SpecialDamageBonus = 10; unit.ConditionalDamageBonus = 25; unit.ConditionalTargetStatus = MajorStatus::Sleep; break;
            case Passive::MarshMender:
                unit.HealingBonus += 25; unit.RecoveryDivisor = 28; unit.RecoveryBlockedByPoison = true; break;
            case Passive::FelOsmosis:
                unit.DrainBonus += 15; unit.PoisonChanceBonus += 5; break;
            case Passive::CorruptionHeart:
                unit.BurnChanceBonus += 10; unit.BonusElement = Element::Fire; unit.ElementDamageBonus = 20; break;
            case Passive::CleansedRoots:
                unit.HealingBonus += 20; unit.Immunity = MajorStatus::Poison; unit.RecoveryDivisor = 32; break;
            case Passive::PhaseDust:
                unit.AccuracyBonus += 5; unit.EarthReduction = 25; break;
            case Passive::DreamTraveler:
                unit.Immunity = MajorStatus::Sleep; unit.SpecialDamageBonus = 15; unit.SpeedBonus = 10; break;
            case Passive::PrismaticHide:
                unit.StatusResistance += 15; unit.ManaOnSpecialHit = 3; break;
            case Passive::ElunesFavor:
                unit.AccuracyBonus += 5; unit.HealingBonus += 8; break;
            case Passive::MoonWard:
                unit.ShieldReduction = std::max<uint8>(unit.ShieldReduction, 42); unit.Defense = unit.Defense * 115 / 100; break;
            case Passive::StarWisdom:
                unit.SpecialDamageBonus = 20; unit.ManaOnSpecialHit = 3; break;
            case Passive::OpenPlains:
                unit.AccuracyBonus += 3; unit.SpeedBonus = 10; break;
            case Passive::Sunstrider:
                unit.PhysicalDamageBonus = 15; unit.SpeedBonus = 15; break;
            case Passive::SkyFather:
                unit.ParalysisChanceBonus += 10; unit.SpecialDamageBonus = 15; break;
            case Passive::HiveInstinct:
                unit.StatusResistance += 5; unit.PoisonChanceBonus += 5; break;
            case Passive::SwarmApex:
                unit.PhysicalDamageBonus = 20; unit.ConditionalDamageBonus = 20; unit.ConditionalTargetStatus = MajorStatus::Poison; break;
            case Passive::ObsidianChitin:
                unit.PeriodicReduction = std::max<uint8>(unit.PeriodicReduction, 20); unit.PhysicalReduction = 20; break;
            case Passive::Updraft:
                unit.EarthReduction = 20; unit.FirstRoundSpeedBonus = 8; break;
            case Passive::CliffHunter:
                unit.PhysicalDamageBonus = 15; unit.FirstRoundSpeedBonus = 15; break;
            case Passive::StormPeak:
                unit.SpecialDamageBonus = 20; unit.SpeedBonus = 10; break;
            case Passive::HeatHaze:
                unit.AccuracyBonus += 5; unit.FirstDamageGuardAvailable = true; break;
            case Passive::MirageBody:
                unit.EarthReduction = 20; unit.FirstRoundSpeedBonus = 20; break;
            case Passive::DuneBurrow:
                unit.PhysicalReduction = 15; unit.LowHealthDefenseBonus = 25; break;
            case Passive::KeenEyes:
                unit.AccuracyBonus += 10; unit.FirstRoundSpeedBonus = 5; break;
            case Passive::SentinelVigil:
                unit.StatusResistance += 10; unit.FirstDamageGuardAvailable = true; break;
            case Passive::DreamingBough:
                unit.Immunity = MajorStatus::Sleep; unit.SpecialDamageBonus = 20; break;
            case Passive::LongRun:
                unit.SpeedBonus = 10; unit.RecoilReduction = 10; break;
            case Passive::StormHooves:
                unit.PhysicalDamageBonus = 15; unit.ContactStatus = MajorStatus::Paralysis; unit.ContactStatusChance = 20; break;
            case Passive::BarrensHardened:
                unit.PhysicalReduction = 15; unit.RecoilReduction = 40; break;
            case Passive::ThermalRider:
                unit.EarthReduction = 25; unit.SpeedBonus = 5; break;
            case Passive::Highwind:
                unit.SpecialDamageBonus = 15; unit.SpeedBonus = 15; break;
            case Passive::NeedleGale:
                unit.AccuracyBonus += 10; unit.ParalysisChanceBonus += 10; break;
            case Passive::PrimalBlood:
                unit.PoisonChanceBonus += 5; unit.PhysicalDamageBonus = 10; break;
            case Passive::ApexVenom:
                unit.Immunity = MajorStatus::Poison; unit.ConditionalDamageBonus = 25; unit.ConditionalTargetStatus = MajorStatus::Poison; break;
            case Passive::AncientPredator:
                unit.PhysicalDamageBonus = 20; unit.RecoilReduction = 25; break;
            case Passive::WinterCoat:
                unit.StatusResistance += 5; unit.Immunity = MajorStatus::Freeze; break;
            case Passive::RimeHunter:
                unit.BonusElement = Element::Water; unit.ElementDamageBonus = 20; unit.SpeedBonus = 10; break;
            case Passive::AuroraPelt:
                unit.SpecialDamageBonus = 15; unit.FirstRoundSpeedBonus = 20; break;
            case Passive::TempleGrace:
                unit.StatusResistance += 10; unit.HealingBonus += 5; break;
            case Passive::SentinelTraining:
                unit.AccuracyBonus += 5; unit.PhysicalDamageBonus = 15; break;
            case Passive::MoonwellBlessing:
                unit.HealingBonus += 20; unit.RecoveryDivisor = 32; break;
            case Passive::BloodFury:
                unit.BurnChanceBonus += 5; unit.PhysicalDamageBonus = 10; break;
            case Passive::WarsongPursuit:
                unit.PhysicalDamageBonus = 20; unit.SpeedBonus = 10; break;
            case Passive::OrgrimmarGrit:
                unit.StatusResistance += 15; unit.LowHealthDefenseBonus = 30; break;
            case Passive::EarthmothersGift:
                unit.RecoveryDivisor = 48; unit.RecoveryRequiresClearMajor = true; break;
            case Passive::TotemicWard:
                unit.ShieldReduction = std::max<uint8>(unit.ShieldReduction, 42); unit.Defense = unit.Defense * 120 / 100; break;
            case Passive::WindSpirit:
                unit.EarthReduction = 35; unit.SpeedBonus = 15; break;
            case Passive::ResonantMemory:
                unit.StatusResistance += 8; unit.ManaOnSpecialHit = 1; break;
            case Passive::VindicatorArmor:
                unit.StatusResistance += 10; unit.PhysicalReduction = 20; break;
            case Passive::NaaruLight:
                unit.HealingBonus += 30; unit.Immunity = MajorStatus::Sleep; break;
            case Passive::SnowboundReflex:
                unit.StatusResistance += 8; unit.HealingBonus += 5; break;
            case Passive::AvalancheLegs:
                unit.BonusElement = Element::Water; unit.ElementDamageBonus = 20; unit.DrainBonus += 15; break;
            case Passive::CraglineEscape:
                unit.Defense = unit.Defense * 120 / 100; unit.ShieldReduction = std::max<uint8>(unit.ShieldReduction, 42); break;
            case Passive::HighlandResolve:
                unit.PhysicalReduction = 8; unit.StatusResistance += 5; break;
            case Passive::StromgardeCharge:
                unit.PhysicalDamageBonus = 15; unit.StunChanceBonus = 10; unit.RecoilReduction = 25; break;
            case Passive::LeagueStandard:
                unit.ParalysisChanceBonus += 10; unit.SpecialReduction = 15; break;
            case Passive::CarrionCurrent:
                unit.PhysicalReduction = 8; unit.StatusResistance += 5; break;
            case Passive::DuststormWings:
                unit.PhysicalDamageBonus = 15; unit.StunChanceBonus = 10; unit.RecoilReduction = 25; break;
            case Passive::FossilFeast:
                unit.HealingBonus += 20; unit.RecoveryDivisor = 32; unit.RecoveryBlockedByPoison = true; break;
            case Passive::RiftScent:
                unit.AccuracyBonus += 5; unit.ManaOnSpecialHit = 1; break;
            case Passive::DoomfireMaw:
                unit.PhysicalDamageBonus = 20; unit.SpeedBonus = 10; break;
            case Passive::Netherstep:
                unit.ParalysisChanceBonus += 10; unit.SpecialReduction = 15; break;
            case Passive::EmberShell:
                unit.PhysicalDamageBonus = 8; unit.BurnChanceBonus += 5; break;
            case Passive::CinderFortress:
                unit.PhysicalDamageBonus = 15; unit.StunChanceBonus = 10; unit.RecoilReduction = 25; break;
            case Passive::BlackrockFurnace:
                unit.PhysicalReduction = 15; unit.ContactStatus = MajorStatus::Burn; unit.ContactStatusChance = 20; break;
            case Passive::EchoHearing:
                unit.PoisonChanceBonus += 5; unit.HealingBonus += 5; break;
            case Passive::CryptThirst:
                unit.PhysicalDamageBonus = 15; unit.ConditionalTargetStatus = MajorStatus::Poison; unit.ConditionalDamageBonus = 20; break;
            case Passive::Leyblood:
                unit.ParalysisChanceBonus += 10; unit.SpecialReduction = 15; break;
            case Passive::SnowdriftFur:
                unit.StatusResistance += 8; unit.HealingBonus += 5; break;
            case Passive::IceboundClaw:
                unit.BonusElement = Element::Water; unit.ElementDamageBonus = 20; unit.DrainBonus += 15; break;
            case Passive::BrewersCourage:
                unit.Defense = unit.Defense * 120 / 100; unit.ShieldReduction = std::max<uint8>(unit.ShieldReduction, 42); break;
            case Passive::Nightweb:
                unit.PoisonChanceBonus += 5; unit.HealingBonus += 5; break;
            case Passive::WidowsPatience:
                unit.PhysicalDamageBonus = 15; unit.ConditionalTargetStatus = MajorStatus::Poison; unit.ConditionalDamageBonus = 20; break;
            case Passive::GraveSilk:
                unit.Defense = unit.Defense * 120 / 100; unit.ShieldReduction = std::max<uint8>(unit.ShieldReduction, 42); break;
            case Passive::PlagueTrail:
                unit.PoisonChanceBonus += 5; unit.HealingBonus += 5; break;
            case Passive::Rotbane:
                unit.PhysicalDamageBonus = 15; unit.ConditionalTargetStatus = MajorStatus::Poison; unit.ConditionalDamageBonus = 20; break;
            case Passive::ArgentResolve:
                unit.ParalysisChanceBonus += 10; unit.SpecialReduction = 15; break;
            case Passive::ForestGrace:
                unit.PoisonChanceBonus += 5; unit.HealingBonus += 5; break;
            case Passive::AncientOak:
                unit.PhysicalDamageBonus = 15; unit.ConditionalTargetStatus = MajorStatus::Poison; unit.ConditionalDamageBonus = 20; break;
            case Passive::LionsDuty:
                unit.Defense = unit.Defense * 120 / 100; unit.ShieldReduction = std::max<uint8>(unit.ShieldReduction, 42); break;
            case Passive::GoldenPelt:
                unit.PhysicalDamageBonus = 8; unit.BurnChanceBonus += 5; break;
            case Passive::SunstriderHunt:
                unit.PhysicalDamageBonus = 20; unit.SpeedBonus = 10; break;
            case Passive::ArcaneWhiskers:
                unit.ParalysisChanceBonus += 10; unit.SpecialReduction = 15; break;
            case Passive::RestlessProwl:
                unit.StatusResistance += 8; unit.HealingBonus += 5; break;
            case Passive::BansheeHunger:
                unit.PhysicalDamageBonus = 15; unit.ConditionalTargetStatus = MajorStatus::Poison; unit.ConditionalDamageBonus = 20; break;
            case Passive::TranquilDawn:
                unit.ParalysisChanceBonus += 10; unit.SpecialReduction = 15; break;
            case Passive::Fieldcraft:
                unit.PoisonChanceBonus += 5; unit.HealingBonus += 5; break;
            case Passive::HarvestSprint:
                unit.PhysicalDamageBonus = 15; unit.ConditionalTargetStatus = MajorStatus::Poison; unit.ConditionalDamageBonus = 20; break;
            case Passive::FoothillThunder:
                unit.ParalysisChanceBonus += 10; unit.SpecialReduction = 15; break;
            case Passive::SunwellSpark:
                unit.AccuracyBonus += 5; unit.ManaOnSpecialHit = 1; break;
            case Passive::Dawnfire:
                unit.PhysicalDamageBonus = 20; unit.SpeedBonus = 10; break;
            case Passive::PlateauRadiance:
                unit.ParalysisChanceBonus += 10; unit.SpecialReduction = 15; break;
            case Passive::LakesideScales:
                unit.StatusResistance += 8; unit.HealingBonus += 5; break;
            case Passive::DeepwaterJaw:
                unit.BonusElement = Element::Water; unit.ElementDamageBonus = 20; unit.DrainBonus += 15; break;
            case Passive::DamstonePlate:
                unit.Defense = unit.Defense * 120 / 100; unit.ShieldReduction = std::max<uint8>(unit.ShieldReduction, 42); break;
            case Passive::KindledCrest:
                unit.PhysicalDamageBonus = 8; unit.BurnChanceBonus += 5; break;
            case Passive::LakeshireFlame:
                unit.PhysicalDamageBonus = 20; unit.SpeedBonus = 10; break;
            case Passive::CanyonDraft:
                unit.ParalysisChanceBonus += 10; unit.SpecialReduction = 15; break;
            case Passive::SlagCoat:
                unit.PhysicalDamageBonus = 8; unit.BurnChanceBonus += 5; break;
            case Passive::FurnaceFrame:
                unit.PhysicalDamageBonus = 15; unit.StunChanceBonus = 10; unit.RecoilReduction = 25; break;
            case Passive::DarkIronHeat:
                unit.PhysicalReduction = 15; unit.ContactStatus = MajorStatus::Burn; unit.ContactStatusChance = 20; break;
            case Passive::MoonlitSonar:
                unit.PoisonChanceBonus += 5; unit.HealingBonus += 5; break;
            case Passive::Shadowflight:
                unit.PhysicalDamageBonus = 15; unit.ConditionalTargetStatus = MajorStatus::Poison; unit.ConditionalDamageBonus = 20; break;
            case Passive::PlagueThirst:
                unit.Defense = unit.Defense * 115 / 100; unit.Immunity = MajorStatus::Freeze; break;
            case Passive::JungleProwl:
                unit.PoisonChanceBonus += 5; unit.HealingBonus += 5; break;
            case Passive::BloodHunt:
                unit.PhysicalDamageBonus = 15; unit.ConditionalTargetStatus = MajorStatus::Poison; unit.ConditionalDamageBonus = 20; break;
            case Passive::GurubashiMight:
                unit.Defense = unit.Defense * 120 / 100; unit.ShieldReduction = std::max<uint8>(unit.ShieldReduction, 42); break;
            case Passive::Murkbody:
                unit.PoisonChanceBonus += 5; unit.HealingBonus += 5; break;
            case Passive::Sorrowmire:
                unit.BonusElement = Element::Water; unit.ElementDamageBonus = 20; unit.DrainBonus += 15; break;
            case Passive::TempleRegrowth:
                unit.HealingBonus += 20; unit.RecoveryDivisor = 32; unit.RecoveryBlockedByPoison = true; break;
            case Passive::AerieInstinct:
                unit.AccuracyBonus += 5; unit.ManaOnSpecialHit = 1; break;
            case Passive::WildhammerWard:
                unit.PhysicalDamageBonus = 15; unit.StunChanceBonus = 10; unit.RecoilReduction = 25; break;
            case Passive::Stormfeather:
                unit.ParalysisChanceBonus += 10; unit.SpecialReduction = 15; break;
            case Passive::GraveSoil:
                unit.PoisonChanceBonus += 5; unit.HealingBonus += 5; break;
            case Passive::BlightDigestion:
                unit.PhysicalDamageBonus = 15; unit.ConditionalTargetStatus = MajorStatus::Poison; unit.ConditionalDamageBonus = 20; break;
            case Passive::Cryptstone:
                unit.Defense = unit.Defense * 120 / 100; unit.ShieldReduction = std::max<uint8>(unit.ShieldReduction, 42); break;
            case Passive::CauldronSneak:
                unit.PoisonChanceBonus += 5; unit.HealingBonus += 5; break;
            case Passive::PlagueFeast:
                unit.PhysicalDamageBonus = 15; unit.ConditionalTargetStatus = MajorStatus::Poison; unit.ConditionalDamageBonus = 20; break;
            case Passive::Dawnwatch:
                unit.ParalysisChanceBonus += 10; unit.SpecialReduction = 15; break;
            case Passive::FieldSalvage:
                unit.PhysicalReduction = 8; unit.StatusResistance += 5; break;
            case Passive::HarvestProtocol:
                unit.PhysicalDamageBonus = 15; unit.StunChanceBonus = 10; unit.RecoilReduction = 25; break;
            case Passive::PeoplesBulwark:
                unit.HealingBonus += 20; unit.RecoveryDivisor = 32; unit.RecoveryBlockedByPoison = true; break;
            case Passive::MarshShell:
                unit.StatusResistance += 8; unit.HealingBonus += 5; break;
            case Passive::ThandolStone:
                unit.PhysicalDamageBonus = 15; unit.StunChanceBonus = 10; unit.RecoilReduction = 25; break;
            case Passive::MenethilStorm:
                unit.ParalysisChanceBonus += 10; unit.SpecialReduction = 15; break;
            case Passive::CityCourage:
                unit.PhysicalReduction = 8; unit.StatusResistance += 5; break;
            case Passive::KingsGuard:
                unit.PhysicalDamageBonus = 15; unit.StunChanceBonus = 10; unit.RecoilReduction = 25; break;
            case Passive::MageQuarterSpark:
                unit.ParalysisChanceBonus += 10; unit.SpecialReduction = 15; break;
            case Passive::Forgehide:
                unit.PhysicalReduction = 8; unit.StatusResistance += 5; break;
            case Passive::AnvilCharge:
                unit.PhysicalDamageBonus = 15; unit.StunChanceBonus = 10; unit.RecoilReduction = 25; break;
            case Passive::DeeprunCurrent:
                unit.ParalysisChanceBonus += 10; unit.SpecialReduction = 15; break;
            case Passive::Sewerwise:
                unit.PoisonChanceBonus += 5; unit.HealingBonus += 5; break;
            case Passive::ApothecaryMix:
                unit.PhysicalDamageBonus = 15; unit.ConditionalTargetStatus = MajorStatus::Poison; unit.ConditionalDamageBonus = 20; break;
            case Passive::RoyalBlight:
                unit.Defense = unit.Defense * 115 / 100; unit.Immunity = MajorStatus::Freeze; break;
            case Passive::Sunfeather:
                unit.PhysicalDamageBonus = 8; unit.BurnChanceBonus += 5; break;
            case Passive::PhoenixHunt:
                unit.PhysicalDamageBonus = 20; unit.SpeedBonus = 10; break;
            case Passive::MagistersFlow:
                unit.ParalysisChanceBonus += 10; unit.SpecialReduction = 15; break;
            default:
                break;
        }
    }

    Combatant BuildCombatant(PetRecord const& pet) const
    {
        SpeciesId const effectiveSpecies = EffectiveSpecies(pet);
        SpeciesDef const* species = FindSpecies(effectiveSpecies);
        Combatant unit;
        if (!species)
            return unit;

        uint32 const levelOffset = pet.Level > 0 ? uint32(pet.Level - 1) : 0;
        unit.CollectionSpecies = pet.Species;
        unit.Species = effectiveSpecies;
        unit.Level = pet.Level;
        unit.MaxHealth = species->BaseHealth + levelOffset * 6;
        unit.Health = unit.MaxHealth;
        unit.MaxMana = _config.BaseMana + levelOffset * _config.ManaPerLevel;
        unit.Mana = unit.MaxMana;
        unit.ReviveAvailableAt = pet.ReviveAvailableAt;
        unit.Attack = species->BaseAttack + levelOffset * 2;
        unit.Defense = species->BaseDefense + levelOffset * 2;
        unit.Speed = species->BaseSpeed + levelOffset;
        unit.Moves = pet.Moves;
        unit.Ability = species->Ability;
        unit.FirstDamageGuardAvailable = unit.Ability == Passive::FirstHitGuard;
        ApplyEquipmentBonuses(unit, pet);
        ApplySpeciesPassive(unit);
        if (pet.ResourcesInitialized)
        {
            unit.Health = std::min<uint32>(pet.Health, unit.MaxHealth);
            unit.Mana = std::min<uint32>(pet.Mana, unit.MaxMana);
        }
        return unit;
    }

    Combatant BuildCombatant(SpeciesId speciesId, uint8 level) const
    {
        PetRecord pet;
        pet.Species = speciesId;
        pet.Level = level;
        std::vector<LearnsetEntry const*> available;
        for (LearnsetEntry const& entry : LEARNSETS)
            if (entry.Species == speciesId && entry.Level <= level)
                available.push_back(&entry);
        std::size_t const start = available.size() > MOVE_SLOT_COUNT ? available.size() - MOVE_SLOT_COUNT : 0;
        for (std::size_t i = start; i < available.size(); ++i)
            pet.Moves[i - start] = available[i]->MoveId;
        return BuildCombatant(pet);
    }

    void PreserveResourceDeficits(PetRecord& pet, Combatant const& before) const
    {
        if (!pet.ResourcesInitialized)
            return;
        uint32 const missingHealth = before.MaxHealth > before.Health ? before.MaxHealth - before.Health : 0;
        uint32 const missingMana = before.MaxMana > before.Mana ? before.MaxMana - before.Mana : 0;
        Combatant const after = BuildCombatant(pet);
        pet.Health = after.MaxHealth > missingHealth ? after.MaxHealth - missingHealth : 0;
        pet.Mana = after.MaxMana > missingMana ? after.MaxMana - missingMana : 0;
    }

    uint8 BuildRoster(Profile const& profile, std::array<Combatant, TEAM_SIZE>& roster, Combatant& active) const
    {
        uint8 count = 0;
        for (SpeciesId species : profile.Team)
        {
            if (species == SpeciesId::None || count >= TEAM_SIZE)
                continue;
            auto petItr = profile.Pets.find(uint8(species));
            if (petItr == profile.Pets.end())
                continue;
            roster[count++] = BuildCombatant(petItr->second);
        }
        if (count)
            active = roster[0];
        return count;
    }

    static void BuildSingleRoster(Combatant const& unit, std::array<Combatant, TEAM_SIZE>& roster,
        uint8& count, uint8& activeSlot)
    {
        roster = {};
        roster[0] = unit;
        count = 1;
        activeSlot = 0;
    }

    static Combatant const& RosterMember(Battle const& battle, Side side, uint8 slot)
    {
        uint8 const activeSlot = side == Side::A ? battle.ActiveTeamA : battle.ActiveTeamB;
        if (slot == activeSlot)
            return side == Side::A ? battle.UnitA : battle.UnitB;
        return side == Side::A ? battle.RosterA[slot] : battle.RosterB[slot];
    }

    static void SyncRosterResources(Profile& profile, Battle const& battle, Side side)
    {
        uint8 const count = side == Side::A ? battle.TeamCountA : battle.TeamCountB;
        for (uint8 slot = 0; slot < count; ++slot)
        {
            Combatant const& member = RosterMember(battle, side, slot);
            auto petItr = profile.Pets.find(uint8(member.CollectionSpecies));
            if (petItr == profile.Pets.end())
                continue;
            PetRecord& pet = petItr->second;
            pet.Health = std::min<uint32>(member.Health, member.MaxHealth);
            pet.Mana = std::min<uint32>(member.Mana, member.MaxMana);
            pet.ReviveAvailableAt = member.Health == 0 ? member.ReviveAvailableAt : 0;
            if (member.Health == 0 && !pet.ReviveAvailableAt)
                pet.ReviveAvailableAt = NowSeconds() + REVIVE_COOLDOWN_SECONDS;
            pet.ResourcesInitialized = true;
        }
    }

    static void MarkFaintedCombatants(Battle& battle)
    {
        uint32 const reviveAvailableAt = NowSeconds() + REVIVE_COOLDOWN_SECONDS;
        if (battle.UnitA.Health == 0 && !battle.UnitA.ReviveAvailableAt)
            battle.UnitA.ReviveAvailableAt = reviveAvailableAt;
        if (battle.UnitB.Health == 0 && !battle.UnitB.ReviveAvailableAt)
            battle.UnitB.ReviveAvailableAt = reviveAvailableAt;
    }

    void AppendRosterPetStates(CharacterDatabaseTransaction const& transaction, Profile const& profile,
        Battle const& battle, Side side)
    {
        uint8 const count = side == Side::A ? battle.TeamCountA : battle.TeamCountB;
        for (uint8 slot = 0; slot < count; ++slot)
        {
            Combatant const& member = RosterMember(battle, side, slot);
            auto petItr = profile.Pets.find(uint8(member.CollectionSpecies));
            if (petItr != profile.Pets.end())
                AppendPetState(transaction, profile, petItr->second);
        }
    }

    static bool HasLivingReserve(Battle const& battle, Side side)
    {
        uint8 const count = side == Side::A ? battle.TeamCountA : battle.TeamCountB;
        uint8 const activeSlot = side == Side::A ? battle.ActiveTeamA : battle.ActiveTeamB;
        for (uint8 slot = 0; slot < count; ++slot)
            if (slot != activeSlot && RosterMember(battle, side, slot).Health > 0)
                return true;
        return false;
    }

    static bool SwapActive(Battle& battle, Side side, uint8 slot)
    {
        uint8& activeSlot = side == Side::A ? battle.ActiveTeamA : battle.ActiveTeamB;
        uint8 const count = side == Side::A ? battle.TeamCountA : battle.TeamCountB;
        Combatant& active = side == Side::A ? battle.UnitA : battle.UnitB;
        std::array<Combatant, TEAM_SIZE>& roster = side == Side::A ? battle.RosterA : battle.RosterB;
        if (slot >= count || slot == activeSlot || roster[slot].Health == 0)
            return false;
        roster[activeSlot] = active;
        active = roster[slot];
        activeSlot = slot;
        (side == Side::A ? battle.ParticipatedA : battle.ParticipatedB)[slot] = true;
        return true;
    }

    uint32 NextBattleId()
    {
        do
        {
            ++_nextBattleId;
            if (!_nextBattleId)
                _nextBattleId = 1;
        }
        while (_battles.find(_nextBattleId) != _battles.end());
        return _nextBattleId;
    }

    uint32 NextInviteId()
    {
        do
        {
            ++_nextInviteId;
            if (!_nextInviteId)
                _nextInviteId = 1;
        }
        while (_invites.find(_nextInviteId) != _invites.end());
        return _nextInviteId;
    }

    bool HumanSideNeedsInput(Battle const& battle, Side side) const
    {
        if (side == Side::B && battle.Mode != BattleMode::PvP)
            return false;

        bool const awaitingSwap = side == Side::A ? battle.AwaitingSwapA : battle.AwaitingSwapB;
        if (battle.AwaitingSwapA || battle.AwaitingSwapB)
            return awaitingSwap;

        Combatant const& unit = side == Side::A ? battle.UnitA : battle.UnitB;
        PendingAction const& action = side == Side::A ? battle.ActionA : battle.ActionB;
        return unit.Health > 0 && !action.Set;
    }

    void ArmTurnDeadline(Battle& battle)
    {
        bool const waitingForPlayer = HumanSideNeedsInput(battle, Side::A) ||
            HumanSideNeedsInput(battle, Side::B);
        battle.TurnDeadlineMs = waitingForPlayer ? NowMs() + _config.TurnTimeoutSeconds * 1000 : 0;
    }

    void StartWild(Player* player, PlayerRuntime& runtime, uint32 requestId)
    {
        if (!CanStartBattle(player, runtime, requestId))
            return;

        uint32 const now = NowMs();
        if (runtime.LastWildStartMs && !DeadlineReached(now, runtime.LastWildStartMs + _config.WildCooldownMs))
        {
            SendError(player, requestId, "COOLDOWN", "Please wait before searching for another wild PocketPal.");
            return;
        }
        runtime.LastWildStartMs = now;

        PetRecord const& active = runtime.Data.Pets.at(uint8(runtime.Data.ActiveSpecies));
        SpeciesId enemySpecies = SelectZoneWildSpecies(player->GetZoneId());
        if (enemySpecies == SpeciesId::None)
        {
            std::size_t wildIndex = urand(0, uint32(WILD_SPECIES.size() - 1));
            enemySpecies = WILD_SPECIES[wildIndex];
            if (enemySpecies == active.Species && WILD_SPECIES.size() > 1)
                enemySpecies = WILD_SPECIES[(wildIndex + 1) % WILD_SPECIES.size()];
        }

        uint32 enemyLevel = 1;
        if (ZoneLevelRange const* zoneRange = FindZoneLevelRange(player->GetZoneId()))
        {
            uint32 const rangeMax = std::min<uint32>(zoneRange->MaxLevel, _config.MaxLevel);
            uint32 const rangeMin = std::min<uint32>(zoneRange->MinLevel, rangeMax);
            enemyLevel = urand(rangeMin, rangeMax);
        }
        else
        {
            int32 const levelDelta = int32(urand(0, 2)) - 1;
            enemyLevel = std::clamp<int32>(int32(active.Level) + levelDelta, 1, int32(_config.MaxLevel));
        }

        Battle battle;
        battle.Id = NextBattleId();
        battle.Mode = BattleMode::Wild;
        battle.PlayerA = player->GetGUID();
        battle.TeamCountA = BuildRoster(runtime.Data, battle.RosterA, battle.UnitA);
        battle.ParticipatedA[0] = true;
        battle.UnitB = BuildCombatant(enemySpecies, uint8(enemyLevel));
        BuildSingleRoster(battle.UnitB, battle.RosterB, battle.TeamCountB, battle.ActiveTeamB);
        ArmTurnDeadline(battle);
        _battles.emplace(battle.Id, battle);
        _battleByPlayer[player->GetGUID().GetCounter()] = battle.Id;

        Send(player, Acore::StringFormat("OK|{}|START", requestId));
        SendBattleStart(_battles.at(battle.Id));
    }

    void StartTrainer(Player* player, PlayerRuntime& runtime, uint32 requestId, uint8 rank)
    {
        if (!CanStartBattle(player, runtime, requestId))
            return;
        if (rank > runtime.Data.TrainerRank)
        {
            SendError(player, requestId, "LOCKED", "Defeat the previous trainer rank first.");
            return;
        }

        TrainerDef const& trainer = TRAINERS[rank - 1];

        Battle battle;
        battle.Id = NextBattleId();
        battle.Mode = BattleMode::Trainer;
        battle.PlayerA = player->GetGUID();
        battle.TeamCountA = BuildRoster(runtime.Data, battle.RosterA, battle.UnitA);
        battle.ParticipatedA[0] = true;
        battle.UnitB = BuildCombatant(trainer.Species, uint8(std::min<uint32>(trainer.Level, _config.MaxLevel)));
        BuildSingleRoster(battle.UnitB, battle.RosterB, battle.TeamCountB, battle.ActiveTeamB);
        battle.TrainerRank = rank;
        ArmTurnDeadline(battle);
        _battles.emplace(battle.Id, battle);
        _battleByPlayer[player->GetGUID().GetCounter()] = battle.Id;

        Send(player, Acore::StringFormat("OK|{}|START", requestId));
        SendBattleStart(_battles.at(battle.Id));
    }

    void CreateChallenge(Player* player, PlayerRuntime& runtime, uint32 requestId)
    {
        if (!_config.PvPEnabled)
        {
            SendError(player, requestId, "PVP", "PocketPals PvP is disabled.");
            return;
        }
        if (!CanStartBattle(player, runtime, requestId))
            return;
        if (HasPendingInvite(player->GetGUID()))
        {
            SendError(player, requestId, "OFFER", "You already have a pending PocketPals challenge.");
            return;
        }

        Player* target = player->GetSelectedPlayer();
        if (!target || target == player)
        {
            SendError(player, requestId, "TARGET", "Select a nearby player to challenge.");
            return;
        }
        if (!IsPvPParticipantValid(target) || target->GetMapId() != player->GetMapId() || player->GetDistance(target) > _config.ChallengeDistance)
        {
            SendError(player, requestId, "RANGE", "The selected player is unavailable or too far away.");
            return;
        }
        if (FindActiveBattleForPlayer(target->GetGUID()))
        {
            SendError(player, requestId, "BUSY", "The selected player is already battling.");
            return;
        }
        if (HasPendingInvite(target->GetGUID()))
        {
            SendError(player, requestId, "OFFER", "The selected player already has a pending challenge.");
            return;
        }

        PlayerRuntime& targetRuntime = GetRuntime(target);
        if (!targetRuntime.Hello)
        {
            SendError(player, requestId, "ADDON", "The selected player has not connected PocketPals.");
            return;
        }
        LoadProfile(target, targetRuntime);
        if (targetRuntime.Data.ActiveSpecies == SpeciesId::None ||
            targetRuntime.Data.Pets.find(uint8(targetRuntime.Data.ActiveSpecies)) == targetRuntime.Data.Pets.end())
        {
            SendError(player, requestId, "ACTIVE", "The selected player has no active PocketPal.");
            return;
        }

        ChallengeInvite invite;
        invite.Id = NextInviteId();
        invite.Challenger = player->GetGUID();
        invite.Target = target->GetGUID();
        invite.ExpiresMs = NowMs() + _config.InviteTimeoutSeconds * 1000;
        _invites[invite.Id] = invite;

        Send(player, Acore::StringFormat("OK|{}|CHALLENGE|{}", requestId, invite.Id));
        Send(target, Acore::StringFormat("OFFER|{}|{}|{}", invite.Id,
            SanitizeText(player->GetName(), 24), _config.InviteTimeoutSeconds));
    }

    void AcceptChallenge(Player* target, PlayerRuntime& targetRuntime, uint32 requestId, uint32 inviteId)
    {
        if (!_config.PvPEnabled)
        {
            SendError(target, requestId, "PVP", "PocketPals PvP is disabled.");
            return;
        }

        auto inviteItr = _invites.find(inviteId);
        if (inviteItr == _invites.end() || inviteItr->second.Target != target->GetGUID() ||
            DeadlineReached(NowMs(), inviteItr->second.ExpiresMs))
        {
            if (inviteItr != _invites.end())
                _invites.erase(inviteItr);
            SendError(target, requestId, "OFFER", "Challenge offer is invalid or expired.");
            return;
        }

        ChallengeInvite const invite = inviteItr->second;
        _invites.erase(inviteItr);
        Player* challenger = FindPlayer(invite.Challenger);
        if (!challenger || !IsPvPParticipantValid(challenger) || !IsPvPParticipantValid(target) ||
            challenger->GetMapId() != target->GetMapId() || challenger->GetDistance(target) > _config.ChallengeDistance)
        {
            SendError(target, requestId, "RANGE", "Challenger is no longer available nearby.");
            return;
        }

        PlayerRuntime& challengerRuntime = GetRuntime(challenger);
        LoadProfile(challenger, challengerRuntime);
        LoadProfile(target, targetRuntime);
        if (!CanStartBattle(challenger, challengerRuntime, 0) || !CanStartBattle(target, targetRuntime, requestId))
            return;

        Battle battle;
        battle.Id = NextBattleId();
        battle.Mode = BattleMode::PvP;
        battle.PlayerA = challenger->GetGUID();
        battle.PlayerB = target->GetGUID();
        battle.TeamCountA = BuildRoster(challengerRuntime.Data, battle.RosterA, battle.UnitA);
        battle.TeamCountB = BuildRoster(targetRuntime.Data, battle.RosterB, battle.UnitB);
        battle.ParticipatedA[0] = true;
        battle.ParticipatedB[0] = true;
        ArmTurnDeadline(battle);
        _battles.emplace(battle.Id, battle);
        _battleByPlayer[challenger->GetGUID().GetCounter()] = battle.Id;
        _battleByPlayer[target->GetGUID().GetCounter()] = battle.Id;

        Send(target, Acore::StringFormat("OK|{}|ACCEPT", requestId));
        SendBattleStart(_battles.at(battle.Id));
    }

    void DeclineChallenge(Player* target, uint32 requestId, uint32 inviteId)
    {
        auto itr = _invites.find(inviteId);
        if (itr == _invites.end() || itr->second.Target != target->GetGUID() ||
            DeadlineReached(NowMs(), itr->second.ExpiresMs))
        {
            if (itr != _invites.end())
                _invites.erase(itr);
            SendError(target, requestId, "OFFER", "Challenge offer is invalid or expired.");
            return;
        }

        if (Player* challenger = FindPlayer(itr->second.Challenger))
            SendError(challenger, 0, "DECLINED", "PocketPals challenge was declined.");
        _invites.erase(itr);
        Send(target, Acore::StringFormat("OK|{}|DECLINE", requestId));
    }

    void HandleAction(Player* player, PlayerRuntime& runtime, uint32 requestId, std::vector<std::string_view> const& fields)
    {
        if (fields.size() < 5)
        {
            SendError(player, requestId, "FORMAT", "ACT requires battle id, revision, and action.");
            return;
        }

        uint32 battleId = 0;
        uint32 revision = 0;
        if (!ParseUInt32(fields[2], battleId) || !ParseUInt32(fields[3], revision))
        {
            SendError(player, requestId, "FORMAT", "Battle id and revision must be numeric.");
            return;
        }

        auto itr = _battles.find(battleId);
        if (itr == _battles.end() || !IsParticipant(itr->second, player->GetGUID()))
        {
            SendError(player, requestId, "BATTLE", "Battle is not active for this character.");
            return;
        }

        Battle& battle = itr->second;
        if (revision != battle.Revision)
        {
            SendError(player, requestId, "STALE", "Battle revision is stale; state was refreshed.");
            SendStateAndTurn(player, battle);
            return;
        }

        // Update() polls deadlines every 500 ms. Enforce the same boundary in
        // the request path so a packet arriving during that polling window can
        // never turn a nominally expired choice into an accepted action.
        if (battle.TurnDeadlineMs && DeadlineReached(NowMs(), battle.TurnDeadlineMs))
        {
            SendError(player, requestId, "STALE", "The turn timer expired; the server selected the timeout action.");
            HandleTurnTimeout(battle.Id);
            return;
        }

        if (fields[4] == "MOVE")
        {
            uint32 slot = 0;
            if (fields.size() != 6 || !ParseUInt32(fields[5], slot) || slot > MOVE_SLOT_COUNT)
            {
                SendError(player, requestId, "MOVE", "Move slot must be 0 through 4.");
                return;
            }
            SubmitMove(player, battle, requestId, uint8(slot));
            return;
        }

        if (fields[4] == "ITEM" && fields.size() == 6)
        {
            uint32 itemEntry = 0;
            if (!ParseUInt32(fields[5], itemEntry))
            {
                SendError(player, requestId, "ITEM", "Potion item entry must be numeric.");
                return;
            }
            SubmitPotion(player, battle, requestId, itemEntry);
            return;
        }
        if (fields[4] == "SWAP" && fields.size() == 6)
        {
            uint32 slot = 0;
            if (!ParseUInt32(fields[5], slot) || slot < 1 || slot > TEAM_SIZE)
            {
                SendError(player, requestId, "SWAP", "Team slot must be 1 through 5.");
                return;
            }
            SubmitSwap(player, battle, requestId, uint8(slot));
            return;
        }
        if (fields[4] == "CAPTURE" && fields.size() == 5)
        {
            AttemptCapture(player, runtime, battle, requestId);
            return;
        }

        SendError(player, requestId, "ACTION", "ACT supports MOVE, ITEM, SWAP, or CAPTURE.");
    }

    void SubmitMove(Player* player, Battle& battle, uint32 requestId, uint8 slot)
    {
        Side const side = battle.PlayerA == player->GetGUID() ? Side::A : Side::B;
        PendingAction& action = side == Side::A ? battle.ActionA : battle.ActionB;
        Combatant const& unit = side == Side::A ? battle.UnitA : battle.UnitB;
        if (battle.AwaitingSwapA || battle.AwaitingSwapB)
        {
            SendError(player, requestId, "SWAP", "A fainted PocketPal must be replaced first.");
            return;
        }
        if (action.Set)
        {
            SendError(player, requestId, "LOCKED", "An action is already locked for this turn.");
            return;
        }

        bool const noAffordableMove = !HasAffordableMove(unit);
        if (slot == 0 && !noAffordableMove)
        {
            SendError(player, requestId, "MOVE", "Flail is available only when no equipped move can be afforded.");
            return;
        }
        if (slot > 0)
        {
            MoveDef const* move = slot <= MOVE_SLOT_COUNT ? FindMove(unit.Moves[slot - 1]) : nullptr;
            if (!move || !CanUseMove(unit, *move))
            {
                SendError(player, requestId, "MOVE", "That equipped move is unavailable or costs too much mana.");
                return;
            }
        }

        action.Set = true;
        action.Kind = ActionKind::Move;
        action.MoveSlot = slot;
        action.RequestId = requestId;
        Send(player, Acore::StringFormat("LOCKED|{}|{}|{}", requestId, battle.Id, battle.Revision));

        if (battle.Mode == BattleMode::PvP)
        {
            if (battle.ActionA.Set && battle.ActionB.Set)
                ResolveRound(battle.Id);
        }
        else
        {
            if (!battle.ActionB.Set)
            {
                battle.ActionB.Set = true;
                battle.ActionB.MoveSlot = SelectAIMove(battle.UnitB);
            }
            ResolveRound(battle.Id);
        }
    }

    void SubmitPotion(Player* player, Battle& battle, uint32 requestId, uint32 itemEntry)
    {
        Side const side = battle.PlayerA == player->GetGUID() ? Side::A : Side::B;
        PendingAction& action = side == Side::A ? battle.ActionA : battle.ActionB;
        Combatant const& unit = side == Side::A ? battle.UnitA : battle.UnitB;
        if (battle.AwaitingSwapA || battle.AwaitingSwapB) { SendError(player, requestId, "SWAP", "A fainted PocketPal must be replaced first."); return; }
        if (action.Set) { SendError(player, requestId, "LOCKED", "An action is already locked for this turn."); return; }
        PotionDef const* potion = FindPotion(itemEntry);
        if (!potion) { SendError(player, requestId, "ITEM", "That item is not an eligible PocketPals potion."); return; }
        if (unit.Level < RequiredPotionLevel(*potion)) { SendError(player, requestId, "LEVEL", "That potion tier is too high for this PocketPal."); return; }
        if (!CanPotionRestore(unit, *potion))
        {
            SendError(player, requestId, "ITEM", "That potion cannot restore this PocketPal right now.");
            return;
        }
        if (!CountCarriedItem(player, itemEntry)) { SendError(player, requestId, "ITEM", "That potion is not in your carried inventory."); return; }
        action.Set = true; action.Kind = ActionKind::Potion; action.PotionItemId = itemEntry; action.RequestId = requestId;
        Send(player, Acore::StringFormat("LOCKED|{}|{}|{}", requestId, battle.Id, battle.Revision));
        if (battle.Mode == BattleMode::PvP) { if (battle.ActionA.Set && battle.ActionB.Set) ResolveRound(battle.Id); }
        else
        {
            if (!battle.ActionB.Set)
            {
                battle.ActionB.Set = true;
                battle.ActionB.MoveSlot = SelectAIMove(battle.UnitB);
            }
            ResolveRound(battle.Id);
        }
    }

    void SubmitSwap(Player* player, Battle& battle, uint32 requestId, uint8 oneBasedSlot)
    {
        Side const side = battle.PlayerA == player->GetGUID() ? Side::A : Side::B;
        PendingAction& action = side == Side::A ? battle.ActionA : battle.ActionB;
        uint8 const slot = oneBasedSlot - 1;
        uint8 const count = side == Side::A ? battle.TeamCountA : battle.TeamCountB;
        uint8 const activeSlot = side == Side::A ? battle.ActiveTeamA : battle.ActiveTeamB;
        bool& awaiting = side == Side::A ? battle.AwaitingSwapA : battle.AwaitingSwapB;
        if (slot >= count || slot == activeSlot || RosterMember(battle, side, slot).Health == 0)
        {
            SendError(player, requestId, "SWAP", "Choose a conscious reserve PocketPal.");
            return;
        }
        if (action.Set)
        {
            SendError(player, requestId, "LOCKED", "An action is already locked for this turn.");
            return;
        }

        if (awaiting)
        {
            action = PendingAction{};
            std::vector<MoveEvent> events;
            ResolveSwap(battle, side, slot, events);
            if (events.empty() || !events.front().Hit)
                return;
            awaiting = false;
            ++battle.Revision;
            SendEvents(battle, events, {});
            ArmTurnDeadline(battle);
            SendStateToParticipants(battle);
            SendTurnToParticipants(battle);
            return;
        }
        if (battle.AwaitingSwapA || battle.AwaitingSwapB)
        {
            SendError(player, requestId, "SWAP", "The fainted opposing PocketPal must be replaced first.");
            return;
        }

        action.Set = true;
        action.Kind = ActionKind::Swap;
        action.SwapSlot = slot;
        action.RequestId = requestId;
        Send(player, Acore::StringFormat("LOCKED|{}|{}|{}", requestId, battle.Id, battle.Revision));
        if (battle.Mode == BattleMode::PvP)
        {
            if (battle.ActionA.Set && battle.ActionB.Set)
                ResolveRound(battle.Id);
        }
        else
        {
            battle.ActionB.Set = true;
            battle.ActionB.Kind = ActionKind::Move;
            battle.ActionB.MoveSlot = SelectAIMove(battle.UnitB);
            ResolveRound(battle.Id);
        }
    }
    static uint8 EffectiveManaCost(Combatant const& unit, MoveDef const& move)
    {
        // Authored costs are the level 1-2 baseline. Increase them by only one
        // point for each completed two-level band so higher-level battles ask
        // for some resource management without making old moves unusable.
        uint32 const level = std::max<uint32>(1, unit.Level);
        return uint8(std::min<uint32>(255, uint32(move.ManaCost) + ((level - 1) / 2)));
    }

    bool CanUseMove(Combatant const& unit, MoveDef const& move) const
    {
        return unit.Mana >= EffectiveManaCost(unit, move);
    }
    bool HasAffordableMove(Combatant const& unit) const
    {
        for (MoveId moveId : unit.Moves)
            if (MoveDef const* move = FindMove(moveId))
                if (CanUseMove(unit, *move)) return true;
        return false;
    }

    uint8 SelectTimeoutMove(Combatant const& unit) const
    {
        // Timeout choices are deliberately predictable: prefer the first
        // affordable damaging move, then the first affordable status move,
        // and finally Flail when no equipped move can be paid for.
        for (uint8 i = 0; i < MOVE_SLOT_COUNT; ++i)
            if (MoveDef const* move = FindMove(unit.Moves[i]))
                if (move->Power && CanUseMove(unit, *move))
                    return i + 1;
        for (uint8 i = 0; i < MOVE_SLOT_COUNT; ++i)
            if (MoveDef const* move = FindMove(unit.Moves[i]))
                if (CanUseMove(unit, *move))
                    return i + 1;
        return 0;
    }

    uint8 SelectAIMove(Combatant const& unit) const
    {
        if (unit.Health * 3 <= unit.MaxHealth)
            for (uint8 i = 0; i < MOVE_SLOT_COUNT; ++i)
                if (MoveDef const* move = FindMove(unit.Moves[i]))
                    if ((move->AppliedEffect == Effect::Heal || move->AppliedEffect == Effect::HealSleep ||
                        move->AppliedEffect == Effect::HealSelfSlow) && CanUseMove(unit, *move))
                        return i + 1;
        std::array<uint8, MOVE_SLOT_COUNT> choices{}; uint8 count = 0;
        for (uint8 i = 0; i < MOVE_SLOT_COUNT; ++i)
            if (MoveDef const* move = FindMove(unit.Moves[i]))
                if (move->Power && CanUseMove(unit, *move)) choices[count++] = i + 1;
        if (count) return choices[urand(0, count - 1)];
        for (uint8 i = 0; i < MOVE_SLOT_COUNT; ++i)
            if (MoveDef const* move = FindMove(unit.Moves[i]))
                if (CanUseMove(unit, *move)) return i + 1;
        return 0;
    }
    void ResolvePotion(Battle& battle, Side actorSide, uint32 itemEntry, std::vector<MoveEvent>& events)
    {
        Combatant& actor = actorSide == Side::A ? battle.UnitA : battle.UnitB;
        Combatant& target = actorSide == Side::A ? battle.UnitB : battle.UnitA;
        Player* player = FindPlayer(actorSide == Side::A ? battle.PlayerA : battle.PlayerB);
        PotionDef const* potion = FindPotion(itemEntry);
        MoveEvent event; event.Actor = actorSide; event.MoveToken = "item"; event.ItemEntry = itemEntry;
        event.ActorHealth = actor.Health; event.TargetHealth = target.Health; event.ActorMana = actor.Mana; event.TargetMana = target.Mana;
        if (!potion)
        {
            event.Hit = false;
            event.EffectToken = "invalid_item";
            events.push_back(event);
            return;
        }
        if (!player)
        {
            event.Hit = false;
            event.EffectToken = "unavailable";
            events.push_back(event);
            return;
        }
        if (actor.Level < RequiredPotionLevel(*potion))
        {
            event.Hit = false;
            event.EffectToken = "level";
            events.push_back(event);
            return;
        }
        PotionPreview const preview = PreviewPotion(actor, *potion);
        event.BaseHealthRestore = potion->Health;
        event.BaseManaRestore = potion->Mana;
        event.HealthWaste = preview.HealthWasted;
        event.ManaWaste = preview.ManaWasted;
        if (!preview.HasRestoration())
        {
            event.Hit = false;
            event.EffectToken = "no_effect";
            events.push_back(event);
            return;
        }

        // Apply the already-validated capped result first. This is in-memory battle state,
        // so a failed exact-stack removal can safely roll it back before any event is emitted.
        uint32 const oldHealth = actor.Health;
        uint32 const oldMana = actor.Mana;
        actor.Health += preview.HealthReceived;
        actor.Mana += preview.ManaReceived;

        if (!ConsumeCarriedItem(player, itemEntry))
        {
            actor.Health = oldHealth;
            actor.Mana = oldMana;
            event.Hit = false;
            event.EffectToken = "missing_item";
            events.push_back(event);
            return;
        }

        event.Hit = true;
        event.EffectToken = "used";
        event.Heal = preview.HealthReceived;
        event.ManaRestore = preview.ManaReceived;
        event.ActorHealth = actor.Health; event.ActorMana = actor.Mana; events.push_back(event);
    }
    void AttemptCapture(Player* player, PlayerRuntime& runtime, Battle& battle, uint32 requestId)
    {
        if (battle.Mode != BattleMode::Wild || battle.PlayerA != player->GetGUID())
        {
            SendError(player, requestId, "CAPTURE", "Only wild PocketPals can be captured.");
            return;
        }
        if (runtime.Data.CaptureSeals == 0)
        {
            SendError(player, requestId, "SEALS", "You have no Capture Seals.");
            return;
        }
        if (runtime.Data.Pets.find(uint8(battle.UnitB.Species)) != runtime.Data.Pets.end())
        {
            SendError(player, requestId, "OWNED", "That species is already in your collection.");
            return;
        }

        --runtime.Data.CaptureSeals;
        uint32 const missingHealth = battle.UnitB.MaxHealth - battle.UnitB.Health;
        uint32 chance = _config.CaptureBaseChance;
        chance += battle.UnitB.MaxHealth ? missingHealth * _config.CaptureMissingHealthBonus / battle.UnitB.MaxHealth : 0;
        if (battle.UnitB.Status.Major == MajorStatus::Sleep || battle.UnitB.Status.Major == MajorStatus::Freeze)
            chance += 10;
        else if (battle.UnitB.Status.Major != MajorStatus::None || battle.UnitB.Status.Slow)
            chance += 5;
        if (battle.UnitB.Level > battle.UnitA.Level)
            chance -= std::min<uint32>(chance, uint32(battle.UnitB.Level - battle.UnitA.Level) * _config.CaptureLevelPenalty);
        chance = std::clamp<uint32>(chance, 5, 90);

        uint32 const roll = urand(1, 100);
        bool const success = roll <= chance;
        ++battle.Revision;
        uint32 const sequence = ++battle.EventSequence;
        Send(player, Acore::StringFormat("EVT|{}|{}|{}|P|CAPTURE|{}|{}|{}|{}|{}",
            battle.Id, battle.Revision, sequence, success ? 1 : 0, chance, roll,
            SpeciesToken(battle.UnitB.Species), runtime.Data.CaptureSeals));

        if (success)
        {
            PetRecord captured;
            captured.Species = battle.UnitB.Species;
            captured.Level = battle.UnitB.Level;
            captured.Health = battle.UnitB.Health;
            captured.Mana = battle.UnitB.Mana;
            captured.ResourcesInitialized = true;
            runtime.Data.Pets[uint8(captured.Species)] = captured;
            PetRecord& storedPet = runtime.Data.Pets.at(uint8(captured.Species));
            InitializeCapturedMoves(runtime.Data, storedPet);
            for (SpeciesId& teamSpecies : runtime.Data.Team)
            {
                if (teamSpecies != SpeciesId::None)
                    continue;
                teamSpecies = captured.Species;
                break;
            }
            runtime.Data.ActiveSpecies = runtime.Data.Team[0];
            ++runtime.Data.Captures;
            FinishCapturedBattle(battle.Id);
            return;
        }

        SaveProfile(runtime.Data);
        battle.ActionA = PendingAction{};
        battle.ActionB = PendingAction{};
        std::vector<MoveEvent> moveEvents;
        std::vector<TickEvent> tickEvents;
        ResolveMove(battle, Side::B, SelectAIMove(battle.UnitB), moveEvents);
        if (battle.UnitA.Health > 0)
            ApplyEndTurn(battle, tickEvents);
        MarkFaintedCombatants(battle);
        SendEvents(battle, moveEvents, tickEvents);

        bool const reserveA = battle.UnitA.Health == 0 && HasLivingReserve(battle, Side::A);
        battle.AwaitingSwapA = reserveA;
        if (battle.UnitA.Health == 0 && battle.UnitB.Health == 0 && !reserveA)
            FinishBattle(battle.Id, Side::A, true, false, false);
        else if (battle.UnitA.Health == 0 && !reserveA)
            FinishBattle(battle.Id, Side::B, false, false, false);
        else if (battle.UnitB.Health == 0)
            FinishBattle(battle.Id, Side::A, false, false, false);
        else
        {
            ArmTurnDeadline(battle);
            SendStateToParticipants(battle);
            SendTurnToParticipants(battle);
        }
    }

    void ResolveRound(uint32 battleId)
    {
        auto itr = _battles.find(battleId);
        if (itr == _battles.end())
            return;

        Battle& battle = itr->second;
        if (!battle.ActionA.Set || !battle.ActionB.Set)
            return;

        battle.AutoResolveAtMs = 0;
        ++battle.Revision;
        std::vector<MoveEvent> moveEvents;
        std::vector<TickEvent> tickEvents;

        bool const priorityA = battle.ActionA.Kind == ActionKind::Swap || battle.UnitA.Status.Priority != 0;
        bool const priorityB = battle.ActionB.Kind == ActionKind::Swap || battle.UnitB.Status.Priority != 0;
        uint32 const speedA = EffectiveSpeed(battle.UnitA);
        uint32 const speedB = EffectiveSpeed(battle.UnitB);
        Side first = Side::A;
        if ((!priorityA && priorityB) || (priorityA == priorityB &&
            (speedB > speedA || (speedA == speedB && urand(0, 1)))))
            first = Side::B;
        Side const second = OtherSide(first);

        if (priorityA)
            battle.UnitA.Status.Priority = 0;
        if (priorityB)
            battle.UnitB.Status.Priority = 0;

        ResolveAction(battle, first, first == Side::A ? battle.ActionA : battle.ActionB, moveEvents);
        Combatant const& secondUnit = second == Side::A ? battle.UnitA : battle.UnitB;
        if (secondUnit.Health > 0)
            ResolveAction(battle, second, second == Side::A ? battle.ActionA : battle.ActionB, moveEvents);

        bool const faintedBeforeTicks = battle.UnitA.Health == 0 || battle.UnitB.Health == 0;
        if (!faintedBeforeTicks)
            ApplyEndTurn(battle, tickEvents);

        MarkFaintedCombatants(battle);

        SendEvents(battle, moveEvents, tickEvents);
        battle.ActionA = PendingAction{};
        battle.ActionB = PendingAction{};

        bool const reserveA = battle.UnitA.Health == 0 && HasLivingReserve(battle, Side::A);
        bool const reserveB = battle.UnitB.Health == 0 && HasLivingReserve(battle, Side::B);
        battle.AwaitingSwapA = reserveA;
        battle.AwaitingSwapB = reserveB;

        if (battle.UnitA.Health == 0 && battle.UnitB.Health == 0 && !reserveA && !reserveB)
        {
            FinishBattle(battle.Id, Side::A, true, false, false);
            return;
        }
        if (battle.UnitA.Health == 0 && !reserveA)
        {
            FinishBattle(battle.Id, Side::B, false, false, false);
            return;
        }
        if (battle.UnitB.Health == 0 && !reserveB)
        {
            FinishBattle(battle.Id, Side::A, false, false, false);
            return;
        }

        if (battle.UnitA.Health && !battle.AwaitingSwapA && battle.UnitA.DelayedMoveId)
        {
            battle.ActionA.Set = true;
            battle.ActionA.MoveSlot = 1;
        }
        if (battle.UnitB.Health && !battle.AwaitingSwapB && battle.UnitB.DelayedMoveId)
        {
            battle.ActionB.Set = true;
            battle.ActionB.MoveSlot = 1;
        }
        if (battle.Mode != BattleMode::PvP && battle.ActionA.Set && !battle.ActionB.Set)
        {
            battle.ActionB.Set = true;
            battle.ActionB.MoveSlot = SelectAIMove(battle.UnitB);
        }
        if (battle.ActionA.Set && battle.ActionB.Set)
            battle.AutoResolveAtMs = NowMs() + 750;

        ArmTurnDeadline(battle);

        SendStateToParticipants(battle);
        SendTurnToParticipants(battle);
    }

    void ResolveAction(Battle& battle, Side actorSide, PendingAction const& action, std::vector<MoveEvent>& events)
    {
        if (action.Kind == ActionKind::Swap)
            ResolveSwap(battle, actorSide, action.SwapSlot, events);
        else if (action.Kind == ActionKind::Potion)
            ResolvePotion(battle, actorSide, action.PotionItemId, events);
        else
            ResolveMove(battle, actorSide, action.MoveSlot, events);
    }

    void ResolveSwap(Battle& battle, Side actorSide, uint8 slot, std::vector<MoveEvent>& events)
    {
        MoveEvent event;
        event.Actor = actorSide;
        event.MoveToken = "swap";
        event.Hit = SwapActive(battle, actorSide, slot);
        Combatant const& actor = actorSide == Side::A ? battle.UnitA : battle.UnitB;
        Combatant const& target = actorSide == Side::A ? battle.UnitB : battle.UnitA;
        event.EffectToken = event.Hit ? SpeciesToken(actor.Species) : "invalid_swap";
        event.EffectTurns = slot + 1;
        event.ActorHealth = actor.Health;
        event.TargetHealth = target.Health;
        event.ActorMana = actor.Mana;
        event.TargetMana = target.Mana;
        events.push_back(event);
    }
    void ResolveMove(Battle& battle, Side actorSide, uint8 slot, std::vector<MoveEvent>& events)
    {
        Combatant& actor = actorSide == Side::A ? battle.UnitA : battle.UnitB;
        Combatant& target = actorSide == Side::A ? battle.UnitB : battle.UnitA;
        bool const releasingDelayed = actor.DelayedMoveId != 0;
        bool const noAffordableMove = !HasAffordableMove(actor);
        if (!releasingDelayed && slot == 0 && !noAffordableMove)
            return;
        bool const flail = !releasingDelayed && noAffordableMove;
        MoveDef const* move = releasingDelayed ? FindMove(actor.DelayedMoveId) :
            (flail ? nullptr : (slot >= 1 && slot <= MOVE_SLOT_COUNT ? FindMove(actor.Moves[slot - 1]) : nullptr));
        if (!flail && !move)
        {
            actor.DelayedMoveId = 0;
            return;
        }
        if (!flail && !releasingDelayed && !CanUseMove(actor, *move))
            return;
        MoveCategory const attackCategory = flail ? MoveCategory::Physical : move->Category;

        MoveEvent event;
        event.Actor = actorSide;
        event.MoveToken = flail ? FLAIL_MOVE_TOKEN : move->Token;
        uint8 const manaCost = flail || releasingDelayed ? 0 : EffectiveManaCost(actor, *move);
        event.ManaCost = manaCost;
        event.ActorHealth = actor.Health;
        event.TargetHealth = target.Health;
        event.ActorMana = actor.Mana;
        event.TargetMana = target.Mana;

        auto preserveDelayedDefense = [&]()
        {
            if (!releasingDelayed || !move)
                return;
            // End-of-round decay immediately removes one turn, so two keeps the defensive
            // phase alive through another round when the release action is status-blocked.
            if (move->AppliedEffect == Effect::TwoTurnProtect)
                actor.Status.Protected = std::max<uint8>(actor.Status.Protected, 2);
            else if (move->AppliedEffect == Effect::TwoTurnEvade)
                actor.Status.Evading = std::max<uint8>(actor.Status.Evading, 2);
        };

        if (actor.Status.Stun)
        {
            --actor.Status.Stun;
            preserveDelayedDefense();
            event.ManaCost = 0;
            event.EffectToken = "stun";
            events.push_back(event);
            return;
        }
        if (actor.Status.Major == MajorStatus::Sleep)
        {
            if (actor.Status.MajorTurns)
                --actor.Status.MajorTurns;
            preserveDelayedDefense();
            event.ManaCost = 0;
            event.Hit = false;
            event.EffectToken = actor.Status.MajorTurns ? "sleep" : "wake";
            if (!actor.Status.MajorTurns)
                actor.Status.Major = MajorStatus::None;
            events.push_back(event);
            return;
        }
        if (actor.Status.Major == MajorStatus::Freeze)
        {
            bool const selectedFireMove = !flail && move && move->Type == Element::Fire;
            bool const thawed = selectedFireMove || urand(1, 100) <= 20 ||
                (actor.Status.MajorTurns && --actor.Status.MajorTurns == 0);
            if (!thawed)
            {
                preserveDelayedDefense();
                event.ManaCost = 0;
                event.Hit = false;
                event.EffectToken = "freeze";
                events.push_back(event);
                return;
            }
            actor.Status.Major = MajorStatus::None;
            actor.Status.MajorTurns = 0;
        }
        if (actor.Status.Major == MajorStatus::Paralysis && urand(1, 100) <= 25)
        {
            preserveDelayedDefense();
            event.ManaCost = 0;
            event.Hit = false;
            event.EffectToken = "paralysis";
            events.push_back(event);
            return;
        }

        uint32 const manaBefore = actor.Mana;
        if (releasingDelayed)
        {
            actor.DelayedMoveId = 0;
            if (move->AppliedEffect == Effect::TwoTurnProtect)
                actor.Status.Protected = 0;
            else if (move->AppliedEffect == Effect::TwoTurnEvade)
                actor.Status.Evading = 0;
        }
        else if (!flail)
            actor.Mana -= manaCost;

        if (!flail && !releasingDelayed &&
            (move->AppliedEffect == Effect::TwoTurnProtect || move->AppliedEffect == Effect::TwoTurnEvade))
        {
            actor.DelayedMoveId = move->Id;
            if (move->AppliedEffect == Effect::TwoTurnProtect)
                actor.Status.Protected = std::max<uint8>(actor.Status.Protected, 2);
            else
                actor.Status.Evading = std::max<uint8>(actor.Status.Evading, 2);
            event.Hit = true;
            event.EffectToken = "charging";
            event.EffectTurns = 1;
            event.ActorMana = actor.Mana;
            events.push_back(event);
            return;
        }

        uint32 accuracy = flail ? 100 : std::min<uint32>(100, uint32(move->Accuracy) + actor.AccuracyBonus);
        if (!flail && actor.Status.AccuracyDown)
            accuracy = accuracy > 15 ? accuracy - 15 : 1;
        uint8 successfulHits = 1;
        if (!flail && move->AppliedEffect == Effect::MultiHitThree)
        {
            successfulHits = 0;
            for (uint8 hit = 0; hit < 3; ++hit)
                if (urand(1, 100) <= accuracy)
                    ++successfulHits;
        }
        else if (urand(1, 100) > accuracy)
        {
            event.ActorMana = actor.Mana;
            events.push_back(event);
            return;
        }
        if (!successfulHits)
        {
            event.ActorMana = actor.Mana;
            event.EffectToken = "multi_hit_0";
            events.push_back(event);
            return;
        }

        if (!flail && move->Power && target.Status.Evading)
        {
            target.Status.Evading = 0;
            event.ActorMana = actor.Mana;
            event.EffectToken = "evaded";
            events.push_back(event);
            return;
        }

        event.Hit = true;
        uint16 power = flail ? uint16(_config.FlailPower) : move->Power;
        uint8 const progressionTier = flail ? 3 : MoveProgressionTier(actor.Species, move->Id);
        Element damageType = flail ? Element::Earth : move->Type;
        if (!flail)
        {
            switch (move->AppliedEffect)
            {
                case Effect::BurnBonus:
                    if (target.Status.Major == MajorStatus::Burn)
                        power = 32;
                    break;
                case Effect::PoisonBonus:
                    if (target.Status.Major == MajorStatus::Poison)
                        power = 42;
                    break;
                case Effect::SleepDrain:
                    if (target.Status.Major == MajorStatus::Sleep)
                        power = 32;
                    break;
                case Effect::ManaPower:
                    power = uint16(std::min<uint32>(34, 18 + manaBefore / 10));
                    break;
                case Effect::AdaptiveType:
                {
                    Element const targetType = FindSpecies(target.Species)->Type;
                    uint32 bestModifier = 0;
                    for (Element candidate : { Element::Fire, Element::Water, Element::Nature, Element::Earth, Element::Storm })
                    {
                        uint32 const modifier = TypeModifierPercent(candidate, targetType);
                        if (modifier > bestModifier)
                        {
                            bestModifier = modifier;
                            damageType = candidate;
                        }
                    }
                    break;
                }
                case Effect::MultiHitThree:
                    power = uint16(power * successfulHits);
                    break;
                default:
                    break;
            }
            if (power)
                power = uint16(std::min<uint32>(std::numeric_limits<uint16>::max(),
                    ScaleMoveMagnitude(power, progressionTier)));
        }

        if (power)
        {
            uint32 const modifier = flail ? 100 : TypeModifierPercent(damageType, FindSpecies(target.Species)->Type);
            uint32 damageBonus = 100;
            if (!flail && actor.ElementDamageBonus && actor.BonusElement == damageType)
                damageBonus += actor.ElementDamageBonus;
            if (actor.Ability == Passive::BurnFury && actor.Status.Major == MajorStatus::Burn)
                damageBonus += 10;
            if (actor.Ability == Passive::DreamWalker && target.Status.Major == MajorStatus::Sleep)
                damageBonus += 20;
            if (actor.Ability == Passive::SearingMomentum && attackCategory == MoveCategory::Physical)
                damageBonus += 15;
            if (actor.Ability == Passive::CalderaCore && damageType == Element::Fire)
                damageBonus += 15;
            if (actor.Ability == Passive::ApexToxin && target.Status.Major == MajorStatus::Poison)
                damageBonus += 25;
            if (actor.Ability == Passive::DreamSovereign && target.Status.Major == MajorStatus::Sleep)
                damageBonus += 30;
            if (actor.Ability == Passive::PrismaticFeast && attackCategory == MoveCategory::Special)
                damageBonus += 10;
            if (actor.Ability == Passive::WildfirePursuit && target.Status.Major != MajorStatus::None)
                damageBonus += 20;
            if (actor.Ability == Passive::FaultlineForce && attackCategory == MoveCategory::Physical)
                damageBonus += 15;
            if (actor.Ability == Passive::StormMind && attackCategory == MoveCategory::Special)
                damageBonus += 15;
            if (attackCategory == MoveCategory::Physical)
                damageBonus += actor.PhysicalDamageBonus;
            else if (attackCategory == MoveCategory::Special)
                damageBonus += actor.SpecialDamageBonus;
            if (actor.ConditionalDamageBonus &&
                ((actor.ConditionalAnyMajorStatus && target.Status.Major != MajorStatus::None) ||
                 (!actor.ConditionalAnyMajorStatus && actor.ConditionalTargetStatus != MajorStatus::None &&
                  target.Status.Major == actor.ConditionalTargetStatus)))
                damageBonus += actor.ConditionalDamageBonus;
            uint64 numerator = uint64(power) * EffectiveAttack(actor, attackCategory) *
                modifier * damageBonus * urand(90, 110);
            uint64 denominator = uint64(std::max<uint32>(1, EffectiveDefense(target))) * 100 * 100 * 100;
            uint32 damage = std::max<uint32>(1, uint32((numerator + denominator / 2) / denominator));
            if (!flail && urand(1, 100) <= 5 + actor.CriticalBonus)
            {
                damage = damage * 3 / 2;
                event.EffectToken = "critical";
            }

            bool const piercesSleepingShield = !flail && move->AppliedEffect == Effect::SleepPierce &&
                target.Status.Major == MajorStatus::Sleep;
            if (target.Status.Shield && !piercesSleepingShield)
                damage = std::max<uint32>(1, damage * (100 - target.ShieldReduction) / 100);
            if (target.Status.Protected)
            {
                damage = std::max<uint32>(1, damage * 30 / 100);
                target.Status.Protected = 0;
            }
            if (!flail && damageType == Element::Earth && target.Ability == Passive::EarthGlide)
                damage = std::max<uint32>(1, damage * 75 / 100);
            if (!flail && damageType == Element::Earth && target.Ability == Passive::Jetstream)
                damage = std::max<uint32>(1, damage * 50 / 100);
            if (!flail && attackCategory == MoveCategory::Physical && target.Ability == Passive::MoltenBulwark)
                damage = std::max<uint32>(1, damage * 85 / 100);
            if (!flail && attackCategory == MoveCategory::Special && target.Ability == Passive::ReefArmor)
                damage = std::max<uint32>(1, damage * 85 / 100);
            if (!flail && attackCategory == MoveCategory::Physical && target.PhysicalReduction)
                damage = std::max<uint32>(1, damage * (100 - target.PhysicalReduction) / 100);
            if (!flail && attackCategory == MoveCategory::Special && target.SpecialReduction)
                damage = std::max<uint32>(1, damage * (100 - target.SpecialReduction) / 100);
            if (!flail && damageType == Element::Earth && target.EarthReduction)
                damage = std::max<uint32>(1, damage * (100 - target.EarthReduction) / 100);
            if (target.FirstDamageGuardAvailable)
            {
                damage = std::max<uint32>(1, damage * 70 / 100);
                target.FirstDamageGuardAvailable = false;
            }
            damage = std::min(damage, target.Health); target.Health -= damage; event.Damage = damage;

            if (!flail && attackCategory == MoveCategory::Special && target.Ability == Passive::ManaFeed)
                target.Mana = std::min(target.MaxMana, target.Mana + 2);
            if (!flail && attackCategory == MoveCategory::Special && target.Ability == Passive::PrismaticFeast)
                target.Mana = std::min(target.MaxMana, target.Mana + 4);
            if (!flail && attackCategory == MoveCategory::Special && target.Ability == Passive::StormMind)
                target.Mana = std::min(target.MaxMana, target.Mana + 3);
            if (!flail && attackCategory == MoveCategory::Special && target.ManaOnSpecialHit)
                target.Mana = std::min(target.MaxMana, target.Mana + target.ManaOnSpecialHit);
            if (!flail && attackCategory == MoveCategory::Physical && target.Ability == Passive::VenomContact &&
                actor.Health && actor.Status.Major == MajorStatus::None && urand(1, 100) <= 20)
                ApplyMajorStatus(actor, MajorStatus::Poison, 0, target, event);
            if (!flail && attackCategory == MoveCategory::Physical && target.Ability == Passive::ApexToxin &&
                actor.Health && actor.Status.Major == MajorStatus::None && urand(1, 100) <= 35)
                ApplyMajorStatus(actor, MajorStatus::Poison, 0, target, event);
            if (!flail && attackCategory == MoveCategory::Physical && target.Ability == Passive::BriarReprisal &&
                actor.Health && actor.Status.Major == MajorStatus::None && urand(1, 100) <= 30)
                ApplyMajorStatus(actor, MajorStatus::Poison, 0, target, event);
            if (!flail && attackCategory == MoveCategory::Physical && target.Ability == Passive::StormCharge &&
                actor.Health && urand(1, 100) <= 20)
                actor.Status.Slow = std::max<uint8>(actor.Status.Slow, AdjustNegativeDuration(actor, 2));
            if (!flail && attackCategory == MoveCategory::Physical && target.Ability == Passive::Thundercoat &&
                actor.Health && actor.Status.Major == MajorStatus::None && urand(1, 100) <= 30)
                ApplyMajorStatus(actor, MajorStatus::Paralysis, 0, target, event);
            if (!flail && attackCategory == MoveCategory::Physical && target.Ability == Passive::MoltenBulwark &&
                actor.Health && actor.Status.Major == MajorStatus::None && urand(1, 100) <= 25)
                ApplyMajorStatus(actor, MajorStatus::Burn, 0, target, event);
            if (!flail && attackCategory == MoveCategory::Physical && target.ContactStatusChance && actor.Health &&
                actor.Status.Major == MajorStatus::None && urand(1, 100) <= target.ContactStatusChance)
                ApplyMajorStatus(actor, target.ContactStatus, 0, target, event);
            if (!flail && attackCategory == MoveCategory::Physical && target.Status.Spikes && actor.Health)
            {
                uint32 const recoil = std::min(actor.Health, std::max<uint32>(1, actor.MaxHealth / 12));
                actor.Health -= recoil;
                event.Recoil += recoil;
            }
            if (!flail && attackCategory == MoveCategory::Physical && target.Status.EmberWard &&
                actor.Health && actor.Status.Major == MajorStatus::None && urand(1, 100) <= 20)
                ApplyMajorStatus(actor, MajorStatus::Burn, 0, target, event);
            if (!flail && damageType == Element::Fire && target.Status.Major == MajorStatus::Freeze)
            {
                target.Status.Major = MajorStatus::None;
                target.Status.MajorTurns = 0;
            }
        }
        if (flail && actor.Health)
        {
            event.Recoil = std::min(actor.Health, std::max<uint32>(1, actor.MaxHealth * _config.FlailRecoilPercent / 100));
            if (actor.Ability == Passive::Stonewall)
                event.Recoil = std::max<uint32>(1, event.Recoil * 75 / 100);
            if (actor.Ability == Passive::FaultlineForce)
                event.Recoil = std::max<uint32>(1, event.Recoil * 60 / 100);
            if (actor.RecoilReduction)
                event.Recoil = std::max<uint32>(1, event.Recoil * (100 - actor.RecoilReduction) / 100);
            actor.Health -= event.Recoil;
        }
        else if (!flail && move->AppliedEffect != Effect::None)
        {
            auto rollEffect = [&](Effect effect, uint8 baseChance)
            {
                uint32 chance = baseChance + MoveEffectChanceBonus(progressionTier);
                if (effect == Effect::Burn || effect == Effect::BurnRecoil)
                    chance += actor.BurnChanceBonus;
                if (effect == Effect::Poison)
                    chance += actor.PoisonChanceBonus;
                if (effect == Effect::Paralysis)
                    chance += actor.ParalysisChanceBonus;
                if (effect == Effect::Freeze)
                    chance += actor.FreezeChanceBonus;
                if (effect == Effect::Stun || effect == Effect::StunSelfSlow)
                    chance += actor.StunChanceBonus;
                return chance >= 100 || urand(1, 100) <= chance;
            };

            event.EffectToken = EffectToken(move->AppliedEffect);
            event.EffectTurns = move->EffectTurns;
            switch (move->AppliedEffect)
            {
                case Effect::Burn:
                case Effect::Poison:
                case Effect::Paralysis:
                case Effect::Sleep:
                case Effect::Freeze:
                {
                    MajorStatus const major = EffectMajorStatus(move->AppliedEffect);
                    if (!rollEffect(move->AppliedEffect, move->EffectChance) ||
                        !ApplyMajorStatus(target, major, move->EffectTurns, actor, event))
                    {
                        event.EffectToken = "resisted";
                        event.EffectTurns = 0;
                    }
                    break;
                }
                case Effect::Stun:
                    if (rollEffect(move->AppliedEffect, move->EffectChance) && target.Health)
                        target.Status.Stun = std::max<uint8>(target.Status.Stun, AdjustNegativeDuration(target, move->EffectTurns));
                    else
                        event.EffectToken = "none";
                    break;
                case Effect::Slow:
                    if (rollEffect(move->AppliedEffect, move->EffectChance) && target.Health)
                        target.Status.Slow = std::max<uint8>(target.Status.Slow, AdjustNegativeDuration(target, move->EffectTurns));
                    else
                        event.EffectToken = "none";
                    break;
                case Effect::Shield:
                    actor.Status.Shield = std::max(actor.Status.Shield, move->EffectTurns);
                    break;
                case Effect::AttackBuff:
                    actor.Status.AttackBuff = std::max(actor.Status.AttackBuff, move->EffectTurns);
                    break;
                case Effect::Heal:
                {
                    uint32 old = actor.Health;
                    uint32 bonus = actor.HealingBonus;
                    if (actor.Ability == Passive::WaterFlow || actor.Ability == Passive::GroveSoul)
                        bonus += 10;
                    if (actor.Ability == Passive::RiverRenewal)
                        bonus += 20;
                    uint32 const healingPower = ScaleMoveMagnitude(move->HealPower, progressionTier);
                    actor.Health = std::min(actor.MaxHealth, actor.Health + healingPower * (100 + bonus) / 100);
                    event.Heal = actor.Health - old;
                    break;
                }
                case Effect::Drain:
                {
                    uint32 old = actor.Health;
                    uint32 drainPercent = move->DrainPercent + actor.DrainBonus;
                    if (actor.Ability == Passive::FireHeart && move->Type == Element::Fire)
                        drainPercent += 15;
                    if (actor.Ability == Passive::RiverRenewal && move->Type == Element::Water)
                        drainPercent += 15;
                    actor.Health = std::min(actor.MaxHealth, actor.Health + event.Damage *
                        drainPercent / 100);
                    event.Heal = actor.Health - old;
                    break;
                }
                case Effect::AccuracyDown:
                    target.Status.AccuracyDown = std::max<uint8>(target.Status.AccuracyDown,
                        AdjustNegativeDuration(target, move->EffectTurns));
                    break;
                case Effect::SelfDebuff:
                    actor.Status.AttackDebuff = std::max<uint8>(actor.Status.AttackDebuff, move->EffectTurns);
                    actor.Status.Slow = std::max<uint8>(actor.Status.Slow, move->EffectTurns);
                    break;
                case Effect::EmberWard:
                    actor.Status.Shield = std::max<uint8>(actor.Status.Shield, move->EffectTurns);
                    actor.Status.EmberWard = std::max<uint8>(actor.Status.EmberWard, move->EffectTurns);
                    break;
                case Effect::BurnBonus:
                case Effect::PoisonBonus:
                case Effect::ManaPower:
                case Effect::AdaptiveType:
                case Effect::SleepPierce:
                    break;
                case Effect::MultiHitThree:
                    event.EffectTurns = successfulHits;
                    break;
                case Effect::BurnRecoil:
                {
                    if (rollEffect(move->AppliedEffect, move->EffectChance))
                        ApplyMajorStatus(target, MajorStatus::Burn, 0, actor, event);
                    uint32 recoil = std::min(actor.Health, std::max<uint32>(1, actor.MaxHealth / 16));
                    if (actor.Ability == Passive::Stonewall)
                        recoil = std::max<uint32>(1, recoil * 75 / 100);
                    if (actor.Ability == Passive::FaultlineForce)
                        recoil = std::max<uint32>(1, recoil * 60 / 100);
                    if (actor.RecoilReduction)
                        recoil = std::max<uint32>(1, recoil * (100 - actor.RecoilReduction) / 100);
                    actor.Health -= recoil;
                    event.Recoil += recoil;
                    break;
                }
                case Effect::HealSleep:
                {
                    uint32 const old = actor.Health;
                    uint32 bonus = actor.HealingBonus;
                    if (actor.Ability == Passive::WaterFlow || actor.Ability == Passive::GroveSoul)
                        bonus += 10;
                    if (actor.Ability == Passive::RiverRenewal)
                        bonus += 20;
                    uint32 const healingPercent = std::min<uint32>(100,
                        ScaleMoveMagnitude(25, progressionTier));
                    uint32 const healing = actor.MaxHealth * healingPercent * (100 + bonus) / 100 / 100;
                    actor.Health = std::min(actor.MaxHealth, actor.Health + healing);
                    event.Heal = actor.Health - old;
                    if (actor.Status.Major == MajorStatus::None && !IsStatusImmune(actor, MajorStatus::Sleep))
                    {
                        actor.Status.Major = MajorStatus::Sleep;
                        actor.Status.MajorTurns = 1;
                    }
                    break;
                }
                case Effect::ShieldCureBurn:
                    actor.Status.Shield = std::max<uint8>(actor.Status.Shield, move->EffectTurns);
                    if (actor.Status.Major == MajorStatus::Burn)
                    {
                        actor.Status.Major = MajorStatus::None;
                        actor.Status.MajorTurns = 0;
                    }
                    break;
                case Effect::CleanseShield:
                    actor.Status.Major = MajorStatus::None;
                    actor.Status.MajorTurns = 0;
                    actor.Status.Slow = 0;
                    actor.Status.AccuracyDown = 0;
                    actor.Status.Shield = std::max<uint8>(actor.Status.Shield, move->EffectTurns);
                    break;
                case Effect::SleepDrain:
                {
                    uint32 const old = actor.Health;
                    uint32 const drainPercent = (target.Status.Major == MajorStatus::Sleep ? 75 : 50) + actor.DrainBonus;
                    actor.Health = std::min(actor.MaxHealth, actor.Health + event.Damage * drainPercent / 100);
                    event.Heal = actor.Health - old;
                    break;
                }
                case Effect::ConditionalSleep:
                    if (target.Status.Major != MajorStatus::None && target.Status.Major != MajorStatus::Sleep &&
                        rollEffect(move->AppliedEffect, move->EffectChance))
                    {
                        MajorStatus const previousMajor = target.Status.Major;
                        uint8 const previousTurns = target.Status.MajorTurns;
                        target.Status.Major = MajorStatus::None;
                        target.Status.MajorTurns = 0;
                        if (!ApplyMajorStatus(target, MajorStatus::Sleep, 0, actor, event))
                        {
                            target.Status.Major = previousMajor;
                            target.Status.MajorTurns = previousTurns;
                            event.EffectToken = "resisted";
                            event.EffectTurns = 0;
                        }
                    }
                    break;
                case Effect::TwoTurnProtect:
                    event.EffectToken = "release";
                    break;
                case Effect::ContactRecoil:
                    actor.Status.Spikes = std::max<uint8>(actor.Status.Spikes, move->EffectTurns);
                    break;
                case Effect::StunSelfSlow:
                    if (rollEffect(move->AppliedEffect, move->EffectChance) && target.Health)
                        target.Status.Stun = std::max<uint8>(target.Status.Stun, AdjustNegativeDuration(target, 1));
                    actor.Status.Slow = std::max<uint8>(actor.Status.Slow, 2);
                    break;
                case Effect::ManaSteal:
                {
                    uint32 wanted = move->HealPower;
                    if (move->Id == 45)
                        wanted = std::max<uint32>(wanted, target.MaxMana / 10);
                    wanted = ScaleMoveMagnitude(wanted, progressionTier);
                    uint32 const stolen = std::min(target.Mana, wanted);
                    target.Mana -= stolen;
                    actor.Mana = std::min(actor.MaxMana, actor.Mana + stolen);
                    event.ManaRestore = stolen;
                    break;
                }
                case Effect::Overclock:
                    actor.Status.AttackBuff = std::max<uint8>(actor.Status.AttackBuff, move->EffectTurns);
                    actor.Status.SpeedBuff = std::max<uint8>(actor.Status.SpeedBuff, move->EffectTurns);
                    actor.Status.Overclock = std::max<uint8>(actor.Status.Overclock, move->EffectTurns);
                    break;
                case Effect::HealSelfSlow:
                {
                    uint32 const old = actor.Health;
                    uint32 bonus = actor.HealingBonus;
                    if (actor.Ability == Passive::WaterFlow || actor.Ability == Passive::GroveSoul)
                        bonus += 10;
                    if (actor.Ability == Passive::RiverRenewal)
                        bonus += 20;
                    uint32 const healingPercent = std::min<uint32>(100,
                        ScaleMoveMagnitude(move->HealPower, progressionTier));
                    uint32 const healing = actor.MaxHealth * healingPercent * (100 + bonus) / 100 / 100;
                    actor.Health = std::min(actor.MaxHealth, actor.Health + healing);
                    event.Heal = actor.Health - old;
                    actor.Status.Slow = std::max<uint8>(actor.Status.Slow, move->EffectTurns);
                    break;
                }
                case Effect::ManaRefund:
                    if (manaBefore * 2 >= actor.MaxMana)
                    {
                        uint32 const old = actor.Mana;
                        actor.Mana = std::min(actor.MaxMana, actor.Mana +
                            ScaleMoveMagnitude(move->HealPower, progressionTier));
                        event.ManaRestore = actor.Mana - old;
                    }
                    break;
                case Effect::SpeedPriority:
                    actor.Status.SpeedBuff = std::max<uint8>(actor.Status.SpeedBuff, move->EffectTurns);
                    actor.Status.Priority = 1;
                    break;
                case Effect::TwoTurnEvade:
                    event.EffectToken = "release";
                    break;
                case Effect::None:
                    break;
            }
        }

        event.ActorHealth = actor.Health;
        event.TargetHealth = target.Health;
        event.ActorMana = actor.Mana;
        event.TargetMana = target.Mana;
        events.push_back(event);
    }
    uint8 AdjustNegativeDuration(Combatant const& unit, uint8 turns) const
    {
        uint8 reduction = unit.NegativeDurationReduction +
            ((unit.Ability == Passive::Clockwork || unit.Ability == Passive::RewindSpring) ? 1 : 0);
        return turns > reduction ? turns - reduction : 1;
    }

    bool IsStatusImmune(Combatant const& unit, MajorStatus status) const
    {
        SpeciesDef const* species = FindSpecies(unit.Species);
        if (species && status == MajorStatus::Burn && species->Type == Element::Fire && unit.Ability != Passive::BurnFury)
            return true;
        if (species && status == MajorStatus::Paralysis && species->Type == Element::Storm)
            return true;
        if (unit.Immunity == status || unit.EquipmentImmunity == status)
            return true;
        if (status == MajorStatus::Poison &&
            (unit.Ability == Passive::VenomContact || unit.Ability == Passive::BriarReprisal))
            return true;
        if (status == MajorStatus::Sleep && unit.Ability == Passive::DreamWalker)
            return true;
        if (status == MajorStatus::Paralysis && unit.Ability == Passive::ParalysisImmune)
            return true;
        if ((status == MajorStatus::Paralysis || status == MajorStatus::Freeze) && unit.Ability == Passive::Permafrost)
            return true;
        if (status == MajorStatus::Poison && unit.Ability == Passive::ApexToxin)
            return true;
        if (status == MajorStatus::Sleep && unit.Ability == Passive::DreamSovereign)
            return true;
        return false;
    }

    bool ApplyMajorStatus(Combatant& target, MajorStatus status, uint8 turns, Combatant const& source, MoveEvent& event) const
    {
        if (!target.Health || target.Status.Major != MajorStatus::None || IsStatusImmune(target, status) ||
            urand(1, 100) <= target.StatusResistance)
            return false;

        target.Status.Major = status;
        if (status == MajorStatus::Sleep)
            target.Status.MajorTurns = AdjustNegativeDuration(target, turns ? turns : uint8(urand(1, 3)));
        else if (status == MajorStatus::Freeze)
        {
            uint8 freezeTurns = turns ? turns : uint8(urand(1, 3));
            uint8 reduction = target.FreezeDurationReduction +
                ((target.Ability == Passive::Clockwork || target.Ability == Passive::RewindSpring) ? 1 : 0);
            target.Status.MajorTurns = freezeTurns > reduction ? freezeTurns - reduction : 1;
        }
        else
            target.Status.MajorTurns = 0;
        event.EffectTurns = target.Status.MajorTurns;
        (void)source;
        return true;
    }

    uint32 EffectiveAttack(Combatant const& unit, MoveCategory category) const
    {
        uint32 attack = unit.Status.AttackBuff ? unit.Attack * 125 / 100 : unit.Attack;
        if (unit.Status.AttackDebuff)
            attack = std::max<uint32>(1, attack * 75 / 100);
        if (category == MoveCategory::Physical && unit.Status.Major == MajorStatus::Burn && unit.Ability != Passive::BurnFury)
            attack = std::max<uint32>(1, attack / 2);
        return attack;
    }

    uint32 EffectiveDefense(Combatant const& unit) const
    {
        uint32 defense = unit.Defense;
        if (unit.Ability == Passive::LastStand && unit.Health * 2 < unit.MaxHealth)
            defense = defense * 120 / 100;
        if (unit.Ability == Passive::LivingBastion && unit.Health * 2 < unit.MaxHealth)
            defense = defense * 130 / 100;
        if (unit.Ability == Passive::MountainHeart && unit.Health * 2 < unit.MaxHealth)
            defense = defense * 130 / 100;
        if (unit.Ability == Passive::Permafrost)
            defense = defense * 115 / 100;
        if (unit.LowHealthDefenseBonus && unit.Health * 2 < unit.MaxHealth)
            defense = defense * (100 + unit.LowHealthDefenseBonus) / 100;
        return defense;
    }

    uint32 EffectiveSpeed(Combatant const& unit) const
    {
        uint32 speed = unit.Speed;
        if (unit.Ability == Passive::FirstRoundHaste && unit.Round == 1)
            speed = speed * 120 / 100;
        if (unit.Ability == Passive::SearingMomentum)
            speed = speed * 115 / 100;
        if (unit.Ability == Passive::Jetstream)
            speed = speed * 110 / 100;
        if (unit.Ability == Passive::WildfirePursuit)
            speed = speed * 115 / 100;
        if (unit.SpeedBonus)
            speed = speed * (100 + unit.SpeedBonus) / 100;
        if (unit.FirstRoundSpeedBonus && unit.Round == 1)
            speed = speed * (100 + unit.FirstRoundSpeedBonus) / 100;
        if (unit.Status.SpeedBuff)
            speed = speed * 125 / 100;
        if (unit.Status.Major == MajorStatus::Paralysis)
            speed = std::max<uint32>(1, speed / 2);
        if (unit.Status.Slow)
            speed = speed > 4 ? speed - 4 : 1;
        return speed;
    }

    void ApplyEndTurn(Battle& battle, std::vector<TickEvent>& ticks)
    {
        ApplyMajorStatusTick(battle.UnitA, Side::A, ticks);
        ApplyMajorStatusTick(battle.UnitB, Side::B, ticks);
        ApplyOverclockTick(battle.UnitA, Side::A, ticks);
        ApplyOverclockTick(battle.UnitB, Side::B, ticks);
        ApplyPassiveRecovery(battle.UnitA);
        ApplyPassiveRecovery(battle.UnitB);
        DecayRoundStatuses(battle.UnitA);
        DecayRoundStatuses(battle.UnitB);
        ++battle.UnitA.Round;
        ++battle.UnitB.Round;
    }

    void ApplyMajorStatusTick(Combatant& unit, Side side, std::vector<TickEvent>& ticks)
    {
        if (!unit.Health || (unit.Status.Major != MajorStatus::Burn && unit.Status.Major != MajorStatus::Poison))
            return;

        uint32 damage = std::max<uint32>(1, unit.MaxHealth /
            (unit.Status.Major == MajorStatus::Burn ? 16 : 8));
        if (unit.PeriodicReduction)
            damage = std::max<uint32>(1, damage * (100 - unit.PeriodicReduction) / 100);
        damage = std::min(damage, unit.Health);
        unit.Health -= damage;
        ticks.push_back({ side, MajorStatusToken(unit.Status.Major), damage, unit.Health });
    }

    void ApplyOverclockTick(Combatant& unit, Side side, std::vector<TickEvent>& ticks)
    {
        if (!unit.Health || !unit.Status.Overclock)
            return;

        uint32 const damage = std::min(unit.Health, std::max<uint32>(1, unit.MaxHealth / 16));
        unit.Health -= damage;
        ticks.push_back({ side, "overclock", damage, unit.Health });
    }

    void ApplyPassiveRecovery(Combatant& unit)
    {
        if (unit.Health && unit.Ability == Passive::NaturalRecovery && unit.Status.Major != MajorStatus::Poison)
            unit.Health = std::min(unit.MaxHealth, unit.Health + std::max<uint32>(1, unit.MaxHealth / 32));
        if (unit.Health && unit.Ability == Passive::DeepReservoir && unit.Status.Shield)
            unit.Health = std::min(unit.MaxHealth, unit.Health + std::max<uint32>(1, unit.MaxHealth / 24));
        if (unit.Health && unit.Ability == Passive::RewindSpring && unit.Status.Major == MajorStatus::None)
            unit.Health = std::min(unit.MaxHealth, unit.Health + std::max<uint32>(1, unit.MaxHealth / 48));
        if (unit.Health && unit.Ability == Passive::ReefArmor && unit.Status.Shield)
            unit.Health = std::min(unit.MaxHealth, unit.Health + std::max<uint32>(1, unit.MaxHealth / 32));
        if (unit.Health && unit.Ability == Passive::GroveSoul && unit.Status.Major != MajorStatus::Poison)
            unit.Health = std::min(unit.MaxHealth, unit.Health + std::max<uint32>(1, unit.MaxHealth / 24));
        if (unit.Health && unit.RecoveryDivisor &&
            (!unit.RecoveryRequiresShield || unit.Status.Shield) &&
            (!unit.RecoveryRequiresClearMajor || unit.Status.Major == MajorStatus::None) &&
            (!unit.RecoveryBlockedByPoison || unit.Status.Major != MajorStatus::Poison))
            unit.Health = std::min(unit.MaxHealth,
                unit.Health + std::max<uint32>(1, unit.MaxHealth / unit.RecoveryDivisor));
    }

    static void DecayRoundStatuses(Combatant& unit)
    {
        if (unit.Status.Shield) --unit.Status.Shield;
        if (unit.Status.AttackBuff) --unit.Status.AttackBuff;
        if (unit.Status.AttackDebuff) --unit.Status.AttackDebuff;
        if (unit.Status.SpeedBuff) --unit.Status.SpeedBuff;
        if (unit.Status.Slow) --unit.Status.Slow;
        if (unit.Status.AccuracyDown) --unit.Status.AccuracyDown;
        if (unit.Status.EmberWard) --unit.Status.EmberWard;
        if (unit.Status.Spikes) --unit.Status.Spikes;
        if (unit.Status.Overclock) --unit.Status.Overclock;
        if (unit.Status.Protected) --unit.Status.Protected;
        if (unit.Status.Evading) --unit.Status.Evading;
    }

    void SendEvents(Battle& battle, std::vector<MoveEvent> const& moves, std::vector<TickEvent> const& ticks)
    {
        for (MoveEvent const& event : moves)
        {
            uint32 const sequence = ++battle.EventSequence;
            SendMoveEventForSide(battle, Side::A, event, sequence);
            if (battle.Mode == BattleMode::PvP)
                SendMoveEventForSide(battle, Side::B, event, sequence);
        }

        for (TickEvent const& event : ticks)
        {
            uint32 const sequence = ++battle.EventSequence;
            SendTickEventForSide(battle, Side::A, event, sequence);
            if (battle.Mode == BattleMode::PvP)
                SendTickEventForSide(battle, Side::B, event, sequence);
        }
    }

    void SendMoveEventForSide(Battle const& battle, Side viewer, MoveEvent const& event, uint32 sequence)
    {
        Player* player = FindPlayer(viewer == Side::A ? battle.PlayerA : battle.PlayerB);
        if (!player) return;
        char const actor = event.Actor == viewer ? 'P' : 'E';
        if (event.ItemEntry)
        {
            // Keep the original restoration fields in place for protocol-v3 clients, then append an
            // authoritative result so a moved/deleted last stack is distinguishable from a valid 0-point restore.
            Send(player, Acore::StringFormat("EVT|{}|{}|{}|{}|ITEM|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}",
                battle.Id, battle.Revision, sequence, actor, event.ItemEntry, event.Heal,
                event.ManaRestore, event.ActorHealth, event.ActorMana, event.Hit ? 1 : 0, event.EffectToken,
                event.BaseHealthRestore, event.BaseManaRestore, event.HealthWaste, event.ManaWaste));
            return;
        }
        Send(player, Acore::StringFormat("EVT|{}|{}|{}|{}|MOVE|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}",
            battle.Id, battle.Revision, sequence, actor, event.MoveToken, event.Hit ? 1 : 0,
            event.Damage, event.Heal, event.EffectToken, uint32(event.EffectTurns), event.ActorHealth, event.TargetHealth,
            event.ActorMana, event.TargetMana, uint32(event.ManaCost), event.Recoil));
    }

    void SendTickEventForSide(Battle const& battle, Side viewer, TickEvent const& event, uint32 sequence)
    {
        Player* player = FindPlayer(viewer == Side::A ? battle.PlayerA : battle.PlayerB);
        if (!player)
            return;

        char const target = event.Target == viewer ? 'P' : 'E';
        Send(player, Acore::StringFormat("EVT|{}|{}|{}|{}|TICK|{}|{}|{}",
            battle.Id, battle.Revision, sequence, target, event.StatusToken, event.Damage, event.Health));
    }

    void HandleTurnTimeout(uint32 battleId)
    {
        auto itr = _battles.find(battleId);
        if (itr == _battles.end())
            return;

        Battle& battle = itr->second;
        battle.TurnDeadlineMs = 0;

        if (battle.AwaitingSwapA || battle.AwaitingSwapB)
        {
            auto replace = [&](Side side)
            {
                bool& awaiting = side == Side::A ? battle.AwaitingSwapA : battle.AwaitingSwapB;
                if (!awaiting)
                    return;
                uint8 const count = side == Side::A ? battle.TeamCountA : battle.TeamCountB;
                uint8 const active = side == Side::A ? battle.ActiveTeamA : battle.ActiveTeamB;
                for (uint8 slot = 0; slot < count; ++slot)
                {
                    if (slot != active && RosterMember(battle, side, slot).Health > 0)
                    {
                        std::vector<MoveEvent> events;
                        ResolveSwap(battle, side, slot, events);
                        SendEvents(battle, events, {});
                        awaiting = false;
                        break;
                    }
                }
            };
            ++battle.Revision;
            replace(Side::A);
            replace(Side::B);
            ArmTurnDeadline(battle);
            SendStateToParticipants(battle);
            SendTurnToParticipants(battle);
            return;
        }
        if (!battle.ActionA.Set)
        {
            if (battle.Mode == BattleMode::PvP)
                ++battle.MissedTurnsA;
            battle.ActionA.Set = true;
            battle.ActionA.Kind = ActionKind::Move;
            battle.ActionA.MoveSlot = SelectTimeoutMove(battle.UnitA);
        }
        if (battle.Mode == BattleMode::PvP && !battle.ActionB.Set)
        {
            ++battle.MissedTurnsB;
            battle.ActionB.Set = true;
            battle.ActionB.Kind = ActionKind::Move;
            battle.ActionB.MoveSlot = SelectTimeoutMove(battle.UnitB);
        }
        else if (battle.Mode != BattleMode::PvP && !battle.ActionB.Set)
        {
            battle.ActionB.Set = true;
            battle.ActionB.Kind = ActionKind::Move;
            battle.ActionB.MoveSlot = SelectAIMove(battle.UnitB);
        }

        bool const forfeitA = battle.Mode == BattleMode::PvP && battle.MissedTurnsA >= _config.MaxMissedPvPTurns;
        bool const forfeitB = battle.Mode == BattleMode::PvP && battle.MissedTurnsB >= _config.MaxMissedPvPTurns;
        if (forfeitA && forfeitB)
            FinishBattle(battle.Id, Side::A, true, true, false);
        else if (forfeitA)
            FinishBattle(battle.Id, Side::B, false, true, false);
        else if (forfeitB)
            FinishBattle(battle.Id, Side::A, false, true, false);
        else
            ResolveRound(battle.Id);
    }

    void HandleForfeit(Player* player, uint32 requestId, std::vector<std::string_view> const& fields)
    {
        uint32 battleId = 0;
        uint32 revision = 0;
        if (fields.size() != 4 || !ParseUInt32(fields[2], battleId) || !ParseUInt32(fields[3], revision))
        {
            SendError(player, requestId, "FORMAT", "FORFEIT requires battle id and revision.");
            return;
        }

        auto itr = _battles.find(battleId);
        if (itr == _battles.end() || !IsParticipant(itr->second, player->GetGUID()))
        {
            SendError(player, requestId, "BATTLE", "Battle is not active for this character.");
            return;
        }
        if (itr->second.Revision != revision)
        {
            SendError(player, requestId, "STALE", "Battle revision is stale; state was refreshed.");
            SendStateAndTurn(player, itr->second);
            return;
        }

        Send(player, Acore::StringFormat("OK|{}|FORFEIT", requestId));
        Side const playerSide = itr->second.PlayerA == player->GetGUID() ? Side::A : Side::B;
        if (itr->second.Mode == BattleMode::PvP)
            FinishBattle(battleId, OtherSide(playerSide), false, true, false);
        else
            FinishBattle(battleId, Side::B, false, true, false);
    }

    void SyncBattle(Player* player, uint32 requestId, uint32 battleId)
    {
        auto itr = _battles.find(battleId);
        if (itr == _battles.end() || !IsParticipant(itr->second, player->GetGUID()))
        {
            SendError(player, requestId, "BATTLE", "Battle is not active for this character.");
            return;
        }
        Send(player, Acore::StringFormat("OK|{}|SYNC", requestId));
        SendStateAndTurn(player, itr->second);
    }

    static bool IsParticipant(Battle const& battle, ObjectGuid guid)
    {
        return battle.PlayerA == guid || (!battle.PlayerB.IsEmpty() && battle.PlayerB == guid);
    }

    void SendBattleStart(Battle const& battle)
    {
        if (_config.Debug)
            LOG_DEBUG(LOG_CATEGORY, "Starting battle id={} mode={} playerA={} playerB={} revision={}.",
                battle.Id, ModeToken(battle.Mode), battle.PlayerA.GetCounter(),
                battle.PlayerB.IsEmpty() ? 0 : battle.PlayerB.GetCounter(), battle.Revision);

        if (Player* playerA = FindPlayer(battle.PlayerA))
        {
            Send(playerA, Acore::StringFormat("BEGIN|{}|{}|{}", battle.Id, ModeToken(battle.Mode), battle.Revision));
            SendStateAndTurn(playerA, battle);
        }
        if (battle.Mode == BattleMode::PvP)
        {
            if (Player* playerB = FindPlayer(battle.PlayerB))
            {
                Send(playerB, Acore::StringFormat("BEGIN|{}|{}|{}", battle.Id, ModeToken(battle.Mode), battle.Revision));
                SendStateAndTurn(playerB, battle);
            }
        }
    }

    static std::string PackVolatileState(Combatant const& unit)
    {
        // Keep the optional reconnect snapshot compact enough for the 230-byte
        // addon-message budget. Older v3 addons safely ignore these two fields.
        return Acore::StringFormat("{},{},{},{},{},{},{},{},{},{},{}",
            uint32(unit.Status.AttackDebuff), uint32(unit.Status.SpeedBuff), uint32(unit.Status.AccuracyDown),
            uint32(unit.Status.Stun), uint32(unit.Status.EmberWard), uint32(unit.Status.Spikes),
            uint32(unit.Status.Overclock), uint32(unit.Status.Protected), uint32(unit.Status.Evading),
            uint32(unit.Status.Priority), uint32(unit.DelayedMoveId));
    }

    void SendStateAndTurn(Player* player, Battle const& battle) const
    {
        Side const viewer = battle.PlayerA == player->GetGUID() ? Side::A : Side::B;
        Combatant const& own = viewer == Side::A ? battle.UnitA : battle.UnitB;
        Combatant const& enemy = viewer == Side::A ? battle.UnitB : battle.UnitA;
        Send(player, Acore::StringFormat("STATE|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}",
            battle.Id, battle.Revision, SpeciesToken(own.Species), uint32(own.Level), own.Health, own.MaxHealth, own.Mana, own.MaxMana,
            MajorStatusToken(own.Status.Major), uint32(own.Status.MajorTurns), uint32(own.Status.Shield), uint32(own.Status.AttackBuff),
            uint32(own.Status.Slow), uint32(own.StatusResistance),
            SpeciesToken(enemy.Species), uint32(enemy.Level), enemy.Health, enemy.MaxHealth, enemy.Mana, enemy.MaxMana,
            MajorStatusToken(enemy.Status.Major), uint32(enemy.Status.MajorTurns), uint32(enemy.Status.Shield), uint32(enemy.Status.AttackBuff),
            uint32(enemy.Status.Slow), uint32(enemy.StatusResistance), PackVolatileState(own), PackVolatileState(enemy)));
        SendTeamState(player, battle);
        Send(player, Acore::StringFormat("TURN|{}|{}|{}", battle.Id, battle.Revision, SecondsRemaining(battle.TurnDeadlineMs)));
        PendingAction const& pending = viewer == Side::A ? battle.ActionA : battle.ActionB;
        if (pending.Set)
            Send(player, Acore::StringFormat("LOCKED|0|{}|{}", battle.Id, battle.Revision));
        bool const awaiting = viewer == Side::A ? battle.AwaitingSwapA : battle.AwaitingSwapB;
        if (awaiting)
            Send(player, Acore::StringFormat("FORCESWAP|{}|{}|P", battle.Id, battle.Revision));
    }

    void SendStateToParticipants(Battle const& battle) const
    {
        if (Player* playerA = FindPlayer(battle.PlayerA))
            SendStateAndTurnStateOnly(playerA, battle);
        if (battle.Mode == BattleMode::PvP)
            if (Player* playerB = FindPlayer(battle.PlayerB))
                SendStateAndTurnStateOnly(playerB, battle);
    }

    void SendStateAndTurnStateOnly(Player* player, Battle const& battle) const
    {
        Side const viewer = battle.PlayerA == player->GetGUID() ? Side::A : Side::B;
        Combatant const& own = viewer == Side::A ? battle.UnitA : battle.UnitB;
        Combatant const& enemy = viewer == Side::A ? battle.UnitB : battle.UnitA;
        Send(player, Acore::StringFormat("STATE|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}",
            battle.Id, battle.Revision, SpeciesToken(own.Species), uint32(own.Level), own.Health, own.MaxHealth, own.Mana, own.MaxMana,
            MajorStatusToken(own.Status.Major), uint32(own.Status.MajorTurns), uint32(own.Status.Shield), uint32(own.Status.AttackBuff),
            uint32(own.Status.Slow), uint32(own.StatusResistance),
            SpeciesToken(enemy.Species), uint32(enemy.Level), enemy.Health, enemy.MaxHealth, enemy.Mana, enemy.MaxMana,
            MajorStatusToken(enemy.Status.Major), uint32(enemy.Status.MajorTurns), uint32(enemy.Status.Shield), uint32(enemy.Status.AttackBuff),
            uint32(enemy.Status.Slow), uint32(enemy.StatusResistance), PackVolatileState(own), PackVolatileState(enemy)));
        SendTeamState(player, battle);
    }

    void SendTeamState(Player* player, Battle const& battle) const
    {
        Side const viewer = battle.PlayerA == player->GetGUID() ? Side::A : Side::B;
        auto sendRoster = [&](Side side, char owner)
        {
            uint8 const count = side == Side::A ? battle.TeamCountA : battle.TeamCountB;
            uint8 const activeSlot = side == Side::A ? battle.ActiveTeamA : battle.ActiveTeamB;
            for (uint8 slot = 0; slot < count; ++slot)
            {
                Combatant const& member = RosterMember(battle, side, slot);
                Send(player, Acore::StringFormat("BTEAM|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}",
                    battle.Id, battle.Revision, owner, uint32(slot + 1), SpeciesToken(member.Species),
                    uint32(member.Level), member.Health, member.MaxHealth, member.Mana, member.MaxMana,
                    member.Health == 0 ? 1 : 0, slot == activeSlot ? 1 : 0));
            }
        };
        sendRoster(viewer, 'P');
        sendRoster(OtherSide(viewer), 'E');
    }

    void SendTurnToParticipants(Battle const& battle) const
    {
        uint32 const seconds = SecondsRemaining(battle.TurnDeadlineMs);
        if (Player* playerA = FindPlayer(battle.PlayerA))
        {
            Send(playerA, Acore::StringFormat("TURN|{}|{}|{}", battle.Id, battle.Revision, seconds));
            if (battle.ActionA.Set)
                Send(playerA, Acore::StringFormat("LOCKED|0|{}|{}", battle.Id, battle.Revision));
            if (battle.AwaitingSwapA)
                Send(playerA, Acore::StringFormat("FORCESWAP|{}|{}|P", battle.Id, battle.Revision));
        }
        if (battle.Mode == BattleMode::PvP)
            if (Player* playerB = FindPlayer(battle.PlayerB))
            {
                Send(playerB, Acore::StringFormat("TURN|{}|{}|{}", battle.Id, battle.Revision, seconds));
                if (battle.ActionB.Set)
                    Send(playerB, Acore::StringFormat("LOCKED|0|{}|{}", battle.Id, battle.Revision));
                if (battle.AwaitingSwapB)
                    Send(playerB, Acore::StringFormat("FORCESWAP|{}|{}|P", battle.Id, battle.Revision));
            }
    }

    uint32 ExperienceNeeded(uint8 level) const
    {
        return 50 + uint32(level) * 25;
    }

    uint8 AwardExperience(PetRecord& pet, uint32 amount) const
    {
        if (pet.Level >= _config.MaxLevel)
        {
            pet.Experience = 0;
            return pet.Level;
        }

        Combatant const beforeLevel = BuildCombatant(pet);
        pet.Experience += amount;
        while (pet.Level < _config.MaxLevel)
        {
            uint32 const needed = ExperienceNeeded(pet.Level);
            if (pet.Experience < needed)
                break;
            pet.Experience -= needed;
            ++pet.Level;
        }
        if (pet.Level >= _config.MaxLevel)
            pet.Experience = 0;
        // Preserve the amount missing rather than making a previously full Pal
        // look damaged merely because its maximum grew on level-up.
        PreserveResourceDeficits(pet, beforeLevel);
        return pet.Level;
    }

    void FinishCapturedBattle(uint32 battleId)
    {
        auto itr = _battles.find(battleId);
        if (itr == _battles.end())
            return;

        Battle const battle = itr->second;
        // Terminal ownership is cleared before persistence or addon sends so a
        // re-entrant request cannot observe a battle that is already ending.
        RemoveBattle(battle);
        Player* player = FindPlayer(battle.PlayerA);
        PlayerRuntime* runtime = GetLoadedRuntime(battle.PlayerA.GetCounter());
        if (player && runtime)
        {
            SyncRosterResources(runtime->Data, battle, Side::A);
            CharacterDatabaseTransaction transaction = CharacterDatabase.BeginTransaction();
            AppendProfile(transaction, runtime->Data);
            AppendRosterPetStates(transaction, runtime->Data, battle, Side::A);
            auto capturedItr = runtime->Data.Pets.find(uint8(battle.UnitB.CollectionSpecies));
            if (capturedItr != runtime->Data.Pets.end())
                AppendPetState(transaction, runtime->Data, capturedItr->second);
            // Team rows are children of mod_pocket_pals_pet. Keep this last so
            // a capture that fills an open slot cannot violate the team FK.
            AppendTeam(transaction, runtime->Data);
            CharacterDatabase.CommitTransaction(transaction);

            Profile const& profile = runtime->Data;
            auto activeItr = profile.Pets.find(uint8(battle.UnitA.CollectionSpecies));
            PetRecord const& active = activeItr != profile.Pets.end() ? activeItr->second : profile.Pets.at(uint8(profile.ActiveSpecies));
            Send(player, Acore::StringFormat("END|{}|CAPTURE|0|{}|{}|{}|{}|{}|{}|{}|{}|{}|CAPTURE",
                battle.Id, uint32(active.Level), profile.Wins, profile.Losses, profile.Captures,
                profile.CaptureSeals, uint32(profile.TrainerRank), battle.Revision,
                battle.UnitA.Health, battle.UnitB.Health));
            SendProfile(player, *runtime, 0);
        }
    }

    void FinishBattle(uint32 battleId, Side winner, bool draw, bool forfeited, bool interrupted)
    {
        auto itr = _battles.find(battleId);
        if (itr == _battles.end())
            return;

        Battle const battle = itr->second;
        if (_config.Debug)
            LOG_DEBUG(LOG_CATEGORY, "Finishing battle id={} mode={} winner={} draw={} forfeited={} interrupted={}.",
                battle.Id, ModeToken(battle.Mode), winner == Side::A ? "A" : "B", draw, forfeited, interrupted);
        // Work from the value copy after removing the authoritative live entry.
        // This makes finalization idempotent and prevents callbacks from seeing
        // stale BUSY state while the result is persisted and sent.
        RemoveBattle(battle);
        PlayerRuntime* runtimeA = GetLoadedRuntime(battle.PlayerA.GetCounter());
        PlayerRuntime* runtimeB = battle.Mode == BattleMode::PvP ? GetLoadedRuntime(battle.PlayerB.GetCounter()) : nullptr;
        uint32 xpA = 0;
        uint32 xpB = 0;

        if (runtimeA)
            SyncRosterResources(runtimeA->Data, battle, Side::A);
        if (runtimeB)
            SyncRosterResources(runtimeB->Data, battle, Side::B);

        CharacterDatabaseTransaction transaction = CharacterDatabase.BeginTransaction();

        if (runtimeA)
        {
            if (!draw)
            {
                if (winner == Side::A)
                {
                    ++runtimeA->Data.Wins;
                    if (battle.Mode != BattleMode::PvP)
                    {
                        xpA = 20 + uint32(battle.UnitB.Level) * 8;
                        if (battle.Mode == BattleMode::Trainer)
                            xpA += uint32(battle.TrainerRank) * 10;
                        uint8 participantCount = 0;
                        for (uint8 slot = 0; slot < battle.TeamCountA; ++slot)
                            if (battle.ParticipatedA[slot])
                                ++participantCount;
                        uint32 const share = std::max<uint32>(1, xpA / std::max<uint8>(1, participantCount));
                        for (uint8 slot = 0; slot < battle.TeamCountA; ++slot)
                        {
                            if (!battle.ParticipatedA[slot])
                                continue;
                            Combatant const& member = RosterMember(battle, Side::A, slot);
                            auto petItr = runtimeA->Data.Pets.find(uint8(member.CollectionSpecies));
                            if (petItr == runtimeA->Data.Pets.end())
                                continue;
                            PetRecord& pet = petItr->second;
                            uint8 const oldLevel = pet.Level;
                            AwardExperience(pet, share);
                            OfferMovesForLevelRange(runtimeA->Data, pet, oldLevel, pet.Level);
                        }

                        if (battle.Mode == BattleMode::Wild)
                            ++runtimeA->Data.CaptureSeals;
                        else
                        {
                            runtimeA->Data.CaptureSeals += battle.TrainerRank;
                            if (battle.TrainerRank == runtimeA->Data.TrainerRank && runtimeA->Data.TrainerRank < TRAINER_COUNT)
                                ++runtimeA->Data.TrainerRank;
                        }
                    }
                }
                else
                    ++runtimeA->Data.Losses;
            }
            AppendProfile(transaction, runtimeA->Data);
            AppendRosterPetStates(transaction, runtimeA->Data, battle, Side::A);
        }

        if (runtimeB)
        {
            if (!draw)
            {
                if (winner == Side::B)
                    ++runtimeB->Data.Wins;
                else
                    ++runtimeB->Data.Losses;
            }
            AppendProfile(transaction, runtimeB->Data);
            AppendRosterPetStates(transaction, runtimeB->Data, battle, Side::B);
        }

        CharacterDatabase.CommitTransaction(transaction);

        SendEndForSide(battle, Side::A, winner, draw, forfeited, interrupted, xpA, runtimeA);
        if (battle.Mode == BattleMode::PvP)
            SendEndForSide(battle, Side::B, winner, draw, forfeited, interrupted, xpB, runtimeB);

        if (Player* playerA = FindPlayer(battle.PlayerA))
            if (runtimeA)
                SendProfile(playerA, *runtimeA, 0);
        if (battle.Mode == BattleMode::PvP)
            if (Player* playerB = FindPlayer(battle.PlayerB))
                if (runtimeB)
                    SendProfile(playerB, *runtimeB, 0);

    }

    void SendEndForSide(Battle const& battle, Side viewer, Side winner, bool draw, bool forfeited,
        bool interrupted, uint32 xpGain, PlayerRuntime const* runtime) const
    {
        Player* player = FindPlayer(viewer == Side::A ? battle.PlayerA : battle.PlayerB);
        if (!player || !runtime)
            return;

        char const* result = "DRAW";
        if (!draw)
        {
            if (viewer == winner)
                result = "WIN";
            else if (forfeited)
                result = "FORFEIT";
            else
                result = "LOSS";
        }

        Profile const& profile = runtime->Data;
        Combatant const& ownUnit = viewer == Side::A ? battle.UnitA : battle.UnitB;
        auto petItr = profile.Pets.find(uint8(ownUnit.CollectionSpecies));
        uint32 const level = petItr == profile.Pets.end() ? 0 : petItr->second.Level;
        uint32 const ownHealth = viewer == Side::A ? battle.UnitA.Health : battle.UnitB.Health;
        uint32 const enemyHealth = viewer == Side::A ? battle.UnitB.Health : battle.UnitA.Health;
        char const* endReason = interrupted ? "INTERRUPTED" : (forfeited ? "FORFEIT" :
            ((ownHealth == 0 || enemyHealth == 0) ? "KO" : "INTERRUPTED"));
        Send(player, Acore::StringFormat("END|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}",
            battle.Id, result, xpGain, level, profile.Wins, profile.Losses,
            profile.Captures, profile.CaptureSeals, uint32(profile.TrainerRank), battle.Revision,
            ownHealth, enemyHealth, endReason));
    }

    PlayerRuntime* GetLoadedRuntime(uint32 guid)
    {
        auto itr = _players.find(guid);
        return itr != _players.end() && itr->second.Loaded ? &itr->second : nullptr;
    }

    void RemoveBattle(Battle const& battle)
    {
        auto eraseIndex = [&](ObjectGuid guid)
        {
            if (guid.IsEmpty())
                return;

            auto itr = _battleByPlayer.find(guid.GetCounter());
            if (itr != _battleByPlayer.end() && itr->second == battle.Id)
                _battleByPlayer.erase(itr);
        };

        eraseIndex(battle.PlayerA);
        eraseIndex(battle.PlayerB);
        _battles.erase(battle.Id);
    }
};

#define sPocketPals PocketPalsMgr::Instance()

class PocketPalsWorldScript : public WorldScript
{
public:
    PocketPalsWorldScript() : WorldScript("PocketPalsWorldScript", {
        WORLDHOOK_ON_AFTER_CONFIG_LOAD,
        WORLDHOOK_ON_STARTUP,
        WORLDHOOK_ON_UPDATE
    }) { }

    void OnAfterConfigLoad(bool reload) override
    {
        sPocketPals->LoadConfig(reload);
    }

    void OnStartup() override
    {
        sPocketPals->OnStartup();
    }

    void OnUpdate(uint32 diff) override
    {
        sPocketPals->Update(diff);
    }
};

class PocketPalsPlayerScript : public PlayerScript
{
public:
    PocketPalsPlayerScript() : PlayerScript("PocketPalsPlayerScript", {
        PLAYERHOOK_CAN_PLAYER_USE_PRIVATE_CHAT,
        PLAYERHOOK_ON_BEFORE_LOGOUT,
        PLAYERHOOK_ON_BEFORE_TELEPORT,
        PLAYERHOOK_ON_MAP_CHANGED,
        PLAYERHOOK_ON_PLAYER_JUST_DIED,
        PLAYERHOOK_ON_PLAYER_ENTER_COMBAT
    }) { }

    bool OnPlayerCanUseChat(Player* player, uint32 type, uint32 language, std::string& msg, Player* receiver) override
    {
        if (type != CHAT_MSG_WHISPER || language != LANG_ADDON || !player || receiver != player)
            return true;

        std::string_view const raw(msg);
        std::string_view const prefix(ADDON_PREFIX);
        if (raw.size() <= prefix.size() || raw.substr(0, prefix.size()) != prefix || raw[prefix.size()] != '\t')
            return true;

        sPocketPals->HandleAddonMessage(player, raw.substr(prefix.size() + 1));
        return false;
    }

    void OnPlayerBeforeLogout(Player* player) override
    {
        sPocketPals->OnLogout(player);
    }

    bool OnPlayerBeforeTeleport(Player* player, uint32 mapId, float /*x*/, float /*y*/, float /*z*/,
        float /*orientation*/, uint32 /*options*/, Unit* /*target*/) override
    {
        // Same-map teleports never trigger OnPlayerMapChanged. Far teleports do,
        // and can still fail admission checks after this hook, so defer their
        // cleanup until the map change has actually succeeded.
        if (player && player->GetMapId() == mapId)
            sPocketPals->AbortForPlayer(player, true);
        return true;
    }

    void OnPlayerMapChanged(Player* player) override
    {
        sPocketPals->AbortForPlayer(player, true);
    }

    void OnPlayerJustDied(Player* player) override
    {
        sPocketPals->AbortForPlayer(player, false);
    }

    void OnPlayerEnterCombat(Player* player, Unit* /*enemy*/) override
    {
        sPocketPals->AbortForPlayer(player, false);
    }
};

class PocketPalsCreatureScript : public AllCreatureScript
{
public:
    PocketPalsCreatureScript() : AllCreatureScript("PocketPalsCreatureScript") { }

    bool CanCreatureGossipHello(Player* player, Creature* creature) override
    {
        if (player && creature && creature->HasNpcFlag(UNIT_NPC_FLAG_INNKEEPER))
            sPocketPals->OnInnkeeperHello(player);
        return false;
    }
};

void AddSC_mod_pocket_pals()
{
    new PocketPalsWorldScript();
    new PocketPalsPlayerScript();
    new PocketPalsCreatureScript();
}
} // namespace PocketPals
