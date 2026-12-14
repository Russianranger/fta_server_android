/*
 * mod-starter-food-water
 *
 * Replaces the DBC starter food and water for individually configured classes.
 */

#include "Bag.h"
#include "Config.h"
#include "DBCStores.h"
#include "Item.h"
#include "ItemTemplate.h"
#include "Log.h"
#include "ObjectMgr.h"
#include "Player.h"
#include "ScriptMgr.h"
#include "StringConvert.h"
#include "Tokenize.h"

#include <algorithm>
#include <array>
#include <cctype>
#include <mutex>
#include <optional>
#include <string>
#include <string_view>
#include <unordered_set>
#include <utility>
#include <vector>

namespace StarterFoodWater
{
    constexpr std::size_t MAX_CONFIGURED_ITEMS = 4;
    constexpr int32 UNLIMITED_ITEM_MAX_COUNT = 2147483647;
    constexpr std::size_t MAX_PROBE_STACKS =
        (INVENTORY_SLOT_ITEM_END - INVENTORY_SLOT_ITEM_START) +
        ((INVENTORY_SLOT_BAG_END - INVENTORY_SLOT_BAG_START) * MAX_BAG_SIZE);

    struct ItemAmount
    {
        uint32 ItemId = 0;
        uint32 Count = 0;
    };

    struct StoredAllocation
    {
        uint16 Position = 0;
        uint32 ItemId = 0;
        uint32 Count = 0;
    };

    struct DestinationSnapshot
    {
        uint16 Position = 0;
        uint32 CountBefore = 0;
        uint32 ExpectedIncrease = 0;
    };

    struct LimitCategoryAmount
    {
        uint32 CategoryId = 0;
        uint64 Count = 0;
    };

    struct ClassDefinition
    {
        uint8 ClassId;
        char const* Name;
        char const* ConfigKey;
    };

    constexpr std::array<ClassDefinition, 10> CLASS_DEFINITIONS =
    {{
        { CLASS_WARRIOR, "Warrior", "StarterFoodWater.Items.Warrior" },
        { CLASS_PALADIN, "Paladin", "StarterFoodWater.Items.Paladin" },
        { CLASS_HUNTER, "Hunter", "StarterFoodWater.Items.Hunter" },
        { CLASS_ROGUE, "Rogue", "StarterFoodWater.Items.Rogue" },
        { CLASS_PRIEST, "Priest", "StarterFoodWater.Items.Priest" },
        { CLASS_DEATH_KNIGHT, "Death Knight", "StarterFoodWater.Items.DeathKnight" },
        { CLASS_SHAMAN, "Shaman", "StarterFoodWater.Items.Shaman" },
        { CLASS_MAGE, "Mage", "StarterFoodWater.Items.Mage" },
        { CLASS_WARLOCK, "Warlock", "StarterFoodWater.Items.Warlock" },
        { CLASS_DRUID, "Druid", "StarterFoodWater.Items.Druid" }
    }};

    struct ClassReplacement
    {
        bool Configured = false;
        bool SyntaxValid = false;
        bool Active = false;
        std::vector<ItemAmount> Items;
    };

    struct Settings
    {
        bool Enabled = true;
        std::array<ClassReplacement, MAX_CLASSES> Replacements;
    };

    Settings gSettings;
    std::mutex gSettingsMutex;

    std::string_view Trim(std::string_view value)
    {
        while (!value.empty() && std::isspace(static_cast<unsigned char>(value.front())))
            value.remove_prefix(1);

        while (!value.empty() && std::isspace(static_cast<unsigned char>(value.back())))
            value.remove_suffix(1);

        return value;
    }

    bool ParseClassReplacement(ClassDefinition const& definition, std::string const& rawValue,
        ClassReplacement& replacement)
    {
        std::string_view const value = Trim(rawValue);
        if (value.empty())
            return true;

        replacement.Configured = true;

        std::vector<std::string_view> const entries = Acore::Tokenize(value, ',', true);
        if (entries.empty() || entries.size() > MAX_CONFIGURED_ITEMS)
        {
            LOG_ERROR("module.starter_food_water",
                "{} must contain between 1 and {} comma-separated entries in <itemid>;<number> format. "
                "The {} starter food/water replacement was disabled.",
                definition.ConfigKey, MAX_CONFIGURED_ITEMS, definition.Name);
            return false;
        }

        std::unordered_set<uint32> itemIds;

        for (std::string_view entry : entries)
        {
            entry = Trim(entry);
            std::vector<std::string_view> const fields = Acore::Tokenize(entry, ';', true);
            if (fields.size() != 2)
            {
                LOG_ERROR("module.starter_food_water",
                    "{} contains invalid entry '{}'. Every entry must be exactly <itemid>;<number>. "
                    "The {} starter food/water replacement was disabled.",
                    definition.ConfigKey, entry, definition.Name);
                return false;
            }

            Optional<uint32> const itemId = Acore::StringTo<uint32>(Trim(fields[0]));
            Optional<uint32> const count = Acore::StringTo<uint32>(Trim(fields[1]));
            if (!itemId || !count || *itemId == 0 || *count == 0)
            {
                LOG_ERROR("module.starter_food_water",
                    "{} contains invalid entry '{}'. Item IDs and counts must be positive decimal numbers. "
                    "The {} starter food/water replacement was disabled.",
                    definition.ConfigKey, entry, definition.Name);
                return false;
            }

            if (!itemIds.insert(*itemId).second)
            {
                LOG_ERROR("module.starter_food_water",
                    "{} contains duplicate item ID {}. Each of the maximum {} entries must use a distinct item ID. "
                    "The {} starter food/water replacement was disabled.",
                    definition.ConfigKey, *itemId, MAX_CONFIGURED_ITEMS, definition.Name);
                return false;
            }

            replacement.Items.push_back({ *itemId, *count });
        }

        replacement.SyntaxValid = true;
        return true;
    }

    bool IsFoodOrDrink(ItemTemplate const* itemTemplate)
    {
        if (!itemTemplate || itemTemplate->Class != ITEM_CLASS_CONSUMABLE ||
            itemTemplate->SubClass != ITEM_SUBCLASS_FOOD)
            return false;

        uint32 const category = itemTemplate->Spells[0].SpellCategory;
        return category == SPELL_CATEGORY_FOOD || category == SPELL_CATEGORY_DRINK;
    }

    void ValidateSettings(Settings& settings)
    {
        std::size_t activeClasses = 0;

        for (ClassDefinition const& definition : CLASS_DEFINITIONS)
        {
            ClassReplacement& replacement = settings.Replacements[definition.ClassId];
            replacement.Active = false;

            if (!replacement.Configured || !replacement.SyntaxValid)
                continue;

            bool valid = true;
            for (ItemAmount const& item : replacement.Items)
            {
                ItemTemplate const* itemTemplate = sObjectMgr->GetItemTemplate(item.ItemId);
                if (!itemTemplate)
                {
                    LOG_ERROR("module.starter_food_water",
                        "{} references unknown item ID {}. The {} starter food/water replacement was disabled.",
                        definition.ConfigKey, item.ItemId, definition.Name);
                    valid = false;
                    break;
                }

                if (itemTemplate->MaxCount > 0 && itemTemplate->MaxCount != UNLIMITED_ITEM_MAX_COUNT &&
                    item.Count > static_cast<uint32>(itemTemplate->MaxCount))
                {
                    LOG_ERROR("module.starter_food_water",
                        "{} requests {} of item ID {}, exceeding that item's maximum count of {}. "
                        "The {} starter food/water replacement was disabled.",
                        definition.ConfigKey, item.Count, item.ItemId, itemTemplate->MaxCount, definition.Name);
                    valid = false;
                    break;
                }
            }

            if (valid)
            {
                replacement.Active = true;
                ++activeClasses;
            }
        }

        LOG_INFO("module.starter_food_water",
            "Starter food/water module is {} with {} active class replacement(s).",
            settings.Enabled ? "enabled" : "disabled", activeClasses);
    }

    void PublishSettings(Settings settings)
    {
        std::lock_guard<std::mutex> lock(gSettingsMutex);
        gSettings = std::move(settings);
    }

    void LoadSettings(bool reload)
    {
        Settings settings;
        settings.Enabled = sConfigMgr->GetOption<bool>("StarterFoodWater.Enable", true);

        for (ClassDefinition const& definition : CLASS_DEFINITIONS)
        {
            std::string const value = sConfigMgr->GetOption<std::string>(definition.ConfigKey, "", false);
            ParseClassReplacement(definition, value, settings.Replacements[definition.ClassId]);
        }

        // The initial config load occurs before item_template is available. A reload occurs after startup.
        if (reload)
            ValidateSettings(settings);

        PublishSettings(std::move(settings));
    }

    void ValidateInitialSettings()
    {
        Settings settings;
        {
            std::lock_guard<std::mutex> lock(gSettingsMutex);
            settings = gSettings;
        }

        ValidateSettings(settings);
        PublishSettings(std::move(settings));
    }

    std::optional<ClassReplacement> GetActiveReplacement(uint8 classId)
    {
        if (classId >= MAX_CLASSES)
            return std::nullopt;

        std::lock_guard<std::mutex> lock(gSettingsMutex);
        if (!gSettings.Enabled || !gSettings.Replacements[classId].Active)
            return std::nullopt;

        return gSettings.Replacements[classId];
    }

    uint32 GetDefaultStarterCount(Player const* player, ItemTemplate const* itemTemplate)
    {
        uint32 count = 0;

        switch (itemTemplate->Spells[0].SpellCategory)
        {
            case SPELL_CATEGORY_FOOD:
                count = player->IsClass(CLASS_DEATH_KNIGHT, CLASS_CONTEXT_INIT) ? 10 : 4;
                break;
            case SPELL_CATEGORY_DRINK:
                count = 2;
                break;
            default:
                return 0;
        }

        return std::min(count, itemTemplate->GetMaxStackSize());
    }

    void AddOrIncrease(std::vector<ItemAmount>& items, uint32 itemId, uint32 count)
    {
        auto const existing = std::find_if(items.begin(), items.end(), [itemId](ItemAmount const& item)
        {
            return item.ItemId == itemId;
        });

        if (existing != items.end())
            existing->Count += count;
        else
            items.push_back({ itemId, count });
    }

    std::vector<ItemAmount> GetDefaultStarterItems(Player const* player)
    {
        std::vector<ItemAmount> items;
        CharStartOutfitEntry const* outfit = GetCharStartOutfitEntry(
            player->getRace(), player->getClass(), player->getGender());
        if (!outfit)
            return items;

        for (uint8 index = 0; index < MAX_OUTFIT_ITEMS; ++index)
        {
            if (outfit->ItemId[index] <= 0)
                continue;

            uint32 const itemId = static_cast<uint32>(outfit->ItemId[index]);
            ItemTemplate const* itemTemplate = sObjectMgr->GetItemTemplate(itemId);
            if (!IsFoodOrDrink(itemTemplate))
                continue;

            uint32 const count = GetDefaultStarterCount(player, itemTemplate);
            if (count)
                AddOrIncrease(items, itemId, count);
        }

        return items;
    }

    std::vector<ItemAmount> RemoveDefaultStarterItems(Player* player)
    {
        std::vector<ItemAmount> removedItems;

        for (ItemAmount const& item : GetDefaultStarterItems(player))
        {
            uint32 const before = player->GetItemCount(item.ItemId);
            uint32 const requested = std::min(before, item.Count);
            if (!requested)
                continue;

            player->DestroyItemCount(item.ItemId, requested, true);
            uint32 const after = player->GetItemCount(item.ItemId);
            if (after < before)
                removedItems.push_back({ item.ItemId, before - after });
        }

        return removedItems;
    }

    InventoryResult CanTakeAllReplacementItems(Player* player, ClassReplacement const& replacement)
    {
        std::vector<LimitCategoryAmount> limitCategoryAmounts;

        for (ItemAmount const& item : replacement.Items)
        {
            ItemTemplate const* itemTemplate = sObjectMgr->GetItemTemplate(item.ItemId);
            if (!itemTemplate)
                return EQUIP_ERR_ITEM_NOT_FOUND;

            if (itemTemplate->MaxCount == UNLIMITED_ITEM_MAX_COUNT)
                continue;

            if (itemTemplate->MaxCount > 0 &&
                uint64(player->GetItemCount(item.ItemId, true)) + item.Count > uint32(itemTemplate->MaxCount))
                return EQUIP_ERR_CANT_CARRY_MORE_OF_THIS;

            if (!itemTemplate->ItemLimitCategory)
                continue;

            ItemLimitCategoryEntry const* limitEntry =
                sItemLimitCategoryStore.LookupEntry(itemTemplate->ItemLimitCategory);
            if (!limitEntry)
                return EQUIP_ERR_ITEM_CANT_BE_EQUIPPED;

            if (limitEntry->mode != ITEM_LIMIT_CATEGORY_MODE_HAVE)
                continue;

            auto const existing = std::find_if(limitCategoryAmounts.begin(), limitCategoryAmounts.end(),
                [itemTemplate](LimitCategoryAmount const& amount)
            {
                return amount.CategoryId == itemTemplate->ItemLimitCategory;
            });

            if (existing != limitCategoryAmounts.end())
                existing->Count += item.Count;
            else
                limitCategoryAmounts.push_back({ itemTemplate->ItemLimitCategory, item.Count });
        }

        for (LimitCategoryAmount const& amount : limitCategoryAmounts)
        {
            ItemLimitCategoryEntry const* limitEntry = sItemLimitCategoryStore.LookupEntry(amount.CategoryId);
            if (!limitEntry)
                return EQUIP_ERR_ITEM_CANT_BE_EQUIPPED;

            if (uint64(player->GetItemCountWithLimitCategory(amount.CategoryId)) + amount.Count > limitEntry->maxCount)
                return EQUIP_ERR_ITEM_MAX_LIMIT_CATEGORY_COUNT_EXCEEDED;
        }

        return EQUIP_ERR_OK;
    }

    InventoryResult CanStoreAllReplacementItems(Player* player, ClassReplacement const& replacement)
    {
        std::vector<Item*> probeItems;
        InventoryResult result = CanTakeAllReplacementItems(player, replacement);

        if (result != EQUIP_ERR_OK)
            return result;

        for (ItemAmount const& item : replacement.Items)
        {
            ItemTemplate const* itemTemplate = sObjectMgr->GetItemTemplate(item.ItemId);
            if (!itemTemplate)
            {
                result = EQUIP_ERR_ITEM_NOT_FOUND;
                break;
            }

            uint32 remaining = item.Count;
            uint32 const maxStackSize = itemTemplate->GetMaxStackSize();
            while (remaining)
            {
                if (probeItems.size() >= MAX_PROBE_STACKS)
                {
                    result = EQUIP_ERR_INVENTORY_FULL;
                    break;
                }

                uint32 const stackCount = std::min(remaining, maxStackSize);
                Item* probeItem = Item::CreateItem(item.ItemId, stackCount, player, true);
                if (!probeItem)
                {
                    result = EQUIP_ERR_ITEM_NOT_FOUND;
                    break;
                }

                probeItems.push_back(probeItem);
                remaining -= stackCount;
            }

            if (result != EQUIP_ERR_OK)
                break;
        }

        if (result == EQUIP_ERR_OK)
        {
            uint32 itemLimitedByLimitCategory = 0;
            result = player->CanStoreItems(probeItems.data(), static_cast<int>(probeItems.size()),
                &itemLimitedByLimitCategory);
        }

        for (Item* probeItem : probeItems)
        {
            probeItem->RemoveFromUpdateQueueOf(player);
            delete probeItem;
        }

        return result;
    }

    bool StoreExactItem(Player* player, ItemAmount const& item, InventoryResult& result,
        std::vector<StoredAllocation>* allocations = nullptr)
    {
        ItemPosCountVec destinations;
        result = player->CanStoreNewItem(NULL_BAG, NULL_SLOT, destinations, item.ItemId, item.Count);
        if (result != EQUIP_ERR_OK || destinations.empty())
        {
            if (result == EQUIP_ERR_OK)
                result = EQUIP_ERR_INVENTORY_FULL;
            return false;
        }

        std::vector<DestinationSnapshot> snapshots;
        snapshots.reserve(destinations.size());
        for (ItemPosCount const& destination : destinations)
        {
            Item const* existingItem = player->GetItemByPos(destination.pos);
            uint32 const countBefore = existingItem && existingItem->GetEntry() == item.ItemId ?
                existingItem->GetCount() : 0;
            snapshots.push_back({ destination.pos, countBefore, destination.count });
        }

        Item* storedItem = player->StoreNewItem(destinations, item.ItemId, true);
        uint64 storedCount = 0;
        std::vector<StoredAllocation> storedAllocations;
        storedAllocations.reserve(snapshots.size());

        for (DestinationSnapshot const& snapshot : snapshots)
        {
            Item const* currentItem = player->GetItemByPos(snapshot.Position);
            if (!currentItem || currentItem->GetEntry() != item.ItemId ||
                currentItem->GetCount() <= snapshot.CountBefore)
                continue;

            uint32 const increase = std::min(
                currentItem->GetCount() - snapshot.CountBefore, snapshot.ExpectedIncrease);
            storedAllocations.push_back({ snapshot.Position, item.ItemId, increase });
            storedCount += increase;
        }

        if (allocations)
            allocations->insert(allocations->end(), storedAllocations.begin(), storedAllocations.end());

        if (!storedItem || storedCount != item.Count)
        {
            result = EQUIP_ERR_ITEM_NOT_FOUND;
            return false;
        }

        return true;
    }

    bool RemoveStoredAllocations(Player* player, std::vector<StoredAllocation> const& allocations)
    {
        bool success = true;

        for (auto allocation = allocations.rbegin(); allocation != allocations.rend(); ++allocation)
        {
            Item* storedItem = player->GetItemByPos(allocation->Position);
            if (!storedItem || storedItem->GetEntry() != allocation->ItemId)
            {
                LOG_ERROR("module.starter_food_water",
                    "Failed to remove rolled-back item ID {} x{} from position {} for player {}.",
                    allocation->ItemId, allocation->Count, allocation->Position,
                    player->GetGUID().ToString());
                success = false;
                continue;
            }

            uint32 remaining = allocation->Count;
            player->DestroyItemCount(storedItem, remaining, true);
            if (remaining)
            {
                LOG_ERROR("module.starter_food_water",
                    "Only removed {} of {} rolled-back item ID {} from position {} for player {}.",
                    allocation->Count - remaining, allocation->Count, allocation->ItemId,
                    allocation->Position, player->GetGUID().ToString());
                success = false;
            }
        }

        return success;
    }

    bool RestoreItems(Player* player, std::vector<ItemAmount> const& items)
    {
        bool success = true;

        for (ItemAmount const& item : items)
        {
            InventoryResult result = EQUIP_ERR_OK;
            if (!StoreExactItem(player, item, result))
            {
                LOG_ERROR("module.starter_food_water",
                    "Failed to restore starter item ID {} x{} for player {} after replacement rollback. "
                    "Inventory result: {}.",
                    item.ItemId, item.Count, player->GetGUID().ToString(), static_cast<uint32>(result));
                success = false;
            }
        }

        return success;
    }

    bool RollBackReplacement(Player* player, std::vector<StoredAllocation> const& allocations,
        std::vector<ItemAmount> const& removedItems)
    {
        bool const removedReplacements = RemoveStoredAllocations(player, allocations);
        bool const restoredOriginals = RestoreItems(player, removedItems);
        return removedReplacements && restoredOriginals;
    }

    void NotifyReplacementItems(Player* player, ClassReplacement const& replacement,
        std::vector<StoredAllocation> const& allocations)
    {
        for (ItemAmount const& item : replacement.Items)
        {
            auto const allocation = std::find_if(allocations.begin(), allocations.end(),
                [&item](StoredAllocation const& stored)
            {
                return stored.ItemId == item.ItemId;
            });

            if (allocation == allocations.end())
                continue;

            Item* storedItem = player->GetItemByPos(allocation->Position);
            if (storedItem && storedItem->GetEntry() == item.ItemId)
                player->SendNewItem(storedItem, item.Count, true, false);
        }
    }

    void ReplaceStarterItems(Player* player, ClassReplacement const& replacement)
    {
        std::vector<ItemAmount> const removedItems = RemoveDefaultStarterItems(player);
        InventoryResult const preflightResult = CanStoreAllReplacementItems(player, replacement);
        if (preflightResult != EQUIP_ERR_OK)
        {
            bool const restored = RestoreItems(player, removedItems);
            LOG_ERROR("module.starter_food_water",
                "Configured starter food/water for player {} failed the complete inventory preflight with result {}. "
                "Original starter items restored: {}.",
                player->GetGUID().ToString(), static_cast<uint32>(preflightResult), restored ? "yes" : "no");
            return;
        }

        std::vector<StoredAllocation> allocations;

        for (ItemAmount const& item : replacement.Items)
        {
            InventoryResult result = EQUIP_ERR_OK;
            if (!StoreExactItem(player, item, result, &allocations))
            {
                bool const rolledBack = RollBackReplacement(player, allocations, removedItems);
                LOG_ERROR("module.starter_food_water",
                    "Could not grant configured starter item ID {} x{} to player {} after a successful preflight. "
                    "Inventory result: {}. Rollback completed: {}.",
                    item.ItemId, item.Count, player->GetGUID().ToString(), static_cast<uint32>(result),
                    rolledBack ? "yes" : "no");
                return;
            }
        }

        NotifyReplacementItems(player, replacement, allocations);

        LOG_DEBUG("module.starter_food_water",
            "Replaced {} original starter food/water item type(s) with {} configured item type(s) for player {}.",
            removedItems.size(), replacement.Items.size(), player->GetGUID().ToString());
    }
}

class mod_starter_food_water_world : public WorldScript
{
public:
    mod_starter_food_water_world()
        : WorldScript("mod_starter_food_water_world",
            { WORLDHOOK_ON_AFTER_CONFIG_LOAD, WORLDHOOK_ON_STARTUP })
    {
    }

    void OnAfterConfigLoad(bool reload) override
    {
        StarterFoodWater::LoadSettings(reload);
    }

    void OnStartup() override
    {
        StarterFoodWater::ValidateInitialSettings();
    }
};

class mod_starter_food_water_player : public PlayerScript
{
public:
    mod_starter_food_water_player()
        : PlayerScript("mod_starter_food_water_player", { PLAYERHOOK_ON_FIRST_LOGIN })
    {
    }

    void OnPlayerFirstLogin(Player* player) override
    {
        std::optional<StarterFoodWater::ClassReplacement> const replacement =
            StarterFoodWater::GetActiveReplacement(player->getClass());
        if (!replacement)
            return;

        StarterFoodWater::ReplaceStarterItems(player, *replacement);
    }
};

void AddSC_mod_starter_food_water()
{
    new mod_starter_food_water_world();
    new mod_starter_food_water_player();
}
