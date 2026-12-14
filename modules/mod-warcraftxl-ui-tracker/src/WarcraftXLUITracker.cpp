#include "WarcraftXLUITracker.h"

#include "Chat.h"
#include "Config.h"
#include "CreatureData.h"
#include "DatabaseEnv.h"
#include "GameObjectData.h"
#include "Log.h"
#include "Map.h"
#include "ObjectMgr.h"
#include "Player.h"
#include "QuestDef.h"
#include "ScriptMgr.h"
#include "Timer.h"
#include "WorldSession.h"
#include "WorldPacket.h"

#include <algorithm>
#include <charconv>
#include <cmath>
#include <iomanip>
#include <limits>
#include <mutex>
#include <sstream>
#include <string>
#include <string_view>
#include <system_error>
#include <unordered_map>
#include <unordered_set>
#include <utility>
#include <vector>

namespace WarcraftXLUITracker
{
namespace
{
constexpr char const* AddonPrefix = "WXLTRK1";
constexpr std::size_t AddonMaxPayload = 230;
constexpr uint32 ProtocolVersion = 2;
constexpr uint32 HardMaxEntries = 16;
constexpr uint32 MaxClientCreatureEntry = 0x00FFFFFFu;

struct Config
{
    bool enabled = true;
    uint32 throttleMs = 250;
    uint32 maxEntries = HardMaxEntries;
    float markerHeight = 3.5f;
} sConfig;

struct SpawnPoint
{
    uint16 map = 0;
    uint32 phaseMask = 0;
    uint8 spawnMask = 0;
    float x = 0.0f;
    float y = 0.0f;
    float z = 0.0f;
};

struct MarkerResult
{
    bool active = false;
    uint32 map = 0;
    float x = 0.0f;
    float y = 0.0f;
    float z = 0.0f;
    std::vector<uint32> creatureEntries;
};

using SpawnIndex = std::unordered_map<uint32, std::vector<SpawnPoint>>;
using EntryIndex = std::unordered_map<uint32, std::vector<uint32>>;

void AddUnique(std::vector<uint32>& values, uint32 value, uint32 maximum = HardMaxEntries)
{
    if (!value || values.size() >= maximum ||
        std::find(values.begin(), values.end(), value) != values.end())
        return;
    values.push_back(value);
}

std::vector<std::string_view> Split(std::string_view value)
{
    std::vector<std::string_view> result;
    while (true)
    {
        std::size_t const separator = value.find('|');
        result.push_back(value.substr(0, separator));
        if (separator == std::string_view::npos)
            return result;
        value.remove_prefix(separator + 1);
    }
}

bool ParseUInt(std::string_view value, uint32& out)
{
    if (value.empty())
        return false;
    uint32 parsed = 0;
    auto const [end, error] = std::from_chars(value.data(), value.data() + value.size(), parsed);
    if (error != std::errc{} || end != value.data() + value.size())
        return false;
    out = parsed;
    return true;
}

void SendAddonMessage(Player* player, std::string payload)
{
    if (!player || !player->GetSession())
        return;
    if (payload.size() > AddonMaxPayload)
        return;

    WorldPacket packet;
    std::string const message = std::string(AddonPrefix) + "\t" + payload;
    ChatHandler::BuildChatPacket(packet, CHAT_MSG_WHISPER, LANG_ADDON, player, player, message);
    player->GetSession()->SendPacket(&packet);
}

void SendError(Player* player, uint32 sequence, std::string_view code)
{
    SendAddonMessage(player, "ERROR|" + std::to_string(sequence) + "|" + std::string(code));
}

class TrackerManager
{
public:
    static TrackerManager& Instance()
    {
        static TrackerManager instance;
        return instance;
    }

    void LoadConfig()
    {
        Config next;
        next.enabled = sConfigMgr->GetOption<bool>("WarcraftXL.UITracker.Enable", true);
        next.throttleMs = std::clamp<uint32>(
            sConfigMgr->GetOption<uint32>("WarcraftXL.UITracker.RequestThrottleMs", 250), 50, 5000);
        next.maxEntries = std::clamp<uint32>(
            sConfigMgr->GetOption<uint32>("WarcraftXL.UITracker.MaxObjectiveEntries", 16), 1, HardMaxEntries);
        float const markerHeight = sConfigMgr->GetOption<float>(
            "WarcraftXL.UITracker.MarkerHeight", 3.5f);
        next.markerHeight = std::isfinite(markerHeight)
            ? std::clamp(markerHeight, 0.0f, 20.0f) : 3.5f;

        std::lock_guard<std::mutex> lock(_mutex);
        sConfig = next;
    }

    void RebuildCaches()
    {
        SpawnIndex creatures;
        SpawnIndex gameObjects;
        EntryIndex lootCreaturesByItem;
        EntryIndex questEnders;
        EntryIndex objectiveCreatureAliases;
        EntryIndex difficultyCreatureAliases;

        for (auto const& [spawnId, data] : sObjectMgr->GetAllCreatureData())
        {
            (void)spawnId;
            SpawnPoint const point{data.mapid, data.phaseMask, data.spawnMask,
                data.posX, data.posY, data.posZ};
            if (data.id) creatures[data.id].push_back(point);
            if (data.id2) creatures[data.id2].push_back(point);
            if (data.id3) creatures[data.id3].push_back(point);
        }
        for (auto const& [spawnId, data] : sObjectMgr->GetAllGOData())
        {
            (void)spawnId;
            if (data.id)
                gameObjects[data.id].push_back({data.mapid, data.phaseMask,
                    data.spawnMask, data.posX, data.posY, data.posZ});
        }

        // A quest objective can name a credit proxy or a difficulty template,
        // while the client-visible unit keeps the base creature entry. Expand
        // those objective IDs back to the entries that can actually be spawned.
        for (auto const& [entry, creatureTemplate] : *sObjectMgr->GetCreatureTemplates())
        {
            for (uint32 credit : creatureTemplate.KillCredit)
                if (credit)
                    AddUnique(objectiveCreatureAliases[credit], entry,
                        std::numeric_limits<uint32>::max());
            for (uint32 difficultyEntry : creatureTemplate.DifficultyEntry)
                if (difficultyEntry)
                {
                    AddUnique(objectiveCreatureAliases[difficultyEntry], entry,
                        std::numeric_limits<uint32>::max());
                    AddUnique(difficultyCreatureAliases[difficultyEntry], entry,
                        std::numeric_limits<uint32>::max());
                    // Difficulty templates can carry a kill-credit proxy that
                    // is absent from the base template. The visible unit still
                    // exposes the base Entry (`Creature::InitEntry` calls
                    // SetEntry(base)), so map that proxy back to the base entry.
                    if (CreatureTemplate const* difficultyTemplate =
                        sObjectMgr->GetCreatureTemplate(difficultyEntry))
                        for (uint32 credit : difficultyTemplate->KillCredit)
                            if (credit)
                                AddUnique(objectiveCreatureAliases[credit], entry,
                                    std::numeric_limits<uint32>::max());
                }
        }

        // creature_loot_template.Entry is a loot template ID, not necessarily a
        // creature entry. Resolve it through creature_template.lootid and include
        // the first reference-loot layer; treating the loot ID as an NPC entry made
        // markers point at unrelated or nonexistent creatures on custom databases.
        //
        // AzerothCore stores reference-loot IDs in `Reference`; older Trinity-era
        // schemas used MinCountOrRef.  Do not use the latter here: it does not
        // exist in current AzerothCore loot tables and causes a fatal startup SQL
        // assertion before the tracker cache can be built.
        if (QueryResult result = WorldDatabase.Query(
            "SELECT DISTINCT `ct`.`entry`, `clt`.`Item` "
            "FROM `creature_template` `ct` "
            "INNER JOIN `creature_loot_template` `clt` ON `clt`.`Entry` = `ct`.`lootid` "
            "WHERE `ct`.`lootid` > 0 AND `clt`.`Item` > 0 "
            "UNION "
            "SELECT DISTINCT `ct`.`entry`, `rlt`.`Item` "
            "FROM `creature_template` `ct` "
            "INNER JOIN `creature_loot_template` `clt` ON `clt`.`Entry` = `ct`.`lootid` "
            "INNER JOIN `reference_loot_template` `rlt` "
            "ON `rlt`.`Entry` = `clt`.`Reference` "
            "WHERE `ct`.`lootid` > 0 AND `clt`.`Reference` > 0 AND `rlt`.`Item` > 0"))
        {
            do
            {
                Field* fields = result->Fetch();
                uint32 const sourceEntry = fields[0].Get<uint32>();
                uint32 const itemId = fields[1].Get<uint32>();
                if (auto const aliases = difficultyCreatureAliases.find(sourceEntry);
                    aliases != difficultyCreatureAliases.end())
                {
                    for (uint32 alias : aliases->second)
                        AddUnique(lootCreaturesByItem[itemId], alias,
                            std::numeric_limits<uint32>::max());
                }
                else
                    AddUnique(lootCreaturesByItem[itemId], sourceEntry,
                        std::numeric_limits<uint32>::max());
            } while (result->NextRow());
        }

        IndexQuestRelations(*sObjectMgr->GetCreatureQuestInvolvedRelationMap(), questEnders, false);
        IndexQuestRelations(*sObjectMgr->GetGOQuestInvolvedRelationMap(), questEnders, true);

        auto sortEntryIndex = [](EntryIndex& index)
        {
            for (auto& [key, values] : index)
            {
                (void)key;
                std::sort(values.begin(), values.end());
            }
        };
        sortEntryIndex(lootCreaturesByItem);
        sortEntryIndex(questEnders);
        sortEntryIndex(objectiveCreatureAliases);

        std::lock_guard<std::mutex> lock(_mutex);
        _creatures.swap(creatures);
        _gameObjects.swap(gameObjects);
        _lootCreaturesByItem.swap(lootCreaturesByItem);
        _questEnders.swap(questEnders);
        _objectiveCreatureAliases.swap(objectiveCreatureAliases);

        LOG_INFO("module", "WarcraftXL UI Tracker: enabled={} creatureEntries={} goEntries={} lootItems={}",
            sConfig.enabled, _creatures.size(), _gameObjects.size(), _lootCreaturesByItem.size());
    }

    void RemovePlayer(Player* player)
    {
        if (!player) return;
        std::lock_guard<std::mutex> lock(_mutex);
        _lastRequest.erase(player->GetGUID().GetCounter());
    }

    void Handle(Player* player, std::string_view payload)
    {
        if (!player || !player->GetSession() || payload.size() > AddonMaxPayload)
            return;

        std::vector<std::string_view> const fields = Split(payload);
        if (fields.empty())
            return;

        uint32 sequence = 0;
        bool const validSequence = fields.size() >= 2 && ParseUInt(fields[1], sequence) && sequence;

        if (fields[0] == "HELLO")
        {
            if (fields.size() != 2 || !validSequence)
            {
                SendError(player, 0, "BAD_REQUEST");
                return;
            }
            SendAddonMessage(player, "CAP|" + std::to_string(IsEnabled() ? ProtocolVersion : 0));
            return;
        }

        if (!validSequence)
        {
            SendAddonMessage(player, "CLEAR|0");
            SendError(player, 0, "BAD_REQUEST");
            return;
        }
        if (!IsEnabled())
        {
            SendAddonMessage(player, "CLEAR|" + std::to_string(sequence));
            SendError(player, sequence, "DISABLED");
            return;
        }
        if (fields[0] == "CLEAR")
        {
            if (fields.size() != 2)
            {
                SendAddonMessage(player, "CLEAR|" + std::to_string(sequence));
                SendError(player, sequence, "BAD_REQUEST");
                return;
            }
            SendAddonMessage(player, "CLEAR|" + std::to_string(sequence));
            return;
        }
        if (fields[0] == "CORPSE")
        {
            if (fields.size() != 2)
            {
                SendAddonMessage(player, "CLEAR|" + std::to_string(sequence));
                SendError(player, sequence, "BAD_REQUEST");
                return;
            }
            SendCorpse(player, sequence);
            return;
        }
        if (fields[0] != "SELECT" || fields.size() != 3)
        {
            SendAddonMessage(player, "CLEAR|" + std::to_string(sequence));
            SendError(player, sequence, "BAD_REQUEST");
            return;
        }
        if (!ConsumeThrottle(player))
        {
            SendError(player, sequence, "THROTTLED");
            return;
        }

        uint32 questId = 0;
        if (!ParseUInt(fields[2], questId) || !questId || !HasQuestInLog(player, questId))
        {
            SendAddonMessage(player, "CLEAR|" + std::to_string(sequence));
            SendError(player, sequence, "QUEST_NOT_IN_LOG");
            return;
        }

        MarkerResult result;
        {
            std::lock_guard<std::mutex> lock(_mutex);
            result = ResolveQuest(player, questId);
        }
        SendQuest(player, sequence, questId, result);
    }

private:
    bool IsEnabled()
    {
        std::lock_guard<std::mutex> lock(_mutex);
        return sConfig.enabled;
    }

    static void IndexQuestRelations(QuestRelations const& relations, EntryIndex& output, bool gameObject)
    {
        for (auto const& [entry, questId] : relations)
        {
            // The high bit tags gameobject entries while preserving the numeric ID.
            uint32 const tagged = gameObject ? (entry | 0x80000000u) : entry;
            AddUnique(output[questId], tagged, std::numeric_limits<uint32>::max());
        }
    }

    bool ConsumeThrottle(Player* player)
    {
        std::lock_guard<std::mutex> lock(_mutex);
        uint32 const now = getMSTime();
        uint32& previous = _lastRequest[player->GetGUID().GetCounter()];
        if (previous && getMSTimeDiff(previous, now) < sConfig.throttleMs)
            return false;
        previous = now;
        return true;
    }

    static bool HasQuestInLog(Player* player, uint32 questId)
    {
        for (uint16 slot = 0; slot < MAX_QUEST_LOG_SIZE; ++slot)
            if (player->GetQuestSlotQuestId(slot) == questId)
                return true;
        return false;
    }

    static float DistanceSquared(Player* player, SpawnPoint const& point)
    {
        float const dx = point.x - player->GetPositionX();
        float const dy = point.y - player->GetPositionY();
        float const dz = point.z - player->GetPositionZ();
        return dx * dx + dy * dy + dz * dz;
    }

    bool ConsiderSpawns(Player* player, SpawnIndex const& index, uint32 entry,
        SpawnPoint& best, float& bestDistance, uint32& bestCreatureEntry,
        bool creatureEntry) const
    {
        auto const itr = index.find(entry);
        if (itr == index.end())
            return false;
        bool found = false;
        for (SpawnPoint const& point : itr->second)
        {
            if (point.map != player->GetMapId())
                continue;
            if ((point.phaseMask & player->GetPhaseMask()) == 0)
                continue;
            Map const* map = player->GetMap();
            if (!map || (point.spawnMask & (1u << map->GetSpawnMode())) == 0)
                continue;
            float const distance = DistanceSquared(player, point);
            if (distance < bestDistance)
            {
                bestDistance = distance;
                best = point;
                bestCreatureEntry = creatureEntry ? entry : 0;
                found = true;
            }
        }
        return found;
    }

    bool ConsiderTaggedEntries(Player* player, std::vector<uint32> const& entries,
        SpawnPoint& best, float& bestDistance, uint32& bestCreatureEntry) const
    {
        bool found = false;
        for (uint32 tagged : entries)
        {
            bool const isGameObject = (tagged & 0x80000000u) != 0;
            uint32 const entry = tagged & 0x7FFFFFFFu;
            found = ConsiderSpawns(player, isGameObject ? _gameObjects : _creatures,
                entry, best, bestDistance, bestCreatureEntry, !isGameObject) || found;
        }
        return found;
    }

    MarkerResult ResolveQuest(Player* player, uint32 questId) const
    {
        MarkerResult result;
        result.map = player->GetMapId();
        Map const* map = player->GetMap();
        if (!map)
            return result;
        Quest const* quest = sObjectMgr->GetQuestTemplate(questId);
        if (!quest)
            return result;

        QuestStatus const status = player->GetQuestStatus(questId);
        QuestStatusData const* progress = nullptr;
        QuestStatusMap& statusMap = player->getQuestStatusMap();
        if (auto const itr = statusMap.find(questId); itr != statusMap.end())
            progress = &itr->second;

        SpawnPoint best;
        float bestDistance = std::numeric_limits<float>::max();
        uint32 bestCreatureEntry = 0;
        bool found = false;

        if (status == QUEST_STATUS_COMPLETE)
        {
            if (auto const itr = _questEnders.find(questId); itr != _questEnders.end())
                found = ConsiderTaggedEntries(player, itr->second, best, bestDistance,
                    bestCreatureEntry);
        }
        else if (status == QUEST_STATUS_INCOMPLETE)
        {
            for (uint32 i = 0; i < QUEST_OBJECTIVES_COUNT; ++i)
            {
                int32 const objective = quest->RequiredNpcOrGo[i];
                if (!objective || !quest->RequiredNpcOrGoCount[i])
                    continue;
                bool const incomplete = !progress ||
                    progress->CreatureOrGOCount[i] < quest->RequiredNpcOrGoCount[i];
                if (!incomplete)
                    continue;

                if (objective > 0)
                {
                    uint32 const entry = static_cast<uint32>(objective);
                    std::vector<uint32> candidates;
                    AddUnique(candidates, entry, std::numeric_limits<uint32>::max());
                    if (auto const aliases = _objectiveCreatureAliases.find(entry);
                        aliases != _objectiveCreatureAliases.end())
                        for (uint32 alias : aliases->second)
                            AddUnique(candidates, alias, std::numeric_limits<uint32>::max());
                    for (uint32 candidate : candidates)
                    {
                        if (candidate <= MaxClientCreatureEntry)
                            AddUnique(result.creatureEntries, candidate, sConfig.maxEntries);
                        found = ConsiderSpawns(player, _creatures, candidate, best,
                            bestDistance, bestCreatureEntry, true) || found;
                    }
                }
                else
                {
                    found = ConsiderSpawns(player, _gameObjects,
                        static_cast<uint32>(-objective), best, bestDistance,
                        bestCreatureEntry, false) || found;
                }
            }

            auto considerItem = [&](uint32 itemId, uint32 requiredCount)
            {
                if (!itemId || !requiredCount || player->GetItemCount(itemId, true) >= requiredCount)
                    return;
                auto const lootItr = _lootCreaturesByItem.find(itemId);
                if (lootItr == _lootCreaturesByItem.end())
                    return;
                for (uint32 entry : lootItr->second)
                {
                    if (entry <= MaxClientCreatureEntry)
                        AddUnique(result.creatureEntries, entry, sConfig.maxEntries);
                    found = ConsiderSpawns(player, _creatures, entry, best,
                        bestDistance, bestCreatureEntry, true) || found;
                }
            };

            for (uint32 i = 0; i < QUEST_ITEM_OBJECTIVES_COUNT; ++i)
                considerItem(quest->RequiredItemId[i], quest->RequiredItemCount[i]);
            for (uint32 i = 0; i < QUEST_SOURCE_ITEM_IDS_COUNT; ++i)
                considerItem(quest->ItemDrop[i], quest->ItemDropQuantity[i]);

            if (!found && quest->GetPOIContinent() == player->GetMapId()
                && std::isfinite(quest->GetPOIx()) && std::isfinite(quest->GetPOIy())
                && (quest->GetPOIx() != 0.0f || quest->GetPOIy() != 0.0f))
            {
                float poiZ = map->GetHeight(player->GetPhaseMask(), quest->GetPOIx(),
                    quest->GetPOIy(), player->GetPositionZ() + 50.0f);
                if (!std::isfinite(poiZ) || poiZ == INVALID_HEIGHT)
                    poiZ = player->GetPositionZ();
                best = {static_cast<uint16>(player->GetMapId()), player->GetPhaseMask(),
                    static_cast<uint8>(1u << map->GetSpawnMode()),
                    quest->GetPOIx(), quest->GetPOIy(), poiZ};
                bestCreatureEntry = 0;
                found = true;
            }
        }

        if (found)
        {
            result.active = true;
            result.x = best.x;
            result.y = best.y;
            result.z = best.z + sConfig.markerHeight;
            if (bestCreatureEntry && bestCreatureEntry <= MaxClientCreatureEntry
                && std::find(result.creatureEntries.begin(),
                result.creatureEntries.end(), bestCreatureEntry) == result.creatureEntries.end())
            {
                if (result.creatureEntries.size() < sConfig.maxEntries)
                    result.creatureEntries.push_back(bestCreatureEntry);
                else if (!result.creatureEntries.empty())
                    result.creatureEntries.back() = bestCreatureEntry;
            }
        }
        else
            result.creatureEntries.clear();
        return result;
    }

    static void SendQuest(Player* player, uint32 sequence, uint32 questId,
        MarkerResult const& result)
    {
        // Keep the count field consistent with the entries actually sent. Custom
        // databases can use large IDs/coordinates, so a fixed 16-entry payload can
        // exceed the addon-message limit and otherwise disappear without a reply.
        std::size_t count = result.creatureEntries.size();
        std::string encoded;
        do
        {
            std::ostringstream payload;
            payload.setf(std::ios::fixed);
            payload << std::setprecision(3) << "DATA|" << sequence << '|' << questId
                << '|' << result.map << '|' << (result.active ? 1 : 0) << '|'
                << result.x << '|' << result.y << '|' << result.z << '|' << count;
            for (std::size_t index = 0; index < count; ++index)
                payload << '|' << result.creatureEntries[index];
            encoded = payload.str();
            if (encoded.size() <= AddonMaxPayload || count == 0)
                break;
            --count;
        } while (true);
        SendAddonMessage(player, std::move(encoded));
    }

    static void SendCorpse(Player* player, uint32 sequence)
    {
        WorldLocation const corpse = player->GetCorpseLocation();
        bool const active = !player->IsAlive() && corpse.GetMapId() != MAPID_INVALID
            && corpse.GetMapId() == player->GetMapId();
        std::ostringstream payload;
        payload.setf(std::ios::fixed);
        payload << std::setprecision(3) << "CORPSE|" << sequence << '|'
            << (active ? 1 : 0) << '|' << (active ? corpse.GetMapId() : 0) << '|'
            << (active ? corpse.GetPositionX() : 0.0f) << '|'
            << (active ? corpse.GetPositionY() : 0.0f) << '|'
            << (active ? corpse.GetPositionZ() + 1.0f : 0.0f);
        SendAddonMessage(player, payload.str());
    }

    std::mutex _mutex;
    SpawnIndex _creatures;
    SpawnIndex _gameObjects;
    EntryIndex _lootCreaturesByItem;
    EntryIndex _questEnders;
    EntryIndex _objectiveCreatureAliases;
    std::unordered_map<uint32, uint32> _lastRequest;
};
}

class TrackerWorldScript final : public WorldScript
{
public:
    TrackerWorldScript() : WorldScript("WarcraftXLUITrackerWorldScript") { }

    void OnAfterConfigLoad(bool reload) override
    {
        TrackerManager::Instance().LoadConfig();
        if (reload)
            TrackerManager::Instance().RebuildCaches();
    }

    void OnStartup() override
    {
        TrackerManager::Instance().RebuildCaches();
    }
};

class TrackerPlayerScript final : public PlayerScript
{
public:
    TrackerPlayerScript() : PlayerScript("WarcraftXLUITrackerPlayerScript", {
        PLAYERHOOK_CAN_PLAYER_USE_PRIVATE_CHAT,
        PLAYERHOOK_ON_BEFORE_LOGOUT,
        PLAYERHOOK_ON_MAP_CHANGED
    }) { }

    bool OnPlayerCanUseChat(Player* player, uint32 type, uint32 language,
        std::string& message, Player* receiver) override
    {
        if (type != CHAT_MSG_WHISPER || language != LANG_ADDON || !player || receiver != player)
            return true;

        std::string_view const raw(message);
        std::string_view const prefix(AddonPrefix);
        if (raw.size() <= prefix.size() || raw.substr(0, prefix.size()) != prefix
            || raw[prefix.size()] != '\t')
            return true;

        TrackerManager::Instance().Handle(player, raw.substr(prefix.size() + 1));
        return false;
    }

    void OnPlayerBeforeLogout(Player* player) override
    {
        TrackerManager::Instance().RemovePlayer(player);
    }

    void OnPlayerMapChanged(Player* player) override
    {
        TrackerManager::Instance().RemovePlayer(player);
        // Sequence zero is an unconditional session reset. It prevents a delayed
        // response from the previous map leaving a stale world-space marker active.
        SendAddonMessage(player, "CLEAR|0");
    }
};
}

void AddSC_warcraftxl_ui_tracker()
{
    new WarcraftXLUITracker::TrackerWorldScript();
    new WarcraftXLUITracker::TrackerPlayerScript();
}
