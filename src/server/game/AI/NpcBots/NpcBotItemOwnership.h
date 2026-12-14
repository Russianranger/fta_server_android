/*
 * This file is part of the AzerothCore Project. See AUTHORS file for Copyright information
 *
 * This program is free software; you can redistribute it and/or modify it
 * under the terms of the GNU General Public License, version 2 or later.
 */

#ifndef AC_NPCBOT_ITEM_OWNERSHIP_H
#define AC_NPCBOT_ITEM_OWNERSHIP_H

#include "bot_ai.h"
#include "botdatamgr.h"
#include "Creature.h"
#include "Item.h"
#include <set>
#include <shared_mutex>
#include <string>

namespace NPCBots
{
    struct OwnedItemCount
    {
        uint32 count = 0;
        std::string location;
    };

    // Include dismissed/stowed bots registered by BotDataMgr, not only the active party.
    // Ignoring the exact instance allows equipment and bank transfers without counting it twice.
    inline OwnedItemCount CountOwnedItems(ObjectGuid owner, uint32 entry, Item const* ignoredItem = nullptr)
    {
        OwnedItemCount result;
        if (!BotDataMgr::AllBotsLoaded())
            return result;

        std::shared_lock lock(*BotDataMgr::GetLock());
        std::set<ObjectGuid> counted;
        ObjectGuid const ignoredGuid = ignoredItem ? ignoredItem->GetGUID() : ObjectGuid::Empty;
        auto add = [&](Item const* item, std::string const& location)
        {
            if (!item || item->GetEntry() != entry || item->GetGUID() == ignoredGuid ||
                !counted.insert(item->GetGUID()).second)
                return;

            result.count += item->GetCount();
            if (result.location.empty())
                result.location = location;
        };

        for (Creature const* bot : BotDataMgr::GetExistingNPCBots())
        {
            bot_ai const* ai = bot->GetBotAI();
            NpcBotData const* data = ai ? ai->GetBotData() : nullptr;
            if (!data)
                continue;

            bool const controlled = data->owner == owner.GetCounter() ||
                data->shared_owners.contains(owner.GetCounter());
            for (uint8 slot = 0; slot < BOT_INVENTORY_SIZE; ++slot)
            {
                Item const* item = ai->GetEquips(slot);
                // Also count an owner's soulbound item loaned to a shared bot owned by someone else.
                if (item && (controlled || item->GetOwnerGUID() == owner))
                    add(item, "equipped on " + bot->GetName());
            }
        }

        if (BotBankItemContainer const* bank = BotDataMgr::GetBotBankItems(owner))
            for (Item const* item : *bank)
                add(item, "in your NPCBot gear bank");

        return result;
    }
}

#endif
