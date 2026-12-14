#ifndef BOT_ITEM_USE_H
#define BOT_ITEM_USE_H

#include "Define.h"
#include "ObjectGuid.h"

#include <array>
#include <optional>
#include <vector>

namespace NPCBots
{
constexpr std::size_t ItemUseSpellSlots = 5;
// Remember depleted template weapons without confusing an empty slot with fresh default gear.
constexpr uint32 ConsumedTemplateItemMiscFirst = 1002;
constexpr uint32 ConsumedTemplateItemMiscLast = ConsumedTemplateItemMiscFirst + 2;

inline bool IsConsumedTemplateItemMisc(uint32 key)
{
    return key >= ConsumedTemplateItemMiscFirst && key <= ConsumedTemplateItemMiscLast;
}

struct ItemUseChargePlan
{
    std::array<int32, ItemUseSpellSlots> charges{};
    uint32 count = 0;
    bool changed = false;
};

inline std::optional<ItemUseChargePlan> PlanItemUseCharges(
    std::array<int32, ItemUseSpellSlots> const& configured,
    std::array<int32, ItemUseSpellSlots> const& current, uint32 count)
{
    if (!count)
        return std::nullopt;

    ItemUseChargePlan plan{ current, count, false };
    bool expendable = false;
    bool exhausted = true;
    for (std::size_t i = 0; i < configured.size(); ++i)
    {
        if (!configured[i])
            continue;
        if (!current[i] || (configured[i] < 0) != (current[i] < 0))
            return std::nullopt;

        plan.charges[i] += current[i] > 0 ? -1 : 1;
        plan.changed = true;
        expendable = expendable || configured[i] < 0;
        exhausted = exhausted && plan.charges[i] == 0;
    }

    // Positive charges disable the use effect at zero; negative charges consume an item.
    if (expendable && exhausted)
    {
        --plan.count;
        if (plan.count)
            plan.charges = configured;
    }
    return plan;
}

struct ItemUseSpell
{
    uint32 spellId = 0;
    int32 recoveryTime = -1;
    uint32 category = 0;
    int32 categoryRecoveryTime = -1;
};

struct ItemUseContext
{
    ObjectGuid itemGuid;
    ObjectGuid ownerGuid;
    uint32 itemEntry = 0;
    std::optional<uint8> equipmentSlot;
    std::vector<ItemUseSpell> spells;
    bool committed = false;
    bool consumed = false;
    bool followUpsStarted = false;
};
}

#endif
