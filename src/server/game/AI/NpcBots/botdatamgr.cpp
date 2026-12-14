#include "BattlegroundMgr.h"
#include "BattlegroundQueue.h"
#include "ArenaTeam.h"
#include "ArenaTeamMgr.h"
#include "bot_ai.h"
#include "botconfig.h"
#include "botdatamgr.h"
#include "botgearscore.h"
#include "botlog.h"
#include "botmgr.h"
#include "botspell.h"
#include "bottext.h"
#include "botwanderful.h"
#include "bpet_ai.h"
#include "CharacterCache.h"
#include "Chat.h"
#include "Config.h"
#include "Containers.h"
#include "Creature.h"
#include "DatabaseEnv.h"
#include "DBCStores.h"
#include "GameTime.h"
#include "GroupMgr.h"
#include "Item.h"
#include "LFGMgr.h"
#include "Log.h"
#include "LevelingChallengeMgr.h"
#include "Map.h"
#include "MapMgr.h"
#include "Mail.h"
#include "MailMgr.h"
#include "ObjectAccessor.h"
#include "ObjectMgr.h"
#include "Player.h"
#include "QuestDef.h"
#include "RaceMgr.h"
#include "ReputationMgr.h"
#include "ScriptMgr.h"
#include "SpellInfo.h"
#include "SpellMgr.h"
#include "TemporarySummon.h"
#include "StringConvert.h"
#include "Tokenize.h"
#include "World.h"
#include "WorldDatabase.h"

#include <algorithm>
#include <cmath>
#include <limits>
#include <memory>
#include <mutex>
#include <numeric>
#include <set>
#include <sstream>
#include <vector>
/*
Npc Bot Data Manager by Trickerer (onlysuffering@gmail.com)
NpcBots DB Data management
%Complete: ???
*/

#ifdef _MSC_VER
# pragma warning(push, 4)
#endif

using namespace std::string_view_literals;

using NpcBotMgrDataMap = std::unordered_map<ObjectGuid /*player_guid*/, NpcBotMgrData>;
using NpcBotDataMap = std::unordered_map<uint32 /*entry*/, NpcBotData>;
using NpcBotAppearanceDataMap = std::unordered_map<uint32 /*entry*/, NpcBotAppearanceData>;
using NpcBotExtrasMap = std::unordered_map<uint32 /*entry*/, NpcBotExtras>;
using NpcBotTransmogDataMap = std::unordered_map<uint32 /*entry*/, NpcBotTransmogData>;
using NpcBotAltSnapshotMap = std::unordered_map<uint32 /*entry*/, NpcBotAltSnapshot>;
static NpcBotMgrDataMap _botMgrsData;
static NpcBotDataMap _botsData;
static NpcBotAppearanceDataMap _botsAppearanceData;
static NpcBotExtrasMap _botsExtras;
static NpcBotTransmogDataMap _botsTransmogData;
static NpcBotAltSnapshotMap _altBotSnapshots;
static std::unordered_map<uint32, bool> _altBotPaperdollPendingUpdates;
static uint32 _altBotPaperdollFlushTimer = 1000;
static std::unordered_map<uint32 /*character guid*/, uint32 /*entry*/> _altBotEntriesByCharacter;
static NpcBotRegistry _existingBots;

static std::map<uint32, uint8> _wpMinSpawnLevelPerMapId;
static std::map<uint32, uint8> _wpMaxSpawnLevelPerMapId;
static std::map<uint8, std::set<uint32>> _spareBotIdsPerClassMap;
static CreatureTemplateContainer _botsExtraCreatureTemplates;
static std::unordered_map<uint32, EquipmentInfo const*> _botsExtraCreatureEquipmentTemplates;
static std::set<uint32> _botsExtraCreaturesToDespawn;
static std::set<uint32> _altBotsAwaitingDelete;
static constexpr uint32 ALTBOT_REPUTATION_FLUSH_INTERVAL = 5000;
static uint32 _altBotReputationFlushTimer = ALTBOT_REPUTATION_FLUSH_INTERVAL;

// Maximum item level for soulbound equipment with no RequiredLevel.  This is
// a custom progression curve, rounded per level:
//   1-60: 15 + x + 26 * (x / 59)^6, where x = level - 1
//  61-70: 100 + (215 / 59) * t + (813 / 2950) * t^2,
//         where t = level - 60
// It rises smoothly into the requested level-60 and level-70 anchors while
// keeping low-level gear close to normal leveling progression.
static constexpr std::array<uint16, 70> ALTBOT_SOULBOUND_NO_REQUIRED_LEVEL_ITEM_CAPS
{
     15,  16,  17,  18,  19,  20,  21,  22,  23,  24,
     25,  26,  27,  28,  29,  30,  31,  32,  33,  34,
     35,  36,  37,  38,  39,  40,  41,  42,  43,  44,
     45,  47,  48,  49,  50,  51,  52,  54,  55,  56,
     58,  59,  60,  62,  63,  65,  67,  69,  71,  73,
     75,  77,  79,  82,  84,  87,  90,  93,  96, 100,
    104, 108, 113, 119, 125, 132, 139, 147, 155, 164
};
static_assert(ALTBOT_SOULBOUND_NO_REQUIRED_LEVEL_ITEM_CAPS[0] == 15);
static_assert(ALTBOT_SOULBOUND_NO_REQUIRED_LEVEL_ITEM_CAPS[59] == 100);
static_assert(ALTBOT_SOULBOUND_NO_REQUIRED_LEVEL_ITEM_CAPS[69] == 164);

static uint16 GetAltBotSoulboundNoRequiredLevelItemCap(uint8 level)
{
    std::size_t const clampedLevel = std::clamp<std::size_t>(level, 1, ALTBOT_SOULBOUND_NO_REQUIRED_LEVEL_ITEM_CAPS.size());
    return ALTBOT_SOULBOUND_NO_REQUIRED_LEVEL_ITEM_CAPS[clampedLevel - 1];
}

namespace
{
uint32 GetAuctionatorCharacterGuid()
{
    // Auctionator caches its service session/mail config for the process lifetime.
    // This snapshot keeps the altbot guard aligned across live config reloads.
    static uint32 const characterGuid = sConfigMgr->GetOption<uint32>("Auctionator.CharacterGuid", 0);
    return characterGuid;
}

void FlushAltBotProgress(NpcBotAltSnapshot const& snapshot);
void FlushAltBotReputation(NpcBotAltSnapshot& snapshot);
}

struct WandererSpawnLocation
{
    explicit WandererSpawnLocation(WanderNode const* node) :
        mapId(node->GetMapId()), zoneId(node->GetZoneId()), position(node->GetPosition()) { }

    uint32 mapId;
    uint32 zoneId;
    Position position;
};

using PendingWandererSpawn = std::pair<uint32, WandererSpawnLocation>;
static std::list<PendingWandererSpawn> _botsWanderCreaturesToSpawn;
static std::unordered_map<uint32, uint8> _botsRatedArenaOpponentLevelOverrides;
static std::unordered_map<uint32, std::pair<uint32, uint32>> _botsRatedArenaOpponentGearItemLevelOverrides;

namespace NpcBotDeferredWandererSpawns
{
    static std::unordered_map<uint64, std::list<PendingWandererSpawn>> s_spawnsByZone;
    static std::mutex s_deferredSpawnMutex;

    uint64 MakeZoneKey(uint32 mapId, uint32 zoneId)
    {
        return (uint64(mapId) << 32) | uint64(zoneId);
    }

    void Add(uint32 entry, WandererSpawnLocation&& spawnLoc)
    {
        ASSERT(spawnLoc.zoneId);

        std::lock_guard<std::mutex> lock(s_deferredSpawnMutex);
        s_spawnsByZone[MakeZoneKey(spawnLoc.mapId, spawnLoc.zoneId)].emplace_back(entry, std::move(spawnLoc));
    }

    std::vector<PendingWandererSpawn> Take(uint32 mapId, uint32 zoneId, uint32 maxCount)
    {
        std::vector<PendingWandererSpawn> result;
        if (!maxCount)
            return result;

        std::lock_guard<std::mutex> lock(s_deferredSpawnMutex);

        auto zoneItr = s_spawnsByZone.find(MakeZoneKey(mapId, zoneId));
        if (zoneItr == s_spawnsByZone.end())
            return result;

        std::list<PendingWandererSpawn>& spawns = zoneItr->second;
        result.reserve(std::min<std::size_t>(spawns.size(), maxCount));

        while (!spawns.empty() && result.size() < maxCount)
        {
            result.push_back(std::move(spawns.front()));
            spawns.pop_front();
        }

        if (spawns.empty())
            s_spawnsByZone.erase(zoneItr);

        return result;
    }

    std::vector<PendingWandererSpawn> TakeAny(uint32 maxCount)
    {
        std::vector<PendingWandererSpawn> result;
        if (!maxCount)
            return result;

        std::lock_guard<std::mutex> lock(s_deferredSpawnMutex);
        result.reserve(maxCount);

        for (auto zoneItr = s_spawnsByZone.begin(); zoneItr != s_spawnsByZone.end() && result.size() < maxCount;)
        {
            std::list<PendingWandererSpawn>& spawns = zoneItr->second;
            while (!spawns.empty() && result.size() < maxCount)
            {
                result.push_back(std::move(spawns.front()));
                spawns.pop_front();
            }

            if (spawns.empty())
                zoneItr = s_spawnsByZone.erase(zoneItr);
            else
                ++zoneItr;
        }

        return result;
    }

    bool Has(uint32 mapId, uint32 zoneId)
    {
        std::lock_guard<std::mutex> lock(s_deferredSpawnMutex);

        auto const itr = s_spawnsByZone.find(MakeZoneKey(mapId, zoneId));
        return itr != s_spawnsByZone.end() && !itr->second.empty();
    }
}

static ItemPerBotClassPerBotCategoryMap _botsExtraCreatureSortedGear;

using BotGearStorageMap = std::unordered_map<ObjectGuid /*playerGuid*/, BotBankItemContainer>;
static BotGearStorageMap _botStoredGearMap;
using BotGearSetStorageMap = std::unordered_map<ObjectGuid /*playerGuid*/, BotItemSetsArray>;
static BotGearSetStorageMap _botStoredGearSetMap;

static constexpr std::array<uint32, 10> DeathKnightRuneforgeSpellIds{ 53323, 53331, 53341, 53342, 53343, 53344, 53346, 53347, 62158, 70164 };

static bool BotItemHasStoredEnchantments(Item const* item)
{
    for (auto i : NPCBots::index_array<uint8, MAX_ENCHANTMENT_SLOT>)
    {
        EnchantmentSlot slot = EnchantmentSlot(i);
        if (item->GetEnchantmentId(slot) || item->GetEnchantmentDuration(slot) || item->GetEnchantmentCharges(slot))
            return true;
    }

    return false;
}

static bool BotItemHasSpentCharges(Item const* item)
{
    for (uint8 i = 0; i < MAX_ITEM_PROTO_SPELLS; ++i)
        if (item->GetSpellCharges(i) != item->GetTemplate()->Spells[i].SpellCharges)
            return true;
    return false;
}

static bool allBotsLoaded = false;

static uint32 next_wandering_bot_spawn_delay = 0;

static EventProcessor botSpawnEvents;
static std::unordered_map<ObjectGuid, EventProcessor> botBGJoinEvents;

static bool NpcBotRatedArenaDebug()
{
    return sConfigMgr->GetOption<bool>("NpcBot.Enable.Arena", false) &&
        sConfigMgr->GetOption<bool>("NpcBot.RatedArena.Enabled", true) &&
        sConfigMgr->GetOption<bool>("NpcBot.RatedArena.Debug", false);
}

struct RatedArenaOpponentGearBand
{
    uint32 minRating = 0;
    uint32 maxRating = 0;
    uint32 minItemLevel = 0;
    uint32 maxItemLevel = 0;
    bool explicitMinItemLevel = false;
};

static constexpr uint8 RATED_ARENA_GEAR_SCALE_MAX_BANDS = 8;

static std::string GetDefaultRatedArenaOpponentGearBand(uint8 level, uint8 index)
{
    if (level <= 70)
    {
        switch (index)
        {
            case 0: return "0,999,90,115";
            case 1: return "1000,1399,115,123";
            case 2: return "1400,1699,123,136";
            case 3: return "1700,1999,136,146";
            case 4: return "2000,2399,146,154";
            case 5: return "2400,3000,154,164";
            default: return "";
        }
    }

    switch (index)
    {
        case 0: return "0,999,150,187";
        case 1: return "1000,1399,187,200";
        case 2: return "1400,1699,200,213";
        case 3: return "1700,1999,213,226";
        case 4: return "2000,2399,226,239";
        case 5: return "2400,3000,239,251";
        default: return "";
    }
}

static uint32 GetDefaultRatedArenaOpponentMinItemLevel(uint8 level)
{
    return level <= 70 ? 90 : 150;
}

static bool ParseRatedArenaOpponentGearBand(std::string const& key, std::string const& value, RatedArenaOpponentGearBand& band)
{
    if (value.empty())
        return false;

    std::vector<std::string_view> tokens = Bcore::Tokenize(value, ',', false);
    if (tokens.size() != 3 && tokens.size() != 4)
    {
        BOT_LOG_ERROR("server.loading", "{} must be formatted as minRating,maxRating,maxItemLevel or minRating,maxRating,minItemLevel,maxItemLevel; got '{}'", key, value);
        return false;
    }

    Optional<uint32> minRating = Bcore::StringTo<uint32>(tokens[0]);
    Optional<uint32> maxRating = Bcore::StringTo<uint32>(tokens[1]);
    Optional<uint32> minItemLevel = tokens.size() == 4 ? Bcore::StringTo<uint32>(tokens[2]) : Optional<uint32>(0);
    Optional<uint32> maxItemLevel = Bcore::StringTo<uint32>(tokens[tokens.size() == 4 ? 3 : 2]);
    if (!minRating || !maxRating || !maxItemLevel || (tokens.size() == 4 && !minItemLevel))
    {
        BOT_LOG_ERROR("server.loading", "{} contains invalid uint32 value '{}'", key, value);
        return false;
    }

    band.minRating = std::clamp<uint32>(*minRating, 0, 10000);
    band.maxRating = std::clamp<uint32>(*maxRating, 0, 10000);
    band.minItemLevel = std::clamp<uint32>(minItemLevel.value_or(0), 0, 350);
    band.maxItemLevel = std::clamp<uint32>(*maxItemLevel, 0, 350);
    band.explicitMinItemLevel = tokens.size() == 4;

    if (band.maxRating < band.minRating)
        std::swap(band.minRating, band.maxRating);

    if (band.maxItemLevel < band.minItemLevel)
        std::swap(band.minItemLevel, band.maxItemLevel);

    return band.maxItemLevel != 0;
}

static uint8 GetRatedArenaOpponentGearScaleLevel(PvPDifficultyEntry const* bracketEntry)
{
    if (bracketEntry && bracketEntry->maxLevel <= 70)
        return 70;

    return 80;
}

static uint32 GetRatedArenaOpponentLeaderRating(Player const* groupLeader, uint8 arenaType, uint32 fallbackRating)
{
    uint32 leaderRating = 0;
    uint8 slot = ArenaTeam::GetSlotByType(arenaType);
    if (groupLeader && slot < MAX_ARENA_SLOT)
        leaderRating = groupLeader->GetArenaPersonalRating(slot);

    if (!leaderRating)
        leaderRating = fallbackRating;

    return leaderRating ? leaderRating : 1;
}

static RatedArenaOpponentGearBand GetRatedArenaOpponentGearBand(uint32 rating, PvPDifficultyEntry const* bracketEntry)
{
    if (!sConfigMgr->GetOption<bool>("NpcBot.RatedArena.OpponentBots.GearScale.Enabled", true))
        return {};

    uint8 level = GetRatedArenaOpponentGearScaleLevel(bracketEntry);
    std::vector<RatedArenaOpponentGearBand> bands;
    bands.reserve(RATED_ARENA_GEAR_SCALE_MAX_BANDS);

    for (uint8 i = 0; i < RATED_ARENA_GEAR_SCALE_MAX_BANDS; ++i)
    {
        std::string key = "NpcBot.RatedArena.OpponentBots.GearScale." + std::to_string(level) + "." + std::to_string(i);
        std::string defaultValue = GetDefaultRatedArenaOpponentGearBand(level, i);
        std::string value = sConfigMgr->GetOption<std::string>(key, defaultValue, !defaultValue.empty());

        RatedArenaOpponentGearBand band;
        if (ParseRatedArenaOpponentGearBand(key, value, band))
            bands.push_back(band);
    }

    if (bands.empty())
        return {};

    std::sort(bands.begin(), bands.end(), [](RatedArenaOpponentGearBand const& left, RatedArenaOpponentGearBand const& right)
    {
        return left.minRating < right.minRating;
    });

    uint32 inferredMinItemLevel = GetDefaultRatedArenaOpponentMinItemLevel(level);
    for (RatedArenaOpponentGearBand& band : bands)
    {
        if (!band.explicitMinItemLevel)
            band.minItemLevel = std::min(inferredMinItemLevel, band.maxItemLevel);

        inferredMinItemLevel = band.maxItemLevel;
    }

    for (RatedArenaOpponentGearBand const& band : bands)
        if (rating >= band.minRating && rating <= band.maxRating)
            return band;

    RatedArenaOpponentGearBand const* bestLowerBand = nullptr;
    for (RatedArenaOpponentGearBand const& band : bands)
    {
        if (rating < band.minRating)
            break;

        bestLowerBand = &band;
    }

    return bestLowerBand ? *bestLowerBand : bands.front();
}

static float GetClampedRatedArenaOpponentDamageMultiplier(char const* optionName)
{
    float value = sConfigMgr->GetOption<float>(optionName, 1.0f);
    if (!std::isfinite(value))
        value = 1.0f;

    return std::clamp(value, 0.0f, 10.0f);
}

bool BotBankItemCompare::operator()(Item const* item1, Item const* item2) const
{
    ItemTemplate const* proto1 = item1->GetTemplate();
    ItemTemplate const* proto2 = item2->GetTemplate();

    if (proto1->Class == proto2->Class)
    {
        if (proto1->SubClass == proto2->SubClass)
        {
            if (proto1->InventoryType == proto2->InventoryType)
            {
                if (proto1->Quality == proto2->Quality)
                {
                    // Dinkle: Sort by gear score, higher gear score should be first in set, so sort in reverse
                    float gs1 = CalculateItemGearScoreRaw(proto1);
                    float gs2 = CalculateItemGearScoreRaw(proto2);
                    //endDinkle If gear score is the same, sort by name to ensure consistent order, otherwise items may swap places in bot inventory on each restart
                    if (gs1 == gs2)
                    {
                        if (proto1->Name1 == proto2->Name1)
                            return item1->GetGUID().GetCounter() < item2->GetGUID().GetCounter();
                        return proto1->Name1 < proto2->Name1;
                    }
                    return gs1 < gs2;
                }
                return proto1->Quality > proto2->Quality;
            }
            return proto1->InventoryType < proto2->InventoryType;
        }
        return proto1->SubClass < proto2->SubClass;
    }
    return proto1->Class < proto2->Class;
}

class BotBattlegroundEnterEvent : public BasicEvent
{
    const ObjectGuid _playerGUID;
    const ObjectGuid _botGUID;
    const BattlegroundQueueTypeId _bgQueueTypeId;
    const BattlegroundTypeId _bgTypeId;
    const uint64 _removeTime;

public:
    BotBattlegroundEnterEvent(ObjectGuid playerGUID, ObjectGuid botGUID, BattlegroundQueueTypeId bgQueueTypeId, BattlegroundTypeId bgTypeId, uint64 removeTime)
        : _playerGUID(playerGUID), _botGUID(botGUID), _bgQueueTypeId(bgQueueTypeId), _bgTypeId(bgTypeId), _removeTime(removeTime) {}

    void AbortMe()
    {
        BOT_LOG_ERROR("npcbots", "BotBattlegroundEnterEvent: Aborting bot {} bg {}!", _botGUID.GetEntry(), uint32(_bgQueueTypeId));
        BattlegroundQueue& queue = sBattlegroundMgr->GetBattlegroundQueue(_bgQueueTypeId);
        if (queue.m_QueuedPlayers.contains(_botGUID))
            queue.RemovePlayer(_botGUID, true);
        BotDataMgr::DespawnWandererBot(_botGUID.GetEntry());
    }

    void AbortAll()
    {
        BOT_LOG_ERROR("npcbots", "BotBattlegroundEnterEvent: Aborting ALL bots by {} bg {}!", _playerGUID.GetCounter(), uint32(_bgQueueTypeId));
        AbortMe();

        auto itr = botBGJoinEvents.find(_playerGUID);
        if (itr != botBGJoinEvents.end())
            itr->second.KillAllEvents(false);
    }

    bool RetryLater(uint64 e_time, char const* reason)
    {
        constexpr uint32 retryDelayMs = 2000;
        if (e_time + retryDelayMs >= _removeTime)
            return false;

        auto itr = botBGJoinEvents.find(_playerGUID);
        if (itr == botBGJoinEvents.end())
            return false;

        if (NpcBotRatedArenaDebug())
        {
            BOT_LOG_INFO("npcbots", "RatedArena NPCBot debug: retrying bot {} entry in {} ms ({})",
                _botGUID.ToString(), retryDelayMs, reason ? reason : "waiting");
        }

        itr->second.AddEventAtOffset(new BotBattlegroundEnterEvent(_playerGUID, _botGUID, _bgQueueTypeId, _bgTypeId, _removeTime), Milliseconds(retryDelayMs));
        return true;
    }

    bool Execute(uint64 e_time, uint32 /*p_time*/) override
    {
        if (e_time >= _removeTime)
        {
            AbortMe();
            return true;
        }
        else if (Creature const* bot = BotDataMgr::FindBot(_botGUID.GetEntry()))
        {
            // Battleground is created at this point, try to find it
            BattlegroundQueue& queue = sBattlegroundMgr->GetBattlegroundQueue(_bgQueueTypeId);
            BattlegroundQueue::QueuedPlayersMap::const_iterator qpm_citr = queue.m_QueuedPlayers.find(_botGUID);
            GroupQueueInfo const* my_gqi = qpm_citr != queue.m_QueuedPlayers.cend() ? qpm_citr->second : nullptr;
            TeamId queuedTeamId = my_gqi && my_gqi->teamId < TEAM_NEUTRAL ? my_gqi->teamId : BotDataMgr::GetTeamIdForFaction(bot->GetFaction());
            uint32 queuedArenaTeamId = my_gqi ? my_gqi->ArenaTeamId : 0;
            bool queuedProxy = my_gqi && my_gqi->IsNpcBotRatedArenaProxy;
            uint32 queuedParticipants = my_gqi ? uint32(my_gqi->Players.size()) : 0;
            uint32 invitedInstanceId = my_gqi ? my_gqi->IsInvitedToBGInstanceGUID : 0;
            Battleground* bg = nullptr;
            if (invitedInstanceId)
            {
                bg = sBattlegroundMgr->GetBattleground(invitedInstanceId, _bgTypeId);
                if (!bg)
                    bg = sBattlegroundMgr->GetBattleground(invitedInstanceId, BATTLEGROUND_TYPE_NONE);
            }

            if (!my_gqi)
            {
                BOT_LOG_ERROR("npcbots", "BotBattlegroundEnterEvent: bot {} cannot enter bg because it is no longer queued (queueType {}, bgType {})",
                    _botGUID.ToString(), uint32(_bgQueueTypeId), uint32(_bgTypeId));
                AbortMe();
                return true;
            }

            if (!invitedInstanceId)
            {
                if (RetryLater(e_time, "not invited yet"))
                    return true;

                BOT_LOG_ERROR("npcbots", "BotBattlegroundEnterEvent: bot {} cannot enter bg because no invite arrived before timeout (queueType {}, bgType {}, team {}, arenaTeam {}, proxy {}, participants {})",
                    _botGUID.ToString(), uint32(_bgQueueTypeId), uint32(_bgTypeId), uint32(queuedTeamId), queuedArenaTeamId, queuedProxy, queuedParticipants);
                AbortMe();
                return true;
            }

            if (!bg)
            {
                if (RetryLater(e_time, "invited bg instance not visible yet"))
                    return true;

                BOT_LOG_ERROR("npcbots", "BotBattlegroundEnterEvent: bot {} cannot enter bg. bgExists=false invitedInstance={} queueType={} requestedBgType={} team={} arenaTeam={} proxy={} participants={}",
                    _botGUID.ToString(), invitedInstanceId, uint32(_bgQueueTypeId), uint32(_bgTypeId), uint32(queuedTeamId), queuedArenaTeamId, queuedProxy, queuedParticipants);
                AbortMe();
                return true;
            }

            if (bg->GetPlayersCountByTeam(TEAM_ALLIANCE) + bg->GetPlayersCountByTeam(TEAM_HORDE) >= bg->GetMaxPlayersPerTeam() * 2)
            {
                BOT_LOG_ERROR("npcbots", "BotBattlegroundEnterEvent: bot {} cannot enter bg {} because it is full. map={} queueType={} requestedBgType={} actualBgType={} team={} arenaTeam={} proxy={} participants={}",
                    _botGUID.ToString(), bg->GetInstanceID(), bg->GetMapId(), uint32(_bgQueueTypeId), uint32(_bgTypeId), uint32(bg->GetBgTypeID()), uint32(queuedTeamId), queuedArenaTeamId, queuedProxy, queuedParticipants);
                AbortMe();
                return true;
            }

            if (!queue.IsBotInvited(_botGUID, bg->GetInstanceID()))
            {
                BOT_LOG_ERROR("npcbots", "BotBattlegroundEnterEvent: bot {} is not invited to bg instance {} (queuedTeam {}, arenaTeam {}, proxy {})",
                    _botGUID.ToString(), bg->GetInstanceID(), uint32(queuedTeamId), queuedArenaTeamId, queuedProxy);
                AbortMe();
                return true;
            }

            if (bg->GetPlayersCountByTeam(TEAM_ALLIANCE) + bg->GetPlayersCountByTeam(TEAM_HORDE) > 0)
            {
                Map* bgMap = ASSERT_NOTNULL(sMapMgr->FindMap(bg->GetMapId(), bg->GetInstanceID()));
                Position const* startPosition = bg->GetTeamStartPosition(queuedTeamId);
                if (!startPosition)
                {
                    BOT_LOG_ERROR("npcbots", "BotBattlegroundEnterEvent: bot {} has invalid queued team {} for bg {} arenaTeam {} proxy {}",
                        _botGUID.ToString(), uint32(queuedTeamId), bg->GetInstanceID(), queuedArenaTeamId, queuedProxy);
                    AbortMe();
                    return true;
                }

                if (NpcBotRatedArenaDebug())
                {
                    BOT_LOG_INFO("npcbots", "RatedArena NPCBot debug: moving bot {} entry {} to bg {} map {} team {} arenaTeam {} proxy {} queuedParticipants {}",
                        _botGUID.ToString(), _botGUID.GetEntry(), bg->GetInstanceID(), bg->GetMapId(), uint32(queuedTeamId), queuedArenaTeamId, queuedProxy, queuedParticipants);
                }

                queue.RemovePlayer(bot->GetGUID(), false);

                //BG is set second time in Battleground::AddBot() but it's the same value so this is alright
                bot->GetBotAI()->SetBG(bg);

                Creature* mutableBot = const_cast<Creature*>(bot);
                if (mutableBot->IsFreeBot() || mutableBot->IsWandererBot())
                    mutableBot->SetFaction(queuedTeamId == TEAM_ALLIANCE ? FACTION_TEMPLATE_ALLIANCE_DEFAULT : FACTION_TEMPLATE_HORDE_DEFAULT);

                BotMgr::TeleportBot(mutableBot, bgMap, startPosition, true, false);
            }
            else
            {
                if (RetryLater(e_time, "arena has no participants yet"))
                    return true;

                BOT_LOG_ERROR("npcbots", "BotBattlegroundEnterEvent: bot {} timed out waiting for players in bg {} (leader {}, team {}, arenaTeam {}, proxy {}, participants {})",
                    _botGUID.ToString(), bg->GetInstanceID(), _playerGUID.ToString(), uint32(queuedTeamId), queuedArenaTeamId, queuedProxy, queuedParticipants);
                AbortMe();
            }
        }

        return true;
    }

    void Abort(uint64 /*e_time*/) override { AbortMe(); }
};

static void SpawnWandererBot(uint32 bot_id, WandererSpawnLocation const& spawnLoc, NpcBotRegistry* registry)
{
    CreatureTemplate const& bot_template = _botsExtraCreatureTemplates.at(bot_id);
    NpcBotData const* bot_data = BotDataMgr::SelectNpcBotData(bot_id);
    NpcBotExtras const* bot_extras = BotDataMgr::SelectNpcBotExtras(bot_id);
    Position spawnPos = spawnLoc.position;

    ASSERT(bot_data);
    ASSERT(bot_extras);

    Map* map = sMapMgr->CreateBaseMap(spawnLoc.mapId);
    map->LoadGrid(spawnLoc.position.GetPositionX(), spawnLoc.position.GetPositionY());

    BOT_LOG_DEBUG("npcbots", "Spawning wandering bot: {} ({}) class {} race {} fac {}, location: mapId {} zoneId {} {}",
        bot_template.Name.c_str(), bot_id, uint32(bot_extras->bclass), uint32(bot_extras->race), bot_data->faction,
        spawnLoc.mapId, spawnLoc.zoneId, spawnLoc.position.ToString().c_str());

    Creature* bot = new Creature();
    if (!bot->LoadBotCreatureFromDB(0, map, true, true, bot_id, &spawnPos))
    {
        delete bot;
        BOT_LOG_FATAL("server.loading", "Cannot load npcbot from DB!");
        ASSERT(false);
    }

    if (registry)
        registry->insert(bot);
}

uint32 BotDataMgr::SpawnDeferredWanderersInZone(uint32 mapId, uint32 zoneId, uint32 maxCount)
{
    std::vector<PendingWandererSpawn> spawns =
        NpcBotDeferredWandererSpawns::Take(mapId, zoneId, maxCount);

    for (auto const& [entry, spawnLoc] : spawns)
        SpawnWandererBot(entry, spawnLoc, nullptr);

    return uint32(spawns.size());
}

uint32 BotDataMgr::SpawnDeferredWanderers(uint32 maxCount)
{
    std::vector<PendingWandererSpawn> spawns = NpcBotDeferredWandererSpawns::TakeAny(maxCount);

    for (auto const& [entry, spawnLoc] : spawns)
        SpawnWandererBot(entry, spawnLoc, nullptr);

    return uint32(spawns.size());
}

bool BotDataMgr::HasDeferredWanderersInZone(uint32 mapId, uint32 zoneId)
{
    return NpcBotDeferredWandererSpawns::Has(mapId, zoneId);
}

void BotDataMgr::DespawnWandererBot(uint32 entry)
{
    Creature const* bot = FindBot(entry);
    if (bot && bot->IsWandererBot())
    {
        if (bot->GetBotAI())
            bot->GetBotAI()->canUpdate = false;
        _botsExtraCreaturesToDespawn.insert(entry);
    }
    else
        BOT_LOG_ERROR("npcbots", "DespawnWandererBot(): trying to despawn non-existing wanderer bot {} '{}'!", entry, bot ? bot->GetName() : "unknown");
}

bool BotDataMgr::IsRatedArenaOpponentBot(Creature const* bot)
{
    return bot && bot->IsNPCBot() && bot->GetMap() && bot->GetMap()->IsBattleArena() &&
        GetRatedArenaOpponentLevelOverride(bot->GetEntry()) != 0;
}

float BotDataMgr::GetRatedArenaOpponentDamageDoneMultiplier()
{
    return GetClampedRatedArenaOpponentDamageMultiplier("NpcBot.RatedArena.OpponentBots.DamageDoneMultiplier");
}

float BotDataMgr::GetRatedArenaOpponentDamageTakenMultiplier()
{
    return GetClampedRatedArenaOpponentDamageMultiplier("NpcBot.RatedArena.OpponentBots.DamageTakenMultiplier");
}

void BotDataMgr::SetRatedArenaOpponentLevelOverride(uint32 entry, uint8 level)
{
    if (level)
        _botsRatedArenaOpponentLevelOverrides[entry] = level;
}

uint8 BotDataMgr::GetRatedArenaOpponentLevelOverride(uint32 entry)
{
    auto itr = _botsRatedArenaOpponentLevelOverrides.find(entry);
    return itr != _botsRatedArenaOpponentLevelOverrides.end() ? itr->second : 0;
}

void BotDataMgr::ClearRatedArenaOpponentLevelOverride(uint32 entry)
{
    _botsRatedArenaOpponentLevelOverrides.erase(entry);
}

void BotDataMgr::SetRatedArenaOpponentGearItemLevelOverride(uint32 entry, uint32 minItemLevel, uint32 maxItemLevel)
{
    if (maxItemLevel)
        _botsRatedArenaOpponentGearItemLevelOverrides[entry] = { std::min(minItemLevel, maxItemLevel), maxItemLevel };
}

std::pair<uint32, uint32> BotDataMgr::GetRatedArenaOpponentGearItemLevelOverride(uint32 entry)
{
    auto itr = _botsRatedArenaOpponentGearItemLevelOverrides.find(entry);
    return itr != _botsRatedArenaOpponentGearItemLevelOverrides.end() ? itr->second : std::pair<uint32, uint32>{};
}

void BotDataMgr::ClearRatedArenaOpponentGearItemLevelOverride(uint32 entry)
{
    _botsRatedArenaOpponentGearItemLevelOverrides.erase(entry);
}

static void SpawnDungeonBot(uint32 bot_id, Player const* owner)
{
    CreatureTemplate const& bot_template = _botsExtraCreatureTemplates.at(bot_id);
    NpcBotData const* bot_data = BotDataMgr::SelectNpcBotData(bot_id);
    NpcBotExtras const* bot_extras = BotDataMgr::SelectNpcBotExtras(bot_id);

    ASSERT(bot_data);
    ASSERT(bot_extras);

    Map* map = owner->GetMap();

    BOT_LOG_DEBUG("npcbots", "Spawning dungeon bot for player {}: {} ({}) class {} spec {} race {} fac {}, location: mapId {} {}",
        owner->GetName(), bot_template.Name, bot_id, uint32(bot_extras->bclass), uint32(bot_data->spec), uint32(bot_extras->race), bot_data->faction,
        owner->GetMapId(), owner->GetPosition().ToString());

    TempSummon* bot = map->SummonCreature(bot_id, *owner);
    if (!bot)
    {
        BOT_LOG_FATAL("npcbots", "Cannot spawn bot {} ({}) for player {}!", bot_id, bot_template.Name, owner->GetGUID().ToString());
        ABORT();
    }

    bot->setActive(true);

    ASSERT(owner->GetBotMgr()->AddDungeonBot(bot) == BOT_ADD_SUCCESS);
}

void BotDataMgr::DespawnDungeonBot(uint32 entry)
{
    Creature const* bot = FindBot(entry);
    if (bot && bot->IsSummon())
    {
        if (bot->GetBotAI())
            bot->GetBotAI()->canUpdate = false;
        _botsExtraCreaturesToDespawn.insert(entry);
    }
    else
        BOT_LOG_ERROR("npcbots", "DespawnDungeonBot(): trying to despawn non-existing dungeon bot {} '{}'!", entry, bot ? bot->GetName() : "unknown");
}

uint32 BotDataMgr::ReserveNpcBotEntry()
{
    static constexpr uint32 MAX_RESERVED_BOT_ENTRY = 0x00FFFFFF;
    static std::mutex reservationLock;
    static uint32 highWaterEntry = 0;

    ASSERT(AllBotsLoaded(), "NPCBot entries cannot be reserved before NPCBot data is loaded");
    std::lock_guard lock(reservationLock);

    if (!highWaterEntry)
    {
        highWaterEntry = BOT_ENTRY_CREATE_BEGIN - 1;

        CharacterDatabasePreparedStatement* selectStmt =
            CharacterDatabase.GetPreparedStatement(CHAR_SEL_NPCBOT_ENTRY_HIGH_WATER);
        selectStmt->SetData(0, uint32(BOT_GIVER_ENTRY));
        if (PreparedQueryResult result = CharacterDatabase.Query(selectStmt))
        {
            highWaterEntry = std::max(highWaterEntry, result->Fetch()[0].Get<uint32>());
        }

        auto const updateHighWater = [](uint32 entry)
        {
            if (entry >= BOT_ENTRY_CREATE_BEGIN && entry <= MAX_RESERVED_BOT_ENTRY)
                highWaterEntry = std::max(highWaterEntry, entry);
        };

        for (auto const& [entry, _] : *sObjectMgr->GetCreatureTemplates())
            updateHighWater(entry);
        for (uint32 entry : GetExistingNPCBotIds())
            updateHighWater(entry);
        for (auto const& [entry, _] : _botsExtraCreatureTemplates)
            updateHighWater(entry);

        ASSERT(highWaterEntry >= BOT_ENTRY_CREATE_BEGIN - 1 && highWaterEntry < MAX_RESERVED_BOT_ENTRY,
            "Saved NPCBot entry high-water mark is outside the valid 24-bit creature-entry range");
    }

    do
    {
        ASSERT(highWaterEntry < MAX_RESERVED_BOT_ENTRY, "Reserved NPCBot creature entry space is exhausted");
        ++highWaterEntry;
    } while (sObjectMgr->GetCreatureTemplate(highWaterEntry));

    CharacterDatabasePreparedStatement* persistStmt =
        CharacterDatabase.GetPreparedStatement(CHAR_UPSERT_NPCBOT_ENTRY_HIGH_WATER);
    persistStmt->SetData(0, uint32(BOT_GIVER_ENTRY));
    persistStmt->SetData(1, highWaterEntry);
    CharacterDatabase.DirectExecute(persistStmt);

    return highWaterEntry;
}

struct WanderingBotsGenerator
{
private:
    using NodeVec = std::vector<WanderNode const*>;

    const std::map<uint8, uint32> wbot_faction_for_ex_class = {
        {BOT_CLASS_BM, FACTION_TEMPLATE_NEUTRAL_HOSTILE/*2u*/},
        {BOT_CLASS_SPHYNX, FACTION_TEMPLATE_NEUTRAL_HOSTILE},
        {BOT_CLASS_ARCHMAGE, FACTION_TEMPLATE_NEUTRAL_HOSTILE/*1u*/},
        {BOT_CLASS_DREADLORD, FACTION_TEMPLATE_NEUTRAL_HOSTILE},
        {BOT_CLASS_SPELLBREAKER, FACTION_TEMPLATE_NEUTRAL_HOSTILE/*1610u*/},
        {BOT_CLASS_DARK_RANGER, FACTION_TEMPLATE_NEUTRAL_HOSTILE},
        {BOT_CLASS_NECROMANCER, FACTION_TEMPLATE_NEUTRAL_HOSTILE},
        {BOT_CLASS_SEA_WITCH, FACTION_TEMPLATE_NEUTRAL_HOSTILE},
        {BOT_CLASS_CRYPT_LORD, FACTION_TEMPLATE_NEUTRAL_HOSTILE}
    };

    uint32 next_bot_id;
    uint32 enabledBotsCount;

    void AllocateNextBotId()
    {
        next_bot_id = BotDataMgr::ReserveNpcBotEntry();
    }

    WanderingBotsGenerator()
    {
        next_bot_id = BOT_ENTRY_CREATE_BEGIN - 1;

        for (uint8 c = BOT_CLASS_WARRIOR; c < BOT_CLASS_END; ++c)
            if (BotCfg::IsWanderingClassEnabled(c) && !_spareBotIdsPerClassMap.contains(c))
                _spareBotIdsPerClassMap.insert({ c, {} });

        for (auto const& [id, extras] : _botsExtras)
        {
            uint8 c = extras.bclass;
            if (c != BOT_CLASS_NONE && BotCfg::IsWanderingClassEnabled(c))
            {
                ++enabledBotsCount;
                if (!_botsData.contains(id))
                {
                    ASSERT(_spareBotIdsPerClassMap.contains(c));
                    _spareBotIdsPerClassMap.at(c).insert(id);
                }
            }
        }

        for (uint8 c = BOT_CLASS_WARRIOR; c < BOT_CLASS_END; ++c)
            if (_spareBotIdsPerClassMap.contains(c) && _spareBotIdsPerClassMap.at(c).empty())
                _spareBotIdsPerClassMap.erase(c);
    }

    void GenerateDungeonBotToSpawn(std::tuple<uint32, uint8, uint8, uint32>&& entry_class_spec_roles, Player const* owner)
    {
        AllocateNextBotId();

        const auto& [orig_entry, bot_class, bot_spec, bot_roles] = entry_class_spec_roles;
        CreatureTemplate const* orig_template = ASSERT_NOTNULL(sObjectMgr->GetCreatureTemplate(orig_entry));
        NpcBotExtras const* orig_extras = ASSERT_NOTNULL(BotDataMgr::SelectNpcBotExtras(orig_entry));
        CreatureTemplate& bot_template = _botsExtraCreatureTemplates[next_bot_id];

        //copy all fields
        bot_template = *orig_template;
        bot_template.Entry = next_bot_id;
        bot_template.SubName = "";
        bot_template.KillCredit[0] = orig_entry;

        bot_template.minlevel = owner->GetLevel();
        bot_template.maxlevel = owner->GetLevel();

        bot_template.InitializeQueryData();

        ObjectGuid::LowType owner_lowguid = owner->GetGUID().GetCounter();
        _botsData.emplace(std::piecewise_construct, std::forward_as_tuple(next_bot_id), std::forward_as_tuple(owner_lowguid, 0ull, bot_roles, FACTION_FRIENDLY, bot_spec));
        _botsExtras.emplace(next_bot_id, NpcBotExtras{.race = orig_extras->race, .bclass = bot_class});
        if (NpcBotAppearanceData const* orig_apdata = BotDataMgr::SelectNpcBotAppearance(orig_entry))
            _botsAppearanceData.emplace(std::piecewise_construct, std::forward_as_tuple(next_bot_id), std::forward_as_tuple(orig_apdata->gender, orig_apdata->skin, orig_apdata->face, orig_apdata->hair, orig_apdata->haircolor, orig_apdata->features));

        int8 beqId = 1;
        _botsExtraCreatureEquipmentTemplates[next_bot_id] = sObjectMgr->GetEquipmentInfo(orig_entry, beqId);

        SpawnDungeonBot(next_bot_id, owner);

        _spareBotIdsPerClassMap.at(bot_class).erase(orig_entry);
        if (_spareBotIdsPerClassMap.at(bot_class).empty())
            _spareBotIdsPerClassMap.erase(bot_class);
    }

    bool GenerateWanderingBotToSpawn(std::pair<uint8, uint32> const& spareBotPair, uint8 desired_bracket,
        NodeVec const& spawns_a, NodeVec const& spawns_h, NodeVec const& spawns_n,
        bool immediate, PvPDifficultyEntry const* bracketEntry, NpcBotRegistry* registry, uint32 gearMinItemLevelOverride = 0, uint32 gearMaxItemLevelOverride = 0, uint8 levelOverride = 0)
    {
        AllocateNextBotId();

        const auto [bot_class, orig_entry] = spareBotPair;
        CreatureTemplate const* orig_template = ASSERT_NOTNULL(sObjectMgr->GetCreatureTemplate(orig_entry));
        NpcBotExtras const* orig_extras = ASSERT_NOTNULL(BotDataMgr::SelectNpcBotExtras(orig_entry));
        uint32 bot_faction = BotDataMgr::GetDefaultFactionForBotRaceClass(bot_class, orig_extras->race);

        NodeVec const* bot_spawn_nodes;
        TeamId bot_team = BotDataMgr::GetTeamIdForFaction(bot_faction);
        switch (bot_team)
        {
            case TEAM_ALLIANCE:
                bot_spawn_nodes = &spawns_a;
                break;
            case TEAM_HORDE:
                bot_spawn_nodes = &spawns_h;
                break;
            default:
                bot_spawn_nodes = &spawns_n;
                break;
        }
        NodeVec level_nodes;
        level_nodes.reserve(bot_spawn_nodes->size());
        desired_bracket = std::max<uint8>(desired_bracket, BotDataMgr::GetMinLevelForBotClass(bot_class) / 10);
        for (WanderNode const* node : *bot_spawn_nodes)
        {
            if (desired_bracket * 10 + 9 >= node->GetLevels().first && node->GetLevels().second >= desired_bracket * 10)
                level_nodes.push_back(node);
        }

        ASSERT(!level_nodes.empty());
        WanderNode const* spawnLoc = Bcore::Containers::SelectRandomContainerElement(level_nodes);

        CreatureTemplate& bot_template = _botsExtraCreatureTemplates[next_bot_id];
        //copy all fields
        bot_template = *orig_template;
        bot_template.Entry = next_bot_id;
        bot_template.SubName = "";
        bot_template.speed_run = BotCfg::GetBotWandererSpeedMod();
        bot_template.KillCredit[0] = orig_entry;

        uint32 max_level = DEFAULT_MAX_LEVEL;
        if (bracketEntry && BotCfg::IsBotLevelCappedByConfigBG())
        {
            uint32 max_expansion_level;
            switch (sWorld->getIntConfig(CONFIG_EXPANSION))
            {
                case EXPANSION_CLASSIC:                max_expansion_level = 60;                break;
                case EXPANSION_THE_BURNING_CRUSADE:    max_expansion_level = 70;                break;
                case EXPANSION_WRATH_OF_THE_LICH_KING: max_expansion_level = 80;                break;
                default:                               max_expansion_level = DEFAULT_MAX_LEVEL; break;
            }

            max_level = std::min<uint32>(sWorld->getIntConfig(CONFIG_MAX_PLAYER_LEVEL), max_level);
            max_level = std::min<uint32>(max_expansion_level, max_level);
        }

        if (bracketEntry)
        {
            //force level range for bgs
            bot_template.minlevel = std::min<uint32>(bracketEntry->minLevel, max_level);
            bot_template.maxlevel = std::min<uint32>(bracketEntry->maxLevel, max_level);
            if (sWorld->getBoolConfig(CONFIG_BG_XP_FOR_KILL))
                bot_template.flags_extra &= ~(CREATURE_FLAG_EXTRA_NO_XP);
        }
        else
        {
            bot_template.minlevel = std::min<uint32>(std::max<uint32>(desired_bracket * 10, spawnLoc->GetLevels().first), max_level);
            bot_template.maxlevel = std::min<uint32>(std::min<uint32>(desired_bracket * 10 + 9, spawnLoc->GetLevels().second), max_level);
            bot_template.flags_extra &= ~(CREATURE_FLAG_EXTRA_NO_XP);

            if (sWorld->IsFFAPvPRealm())
            {
                bot_template.faction = FACTION_TEMPLATE_NEUTRAL_HOSTILE;
                bot_faction = FACTION_TEMPLATE_NEUTRAL_HOSTILE;
            }
        }

        bot_template.InitializeQueryData();

        uint8 bot_spec = BotDataMgr::SelectSpecForClass(bot_class);
        _botsData.emplace(std::piecewise_construct, std::forward_as_tuple(next_bot_id), std::forward_as_tuple(BotDataMgr::DefaultRolesForClass(bot_class, bot_spec), bot_faction, bot_spec));
        _botsExtras.emplace(next_bot_id, NpcBotExtras{.race = orig_extras->race, .bclass = bot_class});
        if (NpcBotAppearanceData const* orig_apdata = BotDataMgr::SelectNpcBotAppearance(orig_entry))
            _botsAppearanceData.emplace(std::piecewise_construct, std::forward_as_tuple(next_bot_id), std::forward_as_tuple(orig_apdata->gender, orig_apdata->skin, orig_apdata->face, orig_apdata->hair, orig_apdata->haircolor, orig_apdata->features));

        int8 beqId = 1;
        _botsExtraCreatureEquipmentTemplates[next_bot_id] = sObjectMgr->GetEquipmentInfo(orig_entry, beqId);

        //We do not create CreatureData for generated bots

        if (levelOverride)
            BotDataMgr::SetRatedArenaOpponentLevelOverride(next_bot_id, levelOverride);

        if (gearMaxItemLevelOverride)
            BotDataMgr::SetRatedArenaOpponentGearItemLevelOverride(next_bot_id, gearMinItemLevelOverride, gearMaxItemLevelOverride);

        CellCoord c = Bcore::ComputeCellCoord(spawnLoc->m_positionX, spawnLoc->m_positionY);
        GridCoord g = Bcore::ComputeGridCoord(spawnLoc->m_positionX, spawnLoc->m_positionY);
        ASSERT(c.IsCoordValid(), "Invalid Cell coord!");
        ASSERT(g.IsCoordValid(), "Invalid Grid coord!");
        Map* map = sMapMgr->CreateBaseMap(spawnLoc->GetMapId());
        ASSERT(map->GetEntry()->IsContinent() || map->GetEntry()->IsBattlegroundOrArena(), map->GetDebugInfo().c_str());

        WandererSpawnLocation pendingSpawn(spawnLoc);

        if (immediate)
            SpawnWandererBot(next_bot_id, pendingSpawn, registry);
        else if (BotCfg::InactiveWanderingBotsWithoutZonePlayers() && pendingSpawn.zoneId)
            NpcBotDeferredWandererSpawns::Add(next_bot_id, std::move(pendingSpawn));
        else
            _botsWanderCreaturesToSpawn.emplace_back(next_bot_id, std::move(pendingSpawn));

        _spareBotIdsPerClassMap.at(bot_class).erase(orig_entry);
        if (_spareBotIdsPerClassMap.at(bot_class).empty())
            _spareBotIdsPerClassMap.erase(bot_class);

        return true;
    }

public:
    Creature* GenerateAltBotToSpawn(Player* owner, NpcBotAltSnapshot&& snapshot, std::string* error)
    {
        auto fail = [error](std::string_view message) -> Creature*
        {
            if (error)
                *error = message;
            return nullptr;
        };

        if (!owner || !owner->GetBotMgr())
            return fail("The owner is not ready to control an alt bot.");
        if (!snapshot.characterGuid || !snapshot.accountId || snapshot.name.empty())
            return fail("The character snapshot is incomplete.");
        if (_altBotEntriesByCharacter.contains(snapshot.characterGuid))
            return fail("That character already has an active or pending alt bot.");
        if (!BotDataMgr::IsValidSpecForClass(snapshot.botClass, snapshot.spec))
            snapshot.spec = BotDataMgr::SelectSpecForClass(snapshot.botClass);

        uint32 originalEntry = 0;
        EquipmentInfo const* equipmentInfo = nullptr;
        int32 bestScore = -1;
        for (auto const& [candidateEntry, extras] : _botsExtras)
        {
            if (extras.bclass != snapshot.botClass || _botsExtraCreatureTemplates.contains(candidateEntry))
                continue;

            CreatureTemplate const* candidateTemplate = sObjectMgr->GetCreatureTemplate(candidateEntry);
            if (!candidateTemplate || !candidateTemplate->IsNPCBot())
                continue;

            int8 equipmentId = 1;
            EquipmentInfo const* candidateEquipment = sObjectMgr->GetEquipmentInfo(candidateEntry, equipmentId);
            if (!candidateEquipment)
                continue;

            int32 score = extras.race == snapshot.race ? 4 : 0;
            if (NpcBotAppearanceData const* appearance = BotDataMgr::SelectNpcBotAppearance(candidateEntry))
                score += appearance->gender == snapshot.gender ? 2 : 0;

            if (score > bestScore)
            {
                bestScore = score;
                originalEntry = candidateEntry;
                equipmentInfo = candidateEquipment;
                if (score == 6)
                    break;
            }
        }

        if (!originalEntry || !equipmentInfo)
            return fail("No compatible NPCBot class template is available for that character.");

        AllocateNextBotId();

        uint32 const entry = next_bot_id;
        if (_botsData.contains(entry) || _botsExtras.contains(entry) || _botsAppearanceData.contains(entry) ||
            _botsExtraCreatureEquipmentTemplates.contains(entry) || _altBotSnapshots.contains(entry))
        {
            BOT_LOG_ERROR("npcbots", "Refused alt bot '{}' because generated entry {} already exists in runtime data",
                snapshot.name, entry);
            return fail("The generated alt bot entry collided with existing runtime data. Try adding the alt again.");
        }

        CreatureTemplate const* originalTemplate = ASSERT_NOTNULL(sObjectMgr->GetCreatureTemplate(originalEntry));
        CreatureTemplate& botTemplate = _botsExtraCreatureTemplates[entry];
        botTemplate = *originalTemplate;
        botTemplate.Entry = entry;
        botTemplate.Name = snapshot.name;
        botTemplate.SubName = "";
        botTemplate.KillCredit[0] = originalEntry;
        botTemplate.minlevel = snapshot.level;
        botTemplate.maxlevel = snapshot.level;
        botTemplate.faction = owner->GetFaction();

        uint32 displayId = 0;
        if (PlayerInfo const* playerInfo = sObjectMgr->GetPlayerInfo(snapshot.race, snapshot.botClass))
            displayId = snapshot.gender == GENDER_FEMALE ? playerInfo->displayId_f : playerInfo->displayId_m;
        if (displayId)
            botTemplate.Models = { CreatureModel(displayId, 1.0f, 1.0f) };

        botTemplate.InitializeQueryData();

        // Creature names are cached by entry by the 3.3.5 client. Proactively
        // replace any stale data left by entries reused by older server builds.
        owner->SendDirectMessage(&botTemplate.queryData);

        uint32 roles = snapshot.roles;
        if (!sConfigMgr->GetOption<bool>("NpcBot.AltBots.AutoGroup", true))
            roles &= ~BOT_ROLE_PARTY;

        uint32 const ownerGuid = owner->GetGUID().GetCounter();
        auto [botDataItr, botDataInserted] = _botsData.emplace(std::piecewise_construct, std::forward_as_tuple(entry),
            std::forward_as_tuple(ownerGuid, 0ull, roles, owner->GetFaction(), snapshot.spec));
        auto [extrasItr, extrasInserted] = _botsExtras.emplace(entry,
            NpcBotExtras{ .race = snapshot.race, .bclass = snapshot.botClass });
        auto [appearanceItr, appearanceInserted] = _botsAppearanceData.emplace(std::piecewise_construct,
            std::forward_as_tuple(entry),
            std::forward_as_tuple(snapshot.gender, snapshot.skin, snapshot.face, snapshot.hairStyle, snapshot.hairColor, snapshot.facialStyle));
        _botsExtraCreatureEquipmentTemplates[entry] = equipmentInfo;
        auto [characterEntryItr, characterEntryInserted] = _altBotEntriesByCharacter.emplace(snapshot.characterGuid, entry);
        auto [snapshotItr, snapshotInserted] = _altBotSnapshots.emplace(entry, std::move(snapshot));
        if (!botDataInserted || !extrasInserted || !appearanceInserted || !characterEntryInserted || !snapshotInserted)
        {
            if (snapshotInserted)
                _altBotSnapshots.erase(snapshotItr);
            if (characterEntryInserted)
                _altBotEntriesByCharacter.erase(characterEntryItr);
            if (appearanceInserted)
                _botsAppearanceData.erase(appearanceItr);
            if (extrasInserted)
                _botsExtras.erase(extrasItr);
            if (botDataInserted)
                _botsData.erase(botDataItr);
            _botsExtraCreatureEquipmentTemplates.erase(entry);
            _botsExtraCreatureTemplates.erase(entry);
            BOT_LOG_ERROR("npcbots", "Failed to register all runtime maps for generated alt bot entry {}", entry);
            return fail("The generated alt bot could not be registered safely. Try adding the alt again.");
        }

        Position spawnPosition(owner->GetPositionX(), owner->GetPositionY(), owner->GetPositionZ(), owner->GetOrientation());
        Map* stagingMap = sMapMgr->CreateBaseMap(owner->GetMapId());
        Creature* bot = new Creature();
        if (!bot->LoadBotCreatureFromDB(0, stagingMap, false, true, entry, &spawnPosition))
        {
            delete bot;
            CleanExtraBotData(entry, _botsExtras.at(entry).bclass, false);
            return fail("The generated alt bot creature could not be loaded.");
        }

        if (displayId)
        {
            bot->SetNativeDisplayId(displayId);
            bot->SetDisplayId(displayId);
        }
        bot->SetByteValue(UNIT_FIELD_BYTES_0, 2, _altBotSnapshots.at(entry).gender);

        if (!bot->AIM_Initialize() || !bot->GetBotAI())
        {
            delete bot;
            if (_altBotSnapshots.contains(entry))
                CleanExtraBotData(entry, _botsExtras.at(entry).bclass, false);
            return fail("The generated alt bot AI could not be initialized.");
        }

        BotAddResult const addResult = owner->GetBotMgr()->AddBot(bot);
        if (addResult != BOT_ADD_SUCCESS)
        {
            bot->GetBotAI()->canUpdate = false;
            _botsExtraCreaturesToDespawn.insert(entry);
            _altBotsAwaitingDelete.insert(entry);
            delete bot;
            return fail(Acore::StringFormat("The alt bot could not be added (result {}).", uint32(addResult)));
        }

        BOT_LOG_INFO("npcbots", "Created alt bot {} ({}) from character guid {} for {} ({})",
            bot->GetName(), entry, _altBotSnapshots.at(entry).characterGuid, owner->GetName(), ownerGuid);
        return bot;
    }

    uint32 GetNextBotId() const { return next_bot_id; }

    uint32 GetEnabledBotsCount() const { return enabledBotsCount; }

    uint32 GetSpareBotsCount(TeamId teamId = TEAM_NEUTRAL) const
    {
        uint32 count = 0;
        for (auto const& [bot_class, bots] : _spareBotIdsPerClassMap)
        {
            if (teamId == TEAM_NEUTRAL)
                count += bots.size();
            else
            {
                if (bot_class >= BOT_CLASS_EX_START)
                {
                    auto cit = wbot_faction_for_ex_class.find(bot_class);
                    if (cit != wbot_faction_for_ex_class.cend() && cit->second == FACTION_TEMPLATE_NEUTRAL_HOSTILE)
                        continue;
                }

                for (uint32 entry : bots)
                {
                    NpcBotExtras const* extras = ASSERT_NOTNULL(BotDataMgr::SelectNpcBotExtras(entry));
                    uint32 bot_faction = BotDataMgr::GetDefaultFactionForBotRaceClass(extras->bclass, extras->race);
                    TeamId bot_team = BotDataMgr::GetTeamIdForFaction(bot_faction);
                    if (teamId == bot_team)
                        ++count;
                }
            }
        }
        return count;
    }

    bool GenerateWanderingBotsToSpawn(uint32 count, int32 map_id, int32 team, bool immediate, PvPDifficultyEntry const* bracketEntry, NpcBotRegistry* registry, uint32& spawned, uint32 gearMinItemLevelOverride = 0, uint32 gearMaxItemLevelOverride = 0, uint8 levelOverride = 0)
    {
        using NodeVec = std::vector<WanderNode const*>;

        if (_spareBotIdsPerClassMap.empty())
            return false;

        std::array<NodeVec, 3> spawns_all{};
        for (NodeVec& vec : spawns_all)
            vec.reserve(WanderNode::GetWPMapsCount() * 20u);

        auto& [spawns_a, spawns_h, spawns_n] = spawns_all;
        WanderNode::DoForAllWPs([map_id = map_id, &spawns_a = spawns_a, &spawns_h = spawns_h, &spawns_n = spawns_n](WanderNode const* wp) {
            MapEntry const* mapEntry = sMapStore.LookupEntry(wp->GetMapId());
            if ((map_id == -1) ? mapEntry->IsWorldMap() : (int32(mapEntry->MapID) == map_id))
            {
                if (wp->HasFlag(BotWPFlags::BOTWP_FLAG_SPAWN))
                {
                    if (bot_ai::IsWanderNodeAvailableForBotFaction(wp, FACTION_TEMPLATE_ALLIANCE_DEFAULT, false, true))
                        spawns_a.emplace_back(wp);
                    else if (bot_ai::IsWanderNodeAvailableForBotFaction(wp, FACTION_TEMPLATE_HORDE_DEFAULT, false, true))
                        spawns_h.emplace_back(wp);
                    if (bot_ai::IsWanderNodeAvailableForBotFaction(wp, FACTION_TEMPLATE_NEUTRAL_HOSTILE, false, true))
                        spawns_n.emplace_back(wp);
                }
            }
        });

        bool found_maxlevel_node_a = false;
        bool found_maxlevel_node_h = false;
        bool found_maxlevel_node_n = false;
        const uint8 maxof_minclasslvl_nor = BotDataMgr::GetMinLevelForBotClass(BOT_CLASS_DEATH_KNIGHT); // 55
        const uint8 maxof_minclasslvl_ex = BotDataMgr::GetMinLevelForBotClass(BOT_CLASS_DREADLORD); // 60
        for (WanderNode const* wp : spawns_a)
        {
            if (wp->GetLevels().second >= maxof_minclasslvl_nor)
            {
                found_maxlevel_node_a = true;
                break;
            }
        }
        for (WanderNode const* wp : spawns_h)
        {
            if (wp->GetLevels().second >= maxof_minclasslvl_nor)
            {
                found_maxlevel_node_h = true;
                break;
            }
        }
        for (WanderNode const* wp : spawns_n)
        {
            if (wp->GetLevels().second >= maxof_minclasslvl_ex)
            {
                found_maxlevel_node_n = true;
                break;
            }
        }

        PctBrackets bracketPcts{};
        PctBrackets bots_per_bracket{};

        std::vector<std::pair<uint8, uint32>> teamSpareBotIdsPerClass;
        teamSpareBotIdsPerClass.reserve(count);

        if (team == -1)
        {
            if (!found_maxlevel_node_a || !found_maxlevel_node_h || !found_maxlevel_node_n)
                return false;

            //make a full copy
            for (auto const& [bot_class, spare_bots] : _spareBotIdsPerClassMap)
                for (uint32 spareBotId : spare_bots)
                    teamSpareBotIdsPerClass.emplace_back(bot_class, spareBotId);
            bracketPcts = BotCfg::GetBotWandererLevelBrackets();
        }
        else
        {
            ASSERT(bracketEntry);

            bracketPcts[bracketEntry->minLevel / 10] = 100u;
            switch (team)
            {
                case ALLIANCE:
                    if (!found_maxlevel_node_a)
                        return false;
                    break;
                case HORDE:
                    if (!found_maxlevel_node_h)
                        return false;
                    break;
                case TEAM_OTHER:
                default:
                    if (!found_maxlevel_node_n)
                        return false;
                    break;
            }

            for (auto const& [bot_class, spare_bots] : _spareBotIdsPerClassMap)
            {
                for (uint32 spareBotId : spare_bots)
                {
                    NpcBotExtras const* orig_extras = ASSERT_NOTNULL(BotDataMgr::SelectNpcBotExtras(spareBotId));
                    uint32 bot_faction = BotDataMgr::GetDefaultFactionForBotRaceClass(orig_extras->bclass, orig_extras->race);
                    uint32 botTeam = BotDataMgr::GetTeamForFaction(bot_faction);

                    if (int32(botTeam) != team)
                        continue;

                    if (BotDataMgr::GetMinLevelForBotClass(bot_class) > bracketEntry->maxLevel)
                        continue;

                    teamSpareBotIdsPerClass.emplace_back(bot_class, spareBotId);
                }
            }
        }

        if (teamSpareBotIdsPerClass.empty())
            return false;

        uint32 total_bots_in_brackets = 0;
        for (size_t k{}; k < BRACKETS_COUNT; ++k)
        {
            if (!bracketPcts[k])
                continue;
            bots_per_bracket[k] = CalculatePct(count, bracketPcts[k]);
            total_bots_in_brackets += bots_per_bracket[k];
        }
        for (std::make_signed_t<std::size_t> j = BRACKETS_COUNT - 1; j >= 0; --j)
        {
            if (bots_per_bracket[j])
            {
                bots_per_bracket[j] += count - total_bots_in_brackets;
                break;
            }
        }

        std::vector<uint8> brackets_shuffled;
        brackets_shuffled.reserve(count);
        for (uint8 bracket{}; bracket < BRACKETS_COUNT; ++bracket)
        {
            while (bots_per_bracket[bracket])
            {
                brackets_shuffled.push_back(bracket);
                --bots_per_bracket[bracket];
            }
        }

        Bcore::Containers::RandomShuffle(teamSpareBotIdsPerClass);
        Bcore::Containers::RandomShuffle(brackets_shuffled);

        for (std::size_t i{}; i < brackets_shuffled.size() && !teamSpareBotIdsPerClass.empty();) // i is a counter, NOT used as index or value
        {
            uint8 bracket = brackets_shuffled[i];

            int8 tries = 100;
            do {
                --tries;
                if (GenerateWanderingBotToSpawn(teamSpareBotIdsPerClass.back(), bracket, spawns_a, spawns_h, spawns_n, immediate, bracketEntry, registry, gearMinItemLevelOverride, gearMaxItemLevelOverride, levelOverride))
                {
                    ++i;
                    ++spawned;
                    teamSpareBotIdsPerClass.pop_back();
                    break;
                }
            } while (tries >= 0);

            if (tries < 0)
                return false;
        }

        return true;
    }

    bool GenerateDungeonBotsToSpawn(Player const* owner, uint32 bots_count, std::array<uint8, 3>&& desired_roles)
    {
        // PLAYER_ROLE_TANK = 0, PLAYER_ROLE_HEALER = 1, PLAYER_ROLE_DAMAGE = 2
        using enum lfg::LfgRoles;
        using tuple_type = std::tuple<uint32, uint8, uint32>;
        using roles_arr = std::decay_t<decltype(desired_roles)>;

        if (_spareBotIdsPerClassMap.empty())
            return false;

        auto roles_array_to_bot_role_mask = [](roles_arr const& roles) {
            return static_cast<uint32>(
                (!!roles[0] ? static_cast<uint32>(BOT_ROLE_TANK) : 0) |
                (!!roles[1] ? static_cast<uint32>(BOT_ROLE_HEAL) : 0) |
                (!!roles[2] ? static_cast<uint32>(BOT_ROLE_DPS) : 0));
        };

        std::vector<tuple_type> spareBots;
        spareBots.reserve(bots_count);

        for (auto const& [bot_class, spare_bots] : _spareBotIdsPerClassMap)
        {
            const uint32 bot_roles = BotDataMgr::GetViableRolesForClass(bot_class) & roles_array_to_bot_role_mask(desired_roles);
            if (!bot_roles)
                continue;

            for (const uint32 spareBotId : spare_bots)
            {
                if (BotCfg::FilterRaces())
                {
                    NpcBotExtras const* orig_extras = ASSERT_NOTNULL(BotDataMgr::SelectNpcBotExtras(spareBotId));
                    const uint32 bot_faction = BotDataMgr::GetDefaultFactionForBotRaceClass(orig_extras->bclass, orig_extras->race);
                    const uint32 botTeam = BotDataMgr::GetTeamIdForFaction(bot_faction);

                    if (botTeam != static_cast<uint32>(owner->GetTeamId()))
                        continue;
                }

                if (BotDataMgr::GetMinLevelForBotClass(bot_class) > owner->GetLevel())
                    continue;

                spareBots.emplace_back(spareBotId, bot_class, bot_roles);
            }
        }

        Bcore::Containers::RandomShuffle(spareBots);

        roles_arr remaining_roles = desired_roles; // copy

        for (auto const& ecr : spareBots)
        {
            const uint32 remaining_bot_roles_mask = roles_array_to_bot_role_mask(remaining_roles);
            if (!remaining_bot_roles_mask)
                break;

            if (uint32 broles_mask = std::get<2>(ecr) & remaining_bot_roles_mask)
            {
                const uint32 first_role = BotDataMgr::GetFirstRoleInMask(broles_mask);
                broles_mask = first_role | BOT_ROLE_PARTY | BOT_ROLE_DPS;
                //if (broles_mask & BOT_ROLE_TANK)
                //    broles_mask |= BOT_ROLE_DPS;
                if (first_role == BOT_ROLE_TANK)
                    broles_mask &= ~BOT_ROLE_RANGED;
                if ((!BotDataMgr::IsMeleeClass(std::get<1>(ecr)) || first_role == BOT_ROLE_HEAL) && first_role != BOT_ROLE_TANK)
                    broles_mask |= BOT_ROLE_RANGED;

                const uint8 bot_spec = BotDataMgr::SelectBotSpecForRoles(std::get<1>(ecr), first_role);

                if ((broles_mask & BOT_ROLE_RANGED) && BotDataMgr::IsMeleeSpec(bot_spec))
                    broles_mask &= ~BOT_ROLE_RANGED;

                GenerateDungeonBotToSpawn({ std::get<0>(ecr), std::get<1>(ecr), bot_spec, broles_mask }, owner);
                for (const uint32 brmask : { BOT_ROLE_DPS, BOT_ROLE_HEAL, BOT_ROLE_TANK })
                {
                    if (first_role & brmask)
                    {
                        const uint8 brindex = (brmask == BOT_ROLE_TANK) ? 0 : (brmask == BOT_ROLE_HEAL) ? 1 : 2;
                        ASSERT(remaining_roles[brindex] > 0);
                        remaining_roles[brindex]--;
                        break;
                    }
                }
            }
        }

        if (std::ranges::any_of(remaining_roles, [](uint8 val) { return !!val; }))
        {
            BOT_LOG_WARN("npcbot", "Failed to summon enough bots for player {} ({})! Remaining: {}, {}, {}", owner->GetName(), owner->GetGUID().GetCounter(),
                uint32(remaining_roles[0]), uint32(remaining_roles[1]), uint32(remaining_roles[2]));
            return false;
        }

        return true;
    }

    static void CleanExtraBotData(uint32 bot_despawn_id, uint8 bot_class, bool recycleOriginal)
    {
        auto templateItr = _botsExtraCreatureTemplates.find(bot_despawn_id);
        if (templateItr == _botsExtraCreatureTemplates.end())
            return;

        const uint32 original_id = templateItr->second.KillCredit[0];

        auto bditr = _botsData.find(bot_despawn_id);
        auto beitr = _botsExtras.find(bot_despawn_id);
        auto baditr = _botsAppearanceData.find(bot_despawn_id);
        auto bwcetitr = _botsExtraCreatureEquipmentTemplates.find(bot_despawn_id);
        auto bwctitr = _botsExtraCreatureTemplates.find(bot_despawn_id);

        if (bditr != _botsData.end())
            _botsData.erase(bditr);
        if (beitr != _botsExtras.end())
            _botsExtras.erase(beitr);
        if (baditr != _botsAppearanceData.end())
            _botsAppearanceData.erase(baditr);
        if (bwcetitr != _botsExtraCreatureEquipmentTemplates.end())
            _botsExtraCreatureEquipmentTemplates.erase(bwcetitr);
        if (bwctitr != _botsExtraCreatureTemplates.end())
            _botsExtraCreatureTemplates.erase(bwctitr);
        BotDataMgr::ClearRatedArenaOpponentLevelOverride(bot_despawn_id);
        BotDataMgr::ClearRatedArenaOpponentGearItemLevelOverride(bot_despawn_id);

        if (auto altItr = _altBotSnapshots.find(bot_despawn_id); altItr != _altBotSnapshots.end())
        {
            // This is the central point where the last in-memory copy can be
            // destroyed. Persist it first so a quick dismiss/resummon cannot
            // reload stale character progress.
            FlushAltBotReputation(altItr->second);
            FlushAltBotProgress(altItr->second);
            _altBotEntriesByCharacter.erase(altItr->second.characterGuid);
            _altBotSnapshots.erase(altItr);
            _altBotPaperdollPendingUpdates.erase(bot_despawn_id);
        }

        _altBotsAwaitingDelete.erase(bot_despawn_id);
        _botsExtraCreaturesToDespawn.erase(bot_despawn_id);

        if (recycleOriginal)
            _spareBotIdsPerClassMap[bot_class].insert(original_id);
    }

    static void CleanExtraBotData(Creature const* bot)
    {
        bool const isAltBot = _altBotSnapshots.contains(bot->GetEntry());
        CleanExtraBotData(bot->GetEntry(), bot->GetBotClass(), !isAltBot);
    }

    static WanderingBotsGenerator* instance()
    {
        static WanderingBotsGenerator _instance;
        return &_instance;
    }
};
#define sBotGen WanderingBotsGenerator::instance()

Creature* BotDataMgr::CreateAltBot(Player* owner, NpcBotAltSnapshot&& snapshot, std::string* error)
{
    auto fail = [error](std::string_view message) -> Creature*
    {
        if (error)
            *error = message;
        return nullptr;
    };

    if (!sConfigMgr->GetOption<bool>("NpcBot.AltBots.Enable", true))
        return fail("Alt bots are disabled in the server configuration.");
    if (!owner || !owner->GetSession())
        return fail("The controlling player is not available.");
    if (sLevelingChallengeMgr->HasAny(snapshot.characterGuid))
        return fail("That character has active leveling challenges and cannot be used as an alt bot.");
    if (!sLevelingChallengeMgr->CanRecruitNPCBots(owner))
        return fail("Your active leveling challenge prevents recruiting NPCBots and alt bots.");
    if (Map const* map = owner->FindMap(); map && map->Instanceable())
        return fail("Alt bots cannot be added while you are inside a dungeon, raid, battleground, or arena. Leave the instance, add the alt bot, then enter together.");
    if (snapshot.accountId != owner->GetSession()->GetAccountId())
        return fail("That character does not belong to this account.");
    if (snapshot.characterGuid == owner->GetGUID().GetCounter())
        return fail("The active character cannot be summoned as an alt bot.");
    // Auctionator suppresses mail sent to its service character.
    // Alt bots need normal mail delivery for rewards and displaced equipment.
    uint32 const auctionatorCharacterGuid = GetAuctionatorCharacterGuid();
    if (auctionatorCharacterGuid && snapshot.characterGuid == auctionatorCharacterGuid)
        return fail("That character is reserved as the Auctionator receiver and cannot be used as an alt bot.");
    if (ObjectAccessor::FindConnectedPlayer(ObjectGuid::Create<HighGuid::Player>(snapshot.characterGuid)))
        return fail("That character is already connected.");
    if (sConfigMgr->GetOption<bool>("NpcBot.AltBots.RejectAboveOwnerLevel", false) && snapshot.level > owner->GetLevel())
        return fail(Acore::StringFormat("{} is level {}, higher than your level {}. Higher-level alt bots are disabled.",
            snapshot.name, uint32(snapshot.level), uint32(owner->GetLevel())));
    if (!BotCfg::IsClassEnabled(snapshot.botClass))
        return fail("That NPCBot class is disabled.");

    uint32 const maxActive = sConfigMgr->GetOption<uint32>("NpcBot.AltBots.MaxActive", 4);
    if (maxActive && GetAltBotEntriesByOwner(owner->GetGUID().GetCounter()).size() >= maxActive)
        return fail(Acore::StringFormat("You already have the maximum of {} active alt bots.", maxActive));

    return sBotGen->GenerateAltBotToSpawn(owner, std::move(snapshot), error);
}

namespace
{
uint32 GetAltRaceMask(NpcBotAltSnapshot const& snapshot)
{
    return RaceMaskFromId(snapshot.race);
}

uint32 GetAltClassMask(NpcBotAltSnapshot const& snapshot)
{
    return snapshot.botClass && snapshot.botClass <= 32 ? uint32(1) << (snapshot.botClass - 1) : 0;
}

int32 GetAltBaseReputation(NpcBotAltSnapshot const& snapshot, FactionEntry const* factionEntry)
{
    if (!factionEntry)
        return 0;

    uint32 const raceMask = GetAltRaceMask(snapshot);
    uint32 const classMask = GetAltClassMask(snapshot);
    for (uint8 i = 0; i < 4; ++i)
    {
        if ((factionEntry->BaseRepRaceMask[i] & raceMask ||
                (factionEntry->BaseRepRaceMask[i] == 0 && factionEntry->BaseRepClassMask[i] != 0)) &&
            (factionEntry->BaseRepClassMask[i] & classMask || factionEntry->BaseRepClassMask[i] == 0))
            return factionEntry->BaseRepValue[i];
    }

    return 0;
}

uint8 GetAltDefaultReputationFlags(NpcBotAltSnapshot const& snapshot, FactionEntry const* factionEntry)
{
    if (!factionEntry)
        return 0;

    uint32 const raceMask = GetAltRaceMask(snapshot);
    uint32 const classMask = GetAltClassMask(snapshot);
    for (uint8 i = 0; i < 4; ++i)
    {
        if ((factionEntry->BaseRepRaceMask[i] & raceMask ||
                (factionEntry->BaseRepRaceMask[i] == 0 && factionEntry->BaseRepClassMask[i] != 0)) &&
            (factionEntry->BaseRepClassMask[i] & classMask || factionEntry->BaseRepClassMask[i] == 0))
            return uint8(factionEntry->ReputationFlags[i]);
    }

    return 0;
}

void SetAltReputationVisible(NpcBotAltReputationState& state)
{
    if ((state.flags & (FACTION_FLAG_INVISIBLE_FORCED | FACTION_FLAG_HIDDEN)) && !(state.flags & FACTION_FLAG_SPECIAL))
        return;

    state.flags |= FACTION_FLAG_VISIBLE;
}

void SetAltReputationAtWar(NpcBotAltReputationState& state, bool atWar)
{
    if (atWar && (state.flags & FACTION_FLAG_PEACE_FORCED))
        return;

    if (atWar)
        state.flags |= FACTION_FLAG_AT_WAR;
    else
        state.flags &= ~FACTION_FLAG_AT_WAR;
}

void SetAltReputationInactive(NpcBotAltReputationState& state)
{
    if ((state.flags & (FACTION_FLAG_INVISIBLE_FORCED | FACTION_FLAG_HIDDEN)) || !(state.flags & FACTION_FLAG_VISIBLE))
        return;

    state.flags |= FACTION_FLAG_INACTIVE;
}

void NormalizeLoadedAltReputationFlags(NpcBotAltSnapshot const& snapshot, FactionEntry const* factionEntry,
    NpcBotAltReputationState& state, uint16 dbFlags)
{
    if (dbFlags & FACTION_FLAG_VISIBLE)
        SetAltReputationVisible(state);
    if (dbFlags & FACTION_FLAG_INACTIVE)
        SetAltReputationInactive(state);

    int32 const totalStanding = GetAltBaseReputation(snapshot, factionEntry) + state.standing;
    ReputationRank const rank = ReputationMgr::ReputationToRank(totalStanding);
    if (dbFlags & FACTION_FLAG_AT_WAR)
    {
        if (!(dbFlags & FACTION_FLAG_HIDDEN) || rank < REP_NEUTRAL)
            SetAltReputationAtWar(state, true);
    }
    else if (state.flags & FACTION_FLAG_VISIBLE)
        SetAltReputationAtWar(state, false);

    if (rank <= REP_HOSTILE)
        SetAltReputationAtWar(state, true);
}

NpcBotAltReputationState& GetOrCreateAltReputationState(NpcBotAltSnapshot& snapshot, FactionEntry const* factionEntry)
{
    NpcBotAltReputationState& state = snapshot.reputations[uint32(factionEntry->reputationListID)];
    if (!state.factionId)
    {
        state.factionId = factionEntry->ID;
        state.flags = GetAltDefaultReputationFlags(snapshot, factionEntry);
    }
    return state;
}

bool IsFactionRestrictedForAlt(Player const* owner, NpcBotAltSnapshot const& snapshot, FactionEntry const* factionEntry)
{
    TeamId const ownerTeam = owner->GetTeamId(true);
    TeamId const altTeam = Player::TeamIdForRace(snapshot.race);
    if (ownerTeam == altTeam)
        return false;

    // Cache the first faction-template's Alliance/Horde hostility bits. The
    // same first-match rule is used by Player::RewardReputation for quests.
    static std::unordered_map<uint32, uint8> factionHostilityCache;
    auto cacheItr = factionHostilityCache.find(factionEntry->ID);
    if (cacheItr == factionHostilityCache.end())
    {
        uint8 hostility = 0xFF; // no faction-template row
        for (uint32 i = 0; i < sFactionTemplateStore.GetNumRows(); ++i)
        {
            FactionTemplateEntry const* factionTemplate = sFactionTemplateStore.LookupEntry(i);
            if (!factionTemplate || factionTemplate->faction != factionEntry->ID)
                continue;

            hostility = uint8(factionTemplate->IsHostileToAlliancePlayers()) |
                (uint8(factionTemplate->IsHostileToHordePlayers()) << 1);
            break;
        }
        cacheItr = factionHostilityCache.emplace(factionEntry->ID, hostility).first;
    }

    bool const hasOpposingBase = GetAltBaseReputation(snapshot, factionEntry) == ReputationMgr::Reputation_Bottom &&
        owner->GetReputationMgr().GetBaseReputation(factionEntry) != ReputationMgr::Reputation_Bottom;
    if (cacheItr->second != 0xFF)
    {
        bool const hostileToOwner = cacheItr->second & (ownerTeam == TEAM_ALLIANCE ? 0x01 : 0x02);
        bool const hostileToAlt = cacheItr->second & (altTeam == TEAM_ALLIANCE ? 0x01 : 0x02);
        // A faction hostile to both teams (Bloodsail, for example) is a real
        // shared reputation. Only reject the opposite-team-only faction.
        return (hostileToAlt && !hostileToOwner) || hasOpposingBase;
    }

    // For entries without a faction template, compare race-specific bases.
    // This rejects a stock -42000 opposing-team base without rejecting a
    // faction which is intentionally hated by both characters.
    return hasOpposingBase;
}

FactionEntry const* ResolveAltReputationFaction(Player const* owner, NpcBotAltSnapshot const& snapshot,
    FactionEntry const* sourceFaction)
{
    if (!owner || !sourceFaction || sourceFaction->reputationListID < 0)
        return nullptr;

    TeamId const ownerTeam = owner->GetTeamId(true);
    TeamId const altTeam = Player::TeamIdForRace(snapshot.race);
    if (ownerTeam != altTeam)
    {
        uint32 counterpartId = 0;
        if (altTeam == TEAM_HORDE)
        {
            auto const counterpartItr = sObjectMgr->FactionChangeReputation.find(sourceFaction->ID);
            if (counterpartItr != sObjectMgr->FactionChangeReputation.end())
                counterpartId = counterpartItr->second;
        }
        else if (altTeam == TEAM_ALLIANCE)
        {
            for (auto const& [allianceFactionId, hordeFactionId] : sObjectMgr->FactionChangeReputation)
            {
                if (hordeFactionId == sourceFaction->ID)
                {
                    counterpartId = allianceFactionId;
                    break;
                }
            }
        }

        if (counterpartId)
        {
            FactionEntry const* counterpart = sFactionStore.LookupEntry(counterpartId);
            if (counterpart && counterpart->reputationListID >= 0 &&
                !IsFactionRestrictedForAlt(owner, snapshot, counterpart))
                return counterpart;
        }
    }

    return IsFactionRestrictedForAlt(owner, snapshot, sourceFaction) ? nullptr : sourceFaction;
}

bool HasAltReputationCap(int8 repMaxCap)
{
    return repMaxCap >= int8(MIN_REPUTATION_RANK) && repMaxCap < int8(MAX_REPUTATION_RANK);
}

void SendAltBotRewardMessage(Player* owner, std::string_view message)
{
    if (!owner || !owner->GetSession() || message.empty())
        return;

    ChatHandler(owner->GetSession()).PSendSysMessage("|cffb996ff[AltBot] {}|r", message);
}

int32 ApplyAltBotReputation(NpcBotAltSnapshot& snapshot, FactionEntry const* factionEntry, int32 amount, int8 repMaxCap)
{
    if (!factionEntry || factionEntry->reputationListID < 0 || amount <= 0)
        return 0;

    NpcBotAltReputationState& state = GetOrCreateAltReputationState(snapshot, factionEntry);
    int32 const baseReputation = GetAltBaseReputation(snapshot, factionEntry);
    int32 const oldStanding = state.standing;
    uint8 const oldFlags = state.flags;
    int32 const oldTotal = baseReputation + state.standing;
    ReputationRank const oldRank = ReputationMgr::ReputationToRank(oldTotal);

    if (HasAltReputationCap(repMaxCap) && oldRank > ReputationRank(repMaxCap))
        return 0;

    int64 newTotal = int64(oldTotal) + amount;
    newTotal = std::clamp<int64>(newTotal, ReputationMgr::Reputation_Bottom, ReputationMgr::Reputation_Cap);
    ReputationRank newRank = ReputationMgr::ReputationToRank(int32(newTotal));
    if (HasAltReputationCap(repMaxCap) && newRank > ReputationRank(repMaxCap))
    {
        newTotal = ReputationMgr::ReputationRankToStanding(ReputationRank(repMaxCap));
        newRank = ReputationRank(repMaxCap);
    }

    state.standing = int32(newTotal) - baseReputation;
    SetAltReputationVisible(state);
    if (newRank <= REP_HOSTILE)
        SetAltReputationAtWar(state, true);
    if (oldRank <= REP_HOSTILE && newRank >= REP_UNFRIENDLY &&
        factionEntry->CanBeSetAtWar(sRaceMgr->GetPlayableRaceMask()))
        SetAltReputationAtWar(state, false);

    int32 const actualDelta = int32(newTotal) - oldTotal;
    if (state.standing == oldStanding && state.flags == oldFlags)
        return 0;

    state.dirty = true;
    snapshot.reputationDirty = true;
    return actualDelta;
}

void SendAltBotReputationGains(Player* owner, FactionEntry const* factionEntry,
    std::vector<std::pair<std::string, int32>> gains)
{
    if (!owner || !owner->GetSession() || !factionEntry || gains.empty())
        return;

    std::sort(gains.begin(), gains.end(), [](auto const& left, auto const& right)
    {
        return left.first < right.first;
    });

    LocaleConstant const locale = owner->GetSession()->GetSessionDbcLocale();
    std::string factionName = factionEntry->name[locale] ? factionEntry->name[locale] : "";
    if (factionName.empty() && factionEntry->name[LOCALE_enUS])
        factionName = factionEntry->name[LOCALE_enUS];
    if (factionName.empty())
        factionName = Acore::StringFormat("Faction {}", factionEntry->ID);

    if (gains.size() == 1)
    {
        SendAltBotRewardMessage(owner, Acore::StringFormat("{} gained {} reputation with {}.",
            gains.front().first, gains.front().second, factionName));
        return;
    }

    std::ostringstream message;
    message << factionName << " reputation: ";
    for (std::size_t i = 0; i < gains.size(); ++i)
    {
        if (i)
            message << ", ";
        message << gains[i].first << " +" << gains[i].second;
    }
    message << '.';
    SendAltBotRewardMessage(owner, message.str());
}

template <typename Callback>
void ForEachEligibleAltBot(Player* owner, Callback&& callback)
{
    if (!owner || !owner->GetSession() || !owner->GetBotMgr())
        return;

    uint32 const ownerGuid = owner->GetGUID().GetCounter();
    uint32 const accountId = owner->GetSession()->GetAccountId();
    for (auto const& [_, bot] : *owner->GetBotMgr()->GetBotMap())
    {
        if (!bot)
            continue;

        uint32 const entry = bot->GetEntry();
        auto snapshotItr = _altBotSnapshots.find(entry);
        auto dataItr = _botsData.find(entry);
        if (snapshotItr == _altBotSnapshots.end() || dataItr == _botsData.end() || dataItr->second.owner != ownerGuid ||
            snapshotItr->second.accountId != accountId ||
            _botsExtraCreaturesToDespawn.contains(entry) || _altBotsAwaitingDelete.contains(entry))
            continue;

        callback(bot, snapshotItr->second);
    }
}

template <typename Callback>
void ForEachEligibleAltReputation(Player* owner, FactionEntry const* factionEntry, Callback&& callback)
{
    if (!factionEntry || factionEntry->reputationListID < 0)
        return;

    ForEachEligibleAltBot(owner, [owner, factionEntry, &callback](Creature* /*bot*/, NpcBotAltSnapshot& snapshot)
    {
        FactionEntry const* resolvedFaction = ResolveAltReputationFaction(owner, snapshot, factionEntry);
        if (!resolvedFaction)
            return;

        callback(snapshot, resolvedFaction);
    });
}

void FillAltBotProgressStatement(CharacterDatabasePreparedStatement* stmt, NpcBotAltSnapshot const& snapshot, uint16 atLoginFlags)
{
    stmt->SetData(0, snapshot.level);
    stmt->SetData(1, snapshot.xp);
    stmt->SetData(2, snapshot.level);
    stmt->SetData(3, atLoginFlags);
    stmt->SetData(4, snapshot.characterGuid);
    stmt->SetData(5, snapshot.accountId);
    stmt->SetData(6, snapshot.level);
    stmt->SetData(7, snapshot.level);
    stmt->SetData(8, snapshot.xp);
}

uint8 CalculateAltBotLevelCeiling(NpcBotAltSnapshot const& snapshot, uint8 ownerLevel)
{
    uint8 levelCeiling = std::min<uint8>(ownerLevel, sWorld->getIntConfig(CONFIG_MAX_PLAYER_LEVEL));
    if (sConfigMgr->GetOption<bool>("IndividualProgression.Enable", true))
    {
        if (snapshot.progressionState < 8)
            levelCeiling = std::min<uint8>(levelCeiling, 60);
        else if (snapshot.progressionState < 13)
            levelCeiling = std::min<uint8>(levelCeiling, 70);
    }

    return levelCeiling;
}

void FlushAltBotProgress(NpcBotAltSnapshot const& snapshot)
{
    CharacterDatabasePreparedStatement* stmt = CharacterDatabase.GetPreparedStatement(CHAR_UPD_ALTBOT_PROGRESS_FLUSH);
    FillAltBotProgressStatement(stmt, snapshot, snapshot.hasLeveled ? uint16(AT_LOGIN_CHECK_ACHIEVS) : uint16(0));
    CharacterDatabase.DirectExecute(stmt);
}

void FlushAltBotReputation(NpcBotAltSnapshot& snapshot)
{
    if (!snapshot.reputationDirty)
        return;

    CharacterDatabaseTransaction transaction = CharacterDatabase.BeginTransaction();
    bool hasChanges = false;
    for (auto& [_, state] : snapshot.reputations)
    {
        if (!state.dirty || !state.factionId)
            continue;

        CharacterDatabasePreparedStatement* stmt = CharacterDatabase.GetPreparedStatement(CHAR_DEL_CHAR_REPUTATION_BY_FACTION);
        stmt->SetData(0, snapshot.characterGuid);
        stmt->SetData(1, uint16(state.factionId));
        transaction->Append(stmt);

        stmt = CharacterDatabase.GetPreparedStatement(CHAR_INS_CHAR_REPUTATION_BY_FACTION);
        stmt->SetData(0, snapshot.characterGuid);
        stmt->SetData(1, uint16(state.factionId));
        stmt->SetData(2, state.standing);
        stmt->SetData(3, uint16(state.flags));
        transaction->Append(stmt);
        hasChanges = true;
    }

    if (!hasChanges)
    {
        snapshot.reputationDirty = false;
        return;
    }

    CharacterDatabasePreparedStatement* loginStmt = CharacterDatabase.GetPreparedStatement(CHAR_UPD_ADD_AT_LOGIN_FLAG);
    loginStmt->SetData(0, uint16(AT_LOGIN_CHECK_ACHIEVS));
    loginStmt->SetData(1, snapshot.characterGuid);
    transaction->Append(loginStmt);
    CharacterDatabase.DirectCommitTransaction(transaction);

    for (auto& [_, state] : snapshot.reputations)
        state.dirty = false;
    snapshot.reputationDirty = false;
}

// Lucky Coin is a normal custom item rather than a currency-token template,
// so it needs the explicit ID requested for mirrored AltBot rewards.
constexpr uint32 ALTBOT_LUCKY_COIN_ITEM_ID = 643641;
constexpr uint32 ALTBOT_LUCKY_COIN_MAX_COUNT = 20;
constexpr uint32 ALTBOT_ARENA_POINTS_ITEM_ID = 43307;
constexpr uint32 ALTBOT_HONOR_POINTS_ITEM_ID = 43308;

struct AltBotInventoryRow
{
    uint32 bag = 0;
    uint8 slot = 0;
    uint32 itemGuid = 0;
    uint32 itemId = 0;
    uint32 count = 0;
};

struct AltBotItemGrantResult
{
    std::string name;
    uint32 applied = 0;
    bool mailedOverflow = false;
    bool capped = false;
    std::string failure;
};

bool LoadAltBotCurrencyInventory(uint32 characterGuid, uint32 accountId, std::vector<AltBotInventoryRow>& rows)
{
    rows.clear();
    CharacterDatabasePreparedStatement* stmt = CharacterDatabase.GetPreparedStatement(CHAR_SEL_ALTBOT_CURRENCY_INVENTORY);
    stmt->SetData(0, characterGuid);
    stmt->SetData(1, accountId);
    PreparedQueryResult result = CharacterDatabase.Query(stmt);
    if (!result)
        return false;

    rows.reserve(result->GetRowCount());
    do
    {
        Field const* fields = result->Fetch();
        // LEFT JOIN deliberately returns one character row even when the alt
        // owns no items, allowing authoritative offline/account validation without a second query.
        if (fields[1].IsNull() || fields[4].IsNull() || fields[5].IsNull())
            continue;
        rows.push_back({
            fields[1].Get<uint32>(),
            fields[2].Get<uint8>(),
            fields[3].Get<uint32>(),
            fields[4].Get<uint32>(),
            fields[5].Get<uint32>()
        });
    } while (result->NextRow());
    return true;
}

bool LoadAltBotCurrencyMailCount(uint32 characterGuid, uint32 accountId, uint32 itemId, uint64& count)
{
    count = 0;
    CharacterDatabasePreparedStatement* stmt = CharacterDatabase.GetPreparedStatement(CHAR_SEL_ALTBOT_CURRENCY_MAIL_COUNT);
    stmt->SetData(0, itemId);
    stmt->SetData(1, characterGuid);
    stmt->SetData(2, accountId);
    PreparedQueryResult result = CharacterDatabase.Query(stmt);
    if (!result)
        return false;

    count = result->Fetch()[1].Get<uint64>();
    return true;
}

bool IsAltBotCarriedInventoryPosition(AltBotInventoryRow const& row, std::set<uint32> const& equippedBagGuids)
{
    if (row.bag == 0)
    {
        return (row.slot >= INVENTORY_SLOT_ITEM_START && row.slot < INVENTORY_SLOT_ITEM_END) ||
            (row.slot >= KEYRING_SLOT_START && row.slot < CURRENCYTOKEN_SLOT_END);
    }

    return equippedBagGuids.contains(row.bag);
}

uint32 CalculateAltBotItemGrantCount(ItemTemplate const* proto, std::vector<AltBotInventoryRow> const& rows,
    uint32 requestedCount, uint64 reservedMailCount = 0)
{
    if (!proto || !requestedCount)
        return 0;

    uint64 maximumCount = proto->ItemId == ALTBOT_LUCKY_COIN_ITEM_ID ?
        ALTBOT_LUCKY_COIN_MAX_COUNT : std::numeric_limits<uint32>::max();
    if (proto->ItemId != ALTBOT_LUCKY_COIN_ITEM_ID && proto->MaxCount > 0 && proto->MaxCount != std::numeric_limits<int32>::max())
        maximumCount = uint32(proto->MaxCount);

    uint64 existingCount = reservedMailCount;
    for (AltBotInventoryRow const& row : rows)
        if (row.itemId == proto->ItemId)
            existingCount += row.count;

    if (proto->ItemLimitCategory)
    {
        if (ItemLimitCategoryEntry const* limit = sItemLimitCategoryStore.LookupEntry(proto->ItemLimitCategory);
            limit && limit->mode == ITEM_LIMIT_CATEGORY_MODE_HAVE)
        {
            uint64 categoryCount = 0;
            for (AltBotInventoryRow const& row : rows)
                if (ItemTemplate const* existingProto = sObjectMgr->GetItemTemplate(row.itemId))
                    if (existingProto->ItemLimitCategory == proto->ItemLimitCategory)
                        categoryCount += row.count;

            if (categoryCount >= limit->maxCount)
                return 0;
            maximumCount = std::min<uint64>(maximumCount, existingCount + (uint64(limit->maxCount) - categoryCount));
        }
    }

    if (existingCount >= maximumCount)
        return 0;
    return uint32(std::min<uint64>(requestedCount, maximumCount - existingCount));
}

Item* CreateAltBotCurrencyItem(uint32 itemId, uint32 count, uint32 characterGuid)
{
    Item* item = Item::CreateItem(itemId, count, nullptr);
    if (!item)
        return nullptr;

    ObjectGuid const ownerGuid = ObjectGuid::Create<HighGuid::Player>(characterGuid);
    item->SetOwnerGUID(ownerGuid);
    item->SetGuidValue(ITEM_FIELD_CONTAINED, ownerGuid);

    ItemBondingType const bonding = ItemBondingType(item->GetTemplate()->Bonding);
    if (bonding == BIND_WHEN_PICKED_UP || bonding == BIND_QUEST_ITEM)
        item->SetBinding(true);
    return item;
}

void AppendAltBotCurrencyItemGrant(uint32 botEntry, uint32 ownerGuid, NpcBotAltSnapshot& snapshot,
    ItemTemplate const* proto, uint32 requestedCount,
    CharacterDatabaseTransaction const& transaction, std::vector<std::unique_ptr<Item>>& createdItems,
    std::vector<uint32>& mailCountIncrements, AltBotItemGrantResult& grant, bool& fatalFailure)
{
    grant.name = snapshot.name;

    // Currency grants mutate the real offline character. Verify the complete
    // entry -> snapshot -> account character chain first so a stale projection
    // can never test or modify the owner (or a different alt) by mistake.
    auto characterEntryItr = _altBotEntriesByCharacter.find(snapshot.characterGuid);
    bool const entryMatches = characterEntryItr != _altBotEntriesByCharacter.end() && characterEntryItr->second == botEntry;

    CharacterDatabasePreparedStatement* characterStmt = CharacterDatabase.GetPreparedStatement(CHAR_SEL_ALTBOT_CHARACTER_BY_NAME);
    characterStmt->SetData(0, snapshot.accountId);
    characterStmt->SetData(1, snapshot.name);
    PreparedQueryResult characterResult = CharacterDatabase.Query(characterStmt);
    Field const* characterFields = characterResult ? characterResult->Fetch() : nullptr;
    uint32 const authoritativeGuid = characterFields ? characterFields[0].Get<uint32>() : 0;
    uint8 const online = characterFields ? characterFields[13].Get<uint8>() : 1;

    if (!entryMatches || !snapshot.characterGuid || snapshot.characterGuid == ownerGuid ||
        authoritativeGuid != snapshot.characterGuid)
    {
        BOT_LOG_ERROR("npcbots", "Rejected stale alt currency identity: owner {}, bot entry {}, snapshot '{}' guid {}, authoritative guid {}, entry mapping {}",
            ownerGuid, botEntry, snapshot.name, snapshot.characterGuid, authoritativeGuid,
            characterEntryItr != _altBotEntriesByCharacter.end() ? characterEntryItr->second : 0);
        grant.failure = Acore::StringFormat(
            "{} could not receive {} because the alt identity is stale. Refresh that alt bot before trying again.",
            snapshot.name, proto->Name1);
        return;
    }

    if (online)
    {
        grant.failure = Acore::StringFormat("{} could not receive {} because the real character is online.",
            snapshot.name, proto->Name1);
        return;
    }

    std::vector<AltBotInventoryRow> rows;
    if (!LoadAltBotCurrencyInventory(snapshot.characterGuid, snapshot.accountId, rows))
    {
        grant.failure = Acore::StringFormat("{} could not receive currency because the real character is online or no longer available.",
            snapshot.name);
        return;
    }

    uint64 reservedMailCount = 0;
    if (proto->ItemId == ALTBOT_LUCKY_COIN_ITEM_ID &&
        !LoadAltBotCurrencyMailCount(snapshot.characterGuid, snapshot.accountId, proto->ItemId, reservedMailCount))
    {
        grant.failure = Acore::StringFormat("{} could not receive {} because its mailbox ownership could not be verified.",
            snapshot.name, proto->Name1);
        return;
    }

    uint64 inventoryItemCount = 0;
    for (AltBotInventoryRow const& row : rows)
        if (row.itemId == proto->ItemId)
            inventoryItemCount += row.count;

    uint32 const grantCount = CalculateAltBotItemGrantCount(proto, rows, requestedCount, reservedMailCount);
    if (!grantCount)
    {
        if (proto->ItemId == ALTBOT_LUCKY_COIN_ITEM_ID)
        {
            BOT_LOG_WARN("npcbots", "AltBot Lucky Coin cap reached: owner {}, bot entry {}, alt '{}' guid {}, inventory/bank {}, active mail {}, requested {}",
                ownerGuid, botEntry, snapshot.name, snapshot.characterGuid, inventoryItemCount, reservedMailCount, requestedCount);
            grant.failure = Acore::StringFormat(
                "{} could not receive {}: that alt has {}/{} ({} in inventory/bank and {} in active mail).",
                snapshot.name, proto->Name1, inventoryItemCount + reservedMailCount,
                ALTBOT_LUCKY_COIN_MAX_COUNT, inventoryItemCount, reservedMailCount);
        }
        else
        {
            grant.failure = Acore::StringFormat("{} could not receive {}: that character is already at the carry limit.",
                snapshot.name, proto->Name1);
        }
        return;
    }
    grant.capped = grantCount < requestedCount;

    std::set<uint32> equippedBagGuids;
    std::vector<std::pair<uint32, ItemTemplate const*>> equippedBags;
    for (AltBotInventoryRow const& row : rows)
    {
        if (row.bag != 0 || row.slot < INVENTORY_SLOT_BAG_START || row.slot >= INVENTORY_SLOT_BAG_END)
            continue;
        if (ItemTemplate const* bagProto = sObjectMgr->GetItemTemplate(row.itemId))
        {
            equippedBagGuids.insert(row.itemGuid);
            equippedBags.emplace_back(row.itemGuid, bagProto);
        }
    }

    struct StackUpdate { uint32 itemGuid; uint32 count; };
    struct NewStack { uint32 bag; uint8 slot; uint32 count; };
    std::vector<StackUpdate> stackUpdates;
    std::vector<NewStack> newStacks;
    uint32 remaining = grantCount;
    uint32 const maxStackSize = proto->GetMaxStackSize();

    if (maxStackSize > 1)
    {
        for (AltBotInventoryRow const& row : rows)
        {
            if (!remaining || row.itemId != proto->ItemId || row.count >= maxStackSize ||
                !IsAltBotCarriedInventoryPosition(row, equippedBagGuids))
                continue;

            uint32 const added = std::min(remaining, maxStackSize - row.count);
            stackUpdates.push_back({ row.itemGuid, row.count + added });
            remaining -= added;
        }
    }

    std::set<std::pair<uint32, uint8>> occupied;
    for (AltBotInventoryRow const& row : rows)
        occupied.emplace(row.bag, row.slot);

    auto allocateRootSlots = [&](uint8 first, uint8 last)
    {
        for (uint16 slot = first; remaining && slot < last; ++slot)
        {
            if (occupied.contains({ 0, uint8(slot) }))
                continue;
            uint32 const stackCount = std::min(remaining, maxStackSize);
            newStacks.push_back({ 0, uint8(slot), stackCount });
            occupied.emplace(0, uint8(slot));
            remaining -= stackCount;
        }
    };

    if (proto->IsCurrencyToken())
        allocateRootSlots(CURRENCYTOKEN_SLOT_START, CURRENCYTOKEN_SLOT_END);
    allocateRootSlots(INVENTORY_SLOT_ITEM_START, INVENTORY_SLOT_ITEM_END);

    for (auto const& [bagGuid, bagProto] : equippedBags)
    {
        if (!remaining || !ItemCanGoIntoBag(proto, bagProto))
            continue;

        for (uint16 slot = 0; remaining && slot < bagProto->ContainerSlots; ++slot)
        {
            if (occupied.contains({ bagGuid, uint8(slot) }))
                continue;
            uint32 const stackCount = std::min(remaining, maxStackSize);
            newStacks.push_back({ bagGuid, uint8(slot), stackCount });
            occupied.emplace(bagGuid, uint8(slot));
            remaining -= stackCount;
        }
    }

    std::vector<uint32> mailStacks;
    while (remaining)
    {
        uint32 const stackCount = std::min(remaining, maxStackSize);
        mailStacks.push_back(stackCount);
        remaining -= stackCount;
    }

    uint32 const requiredMails = uint32((mailStacks.size() + MAX_MAIL_ITEMS - 1) / MAX_MAIL_ITEMS);
    if (requiredMails)
    {
        uint32 currentMailCount = 0;
        if (CharacterCacheEntry const* character = sCharacterCache->GetCharacterCacheByGuid(
            ObjectGuid::Create<HighGuid::Player>(snapshot.characterGuid)))
            currentMailCount = character->MailCount;

        if (currentMailCount + requiredMails > 100)
        {
            grant.failure = Acore::StringFormat("{} could not receive {} {}: inventory and mailbox are full.",
                snapshot.name, grantCount, proto->Name1);
            return;
        }
    }

    for (StackUpdate const& update : stackUpdates)
    {
        CharacterDatabasePreparedStatement* stmt = CharacterDatabase.GetPreparedStatement(CHAR_UPD_ALTBOT_ITEM_COUNT);
        stmt->SetData(0, update.count);
        stmt->SetData(1, update.itemGuid);
        stmt->SetData(2, snapshot.characterGuid);
        stmt->SetData(3, proto->ItemId);
        stmt->SetData(4, snapshot.accountId);
        transaction->Append(stmt);
    }

    for (NewStack const& stack : newStacks)
    {
        std::unique_ptr<Item> item(CreateAltBotCurrencyItem(proto->ItemId, stack.count, snapshot.characterGuid));
        if (!item)
        {
            fatalFailure = true;
            grant.failure = Acore::StringFormat("{} could not receive {} because its item instance could not be created.",
                snapshot.name, proto->Name1);
            return;
        }
        item->SaveToDB(transaction);

        CharacterDatabasePreparedStatement* stmt = CharacterDatabase.GetPreparedStatement(CHAR_INS_ALTBOT_INVENTORY_ITEM);
        stmt->SetData(0, snapshot.characterGuid);
        stmt->SetData(1, stack.bag);
        stmt->SetData(2, stack.slot);
        stmt->SetData(3, item->GetGUID().GetCounter());
        transaction->Append(stmt);
        createdItems.push_back(std::move(item));
    }

    for (std::size_t offset = 0; offset < mailStacks.size(); offset += MAX_MAIL_ITEMS)
    {
        MailDraft overflowMail("Alt Bot Currency Overflow",
            "Currency mirrored while this character was active as an alt bot is enclosed because its carried inventory was full.");
        std::vector<std::unique_ptr<Item>> overflowItems;
        std::size_t const end = std::min(mailStacks.size(), offset + MAX_MAIL_ITEMS);
        for (std::size_t index = offset; index < end; ++index)
        {
            std::unique_ptr<Item> item(CreateAltBotCurrencyItem(proto->ItemId, mailStacks[index], snapshot.characterGuid));
            if (!item)
            {
                fatalFailure = true;
                grant.failure = Acore::StringFormat("{} could not receive {} because its overflow item could not be created.",
                    snapshot.name, proto->Name1);
                return;
            }
            item->SaveToDB(transaction);
            overflowMail.AddItem(item.get());
            overflowItems.push_back(std::move(item));
        }

        // The low-GUID offline MailReceiver makes SendMailTo delete its
        // included Item objects after copying their DB statements. Relinquish
        // ownership so unique_ptr cannot delete those pointers a second time.
        for (std::unique_ptr<Item>& item : overflowItems)
            item.release();
        overflowMail.SendMailTo(transaction, MailReceiver(snapshot.characterGuid),
            MailSender(MAIL_CREATURE, 34337 /* The Postmaster */, MAIL_STATIONERY_GM), MAIL_CHECK_MASK_COPIED);
        mailCountIncrements.push_back(snapshot.characterGuid);
    }

    grant.applied = grantCount;
    grant.mailedOverflow = !mailStacks.empty();
}

void SendAltBotItemGrantMessage(Player* owner, ItemTemplate const* proto, AltBotItemGrantResult const& grant)
{
    if (!grant.failure.empty())
    {
        SendAltBotRewardMessage(owner, grant.failure);
        return;
    }
    if (!grant.applied)
        return;

    std::string suffix;
    if (grant.capped)
        suffix += " (carry cap reached)";
    if (grant.mailedOverflow)
        suffix += " (overflow mailed)";
    SendAltBotRewardMessage(owner, Acore::StringFormat("{} gained {} {}{}.",
        grant.name, grant.applied, proto->Name1, suffix));
}

}

void BotDataMgr::LoadAltBotReputationSnapshot(NpcBotAltSnapshot& snapshot)
{
    snapshot.reputations.clear();
    snapshot.reputationDirty = false;

    // ReputationMgr initializes every client reputation-list slot first; DBC
    // entries sharing a list ID deliberately overwrite earlier entries.
    for (uint32 i = 1; i < sFactionStore.GetNumRows(); ++i)
    {
        FactionEntry const* factionEntry = sFactionStore.LookupEntry(i);
        if (!factionEntry || factionEntry->reputationListID < 0)
            continue;

        NpcBotAltReputationState state;
        state.factionId = factionEntry->ID;
        state.flags = GetAltDefaultReputationFlags(snapshot, factionEntry);
        snapshot.reputations[uint32(factionEntry->reputationListID)] = state;
    }

    CharacterDatabasePreparedStatement* stmt = CharacterDatabase.GetPreparedStatement(CHAR_SEL_CHARACTER_REPUTATION);
    stmt->SetData(0, snapshot.characterGuid);
    if (PreparedQueryResult result = CharacterDatabase.Query(stmt))
    {
        do
        {
            Field* fields = result->Fetch();
            FactionEntry const* factionEntry = sFactionStore.LookupEntry(fields[0].Get<uint16>());
            if (!factionEntry || factionEntry->reputationListID < 0)
                continue;

            auto stateItr = snapshot.reputations.find(uint32(factionEntry->reputationListID));
            if (stateItr == snapshot.reputations.end())
                continue;

            NpcBotAltReputationState& state = stateItr->second;
            state.standing = fields[1].Get<int32>();
            NormalizeLoadedAltReputationFlags(snapshot, factionEntry, state, fields[2].Get<uint16>());
            state.roundedUp = false;
            state.dirty = false;
        } while (result->NextRow());
    }
}

void BotDataMgr::RewardAltBotReputation(Player* owner, FactionEntry const* factionEntry, int32 amount, int8 repMaxCap)
{
    if (amount <= 0)
        return;

    std::map<uint32, std::vector<std::pair<std::string, int32>>> gainsByFaction;
    ForEachEligibleAltReputation(owner, factionEntry, [amount, repMaxCap, &gainsByFaction](NpcBotAltSnapshot& snapshot,
        FactionEntry const* resolvedFaction)
    {
        int32 const actualDelta = ApplyAltBotReputation(snapshot, resolvedFaction, amount, repMaxCap);
        if (actualDelta > 0)
            gainsByFaction[resolvedFaction->ID].emplace_back(snapshot.name, actualDelta);
    });
    for (auto& [resolvedFactionId, gains] : gainsByFaction)
        SendAltBotReputationGains(owner, sFactionStore.LookupEntry(resolvedFactionId), std::move(gains));
}

void BotDataMgr::RewardAltBotReputationAtOwnerCap(Player* owner, FactionEntry const* factionEntry, float amount, int8 repMaxCap)
{
    if (amount <= 0.0f)
        return;

    std::map<uint32, std::vector<std::pair<std::string, int32>>> gainsByFaction;
    ForEachEligibleAltReputation(owner, factionEntry, [amount, repMaxCap, &gainsByFaction](NpcBotAltSnapshot& snapshot,
        FactionEntry const* resolvedFaction)
    {
        NpcBotAltReputationState& state = GetOrCreateAltReputationState(snapshot, resolvedFaction);
        int32 const baseReputation = GetAltBaseReputation(snapshot, resolvedFaction);
        ReputationRank const oldRank = ReputationMgr::ReputationToRank(baseReputation + state.standing);
        if (HasAltReputationCap(repMaxCap) && oldRank > ReputationRank(repMaxCap))
            return;

        float scaledAmount = amount * sWorld->getRate(RATE_REPUTATION_GAIN);
        float integralAmount = 0.0f;
        int32 resolvedAmount = 0;
        if (std::fabs(modff(scaledAmount, &integralAmount)) < 1.0f)
        {
            resolvedAmount = state.roundedUp ? int32(std::ceil(scaledAmount)) : int32(scaledAmount);
            state.roundedUp = !state.roundedUp;
        }

        int32 const actualDelta = ApplyAltBotReputation(snapshot, resolvedFaction, resolvedAmount, repMaxCap);
        if (actualDelta > 0)
            gainsByFaction[resolvedFaction->ID].emplace_back(snapshot.name, actualDelta);
    });
    for (auto& [resolvedFactionId, gains] : gainsByFaction)
        SendAltBotReputationGains(owner, sFactionStore.LookupEntry(resolvedFactionId), std::move(gains));
}

void BotDataMgr::RewardAltBotCurrencyItem(Player* owner, uint32 itemId, uint32 count)
{
    if (!owner || !count || itemId == ALTBOT_ARENA_POINTS_ITEM_ID || itemId == ALTBOT_HONOR_POINTS_ITEM_ID)
        return;

    ItemTemplate const* proto = sObjectMgr->GetItemTemplate(itemId);
    if (!proto || (itemId != ALTBOT_LUCKY_COIN_ITEM_ID && !proto->IsCurrencyToken()))
        return;

    CharacterDatabaseTransaction transaction = CharacterDatabase.BeginTransaction();
    std::vector<std::unique_ptr<Item>> createdItems;
    std::vector<uint32> mailCountIncrements;
    std::vector<AltBotItemGrantResult> grants;
    bool fatalFailure = false;

    uint32 const ownerGuid = owner->GetGUID().GetCounter();
    ForEachEligibleAltBot(owner, [ownerGuid, proto, count, &transaction, &createdItems, &mailCountIncrements, &grants,
        &fatalFailure](Creature* bot, NpcBotAltSnapshot& snapshot)
    {
        if (fatalFailure)
            return;
        grants.emplace_back();
        AppendAltBotCurrencyItemGrant(bot->GetEntry(), ownerGuid, snapshot, proto, count,
            transaction, createdItems, mailCountIncrements,
            grants.back(), fatalFailure);
    });

    auto rollbackMailCounts = [&mailCountIncrements]()
    {
        for (uint32 characterGuid : mailCountIncrements)
            sMailMgr->OnMailDeleted(characterGuid);
    };

    if (fatalFailure)
    {
        rollbackMailCounts();
        SendAltBotRewardMessage(owner, "The item-currency reward could not be prepared; no alt currency was changed.");
        return;
    }

    bool const hasChanges = std::ranges::any_of(grants, [](AltBotItemGrantResult const& grant)
    {
        return grant.applied != 0;
    });
    if (hasChanges)
    {
        TransactionCallback commit = CharacterDatabase.AsyncCommitTransaction(transaction);
        if (!commit.m_future.get())
        {
            rollbackMailCounts();
            SendAltBotRewardMessage(owner, "The item-currency reward could not be saved; no alt currency was changed.");
            return;
        }
    }

    for (AltBotItemGrantResult const& grant : grants)
        SendAltBotItemGrantMessage(owner, proto, grant);
}

void BotDataMgr::DespawnAltBot(uint32 entry)
{
    auto snapshotItr = _altBotSnapshots.find(entry);
    if (snapshotItr == _altBotSnapshots.end())
        return;

    Creature const* bot = FindBot(entry);
    if (bot)
    {
        NpcBotData const* data = SelectNpcBotData(entry);
        Player* owner = data && data->owner ? ObjectAccessor::FindConnectedPlayer(ObjectGuid::Create<HighGuid::Player>(data->owner)) : nullptr;
        if (owner && owner->GetBotMgr() && owner->GetBotMgr()->GetBot(bot->GetGUID()))
        {
            owner->GetBotMgr()->RemoveBot(bot->GetGUID(), BOT_REMOVE_DISMISS);
            return;
        }
    }

    if (_botsExtraCreaturesToDespawn.contains(entry) || _altBotsAwaitingDelete.contains(entry))
        return;

    if (!bot)
    {
        uint8 botClass = _botsExtras.contains(entry) ? _botsExtras.at(entry).bclass : uint8(BOT_CLASS_NONE);
        sBotGen->CleanExtraBotData(entry, botClass, false);
        return;
    }

    if (bot_ai* ai = bot->GetBotAI())
    {
        ai->AbortTeleport();
        ai->SetIsDuringTeleport(false);
        ai->canUpdate = false;
    }
    _botsExtraCreaturesToDespawn.insert(entry);
}

bool BotDataMgr::IsAltBotEntry(uint32 entry)
{
    return _altBotSnapshots.contains(entry);
}

bool BotDataMgr::IsAltBotPendingDespawn(uint32 entry)
{
    return _botsExtraCreaturesToDespawn.contains(entry) || _altBotsAwaitingDelete.contains(entry);
}

uint32 BotDataMgr::GetAltBotCharacterGuid(uint32 entry)
{
    auto itr = _altBotSnapshots.find(entry);
    return itr != _altBotSnapshots.end() ? itr->second.characterGuid : 0;
}

uint8 BotDataMgr::GetAltBotLevel(uint32 entry)
{
    auto itr = _altBotSnapshots.find(entry);
    return itr != _altBotSnapshots.end() ? std::max<uint8>(itr->second.level, 1) : 1;
}

bool BotDataMgr::GetAltBotProgress(uint32 entry, Player const* owner, NpcBotAltProgress& progress)
{
    auto snapshotItr = _altBotSnapshots.find(entry);
    NpcBotData const* botData = SelectNpcBotData(entry);
    if (snapshotItr == _altBotSnapshots.end() || !owner || !owner->GetSession() || !botData ||
        botData->owner != owner->GetGUID().GetCounter() ||
        snapshotItr->second.accountId != owner->GetSession()->GetAccountId())
        return false;

    NpcBotAltSnapshot const& snapshot = snapshotItr->second;
    progress.level = std::max<uint8>(snapshot.level, 1);
    progress.levelCap = CalculateAltBotLevelCeiling(snapshot, owner->GetLevel());
    progress.xp = snapshot.xp;
    progress.nextLevelXP = progress.level < sWorld->getIntConfig(CONFIG_MAX_PLAYER_LEVEL) ?
        sObjectMgr->GetXPForLevel(progress.level) : 0;
    progress.canGainXP = progress.nextLevelXP && progress.level < progress.levelCap &&
        !(snapshot.playerFlags & PLAYER_FLAGS_NO_XP_GAIN);
    return true;
}

uint32 BotDataMgr::FindAltBotEntryByCharacterGuid(uint32 characterGuid, bool includePending)
{
    auto itr = _altBotEntriesByCharacter.find(characterGuid);
    if (itr == _altBotEntriesByCharacter.end())
        return 0;
    return includePending || !IsAltBotPendingDespawn(itr->second) ? itr->second : 0;
}

std::vector<uint32> BotDataMgr::GetAltBotEntriesByOwner(uint32 ownerGuid)
{
    std::vector<uint32> entries;
    entries.reserve(_altBotSnapshots.size());
    for (auto const& [entry, _] : _altBotSnapshots)
    {
        auto dataItr = _botsData.find(entry);
        if (dataItr != _botsData.end() && dataItr->second.owner == ownerGuid)
            entries.push_back(entry);
    }
    return entries;
}

NpcBotAltItemSnapshot const* BotDataMgr::GetAltBotEquipmentAppearance(uint32 entry, uint8 slot)
{
    auto const itr = _altBotSnapshots.find(entry);
    if (itr == _altBotSnapshots.end() || slot > BOT_INVENTORY_SIZE)
        return nullptr;
    return slot == BOT_INVENTORY_SIZE ? &itr->second.tabard : &itr->second.equipment[slot];
}

Item* BotDataMgr::CreateAltBotItem(uint32 entry, uint8 slot)
{
    auto itr = _altBotSnapshots.find(entry);
    if (itr == _altBotSnapshots.end() || slot >= BOT_INVENTORY_SIZE)
        return nullptr;

    NpcBotAltItemSnapshot const& snapshot = itr->second.equipment[slot];
    if (!snapshot.itemEntry || !sObjectMgr->GetItemTemplate(snapshot.itemEntry))
        return nullptr;

    Item* item = Item::CreateItem(snapshot.itemEntry, 1, nullptr, true, uint32(snapshot.randomPropertyId));
    if (!item)
        return nullptr;

    item->SetUInt32Value(ITEM_FIELD_DURATION, snapshot.duration);
    item->SetUInt32Value(ITEM_FIELD_FLAGS, snapshot.flags);
    item->SetUInt32Value(ITEM_FIELD_DURABILITY, snapshot.durability);
    item->SetCount(snapshot.count);

    std::vector<std::string_view> const chargeTokens = Bcore::Tokenize(snapshot.charges, ' ', false);
    for (uint8 i = 0; i < std::min<std::size_t>(chargeTokens.size(), MAX_ITEM_PROTO_SPELLS); ++i)
        if (Optional<int32> value = Bcore::StringTo<int32>(chargeTokens[i]))
            item->SetSpellCharges(i, *value);

    std::vector<std::string_view> const enchantTokens = Bcore::Tokenize(snapshot.enchantments, ' ', false);
    constexpr uint32 enchantmentValues = MAX_ENCHANTMENT_SLOT * MAX_ENCHANTMENT_OFFSET;
    for (uint32 i = 0; i < std::min<std::size_t>(enchantTokens.size(), enchantmentValues); ++i)
        if (Optional<uint32> value = Bcore::StringTo<uint32>(enchantTokens[i]))
            item->SetUInt32Value(ITEM_FIELD_ENCHANTMENT_1_1 + i, *value);

    item->FSetState(ITEM_UNCHANGED);
    return item;
}

namespace
{
constexpr std::array<uint8, BOT_INVENTORY_SIZE> AltBotToPlayerEquipmentSlot =
{
    15, 16, 17, 0, 2, 4, 5, 6, 7, 8, 9, 14, 3, 10, 11, 12, 13, 1
};

NpcBotAltItemSnapshot MakeAltBotItemSnapshot(Item const* item)
{
    NpcBotAltItemSnapshot snapshot;
    if (!item)
        return snapshot;

    snapshot.itemGuid = item->GetGUID().GetCounter();
    snapshot.itemEntry = item->GetEntry();
    snapshot.count = item->GetCount();
    snapshot.duration = item->GetUInt32Value(ITEM_FIELD_DURATION);
    snapshot.flags = item->GetUInt32Value(ITEM_FIELD_FLAGS);
    snapshot.randomPropertyId = item->GetItemRandomPropertyId();
    snapshot.durability = item->GetUInt32Value(ITEM_FIELD_DURABILITY);

    std::ostringstream charges;
    for (uint8 i = 0; i < MAX_ITEM_PROTO_SPELLS; ++i)
        charges << item->GetSpellCharges(i) << ' ';
    snapshot.charges = charges.str();

    std::ostringstream enchants;
    for (uint8 i = 0; i < MAX_ENCHANTMENT_SLOT; ++i)
    {
        EnchantmentSlot const enchantSlot = EnchantmentSlot(i);
        enchants << item->GetEnchantmentId(enchantSlot) << ' ';
        enchants << item->GetEnchantmentDuration(enchantSlot) << ' ';
        enchants << item->GetEnchantmentCharges(enchantSlot) << ' ';
    }
    snapshot.enchantments = enchants.str();
    return snapshot;
}

Item* LoadAltBotEquippedItem(NpcBotAltSnapshot const& snapshot, uint8 playerSlot, bool& rowFound)
{
    rowFound = false;
    CharacterDatabasePreparedStatement* stmt = CharacterDatabase.GetPreparedStatement(CHAR_SEL_ALTBOT_EQUIPPED_ITEM);
    stmt->SetData(0, snapshot.characterGuid);
    stmt->SetData(1, playerSlot);
    PreparedQueryResult result = CharacterDatabase.Query(stmt);
    if (!result)
        return nullptr;

    rowFound = true;
    Field* fields = result->Fetch();
    if (fields[13].Get<uint32>() != snapshot.characterGuid)
        return nullptr;

    Item* item = new Item();
    if (!item->LoadFromDB(fields[11].Get<uint32>(), ObjectGuid::Create<HighGuid::Player>(snapshot.characterGuid), fields, fields[12].Get<uint32>()))
    {
        delete item;
        return nullptr;
    }
    return item;
}

void SetAltBotEquipmentCacheSlot(std::array<std::string, 46>& tokens, uint8 playerSlot, Item const* item)
{
    ASSERT(playerSlot < EQUIPMENT_SLOT_END);
    std::size_t const index = std::size_t(playerSlot) * 2;
    if (!item)
    {
        tokens[index] = "0";
        tokens[index + 1] = "0";
        return;
    }

    tokens[index] = std::to_string(item->GetEntry());
    uint32 const visualEnchant = item->GetEnchantmentId(PERM_ENCHANTMENT_SLOT) |
        (item->GetEnchantmentId(TEMP_ENCHANTMENT_SLOT) << 16);
    tokens[index + 1] = std::to_string(visualEnchant);
}

std::string UpdateAltBotEquipmentCache(std::string_view currentCache, uint8 playerSlot, Item const* item,
    bool clearOffhand)
{
    std::array<std::string, 46> tokens;
    tokens.fill("0");

    std::vector<std::string_view> const existing = Acore::Tokenize(currentCache, ' ', false);
    for (std::size_t i = 0; i < std::min(existing.size(), tokens.size()); ++i)
        tokens[i] = existing[i];

    SetAltBotEquipmentCacheSlot(tokens, playerSlot, item);
    if (clearOffhand)
        SetAltBotEquipmentCacheSlot(tokens, EQUIPMENT_SLOT_OFFHAND, nullptr);

    std::ostringstream result;
    for (std::string const& token : tokens)
        result << token << ' ';
    return result.str();
}
}

void BotDataMgr::LoadAltBotTransmogSnapshot(NpcBotAltSnapshot& snapshot)
{
    if (sConfigMgr->GetOption<bool>("Transmogrification.Enable", true))
    {
        CharacterDatabasePreparedStatement* stmt = CharacterDatabase.GetPreparedStatement(CHAR_SEL_ALTBOT_TRANSMOG);
        stmt->SetData(0, snapshot.characterGuid);
        if (PreparedQueryResult result = CharacterDatabase.Query(stmt))
        {
            do
            {
                Field const* fields = result->Fetch();
                uint8 const playerSlot = fields[0].Get<uint8>();
                auto const slotItr = std::ranges::find(AltBotToPlayerEquipmentSlot, playerSlot);
                if (playerSlot != EQUIPMENT_SLOT_TABARD && slotItr == AltBotToPlayerEquipmentSlot.end())
                    continue;

                NpcBotAltItemSnapshot& item = playerSlot == EQUIPMENT_SLOT_TABARD ? snapshot.tabard
                    : snapshot.equipment[std::distance(AltBotToPlayerEquipmentSlot.begin(), slotItr)];
                uint32 const itemGuid = fields[1].Get<uint32>();
                uint32 const appearanceEntry = fields[2].Get<uint32>();
                if (item.itemGuid == itemGuid && item.itemEntry &&
                    (appearanceEntry == NpcBotAltItemSnapshot::HiddenAppearanceEntry ||
                        sObjectMgr->GetItemTemplate(appearanceEntry)))
                    item.appearanceEntry = appearanceEntry;
            } while (result->NextRow());
        }
    }

    // Character visibility preferences belong to the initial item overlay too.
    // Replacing that item clears the inherited hidden appearance.
    if (snapshot.playerFlags & PLAYER_FLAGS_HIDE_HELM)
        snapshot.equipment[BOT_SLOT_HEAD].appearanceEntry = NpcBotAltItemSnapshot::HiddenAppearanceEntry;
    if (snapshot.playerFlags & PLAYER_FLAGS_HIDE_CLOAK)
        snapshot.equipment[BOT_SLOT_BACK].appearanceEntry = NpcBotAltItemSnapshot::HiddenAppearanceEntry;
}

void BotDataMgr::RewardAltBotQuestXP(Player* owner, Quest const* quest, uint32 computedXP)
{
    if (!owner || !owner->GetSession() || !owner->GetBotMgr() || !quest || !computedXP)
        return;

    // computedXP already contains the world quest rate and quest-specific
    // script adjustments, but not the generic OnPlayerGiveXP multipliers.
    // Rebase that value to each alt's saved level and quest-XP aura before the
    // shared alt XP path applies the controller's module rates and the 30% bonus.
    uint8 ownerXPLevel = owner->GetLevel();
    sScriptMgr->OnPlayerBeforeGetLevelForXPGain(owner, ownerXPLevel);
    uint32 const ownerQuestValue = quest->XPValue(ownerXPLevel);
    float const ownerQuestAura = std::max(0.0f, owner->GetTotalAuraMultiplier(SPELL_AURA_MOD_XP_QUEST_PCT));
    long double const ownerReferenceXP = static_cast<long double>(ownerQuestValue) * ownerQuestAura;

    for (auto const& [_, bot] : *owner->GetBotMgr()->GetBotMap())
    {
        if (!bot || !IsAltBotEntry(bot->GetEntry()))
            continue;

        uint32 resolvedXP = computedXP;
        if (ownerReferenceXP > 0.0L)
        {
            uint8 const altLevel = GetAltBotLevel(bot->GetEntry());
            float const altQuestAura = std::max(0.0f, bot->GetTotalAuraMultiplier(SPELL_AURA_MOD_XP_QUEST_PCT));
            long double altXP = static_cast<long double>(computedXP) * quest->XPValue(altLevel) * altQuestAura /
                ownerReferenceXP;
            altXP = std::clamp<long double>(altXP, 0.0L, std::numeric_limits<uint32>::max());
            resolvedXP = static_cast<uint32>(std::llround(altXP));
        }

        if (resolvedXP)
            RewardAltBotXP(bot, owner, resolvedXP, nullptr, 1.0f);
    }
}

void BotDataMgr::RewardAltBotXP(Creature* bot, Player* owner, uint32 xp, Unit* /*victim*/, float /*groupRate*/)
{
    if (!bot || !owner || !xp || IsAltBotPendingDespawn(bot->GetEntry()))
        return;

    auto snapshotItr = _altBotSnapshots.find(bot->GetEntry());
    if (snapshotItr == _altBotSnapshots.end())
        return;

    NpcBotAltSnapshot& snapshot = snapshotItr->second;
    NpcBotData const* botData = SelectNpcBotData(bot->GetEntry());
    if (!botData || botData->owner != owner->GetGUID().GetCounter() || !owner->GetSession() ||
        snapshot.accountId != owner->GetSession()->GetAccountId())
        return;

    // Existing higher-level alts remain usable. They simply receive no XP
    // until the controlling character is above their saved level.
    if (snapshot.level >= owner->GetLevel() || (snapshot.playerFlags & PLAYER_FLAGS_NO_XP_GAIN))
        return;

    uint8 const levelCeiling = CalculateAltBotLevelCeiling(snapshot, owner->GetLevel());

    if (snapshot.level >= levelCeiling)
        return;

    // Kill/quest callers already applied world rates. Inherit the live controller's
    // module rates, not the offline alt's saved preference or level bracket. Query
    // rates without replaying player reward hooks (which can grant pet XP, etc.).
    sScriptMgr->OnPlayerApplyXPRate(owner, xp);
    double const awardedXP = std::round(double(xp) * 1.3);
    xp = static_cast<uint32>(std::clamp(awardedXP, 0.0, double(std::numeric_limits<uint32>::max())));
    if (!xp)
        return;

    uint8 const oldLevel = snapshot.level;
    uint64 pendingXP = uint64(snapshot.xp) + xp;
    while (snapshot.level < levelCeiling)
    {
        uint32 const nextLevelXP = sObjectMgr->GetXPForLevel(snapshot.level);
        if (!nextLevelXP || pendingXP < nextLevelXP)
            break;

        pendingXP -= nextLevelXP;
        ++snapshot.level;
    }

    // Reaching the controller/progression ceiling consumes no progress into
    // the next level. Pre-existing XP on an already-capped character is never
    // altered because such a character returns above before this point.
    snapshot.xp = snapshot.level >= levelCeiling ? 0 : uint32(std::min<uint64>(pendingXP, std::numeric_limits<uint32>::max()));
    uint64 const discardedXP = pendingXP - uint64(snapshot.xp);
    uint64 const actualAppliedXP = uint64(xp) > discardedXP ? uint64(xp) - discardedXP : 0;
    bool const levelChanged = snapshot.level != oldLevel;
    snapshot.hasLeveled = snapshot.hasLeveled || levelChanged;

    CharacterDatabasePreparedStatement* stmt = CharacterDatabase.GetPreparedStatement(CHAR_UPD_ALTBOT_PROGRESS);
    FillAltBotProgressStatement(stmt, snapshot, snapshot.hasLeveled ? uint16(AT_LOGIN_CHECK_ACHIEVS) : uint16(0));
    CharacterDatabase.Execute(stmt);

    if (levelChanged)
    {
        ObjectGuid const characterGuid = ObjectGuid::Create<HighGuid::Player>(snapshot.characterGuid);
        sCharacterCache->UpdateCharacterLevel(characterGuid, snapshot.level);

        if (auto templateItr = _botsExtraCreatureTemplates.find(bot->GetEntry()); templateItr != _botsExtraCreatureTemplates.end())
        {
            templateItr->second.minlevel = snapshot.level;
            templateItr->second.maxlevel = snapshot.level;
            templateItr->second.InitializeQueryData();
        }

        if (bot_ai* ai = bot->GetBotAI())
            ai->SetShouldUpdateStats();

        BOT_LOG_INFO("npcbots", "Alt bot {} ({}) advanced real character guid {} from level {} to {}",
            bot->GetName(), bot->GetEntry(), snapshot.characterGuid, uint32(oldLevel), uint32(snapshot.level));
    }

    // Coalesce progress until the controller and alt are stationary and out of combat.
    _altBotPaperdollPendingUpdates[bot->GetEntry()] |= levelChanged;

    if (actualAppliedXP)
    {
        if (levelChanged)
            SendAltBotRewardMessage(owner, Acore::StringFormat("{} gained {} XP and reached level {}.",
                snapshot.name, actualAppliedXP, uint32(snapshot.level)));
        else
            SendAltBotRewardMessage(owner, Acore::StringFormat("{} gained {} XP.", snapshot.name, actualAppliedXP));
    }
}

void BotDataMgr::PrepareAltBotCharacterLogin(uint32 characterGuid, uint32 accountId)
{
    uint32 const entry = FindAltBotEntryByCharacterGuid(characterGuid, true);
    auto snapshotItr = _altBotSnapshots.find(entry);
    if (!entry || snapshotItr == _altBotSnapshots.end() || snapshotItr->second.accountId != accountId)
        return;

    // The initialized login query holder is dispatched immediately after this
    // returns, so flush here rather than waiting for deferred creature cleanup.
    FlushAltBotReputation(snapshotItr->second);
    FlushAltBotProgress(snapshotItr->second);
    DespawnAltBot(entry);
}

bool BotDataMgr::SavePaperdollEnchant(Creature* bot, Player* player, uint8 slot, uint32 enchantId)
{
    if (!bot || !player || slot >= BOT_INVENTORY_SIZE || !bot->GetBotAI() ||
        !bot->GetBotAI()->CanPlayerChangeEquipment(player) || IsAltBotPendingDespawn(bot->GetEntry()))
        return false;

    Item* runtimeItem = bot->GetBotAI()->GetEquips(slot);
    if (!runtimeItem)
        return false;

    NpcBotAltSnapshot* snapshot = nullptr;
    std::unique_ptr<Item> realAltItem;
    Item* storedItem = runtimeItem;
    uint8 playerSlot = 0;
    if (IsAltBotEntry(bot->GetEntry()))
    {
        auto itr = _altBotSnapshots.find(bot->GetEntry());
        if (itr == _altBotSnapshots.end() || !player->GetSession() ||
            itr->second.accountId != player->GetSession()->GetAccountId())
            return false;
        snapshot = &itr->second;
        playerSlot = AltBotToPlayerEquipmentSlot[slot];

        CharacterDatabasePreparedStatement* character =
            CharacterDatabase.GetPreparedStatement(CHAR_SEL_ALTBOT_CHARACTER_BY_NAME);
        character->SetData(0, snapshot->accountId);
        character->SetData(1, snapshot->name);
        PreparedQueryResult result = CharacterDatabase.Query(character);
        if (!result || result->Fetch()[0].Get<uint32>() != snapshot->characterGuid ||
            result->Fetch()[13].Get<uint8>() != 0)
            return false;

        bool found = false;
        realAltItem.reset(LoadAltBotEquippedItem(*snapshot, playerSlot, found));
        if (!found || !realAltItem || realAltItem->GetGUID().GetCounter() != snapshot->equipment[slot].itemGuid ||
            realAltItem->GetEntry() != runtimeItem->GetEntry() ||
            realAltItem->GetEnchantmentId(PERM_ENCHANTMENT_SLOT) !=
                runtimeItem->GetEnchantmentId(PERM_ENCHANTMENT_SLOT))
            return false;
        storedItem = realAltItem.get();
    }
    else
    {
        NpcBotData const* data = SelectNpcBotData(bot->GetEntry());
        // Unowned template weapons are synthetic, not the player's stored gear.
        if (!data || data->equips[slot] != runtimeItem->GetGUID().GetCounter() ||
            !runtimeItem->GetOwnerGUID().IsPlayer())
            return false;
    }

    CharacterDatabasePreparedStatement* query = CharacterDatabase.GetPreparedStatement(CHAR_SEL_BOT_ENCHANT_ITEM);
    query->SetData(0, storedItem->GetGUID().GetCounter());
    PreparedQueryResult existing = CharacterDatabase.Query(query);
    if (!existing || existing->Fetch()[0].Get<uint32>() != storedItem->GetOwnerGUID().GetCounter())
        return false;

    std::ostringstream enchants;
    for (uint8 index = 0; index < MAX_ENCHANTMENT_SLOT; ++index)
    {
        EnchantmentSlot const enchantSlot = EnchantmentSlot(index);
        if (enchantSlot == PERM_ENCHANTMENT_SLOT)
            enchants << enchantId << " 0 0 ";
        else
            enchants << storedItem->GetEnchantmentId(enchantSlot) << ' '
                << storedItem->GetEnchantmentDuration(enchantSlot) << ' '
                << storedItem->GetEnchantmentCharges(enchantSlot) << ' ';
    }
    uint32 const flags = storedItem->GetUInt32Value(ITEM_FIELD_FLAGS) &
        ~(ITEM_FIELD_FLAG_REFUNDABLE | ITEM_FIELD_FLAG_BOP_TRADEABLE);
    CharacterDatabaseTransaction transaction = CharacterDatabase.BeginTransaction();
    CharacterDatabasePreparedStatement* update = CharacterDatabase.GetPreparedStatement(CHAR_UPD_BOT_ENCHANT_ITEM);
    update->SetData(0, enchants.str());
    update->SetData(1, flags);
    update->SetData(2, storedItem->GetGUID().GetCounter());
    update->SetData(3, storedItem->GetOwnerGUID().GetCounter());
    transaction->Append(update);
    for (CharacterDatabaseStatements statement : { CHAR_DEL_ITEM_REFUND_INSTANCE, CHAR_DEL_ITEM_BOP_TRADE })
    {
        CharacterDatabasePreparedStatement* cleanup = CharacterDatabase.GetPreparedStatement(statement);
        cleanup->SetData(0, storedItem->GetGUID().GetCounter());
        transaction->Append(cleanup);
    }

    std::string equipmentCache;
    if (snapshot)
    {
        storedItem->SetUInt32Value(ITEM_FIELD_ENCHANTMENT_1_1, enchantId);
        storedItem->SetUInt32Value(ITEM_FIELD_ENCHANTMENT_1_1 + ENCHANTMENT_DURATION_OFFSET, 0);
        storedItem->SetUInt32Value(ITEM_FIELD_ENCHANTMENT_1_1 + ENCHANTMENT_CHARGES_OFFSET, 0);
        storedItem->SetUInt32Value(ITEM_FIELD_FLAGS, flags);
        equipmentCache = UpdateAltBotEquipmentCache(snapshot->equipmentCache, playerSlot, storedItem, false);
        CharacterDatabasePreparedStatement* cache =
            CharacterDatabase.GetPreparedStatement(CHAR_UPD_ALTBOT_EQUIPMENT_CACHE);
        cache->SetData(0, equipmentCache);
        cache->SetData(1, snapshot->characterGuid);
        cache->SetData(2, snapshot->accountId);
        transaction->Append(cache);
    }

    TransactionCallback commit = CharacterDatabase.AsyncCommitTransaction(transaction);
    if (!commit.m_future.get())
    {
        BOT_LOG_ERROR("npcbots", "Failed to save paperdoll enchant for bot {} item {}",
            bot->GetGUID().ToString(), storedItem->GetGUID().ToString());
        return false;
    }
    if (snapshot)
    {
        snapshot->equipment[slot].SetItem(MakeAltBotItemSnapshot(storedItem));
        snapshot->equipmentCache = equipmentCache;
    }
    else if (Player* itemOwner = runtimeItem->GetOwner())
    {
        itemOwner->DeleteRefundReference(runtimeItem->GetGUID());
        itemOwner->RemoveTradeableItem(runtimeItem);
    }
    return true;
}

bool BotDataMgr::SaveBotItemUse(Creature* bot, uint8 slot, NPCBots::ItemUseChargePlan const& plan)
{
    if (!bot || !bot->GetBotAI() || slot >= BOT_INVENTORY_SIZE || IsAltBotPendingDespawn(bot->GetEntry()))
        return false;
    Item* runtimeItem = bot->GetBotAI()->GetEquips(slot);
    auto data = _botsData.find(bot->GetEntry());
    if (!runtimeItem || data == _botsData.end() || plan.count > runtimeItem->GetCount())
        return false;

    // Random opponents own transient gear; player-owned bots and offline alts need durable state.
    if (!IsAltBotEntry(bot->GetEntry()) && (bot->GetBotAI()->IsWanderer() || bot->IsSummon()))
        return true;

    NpcBotAltSnapshot* snapshot = nullptr;
    std::unique_ptr<Item> realAltItem;
    Item* storedItem = runtimeItem;
    uint8 playerSlot = 0;
    if (IsAltBotEntry(bot->GetEntry()))
    {
        auto alt = _altBotSnapshots.find(bot->GetEntry());
        if (alt == _altBotSnapshots.end())
            return false;
        snapshot = &alt->second;
        playerSlot = AltBotToPlayerEquipmentSlot[slot];
        CharacterDatabasePreparedStatement* character =
            CharacterDatabase.GetPreparedStatement(CHAR_SEL_ALTBOT_CHARACTER_BY_NAME);
        character->SetData(0, snapshot->accountId);
        character->SetData(1, snapshot->name);
        PreparedQueryResult result = CharacterDatabase.Query(character);
        if (!result || result->Fetch()[0].Get<uint32>() != snapshot->characterGuid ||
            result->Fetch()[13].Get<uint8>() != 0)
            return false;

        bool found = false;
        realAltItem.reset(LoadAltBotEquippedItem(*snapshot, playerSlot, found));
        if (!found || !realAltItem || realAltItem->GetGUID().GetCounter() != snapshot->equipment[slot].itemGuid ||
            realAltItem->GetEntry() != runtimeItem->GetEntry() || realAltItem->GetCount() != runtimeItem->GetCount())
            return false;
        for (uint8 i = 0; i < MAX_ITEM_PROTO_SPELLS; ++i)
            if (realAltItem->GetSpellCharges(i) != runtimeItem->GetSpellCharges(i))
                return false;
        storedItem = realAltItem.get();
        storedItem->FSetState(ITEM_UNCHANGED);
    }

    CharacterDatabaseTransaction transaction = CharacterDatabase.BeginTransaction();
    if (plan.count)
        storedItem->SaveToDBSnapshot(transaction, plan.count, &plan.charges, !snapshot);
    else
    {
        storedItem->DeleteFromDB(transaction);
        storedItem->DeleteFromInventoryDB(transaction);
        for (CharacterDatabaseStatements statement : { CHAR_DEL_ITEM_REFUND_INSTANCE, CHAR_DEL_ITEM_BOP_TRADE })
        {
            CharacterDatabasePreparedStatement* cleanup = CharacterDatabase.GetPreparedStatement(statement);
            cleanup->SetData(0, storedItem->GetGUID().GetCounter());
            transaction->Append(cleanup);
        }
    }

    auto equips = data->second.equips;
    auto miscValues = data->second.miscvalues;
    std::string equipmentCache;
    if (snapshot)
    {
        if (!plan.count)
        {
            equipmentCache = UpdateAltBotEquipmentCache(snapshot->equipmentCache, playerSlot, nullptr, false);
            CharacterDatabasePreparedStatement* cache =
                CharacterDatabase.GetPreparedStatement(CHAR_UPD_ALTBOT_EQUIPMENT_CACHE);
            cache->SetData(0, equipmentCache);
            cache->SetData(1, snapshot->characterGuid);
            cache->SetData(2, snapshot->accountId);
            transaction->Append(cache);
        }
    }
    else
    {
        equips[slot] = plan.count ? storedItem->GetGUID().GetCounter() : 0;
        CharacterDatabasePreparedStatement* equipment = CharacterDatabase.GetPreparedStatement(CHAR_UPD_NPCBOT_EQUIP);
        for (uint8 i = 0; i < BOT_INVENTORY_SIZE; ++i)
            equipment->SetData(i, equips[i]);
        equipment->SetData(BOT_INVENTORY_SIZE, bot->GetEntry());
        transaction->Append(equipment);

        EquipmentInfo const* defaults = GetBotEquipmentInfo(bot->GetEntry());
        if (!plan.count && slot <= BOT_SLOT_RANGED && defaults && defaults->ItemEntry[slot] == storedItem->GetEntry())
        {
            miscValues[NPCBots::ConsumedTemplateItemMiscFirst + slot] = storedItem->GetEntry();
            std::ostringstream values;
            for (auto const& [key, value] : miscValues)
                values << key << ':' << value << ' ';
            CharacterDatabasePreparedStatement* misc =
                CharacterDatabase.GetPreparedStatement(CHAR_UPD_NPCBOT_MISCVALUES);
            misc->SetData(0, values.str());
            misc->SetData(1, bot->GetEntry());
            transaction->Append(misc);
        }
    }

    TransactionCallback commit = CharacterDatabase.AsyncCommitTransaction(transaction);
    if (!commit.m_future.get())
    {
        BOT_LOG_ERROR("npcbots", "Failed to save item use for bot {} item {}",
            bot->GetGUID().ToString(), storedItem->GetGUID().ToString());
        return false;
    }
    if (snapshot)
    {
        for (uint8 i = 0; i < MAX_ITEM_PROTO_SPELLS; ++i)
            storedItem->SetSpellCharges(i, plan.charges[i]);
        storedItem->SetCount(plan.count);
        snapshot->equipment[slot].SetItem(MakeAltBotItemSnapshot(plan.count ? storedItem : nullptr));
        if (!plan.count)
            snapshot->equipmentCache = equipmentCache;
    }
    else
    {
        data->second.equips = equips;
        data->second.miscvalues = std::move(miscValues);
    }
    return true;
}

bool BotDataMgr::CanTransferAltBotEquipmentItem(Player const* owner, Item const* item)
{
    if (!owner || !item || !item->GetTemplate())
        return false;

    // Alt bots use the normal NPCBot equipment rules.  These checks only make
    // sure the real Item can be detached from the controlling character and
    // persisted on the offline alt safely; soulbinding is intentionally not a
    // rejection because both characters belong to the same verified account.
    if (item->GetOwnerGUID() != owner->GetGUID() ||
        owner->GetItemByGuid(item->GetGUID()) != item ||
        owner->GetItemByPos(item->GetBagSlot(), item->GetSlot()) != item)
        return false;

    if (item->GetState() == ITEM_REMOVED || item->GetCount() != 1 ||
        item->IsNotEmptyBag() || item->IsInTrade())
        return false;

    if (item->IsBag() && Player::IsBagPos(item->GetPos()))
        return false;

    if (owner->CanUnequipItem(item->GetPos(), false) != EQUIP_ERR_OK ||
        owner->GetLootGUID() == item->GetGUID())
        return false;

    // These item lifetimes are tied to the active owner and cannot safely be
    // reassigned to an offline character.
    if (item->GetTemplate()->HasFlag(ITEM_FLAG_CONJURED) ||
        item->GetUInt32Value(ITEM_FIELD_DURATION))
        return false;

    return true;
}

BotEquipResult BotDataMgr::ChangeAltBotEquipment(Creature* bot, Player* owner, uint8 slot, Item* newItem, std::string* error)
{
    auto fail = [error](BotEquipResult result, std::string_view message)
    {
        if (error)
            *error = message;
        return result;
    };

    if (!bot || !owner || slot >= BOT_INVENTORY_SIZE || !IsAltBotEntry(bot->GetEntry()) || IsAltBotPendingDespawn(bot->GetEntry()))
        return fail(BotEquipResult::BOT_EQUIP_RESULT_FAIL_CANT_EQUIP, "That alt bot is not available for equipment changes.");

    auto snapshotItr = _altBotSnapshots.find(bot->GetEntry());
    NpcBotData const* botData = SelectNpcBotData(bot->GetEntry());
    if (snapshotItr == _altBotSnapshots.end() || !botData || botData->owner != owner->GetGUID().GetCounter() ||
        !owner->GetSession() || snapshotItr->second.accountId != owner->GetSession()->GetAccountId())
        return fail(BotEquipResult::BOT_EQUIP_RESULT_FAIL_INVALID_RECEIVER, "Only the controlling character can change this alt's equipment.");

    NpcBotAltSnapshot& snapshot = snapshotItr->second;
    uint8 const playerSlot = AltBotToPlayerEquipmentSlot[slot];

    // Recheck the authoritative character row before mutating either inventory.
    CharacterDatabasePreparedStatement* characterStmt = CharacterDatabase.GetPreparedStatement(CHAR_SEL_ALTBOT_CHARACTER_BY_NAME);
    characterStmt->SetData(0, snapshot.accountId);
    characterStmt->SetData(1, snapshot.name);
    PreparedQueryResult characterResult = CharacterDatabase.Query(characterStmt);
    if (!characterResult || characterResult->Fetch()[0].Get<uint32>() != snapshot.characterGuid ||
        characterResult->Fetch()[13].Get<uint8>() != 0)
        return fail(BotEquipResult::BOT_EQUIP_RESULT_FAIL_CANT_EQUIP, "The real alt character is online or no longer available.");

    if (newItem)
    {
        if (!CanTransferAltBotEquipmentItem(owner, newItem))
            return fail(BotEquipResult::BOT_EQUIP_RESULT_FAIL_CANT_EQUIP,
                "That item cannot be safely transferred to the alt right now.");

        ItemTemplate const* proto = newItem->GetTemplate();
        ItemBondingType const bonding = ItemBondingType(proto->Bonding);
        bool const isOrBecomesSoulbound = newItem->IsSoulBound() || bonding == BIND_WHEN_EQUIPPED ||
            bonding == BIND_WHEN_PICKED_UP || bonding == BIND_QUEST_ITEM;
        // Heirlooms intentionally have no required level and scale with their wearer;
        // their static template item level must not be treated as fixed-level gear.
        if (isOrBecomesSoulbound && proto->RequiredLevel == 0 && proto->Quality != ITEM_QUALITY_HEIRLOOM)
        {
            uint16 const maxItemLevel = GetAltBotSoulboundNoRequiredLevelItemCap(snapshot.level);
            if (proto->ItemLevel > maxItemLevel)
            {
                return fail(BotEquipResult::BOT_EQUIP_RESULT_FAIL_CANT_EQUIP,
                    Acore::StringFormat("{} is level {} and cannot equip {}: this item is or becomes soulbound, has no required level, and its item level {} exceeds the level-{} altbot limit of {}.",
                        snapshot.name, uint32(snapshot.level), proto->Name1, proto->ItemLevel,
                        uint32(snapshot.level), uint32(maxItemLevel)));
            }
        }
    }

    bool const clearOffhand = newItem && slot == BOT_SLOT_MAINHAND && newItem->GetTemplate()->InventoryType == INVTYPE_2HWEAPON &&
        !(bot->GetBotClass() == BOT_CLASS_WARRIOR && bot->GetLevel() >= 60 && bot->GetBotAI() && bot->GetBotAI()->GetSpec() == BOT_SPEC_WARRIOR_FURY);

    bool targetRowFound = false;
    Item* displacedTarget = LoadAltBotEquippedItem(snapshot, playerSlot, targetRowFound);
    if (targetRowFound && !displacedTarget)
        return fail(BotEquipResult::BOT_EQUIP_RESULT_FAIL_ITEM_CONFLICT, "The alt's equipped item could not be loaded safely.");

    bool offhandRowFound = false;
    Item* displacedOffhand = nullptr;
    if (clearOffhand && playerSlot != EQUIPMENT_SLOT_OFFHAND)
    {
        displacedOffhand = LoadAltBotEquippedItem(snapshot, EQUIPMENT_SLOT_OFFHAND, offhandRowFound);
        if (offhandRowFound && !displacedOffhand)
        {
            delete displacedTarget;
            return fail(BotEquipResult::BOT_EQUIP_RESULT_FAIL_LINKED_UNEQUIP_FAILED, "The alt's off-hand item could not be loaded safely.");
        }
    }

    if (!newItem && !displacedTarget)
        return BotEquipResult::BOT_EQUIP_RESULT_OK;

    if (displacedTarget || displacedOffhand)
    {
        ObjectGuid const altGuid = ObjectGuid::Create<HighGuid::Player>(snapshot.characterGuid);
        if (CharacterCacheEntry const* character = sCharacterCache->GetCharacterCacheByGuid(altGuid))
        {
            if (character->MailCount >= 100)
            {
                delete displacedTarget;
                delete displacedOffhand;
                return fail(BotEquipResult::BOT_EQUIP_RESULT_FAIL_NO_BAG_SPACE,
                    "The alt's mailbox is full. Clear some mail before replacing or removing equipment.");
            }
        }
    }

    CharacterDatabaseTransaction trans = CharacterDatabase.BeginTransaction();
    MailDraft displacedMail("Alt Bot Equipment", "Equipment replaced while this character was active as an alt bot is enclosed.");
    bool const hasDisplacedMail = displacedTarget || displacedOffhand;
    auto mailDisplacedItem = [&trans, &displacedMail](Item* item)
    {
        if (!item)
            return;
        item->DeleteFromInventoryDB(trans);
        displacedMail.AddItem(item);
    };
    mailDisplacedItem(displacedTarget);
    mailDisplacedItem(displacedOffhand);

    uint8 ownerBag = NULL_BAG;
    uint8 ownerSlot = NULL_SLOT;
    uint32 originalItemFlags = 0;
    ObjectGuid::LowType originalRefundRecipient = 0;
    uint32 originalPaidMoney = 0;
    uint32 originalPaidExtendedCost = 0;
    ItemUpdateState originalItemState = ITEM_UNCHANGED;
    if (newItem)
    {
        ownerBag = newItem->GetBagSlot();
        ownerSlot = newItem->GetSlot();
        originalItemFlags = newItem->GetUInt32Value(ITEM_FIELD_FLAGS);
        originalRefundRecipient = newItem->GetRefundRecipient();
        originalPaidMoney = newItem->GetPaidMoney();
        originalPaidExtendedCost = newItem->GetPaidExtendedCost();
        originalItemState = newItem->GetState();
        newItem->SetNotRefundable(owner, true, &trans);

        // Moving a BOP-tradeable item to another character ends its temporary
        // loot-trade window.  Keep this cleanup in the same transaction so a
        // failed equipment save can restore the original item completely.
        if (originalItemFlags & ITEM_FIELD_FLAG_BOP_TRADEABLE)
        {
            newItem->RemoveFlag(ITEM_FIELD_FLAGS, ITEM_FIELD_FLAG_BOP_TRADEABLE);
            CharacterDatabasePreparedStatement* bopTradeStmt = CharacterDatabase.GetPreparedStatement(CHAR_DEL_ITEM_BOP_TRADE);
            bopTradeStmt->SetData(0, newItem->GetGUID().GetCounter());
            trans->Append(bopTradeStmt);
        }

        owner->MoveItemFromInventory(ownerBag, ownerSlot, true);
        newItem->DeleteFromInventoryDB(trans);

        ObjectGuid const altGuid = ObjectGuid::Create<HighGuid::Player>(snapshot.characterGuid);
        newItem->SetOwnerGUID(altGuid);
        newItem->SetGuidValue(ITEM_FIELD_CONTAINED, altGuid);
        ItemBondingType const bonding = ItemBondingType(newItem->GetTemplate()->Bonding);
        if (bonding == BIND_WHEN_EQUIPPED || bonding == BIND_WHEN_PICKED_UP || bonding == BIND_QUEST_ITEM)
            newItem->SetBinding(true);
        // A newly-created inventory item has no item_instance row yet and must
        // remain ITEM_NEW so SaveToDB emits REPLACE rather than UPDATE.
        if (originalItemState != ITEM_NEW)
            newItem->FSetState(ITEM_CHANGED);
        newItem->SaveToDB(trans);

        CharacterDatabasePreparedStatement* inventoryStmt = CharacterDatabase.GetPreparedStatement(CHAR_REP_INVENTORY_ITEM);
        inventoryStmt->SetData(0, snapshot.characterGuid);
        inventoryStmt->SetData(1, uint32(0));
        inventoryStmt->SetData(2, playerSlot);
        inventoryStmt->SetData(3, newItem->GetGUID().GetCounter());
        trans->Append(inventoryStmt);
    }

    NpcBotAltItemSnapshot const replacementSnapshot = MakeAltBotItemSnapshot(newItem);
    std::string const updatedEquipmentCache = UpdateAltBotEquipmentCache(snapshot.equipmentCache, playerSlot, newItem, clearOffhand);

    CharacterDatabasePreparedStatement* cacheStmt = CharacterDatabase.GetPreparedStatement(CHAR_UPD_ALTBOT_EQUIPMENT_CACHE);
    cacheStmt->SetData(0, updatedEquipmentCache);
    cacheStmt->SetData(1, snapshot.characterGuid);
    cacheStmt->SetData(2, snapshot.accountId);
    trans->Append(cacheStmt);

    if (hasDisplacedMail)
        displacedMail.SendMailTo(trans, MailReceiver(snapshot.characterGuid),
            MailSender(MAIL_CREATURE, 34337 /* The Postmaster */, MAIL_STATIONERY_GM), MAIL_CHECK_MASK_COPIED);

    TransactionCallback commit = CharacterDatabase.AsyncCommitTransaction(trans);
    if (!commit.m_future.get())
    {
        if (hasDisplacedMail)
            sMailMgr->OnMailDeleted(snapshot.characterGuid);

        if (newItem)
        {
            // The transaction rolled back, so restore the still-valid Item to
            // its original in-memory location and refund/binding state.
            newItem->SetUInt32Value(ITEM_FIELD_FLAGS, originalItemFlags);
            newItem->SetRefundRecipient(originalRefundRecipient);
            newItem->SetPaidMoney(originalPaidMoney);
            newItem->SetPaidExtendedCost(originalPaidExtendedCost);
            if (originalItemFlags & ITEM_FIELD_FLAG_REFUNDABLE)
                owner->AddRefundReference(newItem->GetGUID());

            ItemPosCountVec dest{ ItemPosCount(uint16(ownerBag << 8) | ownerSlot, newItem->GetCount()) };
            owner->MoveItemToInventory(dest, newItem, true, originalItemState != ITEM_NEW);
        }

        BOT_LOG_ERROR("npcbots", "Failed to persist equipment change for alt bot {} ({}) character guid {}",
            bot->GetName(), bot->GetEntry(), snapshot.characterGuid);
        return fail(BotEquipResult::BOT_EQUIP_RESULT_FAIL_CANT_EQUIP,
            "The database rejected the alt equipment change. No items were transferred.");
    }

    snapshot.equipment[slot].SetItem(replacementSnapshot);
    if (clearOffhand)
        snapshot.equipment[BOT_SLOT_OFFHAND] = {};
    snapshot.equipmentCache = updatedEquipmentCache;

    // The real incoming Item is now owned by the offline character in the DB.
    // Combat always uses a fresh transient clone from the updated snapshot.
    delete newItem;
    if (bot_ai* ai = bot->GetBotAI())
        ai->ReloadAltBotEquipment();

    return BotEquipResult::BOT_EQUIP_RESULT_OK;
}

void BotDataMgr::Update(uint32 diff)
{
    botSpawnEvents.Update(diff);
    for (auto& [_, events] : botBGJoinEvents)
        events.Update(diff);

    BotMgr::UpdateInactiveWandererWakes(diff);

    if (_altBotPaperdollFlushTimer <= diff)
    {
        _altBotPaperdollFlushTimer = 1000;
        for (auto itr = _altBotPaperdollPendingUpdates.begin(); itr != _altBotPaperdollPendingUpdates.end();)
        {
            uint32 const entry = itr->first;
            Creature const* bot = FindBot(entry);
            NpcBotData const* data = SelectNpcBotData(entry);
            Player* owner = data ? ObjectAccessor::FindConnectedPlayer(
                ObjectGuid::Create<HighGuid::Player>(data->owner)) : nullptr;
            if (!bot || !owner || !bot->GetBotAI() || IsAltBotPendingDespawn(entry))
            {
                itr = _altBotPaperdollPendingUpdates.erase(itr);
                continue;
            }
            if (!bot->IsInWorld() || bot->IsInCombat() || owner->IsInCombat()
                || bot->isMoving() || owner->isMoving() || bot->GetLevel() != GetAltBotLevel(entry))
            {
                ++itr;
                continue;
            }

            NpcBotAltProgress progress;
            if (GetAltBotProgress(entry, owner, progress))
            {
                if (itr->second)
                    bot->GetBotAI()->PaperdollWhisperEquipment(owner);
                else
                {
                    WorldPacket packet;
                    ChatHandler::BuildChatPacket(packet, CHAT_MSG_MONSTER_WHISPER, LANG_UNIVERSAL, bot, owner,
                        Acore::StringFormat("BOTDOLL_ALTBOT_XP {} {} {} {} {} {}",
                            entry, uint32(progress.level), progress.xp, progress.nextLevelXP,
                            uint32(progress.levelCap), uint32(progress.canGainXP)));
                    owner->SendDirectMessage(&packet);
                }
            }
            itr = _altBotPaperdollPendingUpdates.erase(itr);
        }
    }
    else
        _altBotPaperdollFlushTimer -= diff;

    if (_altBotReputationFlushTimer <= diff)
    {
        for (auto& [_, snapshot] : _altBotSnapshots)
            FlushAltBotReputation(snapshot);
        _altBotReputationFlushTimer = ALTBOT_REPUTATION_FLUSH_INTERVAL;
    }
    else
        _altBotReputationFlushTimer -= diff;

    //lock is not needed here
    for (Creature const* bot : _existingBots)
    {
        if (!bot->IsInWorld() && bot->FindMap() && !bot->IsWandererBot() && !IsAltBotPendingDespawn(bot->GetEntry()) &&
            !!SelectNpcBotData(bot->GetEntry()) && bot->IsFreeBot())
        {
            bot->GetBotAI()->CommonTimers(diff);
            bot->GetBotAI()->UpdateAI(diff);
        }
    }

    if (!_botsExtraCreaturesToDespawn.empty())
    {
        BOT_LOG_DEBUG("npcbots", "Bots to despawn: {}", uint32(_botsExtraCreaturesToDespawn.size()));

        while (!_botsExtraCreaturesToDespawn.empty())
        {
            auto bot_despawn_iter = _botsExtraCreaturesToDespawn.begin();

            const uint32 bot_despawn_id = *bot_despawn_iter;
            Creature* bot = const_cast<Creature*>(ASSERT_NOTNULL(FindBot(bot_despawn_id)));
            bool const isAltBot = IsAltBotEntry(bot_despawn_id);

            if (!bot->IsInWorld() && !isAltBot)
                break;

            _botsExtraCreaturesToDespawn.erase(bot_despawn_iter);

            const uint32 bot_orig_id = _botsExtraCreatureTemplates.at(bot_despawn_id).KillCredit[0];
            const std::string bot_name = bot->GetName();

            if (isAltBot)
            {
                _altBotsAwaitingDelete.insert(bot_despawn_id);

                // Far teleports deliberately detach a bot from its map. Aura,
                // summon and combat cleanup still require a valid map for
                // caster lookups, so temporarily attach the committed-to-delete
                // projection to its last valid map (or that map's stable base).
                if (!bot->FindMap())
                {
                    bot->ClearZoneScript();
                    uint32 const mapId = bot->GetMapId();
                    uint32 const instanceId = bot->GetInstanceId();
                    Map* cleanupMap = sMapMgr->FindMap(mapId, instanceId);
                    if (!cleanupMap)
                        cleanupMap = sMapMgr->CreateBaseMap(mapId);

                    bot->SetMap(ASSERT_NOTNULL(cleanupMap));
                }

                BotMgr::CleanupsBeforeBotDelete(bot);
                bot->GetBotAI()->canUpdate = false;

                // CleanupsBeforeBotDelete removes dungeon creatures from the
                // world, but they can still be owned by the map grid.  Let the
                // map perform the final delete whenever the creature is still
                // attached to a grid; detached projections are finalized
                // explicitly below before direct deletion.
                if (Map* map = bot->FindMap(); map && bot->IsInGrid())
                    map->AddObjectToRemoveList(bot);
                else
                {
                    // A bot can be legitimately detached from its old grid
                    // while a far teleport is waiting to finish. If a despawn
                    // overlaps that window, direct deletion must still run the
                    // normal final Unit cleanup (auras, combat references,
                    // controlled objects, etc.) before reaching the destructor.
                    bot->CleanupsBeforeDelete();
                    if (bot->FindMap())
                        bot->ResetMap();
                    bot->ClearZoneScript();
                    delete bot;
                }

                BOT_LOG_DEBUG("npcbots", "Despawned alt bot {} '{}' (orig {})", bot_despawn_id, bot_name, bot_orig_id);
                continue;
            }

            BotMgr::CleanupsBeforeBotDelete(bot);
            bot->GetBotAI()->canUpdate = false;
            if (bot->IsSummon())
                bot->ToTempSummon()->UnSummon();
            else
                bot->GetMap()->AddObjectToRemoveList(bot);

            const auto bditr = _botsData.find(bot_despawn_id);
            ASSERT(bditr != _botsData.cend());
            const bool is_owned = bditr->second.owner != 0;

            sBotGen->CleanExtraBotData(bot);

            BOT_LOG_DEBUG("npcbots", "Despawned {} bot {} '{}' (orig {})", is_owned ? "dungeon" : "wanderer", bot_despawn_id, bot_name, bot_orig_id);
        }
    }

    if (!_botsWanderCreaturesToSpawn.empty())
    {
        static const uint32 WANDERING_BOT_SPAWN_DELAY = 500;

        next_wandering_bot_spawn_delay += diff;

        while (next_wandering_bot_spawn_delay >= WANDERING_BOT_SPAWN_DELAY && !_botsWanderCreaturesToSpawn.empty())
        {
            next_wandering_bot_spawn_delay -= WANDERING_BOT_SPAWN_DELAY;

            PendingWandererSpawn pendingSpawn = std::move(_botsWanderCreaturesToSpawn.front());

            _botsWanderCreaturesToSpawn.pop_front();

            SpawnWandererBot(pendingSpawn.first, pendingSpawn.second, nullptr);
        }

        return;
    }
}

std::shared_mutex* BotDataMgr::GetLock()
{
    static std::shared_mutex _lock;
    return &_lock;
}

bool BotDataMgr::AllBotsLoaded()
{
    return allBotsLoaded;
}

void BotDataMgr::LoadNpcBots(bool spawn)
{
    if (allBotsLoaded)
        return;

    (void)GetAuctionatorCharacterGuid();

    BOT_LOG_INFO("server.loading", "Starting NpcBot system...");

    GenerateBotCustomSpells();

    uint32 botoldMSTime = getMSTime();

    Field* field;
    uint8 index;

    //                                                      1       2     3     4     5          6
    QueryResult result = WorldDatabase.Query("SELECT entry, gender, skin, face, hair, haircolor, features FROM creature_template_npcbot_appearance");
    if (result)
    {
        do
        {
            field = result->Fetch();
            index = 0;
            uint32 entry = field[  index].Get<uint32>();

            if (!sObjectMgr->GetCreatureTemplate(entry))
            {
                BOT_LOG_ERROR("server.loading", "Bot entry {} has appearance data but doesn't exist in `creature_template` table! Skipped.", entry);
                continue;
            }

            uint8 bot_gender =    field[++index].Get<uint8>();
            uint8 bot_skin =      field[++index].Get<uint8>();
            uint8 bot_face =      field[++index].Get<uint8>();
            uint8 bot_hair =      field[++index].Get<uint8>();
            uint8 bot_haircolor = field[++index].Get<uint8>();
            uint8 bot_features =  field[++index].Get<uint8>();

            _botsAppearanceData.emplace(std::piecewise_construct, std::forward_as_tuple(entry), std::forward_as_tuple(bot_gender, bot_skin, bot_face, bot_hair, bot_haircolor, bot_features));

        } while (result->NextRow());

        BOT_LOG_INFO("server.loading", ">> Bot appearance data loaded");
    }
    else
        BOT_LOG_INFO("server.loading", ">> Bots appearance data is not loaded. Table `creature_template_npcbot_appearance` is empty!");

    //                                          1      2
    result = WorldDatabase.Query("SELECT entry, class, race FROM creature_template_npcbot_extras");
    if (result)
    {
        do
        {
            field = result->Fetch();
            index = 0;
            uint32 entry =      field[  index].Get<uint32>();

            if (!sObjectMgr->GetCreatureTemplate(entry))
            {
                BOT_LOG_ERROR("server.loading", "Bot entry {} has extras data but doesn't exist in `creature_template` table! Skipped.", entry);
                continue;
            }

            uint8 bot_class = field[++index].Get<uint8>();
            uint8 bot_race =  field[++index].Get<uint8>();

            _botsExtras.emplace(entry, NpcBotExtras{ .race = bot_race, .bclass = bot_class });

        } while (result->NextRow());

        BOT_LOG_INFO("server.loading", ">> Bot race data loaded");
    }
    else
        BOT_LOG_INFO("server.loading", ">> Bots race data is not loaded. Table `creature_template_npcbot_extras` is empty!");

    //                                              1     2        3
    result = CharacterDatabase.Query("SELECT entry, slot, item_id, fake_id FROM characters_npcbot_transmog");
    if (result)
    {
        do
        {
            field = result->Fetch();
            index = 0;
            uint32 entry =          field[  index].Get<uint32>();

            if (!sObjectMgr->GetCreatureTemplate(entry))
            {
                BOT_LOG_ERROR("server.loading", "Bot entry {} has transmog data but doesn't exist in `creature_template` table! Skipped.", entry);
                continue;
            }

            _botsTransmogData.try_emplace(entry, NpcBotTransmogData{});

            //load data
            uint8 slot =            field[++index].Get<uint8>();
            uint32 item_id =        field[++index].Get<uint32>();
            int32 fake_id =         field[++index].Get<int32>();

            _botsTransmogData[entry].transmogs.at(slot) = {item_id, fake_id};

        } while (result->NextRow());

        BOT_LOG_INFO("server.loading", ">> Bot transmog data loaded");
    }
    else
        BOT_LOG_INFO("server.loading", ">> Bots transmog data is not loaded. Table `characters_npcbot_transmog` is empty!");

    //                                       0      1      2      3     4        5                          6
    result = CharacterDatabase.Query("SELECT entry, owner, roles, spec, faction, UNIX_TIMESTAMP(hire_time), shared_owners, "
    //   7          8          9          10              11          12          13         14         15
        "equipMhEx, equipOhEx, equipRhEx, equipHead, equipShoulders, equipChest, equipWaist, equipLegs, equipFeet, "
    //   16          17          18         19         20            21            22             23             24
        "equipWrist, equipHands, equipBack, equipBody, equipFinger1, equipFinger2, equipTrinket1, equipTrinket2, equipNeck, "
    //   25               26
        "spells_disabled, miscvalues FROM characters_npcbot");

    std::vector<uint32> entryList;
    if (result)
    {
        uint32 botcounter = 0;
        uint32 datacounter = 0;
        std::set<uint32> botgrids;
        QueryResult infores;
        CreatureTemplate const* proto;
        entryList.reserve(result->GetRowCount());

        do
        {
            field = result->Fetch();
            index = 0;
            uint32 entry =          field[  index].Get<uint32>();

            if (!sObjectMgr->GetCreatureTemplate(entry))
            {
                BOT_LOG_ERROR("server.loading", "Bot entry {} doesn't exist in `creature_template` table! Skipped.", entry);
                continue;
            }

            //load data
            uint32 bot_owner =          field[++index].Get<uint32>();
            uint32 bot_roles =          field[++index].Get<uint32>();
            uint8  bot_spec =           field[++index].Get<uint8>();
            uint32 bot_faction =        field[++index].Get<uint32>();
            uint64 bot_hire_time =      field[++index].Get<uint64>();

            entryList.push_back(entry);
            _botsData.emplace(std::piecewise_construct, std::forward_as_tuple(entry), std::forward_as_tuple(bot_owner, bot_hire_time, bot_roles, bot_faction, bot_spec));
            auto& bot_data = _botsData.at(entry);

            for (std::string_view shared_owner_sv : Bcore::Tokenize(field[++index].Get<std::string_view>(), ' ', false))
            {
                if (Optional<uint32> showner_guid = Bcore::StringTo<uint32>(shared_owner_sv))
                {
                    const ObjectGuid showner_pguid = ObjectGuid::Create<HighGuid::Player>(*showner_guid);
                    if (!sCharacterCache->HasCharacterCacheEntry(showner_pguid))
                    {
                        BOT_LOG_WARN("server.loading", "Bot entry {} has shared owner {} which doesn't exist! Skipped.", entry, *showner_guid);
                        continue;
                    }
                    bot_data.shared_owners.insert(*showner_guid);
                }
            }

            for (uint8 i = BOT_SLOT_MAINHAND; i != BOT_INVENTORY_SIZE; ++i)
                bot_data.equips[i] = field[++index].Get<uint32>();

            std::string disabled_spells_str = field[++index].Get<std::string>();
            if (!disabled_spells_str.empty())
            {
                std::vector<std::string_view> tok = Bcore::Tokenize(disabled_spells_str, ' ', false);
                for (std::size_t i{}; i != tok.size(); ++i)
                    bot_data.disabled_spells.insert(*(Bcore::StringTo<uint32>(tok[i])));
            }

            std::string miscvalues_str = field[++index].Get<std::string>();
            if (!miscvalues_str.empty())
            {
                std::vector<std::string_view> tok = Bcore::Tokenize(miscvalues_str, ' ', false);
                for (std::size_t i{}; i != tok.size(); ++i)
                {
                    std::vector<std::string_view> tok2 = Bcore::Tokenize(tok[i], ':', false);
                    bot_data.miscvalues.emplace(*(Bcore::StringTo<uint32>(tok2[0])), *(Bcore::StringTo<uint32>(tok2[1])));
                }
            }

            ++datacounter;

        } while (result->NextRow());

        BOT_LOG_INFO("server.loading", ">> Loaded {} bot data entries", datacounter);

        if (spawn)
        {
            for (uint32 entry : entryList)
            {
                proto = sObjectMgr->GetCreatureTemplate(entry);
                //                                     1     2    3           4           5           6
                infores = WorldDatabase.Query("SELECT guid, map, position_x, position_y, position_z, orientation FROM creature WHERE id = {}", entry);
                if (!infores)
                {
                    BOT_LOG_ERROR("server.loading", "Cannot spawn npcbot {} (id: {}), not found in `creature` table!", proto->Name.c_str(), entry);
                    continue;
                }

                field = infores->Fetch();
                uint32 tableGuid = field[0].Get<uint32>();
                uint32 mapId = uint32(field[1].Get<uint16>());
                float pos_x = field[2].Get<float>();
                float pos_y = field[3].Get<float>();
                float pos_z = field[4].Get<float>();
                float ori = field[5].Get<float>();

                CellCoord c = Bcore::ComputeCellCoord(pos_x, pos_y);
                GridCoord g = Bcore::ComputeGridCoord(pos_x, pos_y);
                ASSERT(c.IsCoordValid(), "Invalid Cell coord!");
                ASSERT(g.IsCoordValid(), "Invalid Grid coord!");
                Map* map = sMapMgr->CreateBaseMap(mapId);
                Position spawnPos(pos_x, pos_y, pos_z, ori);
                Creature* bot = new Creature();
                if (!bot->LoadBotCreatureFromDB(tableGuid, map, false, false, entry, &spawnPos))
                {
                    delete bot;
                    BOT_LOG_FATAL("server.loading", "Cannot load npcbot {} from DB!", entry);
                    ABORT();
                }

                if (!bot->AIM_Initialize())
                {
                    delete bot;
                    BOT_LOG_FATAL("server.loading", "Cannot initialize npcbot {} AI!", entry);
                    ABORT();
                }

                if (!bot->IsAlive())
                {
                    BOT_LOG_WARN("server.loading", "bot {} is dead, respawning!", entry);
                    bot->setDeathState(DeathState::JustRespawned);
                }

                BOT_LOG_DEBUG("server.loading", ">> Spawned npcbot {} (id: {}, map: {}, grid: {}, cell: {})", proto->Name.c_str(), entry, mapId, g.GetId(), c.GetId());
                botgrids.insert(g.GetId());
                ++botcounter;
            }

            BOT_LOG_INFO("server.loading", ">> Spawned {} npcbot(s) within {} grid(s) in {} ms", botcounter, uint32(botgrids.size()), GetMSTimeDiffToNow(botoldMSTime));
        }
    }
    else
        BOT_LOG_INFO("server.loading", ">> Loaded 0 npcbots. Table `characters_npcbot` is empty!");

    std::vector<uint32> invalid_ids;

    auto report_inavlid_ids = [&invalid_ids](std::string_view error_msg) {
        std::ostringstream ss;
        ss << error_msg << " IDs: ";
        for (uint32 bot_id : invalid_ids)
            ss << Bcore::ToString(bot_id) << ", ";
        ss << "\nFix your DB contents and retry";
        ABORT(ss.str());
    };

    for (auto const& [_, cdata] : sObjectMgr->GetAllCreatureData())
        if (cdata.id >= BOT_ENTRY_BEGIN && sObjectMgr->GetCreatureTemplate(cdata.id)->IsNPCBot() && std::ranges::find(entryList, cdata.id) == entryList.cend())
            invalid_ids.push_back(cdata.id);

    if (!invalid_ids.empty())
    {
        report_inavlid_ids("Invalid NPCBot spawns found in `creature` table having no data in `characters_npcbot` table!");
        invalid_ids.clear();
    }

    for (uint32 bot_id : entryList)
        if (!_botsExtras.contains(bot_id))
            invalid_ids.push_back(bot_id);

    if (!invalid_ids.empty())
    {
        report_inavlid_ids("Invalid NPCBots found in `characters_npcbot` table having no data in `creature_template_npcbot_extras` table!");
        invalid_ids.clear();
    }

    // Mirror-image customization belongs to the assigned race and sex, not a random model variant.
    uint32 appearanceChecked = 0;
    uint32 appearanceMismatches = 0;
    for (Creature const* bot : _existingBots)
    {
        NpcBotAppearanceData const* appearance = SelectNpcBotAppearance(bot->GetEntry());
        if (!appearance)
            continue;

        ++appearanceChecked;
        NpcBotExtras const* extras = SelectNpcBotExtras(bot->GetEntry());
        CreatureModelInfo const* model = sObjectMgr->GetCreatureModelInfo(bot->GetNativeDisplayId());
        // A shapeshift can change the current display/gender without changing the native appearance.
        bool const unitGenderMismatch = bot->GetDisplayId() == bot->GetNativeDisplayId() &&
            bot->GetGender() != appearance->gender;
        if (!model || model->gender != appearance->gender || !extras ||
            bot->GetRace() != extras->race || unitGenderMismatch)
        {
            ++appearanceMismatches;
            BOT_LOG_ERROR("server.loading", "NPCBot appearance mismatch: entry {}, native display {}, "
                "model sex {}, assigned sex {}, unit race {}, assigned race {}",
                bot->GetEntry(), bot->GetNativeDisplayId(), model ? uint32(model->gender) : uint32(GENDER_NONE),
                uint32(appearance->gender), uint32(bot->GetRace()), extras ? uint32(extras->race) : 0u);
        }
    }
    BOT_LOG_INFO("server.loading", ">> NPCBot appearance audit: {} loaded bots checked, {} mismatches",
        appearanceChecked, appearanceMismatches);

    allBotsLoaded = true;
}

void BotDataMgr::LoadNpcBotGroupData()
{
    BOT_LOG_INFO("server.loading", "Loading NPCBot group members...");

    uint32 oldMSTime = getMSTime();

    CharacterDatabase.DirectExecute("DELETE FROM characters_npcbot_group_member WHERE guid NOT IN (SELECT guid FROM `groups`)");
    CharacterDatabase.DirectExecute("DELETE FROM characters_npcbot_group_member WHERE entry NOT IN (SELECT entry FROM characters_npcbot)");

    //                                                   0     1      2            3         4
    QueryResult result = CharacterDatabase.Query("SELECT guid, entry, memberFlags, subgroup, roles FROM characters_npcbot_group_member ORDER BY guid");
    if (!result)
    {
        BOT_LOG_INFO("server.loading", ">> Loaded 0 NPCBot group members. DB table `characters_npcbot_group_member` is empty!");
        return;
    }

    uint32 count = 0;
    do
    {
        Field* fields = result->Fetch();

        uint32 creature_id = fields[1].Get<uint32>();
        uint8 subgroup = fields[3].Get<uint8>();
        if (!SelectNpcBotExtras(creature_id))
        {
            BOT_LOG_WARN("server.loading", "Table `characters_npcbot_group_member` contains non-NPCBot creature {} which will not be loaded!", creature_id);
            continue;
        }

        if (Group* group = sGroupMgr->GetGroupByGUID(fields[0].Get<uint32>()))
        {
            group->LoadCreatureMemberFromDB(creature_id, fields[2].Get<uint8>(), subgroup, fields[4].Get<uint8>());
            const_cast<Creature*>(ASSERT_NOTNULL(BotDataMgr::FindBot(creature_id)))->SetBotGroup(group, subgroup);
        }
        else
            BOT_LOG_ERROR("misc", "BotDataMgr::LoadNpcBotGroupData: Consistency failed, can't find group (storage id: {})", fields[0].Get<uint32>());

        ++count;

    } while (result->NextRow());

    BOT_LOG_INFO("server.loading", ">> Loaded {} NPCBot group members in {} ms", count, GetMSTimeDiffToNow(oldMSTime));
}

void BotDataMgr::LoadNpcBotGearStorage()
{
    BOT_LOG_INFO("server.loading", "Loading NPCBot items storage...");

    uint32 oldMSTime = getMSTime();

    QueryResult result = CharacterDatabase.Query(
    //          0               1                   2         3            4           5         6                7                    8              9              10       11       12            13             14       15
        "SELECT ii.creatorGuid, ii.giftCreatorGuid, ii.count, ii.duration, ii.charges, ii.flags, ii.enchantments, ii.randomPropertyId, ii.durability, ii.playedTime, ii.text, ii.guid, ii.itemEntry, ii.owner_guid, gs.guid, gs.item_guid"
        " FROM  characters_npcbot_gear_storage gs JOIN item_instance ii ON gs.item_guid = ii.guid ORDER BY gs.guid, gs.item_guid");
    if (!result)
    {
        BOT_LOG_INFO("server.loading", ">> Loaded 0 NPCBot stored gear items. DB table `characters_npcbot_gear_storage` is empty!");
        return;
    }

    uint32 count = 0;
    std::set<uint32> player_guids;
    do
    {
        Field* fields = result->Fetch();

        uint32 item_id = fields[12].Get<uint32>();
        uint32 player_guidlow = fields[14].Get<uint32>();
        uint32 item_guidlow = fields[15].Get<uint32>();

        Item* item = new Item();
        ObjectGuid player_guid = ObjectGuid::Create<HighGuid::Player>(player_guidlow);
        ASSERT(item->LoadFromDB(item_guidlow, player_guid, fields, item_id), "LoadNpcBotGearStorage(): unable to load item {} id {}! Owner: {}", item_guidlow, item_id, player_guid.ToString().c_str());

        _botStoredGearMap[player_guid].insert(item);
        player_guids.insert(player_guidlow);
        ++count;

    } while (result->NextRow());

    BOT_LOG_INFO("server.loading", ">> Loaded {} NPCBot stored items for {} bot owners in {} ms", count, uint32(player_guids.size()), GetMSTimeDiffToNow(oldMSTime));
}

void BotDataMgr::LoadNpcBotGearSets()
{
    BOT_LOG_INFO("server.loading", "Loading NPCBot item sets...");

    uint32 oldMSTime = getMSTime();

    static auto MAKE_PAIR64 = [](uint32 l, uint32 h) { return uint64(l | (uint64(h) << 32)); };
    auto make_set_guid = [](uint32 plow, uint8 set_id) { return MAKE_PAIR64(plow, set_id); };
    auto unpack_set_guid = [](uint64 set_guid) { return std::tuple(PAIR64_LOPART(set_guid), (uint8)PAIR64_HIPART(set_guid)); };

    //                                                   0      1       2
    QueryResult result = CharacterDatabase.Query("SELECT owner, set_id, set_name FROM characters_npcbot_gear_set");
    if (!result)
    {
        BOT_LOG_INFO("server.loading", ">> Loaded 0 NPCBot item sets. DB table `characters_npcbot_gear_set` is empty!");
        return;
    }

    std::set<uint32> player_guids;
    std::set<uint64> set_guids;
    do
    {
        Field* fields = result->Fetch();

        uint32 player_guidlow = fields[0].Get<uint32>();
        uint8 set_id          = fields[1].Get<uint8>();
        std::string set_name  = fields[2].Get<std::string>();

        ObjectGuid player_guid = ObjectGuid::Create<HighGuid::Player>(player_guidlow);

        UpdateBotItemSet(player_guid, set_id, std::move(set_name));

        player_guids.insert(player_guidlow);
        set_guids.insert(make_set_guid(player_guidlow, set_id));

    } while (result->NextRow());

    //                                       0      1       2     3
    result = CharacterDatabase.Query("SELECT owner, set_id, slot, item_id FROM characters_npcbot_gear_set_item ORDER BY owner,set_id,slot");

    std::set<uint64> invalid_sets;
    if (!result)
        invalid_sets = set_guids; //full copy
    else
    {
        do
        {
            Field* fields = result->Fetch();

            uint32 player_guidlow = fields[0].Get<uint32>();
            uint8 set_id          = fields[1].Get<uint8>();
            uint8 slot            = fields[2].Get<uint8>();
            uint32 item_id        = fields[3].Get<uint32>();

            uint64 set_guid = make_set_guid(player_guidlow, set_id);

            if (!player_guids.contains(player_guidlow))
            {
                BOT_LOG_ERROR("server.loading", "Table `characters_npcbot_gear_set_item` contains values '{} {} {}' for non-existent player {}. Removing!",
                    uint32(set_id), uint32(slot), item_id, player_guidlow);
                invalid_sets.insert(set_guid);
                continue;
            }

            if (!set_guids.contains(set_guid))
            {
                BOT_LOG_ERROR("server.loading", "Table `characters_npcbot_gear_set_item` contains values '{} {}' for non-existent item set {} (player {}). Removing!",
                    uint32(slot), item_id, uint32(set_id), player_guidlow);
                invalid_sets.insert(set_guid);
                continue;
            }

            if (set_id >= MAX_BOT_EQUIPMENT_SETS)
            {
                BOT_LOG_ERROR("server.loading", "Table `characters_npcbot_gear_set_item` contains invalid set id {} (player {}). Removing!",
                    uint32(set_id), player_guidlow);
                invalid_sets.insert(set_guid);
                continue;
            }

            if (slot >= BOT_INVENTORY_SIZE)
            {
                BOT_LOG_ERROR("server.loading", "Table `characters_npcbot_gear_set_item` contains invalid slot {} for item set {} (player {}). Removing!",
                    uint32(slot), uint32(set_id), player_guidlow);
                invalid_sets.insert(set_guid);
                continue;
            }

            if (!sObjectMgr->GetItemTemplate(item_id))
            {
                BOT_LOG_ERROR("server.loading", "Table `characters_npcbot_gear_set_item` contains invalid item id {} in slot {} for item set {} (player {}). Removing!",
                    item_id, uint32(slot), uint32(set_id), player_guidlow);
                invalid_sets.insert(set_guid);
                continue;
            }

            ObjectGuid player_guid = ObjectGuid::Create<HighGuid::Player>(player_guidlow);

            UpdateBotItemSet(player_guid, set_id, slot, item_id);

        } while (result->NextRow());
    }

    if (!invalid_sets.empty())
    {
        CharacterDatabaseTransaction ctrans = CharacterDatabase.BeginTransaction();
        for (uint64 set_guid : invalid_sets)
        {
            set_guids.erase(set_guid);
            auto [player_guidlow, set_id] = unpack_set_guid(set_guid);
            ObjectGuid player_guid = ObjectGuid::Create<HighGuid::Player>(player_guidlow);
            _botStoredGearSetMap.at(player_guid).at(set_id).clear();
            ctrans->Append("DELETE FROM characters_npcbot_gear_set_item WHERE owner = {} and set_id = {}", player_guidlow, uint32(set_id));
        }

        std::set<ObjectGuid::LowType> invalid_players;
        for (auto const& [guid, itemsets] : _botStoredGearSetMap)
        {
            if (std::ranges::all_of(itemsets, [](NpcBotItemSet const& arr) { return arr.is_empty(); }))
            {
                invalid_players.insert(guid.GetCounter());
                ctrans->Append("DELETE FROM characters_npcbot_gear_set WHERE owner = {}", guid.GetCounter());
                ctrans->Append("DELETE FROM characters_npcbot_gear_set_item WHERE owner = {}", guid.GetCounter());
            }
        }
        CharacterDatabase.CommitTransaction(ctrans);

        for (ObjectGuid::LowType player_guidlow : invalid_players)
        {
            player_guids.erase(player_guidlow);
            _botStoredGearSetMap.erase(ObjectGuid::Create<HighGuid::Player>(player_guidlow));
        }
    }

    BOT_LOG_INFO("server.loading", ">> Loaded {} NPCBot item sets for {} bot owners in {} ms", uint32(set_guids.size()), uint32(player_guids.size()), GetMSTimeDiffToNow(oldMSTime));
}

void BotDataMgr::LoadNpcBotMgrData()
{
    BOT_LOG_INFO("server.loading", "Loading NPCBot managers data...");

    uint32 oldMSTime = getMSTime();

    //                                                   0      1            2            3                  4                  5                 6                  7
    QueryResult result = CharacterDatabase.Query("SELECT owner, dist_follow, dist_attack, attack_range_mode, attack_angle_mode, engage_delay_dps, engage_delay_heal, flags FROM characters_npcbot_settings");
    if (result)
    {
        do
        {
            Field* fields = result->Fetch();

            uint32 idx = 0;
            ObjectGuid player_guid = ObjectGuid::Create<HighGuid::Player>(fields[  idx].Get<uint32>());

            if (!sCharacterCache->HasCharacterCacheEntry(player_guid))
            {
                BOT_LOG_ERROR("server.loading", "Player {} found in table `characters_npcbot_settings` doesn't exist!", player_guid.GetCounter());
                BotDataMgr::RemoveNpcBotMgrDataFromDB(player_guid);
                continue;
            }

            uint8 dist_follow        = fields[++idx].Get<uint8>();
            uint8 dist_attack        = fields[++idx].Get<uint8>();
            uint8 attack_range_mode  = fields[++idx].Get<uint8>();
            uint8 attack_angle_mode  = fields[++idx].Get<uint8>();
            uint32 engage_delay_dps  = fields[++idx].Get<uint32>();
            uint32 engage_delay_heal = fields[++idx].Get<uint32>();
            uint32 flags             = fields[++idx].Get<uint32>();

            if (dist_follow > 100)
            {
                BOT_LOG_WARN("server.loading", "Bot follow distance has invalid value {} > 100 for player {}, reduced!", uint32(dist_follow), player_guid.GetCounter());
                dist_follow = 100;
            }
            if (dist_attack > 50)
            {
                BOT_LOG_WARN("server.loading", "Bot attack distance has invalid value {} > 50 for player {}, reduced!", uint32(dist_attack), player_guid.GetCounter());
                dist_attack = 50;
            }
            if (attack_range_mode > BOT_ATTACK_RANGE_END)
            {
                BOT_LOG_WARN("server.loading", "Bot attack range mode has invalid value {} for player {}, reset to default!", uint32(attack_range_mode), player_guid.GetCounter());
                attack_range_mode = BOT_ATTACK_RANGE_SHORT;
            }
            if (attack_angle_mode > BOT_ATTACK_ANGLE_END)
            {
                BOT_LOG_WARN("server.loading", "Bot attack angle mode has invalid value {} for player {}, reset to default!", uint32(attack_angle_mode), player_guid.GetCounter());
                attack_angle_mode = BOT_ATTACK_ANGLE_NORMAL;
            }
            if (engage_delay_dps > 10 * IN_MILLISECONDS)
            {
                BOT_LOG_WARN("server.loading", "Bot dps engage timer has invalid value {} for player {}, reduced!", engage_delay_dps, player_guid.GetCounter());
                engage_delay_dps = BotCfg::GetEngageDelayDPSDefault();
            }
            if (engage_delay_heal > 10 * IN_MILLISECONDS)
            {
                BOT_LOG_WARN("server.loading", "Bot heal engage timer has invalid value {} for player {}, reduced!", engage_delay_heal, player_guid.GetCounter());
                engage_delay_heal = BotCfg::GetEngageDelayHealDefault();
            }
            if (flags & ~NPCBOT_MGR_FLAG_MASK_ALL_ALLOWED)
            {
                BOT_LOG_WARN("server.loading", "Bot manager flags have invalid value {} for player {}, removing invalid flags!", flags, player_guid.GetCounter());
                flags &= NPCBOT_MGR_FLAG_MASK_ALL_ALLOWED;
            }

            _botMgrsData.emplace(std::piecewise_construct, std::forward_as_tuple(player_guid), std::forward_as_tuple(dist_follow, dist_attack, attack_range_mode, attack_angle_mode, engage_delay_dps, engage_delay_heal, flags));

        } while (result->NextRow());

        BOT_LOG_INFO("server.loading", ">> Loaded NPCBot manager data for {} bot owners in {} ms", uint32(_botMgrsData.size()), GetMSTimeDiffToNow(oldMSTime));
    }
    else
        BOT_LOG_INFO("server.loading", ">> Bot managers data is not loaded. Table `characters_npcbot_settings` is empty!");
}

void BotDataMgr::DeleteOldLogs()
{
    uint32 month_cutoff = static_cast<uint32>(GameTime::GetGameTime().count() - static_cast<time_t>(BOT_LOG_KEEP_DAYS) * DAY);
    CharacterDatabase.Execute("DELETE FROM `characters_npcbot_logs` WHERE timestamp IS NOT NULL AND timestamp < FROM_UNIXTIME({})", month_cutoff);
    BOT_LOG_INFO("server.loading", "Deleting NPCBot log entries older than {} days...", BOT_LOG_KEEP_DAYS);
}

void BotDataMgr::LoadWanderMap(bool reload, bool force_all_maps)
{
    using WanderNodeLink = WanderNode::WanderNodeLink;
    using SpawnMapEx = std::map<uint32, bool>;
    using SpawnVector = std::vector<WanderNode const*>;

    const std::array<uint32, 4> ALL_CONTINENT_MAPS = { 0u, 1u, 530u, 571u };

    if (WanderNode::GetAllWPsCount() > 0u)
    {
        if (!reload)
            return;

        WanderNode::RemoveAllWPs();
    }

    _wpMinSpawnLevelPerMapId.clear();
    _wpMaxSpawnLevelPerMapId.clear();

    uint32 botoldMSTime = getMSTime();

    BOT_LOG_INFO("server.loading", "Setting up wander map...");

    //                                             0  1     2 3 4 5 6      7      8        9        10    11   12
    QueryResult wres = WorldDatabase.Query("SELECT id,mapid,x,y,z,o,zoneId,areaId,minlevel,maxlevel,flags,name,links,minwaittime,maxwaittime,proximity FROM creature_template_npcbot_wander_nodes ORDER BY mapid,id");
    if (!wres)
    {
        BOT_LOG_FATAL("server.loading", "Failed to load wander points: table `creature_template_npcbot_wander_nodes` is empty!");
        ASSERT(false);
    }

    const uint32 maxof_minclasslvl_nr = GetMinLevelForBotClass(BOT_CLASS_DEATH_KNIGHT); // 55
    const uint32 maxof_minclasslvl_ex = GetMinLevelForBotClass(BOT_CLASS_DREADLORD); // 60

    std::unordered_map<uint32, std::pair<WanderNode*, std::vector<std::pair<std::string, std::string>>>> links_to_create;
    std::array<SpawnMapEx, 3> SpawnMapsEx{};
    SpawnVector all_spawn_nodes;
    all_spawn_nodes.reserve(wres->GetRowCount() >> 8);
    for (SpawnMapEx& smap : SpawnMapsEx)
        for (uint32 mapId : ALL_CONTINENT_MAPS)
            if (BotCfg::IsBotGenerationEnabledWorldMapId(mapId))
                smap.emplace(mapId, false);

    uint32 disabled_nodes = 0;
    do
    {
        Field* fields = wres->Fetch();
        uint32 index = 0;

        uint32 id             = fields[  index].Get<uint32>();
        uint32 mapId          = fields[++index].Get<uint16>();
        float x               = fields[++index].Get<float>();
        float y               = fields[++index].Get<float>();
        float z               = fields[++index].Get<float>();
        float o               = fields[++index].Get<float>();
        uint32 zoneId         = fields[++index].Get<uint32>();
        uint32 areaId         = fields[++index].Get<uint32>();
        uint8 minLevel        = fields[++index].Get<uint8>();
        uint8 maxLevel        = fields[++index].Get<uint8>();
        EnumFlag<BotWPFlags> flags = static_cast<BotWPFlags>(fields[++index].Get<uint32>());
        std::string name      = fields[++index].Get<std::string>();
        std::string_view lstr = fields[++index].Get<std::string_view>();
        uint32 minwaittime    = fields[++index].Get<uint32>();
        uint32 maxwaittime    = fields[++index].Get<uint32>();
        float proximity       = fields[++index].Get<float>();

        WanderNode::nextWPId = std::max<uint32>(WanderNode::nextWPId, id);

        MapEntry const* mapEntry = sMapStore.LookupEntry(mapId);
        if (!mapEntry)
        {
            BOT_LOG_ERROR("server.loading", "WP {} has invalid map id {}!", id, mapId);
            continue;
        }

        if (minLevel == 1u && maxLevel == DEFAULT_MAX_LEVEL)
            BOT_LOG_WARN("server.loading", "WP {} has no levels set.", id);

        if (!minLevel || !maxLevel || minLevel > DEFAULT_MAX_LEVEL || maxLevel > DEFAULT_MAX_LEVEL || minLevel > maxLevel)
        {
            BOT_LOG_WARN("server.loading", "WP {} has invalid levels min {} max {}! Setting to default...",
                id, uint32(minLevel), uint32(maxLevel));
            minLevel = 1;
            maxLevel = DEFAULT_MAX_LEVEL;
        }

        if (flags >= BotWPFlags::BOTWP_FLAG_END)
        {
            BOT_LOG_WARN("server.loading", "WP {} has invalid flags {}! Removing all invalid flags...", id, flags.AsUnderlyingType());
            flags &= BotWPFlags::BOTWP_FLAGS_ALL_VALID;
        }

        const auto nonbg_flags = BotWPFlags::BOTWP_FLAG_BG_FLAG_PICKUP_TARGET | BotWPFlags::BOTWP_FLAG_BG_FLAG_DELIVER_TARGET;
        if (flags.HasFlag(nonbg_flags) && !mapEntry->IsBattleground())
        {
            BOT_LOG_WARN("server.loading", "WP {} has BG-only flags {} for non-BG map {}! Removing...", id, (flags & nonbg_flags).AsUnderlyingType(), mapEntry->MapID);
            flags &= ~nonbg_flags;
        }

        const std::array conflicting_flags{
            std::pair{BotWPFlags::BOTWP_FLAG_ALLIANCE_ONLY, BotWPFlags::BOTWP_FLAG_HORDE_ONLY },
            std::pair{BotWPFlags::BOTWP_FLAG_CAN_BACKTRACK_FROM, BotWPFlags::BOTWP_FLAG_MOVEMENT_FORCE_JUMP_END },
            std::pair{BotWPFlags::BOTWP_FLAG_BG_MISC_OBJECTIVE_1, BotWPFlags::BOTWP_FLAG_BG_MISC_OBJECTIVE_2 },
            std::pair{BotWPFlags::BOTWP_FLAG_BG_OPTIONAL_PICKUP_1, BotWPFlags::BOTWP_FLAG_BG_OPTIONAL_PICKUP_2 },
            std::pair{BotWPFlags::BOTWP_FLAG_BG_OPTIONAL_PICKUP_1, BotWPFlags::BOTWP_FLAG_BG_OPTIONAL_PICKUP_3 },
            std::pair{BotWPFlags::BOTWP_FLAG_BG_OPTIONAL_PICKUP_1, BotWPFlags::BOTWP_FLAG_BG_OPTIONAL_PICKUP_4 },
            std::pair{BotWPFlags::BOTWP_FLAG_BG_OPTIONAL_PICKUP_1, BotWPFlags::BOTWP_FLAG_BG_OPTIONAL_PICKUP_5 },
            std::pair{BotWPFlags::BOTWP_FLAG_BG_OPTIONAL_PICKUP_2, BotWPFlags::BOTWP_FLAG_BG_OPTIONAL_PICKUP_3 },
            std::pair{BotWPFlags::BOTWP_FLAG_BG_OPTIONAL_PICKUP_2, BotWPFlags::BOTWP_FLAG_BG_OPTIONAL_PICKUP_4 },
            std::pair{BotWPFlags::BOTWP_FLAG_BG_OPTIONAL_PICKUP_2, BotWPFlags::BOTWP_FLAG_BG_OPTIONAL_PICKUP_5 },
            std::pair{BotWPFlags::BOTWP_FLAG_BG_OPTIONAL_PICKUP_3, BotWPFlags::BOTWP_FLAG_BG_OPTIONAL_PICKUP_4 },
            std::pair{BotWPFlags::BOTWP_FLAG_BG_OPTIONAL_PICKUP_3, BotWPFlags::BOTWP_FLAG_BG_OPTIONAL_PICKUP_5 },
            std::pair{BotWPFlags::BOTWP_FLAG_BG_OPTIONAL_PICKUP_4, BotWPFlags::BOTWP_FLAG_BG_OPTIONAL_PICKUP_5 },
        };
        for (std::pair<BotWPFlags, BotWPFlags> const& p : conflicting_flags)
        {
            const BotWPFlags cflags = p.first | p.second;
            if ((flags & cflags) == cflags)
            {
                BOT_LOG_WARN("server.loading", "WP {} has conflicting flags {}+{}! Removing both...", id, AsUnderlyingType(p.first), AsUnderlyingType(p.second));
                flags &= ~cflags;
            }
        }

        if (!force_all_maps && mapEntry->IsContinent() && !BotCfg::IsBotGenerationEnabledWorldMapId(mapId))
        {
            ++disabled_nodes;
            continue;
        }

        WanderNode* wp = new WanderNode(id, mapId, x, y, z, o, zoneId, areaId, std::move(name));
        wp->SetLevels(minLevel, maxLevel);
        wp->SetFlags(BotWPFlags(flags));
        wp->SetWaitTime(minwaittime, maxwaittime);
        wp->SetProximity(proximity);

        if (wp->HasFlag(BotWPFlags::BOTWP_FLAG_SPAWN) && !lstr.empty())
        {
            all_spawn_nodes.push_back(wp);

            if (!wp->HasFlag(BotWPFlags::BOTWP_FLAG_ALLIANCE_OR_HORDE_ONLY) && wp->GetLevels().second <= 10)
                BOT_LOG_WARN("server.loading", "WP {} is a start location but has no HORDE or ALLIANCE flag assigned! Only Neutral bots will spawn there!", id);
        }

        if (lstr.empty())
        {
            BOT_LOG_ERROR("server.loading", "WP {} has no links!", id);
            continue;
        }
        std::vector<std::string_view> tok = Bcore::Tokenize(lstr, ' ', false);
        for (std::vector<std::string_view>::size_type i = 0; i != tok.size(); ++i)
        {
            std::vector<std::string_view> link_str = Bcore::Tokenize(tok[i], ':', false);
            ASSERT(link_str.size() == 2u, "Invalid links_str format: '{}'", std::string(tok[i].data(), tok[i].length()).c_str());
            ASSERT(link_str[0].find(" ") == std::string_view::npos);
            ASSERT(link_str[1].find(" ") == std::string_view::npos);
            ASSERT(Bcore::StringTo<uint32>(link_str[0]) != std::nullopt, "Invalid links_str format: '{}'", std::string(tok[i].data(), tok[i].length()).c_str());
            ASSERT(Bcore::StringTo<uint32>(link_str[1]) != std::nullopt, "Invalid links_str format: '{}'", std::string(tok[i].data(), tok[i].length()).c_str());

            std::pair<std::string, std::string> tok_pair = { std::string(link_str[0].data(), link_str[0].length()), std::string(link_str[1].data(), link_str[1].length()) };
            auto lit = links_to_create.find(id);
            if (lit == links_to_create.cend())
                links_to_create[id] = { wp, {std::move(tok_pair)} };
            else
                lit->second.second.push_back(std::move(tok_pair));
        }

    } while (wres->NextRow());

    auto& [spawn_node_exists_a, spawn_node_exists_h, spawn_node_exists_n] = SpawnMapsEx;
    for (WanderNode const* wp : all_spawn_nodes)
    {
        uint32 mapId = wp->GetMapId();
        auto [minLevel, maxLevel] = wp->GetLevels();

        spawn_node_exists_a[mapId] |= (maxLevel >= maxof_minclasslvl_nr && bot_ai::IsWanderNodeAvailableForBotFaction(wp, FACTION_TEMPLATE_ALLIANCE_DEFAULT, false, true));
        spawn_node_exists_h[mapId] |= (maxLevel >= maxof_minclasslvl_nr && bot_ai::IsWanderNodeAvailableForBotFaction(wp, FACTION_TEMPLATE_HORDE_DEFAULT, false, true));
        spawn_node_exists_n[mapId] |= (maxLevel >= maxof_minclasslvl_ex && bot_ai::IsWanderNodeAvailableForBotFaction(wp, FACTION_TEMPLATE_NEUTRAL_HOSTILE, false, true));

        decltype(_wpMinSpawnLevelPerMapId)::const_iterator mincit = _wpMinSpawnLevelPerMapId.find(mapId);
        _wpMinSpawnLevelPerMapId[mapId] = std::min<uint8>((mincit != _wpMinSpawnLevelPerMapId.cend()) ? mincit->second : uint8(DEFAULT_MAX_LEVEL), minLevel);
        decltype(_wpMaxSpawnLevelPerMapId)::const_iterator maxcit = _wpMaxSpawnLevelPerMapId.find(mapId);
        _wpMaxSpawnLevelPerMapId[mapId] = std::max<uint8>((maxcit != _wpMaxSpawnLevelPerMapId.cend()) ? maxcit->second : 1u, maxLevel);
    }

    bool spawn_node_minclasslvl_exists_all = true;
    for (auto [map_id, exists] : spawn_node_exists_a) //copying 8 bytes
    {
        if (!exists)
        {
            BOT_LOG_FATAL("server.loading", "No valid Alliance spawn node for at least level {} on map {}! Spawning wandering bots is impossible! Aborting.",
                maxof_minclasslvl_nr, map_id);
            spawn_node_minclasslvl_exists_all = false;
        }
    }
    for (auto [map_id, exists] : spawn_node_exists_h) //copying 8 bytes
    {
        if (!exists)
        {
            BOT_LOG_FATAL("server.loading", "No valid Horde spawn node for at least level {} on map {}! Spawning wandering bots is impossible! Aborting.",
                maxof_minclasslvl_nr, map_id);
            spawn_node_minclasslvl_exists_all = false;
        }
    }
    for (auto [map_id, exists] : spawn_node_exists_n) //copying 8 bytes
    {
        if (!exists)
        {
            if (sMapStore.LookupEntry(map_id)->IsBattlegroundOrArena())
                BOT_LOG_INFO("server.loading", "No valid Neutral spawn node for at least level {} on non-continent map {}.", maxof_minclasslvl_ex, map_id);
            else
            {
                BOT_LOG_FATAL("server.loading", "No valid Neutral spawn node for at least level {} on map {}! Spawning wandering bots is impossible! Aborting.",
                    maxof_minclasslvl_ex, map_id);
                spawn_node_minclasslvl_exists_all = false;
            }
        }
    }
    if (!spawn_node_minclasslvl_exists_all)
        ABORT();

    const uint8 TEAMS_COUNT = TEAM_NEUTRAL + 1;
    std::array team_strs{ "Alliance"sv, "Horde"sv, "Neutral"sv };
    std::array<bool, DEFAULT_MAX_LEVEL> spawn_node_levels[TEAMS_COUNT]{ { false } };
    uint8 min_spawn_level = DEFAULT_MAX_LEVEL;
    uint8 max_spawn_level = 0;
    for (WanderNode const* wp : all_spawn_nodes)
    {
        if (sMapStore.LookupEntry(wp->GetMapId())->IsContinent() && BotCfg::IsBotGenerationEnabledWorldMapId(wp->GetMapId()))
        {
            auto [minLevel, maxLevel] = wp->GetLevels();
            min_spawn_level = std::min<uint32>(min_spawn_level, minLevel);
            max_spawn_level = std::max<uint32>(max_spawn_level, maxLevel);
        }
    }
    for (WanderNode const* wp : all_spawn_nodes)
    {
        if (sMapStore.LookupEntry(wp->GetMapId())->IsContinent())
        {
            auto [minLevel, maxLevel] = wp->GetLevels();
            minLevel = std::max<uint8>(minLevel, 1);
            maxLevel = std::min<uint8>(maxLevel, max_spawn_level);
            for (uint8 k = 0; k < TEAMS_COUNT; ++k)
            {
                if ((k == 0 && bot_ai::IsWanderNodeAvailableForBotFaction(wp, FACTION_TEMPLATE_ALLIANCE_DEFAULT, false, true)) ||
                    (k == 1 && bot_ai::IsWanderNodeAvailableForBotFaction(wp, FACTION_TEMPLATE_HORDE_DEFAULT, false, true)) ||
                    (k == 2 && bot_ai::IsWanderNodeAvailableForBotFaction(wp, FACTION_TEMPLATE_NEUTRAL_HOSTILE, false, true)))
                {
                    for (size_t i = minLevel; i <= maxLevel; ++i)
                        spawn_node_levels[k][i - 1] = true;
                }
            }
        }
    }
    for (uint8 k = 0; k < TEAMS_COUNT; ++k)
    {
        auto const& vec = spawn_node_levels[k];
        for (size_t i = min_spawn_level; i <= max_spawn_level; ++i)
        {
            if (vec[i - 1] == false)
                BOT_LOG_ERROR("server.loading", "No {} spawn node found for level {}! Wandering bots may cause a crash!", team_strs[k], i);
        }
    }

    float mindist = 50000.f;
    float maxdist = 0.f;
    for (auto const& vt : links_to_create)
    {
        for (auto const& p : vt.second.second)
        {
            uint32 lid = *Bcore::StringTo<uint32>(p.first);
            uint32 lweight = *Bcore::StringTo<uint32>(p.second);

            if (lweight >= 1000)
                BOT_LOG_WARN("server.loading", "WP {} has link {} with suspicious weight of {}, error?", vt.first, lid, lweight);

            if (lid == vt.first)
            {
                BOT_LOG_ERROR("server.loading", "WP {} has link {} which links to itself! Skipped.", vt.first, lid);
                continue;
            }

            WanderNode* lwp = WanderNode::FindInAllWPs(lid);
            if (!lwp)
            {
                BOT_LOG_ERROR("server.loading", "WP {} has link {} which does not exist!", vt.first, lid);
                continue;
            }
            if (lwp->GetMapId() != vt.second.first->GetMapId())
            {
                BOT_LOG_ERROR("server.loading", "WP {} map {} has link {} ON A DIFFERENT MAP {}!", vt.first, vt.second.first->GetMapId(), lid, lwp->GetMapId());
                continue;
            }

            bool is_continent = sMapStore.LookupEntry(vt.second.first->GetMapId())->IsContinent();
            float lwpdist2d = vt.second.first->GetExactDist2d(lwp);
            if (lwpdist2d > MAX_WANDER_NODE_DISTANCE)
                BOT_LOG_WARN("server.loading", "Warning! Link distance between WP {} and {} is too great ({})", vt.first, lid, lwpdist2d);
            if (lwpdist2d < MIN_WANDER_NODE_DISTANCE && is_continent)
                BOT_LOG_WARN("server.loading", "Warning! Link distance between WP {} and {} is low ({})", vt.first, lid, lwpdist2d);

            WanderNodeLink newlink{ .wp = lwp, .weight = lweight };
            vt.second.first->Link(std::move(newlink));

            if (is_continent)
            {
                float dist2d = vt.second.first->GetExactDist2d(lwp);
                if (dist2d < mindist)
                    mindist = dist2d;
                if (dist2d > maxdist)
                    maxdist = dist2d;
            }
        }

        if (uint32 avg_weight = vt.second.first->GetAverageLinkWeight())
        {
            for (WanderNodeLink const& wpl : vt.second.first->GetLinks())
            {
                if (wpl.weight == 0)
                    BOT_LOG_WARN("server.loading", "WP {} has link {} with weight of 0 (average {})! Link will be inaccessible!", vt.first, wpl.Id(), avg_weight);
                else if (float(wpl.weight) < avg_weight / 100.f)
                    BOT_LOG_WARN("server.loading", "WP {} has link {} with weight of {} below 1% average ({}), error?", vt.first, wpl.Id(), wpl.weight, avg_weight);
            }
        }
    }

    std::set<WanderNode const*> tops;
    WanderNode::DoForAllWPs([&](WanderNode const* wp) {
        auto const& wplinks = wp->GetLinks();
        if (!tops.contains(wp) && wplinks.size() == 1u)
        {
            BOT_LOG_DEBUG("server.loading", "Node {} ('{}') has single connection!", wp->GetWPId(), wp->GetName().c_str());
            WanderNode const* tn = wplinks.begin()->wp;
            WanderNode const* prev = nullptr;
            std::vector<WanderNode const*> sc_chain;
            sc_chain.push_back(wp);
            tops.emplace(wp);
            while (tn != wp)
            {
                auto const& tnlinks = tn->GetLinks();
                if (tnlinks.size() != 2u || !tn->HasLink(prev ? prev : wp))
                {
                    sc_chain.push_back(tn);
                    break;
                }
                prev = sc_chain.back();
                sc_chain.push_back(tn);
                tn = std::ranges::find_if_not(tnlinks, [=](std::remove_cvref_t<decltype(tnlinks)>::value_type const& lwp) { return lwp.wp == prev; })->wp;
            }
            if (sc_chain.back()->GetLinks().size() == 1u && prev && sc_chain.back()->GetLinks().front().wp == prev)
            {
                BOT_LOG_DEBUG("server.loading", "Node {} ('{}') has single connection!", tn->GetWPId(), tn->GetName().c_str());
                tops.emplace(sc_chain.back());
                std::ostringstream ss;
                ss << "Node " << (sc_chain.size() == 2u ? "pair " : "chain ");
                for (std::size_t i{}; i < sc_chain.size(); ++i)
                {
                    ss << sc_chain[i]->GetWPId();
                    if (i < sc_chain.size() - 1u)
                        ss << '-';
                }
                ss << " is isolated!";
                BOT_LOG_INFO("server.loading", "{}", ss.str());
            }
        }
    });

    BOT_LOG_INFO("server.loading", ">> Loaded {} bot wander nodes ({} disabled) on {} maps (total {} tops) in {} ms",
        uint32(WanderNode::GetAllWPsCount()), disabled_nodes, uint32(WanderNode::GetWPMapsCount()), uint32(tops.size()), GetMSTimeDiffToNow(botoldMSTime));
}

void BotDataMgr::GenerateWanderingBots()
{
    const uint32 wandering_bots_desired = BotCfg::GetDesiredWanderingBotsCount();

    if (wandering_bots_desired == 0)
        return;

    BOT_LOG_INFO("server.loading", "Spawning wandering bots...");

    uint32 oldMSTime = getMSTime();

    uint32 maxbots = sBotGen->GetSpareBotsCount();
    uint32 enabledbots = sBotGen->GetEnabledBotsCount();

    if (maxbots < wandering_bots_desired)
    {
        BOT_LOG_FATAL("server.loading", "Only {} out of {} bots of enabled classes aren't spawned. Desired amount of wandering bots ({}) cannot be created. Aborting!",
            maxbots, enabledbots, wandering_bots_desired);
        ASSERT(false);
    }

    uint32 spawned_count = 0;
    if (!sBotGen->GenerateWanderingBotsToSpawn(wandering_bots_desired, -1, -1, false, nullptr, nullptr, spawned_count))
    {
        BOT_LOG_FATAL("server.loading", "Failed to spawn all {} bots ({} succeeded)!", wandering_bots_desired, spawned_count);
        ASSERT(false);
    }

    BOT_LOG_INFO("server.loading", ">> Set up spawning of {} wandering bots in {} ms", spawned_count, GetMSTimeDiffToNow(oldMSTime));
}

void BotDataMgr::GenerateDungeonBots(Player const* leader, Group const* group, Map const* map)
{
    using enum lfg::LfgRoles;
    using roles_arr = std::array<uint8, 3>;

    if (!BotCfg::IsNpcBotModEnabled() || !BotCfg::IsNpcBotDungeonFinderBotGenerationEnabled())
        return;

    if (!group->isLFGGroup())
        return;

    const uint32 members_count = group->GetMembersCount();
    if (members_count >= MAXGROUPSIZE)
        return;

    const uint32 bots_to_generate_count = static_cast<uint32>(MAXGROUPSIZE) - members_count;

    BOT_LOG_INFO("npcbots", "DungeonBots: player: {} ({}), map '{}', group size: {}, bots to generate: {}",
        leader->GetName(), leader->GetGUID().GetCounter(), map->GetId(), members_count, bots_to_generate_count);

    roles_arr existing_roles{};
    auto collect_existing_roles = [&existing_roles](ObjectGuid guid) {
        const uint8 roles = sLFGMgr->GetRoles(guid);
        if ((roles & PLAYER_ROLE_TANK) && existing_roles[0] < 1)
            existing_roles[0]++;
        else if ((roles & PLAYER_ROLE_HEALER) && existing_roles[1] < 1)
            existing_roles[1]++;
        else if (existing_roles[2] < 3)
            existing_roles[2]++;
    };
    for (GroupReference const* itr = group->GetFirstMember(); itr != nullptr; itr = itr->next())
        if (Player const* gplayer = itr->GetSource())
            collect_existing_roles(gplayer->GetGUID());
    for (GroupBotReference const* itr = group->GetFirstBotMember(); itr != nullptr; itr = itr->next())
        if (Creature const* gbot = itr->GetSource())
            collect_existing_roles(gbot->GetGUID());

    BOT_LOG_INFO("npcbots", "DungeonBots: existing roles: [{}, {}, {}]", uint32(existing_roles[0]), uint32(existing_roles[1]), uint32(existing_roles[2]));

    roles_arr desired_roles{ 1, 1, 3 };
    for (auto i : NPCBots::index_array<std::size_t, std::size(existing_roles)>)
        desired_roles[i] -= existing_roles[i];

    BOT_LOG_INFO("npcbots", "DungeonBots: desired roles: [{}, {}, {}]", uint32(desired_roles[0]), uint32(desired_roles[1]), uint32(desired_roles[2]));

    if (!sBotGen->GenerateDungeonBotsToSpawn(leader, bots_to_generate_count, std::move(desired_roles)))
        BOT_LOG_WARN("npcbots", "DungeonBots: Failed to spawn {} bots", bots_to_generate_count);
}

bool BotDataMgr::GenerateBattlegroundBots(Player const* groupLeader, [[maybe_unused]] Group const* group, BattlegroundQueue* queue, PvPDifficultyEntry const* bracketEntry, GroupQueueInfo const* gqinfo)
{
    if (!BotCfg::IsBotGenerationEnabledBGs())
        return true;

    BattlegroundTypeId bgTypeId = gqinfo->BgTypeId;
    uint8 atype = gqinfo->ArenaType;
    uint32 ammr = gqinfo->ArenaMatchmakerRating;
    BattlegroundBracketId bracketId = bracketEntry->GetBracketId();
    BattlegroundQueueTypeId bgqTypeId = sBattlegroundMgr->BGQueueTypeId(bgTypeId, atype);

    uint32 tarteamplayers = BotCfg::GetBGTargetTeamPlayersCount(bgTypeId);

    if (tarteamplayers == 0)
    {
        BOT_LOG_INFO("npcbots", "[Disabled] BG {} wandering bots generation is disabled (not implemented?)", uint32(bgTypeId));
        return true;
    }

    //find running BG
    auto const& all_bgs = sBattlegroundMgr->GetBgDataStore();
    for (auto const& [bg_type_id, bg_data] : all_bgs)
    {
        if (bg_type_id == bgTypeId)
        {
            for (auto const& [_, bg_ptr] : bg_data._Battlegrounds)
            {
                Battleground const* real_bg = bg_ptr;
                if (real_bg->GetInstanceID() != 0 && real_bg->GetBracketId() == bracketId && real_bg->GetStatus() < STATUS_WAIT_LEAVE && real_bg->HasFreeSlots())
                {
                    if (real_bg->GetFreeSlotsForTeam(groupLeader->GetTeamId()) < gqinfo->Players.size())
                    {
                        BOT_LOG_INFO("npcbots", "[Already running 1] Found running non-full BG {} instance {}. Not generating bots: queuing group or player (leader {}) CANNOT join existing BG, prevent borrowing bots",
                            uint32(bgTypeId), real_bg->GetInstanceID(), groupLeader->GetGUID().GetCounter());
                    }
                    else
                    {
                        BOT_LOG_INFO("npcbots", "[Already running 2] Found running non-full BG {} instance {}. Not generating bots: queuing group or player (leader {}) CAN join existing BG",
                            uint32(bgTypeId), real_bg->GetInstanceID(), groupLeader->GetGUID().GetCounter());
                    }
                    return true;
                }
            }
        }
    }

    Battleground const* bg_template = sBattlegroundMgr->GetBattlegroundTemplate(bgTypeId);

    if (!bg_template)
        return false;

    uint32 minteamplayers = bg_template->GetMinPlayersPerTeam();
    uint32 maxteamplayers = bg_template->GetMaxPlayersPerTeam();

    uint32 normalCount = tarteamplayers;
    RoundToInterval(normalCount, minteamplayers, maxteamplayers);
    if (tarteamplayers != normalCount)
    {
        BOT_LOG_ERROR("npcbots", "NpcBot.WanderingBots.BG.TargetTeamPlayersCount value {} for BG {} '{}' is out of bounds ({}-{})! Normalized to {}!",
            tarteamplayers, uint32(bgTypeId), bg_template->GetName(), minteamplayers, maxteamplayers, normalCount);
        tarteamplayers = normalCount;
    }

    uint32 queued_players_a = 0;
    uint32 queued_players_h = 0;
    for (uint8 i = 0; i < BG_QUEUE_CFBG; ++i)
    {
        for (GroupQueueInfo const* qgr : queue->m_QueuedGroups[bracketId][i])
        {
            if (qgr->teamId == TEAM_ALLIANCE)
                queued_players_a += qgr->Players.size();
            else
                queued_players_h += qgr->Players.size();
        }
    }

    uint32 needed_bots_count_a = (queued_players_a < tarteamplayers) ? (tarteamplayers - queued_players_a) : 0;
    uint32 needed_bots_count_h = (queued_players_h < tarteamplayers) ? (tarteamplayers - queued_players_h) : 0;

    ASSERT(needed_bots_count_a <= maxteamplayers);
    ASSERT(needed_bots_count_h <= maxteamplayers);

    if (needed_bots_count_a + needed_bots_count_h == 0)
    {
        BOT_LOG_INFO("npcbots", "[No bots required] Failed to generate bots for BG {} inited by player {} ({})",
            uint32(bgTypeId), groupLeader->GetName().c_str(), groupLeader->GetGUID().GetCounter());
        return true;
    }

    uint32 spare_bots_a = sBotGen->GetSpareBotsCount(TEAM_ALLIANCE);
    uint32 spare_bots_h = sBotGen->GetSpareBotsCount(TEAM_HORDE);

    if (queued_players_a + spare_bots_a < minteamplayers)
    {
        BOT_LOG_INFO("npcbots", "[Not enough A bots] Failed to generate bots for BG {} inited by player {} ({})",
            uint32(bgTypeId), groupLeader->GetName().c_str(), groupLeader->GetGUID().GetCounter());
        return false;
    }
    if (queued_players_h + spare_bots_h < minteamplayers)
    {
        BOT_LOG_INFO("npcbots", "[Not enough H bots] Failed to generate bots for BG {} inited by player {} ({})",
            uint32(bgTypeId), groupLeader->GetName().c_str(), groupLeader->GetGUID().GetCounter());
        return false;
    }

    needed_bots_count_a = std::min<uint32>(needed_bots_count_a, spare_bots_a);
    needed_bots_count_h = std::min<uint32>(needed_bots_count_h, spare_bots_h);

    uint32 spawned_a = 0;
    uint32 spawned_h = 0;
    std::array<NpcBotRegistry, 2> spawned_bots;
    auto& [spawned_bots_a, spawned_bots_h] = spawned_bots;

    if (needed_bots_count_a)
    {
        if (!sBotGen->GenerateWanderingBotsToSpawn(needed_bots_count_a, bg_template->GetMapId(), ALLIANCE, true, bracketEntry, &spawned_bots_a, spawned_a))
        {
            BOT_LOG_WARN("npcbots", "Failed to spawn {} ALLIANCE bots for BG {} '{}' queued A {} H {} req A {} H {} spare {}",
                needed_bots_count_a, uint32(bg_template->GetBgTypeID()), bg_template->GetName().c_str(),
                queued_players_a, queued_players_h, needed_bots_count_a, needed_bots_count_h, spare_bots_a);
            for (NpcBotRegistry const& registry1 : spawned_bots)
                for (Creature const* bot : registry1)
                    DespawnWandererBot(bot->GetEntry());
            return false;
        }
    }
    if (needed_bots_count_h)
    {
        if (!sBotGen->GenerateWanderingBotsToSpawn(needed_bots_count_h, bg_template->GetMapId(), HORDE, true, bracketEntry, &spawned_bots_h, spawned_h))
        {
            BOT_LOG_WARN("npcbots", "Failed to spawn {} HORDE bots for BG {} '{}' queued A {} H {} req A {} H {} spare {}",
                needed_bots_count_h, uint32(bg_template->GetBgTypeID()), bg_template->GetName().c_str(),
                queued_players_a, queued_players_h, needed_bots_count_a, needed_bots_count_h, spare_bots_h);
            for (NpcBotRegistry const& registry2 : spawned_bots)
                for (Creature const* bot : registry2)
                    DespawnWandererBot(bot->GetEntry());
            return false;
        }
    }

    ASSERT(uint32(spawned_bots_a.size()) == needed_bots_count_a);
    ASSERT(uint32(spawned_bots_h.size()) == needed_bots_count_h);

    botBGJoinEvents[groupLeader->GetGUID()].AddEventAtOffset([ammr = ammr, atype = atype, bgqTypeId = bgqTypeId, bgTypeId = bgTypeId, bracketId = bracketId]() {
        sBattlegroundMgr->ScheduleQueueUpdate(ammr, atype, bgqTypeId, bgTypeId, bracketId);
    }, Seconds(2));

    uint8 maxlevel = BotCfg::IsBotLevelCappedByConfigBGFirstPlayer() ? groupLeader->GetLevel() : 0;
    for (NpcBotRegistry const& registry3 : spawned_bots)
    {
        uint32 seconds_delay = 5;
        for (Creature const* bot : registry3)
        {
            bot->GetBotAI()->SetBotCommandState(BOT_COMMAND_STAY);
            bot->GetBotAI()->canUpdate = false;

            const_cast<Creature*>(bot)->SetPvP(true);
            if (maxlevel && bot->GetLevel() > maxlevel)
                const_cast<Creature*>(bot)->SetLevel(maxlevel);
            queue->AddBotAsGroup(bot->GetGUID(), GetTeamIdForFaction(bot->GetFaction()),
                bgTypeId, bracketEntry, atype, false, gqinfo->ArenaTeamRating, ammr);

            seconds_delay = std::min<uint32>(uint32(MINUTE * 2), seconds_delay + std::max<uint32>(1u, uint32((MINUTE / 2) / std::max<uint32>(needed_bots_count_a, needed_bots_count_h))));

            BotBattlegroundEnterEvent* bbe = new BotBattlegroundEnterEvent(groupLeader->GetGUID(), bot->GetGUID(), bgqTypeId, bgTypeId,
                botBGJoinEvents[groupLeader->GetGUID()].CalculateTime(Milliseconds(uint32(INVITE_ACCEPT_WAIT_TIME) + uint32(BG_START_DELAY_2M)).count()));
            botBGJoinEvents[groupLeader->GetGUID()].AddEventAtOffset(bbe, Seconds(seconds_delay));
        }
    }

    return true;
}

bool BotDataMgr::GenerateRatedArenaOpponentBots(Player const* groupLeader, BattlegroundQueue* queue, PvPDifficultyEntry const* bracketEntry, GroupQueueInfo const* playerQueueInfo)
{
    if (!groupLeader || !queue || !bracketEntry || !playerQueueInfo || !playerQueueInfo->IsRated || playerQueueInfo->IsNpcBotRatedArenaProxy)
        return false;

    uint8 arenaType = playerQueueInfo->ArenaType;
    if (arenaType != ARENA_TYPE_2v2 && arenaType != ARENA_TYPE_3v3 && arenaType != ARENA_TYPE_5v5)
        return false;

    BattlegroundTypeId bgTypeId = playerQueueInfo->BgTypeId;
    Battleground const* arenaTemplate = sBattlegroundMgr->GetBattlegroundTemplate(bgTypeId);
    if (!arenaTemplate || !arenaTemplate->isArena())
        return false;

    TeamId playerTeam = playerQueueInfo->teamId;
    if (playerTeam >= TEAM_NEUTRAL)
        playerTeam = groupLeader->GetTeamId();

    TeamId opponentTeam = playerTeam == TEAM_ALLIANCE ? TEAM_HORDE : TEAM_ALLIANCE;
    int32 opponentFaction = opponentTeam == TEAM_ALLIANCE ? ALLIANCE : HORDE;

    uint32 minRating = std::clamp<uint32>(sConfigMgr->GetOption<uint32>("NpcBot.RatedArena.OpponentBots.MinRating", 0), 0, 10000);
    uint32 maxRating = std::clamp<uint32>(sConfigMgr->GetOption<uint32>("NpcBot.RatedArena.OpponentBots.MaxRating", 3000), 0, 10000);
    if (maxRating < minRating)
        std::swap(minRating, maxRating);

    uint32 leaderRating = GetRatedArenaOpponentLeaderRating(groupLeader, arenaType, playerQueueInfo->ArenaTeamRating);
    uint32 referenceRating = leaderRating;
    uint32 gearRating = leaderRating;
    uint32 ratingSpread = std::clamp<uint32>(sConfigMgr->GetOption<uint32>("NpcBot.RatedArena.OpponentBots.RatingSpread", 150), 0, 5000);
    uint32 lowRating = referenceRating > ratingSpread ? referenceRating - ratingSpread : 0;
    uint32 highRating = referenceRating + ratingSpread;
    lowRating = std::max(lowRating, minRating);
    highRating = std::min(highRating, maxRating);

    uint32 botRating = lowRating <= highRating ? urand(lowRating, highRating) : std::clamp(referenceRating, minRating, maxRating);
    if (!botRating)
        botRating = 1;

    // Matchmaking must mirror the waiting team; gear/proxy team rating can still scale from the leader rating.
    uint32 proxyMatchmakerRating = playerQueueInfo->ArenaMatchmakerRating;

    uint8 bracketMinLevel = uint8(std::min<uint32>(bracketEntry->minLevel, DEFAULT_MAX_LEVEL));
    uint8 bracketMaxLevel = uint8(std::min<uint32>(bracketEntry->maxLevel, DEFAULT_MAX_LEVEL));
    if (bracketMaxLevel < bracketMinLevel)
        std::swap(bracketMinLevel, bracketMaxLevel);

    uint8 opponentLevel = std::clamp<uint8>(groupLeader->GetLevel(), bracketMinLevel, bracketMaxLevel);
    RatedArenaOpponentGearBand opponentGearBand = GetRatedArenaOpponentGearBand(gearRating, bracketEntry);

    NpcBotRegistry spawnedBots;
    uint32 spawned = 0;
    if (!sBotGen->GenerateWanderingBotsToSpawn(arenaType, -1, opponentFaction, true, bracketEntry, &spawnedBots, spawned, opponentGearBand.minItemLevel, opponentGearBand.maxItemLevel, opponentLevel) ||
        spawned != arenaType || spawnedBots.size() != arenaType)
    {
        for (Creature const* bot : spawnedBots)
            DespawnWandererBot(bot->GetEntry());

        BOT_LOG_WARN("npcbots", "RatedArena: failed to spawn {} opponent bots for leader {} bracket {} team {}",
            uint32(arenaType), groupLeader->GetGUID().GetCounter(), uint32(bracketEntry->GetBracketId()), uint32(opponentTeam));
        return false;
    }

    std::vector<ObjectGuid> botGuids;
    botGuids.reserve(spawnedBots.size());

    for (Creature const* bot : spawnedBots)
    {
        bot_ai* ai = bot->GetBotAI();
        if (!ai)
            continue;

        ai->SetBotCommandState(BOT_COMMAND_STAY);
        ai->canUpdate = false;

        Creature* mutableBot = const_cast<Creature*>(bot);
        mutableBot->SetPvP(true);
        if (mutableBot->GetLevel() != opponentLevel)
            mutableBot->SetLevel(opponentLevel);

        botGuids.push_back(bot->GetGUID());
    }

    if (botGuids.size() != arenaType)
    {
        for (Creature const* bot : spawnedBots)
            DespawnWandererBot(bot->GetEntry());
        return false;
    }

    ArenaTeam* proxyTeam = new ArenaTeam();
    proxyTeam->CreateNpcBotProxyArenaTeam(arenaType, "NPCBot Arena Team", botRating);
    sArenaTeamMgr->AddArenaTeam(proxyTeam);

    BattlegroundQueueTypeId bgQueueTypeId = sBattlegroundMgr->BGQueueTypeId(bgTypeId, arenaType);
    GroupQueueInfo* botGroup = queue->AddBotsAsGroup(botGuids, opponentTeam, bgTypeId, bracketEntry, arenaType, true,
        botRating, proxyMatchmakerRating, proxyTeam->GetId(), 0, true);

    botBGJoinEvents[groupLeader->GetGUID()].AddEventAtOffset([proxyMatchmakerRating = proxyMatchmakerRating, arenaType = arenaType, bgQueueTypeId = bgQueueTypeId, bgTypeId = bgTypeId, bracketId = bracketEntry->GetBracketId()]()
    {
        sBattlegroundMgr->ScheduleQueueUpdate(proxyMatchmakerRating, arenaType, bgQueueTypeId, bgTypeId, bracketId);
    }, Seconds(1));

    uint32 delaySeconds = 5;
    for (ObjectGuid const& botGuid : botGuids)
    {
        BotBattlegroundEnterEvent* event = new BotBattlegroundEnterEvent(groupLeader->GetGUID(), botGuid, bgQueueTypeId, bgTypeId,
            botBGJoinEvents[groupLeader->GetGUID()].CalculateTime(Milliseconds(uint32(INVITE_ACCEPT_WAIT_TIME) + uint32(BG_START_DELAY_2M)).count()));
        botBGJoinEvents[groupLeader->GetGUID()].AddEventAtOffset(event, Seconds(delaySeconds));
        delaySeconds += 1;
    }

    BOT_LOG_INFO("npcbots", "RatedArena: queued {} opponent NPCBots for leader {} arenaType {} team {} proxyTeam {} rating {} mmr {} level {} leaderRating {} gearRating {} itemLevelRange {}-{} playersInTeam {}",
        uint32(botGuids.size()), groupLeader->GetGUID().GetCounter(), uint32(arenaType), uint32(opponentTeam), proxyTeam->GetId(), botRating, proxyMatchmakerRating, uint32(opponentLevel),
        leaderRating, gearRating, opponentGearBand.minItemLevel, opponentGearBand.maxItemLevel, uint32(botGroup ? botGroup->Players.size() : 0));

    return true;
}

ItemPerBotClassPerBotCategoryMap const& BotDataMgr::GetWanderingBotsSortedGearMap()
{
    return _botsExtraCreatureSortedGear;
}

void BotDataMgr::CreateGeneratedBotsSortedGear()
{
    BOT_LOG_INFO("server.loading", "Sorting wandering bot's gear...");

    uint32 oldMSTime = getMSTime();

    std::unordered_set<uint32> disabled_item_ids;
    QueryResult dires = WorldDatabase.Query("SELECT id FROM creature_template_npcbot_disabled_items");
    if (dires)
    {
        do
        {
            uint32 id = dires->Fetch()->Get<uint32>();
            disabled_item_ids.insert(id);

        } while (dires->NextRow());

        BOT_LOG_INFO("server.loading", ">> Loaded {} disabled wandering bots gear items", uint32(disabled_item_ids.size()));
    }
    else
        BOT_LOG_INFO("server.loading", ">> Loaded 0 disabled wandering bots gear items. Table `creature_template_npcbot_disabled_items` is empty!");

    const std::map<uint32, uint8> InvTypeToBotSlot = {
        {INVTYPE_HEAD, BOT_SLOT_HEAD},
        {INVTYPE_SHOULDERS, BOT_SLOT_SHOULDERS},
        {INVTYPE_CHEST, BOT_SLOT_CHEST},
        {INVTYPE_ROBE, BOT_SLOT_CHEST},
        {INVTYPE_WAIST, BOT_SLOT_WAIST},
        {INVTYPE_LEGS, BOT_SLOT_LEGS},
        {INVTYPE_FEET, BOT_SLOT_FEET},
        {INVTYPE_WRISTS, BOT_SLOT_WRIST},
        {INVTYPE_HANDS, BOT_SLOT_HANDS}
    };

    const uint32 InvTypeMaskAccessory = (1u << INVTYPE_FINGER) | (1u << INVTYPE_TRINKET) | (1u << INVTYPE_CLOAK) | (1u << INVTYPE_NECK) | (1u << INVTYPE_SHIELD);

    auto push_gear_to_classes = [](ItemTemplate const& itt, uint32 category_mask, uint8 slot, uint8 lstep, std::initializer_list<BotClasses> const& cs) {
        for (auto category : NPCBots::index_array<uint8, NpcBotGeneratedCategory::BOT_GENERATION_CATEGORIES_COUNT>)
        {
            if (!(category_mask & (1u << category)))
                continue;
            for (BotClasses c : cs)
            {
                if (c == BOT_CLASS_SPHYNX && ((1u << itt.InventoryType) & InvTypeMaskAccessory))
                    continue;
                if (!itt.AllowableClass || itt.AllowableClass >= ((1u << MAX_CLASSES) - 1) || !!(itt.AllowableClass & (1u << (c - 1))))
                    _botsExtraCreatureSortedGear[category][c][slot][lstep].push_back(itt.ItemId);
            }
        }
    };

    const std::initializer_list<BotClasses> IntUsers = { BOT_CLASS_PALADIN, BOT_CLASS_PRIEST, BOT_CLASS_SHAMAN, BOT_CLASS_MAGE, BOT_CLASS_WARLOCK, BOT_CLASS_DRUID, BOT_CLASS_SPHYNX, BOT_CLASS_ARCHMAGE, BOT_CLASS_DREADLORD, BOT_CLASS_NECROMANCER, BOT_CLASS_SEA_WITCH, BOT_CLASS_CRYPT_LORD };
    const std::initializer_list<BotClasses> StrUsers = { BOT_CLASS_WARRIOR, BOT_CLASS_DEATH_KNIGHT, BOT_CLASS_SPELLBREAKER, BOT_CLASS_CRYPT_LORD, BOT_CLASS_PALADIN };
    const std::initializer_list<BotClasses> AgiUsers = { BOT_CLASS_HUNTER, BOT_CLASS_SHAMAN, BOT_CLASS_ROGUE, BOT_CLASS_DRUID, BOT_CLASS_BM, BOT_CLASS_DARK_RANGER };

    ItemTemplateContainer const* all_item_templates = sObjectMgr->GetItemTemplateStore();
    for (auto const& [_, proto] : *all_item_templates)
    {
        if (!proto.ItemLevel || proto.RequiredSpell)
            continue;

        bool skip = false;
        switch (proto.Quality)
        {
            case ITEM_QUALITY_NORMAL:
                if (std::ranges::any_of(proto.Spells, [](_Spell const& spell) { return !!spell.SpellId; }))
                    skip = true;
                if (proto.RequiredLevel > 14)
                    skip = true;
                break;
            case ITEM_QUALITY_UNCOMMON:
                if (proto.RequiredLevel > 75)
                    skip = true;
            [[fallthrough]];
            case ITEM_QUALITY_RARE:
            //    if (proto.RequiredLevel > 75 && proto.RequiredLevel < 80)
            //        skip = true;
            //[[fallthrough]];
            case ITEM_QUALITY_EPIC:
                // Required-level 0/1 greens populate bucket zero for level-1 hire starter gear.
                if (proto.RequiredLevel > DEFAULT_MAX_LEVEL ||
                    (proto.RequiredLevel < 2 && proto.Quality != ITEM_QUALITY_UNCOMMON))
                    skip = true;
                if (!proto.RandomProperty && !proto.RandomSuffix && !proto.StatsCount &&
                    !(proto.Class == ITEM_CLASS_WEAPON && proto.SubClass == ITEM_SUBCLASS_WEAPON_WAND) &&
                    !(proto.Class == ITEM_CLASS_WEAPON && proto.SubClass == ITEM_SUBCLASS_WEAPON_BOW && proto.RequiredLevel < 45))
                    skip = true;
                break;
            default:
                skip = true;
                break;
        }
        if (skip)
            continue;

        if (disabled_item_ids.contains(proto.ItemId))
        {
            //BOT_LOG_INFO("server.loading", "Item %u is disabled...", proto.ItemId);
            continue;
        }

        uint32 gencat_mask = 0;
        if (proto.StatsCount > 0 && std::ranges::any_of(proto.ItemStat, [](_ItemStat const& stat) {
            return (stat.ItemStatType == ITEM_MOD_DEFENSE_SKILL_RATING || stat.ItemStatType == ITEM_MOD_DODGE_RATING ||
                stat.ItemStatType == ITEM_MOD_PARRY_RATING || stat.ItemStatType == ITEM_MOD_BLOCK_VALUE) &&
                stat.ItemStatValue > 0;
        }))
        {
            gencat_mask = 1u << NpcBotGeneratedCategory::BOT_GENERATED_DUNGEON;
        }
        else if (proto.StatsCount > 0 && std::ranges::any_of(proto.ItemStat, [](_ItemStat const& stat) {
            return stat.ItemStatType == ITEM_MOD_RESILIENCE_RATING && stat.ItemStatValue > 0;
        }))
        {
            gencat_mask = 1u << NpcBotGeneratedCategory::BOT_GENERATED_WANDERING;
        }
        else
            gencat_mask = NPCBOT_GENERATED_CATEGORY_MASK_ALL;

        const uint8 reqLstep = (((proto.RequiredLevel == 1) ? 0 : proto.RequiredLevel) + ITEM_SORTING_LEVEL_STEP - 1) / ITEM_SORTING_LEVEL_STEP;
        const bool is_caster_item = proto.StatsCount > 0 && std::ranges::any_of(proto.ItemStat, [](_ItemStat const& stat) {
            return (stat.ItemStatType == ITEM_MOD_INTELLECT || stat.ItemStatType == ITEM_MOD_SPELL_POWER ||
                stat.ItemStatType == ITEM_MOD_SPELL_HEALING_DONE || stat.ItemStatType == ITEM_MOD_SPELL_DAMAGE_DONE ||
                stat.ItemStatType == ITEM_MOD_SPELL_PENETRATION || stat.ItemStatType == ITEM_MOD_MANA_REGENERATION) &&
                stat.ItemStatValue > 0;
        });

        switch (proto.Class)
        {
            case ITEM_CLASS_ARMOR:
            {
                const bool is_strength_item = proto.StatsCount > 0 && std::ranges::any_of(proto.ItemStat, [](_ItemStat const& stat) {
                    return stat.ItemStatType == ITEM_MOD_STRENGTH && stat.ItemStatValue > 0;
                });
                const bool is_agility_item = proto.StatsCount > 0 && std::ranges::any_of(proto.ItemStat, [](_ItemStat const& stat) {
                    return stat.ItemStatType == ITEM_MOD_AGILITY && stat.ItemStatValue > 0;
                });
                switch (proto.InventoryType)
                {
                    case INVTYPE_NECK:
                        if (proto.Quality < ITEM_QUALITY_UNCOMMON)
                            break;
                        if (is_caster_item || (reqLstep < LEVEL_STEPS - 1 && proto.StatsCount == 0))
                            push_gear_to_classes(proto, gencat_mask, BOT_SLOT_NECK, reqLstep, IntUsers);
                        if (is_strength_item || (reqLstep < LEVEL_STEPS - 1 && proto.StatsCount == 0))
                            push_gear_to_classes(proto, gencat_mask, BOT_SLOT_NECK, reqLstep, StrUsers);
                        if (is_agility_item || (reqLstep < LEVEL_STEPS - 1 && proto.StatsCount == 0))
                            push_gear_to_classes(proto, gencat_mask, BOT_SLOT_NECK, reqLstep, AgiUsers);
                        break;
                    case INVTYPE_FINGER:
                        if (proto.Quality < ITEM_QUALITY_UNCOMMON)
                            break;
                        if (is_caster_item || (reqLstep < LEVEL_STEPS - 1 && proto.StatsCount == 0))
                        {
                            push_gear_to_classes(proto, gencat_mask, BOT_SLOT_FINGER1, reqLstep, IntUsers);
                            push_gear_to_classes(proto, gencat_mask, BOT_SLOT_FINGER2, reqLstep, IntUsers);
                        }
                        if (is_strength_item || (reqLstep < LEVEL_STEPS - 1 && proto.StatsCount == 0))
                        {
                            push_gear_to_classes(proto, gencat_mask, BOT_SLOT_FINGER1, reqLstep, StrUsers);
                            push_gear_to_classes(proto, gencat_mask, BOT_SLOT_FINGER2, reqLstep, StrUsers);
                        }
                        if (is_agility_item || (reqLstep < LEVEL_STEPS - 1 && proto.StatsCount == 0))
                        {
                            push_gear_to_classes(proto, gencat_mask, BOT_SLOT_FINGER1, reqLstep, AgiUsers);
                            push_gear_to_classes(proto, gencat_mask, BOT_SLOT_FINGER2, reqLstep, AgiUsers);
                        }
                        break;
                    case INVTYPE_TRINKET:
                        if (proto.Quality < ITEM_QUALITY_UNCOMMON)
                            break;
                        if (!is_strength_item && !is_agility_item)
                        {
                            push_gear_to_classes(proto, gencat_mask, BOT_SLOT_TRINKET1, reqLstep, IntUsers);
                            push_gear_to_classes(proto, gencat_mask, BOT_SLOT_TRINKET2, reqLstep, IntUsers);
                        }
                        if (!is_caster_item)
                        {
                            push_gear_to_classes(proto, gencat_mask, BOT_SLOT_TRINKET1, reqLstep, StrUsers);
                            push_gear_to_classes(proto, gencat_mask, BOT_SLOT_TRINKET2, reqLstep, StrUsers);
                            push_gear_to_classes(proto, gencat_mask, BOT_SLOT_TRINKET1, reqLstep, AgiUsers);
                            push_gear_to_classes(proto, gencat_mask, BOT_SLOT_TRINKET2, reqLstep, AgiUsers);
                        }
                        break;
                    case INVTYPE_CLOAK:
                        if (is_caster_item || (reqLstep < LEVEL_STEPS - 1 && proto.StatsCount == 0))
                            push_gear_to_classes(proto, gencat_mask, BOT_SLOT_BACK, reqLstep, IntUsers);
                        if (is_strength_item || (reqLstep < LEVEL_STEPS - 1 && proto.StatsCount == 0))
                            push_gear_to_classes(proto, gencat_mask, BOT_SLOT_BACK, reqLstep, StrUsers);
                        if (is_agility_item || (reqLstep < LEVEL_STEPS - 1 && proto.StatsCount == 0))
                            push_gear_to_classes(proto, gencat_mask, BOT_SLOT_BACK, reqLstep, AgiUsers);
                        break;
                    case INVTYPE_HOLDABLE:
                        if (proto.Quality < ITEM_QUALITY_UNCOMMON)
                            break;
                        push_gear_to_classes(proto, gencat_mask, BOT_SLOT_OFFHAND, reqLstep, { BOT_CLASS_PRIEST, BOT_CLASS_MAGE, BOT_CLASS_WARLOCK, BOT_CLASS_DRUID });
                        break;
                    case INVTYPE_SHIELD:
                        if (proto.Armor == 0)
                            break;
                        push_gear_to_classes(proto, gencat_mask, BOT_SLOT_OFFHAND, reqLstep, { BOT_CLASS_PALADIN, BOT_CLASS_SPELLBREAKER });
                        if (!is_caster_item)
                            push_gear_to_classes(proto, gencat_mask, BOT_SLOT_OFFHAND, reqLstep, { BOT_CLASS_WARRIOR });
                        if (is_caster_item || proto.RequiredLevel < 60 || (proto.RequiredLevel < 69 && (proto.RandomProperty || proto.RandomSuffix)))
                            push_gear_to_classes(proto, gencat_mask, BOT_SLOT_OFFHAND, reqLstep, { BOT_CLASS_SHAMAN });
                        break;
                    case INVTYPE_HEAD:
                    case INVTYPE_SHOULDERS:
                    case INVTYPE_CHEST:
                    case INVTYPE_ROBE:
                    case INVTYPE_WAIST:
                    case INVTYPE_LEGS:
                    case INVTYPE_FEET:
                    case INVTYPE_WRISTS:
                    case INVTYPE_HANDS:
                    {
                        if (proto.Armor == 0)
                            break;
                        decltype(InvTypeToBotSlot)::const_iterator ci = InvTypeToBotSlot.find(proto.InventoryType);
                        ASSERT(ci != InvTypeToBotSlot.cend());
                        uint8 slot = ci->second;
                        switch (proto.SubClass)
                        {
                            case ItemSubclassArmor::ITEM_SUBCLASS_ARMOR_CLOTH:
                                if (slot == BOT_SLOT_CHEST && proto.InventoryType != INVTYPE_ROBE)
                                    break;
                                push_gear_to_classes(proto, gencat_mask, slot, reqLstep, { BOT_CLASS_PRIEST, BOT_CLASS_MAGE, BOT_CLASS_WARLOCK, BOT_CLASS_ARCHMAGE, BOT_CLASS_NECROMANCER, BOT_CLASS_SEA_WITCH });
                                break;
                            case ItemSubclassArmor::ITEM_SUBCLASS_ARMOR_LEATHER:
                                if (!is_caster_item)
                                    push_gear_to_classes(proto, gencat_mask, slot, reqLstep, { BOT_CLASS_ROGUE, BOT_CLASS_DARK_RANGER });
                                push_gear_to_classes(proto, gencat_mask, slot, reqLstep, { BOT_CLASS_DRUID });
                                if (proto.RequiredLevel < 40)
                                    push_gear_to_classes(proto, gencat_mask, slot, reqLstep, { BOT_CLASS_HUNTER, BOT_CLASS_SHAMAN });
                                break;
                            case ItemSubclassArmor::ITEM_SUBCLASS_ARMOR_MAIL:
                                if (proto.RequiredLevel < 40)
                                {
                                    if (!is_caster_item)
                                        push_gear_to_classes(proto, gencat_mask, slot, reqLstep, { BOT_CLASS_WARRIOR });
                                    push_gear_to_classes(proto, gencat_mask, slot, reqLstep, { BOT_CLASS_PALADIN });
                                }
                                else
                                    push_gear_to_classes(proto, gencat_mask, slot, reqLstep, { BOT_CLASS_HUNTER });
                                push_gear_to_classes(proto, gencat_mask, slot, reqLstep, { BOT_CLASS_SHAMAN });
                                if (!is_caster_item)
                                    push_gear_to_classes(proto, gencat_mask, slot, reqLstep, { BOT_CLASS_BM, BOT_CLASS_SPELLBREAKER });
                                push_gear_to_classes(proto, gencat_mask, slot, reqLstep, { BOT_CLASS_SPHYNX, BOT_CLASS_CRYPT_LORD });
                                break;
                            case ItemSubclassArmor::ITEM_SUBCLASS_ARMOR_PLATE:
                                push_gear_to_classes(proto, gencat_mask, slot, reqLstep,
                                    { BOT_CLASS_PALADIN, BOT_CLASS_SPELLBREAKER });
                                if (!is_caster_item)
                                    push_gear_to_classes(proto, gencat_mask, slot, reqLstep, { BOT_CLASS_WARRIOR, BOT_CLASS_DEATH_KNIGHT, BOT_CLASS_BM });
                                if (is_caster_item || proto.RequiredLevel < 60 || (proto.RequiredLevel < 78 && (proto.RandomProperty || proto.RandomSuffix)))
                                    push_gear_to_classes(proto, gencat_mask, slot, reqLstep, { BOT_CLASS_SPHYNX, BOT_CLASS_DREADLORD, BOT_CLASS_CRYPT_LORD });
                                break;
                            default:
                                break;
                        }
                        break;
                    }
                    default:
                        break;
                }
                break;
            }
            case ITEM_CLASS_WEAPON:
                if (proto.Damage[0].DamageMin < 1.0f || proto.Damage[0].DamageMax < 2.0f || proto.Delay < 1000)
                    break;
                if (proto.RequiredLevel > 75 && proto.Quality < ITEM_QUALITY_EPIC)
                    break;
                switch (proto.SubClass)
                {
                    case ItemSubclassWeapon::ITEM_SUBCLASS_WEAPON_WAND:
                        if (proto.InventoryType != INVTYPE_RANGED && proto.InventoryType != INVTYPE_RANGEDRIGHT)
                            break;
                        push_gear_to_classes(proto, gencat_mask, BOT_SLOT_MAINHAND, reqLstep, { BOT_CLASS_SPHYNX });
                        push_gear_to_classes(proto, gencat_mask, BOT_SLOT_OFFHAND, reqLstep, { BOT_CLASS_SPHYNX });
                        push_gear_to_classes(proto, gencat_mask, BOT_SLOT_RANGED, reqLstep, { BOT_CLASS_PRIEST, BOT_CLASS_MAGE, BOT_CLASS_WARLOCK });
                        break;
                    case ItemSubclassWeapon::ITEM_SUBCLASS_WEAPON_GUN:
                    case ItemSubclassWeapon::ITEM_SUBCLASS_WEAPON_CROSSBOW:
                        if (proto.InventoryType != INVTYPE_RANGED && proto.InventoryType != INVTYPE_RANGEDRIGHT)
                            break;
                        push_gear_to_classes(proto, gencat_mask, BOT_SLOT_RANGED, reqLstep, { BOT_CLASS_WARRIOR, BOT_CLASS_ROGUE, BOT_CLASS_HUNTER });
                        break;
                    case ItemSubclassWeapon::ITEM_SUBCLASS_WEAPON_BOW:
                        if (proto.InventoryType != INVTYPE_RANGED && proto.InventoryType != INVTYPE_RANGEDRIGHT)
                            break;
                        push_gear_to_classes(proto, gencat_mask, BOT_SLOT_RANGED, reqLstep, { BOT_CLASS_WARRIOR, BOT_CLASS_ROGUE, BOT_CLASS_HUNTER, BOT_CLASS_DARK_RANGER, BOT_CLASS_SEA_WITCH });
                        break;
                    case ItemSubclassWeapon::ITEM_SUBCLASS_WEAPON_THROWN:
                        if (proto.InventoryType != INVTYPE_THROWN)
                            break;
                        push_gear_to_classes(proto, gencat_mask, BOT_SLOT_RANGED, reqLstep, { BOT_CLASS_WARRIOR, BOT_CLASS_ROGUE });
                        break;
                    case ItemSubclassWeapon::ITEM_SUBCLASS_WEAPON_STAFF:
                        if (proto.InventoryType != INVTYPE_2HWEAPON)
                            break;
                        push_gear_to_classes(proto, gencat_mask, BOT_SLOT_MAINHAND, reqLstep,
                            { BOT_CLASS_SHAMAN });
                        if (!is_caster_item && proto.RequiredLevel >= 60 - ITEM_SORTING_LEVEL_STEP)
                        {
                            push_gear_to_classes(proto, gencat_mask, BOT_SLOT_MAINHAND, reqLstep, { BOT_CLASS_WARRIOR });
                            push_gear_to_classes(proto, gencat_mask, BOT_SLOT_OFFHAND, reqLstep, { BOT_CLASS_WARRIOR });
                        }
                        if (is_caster_item || proto.RequiredLevel < 50)
                            push_gear_to_classes(proto, gencat_mask, BOT_SLOT_MAINHAND, reqLstep,
                                { BOT_CLASS_PRIEST, BOT_CLASS_MAGE, BOT_CLASS_WARLOCK, BOT_CLASS_DRUID,
                                    BOT_CLASS_ARCHMAGE, BOT_CLASS_NECROMANCER, BOT_CLASS_DREADLORD,
                                    BOT_CLASS_CRYPT_LORD });
                        break;
                    case ItemSubclassWeapon::ITEM_SUBCLASS_WEAPON_AXE2:
                        if (proto.InventoryType != INVTYPE_2HWEAPON)
                            break;
                        if (!is_caster_item)
                        {
                            push_gear_to_classes(proto, gencat_mask, BOT_SLOT_MAINHAND, reqLstep, { BOT_CLASS_WARRIOR, BOT_CLASS_PALADIN, BOT_CLASS_DEATH_KNIGHT, BOT_CLASS_BM });
                            if (proto.RequiredLevel >= 60 - ITEM_SORTING_LEVEL_STEP)
                                push_gear_to_classes(proto, gencat_mask, BOT_SLOT_OFFHAND, reqLstep, { BOT_CLASS_WARRIOR });
                        }
                        push_gear_to_classes(proto, gencat_mask, BOT_SLOT_MAINHAND, reqLstep, { BOT_CLASS_HUNTER, BOT_CLASS_SHAMAN, BOT_CLASS_DREADLORD, BOT_CLASS_CRYPT_LORD });
                        break;
                    case ItemSubclassWeapon::ITEM_SUBCLASS_WEAPON_SWORD2:
                        if (proto.InventoryType != INVTYPE_2HWEAPON)
                            break;
                        if (!is_caster_item)
                        {
                            push_gear_to_classes(proto, gencat_mask, BOT_SLOT_MAINHAND, reqLstep, { BOT_CLASS_WARRIOR, BOT_CLASS_PALADIN, BOT_CLASS_DEATH_KNIGHT, BOT_CLASS_BM });
                            if (proto.RequiredLevel >= 60 - ITEM_SORTING_LEVEL_STEP)
                                push_gear_to_classes(proto, gencat_mask, BOT_SLOT_OFFHAND, reqLstep, { BOT_CLASS_WARRIOR });
                        }
                        push_gear_to_classes(proto, gencat_mask, BOT_SLOT_MAINHAND, reqLstep,
                            { BOT_CLASS_HUNTER, BOT_CLASS_SHAMAN, BOT_CLASS_DREADLORD, BOT_CLASS_CRYPT_LORD });
                        break;
                    case ItemSubclassWeapon::ITEM_SUBCLASS_WEAPON_POLEARM:
                        if (proto.InventoryType != INVTYPE_2HWEAPON)
                            break;
                        if (!is_caster_item)
                        {
                            push_gear_to_classes(proto, gencat_mask, BOT_SLOT_MAINHAND, reqLstep, { BOT_CLASS_WARRIOR, BOT_CLASS_PALADIN, BOT_CLASS_DEATH_KNIGHT, BOT_CLASS_BM });
                            if (proto.RequiredLevel >= 60 - ITEM_SORTING_LEVEL_STEP)
                                push_gear_to_classes(proto, gencat_mask, BOT_SLOT_OFFHAND, reqLstep, { BOT_CLASS_WARRIOR });
                        }
                        push_gear_to_classes(proto, gencat_mask, BOT_SLOT_MAINHAND, reqLstep,
                            { BOT_CLASS_HUNTER, BOT_CLASS_SHAMAN, BOT_CLASS_DRUID, BOT_CLASS_DREADLORD,
                                BOT_CLASS_CRYPT_LORD });
                        break;
                    case ItemSubclassWeapon::ITEM_SUBCLASS_WEAPON_MACE2:
                        if (proto.InventoryType != INVTYPE_2HWEAPON)
                            break;
                        if (!is_caster_item)
                        {
                            push_gear_to_classes(proto, gencat_mask, BOT_SLOT_MAINHAND, reqLstep, { BOT_CLASS_WARRIOR, BOT_CLASS_PALADIN, BOT_CLASS_DEATH_KNIGHT });
                            if (proto.RequiredLevel >= 60 - ITEM_SORTING_LEVEL_STEP)
                                push_gear_to_classes(proto, gencat_mask, BOT_SLOT_OFFHAND, reqLstep, { BOT_CLASS_WARRIOR });
                        }
                        push_gear_to_classes(proto, gencat_mask, BOT_SLOT_MAINHAND, reqLstep,
                            { BOT_CLASS_SHAMAN, BOT_CLASS_DRUID, BOT_CLASS_DREADLORD, BOT_CLASS_CRYPT_LORD });
                        break;
                    case ItemSubclassWeapon::ITEM_SUBCLASS_WEAPON_AXE:
                        if (proto.InventoryType == INVTYPE_WEAPON || proto.InventoryType == INVTYPE_WEAPONMAINHAND)
                        {
                            if (!is_caster_item)
                            {
                                push_gear_to_classes(proto, gencat_mask, BOT_SLOT_MAINHAND, reqLstep, { BOT_CLASS_WARRIOR });
                                push_gear_to_classes(proto, gencat_mask, BOT_SLOT_MAINHAND, reqLstep, { BOT_CLASS_ROGUE, BOT_CLASS_SPELLBREAKER });
                            }
                            push_gear_to_classes(proto, gencat_mask, BOT_SLOT_MAINHAND, reqLstep, { BOT_CLASS_PALADIN, BOT_CLASS_SHAMAN });
                        }
                        if (proto.InventoryType == INVTYPE_WEAPON || proto.InventoryType == INVTYPE_WEAPONOFFHAND)
                        {
                            if (!is_caster_item)
                            {
                                if (proto.RequiredLevel < 60 - ITEM_SORTING_LEVEL_STEP)
                                    push_gear_to_classes(proto, gencat_mask, BOT_SLOT_OFFHAND, reqLstep, { BOT_CLASS_WARRIOR });
                                push_gear_to_classes(proto, gencat_mask, BOT_SLOT_OFFHAND, reqLstep, { BOT_CLASS_ROGUE });
                            }
                            push_gear_to_classes(proto, gencat_mask, BOT_SLOT_OFFHAND, reqLstep, { BOT_CLASS_SHAMAN });
                        }
                        break;
                    case ItemSubclassWeapon::ITEM_SUBCLASS_WEAPON_MACE:
                        if (proto.InventoryType == INVTYPE_WEAPON || proto.InventoryType == INVTYPE_WEAPONMAINHAND)
                        {
                            if (!is_caster_item)
                            {
                                push_gear_to_classes(proto, gencat_mask, BOT_SLOT_MAINHAND, reqLstep, { BOT_CLASS_WARRIOR });
                                push_gear_to_classes(proto, gencat_mask, BOT_SLOT_MAINHAND, reqLstep, { BOT_CLASS_ROGUE, BOT_CLASS_SPELLBREAKER });
                                if (proto.RequiredLevel >= 55)
                                   push_gear_to_classes(proto, gencat_mask, BOT_SLOT_MAINHAND, reqLstep, { BOT_CLASS_DEATH_KNIGHT });
                            }
                            push_gear_to_classes(proto, gencat_mask, BOT_SLOT_MAINHAND, reqLstep, { BOT_CLASS_PALADIN, BOT_CLASS_SHAMAN });
                            if (is_caster_item || proto.RequiredLevel < 55 || (proto.RequiredLevel < 78 && (proto.RandomProperty || proto.RandomSuffix)))
                                push_gear_to_classes(proto, gencat_mask, BOT_SLOT_MAINHAND, reqLstep, { BOT_CLASS_DRUID, BOT_CLASS_PRIEST });
                        }
                        if (proto.InventoryType == INVTYPE_WEAPON || proto.InventoryType == INVTYPE_WEAPONOFFHAND)
                        {
                            if (!is_caster_item)
                            {
                                if (proto.RequiredLevel < 60 - ITEM_SORTING_LEVEL_STEP)
                                    push_gear_to_classes(proto, gencat_mask, BOT_SLOT_OFFHAND, reqLstep, { BOT_CLASS_WARRIOR });
                                push_gear_to_classes(proto, gencat_mask, BOT_SLOT_OFFHAND, reqLstep, { BOT_CLASS_ROGUE });
                                if (proto.RequiredLevel >= 55)
                                   push_gear_to_classes(proto, gencat_mask, BOT_SLOT_OFFHAND, reqLstep, { BOT_CLASS_DEATH_KNIGHT });
                            }
                            push_gear_to_classes(proto, gencat_mask, BOT_SLOT_OFFHAND, reqLstep, { BOT_CLASS_SHAMAN });
                        }
                        break;
                    case ItemSubclassWeapon::ITEM_SUBCLASS_WEAPON_SWORD:
                        if (proto.InventoryType == INVTYPE_WEAPON || proto.InventoryType == INVTYPE_WEAPONMAINHAND)
                        {
                            if (!is_caster_item)
                            {
                                push_gear_to_classes(proto, gencat_mask, BOT_SLOT_MAINHAND, reqLstep, { BOT_CLASS_WARRIOR });
                                push_gear_to_classes(proto, gencat_mask, BOT_SLOT_MAINHAND, reqLstep, { BOT_CLASS_ROGUE, BOT_CLASS_SPELLBREAKER, BOT_CLASS_DARK_RANGER });
                                if (proto.RequiredLevel >= 55)
                                   push_gear_to_classes(proto, gencat_mask, BOT_SLOT_MAINHAND, reqLstep, { BOT_CLASS_DEATH_KNIGHT });
                            }
                            push_gear_to_classes(proto, gencat_mask, BOT_SLOT_MAINHAND, reqLstep,
                                { BOT_CLASS_PALADIN, BOT_CLASS_SHAMAN });
                            if (is_caster_item || proto.RequiredLevel < 55 || (proto.RequiredLevel < 78 && (proto.RandomProperty || proto.RandomSuffix)))
                                push_gear_to_classes(proto, gencat_mask, BOT_SLOT_MAINHAND, reqLstep, { BOT_CLASS_MAGE, BOT_CLASS_WARLOCK });
                        }
                        if (proto.InventoryType == INVTYPE_WEAPON || proto.InventoryType == INVTYPE_WEAPONOFFHAND)
                        {
                            if (!is_caster_item)
                            {
                                if (proto.RequiredLevel < 60 - ITEM_SORTING_LEVEL_STEP)
                                    push_gear_to_classes(proto, gencat_mask, BOT_SLOT_OFFHAND, reqLstep, { BOT_CLASS_WARRIOR });
                                push_gear_to_classes(proto, gencat_mask, BOT_SLOT_OFFHAND, reqLstep, { BOT_CLASS_ROGUE, BOT_CLASS_DARK_RANGER });
                                if (proto.RequiredLevel >= 55)
                                   push_gear_to_classes(proto, gencat_mask, BOT_SLOT_OFFHAND, reqLstep, { BOT_CLASS_DEATH_KNIGHT });
                            }
                            push_gear_to_classes(proto, gencat_mask, BOT_SLOT_OFFHAND, reqLstep, { BOT_CLASS_SHAMAN });
                        }
                        break;
                    case ItemSubclassWeapon::ITEM_SUBCLASS_WEAPON_FIST:
                        if (proto.InventoryType == INVTYPE_WEAPON || proto.InventoryType == INVTYPE_WEAPONMAINHAND)
                        {
                            if (!is_caster_item)
                            {
                                push_gear_to_classes(proto, gencat_mask, BOT_SLOT_MAINHAND, reqLstep, { BOT_CLASS_WARRIOR });
                                push_gear_to_classes(proto, gencat_mask, BOT_SLOT_MAINHAND, reqLstep,
                                    { BOT_CLASS_ROGUE, BOT_CLASS_SPELLBREAKER });
                            }
                            push_gear_to_classes(proto, gencat_mask, BOT_SLOT_MAINHAND, reqLstep,
                                { BOT_CLASS_SHAMAN });
                        }
                        if (proto.InventoryType == INVTYPE_WEAPON || proto.InventoryType == INVTYPE_WEAPONOFFHAND)
                        {
                            if (!is_caster_item)
                            {
                                if (proto.RequiredLevel < 60 - ITEM_SORTING_LEVEL_STEP)
                                    push_gear_to_classes(proto, gencat_mask, BOT_SLOT_OFFHAND, reqLstep, { BOT_CLASS_WARRIOR });
                                push_gear_to_classes(proto, gencat_mask, BOT_SLOT_OFFHAND, reqLstep,
                                    { BOT_CLASS_ROGUE });
                            }
                            push_gear_to_classes(proto, gencat_mask, BOT_SLOT_OFFHAND, reqLstep,
                                { BOT_CLASS_SHAMAN });
                        }
                        break;
                    case ItemSubclassWeapon::ITEM_SUBCLASS_WEAPON_DAGGER:
                        if (proto.InventoryType == INVTYPE_WEAPON || proto.InventoryType == INVTYPE_WEAPONMAINHAND)
                        {
                            if (!is_caster_item)
                            {
                                if (proto.RequiredLevel < 60 - ITEM_SORTING_LEVEL_STEP)
                                    push_gear_to_classes(proto, gencat_mask, BOT_SLOT_MAINHAND, reqLstep, { BOT_CLASS_WARRIOR });
                                push_gear_to_classes(proto, gencat_mask, BOT_SLOT_MAINHAND, reqLstep, { BOT_CLASS_ROGUE, BOT_CLASS_SPELLBREAKER, BOT_CLASS_DARK_RANGER });
                            }
                            push_gear_to_classes(proto, gencat_mask, BOT_SLOT_MAINHAND, reqLstep, { BOT_CLASS_SHAMAN });
                            if (is_caster_item || proto.RequiredLevel < 55 || (proto.RequiredLevel < 78 && (proto.RandomProperty || proto.RandomSuffix)))
                                push_gear_to_classes(proto, gencat_mask, BOT_SLOT_MAINHAND, reqLstep, { BOT_CLASS_PRIEST, BOT_CLASS_MAGE, BOT_CLASS_WARLOCK, BOT_CLASS_DRUID, BOT_CLASS_SEA_WITCH });
                        }
                        if (proto.InventoryType == INVTYPE_WEAPON || proto.InventoryType == INVTYPE_WEAPONOFFHAND)
                        {
                            if (!is_caster_item)
                            {
                                if (proto.RequiredLevel < 60 - ITEM_SORTING_LEVEL_STEP)
                                    push_gear_to_classes(proto, gencat_mask, BOT_SLOT_OFFHAND, reqLstep, { BOT_CLASS_WARRIOR });
                                push_gear_to_classes(proto, gencat_mask, BOT_SLOT_OFFHAND, reqLstep, { BOT_CLASS_ROGUE, BOT_CLASS_DARK_RANGER });
                            }
                            push_gear_to_classes(proto, gencat_mask, BOT_SLOT_OFFHAND, reqLstep, { BOT_CLASS_SHAMAN, BOT_CLASS_SEA_WITCH });
                        }
                        break;
                    default:
                        break;
                }
                break;
            default:
                break;
        }
    }

    for (auto category : NPCBots::index_array<uint32, NpcBotGeneratedCategory::BOT_GENERATION_CATEGORIES_COUNT>)
    {
        auto const& class_map = _botsExtraCreatureSortedGear.at(category);
        for (auto c : NPCBots::index_array<uint32, BOT_CLASS_END>)
        {
            if (!((1u << c) & ALL_BOT_CLASSES_MASK))
                continue;

            ItemPerSlot const& ips_arr = class_map.at(c);
            for (uint32 s = BOT_SLOT_MAINHAND; s < BOT_INVENTORY_SIZE; ++s)
            {
                if (s == BOT_SLOT_FINGER2 || s == BOT_SLOT_TRINKET1 || s == BOT_SLOT_TRINKET2 || s == BOT_SLOT_BODY)
                    continue;
                if ((s == BOT_SLOT_FINGER1 || s == BOT_SLOT_NECK || s == BOT_SLOT_BACK) && c == BOT_CLASS_SPHYNX)
                    continue;
                if (s == BOT_SLOT_RANGED && !(c == BOT_CLASS_HUNTER || c == BOT_CLASS_ROGUE || c == BOT_CLASS_WARRIOR || c == BOT_CLASS_PRIEST ||
                    c == BOT_CLASS_MAGE || c == BOT_CLASS_WARLOCK || c == BOT_CLASS_DARK_RANGER || c == BOT_CLASS_SEA_WITCH))
                    continue;
                ItemLeveledArr const& il_arr = ips_arr[s];

                for (auto lstep : NPCBots::index_array<uint32, LEVEL_STEPS>)
                {
                    if ((s == BOT_SLOT_SHOULDERS || s == BOT_SLOT_FINGER1 || s == BOT_SLOT_NECK) && lstep < 4)
                        continue;
                    if ((s == BOT_SLOT_HEAD || s == BOT_SLOT_TRINKET1) && lstep < 6)
                        continue;
                    if (s == BOT_SLOT_OFFHAND &&
                        (lstep < 3 || c == BOT_CLASS_PALADIN || c == BOT_CLASS_HUNTER || c == BOT_CLASS_DEATH_KNIGHT || c == BOT_CLASS_BM || c == BOT_CLASS_ARCHMAGE ||
                            c == BOT_CLASS_SPHYNX || c == BOT_CLASS_DREADLORD || c == BOT_CLASS_NECROMANCER || c == BOT_CLASS_CRYPT_LORD))
                        continue;
                    if ((c == BOT_CLASS_DREADLORD || c == BOT_CLASS_DEATH_KNIGHT) && lstep < 8)
                        continue;
                    if (il_arr[lstep].empty())
                    {
                        uint32 minlvl = std::max<uint32>(lstep * ITEM_SORTING_LEVEL_STEP, 1);
                        uint32 maxlvl = (lstep + 1) * ITEM_SORTING_LEVEL_STEP - 1;
                        BOT_LOG_DEBUG("npcbots", "No items for category {} class {} slot {} at levels {}-{}!", category, c, s, minlvl, maxlvl);
                    }
                }
            }
        }
    }

    BOT_LOG_INFO("server.loading", ">> Sorted wandering bots gear in {} ms", GetMSTimeDiffToNow(oldMSTime));
}

Item* BotDataMgr::GenerateWanderingBotItem(uint8 category, uint8 slot, uint8 botclass, uint8 level, uint32 minitemlevel, uint32 maxitemlevel, std::function<bool(uint8, ItemTemplate const*)> const& check)
{
    ASSERT(slot < BOT_INVENTORY_SIZE);
    ASSERT(botclass < BOT_CLASS_END);
    ASSERT(level <= DEFAULT_MAX_LEVEL + 4);

    auto const& slot_items = _botsExtraCreatureSortedGear[category][botclass][slot];
    ItemIdVector valid_ids;
    valid_ids.reserve(slot_items.back().size());

    if (maxitemlevel && minitemlevel > maxitemlevel)
        std::swap(minitemlevel, maxitemlevel);

    std::vector<std::pair<uint32, uint32>> itemLevelRanges;
    itemLevelRanges.reserve(3);
    itemLevelRanges.emplace_back(minitemlevel, maxitemlevel);

    if (minitemlevel && maxitemlevel)
        itemLevelRanges.emplace_back(0, maxitemlevel);
    else if (maxitemlevel)
        itemLevelRanges.emplace_back(0, 0);

    for (std::pair<uint32, uint32> const& itemLevelRange : itemLevelRanges)
    {
        uint32 const min_item_lvl = itemLevelRange.first;
        uint32 const max_item_lvl = itemLevelRange.second;

        if (!valid_ids.empty())
            break;

        for (uint8 lvl = level; lvl > ITEM_SORTING_LEVEL_STEP; lvl -= ITEM_SORTING_LEVEL_STEP)
        {
            ItemIdVector const& item_id_vec = slot_items[lvl / ITEM_SORTING_LEVEL_STEP];
            if (item_id_vec.empty())
                continue;

            for (uint32 iid : item_id_vec)
            {
                ItemTemplate const* proto = sObjectMgr->GetItemTemplate(iid);
                if ((!min_item_lvl || proto->ItemLevel >= min_item_lvl) &&
                    (!max_item_lvl || proto->ItemLevel <= max_item_lvl) &&
                    check(slot, proto))
                {
                    valid_ids.push_back(iid);
                }
            }

            if (valid_ids.empty())
                continue;

            const uint32 item_id = Bcore::Containers::SelectRandomContainerElement(valid_ids);
            if (Item* new_item = Item::CreateItem(item_id, 1, nullptr))
            {
                if (uint32 randomPropertyId = Item::GenerateItemRandomPropertyId(item_id))
                    new_item->SetItemRandomProperties(randomPropertyId);
                return new_item;
            }
        }
    }

    return nullptr;
}

std::array<uint32, 10> const& BotDataMgr::GetDeathKnightRuneforgeSpellIds()
{
    return DeathKnightRuneforgeSpellIds;
}

bool BotDataMgr::GetDeathKnightRuneforgeEnchantIdForItem(uint32 spellId, ItemTemplate const* proto, bool checkItemRequiredLevel, uint32* enchantId/* = nullptr*/)
{
    if (!proto || std::find(DeathKnightRuneforgeSpellIds.begin(), DeathKnightRuneforgeSpellIds.end(), spellId) == DeathKnightRuneforgeSpellIds.end())
        return false;

    SpellInfo const* spellInfo = sSpellMgr->GetSpellInfo(spellId);
    if (!spellInfo)
        return false;

    SpellEffectInfo const& effect = spellInfo->GetEffect(EFFECT_0);
    if (effect.Effect != SPELL_EFFECT_ENCHANT_ITEM || effect.MiscValue <= 0)
        return false;

    if (spellInfo->EquippedItemClass != int32(proto->Class))
        return false;

    if (checkItemRequiredLevel && spellInfo->BaseLevel > proto->RequiredLevel)
        return false;

    if (spellInfo->EquippedItemClass == ITEM_CLASS_WEAPON)
    {
        if (!(spellInfo->EquippedItemSubClassMask & (1u << proto->SubClass)))
            return false;
    }
    else if (!(spellInfo->EquippedItemInventoryTypeMask & (1u << proto->InventoryType)))
        return false;

    uint32 id = uint32(effect.MiscValue);
    if (!sSpellItemEnchantmentStore.LookupEntry(id))
        return false;

    if (enchantId)
        *enchantId = id;

    return true;
}

bool BotDataMgr::IsDeathKnightRuneforgeEnchant(uint32 enchantId)
{
    if (!enchantId)
        return false;

    for (uint32 spellId : DeathKnightRuneforgeSpellIds)
    {
        SpellInfo const* spellInfo = sSpellMgr->GetSpellInfo(spellId);
        if (!spellInfo)
            continue;

        SpellEffectInfo const& effect = spellInfo->GetEffect(EFFECT_0);
        if (effect.Effect == SPELL_EFFECT_ENCHANT_ITEM && uint32(effect.MiscValue) == enchantId)
            return true;
    }

    return false;
}

bool BotDataMgr::GenerateWanderingBotItemEnchants(Item* item, uint8 slot, uint8 spec)
{
    bool result = false;

    switch (slot)
    {
        case BOT_SLOT_BODY:
        case BOT_SLOT_TRINKET1:
        case BOT_SLOT_TRINKET2:
            return result;
        default:
            break;
    }

    ItemTemplate const* proto = item->GetTemplate();

    if (proto->RequiredLevel < 60)
        return result;

    static const auto is_enchantable = [](ItemTemplate const* p, SpellInfo const* s) {
        SpellEffectInfo const& e = s->GetEffect(EFFECT_0);
        return e.Effect == SPELL_EFFECT_ENCHANT_ITEM && s->EquippedItemClass == int32(p->Class) && s->BaseLevel <= p->RequiredLevel && e.MiscValue > 0 &&
            (s->EquippedItemClass == ITEM_CLASS_WEAPON ? !!(s->EquippedItemSubClassMask & (1u << p->SubClass)) : !!(s->EquippedItemInventoryTypeMask & (1u << p->InventoryType))) &&
            sSpellItemEnchantmentStore.LookupEntry(uint32(e.MiscValue));
    };

    static const std::array<uint32, 11> weapon_enchants_caster{ 27968, 27975, 28003, 34010, 44510, 44629, 59619, 59625, 60714, 62948, 62959 };
    static const std::array<uint32, 18> weapon_enchants_melee{ 27971, 27977, 27984, 28004, 42620, 42974, 44524, 44576, 44630, 44633, 46578, 55836, 59619, 59621, 60621, 60691, 60707, 62257 };
    static const std::array<uint32, 34> armor_enchants_caster{ 34003, 34008, 44383, 44488, 44492, 44528, 44555, 44582, 44592, 44612, 44616, 44623, 44635, 47898, 47900, 47901, 57690, 57691, 59636, 59784, 59970, 60609, 60653, 60692, 60767, 61120, 61271, 62256, 60583, 50911, 55016, 55634, 55642, 56034 };
    static const std::array<uint32, 40> armor_enchants_melee{ 34007, 34008, 34009, 44383, 44484, 44488, 44492, 44500, 44513, 44528, 44529, 44575, 44589, 44598, 44612, 44616, 44623, 47898, 47900, 47901, 59777, 59954, 60606, 60609, 60616, 60623, 60663, 60668, 60692, 60763, 61271, 62256, 50903, 50911, 55016, 55777, 57690, 61117, 62201, 59636 };

    //enchants
    SpellInfo const* sInfo = nullptr;
    std::vector<uint32> valid_enchant_ids;
    valid_enchant_ids.reserve(1ull << 6);
    switch (spec)
    {
        case BOT_SPEC_PALADIN_HOLY:
        case BOT_SPEC_PRIEST_DISCIPLINE:
        case BOT_SPEC_PRIEST_HOLY:
        case BOT_SPEC_PRIEST_SHADOW:
        case BOT_SPEC_SHAMAN_ELEMENTAL:
        case BOT_SPEC_SHAMAN_RESTORATION:
        case BOT_SPEC_MAGE_ARCANE:
        case BOT_SPEC_MAGE_FIRE:
        case BOT_SPEC_MAGE_FROST:
        case BOT_SPEC_WARLOCK_AFFLICTION:
        case BOT_SPEC_WARLOCK_DEMONOLOGY:
        case BOT_SPEC_WARLOCK_DESTRUCTION:
        case BOT_SPEC_DRUID_BALANCE:
        case BOT_SPEC_DRUID_RESTORATION:
            switch (proto->Class)
            {
                case ITEM_CLASS_WEAPON:
                    for (uint32 spellId : weapon_enchants_caster)
                    {
                        sInfo = sSpellMgr->AssertSpellInfo(spellId);
                        if (is_enchantable(proto, sInfo))
                            valid_enchant_ids.push_back(uint32(sInfo->GetEffect(EFFECT_0).MiscValue));
                    }
                    break;
                case ITEM_CLASS_ARMOR:
                    for (uint32 spellId : armor_enchants_caster)
                    {
                        sInfo = sSpellMgr->AssertSpellInfo(spellId);
                        if (is_enchantable(proto, sInfo))
                            valid_enchant_ids.push_back(uint32(sInfo->GetEffect(EFFECT_0).MiscValue));
                    }
                    break;
                default:
                    break;
            }
            break;
        case BOT_SPEC_DK_BLOOD:
        case BOT_SPEC_DK_FROST:
        case BOT_SPEC_DK_UNHOLY:
            switch (proto->Class)
            {
                case ITEM_CLASS_WEAPON:
                    for (uint32 spellId : GetDeathKnightRuneforgeSpellIds())
                    {
                        uint32 enchant_id = 0;
                        if (GetDeathKnightRuneforgeEnchantIdForItem(spellId, proto, true, &enchant_id))
                            valid_enchant_ids.push_back(enchant_id);
                    }
                    break;
                default:
                    break;
            }
        [[fallthrough]];
        case BOT_SPEC_WARRIOR_ARMS:
        case BOT_SPEC_WARRIOR_FURY:
        case BOT_SPEC_WARRIOR_PROTECTION:
        case BOT_SPEC_PALADIN_PROTECTION:
        case BOT_SPEC_PALADIN_RETRIBUTION:
        case BOT_SPEC_HUNTER_BEASTMASTERY:
        case BOT_SPEC_HUNTER_MARKSMANSHIP:
        case BOT_SPEC_HUNTER_SURVIVAL:
        case BOT_SPEC_ROGUE_ASSASINATION:
        case BOT_SPEC_ROGUE_COMBAT:
        case BOT_SPEC_ROGUE_SUBTLETY:
        case BOT_SPEC_SHAMAN_ENHANCEMENT:
        case BOT_SPEC_DRUID_FERAL:
            switch (proto->Class)
            {
                case ITEM_CLASS_WEAPON:
                    for (uint32 spellId : weapon_enchants_melee)
                    {
                        sInfo = sSpellMgr->AssertSpellInfo(spellId);
                        if (is_enchantable(proto, sInfo))
                            valid_enchant_ids.push_back(uint32(sInfo->GetEffect(EFFECT_0).MiscValue));
                    }
                    break;
                case ITEM_CLASS_ARMOR:
                    for (uint32 spellId : armor_enchants_melee)
                    {
                        sInfo = sSpellMgr->AssertSpellInfo(spellId);
                        if (is_enchantable(proto, sInfo))
                            valid_enchant_ids.push_back(uint32(sInfo->GetEffect(EFFECT_0).MiscValue));
                    }
                    break;
                default:
                    break;
            }
            break;
        default:
            break;
    }

    uint32 enchant_id;
    enchant_id = valid_enchant_ids.empty() ? 0 : valid_enchant_ids.size() == 1u ? valid_enchant_ids.front() : Bcore::Containers::SelectRandomContainerElement(valid_enchant_ids);
    if (enchant_id)
    {
        item->SetUInt32Value(ITEM_FIELD_ENCHANTMENT_1_1 + PERM_ENCHANTMENT_SLOT*MAX_ENCHANTMENT_OFFSET + ENCHANTMENT_ID_OFFSET, enchant_id);
        item->SetUInt32Value(ITEM_FIELD_ENCHANTMENT_1_1 + PERM_ENCHANTMENT_SLOT*MAX_ENCHANTMENT_OFFSET + ENCHANTMENT_DURATION_OFFSET, 0);
        item->SetUInt32Value(ITEM_FIELD_ENCHANTMENT_1_1 + PERM_ENCHANTMENT_SLOT*MAX_ENCHANTMENT_OFFSET + ENCHANTMENT_CHARGES_OFFSET, 0);
        result = true;
    }

    //gems
    constexpr std::array<uint32, 5> gems_caster{ 40132, 40135, 40123, 40127, 40128 };
    constexpr std::array<uint32, 6> gems_melee{ 40136, 40140, 40124, 40125, 40127, 40128 };

    for (auto i : NPCBots::index_array<uint8, MAX_ITEM_PROTO_SOCKETS>)
    {
        valid_enchant_ids.clear();
        switch (spec)
        {
            case BOT_SPEC_PALADIN_HOLY:
            case BOT_SPEC_PRIEST_DISCIPLINE:
            case BOT_SPEC_PRIEST_HOLY:
            case BOT_SPEC_PRIEST_SHADOW:
            case BOT_SPEC_SHAMAN_ELEMENTAL:
            case BOT_SPEC_SHAMAN_RESTORATION:
            case BOT_SPEC_MAGE_ARCANE:
            case BOT_SPEC_MAGE_FIRE:
            case BOT_SPEC_MAGE_FROST:
            case BOT_SPEC_WARLOCK_AFFLICTION:
            case BOT_SPEC_WARLOCK_DEMONOLOGY:
            case BOT_SPEC_WARLOCK_DESTRUCTION:
            case BOT_SPEC_DRUID_BALANCE:
            case BOT_SPEC_DRUID_RESTORATION:
                for (uint32 gId : gems_caster)
                {
                    GemPropertiesEntry const* gprops = sGemPropertiesStore.LookupEntry(sObjectMgr->GetItemTemplate(gId)->GemProperties);
                    if (gprops->color & proto->Socket[i].Color)
                        valid_enchant_ids.push_back(gprops->spellitemenchantement);
                }
                break;
            case BOT_SPEC_DK_BLOOD:
            case BOT_SPEC_DK_FROST:
            case BOT_SPEC_DK_UNHOLY:
            case BOT_SPEC_WARRIOR_ARMS:
            case BOT_SPEC_WARRIOR_FURY:
            case BOT_SPEC_WARRIOR_PROTECTION:
            case BOT_SPEC_PALADIN_PROTECTION:
            case BOT_SPEC_PALADIN_RETRIBUTION:
            case BOT_SPEC_HUNTER_BEASTMASTERY:
            case BOT_SPEC_HUNTER_MARKSMANSHIP:
            case BOT_SPEC_HUNTER_SURVIVAL:
            case BOT_SPEC_ROGUE_ASSASINATION:
            case BOT_SPEC_ROGUE_COMBAT:
            case BOT_SPEC_ROGUE_SUBTLETY:
            case BOT_SPEC_SHAMAN_ENHANCEMENT:
            case BOT_SPEC_DRUID_FERAL:
                for (uint32 gId : gems_melee)
                {
                    GemPropertiesEntry const* gprops = sGemPropertiesStore.LookupEntry(sObjectMgr->GetItemTemplate(gId)->GemProperties);
                    if (gprops->color & proto->Socket[i].Color)
                        valid_enchant_ids.push_back(gprops->spellitemenchantement);
                }
                break;
            default:
                break;
        }

        enchant_id = valid_enchant_ids.empty() ? 0 : valid_enchant_ids.size() == 1u ? valid_enchant_ids.front() : Bcore::Containers::SelectRandomContainerElement(valid_enchant_ids);
        if (enchant_id)
        {
            item->SetUInt32Value(ITEM_FIELD_ENCHANTMENT_1_1 + (uint8(SOCK_ENCHANTMENT_SLOT) + i)*MAX_ENCHANTMENT_OFFSET + ENCHANTMENT_ID_OFFSET, enchant_id);
            item->SetUInt32Value(ITEM_FIELD_ENCHANTMENT_1_1 + (uint8(SOCK_ENCHANTMENT_SLOT) + i)*MAX_ENCHANTMENT_OFFSET + ENCHANTMENT_DURATION_OFFSET, 0);
            item->SetUInt32Value(ITEM_FIELD_ENCHANTMENT_1_1 + (uint8(SOCK_ENCHANTMENT_SLOT) + i)*MAX_ENCHANTMENT_OFFSET + ENCHANTMENT_CHARGES_OFFSET, 0);
            result = true;
        }
    }

    return result;
}

CreatureTemplate const* BotDataMgr::GetBotExtraCreatureTemplate(uint32 entry)
{
    CreatureTemplateContainer::const_iterator cit = _botsExtraCreatureTemplates.find(entry);
    return cit == _botsExtraCreatureTemplates.cend() ? nullptr : &cit->second;
}

EquipmentInfo const* BotDataMgr::GetBotEquipmentInfo(uint32 entry)
{
    decltype(_botsExtraCreatureEquipmentTemplates)::const_iterator cit = _botsExtraCreatureEquipmentTemplates.find(entry);
    if (cit == _botsExtraCreatureEquipmentTemplates.cend())
    {
        int8 eqId = 1;
        return sObjectMgr->GetEquipmentInfo(entry, eqId);
    }
    else
        return cit->second;
}

void BotDataMgr::AddNpcBotData(uint32 entry, uint32 roles, uint8 spec, uint32 faction)
{
    if (!_botsData.contains(entry))
    {
        _botsData.emplace(std::piecewise_construct, std::forward_as_tuple(entry), std::forward_as_tuple(roles, faction, spec));

        CharacterDatabasePreparedStatement* bstmt = CharacterDatabase.GetPreparedStatement(CHAR_INS_NPCBOT);
        //"INSERT INTO characters_npcbot (entry, roles, spec, faction) VALUES (?, ?, ?, ?)", CONNECTION_BOTH);
        bstmt->SetData(0, entry);
        bstmt->SetData(1, roles);
        bstmt->SetData(2, spec);
        bstmt->SetData(3, faction);
        CharacterDatabase.DirectExecute(bstmt);

        return;
    }

    BOT_LOG_ERROR("sql.sql", "BotDataMgr::AddNpcBotData(): trying to add new data but entry already exists! entry = {}", entry);
}
NpcBotData const* BotDataMgr::SelectNpcBotData(uint32 entry)
{
    NpcBotDataMap::const_iterator itr = _botsData.find(entry);
    return itr != _botsData.cend() ? &itr->second : nullptr;
}
void BotDataMgr::UpdateNpcBotData(uint32 entry, NpcBotDataUpdateType updateType, void* data)
{
    NpcBotDataMap::iterator itr = _botsData.find(entry);
    if (itr == _botsData.end())
        return;

    if (updateType == NPCBOT_UPDATE_OWNER)
    {
        uint32 const newOwner = *static_cast<uint32*>(data);
        if (newOwner && newOwner != itr->second.owner && !sLevelingChallengeMgr->CanRecruitNPCBots(newOwner))
        {
            BOT_LOG_WARN("npcbots", "Challenge restrictions rejected owner {} for bot {}", newOwner, entry);
            return;
        }
    }

    NpcBotData::SharedOwnersContainer allowedSharedOwners;
    if (updateType == NPCBOT_UPDATE_SHARED_OWNERS)
    {
        allowedSharedOwners = *static_cast<NpcBotData::SharedOwnersContainer*>(data);
        std::erase_if(allowedSharedOwners, [](uint32 ownerGuid)
        {
            return !sLevelingChallengeMgr->CanRecruitNPCBots(ownerGuid);
        });
        data = &allowedSharedOwners;
    }

    // Alt bots are a read-only projection of a real character.  Preserve
    // transient command state in memory, but never write a generated entry or
    // its cloned items to the character database.
    if (IsAltBotEntry(entry))
    {
        switch (updateType)
        {
            case NPCBOT_UPDATE_ROLES:
                itr->second.roles = *static_cast<uint32*>(data);
                break;
            case NPCBOT_UPDATE_SPEC:
                itr->second.spec = *static_cast<uint8*>(data);
                break;
            case NPCBOT_UPDATE_FACTION:
                itr->second.faction = *static_cast<uint32*>(data);
                break;
            case NPCBOT_UPDATE_SHARED_OWNERS:
                itr->second.shared_owners = *static_cast<NpcBotData::SharedOwnersContainer*>(data);
                break;
            case NPCBOT_UPDATE_DISABLED_SPELLS:
                itr->second.disabled_spells = *static_cast<NpcBotData::DisabledSpellsContainer*>(data);
                break;
            case NPCBOT_UPDATE_MISCVALUES:
                itr->second.miscvalues = *static_cast<NpcBotData::MiscValuesContainer*>(data);
                break;
            case NPCBOT_UPDATE_OWNER:
                if (*static_cast<uint32*>(data) != itr->second.owner)
                    BOT_LOG_WARN("npcbots", "Ignored owner mutation for alt bot entry {}", entry);
                break;
            case NPCBOT_UPDATE_EQUIPS:
            case NPCBOT_UPDATE_ERASE:
            case NPCBOT_UPDATE_TRANSMOG_ERASE:
                break;
            default:
                break;
        }
        return;
    }

    CharacterDatabasePreparedStatement* bstmt;
    switch (updateType)
    {
        case NPCBOT_UPDATE_OWNER:
        {
            if (itr->second.owner == *(uint32*)(data))
                break;
            itr->second.owner = *(uint32*)(data);
            itr->second.hire_time = itr->second.owner ? uint64(std::time(0)) : 1ULL;
            bstmt = CharacterDatabase.GetPreparedStatement(CHAR_UPD_NPCBOT_OWNER);
            //"UPDATE characters_npcbot SET owner = ?, hire_time = FROM_UNIXTIME(?) WHERE entry = ?", CONNECTION_ASYNC
            bstmt->SetData(0, itr->second.owner);
            bstmt->SetData(1, itr->second.hire_time);
            bstmt->SetData(2, entry);
            CharacterDatabase.Execute(bstmt);
            //break; //no break: erase transmogs
        }
        [[fallthrough]];
        case NPCBOT_UPDATE_TRANSMOG_ERASE:
            bstmt = CharacterDatabase.GetPreparedStatement(CHAR_DEL_NPCBOT_TRANSMOG);
            //"DELETE FROM characters_npcbot_transmog WHERE entry = ?", CONNECTION_ASYNC
            bstmt->SetData(0, entry);
            CharacterDatabase.Execute(bstmt);
            break;
        case NPCBOT_UPDATE_ROLES:
            itr->second.roles = *(uint32*)(data);
            bstmt = CharacterDatabase.GetPreparedStatement(CHAR_UPD_NPCBOT_ROLES);
            //"UPDATE character_npcbot SET roles = ? WHERE entry = ?", CONNECTION_ASYNC
            bstmt->SetData(0, itr->second.roles);
            bstmt->SetData(1, entry);
            CharacterDatabase.Execute(bstmt);
            break;
        case NPCBOT_UPDATE_SPEC:
            itr->second.spec = *(uint8*)(data);
            bstmt = CharacterDatabase.GetPreparedStatement(CHAR_UPD_NPCBOT_SPEC);
            //"UPDATE characters_npcbot SET spec = ? WHERE entry = ?", CONNECTION_ASYNCH
            bstmt->SetData(0, itr->second.spec);
            bstmt->SetData(1, entry);
            CharacterDatabase.Execute(bstmt);
            break;
        case NPCBOT_UPDATE_FACTION:
            itr->second.faction = *(uint32*)(data);
            bstmt = CharacterDatabase.GetPreparedStatement(CHAR_UPD_NPCBOT_FACTION);
            //"UPDATE characters_npcbot SET faction = ? WHERE entry = ?", CONNECTION_ASYNCH
            bstmt->SetData(0, itr->second.faction);
            bstmt->SetData(1, entry);
            CharacterDatabase.Execute(bstmt);
            break;
        case NPCBOT_UPDATE_SHARED_OWNERS:
        {
            NpcBotData::SharedOwnersContainer const* shared_owners = (NpcBotData::SharedOwnersContainer const*)(data);

            if (std::addressof(itr->second.shared_owners) != shared_owners)
                itr->second.shared_owners = *shared_owners;

            std::vector shared_owners_v(itr->second.shared_owners.cbegin(), itr->second.shared_owners.cend());
            std::ranges::sort(shared_owners_v);
            std::ostringstream ss;
            for (uint32 guid_low : shared_owners_v)
                ss << guid_low << ' ';

            bstmt = CharacterDatabase.GetPreparedStatement(CHAR_UPD_NPCBOT_SHARED_OWNERS);
            //"UPDATE characters_npcbot SET shared_owners = ? WHERE entry = ?", CONNECTION_ASYNC
            bstmt->SetData(0, ss.view());
            bstmt->SetData(1, entry);
            CharacterDatabase.Execute(bstmt);
            break;
        }
        case NPCBOT_UPDATE_DISABLED_SPELLS:
        {
            NpcBotData::DisabledSpellsContainer const* spells = (NpcBotData::DisabledSpellsContainer const*)(data);
            std::ostringstream ss;
            for (uint32 spellId : *spells)
                ss << spellId << ' ';

            bstmt = CharacterDatabase.GetPreparedStatement(CHAR_UPD_NPCBOT_DISABLED_SPELLS);
            //"UPDATE characters_npcbot SET spells_disabled = ? WHERE entry = ?", CONNECTION_ASYNCH
            bstmt->SetData(0, ss.view());
            bstmt->SetData(1, entry);
            CharacterDatabase.Execute(bstmt);
            break;
        }
        case NPCBOT_UPDATE_MISCVALUES:
        {
            NpcBotData::MiscValuesContainer const* miscvals = (NpcBotData::MiscValuesContainer const*)(data);
            std::ostringstream ss;
            for (auto [misc_type, misc_val] : *miscvals)
                ss << misc_type << ':' << misc_val << ' ';

            bstmt = CharacterDatabase.GetPreparedStatement(CHAR_UPD_NPCBOT_MISCVALUES);
            //"UPDATE characters_npcbot SET miscvalues = ? WHERE entry = ?", CONNECTION_ASYNCH
            bstmt->SetData(0, ss.view());
            bstmt->SetData(1, entry);
            CharacterDatabase.Execute(bstmt);
            break;
        }
        case NPCBOT_UPDATE_EQUIPS:
        {
            Item** items = (Item**)(data);
            bool clearedConsumedTemplate = false;
            for (uint8 slot = 0; slot <= BOT_SLOT_RANGED; ++slot)
                if (items[slot])
                    clearedConsumedTemplate =
                        itr->second.miscvalues.erase(NPCBots::ConsumedTemplateItemMiscFirst + slot) != 0 ||
                        clearedConsumedTemplate;

            EquipmentInfo const* einfo = BotDataMgr::GetBotEquipmentInfo(entry);

            CharacterDatabaseTransaction trans = CharacterDatabase.BeginTransaction();

            bstmt = CharacterDatabase.GetPreparedStatement(CHAR_UPD_NPCBOT_EQUIP);
            //"UPDATE character_npcbot SET equipMhEx = ?, equipOhEx = ?, equipRhEx = ?, equipHead = ?, equipShoulders = ?, equipChest = ?, equipWaist = ?, equipLegs = ?,
            //equipFeet = ?, equipWrist = ?, equipHands = ?, equipBack = ?, equipBody = ?, equipFinger1 = ?, equipFinger2 = ?, equipTrinket1 = ?, equipTrinket2 = ?, equipNeck = ? WHERE entry = ?", CONNECTION_ASYNC
            CharacterDatabasePreparedStatement* stmt;
            uint8 k;
            for (k = BOT_SLOT_MAINHAND; k != BOT_INVENTORY_SIZE; ++k)
            {
                itr->second.equips[k] = items[k] ? items[k]->GetGUID().GetCounter() : 0;
                if (Item const* botitem = items[k])
                {
                    // A player-owned item remains a real stored instance even
                    // when its entry happens to match this bot's template
                    // weapon.  Only ownerless, unmodified template gear is
                    // synthetic standard equipment.
                    bool const standard = k <= BOT_SLOT_RANGED && !botitem->GetOwnerGUID().IsPlayer() &&
                        einfo->ItemEntry[k] == botitem->GetEntry() && !BotItemHasStoredEnchantments(botitem) &&
                        !BotItemHasSpentCharges(botitem);
                    if (standard)
                    {
                        itr->second.equips[k] = 0;
                        bstmt->SetData(k, uint32(0));
                        continue;
                    }

                    uint8 index = 0;
                    stmt = CharacterDatabase.GetPreparedStatement(CHAR_REP_ITEM_INSTANCE);
                    //REPLACE INTO item_instance (itemEntry, owner_guid, creatorGuid, giftCreatorGuid, count, duration, charges, flags, enchantments, randomPropertyId, durability, playedTime, text, guid)
                    //VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", CONNECTION_ASYNC : 0-13
                    stmt->SetData(  index, botitem->GetEntry());
                    stmt->SetData(++index, botitem->GetOwnerGUID().GetCounter());
                    stmt->SetData(++index, botitem->GetGuidValue(ITEM_FIELD_CREATOR).GetCounter());
                    stmt->SetData(++index, botitem->GetGuidValue(ITEM_FIELD_GIFTCREATOR).GetCounter());
                    stmt->SetData(++index, botitem->GetCount());
                    stmt->SetData(++index, botitem->GetUInt32Value(ITEM_FIELD_DURATION));

                    std::ostringstream ssSpells;
                    for (auto i : NPCBots::index_array<uint8, MAX_ITEM_PROTO_SPELLS>)
                        ssSpells << botitem->GetSpellCharges(i) << ' ';
                    stmt->SetData(++index, ssSpells.str());

                    stmt->SetData(++index, botitem->GetUInt32Value(ITEM_FIELD_FLAGS));

                    std::ostringstream ssEnchants;
                    for (auto i : NPCBots::index_array<uint8, MAX_ENCHANTMENT_SLOT>)
                    {
                        ssEnchants << botitem->GetEnchantmentId(EnchantmentSlot(i)) << ' ';
                        ssEnchants << botitem->GetEnchantmentDuration(EnchantmentSlot(i)) << ' ';
                        ssEnchants << botitem->GetEnchantmentCharges(EnchantmentSlot(i)) << ' ';
                    }
                    stmt->SetData(++index, ssEnchants.str());

                    stmt->SetData (++index, int16(botitem->GetItemRandomPropertyId()));
                    stmt->SetData(++index, uint16(botitem->GetUInt32Value(ITEM_FIELD_DURABILITY)));
                    stmt->SetData(++index, botitem->GetUInt32Value(ITEM_FIELD_CREATE_PLAYED_TIME));
                    stmt->SetData(++index, botitem->GetText());
                    stmt->SetData(++index, botitem->GetGUID().GetCounter());

                    trans->Append(stmt);

                    Item::DeleteFromInventoryDB(trans, botitem->GetGUID().GetCounter()); //prevent duplicates

                    bstmt->SetData(k, botitem->GetGUID().GetCounter());
                }
                else
                    bstmt->SetData(k, uint32(0));
            }

            bstmt->SetData(k, entry);
            trans->Append(bstmt);
            if (clearedConsumedTemplate)
            {
                std::ostringstream values;
                for (auto const& [key, value] : itr->second.miscvalues)
                    values << key << ':' << value << ' ';
                CharacterDatabasePreparedStatement* misc =
                    CharacterDatabase.GetPreparedStatement(CHAR_UPD_NPCBOT_MISCVALUES);
                misc->SetData(0, values.str());
                misc->SetData(1, entry);
                trans->Append(misc);
            }
            CharacterDatabase.CommitTransaction(trans);
            break;
        }
        case NPCBOT_UPDATE_ERASE:
        {
            NpcBotDataMap::iterator bitr = _botsData.find(entry);
            ASSERT(bitr != _botsData.end());
            _botsData.erase(bitr);
            bstmt = CharacterDatabase.GetPreparedStatement(CHAR_DEL_NPCBOT);
            //"DELETE FROM characters_npcbot WHERE entry = ?", CONNECTION_BOTH
            bstmt->SetData(0, entry);
            CharacterDatabase.DirectExecute(bstmt);
            break;
        }
        default:
            BOT_LOG_ERROR("sql.sql", "BotDataMgr:UpdateNpcBotData: unhandled updateType {}", uint32(updateType));
            break;
    }
}
void BotDataMgr::UpdateNpcBotDataAll(uint32 playerGuid, NpcBotDataUpdateType updateType, void* data)
{
    CharacterDatabaseTransaction trans = CharacterDatabase.BeginTransaction();
    CharacterDatabasePreparedStatement* bstmt;
    uint32 newowner = *(uint32*)(data);
    switch (updateType)
    {
        case NPCBOT_UPDATE_OWNER:
            ASSERT(newowner == 0);
            bstmt = CharacterDatabase.GetPreparedStatement(CHAR_UPD_NPCBOT_EQUIP_RESET_ALL);
            //"UPDATE characters_npcbot SET equipMhEx = 0, equipOhEx = 0, equipRhEx = 0, equipHead = 0, equipShoulders = 0, equipChest = 0, equipWaist = 0, equipLegs = 0, equipFeet = 0, "
            //"equipWrist = 0, equipHands = 0, equipBack = 0, equipBody = 0, equipFinger1 = 0, equipFinger2 = 0, equipTrinket1 = 0, equipTrinket2 = 0, equipNeck = 0 WHERE owner = ?", CONNECTION_ASYNC
            bstmt->SetData(0, playerGuid);
            trans->Append(bstmt);
            bstmt = CharacterDatabase.GetPreparedStatement(CHAR_DEL_NPCBOT_TRANSMOG_ALL);
            //"DELETE FROM characters_npcbot_transmog WHERE entry IN (SELECT entry FROM characters_npcbot WHERE owner = ?)", CONNECTION_ASYNC
            bstmt->SetData(0, playerGuid);
            trans->Append(bstmt);
            bstmt = CharacterDatabase.GetPreparedStatement(CHAR_UPD_NPCBOT_SHARED_OWNERS_ALL);
            //"UPDATE characters_npcbot SET shared_owners = NULL WHERE owner = ?", CONNECTION_ASYNC
            bstmt->SetData(0, playerGuid);
            trans->Append(bstmt);
            bstmt = CharacterDatabase.GetPreparedStatement(CHAR_UPD_NPCBOT_OWNER_ALL);
            //"UPDATE characters_npcbot SET owner = ?, hire_time = FROM_UNIXTIME(?) WHERE owner = ?", CONNECTION_ASYNC
            bstmt->SetData(0, newowner);
            bstmt->SetData(1, uint64(1ULL));
            bstmt->SetData(2, playerGuid);
            trans->Append(bstmt);
            break;
        default:
            BOT_LOG_ERROR("sql.sql", "BotDataMgr:UpdateNpcBotDataAll: unhandled updateType {}", uint32(updateType));
            break;
    }

    if (trans->GetSize() > 0)
        CharacterDatabase.CommitTransaction(trans);
}

void BotDataMgr::SaveNpcBotStats(NpcBotStats const& stats)
{
    if (IsAltBotEntry(stats.entry))
        return;

    CharacterDatabasePreparedStatement* bstmt = CharacterDatabase.GetPreparedStatement(CHAR_REP_NPCBOT_STATS);
    //"REPLACE INTO characters_npcbot_stats
    //(entry, maxhealth, maxpower, strength, agility, stamina, intellect, spirit, armor, defense,
    //resHoly, resFire, resNature, resFrost, resShadow, resArcane, blockPct, dodgePct, parryPct, critPct,
    //attackPower, spellPower, spellPen, hastePct, hitBonusPct, expertise, armorPenPct) VALUES
    //(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", CONNECTION_ASYNC

    uint32 index = 0;
    bstmt->SetData(  index, stats.entry);
    bstmt->SetData(++index, stats.maxhealth);
    bstmt->SetData(++index, stats.maxpower);
    bstmt->SetData(++index, stats.strength);
    bstmt->SetData(++index, stats.agility);
    bstmt->SetData(++index, stats.stamina);
    bstmt->SetData(++index, stats.intellect);
    bstmt->SetData(++index, stats.spirit);
    bstmt->SetData(++index, stats.armor);
    bstmt->SetData(++index, stats.defense);
    bstmt->SetData(++index, stats.resHoly);
    bstmt->SetData(++index, stats.resFire);
    bstmt->SetData(++index, stats.resNature);
    bstmt->SetData(++index, stats.resFrost);
    bstmt->SetData(++index, stats.resShadow);
    bstmt->SetData(++index, stats.resArcane);
    bstmt->SetData(++index, stats.blockPct);
    bstmt->SetData(++index, stats.dodgePct);
    bstmt->SetData(++index, stats.parryPct);
    bstmt->SetData(++index, stats.critPct);
    bstmt->SetData(++index, stats.attackPower);
    bstmt->SetData(++index, stats.spellPower);
    bstmt->SetData(++index, stats.spellPen);
    bstmt->SetData(++index, stats.hastePct);
    bstmt->SetData(++index, stats.hitBonusPct);
    bstmt->SetData(++index, stats.expertise);
    bstmt->SetData(++index, stats.armorPenPct);

    CharacterDatabase.Execute(bstmt);
}

NpcBotAppearanceData const* BotDataMgr::SelectNpcBotAppearance(uint32 entry)
{
    NpcBotAppearanceDataMap::const_iterator itr = _botsAppearanceData.find(entry);
    return itr != _botsAppearanceData.cend() ? &itr->second : nullptr;
}

NpcBotExtras const* BotDataMgr::SelectNpcBotExtras(uint32 entry)
{
    NpcBotExtrasMap::const_iterator itr = _botsExtras.find(entry);
    return itr != _botsExtras.cend() ? &itr->second : nullptr;
}

NpcBotTransmogData const* BotDataMgr::SelectNpcBotTransmogs(uint32 entry)
{
    NpcBotTransmogDataMap::const_iterator itr = _botsTransmogData.find(entry);
    return itr != _botsTransmogData.cend() ? &itr->second : nullptr;
}
void BotDataMgr::UpdateNpcBotTransmogData(uint32 entry, uint8 slot, uint32 item_id, int32 fake_id, bool update_db)
{
    ASSERT(slot < BOT_TRANSMOG_INVENTORY_SIZE);

    if (IsAltBotEntry(entry))
        return;

    _botsTransmogData.try_emplace(entry, NpcBotTransmogData{});
    _botsTransmogData.at(entry).transmogs[slot] = { item_id, fake_id };

    if (update_db)
    {
        CharacterDatabasePreparedStatement* bstmt = CharacterDatabase.GetPreparedStatement(CHAR_REP_NPCBOT_TRANSMOG);
        //"REPLACE INTO characters_npcbot_transmog (entry, slot, item_id, fake_id) VALUES (?, ?, ?, ?)", CONNECTION_ASYNC
        bstmt->SetData(0, entry);
        bstmt->SetData(1, slot);
        bstmt->SetData(2, item_id);
        bstmt->SetData(3, fake_id);
        CharacterDatabase.Execute(bstmt);
    }
}

void BotDataMgr::ResetNpcBotTransmogData(uint32 entry, bool update_db)
{
    if (IsAltBotEntry(entry))
        return;

    NpcBotTransmogDataMap::iterator itr = _botsTransmogData.find(entry);
    if (itr == _botsTransmogData.end())
        return;

    auto& transmog_data = itr->second;

    if (update_db)
    {
        CharacterDatabaseTransaction trans = CharacterDatabase.BeginTransaction();
        for (auto i : NPCBots::index_array<uint8, BOT_TRANSMOG_INVENTORY_SIZE>)
        {
            if (transmog_data.transmogs[i].first == 0 && transmog_data.transmogs[i].second == -1)
                continue;

            CharacterDatabasePreparedStatement* bstmt = CharacterDatabase.GetPreparedStatement(CHAR_REP_NPCBOT_TRANSMOG);
            //"REPLACE INTO characters_npcbot_transmog (entry, slot, item_id, fake_id) VALUES (?, ?, ?, ?)", CONNECTION_ASYNC
            bstmt->SetData(0, entry);
            bstmt->SetData(1, i);
            bstmt->SetData(2, 0);
            bstmt->SetData(3, -1);
            trans->Append(bstmt);
        }

        if (trans->GetSize() > 0)
            CharacterDatabase.CommitTransaction(trans);
    }

    for (auto i : NPCBots::index_array<uint8, BOT_TRANSMOG_INVENTORY_SIZE>)
        transmog_data.transmogs[i] = { 0, -1 };
}

void BotDataMgr::RegisterBot(Creature const* bot)
{
    if (!bot)
        return;

    std::unique_lock<std::shared_mutex> lock(*GetLock());

    if (_existingBots.find(bot) != _existingBots.end())
    {
        BOT_LOG_ERROR("entities.unit",
            "BotDataMgr::RegisterBot: bot {} ({}) already registered!",
            bot->GetEntry(), bot->GetName().c_str());
        return;
    }

    _existingBots.insert(bot);

    // Alt projections are already represented by their real character row and
    // must not be mirrored into the optional fake-player ambience table.
    if (IsAltBotEntry(bot->GetEntry()))
        return;

    uint8 botClass = bot->GetBotClass();
    std::string Botname = bot->GetName();
    uint8 Botlevel = bot->GetLevel();
    uint8 Botrace = bot->getRace();
    uint8 Botgender = bot->GetGender();
    uint32 Botzone = bot->GetZoneId();

    std::string Botguild;
    switch (botClass)
    {
    case CLASS_HUNTER:       Botguild = "Fat Kids Lag IRL";      break;
    case CLASS_WARLOCK:      Botguild = "Shadow Covenant";       break;
    case CLASS_MAGE:         Botguild = "Arcane Pinnacle";       break;
    case CLASS_PALADIN:      Botguild = "The Silver Hand";       break;
    case CLASS_PRIEST:       Botguild = "Holy Hymn";             break;
    case CLASS_DEATH_KNIGHT: Botguild = "Ebon Blade Vanguard";   break;
    case CLASS_DRUID:        Botguild = "Breath of Nature";      break;
    case CLASS_WARRIOR:      Botguild = "Ironblood Vanguard";    break;
    case CLASS_ROGUE:        Botguild = "Rogues' League";        break;
    case CLASS_SHAMAN:       Botguild = "Wrath of the Elements"; break;
    default:                 Botguild = "Nameless Clan";         break;
    }

    CharacterDatabase.EscapeString(Botname);
    CharacterDatabase.EscapeString(Botguild);

    std::string query = fmt::format(
        "INSERT INTO `custom_fake_players` "
        "(`name`, `guild`, `level`, `class`, `race`, `gender`, `zone`) "
        "VALUES ('{}', '{}', {}, {}, {}, {}, {}) "
        "ON DUPLICATE KEY UPDATE "
        "`guild`='{}', `level`={}, `class`={}, `race`={}, `gender`={}, `zone`={}",
        Botname, Botguild, Botlevel, botClass, Botrace, Botgender, Botzone,
        Botguild, Botlevel, botClass, Botrace, Botgender, Botzone
    );

    if (sWorld->getBoolConfig(CONFIG_INCLUDE_FAKE_PLAYERS))
        CharacterDatabase.Execute(query);
}
void BotDataMgr::UnregisterBot(Creature const* bot)
{
    std::unique_lock lock(*GetLock());

    if (!_existingBots.contains(bot))
    {
        BOT_LOG_ERROR("entities.unit", "BotDataMgr::UnregisterBot: bot {} ({}) not found!", bot->GetEntry(), bot->GetName());
        return;
    }

    _existingBots.erase(bot);

    if (_botsExtraCreaturesToDespawn.contains(bot->GetEntry()) || _altBotsAwaitingDelete.contains(bot->GetEntry()))
        sBotGen->CleanExtraBotData(bot);

    //BOT_LOG_ERROR("entities.unit", "BotDataMgr::UnregisterBot: unregistered bot %u (%s)", bot->GetEntry(), bot->GetName().c_str());
}
Creature const* BotDataMgr::FindBot(uint32 entry)
{
    std::shared_lock lock(*GetLock());

    auto it = std::ranges::find_if(_existingBots, [entry](Creature const* bot) { return bot->GetEntry() == entry; });
    return it != _existingBots.cend() ? *it : nullptr;
}
Creature const* BotDataMgr::FindBot(std::string_view name, LocaleConstant loc, std::vector<uint32> const* not_ids)
{
    std::wstring wname;
    if (Utf8toWStr(name, wname))
    {
        wstrToLower(wname);
        std::shared_lock lock(*GetLock());
        for (Creature const* bot : _existingBots)
        {
            if (not_ids && std::ranges::find(*not_ids, bot->GetEntry()) != not_ids->cend())
                continue;

            std::string_view basename = bot->GetName();
            if (CreatureLocale const* creatureInfo = sObjectMgr->GetCreatureLocale(bot->GetEntry()))
            {
                if (creatureInfo->Name.size() > loc && !creatureInfo->Name[loc].empty())
                    basename = creatureInfo->Name[loc];
            }

            std::wstring wbname;
            if (!Utf8toWStr(basename, wbname))
                continue;

            wstrToLower(wbname);
            if (wbname == wname)
                return bot;
        }
    }

    return nullptr;
}

NpcBotRegistry const& BotDataMgr::GetExistingNPCBots()
{
    return _existingBots;
}

void BotDataMgr::GetNPCBotGuidsByOwner(std::vector<ObjectGuid> &guids_vec, ObjectGuid owner_guid, bool count_shared)
{
    ASSERT(AllBotsLoaded());

    std::shared_lock lock(*GetLock());

    for (Creature const* bot : _existingBots)
    {
        if (_botsData.at(bot->GetEntry()).owner == owner_guid.GetCounter() || (count_shared && _botsData.at(bot->GetEntry()).shared_owners.contains(owner_guid.GetCounter())))
            guids_vec.push_back(bot->GetGUID());
    }
}

ObjectGuid BotDataMgr::GetNPCBotGuid(uint32 entry)
{
    ASSERT(AllBotsLoaded());

    std::shared_lock lock(*GetLock());

    for (Creature const* bot : _existingBots)
    {
        if (bot->GetEntry() == entry)
            return bot->GetGUID();
    }

    return ObjectGuid::Empty;
}

std::vector<uint32> BotDataMgr::GetExistingNPCBotIds()
{
    ASSERT(AllBotsLoaded());

    std::vector<uint32> existing_ids;
    existing_ids.reserve(_botsData.size());
    for (auto const& [bot_id, _] : _botsData)
        existing_ids.push_back(bot_id);

    return existing_ids;
}

uint8 BotDataMgr::GetOwnedBotsCount(ObjectGuid owner_guid, uint32 class_mask, bool count_shared)
{
    uint8 count = 0;
    for (auto const& [bot_id, bot_data] : _botsData)
        if ((bot_data.owner == owner_guid.GetCounter() || (count_shared && bot_data.shared_owners.contains(owner_guid.GetCounter()))) &&
            (!class_mask || !!(class_mask & (1u << (_botsExtras.at(bot_id).bclass - 1)))))
            ++count;
    return count;
}

std::vector<uint32> BotDataMgr::GetOwnedBotEntries(ObjectGuid ownerGuid, bool countShared)
{
    std::vector<uint32> entries;
    for (auto const& [entry, data] : _botsData)
        if ((data.owner == ownerGuid.GetCounter()
            || (countShared && data.shared_owners.contains(ownerGuid.GetCounter())))
            && !IsAltBotPendingDespawn(entry))
            entries.push_back(entry);
    return entries;
}

uint8 BotDataMgr::GetAccountBotsCount(uint32 account_id)
{
    CharacterDatabasePreparedStatement* stmt = CharacterDatabase.GetPreparedStatement(CHAR_SEL_NPCBOT_ACC_BOT_COUNT);
    stmt->SetData(0, account_id);

    PreparedQueryResult result = CharacterDatabase.Query(stmt);
    if (result)
        return (*result)[0].Get<uint64>();

    return 0;
}

uint32 BotDataMgr::GetAccountHeroBotsCount(uint32 account_id)
{
    uint32 count = 0;
    for (auto const& [botId, botData] : _botsData)
    {
        // Runtime-generated dungeon, battleground, wandering, and alt bots are not persistent hires.
        if (!botData.owner || _botsExtraCreatureTemplates.contains(botId) ||
            !IsHeroExClass(_botsExtras.at(botId).bclass))
            continue;

        ObjectGuid const ownerGuid = ObjectGuid::Create<HighGuid::Player>(botData.owner);
        if (sCharacterCache->GetCharacterAccountIdByGuid(ownerGuid) == account_id)
            ++count;
    }

    return count;
}

uint8 BotDataMgr::GetLevelBonusForBotRank(uint32 rank)
{
    switch (rank)
    {
        case CREATURE_ELITE_RARE:
            return 1;
        case CREATURE_ELITE_ELITE:
            return 2;
        case CREATURE_ELITE_RAREELITE:
            return 3;
        default:
            return 0;
    }
}

uint8 BotDataMgr::GetMinLevelForMapId(uint32 mapId)
{
    decltype(_wpMinSpawnLevelPerMapId)::const_iterator cit = _wpMinSpawnLevelPerMapId.find(mapId);
    if (cit != _wpMinSpawnLevelPerMapId.cend())
        return cit->second;

    switch (mapId)
    {
        case 0:
        case 1:
            return 1;
        case 530:
            return 61;
        case 571:
            return 71;
        default:
            return 1;
    }
}
uint8 BotDataMgr::GetMaxLevelForMapId(uint32 mapId)
{
    decltype(_wpMaxSpawnLevelPerMapId)::const_iterator cit = _wpMaxSpawnLevelPerMapId.find(mapId);
    if (cit != _wpMaxSpawnLevelPerMapId.cend())
        return cit->second;

    switch (mapId)
    {
        case 0:
        case 1:
            return 60;
        case 530:
            return 70;
        case 571:
            return 80;
        default:
            return 80;
    }
}

uint8 BotDataMgr::GetMinLevelForBotClass(uint8 m_class)
{
    switch (m_class)
    {
        case BOT_CLASS_DEATH_KNIGHT:
            return 55;
        case BOT_CLASS_ARCHMAGE:
        case BOT_CLASS_SPELLBREAKER:
        case BOT_CLASS_NECROMANCER:
            return 20;
        case BOT_CLASS_DARK_RANGER:
            return 40;
        case BOT_CLASS_SPHYNX:
        case BOT_CLASS_DREADLORD:
            return 60;
        default:
            return 1;
    }
}

int32 BotDataMgr::GetBotBaseReputation(Creature const* bot, FactionEntry const* factionEntry)
{
    if (!factionEntry)
        return 0;

    if (bot->IsNPCBotPet())
        bot = bot->GetBotPetAI()->GetPetsOwner();

    uint32 raceMask = GetDefaultFactionForBotRaceClass(bot->GetBotClass(), bot->GetRace()) == FACTION_TEMPLATE_NEUTRAL_HOSTILE ? 0 : bot->GetRaceMask();
    uint32 classMask = bot->GetClassMask();

    int32 minRep = 42999;
    for (auto i : NPCBots::index_array<uint8, std::size(decltype(FactionEntry::BaseRepValue){})>)
    {
        if (raceMask == 0)
            minRep = std::min<int32>(minRep, factionEntry->BaseRepValue[i]);
        if ((factionEntry->BaseRepRaceMask[i] & raceMask || (factionEntry->BaseRepRaceMask[i] == 0 && factionEntry->BaseRepClassMask[i] != 0)) &&
            (factionEntry->BaseRepClassMask[i] & classMask || factionEntry->BaseRepClassMask[i] == 0))
        {
            return factionEntry->BaseRepValue[i];
        }
    }

    return std::min<int32>(minRep, 0);
}

uint32 BotDataMgr::GetDefaultFactionForBotRaceClass(uint8 bot_class, uint8 bot_race)
{
    if (bot_class >= BOT_CLASS_EX_START)
        return uint32(FACTION_TEMPLATE_NEUTRAL_HOSTILE);

    ChrRacesEntry const* rentry = sChrRacesStore.LookupEntry(bot_race);
    return rentry ? rentry->FactionID : uint32(FACTION_TEMPLATE_NEUTRAL_HOSTILE);
}

TeamId BotDataMgr::GetTeamIdForFaction(uint32 factionTemplateId)
{
    if (FactionTemplateEntry const* fte = sFactionTemplateStore.LookupEntry(factionTemplateId))
    {
        if (fte->ourMask & FACTION_MASK_ALLIANCE)
            return TEAM_ALLIANCE;
        else if (fte->ourMask & FACTION_MASK_HORDE)
            return TEAM_HORDE;
    }

    return TEAM_NEUTRAL;
}

uint32 BotDataMgr::GetTeamForFaction(uint32 factionTemplateId)
{
    switch (GetTeamIdForFaction(factionTemplateId))
    {
        case TEAM_ALLIANCE:
            return ALLIANCE;
        case TEAM_HORDE:
            return HORDE;
        default:
            return TEAM_OTHER;
    }
}

uint32 BotDataMgr::GetFirstRoleInMask(uint32 roles_mask)
{
    for (uint32 i = 1u; i < BOT_MAX_ROLE; i <<= 1u)
        if (roles_mask & i)
            return i;
    return roles_mask;
}

uint32 BotDataMgr::LFGToBotRoles(uint8 roles_mask)
{
    using enum lfg::LfgRoles;
    uint32 new_roles = 0;
    if (roles_mask & PLAYER_ROLE_TANK)
        new_roles |= BOT_ROLE_TANK;
    if (roles_mask & PLAYER_ROLE_HEALER)
        new_roles |= BOT_ROLE_HEAL;
    if (roles_mask & PLAYER_ROLE_DAMAGE)
        new_roles |= BOT_ROLE_DPS;
    return new_roles;
}
uint8 BotDataMgr::BotToLFGRoles(uint32 roles_mask, bool first_in_mask)
{
    using enum lfg::LfgRoles;
    uint8 new_roles = 0;
    if (roles_mask & BOT_ROLE_TANK)
        new_roles |= PLAYER_ROLE_TANK;
    if (roles_mask & BOT_ROLE_HEAL)
        if (!first_in_mask || !new_roles)
            new_roles |= PLAYER_ROLE_HEALER;
    if (roles_mask & BOT_ROLE_DPS)
        if (!first_in_mask || !new_roles)
            new_roles |= PLAYER_ROLE_DAMAGE;
    return new_roles;
}
uint32 BotDataMgr::DefaultRolesForClass(uint8 m_class, uint8 spec)
{
    uint32 roleMask = BOT_ROLE_DPS;

    //if (bot_ai::IsHealingClass(m_class))
    //    roleMask |= BOT_ROLE_HEAL;

    if (!BotDataMgr::IsMeleeClass(m_class))
    {
        switch (spec)
        {
            case BOT_SPEC_SHAMAN_ENHANCEMENT:
            case BOT_SPEC_DRUID_FERAL:
                break;
            default:
                roleMask |= BOT_ROLE_RANGED;
                break;
        }
    }

    return roleMask;
}

uint32 BotDataMgr::GetViableRolesForClass(uint8 bot_class)
{
    uint32 roles;
    switch (bot_class)
    {
        case BOT_CLASS_WARRIOR:     roles = BOT_ROLE_DPS | BOT_ROLE_TANK;                 break;
        case BOT_CLASS_PALADIN:     roles = BOT_ROLE_DPS | BOT_ROLE_TANK | BOT_ROLE_HEAL; break;
        case BOT_CLASS_HUNTER:      roles = BOT_ROLE_DPS;                                 break;
        case BOT_CLASS_ROGUE:       roles = BOT_ROLE_DPS;                                 break;
        case BOT_CLASS_PRIEST:      roles = BOT_ROLE_DPS | BOT_ROLE_HEAL;                 break;
        case BOT_CLASS_DEATH_KNIGHT:roles = BOT_ROLE_DPS | BOT_ROLE_TANK;                 break;
        case BOT_CLASS_SHAMAN:      roles = BOT_ROLE_DPS | BOT_ROLE_HEAL;                 break;
        case BOT_CLASS_MAGE:        roles = BOT_ROLE_DPS;                                 break;
        case BOT_CLASS_WARLOCK:     roles = BOT_ROLE_DPS;                                 break;
        case BOT_CLASS_DRUID:       roles = BOT_ROLE_DPS | BOT_ROLE_TANK | BOT_ROLE_HEAL; break;
        case BOT_CLASS_CRYPT_LORD:  roles = BOT_ROLE_DPS | BOT_ROLE_TANK;                 break;
        case BOT_CLASS_BM:
        case BOT_CLASS_SPHYNX:
        case BOT_CLASS_ARCHMAGE:
        case BOT_CLASS_DREADLORD:
        case BOT_CLASS_SPELLBREAKER:
        case BOT_CLASS_DARK_RANGER:
        case BOT_CLASS_NECROMANCER:
        case BOT_CLASS_SEA_WITCH:   roles = BOT_ROLE_DPS;                                 break;
        default:                    roles = BOT_ROLE_DPS;                                 break;
    }
    return roles;
}

uint8 BotDataMgr::SelectBotSpecForRoles(uint8 bot_class, uint32 bot_roles)
{
    std::vector<uint8> specs;
    specs.reserve(3);
    switch (bot_class)
    {
        case BOT_CLASS_WARRIOR:
            if (bot_roles & BOT_ROLE_TANK)
                specs.push_back(BOT_SPEC_WARRIOR_PROTECTION);
            else
            {
                specs.push_back(BOT_SPEC_WARRIOR_ARMS);
                specs.push_back(BOT_SPEC_WARRIOR_FURY);
            }
            break;
        case BOT_CLASS_PALADIN:
            if (bot_roles & BOT_ROLE_HEAL)
                specs.push_back(BOT_SPEC_PALADIN_HOLY);
            else if (bot_roles & BOT_ROLE_TANK)
                specs.push_back(BOT_SPEC_PALADIN_PROTECTION);
            else
                specs.push_back(BOT_SPEC_PALADIN_RETRIBUTION);
            break;
        case BOT_CLASS_HUNTER:
            specs.push_back(BOT_SPEC_HUNTER_BEASTMASTERY);
            specs.push_back(BOT_SPEC_HUNTER_MARKSMANSHIP);
            specs.push_back(BOT_SPEC_HUNTER_SURVIVAL);
            break;
        case BOT_CLASS_ROGUE:
            specs.push_back(BOT_SPEC_ROGUE_ASSASINATION);
            specs.push_back(BOT_SPEC_ROGUE_COMBAT);
            specs.push_back(BOT_SPEC_ROGUE_SUBTLETY);
            break;
        case BOT_CLASS_PRIEST:
            if (bot_roles & BOT_ROLE_HEAL)
            {
                specs.push_back(BOT_SPEC_PRIEST_DISCIPLINE);
                specs.push_back(BOT_SPEC_PRIEST_HOLY);
            }
            else
                specs.push_back(BOT_SPEC_PRIEST_SHADOW);
            break;
            //Dinkle Add: DKs can be tanks or dps, no heal spec, so show all 3 specs for selection if tank role is selected, otherwise show all 3 specs for selection
        case BOT_CLASS_DEATH_KNIGHT:
            specs.push_back(BOT_SPEC_DK_BLOOD);
            specs.push_back(BOT_SPEC_DK_FROST);
            specs.push_back(BOT_SPEC_DK_UNHOLY);
            break;
            //end Dinkle
        case BOT_CLASS_SHAMAN:
            if (bot_roles & BOT_ROLE_HEAL)
                specs.push_back(BOT_SPEC_SHAMAN_RESTORATION);
            else if (bot_roles & BOT_ROLE_TANK)
                specs.push_back(BOT_SPEC_SHAMAN_ENHANCEMENT);
            else
            {
                specs.push_back(BOT_SPEC_SHAMAN_ELEMENTAL);
                specs.push_back(BOT_SPEC_SHAMAN_ENHANCEMENT);
            }
            break;
        case BOT_CLASS_MAGE:
            specs.push_back(BOT_SPEC_MAGE_ARCANE);
            specs.push_back(BOT_SPEC_MAGE_FIRE);
            specs.push_back(BOT_SPEC_MAGE_FROST);
            break;
        case BOT_CLASS_WARLOCK:
            specs.push_back(BOT_SPEC_WARLOCK_AFFLICTION);
            specs.push_back(BOT_SPEC_WARLOCK_DEMONOLOGY);
            specs.push_back(BOT_SPEC_WARLOCK_DESTRUCTION);
            break;
        case BOT_CLASS_DRUID:
            if (bot_roles & BOT_ROLE_HEAL)
                specs.push_back(BOT_SPEC_DRUID_RESTORATION);
            else if (bot_roles & BOT_ROLE_TANK)
                specs.push_back(BOT_SPEC_DRUID_FERAL);
            else
            {
                specs.push_back(BOT_SPEC_DRUID_BALANCE);
                specs.push_back(BOT_SPEC_DRUID_FERAL);
            }
            break;
        default:
            break;
    }

    uint8 spec = specs.empty() ? BotDataMgr::SelectSpecForClass(bot_class) : specs.size() == std::size_t(1) ? specs.front() : Bcore::Containers::SelectRandomContainerElement(specs);
    return spec;
}

uint8 BotDataMgr::SelectSpecForClass(uint8 m_class)
{
    std::vector<uint8> specs;
    specs.reserve(3);
    switch (m_class)
    {
        case BOT_CLASS_WARRIOR: //any
            specs.push_back(BOT_SPEC_WARRIOR_ARMS);
            specs.push_back(BOT_SPEC_WARRIOR_FURY);
            specs.push_back(BOT_SPEC_WARRIOR_PROTECTION);
            break;
        case BOT_CLASS_PALADIN: //retri
            specs.push_back(BOT_SPEC_PALADIN_RETRIBUTION);
            break;
        case BOT_CLASS_HUNTER: //any
            specs.push_back(BOT_SPEC_HUNTER_BEASTMASTERY);
            specs.push_back(BOT_SPEC_HUNTER_MARKSMANSHIP);
            specs.push_back(BOT_SPEC_HUNTER_SURVIVAL);
            break;
        case BOT_CLASS_ROGUE: //any
            specs.push_back(BOT_SPEC_ROGUE_ASSASINATION);
            specs.push_back(BOT_SPEC_ROGUE_COMBAT);
            specs.push_back(BOT_SPEC_ROGUE_SUBTLETY);
            break;
        case BOT_CLASS_PRIEST: //discipline, shadow
            specs.push_back(BOT_SPEC_PRIEST_DISCIPLINE);
            specs.push_back(BOT_SPEC_PRIEST_SHADOW);
            break;
        case BOT_CLASS_DEATH_KNIGHT: //any
            specs.push_back(BOT_SPEC_DK_BLOOD);
            specs.push_back(BOT_SPEC_DK_FROST);
            specs.push_back(BOT_SPEC_DK_UNHOLY);
            break;
        case BOT_CLASS_SHAMAN: //elem, enh
            specs.push_back(BOT_SPEC_SHAMAN_ELEMENTAL);
            specs.push_back(BOT_SPEC_SHAMAN_ENHANCEMENT);
            break;
        case BOT_CLASS_MAGE: //fire, frost
            specs.push_back(BOT_SPEC_MAGE_FIRE);
            specs.push_back(BOT_SPEC_MAGE_FROST);
            break;
        case BOT_CLASS_WARLOCK: //affli, destr
            specs.push_back(BOT_SPEC_WARLOCK_AFFLICTION);
            specs.push_back(BOT_SPEC_WARLOCK_DESTRUCTION);
            break;
        case BOT_CLASS_DRUID: //balance, feral
            specs.push_back(BOT_SPEC_DRUID_BALANCE);
            specs.push_back(BOT_SPEC_DRUID_FERAL);
            break;
        default:
            specs.push_back(BOT_SPEC_DEFAULT);
            break;
    }

    return specs.size() == 1 ? specs.front() : Bcore::Containers::SelectRandomContainerElement(specs);
}

uint32 BotDataMgr::TextForSpec(uint8 spec)
{
    switch (spec)
    {
        case BOT_SPEC_WARRIOR_ARMS:         return BOT_TEXT_SPEC_ARMS;
        case BOT_SPEC_WARRIOR_FURY:         return BOT_TEXT_SPEC_FURY;
        case BOT_SPEC_WARRIOR_PROTECTION:   return BOT_TEXT_SPEC_PROTECTION;
        case BOT_SPEC_PALADIN_HOLY:         return BOT_TEXT_SPEC_HOLY;
        case BOT_SPEC_PALADIN_PROTECTION:   return BOT_TEXT_SPEC_PROTECTION;
        case BOT_SPEC_PALADIN_RETRIBUTION:  return BOT_TEXT_SPEC_RETRIBUTION;
        case BOT_SPEC_HUNTER_BEASTMASTERY:  return BOT_TEXT_SPEC_BEASTMASTERY;
        case BOT_SPEC_HUNTER_MARKSMANSHIP:  return BOT_TEXT_SPEC_MARKSMANSHIP;
        case BOT_SPEC_HUNTER_SURVIVAL:      return BOT_TEXT_SPEC_SURVIVAL;
        case BOT_SPEC_ROGUE_ASSASINATION:   return BOT_TEXT_SPEC_ASSASINATION;
        case BOT_SPEC_ROGUE_COMBAT:         return BOT_TEXT_SPEC_COMBAT;
        case BOT_SPEC_ROGUE_SUBTLETY:       return BOT_TEXT_SPEC_SUBTLETY;
        case BOT_SPEC_PRIEST_DISCIPLINE:    return BOT_TEXT_SPEC_DISCIPLINE;
        case BOT_SPEC_PRIEST_HOLY:          return BOT_TEXT_SPEC_HOLY;
        case BOT_SPEC_PRIEST_SHADOW:        return BOT_TEXT_SPEC_SHADOW;
        case BOT_SPEC_DK_BLOOD:             return BOT_TEXT_SPEC_BLOOD;
        case BOT_SPEC_DK_FROST:             return BOT_TEXT_SPEC_FROST;
        case BOT_SPEC_DK_UNHOLY:            return BOT_TEXT_SPEC_UNHOLY;
        case BOT_SPEC_SHAMAN_ELEMENTAL:     return BOT_TEXT_SPEC_ELEMENTAL;
        case BOT_SPEC_SHAMAN_ENHANCEMENT:   return BOT_TEXT_SPEC_ENHANCEMENT;
        case BOT_SPEC_SHAMAN_RESTORATION:   return BOT_TEXT_SPEC_RESTORATION;
        case BOT_SPEC_MAGE_ARCANE:          return BOT_TEXT_SPEC_ARCANE;
        case BOT_SPEC_MAGE_FIRE:            return BOT_TEXT_SPEC_FIRE;
        case BOT_SPEC_MAGE_FROST:           return BOT_TEXT_SPEC_FROST;
        case BOT_SPEC_WARLOCK_AFFLICTION:   return BOT_TEXT_SPEC_AFFLICTION;
        case BOT_SPEC_WARLOCK_DEMONOLOGY:   return BOT_TEXT_SPEC_DEMONOLOGY;
        case BOT_SPEC_WARLOCK_DESTRUCTION:  return BOT_TEXT_SPEC_DESTRUCTION;
        case BOT_SPEC_DRUID_BALANCE:        return BOT_TEXT_SPEC_BALANCE;
        case BOT_SPEC_DRUID_FERAL:          return BOT_TEXT_SPEC_FERAL;
        case BOT_SPEC_DRUID_RESTORATION:    return BOT_TEXT_SPEC_RESTORATION;
        case BOT_SPEC_DEFAULT: default:     return BOT_TEXT_SPEC_UNKNOWN;
    }
}

bool BotDataMgr::IsValidSpecForClass(uint8 m_class, uint8 spec)
{
    switch (m_class)
    {
        case BOT_CLASS_WARRIOR:
            switch (spec)
            {
                case BOT_SPEC_WARRIOR_ARMS:
                case BOT_SPEC_WARRIOR_FURY:
                case BOT_SPEC_WARRIOR_PROTECTION:
                    return true;
                default:
                    break;
            }
            break;
        case BOT_CLASS_PALADIN:
            switch (spec)
            {
                case BOT_SPEC_PALADIN_HOLY:
                case BOT_SPEC_PALADIN_PROTECTION:
                case BOT_SPEC_PALADIN_RETRIBUTION:
                    return true;
                default:
                    break;
            }
            break;
        case BOT_CLASS_HUNTER:
            switch (spec)
            {
                case BOT_SPEC_HUNTER_BEASTMASTERY:
                case BOT_SPEC_HUNTER_MARKSMANSHIP:
                case BOT_SPEC_HUNTER_SURVIVAL:
                    return true;
                default:
                    break;
            }
            break;
        case BOT_CLASS_ROGUE:
            switch (spec)
            {
                case BOT_SPEC_ROGUE_ASSASINATION:
                case BOT_SPEC_ROGUE_COMBAT:
                case BOT_SPEC_ROGUE_SUBTLETY:
                    return true;
                default:
                    break;
            }
            break;
        case BOT_CLASS_PRIEST:
            switch (spec)
            {
                case BOT_SPEC_PRIEST_DISCIPLINE:
                case BOT_SPEC_PRIEST_HOLY:
                case BOT_SPEC_PRIEST_SHADOW:
                    return true;
                default:
                    break;
            }
            break;
        case BOT_CLASS_DEATH_KNIGHT:
            switch (spec)
            {
                case BOT_SPEC_DK_BLOOD:
                case BOT_SPEC_DK_FROST:
                case BOT_SPEC_DK_UNHOLY:
                    return true;
                default:
                    break;
            }
            break;
        case BOT_CLASS_SHAMAN:
            switch (spec)
            {
                case BOT_SPEC_SHAMAN_ELEMENTAL:
                case BOT_SPEC_SHAMAN_ENHANCEMENT:
                case BOT_SPEC_SHAMAN_RESTORATION:
                    return true;
                default:
                    break;
            }
            break;
        case BOT_CLASS_MAGE:
            switch (spec)
            {
                case BOT_SPEC_MAGE_ARCANE:
                case BOT_SPEC_MAGE_FIRE:
                case BOT_SPEC_MAGE_FROST:
                    return true;
                default:
                    break;
            }
            break;
        case BOT_CLASS_WARLOCK:
            switch (spec)
            {
                case BOT_SPEC_WARLOCK_AFFLICTION:
                case BOT_SPEC_WARLOCK_DEMONOLOGY:
                case BOT_SPEC_WARLOCK_DESTRUCTION:
                    return true;
                default:
                    break;
            }
            break;
        case BOT_CLASS_DRUID:
            switch (spec)
            {
                case BOT_SPEC_DRUID_BALANCE:
                case BOT_SPEC_DRUID_FERAL:
                case BOT_SPEC_DRUID_RESTORATION:
                    return true;
                default:
                    break;
            }
            break;
        case BOT_CLASS_BM:
        case BOT_CLASS_SPHYNX:
        case BOT_CLASS_ARCHMAGE:
        case BOT_CLASS_DREADLORD:
        case BOT_CLASS_SPELLBREAKER:
        case BOT_CLASS_DARK_RANGER:
        case BOT_CLASS_NECROMANCER:
        case BOT_CLASS_SEA_WITCH:
        case BOT_CLASS_CRYPT_LORD:
            return spec == BOT_SPEC_DEFAULT;
        default:
            break;
    }
    return false;
}

bool BotDataMgr::IsMeleeClass(uint8 m_class)
{
    return IsBotClassMask(m_class, MELEE_BOT_CLASSES_MASK);
}
bool BotDataMgr::IsTankingClass(uint8 m_class)
{
    return IsBotClassMask(m_class, TANKING_BOT_CLASSES_MASK);
}
bool BotDataMgr::IsBlockingClass(uint8 m_class)
{
    return IsBotClassMask(m_class, BLOCKING_BOT_CLASSES_MASK);
}
bool BotDataMgr::IsCastingClass(uint8 m_class)
{
    //Class can benefit from spellpower
    return IsBotClassMask(m_class, CASTING_BOT_CLASSES_MASK);
}
bool BotDataMgr::IsHealingClass(uint8 m_class)
{
    return IsBotClassMask(m_class, HEALING_BOT_CLASSES_MASK);
}
bool BotDataMgr::IsHumanoidClass(uint8 m_class)
{
    return IsBotClassMask(m_class, HUMANOID_BOT_CLASSES_MASK);
}
bool BotDataMgr::IsHeroExClass(uint8 m_class)
{
    return IsBotClassMask(m_class, HERO_BOT_CLASSES_MASK);
}
bool BotDataMgr::IsMeleeSpec(uint8 spec)
{
    return IsBotSpecMask(spec, BOT_SPEC_MASK_MELEE);
}

bool BotDataMgr::CanDepositBotBankItemsCount(ObjectGuid playerGuid, uint32 items_count)
{
    if (uint32 capacity = BotCfg::GetGearBankCapacity())
    {
        uint32 stored_count = GetBotBankItemsCount(playerGuid);
        if (stored_count + items_count > capacity)
            return false;
    }
    return true;
}

BotBankItemContainer const* BotDataMgr::GetBotBankItems(ObjectGuid playerGuid)
{
    decltype(_botStoredGearMap)::iterator mci = _botStoredGearMap.find(playerGuid);
    return mci != _botStoredGearMap.cend() ? &mci->second : nullptr;
}

uint32 BotDataMgr::GetBotBankItemsCount(ObjectGuid playerGuid)
{
    if (BotBankItemContainer const* botBankItems = GetBotBankItems(playerGuid))
        return static_cast<uint32>(botBankItems->size());
    return 0;
}

Item* BotDataMgr::WithdrawBotBankItem(ObjectGuid playerGuid, ObjectGuid::LowType itemGuidLow)
{
    decltype(_botStoredGearMap)::iterator mci = _botStoredGearMap.find(playerGuid);
    if (mci != _botStoredGearMap.cend())
    {
        auto ici = std::ranges::find_if(mci->second, [=](Item const* item) { return item->GetGUID().GetCounter() == itemGuidLow; });
        if (ici != mci->second.cend())
        {
            Item* item = *ici;
            mci->second.erase(ici);
            return item;
        }
    }

    return nullptr;
}

void BotDataMgr::DepositBotBankItem(ObjectGuid playerGuid, Item* item)
{
    _botStoredGearMap[playerGuid].insert(item);
}

void BotDataMgr::SaveNpcBotStoredGear(ObjectGuid playerGuid, CharacterDatabaseTransaction trans)
{
    decltype(_botStoredGearMap)::iterator mci = _botStoredGearMap.find(playerGuid);
    // we don't check if container is empty!
    // we have to be able to erase items always
    if (mci == _botStoredGearMap.cend())
        return;

    trans->Append("DELETE FROM characters_npcbot_gear_storage WHERE guid = {}", mci->first.GetCounter());
    for (Item* item : mci->second)
    {
        //order is important here
        item->SaveToDB(trans);
        item->DeleteFromInventoryDB(trans);
        trans->Append("INSERT INTO characters_npcbot_gear_storage (guid, item_guid) VALUES ({}, {})", mci->first.GetCounter(), item->GetGUID().GetCounter());
    }
}

uint32 BotDataMgr::GetBotItemSetsCount(ObjectGuid playerGuid)
{
    if (BotItemSetsArray const* item_sets = GetBotItemSets(playerGuid))
        return std::ranges::count_if(NPCBots::index_array<uint8, MAX_BOT_EQUIPMENT_SETS>, [=](uint8 i) { return !!item_sets->at(i); });
    return 0;
}

BotItemSetsArray const* BotDataMgr::GetBotItemSets(ObjectGuid playerGuid)
{
    decltype(_botStoredGearSetMap)::const_iterator sci = _botStoredGearSetMap.find(playerGuid);
    return sci != _botStoredGearSetMap.cend() ? &sci->second : nullptr;
}

NpcBotItemSet const* BotDataMgr::GetBotItemSet(ObjectGuid playerGuid, uint8 set_id)
{
    if (BotItemSetsArray const* item_sets = GetBotItemSets(playerGuid))
        return &item_sets->at(set_id);
    return nullptr;
}

NpcBotItemSet& BotDataMgr::CreateNewBotItemSet(ObjectGuid playerGuid)
{
    auto [itr, _] = _botStoredGearSetMap.try_emplace(playerGuid);
    auto& item_sets = itr->second;

    for (auto i : NPCBots::index_array<uint8, MAX_BOT_EQUIPMENT_SETS>)
    {
        if (!item_sets[i])
            return item_sets[i];
    }

    //should not happen
    BOT_LOG_ERROR("npcbots", "CreateNewBotItemSet: item set limit was exhausted by player {}. Using last offset!", playerGuid.ToString());
    const uint8 max_offset = MAX_BOT_EQUIPMENT_SETS - 1;
    item_sets[max_offset].clear();
    return item_sets[max_offset];
}

void BotDataMgr::UpdateBotItemSet(ObjectGuid playerGuid, uint8 set_id, std::string&& set_name)
{
    _botStoredGearSetMap[playerGuid][set_id].name = std::move(set_name);
}

void BotDataMgr::UpdateBotItemSet(ObjectGuid playerGuid, uint8 set_id, uint8 slot, uint32 item_id)
{
    _botStoredGearSetMap[playerGuid][set_id].items[slot] = item_id;
}

void BotDataMgr::DeleteBotItemSet(ObjectGuid playerGuid, uint8 set_id)
{
    _botStoredGearSetMap.at(playerGuid).at(set_id).clear();
}

void BotDataMgr::SaveNpcBotItemSets(ObjectGuid playerGuid, CharacterDatabaseTransaction trans)
{
    decltype(_botStoredGearSetMap)::const_iterator sci = _botStoredGearSetMap.find(playerGuid);
    if (sci == _botStoredGearSetMap.cend())
        return;

    trans->Append("DELETE FROM characters_npcbot_gear_set WHERE owner = {}", sci->first.GetCounter());
    trans->Append("DELETE FROM characters_npcbot_gear_set_item WHERE owner = {}", sci->first.GetCounter());
    for (auto i : NPCBots::index_array<uint32, MAX_BOT_EQUIPMENT_SETS>)
    {
        NpcBotItemSet const& item_set = sci->second[i];
        if (!!item_set)
        {
            trans->Append("INSERT INTO characters_npcbot_gear_set (owner, set_id, set_name) VALUES ({}, {}, '{}')", sci->first.GetCounter(), i, item_set.name);
            for (auto j : NPCBots::index_array<uint32, BOT_INVENTORY_SIZE>)
            {
                if (item_set.items[j])
                {
                    trans->Append("INSERT INTO characters_npcbot_gear_set_item (owner, set_id, slot, item_id) VALUES ({}, {}, {}, {})",
                        sci->first.GetCounter(), i, j, item_set.items[j]);
                }
            }
        }
    }
}

NpcBotMgrData* BotDataMgr::SelectOrCreateNpcBotMgrData(ObjectGuid playerGuid)
{
    std::unique_lock lock(*GetLock());
    decltype(_botMgrsData)::iterator bmdi = _botMgrsData.find(playerGuid);
    if (bmdi == _botMgrsData.cend())
    {
        CharacterDatabase.Execute("INSERT INTO characters_npcbot_settings (owner) VALUES ({})", playerGuid.GetCounter());
        auto placed = _botMgrsData.emplace(std::piecewise_construct, std::forward_as_tuple(playerGuid), std::forward_as_tuple(BotCfg::GetFollowDistDefault(), 0, BOT_ATTACK_RANGE_SHORT, BOT_ATTACK_ANGLE_NORMAL, 0, 0, 0));
        return &placed.first->second;
    }

    return &bmdi->second;
}

void BotDataMgr::EraseNpcBotMgrData(ObjectGuid playerGuid)
{
    std::unique_lock lock(*GetLock());
    decltype(_botMgrsData)::iterator bmci = _botMgrsData.find(playerGuid);
    if (bmci == _botMgrsData.cend())
        return;

    RemoveNpcBotMgrDataFromDB(playerGuid);
    _botMgrsData.erase(bmci);
}

void BotDataMgr::RemoveNpcBotMgrDataFromDB(ObjectGuid playerGuid)
{
    CharacterDatabase.Execute("DELETE FROM characters_npcbot_settings WHERE owner = {}", playerGuid.GetCounter());
}

void BotDataMgr::SaveNpcBotMgrData(ObjectGuid playerGuid, CharacterDatabaseTransaction trans)
{
    std::shared_lock lock(*GetLock());
    decltype(_botMgrsData)::iterator bmdi = _botMgrsData.find(playerGuid);
    if (bmdi == _botMgrsData.cend())
        return;

    NpcBotMgrData const& md = bmdi->second;
    trans->Append("DELETE FROM characters_npcbot_settings WHERE owner = {}", bmdi->first.GetCounter());
    trans->Append("INSERT INTO characters_npcbot_settings (owner,dist_follow,dist_attack,attack_range_mode,attack_angle_mode,engage_delay_dps,engage_delay_heal,flags) VALUES ({},{},{},{},{},{},{},{})",
        bmdi->first.GetCounter(), md.dist_follow, md.dist_attack, md.attack_range_mode, md.attack_angle_mode, md.engage_delay_dps, md.engage_delay_heal,
        (md.flags & NPCBOT_MGR_FLAG_MASK_ALL_DB_ALLOWED));
}

class AC_GAME_API WanderingBotXpGainFormulaScript : public FormulaScript
{
    static constexpr float WANDERING_BOT_XP_GAIN_MULT = 10.0f;

public:
    WanderingBotXpGainFormulaScript() : FormulaScript("WanderingBotXpGainFormulaScript") {}

    void OnGainCalculation(uint32& gain, Player* /*player*/, Unit* unit) override
    {
        if (gain && unit->IsNPCBot() && unit->ToCreature()->IsWandererBot())
            gain *= WANDERING_BOT_XP_GAIN_MULT;
    }
};

class AC_GAME_API BotDataMgrShutdownScript : public WorldScript
{
public:
    BotDataMgrShutdownScript() : WorldScript("BotDataMgrShutdownScript") {}

    void OnShutdown() override
    {
        botSpawnEvents.KillAllEvents(true);
        for (auto& [_, events] : botBGJoinEvents)
            events.KillAllEvents(true);
    }
};

void AddSC_botdatamgr_scripts()
{
    new WanderingBotXpGainFormulaScript();
    new BotDataMgrShutdownScript();
}

#ifdef _MSC_VER
# pragma warning(pop)
#endif
