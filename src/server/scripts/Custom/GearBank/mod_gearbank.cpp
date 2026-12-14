#include "Bag.h"
#include "Chat.h"
#include "ChatCommand.h"
#include "Config.h"
#include "DatabaseEnv.h"
#include "Item.h"
#include "Log.h"
#include "ObjectMgr.h"
#include "Player.h"
#include "ScriptMgr.h"
#include "StringFormat.h"
#include "WorldPacket.h"

#include <algorithm>
#include <array>
#include <cerrno>
#include <cctype>
#include <cstdint>
#include <cstdlib>
#include <limits>
#include <sstream>
#include <string>

using Acore::ChatCommands::ChatCommandTable;
using Acore::ChatCommands::Console;

namespace GearBank
{
    static constexpr char const* TABLE_ITEMS = "mod_gearbank_item";
    static constexpr char const* TABLE_REV = "mod_gearbank_revision";

    struct StoredItemRow
    {
        uint64 id = 0;
        uint32 ownerGuid = 0;
        uint32 ownerAccount = 0;
        uint32 itemEntry = 0;
        uint32 itemCount = 1;

        uint32 creatorGuid = 0;
        uint32 giftCreatorGuid = 0;
        uint32 duration = 0;
        uint32 itemFlags = 0;
        int32 randomPropertyId = 0;
        uint32 propertySeed = 0;
        uint32 durability = 0;
        uint32 maxDurability = 0;
        uint32 playedTime = 0;
        std::string itemText;

        std::array<int32, MAX_ITEM_SPELLS> spellCharges{};
        std::array<uint32, MAX_ENCHANTMENT_SLOT> enchId{};
        std::array<uint32, MAX_ENCHANTMENT_SLOT> enchDuration{};
        std::array<uint32, MAX_ENCHANTMENT_SLOT> enchCharges{};

        std::string storedBy;
        std::string note;
    };

    static bool IsEnabled()
    {
        return sConfigMgr->GetOption<bool>("GearBank.Enable", true);
    }

    static bool RequireEquippable()
    {
        return sConfigMgr->GetOption<bool>("GearBank.RequireEquippable", true);
    }

    static uint32 GetMaxItemsPerCharacter()
    {
        return sConfigMgr->GetOption<uint32>("GearBank.MaxItemsPerCharacter", 200);
    }

    static bool LogActions()
    {
        return sConfigMgr->GetOption<bool>("GearBank.LogActions", true);
    }

    static std::string EscapeSql(std::string text)
    {
        CharacterDatabase.EscapeString(text);
        return text;
    }

    static std::string SanitizeProtocolText(std::string text)
    {
        for (char& ch : text)
        {
            if (ch == '\t' || ch == '\r' || ch == '\n')
                ch = ' ';
        }

        while (!text.empty() && std::isspace(static_cast<unsigned char>(text.back())))
            text.pop_back();

        return text;
    }

    static std::string NormalizeNoteText(std::string text)
    {
        text = SanitizeProtocolText(text);
        if (text.size() > 150)
            text.resize(150);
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

    static void SendProtocolRaw(Player* player, std::string const& payload)
    {
        SendSystemMessage(player, payload);
    }

    static void SendInfo(Player* player, std::string const& text)
    {
        SendProtocolRaw(player, Acore::StringFormat("GVBANK\tINFO\t{}", SanitizeProtocolText(text)));
    }

    static void SendError(Player* player, std::string const& text)
    {
        SendProtocolRaw(player, Acore::StringFormat("GVBANK\tERROR\t{}", SanitizeProtocolText(text)));
    }

    static void SendClear(Player* player)
    {
        SendProtocolRaw(player, "GVBANK\tCLEAR");
    }

    static void SendRemove(Player* player, uint64 id)
    {
        SendProtocolRaw(player, Acore::StringFormat("GVBANK\tREMOVE\t{}", id));
    }

    static void SendNote(Player* player, uint64 id, std::string const& note)
    {
        SendProtocolRaw(player, Acore::StringFormat("GVBANK\tNOTE\t{}\t{}", id, SanitizeProtocolText(note)));
    }

    static void SendEnd(Player* player, uint32 revision, std::string const& text)
    {
        SendProtocolRaw(player, Acore::StringFormat("GVBANK\tEND\t{}\t{}", revision, SanitizeProtocolText(text)));
    }

    static std::string GetQualityColorHex(uint32 quality)
    {
        switch (quality)
        {
        case ITEM_QUALITY_POOR:      return "ff9d9d9d";
        case ITEM_QUALITY_NORMAL:    return "ffffffff";
        case ITEM_QUALITY_UNCOMMON:  return "ff1eff00";
        case ITEM_QUALITY_RARE:      return "ff0070dd";
        case ITEM_QUALITY_EPIC:      return "ffa335ee";
        case ITEM_QUALITY_LEGENDARY: return "ffff8000";
        case ITEM_QUALITY_ARTIFACT:  return "ffe6cc80";
        case ITEM_QUALITY_HEIRLOOM:  return "ffe6cc80";
        default:                     return "ffffffff";
        }
    }

    static uint32 GetStoredEnchantId(StoredItemRow const& row, uint8 slot)
    {
        if (slot >= MAX_ENCHANTMENT_SLOT)
            return 0;

        return row.enchId[slot];
    }

    static uint32 GetStoredGemEnchantId(StoredItemRow const& row, uint8 linkGemIndex)
    {
        // WotLK item hyperlinks use gem enchant IDs, not gem item IDs:
        // item:itemID:enchant:gem1:gem2:gem3:gem4:suffixID:uniqueID:level
        //
        // AzerothCore/Trinity 3.3.5 stores normal socket enchants at 2, 3, 4.
        // The fourth hyperlink gem field is commonly used for an added prismatic socket
        // such as an Eternal Belt Buckle. On 3.3.5 cores this is normally slot 6.
        if (linkGemIndex == 1)
            return GetStoredEnchantId(row, 2);
        if (linkGemIndex == 2)
            return GetStoredEnchantId(row, 3);
        if (linkGemIndex == 3)
            return GetStoredEnchantId(row, 4);
        if (linkGemIndex == 4)
            return GetStoredEnchantId(row, 6);

        return 0;
    }

    static std::string BuildClientItemLink(Player* player, StoredItemRow const& row, uint32 quality, std::string const& name)
    {
        uint32 linkLevel = player ? player->GetLevel() : 80;

        uint32 permEnchant = GetStoredEnchantId(row, PERM_ENCHANTMENT_SLOT);
        uint32 gem1 = GetStoredGemEnchantId(row, 1);
        uint32 gem2 = GetStoredGemEnchantId(row, 2);
        uint32 gem3 = GetStoredGemEnchantId(row, 3);
        uint32 gem4 = GetStoredGemEnchantId(row, 4);

        return Acore::StringFormat(
            "|c{}|Hitem:{}:{}:{}:{}:{}:{}:{}:{}:{}|h[{}]|h|r",
            GetQualityColorHex(quality),
            row.itemEntry,
            permEnchant,
            gem1,
            gem2,
            gem3,
            gem4,
            row.randomPropertyId,
            row.propertySeed,
            linkLevel,
            name
        );
    }

    static bool IsGearLikeItem(Item const* item)
    {
        if (!item)
            return false;

        ItemTemplate const* proto = item->GetTemplate();
        if (!proto)
            return false;

        if (proto->Class == ITEM_CLASS_CONTAINER)
            return false;

        if (proto->InventoryType == INVTYPE_NON_EQUIP)
            return false;

        if (proto->InventoryType == INVTYPE_BAG)
            return false;

        return true;
    }

    static bool ParseUInt32(char const* text, uint32& value)
    {
        value = 0;

        if (!text || !*text)
            return false;

        for (char const* cursor = text; *cursor; ++cursor)
        {
            if (!std::isdigit(static_cast<unsigned char>(*cursor)))
                return false;
        }

        errno = 0;
        char* endPtr = nullptr;
        unsigned long long parsed = std::strtoull(text, &endPtr, 10);

        if (errno == ERANGE || endPtr == text || !endPtr || *endPtr != '\0' || parsed > std::numeric_limits<uint32>::max())
            return false;

        value = static_cast<uint32>(parsed);
        return true;
    }

    static bool ParseTwoUInt32(char const* args, uint32& a, uint32& b)
    {
        if (!args || !*args)
            return false;

        std::string s = args;
        std::istringstream iss(s);
        std::string sa;
        std::string sb;
        std::string extra;

        if (!(iss >> sa >> sb))
            return false;

        if (iss >> extra)
            return false;

        return ParseUInt32(sa.c_str(), a) && ParseUInt32(sb.c_str(), b);
    }

    static bool ParseIdAndNote(char const* args, uint32& id, std::string& note)
    {
        if (!args || !*args)
            return false;

        std::string input = args;
        std::istringstream iss(input);
        std::string idToken;
        if (!(iss >> idToken))
            return false;

        if (!ParseUInt32(idToken.c_str(), id))
            return false;

        std::getline(iss, note);
        if (!note.empty() && note[0] == ' ')
            note.erase(0, 1);

        note = NormalizeNoteText(note);
        return true;
    }

    static uint32 GetOwnerGuidLow(Player const* player)
    {
        return player->GetGUID().GetCounter();
    }

    static uint32 GetOwnerAccountId(Player const* player)
    {
        return player && player->GetSession() ? player->GetSession()->GetAccountId() : 0;
    }

    static uint32 GetRevision(uint32 ownerGuid)
    {
        QueryResult result = CharacterDatabase.Query(
            Acore::StringFormat("SELECT revision FROM {} WHERE owner_guid = {}", TABLE_REV, ownerGuid));

        if (!result)
            return 0;

        Field* fields = result->Fetch();
        return fields ? fields[0].Get<uint32>() : 0;
    }

    static void AppendRevisionBump(CharacterDatabaseTransaction const& trans, uint32 ownerGuid)
    {
        trans->Append(Acore::StringFormat(
            "INSERT INTO {} (owner_guid, revision) VALUES ({}, 1) "
            "ON DUPLICATE KEY UPDATE revision = revision + 1, updated_at = CURRENT_TIMESTAMP",
            TABLE_REV, ownerGuid));
    }

    static uint32 CountStoredItems(uint32 ownerGuid)
    {
        QueryResult result = CharacterDatabase.Query(
            Acore::StringFormat("SELECT COUNT(*) FROM {} WHERE owner_guid = {}", TABLE_ITEMS, ownerGuid));

        if (!result)
            return 0;

        Field* fields = result->Fetch();
        return fields ? fields[0].Get<uint32>() : 0;
    }

    static bool ResolveClientBagSlot(Player* player, uint32 clientBag, uint32 clientSlot, uint8& serverBag, uint8& serverSlot, std::string& error)
    {
        if (!player)
        {
            error = "Player context missing.";
            return false;
        }

        if (clientBag == 0)
        {
            uint32 backpackSlots = (INVENTORY_SLOT_ITEM_END - INVENTORY_SLOT_ITEM_START);
            if (clientSlot < 1 || clientSlot > backpackSlots)
            {
                error = "Invalid backpack slot.";
                return false;
            }

            serverBag = INVENTORY_SLOT_BAG_0;
            serverSlot = uint8(INVENTORY_SLOT_ITEM_START + (clientSlot - 1));
            return true;
        }

        if (clientBag >= 1 && clientBag <= 4)
        {
            uint8 bagPos = uint8(INVENTORY_SLOT_BAG_START + (clientBag - 1));
            Bag* bag = player->GetBagByPos(bagPos);
            if (!bag)
            {
                error = "That bag does not exist.";
                return false;
            }

            if (clientSlot < 1 || clientSlot > bag->GetBagSize())
            {
                error = "Invalid bag slot.";
                return false;
            }

            serverBag = bagPos;
            serverSlot = uint8(clientSlot - 1);
            return true;
        }

        error = "Unsupported bag index.";
        return false;
    }

    static std::string const& GetSelectColumnList()
    {
        static std::string const columns = []()
        {
            std::ostringstream ss;
            ss
                << "id"
                << ",owner_guid"
                << ",owner_account"
                << ",item_entry"
                << ",item_count"
                << ",creator_guid"
                << ",gift_creator_guid"
                << ",duration"
                << ",item_flags"
                << ",random_property_id"
                << ",property_seed"
                << ",durability"
                << ",max_durability"
                << ",played_time"
                << ",item_text";

            for (uint8 i = 0; i < MAX_ITEM_SPELLS; ++i)
                ss << ",spell_charge_" << uint32(i);

            for (uint8 i = 0; i < MAX_ENCHANTMENT_SLOT; ++i)
                ss << ",ench_id_" << uint32(i);

            for (uint8 i = 0; i < MAX_ENCHANTMENT_SLOT; ++i)
                ss << ",ench_duration_" << uint32(i);

            for (uint8 i = 0; i < MAX_ENCHANTMENT_SLOT; ++i)
                ss << ",ench_charges_" << uint32(i);

            ss << ",stored_by,note";
            return ss.str();
        }();

        return columns;
    }

    static void FillStoredItemRowFromFields(Field* fields, StoredItemRow& row)
    {
        uint32 idx = 0;
        row.id = fields[idx++].Get<uint64>();
        row.ownerGuid = fields[idx++].Get<uint32>();
        row.ownerAccount = fields[idx++].Get<uint32>();
        row.itemEntry = fields[idx++].Get<uint32>();
        row.itemCount = fields[idx++].Get<uint32>();
        row.creatorGuid = fields[idx++].Get<uint32>();
        row.giftCreatorGuid = fields[idx++].Get<uint32>();
        row.duration = fields[idx++].Get<uint32>();
        row.itemFlags = fields[idx++].Get<uint32>();
        row.randomPropertyId = fields[idx++].Get<int32>();
        row.propertySeed = fields[idx++].Get<uint32>();
        row.durability = fields[idx++].Get<uint32>();
        row.maxDurability = fields[idx++].Get<uint32>();
        row.playedTime = fields[idx++].Get<uint32>();
        row.itemText = fields[idx++].Get<std::string>();

        for (uint8 i = 0; i < MAX_ITEM_SPELLS; ++i)
            row.spellCharges[i] = fields[idx++].Get<int32>();

        for (uint8 i = 0; i < MAX_ENCHANTMENT_SLOT; ++i)
            row.enchId[i] = fields[idx++].Get<uint32>();

        for (uint8 i = 0; i < MAX_ENCHANTMENT_SLOT; ++i)
            row.enchDuration[i] = fields[idx++].Get<uint32>();

        for (uint8 i = 0; i < MAX_ENCHANTMENT_SLOT; ++i)
            row.enchCharges[i] = fields[idx++].Get<uint32>();

        row.storedBy = fields[idx++].Get<std::string>();
        row.note = fields[idx++].Get<std::string>();
    }

    static bool LoadStoredItemRow(uint32 ownerGuid, uint64 bankId, StoredItemRow& row)
    {
        QueryResult result = CharacterDatabase.Query(Acore::StringFormat(
            "SELECT {} FROM {} WHERE owner_guid = {} AND id = {}",
            GetSelectColumnList(), TABLE_ITEMS, ownerGuid, bankId));

        if (!result)
            return false;

        Field* fields = result->Fetch();
        if (!fields)
            return false;

        FillStoredItemRowFromFields(fields, row);
        return true;
    }

    static std::string BuildInsertSql(StoredItemRow const& row)
    {
        std::ostringstream cols;
        std::ostringstream vals;

        cols
            << "owner_guid"
            << ",owner_account"
            << ",item_entry"
            << ",item_count"
            << ",creator_guid"
            << ",gift_creator_guid"
            << ",duration"
            << ",item_flags"
            << ",random_property_id"
            << ",property_seed"
            << ",durability"
            << ",max_durability"
            << ",played_time"
            << ",item_text";

        vals
            << row.ownerGuid
            << "," << row.ownerAccount
            << "," << row.itemEntry
            << "," << row.itemCount
            << "," << row.creatorGuid
            << "," << row.giftCreatorGuid
            << "," << row.duration
            << "," << row.itemFlags
            << "," << row.randomPropertyId
            << "," << row.propertySeed
            << "," << row.durability
            << "," << row.maxDurability
            << "," << row.playedTime
            << ",'" << EscapeSql(row.itemText) << "'";

        for (uint8 i = 0; i < MAX_ITEM_SPELLS; ++i)
        {
            cols << ",spell_charge_" << uint32(i);
            vals << "," << row.spellCharges[i];
        }

        for (uint8 i = 0; i < MAX_ENCHANTMENT_SLOT; ++i)
        {
            cols << ",ench_id_" << uint32(i);
            vals << "," << row.enchId[i];
        }

        for (uint8 i = 0; i < MAX_ENCHANTMENT_SLOT; ++i)
        {
            cols << ",ench_duration_" << uint32(i);
            vals << "," << row.enchDuration[i];
        }

        for (uint8 i = 0; i < MAX_ENCHANTMENT_SLOT; ++i)
        {
            cols << ",ench_charges_" << uint32(i);
            vals << "," << row.enchCharges[i];
        }

        cols << ",stored_by,note";
        vals << ",'" << EscapeSql(row.storedBy) << "','" << EscapeSql(row.note) << "'";

        return Acore::StringFormat("INSERT INTO {} ({}) VALUES ({})", TABLE_ITEMS, cols.str(), vals.str());
    }

    static bool BuildStoredRowFromItem(Player* player, Item* item, StoredItemRow& row, std::string& error)
    {
        if (!player || !item)
        {
            error = "Invalid deposit context.";
            return false;
        }

        ItemTemplate const* proto = item->GetTemplate();
        if (!proto)
        {
            error = "Item template missing.";
            return false;
        }

        row.ownerGuid = GetOwnerGuidLow(player);
        row.ownerAccount = GetOwnerAccountId(player);
        row.itemEntry = item->GetEntry();
        row.itemCount = item->GetCount();
        row.creatorGuid = item->GetGuidValue(ITEM_FIELD_CREATOR).GetCounter();
        row.giftCreatorGuid = item->GetGuidValue(ITEM_FIELD_GIFTCREATOR).GetCounter();
        row.duration = item->GetUInt32Value(ITEM_FIELD_DURATION);
        row.itemFlags = item->GetUInt32Value(ITEM_FIELD_FLAGS);
        row.randomPropertyId = item->GetItemRandomPropertyId();
        row.propertySeed = item->GetItemSuffixFactor();
        row.durability = item->GetUInt32Value(ITEM_FIELD_DURABILITY);
        row.maxDurability = item->GetUInt32Value(ITEM_FIELD_MAXDURABILITY);
        row.playedTime = item->GetPlayedTime();
        row.itemText = item->GetText();
        row.storedBy = player->GetName();
        row.note.clear();

        for (uint8 i = 0; i < MAX_ITEM_SPELLS; ++i)
            row.spellCharges[i] = item->GetSpellCharges(i);

        for (uint8 i = 0; i < MAX_ENCHANTMENT_SLOT; ++i)
        {
            row.enchId[i] = item->GetEnchantmentId(EnchantmentSlot(i));
            row.enchDuration[i] = item->GetEnchantmentDuration(EnchantmentSlot(i));
            row.enchCharges[i] = item->GetEnchantmentCharges(EnchantmentSlot(i));
        }

        return true;
    }

    static bool RestoreItemFromRow(Player* player, StoredItemRow const& row, Item*& restoredItem, std::string& error)
    {
        restoredItem = nullptr;

        if (!player)
        {
            error = "Player context missing.";
            return false;
        }

        ItemTemplate const* proto = sObjectMgr->GetItemTemplate(row.itemEntry);
        if (!proto)
        {
            error = Acore::StringFormat("Unknown item entry {}.", row.itemEntry);
            return false;
        }

        restoredItem = Item::CreateItem(row.itemEntry, row.itemCount, player, false, row.randomPropertyId);
        if (!restoredItem)
        {
            error = "Failed to recreate item.";
            return false;
        }

        restoredItem->SetOwnerGUID(player->GetGUID());
        restoredItem->SetCount(row.itemCount);

        if (row.creatorGuid)
            restoredItem->SetGuidValue(ITEM_FIELD_CREATOR, ObjectGuid(HighGuid::Player, 0, row.creatorGuid));

        if (row.giftCreatorGuid)
            restoredItem->SetGuidValue(ITEM_FIELD_GIFTCREATOR, ObjectGuid(HighGuid::Player, 0, row.giftCreatorGuid));

        restoredItem->SetUInt32Value(ITEM_FIELD_DURATION, row.duration);
        restoredItem->SetUInt32Value(ITEM_FIELD_FLAGS, row.itemFlags);
        restoredItem->SetUInt32Value(ITEM_FIELD_DURABILITY, row.durability);

        if (row.randomPropertyId != 0)
        {
            restoredItem->SetUInt32Value(ITEM_FIELD_PROPERTY_SEED, row.propertySeed);
            restoredItem->SetItemRandomProperties(row.randomPropertyId);
            restoredItem->SetUInt32Value(ITEM_FIELD_PROPERTY_SEED, row.propertySeed);
        }

        if (!row.itemText.empty())
            restoredItem->SetText(row.itemText);

        for (uint8 i = 0; i < MAX_ITEM_SPELLS; ++i)
            restoredItem->SetSpellCharges(i, row.spellCharges[i]);

        for (uint8 i = 0; i < MAX_ENCHANTMENT_SLOT; ++i)
        {
            if (row.enchId[i] != 0)
            {
                restoredItem->SetEnchantment(
                    EnchantmentSlot(i),
                    row.enchId[i],
                    row.enchDuration[i],
                    row.enchCharges[i],
                    ObjectGuid::Empty
                );
            }
        }

        restoredItem->SetState(ITEM_NEW, player);
        return true;
    }

    static void SendItemRow(Player* player, StoredItemRow const& row)
    {
        ItemTemplate const* proto = sObjectMgr->GetItemTemplate(row.itemEntry);
        if (!proto)
            return;

        uint32 quality = proto->Quality;
        std::string name = proto->Name1;
        std::string link = BuildClientItemLink(player, row, quality, name);

        SendProtocolRaw(player, Acore::StringFormat(
            "GVBANK\tITEM\t{}\t{}\t{}\t{}\t{}",
            row.id,
            row.itemCount,
            link,
            SanitizeProtocolText(row.storedBy),
            SanitizeProtocolText(row.note)));
    }

    static bool DepositItem(Player* player, uint32 clientBag, uint32 clientSlot)
    {
        if (!player)
            return false;

        if (!IsEnabled())
        {
            SendError(player, "Gear bank is disabled.");
            return false;
        }

        if (CountStoredItems(GetOwnerGuidLow(player)) >= GetMaxItemsPerCharacter())
        {
            SendError(player, "Your gear bank is full.");
            return false;
        }

        uint8 serverBag = 0;
        uint8 serverSlot = 0;
        std::string error;

        if (!ResolveClientBagSlot(player, clientBag, clientSlot, serverBag, serverSlot, error))
        {
            SendError(player, error);
            return false;
        }

        Item* item = player->GetItemByPos(serverBag, serverSlot);
        if (!item)
        {
            SendError(player, "No item found in that bag slot.");
            return false;
        }

        //if (item->IsLocked())
        //{
        //    SendError(player, "That item is locked.");
        //    return false;
        //}

        if (item->IsInTrade())
        {
            SendError(player, "That item is currently in trade.");
            return false;
        }

        if (item->IsBag() || item->IsNotEmptyBag())
        {
            SendError(player, "Bags cannot be deposited.");
            return false;
        }

        if (RequireEquippable() && !IsGearLikeItem(item))
        {
            SendError(player, "Only equippable gear-like items may be deposited.");
            return false;
        }

        if (item->GetOwnerGUID() && item->GetOwnerGUID() != player->GetGUID())
        {
            SendError(player, "You do not own that item.");
            return false;
        }

        StoredItemRow row;
        if (!BuildStoredRowFromItem(player, item, row, error))
        {
            SendError(player, error);
            return false;
        }

        ObjectGuid::LowType itemGuidLow = item->GetGUID().GetCounter();

        CharacterDatabaseTransaction trans = CharacterDatabase.BeginTransaction();
        trans->Append(BuildInsertSql(row));

        player->MoveItemFromInventory(serverBag, serverSlot, true);
        item->DeleteFromInventoryDB(trans);
        item->DeleteFromDB(trans);
        player->SaveInventoryAndGoldToDB(trans);
        AppendRevisionBump(trans, row.ownerGuid);

        CharacterDatabase.CommitTransaction(trans);

        // At this point the item is no longer owned by the player and has been deleted from DB.
        delete item;
        item = nullptr;

        QueryResult result = CharacterDatabase.Query(Acore::StringFormat(
            "SELECT {} FROM {} WHERE owner_guid = {} ORDER BY id DESC LIMIT 1",
            GetSelectColumnList(), TABLE_ITEMS, row.ownerGuid));

        if (!result)
        {
            SendError(player, "Deposit completed, but the stored row could not be reloaded.");
            return false;
        }

        Field* fields = result->Fetch();
        if (!fields)
        {
            SendError(player, "Deposit completed, but the stored row could not be read.");
            return false;
        }

        StoredItemRow inserted;
        FillStoredItemRowFromFields(fields, inserted);

        ItemTemplate const* proto = sObjectMgr->GetItemTemplate(inserted.itemEntry);
        std::string link = proto
            ? BuildClientItemLink(player, inserted, proto->Quality, proto->Name1)
            : Acore::StringFormat("item:{}", inserted.itemEntry);

        SendProtocolRaw(player, Acore::StringFormat(
            "GVBANK\tDEPOSITED\t{}\t{}\t{}\t{}\t{}",
            inserted.id,
            inserted.itemCount,
            link,
            SanitizeProtocolText(inserted.storedBy),
            SanitizeProtocolText(inserted.note)));

        uint32 revision = GetRevision(row.ownerGuid);
        SendEnd(player, revision, "Deposit complete.");

        if (LogActions())
        {
            LOG_INFO("entities.player",
                "GearBank: player {} ({}) deposited item {} (entry {}, original guid {}) as bank row {}",
                player->GetName(), player->GetGUID().ToString(), proto ? proto->Name1 : "unknown", row.itemEntry, itemGuidLow, inserted.id);
        }

        return true;
    }

    static bool WithdrawItem(Player* player, uint64 bankId)
    {
        if (!player)
            return false;

        if (!IsEnabled())
        {
            SendError(player, "Gear bank is disabled.");
            return false;
        }

        StoredItemRow row;
        if (!LoadStoredItemRow(GetOwnerGuidLow(player), bankId, row))
        {
            SendError(player, "Stored item not found.");
            return false;
        }

        Item* restoredItem = nullptr;
        std::string error;
        if (!RestoreItemFromRow(player, row, restoredItem, error))
        {
            SendError(player, error);
            return false;
        }

        ItemPosCountVec dest;
        InventoryResult invResult = player->CanStoreItem(NULL_BAG, NULL_SLOT, dest, restoredItem, false);
        if (invResult != EQUIP_ERR_OK)
        {
            delete restoredItem;
            restoredItem = nullptr;
            SendError(player, "Not enough inventory space.");
            return false;
        }

        CharacterDatabaseTransaction trans = CharacterDatabase.BeginTransaction();

        player->MoveItemToInventory(dest, restoredItem, true);
        restoredItem->SaveToDB(trans);
        player->SaveInventoryAndGoldToDB(trans);
        trans->Append(Acore::StringFormat(
            "DELETE FROM {} WHERE owner_guid = {} AND id = {}",
            TABLE_ITEMS, GetOwnerGuidLow(player), bankId));
        AppendRevisionBump(trans, GetOwnerGuidLow(player));

        CharacterDatabase.CommitTransaction(trans);

        SendProtocolRaw(player, Acore::StringFormat(
            "GVBANK\tWITHDREW\t{}\t{}",
            bankId,
            SanitizeProtocolText("Item withdrawn to inventory.")));

        uint32 revision = GetRevision(GetOwnerGuidLow(player));
        SendEnd(player, revision, "Withdraw complete.");

        if (LogActions())
        {
            ItemTemplate const* proto = sObjectMgr->GetItemTemplate(row.itemEntry);
            LOG_INFO("entities.player",
                "GearBank: player {} ({}) withdrew bank row {} as item {} (entry {})",
                player->GetName(), player->GetGUID().ToString(), bankId, proto ? proto->Name1 : "unknown", row.itemEntry);
        }

        return true;
    }

    static bool DeleteStoredItem(Player* player, uint64 bankId)
    {
        if (!player)
            return false;

        if (!IsEnabled())
        {
            SendError(player, "Gear bank is disabled.");
            return false;
        }

        StoredItemRow row;
        if (!LoadStoredItemRow(GetOwnerGuidLow(player), bankId, row))
        {
            SendError(player, "Stored item not found.");
            return false;
        }

        CharacterDatabaseTransaction trans = CharacterDatabase.BeginTransaction();
        trans->Append(Acore::StringFormat(
            "DELETE FROM {} WHERE owner_guid = {} AND id = {}",
            TABLE_ITEMS, GetOwnerGuidLow(player), bankId));
        AppendRevisionBump(trans, GetOwnerGuidLow(player));
        CharacterDatabase.CommitTransaction(trans);

        SendRemove(player, bankId);
        uint32 revision = GetRevision(GetOwnerGuidLow(player));
        SendEnd(player, revision, "Stored item deleted.");

        if (LogActions())
        {
            ItemTemplate const* proto = sObjectMgr->GetItemTemplate(row.itemEntry);
            LOG_INFO("entities.player",
                "GearBank: player {} ({}) deleted bank row {} for item {} (entry {})",
                player->GetName(), player->GetGUID().ToString(), bankId, proto ? proto->Name1 : "unknown", row.itemEntry);
        }

        return true;
    }



    static bool UpdateStoredItemNote(Player* player, uint64 bankId, std::string note)
    {
        if (!player)
            return false;

        if (!IsEnabled())
        {
            SendError(player, "Gear bank is disabled.");
            return false;
        }

        StoredItemRow row;
        if (!LoadStoredItemRow(GetOwnerGuidLow(player), bankId, row))
        {
            SendError(player, "Stored item not found.");
            return false;
        }

        note = NormalizeNoteText(note);

        CharacterDatabaseTransaction trans = CharacterDatabase.BeginTransaction();
        trans->Append(Acore::StringFormat(
            "UPDATE {} SET note = '{}' WHERE owner_guid = {} AND id = {}",
            TABLE_ITEMS, EscapeSql(note), GetOwnerGuidLow(player), bankId));
        AppendRevisionBump(trans, GetOwnerGuidLow(player));
        CharacterDatabase.CommitTransaction(trans);

        SendNote(player, bankId, note);
        uint32 revision = GetRevision(GetOwnerGuidLow(player));
        SendEnd(player, revision, "Note updated.");

        if (LogActions())
        {
            ItemTemplate const* proto = sObjectMgr->GetItemTemplate(row.itemEntry);
            LOG_INFO("entities.player",
                "GearBank: player {} ({}) updated note for bank row {} item {} (entry {})",
                player->GetName(), player->GetGUID().ToString(), bankId, proto ? proto->Name1 : "unknown", row.itemEntry);
        }

        return true;
    }

    static bool ListStoredItems(Player* player)
    {
        if (!player)
            return false;

        if (!IsEnabled())
        {
            SendError(player, "Gear bank is disabled.");
            return false;
        }

        uint32 const ownerGuid = GetOwnerGuidLow(player);

        SendClear(player);

        QueryResult result = CharacterDatabase.Query(Acore::StringFormat(
            "SELECT {} FROM {} WHERE owner_guid = {} ORDER BY id DESC",
            GetSelectColumnList(), TABLE_ITEMS, ownerGuid));

        uint32 count = 0;
        if (result)
        {
            do
            {
                Field* fields = result->Fetch();
                if (!fields)
                    continue;

                StoredItemRow row;
                FillStoredItemRowFromFields(fields, row);

                SendItemRow(player, row);
                ++count;
            } while (result->NextRow());
        }

        uint32 revision = GetRevision(ownerGuid);
        SendEnd(player, revision, Acore::StringFormat("Loaded {} stored item(s).", count));
        return true;
    }

    class gearbank_command : public CommandScript
    {
    public:
        gearbank_command() : CommandScript("gearbank_command") {}

        ChatCommandTable GetCommands() const override
        {
            static ChatCommandTable commandTable =
            {
                { "gearbank",          HandleGearBankHelp,     SEC_PLAYER, Console::No },
                { "gearbank list",     HandleGearBankList,     SEC_PLAYER, Console::No },
                { "gearbank deposit",  HandleGearBankDeposit,  SEC_PLAYER, Console::No },
                { "gearbank withdraw", HandleGearBankWithdraw, SEC_PLAYER, Console::No },
                { "gearbank delete",   HandleGearBankDelete,   SEC_PLAYER, Console::No },
                { "gearbank note",     HandleGearBankNote,     SEC_PLAYER, Console::No }
            };

            return commandTable;
        }

        static bool HandleGearBankHelp(ChatHandler* handler, char const* /*args*/)
        {
            Player* player = handler->GetSession() ? handler->GetSession()->GetPlayer() : nullptr;
            if (!player)
                return false;

            SendInfo(player, "Commands: .gearbank list | .gearbank deposit <bag> <slot> | .gearbank withdraw <id> | .gearbank delete <id> | .gearbank note <id> <text>");
            return true;
        }

        static bool HandleGearBankList(ChatHandler* handler, char const* /*args*/)
        {
            Player* player = handler->GetSession() ? handler->GetSession()->GetPlayer() : nullptr;
            return ListStoredItems(player);
        }

        static bool HandleGearBankDeposit(ChatHandler* handler, char const* args)
        {
            Player* player = handler->GetSession() ? handler->GetSession()->GetPlayer() : nullptr;
            if (!player)
                return false;

            uint32 bag = 0;
            uint32 slot = 0;
            if (!ParseTwoUInt32(args, bag, slot))
            {
                SendError(player, "Usage: .gearbank deposit <bag> <slot>");
                return false;
            }

            return DepositItem(player, bag, slot);
        }

        static bool HandleGearBankWithdraw(ChatHandler* handler, char const* args)
        {
            Player* player = handler->GetSession() ? handler->GetSession()->GetPlayer() : nullptr;
            if (!player)
                return false;

            uint32 id = 0;
            if (!ParseUInt32(args, id))
            {
                SendError(player, "Usage: .gearbank withdraw <id>");
                return false;
            }

            return WithdrawItem(player, id);
        }

        static bool HandleGearBankDelete(ChatHandler* handler, char const* args)
        {
            Player* player = handler->GetSession() ? handler->GetSession()->GetPlayer() : nullptr;
            if (!player)
                return false;

            uint32 id = 0;
            if (!ParseUInt32(args, id))
            {
                SendError(player, "Usage: .gearbank delete <id>");
                return false;
            }

            return DeleteStoredItem(player, id);
        }

        static bool HandleGearBankNote(ChatHandler* handler, char const* args)
        {
            Player* player = handler->GetSession() ? handler->GetSession()->GetPlayer() : nullptr;
            if (!player)
                return false;

            uint32 id = 0;
            std::string note;
            if (!ParseIdAndNote(args, id, note))
            {
                SendError(player, "Usage: .gearbank note <id> <text>");
                return false;
            }

            return UpdateStoredItemNote(player, id, note);
        }
    };
}

void AddSC_mod_gearbank()
{
    new GearBank::gearbank_command();

    LOG_INFO("server.loading", "Loaded module script: mod_gearbank");
}
