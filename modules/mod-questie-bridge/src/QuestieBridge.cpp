#include "QuestieBridgeProtocol.h"

#include "Chat.h"
#include "ChatCommand.h"
#include "CommandScript.h"
#include "Config.h"
#include "DBCStores.h"
#include "GameObjectData.h"
#include "GameEventMgr.h"
#include "Log.h"
#include "LootMgr.h"
#include "MapMgr.h"
#include "ObjectMgr.h"
#include "Player.h"
#include "PlayerScript.h"
#include "QuestDef.h"
#include "RBAC.h"
#include "WorldPacket.h"
#include "WorldScript.h"
#include "WorldSession.h"

#include <algorithm>
#include <chrono>
#include <deque>
#include <map>
#include <mutex>
#include <set>
#include <unordered_map>

namespace QuestieBridge
{
    namespace
    {
        using Ids = std::vector<uint32>;
        using Relations = std::unordered_map<uint32, Ids>;
        constexpr uint32 SpawnPageSize = 256;
        constexpr uint32 CatalogPageSize = 24;

        struct Point
        {
            uint32 Map;
            uint32 Phase;
            uint8 Difficulty;
            float X;
            float Y;
            float Z;
        };

        struct Sources
        {
            Ids Npcs;
            Ids Objects;
            Ids Items;
            Ids Vendors;
            Ids Rewards;
            Ids Quests;
        };

        struct Peer
        {
            uint32 Nonce = 0;
            uint32 LastSequence = 0;
            uint32 Tick = 0;
            uint32 Window = 0;
            uint32 Requests = 0;
            std::deque<Request> Incoming;
            std::deque<std::string> Outgoing;
        };

        std::mutex stateMutex;
        bool enabled = true;
        uint64 revision = 0;
        std::unordered_map<uint64, Peer> peers;
        std::unordered_map<uint32, std::vector<Point>> npcPoints;
        std::unordered_map<uint32, std::vector<Point>> objectPoints;
        std::unordered_map<uint32, Sources> itemSources;
        Relations questNpcStarts, questNpcEnds, questObjectStarts, questObjectEnds, questItemStarts;
        Relations npcStarts, npcEnds, objectStarts, objectEnds;
        std::map<uint32, WorldMapAreaEntry> maps;

        void Unique(Ids& ids)
        {
            std::sort(ids.begin(), ids.end());
            ids.erase(std::unique(ids.begin(), ids.end()), ids.end());
        }

        void AddRelations(QuestRelations const& relations, Relations& byQuest, Relations& byEntry)
        {
            for (auto const& [entry, quest] : relations)
            {
                byQuest[quest].push_back(entry);
                byEntry[entry].push_back(quest);
            }
        }

        void LootItems(LootTemplate const* loot, std::set<uint32>& items, std::set<uint32>& visited)
        {
            if (!loot)
                return;

            std::vector<LootStoreItem const*> entries;
            loot->GetEntries(entries);
            for (LootStoreItem const* row : entries)
            {
                if (row->reference > 0)
                {
                    uint32 reference = static_cast<uint32>(row->reference);
                    if (visited.insert(reference).second)
                        LootItems(LootTemplates_Reference.GetLootFor(reference), items, visited);
                }
                else if (row->itemid)
                    items.insert(row->itemid);
            }
        }

        void IndexLoot(LootStore const& store, uint32 lootId, uint32 entry, char kind)
        {
            if (!lootId)
                return;

            std::set<uint32> items, visited;
            LootItems(store.GetLootFor(lootId), items, visited);
            for (uint32 item : items)
            {
                Sources& sources = itemSources[item];
                (kind == 'N' ? sources.Npcs : kind == 'O' ? sources.Objects : sources.Items).push_back(entry);
            }
        }

        void Rebuild()
        {
            // Caller holds stateMutex. Snapshots contain values, never pointers into reloadable spawn stores.
            npcPoints.clear();
            objectPoints.clear();
            itemSources.clear();
            questNpcStarts.clear();
            questNpcEnds.clear();
            questObjectStarts.clear();
            questObjectEnds.clear();
            questItemStarts.clear();
            npcStarts.clear();
            npcEnds.clear();
            objectStarts.clear();
            objectEnds.clear();
            maps.clear();

            AddRelations(*sObjectMgr->GetCreatureQuestRelationMap(), questNpcStarts, npcStarts);
            AddRelations(*sObjectMgr->GetCreatureQuestInvolvedRelationMap(), questNpcEnds, npcEnds);
            AddRelations(*sObjectMgr->GetGOQuestRelationMap(), questObjectStarts, objectStarts);
            AddRelations(*sObjectMgr->GetGOQuestInvolvedRelationMap(), questObjectEnds, objectEnds);

            for (uint32 index = 0; index < sAreaTableStore.GetNumRows(); ++index)
                if (AreaTableEntry const* area = sAreaTableStore.LookupEntry(index))
                    if (WorldMapAreaEntry const* map = GetWorldMapAreaEntry(area->ID))
                        if (map->area_id && map->x1 != map->x2 && map->y1 != map->y2)
                            maps[map->area_id] = *map;

            for (auto const& [guid, spawn] : sObjectMgr->GetAllCreatureData())
            {
                Point point{spawn.mapid, spawn.phaseMask, spawn.spawnMask, spawn.posX, spawn.posY, spawn.posZ};
                for (uint32 entry : {spawn.id, spawn.id2, spawn.id3})
                {
                    if (!entry)
                        continue;
                    npcPoints[entry].push_back(point);
                    if (CreatureTemplate const* creature = sObjectMgr->GetCreatureTemplate(entry))
                        for (uint32 credit : creature->KillCredit)
                            if (credit && credit != entry)
                                npcPoints[credit].push_back(point);
                }
            }
            for (auto const& [guid, spawn] : sObjectMgr->GetAllGOData())
                objectPoints[spawn.id].push_back({spawn.mapid, spawn.phaseMask, spawn.spawnMask,
                    spawn.posX, spawn.posY, spawn.posZ});

            for (auto const& [entry, creature] : *sObjectMgr->GetCreatureTemplates())
            {
                IndexLoot(LootTemplates_Creature, creature.lootid, entry, 'N');
                IndexLoot(LootTemplates_Pickpocketing, creature.pickpocketLootId, entry, 'N');
                IndexLoot(LootTemplates_Skinning, creature.SkinLootId, entry, 'N');
                if (VendorItemData const* vendor = sObjectMgr->GetNpcVendorItemList(entry))
                    for (VendorItem const* item : vendor->m_items)
                        itemSources[item->item].Vendors.push_back(entry);
            }
            for (auto const& [entry, object] : *sObjectMgr->GetGameObjectTemplates())
                IndexLoot(LootTemplates_Gameobject, object.GetLootId(), entry, 'O');
            for (auto const& [entry, item] : *sObjectMgr->GetItemTemplateStore())
            {
                IndexLoot(LootTemplates_Item, entry, entry, 'I');
                if (item.StartQuest)
                    questItemStarts[item.StartQuest].push_back(entry);
            }
            for (auto const& [id, quest] : sObjectMgr->GetQuestTemplates())
            {
                for (uint32 item : quest->RequiredItemId)
                    if (item)
                        itemSources[item].Quests.push_back(id);
                for (uint32 item : quest->RewardItemId)
                    if (item)
                        itemSources[item].Rewards.push_back(id);
                for (uint32 item : quest->RewardChoiceItemId)
                    if (item)
                        itemSources[item].Rewards.push_back(id);
            }
            for (auto& [id, sources] : itemSources)
                for (Ids* ids : {&sources.Npcs, &sources.Objects, &sources.Items, &sources.Vendors,
                    &sources.Quests, &sources.Rewards})
                    Unique(*ids);

            revision = std::max<uint64>(revision + 1, static_cast<uint64>(
                std::chrono::system_clock::now().time_since_epoch() / std::chrono::milliseconds(1)));
            LOG_INFO("module", "Questie bridge ready: revision {}, {} quests, {} creature entries, {} objects, {} maps",
                revision, sObjectMgr->GetQuestTemplates().size(), npcPoints.size(), objectPoints.size(), maps.size());
        }

        void NestedList(Writer& writer, uint32 index, Ids const& values)
        {
            writer.Number(index);
            writer.Table();
            uint32 offset = 0;
            for (uint32 id : values)
            {
                writer.Number(++offset);
                writer.Number(id);
            }
            writer.End();
        }

        std::string Localized(std::string value, std::vector<std::string> const& locale, Player* player)
        {
            ObjectMgr::GetLocaleString(locale, player->GetSession()->GetSessionDbLocaleIndex(), value);
            return value;
        }

        bool CanOffer(Player* player, Quest const* quest)
        {
            uint16 event = quest->GetEventIdForQuest();
            return (!event || sGameEventMgr->IsActiveEvent(event)) && player->CanTakeQuest(quest, false);
        }

        void QuestData(Writer& writer, Quest const* quest, Player* player)
        {
            uint32 id = quest->GetQuestId();
            std::string title = quest->GetTitle();
            if (QuestLocale const* locale = sObjectMgr->GetQuestLocale(id))
                title = Localized(title, locale->Title, player);
            writer.Text("name", title);
            writer.Field("requiredLevel", quest->GetMinLevel());
            writer.Field("questLevel", quest->GetQuestLevel());
            writer.Field("requiredRaces", quest->GetAllowableRaces());
            writer.Field("requiredClasses", quest->GetRequiredClasses());
            writer.Field("zoneOrSort", quest->GetZoneOrSort());
            writer.Field("sourceItemId", quest->GetSrcItemId());
            writer.Field("questFlags", quest->GetFlags());
            writer.Field("specialFlags", quest->IsRepeatable() ? 1 : 0);
            writer.Field("nextQuestInChain", quest->GetNextQuestInChain());
            writer.Field("breadcrumbForQuestId", quest->GetBreadcrumbForQuestId());
            writer.Field("requiredMaxLevel", quest->GetMaxLevel());
            writer.Field("parentQuest", 0);
            writer.Field("requiredSpell", 0);
            writer.Field("requiredSpecialization", 0);
            writer.Field("availableUntilCompleted", 0);
            writer.Field("availableStartingWith", 0);
            writer.String("startedBy");
            writer.Table();
            NestedList(writer, 1, questNpcStarts[id]);
            NestedList(writer, 2, questObjectStarts[id]);
            NestedList(writer, 3, questItemStarts[id]);
            writer.End();
            writer.String("finishedBy");
            writer.Table();
            NestedList(writer, 1, questNpcEnds[id]);
            NestedList(writer, 2, questObjectEnds[id]);
            writer.End();
            writer.String("objectivesText");
            writer.Table();
            for (uint32 i = 0; i < QUEST_OBJECTIVES_COUNT; ++i)
                if (!quest->ObjectiveText[i].empty())
                {
                    writer.Number(i + 1);
                    std::string text = quest->ObjectiveText[i];
                    if (QuestLocale const* locale = sObjectMgr->GetQuestLocale(id))
                        text = Localized(text, locale->ObjectiveText[i], player);
                    writer.String(text);
                }
            writer.End();
            writer.String("objectives");
            writer.Table();
            for (uint32 type = 1; type <= 3; ++type)
            {
                writer.Number(type);
                writer.Table();
                uint32 index = 0;
                for (uint32 i = 0; i < (type == 3 ? QUEST_ITEM_OBJECTIVES_COUNT : QUEST_OBJECTIVES_COUNT); ++i)
                {
                    int32 entry = type == 3 ? static_cast<int32>(quest->RequiredItemId[i]) : quest->RequiredNpcOrGo[i];
                    if (!entry || (type == 1 && entry < 0) || (type == 2 && entry > 0))
                        continue;
                    writer.Number(++index);
                    writer.Table();
                    writer.Number(1);
                    writer.Number(std::abs(entry));
                    if (type != 3 && !quest->ObjectiveText[i].empty())
                    {
                        std::string text = quest->ObjectiveText[i];
                        if (QuestLocale const* locale = sObjectMgr->GetQuestLocale(id))
                            text = Localized(text, locale->ObjectiveText[i], player);
                        writer.Number(2);
                        writer.String(text);
                    }
                    writer.End();
                }
                writer.End();
            }
            if (quest->GetRepObjectiveFaction())
                NestedList(writer, 4, {quest->GetRepObjectiveFaction(), uint32(quest->GetRepObjectiveValue())});
            writer.End();
            Ids previous;
            for (int32 previousId : quest->prevQuests)
                if (previousId > 0)
                    previous.push_back(static_cast<uint32>(previousId));
            writer.List("preQuestSingle", previous);
            Ids sourceItems;
            for (uint32 item : quest->ItemDrop)
                if (item)
                    sourceItems.push_back(item);
            writer.List("requiredSourceItems", sourceItems);
            if (quest->GetRequiredSkill())
                writer.List("requiredSkill", {quest->GetRequiredSkill(), quest->GetRequiredSkillValue()});
            if (quest->GetRequiredMinRepFaction())
                writer.Pair("requiredMinRep", quest->GetRequiredMinRepFaction(), quest->GetRequiredMinRepValue());
            if (quest->GetRequiredMaxRepFaction())
                writer.Pair("requiredMaxRep", quest->GetRequiredMaxRepFaction(), quest->GetRequiredMaxRepValue());
            writer.String("canTake");
            writer.Boolean(CanOffer(player, quest));
            // Quest POIs are the data-driven location source for scripted/exploration objectives.
            // Their AreaId is a native WorldMapArea ID, not an AreaTable ID.
            if (QuestPOIVector const* pois = sObjectMgr->GetQuestPOIVector(id))
            {
                writer.String("serverObjectives");
                writer.Table();
                uint32 index = 0;
                for (QuestPOI const& poi : *pois)
                {
                    if (poi.ObjectiveIndex < 0 || poi.FloorId || poi.points.empty())
                        continue;
                    auto found = std::find_if(maps.begin(), maps.end(), [&](auto const& pair)
                    {
                        return pair.second.ID == poi.AreaId && pair.second.map_id == poi.MapId;
                    });
                    if (found == maps.end())
                        continue;
                    float x = 0, y = 0;
                    for (QuestPOIPoint const& point : poi.points)
                    {
                        x += point.x;
                        y += point.y;
                    }
                    x /= poi.points.size();
                    y /= poi.points.size();
                    Map2ZoneCoordinates(x, y, found->first);
                    if (!std::isfinite(x) || !std::isfinite(y) || x < 0 || x > 100 || y < 0 || y > 100)
                        continue;
                    writer.Number(++index);
                    writer.Table();
                    writer.Number(1); writer.Table();
                    writer.Number(found->first); writer.Table();
                    writer.Number(1); writer.Table();
                    writer.Number(1); writer.Real(x);
                    writer.Number(2); writer.Real(y);
                    writer.End(); writer.End(); writer.End();
                    writer.Number(2); writer.Number(17);
                    writer.Number(3); writer.String(quest->GetObjectives());
                    writer.Number(4); writer.Number(poi.ObjectiveIndex + 1);
                    writer.End();
                }
                writer.End();
            }
        }

        bool InArea(Point const& point, WorldMapAreaEntry const& map)
        {
            return point.Map == map.map_id && point.X >= std::min(map.x1, map.x2)
                && point.X <= std::max(map.x1, map.x2) && point.Y >= std::min(map.y1, map.y2)
                && point.Y <= std::max(map.y1, map.y2);
        }

        uint32 PointZone(Point const& point)
        {
            uint32 zone = sMapMgr->GetZoneId(point.Phase, point.Map, point.X, point.Y, point.Z);
            if (maps.contains(zone))
                return zone;
            return 0; // Unmapped instance/terrain is not a percentage-coordinate location.
        }

        void WriteSpawns(Writer& writer, std::vector<Point> const& points, Player* player, uint32 page)
        {
            uint32 end = std::min<uint32>(points.size(), page + SpawnPageSize);
            std::map<uint32, std::vector<std::pair<float, float>>> zones;
            for (uint32 index = page; index < end; ++index)
            {
                Point const& point = points[index];
                if (!(point.Phase & player->GetPhaseMask()))
                    continue;
                uint32 zone = PointZone(point);
                if (!zone)
                    continue;
                float x = point.X, y = point.Y;
                Map2ZoneCoordinates(x, y, zone);
                if (std::isfinite(x) && std::isfinite(y) && x >= 0 && x <= 100 && y >= 0 && y <= 100)
                    zones[zone].emplace_back(x, y);
            }
            writer.String("spawns");
            writer.Table();
            for (auto const& [zone, locations] : zones)
            {
                writer.Number(zone);
                writer.Table();
                uint32 index = 0;
                for (auto const& [x, y] : locations)
                {
                    writer.Number(++index);
                    writer.Table();
                    writer.Number(1); writer.Real(x);
                    writer.Number(2); writer.Real(y);
                    writer.End();
                }
                writer.End();
            }
            writer.End();
            writer.Field("zoneID", zones.empty() ? 0 : zones.begin()->first);
            writer.Field("next", end < points.size() ? end : 0);
        }

        void NodeData(Writer& writer, Request const& request, Player* player)
        {
            uint32 id = request.Id;
            if (request.Kind == 'N')
            {
                CreatureTemplate const* npc = sObjectMgr->GetCreatureTemplate(id);
                if (!npc)
                    return;
                std::string name = npc->Name, subName = npc->SubName;
                if (CreatureLocale const* locale = sObjectMgr->GetCreatureLocale(id))
                {
                    name = Localized(name, locale->Name, player);
                    subName = Localized(subName, locale->Title, player);
                }
                writer.Text("name", name);
                writer.Text("subName", subName);
                writer.Field("minLevel", npc->minlevel);
                writer.Field("maxLevel", npc->maxlevel);
                writer.Field("rank", npc->rank);
                writer.Field("factionID", npc->faction);
                writer.Field("npcFlags", npc->npcflag);
                std::string team = "AH";
                if (FactionTemplateEntry const* faction = sFactionTemplateStore.LookupEntry(npc->faction))
                {
                    uint32 mask = faction->ourMask & (FACTION_MASK_ALLIANCE | FACTION_MASK_HORDE);
                    if (mask == FACTION_MASK_ALLIANCE)
                        team = "A";
                    else if (mask == FACTION_MASK_HORDE)
                        team = "H";
                }
                writer.Text("friendlyToFaction", team);
                writer.List("questStarts", npcStarts[id]);
                writer.List("questEnds", npcEnds[id]);
                WriteSpawns(writer, npcPoints[id], player, request.Page);
            }
            else
            {
                GameObjectTemplate const* object = sObjectMgr->GetGameObjectTemplate(id);
                if (!object)
                    return;
                std::string name = object->name;
                if (GameObjectLocale const* locale = sObjectMgr->GetGameObjectLocale(id))
                    name = Localized(name, locale->Name, player);
                writer.Text("name", name);
                writer.List("questStarts", objectStarts[id]);
                writer.List("questEnds", objectEnds[id]);
                WriteSpawns(writer, objectPoints[id], player, request.Page);
            }
        }

        void ItemData(Writer& writer, uint32 id, Player* player)
        {
            ItemTemplate const* item = sObjectMgr->GetItemTemplate(id);
            if (!item)
                return;
            std::string name = item->Name1;
            if (ItemLocale const* locale = sObjectMgr->GetItemLocale(id))
                name = Localized(name, locale->Name, player);
            writer.Text("name", name);
            writer.Field("startQuest", item->StartQuest);
            writer.Field("flags", item->Flags);
            writer.Field("foodType", item->FoodType);
            writer.Field("itemLevel", item->ItemLevel);
            writer.Field("requiredLevel", item->RequiredLevel);
            writer.Field("ammoType", item->AmmoType);
            writer.Field("class", item->Class);
            writer.Field("subClass", item->SubClass);
            Sources const& sources = itemSources[id];
            writer.List("npcDrops", sources.Npcs);
            writer.List("objectDrops", sources.Objects);
            writer.List("itemDrops", sources.Items);
            writer.List("vendors", sources.Vendors);
            writer.List("questRewards", sources.Rewards);
            writer.List("relatedQuests", sources.Quests);
        }

        void MapData(Writer& writer, Request const& request, Player* player)
        {
            writer.String("maps");
            writer.Table();
            uint32 index = 0, written = 0;
            for (auto const& [area, map] : maps)
            {
                if (index++ < request.Page)
                    continue;
                if (written++ == 32)
                    break;
                writer.Number(area);
                writer.Table();
                writer.Field("id", map.ID);
                writer.Field("map", map.map_id);
                writer.Field("area", area);
                writer.Field("virtual", map.virtual_map_id);
                writer.String("x1"); writer.Real(map.x1);
                writer.String("x2"); writer.Real(map.x2);
                writer.String("y1"); writer.Real(map.y1);
                writer.String("y2"); writer.Real(map.y2);
                if (AreaTableEntry const* entry = sAreaTableStore.LookupEntry(area))
                    writer.Text("name", entry->area_name[player->GetSession()->GetSessionDbcLocale()]);
                writer.End();
            }
            writer.End();
            writer.Field("next", request.Page + 32 < maps.size() ? request.Page + 32 : 0);
        }

        void Catalog(Writer& writer, Request const& request, Player* player)
        {
            uint32 area = request.Id ? request.Id : player->GetZoneId();
            std::set<uint32> ids;
            auto map = maps.find(area);
            if (map != maps.end())
            {
                auto collect = [&](Relations const& starts, auto const& points)
                {
                    for (auto const& [entry, quests] : starts)
                    {
                        auto found = points.find(entry);
                        if (found == points.end())
                            continue;
                        bool present = std::any_of(found->second.begin(), found->second.end(), [&](Point const& point)
                        {
                            return (point.Phase & player->GetPhaseMask()) && InArea(point, map->second);
                        });
                        if (present)
                            ids.insert(quests.begin(), quests.end());
                    }
                };
                collect(npcStarts, npcPoints);
                collect(objectStarts, objectPoints);
            }
            // Item starters and scripted starters can lack a static giver.
            for (auto const& [id, quest] : sObjectMgr->GetQuestTemplates())
                if (quest->GetZoneOrSort() == static_cast<int32>(area))
                    ids.insert(id);

            writer.Field("area", area);
            writer.String("quests");
            writer.Table();
            uint32 written = 0, next = 0;
            for (uint32 id : ids)
            {
                if (id <= request.Page)
                    continue;
                Quest const* quest = sObjectMgr->GetQuestTemplate(id);
                if (!quest || !CanOffer(player, quest))
                    continue;
                if (written == CatalogPageSize)
                {
                    next = id - 1;
                    break;
                }
                ++written;
                writer.Number(id);
                writer.Table();
                QuestData(writer, quest, player);
                writer.End();
            }
            writer.End();
            writer.Field("next", next);
        }

        std::string Response(Request const& request, Player* player)
        {
            Writer writer;
            writer.Table();
            writer.Field("protocol", 1);
            writer.Text("revision", std::to_string(revision));
            writer.Field("phase", player->GetPhaseMask());
            writer.Field("map", player->GetMapId());
            writer.Field("area", player->GetZoneId());
            writer.Text("kind", std::string(1, request.Kind));
            writer.Field("id", request.Id);
            writer.Field("page", request.Page);
            writer.String("data");
            writer.Table();
            if (request.Kind == 'H')
            {
                writer.Field("quests", sObjectMgr->GetQuestTemplates().size());
                writer.Field("maps", maps.size());
            }
            else if (request.Kind == 'Q')
            {
                if (Quest const* quest = sObjectMgr->GetQuestTemplate(request.Id))
                    QuestData(writer, quest, player);
            }
            else if (request.Kind == 'N' || request.Kind == 'O')
                NodeData(writer, request, player);
            else if (request.Kind == 'I')
                ItemData(writer, request.Id, player);
            else if (request.Kind == 'M')
                MapData(writer, request, player);
            else if (request.Kind == 'C')
                Catalog(writer, request, player);
            writer.End();
            writer.End();
            return writer.Finish();
        }
    }
}

class questie_bridge_world : public WorldScript
{
public:
    questie_bridge_world() : WorldScript("questie_bridge_world") { }

    void OnAfterConfigLoad(bool reload) override
    {
        std::lock_guard lock(QuestieBridge::stateMutex);
        QuestieBridge::enabled = sConfigMgr->GetOption<bool>("QuestieBridge.Enable", true);
        if (reload && QuestieBridge::revision)
            QuestieBridge::Rebuild();
    }

    void OnStartup() override
    {
        std::lock_guard lock(QuestieBridge::stateMutex);
        QuestieBridge::Rebuild();
    }
};

class questie_bridge_player : public PlayerScript
{
public:
    questie_bridge_player() : PlayerScript("questie_bridge_player",
        {PLAYERHOOK_CAN_PLAYER_USE_PRIVATE_CHAT, PLAYERHOOK_ON_UPDATE, PLAYERHOOK_ON_LOGOUT}) { }

    bool OnPlayerCanUseChat(Player* player, uint32 type, uint32 language, std::string& message,
        Player* receiver) override
    {
        using namespace QuestieBridge;
        std::string_view raw(message);
        if (language != LANG_ADDON || !raw.starts_with("FTAQuest\t"))
            return true;
        // Never relay this namespace to another client; only the server may answer it.
        if (!player || receiver != player || type != CHAT_MSG_WHISPER)
            return false;
        raw.remove_prefix(Prefix.size() + 1);
        Request request;
        if (!ParseRequest(raw, request))
            return false;

        std::lock_guard lock(stateMutex);
        if (!enabled || !revision)
            return false;
        Peer& peer = peers[player->GetGUID().GetRawValue()];
        if (++peer.Requests > 12 || peer.Incoming.size() >= 8)
            return false;
        if (peer.Nonce != request.Nonce)
        {
            if (request.Kind != 'H')
                return false;
            peer.Nonce = request.Nonce;
            peer.LastSequence = 0;
            peer.Incoming.clear();
            peer.Outgoing.clear();
        }
        if (request.Sequence <= peer.LastSequence)
            return false;
        peer.LastSequence = request.Sequence;
        peer.Incoming.push_back(request);
        return false;
    }

    void OnPlayerUpdate(Player* player, uint32 diff) override
    {
        using namespace QuestieBridge;
        std::vector<std::string> send;
        {
            std::lock_guard lock(stateMutex);
            auto found = peers.find(player->GetGUID().GetRawValue());
            if (found == peers.end() || !enabled)
                return;
            Peer& peer = found->second;
            peer.Window += diff;
            if (peer.Window >= 1000)
            {
                peer.Window %= 1000;
                peer.Requests = 0;
            }
            peer.Tick += diff;
            if (peer.Tick < 100)
                return;
            peer.Tick %= 100;
            if (peer.Outgoing.empty() && !peer.Incoming.empty())
            {
                Request request = peer.Incoming.front();
                peer.Incoming.pop_front();
                try
                {
                    for (std::string& chunk : Pack(request, Response(request, player)))
                        peer.Outgoing.push_back(std::move(chunk));
                }
                catch (std::exception const& error)
                {
                    LOG_ERROR("module", "Questie bridge {}:{} failed: {}", request.Kind, request.Id, error.what());
                }
            }
            for (uint32 i = 0; i < 4 && !peer.Outgoing.empty(); ++i)
            {
                send.push_back(std::move(peer.Outgoing.front()));
                peer.Outgoing.pop_front();
            }
        }
        for (std::string const& chunk : send)
        {
            WorldPacket packet;
            ChatHandler::BuildChatPacket(packet, CHAT_MSG_WHISPER, LANG_ADDON, player, player,
                std::string(Prefix) + "\t" + chunk);
            player->GetSession()->SendPacket(&packet);
        }
    }

    void OnPlayerLogout(Player* player) override
    {
        std::lock_guard lock(QuestieBridge::stateMutex);
        QuestieBridge::peers.erase(player->GetGUID().GetRawValue());
    }
};

using namespace Acore::ChatCommands;

class questie_bridge_commands : public CommandScript
{
public:
    questie_bridge_commands() : CommandScript("questie_bridge_commands") { }

    ChatCommandTable GetCommands() const override
    {
        static ChatCommandTable bridgeCommands =
        {
            {"status", Status, rbac::RBAC_PERM_COMMAND_DEBUG, Console::Yes},
            {"reload", Reload, rbac::RBAC_PERM_COMMAND_DEBUG, Console::Yes}
        };
        static ChatCommandTable commands = {{"questiebridge", bridgeCommands}};
        return commands;
    }

    static bool Status(ChatHandler* handler)
    {
        std::lock_guard lock(QuestieBridge::stateMutex);
        handler->PSendSysMessage("Questie bridge: enabled {}, revision {}, clients {}, mapped areas {}",
            QuestieBridge::enabled, QuestieBridge::revision, QuestieBridge::peers.size(), QuestieBridge::maps.size());
        return true;
    }

    static bool Reload(ChatHandler* handler)
    {
        std::lock_guard lock(QuestieBridge::stateMutex);
        QuestieBridge::Rebuild();
        handler->SendSysMessage("Questie bridge rebuilt from loaded server data. Clients refresh automatically.");
        return true;
    }
};

void AddSC_mod_questie_bridge()
{
    new questie_bridge_world();
    new questie_bridge_player();
    new questie_bridge_commands();
}
