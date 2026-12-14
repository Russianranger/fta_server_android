/*
 * ReforgeUI v2 command bridge
 *
 * WotLK 3.3.5a addon-driven reforging bridge.
 *
 * The NPC gossip reforger can remain installed as a backup. This file exposes
 * the same ItemReforge backend to the addon through hidden player commands and
 * structured CHAT_MSG_SYSTEM protocol lines:
 *
 *   REFORGEUI\t...
 *
 * v2 additions:
 *   - request IDs for stale-response protection
 *   - full WotLK item hyperlinks in equipment rows
 *   - server-side preview before apply
 *   - transaction BEGIN/END messages for apply/remove
 */

#include "Chat.h"
#include "ChatCommand.h"
#include "Config.h"
#include "Item.h"
#include "ObjectMgr.h"
#include "Player.h"
#include "ScriptMgr.h"
#include "WorldPacket.h"
#include "item_reforge.h"

#include <algorithm>
#include <cstdlib>
#include <sstream>
#include <string>
#include <vector>

using Acore::ChatCommands::ChatCommandTable;
using Acore::ChatCommands::Console;

namespace ReforgeUI
{
    static constexpr char const* PREFIX = "REFORGEUI";

    static bool IsUICommandEnabled()
    {
        return sConfigMgr->GetOption<bool>("Reforging.UICommand.Enable", true);
    }

    static std::string CleanText(std::string text)
    {
        for (char& ch : text)
        {
            if (ch == '\t' || ch == '\r' || ch == '\n')
                ch = ' ';
        }

        return text;
    }

    static void SendSystemMessage(Player* player, std::string const& text)
    {
        if (!player)
            return;

        WorldPacket data;
        ChatHandler::BuildChatPacket(data, CHAT_MSG_SYSTEM, LANG_UNIVERSAL, nullptr, nullptr, text);
        player->SendDirectMessage(&data);
    }

    static void SendProtocol(Player* player, std::string const& line)
    {
        SendSystemMessage(player, line);
    }

    static void SendInfo(Player* player, std::string const& text)
    {
        std::ostringstream out;
        out << PREFIX << "\tINFO\t" << CleanText(text);
        SendProtocol(player, out.str());
    }

    static void SendError(Player* player, std::string const& text)
    {
        std::ostringstream out;
        out << PREFIX << "\tERROR\t" << CleanText(text);
        SendProtocol(player, out.str());
    }

    static void SendTxBegin(Player* player, uint32 requestId, char const* action)
    {
        std::ostringstream out;
        out << PREFIX << "\tTX_BEGIN\t" << requestId << "\t" << action;
        SendProtocol(player, out.str());
    }

    static void SendTxEnd(Player* player, uint32 requestId, char const* result, std::string const& message)
    {
        std::ostringstream out;
        out << PREFIX << "\tTX_END\t" << requestId << "\t" << result << "\t" << CleanText(message);
        SendProtocol(player, out.str());
    }

    static bool ParseUInt32Token(std::istringstream& stream, uint32& value)
    {
        std::string token;
        if (!(stream >> token))
            return false;

        char* end = nullptr;
        unsigned long parsed = std::strtoul(token.c_str(), &end, 10);
        if (end == token.c_str() || *end != '\0')
            return false;

        value = static_cast<uint32>(parsed);
        return true;
    }

    static Player* GetPlayer(ChatHandler* handler)
    {
        if (!handler || !handler->GetSession())
            return nullptr;

        return handler->GetSession()->GetPlayer();
    }

    static bool CanUseBridge(Player* player)
    {
        if (!player)
            return false;

        if (!sItemReforge->GetEnabled())
        {
            SendError(player, "Reforging is disabled on this realm.");
            return false;
        }

        if (!IsUICommandEnabled())
        {
            SendError(player, "The addon-side reforging command bridge is disabled.");
            return false;
        }

        return true;
    }

    static bool IsValidEquipmentSlot(uint32 slot)
    {
        return slot >= EQUIPMENT_SLOT_START && slot < EQUIPMENT_SLOT_END;
    }

    static bool ItemHasStat(Item const* item, uint32 statType)
    {
        if (!item)
            return false;

        std::vector<_ItemStat> itemStats = sItemReforge->LoadItemStatInfo(item, false);
        return sItemReforge->FindItemStat(itemStats, statType) != nullptr;
    }

    static bool IsValidSourceStat(Item const* item, uint32 statType)
    {
        if (!item)
            return false;

        if (!sItemReforge->IsReforgeableStat(statType))
            return false;

        std::vector<_ItemStat> reforgeableStats = sItemReforge->LoadItemStatInfo(item, true);
        _ItemStat const* sourceStat = sItemReforge->FindItemStat(reforgeableStats, statType);
        if (!sourceStat)
            return false;

        return sItemReforge->CalculateReforgePct(sourceStat->ItemStatValue) >= 1;
    }

    static bool IsValidTargetStat(Item const* item, uint32 statType)
    {
        if (!item)
            return false;

        if (!sItemReforge->IsReforgeableStat(statType))
            return false;

        return !ItemHasStat(item, statType);
    }

    static std::string GetQualityColorHex(uint32 quality)
    {
        switch (quality)
        {
            case 0: return "ff9d9d9d";
            case 1: return "ffffffff";
            case 2: return "ff1eff00";
            case 3: return "ff0070dd";
            case 4: return "ffa335ee";
            case 5: return "ffff8000";
            case 6: return "ffe6cc80";
            case 7: return "ffe6cc80";
            default: return "ffffffff";
        }
    }

    static uint32 GetEnchantmentBySlotIndex(Item const* item, uint8 enchantSlot)
    {
        if (!item || enchantSlot >= MAX_ENCHANTMENT_SLOT)
            return 0;

        return item->GetEnchantmentId(EnchantmentSlot(enchantSlot));
    }

    static std::string BuildFullItemLink(Player const* player, Item const* item)
    {
        if (!player || !item)
            return "";

        ItemTemplate const* proto = item->GetTemplate();
        if (!proto)
            return "";

        uint32 itemEntry = proto->ItemId;
        uint32 permEnchant = GetEnchantmentBySlotIndex(item, uint8(PERM_ENCHANTMENT_SLOT));

        // WotLK item hyperlink order:
        // item:itemID:enchant:gem1:gem2:gem3:gem4:suffixID:uniqueID:level
        //
        // Socket enchants are stored as item enchantment slots on the server.
        // Slot indices 2/3/4 are the normal sockets in 3.3.5a. Index 6 is the
        // prismatic/extra socket position on AzerothCore-style cores when present.
        uint32 gem1 = GetEnchantmentBySlotIndex(item, 2);
        uint32 gem2 = GetEnchantmentBySlotIndex(item, 3);
        uint32 gem3 = GetEnchantmentBySlotIndex(item, 4);
        uint32 gem4 = GetEnchantmentBySlotIndex(item, 6);

        int32 randomPropertyId = item->GetItemRandomPropertyId();
        uint32 propertySeed = item->GetItemSuffixFactor();
        uint32 linkLevel = player->GetLevel();

        std::string name = ItemReforge::ItemNameWithLocale(player, proto, randomPropertyId);

        std::ostringstream out;
        out << "|c" << GetQualityColorHex(proto->Quality)
            << "|Hitem:"
            << itemEntry << ":"
            << permEnchant << ":"
            << gem1 << ":"
            << gem2 << ":"
            << gem3 << ":"
            << gem4 << ":"
            << randomPropertyId << ":"
            << propertySeed << ":"
            << linkLevel
            << "|h[" << CleanText(name) << "]|h|r";

        return out.str();
    }

    static void SendAvailableStats(Player* player, uint32 requestId)
    {
        std::vector<uint32> const& reforgeableStats = sItemReforge->GetReforgeableStats();
        for (uint32 statType : reforgeableStats)
        {
            std::ostringstream out;
            out << PREFIX << "\tSTAT\t"
                << requestId << "\t"
                << statType << "\t"
                << CleanText(sItemReforge->StatTypeToString(statType));
            SendProtocol(player, out.str());
        }
    }

    static void SendCurrentReforge(Player* player, uint32 requestId, uint8 slot, Item const* item)
    {
        ItemReforge::ReforgingData const* data = sItemReforge->GetReforgingData(item);
        if (!data)
            return;

        std::ostringstream out;
        out << PREFIX << "\tCURRENT\t"
            << requestId << "\t"
            << uint32(slot) << "\t"
            << data->stat_decrease << "\t"
            << CleanText(sItemReforge->StatTypeToString(data->stat_decrease)) << "\t"
            << data->stat_increase << "\t"
            << CleanText(sItemReforge->StatTypeToString(data->stat_increase)) << "\t"
            << data->stat_value;
        SendProtocol(player, out.str());
    }

    static void SendItemStats(Player* player, uint32 requestId, uint8 slot, Item const* item)
    {
        if (!item)
            return;

        bool alreadyReforged = sItemReforge->IsAlreadyReforged(item);

        std::vector<_ItemStat> itemStats = sItemReforge->LoadItemStatInfo(item, false);
        for (_ItemStat const& stat : itemStats)
        {
            uint32 reforgeValue = sItemReforge->CalculateReforgePct(stat.ItemStatValue);
            bool canDecrease = !alreadyReforged
                && sItemReforge->IsReforgeableStat(stat.ItemStatType)
                && reforgeValue >= 1;

            std::ostringstream out;
            out << PREFIX << "\tITEMSTAT\t"
                << requestId << "\t"
                << uint32(slot) << "\t"
                << stat.ItemStatType << "\t"
                << CleanText(sItemReforge->StatTypeToString(stat.ItemStatType)) << "\t"
                << stat.ItemStatValue << "\t"
                << reforgeValue << "\t"
                << (canDecrease ? 1 : 0);
            SendProtocol(player, out.str());
        }
    }

    static void SendEquippedItem(Player* player, uint32 requestId, uint8 slot)
    {
        Item* item = sItemReforge->GetItemInSlot(player, slot);

        if (!item)
        {
            std::ostringstream empty;
            empty << PREFIX << "\tITEM\t"
                  << requestId << "\t"
                  << uint32(slot) << "\t"
                  << "0\t0\t0\t0\t"
                  << CleanText(sItemReforge->GetSlotName(slot)) << "\t"
                  << "\t"
                  << "\t"
                  << "empty\t0\t0\t0";
            SendProtocol(player, empty.str());
            return;
        }

        ItemTemplate const* proto = item->GetTemplate();
        bool alreadyReforged = sItemReforge->IsAlreadyReforged(item);
        bool canReforge = !alreadyReforged && sItemReforge->IsReforgeable(player, item);
        bool canRemove = sItemReforge->CanRemoveReforge(item);

        std::string status = "notreforgeable";
        if (alreadyReforged)
            status = "reforged";
        else if (canReforge)
            status = "reforgeable";

        std::string name = proto ? ItemReforge::ItemNameWithLocale(player, proto, item->GetItemRandomPropertyId()) : "Unknown Item";
        std::string link = BuildFullItemLink(player, item);

        std::ostringstream out;
        out << PREFIX << "\tITEM\t"
            << requestId << "\t"
            << uint32(slot) << "\t"
            << item->GetGUID().GetCounter() << "\t"
            << (proto ? proto->ItemId : 0) << "\t"
            << (proto ? uint32(proto->Quality) : 0) << "\t"
            << (proto ? uint32(proto->ItemLevel) : 0) << "\t"
            << CleanText(sItemReforge->GetSlotName(slot)) << "\t"
            << link << "\t"
            << CleanText(name) << "\t"
            << status << "\t"
            << (canReforge ? 1 : 0) << "\t"
            << (alreadyReforged ? 1 : 0) << "\t"
            << (canRemove ? 1 : 0);
        SendProtocol(player, out.str());

        SendItemStats(player, requestId, slot, item);
        SendCurrentReforge(player, requestId, slot, item);
    }

    static bool SendList(Player* player, uint32 requestId)
    {
        if (!CanUseBridge(player))
            return false;

        {
            std::ostringstream out;
            out << PREFIX << "\tBEGIN\t" << requestId << "\tlist";
            SendProtocol(player, out.str());
        }

        {
            std::ostringstream out;
            out << PREFIX << "\tCLEAR\t" << requestId;
            SendProtocol(player, out.str());
        }

        {
            std::ostringstream out;
            out << PREFIX << "\tCONFIG\t"
                << requestId << "\t"
                << (sItemReforge->GetEnabled() ? 1 : 0) << "\t"
                << sItemReforge->GetPercentage();
            SendProtocol(player, out.str());
        }

        SendAvailableStats(player, requestId);

        for (uint8 slot = EQUIPMENT_SLOT_START; slot < EQUIPMENT_SLOT_END; ++slot)
            SendEquippedItem(player, requestId, slot);

        {
            std::ostringstream out;
            out << PREFIX << "\tEND\t" << requestId << "\tok\tReady.";
            SendProtocol(player, out.str());
        }

        return true;
    }

    static bool ValidatePreviewOrApply(Player* player, uint32 slot, uint32 decreaseStat, uint32 increaseStat, Item*& item, std::string& error)
    {
        item = nullptr;

        if (!IsValidEquipmentSlot(slot))
        {
            error = "Invalid equipment slot.";
            return false;
        }

        item = sItemReforge->GetItemInSlot(player, static_cast<uint8>(slot));
        if (!item)
        {
            error = "There is no equipped item in that slot.";
            return false;
        }

        if (sItemReforge->IsAlreadyReforged(item))
        {
            error = "That item is already reforged. Remove the existing reforge first.";
            return false;
        }

        if (!sItemReforge->IsReforgeable(player, item))
        {
            error = "That item is not reforgeable.";
            return false;
        }

        if (!IsValidSourceStat(item, decreaseStat))
        {
            error = "That source stat cannot be reforged from this item.";
            return false;
        }

        if (!IsValidTargetStat(item, increaseStat))
        {
            error = "That target stat is not valid for this item.";
            return false;
        }

        return true;
    }

    static void SendPreviewError(Player* player, uint32 requestId, std::string const& message)
    {
        std::ostringstream begin;
        begin << PREFIX << "\tPREVIEW_BEGIN\t" << requestId;
        SendProtocol(player, begin.str());

        std::ostringstream end;
        end << PREFIX << "\tPREVIEW_END\t" << requestId << "\terror\t" << CleanText(message);
        SendProtocol(player, end.str());
    }

    static bool SendPreview(Player* player, uint32 requestId, uint32 slot, uint32 decreaseStat, uint32 increaseStat)
    {
        if (!CanUseBridge(player))
            return false;

        Item* item = nullptr;
        std::string error;
        if (!ValidatePreviewOrApply(player, slot, decreaseStat, increaseStat, item, error))
        {
            SendPreviewError(player, requestId, error);
            return false;
        }

        std::ostringstream begin;
        begin << PREFIX << "\tPREVIEW_BEGIN\t" << requestId;
        SendProtocol(player, begin.str());

        std::ostringstream itemLine;
        itemLine << PREFIX << "\tPREVIEW_ITEM\t"
                 << requestId << "\t"
                 << slot << "\t"
                 << item->GetGUID().GetCounter() << "\t"
                 << BuildFullItemLink(player, item);
        SendProtocol(player, itemLine.str());

        std::vector<_ItemStat> itemStats = sItemReforge->LoadItemStatInfo(item, false);
        _ItemStat const* source = sItemReforge->FindItemStat(itemStats, decreaseStat);
        uint32 movedValue = source ? sItemReforge->CalculateReforgePct(source->ItemStatValue) : 0;
        bool targetWasPresent = false;

        for (_ItemStat const& stat : itemStats)
        {
            int32 oldValue = stat.ItemStatValue;
            int32 newValue = oldValue;

            if (stat.ItemStatType == decreaseStat)
                newValue -= int32(movedValue);

            if (stat.ItemStatType == increaseStat)
            {
                newValue += int32(movedValue);
                targetWasPresent = true;
            }

            std::ostringstream out;
            out << PREFIX << "\tPREVIEW_STAT\t"
                << requestId << "\t"
                << stat.ItemStatType << "\t"
                << CleanText(sItemReforge->StatTypeToString(stat.ItemStatType)) << "\t"
                << oldValue << "\t"
                << newValue << "\t"
                << (newValue - oldValue);
            SendProtocol(player, out.str());
        }

        if (!targetWasPresent)
        {
            std::ostringstream out;
            out << PREFIX << "\tPREVIEW_STAT\t"
                << requestId << "\t"
                << increaseStat << "\t"
                << CleanText(sItemReforge->StatTypeToString(increaseStat)) << "\t"
                << 0 << "\t"
                << movedValue << "\t"
                << movedValue;
            SendProtocol(player, out.str());
        }

        {
            std::ostringstream out;
            out << PREFIX << "\tPREVIEW_COST\t" << requestId << "\t0";
            SendProtocol(player, out.str());
        }

        {
            std::ostringstream out;
            out << PREFIX << "\tPREVIEW_END\t" << requestId << "\tok\tPreview ready.";
            SendProtocol(player, out.str());
        }

        return true;
    }

    static bool HandleList(ChatHandler* handler, char const* args)
    {
        Player* player = GetPlayer(handler);
        uint32 requestId = 0;

        std::istringstream stream(args ? args : "");
        ParseUInt32Token(stream, requestId);

        return SendList(player, requestId);
    }

    static bool HandleConfig(ChatHandler* handler, char const* args)
    {
        return HandleList(handler, args);
    }

    static bool HandlePreview(ChatHandler* handler, char const* args)
    {
        Player* player = GetPlayer(handler);
        if (!CanUseBridge(player))
            return false;

        std::istringstream stream(args ? args : "");
        uint32 requestId = 0;
        uint32 slot = 0;
        uint32 decreaseStat = 0;
        uint32 increaseStat = 0;

        if (!ParseUInt32Token(stream, requestId) || !ParseUInt32Token(stream, slot) || !ParseUInt32Token(stream, decreaseStat) || !ParseUInt32Token(stream, increaseStat))
        {
            SendPreviewError(player, requestId, "Usage: .reforgeui preview <requestId> <equipmentSlot> <decreaseStat> <increaseStat>");
            return false;
        }

        return SendPreview(player, requestId, slot, decreaseStat, increaseStat);
    }

    static bool HandleApply(ChatHandler* handler, char const* args)
    {
        Player* player = GetPlayer(handler);
        if (!CanUseBridge(player))
            return false;

        std::istringstream stream(args ? args : "");
        uint32 requestId = 0;
        uint32 slot = 0;
        uint32 decreaseStat = 0;
        uint32 increaseStat = 0;

        if (!ParseUInt32Token(stream, requestId) || !ParseUInt32Token(stream, slot) || !ParseUInt32Token(stream, decreaseStat) || !ParseUInt32Token(stream, increaseStat))
        {
            SendError(player, "Usage: .reforgeui apply <requestId> <equipmentSlot> <decreaseStat> <increaseStat>");
            return false;
        }

        SendTxBegin(player, requestId, "apply");

        Item* item = nullptr;
        std::string error;
        if (!ValidatePreviewOrApply(player, slot, decreaseStat, increaseStat, item, error))
        {
            SendTxEnd(player, requestId, "error", error);
            SendList(player, requestId);
            return false;
        }

        std::string itemName = ItemReforge::ItemNameWithLocale(player, item->GetTemplate(), item->GetItemRandomPropertyId());

        if (!sItemReforge->Reforge(player, item->GetGUID(), decreaseStat, increaseStat))
        {
            SendTxEnd(player, requestId, "error", "Reforge failed.");
            SendList(player, requestId);
            return false;
        }

        sItemReforge->VisualFeedback(player);

        std::ostringstream msg;
        msg << "Reforged "
            << itemName
            << ": "
            << sItemReforge->StatTypeToString(decreaseStat)
            << " -> "
            << sItemReforge->StatTypeToString(increaseStat)
            << ".";

        SendTxEnd(player, requestId, "ok", msg.str());
        SendInfo(player, msg.str());

        return SendList(player, requestId);
    }

    static bool HandleRemove(ChatHandler* handler, char const* args)
    {
        Player* player = GetPlayer(handler);
        if (!CanUseBridge(player))
            return false;

        std::istringstream stream(args ? args : "");
        uint32 requestId = 0;
        uint32 slot = 0;

        if (!ParseUInt32Token(stream, requestId) || !ParseUInt32Token(stream, slot))
        {
            SendError(player, "Usage: .reforgeui remove <requestId> <equipmentSlot>");
            return false;
        }

        SendTxBegin(player, requestId, "remove");

        if (!IsValidEquipmentSlot(slot))
        {
            SendTxEnd(player, requestId, "error", "Invalid equipment slot.");
            return false;
        }

        Item* item = sItemReforge->GetItemInSlot(player, static_cast<uint8>(slot));
        if (!item)
        {
            SendTxEnd(player, requestId, "error", "There is no equipped item in that slot.");
            return false;
        }

        if (!sItemReforge->CanRemoveReforge(item))
        {
            SendTxEnd(player, requestId, "error", "That item does not have a removable reforge.");
            SendList(player, requestId);
            return false;
        }

        if (!sItemReforge->RemoveReforge(player, item))
        {
            SendTxEnd(player, requestId, "error", "Could not remove reforge.");
            SendList(player, requestId);
            return false;
        }

        sItemReforge->VisualFeedback(player);

        SendTxEnd(player, requestId, "ok", "Reforge removed.");
        SendInfo(player, "Reforge removed.");

        return SendList(player, requestId);
    }

    static bool HandleHelp(ChatHandler* handler, char const* /*args*/)
    {
        Player* player = GetPlayer(handler);
        if (!player)
            return false;

        SendInfo(player, "Commands: .reforgeui list <requestId> | preview <requestId> <slot> <from> <to> | apply <requestId> <slot> <from> <to> | remove <requestId> <slot>");
        SendInfo(player, "Equipment slots are server-side 0-18. The addon handles this automatically.");
        return true;
    }

    class reforgeui_command : public CommandScript
    {
    public:
        reforgeui_command() : CommandScript("reforgeui_command") {}

        ChatCommandTable GetCommands() const override
        {
            static ChatCommandTable commandTable =
            {
                { "reforgeui",         HandleHelp,    SEC_PLAYER, Console::No },
                { "reforgeui list",    HandleList,    SEC_PLAYER, Console::No },
                { "reforgeui config",  HandleConfig,  SEC_PLAYER, Console::No },
                { "reforgeui preview", HandlePreview, SEC_PLAYER, Console::No },
                { "reforgeui apply",   HandleApply,   SEC_PLAYER, Console::No },
                { "reforgeui remove",  HandleRemove,  SEC_PLAYER, Console::No }
            };

            return commandTable;
        }
    };
}

void AddSC_mod_reforging_commandscript()
{
    new ReforgeUI::reforgeui_command();
}
