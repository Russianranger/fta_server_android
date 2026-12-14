/*
 * AzerothCore 3.3.5a - Custom TimeCycle Module
 *
 * Features:
 *  - Seasonal aura (exactly one) + Time-of-Day aura (exactly one) active together
 *  - Applies to Players and NPCBots
 *  - Excluded on Raid maps (Dungeons, BGs, Arenas, Overworld are allowed)
 *  - Fully configurable via worldserver.conf
 *  - Hot-reload aware via OnAfterConfigLoad
 *
 * Assumptions:
 *  - Build against AzerothCore (not Trinity). Uses standard AC APIs and log macros.
 *  - NPCBots use bot_ai (Trickerer). We detect bots via dynamic_cast<bot_ai*> on Creature AI.
 *  - We do NOT iterate every creature. Bots are tracked per (mapId, instanceId) via AllCreatureScript hooks.
 *
 * Build notes:
 *  - Place this file in modules/mod_timecycle/
 *  - Add to your module CMake and ensure AddSC_mod_timecycle() is called by your custom ScriptLoader:
 *      void AddSC_mod_timecycle();
 *      void AddCustomScripts() { AddSC_mod_timecycle(); }
 */

#include "ScriptMgr.h"
#include "Config.h"
#include "DBCStructure.h"
#include "GameTime.h"
#include "Map.h"
#include "MapMgr.h"
#include "ObjectAccessor.h"
#include "Player.h"
#include "World.h"
#include "Log.h"
#include "LootMgr.h"
#include "SpellInfo.h"
#include "SpellMgr.h"
#include "SpellAuraEffects.h"
#include "SpellScript.h"
#include "Creature.h"
#include "ObjectGuid.h"

#include <unordered_map>
#include <unordered_set>
#include <vector>
#include <string>
#include <algorithm>
#include <cctype>
#include <utility>

 // NPCBots (Trickerer)
#include "bot_ai.h" // identify NPCBots via dynamic_cast<bot_ai*>

namespace TimeCycle
{
    // --------- Config Keys ---------
    static constexpr char const* CONF_ENABLE = "TimeCycle.Enabled";
    static constexpr char const* CONF_ENABLE_SEASONAL = "TimeCycle.Seasonal.Enabled";
    static constexpr char const* CONF_ENABLE_DAILY = "TimeCycle.Daily.Enabled";
    static constexpr char const* CONF_EXCLUDE_RAIDS = "TimeCycle.ExcludeRaids";

    static constexpr char const* CONF_UPDATE_MS = "TimeCycle.UpdateIntervalMs";
    static constexpr char const* CONF_LOG_EVERY_CHANGE = "TimeCycle.LogChanges";

    // Seasonal
    static constexpr char const* CONF_SEASON_FORCE = "TimeCycle.Season.Force";
    static constexpr char const* CONF_SPRING_AURA = "TimeCycle.Season.Aura.Spring";
    static constexpr char const* CONF_SUMMER_AURA = "TimeCycle.Season.Aura.Summer";
    static constexpr char const* CONF_AUTUMN_AURA = "TimeCycle.Season.Aura.Autumn";
    static constexpr char const* CONF_WINTER_AURA = "TimeCycle.Season.Aura.Winter";

    // Daily schedule "HH:MM,SpellId;HH:MM,SpellId;..."
    static constexpr char const* CONF_DAILY_SCHEDULE = "TimeCycle.Day.Schedule";

    // --------- Internal Types ---------
    enum class Season : uint8
    {
        None = 0,
        Spring,
        Summer,
        Autumn,
        Winter
    };

    struct MapKey
    {
        uint32 MapId;
        uint32 InstanceId;

        bool operator==(MapKey const& rhs) const noexcept
        {
            return MapId == rhs.MapId && InstanceId == rhs.InstanceId;
        }
    };

    struct MapKeyHash
    {
        size_t operator()(MapKey const& k) const noexcept
        {
            return (static_cast<size_t>(k.MapId) << 1) ^ static_cast<size_t>(k.InstanceId);
        }
    };

    struct ScheduledAura
    {
        uint32 minuteOfDay; // 0..1439
        uint32 spellId;     // >0 means enabled
    };

    // --------- State ---------
    static bool   s_enabled = true;
    static bool   s_enableSeasonal = true;
    static bool   s_enableDaily = true;
    static bool   s_excludeRaids = true;
    static bool   s_logChanges = false;

    static uint32 s_updateEveryMs = 10000;
    static constexpr uint32 REPAIR_SWEEP_INTERVAL_MS = 10 * 60 * 1000;

    static Season s_forcedSeason = Season::None;
    static uint32 s_springAura = 0;
    static uint32 s_summerAura = 0;
    static uint32 s_autumnAura = 0;
    static uint32 s_winterAura = 0;

    static std::vector<ScheduledAura> s_dailySchedule; // sorted by minute

    // Track all aura ids managed by this module to cleanly remove stale ones.
    static std::unordered_set<uint32> s_allSeasonAuras;
    static std::unordered_set<uint32> s_allDailyAuras;

    // NPCBot tracking: per-map set of GUIDs. Filled via AllCreatureScript hooks.
    static std::unordered_map<MapKey, std::unordered_set<ObjectGuid>, MapKeyHash> s_botsByMap;

    // Cached current selections for optional logging.
    static uint32 s_currentSeasonAura = 0;
    static uint32 s_currentDailyAura = 0;
    static bool s_forceFullSweep = true;

    // --------- Helpers ---------
    static inline std::string ToLower(std::string v)
    {
        for (char& c : v)
            c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));

        return v;
    }

    static Season ParseSeasonName(std::string v)
    {
        v = ToLower(v);

        if (v.empty() || v == "none")
            return Season::None;

        if (v == "spring")
            return Season::Spring;

        if (v == "summer")
            return Season::Summer;

        if (v == "autumn" || v == "fall")
            return Season::Autumn;

        if (v == "winter")
            return Season::Winter;

        return Season::None;
    }

    // Game-feel northern hemisphere mapping:
    //  - Winter: Nov 15 - Feb 28/29
    //  - Spring: Mar 1 - Apr 30
    //  - Summer: May 1 - Aug 31
    //  - Autumn: Sep 1 - Nov 14
    static Season CurrentSeasonFromMonth(tm const* lt)
    {
        if (!lt)
            return Season::None;

        int month = lt->tm_mon + 1; // 1..12
        int day = lt->tm_mday;

        if (month == 12 || month == 1 || month == 2 || (month == 11 && day >= 15))
            return Season::Winter;

        if (month == 3 || month == 4)
            return Season::Spring;

        if (month >= 5 && month <= 8)
            return Season::Summer;

        if (month == 9 || month == 10 || (month == 11 && day < 15))
            return Season::Autumn;

        return Season::None;
    }

    static uint32 AuraForSeason(Season season)
    {
        switch (season)
        {
        case Season::Spring:
            return s_springAura;
        case Season::Summer:
            return s_summerAura;
        case Season::Autumn:
            return s_autumnAura;
        case Season::Winter:
            return s_winterAura;
        default:
            return 0;
        }
    }

    static uint32 MinutesOfDay(time_t now_t)
    {
        tm lt{};

#if defined(_WIN32)
        localtime_s(&lt, &now_t);
#else
        localtime_r(&now_t, &lt);
#endif

        return static_cast<uint32>(lt.tm_hour) * 60u + static_cast<uint32>(lt.tm_min);
    }

    static uint32 PickDailyAura(uint32 minuteOfDay)
    {
        if (s_dailySchedule.empty())
            return 0;

        // Last schedule entry whose minute <= now. Wraps to the final entry.
        uint32 pick = s_dailySchedule.back().spellId;

        for (ScheduledAura const& entry : s_dailySchedule)
        {
            if (entry.minuteOfDay <= minuteOfDay)
                pick = entry.spellId;
            else
                break;
        }

        return pick;
    }

    static bool IsRaidMap(Map const* map)
    {
        return map && map->IsRaid();
    }

    static bool IsEligibleMap(Map const* map)
    {
        if (!map)
            return false;

        if (s_excludeRaids && IsRaidMap(map))
            return false;

        return true; // Overworld, dungeons, BGs, arenas allowed.
    }

    static void RemoveManagedAuras(Unit* unit, std::unordered_set<uint32> const& auraSet, uint32 keepSpellId)
    {
        if (!unit)
            return;

        for (uint32 spellId : auraSet)
        {
            if (spellId && spellId != keepSpellId && unit->HasAura(spellId))
                unit->RemoveAurasDueToSpell(spellId);
        }
    }

    static void ApplyOrUpdate(Unit* unit, uint32 seasonAura, uint32 dailyAura)
    {
        if (!unit)
            return;

        Map* map = unit->GetMap();
        if (!IsEligibleMap(map))
        {
            RemoveManagedAuras(unit, s_allSeasonAuras, 0);
            RemoveManagedAuras(unit, s_allDailyAuras, 0);
            return;
        }

        if (s_enableSeasonal && seasonAura)
        {
            RemoveManagedAuras(unit, s_allSeasonAuras, seasonAura);

            if (!unit->HasAura(seasonAura))
                unit->AddAura(seasonAura, unit);
        }
        else
        {
            RemoveManagedAuras(unit, s_allSeasonAuras, 0);
        }

        if (s_enableDaily && dailyAura)
        {
            RemoveManagedAuras(unit, s_allDailyAuras, dailyAura);

            if (!unit->HasAura(dailyAura))
                unit->AddAura(dailyAura, unit);
        }
        else
        {
            RemoveManagedAuras(unit, s_allDailyAuras, 0);
        }
    }

    static void ParseDailySchedule(std::string schedule)
    {
        s_dailySchedule.clear();

        auto eat_ws = [](std::string& s)
            {
                s.erase(std::remove_if(s.begin(), s.end(),
                    [](unsigned char c)
                    {
                        return std::isspace(c) != 0;
                    }),
                    s.end());
            };

        eat_ws(schedule);

        if (schedule.empty())
            return;

        size_t start = 0;
        while (start < schedule.size())
        {
            size_t semi = schedule.find(';', start);
            std::string token = schedule.substr(start, (semi == std::string::npos ? schedule.size() : semi) - start);

            size_t comma = token.find(',');
            if (comma != std::string::npos)
            {
                std::string hhmm = token.substr(0, comma);
                std::string idstr = token.substr(comma + 1);

                eat_ws(hhmm);
                eat_ws(idstr);

                uint32 h = 0;
                uint32 m = 0;
                uint32 id = 0;

                size_t colon = hhmm.find(':');
                if (colon != std::string::npos)
                {
                    std::string hs = hhmm.substr(0, colon);
                    std::string ms = hhmm.substr(colon + 1);

                    try
                    {
                        h = static_cast<uint32>(std::stoul(hs));
                        m = static_cast<uint32>(std::stoul(ms));
                        id = static_cast<uint32>(std::stoul(idstr));
                    }
                    catch (...)
                    {
                        goto NEXT_TOKEN;
                    }

                    if (h < 24 && m < 60 && id > 0)
                        s_dailySchedule.push_back({ h * 60 + m, id });
                }
            }

        NEXT_TOKEN:
            if (semi == std::string::npos)
                break;

            start = semi + 1;
        }

        std::sort(s_dailySchedule.begin(), s_dailySchedule.end(),
            [](ScheduledAura const& a, ScheduledAura const& b)
            {
                return a.minuteOfDay < b.minuteOfDay;
            });
    }

    static void RebuildAuraSets()
    {
        s_allSeasonAuras.clear();
        s_allDailyAuras.clear();

        if (s_springAura)
            s_allSeasonAuras.insert(s_springAura);

        if (s_summerAura)
            s_allSeasonAuras.insert(s_summerAura);

        if (s_autumnAura)
            s_allSeasonAuras.insert(s_autumnAura);

        if (s_winterAura)
            s_allSeasonAuras.insert(s_winterAura);

        for (ScheduledAura const& entry : s_dailySchedule)
        {
            if (entry.spellId)
                s_allDailyAuras.insert(entry.spellId);
        }
    }

    static void LoadConfig(bool reload)
    {
        auto& conf = *sConfigMgr;

        s_enabled = conf.GetOption<bool>(CONF_ENABLE, true);
        s_enableSeasonal = conf.GetOption<bool>(CONF_ENABLE_SEASONAL, true);
        s_enableDaily = conf.GetOption<bool>(CONF_ENABLE_DAILY, true);
        s_excludeRaids = conf.GetOption<bool>(CONF_EXCLUDE_RAIDS, true);
        s_updateEveryMs = conf.GetOption<uint32>(CONF_UPDATE_MS, 10000);
        s_logChanges = conf.GetOption<bool>(CONF_LOG_EVERY_CHANGE, false);

        s_springAura = conf.GetOption<uint32>(CONF_SPRING_AURA, 0);
        s_summerAura = conf.GetOption<uint32>(CONF_SUMMER_AURA, 0);
        s_autumnAura = conf.GetOption<uint32>(CONF_AUTUMN_AURA, 0);
        s_winterAura = conf.GetOption<uint32>(CONF_WINTER_AURA, 0);

        s_forcedSeason = ParseSeasonName(conf.GetOption<std::string>(CONF_SEASON_FORCE, ""));

        ParseDailySchedule(conf.GetOption<std::string>(
            CONF_DAILY_SCHEDULE,
            "04:00,70011;10:00,70012;16:00,70013;21:00,70014"));

        RebuildAuraSets();
        s_forceFullSweep = true;

        if (!reload)
        {
            LOG_INFO("module",
                "[TimeCycle] Config loaded. Enabled={}, Seasonal={}, Daily={}, ExcludeRaids={}, Update={}ms",
                s_enabled,
                s_enableSeasonal,
                s_enableDaily,
                s_excludeRaids,
                s_updateEveryMs);
        }
        else
        {
            LOG_INFO("module", "[TimeCycle] Config reloaded.");
        }
    }

    static std::pair<uint32, uint32> ComputeCurrentAuras()
    {
        auto now_secs = GameTime::GetGameTime(); // std::chrono::seconds
        time_t now_t = static_cast<time_t>(now_secs.count());

        tm lt{};

#if defined(_WIN32)
        localtime_s(&lt, &now_t);
#else
        localtime_r(&now_t, &lt);
#endif

        Season activeSeason = s_forcedSeason != Season::None ? s_forcedSeason : CurrentSeasonFromMonth(&lt);
        uint32 seasonAura = s_enableSeasonal ? AuraForSeason(activeSeason) : 0;

        uint32 minuteOfDay = MinutesOfDay(now_t);
        uint32 dailyAura = s_enableDaily ? PickDailyAura(minuteOfDay) : 0;

        return { seasonAura, dailyAura };
    }

    static void ApplyToAll(uint32 seasonAura, uint32 dailyAura)
    {
        sMapMgr->DoForAllMaps([&](Map* map)
            {
                if (!map)
                    return;

                // Players
                Map::PlayerList const& players = map->GetPlayers();
                for (Map::PlayerList::const_iterator it = players.begin(); it != players.end(); ++it)
                {
                    if (Player* player = it->GetSource())
                        ApplyOrUpdate(player, seasonAura, dailyAura);
                }

                // Bots tracked for this (mapId, instanceId)
                TimeCycle::MapKey key{ map->GetId(), static_cast<uint32>(map->GetInstanceId()) };
                auto botItr = s_botsByMap.find(key);

                if (botItr != s_botsByMap.end())
                {
                    auto& set = botItr->second;

                    for (auto guidIt = set.begin(); guidIt != set.end();)
                    {
                        Creature* creature = map->GetCreature(*guidIt);
                        if (!creature || !creature->IsInWorld())
                        {
                            guidIt = set.erase(guidIt);
                            continue;
                        }

                        ApplyOrUpdate(creature, seasonAura, dailyAura);
                        ++guidIt;
                    }
                }
            });
    }

    static bool IsNpcBot(Creature* creature)
    {
        if (!creature)
            return false;

        CreatureAI* ai = creature->AI();
        return ai && (dynamic_cast<bot_ai*>(ai) != nullptr);
    }

} // namespace TimeCycle

// ----------------- World Script -----------------
class TimeCycle_WorldScript final : public WorldScript
{
public:
    TimeCycle_WorldScript() : WorldScript("TimeCycle_WorldScript"), _accum(0), _repairAccum(0) {}

    void OnAfterConfigLoad(bool reload) override
    {
        TimeCycle::LoadConfig(reload);
    }

    void OnUpdate(uint32 diff) override
    {
        if (!TimeCycle::s_enabled)
            return;

        _accum += diff;
        _repairAccum += diff;
        if (_accum < TimeCycle::s_updateEveryMs)
            return;

        _accum = 0;

        auto current = TimeCycle::ComputeCurrentAuras();
        uint32 seasonAura = current.first;
        uint32 dailyAura = current.second;

        bool const changed = seasonAura != TimeCycle::s_currentSeasonAura || dailyAura != TimeCycle::s_currentDailyAura;
        bool const repairDue = _repairAccum >= TimeCycle::REPAIR_SWEEP_INTERVAL_MS;

        if (!changed && !repairDue && !TimeCycle::s_forceFullSweep)
            return;

        if (changed)
        {
            if (TimeCycle::s_logChanges)
                LOG_INFO("module", "[TimeCycle] Now using SeasonalAura={} DailyAura={}", seasonAura, dailyAura);

            TimeCycle::s_currentSeasonAura = seasonAura;
            TimeCycle::s_currentDailyAura = dailyAura;
        }
        else if (repairDue && TimeCycle::s_logChanges)
        {
            LOG_INFO("module", "[TimeCycle] Running repair sweep for SeasonalAura={} DailyAura={}", seasonAura, dailyAura);
        }

        TimeCycle::ApplyToAll(seasonAura, dailyAura);
        TimeCycle::s_forceFullSweep = false;
        _repairAccum = 0;
    }

private:
    uint32 _accum;
    uint32 _repairAccum;
};

// ----------------- Player Script -----------------
class TimeCycle_PlayerScript final : public PlayerScript
{
public:
    TimeCycle_PlayerScript() : PlayerScript("TimeCycle_PlayerScript") {}

    void OnPlayerLogin(Player* player) override
    {
        if (!player || !player->IsInWorld())
            return;

        if (!TimeCycle::s_enabled)
            return;

        auto current = TimeCycle::ComputeCurrentAuras();
        TimeCycle::ApplyOrUpdate(player, current.first, current.second);
    }

    void OnPlayerUpdateZone(Player* player, uint32 /*newZone*/, uint32 /*newArea*/) override
    {
        if (!player || !player->IsInWorld())
            return;

        if (!TimeCycle::s_enabled)
            return;

        auto current = TimeCycle::ComputeCurrentAuras();
        TimeCycle::ApplyOrUpdate(player, current.first, current.second);
    }

    void OnPlayerMapChanged(Player* player) override
    {
        if (!player || !player->IsInWorld())
            return;

        if (!TimeCycle::s_enabled)
            return;

        auto current = TimeCycle::ComputeCurrentAuras();
        TimeCycle::ApplyOrUpdate(player, current.first, current.second);
    }
};

// ----------------- Global Creature Script (NPCBot tracker) -----------------
// Correct hook names per AzerothCore: OnCreatureAddWorld / OnCreatureRemoveWorld.
class TimeCycle_AllCreatureScript final : public AllCreatureScript
{
public:
    TimeCycle_AllCreatureScript() : AllCreatureScript("TimeCycle_AllCreatureScript") {}

    void OnCreatureAddWorld(Creature* creature) override
    {
        if (!creature)
            return;

        if (!TimeCycle::s_enabled)
            return;

        if (!TimeCycle::IsNpcBot(creature))
            return;

        TimeCycle::MapKey key{ creature->GetMapId(), static_cast<uint32>(creature->GetInstanceId()) };
        TimeCycle::s_botsByMap[key].insert(creature->GetGUID());

        auto current = TimeCycle::ComputeCurrentAuras();
        TimeCycle::ApplyOrUpdate(creature, current.first, current.second);
    }

    void OnCreatureRemoveWorld(Creature* creature) override
    {
        if (!creature)
            return;

        if (!TimeCycle::IsNpcBot(creature))
            return;

        TimeCycle::MapKey key{ creature->GetMapId(), static_cast<uint32>(creature->GetInstanceId()) };
        auto itr = TimeCycle::s_botsByMap.find(key);

        if (itr != TimeCycle::s_botsByMap.end())
            itr->second.erase(creature->GetGUID());
    }
};

static constexpr uint32 AURA_ENABLE_ID = 300341;       // aura that enables both perks
static constexpr int32  EXTRA_CRAFT_CHANCE_PCT = 8;   // 8% chance for an extra crafted item
static constexpr int32  CLOTH_PROC_CHANCE_PCT = 10;   // 10% chance to add bonus cloth to creature corpse loot

// Cloth item IDs by level tier.
static constexpr uint32 ITEM_LINEN = 2589;   // 1-18
static constexpr uint32 ITEM_WOOL = 2592;   // 19-28
static constexpr uint32 ITEM_SILK = 4306;   // 29-38
static constexpr uint32 ITEM_MAGEWEAVE = 4338;   // 39-48
static constexpr uint32 ITEM_RUNE = 14047;  // 49-63
static constexpr uint32 ITEM_NETHERWEAVE = 21877;  // 64-73
static constexpr uint32 ITEM_FROSTWEAVE = 33470;  // 74+

static uint32 SelectClothByLevel(uint8 level)
{
    if (level <= 18)
        return ITEM_LINEN;

    if (level <= 28)
        return ITEM_WOOL;

    if (level <= 38)
        return ITEM_SILK;

    if (level <= 48)
        return ITEM_MAGEWEAVE;

    if (level <= 63)
        return ITEM_RUNE;

    if (level <= 73)
        return ITEM_NETHERWEAVE;

    return ITEM_FROSTWEAVE;
}

// ------------------------------------------------------------
// PlayerScript: Extra item when a profession recipe is cast.
// OnPlayerSpellCast runs before spell effects are executed.
// Item-creation effects alone also include encounter and quest items.
// ------------------------------------------------------------
class PS_ExtraCraft_OnPlayerSpellCast final : public PlayerScript
{
public:
    PS_ExtraCraft_OnPlayerSpellCast() : PlayerScript("PS_ExtraCraft_OnPlayerSpellCast") {}

    void OnPlayerSpellCast(Player* player, Spell* spell, bool /*skipCheck*/) override
    {
        if (!player || !spell)
            return;

        if (!player->HasAura(AURA_ENABLE_ID))
            return;

        SpellInfo const* info = spell->GetSpellInfo();
        if (!info || !info->HasAttribute(SPELL_ATTR0_IS_TRADESKILL))
            return;

        bool isProfessionRecipe = false;
        auto const skillBounds = sSpellMgr->GetSkillLineAbilityMapBounds(info->Id);
        for (auto itr = skillBounds.first; itr != skillBounds.second; ++itr)
        {
            uint32 const skillId = itr->second->SkillLine;
            if (IsProfessionSkill(skillId) && player->HasSkill(skillId))
            {
                isProfessionRecipe = true;
                break;
            }
        }

        if (!isProfessionRecipe)
            return;

        uint32 createdItemId = 0;

        for (uint8 i = 0; i < MAX_SPELL_EFFECTS; ++i)
        {
            switch (info->Effects[i].Effect)
            {
            case SPELL_EFFECT_CREATE_ITEM:
            case SPELL_EFFECT_CREATE_ITEM_2:
                if (info->Effects[i].ItemType)
                    createdItemId = info->Effects[i].ItemType;
                break;
            default:
                break;
            }
        }

        if (!createdItemId)
            return;

        if (!roll_chance_i(EXTRA_CRAFT_CHANCE_PCT))
            return;

        if (player->AddItem(createdItemId, 1))
        {
            player->GetSession()->SendAreaTriggerMessage(
                "|cff00ff00Finesse!|r You produced an extra item (ID: {}).",
                createdItemId);

            LOG_DEBUG("module",
                "PS_ExtraCraft_OnPlayerSpellCast: extra crafted item {} granted to player {} (spell {})",
                createdItemId,
                player->GetGUID().ToString(),
                info->Id);
        }
        else
        {
            player->GetSession()->SendAreaTriggerMessage(
                "|cffff2020Bags full|r — could not add extra crafted item (ID: {}).",
                createdItemId);

            LOG_DEBUG("module",
                "PS_ExtraCraft_OnPlayerSpellCast: inventory full, cannot grant extra item {} to player {} (spell {})",
                createdItemId,
                player->GetGUID().ToString(),
                info->Id);
        }
    }
};

// ------------------------------------------------------------
// MiscScript: Cloth bonus during creature loot generation
//
// Why this hook:
//  - OnPlayerCreatureKill can run too early or outside the normal loot-template flow.
//  - This hook runs after a loot template is processed.
//  - Filtering store == LootTemplates_Creature keeps this creature-only.
//
// Effect:
//  - If the loot owner has AURA_ENABLE_ID,
//  - and the source creature is not a critter,
//  - and the creature is not more than 5 levels below the player,
//  - roll CLOTH_PROC_CHANCE_PCT,
//  - then add 1-2 appropriate cloth to the actual corpse loot.
// ------------------------------------------------------------
class MS_ClothBonusOnLootTemplateProcess final : public MiscScript
{
public:
    MS_ClothBonusOnLootTemplateProcess() : MiscScript("MS_ClothBonusOnLootTemplateProcess") {}

    void OnAfterLootTemplateProcess(
        Loot* loot,
        LootTemplate const* /*tab*/,
        LootStore const& store,
        Player* lootOwner,
        bool /*personal*/,
        bool /*noEmptyError*/,
        uint16 /*lootMode*/) override
    {
        if (!loot || !lootOwner)
            return;

        // Creature loot only. Do not touch fishing, containers, pickpocketing,
        // disenchanting, milling, prospecting, skinning, gameobjects, etc.
        if (&store != &LootTemplates_Creature)
            return;

        if (!lootOwner->HasAura(AURA_ENABLE_ID))
            return;

        Map* map = lootOwner->GetMap();
        if (!map)
            return;

        Creature* killed = map->GetCreature(loot->sourceWorldObjectGUID);
        if (!killed)
            return;

        if (killed->IsCritter())
            return;

        uint8 const playerLevel = lootOwner->GetLevel();
        uint8 const creatureLevel = killed->GetLevel();

        // No cloth from creatures more than 5 levels below the player.
        if (playerLevel > creatureLevel && (playerLevel - creatureLevel) > 5)
        {
            LOG_DEBUG("module",
                "ClothLootBonus: skipped by level gap. Player {} L{}, creature {} ({}) L{}",
                lootOwner->GetName(),
                uint32(playerLevel),
                killed->GetName(),
                killed->GetEntry(),
                uint32(creatureLevel));

            return;
        }

        if (!roll_chance_i(CLOTH_PROC_CHANCE_PCT))
            return;

        uint32 const clothItemId = SelectClothByLevel(creatureLevel);
        if (!clothItemId)
            return;

        // Avoid duplicate injection if normal loot or another module already added this same cloth.
        for (LootItem const& item : loot->items)
        {
            if (item.itemid == clothItemId)
                return;
        }

        for (LootItem const& item : loot->quest_items)
        {
            if (item.itemid == clothItemId)
                return;
        }

        LootStoreItem lootItem(
            clothItemId,
            /*reference*/ 0,
            /*chance*/ 100.0f,
            /*needs_quest*/ false,
            /*lootmode*/ LOOT_MODE_DEFAULT,
            /*groupid*/ 0,
            /*mincount*/ 1,
            /*maxcount*/ 2);

        loot->AddItem(lootItem);

        LOG_DEBUG("module",
            "ClothLootBonus: added cloth {} to creature {} ({}) loot for player {}. Player L{}, creature L{}, chance {}%",
            clothItemId,
            killed->GetName(),
            killed->GetEntry(),
            lootOwner->GetName(),
            uint32(playerLevel),
            uint32(creatureLevel),
            CLOTH_PROC_CHANCE_PCT);
    }
};

class spell_frostforged_resolve_AuraScript : public AuraScript
{
    PrepareAuraScript(spell_frostforged_resolve_AuraScript);

    void OnApplyOrRefresh(AuraEffect const* /*aurEff*/, AuraEffectHandleModes /*mode*/)
    {
        Unit* target = GetTarget();
        if (!target)
            return;

        Aura* self = GetAura();
        if (!self)
            return;

        uint32 const spellId = GetSpellInfo()->Id;

        // Prevent multiple concurrent instances.
        if (target->GetAuraCount(spellId) > 1)
        {
            target->RemoveAura(self);

            LOG_DEBUG("module",
                "Frostforged Resolve: duplicate application removed from {}",
                target->GetGUID().ToString());

            return;
        }

        // HP gate: If not below 50% HP at the instant of application/reapplication, strip the aura.
        if (target->GetHealthPct() >= 50.0f)
        {
            target->RemoveAurasDueToSpell(spellId);

            LOG_DEBUG("module",
                "Frostforged Resolve: removed on apply/refresh from {} at {:.1f}% HP",
                target->GetGUID().ToString(),
                target->GetHealthPct());
        }
    }

    void Register() override
    {
        OnEffectApply += AuraEffectApplyFn(
            spell_frostforged_resolve_AuraScript::OnApplyOrRefresh,
            EFFECT_0,
            SPELL_AURA_MOD_DAMAGE_PERCENT_TAKEN,
            AuraEffectHandleModes(AURA_EFFECT_HANDLE_REAL | AURA_EFFECT_HANDLE_REAPPLY));
    }
};

void AddSC_mod_timecycle()
{
    new TimeCycle_WorldScript();
    new TimeCycle_PlayerScript();
    new TimeCycle_AllCreatureScript();
    new PS_ExtraCraft_OnPlayerSpellCast();
    new MS_ClothBonusOnLootTemplateProcess();
    RegisterSpellScript(spell_frostforged_resolve_AuraScript);
}
