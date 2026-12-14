// SPDX-License-Identifier: AGPL-3.0-or-later
/*
 * AzerothCore module: Standalone Reagent Bank Account
 *
 * This version intentionally does not require a spawned banker NPC.
 * Players and addons use the SEC_PLAYER chat command API:
 *
 *   .rbank
 *   .rbank open [ctx <requestId>]
 *   .rbank list <categoryId> [page] [id|name|amount|amount_asc] [ctx <expectedRevision> <requestId>]
 *   .rbank search <page> <id|name|amount|amount_asc> <categoryId|0> [ctx <expectedRevision> <requestId>] <item name or ID>
 *   .rbank preview deposit all
 *   .rbank preview deposit category <categoryId>
 *   .rbank check recipe <requestId> <itemEntry> <amountPerCraft> [itemEntry amountPerCraft ...]
 *   .rbank deposit all
 *   .rbank deposit category <categoryId>
 *   .rbank deposit item <itemEntry> <amount>
 *   .rbank deposit items <itemEntry> <amount> [itemEntry amount ...]
 *   .rbank withdraw all
 *   .rbank withdraw category <categoryId>
 *   .rbank withdraw item <itemEntry> <one|stack|all> [categoryId] [page]
 *   .rbank withdraw item <itemEntry> exact <amount> [categoryId] [page]
 *   .rbank withdraw needed <itemEntry> <amount> [itemEntry amount ...]
 *
 *
 * The matching addon listens for hidden RBANK:* system protocol lines.
 * Transaction details are emitted as:
 *   RBANK:TX:BEGIN:<deposit|withdraw>:<total>:<itemCount>
 *   RBANK:TX:ITEM:<itemEntry>:<amount>
 *   RBANK:TX:END:<deposit|withdraw>:<total>:<itemCount>
 * Deposit preview is emitted as:
 *   RBANK:PREVIEW:BEGIN:<all|category>:<categoryId>:<total>:<itemCount>
 *   RBANK:PREVIEW:ITEM:<itemEntry>:<amount>
 *   RBANK:PREVIEW:END:<all|category>:<categoryId>:<total>:<itemCount>
 * Recipe bank-count checks are emitted as:
 *   RBANK:CHECK:BEGIN:<requestId>:<itemCount>
 *   RBANK:CHECK:ITEM:<itemEntry>:<storedAmount>
 *   RBANK:CHECK:END:<requestId>:<itemCount>
 * Paged results reuse RBANK:ITEM rows. Protocol v2 appends the resolved
 * storage-owner revision, request ID, and version marker:
 *   RBANK:BEGIN:ROOT:<accountWide>:<revision>:<requestId>:2
 *   RBANK:BEGIN:CATEGORY:<categoryId>:<page>:<pages>:<typeCount>:<amount>:<sort>:<pageSize>:<revision>:<requestId>:2
 *   RBANK:BEGIN:SEARCH:<page>:<pages>:<typeCount>:<amount>:<categoryId>:<sort>:<pageSize>:<revision>:<requestId>:2
 *   RBANK:ITEM:<itemEntry>:<storedAmount>
 *   RBANK:END:<ROOT|CATEGORY|SEARCH>:<revision>:<requestId>
 * A nonzero mismatched expected revision returns:
 *   RBANK:STALE:<requestId>:<currentRevision>
 */

#include "ReagentBankAccount.h"

#include "Bag.h"
#include "Chat.h"
#include "ChatCommand.h"
#include "Config.h"
#include "DatabaseEnv.h"
#include "Item.h"
#include "ItemTemplate.h"
#include "Log.h"
#include "ObjectAccessor.h"
#include "ObjectMgr.h"
#include "Player.h"
#include "LevelingChallengeMgr.h"
#include "ScriptMgr.h"
#include "StringFormat.h"
#include "WorldSession.h"

#include <algorithm>
#include <array>
#include <cerrno>
#include <cctype>
#include <cstdlib>
#include <limits>
#include <map>
#include <mutex>
#include <sstream>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <utility>
#include <vector>

uint32 g_reagentBankMaxItemsPerPage = DEFAULT_REAGENT_BANK_ITEMS_PER_PAGE;
bool g_accountWideReagentBank = false;
bool g_reagentBankEnabled = true;
bool g_reagentBankAutoMigrate = true;

static bool g_reagentBankStorageReady = false;
static bool g_reagentBankSharingEnabled = false;
static bool g_reagentBankEmptyOnStartup = false;
static std::unordered_set<uint32> g_reagentBankDepositExclusions;
static std::unordered_map<uint32, uint32> g_shareOwnerByKey;
static std::unordered_map<uint64, uint32> g_storageRevisionByOwner;
static uint32 g_storageRevisionSequence = 0;
// Chat commands may be processed by sessions on different map update threads.
// Storage mutations use read/modify/write snapshots and share routing is cached,
// so serialize every module entry point that can observe or change either one.
static std::mutex g_reagentBankMutex;

using Acore::ChatCommands::ChatCommandTable;
using Acore::ChatCommands::Console;

namespace ReagentBank
{
    struct CategoryInfo
    {
        uint32 SubClass;
        char const* Name;
        uint32 SampleItem;
    };

    static constexpr std::array<CategoryInfo, 15> Categories =
    { {
        { ITEM_SUBCLASS_CLOTH,              "Cloth",             2589  },
        { ITEM_SUBCLASS_MEAT,               "Meat",              12208 },
        { ITEM_SUBCLASS_METAL_STONE,        "Metal & Stone",     2772  },
        { ITEM_SUBCLASS_ENCHANTING,         "Enchanting",        10940 },
        { ITEM_SUBCLASS_ELEMENTAL,          "Elemental",         7068  },
        { ITEM_SUBCLASS_PARTS,              "Parts",             4359  },
        { ITEM_SUBCLASS_TRADE_GOODS_OTHER,  "Other Trade Goods", 2604  },
        { ITEM_SUBCLASS_HERB,               "Herb",              2453  },
        { ITEM_SUBCLASS_LEATHER,            "Leather",           2318  },
        { ITEM_SUBCLASS_JEWELCRAFTING,      "Jewelcrafting",     1206  },
        { ITEM_SUBCLASS_EXPLOSIVES,         "Explosives",        4358  },
        { ITEM_SUBCLASS_DEVICES,            "Devices",           4388  },
        { ITEM_SUBCLASS_MATERIAL,           "Nether Material",   23572 },
        { ITEM_SUBCLASS_ARMOR_ENCHANTMENT,  "Armor Vellum",      38682 },
        { ITEM_SUBCLASS_WEAPON_ENCHANTMENT, "Weapon Vellum",     39349 }
    } };

    struct StoredItem
    {
        uint32 ItemEntry = 0;
        uint32 ItemSubclass = 0;
        uint32 Amount = 0;
    };

    enum class WithdrawMode : uint8
    {
        One,
        Stack,
        All
    };

    enum class SortMode : uint8
    {
        Id,
        Name,
        AmountDesc,
        AmountAsc
    };

    static constexpr uint32 MAX_REAGENT_BANK_STORED_AMOUNT = std::numeric_limits<uint32>::max();
    static constexpr std::size_t MAX_REAGENT_BANK_ITEM_AMOUNT_PAIRS = 80;

    using ItemAmountMap = std::map<uint32, uint32>;

    static std::string ToLower(std::string value)
    {
        for (char& c : value)
            c = char(std::tolower(static_cast<unsigned char>(c)));

        return value;
    }

    static std::vector<std::string> Tokenize(char const* args)
    {
        std::vector<std::string> tokens;

        if (!args)
            return tokens;

        std::istringstream stream(args);
        std::string token;
        while (stream >> token)
            tokens.push_back(token);

        return tokens;
    }

    static bool TryParseUInt32(std::string const& text, uint32& value)
    {
        value = 0;

        if (text.empty())
            return false;

        for (char c : text)
            if (!std::isdigit(static_cast<unsigned char>(c)))
                return false;

        errno = 0;
        char* end = nullptr;
        unsigned long long parsed = std::strtoull(text.c_str(), &end, 10);
        if (errno == ERANGE || !end || *end != '\0' || parsed > std::numeric_limits<uint32>::max())
            return false;

        value = uint32(parsed);
        return true;
    }

    static bool AddAmountChecked(uint32 current, uint32 add, uint32& out)
    {
        if (add > MAX_REAGENT_BANK_STORED_AMOUNT - current)
            return false;

        out = current + add;
        return true;
    }

    static bool AddToItemAmountMapChecked(ItemAmountMap& map, uint32 itemEntry, uint32 amount)
    {
        if (!itemEntry || !amount)
            return false;

        uint32 updated = 0;
        if (!AddAmountChecked(map[itemEntry], amount, updated))
            return false;

        map[itemEntry] = updated;
        return true;
    }

    static uint64 SumItemAmountMap(ItemAmountMap const& items)
    {
        uint64 total = 0;
        for (std::pair<uint32 const, uint32> const& item : items)
            total += item.second;

        return total;
    }

    static std::string SanitizeProtocolText(std::string text)
    {
        for (char& c : text)
            if (c == '\r' || c == '\n')
                c = ' ';

        return text;
    }

    static char const* SortModeToString(SortMode mode)
    {
        switch (mode)
        {
        case SortMode::Name:       return "name";
        case SortMode::AmountDesc: return "amount";
        case SortMode::AmountAsc:  return "amount_asc";
        case SortMode::Id:
        default:                   return "id";
        }
    }

    static SortMode ParseSortMode(std::string const& text)
    {
        std::string lower = ToLower(text);

        if (lower == "name" || lower == "alpha" || lower == "alphabetical")
            return SortMode::Name;

        if (lower == "amount" || lower == "amount_desc" || lower == "count" || lower == "count_desc")
            return SortMode::AmountDesc;

        if (lower == "amount_asc" || lower == "count_asc")
            return SortMode::AmountAsc;

        return SortMode::Id;
    }

    static bool StoredItemLess(StoredItem const& left, StoredItem const& right, SortMode sortMode)
    {
        if (sortMode == SortMode::AmountDesc)
        {
            if (left.Amount != right.Amount)
                return left.Amount > right.Amount;
        }
        else if (sortMode == SortMode::AmountAsc)
        {
            if (left.Amount != right.Amount)
                return left.Amount < right.Amount;
        }
        else if (sortMode == SortMode::Name)
        {
            ItemTemplate const* leftProto = sObjectMgr->GetItemTemplate(left.ItemEntry);
            ItemTemplate const* rightProto = sObjectMgr->GetItemTemplate(right.ItemEntry);

            std::string const leftName = leftProto ? leftProto->Name1 : "";
            std::string const rightName = rightProto ? rightProto->Name1 : "";
            if (leftName != rightName)
                return leftName < rightName;
        }

        return left.ItemEntry < right.ItemEntry;
    }

    static bool TryParseItemAmountPairs(std::vector<std::string> const& tokens, std::size_t startIndex, std::vector<std::pair<uint32, uint32>>& pairs)
    {
        pairs.clear();

        if (startIndex >= tokens.size())
            return false;

        std::size_t const tokenCount = tokens.size() - startIndex;
        if ((tokenCount % 2) != 0)
            return false;

        std::size_t const pairCount = tokenCount / 2;
        if (pairCount == 0 || pairCount > MAX_REAGENT_BANK_ITEM_AMOUNT_PAIRS)
            return false;

        ItemAmountMap aggregated;
        for (std::size_t index = startIndex; index < tokens.size(); index += 2)
        {
            uint32 itemEntry = 0;
            uint32 amount = 0;

            if (!TryParseUInt32(tokens[index], itemEntry) || !TryParseUInt32(tokens[index + 1], amount))
                return false;

            if (!itemEntry || !amount)
                return false;

            if (!AddToItemAmountMapChecked(aggregated, itemEntry, amount))
                return false;
        }

        for (std::pair<uint32 const, uint32> const& pair : aggregated)
            pairs.emplace_back(pair.first, pair.second);

        return !pairs.empty();
    }

    static bool IsCategory(uint32 itemSubclass)
    {
        for (CategoryInfo const& category : Categories)
            if (category.SubClass == itemSubclass)
                return true;

        return false;
    }

    static CategoryInfo const* GetCategory(uint32 itemSubclass)
    {
        for (CategoryInfo const& category : Categories)
            if (category.SubClass == itemSubclass)
                return &category;

        return nullptr;
    }

    static uint32 GetPageSize()
    {
        if (g_reagentBankMaxItemsPerPage == 0)
            return DEFAULT_REAGENT_BANK_ITEMS_PER_PAGE;

        return std::min<uint32>(g_reagentBankMaxItemsPerPage, MAX_REAGENT_BANK_ITEMS_PER_PAGE);
    }

    static void GetStorageKeys(Player const* player, uint32& accountKey, uint32& guidKey)
    {
        if (g_accountWideReagentBank)
        {
            uint32 const accountId = player->GetSession()->GetAccountId();
            auto const it = g_shareOwnerByKey.find(accountId);
            accountKey = it != g_shareOwnerByKey.end() ? it->second : accountId;
            guidKey = 0;
        }
        else
        {
            accountKey = 0;
            guidKey = uint32(player->GetGUID().GetCounter());
            auto const it = g_shareOwnerByKey.find(guidKey);
            if (it != g_shareOwnerByKey.end())
                guidKey = it->second;
        }
    }

    static uint64 GetStorageOwnerIdentity(uint32 accountKey, uint32 guidKey)
    {
        return (uint64(accountKey) << 32) | uint64(guidKey);
    }

    static uint32 NextStorageRevision()
    {
        ++g_storageRevisionSequence;
        if (!g_storageRevisionSequence)
        {
            // Revision zero means "no expectation" on the wire. A wrap is
            // extraordinarily unlikely, but clearing old tokens keeps zero
            // reserved and prevents an ancient client token from matching.
            g_storageRevisionByOwner.clear();
            g_storageRevisionSequence = 1;
        }

        return g_storageRevisionSequence;
    }

    static uint32 GetStorageRevision(uint32 accountKey, uint32 guidKey)
    {
        uint64 const identity = GetStorageOwnerIdentity(accountKey, guidKey);
        auto const existing = g_storageRevisionByOwner.find(identity);
        if (existing != g_storageRevisionByOwner.end())
            return existing->second;

        uint32 const revision = NextStorageRevision();
        g_storageRevisionByOwner.emplace(identity, revision);
        return revision;
    }

    static uint32 GetStorageRevision(Player const* player)
    {
        uint32 accountKey = 0;
        uint32 guidKey = 0;
        GetStorageKeys(player, accountKey, guidKey);
        return GetStorageRevision(accountKey, guidKey);
    }

    static void TouchStorageRevision(uint32 accountKey, uint32 guidKey)
    {
        g_storageRevisionByOwner[GetStorageOwnerIdentity(accountKey, guidKey)] = NextStorageRevision();
    }

    static void TouchStorageRevision(Player const* player)
    {
        uint32 accountKey = 0;
        uint32 guidKey = 0;
        GetStorageKeys(player, accountKey, guidKey);
        TouchStorageRevision(accountKey, guidKey);
    }

    static char const* GetDesiredStorageModeName()
    {
        return g_accountWideReagentBank ? "account" : "character";
    }

    static void LoadConfig()
    {
        g_reagentBankEnabled = sConfigMgr->GetOption<bool>("ReagentBankAccount.Enable", true);
        g_accountWideReagentBank = sConfigMgr->GetOption<bool>("ReagentBankAccount.AccountWide", false);
        g_reagentBankMaxItemsPerPage = sConfigMgr->GetOption<uint32>("ReagentBankAccount.MaxItemsPerPage", DEFAULT_REAGENT_BANK_ITEMS_PER_PAGE);
        g_reagentBankAutoMigrate = sConfigMgr->GetOption<bool>("ReagentBankAccount.AutoMigrate", true);
        g_reagentBankSharingEnabled = sConfigMgr->GetOption<bool>("ReagentBankAccount.EnableSharing", false);
        g_reagentBankEmptyOnStartup = sConfigMgr->GetOption<bool>("ReagentBankAccount.EmptyOnStartup", false);

        if (g_reagentBankMaxItemsPerPage == 0)
            g_reagentBankMaxItemsPerPage = DEFAULT_REAGENT_BANK_ITEMS_PER_PAGE;

        if (g_reagentBankMaxItemsPerPage > MAX_REAGENT_BANK_ITEMS_PER_PAGE)
        {
            LOG_WARN("module", "ReagentBankAccount.MaxItemsPerPage={} exceeds the bundled addon's {} visible rows; clamping it to {}.",
                g_reagentBankMaxItemsPerPage, MAX_REAGENT_BANK_ITEMS_PER_PAGE, MAX_REAGENT_BANK_ITEMS_PER_PAGE);
            g_reagentBankMaxItemsPerPage = MAX_REAGENT_BANK_ITEMS_PER_PAGE;
        }
    }

    static bool QueryUInt64(char const* sql, uint64& value)
    {
        value = 0;
        QueryResult result = CharacterDatabase.Query(sql);
        if (!result)
        {
            LOG_ERROR("module", "ReagentBankAccount: required character-database count query failed; storage remains unavailable.");
            return false;
        }

        value = (*result)[0].Get<uint64>();
        return true;
    }

    static bool EmptyBanksOnStartup()
    {
        if (!g_reagentBankEmptyOnStartup)
        {
            LOG_INFO("module", "ReagentBankAccount: startup emptying disabled; stored items retained.");
            return true;
        }

        auto* totals = CharacterDatabase.GetPreparedStatement(CHAR_SEL_REAGENT_BANK_TOTALS);
        PreparedQueryResult before = CharacterDatabase.Query(totals);
        if (!before)
        {
            LOG_ERROR("module", "ReagentBankAccount: startup emptying aborted; could not read stored item totals.");
            return false;
        }
        uint64 const rows = before->Fetch()[0].Get<uint64>();
        uint64 const amount = before->Fetch()[1].Get<uint64>();
        auto trans = CharacterDatabase.BeginTransaction();
        trans->Append(CharacterDatabase.GetPreparedStatement(CHAR_DEL_ALL_REAGENT_BANK_ITEMS));
        CharacterDatabase.DirectCommitTransaction(trans);
        PreparedQueryResult after = CharacterDatabase.Query(
            CharacterDatabase.GetPreparedStatement(CHAR_SEL_REAGENT_BANK_TOTALS));
        if (!after || after->Fetch()[0].Get<uint64>() != 0)
        {
            LOG_ERROR("module", "ReagentBankAccount: startup emptying could not be verified; storage unavailable.");
            return false;
        }
        g_storageRevisionByOwner.clear();
        g_storageRevisionSequence = 0;
        LOG_WARN("module", "ReagentBankAccount: emptied {} stored rows ({} items) at startup. "
            "Set ReagentBankAccount.EmptyOnStartup=0 before the next restart to retain future deposits.", rows, amount);
        return true;
    }

    static void EnsureStorageTables()
    {
        CharacterDatabase.DirectExecute(
            "CREATE TABLE IF NOT EXISTS `mod_reagent_bank_account` ("
            "`account_id` INT UNSIGNED NOT NULL DEFAULT 0,"
            "`guid` INT UNSIGNED NOT NULL DEFAULT 0,"
            "`item_entry` INT UNSIGNED NOT NULL,"
            "`item_subclass` INT UNSIGNED NOT NULL,"
            "`amount` INT UNSIGNED NOT NULL DEFAULT 0,"
            "PRIMARY KEY (`account_id`, `guid`, `item_entry`),"
            "KEY `idx_mod_reagent_bank_owner_subclass` (`account_id`, `guid`, `item_subclass`)"
            ") ENGINE=InnoDB DEFAULT CHARSET=utf8mb4");

        CharacterDatabase.DirectExecute(
            "CREATE TABLE IF NOT EXISTS `mod_reagent_bank_account_meta` ("
            "`setting` VARCHAR(64) NOT NULL,"
            "`value` VARCHAR(64) NOT NULL,"
            "`updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,"
            "PRIMARY KEY (`setting`)"
            ") ENGINE=InnoDB DEFAULT CHARSET=utf8mb4");

        WorldDatabase.DirectExecute(
            "CREATE TABLE IF NOT EXISTS `mod_reagent_bank_account_deposit_exclusions_zz_custom` ("
            "`item_entry` INT UNSIGNED NOT NULL,"
            "`comment` VARCHAR(255) NULL DEFAULT NULL,"
            "PRIMARY KEY (`item_entry`)"
            ") ENGINE=InnoDB DEFAULT CHARSET=utf8mb4");

        CharacterDatabase.DirectExecute(
            "CREATE TABLE IF NOT EXISTS `mod_reagent_bank_share_members` ("
            "`member_key` INT UNSIGNED NOT NULL,"
            "`owner_key`  INT UNSIGNED NOT NULL,"
            "`joined_at`  TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,"
            "PRIMARY KEY (`member_key`),"
            "KEY `idx_mod_reagent_bank_share_owner` (`owner_key`, `joined_at`)"
            ") ENGINE=InnoDB DEFAULT CHARSET=utf8mb4");

        CharacterDatabase.DirectExecute(
            "CREATE TABLE IF NOT EXISTS `mod_reagent_bank_share_invites` ("
            "`inviter_key` INT UNSIGNED NOT NULL,"
            "`invitee_key` INT UNSIGNED NOT NULL,"
            "`created_at`  TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,"
            "PRIMARY KEY (`invitee_key`)"
            ") ENGINE=InnoDB DEFAULT CHARSET=utf8mb4");

        // One-time column rename for installs created before dual-mode (AccountWide=0/1) support
        QueryResult oldMemberCol = CharacterDatabase.Query(
            "SELECT COUNT(*) FROM information_schema.COLUMNS "
            "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'mod_reagent_bank_share_members' "
            "AND COLUMN_NAME = 'member_account_id'");

        if (oldMemberCol && (*oldMemberCol)[0].Get<uint64>() > 0)
        {
            CharacterDatabase.DirectExecute(
                "ALTER TABLE `mod_reagent_bank_share_members` "
                "CHANGE COLUMN `member_account_id` `member_key` INT UNSIGNED NOT NULL, "
                "CHANGE COLUMN `owner_account_id`  `owner_key`  INT UNSIGNED NOT NULL");

            LOG_INFO("module", "ReagentBankAccount: migrated share-member columns to generic key names.");
        }

        QueryResult oldInviteCol = CharacterDatabase.Query(
            "SELECT COUNT(*) FROM information_schema.COLUMNS "
            "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'mod_reagent_bank_share_invites' "
            "AND COLUMN_NAME = 'inviter_account_id'");

        if (oldInviteCol && (*oldInviteCol)[0].Get<uint64>() > 0)
        {
            CharacterDatabase.DirectExecute(
                "ALTER TABLE `mod_reagent_bank_share_invites` "
                "CHANGE COLUMN `inviter_account_id` `inviter_key` INT UNSIGNED NOT NULL, "
                "CHANGE COLUMN `invitee_account_id` `invitee_key` INT UNSIGNED NOT NULL");

            LOG_INFO("module", "ReagentBankAccount: migrated share-invite columns to generic key names.");
        }

        auto ensureIndex = [](char const* tableName, char const* indexName, char const* expectedColumns, char const* indexColumns)
        {
            QueryResult namedIndex = CharacterDatabase.Query(
                "SELECT GROUP_CONCAT(COLUMN_NAME ORDER BY SEQ_IN_INDEX) "
                "FROM information_schema.STATISTICS "
                "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = '{}' AND INDEX_NAME = '{}' "
                "GROUP BY INDEX_NAME",
                tableName, indexName);

            if (namedIndex && (*namedIndex)[0].Get<std::string>() == expectedColumns)
                return;

            if (namedIndex)
            {
                CharacterDatabase.DirectExecute(
                    "ALTER TABLE `{}` DROP INDEX `{}`",
                    tableName, indexName);
                LOG_WARN("module", "ReagentBankAccount: replaced stale index {}.{} whose columns did not match {}.",
                    tableName, indexName, expectedColumns);
            }

            // Reuse an equivalent administrator-defined index instead of
            // adding a duplicate under the module's preferred name.
            QueryResult equivalentIndex = CharacterDatabase.Query(
                "SELECT grouped.INDEX_NAME FROM ("
                "SELECT INDEX_NAME, GROUP_CONCAT(COLUMN_NAME ORDER BY SEQ_IN_INDEX) AS column_list "
                "FROM information_schema.STATISTICS "
                "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = '{}' AND INDEX_NAME <> 'PRIMARY' "
                "GROUP BY INDEX_NAME) grouped "
                "WHERE grouped.column_list = '{}' LIMIT 1",
                tableName, expectedColumns);

            if (equivalentIndex)
            {
                LOG_INFO("module", "ReagentBankAccount: using equivalent index {}.{} for columns {}.",
                    tableName, (*equivalentIndex)[0].Get<std::string>(), expectedColumns);
                return;
            }

            CharacterDatabase.DirectExecute(
                "ALTER TABLE `{}` ADD INDEX `{}` ({})",
                tableName, indexName, indexColumns);
        };

        ensureIndex(
            "mod_reagent_bank_account",
            "idx_mod_reagent_bank_owner_subclass",
            "account_id,guid,item_subclass",
            "`account_id`, `guid`, `item_subclass`");
        ensureIndex(
            "mod_reagent_bank_share_members",
            "idx_mod_reagent_bank_share_owner",
            "owner_key,joined_at",
            "`owner_key`, `joined_at`");
    }

    static bool LoadDepositExclusions()
    {
        g_reagentBankDepositExclusions.clear();

        QueryResult result = WorldDatabase.Query(
            "SELECT `item_entry` FROM `mod_reagent_bank_account_deposit_exclusions_zz_custom`");

        if (!result)
        {
            QueryResult countResult = WorldDatabase.Query(
                "SELECT COUNT(*) FROM `mod_reagent_bank_account_deposit_exclusions_zz_custom`");
            if (!countResult || (*countResult)[0].Get<uint64>() != 0)
            {
                LOG_ERROR("module", "ReagentBankAccount: deposit exclusions could not be loaded completely; storage remains unavailable.");
                return false;
            }

            LOG_INFO("module", "ReagentBankAccount: loaded 0 reagent bank deposit exclusion item(s).");
            return true;
        }

        do
        {
            if (uint32 itemEntry = (*result)[0].Get<uint32>())
                g_reagentBankDepositExclusions.insert(itemEntry);
        } while (result->NextRow());

        LOG_INFO("module", "ReagentBankAccount: loaded {} reagent bank deposit exclusion item(s).", g_reagentBankDepositExclusions.size());
        return true;
    }

    static bool IsDepositExcluded(uint32 itemEntry)
    {
        return itemEntry && g_reagentBankDepositExclusions.contains(itemEntry);
    }

    static bool IsValidCharacterName(std::string const& name)
    {
        if (name.empty() || name.size() > 12)
            return false;

        for (char c : name)
            if (!std::isalpha(static_cast<unsigned char>(c)))
                return false;

        return true;
    }

    static std::string NormalizeCharacterName(std::string name)
    {
        if (!name.empty())
        {
            name[0] = char(std::toupper(static_cast<unsigned char>(name[0])));
            for (std::size_t i = 1; i < name.size(); ++i)
                name[i] = char(std::tolower(static_cast<unsigned char>(name[i])));
        }

        return name;
    }

    static std::string GetAccountDisplayName(uint32 accountId)
    {
        QueryResult result = CharacterDatabase.Query(
            "SELECT name FROM characters WHERE account = {} ORDER BY guid ASC LIMIT 1",
            accountId);

        if (!result)
            return "";

        return (*result)[0].Get<std::string>();
    }

    // Returns the key used to identify a player's share slot.
    // AccountWide=1: account_id (all chars on the account share one bank)
    // AccountWide=0: character guid (each character has their own bank)
    static uint32 GetShareKey(Player const* player)
    {
        return g_accountWideReagentBank
            ? player->GetSession()->GetAccountId()
            : uint32(player->GetGUID().GetCounter());
    }

    static std::string GetDisplayNameByKey(uint32 key)
    {
        if (g_accountWideReagentBank)
            return GetAccountDisplayName(key);

        QueryResult r = CharacterDatabase.Query(
            "SELECT name FROM characters WHERE guid = {}", key);

        if (!r)
            return "";

        return (*r)[0].Get<std::string>();
    }

    static bool ValidateExistingAccountKeys(std::unordered_set<uint32> const& accountKeys, char const* context)
    {
        if (accountKeys.empty())
            return true;

        static constexpr std::size_t ACCOUNT_VALIDATION_BATCH_SIZE = 250;
        uint64 validAccountCount = 0;
        std::ostringstream keyList;
        std::size_t keysInBatch = 0;

        auto validateBatch = [&]() -> bool
        {
            QueryResult result = LoginDatabase.Query(
                "SELECT COUNT(*) FROM account WHERE id IN ({})",
                keyList.str());
            if (!result)
            {
                LOG_ERROR("module", "ReagentBankAccount: failed to validate {} account keys; storage remains unavailable.", context);
                return false;
            }

            validAccountCount += (*result)[0].Get<uint64>();
            keyList.str("");
            keyList.clear();
            keysInBatch = 0;
            return true;
        };

        for (uint32 accountKey : accountKeys)
        {
            if (keysInBatch)
                keyList << ',';
            keyList << accountKey;
            ++keysInBatch;

            if (keysInBatch == ACCOUNT_VALIDATION_BATCH_SIZE && !validateBatch())
                return false;
        }

        if (keysInBatch && !validateBatch())
            return false;

        if (validAccountCount != accountKeys.size())
        {
            LOG_ERROR("module", "ReagentBankAccount: {} of {} distinct {} account key(s) no longer exist. "
                "Storage remains unavailable so balances cannot be silently routed away.",
                accountKeys.size() - std::size_t(validAccountCount), accountKeys.size(), context);
            return false;
        }

        return true;
    }

    static bool LoadShareMembers()
    {
        g_shareOwnerByKey.clear();
        // Config reloads and repaired share chains can change which physical
        // owner a key resolves to. Force fresh revision tokens for all views.
        g_storageRevisionByOwner.clear();

        if (!g_accountWideReagentBank)
        {
            QueryResult missingKeys = CharacterDatabase.Query(
                "SELECT COUNT(*) FROM mod_reagent_bank_share_members sm "
                "LEFT JOIN characters member_owner ON member_owner.guid = sm.member_key "
                "LEFT JOIN characters bank_owner ON bank_owner.guid = sm.owner_key "
                "WHERE member_owner.guid IS NULL OR bank_owner.guid IS NULL");

            if (!missingKeys)
            {
                LOG_ERROR("module", "ReagentBankAccount: failed to validate share-member character keys; storage remains unavailable.");
                return false;
            }

            uint64 const missingKeyRows = (*missingKeys)[0].Get<uint64>();
            if (missingKeyRows)
            {
                LOG_ERROR("module", "ReagentBankAccount: {} share-member row(s) reference a missing character owner. "
                    "Storage remains unavailable so merged balances cannot be silently routed away; reconcile those rows before restarting.",
                    missingKeyRows);
                return false;
            }
        }

        QueryResult result = CharacterDatabase.Query(
            "SELECT member_key, owner_key FROM mod_reagent_bank_share_members");

        if (!result)
        {
            uint64 rowCount = 0;
            if (!QueryUInt64("SELECT COUNT(*) FROM mod_reagent_bank_share_members", rowCount))
                return false;

            if (rowCount)
            {
                LOG_ERROR("module", "ReagentBankAccount: share-member rows exist but could not be loaded; storage remains unavailable.");
                return false;
            }

            return true;
        }

        std::unordered_map<uint32, uint32> rawOwners;
        uint32 invalidRows = 0;
        do
        {
            uint32 const member = (*result)[0].Get<uint32>();
            uint32 const owner  = (*result)[1].Get<uint32>();

            if (member && owner && member != owner)
                rawOwners[member] = owner;
            else
                ++invalidRows;
        } while (result->NextRow());

        if (g_accountWideReagentBank)
        {
            std::unordered_set<uint32> accountKeys;
            for (auto const& pair : rawOwners)
            {
                accountKeys.insert(pair.first);
                accountKeys.insert(pair.second);
            }

            if (!ValidateExistingAccountKeys(accountKeys, "share-member"))
                return false;
        }

        std::unordered_map<uint32, uint32> resolvedOwners;
        uint32 flattenedRows = 0;
        for (auto const& pair : rawOwners)
        {
            uint32 const member = pair.first;
            uint32 owner = member;
            std::unordered_set<uint32> visited;

            while (true)
            {
                auto const ownerItr = rawOwners.find(owner);
                if (ownerItr == rawOwners.end())
                    break;

                if (!visited.insert(owner).second)
                {
                    LOG_ERROR("module", "ReagentBankAccount: share-membership cycle detected while resolving key {}. "
                        "Storage remains unavailable to prevent routing members to a stale or ambiguous bank.", member);
                    g_shareOwnerByKey.clear();
                    return false;
                }

                owner = ownerItr->second;
            }

            resolvedOwners[member] = owner;
            if (owner != pair.second)
                ++flattenedRows;
        }

        if (invalidRows || flattenedRows)
        {
            auto trans = CharacterDatabase.BeginTransaction();
            if (invalidRows)
            {
                trans->Append(
                    "DELETE FROM mod_reagent_bank_share_members "
                    "WHERE member_key = 0 OR owner_key = 0 OR member_key = owner_key");
            }

            for (auto const& pair : resolvedOwners)
            {
                auto const rawItr = rawOwners.find(pair.first);
                if (rawItr != rawOwners.end() && rawItr->second != pair.second)
                {
                    trans->Append(
                        "UPDATE mod_reagent_bank_share_members SET owner_key = {} WHERE member_key = {}",
                        pair.second, pair.first);
                }
            }
            CharacterDatabase.DirectCommitTransaction(trans);
        }

        g_shareOwnerByKey = std::move(resolvedOwners);
        if (!g_shareOwnerByKey.empty() || invalidRows || flattenedRows)
        {
            LOG_INFO("module", "ReagentBankAccount: loaded {} share member(s), removed {} invalid row(s), and flattened {} stale chain(s).",
                g_shareOwnerByKey.size(), invalidRows, flattenedRows);
        }
        return true;
    }

    static std::string GetStoredStorageMode()
    {
        QueryResult result = CharacterDatabase.Query(
            "SELECT `value` FROM `mod_reagent_bank_account_meta` WHERE `setting` = 'storage_mode'");

        if (!result)
            return "";

        return (*result)[0].Get<std::string>();
    }

    static void SetStoredStorageMode()
    {
        CharacterDatabase.DirectExecute(
            "INSERT INTO `mod_reagent_bank_account_meta` (`setting`, `value`) "
            "VALUES ('storage_mode', '{}') "
            "ON DUPLICATE KEY UPDATE `value` = VALUES(`value`)",
            GetDesiredStorageModeName());
    }

    static bool CharacterToAccountMigrationWouldOverflow(bool& wouldOverflow)
    {
        wouldOverflow = true;
        QueryResult result = CharacterDatabase.Query(
            "SELECT COUNT(*) FROM ("
            "SELECT c.`account`, r.`item_entry` "
            "FROM `mod_reagent_bank_account` r "
            "INNER JOIN `characters` c ON c.`guid` = r.`guid` "
            "LEFT JOIN `mod_reagent_bank_account` t "
            "ON t.`account_id` = c.`account` AND t.`guid` = 0 AND t.`item_entry` = r.`item_entry` "
            "WHERE r.`account_id` = 0 AND r.`guid` <> 0 "
            "GROUP BY c.`account`, r.`item_entry`, t.`amount` "
            "HAVING COALESCE(t.`amount`, 0) + SUM(r.`amount`) > 4294967295"
            ") overflow_rows");

        if (!result)
        {
            LOG_ERROR("module", "ReagentBankAccount: failed to preflight character-to-account migration overflow; storage remains unavailable.");
            return false;
        }

        wouldOverflow = (*result)[0].Get<uint64>() != 0;
        return true;
    }

    static bool AccountToCharacterMigrationWouldOverflow(bool& wouldOverflow)
    {
        wouldOverflow = true;
        QueryResult result = CharacterDatabase.Query(
            "SELECT COUNT(*) "
            "FROM `mod_reagent_bank_account` r "
            "INNER JOIN (SELECT `account`, MIN(`guid`) AS `owner_guid` FROM `characters` GROUP BY `account`) owner "
            "ON owner.`account` = r.`account_id` "
            "INNER JOIN `mod_reagent_bank_account` t "
            "ON t.`account_id` = 0 AND t.`guid` = owner.`owner_guid` AND t.`item_entry` = r.`item_entry` "
            "WHERE r.`account_id` <> 0 AND r.`guid` = 0 "
            "AND CAST(r.`amount` AS DECIMAL(20, 0)) + CAST(t.`amount` AS DECIMAL(20, 0)) > 4294967295");

        if (!result)
        {
            LOG_ERROR("module", "ReagentBankAccount: failed to preflight account-to-character migration overflow; storage remains unavailable.");
            return false;
        }

        wouldOverflow = (*result)[0].Get<uint64>() != 0;
        return true;
    }

    static bool MigrateCharacterRowsToAccountRows()
    {
        uint64 sourceRows = 0;
        if (!QueryUInt64(
            "SELECT COUNT(*) FROM `mod_reagent_bank_account` WHERE `account_id` = 0 AND `guid` <> 0",
            sourceRows))
            return false;

        if (!sourceRows)
            return true;

        uint64 orphanRows = 0;
        if (!QueryUInt64(
            "SELECT COUNT(*) "
            "FROM `mod_reagent_bank_account` r "
            "LEFT JOIN `characters` c ON c.`guid` = r.`guid` "
            "WHERE r.`account_id` = 0 AND r.`guid` <> 0 AND c.`guid` IS NULL",
            orphanRows))
            return false;

        if (orphanRows)
        {
            LOG_ERROR("module", "ReagentBankAccount: cannot migrate to account storage because {} character-scoped row(s) have no matching characters.guid. "
                "Storage remains unavailable so those rows cannot become silently hidden.", orphanRows);
            return false;
        }

        bool wouldOverflow = false;
        if (!CharacterToAccountMigrationWouldOverflow(wouldOverflow))
            return false;

        if (wouldOverflow)
        {
            LOG_ERROR("module", "ReagentBankAccount: cannot migrate to account storage because at least one merged item would exceed the uint32 storage cap. "
                "Withdraw or reconcile the affected balance before retrying.");
            return false;
        }

        auto trans = CharacterDatabase.BeginTransaction();

        // Merge every character-scoped row into its owning account, preserving total amounts.
        trans->Append(
            "INSERT INTO `mod_reagent_bank_account` (`account_id`, `guid`, `item_entry`, `item_subclass`, `amount`) "
            "SELECT c.`account`, 0, r.`item_entry`, MIN(r.`item_subclass`), SUM(r.`amount`) "
            "FROM `mod_reagent_bank_account` r "
            "INNER JOIN `characters` c ON c.`guid` = r.`guid` "
            "WHERE r.`account_id` = 0 AND r.`guid` <> 0 "
            "GROUP BY c.`account`, r.`item_entry` "
            "ON DUPLICATE KEY UPDATE "
            "`amount` = `amount` + VALUES(`amount`), "
            "`item_subclass` = VALUES(`item_subclass`)");

        trans->Append(
            "DELETE r "
            "FROM `mod_reagent_bank_account` r "
            "INNER JOIN `characters` c ON c.`guid` = r.`guid` "
            "WHERE r.`account_id` = 0 AND r.`guid` <> 0");

        CharacterDatabase.DirectCommitTransaction(trans);

        LOG_INFO("module", "ReagentBankAccount: migrated {} character-scoped reagent bank row(s) into account-scoped storage.", sourceRows);
        return true;
    }

    static bool MigrateAccountRowsToCharacterRows()
    {
        uint64 sourceRows = 0;
        if (!QueryUInt64(
            "SELECT COUNT(*) FROM `mod_reagent_bank_account` WHERE `account_id` <> 0 AND `guid` = 0",
            sourceRows))
            return false;

        if (!sourceRows)
            return true;

        uint64 orphanRows = 0;
        if (!QueryUInt64(
            "SELECT COUNT(*) "
            "FROM `mod_reagent_bank_account` r "
            "LEFT JOIN (SELECT `account`, MIN(`guid`) AS `owner_guid` FROM `characters` GROUP BY `account`) c "
            "ON c.`account` = r.`account_id` "
            "WHERE r.`account_id` <> 0 AND r.`guid` = 0 AND c.`owner_guid` IS NULL",
            orphanRows))
            return false;

        if (orphanRows)
        {
            LOG_ERROR("module", "ReagentBankAccount: cannot migrate to character storage because {} account-scoped row(s) have no matching characters.account. "
                "Storage remains unavailable so those rows cannot become silently hidden.", orphanRows);
            return false;
        }

        bool wouldOverflow = false;
        if (!AccountToCharacterMigrationWouldOverflow(wouldOverflow))
            return false;

        if (wouldOverflow)
        {
            LOG_ERROR("module", "ReagentBankAccount: cannot migrate to character storage because at least one merged item would exceed the uint32 storage cap. "
                "Withdraw or reconcile the affected balance before retrying.");
            return false;
        }

        auto trans = CharacterDatabase.BeginTransaction();

        // There is no safe way to reconstruct the original character ownership once rows were merged
        // account-wide. Preserve item totals by assigning each account bank to the account's lowest GUID.
        trans->Append(
            "INSERT INTO `mod_reagent_bank_account` (`account_id`, `guid`, `item_entry`, `item_subclass`, `amount`) "
            "SELECT 0, owner.`owner_guid`, r.`item_entry`, r.`item_subclass`, r.`amount` "
            "FROM `mod_reagent_bank_account` r "
            "INNER JOIN (SELECT `account`, MIN(`guid`) AS `owner_guid` FROM `characters` GROUP BY `account`) owner "
            "ON owner.`account` = r.`account_id` "
            "WHERE r.`account_id` <> 0 AND r.`guid` = 0 "
            "ON DUPLICATE KEY UPDATE "
            "`amount` = `amount` + VALUES(`amount`), "
            "`item_subclass` = VALUES(`item_subclass`)");

        trans->Append(
            "DELETE FROM `mod_reagent_bank_account` "
            "WHERE `account_id` <> 0 AND `guid` = 0 "
            "AND `account_id` IN (SELECT DISTINCT `account` FROM `characters`)");

        CharacterDatabase.DirectCommitTransaction(trans);

        LOG_INFO("module", "ReagentBankAccount: migrated {} account-scoped reagent bank row(s) into character-scoped storage.", sourceRows);
        return true;
    }

    static bool EnsureStorageModeMatchesConfig()
    {
        EnsureStorageTables();
        CharacterDatabase.DirectExecute("DELETE FROM `mod_reagent_bank_account` WHERE `amount` = 0");

        uint64 malformedOwnerRows = 0;
        if (!QueryUInt64(
            "SELECT COUNT(*) FROM `mod_reagent_bank_account` "
            "WHERE (`account_id` = 0 AND `guid` = 0) OR (`account_id` <> 0 AND `guid` <> 0)",
            malformedOwnerRows))
            return false;
        if (malformedOwnerRows)
        {
            LOG_ERROR("module", "ReagentBankAccount: found {} stored row(s) with ambiguous owner keys. "
                "Storage remains unavailable until each row has exactly one nonzero account_id or guid.", malformedOwnerRows);
            return false;
        }

        std::string storedMode = GetStoredStorageMode();
        std::string desiredMode = GetDesiredStorageModeName();

        if (!storedMode.empty() && storedMode != "account" && storedMode != "character")
        {
            LOG_ERROR("module", "ReagentBankAccount: persisted storage_mode '{}' is invalid. "
                "Storage remains unavailable until it is corrected to 'account' or 'character'.", storedMode);
            return false;
        }

        uint64 characterRows = 0;
        uint64 accountRows = 0;
        if (!QueryUInt64(
                "SELECT COUNT(*) FROM `mod_reagent_bank_account` WHERE `account_id` = 0 AND `guid` <> 0",
                characterRows) ||
            !QueryUInt64(
                "SELECT COUNT(*) FROM `mod_reagent_bank_account` WHERE `account_id` <> 0 AND `guid` = 0",
                accountRows))
            return false;

        bool const hasCharacterRows = characterRows != 0;
        bool const hasAccountRows = accountRows != 0;

        if (desiredMode == "account" && hasAccountRows)
        {
            QueryResult accountOwners = CharacterDatabase.Query(
                "SELECT DISTINCT account_id FROM mod_reagent_bank_account "
                "WHERE account_id <> 0 AND guid = 0");
            if (!accountOwners)
            {
                LOG_ERROR("module", "ReagentBankAccount: account-scoped rows exist but their owner keys could not be loaded; storage remains unavailable.");
                return false;
            }

            std::unordered_set<uint32> accountKeys;
            do
            {
                accountKeys.insert((*accountOwners)[0].Get<uint32>());
            } while (accountOwners->NextRow());

            if (!ValidateExistingAccountKeys(accountKeys, "stored-bank"))
                return false;
        }

        uint64 activeOrphanRows = 0;
        if (desiredMode == "character" && !QueryUInt64(
                "SELECT COUNT(*) FROM `mod_reagent_bank_account` r "
                "LEFT JOIN `characters` c ON c.`guid` = r.`guid` "
                "WHERE r.`account_id` = 0 AND r.`guid` <> 0 AND c.`guid` IS NULL",
                activeOrphanRows))
            return false;

        if (activeOrphanRows)
        {
            LOG_ERROR("module", "ReagentBankAccount: found {} active {}-scoped row(s) whose owner no longer exists. "
                "Storage remains unavailable so those balances cannot stay silently hidden; reconcile the owner rows before restarting.",
                activeOrphanRows, desiredMode);
            return false;
        }

        if (!g_reagentBankAutoMigrate)
        {
            bool const hasIncompatibleRows = desiredMode == "account" ? hasCharacterRows : hasAccountRows;
            if ((!storedMode.empty() && storedMode != desiredMode) || hasIncompatibleRows)
            {
                LOG_ERROR("module", "ReagentBankAccount: configured storage mode '{}' does not match persisted storage and AutoMigrate is disabled. "
                    "The reagent bank will remain unavailable to prevent hidden or cross-routed items. Restore the previous AccountWide setting or enable AutoMigrate and restart.",
                    desiredMode);
                return false;
            }

            if (storedMode.empty())
            {
                SetStoredStorageMode();
                LOG_INFO("module", "ReagentBankAccount: initialized storage mode metadata as '{}' without migration.", desiredMode);
            }

            LOG_INFO("module", "ReagentBankAccount: automatic storage migration is disabled. Verified storage mode: {}.", desiredMode);
            return true;
        }

        if (storedMode.empty())
        {
            if (desiredMode == "account" && hasCharacterRows)
            {
                if (!MigrateCharacterRowsToAccountRows())
                    return false;
            }
            else if (desiredMode == "character" && hasAccountRows)
            {
                if (!MigrateAccountRowsToCharacterRows())
                    return false;
            }

            SetStoredStorageMode();
            LOG_INFO("module", "ReagentBankAccount: initialized storage mode metadata as '{}'.", desiredMode);
            return true;
        }

        if (storedMode == desiredMode)
        {
            // Also heal mixed tables from older/manual edits if the active mode is clear.
            if (desiredMode == "account" && hasCharacterRows)
            {
                if (!MigrateCharacterRowsToAccountRows())
                    return false;
            }
            else if (desiredMode == "character" && hasAccountRows)
            {
                if (!MigrateAccountRowsToCharacterRows())
                    return false;
            }

            return true;
        }

        LOG_INFO("module", "ReagentBankAccount: storage mode changed from '{}' to '{}'; migrating stored rows.", storedMode, desiredMode);

        if (desiredMode == "account")
        {
            if (!MigrateCharacterRowsToAccountRows())
                return false;
        }
        else
        {
            if (!MigrateAccountRowsToCharacterRows())
                return false;
        }

        SetStoredStorageMode();

        // Share keys (account_id vs char guid) are mode-specific — always clear on mode
        // change regardless of EnableSharing, as stale keys from the old mode are invalid
        CharacterDatabase.DirectExecute("DELETE FROM `mod_reagent_bank_share_members`");
        CharacterDatabase.DirectExecute("DELETE FROM `mod_reagent_bank_share_invites`");
        LOG_WARN("module", "ReagentBankAccount: storage mode changed from '{}' to '{}' — all share relationships cleared. Members must re-invite.", storedMode, desiredMode);
        return true;
    }

    static void SendProtocol(ChatHandler* handler, std::string const& line)
    {
        if (!handler)
            return;

        handler->SendSysMessage(line.c_str());
    }

    static void SendOk(ChatHandler* handler, std::string const& message)
    {
        SendProtocol(handler, Acore::StringFormat("RBANK:OK:{}", SanitizeProtocolText(message)));
    }

    static void SendError(ChatHandler* handler, std::string const& message)
    {
        SendProtocol(handler, Acore::StringFormat("RBANK:ERR:{}", SanitizeProtocolText(message)));
    }

    static void SendStale(ChatHandler* handler, uint32 requestId, uint32 currentRevision)
    {
        SendProtocol(handler, Acore::StringFormat("RBANK:STALE:{}:{}", requestId, currentRevision));
    }

    static void NotifyOnlineAccountPlayers(uint32 targetAccountId, std::string const& protocolLine); // defined below
    static void NotifyPlayersByKey(uint32 key, std::string const& protocolLine);                    // defined below

    static void NotifySharedBankRefresh(uint32 actorKey)
    {
        if (g_shareOwnerByKey.empty())
            return;

        auto const it = g_shareOwnerByKey.find(actorKey);
        uint32 const ownerKey = it != g_shareOwnerByKey.end() ? it->second : actorKey;

        if (ownerKey != actorKey)
            NotifyPlayersByKey(ownerKey, "RBANK:SHARE:REFRESH");

        QueryResult members = CharacterDatabase.Query(
            "SELECT member_key FROM mod_reagent_bank_share_members WHERE owner_key = {}",
            ownerKey);

        if (!members)
            return;

        do
        {
            uint32 const memberKey = (*members)[0].Get<uint32>();
            if (memberKey != actorKey)
                NotifyPlayersByKey(memberKey, "RBANK:SHARE:REFRESH");
        } while (members->NextRow());
    }

    static void SendTransaction(ChatHandler* handler, char const* action, ItemAmountMap const& items)
    {
        if (!handler || !action || items.empty())
            return;

        uint64 const total = SumItemAmountMap(items);

        SendProtocol(handler, Acore::StringFormat("RBANK:TX:BEGIN:{}:{}:{}", action, total, uint32(items.size())));

        for (std::pair<uint32 const, uint32> const& item : items)
            SendProtocol(handler, Acore::StringFormat("RBANK:TX:ITEM:{}:{}", item.first, item.second));

        SendProtocol(handler, Acore::StringFormat("RBANK:TX:END:{}:{}:{}", action, total, uint32(items.size())));

        if (!handler->GetSession() || !handler->GetSession()->GetPlayer())
            return;

        uint32 const actorKey = GetShareKey(handler->GetSession()->GetPlayer());
        NotifySharedBankRefresh(actorKey);
    }

    static void SendDepositPreview(ChatHandler* handler, char const* scope, uint32 category, ItemAmountMap const& items)
    {
        if (!handler || !scope)
            return;

        uint64 const total = SumItemAmountMap(items);

        SendProtocol(handler, Acore::StringFormat("RBANK:PREVIEW:BEGIN:{}:{}:{}:{}", scope, category, total, uint32(items.size())));

        for (std::pair<uint32 const, uint32> const& item : items)
            SendProtocol(handler, Acore::StringFormat("RBANK:PREVIEW:ITEM:{}:{}", item.first, item.second));

        SendProtocol(handler, Acore::StringFormat("RBANK:PREVIEW:END:{}:{}:{}:{}", scope, category, total, uint32(items.size())));
    }

    static bool IsStorableReagent(ItemTemplate const* proto, uint32& itemEntry, uint32& itemSubclass)
    {
        if (!proto)
            return false;

        if (!(proto->Class == ITEM_CLASS_TRADE_GOODS || proto->Class == ITEM_CLASS_GEM))
            return false;

        if (proto->GetMaxStackSize() <= 1)
            return false;

        itemEntry = proto->ItemId;
        itemSubclass = proto->Class == ITEM_CLASS_GEM ? ITEM_SUBCLASS_JEWELCRAFTING : proto->SubClass;

        return IsCategory(itemSubclass);
    }

    static bool RepairStoredItemMetadata()
    {
        QueryResult result = CharacterDatabase.Query(
            "SELECT DISTINCT item_entry, item_subclass "
            "FROM mod_reagent_bank_account WHERE amount > 0");
        if (!result)
        {
            uint64 rowCount = 0;
            if (!QueryUInt64("SELECT COUNT(*) FROM mod_reagent_bank_account WHERE amount > 0", rowCount))
                return false;

            if (rowCount)
            {
                LOG_ERROR("module", "ReagentBankAccount: stored rows exist but item metadata could not be loaded for validation; storage remains unavailable.");
                return false;
            }

            return true;
        }

        std::vector<std::array<uint32, 3>> repairs;
        uint32 unsupportedRows = 0;
        do
        {
            uint32 const itemEntry = (*result)[0].Get<uint32>();
            uint32 const storedSubclass = (*result)[1].Get<uint32>();
            uint32 canonicalEntry = 0;
            uint32 canonicalSubclass = 0;
            if (!itemEntry || !IsStorableReagent(sObjectMgr->GetItemTemplate(itemEntry), canonicalEntry, canonicalSubclass) ||
                canonicalEntry != itemEntry)
            {
                ++unsupportedRows;
                if (unsupportedRows <= 10)
                {
                    LOG_WARN("module", "ReagentBankAccount: stored item {} has no currently supported reagent template; its database row and stored subclass were preserved so usable templates can still be withdrawn and missing templates can be recovered by an administrator.",
                        itemEntry);
                }
                continue;
            }

            if (storedSubclass != canonicalSubclass)
                repairs.push_back({ itemEntry, storedSubclass, canonicalSubclass });
        } while (result->NextRow());

        if (!repairs.empty())
        {
            auto trans = CharacterDatabase.BeginTransaction();
            for (std::array<uint32, 3> const& repair : repairs)
            {
                trans->Append(
                    "UPDATE mod_reagent_bank_account SET item_subclass = {} "
                    "WHERE item_entry = {} AND item_subclass = {}",
                    repair[2], repair[0], repair[1]);
            }
            CharacterDatabase.DirectCommitTransaction(trans);
            g_storageRevisionByOwner.clear();
            LOG_INFO("module", "ReagentBankAccount: repaired {} stale stored item-subclass mapping(s).", repairs.size());
        }

        if (unsupportedRows > 10)
        {
            LOG_WARN("module", "ReagentBankAccount: {} additional unsupported stored item mapping(s) were preserved; only the first 10 were logged.",
                unsupportedRows - 10);
        }

        return true;
    }

    static bool LoadStoredItems(Player const* player, std::map<uint32, StoredItem>& items)
    {
        items.clear();

        uint32 accountKey = 0;
        uint32 guidKey = 0;
        GetStorageKeys(player, accountKey, guidKey);

        QueryResult result = CharacterDatabase.Query(
            "SELECT item_entry, item_subclass, amount "
            "FROM mod_reagent_bank_account "
            "WHERE account_id = {} AND guid = {} AND amount > 0",
            accountKey, guidKey);

        if (!result)
        {
            // QueryResult is also empty for a legitimate zero-row SELECT. A
            // COUNT distinguishes an empty bank from a failed/incomplete list
            // read so mutations never overwrite an unseen existing balance.
            QueryResult countResult = CharacterDatabase.Query(
                "SELECT COUNT(*) FROM mod_reagent_bank_account "
                "WHERE account_id = {} AND guid = {} AND amount > 0",
                accountKey, guidKey);
            if (!countResult || (*countResult)[0].Get<uint64>() != 0)
            {
                LOG_ERROR("module", "ReagentBankAccount: failed to load the complete stored-item snapshot for account key {} guid key {}.",
                    accountKey, guidKey);
                return false;
            }

            return true;
        }

        do
        {
            StoredItem item;
            item.ItemEntry = (*result)[0].Get<uint32>();
            item.ItemSubclass = (*result)[1].Get<uint32>();
            item.Amount = (*result)[2].Get<uint32>();

            uint32 canonicalEntry = 0;
            uint32 canonicalSubclass = 0;
            if (IsStorableReagent(sObjectMgr->GetItemTemplate(item.ItemEntry), canonicalEntry, canonicalSubclass))
            {
                item.ItemEntry = canonicalEntry;
                item.ItemSubclass = canonicalSubclass;
            }

            if (item.ItemEntry && item.Amount && IsCategory(item.ItemSubclass))
                items[item.ItemEntry] = item;
        } while (result->NextRow());

        return true;
    }

    static void SaveStoredItems(Player const* player, std::map<uint32, StoredItem> const& changedItems)
    {
        if (changedItems.empty())
            return;

        uint32 accountKey = 0;
        uint32 guidKey = 0;
        GetStorageKeys(player, accountKey, guidKey);

        auto trans = CharacterDatabase.BeginTransaction();

        for (std::pair<uint32 const, StoredItem> const& pair : changedItems)
        {
            StoredItem const& item = pair.second;

            trans->Append(
                "DELETE FROM mod_reagent_bank_account "
                "WHERE account_id = {} AND guid = {} AND item_entry = {}",
                accountKey, guidKey, item.ItemEntry);

            if (item.Amount)
            {
                trans->Append(
                    "INSERT INTO mod_reagent_bank_account "
                    "(account_id, guid, item_entry, item_subclass, amount) "
                    "VALUES ({}, {}, {}, {}, {})",
                    accountKey, guidKey, item.ItemEntry, item.ItemSubclass, item.Amount);
            }
        }

        // The caller publishes a fresh list immediately after this returns.
        // A queued CommitTransaction lets that SELECT overtake the write and
        // produces a complete but stale UI snapshot. Commit synchronously so
        // the transaction and any shared-bank refresh are ordered correctly.
        CharacterDatabase.DirectCommitTransaction(trans);
        TouchStorageRevision(accountKey, guidKey);
    }

    static void SendRoot(ChatHandler* handler, Player const* player, uint32 requestId = 0)
    {
        if (!handler || !player)
            return;

        // One owner-scoped aggregate keeps all category totals mutually
        // consistent and replaces one synchronous query per category.
        std::array<uint32, Categories.size()> typeCounts{};
        std::array<uint64, Categories.size()> totalAmounts{};

        uint32 accountKey = 0;
        uint32 guidKey = 0;
        GetStorageKeys(player, accountKey, guidKey);
        uint32 const revision = GetStorageRevision(accountKey, guidKey);

        QueryResult result = CharacterDatabase.Query(
            "SELECT item_subclass, COUNT(*), COALESCE(SUM(amount), 0) "
            "FROM mod_reagent_bank_account "
            "WHERE account_id = {} AND guid = {} AND amount > 0 "
            "GROUP BY item_subclass",
            accountKey, guidKey);

        if (!result)
        {
            QueryResult countResult = CharacterDatabase.Query(
                "SELECT COUNT(*) FROM mod_reagent_bank_account "
                "WHERE account_id = {} AND guid = {} AND amount > 0",
                accountKey, guidKey);
            if (!countResult || (*countResult)[0].Get<uint64>() != 0)
            {
                LOG_ERROR("module", "ReagentBankAccount: failed to aggregate root totals for account key {} guid key {}.",
                    accountKey, guidKey);
                SendError(handler, "The reagent bank could not load complete category totals. Retry after checking the server log.");
                return;
            }
        }
        else
        {
            do
            {
                uint32 const itemSubclass = (*result)[0].Get<uint32>();
                uint64 const rawTypeCount = (*result)[1].Get<uint64>();
                uint64 const totalAmount = (*result)[2].Get<uint64>();
                for (std::size_t index = 0; index < Categories.size(); ++index)
                {
                    if (Categories[index].SubClass != itemSubclass)
                        continue;

                    typeCounts[index] = rawTypeCount > std::numeric_limits<uint32>::max()
                        ? std::numeric_limits<uint32>::max()
                        : uint32(rawTypeCount);
                    totalAmounts[index] = totalAmount;
                    break;
                }
            } while (result->NextRow());
        }

        SendProtocol(handler, Acore::StringFormat("RBANK:BEGIN:ROOT:{}:{}:{}:2",
            g_accountWideReagentBank ? 1 : 0, revision, requestId));
        SendProtocol(handler, Acore::StringFormat("RBANK:SHARE:FEATURE:{}", g_reagentBankSharingEnabled ? 1 : 0));

        for (std::size_t index = 0; index < Categories.size(); ++index)
        {
            CategoryInfo const& category = Categories[index];

            SendProtocol(handler, Acore::StringFormat(
                "RBANK:CAT:{}:{}:{}:{}",
                category.SubClass,
                category.SampleItem,
                typeCounts[index],
                totalAmounts[index]));
        }

        SendProtocol(handler, Acore::StringFormat("RBANK:END:ROOT:{}:{}", revision, requestId));
    }

    static void SendCategory(ChatHandler* handler, Player const* player, uint32 category, uint32 requestedPage,
        SortMode sortMode = SortMode::Id, uint32 expectedRevision = 0, uint32 requestId = 0)
    {
        if (!handler || !player)
            return;

        CategoryInfo const* categoryInfo = GetCategory(category);
        if (!categoryInfo)
        {
            SendError(handler, "Unknown reagent category.");
            SendRoot(handler, player);
            return;
        }

        uint64 totalAmount = 0;

        uint32 accountKey = 0;
        uint32 guidKey = 0;
        GetStorageKeys(player, accountKey, guidKey);
        uint32 const revision = GetStorageRevision(accountKey, guidKey);
        if (expectedRevision && expectedRevision != revision)
        {
            SendStale(handler, requestId, revision);
            return;
        }

        // Canonicalize through the live item templates while building the
        // page. This keeps a row visible even if its denormalized subclass was
        // changed manually after the startup repair ran.
        std::map<uint32, StoredItem> storedItems;
        if (!LoadStoredItems(player, storedItems))
        {
            SendError(handler, "The reagent bank could not load a complete item snapshot. No data was changed; retry after checking the server log.");
            return;
        }
        std::vector<StoredItem> items;
        for (auto const& pair : storedItems)
        {
            StoredItem const& item = pair.second;
            if (item.ItemSubclass != category)
                continue;

            items.push_back(item);
            totalAmount += item.Amount;
        }

        uint32 const typeCount = items.size() > std::numeric_limits<uint32>::max()
            ? std::numeric_limits<uint32>::max()
            : uint32(items.size());

        std::stable_sort(items.begin(), items.end(), [sortMode](StoredItem const& left, StoredItem const& right)
            {
                return StoredItemLess(left, right, sortMode);
            });

        std::size_t const pageSize = GetPageSize();
        std::size_t const calculatedPages = items.empty()
            ? 1
            : (items.size() / pageSize) + (items.size() % pageSize ? 1 : 0);
        uint32 const totalPages = calculatedPages > std::numeric_limits<uint32>::max()
            ? std::numeric_limits<uint32>::max()
            : uint32(calculatedPages);
        uint32 page = requestedPage;
        if (page >= totalPages)
            page = totalPages - 1;

        std::size_t const offset = std::size_t(page) * pageSize;

        SendProtocol(handler, Acore::StringFormat(
            "RBANK:BEGIN:CATEGORY:{}:{}:{}:{}:{}:{}:{}:{}:{}:2",
            category,
            page,
            totalPages,
            typeCount,
            totalAmount,
            SortModeToString(sortMode),
            pageSize,
            revision,
            requestId));

        std::size_t const end = std::min<std::size_t>(items.size(), offset + pageSize);
        for (std::size_t index = offset; index < end; ++index)
        {
            StoredItem const& item = items[index];
            SendProtocol(handler, Acore::StringFormat("RBANK:ITEM:{}:{}", item.ItemEntry, item.Amount));
        }

        SendProtocol(handler, Acore::StringFormat("RBANK:END:CATEGORY:{}:{}", revision, requestId));
    }

    static void SendSearch(ChatHandler* handler, Player const* player, uint32 requestedPage, SortMode sortMode,
        uint32 category, std::string const& rawQuery, uint32 expectedRevision = 0, uint32 requestId = 0)
    {
        if (!handler || !player)
            return;

        if (category && !IsCategory(category))
        {
            SendError(handler, "Unknown reagent category.");
            return;
        }

        std::string query = ToLower(rawQuery);
        if (query.size() > 64)
            query.resize(64);

        while (!query.empty() && std::isspace(static_cast<unsigned char>(query.front())))
            query.erase(query.begin());
        while (!query.empty() && std::isspace(static_cast<unsigned char>(query.back())))
            query.pop_back();

        uint32 numericQuery = 0;
        bool const isNumericQuery = TryParseUInt32(query, numericQuery);
        if (query.empty() || (!isNumericQuery && query.size() < 2))
        {
            SendError(handler, "Search requires at least two characters or an item ID.");
            return;
        }

        uint32 const revision = GetStorageRevision(player);
        if (expectedRevision && expectedRevision != revision)
        {
            SendStale(handler, requestId, revision);
            return;
        }

        std::map<uint32, StoredItem> storedItems;
        if (!LoadStoredItems(player, storedItems))
        {
            SendError(handler, "The reagent bank could not load a complete search snapshot. Retry after checking the server log.");
            return;
        }

        std::vector<StoredItem> matches;
        uint64 totalAmount = 0;
        for (std::pair<uint32 const, StoredItem> const& pair : storedItems)
        {
            StoredItem const& item = pair.second;
            if (category && item.ItemSubclass != category)
                continue;

            ItemTemplate const* proto = sObjectMgr->GetItemTemplate(item.ItemEntry);
            std::string const itemName = proto ? ToLower(proto->Name1) : "";
            std::string const itemId = std::to_string(item.ItemEntry);
            bool const idMatches = isNumericQuery ? item.ItemEntry == numericQuery : itemId.find(query) != std::string::npos;
            if (!idMatches && itemName.find(query) == std::string::npos)
                continue;

            matches.push_back(item);
            totalAmount += item.Amount;
        }

        std::stable_sort(matches.begin(), matches.end(), [sortMode](StoredItem const& left, StoredItem const& right)
            {
                return StoredItemLess(left, right, sortMode);
            });

        uint32 const typeCount = matches.size() > std::numeric_limits<uint32>::max()
            ? std::numeric_limits<uint32>::max()
            : uint32(matches.size());
        std::size_t const pageSize = GetPageSize();
        std::size_t const calculatedPages = matches.empty()
            ? 1
            : (matches.size() / pageSize) + (matches.size() % pageSize ? 1 : 0);
        uint32 const totalPages = calculatedPages > std::numeric_limits<uint32>::max()
            ? std::numeric_limits<uint32>::max()
            : uint32(calculatedPages);
        uint32 page = requestedPage;
        if (page >= totalPages)
            page = totalPages - 1;

        std::size_t const offset = std::size_t(page) * pageSize;
        SendProtocol(handler, Acore::StringFormat(
            "RBANK:BEGIN:SEARCH:{}:{}:{}:{}:{}:{}:{}:{}:{}:2",
            page,
            totalPages,
            typeCount,
            totalAmount,
            category,
            SortModeToString(sortMode),
            pageSize,
            revision,
            requestId));

        std::size_t const end = std::min<std::size_t>(matches.size(), offset + pageSize);
        for (std::size_t index = offset; index < end; ++index)
            SendProtocol(handler, Acore::StringFormat("RBANK:ITEM:{}:{}", matches[index].ItemEntry, matches[index].Amount));

        SendProtocol(handler, Acore::StringFormat("RBANK:END:SEARCH:{}:{}", revision, requestId));
    }

    static bool CanDepositForChallenge(Player* player)
    {
        uint32 accountKey = 0;
        uint32 guidKey = 0;
        GetStorageKeys(player, accountKey, guidKey);
        if (guidKey && guidKey != player->GetGUID().GetCounter() &&
            sLevelingChallengeMgr->IsActive(guidKey, LevelingChallenges::Id::SelfMade))
        {
            sLevelingChallengeMgr->Notify(player,
                "Oath of the Self-Made prevents depositing materials for this bank's owner.", true);
            return false;
        }
        return true;
    }

    static uint32 DepositFromSlot(Player* player, uint8 bagSlot, uint8 itemSlot, uint32 onlyCategory, std::map<uint32, StoredItem>& storedItems, ItemAmountMap& deposited, bool& overflowed)
    {
        Item* item = player->GetItemByPos(bagSlot, itemSlot);
        if (!item)
            return 0;

        uint32 itemEntry = 0;
        uint32 itemSubclass = 0;
        if (!IsStorableReagent(item->GetTemplate(), itemEntry, itemSubclass))
            return 0;

        if (IsDepositExcluded(itemEntry))
            return 0;

        if (onlyCategory && itemSubclass != onlyCategory)
            return 0;

        uint32 const count = item->GetCount();
        if (!count)
            return 0;

        StoredItem& stored = storedItems[itemEntry];
        stored.ItemEntry = itemEntry;
        stored.ItemSubclass = itemSubclass;

        uint32 updatedStoredAmount = 0;
        if (!AddAmountChecked(stored.Amount, count, updatedStoredAmount) || !AddToItemAmountMapChecked(deposited, itemEntry, count))
        {
            overflowed = true;
            LOG_ERROR("module", "ReagentBankAccount: refused deposit overflow for player {} item {} count {} stored {}.",
                player->GetGUID().ToString(), itemEntry, count, stored.Amount);
            return 0;
        }

        stored.Amount = updatedStoredAmount;

        player->DestroyItem(bagSlot, itemSlot, true);
        return count;
    }

    static uint64 Deposit(Player* player, uint32 onlyCategory, ItemAmountMap& deposited, bool& overflowed, bool& storageError)
    {
        deposited.clear();
        overflowed = false;
        storageError = false;

        if (!player || !CanDepositForChallenge(player))
            return 0;

        std::map<uint32, StoredItem> storedItems;
        if (!LoadStoredItems(player, storedItems))
        {
            storageError = true;
            return 0;
        }

        uint64 totalDeposited = 0;

        for (uint8 slot = INVENTORY_SLOT_ITEM_START; slot < INVENTORY_SLOT_ITEM_END; ++slot)
        {
            uint32 const depositedFromSlot = DepositFromSlot(player, INVENTORY_SLOT_BAG_0, slot, onlyCategory, storedItems, deposited, overflowed);
            totalDeposited += depositedFromSlot;
        }

        for (uint8 bagSlot = INVENTORY_SLOT_BAG_START; bagSlot < INVENTORY_SLOT_BAG_END; ++bagSlot)
        {
            Bag* bag = player->GetBagByPos(bagSlot);
            if (!bag)
                continue;

            for (uint32 slot = 0; slot < bag->GetBagSize(); ++slot)
            {
                uint32 const depositedFromSlot = DepositFromSlot(player, bagSlot, uint8(slot), onlyCategory, storedItems, deposited, overflowed);
                totalDeposited += depositedFromSlot;
            }

            if (overflowed)
                break;
        }

        std::map<uint32, StoredItem> changedItems;
        for (std::pair<uint32 const, uint32> const& pair : deposited)
        {
            std::map<uint32, StoredItem>::const_iterator storedItr = storedItems.find(pair.first);
            if (storedItr != storedItems.end())
                changedItems[pair.first] = storedItr->second;
        }

        SaveStoredItems(player, changedItems);
        return totalDeposited;
    }


    static uint32 PreviewDepositFromSlot(Player* player, uint8 bagSlot, uint8 itemSlot, uint32 onlyCategory, std::map<uint32, StoredItem>& simulatedStoredItems, ItemAmountMap& previewItems, bool& overflowed)
    {
        Item* item = player->GetItemByPos(bagSlot, itemSlot);
        if (!item)
            return 0;

        uint32 itemEntry = 0;
        uint32 itemSubclass = 0;
        if (!IsStorableReagent(item->GetTemplate(), itemEntry, itemSubclass))
            return 0;

        if (IsDepositExcluded(itemEntry))
            return 0;

        if (onlyCategory && itemSubclass != onlyCategory)
            return 0;

        uint32 const count = item->GetCount();
        if (!count)
            return 0;

        StoredItem& stored = simulatedStoredItems[itemEntry];
        stored.ItemEntry = itemEntry;
        stored.ItemSubclass = itemSubclass;

        uint32 updatedStoredAmount = 0;
        if (!AddAmountChecked(stored.Amount, count, updatedStoredAmount) || !AddToItemAmountMapChecked(previewItems, itemEntry, count))
        {
            overflowed = true;
            return 0;
        }

        stored.Amount = updatedStoredAmount;
        return count;
    }

    static uint64 CollectDepositPreview(Player* player, uint32 onlyCategory, ItemAmountMap& previewItems, bool& overflowed, bool& storageError)
    {
        previewItems.clear();
        overflowed = false;
        storageError = false;

        if (!player)
            return 0;

        std::map<uint32, StoredItem> simulatedStoredItems;
        if (!LoadStoredItems(player, simulatedStoredItems))
        {
            storageError = true;
            return 0;
        }

        uint64 totalPreviewed = 0;

        for (uint8 slot = INVENTORY_SLOT_ITEM_START; slot < INVENTORY_SLOT_ITEM_END; ++slot)
        {
            uint32 const previewedFromSlot = PreviewDepositFromSlot(player, INVENTORY_SLOT_BAG_0, slot, onlyCategory, simulatedStoredItems, previewItems, overflowed);
            totalPreviewed += previewedFromSlot;
        }

        for (uint8 bagSlot = INVENTORY_SLOT_BAG_START; bagSlot < INVENTORY_SLOT_BAG_END; ++bagSlot)
        {
            Bag* bag = player->GetBagByPos(bagSlot);
            if (!bag)
                continue;

            for (uint32 slot = 0; slot < bag->GetBagSize(); ++slot)
            {
                uint32 const previewedFromSlot = PreviewDepositFromSlot(player, bagSlot, uint8(slot), onlyCategory, simulatedStoredItems, previewItems, overflowed);
                totalPreviewed += previewedFromSlot;
            }

            if (overflowed)
                break;
        }

        return totalPreviewed;
    }

    static uint64 DepositSpecificItems(Player* player, std::vector<std::pair<uint32, uint32>> const& requestedItems,
        ItemAmountMap& deposited, bool& overflowed, bool& storageError)
    {
        deposited.clear();
        overflowed = false;
        storageError = false;

        if (!player || requestedItems.empty() || !CanDepositForChallenge(player))
            return 0;

        std::map<uint32, StoredItem> storedItems;
        if (!LoadStoredItems(player, storedItems))
        {
            storageError = true;
            return 0;
        }

        uint64 totalDeposited = 0;

        for (std::pair<uint32, uint32> const& requested : requestedItems)
        {
            uint32 const requestedItemEntry = requested.first;
            uint32 const requestedAmount = requested.second;

            if (!requestedItemEntry || !requestedAmount)
                continue;

            ItemTemplate const* proto = sObjectMgr->GetItemTemplate(requestedItemEntry);
            uint32 itemEntry = 0;
            uint32 itemSubclass = 0;
            if (!IsStorableReagent(proto, itemEntry, itemSubclass))
                continue;

            if (IsDepositExcluded(itemEntry))
                continue;

            uint32 const availableInBags = player->GetItemCount(itemEntry, false);
            uint32 const amountToDeposit = std::min<uint32>(requestedAmount, availableInBags);
            if (!amountToDeposit)
                continue;

            StoredItem& stored = storedItems[itemEntry];
            stored.ItemEntry = itemEntry;
            stored.ItemSubclass = itemSubclass;

            uint32 updatedStoredAmount = 0;
            if (!AddAmountChecked(stored.Amount, amountToDeposit, updatedStoredAmount) || !AddToItemAmountMapChecked(deposited, itemEntry, amountToDeposit))
            {
                overflowed = true;
                LOG_ERROR("module", "ReagentBankAccount: refused specific deposit overflow for player {} item {} count {} stored {}.",
                    player->GetGUID().ToString(), itemEntry, amountToDeposit, stored.Amount);
                continue;
            }

            // Match the existing deposit behavior: remove bag items, then persist the virtual balance.
            player->DestroyItemCount(itemEntry, amountToDeposit, true);
            stored.Amount = updatedStoredAmount;

            totalDeposited += amountToDeposit;
        }

        std::map<uint32, StoredItem> changedItems;
        for (std::pair<uint32 const, uint32> const& pair : deposited)
        {
            std::map<uint32, StoredItem>::const_iterator storedItr = storedItems.find(pair.first);
            if (storedItr != storedItems.end())
                changedItems[pair.first] = storedItr->second;
        }

        SaveStoredItems(player, changedItems);
        return totalDeposited;
    }

    static bool LoadStoredItem(Player const* player, uint32 itemEntry, StoredItem& item, bool& storageError)
    {
        storageError = false;
        uint32 accountKey = 0;
        uint32 guidKey = 0;
        GetStorageKeys(player, accountKey, guidKey);

        QueryResult result = CharacterDatabase.Query(
            "SELECT item_entry, item_subclass, amount "
            "FROM mod_reagent_bank_account "
            "WHERE account_id = {} AND guid = {} AND item_entry = {}",
            accountKey, guidKey, itemEntry);

        if (!result)
        {
            QueryResult countResult = CharacterDatabase.Query(
                "SELECT COUNT(*) FROM mod_reagent_bank_account "
                "WHERE account_id = {} AND guid = {} AND item_entry = {} AND amount > 0",
                accountKey, guidKey, itemEntry);
            if (!countResult || (*countResult)[0].Get<uint64>() != 0)
            {
                storageError = true;
                LOG_ERROR("module", "ReagentBankAccount: failed to load stored item {} for account key {} guid key {}.",
                    itemEntry, accountKey, guidKey);
            }
            return false;
        }

        item.ItemEntry = (*result)[0].Get<uint32>();
        item.ItemSubclass = (*result)[1].Get<uint32>();
        item.Amount = (*result)[2].Get<uint32>();

        uint32 canonicalEntry = 0;
        uint32 canonicalSubclass = 0;
        if (IsStorableReagent(sObjectMgr->GetItemTemplate(item.ItemEntry), canonicalEntry, canonicalSubclass))
        {
            item.ItemEntry = canonicalEntry;
            item.ItemSubclass = canonicalSubclass;
        }

        return item.ItemEntry && item.Amount && IsCategory(item.ItemSubclass);
    }


    static void SendRecipeCheck(ChatHandler* handler, Player const* player, uint32 requestId, std::vector<std::pair<uint32, uint32>> const& requestedItems)
    {
        if (!handler || !player)
            return;

        std::map<uint32, StoredItem> storedItems;
        if (!LoadStoredItems(player, storedItems))
        {
            SendError(handler, "The reagent bank could not load a complete recipe snapshot. Retry after checking the server log.");
            return;
        }

        SendProtocol(handler, Acore::StringFormat("RBANK:CHECK:BEGIN:{}:{}", requestId, uint32(requestedItems.size())));

        for (std::pair<uint32, uint32> const& requested : requestedItems)
        {
            uint32 const itemEntry = requested.first;
            uint32 storedAmount = 0;

            auto const stored = storedItems.find(itemEntry);
            if (stored != storedItems.end())
                storedAmount = stored->second.Amount;

            SendProtocol(handler, Acore::StringFormat("RBANK:CHECK:ITEM:{}:{}", itemEntry, storedAmount));
        }

        SendProtocol(handler, Acore::StringFormat("RBANK:CHECK:END:{}:{}", requestId, uint32(requestedItems.size())));
    }

    static uint32 WithdrawExact(Player* player, StoredItem& stored, uint32 requestedAmount, bool& stoppedForBagSpace,
        ItemAmountMap& withdrawn, std::map<uint32, StoredItem>* deferredChanges = nullptr)
    {
        stoppedForBagSpace = false;

        if (sLevelingChallengeMgr->IsActive(player, LevelingChallenges::Id::SelfMade))
        {
            uint32 accountKey = 0;
            uint32 guidKey = 0;
            GetStorageKeys(player, accountKey, guidKey);
            bool sharedBank = accountKey || guidKey != player->GetGUID().GetCounter();
            if (!sharedBank)
                for (auto const& [memberKey, ownerKey] : g_shareOwnerByKey)
                    if (ownerKey == guidKey && memberKey != guidKey)
                    {
                        sharedBank = true;
                        break;
                    }

            if (sharedBank)
            {
                sLevelingChallengeMgr->Notify(player,
                    "Oath of the Self-Made prevents withdrawing account-wide or shared bank materials.", true);
                return 0;
            }
        }

        ItemTemplate const* proto = sObjectMgr->GetItemTemplate(stored.ItemEntry);
        if (!proto)
            return 0;

        uint32 remainingRequest = std::min<uint32>(requestedAmount, stored.Amount);
        uint32 withdrawnAmount = 0;
        uint32 stackSize = std::max<uint32>(1, proto->GetMaxStackSize());

        while (remainingRequest)
        {
            uint32 toGive = std::min<uint32>(stackSize, remainingRequest);

            ItemPosCountVec dest;
            InventoryResult msg = player->CanStoreNewItem(NULL_BAG, NULL_SLOT, dest, stored.ItemEntry, toGive);
            if (msg != EQUIP_ERR_OK)
            {
                player->SendEquipError(msg, nullptr, nullptr, stored.ItemEntry);
                stoppedForBagSpace = true;
                break;
            }

            Item* item = player->StoreNewItem(dest, stored.ItemEntry, true);
            if (!item)
            {
                stoppedForBagSpace = true;
                break;
            }

            player->SendNewItem(item, toGive, true, false);

            uint32 updatedWithdrawnAmount = 0;
            if (!AddAmountChecked(withdrawnAmount, toGive, updatedWithdrawnAmount) || !AddToItemAmountMapChecked(withdrawn, stored.ItemEntry, toGive))
            {
                LOG_ERROR("module", "ReagentBankAccount: transaction amount overflow while withdrawing player {} item {} count {}.",
                    player->GetGUID().ToString(), stored.ItemEntry, toGive);
                break;
            }

            withdrawnAmount = updatedWithdrawnAmount;
            remainingRequest -= toGive;
            stored.Amount -= toGive;
        }

        if (withdrawnAmount)
        {
            if (deferredChanges)
                (*deferredChanges)[stored.ItemEntry] = stored;
            else
            {
                std::map<uint32, StoredItem> changed;
                changed[stored.ItemEntry] = stored;
                SaveStoredItems(player, changed);
            }
        }

        return withdrawnAmount;
    }

    static uint32 WithdrawItem(Player* player, uint32 itemEntry, WithdrawMode mode, bool& stoppedForBagSpace,
        ItemAmountMap& withdrawn, bool& storageError)
    {
        stoppedForBagSpace = false;
        storageError = false;

        StoredItem stored;
        if (!LoadStoredItem(player, itemEntry, stored, storageError))
            return 0;

        ItemTemplate const* proto = sObjectMgr->GetItemTemplate(itemEntry);
        if (!proto)
            return 0;

        uint32 requested = 0;
        switch (mode)
        {
        case WithdrawMode::One:
            requested = 1;
            break;
        case WithdrawMode::Stack:
            requested = std::max<uint32>(1, proto->GetMaxStackSize());
            break;
        case WithdrawMode::All:
            requested = stored.Amount;
            break;
        }

        return WithdrawExact(player, stored, requested, stoppedForBagSpace, withdrawn);
    }

    static uint32 WithdrawItemAmount(Player* player, uint32 itemEntry, uint32 requestedAmount, bool& stoppedForBagSpace,
        ItemAmountMap& withdrawn, bool& storageError)
    {
        stoppedForBagSpace = false;
        storageError = false;

        if (!requestedAmount)
            return 0;

        StoredItem stored;
        if (!LoadStoredItem(player, itemEntry, stored, storageError))
            return 0;

        return WithdrawExact(player, stored, requestedAmount, stoppedForBagSpace, withdrawn);
    }

    static uint64 WithdrawSpecificItems(Player* player, std::vector<std::pair<uint32, uint32>> const& requestedItems,
        bool& stoppedForBagSpace, uint32& incompleteItems, ItemAmountMap& withdrawn, bool& storageError)
    {
        stoppedForBagSpace = false;
        incompleteItems = 0;
        storageError = false;

        if (!player || requestedItems.empty())
            return 0;

        std::map<uint32, StoredItem> storedItems;
        if (!LoadStoredItems(player, storedItems))
        {
            storageError = true;
            return 0;
        }

        uint64 totalWithdrawn = 0;
        std::map<uint32, StoredItem> changedItems;

        for (std::pair<uint32, uint32> const& requested : requestedItems)
        {
            uint32 const itemEntry = requested.first;
            uint32 const requestedAmount = requested.second;

            if (!itemEntry || !requestedAmount)
                continue;

            StoredItem stored;
            auto const changed = changedItems.find(itemEntry);
            if (changed != changedItems.end())
                stored = changed->second;
            else
            {
                auto const existing = storedItems.find(itemEntry);
                if (existing == storedItems.end())
                {
                    ++incompleteItems;
                    continue;
                }
                stored = existing->second;
            }

            bool full = false;
            uint32 const itemWithdrawn = WithdrawExact(player, stored, requestedAmount, full, withdrawn, &changedItems);

            totalWithdrawn += itemWithdrawn;

            if (itemWithdrawn < requestedAmount)
                ++incompleteItems;

            if (full)
            {
                stoppedForBagSpace = true;
                break;
            }
        }

        SaveStoredItems(player, changedItems);
        return totalWithdrawn;
    }

    static uint64 WithdrawCategory(Player* player, uint32 category, bool& stoppedForBagSpace,
        ItemAmountMap& withdrawn, bool& storageError)
    {
        stoppedForBagSpace = false;
        storageError = false;

        if (!IsCategory(category))
            return 0;

        std::map<uint32, StoredItem> storedItems;
        if (!LoadStoredItems(player, storedItems))
        {
            storageError = true;
            return 0;
        }

        uint64 totalWithdrawn = 0;
        std::map<uint32, StoredItem> changedItems;

        for (auto const& pair : storedItems)
        {
            StoredItem stored = pair.second;
            if (stored.ItemSubclass != category)
                continue;

            bool full = false;
            uint32 const itemWithdrawn = WithdrawExact(player, stored, stored.Amount, full, withdrawn, &changedItems);

            totalWithdrawn += itemWithdrawn;

            if (full)
            {
                stoppedForBagSpace = true;
                break;
            }
        }

        SaveStoredItems(player, changedItems);

        return totalWithdrawn;
    }

    static uint64 WithdrawAll(Player* player, bool& stoppedForBagSpace, ItemAmountMap& withdrawn, bool& storageError)
    {
        stoppedForBagSpace = false;
        storageError = false;

        std::map<uint32, StoredItem> storedItems;
        if (!LoadStoredItems(player, storedItems))
        {
            storageError = true;
            return 0;
        }

        uint64 totalWithdrawn = 0;
        std::map<uint32, StoredItem> changedItems;
        for (auto const& pair : storedItems)
        {
            StoredItem stored = pair.second;
            bool full = false;
            uint32 const itemWithdrawn = WithdrawExact(player, stored, stored.Amount, full, withdrawn, &changedItems);
            totalWithdrawn += itemWithdrawn;

            if (full)
            {
                stoppedForBagSpace = true;
                break;
            }
        }

        SaveStoredItems(player, changedItems);
        return totalWithdrawn;
    }

    static bool ParseWithdrawMode(std::string const& text, WithdrawMode& mode)
    {
        std::string lower = ToLower(text);

        if (lower == "one" || lower == "1")
        {
            mode = WithdrawMode::One;
            return true;
        }

        if (lower == "stack")
        {
            mode = WithdrawMode::Stack;
            return true;
        }

        if (lower == "all")
        {
            mode = WithdrawMode::All;
            return true;
        }

        return false;
    }

    static void SendShareOk(ChatHandler* handler, std::string const& message)
    {
        SendProtocol(handler, Acore::StringFormat("RBANK:SHARE:OK:{}", SanitizeProtocolText(message)));
    }

    static void SendShareError(ChatHandler* handler, std::string const& message)
    {
        SendProtocol(handler, Acore::StringFormat("RBANK:SHARE:ERR:{}", SanitizeProtocolText(message)));
    }

    static void NotifyOnlineAccountPlayers(uint32 targetAccountId, std::string const& protocolLine)
    {
        QueryResult result = CharacterDatabase.Query(
            "SELECT guid FROM characters WHERE account = {}",
            targetAccountId);

        if (!result)
            return;

        do
        {
            uint32 const lowGuid = (*result)[0].Get<uint32>();
            ObjectGuid guid = ObjectGuid::Create<HighGuid::Player>(lowGuid);
            Player* target = ObjectAccessor::FindPlayer(guid);

            if (target && target->GetSession())
            {
                ChatHandler targetHandler(target->GetSession());
                SendProtocol(&targetHandler, protocolLine);
            }
        } while (result->NextRow());
    }

    // Notifies the player(s) represented by key.
    // AccountWide=1: notifies all online characters on that account.
    // AccountWide=0: notifies that specific character by guid.
    static void NotifyPlayersByKey(uint32 key, std::string const& protocolLine)
    {
        if (g_accountWideReagentBank)
        {
            NotifyOnlineAccountPlayers(key, protocolLine);
            return;
        }

        ObjectGuid guid = ObjectGuid::Create<HighGuid::Player>(key);
        Player* target = ObjectAccessor::FindPlayer(guid);
        if (target && target->GetSession())
        {
            ChatHandler targetHandler(target->GetSession());
            SendProtocol(&targetHandler, protocolLine);
        }
    }

    static void SendShareOpen(ChatHandler* handler, Player const* player)
    {
        uint32 const playerKey = GetShareKey(player);

        auto const memberIt = g_shareOwnerByKey.find(playerKey);
        if (memberIt != g_shareOwnerByKey.end())
        {
            std::string const ownerName = GetDisplayNameByKey(memberIt->second);
            SendProtocol(handler, Acore::StringFormat("RBANK:SHARE:BEGIN:member:{}", SanitizeProtocolText(ownerName)));
            SendProtocol(handler, "RBANK:SHARE:END");
            return;
        }

        SendProtocol(handler, "RBANK:SHARE:BEGIN:owner:");

        QueryResult result = CharacterDatabase.Query(
            "SELECT member_key FROM mod_reagent_bank_share_members WHERE owner_key = {} ORDER BY joined_at ASC",
            playerKey);

        if (result)
        {
            do
            {
                uint32 const memberKey = (*result)[0].Get<uint32>();
                SendProtocol(handler, Acore::StringFormat("RBANK:SHARE:ITEM:{}", SanitizeProtocolText(GetDisplayNameByKey(memberKey))));
            } while (result->NextRow());
        }

        SendProtocol(handler, "RBANK:SHARE:END");
    }

    static bool SharedBankMergeWouldOverflow(uint32 memberKey, uint32 ownerKey, bool& wouldOverflow)
    {
        wouldOverflow = true;
        QueryResult result;
        if (g_accountWideReagentBank)
        {
            result = CharacterDatabase.Query(
                "SELECT COUNT(*) "
                "FROM mod_reagent_bank_account src "
                "INNER JOIN mod_reagent_bank_account tgt ON tgt.account_id = {} AND tgt.guid = 0 "
                "AND tgt.item_entry = src.item_entry "
                "WHERE src.account_id = {} AND src.guid = 0 "
                "AND CAST(src.amount AS DECIMAL(20, 0)) + CAST(tgt.amount AS DECIMAL(20, 0)) > 4294967295",
                ownerKey, memberKey);
        }
        else
        {
            result = CharacterDatabase.Query(
                "SELECT COUNT(*) "
                "FROM mod_reagent_bank_account src "
                "INNER JOIN mod_reagent_bank_account tgt ON tgt.account_id = 0 AND tgt.guid = {} "
                "AND tgt.item_entry = src.item_entry "
                "WHERE src.account_id = 0 AND src.guid = {} "
                "AND CAST(src.amount AS DECIMAL(20, 0)) + CAST(tgt.amount AS DECIMAL(20, 0)) > 4294967295",
                ownerKey, memberKey);
        }

        if (!result)
        {
            LOG_ERROR("module", "ReagentBankAccount: failed to preflight shared-bank merge from key {} to key {}.", memberKey, ownerKey);
            return false;
        }

        wouldOverflow = (*result)[0].Get<uint64>() != 0;
        return true;
    }

    static void HandleShareInvite(ChatHandler* handler, Player* player, std::string const& inviteeNameRaw)
    {
        if (sLevelingChallengeMgr->IsActive(player, LevelingChallenges::Id::SelfMade))
        {
            SendShareError(handler, "Oath of the Self-Made prevents sharing a reagent bank.");
            return;
        }

        if (!IsValidCharacterName(inviteeNameRaw))
        {
            SendShareError(handler, "Invalid character name.");
            return;
        }

        std::string const inviteeName = NormalizeCharacterName(inviteeNameRaw);
        uint32 const inviterKey = GetShareKey(player);

        if (g_shareOwnerByKey.count(inviterKey))
        {
            SendShareError(handler, "You are a member of another shared bank. Leave it before inviting others.");
            return;
        }

        // AccountWide=1: key is account_id; AccountWide=0: key is character guid
        QueryResult charResult = CharacterDatabase.Query(
            "SELECT account, guid FROM characters WHERE name = '{}'", inviteeName);

        if (!charResult)
        {
            SendShareError(handler, Acore::StringFormat("Character '{}' not found.", inviteeName));
            return;
        }

        uint32 const inviteeKey = g_accountWideReagentBank
            ? (*charResult)[0].Get<uint32>()  // account_id
            : (*charResult)[1].Get<uint32>(); // char guid

        if (inviteeKey == inviterKey)
        {
            SendShareError(handler, "You cannot invite yourself.");
            return;
        }

        if (g_shareOwnerByKey.count(inviteeKey))
        {
            SendShareError(handler, Acore::StringFormat("{} is already part of another shared bank arrangement.", inviteeName));
            return;
        }

        QueryResult memberCheck = CharacterDatabase.Query(
            "SELECT COUNT(*) FROM mod_reagent_bank_share_members WHERE owner_key = {}",
            inviteeKey);

        if (memberCheck && (*memberCheck)[0].Get<uint64>() > 0)
        {
            SendShareError(handler, Acore::StringFormat("{} is already part of another shared bank arrangement.", inviteeName));
            return;
        }

        CharacterDatabase.DirectExecute(
            "INSERT INTO mod_reagent_bank_share_invites (inviter_key, invitee_key) "
            "VALUES ({}, {}) "
            "ON DUPLICATE KEY UPDATE inviter_key = {}, created_at = CURRENT_TIMESTAMP",
            inviterKey, inviteeKey, inviterKey);

        std::string const inviterName = GetDisplayNameByKey(inviterKey);
        NotifyPlayersByKey(inviteeKey, Acore::StringFormat("RBANK:SHARE:INVITE:{}", SanitizeProtocolText(inviterName)));

        SendShareOk(handler, Acore::StringFormat("Invite sent to {}.", inviteeName));
        SendShareOpen(handler, player);
    }

    static void HandleShareAccept(ChatHandler* handler, Player* player)
    {
        if (sLevelingChallengeMgr->IsActive(player, LevelingChallenges::Id::SelfMade))
        {
            SendShareError(handler, "Oath of the Self-Made prevents joining a shared reagent bank.");
            return;
        }

        uint32 const memberKey = GetShareKey(player);

        if (g_shareOwnerByKey.count(memberKey))
        {
            SendShareError(handler, "You are already a member of a shared bank.");
            return;
        }

        QueryResult inviteResult = CharacterDatabase.Query(
            "SELECT inviter_key FROM mod_reagent_bank_share_invites WHERE invitee_key = {}",
            memberKey);

        if (!inviteResult)
        {
            SendShareError(handler, "You have no pending invite to accept.");
            return;
        }

        QueryResult ownedMemberCheck = CharacterDatabase.Query(
            "SELECT COUNT(*) FROM mod_reagent_bank_share_members WHERE owner_key = {}",
            memberKey);

        if (ownedMemberCheck && (*ownedMemberCheck)[0].Get<uint64>() > 0)
        {
            SendShareError(handler, "You currently own a shared bank. Remove its members before joining another bank.");
            return;
        }

        uint32 const ownerKey = (*inviteResult)[0].Get<uint32>();

        if (!g_accountWideReagentBank &&
            sLevelingChallengeMgr->IsActive(ownerKey, LevelingChallenges::Id::SelfMade))
        {
            SendShareError(handler, "Oath of the Self-Made prevents merging materials into this owner's bank.");
            return;
        }

        if (g_shareOwnerByKey.count(ownerKey))
        {
            CharacterDatabase.DirectExecute(
                "DELETE FROM mod_reagent_bank_share_invites WHERE invitee_key = {}",
                memberKey);
            SendShareError(handler, "The inviter is no longer available as a bank owner. Invite cancelled.");
            return;
        }

        bool wouldOverflow = false;
        if (!SharedBankMergeWouldOverflow(memberKey, ownerKey, wouldOverflow))
        {
            SendShareError(handler, "The shared-bank merge could not be validated. Try again after an administrator checks the server log.");
            return;
        }

        if (wouldOverflow)
        {
            SendShareError(handler, "The shared-bank merge would exceed the storage cap for at least one item. Withdraw that item from one bank before accepting.");
            return;
        }

        auto trans = CharacterDatabase.BeginTransaction();

        // Merge member's bank into owner's bank.
        // VALUES() is ambiguous in INSERT...SELECT ON DUPLICATE KEY in MySQL 8.0, so use UPDATE+JOIN.
        // AccountWide=1: storage key = account_id, guid column = 0
        // AccountWide=0: storage key = char guid,  account_id column = 0
        if (g_accountWideReagentBank)
        {
            trans->Append(
                "UPDATE mod_reagent_bank_account tgt "
                "JOIN mod_reagent_bank_account src "
                "  ON src.account_id = {} AND src.guid = 0 AND tgt.item_entry = src.item_entry "
                "SET tgt.amount = tgt.amount + src.amount, "
                "    tgt.item_subclass = src.item_subclass "
                "WHERE tgt.account_id = {} AND tgt.guid = 0",
                memberKey, ownerKey);

            trans->Append(
                "INSERT INTO mod_reagent_bank_account (account_id, guid, item_entry, item_subclass, amount) "
                "SELECT {}, 0, src.item_entry, src.item_subclass, src.amount "
                "FROM mod_reagent_bank_account src "
                "LEFT JOIN mod_reagent_bank_account tgt "
                "  ON tgt.account_id = {} AND tgt.guid = 0 AND tgt.item_entry = src.item_entry "
                "WHERE src.account_id = {} AND src.guid = 0 "
                "  AND tgt.item_entry IS NULL",
                ownerKey, ownerKey, memberKey);

            trans->Append(
                "DELETE FROM mod_reagent_bank_account WHERE account_id = {} AND guid = 0",
                memberKey);
        }
        else
        {
            trans->Append(
                "UPDATE mod_reagent_bank_account tgt "
                "JOIN mod_reagent_bank_account src "
                "  ON src.account_id = 0 AND src.guid = {} AND tgt.item_entry = src.item_entry "
                "SET tgt.amount = tgt.amount + src.amount, "
                "    tgt.item_subclass = src.item_subclass "
                "WHERE tgt.account_id = 0 AND tgt.guid = {}",
                memberKey, ownerKey);

            trans->Append(
                "INSERT INTO mod_reagent_bank_account (account_id, guid, item_entry, item_subclass, amount) "
                "SELECT 0, {}, src.item_entry, src.item_subclass, src.amount "
                "FROM mod_reagent_bank_account src "
                "LEFT JOIN mod_reagent_bank_account tgt "
                "  ON tgt.account_id = 0 AND tgt.guid = {} AND tgt.item_entry = src.item_entry "
                "WHERE src.account_id = 0 AND src.guid = {} "
                "  AND tgt.item_entry IS NULL",
                ownerKey, ownerKey, memberKey);

            trans->Append(
                "DELETE FROM mod_reagent_bank_account WHERE account_id = 0 AND guid = {}",
                memberKey);
        }

        trans->Append(
            "INSERT INTO mod_reagent_bank_share_members (member_key, owner_key) "
            "VALUES ({}, {}) "
            "ON DUPLICATE KEY UPDATE owner_key = {}, joined_at = CURRENT_TIMESTAMP",
            memberKey, ownerKey, ownerKey);

        trans->Append(
            "DELETE FROM mod_reagent_bank_share_invites WHERE invitee_key = {}",
            memberKey);

        CharacterDatabase.DirectCommitTransaction(trans);

        if (g_accountWideReagentBank)
        {
            TouchStorageRevision(memberKey, 0);
            TouchStorageRevision(ownerKey, 0);
        }
        else
        {
            TouchStorageRevision(0, memberKey);
            TouchStorageRevision(0, ownerKey);
        }

        g_shareOwnerByKey[memberKey] = ownerKey;

        std::string const ownerName = GetDisplayNameByKey(ownerKey);
        SendProtocol(handler, Acore::StringFormat("RBANK:SHARE:ACCEPTED:{}", SanitizeProtocolText(ownerName)));

        std::string const memberName = GetDisplayNameByKey(memberKey);
        NotifyPlayersByKey(ownerKey, Acore::StringFormat("RBANK:SHARE:JOINED:{}", SanitizeProtocolText(memberName)));
        NotifySharedBankRefresh(memberKey);

        LOG_INFO("module", "ReagentBankAccount: key {} joined key {}'s shared bank.", memberKey, ownerKey);
    }

    static void HandleShareDecline(ChatHandler* handler, Player* player)
    {
        uint32 const inviteeKey = GetShareKey(player);

        QueryResult result = CharacterDatabase.Query(
            "SELECT inviter_key FROM mod_reagent_bank_share_invites WHERE invitee_key = {}",
            inviteeKey);

        if (!result)
        {
            SendShareError(handler, "You have no pending invite to decline.");
            return;
        }

        CharacterDatabase.DirectExecute(
            "DELETE FROM mod_reagent_bank_share_invites WHERE invitee_key = {}",
            inviteeKey);

        SendShareOk(handler, "Invite declined.");
    }

    static void HandleShareLeave(ChatHandler* handler, Player* player)
    {
        uint32 const memberKey = GetShareKey(player);

        auto const it = g_shareOwnerByKey.find(memberKey);
        if (it == g_shareOwnerByKey.end())
        {
            SendShareError(handler, "You are not a member of any shared bank.");
            return;
        }

        uint32 const ownerKey = it->second;

        CharacterDatabase.DirectExecute(
            "DELETE FROM mod_reagent_bank_share_members WHERE member_key = {}",
            memberKey);

        g_shareOwnerByKey.erase(memberKey);
        if (g_accountWideReagentBank)
            TouchStorageRevision(memberKey, 0);
        else
            TouchStorageRevision(0, memberKey);

        std::string const ownerName = GetDisplayNameByKey(ownerKey);
        SendProtocol(handler, Acore::StringFormat("RBANK:SHARE:LEFT_SELF:{}", SanitizeProtocolText(ownerName)));

        std::string const memberName = GetDisplayNameByKey(memberKey);
        NotifyPlayersByKey(ownerKey, Acore::StringFormat("RBANK:SHARE:LEFT:{}", SanitizeProtocolText(memberName)));

        LOG_INFO("module", "ReagentBankAccount: key {} left key {}'s shared bank.", memberKey, ownerKey);
    }

    static void HandleShareKick(ChatHandler* handler, Player* player, std::string const& memberNameRaw)
    {
        if (!IsValidCharacterName(memberNameRaw))
        {
            SendShareError(handler, "Invalid character name.");
            return;
        }

        std::string const memberName = NormalizeCharacterName(memberNameRaw);
        uint32 const ownerKey = GetShareKey(player);

        if (g_shareOwnerByKey.count(ownerKey))
        {
            SendShareError(handler, "You are a member of another shared bank and cannot kick members.");
            return;
        }

        // AccountWide=1: key is account_id; AccountWide=0: key is character guid
        QueryResult charResult = CharacterDatabase.Query(
            "SELECT account, guid FROM characters WHERE name = '{}'", memberName);

        if (!charResult)
        {
            SendShareError(handler, Acore::StringFormat("Character '{}' not found.", memberName));
            return;
        }

        uint32 const memberKey = g_accountWideReagentBank
            ? (*charResult)[0].Get<uint32>()  // account_id
            : (*charResult)[1].Get<uint32>(); // char guid

        auto const it = g_shareOwnerByKey.find(memberKey);
        if (it == g_shareOwnerByKey.end() || it->second != ownerKey)
        {
            SendShareError(handler, Acore::StringFormat("{} is not a member of your shared bank.", memberName));
            return;
        }

        CharacterDatabase.DirectExecute(
            "DELETE FROM mod_reagent_bank_share_members WHERE member_key = {}",
            memberKey);

        g_shareOwnerByKey.erase(memberKey);
        if (g_accountWideReagentBank)
            TouchStorageRevision(memberKey, 0);
        else
            TouchStorageRevision(0, memberKey);

        SendShareOk(handler, Acore::StringFormat("{} has been removed from your shared bank.", memberName));
        SendShareOpen(handler, player);

        std::string const ownerName = GetDisplayNameByKey(ownerKey);
        NotifyPlayersByKey(memberKey, Acore::StringFormat("RBANK:SHARE:KICKED:{}", SanitizeProtocolText(ownerName)));

        LOG_INFO("module", "ReagentBankAccount: key {} was removed from key {}'s shared bank.", memberKey, ownerKey);
    }

    static void SendUsage(ChatHandler* handler)
    {
        SendError(handler, "Usage: .rbank open [ctx <requestId>] | list <categoryId> [page] [id|name|amount|amount_asc] [ctx <expectedRevision> <requestId>] | search <page> <sort> <categoryId|0> [ctx <expectedRevision> <requestId>] <item name or ID> | preview deposit all|category <categoryId> | check recipe <requestId> <itemEntry> <amountPerCraft> [...] | deposit all|category <categoryId>|item <itemEntry> <amount>|items <itemEntry> <amount> [...] | withdraw all|category <categoryId>|item <itemEntry> <one|stack|all|exact <amount>>|needed <itemEntry> <amount> [...] | share [open|invite <name>|accept|decline|leave|kick <name>]");
    }
}

class mod_reagent_bank_account_commandscript : public CommandScript
{
public:
    mod_reagent_bank_account_commandscript() : CommandScript("mod_reagent_bank_account_commandscript") {}

    ChatCommandTable GetCommands() const override
    {
        static ChatCommandTable commandTable =
        {
            { "rbank", HandleRBankCommand, SEC_PLAYER, Console::No }
        };

        return commandTable;
    }

private:
    static bool HandleRBankCommand(ChatHandler* handler, char const* args)
    {
        std::lock_guard<std::mutex> bankGuard(g_reagentBankMutex);

        Player* player = handler && handler->GetSession() ? handler->GetSession()->GetPlayer() : nullptr;
        if (!player)
            return false;

        if (!g_reagentBankStorageReady)
        {
            ReagentBank::SendError(handler, "Reagent bank storage is not initialized yet.");
            return true;
        }

        if (!g_reagentBankEnabled)
        {
            ReagentBank::SendError(handler, "The reagent bank is disabled.");
            return true;
        }

        std::vector<std::string> tokens = ReagentBank::Tokenize(args);

        if (tokens.empty())
        {
            ReagentBank::SendRoot(handler, player);
            return true;
        }

        std::string command = ReagentBank::ToLower(tokens[0]);

        if (command == "open" || command == "root")
        {
            uint32 requestId = 0;
            if (tokens.size() >= 2 && ReagentBank::ToLower(tokens[1]) == "ctx" &&
                (tokens.size() < 3 || !ReagentBank::TryParseUInt32(tokens[2], requestId)))
            {
                ReagentBank::SendError(handler, "Invalid root request context.");
                return true;
            }

            ReagentBank::SendRoot(handler, player, requestId);
            return true;
        }

        if (command == "list")
        {
            if (tokens.size() < 2)
            {
                ReagentBank::SendRoot(handler, player);
                return true;
            }

            uint32 category = 0;
            if (!ReagentBank::TryParseUInt32(tokens[1], category) || !ReagentBank::IsCategory(category))
            {
                ReagentBank::SendError(handler, "Unknown reagent category.");
                ReagentBank::SendRoot(handler, player);
                return true;
            }

            uint32 page = 0;
            if (tokens.size() >= 3 && !ReagentBank::TryParseUInt32(tokens[2], page))
                page = 0;

            ReagentBank::SortMode sortMode = ReagentBank::SortMode::Id;
            if (tokens.size() >= 4)
                sortMode = ReagentBank::ParseSortMode(tokens[3]);

            uint32 expectedRevision = 0;
            uint32 requestId = 0;
            if (tokens.size() >= 5 && ReagentBank::ToLower(tokens[4]) == "ctx" &&
                (tokens.size() < 7 ||
                 !ReagentBank::TryParseUInt32(tokens[5], expectedRevision) ||
                 !ReagentBank::TryParseUInt32(tokens[6], requestId)))
            {
                ReagentBank::SendError(handler, "Invalid list revision context.");
                return true;
            }

            ReagentBank::SendCategory(handler, player, category, page, sortMode, expectedRevision, requestId);
            return true;
        }

        if (command == "search")
        {
            if (tokens.size() < 5)
            {
                ReagentBank::SendError(handler, "Usage: .rbank search <page> <id|name|amount|amount_asc> <categoryId|0> <item name or ID>");
                return true;
            }

            uint32 page = 0;
            if (!ReagentBank::TryParseUInt32(tokens[1], page))
                page = 0;

            ReagentBank::SortMode const sortMode = ReagentBank::ParseSortMode(tokens[2]);

            uint32 category = 0;
            if (!ReagentBank::TryParseUInt32(tokens[3], category) || (category && !ReagentBank::IsCategory(category)))
            {
                ReagentBank::SendError(handler, "Unknown reagent category.");
                return true;
            }

            uint32 expectedRevision = 0;
            uint32 requestId = 0;
            std::size_t queryStart = 4;
            if (ReagentBank::ToLower(tokens[4]) == "ctx")
            {
                if (tokens.size() < 8 ||
                    !ReagentBank::TryParseUInt32(tokens[5], expectedRevision) ||
                    !ReagentBank::TryParseUInt32(tokens[6], requestId))
                {
                    ReagentBank::SendError(handler, "Invalid search revision context.");
                    return true;
                }

                queryStart = 7;
            }

            std::string query;
            for (std::size_t index = queryStart; index < tokens.size(); ++index)
            {
                if (!query.empty())
                    query += ' ';
                query += tokens[index];
            }

            ReagentBank::SendSearch(handler, player, page, sortMode, category, query, expectedRevision, requestId);
            return true;
        }


        if (command == "preview")
        {
            if (tokens.size() < 3 || ReagentBank::ToLower(tokens[1]) != "deposit")
            {
                ReagentBank::SendError(handler, "Usage: .rbank preview deposit all|category <categoryId>");
                return true;
            }

            std::string scope = ReagentBank::ToLower(tokens[2]);

            if (scope == "all")
            {
                ReagentBank::ItemAmountMap previewItems;
                bool overflowed = false;
                bool storageError = false;
                uint64 total = ReagentBank::CollectDepositPreview(player, 0, previewItems, overflowed, storageError);

                if (storageError)
                {
                    ReagentBank::SendError(handler, "The reagent bank could not load a complete item snapshot. No items were changed.");
                    return true;
                }

                ReagentBank::SendDepositPreview(handler, "all", 0, previewItems);

                if (!total && overflowed)
                    ReagentBank::SendError(handler, "No reagents can be deposited because the reagent bank cap was reached for the matching item(s).");

                return true;
            }

            if (scope == "category")
            {
                if (tokens.size() < 4)
                {
                    ReagentBank::SendError(handler, "Usage: .rbank preview deposit category <categoryId>");
                    return true;
                }

                uint32 category = 0;
                if (!ReagentBank::TryParseUInt32(tokens[3], category) || !ReagentBank::IsCategory(category))
                {
                    ReagentBank::SendError(handler, "Unknown reagent category.");
                    ReagentBank::SendRoot(handler, player);
                    return true;
                }

                ReagentBank::ItemAmountMap previewItems;
                bool overflowed = false;
                bool storageError = false;
                uint64 total = ReagentBank::CollectDepositPreview(player, category, previewItems, overflowed, storageError);

                if (storageError)
                {
                    ReagentBank::SendError(handler, "The reagent bank could not load a complete item snapshot. No items were changed.");
                    return true;
                }

                ReagentBank::SendDepositPreview(handler, "category", category, previewItems);

                if (!total && overflowed)
                    ReagentBank::SendError(handler, "No reagents can be deposited because the reagent bank cap was reached for the matching item(s).");

                return true;
            }

            ReagentBank::SendError(handler, "Usage: .rbank preview deposit all|category <categoryId>");
            return true;
        }

        if (command == "check")
        {
            if (tokens.size() < 5 || ReagentBank::ToLower(tokens[1]) != "recipe")
            {
                ReagentBank::SendError(handler, "Usage: .rbank check recipe <requestId> <itemEntry> <amountPerCraft> [itemEntry amountPerCraft ...]");
                return true;
            }

            uint32 requestId = 0;
            if (!ReagentBank::TryParseUInt32(tokens[2], requestId))
            {
                ReagentBank::SendError(handler, "Invalid recipe check request id.");
                return true;
            }

            std::vector<std::pair<uint32, uint32>> requestedItems;
            if (!ReagentBank::TryParseItemAmountPairs(tokens, 3, requestedItems))
            {
                ReagentBank::SendError(handler, "Usage: .rbank check recipe <requestId> <itemEntry> <amountPerCraft> [itemEntry amountPerCraft ...]");
                return true;
            }

            ReagentBank::SendRecipeCheck(handler, player, requestId, requestedItems);
            return true;
        }

        if (command == "deposit")
        {
            if (tokens.size() < 2)
            {
                ReagentBank::SendUsage(handler);
                return true;
            }

            std::string scope = ReagentBank::ToLower(tokens[1]);

            if (scope == "all")
            {
                ReagentBank::ItemAmountMap deposited;
                bool overflowed = false;
                bool storageError = false;
                uint64 total = ReagentBank::Deposit(player, 0, deposited, overflowed, storageError);

                if (storageError)
                {
                    ReagentBank::SendError(handler, "The reagent bank could not load a complete item snapshot. No items were changed.");
                    return true;
                }

                ReagentBank::SendTransaction(handler, "deposit", deposited);

                if (total)
                    ReagentBank::SendOk(handler, overflowed
                        ? Acore::StringFormat("Deposited {} reagent(s). Some stacks were skipped because the bank cap was reached.", total)
                        : Acore::StringFormat("Deposited {} reagent(s).", total));
                else if (overflowed)
                    ReagentBank::SendError(handler, "No reagents were deposited because the reagent bank cap was reached for the matching item(s).");
                else
                    ReagentBank::SendOk(handler, "No matching reagents were found in your bags.");

                ReagentBank::SendRoot(handler, player);
                return true;
            }

            if (scope == "category")
            {
                if (tokens.size() < 3)
                {
                    ReagentBank::SendUsage(handler);
                    return true;
                }

                uint32 category = 0;
                if (!ReagentBank::TryParseUInt32(tokens[2], category) || !ReagentBank::IsCategory(category))
                {
                    ReagentBank::SendError(handler, "Unknown reagent category.");
                    ReagentBank::SendRoot(handler, player);
                    return true;
                }

                ReagentBank::ItemAmountMap deposited;
                bool overflowed = false;
                bool storageError = false;
                uint64 total = ReagentBank::Deposit(player, category, deposited, overflowed, storageError);

                if (storageError)
                {
                    ReagentBank::SendError(handler, "The reagent bank could not load a complete item snapshot. No items were changed.");
                    return true;
                }

                ReagentBank::SendTransaction(handler, "deposit", deposited);

                if (total)
                    ReagentBank::SendOk(handler, overflowed
                        ? Acore::StringFormat("Deposited {} reagent(s). Some stacks were skipped because the bank cap was reached.", total)
                        : Acore::StringFormat("Deposited {} reagent(s).", total));
                else if (overflowed)
                    ReagentBank::SendError(handler, "No reagents were deposited because the reagent bank cap was reached for the matching item(s).");
                else
                    ReagentBank::SendOk(handler, "No matching reagents were found in your bags.");

                ReagentBank::SendCategory(handler, player, category, 0);
                return true;
            }

            if (scope == "item")
            {
                if (tokens.size() < 4)
                {
                    ReagentBank::SendUsage(handler);
                    return true;
                }

                uint32 itemEntry = 0;
                uint32 amount = 0;
                if (!ReagentBank::TryParseUInt32(tokens[2], itemEntry) || !ReagentBank::TryParseUInt32(tokens[3], amount) || !itemEntry || !amount)
                {
                    ReagentBank::SendError(handler, "Usage: .rbank deposit item <itemEntry> <amount>");
                    return true;
                }

                std::vector<std::pair<uint32, uint32>> requestedItems;
                requestedItems.emplace_back(itemEntry, amount);

                ReagentBank::ItemAmountMap deposited;
                bool overflowed = false;
                bool storageError = false;
                uint64 total = ReagentBank::DepositSpecificItems(player, requestedItems, deposited, overflowed, storageError);

                if (storageError)
                {
                    ReagentBank::SendError(handler, "The reagent bank could not load a complete item snapshot. No items were changed.");
                    return true;
                }

                ReagentBank::SendTransaction(handler, "deposit", deposited);

                if (total)
                    ReagentBank::SendOk(handler, overflowed
                        ? Acore::StringFormat("Deposited {} reagent(s). Some amount was skipped because the bank cap was reached.", total)
                        : Acore::StringFormat("Deposited {} reagent(s).", total));
                else if (overflowed)
                    ReagentBank::SendError(handler, "No reagents were deposited because the reagent bank cap was reached for the matching item(s).");
                else
                    ReagentBank::SendOk(handler, "No matching reagents were found in your bags.");

                return true;
            }

            if (scope == "items")
            {
                std::vector<std::pair<uint32, uint32>> requestedItems;
                if (!ReagentBank::TryParseItemAmountPairs(tokens, 2, requestedItems))
                {
                    ReagentBank::SendError(handler, "Usage: .rbank deposit items <itemEntry> <amount> [itemEntry amount ...]");
                    return true;
                }

                ReagentBank::ItemAmountMap deposited;
                bool overflowed = false;
                bool storageError = false;
                uint64 total = ReagentBank::DepositSpecificItems(player, requestedItems, deposited, overflowed, storageError);

                if (storageError)
                {
                    ReagentBank::SendError(handler, "The reagent bank could not load a complete item snapshot. No items were changed.");
                    return true;
                }

                ReagentBank::SendTransaction(handler, "deposit", deposited);

                if (total)
                    ReagentBank::SendOk(handler, overflowed
                        ? Acore::StringFormat("Deposited {} reagent leftover(s). Some amount was skipped because the bank cap was reached.", total)
                        : Acore::StringFormat("Deposited {} reagent leftover(s).", total));
                else if (overflowed)
                    ReagentBank::SendError(handler, "No leftover reagents were deposited because the reagent bank cap was reached for the matching item(s).");
                else
                    ReagentBank::SendOk(handler, "No matching leftover reagents were found in your bags.");

                return true;
            }

            ReagentBank::SendUsage(handler);
            return true;
        }

        if (command == "withdraw")
        {
            if (tokens.size() < 2)
            {
                ReagentBank::SendUsage(handler);
                return true;
            }

            std::string scope = ReagentBank::ToLower(tokens[1]);

            if (scope == "all")
            {
                bool stoppedForBagSpace = false;
                ReagentBank::ItemAmountMap withdrawn;
                bool storageError = false;
                uint64 total = ReagentBank::WithdrawAll(player, stoppedForBagSpace, withdrawn, storageError);

                if (storageError)
                {
                    ReagentBank::SendError(handler, "The reagent bank could not load a complete item snapshot. No items were changed.");
                    return true;
                }

                ReagentBank::SendTransaction(handler, "withdraw", withdrawn);

                if (total)
                    ReagentBank::SendOk(handler, stoppedForBagSpace
                        ? Acore::StringFormat("Withdrew {} reagent(s). Your bags are now full.", total)
                        : Acore::StringFormat("Withdrew {} reagent(s).", total));
                else
                    ReagentBank::SendOk(handler, "No reagents were withdrawn.");

                ReagentBank::SendRoot(handler, player);
                return true;
            }

            if (scope == "category")
            {
                if (tokens.size() < 3)
                {
                    ReagentBank::SendUsage(handler);
                    return true;
                }

                uint32 category = 0;
                if (!ReagentBank::TryParseUInt32(tokens[2], category) || !ReagentBank::IsCategory(category))
                {
                    ReagentBank::SendError(handler, "Unknown reagent category.");
                    ReagentBank::SendRoot(handler, player);
                    return true;
                }

                bool stoppedForBagSpace = false;
                ReagentBank::ItemAmountMap withdrawn;
                bool storageError = false;
                uint64 total = ReagentBank::WithdrawCategory(player, category, stoppedForBagSpace, withdrawn, storageError);

                if (storageError)
                {
                    ReagentBank::SendError(handler, "The reagent bank could not load a complete item snapshot. No items were changed.");
                    return true;
                }

                ReagentBank::SendTransaction(handler, "withdraw", withdrawn);

                if (total)
                    ReagentBank::SendOk(handler, stoppedForBagSpace
                        ? Acore::StringFormat("Withdrew {} reagent(s). Your bags are now full.", total)
                        : Acore::StringFormat("Withdrew {} reagent(s).", total));
                else
                    ReagentBank::SendOk(handler, "No reagents were withdrawn.");

                ReagentBank::SendCategory(handler, player, category, 0);
                return true;
            }

            if (scope == "item")
            {
                if (tokens.size() < 4)
                {
                    ReagentBank::SendUsage(handler);
                    return true;
                }

                uint32 itemEntry = 0;
                if (!ReagentBank::TryParseUInt32(tokens[2], itemEntry))
                {
                    ReagentBank::SendError(handler, "Invalid item entry.");
                    ReagentBank::SendRoot(handler, player);
                    return true;
                }

                uint32 returnCategory = 0;
                uint32 returnPage = 0;
                bool stoppedForBagSpace = false;
                bool storageError = false;
                uint32 total = 0;
                ReagentBank::ItemAmountMap withdrawn;

                std::string modeText = ReagentBank::ToLower(tokens[3]);
                if (modeText == "exact")
                {
                    if (tokens.size() < 5)
                    {
                        ReagentBank::SendUsage(handler);
                        return true;
                    }

                    uint32 amount = 0;
                    if (!ReagentBank::TryParseUInt32(tokens[4], amount) || !amount)
                    {
                        ReagentBank::SendError(handler, "Invalid exact withdraw amount.");
                        return true;
                    }

                    if (tokens.size() >= 6)
                        ReagentBank::TryParseUInt32(tokens[5], returnCategory);
                    if (tokens.size() >= 7)
                        ReagentBank::TryParseUInt32(tokens[6], returnPage);

                    total = ReagentBank::WithdrawItemAmount(
                        player, itemEntry, amount, stoppedForBagSpace, withdrawn, storageError);
                }
                else
                {
                    ReagentBank::WithdrawMode mode;
                    if (!ReagentBank::ParseWithdrawMode(modeText, mode))
                    {
                        ReagentBank::SendError(handler, "Invalid withdraw mode.");
                        ReagentBank::SendRoot(handler, player);
                        return true;
                    }

                    if (tokens.size() >= 5)
                        ReagentBank::TryParseUInt32(tokens[4], returnCategory);
                    if (tokens.size() >= 6)
                        ReagentBank::TryParseUInt32(tokens[5], returnPage);

                    total = ReagentBank::WithdrawItem(
                        player, itemEntry, mode, stoppedForBagSpace, withdrawn, storageError);
                }

                if (storageError)
                {
                    ReagentBank::SendError(handler, "The reagent bank could not load the requested item. No items were changed.");
                    return true;
                }

                ReagentBank::SendTransaction(handler, "withdraw", withdrawn);

                if (total)
                    ReagentBank::SendOk(handler, stoppedForBagSpace
                        ? Acore::StringFormat("Withdrew {} item(s). Your bags are now full.", total)
                        : Acore::StringFormat("Withdrew {} item(s).", total));
                else
                    ReagentBank::SendOk(handler, "No item was withdrawn.");

                if (returnCategory && ReagentBank::IsCategory(returnCategory))
                    ReagentBank::SendCategory(handler, player, returnCategory, returnPage);
                else
                    ReagentBank::SendRoot(handler, player);

                return true;
            }

            if (scope == "needed")
            {
                std::vector<std::pair<uint32, uint32>> requestedItems;
                if (!ReagentBank::TryParseItemAmountPairs(tokens, 2, requestedItems))
                {
                    ReagentBank::SendError(handler, "Usage: .rbank withdraw needed <itemEntry> <amount> [itemEntry amount ...]");
                    return true;
                }

                bool stoppedForBagSpace = false;
                uint32 incompleteItems = 0;
                ReagentBank::ItemAmountMap withdrawn;
                bool storageError = false;
                uint64 total = ReagentBank::WithdrawSpecificItems(
                    player, requestedItems, stoppedForBagSpace, incompleteItems, withdrawn, storageError);

                if (storageError)
                {
                    ReagentBank::SendError(handler, "The reagent bank could not load a complete item snapshot. No items were changed.");
                    return true;
                }

                ReagentBank::SendTransaction(handler, "withdraw", withdrawn);

                if (total)
                {
                    if (stoppedForBagSpace)
                        ReagentBank::SendOk(handler, Acore::StringFormat("Withdrew {} needed reagent(s). Your bags are now full.", total));
                    else if (incompleteItems)
                        ReagentBank::SendOk(handler, Acore::StringFormat("Withdrew {} needed reagent(s). Some requested reagents were not fully available.", total));
                    else
                        ReagentBank::SendOk(handler, Acore::StringFormat("Withdrew {} needed reagent(s).", total));
                }
                else
                    ReagentBank::SendOk(handler, "No needed reagents were withdrawn.");

                return true;
            }

            ReagentBank::SendUsage(handler);
            return true;
        }

        if (command == "share")
        {
            if (!g_reagentBankSharingEnabled)
            {
                ReagentBank::SendProtocol(handler, "RBANK:SHARE:ERR:Sharing is not enabled on this server.");
                return true;
            }

            if (tokens.size() < 2 || ReagentBank::ToLower(tokens[1]) == "open")
            {
                ReagentBank::SendShareOpen(handler, player);
                return true;
            }

            std::string shareCmd = ReagentBank::ToLower(tokens[1]);

            if (shareCmd == "invite")
            {
                if (tokens.size() < 3)
                {
                    ReagentBank::SendShareError(handler, "Usage: .rbank share invite <character_name>");
                    return true;
                }

                ReagentBank::HandleShareInvite(handler, player, tokens[2]);
                return true;
            }

            if (shareCmd == "accept")
            {
                ReagentBank::HandleShareAccept(handler, player);
                return true;
            }

            if (shareCmd == "decline")
            {
                ReagentBank::HandleShareDecline(handler, player);
                return true;
            }

            if (shareCmd == "leave")
            {
                ReagentBank::HandleShareLeave(handler, player);
                return true;
            }

            if (shareCmd == "kick")
            {
                if (tokens.size() < 3)
                {
                    ReagentBank::SendShareError(handler, "Usage: .rbank share kick <character_name>");
                    return true;
                }

                ReagentBank::HandleShareKick(handler, player, tokens[2]);
                return true;
            }

            ReagentBank::SendShareError(handler, "Usage: .rbank share [open|invite <name>|accept|decline|leave|kick <name>]");
            return true;
        }

        if (command == "help")
        {
            ReagentBank::SendUsage(handler);
            ReagentBank::SendRoot(handler, player);
            return true;
        }

        ReagentBank::SendUsage(handler);
        return true;
    }
};

class mod_reagent_bank_account_worldscript : public WorldScript
{
public:
    mod_reagent_bank_account_worldscript() : WorldScript("mod_reagent_bank_account_worldscript") {}

    void OnAfterConfigLoad(bool reload) override
    {
        std::lock_guard<std::mutex> bankGuard(g_reagentBankMutex);
        ReagentBank::LoadConfig();

        if (reload)
        {
            g_reagentBankStorageReady = ReagentBank::EnsureStorageModeMatchesConfig();
            if (!g_reagentBankStorageReady)
                return;

            if (!ReagentBank::RepairStoredItemMetadata())
            {
                g_reagentBankStorageReady = false;
                return;
            }
            if (!ReagentBank::LoadDepositExclusions())
            {
                g_reagentBankStorageReady = false;
                return;
            }
            // Existing memberships still own the routed storage even when new
            // sharing actions are disabled. Always load them or their bank
            // appears empty after a restart/config reload.
            if (!ReagentBank::LoadShareMembers())
            {
                g_reagentBankStorageReady = false;
                return;
            }
            LOG_INFO("module", "Standalone Reagent Bank config reloaded. Enabled: {}, AccountWide: {}, AutoMigrate: {}, MaxItemsPerPage: {}",
                g_reagentBankEnabled ? "yes" : "no",
                g_accountWideReagentBank ? "yes" : "no",
                g_reagentBankAutoMigrate ? "yes" : "no",
                g_reagentBankMaxItemsPerPage);
        }
    }

    void OnStartup() override
    {
        std::lock_guard<std::mutex> bankGuard(g_reagentBankMutex);
        ReagentBank::LoadConfig();
        // Only this startup hook can clear items. Config reload must never empty an online bank.
        g_reagentBankStorageReady = false;
        if (!ReagentBank::EmptyBanksOnStartup())
            return;
        g_reagentBankStorageReady = ReagentBank::EnsureStorageModeMatchesConfig();
        if (!g_reagentBankStorageReady)
            return;

        if (!ReagentBank::RepairStoredItemMetadata())
        {
            g_reagentBankStorageReady = false;
            return;
        }
        if (!ReagentBank::LoadDepositExclusions())
        {
            g_reagentBankStorageReady = false;
            return;
        }
        if (!ReagentBank::LoadShareMembers())
        {
            g_reagentBankStorageReady = false;
            return;
        }

        LOG_INFO("module", "Standalone Reagent Bank command module loaded. Enabled: {}, AccountWide: {}, AutoMigrate: {}, MaxItemsPerPage: {}",
            g_reagentBankEnabled ? "yes" : "no",
            g_accountWideReagentBank ? "yes" : "no",
            g_reagentBankAutoMigrate ? "yes" : "no",
            g_reagentBankMaxItemsPerPage);
    }
};

class mod_reagent_bank_account_playerscript : public PlayerScript
{
public:
    mod_reagent_bank_account_playerscript() : PlayerScript("mod_reagent_bank_account_playerscript") {}

    void OnPlayerLogin(Player* player) override
    {
        std::lock_guard<std::mutex> bankGuard(g_reagentBankMutex);
        if (!g_reagentBankEnabled || !g_reagentBankStorageReady || !g_reagentBankSharingEnabled)
            return;

        uint32 const loginKey = ReagentBank::GetShareKey(player);

        QueryResult result = CharacterDatabase.Query(
            "SELECT inviter_key FROM mod_reagent_bank_share_invites WHERE invitee_key = {} LIMIT 1",
            loginKey);

        if (!result)
            return;

        uint32 const inviterKey = (*result)[0].Get<uint32>();
        std::string const inviterName = ReagentBank::GetDisplayNameByKey(inviterKey);

        if (inviterName.empty())
            return;

        ChatHandler handler(player->GetSession());
        ReagentBank::SendProtocol(&handler, Acore::StringFormat("RBANK:SHARE:INVITE:{}",
            ReagentBank::SanitizeProtocolText(inviterName)));
    }
};

void AddSC_mod_reagent_bank_account()
{
    new mod_reagent_bank_account_worldscript();
    new mod_reagent_bank_account_commandscript();
    new mod_reagent_bank_account_playerscript();
}
