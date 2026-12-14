/*
 * Dynamic Loot Browser
 *
 * Companion server module for AtlasLoot_DynamicMobLoot.
 * Provides on-demand creature loot and reverse item lookup over addon messages.
 */

#include "Chat.h"
#include "Config.h"
#include "CreatureData.h"
#include "DatabaseEnv.h"
#include "DBCStores.h"
#include "GameTime.h"
#include "ItemTemplate.h"
#include "Log.h"
#include "ObjectMgr.h"
#include "Player.h"
#include "ScriptMgr.h"
#include "SharedDefines.h"
#include "StringFormat.h"
#include "World.h"
#include "WorldPacket.h"

#include <algorithm>
#include <cctype>
#include <cmath>
#include <cstdint>
#include <iomanip>
#include <limits>
#include <map>
#include <set>
#include <sstream>
#include <string_view>
#include <unordered_map>
#include <unordered_set>
#include <utility>
#include <vector>

namespace
{
constexpr char const* DYNAMIC_LOOT_PREFIX = "DinkleDloot";
constexpr uint32 DYNAMIC_LOOT_MAX_PAYLOAD = 230;
constexpr uint32 DYNAMIC_LOOT_MAX_SEARCH_TEXT = 64;

struct DynamicLootConfig
{
    bool Enable = true;
    bool RequireGM = false;
    uint32 MaxResults = 100;
    uint32 MaxItemsPerCreature = 200;
    bool IncludeReferenceLoot = true;
    bool ResolveReferenceLootRecursive = true;
    uint32 MaxReferenceDepth = 10;
    bool HideZeroChance = true;
    bool HideQuestRequiredByDefault = false;
    bool HidePoorQualityByDefault = true;
    bool EnableReverseItemSearch = true;
    uint32 ThrottleMs = 500;
    bool Debug = false;
    uint32 Revision = 0;
    std::unordered_set<uint32> ExcludedEntries;
    std::vector<std::pair<uint32, uint32>> ExcludedRanges;
};

struct LootRow
{
    uint32 Entry = 0;
    uint32 Item = 0;
    int32 Reference = 0;
    float Chance = 0.0f;
    bool QuestRequired = false;
    uint16 LootMode = 0;
    uint8 GroupId = 0;
    uint8 MinCount = 0;
    uint8 MaxCount = 0;
};

struct ReferenceHeader
{
    uint32 ReferenceId = 0;
    float Chance = 0.0f;
    uint16 LootMode = 0;
    uint8 GroupId = 0;
    bool QuestRequired = false;
    uint32 Depth = 0;
    std::string Path;
};

struct ResolvedLootItem
{
    uint32 ItemId = 0;
    float Chance = 0.0f;
    uint8 MinCount = 0;
    uint8 MaxCount = 0;
    uint8 GroupId = 0;
    uint16 LootMode = 0;
    bool QuestRequired = false;
    bool FromReference = false;
    uint32 SourceId = 0;
    uint32 ReferenceId = 0;
    uint32 Depth = 0;
    std::string ReferencePath;
};

struct CreatureResult
{
    uint32 Entry = 0;
    uint32 LootId = 0;
    uint32 MinLevel = 0;
    uint32 MaxLevel = 0;
    uint32 Rank = 0;
    bool DungeonBoss = false;
    std::string Name;
};

struct ItemResult
{
    uint32 Entry = 0;
    std::string Name;
    uint32 Quality = 0;
    uint32 ItemLevel = 0;
    uint32 RequiredLevel = 0;
    uint32 Class = 0;
    uint32 SubClass = 0;
    uint32 InventoryType = 0;
};

struct MapResult
{
    uint32 Id = 0;
    std::string Name;
    uint32 Expansion = 0;
    uint32 MapType = 0;
    std::string Category;
};

DynamicLootConfig s_config;
std::unordered_map<uint64, uint32> s_lastRequestMs;
std::unordered_map<uint32, std::vector<LootRow>> s_creatureLootCache;
std::unordered_map<uint32, std::vector<LootRow>> s_referenceLootCache;
std::vector<MapResult> s_browsableMapCache;
uint32 s_browsableMapCacheLimit = 0;
bool s_browsableMapCacheReady = false;

std::string Trim(std::string_view text)
{
    size_t begin = 0;
    while (begin < text.size() && std::isspace(static_cast<unsigned char>(text[begin])))
        ++begin;

    size_t end = text.size();
    while (end > begin && std::isspace(static_cast<unsigned char>(text[end - 1])))
        --end;

    return std::string(text.substr(begin, end - begin));
}

std::string SanitizeForAddon(std::string text, size_t maxLen = 96)
{
    for (char& c : text)
        if (c == '|' || c == '\t' || c == '\n' || c == '\r' || static_cast<unsigned char>(c) < 32)
            c = ' ';

    if (text.size() > maxLen)
        text.resize(maxLen);

    return text;
}

std::vector<std::string_view> Split(std::string_view text, char delimiter)
{
    std::vector<std::string_view> parts;
    size_t start = 0;

    while (start <= text.size())
    {
        size_t end = text.find(delimiter, start);
        if (end == std::string_view::npos)
            end = text.size();

        parts.emplace_back(text.substr(start, end - start));

        if (end == text.size())
            break;

        start = end + 1;
    }

    return parts;
}

bool StartsWith(std::string_view text, std::string_view prefix)
{
    return text.size() >= prefix.size() && text.substr(0, prefix.size()) == prefix;
}

bool ParseUInt(std::string_view text, uint32& value)
{
    std::string trimmed = Trim(text);
    if (trimmed.empty())
        return false;

    uint64 result = 0;
    for (char c : trimmed)
    {
        if (!std::isdigit(static_cast<unsigned char>(c)))
            return false;

        result = (result * 10) + uint32(c - '0');
        if (result > std::numeric_limits<uint32>::max())
            return false;
    }

    value = uint32(result);
    return true;
}

std::string FormatChance(float chance)
{
    std::ostringstream out;
    out << std::fixed << std::setprecision(chance < 1.0f && chance > 0.0f ? 3 : 2) << chance;
    return out.str();
}

std::string ToLower(std::string text)
{
    std::transform(text.begin(), text.end(), text.begin(), [](unsigned char c)
    {
        return static_cast<char>(std::tolower(c));
    });

    return text;
}

std::string NormalizeLoose(std::string text)
{
    std::string normalized;
    normalized.reserve(text.size());

    for (unsigned char c : text)
        if (std::isalnum(c))
            normalized.push_back(static_cast<char>(std::tolower(c)));

    return normalized;
}

std::string GetMapName(MapEntry const* mapEntry)
{
    if (!mapEntry)
        return "Unknown Map";

    char const* name = mapEntry->name[sWorld->GetDefaultDbcLocale()];
    if (!name || !*name)
        name = mapEntry->name[0];

    return (name && *name) ? name : Acore::StringFormat("Map {}", mapEntry->MapID);
}

std::string GetExpansionName(uint32 expansion)
{
    switch (expansion)
    {
        case 0:
            return "Classic";
        case 1:
            return "Outland";
        case 2:
            return "Northrend";
        default:
            return Acore::StringFormat("Expansion {}", expansion);
    }
}

std::string GetMapKind(MapEntry const* mapEntry)
{
    if (!mapEntry)
        return "Maps";

    if (mapEntry->IsRaid())
        return "Raids";

    if (mapEntry->IsNonRaidDungeon())
        return "Dungeons";

    return "World";
}

std::string GetMapCategory(MapEntry const* mapEntry)
{
    if (!mapEntry)
        return "Maps";

    return Acore::StringFormat("{} {}", GetExpansionName(mapEntry->Expansion()), GetMapKind(mapEntry));
}

uint32 GetMapKindOrder(MapEntry const* mapEntry)
{
    if (!mapEntry)
        return 2;

    if (mapEntry->IsRaid())
        return 0;

    if (mapEntry->IsNonRaidDungeon())
        return 1;

    return 2;
}

std::vector<uint32> ParseUIntList(std::string const& text)
{
    std::vector<uint32> values;
    std::string token;
    std::stringstream stream(text);

    while (std::getline(stream, token, ','))
    {
        uint32 value = 0;
        if (ParseUInt(token, value))
            values.push_back(value);
    }

    return values;
}

std::vector<std::pair<uint32, uint32>> ParseRangeList(std::string const& text)
{
    std::vector<std::pair<uint32, uint32>> ranges;
    std::string token;
    std::stringstream stream(text);

    while (std::getline(stream, token, ','))
    {
        token = Trim(token);
        size_t dash = token.find('-');
        if (dash == std::string::npos)
            continue;

        uint32 first = 0;
        uint32 second = 0;
        if (!ParseUInt(std::string_view(token).substr(0, dash), first) ||
            !ParseUInt(std::string_view(token).substr(dash + 1), second))
            continue;

        if (first > second)
            std::swap(first, second);

        ranges.emplace_back(first, second);
    }

    return ranges;
}

bool IsExcludedCreatureEntry(uint32 entry)
{
    if (s_config.ExcludedEntries.find(entry) != s_config.ExcludedEntries.end())
        return true;

    for (auto const& range : s_config.ExcludedRanges)
        if (entry >= range.first && entry <= range.second)
            return true;

    if (CreatureTemplate const* creatureTemplate = sObjectMgr->GetCreatureTemplate(entry))
        if (creatureTemplate->IsNPCBotOrPet())
            return true;

    return false;
}

bool IsMapLookupCandidate(CreatureTemplate const* creatureTemplate, bool encounterBoss)
{
    if (!creatureTemplate)
        return false;

    if (encounterBoss || creatureTemplate->HasFlagsExtra(CREATURE_FLAG_EXTRA_DUNGEON_BOSS))
        return true;

    return creatureTemplate->rank == CREATURE_ELITE_RARE ||
        creatureTemplate->rank == CREATURE_ELITE_RAREELITE ||
        creatureTemplate->rank == CREATURE_ELITE_WORLDBOSS;
}

uint32 GetCreatureLootId(CreatureTemplate const* creatureTemplate)
{
    if (!creatureTemplate)
        return 0;

    return creatureTemplate->lootid ? creatureTemplate->lootid : creatureTemplate->Entry;
}

void FillCreatureResult(CreatureResult& creature, CreatureTemplate const* creatureTemplate)
{
    if (!creatureTemplate)
        return;

    creature.MinLevel = creatureTemplate->minlevel;
    creature.MaxLevel = creatureTemplate->maxlevel;
    creature.Rank = creatureTemplate->rank;
    creature.DungeonBoss = creatureTemplate->HasFlagsExtra(CREATURE_FLAG_EXTRA_DUNGEON_BOSS);

    if (creature.Name.empty())
        creature.Name = creatureTemplate->Name;
}

void SendAddonMessage(Player* player, std::string const& payload)
{
    if (!player || !player->GetSession())
        return;

    std::string message = std::string(DYNAMIC_LOOT_PREFIX) + "\t" + payload;
    WorldPacket data;
    ChatHandler::BuildChatPacket(data, CHAT_MSG_WHISPER, LANG_ADDON, player, player, message);
    player->GetSession()->SendPacket(&data);
}

void SendChunked(Player* player, uint32 requestId, std::string const& kind, std::string const& payload)
{
    if (payload.size() <= DYNAMIC_LOOT_MAX_PAYLOAD)
    {
        SendAddonMessage(player, Acore::StringFormat("{}|{}|{}", kind, requestId, payload));
        return;
    }

    uint32 chunk = 0;
    for (size_t offset = 0; offset < payload.size(); offset += DYNAMIC_LOOT_MAX_PAYLOAD)
    {
        std::string part = payload.substr(offset, DYNAMIC_LOOT_MAX_PAYLOAD);
        SendAddonMessage(player, Acore::StringFormat("{}CHUNK|{}|{}|{}", kind, requestId, chunk++, part));
    }
}

void SendError(Player* player, uint32 requestId, std::string const& message)
{
    SendAddonMessage(player, Acore::StringFormat("ERR|{}|{}", requestId, SanitizeForAddon(message, 180)));
}

bool CanUseDynamicLoot(Player* player, uint32 requestId)
{
    if (!s_config.Enable)
    {
        SendError(player, requestId, "Dynamic loot browser is disabled.");
        return false;
    }

    if (s_config.RequireGM && (!player || !player->IsGameMaster()))
    {
        SendError(player, requestId, "Dynamic loot browser is available to GMs only.");
        return false;
    }

    return true;
}

bool IsThrottled(Player* player)
{
    if (!player || !s_config.ThrottleMs)
        return false;

    uint32 now = GameTime::GetGameTimeMS().count();
    uint64 key = player->GetGUID().GetCounter();
    auto itr = s_lastRequestMs.find(key);
    if (itr != s_lastRequestMs.end() && now - itr->second < s_config.ThrottleMs)
        return true;

    s_lastRequestMs[key] = now;
    return false;
}

std::vector<LootRow> LoadLootRows(char const* tableName, uint32 entry)
{
    std::vector<LootRow> rows;
    QueryResult result = WorldDatabase.Query(
        "SELECT `Entry`, `Item`, `Reference`, `Chance`, `QuestRequired`, `LootMode`, `GroupId`, `MinCount`, `MaxCount` "
        "FROM `{}` WHERE `Entry` = {}",
        tableName, entry);

    if (!result)
        return rows;

    do
    {
        Field* fields = result->Fetch();
        LootRow row;
        row.Entry = fields[0].Get<uint32>();
        row.Item = fields[1].Get<uint32>();
        row.Reference = fields[2].Get<int32>();
        row.Chance = fields[3].Get<float>();
        row.QuestRequired = fields[4].Get<bool>();
        row.LootMode = fields[5].Get<uint16>();
        row.GroupId = fields[6].Get<uint8>();
        row.MinCount = fields[7].Get<uint8>();
        row.MaxCount = fields[8].Get<uint8>();
        rows.push_back(row);
    } while (result->NextRow());

    return rows;
}

std::vector<LootRow> const& GetCreatureLootRows(uint32 lootId)
{
    auto itr = s_creatureLootCache.find(lootId);
    if (itr != s_creatureLootCache.end())
        return itr->second;

    auto result = s_creatureLootCache.emplace(lootId, LoadLootRows("creature_loot_template", lootId));
    return result.first->second;
}

std::vector<LootRow> const& GetReferenceLootRows(uint32 referenceId)
{
    auto itr = s_referenceLootCache.find(referenceId);
    if (itr != s_referenceLootCache.end())
        return itr->second;

    auto result = s_referenceLootCache.emplace(referenceId, LoadLootRows("reference_loot_template", referenceId));
    return result.first->second;
}

bool AddMapCreatureResult(uint32 entry, bool forceCandidate, std::string const& mapName, std::unordered_set<uint32>& seenEntries, std::vector<CreatureResult>& results, uint32 maxResults)
{
    if (!entry || !seenEntries.insert(entry).second)
        return false;

    if (IsExcludedCreatureEntry(entry))
        return false;

    CreatureTemplate const* creatureTemplate = sObjectMgr->GetCreatureTemplate(entry);
    if (!forceCandidate && !IsMapLookupCandidate(creatureTemplate, false))
        return false;

    uint32 lootId = GetCreatureLootId(creatureTemplate);
    if (!lootId || GetCreatureLootRows(lootId).empty())
        return false;

    CreatureResult creature;
    creature.Entry = entry;
    creature.LootId = lootId;
    creature.Name = creatureTemplate->Name;
    FillCreatureResult(creature, creatureTemplate);
    if (!mapName.empty())
        creature.Name = Acore::StringFormat("{} [{}]", creature.Name, mapName);

    results.push_back(creature);
    return results.size() >= maxResults;
}

float CombineChance(float parentChance, float childChance)
{
    if (parentChance > 0.0f && childChance > 0.0f)
        return (parentChance * childChance) / 100.0f;

    if (childChance > 0.0f)
        return childChance;

    return parentChance;
}

void ResolveReference(uint32 referenceId, uint32 depth, float parentChance, std::string const& path, std::unordered_set<uint32>& visited, std::vector<ReferenceHeader>& headers, std::vector<ResolvedLootItem>& out, bool hideZeroChance = true)
{
    if (!s_config.IncludeReferenceLoot)
        return;

    if (depth > s_config.MaxReferenceDepth)
        return;

    if (!visited.insert(referenceId).second)
        return;

    std::string nextPath = path.empty() ? std::to_string(referenceId) : path + ">" + std::to_string(referenceId);

    for (LootRow const& row : GetReferenceLootRows(referenceId))
    {
        if (row.Reference)
        {
            uint32 nestedReference = uint32(std::abs(row.Reference));
            headers.push_back({ nestedReference, CombineChance(parentChance, row.Chance), row.LootMode, row.GroupId, row.QuestRequired, depth, nextPath });

            if (s_config.ResolveReferenceLootRecursive)
                ResolveReference(nestedReference, depth + 1, CombineChance(parentChance, row.Chance), nextPath, visited, headers, out, hideZeroChance);

            continue;
        }

        if (!row.Item)
            continue;

        if (hideZeroChance && s_config.HideZeroChance && row.Chance == 0.0f && parentChance == 0.0f && row.GroupId == 0)
            continue;

        if (!sObjectMgr->GetItemTemplate(row.Item))
            continue;

        ResolvedLootItem item;
        item.ItemId = row.Item;
        item.Chance = CombineChance(parentChance, row.Chance);
        item.MinCount = row.MinCount;
        item.MaxCount = row.MaxCount;
        item.GroupId = row.GroupId;
        item.LootMode = row.LootMode;
        item.QuestRequired = row.QuestRequired;
        item.FromReference = true;
        item.SourceId = row.Entry;
        item.ReferenceId = referenceId;
        item.Depth = depth;
        item.ReferencePath = nextPath;
        out.push_back(item);
    }

    visited.erase(referenceId);
}

void ResolveCreatureLoot(uint32 lootId, std::vector<ReferenceHeader>& headers, std::vector<ResolvedLootItem>& out)
{
    for (LootRow const& row : GetCreatureLootRows(lootId))
    {
        if (row.Reference)
        {
            uint32 referenceId = uint32(std::abs(row.Reference));
            headers.push_back({ referenceId, row.Chance, row.LootMode, row.GroupId, row.QuestRequired, 0, std::to_string(referenceId) });

            std::unordered_set<uint32> visited;
            ResolveReference(referenceId, 1, row.Chance, "", visited, headers, out);
            continue;
        }

        if (!row.Item)
            continue;

        if (s_config.HideZeroChance && row.Chance == 0.0f && row.GroupId == 0)
            continue;

        if (!sObjectMgr->GetItemTemplate(row.Item))
            continue;

        ResolvedLootItem item;
        item.ItemId = row.Item;
        item.Chance = row.Chance;
        item.MinCount = row.MinCount;
        item.MaxCount = row.MaxCount;
        item.GroupId = row.GroupId;
        item.LootMode = row.LootMode;
        item.QuestRequired = row.QuestRequired;
        item.SourceId = lootId;
        out.push_back(item);
    }
}

std::string EncodeItemTemplate(ItemTemplate const* itemTemplate)
{
    if (!itemTemplate)
        return "0|Unknown|0|0|0|0|0|0|0|0|0|0";

    return Acore::StringFormat("{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}",
        itemTemplate->ItemId,
        SanitizeForAddon(itemTemplate->Name1, 48),
        itemTemplate->Quality,
        itemTemplate->ItemLevel,
        itemTemplate->RequiredLevel,
        itemTemplate->Class,
        itemTemplate->SubClass,
        itemTemplate->InventoryType,
        itemTemplate->Bonding,
        itemTemplate->AllowableClass,
        itemTemplate->AllowableRace,
        itemTemplate->ItemSet);
}

std::string EncodeLootItem(ResolvedLootItem const& item)
{
    ItemTemplate const* itemTemplate = sObjectMgr->GetItemTemplate(item.ItemId);
    return Acore::StringFormat("{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}",
        item.FromReference ? "REF" : "DIRECT",
        item.SourceId,
        item.ReferenceId,
        item.Depth,
        SanitizeForAddon(item.ReferencePath, 32),
        FormatChance(item.Chance),
        uint32(item.MinCount),
        uint32(item.MaxCount),
        uint32(item.GroupId),
        item.LootMode,
        item.QuestRequired ? 1 : 0) + "|" + EncodeItemTemplate(itemTemplate);
}

std::string EncodeReferenceHeader(ReferenceHeader const& header)
{
    return Acore::StringFormat("REFHDR|{}|{}|{}|{}|{}|{}|{}",
        header.ReferenceId,
        FormatChance(header.Chance),
        header.LootMode,
        uint32(header.GroupId),
        header.QuestRequired ? 1 : 0,
        header.Depth,
        SanitizeForAddon(header.Path, 32));
}

void SendCreatureResultRow(Player* player, uint32 requestId, CreatureResult const& creature)
{
    SendAddonMessage(player, Acore::StringFormat("SROW|{}|MOB|{}|{}|{}|{}|{}|{}|{}",
        requestId,
        creature.Entry,
        creature.LootId,
        creature.MinLevel,
        creature.MaxLevel,
        creature.Rank,
        creature.DungeonBoss ? 1 : 0,
        SanitizeForAddon(creature.Name)));
}

std::vector<CreatureResult> QueryCreaturesByName(std::string text, uint32 maxResults)
{
    std::vector<CreatureResult> results;
    std::unordered_set<uint32> seenEntries;
    text = Trim(text);
    if (text.empty())
        return results;

    if (text.size() > DYNAMIC_LOOT_MAX_SEARCH_TEXT)
        text.resize(DYNAMIC_LOOT_MAX_SEARCH_TEXT);

    auto appendMatches = [&](std::string searchText)
    {
        searchText = Trim(searchText);
        if (searchText.empty())
            return;

        if (searchText.size() > DYNAMIC_LOOT_MAX_SEARCH_TEXT)
            searchText.resize(DYNAMIC_LOOT_MAX_SEARCH_TEXT);

        WorldDatabase.EscapeString(searchText);

        QueryResult result = WorldDatabase.Query(
            "SELECT `entry`, `name`, `lootid` FROM `creature_template` "
            "WHERE `name` LIKE '%%{}%%' "
            "ORDER BY `rank` DESC, `entry` ASC LIMIT {}",
            searchText, maxResults * 4);

        if (!result)
            return;

        do
        {
            Field* fields = result->Fetch();
            CreatureResult creature;
            creature.Entry = fields[0].Get<uint32>();
            creature.Name = fields[1].Get<std::string>();
            creature.LootId = fields[2].Get<uint32>();
            CreatureTemplate const* creatureTemplate = sObjectMgr->GetCreatureTemplate(creature.Entry);
            FillCreatureResult(creature, creatureTemplate);

            if (!seenEntries.insert(creature.Entry).second)
                continue;

            if (IsExcludedCreatureEntry(creature.Entry))
                continue;

            uint32 lootId = GetCreatureLootId(creatureTemplate);
            if (!lootId || GetCreatureLootRows(lootId).empty())
                continue;

            creature.LootId = lootId;
            results.push_back(creature);
            if (results.size() >= maxResults)
                break;
        } while (result->NextRow());
    };

    appendMatches(text);

    if (results.empty())
    {
        std::stringstream stream(text);
        std::string token;
        while (stream >> token)
        {
            token.erase(std::remove_if(token.begin(), token.end(), [](unsigned char c)
            {
                return !std::isalnum(c);
            }), token.end());

            if (token.size() < 4)
                continue;

            appendMatches(token);
            if (results.size() >= maxResults)
                break;
        }
    }

    return results;
}

std::vector<ItemResult> QueryItemsByName(std::string text, uint32 maxResults)
{
    std::vector<ItemResult> results;
    text = Trim(text);
    if (text.empty())
        return results;

    if (text.size() > DYNAMIC_LOOT_MAX_SEARCH_TEXT)
        text.resize(DYNAMIC_LOOT_MAX_SEARCH_TEXT);

    WorldDatabase.EscapeString(text);
    QueryResult result = WorldDatabase.Query(
        "SELECT `entry`, `name`, `Quality`, `ItemLevel`, `RequiredLevel`, `class`, `subclass`, `InventoryType` "
        "FROM `item_template` WHERE `name` LIKE '%%{}%%' "
        "ORDER BY `Quality` DESC, `ItemLevel` DESC, `entry` ASC LIMIT {}",
        text, maxResults);

    if (!result)
        return results;

    do
    {
        Field* fields = result->Fetch();
        ItemResult item;
        item.Entry = fields[0].Get<uint32>();
        item.Name = fields[1].Get<std::string>();
        item.Quality = fields[2].Get<uint32>();
        item.ItemLevel = fields[3].Get<uint32>();
        item.RequiredLevel = fields[4].Get<uint32>();
        item.Class = fields[5].Get<uint32>();
        item.SubClass = fields[6].Get<uint32>();
        item.InventoryType = fields[7].Get<uint32>();
        results.push_back(item);
    } while (result->NextRow());

    return results;
}

std::vector<MapResult> QueryMaps(std::string text, uint32 maxResults)
{
    std::vector<MapResult> results;
    text = Trim(text);
    if (text.empty())
        return results;

    uint32 mapId = 0;
    if (ParseUInt(text, mapId))
    {
        if (MapEntry const* mapEntry = sMapStore.LookupEntry(mapId))
            results.push_back({ mapId, GetMapName(mapEntry), mapEntry->Expansion(), mapEntry->map_type, GetMapCategory(mapEntry) });

        return results;
    }

    if (text.size() > DYNAMIC_LOOT_MAX_SEARCH_TEXT)
        text.resize(DYNAMIC_LOOT_MAX_SEARCH_TEXT);

    std::string needle = ToLower(text);
    std::string looseNeedle = NormalizeLoose(text);

    for (uint32 i = 0; i < sMapStore.GetNumRows(); ++i)
    {
        MapEntry const* mapEntry = sMapStore.LookupEntry(i);
        if (!mapEntry)
            continue;

        std::string mapName = GetMapName(mapEntry);
        std::string lowerMapName = ToLower(mapName);
        std::string looseMapName = NormalizeLoose(mapName);

        if (lowerMapName.find(needle) == std::string::npos &&
            (looseNeedle.empty() || looseMapName.find(looseNeedle) == std::string::npos))
            continue;

        results.push_back({ mapEntry->MapID, mapName, mapEntry->Expansion(), mapEntry->map_type, GetMapCategory(mapEntry) });
        if (results.size() >= maxResults)
            break;
    }

    return results;
}

std::vector<CreatureResult> QueryBossesByMap(uint32 mapId, std::string const& mapName, uint32 maxResults)
{
    std::vector<CreatureResult> results;
    std::unordered_set<uint32> seenEntries;
    uint32 queryLimit = std::max<uint32>(1000, maxResults * 50);
    QueryResult result = WorldDatabase.Query(
        "SELECT DISTINCT `ct`.`entry`, `ct`.`name`, `ct`.`lootid`, "
        "MAX(CASE WHEN `ie`.`creditEntry` IS NULL THEN 0 ELSE 1 END) AS `encounterBoss`, `ct`.`rank` "
        "FROM `creature` `c` "
        "INNER JOIN `creature_template` `ct` ON `ct`.`entry` = `c`.`id` "
        "LEFT JOIN `instance_encounters` `ie` ON `ie`.`creditType` = 0 AND `ie`.`creditEntry` IN "
        "(`ct`.`entry`, `ct`.`difficulty_entry_1`, `ct`.`difficulty_entry_2`, `ct`.`difficulty_entry_3`) "
        "WHERE `c`.`map` = {} "
        "GROUP BY `ct`.`entry`, `ct`.`name`, `ct`.`lootid`, `ct`.`rank` "
        "ORDER BY `encounterBoss` DESC, `ct`.`rank` DESC, `ct`.`entry` ASC LIMIT {}",
        mapId, queryLimit);

    if (!result)
        return results;

    do
    {
        Field* fields = result->Fetch();
        uint32 entry = fields[0].Get<uint32>();
        bool encounterBoss = fields[3].Get<uint32>() != 0;

        CreatureTemplate const* creatureTemplate = sObjectMgr->GetCreatureTemplate(entry);
        bool mapCandidate = IsMapLookupCandidate(creatureTemplate, encounterBoss);
        if (!mapCandidate)
            continue;

        if (AddMapCreatureResult(entry, true, mapName, seenEntries, results, maxResults))
            break;

        for (uint32 difficultyEntry : creatureTemplate->DifficultyEntry)
            if (AddMapCreatureResult(difficultyEntry, true, mapName, seenEntries, results, maxResults))
                break;

        if (results.size() >= maxResults)
            break;
    } while (result->NextRow());

    return results;
}

std::vector<MapResult> QueryBrowsableMaps(uint32 maxResults)
{
    std::vector<MapResult> maps;
    QueryResult result = WorldDatabase.Query(
        "SELECT DISTINCT `c`.`map`, "
        "MAX(CASE WHEN `ie`.`creditEntry` IS NULL THEN 0 ELSE 1 END) AS `hasEncounterBoss` "
        "FROM `creature` `c` "
        "INNER JOIN `creature_template` `ct` ON `ct`.`entry` = `c`.`id` "
        "LEFT JOIN `instance_encounters` `ie` ON `ie`.`creditType` = 0 AND `ie`.`creditEntry` IN "
        "(`ct`.`entry`, `ct`.`difficulty_entry_1`, `ct`.`difficulty_entry_2`, `ct`.`difficulty_entry_3`) "
        "WHERE `ie`.`creditEntry` IS NOT NULL OR `ct`.`rank` IN ({}, {}, {}) "
        "GROUP BY `c`.`map` "
        "ORDER BY `hasEncounterBoss` DESC, `c`.`map` ASC",
        uint32(CREATURE_ELITE_RAREELITE),
        uint32(CREATURE_ELITE_WORLDBOSS),
        uint32(CREATURE_ELITE_RARE));

    if (!result)
        return maps;

    do
    {
        uint32 mapId = (*result)[0].Get<uint32>();
        MapEntry const* mapEntry = sMapStore.LookupEntry(mapId);
        if (!mapEntry || !mapEntry->IsDungeon())
            continue;

        if (QueryBossesByMap(mapId, "", 1).empty())
            continue;

        maps.push_back({ mapId, GetMapName(mapEntry), mapEntry->Expansion(), mapEntry->map_type, GetMapCategory(mapEntry) });
        if (maps.size() >= maxResults)
            break;
    } while (result->NextRow());

    std::sort(maps.begin(), maps.end(), [](MapResult const& left, MapResult const& right)
    {
        if (left.Expansion != right.Expansion)
            return left.Expansion < right.Expansion;

        MapEntry const* leftMap = sMapStore.LookupEntry(left.Id);
        MapEntry const* rightMap = sMapStore.LookupEntry(right.Id);
        uint32 leftKindOrder = GetMapKindOrder(leftMap);
        uint32 rightKindOrder = GetMapKindOrder(rightMap);
        if (leftKindOrder != rightKindOrder)
            return leftKindOrder < rightKindOrder;

        return left.Name < right.Name;
    });

    return maps;
}

uint32 GetMapBrowseLimit()
{
    return std::max<uint32>(s_config.MaxResults, 250);
}

void ClearDynamicLootCaches()
{
    s_creatureLootCache.clear();
    s_referenceLootCache.clear();
    s_browsableMapCache.clear();
    s_browsableMapCacheLimit = 0;
    s_browsableMapCacheReady = false;
}

void RebuildBrowsableMapCache()
{
    s_browsableMapCacheLimit = GetMapBrowseLimit();
    s_browsableMapCache = QueryBrowsableMaps(s_browsableMapCacheLimit);
    s_browsableMapCacheReady = true;

    LOG_INFO("module", "DynamicLootBrowser cached {} browse maps (limit {}).",
        s_browsableMapCache.size(),
        s_browsableMapCacheLimit);
}

std::vector<MapResult> const& GetBrowsableMapCache()
{
    if (!s_browsableMapCacheReady || s_browsableMapCacheLimit != GetMapBrowseLimit())
        RebuildBrowsableMapCache();

    return s_browsableMapCache;
}

std::unordered_set<uint32> FindReferencesContainingItem(uint32 itemId)
{
    std::unordered_set<uint32> references;
    QueryResult result = WorldDatabase.Query("SELECT DISTINCT `Entry` FROM `reference_loot_template` WHERE `Item` = {}", itemId);
    if (result)
    {
        do
        {
            references.insert((*result)[0].Get<uint32>());
        } while (result->NextRow());
    }

    for (uint32 depth = 0; depth < s_config.MaxReferenceDepth; ++depth)
    {
        if (references.empty())
            break;

        std::ostringstream inList;
        bool first = true;
        for (uint32 referenceId : references)
        {
            if (!first)
                inList << ',';
            inList << referenceId;
            first = false;
        }

        QueryResult parentResult = WorldDatabase.Query(
            "SELECT DISTINCT `Entry` FROM `reference_loot_template` WHERE ABS(`Reference`) IN ({})",
            inList.str());

        bool added = false;
        if (parentResult)
        {
            do
            {
                uint32 parent = (*parentResult)[0].Get<uint32>();
                if (references.insert(parent).second)
                    added = true;
            } while (parentResult->NextRow());
        }

        if (!added)
            break;
    }

    return references;
}

std::vector<ResolvedLootItem> FilterLootForItem(std::vector<ResolvedLootItem> const& items, uint32 itemId)
{
    std::vector<ResolvedLootItem> matches;
    for (ResolvedLootItem const& item : items)
        if (item.ItemId == itemId)
            matches.push_back(item);

    return matches;
}

void SendConfig(Player* player, uint32 requestId)
{
    SendAddonMessage(player, Acore::StringFormat("CFG|{}|{}|{}|{}|{}|{}|{}|{}|{}",
        requestId,
        s_config.Revision,
        s_config.MaxResults,
        s_config.MaxItemsPerCreature,
        s_config.HideQuestRequiredByDefault ? 1 : 0,
        s_config.HidePoorQualityByDefault ? 1 : 0,
        s_config.IncludeReferenceLoot ? 1 : 0,
        s_config.ResolveReferenceLootRecursive ? 1 : 0,
        s_config.MaxReferenceDepth));
}

void SendAddItem(Player* player, uint32 requestId, uint32 itemId, uint32 count)
{
    if (!player || !player->GetSession())
        return;

    ItemTemplate const* itemTemplate = sObjectMgr->GetItemTemplate(itemId);
    if (!itemTemplate)
    {
        SendError(player, requestId, "Item entry not found.");
        return;
    }

    count = std::max<uint32>(1, std::min<uint32>(count ? count : 1, 1000));

    ChatHandler handler(player->GetSession());
    if (!handler.ParseCommands(Acore::StringFormat(".additem {} {}", itemId, count)))
    {
        SendError(player, requestId, "The server rejected the add item command.");
        return;
    }

    SendAddonMessage(player, Acore::StringFormat("ADDOK|{}|{}|{}|{}",
        requestId,
        itemId,
        count,
        SanitizeForAddon(itemTemplate->Name1, 80)));
}

void SendCreatureLoot(Player* player, uint32 requestId, uint32 creatureEntry, uint32 page)
{
    if (IsExcludedCreatureEntry(creatureEntry))
    {
        SendError(player, requestId, "That creature is excluded from dynamic loot lookups.");
        return;
    }

    CreatureTemplate const* creatureTemplate = sObjectMgr->GetCreatureTemplate(creatureEntry);
    if (!creatureTemplate)
    {
        SendError(player, requestId, "Creature entry not found.");
        return;
    }

    uint32 lootId = GetCreatureLootId(creatureTemplate);
    if (!lootId)
    {
        SendError(player, requestId, "Creature has no creature loot id.");
        return;
    }

    std::vector<ReferenceHeader> headers;
    std::vector<ResolvedLootItem> items;
    ResolveCreatureLoot(lootId, headers, items);

    std::sort(items.begin(), items.end(), [](ResolvedLootItem const& left, ResolvedLootItem const& right)
    {
        if (left.FromReference != right.FromReference)
            return !left.FromReference;

        ItemTemplate const* leftTemplate = sObjectMgr->GetItemTemplate(left.ItemId);
        ItemTemplate const* rightTemplate = sObjectMgr->GetItemTemplate(right.ItemId);
        uint32 leftQuality = leftTemplate ? leftTemplate->Quality : 0;
        uint32 rightQuality = rightTemplate ? rightTemplate->Quality : 0;
        if (leftQuality != rightQuality)
            return leftQuality > rightQuality;
        if (std::fabs(left.Chance - right.Chance) > 0.0001f)
            return left.Chance > right.Chance;
        return left.ItemId < right.ItemId;
    });

    if (items.size() > s_config.MaxItemsPerCreature)
        items.resize(s_config.MaxItemsPerCreature);

    uint32 pageSize = 40;
    uint32 totalPages = std::max<uint32>(1, uint32((items.size() + pageSize - 1) / pageSize));
    page = std::max<uint32>(1, std::min<uint32>(page ? page : 1, totalPages));
    size_t begin = size_t(page - 1) * pageSize;
    size_t end = std::min<size_t>(items.size(), begin + pageSize);

    SendAddonMessage(player, Acore::StringFormat("BEGIN|{}|MOB|{}|{}|{}|{}|{}|{}|{}",
        requestId,
        page,
        totalPages,
        items.size(),
        creatureEntry,
        lootId,
        s_config.Revision,
        SanitizeForAddon(creatureTemplate->Name)));

    for (ReferenceHeader const& header : headers)
        SendAddonMessage(player, Acore::StringFormat("REF|{}|{}", requestId, EncodeReferenceHeader(header)));

    for (size_t i = begin; i < end; ++i)
        SendChunked(player, requestId, "ROW", EncodeLootItem(items[i]));

    SendAddonMessage(player, Acore::StringFormat("END|{}", requestId));
}

void SendReferenceLoot(Player* player, uint32 requestId, uint32 referenceId, uint32 page)
{
    if (!s_config.IncludeReferenceLoot)
    {
        SendError(player, requestId, "Reference loot lookups are disabled.");
        return;
    }

    if (!referenceId)
    {
        SendError(player, requestId, "Reference loot id is required.");
        return;
    }

    if (GetReferenceLootRows(referenceId).empty())
    {
        SendError(player, requestId, "Reference loot table not found or empty.");
        return;
    }

    std::vector<ReferenceHeader> headers;
    std::vector<ResolvedLootItem> items;
    std::unordered_set<uint32> visited;
    ResolveReference(referenceId, 0, 0.0f, "", visited, headers, items, false);

    std::sort(items.begin(), items.end(), [](ResolvedLootItem const& left, ResolvedLootItem const& right)
    {
        ItemTemplate const* leftTemplate = sObjectMgr->GetItemTemplate(left.ItemId);
        ItemTemplate const* rightTemplate = sObjectMgr->GetItemTemplate(right.ItemId);
        uint32 leftQuality = leftTemplate ? leftTemplate->Quality : 0;
        uint32 rightQuality = rightTemplate ? rightTemplate->Quality : 0;
        if (leftQuality != rightQuality)
            return leftQuality > rightQuality;
        if (std::fabs(left.Chance - right.Chance) > 0.0001f)
            return left.Chance > right.Chance;
        return left.ItemId < right.ItemId;
    });

    if (items.size() > s_config.MaxItemsPerCreature)
        items.resize(s_config.MaxItemsPerCreature);

    uint32 pageSize = 40;
    uint32 totalPages = std::max<uint32>(1, uint32((items.size() + pageSize - 1) / pageSize));
    page = std::max<uint32>(1, std::min<uint32>(page ? page : 1, totalPages));
    size_t begin = size_t(page - 1) * pageSize;
    size_t end = std::min<size_t>(items.size(), begin + pageSize);

    SendAddonMessage(player, Acore::StringFormat("BEGIN|{}|REF|{}|{}|{}|{}|0|{}|Reference {}",
        requestId,
        page,
        totalPages,
        items.size(),
        referenceId,
        s_config.Revision,
        referenceId));

    for (ReferenceHeader const& header : headers)
        SendAddonMessage(player, Acore::StringFormat("REF|{}|{}", requestId, EncodeReferenceHeader(header)));

    for (size_t i = begin; i < end; ++i)
        SendChunked(player, requestId, "ROW", EncodeLootItem(items[i]));

    SendAddonMessage(player, Acore::StringFormat("END|{}", requestId));
}

void SendMapBosses(Player* player, uint32 requestId, std::string const& mapText)
{
    std::vector<MapResult> maps = QueryMaps(mapText, s_config.MaxResults);
    if (maps.empty())
    {
        SendError(player, requestId, "Map not found.");
        return;
    }

    std::vector<CreatureResult> creatures;
    std::unordered_set<uint32> seenEntries;
    bool multipleMaps = maps.size() > 1;

    for (MapResult const& map : maps)
    {
        std::vector<CreatureResult> mapCreatures = QueryBossesByMap(map.Id, multipleMaps ? map.Name : std::string(), s_config.MaxResults);
        for (CreatureResult& creature : mapCreatures)
        {
            if (!seenEntries.insert(creature.Entry).second)
                continue;

            creatures.push_back(std::move(creature));
            if (creatures.size() >= s_config.MaxResults)
                break;
        }

        if (creatures.size() >= s_config.MaxResults)
            break;
    }

    std::string title = maps.size() == 1 ? maps.front().Name : Trim(mapText);
    SendAddonMessage(player, Acore::StringFormat("BEGIN|{}|MAP|1|1|{}|{}|0|{}|{}",
        requestId,
        creatures.size(),
        maps.size() == 1 ? maps.front().Id : 0,
        s_config.Revision,
        SanitizeForAddon(title)));

    for (CreatureResult const& creature : creatures)
        SendCreatureResultRow(player, requestId, creature);

    SendAddonMessage(player, Acore::StringFormat("END|{}", requestId));
}

void SendMapBrowse(Player* player, uint32 requestId)
{
    std::vector<MapResult> const& maps = GetBrowsableMapCache();
    uint32 rowCount = maps.size();
    std::string lastCategory;

    for (MapResult const& map : maps)
    {
        if (map.Category != lastCategory)
        {
            lastCategory = map.Category;
            ++rowCount;
        }
    }

    SendAddonMessage(player, Acore::StringFormat("BEGIN|{}|MAPS|1|1|{}|0|0|{}|Browse Maps",
        requestId,
        rowCount,
        s_config.Revision));

    lastCategory.clear();
    for (MapResult const& map : maps)
    {
        if (map.Category != lastCategory)
        {
            lastCategory = map.Category;
            SendAddonMessage(player, Acore::StringFormat("SROW|{}|MAPCAT|{}",
                requestId,
                SanitizeForAddon(lastCategory)));
        }

        SendAddonMessage(player, Acore::StringFormat("SROW|{}|MAP|{}|{}|{}|{}|{}",
            requestId,
            map.Id,
            map.Expansion,
            map.MapType,
            SanitizeForAddon(map.Category),
            SanitizeForAddon(map.Name)));
    }

    SendAddonMessage(player, Acore::StringFormat("END|{}", requestId));
}

void SendSearch(Player* player, uint32 requestId, std::string const& searchText)
{
    std::vector<CreatureResult> creatures = QueryCreaturesByName(searchText, s_config.MaxResults);
    std::vector<ItemResult> items = QueryItemsByName(searchText, s_config.MaxResults);

    SendAddonMessage(player, Acore::StringFormat("BEGIN|{}|SEARCH|1|1|{}|0|0|{}|{}",
        requestId,
        creatures.size() + items.size(),
        s_config.Revision,
        SanitizeForAddon(searchText)));

    for (CreatureResult const& creature : creatures)
        SendCreatureResultRow(player, requestId, creature);

    for (ItemResult const& item : items)
    {
        SendAddonMessage(player, Acore::StringFormat("SROW|{}|ITEM|{}|{}|{}|{}|{}|{}|{}|{}",
            requestId,
            item.Entry,
            item.Quality,
            item.ItemLevel,
            item.RequiredLevel,
            item.Class,
            item.SubClass,
            item.InventoryType,
            SanitizeForAddon(item.Name)));
    }

    SendAddonMessage(player, Acore::StringFormat("END|{}", requestId));
}

void SendCreatureSearch(Player* player, uint32 requestId, std::string const& searchText)
{
    std::vector<CreatureResult> creatures = QueryCreaturesByName(searchText, s_config.MaxResults);

    SendAddonMessage(player, Acore::StringFormat("BEGIN|{}|MOBSEARCH|1|1|{}|0|0|{}|{}",
        requestId,
        creatures.size(),
        s_config.Revision,
        SanitizeForAddon(searchText)));

    for (CreatureResult const& creature : creatures)
        SendCreatureResultRow(player, requestId, creature);

    SendAddonMessage(player, Acore::StringFormat("END|{}", requestId));
}

void SendItemDrops(Player* player, uint32 requestId, uint32 itemId, uint32 page)
{
    if (!s_config.EnableReverseItemSearch)
    {
        SendError(player, requestId, "Reverse item search is disabled.");
        return;
    }

    ItemTemplate const* itemTemplate = sObjectMgr->GetItemTemplate(itemId);
    if (!itemTemplate)
    {
        SendError(player, requestId, "Item entry not found.");
        return;
    }

    std::unordered_set<uint32> references = FindReferencesContainingItem(itemId);
    std::vector<CreatureResult> creatures;

    QueryResult directResult = WorldDatabase.Query(
        "SELECT DISTINCT `ct`.`entry`, `ct`.`name`, `ct`.`lootid` "
        "FROM `creature_template` `ct` "
        "INNER JOIN `creature_loot_template` `clt` ON `clt`.`Entry` = `ct`.`lootid` OR (`ct`.`lootid` = 0 AND `clt`.`Entry` = `ct`.`entry`) "
        "WHERE `clt`.`Item` = {} "
        "ORDER BY `ct`.`rank` DESC, `ct`.`entry` ASC LIMIT {}",
        itemId, s_config.MaxResults * 4);

    if (directResult)
    {
        do
        {
            Field* fields = directResult->Fetch();
            CreatureResult creature;
            creature.Entry = fields[0].Get<uint32>();
            creature.Name = fields[1].Get<std::string>();
            creature.LootId = fields[2].Get<uint32>();
            if (!creature.LootId)
                creature.LootId = creature.Entry;
            if (!IsExcludedCreatureEntry(creature.Entry))
                creatures.push_back(creature);
        } while (directResult->NextRow());
    }

    if (!references.empty())
    {
        std::ostringstream inList;
        bool first = true;
        for (uint32 referenceId : references)
        {
            if (!first)
                inList << ',';
            inList << referenceId;
            first = false;
        }

        QueryResult refResult = WorldDatabase.Query(
            "SELECT DISTINCT `ct`.`entry`, `ct`.`name`, `ct`.`lootid` "
            "FROM `creature_template` `ct` "
            "INNER JOIN `creature_loot_template` `clt` ON `clt`.`Entry` = `ct`.`lootid` OR (`ct`.`lootid` = 0 AND `clt`.`Entry` = `ct`.`entry`) "
            "WHERE ABS(`clt`.`Reference`) IN ({}) "
            "ORDER BY `ct`.`rank` DESC, `ct`.`entry` ASC LIMIT {}",
            inList.str(), s_config.MaxResults * 4);

        if (refResult)
        {
            do
            {
                Field* fields = refResult->Fetch();
                CreatureResult creature;
                creature.Entry = fields[0].Get<uint32>();
                creature.Name = fields[1].Get<std::string>();
                creature.LootId = fields[2].Get<uint32>();
                if (!creature.LootId)
                    creature.LootId = creature.Entry;
                if (!IsExcludedCreatureEntry(creature.Entry))
                    creatures.push_back(creature);
            } while (refResult->NextRow());
        }
    }

    std::sort(creatures.begin(), creatures.end(), [](CreatureResult const& left, CreatureResult const& right)
    {
        return left.Entry < right.Entry;
    });
    creatures.erase(std::unique(creatures.begin(), creatures.end(), [](CreatureResult const& left, CreatureResult const& right)
    {
        return left.Entry == right.Entry;
    }), creatures.end());

    std::vector<std::pair<CreatureResult, ResolvedLootItem>> drops;
    for (CreatureResult const& creature : creatures)
    {
        std::vector<ReferenceHeader> headers;
        std::vector<ResolvedLootItem> items;
        ResolveCreatureLoot(creature.LootId, headers, items);
        for (ResolvedLootItem const& item : FilterLootForItem(items, itemId))
            drops.emplace_back(creature, item);

        if (drops.size() >= s_config.MaxResults)
            break;
    }

    std::sort(drops.begin(), drops.end(), [](auto const& left, auto const& right)
    {
        if (std::fabs(left.second.Chance - right.second.Chance) > 0.0001f)
            return left.second.Chance > right.second.Chance;
        return left.first.Entry < right.first.Entry;
    });

    uint32 pageSize = 40;
    uint32 totalPages = std::max<uint32>(1, uint32((drops.size() + pageSize - 1) / pageSize));
    page = std::max<uint32>(1, std::min<uint32>(page ? page : 1, totalPages));
    size_t begin = size_t(page - 1) * pageSize;
    size_t end = std::min<size_t>(drops.size(), begin + pageSize);

    SendAddonMessage(player, Acore::StringFormat("BEGIN|{}|ITEM|{}|{}|{}|{}|0|{}|{}",
        requestId,
        page,
        totalPages,
        drops.size(),
        itemId,
        s_config.Revision,
        SanitizeForAddon(itemTemplate->Name1)));

    for (size_t i = begin; i < end; ++i)
    {
        CreatureResult const& creature = drops[i].first;
        ResolvedLootItem const& loot = drops[i].second;
        SendAddonMessage(player, Acore::StringFormat("DROP|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}",
            requestId,
            creature.Entry,
            creature.LootId,
            SanitizeForAddon(creature.Name),
            loot.FromReference ? "REF" : "DIRECT",
            loot.ReferenceId,
            loot.Depth,
            FormatChance(loot.Chance),
            uint32(loot.MinCount),
            uint32(loot.MaxCount),
            uint32(loot.GroupId),
            loot.LootMode,
            loot.QuestRequired ? 1 : 0));
    }

    SendAddonMessage(player, Acore::StringFormat("END|{}", requestId));
}

void HandleAddonRequest(Player* player, std::string_view payload)
{
    std::vector<std::string_view> fields = Split(payload, '|');
    if (fields.empty())
        return;

    uint32 requestId = 0;
    if (fields.size() > 1)
        ParseUInt(fields[1], requestId);

    if (!CanUseDynamicLoot(player, requestId))
        return;

    std::string_view command = fields[0];

    if (command != "CFG" && IsThrottled(player))
    {
        SendError(player, requestId, "Please wait before making another dynamic loot request.");
        return;
    }

    if (s_config.Debug)
        LOG_INFO("module", "DynamicLoot request player={} command={} requestId={}", player->GetName(), command, requestId);

    if (command == "CFG")
    {
        SendConfig(player, requestId);
        return;
    }

    if (command == "ADD")
    {
        uint32 itemId = 0;
        uint32 count = 1;
        if (fields.size() > 2)
            ParseUInt(fields[2], itemId);
        if (fields.size() > 3)
            ParseUInt(fields[3], count);

        SendAddItem(player, requestId, itemId, count);
        return;
    }

    if (command == "MOB")
    {
        uint32 entry = 0;
        uint32 page = 1;
        if (fields.size() > 2)
            ParseUInt(fields[2], entry);
        if (fields.size() > 3)
            ParseUInt(fields[3], page);

        SendCreatureLoot(player, requestId, entry, page);
        return;
    }

    if (command == "REF")
    {
        uint32 referenceId = 0;
        uint32 page = 1;
        if (fields.size() > 2)
            ParseUInt(fields[2], referenceId);
        if (fields.size() > 3)
            ParseUInt(fields[3], page);

        SendReferenceLoot(player, requestId, referenceId, page);
        return;
    }

    if (command == "MAP")
    {
        if (fields.size() <= 2)
        {
            SendError(player, requestId, "Map name or id is missing.");
            return;
        }

        SendMapBosses(player, requestId, std::string(fields[2]));
        return;
    }

    if (command == "MAPS")
    {
        SendMapBrowse(player, requestId);
        return;
    }

    if (command == "SEARCH")
    {
        if (fields.size() <= 2)
        {
            SendError(player, requestId, "Search text is missing.");
            return;
        }

        SendSearch(player, requestId, std::string(fields[2]));
        return;
    }

    if (command == "MOBNAME")
    {
        if (fields.size() <= 2)
        {
            SendError(player, requestId, "Creature name is missing.");
            return;
        }

        SendCreatureSearch(player, requestId, std::string(fields[2]));
        return;
    }

    if (command == "ITEM")
    {
        uint32 itemId = 0;
        uint32 page = 1;
        if (fields.size() > 2)
            ParseUInt(fields[2], itemId);
        if (fields.size() > 3)
            ParseUInt(fields[3], page);

        SendItemDrops(player, requestId, itemId, page);
        return;
    }

    SendError(player, requestId, "Unknown dynamic loot request.");
}

class DynamicLootBrowserWorldScript : public WorldScript
{
public:
    DynamicLootBrowserWorldScript() : WorldScript("DynamicLootBrowserWorldScript") { }

    void OnAfterConfigLoad(bool reload) override
    {
        s_config.Enable = sConfigMgr->GetOption<bool>("DynamicLoot.Enable", true);
        s_config.RequireGM = sConfigMgr->GetOption<bool>("DynamicLoot.RequireGM", false);
        s_config.MaxResults = std::max<uint32>(1, std::min<uint32>(sConfigMgr->GetOption<uint32>("DynamicLoot.MaxResults", 100), 500));
        s_config.MaxItemsPerCreature = std::max<uint32>(1, std::min<uint32>(sConfigMgr->GetOption<uint32>("DynamicLoot.MaxItemsPerCreature", 200), 1000));
        s_config.IncludeReferenceLoot = sConfigMgr->GetOption<bool>("DynamicLoot.IncludeReferenceLoot", true);
        s_config.ResolveReferenceLootRecursive = sConfigMgr->GetOption<bool>("DynamicLoot.ResolveReferenceLootRecursive", true);
        s_config.MaxReferenceDepth = std::min<uint32>(sConfigMgr->GetOption<uint32>("DynamicLoot.MaxReferenceDepth", 10), 50);
        s_config.HideZeroChance = sConfigMgr->GetOption<bool>("DynamicLoot.HideZeroChance", true);
        s_config.HideQuestRequiredByDefault = sConfigMgr->GetOption<bool>("DynamicLoot.HideQuestRequiredByDefault", false);
        s_config.HidePoorQualityByDefault = sConfigMgr->GetOption<bool>("DynamicLoot.HidePoorQualityByDefault", true);
        s_config.EnableReverseItemSearch = sConfigMgr->GetOption<bool>("DynamicLoot.EnableReverseItemSearch", true);
        s_config.ThrottleMs = std::min<uint32>(sConfigMgr->GetOption<uint32>("DynamicLoot.ThrottleMs", 500), 10000);
        s_config.Debug = sConfigMgr->GetOption<bool>("DynamicLoot.Debug", false);
        s_config.Revision = uint32(GameTime::GetGameTime().count());

        s_config.ExcludedEntries.clear();
        for (uint32 entry : ParseUIntList(sConfigMgr->GetOption<std::string>("DynamicLoot.ExcludedCreatureEntries", "")))
            s_config.ExcludedEntries.insert(entry);

        s_config.ExcludedRanges = ParseRangeList(sConfigMgr->GetOption<std::string>("DynamicLoot.ExcludedCreatureEntryRanges", "70001-73586"));

        if (reload)
        {
            ClearDynamicLootCaches();
            s_lastRequestMs.clear();
            if (s_config.Enable)
                RebuildBrowsableMapCache();
        }

        LOG_INFO("module", "DynamicLootBrowser loaded: enable={} maxResults={} maxItemsPerCreature={} includeRefs={} recursiveRefs={} maxDepth={} revision={}",
            s_config.Enable,
            s_config.MaxResults,
            s_config.MaxItemsPerCreature,
            s_config.IncludeReferenceLoot,
            s_config.ResolveReferenceLootRecursive,
            s_config.MaxReferenceDepth,
            s_config.Revision);
    }

    void OnStartup() override
    {
        if (s_config.Enable)
            RebuildBrowsableMapCache();
    }
};

class DynamicLootBrowserPlayerScript : public PlayerScript
{
public:
    DynamicLootBrowserPlayerScript() : PlayerScript("DynamicLootBrowserPlayerScript", {
        PLAYERHOOK_CAN_PLAYER_USE_PRIVATE_CHAT
    }) { }

    bool OnPlayerCanUseChat(Player* player, uint32 type, uint32 language, std::string& msg, Player* receiver) override
    {
        if (type != CHAT_MSG_WHISPER || language != LANG_ADDON || !player || receiver != player)
            return true;

        std::string_view raw(msg);
        std::string_view prefix(DYNAMIC_LOOT_PREFIX);

        if (!StartsWith(raw, prefix) || raw.size() <= prefix.size() || raw[prefix.size()] != '\t')
            return true;

        HandleAddonRequest(player, raw.substr(prefix.size() + 1));
        return false;
    }
};
}

void AddDynamicLootBrowserScripts()
{
    new DynamicLootBrowserWorldScript();
    new DynamicLootBrowserPlayerScript();
}
