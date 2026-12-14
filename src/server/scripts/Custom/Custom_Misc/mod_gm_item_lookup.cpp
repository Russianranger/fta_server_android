// SPDX-License-Identifier: AGPL-3.0-or-later
//
// GM Item Lookup addon bridge for AzerothCore 3.3.5.
//
// Commands:
//   .ilookup ashbring
//   .ilookup ashbring --quality=4,5 --class=2 --slot=17
//   .ilookup * --quality=4 --class=2 --slot=17
//   .itemdelete 12345 confirm (GM only)
//
// Filter options:
//   --quality=0,1,2,3,4,5,6,7
//   --q=4,5
//
//   --class=2,4
//   --classes=2,4
//   --c=2,4
//
//   --subclass=2:7,2:8,4:4
//   --subclasses=2:7,2:8,4:4
//   --sc=2:7,2:8,4:4
//
//   --slot=13,17,21
//   --slots=13,17,21
//   --inv=13,17,21
//
//   --transmog
//   --set
//
//   --expansion=classic,tbc,wrath,cataclysm,mop,wod,legion,bfa,shadowlands,dragonflight,unknown
//   --expansions=classic,legion
//   --exp=classic,legion
//
//   --limit=100
//
// Client addon:
//   Receives addon messages on prefix "GMILookup" and renders item links
//   in a scrollable frame.
//
// Build:
//   Place this module in modules/mod-gm-item-lookup/
//   Re-run CMake and rebuild worldserver.
//
// Notes:
//   - Searches world.item_template.
//   - Sends one result row per addon packet to avoid normal chat line limits.
//   - The addon constructs item hyperlinks client-side, so hovering rows
//     shows the normal WoW item tooltip and comparison UI.

#include "Chat.h"
#include "ChatCommand.h"
#include "Config.h"
#include "DatabaseEnv.h"
#include "Log.h"
#include "Player.h"
#include "ScriptMgr.h"
#include "StringFormat.h"
#include "WorldPacket.h"
#include "WorldSession.h"

#include <algorithm>
#include <cctype>
#include <cstddef>
#include <cstdlib>
#include <initializer_list>
#include <limits>
#include <sstream>
#include <string>
#include <utility>
#include <vector>

using Acore::ChatCommands::ChatCommandTable;
using Acore::ChatCommands::Console;

namespace GMItemLookup
{
    static constexpr char const* AddonPrefix = "GMILookup";
    static constexpr uint32 MaxResultRows = 100;
    static constexpr std::size_t MaxEncodedItemNameBytes = 120;

    static bool CanManageItems(WorldSession const* session)
    {
        return session && session->GetSecurity() >= SEC_GAMEMASTER;
    }

    struct SubClassFilter
    {
        uint32 ItemClass = 0;
        uint32 SubClass = 0;

        bool operator<(SubClassFilter const& other) const
        {
            if (ItemClass != other.ItemClass)
                return ItemClass < other.ItemClass;

            return SubClass < other.SubClass;
        }

        bool operator==(SubClassFilter const& other) const
        {
            return ItemClass == other.ItemClass && SubClass == other.SubClass;
        }
    };

    struct LookupRequest
    {
        std::string Search;
        std::vector<uint32> Qualities;
        std::vector<uint32> Classes;
        std::vector<uint32> Slots;
        std::vector<SubClassFilter> SubClasses;
        std::vector<std::string> Expansions;
        bool TransmogOnly = false;
        bool SetOnly = false;
        uint32 Limit = MaxResultRows;
    };

    static std::string Trim(std::string text)
    {
        auto notSpace = [](unsigned char c) { return !std::isspace(c); };

        text.erase(text.begin(), std::find_if(text.begin(), text.end(), notSpace));
        text.erase(std::find_if(text.rbegin(), text.rend(), notSpace).base(), text.end());

        return text;
    }

    static bool StartsWith(std::string const& text, std::string const& prefix)
    {
        return text.size() >= prefix.size() && text.compare(0, prefix.size(), prefix) == 0;
    }

    static bool ExtractOption(std::string const& token, std::initializer_list<char const*> prefixes, std::string& value)
    {
        for (char const* prefix : prefixes)
        {
            std::string const p(prefix);
            if (StartsWith(token, p))
            {
                value = token.substr(p.size());
                return true;
            }
        }

        return false;
    }

    static bool ParseUInt32(std::string const& text, uint32& out)
    {
        if (text.empty())
            return false;

        for (unsigned char c : text)
            if (!std::isdigit(c))
                return false;

        char* end = nullptr;
        unsigned long parsed = std::strtoul(text.c_str(), &end, 10);

        if (!end || *end != '\0')
            return false;

        if (parsed > std::numeric_limits<uint32>::max())
            return false;

        out = uint32(parsed);
        return true;
    }

    static bool IsNumeric(std::string const& text)
    {
        uint32 unused = 0;
        return ParseUInt32(text, unused);
    }

    static void SortUnique(std::vector<uint32>& values)
    {
        std::sort(values.begin(), values.end());
        values.erase(std::unique(values.begin(), values.end()), values.end());
    }

    static void SortUnique(std::vector<SubClassFilter>& values)
    {
        std::sort(values.begin(), values.end());
        values.erase(std::unique(values.begin(), values.end()), values.end());
    }

    static void SortUnique(std::vector<std::string>& values)
    {
        std::sort(values.begin(), values.end());
        values.erase(std::unique(values.begin(), values.end()), values.end());
    }

    static std::vector<std::string> SplitComma(std::string const& text)
    {
        std::vector<std::string> tokens;
        std::stringstream ss(text);
        std::string token;

        while (std::getline(ss, token, ','))
        {
            token = Trim(token);
            if (!token.empty())
                tokens.push_back(token);
        }

        return tokens;
    }

    static void ParseUIntList(std::string const& text, std::vector<uint32>& out)
    {
        for (std::string const& token : SplitComma(text))
        {
            uint32 value = 0;
            if (ParseUInt32(token, value))
                out.push_back(value);
        }
    }

    static void ParseSubClassList(std::string const& text, std::vector<SubClassFilter>& out)
    {
        for (std::string const& token : SplitComma(text))
        {
            std::size_t colon = token.find(':');
            if (colon == std::string::npos)
                continue;

            std::string classText = token.substr(0, colon);
            std::string subClassText = token.substr(colon + 1);

            uint32 itemClass = 0;
            uint32 subClass = 0;

            if (!ParseUInt32(classText, itemClass))
                continue;

            if (!ParseUInt32(subClassText, subClass))
                continue;

            out.push_back({ itemClass, subClass });
        }
    }

    static char const* GetExpansionLabel(std::string const& key)
    {
        if (key == "classic")
            return "Classic";
        if (key == "tbc")
            return "TBC";
        if (key == "wrath")
            return "Wrath";
        if (key == "cataclysm")
            return "Cataclysm";
        if (key == "mop")
            return "Mists of Pandaria";
        if (key == "wod")
            return "Warlords of Draenor";
        if (key == "legion")
            return "Legion";
        if (key == "bfa")
            return "Battle for Azeroth";
        if (key == "shadowlands")
            return "Shadowlands";
        if (key == "dragonflight")
            return "Dragonflight";
        if (key == "unknown")
            return "Unknown";

        return nullptr;
    }

    static void ParseExpansionList(std::string const& text, std::vector<std::string>& out)
    {
        for (std::string token : SplitComma(text))
        {
            std::transform(token.begin(), token.end(), token.begin(), [](unsigned char c)
            {
                return char(std::tolower(c));
            });

            if (GetExpansionLabel(token))
                out.push_back(std::move(token));
        }
    }

    static std::string JoinUIntList(std::vector<uint32> const& values)
    {
        std::string out;

        for (std::size_t i = 0; i < values.size(); ++i)
        {
            if (i)
                out.push_back(',');

            out += Acore::StringFormat("{}", values[i]);
        }

        return out;
    }

    static std::string JoinSubClassList(std::vector<SubClassFilter> const& values)
    {
        std::string out;

        for (std::size_t i = 0; i < values.size(); ++i)
        {
            if (i)
                out.push_back(',');

            out += Acore::StringFormat("{}:{}", values[i].ItemClass, values[i].SubClass);
        }

        return out;
    }

    static std::string JoinStringList(std::vector<std::string> const& values)
    {
        std::string out;

        for (std::size_t i = 0; i < values.size(); ++i)
        {
            if (i)
                out.push_back(',');

            out += values[i];
        }

        return out;
    }

    static std::string PercentEncode(std::string const& text)
    {
        std::string out;
        out.reserve(text.size());

        char hex[] = "0123456789ABCDEF";

        for (unsigned char c : text)
        {
            if (c == '%' || c == '|' || c == '\t' || c == '\n' || c == '\r')
            {
                out.push_back('%');
                out.push_back(hex[(c >> 4) & 0x0F]);
                out.push_back(hex[c & 0x0F]);
            }
            else
            {
                out.push_back(char(c));
            }
        }

        return out;
    }

    static std::string PercentEncodeItemName(std::string const& text)
    {
        std::string encoded = PercentEncode(text);
        if (encoded.size() <= MaxEncodedItemNameBytes)
            return encoded;

        std::size_t length = MaxEncodedItemNameBytes;

        // Do not split a UTF-8 sequence or a percent-encoded protocol escape.
        while (length > 0 && length < encoded.size() &&
            (static_cast<unsigned char>(encoded[length]) & 0xC0) == 0x80)
        {
            --length;
        }

        if (length > 0 && encoded[length - 1] == '%')
            --length;
        else if (length > 1 && encoded[length - 2] == '%')
            length -= 2;

        return encoded.substr(0, length);
    }

    static void SendAddon(Player* player, std::string const& payload)
    {
        if (!player || !player->GetSession())
            return;

        std::string message = Acore::StringFormat("{}\t{}", AddonPrefix, payload);

        WorldPacket packet;
        ChatHandler::BuildChatPacket(packet, CHAT_MSG_WHISPER, LANG_ADDON, player, player, message);
        player->GetSession()->SendPacket(&packet);
    }

    static uint32 GetConfiguredMaxResults()
    {
        uint32 maxResults = sConfigMgr->GetOption<uint32>("GMItemLookup.MaxResults", MaxResultRows);

        if (maxResults < 1)
            return 1;

        if (maxResults > MaxResultRows)
            return MaxResultRows;

        return maxResults;
    }

    static uint32 GetConfiguredMinSearchLength()
    {
        uint32 minSearchLength = sConfigMgr->GetOption<uint32>("GMItemLookup.MinSearchLength", 2);

        if (minSearchLength > 32)
            return 32;

        return minSearchLength;
    }

    static uint32 ClampLimit(uint32 value)
    {
        if (value < 1)
            return 1;

        if (value > MaxResultRows)
            return MaxResultRows;

        return value;
    }

    static LookupRequest ParseRequest(char const* args)
    {
        LookupRequest request;
        request.Limit = GetConfiguredMaxResults();

        std::vector<std::string> searchTokens;
        std::istringstream stream(args ? args : "");
        std::string token;

        while (stream >> token)
        {
            std::string value;

            if (ExtractOption(token, { "--quality=", "--qualities=", "--q=" }, value))
            {
                ParseUIntList(value, request.Qualities);
                continue;
            }

            if (ExtractOption(token, { "--class=", "--classes=", "--c=" }, value))
            {
                ParseUIntList(value, request.Classes);
                continue;
            }

            if (ExtractOption(token, { "--subclass=", "--subclasses=", "--sc=" }, value))
            {
                ParseSubClassList(value, request.SubClasses);
                continue;
            }

            if (ExtractOption(token, { "--slot=", "--slots=", "--inv=" }, value))
            {
                ParseUIntList(value, request.Slots);
                continue;
            }

            if (token == "--transmog" || token == "--transmog=1")
            {
                request.TransmogOnly = true;
                continue;
            }

            if (token == "--set" || token == "--set=1")
            {
                request.SetOnly = true;
                request.TransmogOnly = true;
                continue;
            }

            if (ExtractOption(token, { "--expansion=", "--expansions=", "--exp=" }, value))
            {
                ParseExpansionList(value, request.Expansions);
                continue;
            }

            if (ExtractOption(token, { "--limit=" }, value))
            {
                uint32 parsedLimit = 0;
                if (ParseUInt32(value, parsedLimit))
                    request.Limit = ClampLimit(parsedLimit);

                continue;
            }

            if (StartsWith(token, "--"))
                continue;

            searchTokens.push_back(token);
        }

        for (std::size_t i = 0; i < searchTokens.size(); ++i)
        {
            if (i)
                request.Search.push_back(' ');

            request.Search += searchTokens[i];
        }

        request.Search = Trim(request.Search);

        SortUnique(request.Qualities);
        SortUnique(request.Classes);
        SortUnique(request.Slots);
        SortUnique(request.SubClasses);
        SortUnique(request.Expansions);

        return request;
    }

    static void AppendInFilter(std::string& sql, char const* column, std::vector<uint32> const& values)
    {
        if (values.empty())
            return;

        sql += Acore::StringFormat(" AND `{}` IN ({})", column, JoinUIntList(values));
    }

    static void AppendSubClassFilter(std::string& sql, std::vector<SubClassFilter> const& values)
    {
        if (values.empty())
            return;

        sql += " AND (";

        for (std::size_t i = 0; i < values.size(); ++i)
        {
            if (i)
                sql += " OR ";

            sql += Acore::StringFormat("(`class` = {} AND `subclass` = {})", values[i].ItemClass, values[i].SubClass);
        }

        sql += ")";
    }

    static void AppendCatalogFilters(std::string& sql, LookupRequest const& request)
    {
        if (request.SetOnly)
            sql += " AND `name` LIKE 'Transmog - Set - %'";
        else if (request.TransmogOnly)
            sql += " AND `name` LIKE 'Transmog - %'";

        if (request.Expansions.empty())
            return;

        sql += " AND (";

        for (std::size_t i = 0; i < request.Expansions.size(); ++i)
        {
            if (i)
                sql += " OR ";

            char const* label = GetExpansionLabel(request.Expansions[i]);
            sql += Acore::StringFormat("`name` LIKE 'Transmog - % - {} - %'", label);
        }

        sql += ")";
    }

    static std::string BuildFilterSummary(LookupRequest const& request)
    {
        std::vector<std::string> parts;

        if (!request.Qualities.empty())
            parts.push_back(Acore::StringFormat("quality={}", JoinUIntList(request.Qualities)));

        if (!request.Classes.empty())
            parts.push_back(Acore::StringFormat("class={}", JoinUIntList(request.Classes)));

        if (!request.SubClasses.empty())
            parts.push_back(Acore::StringFormat("subclass={}", JoinSubClassList(request.SubClasses)));

        if (!request.Slots.empty())
            parts.push_back(Acore::StringFormat("slot={}", JoinUIntList(request.Slots)));

        if (request.SetOnly)
            parts.push_back("catalog=set");
        else if (request.TransmogOnly)
            parts.push_back("catalog=transmog");

        if (!request.Expansions.empty())
            parts.push_back(Acore::StringFormat("expansion={}", JoinStringList(request.Expansions)));

        if (parts.empty())
            return "no filters";

        std::string out;

        for (std::size_t i = 0; i < parts.size(); ++i)
        {
            if (i)
                out += " ";

            out += parts[i];
        }

        return out;
    }

    static std::string BuildQuerySql(LookupRequest const& request)
    {
        std::string sql =
            "SELECT `entry`, `displayid`, `name`, `Quality`, `RequiredLevel`, `ItemLevel`, `class`, `subclass`, `InventoryType` "
            "FROM `item_template` WHERE ";

        bool const searchAll = request.Search == "*";

        if (searchAll)
        {
            sql += "1 = 1";
        }
        else
        {
            std::string escapedSearch = request.Search;
            WorldDatabase.EscapeString(escapedSearch);

            if (IsNumeric(request.Search))
            {
                uint32 itemId = uint32(std::strtoul(request.Search.c_str(), nullptr, 10));
                sql += Acore::StringFormat("(`entry` = {} OR `name` LIKE '%{}%')", itemId, escapedSearch);
            }
            else
            {
                sql += Acore::StringFormat("`name` LIKE '%{}%'", escapedSearch);
            }
        }

        AppendInFilter(sql, "Quality", request.Qualities);
        AppendInFilter(sql, "class", request.Classes);
        AppendInFilter(sql, "InventoryType", request.Slots);
        AppendSubClassFilter(sql, request.SubClasses);
        AppendCatalogFilters(sql, request);

        if (!searchAll && IsNumeric(request.Search))
        {
            uint32 itemId = uint32(std::strtoul(request.Search.c_str(), nullptr, 10));
            sql += Acore::StringFormat(
                " ORDER BY CASE WHEN `entry` = {} THEN 0 ELSE 1 END, `name` ASC, `entry` ASC",
                itemId);
        }
        else
        {
            sql += " ORDER BY `name` ASC, `entry` ASC";
        }

        sql += Acore::StringFormat(" LIMIT {}", request.Limit + 1);

        return sql;
    }
}

class gm_item_lookup_commandscript : public CommandScript
{
public:
    gm_item_lookup_commandscript() : CommandScript("gm_item_lookup_commandscript") {}

    ChatCommandTable GetCommands() const override
    {
        static ChatCommandTable commandTable =
        {
            { "ilookup", HandleItemLookupCommand, SEC_PLAYER, Console::No },
            { "itemdelete", HandleItemDeleteCommand, SEC_GAMEMASTER, Console::No }
        };

        return commandTable;
    }

private:
    static bool HandleItemLookupCommand(ChatHandler* handler, char const* args)
    {
        if (!handler || !handler->GetSession())
            return false;

        Player* player = handler->GetSession()->GetPlayer();
        if (!player)
            return false;

        GMItemLookup::LookupRequest request = GMItemLookup::ParseRequest(args);

        uint32 const minSearchLength = GMItemLookup::GetConfiguredMinSearchLength();
        bool const searchAll = request.Search == "*";

        if (!searchAll && request.Search.size() < minSearchLength)
        {
            handler->PSendSysMessage("Usage: .ilookup <item name, item id, or *> [--quality=4,5] [--class=2] [--subclass=2:7] [--slot=17] [--transmog] [--set] [--expansion=classic,legion]. Minimum search length: {}.", minSearchLength);
            GMItemLookup::SendAddon(player, Acore::StringFormat("M|{}", GMItemLookup::PercentEncode("Usage: .ilookup <item name, item id, or *>")));
            return true;
        }

        std::string const filterSummary = GMItemLookup::BuildFilterSummary(request);
        std::string const sql = GMItemLookup::BuildQuerySql(request);

        QueryResult result = WorldDatabase.Query(sql.c_str());

        GMItemLookup::SendAddon(
            player,
            Acore::StringFormat(
                "S|{}|{}|{}|{}",
                GMItemLookup::PercentEncode(request.Search),
                request.Limit,
                GMItemLookup::PercentEncode(filterSummary),
                GMItemLookup::CanManageItems(handler->GetSession()) ? 1 : 0));

        if (!result)
        {
            std::string msg = Acore::StringFormat("No items found matching '{}' ({})", request.Search, filterSummary);
            handler->SendSysMessage(msg);
            GMItemLookup::SendAddon(player, Acore::StringFormat("M|{}", GMItemLookup::PercentEncode(msg)));
            GMItemLookup::SendAddon(player, "E|0|0");
            return true;
        }

        uint32 sent = 0;
        bool more = false;

        do
        {
            if (sent >= request.Limit)
            {
                more = true;
                break;
            }

            Field* fields = result->Fetch();

            uint32 const entry = fields[0].Get<uint32>();
            uint32 const displayId = fields[1].Get<uint32>();
            std::string const name = fields[2].Get<std::string>();
            uint32 const quality = fields[3].Get<uint32>();
            uint32 const requiredLevel = fields[4].Get<uint32>();
            uint32 const itemLevel = fields[5].Get<uint32>();
            uint32 const itemClass = fields[6].Get<uint32>();
            uint32 const itemSubClass = fields[7].Get<uint32>();
            uint32 const inventoryType = fields[8].Get<uint32>();

            GMItemLookup::SendAddon(
                player,
                Acore::StringFormat(
                    "R|{}|{}|{}|{}|{}|{}|{}|{}|{}",
                    entry,
                    displayId,
                    quality,
                    requiredLevel,
                    itemLevel,
                    itemClass,
                    itemSubClass,
                    inventoryType,
                    GMItemLookup::PercentEncodeItemName(name)));

            ++sent;

        } while (result->NextRow());

        GMItemLookup::SendAddon(player, Acore::StringFormat("E|{}|{}", sent, more ? 1 : 0));

        if (more)
            handler->PSendSysMessage("GMItemLookup: sent first {} results for '{}' ({}). Refine your search or filters for more.", sent, request.Search, filterSummary);
        else
            handler->PSendSysMessage("GMItemLookup: sent {} result(s) for '{}' ({}).", sent, request.Search, filterSummary);

        return true;
    }

    static bool HandleItemDeleteCommand(ChatHandler* handler, char const* args)
    {
        if (!handler || !handler->GetSession() || !GMItemLookup::CanManageItems(handler->GetSession()))
            return false;

        Player* player = handler->GetSession()->GetPlayer();
        if (!player)
            return false;

        std::istringstream stream(args ? args : "");
        std::string itemEntryText;
        std::string confirmation;
        std::string extraArgument;
        stream >> itemEntryText >> confirmation;

        uint32 itemEntry = 0;
        if (!GMItemLookup::ParseUInt32(itemEntryText, itemEntry) || !itemEntry || confirmation != "confirm" ||
            stream >> extraArgument)
        {
            handler->SendSysMessage("Usage: .itemdelete <item id> confirm");
            GMItemLookup::SendAddon(player,
                Acore::StringFormat("M|{}", GMItemLookup::PercentEncode("Usage: .itemdelete <item id> confirm")));
            return true;
        }

        auto* selectStatement = WorldDatabase.GetPreparedStatement(WORLD_SEL_ITEM_TEMPLATE_FOR_GM_DELETE);
        selectStatement->SetData(0, itemEntry);
        PreparedQueryResult itemResult = WorldDatabase.Query(selectStatement);
        if (!itemResult)
        {
            std::string const message = Acore::StringFormat("Item {} does not exist in item_template.", itemEntry);
            handler->SendSysMessage(message);
            GMItemLookup::SendAddon(player,
                Acore::StringFormat("M|{}", GMItemLookup::PercentEncode(message)));
            return true;
        }

        Field* fields = itemResult->Fetch();
        std::string const itemName = fields[0].Get<std::string>();
        uint32 const displayId = fields[1].Get<uint32>();

        WorldDatabaseTransaction transaction = WorldDatabase.BeginTransaction();

        auto* logStatement = WorldDatabase.GetPreparedStatement(WORLD_INS_GM_ITEM_TEMPLATE_DELETE_LOG);
        logStatement->SetData(0, handler->GetSession()->GetAccountId());
        logStatement->SetData(1, player->GetGUID().GetCounter());
        logStatement->SetData(2, player->GetName());
        logStatement->SetData(3, handler->GetSession()->GetRemoteAddress());
        logStatement->SetData(4, itemEntry);
        logStatement->SetData(5, itemName);
        logStatement->SetData(6, displayId);
        transaction->Append(logStatement);

        auto* deleteStatement = WorldDatabase.GetPreparedStatement(WORLD_DEL_ITEM_TEMPLATE_FOR_GM_DELETE);
        deleteStatement->SetData(0, itemEntry);
        transaction->Append(deleteStatement);

        WorldDatabase.DirectCommitTransaction(transaction);

        auto* verifyStatement = WorldDatabase.GetPreparedStatement(WORLD_SEL_ITEM_TEMPLATE_FOR_GM_DELETE);
        verifyStatement->SetData(0, itemEntry);
        if (WorldDatabase.Query(verifyStatement))
        {
            std::string const message = Acore::StringFormat(
                "Failed to delete item {}. Check the worldserver database log.", itemEntry);
            handler->SendSysMessage(message);
            GMItemLookup::SendAddon(player,
                Acore::StringFormat("M|{}", GMItemLookup::PercentEncode(message)));
            LOG_ERROR("commands.gmitemlookup",
                "GM item template deletion failed: account {} character '{}' ({}) attempted item {} '{}' (display {}).",
                handler->GetSession()->GetAccountId(), player->GetName(), player->GetGUID().ToString(), itemEntry,
                itemName, displayId);
            return true;
        }

        std::string const message = Acore::StringFormat(
            "Deleted item {} '{}' from item_template and wrote an audit record. Restart worldserver to clear the "
            "runtime item cache; related loot, vendor, quest, and character records were not removed.",
            itemEntry, itemName);
        handler->SendSysMessage(message);
        GMItemLookup::SendAddon(player,
            Acore::StringFormat("D|{}|{}", itemEntry, GMItemLookup::PercentEncode(message)));

        LOG_WARN("commands.gmitemlookup",
            "GM item template deletion: account {} character '{}' ({}) IP {} deleted item {} '{}' (display {}). "
            "Runtime cache remains until worldserver restart.",
            handler->GetSession()->GetAccountId(), player->GetName(), player->GetGUID().ToString(),
            handler->GetSession()->GetRemoteAddress(), itemEntry, itemName, displayId);
        return true;
    }
};

void AddSC_gm_item_lookup()
{
    new gm_item_lookup_commandscript();
}

void AddGMItemLookupScripts()
{
    AddSC_gm_item_lookup();
}
