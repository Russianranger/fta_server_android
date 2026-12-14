#include "Chat.h"
#include "Bag.h"
#include "Config.h"
#include "Player.h"
#include "ScriptMgr.h"
#include "ChatCommand.h"                 // ChatCommandBuilder, SEC_PLAYER, Console

using namespace Acore::ChatCommands;

namespace
{
    constexpr char const* CONFIG_REPAIR_ENABLE = "CustomRepairCommand.Enable";
    constexpr char const* DISABLED_MESSAGE = "This action is disabled by the server administrator.";

    bool HasDamagedRepairableItems(Player* player)
    {
        if (!player)
            return false;

        for (uint8 i = EQUIPMENT_SLOT_START; i < INVENTORY_SLOT_ITEM_END; ++i)
        {
            if (Item* item = player->GetItemByPos(INVENTORY_SLOT_BAG_0, i))
                if (item->GetUInt32Value(ITEM_FIELD_MAXDURABILITY) > item->GetUInt32Value(ITEM_FIELD_DURABILITY))
                    return true;
        }

        for (uint8 bag = INVENTORY_SLOT_BAG_START; bag < INVENTORY_SLOT_BAG_END; ++bag)
        {
            for (uint8 slot = 0; slot < MAX_BAG_SIZE; ++slot)
            {
                if (Item* item = player->GetItemByPos(bag, slot))
                    if (item->GetUInt32Value(ITEM_FIELD_MAXDURABILITY) > item->GetUInt32Value(ITEM_FIELD_DURABILITY))
                        return true;
            }
        }

        return false;
    }

    std::string FormatMoney(uint32 copper)
    {
        uint32 gold = copper / GOLD;
        copper %= GOLD;
        uint32 silver = copper / SILVER;
        copper %= SILVER;

        std::string text;
        if (gold)
            text += std::to_string(gold) + "g";
        if (silver)
            text += (text.empty() ? "" : " ") + std::to_string(silver) + "s";
        if (copper || text.empty())
            text += (text.empty() ? "" : " ") + std::to_string(copper) + "c";

        return text;
    }
}

static bool HandleRepair(ChatHandler* handler, char const* /*args*/)
{
    if (!sConfigMgr->GetOption<bool>(CONFIG_REPAIR_ENABLE, true))
    {
        handler->SendSysMessage(DISABLED_MESSAGE);
        return true;
    }

    Player* caller = handler->GetPlayer();
    Player* target = caller;

    // Player accounts repair themselves; GMs can repair a selected player.
    // getSelectedPlayer() returns nullptr for NPCs, gameobjects, or no target.
    if (handler->IsAvailable(SEC_GAMEMASTER))
        if (Player* selectedPlayer = handler->getSelectedPlayer())
            target = selectedPlayer;

    if (!target)                                 // console with no valid player
    {
        handler->SendSysMessage("No player selected.");
        return false;
    }

    bool const hadDamagedItems = HasDamagedRepairableItems(target);
    if (!hadDamagedItems)
    {
        if (target == caller)
            handler->SendSysMessage("All your items are already repaired.");
        else
            handler->PSendSysMessage("{}'s items are already repaired.", target->GetName());

        return true;
    }

    // Charge normal repair cost, including Rate.RepairCost, without an NPC reputation discount.
    uint32 const repairCost = target->DurabilityRepairAll(true, 1.0f, false);
    bool const hasRemainingDamage = HasDamagedRepairableItems(target);
    std::string const formattedCost = FormatMoney(repairCost);

    if (!repairCost)
    {
        target->SendBuyError(BUY_ERR_NOT_ENOUGHT_MONEY, nullptr, 0, 0);

        if (target == caller)
            handler->SendSysMessage("You do not have enough money to repair your items.");
        else
            handler->PSendSysMessage("{} does not have enough money to repair any items.", target->GetName());

        return false;
    }

    /* Feedback, using fmt-style braces */
    if (target == handler->GetPlayer())
    {
        if (hasRemainingDamage)
            handler->PSendSysMessage("Some of your items have been repaired for {}. You do not have enough money to repair the rest.", formattedCost);
        else
            handler->PSendSysMessage("All your items have been repaired for {}.", formattedCost);
    }
    else
    {
        if (hasRemainingDamage)
            handler->PSendSysMessage("Repaired some of {}'s items for {}. They do not have enough money to repair the rest.", target->GetName(), formattedCost);
        else
            handler->PSendSysMessage("Repaired {}'s items for {}.", target->GetName(), formattedCost);
    }

    return true;
}

static bool(&RepairHandler)(ChatHandler*, char const*) = HandleRepair;

class repair_commandscript : public CommandScript
{
public:
    repair_commandscript() : CommandScript("repair_commandscript") { }

    ChatCommandTable GetCommands() const override
    {
        /*  name     handler-ref   security-level   console?  */
        return {
            ChatCommandBuilder("repair", RepairHandler,
                               SEC_PLAYER, Console::No)
        };
    }
};

static bool HandleDisplay(ChatHandler* handler, char const* /*args*/)
{
    /* Need an in-world target */
    Unit* target = handler->GetSession() ? handler->getSelectedUnit() : nullptr;
    if (!target)
    {
        handler->SendSysMessage("Select a creature or player first.");
        return false;
    }

    std::ostringstream out;
    out << "Current DisplayID: |cff00ff00" << target->GetDisplayId() << "|r";

    if (Creature* creature = target->ToCreature())
        out << "  (Creature entry " << creature->GetEntry() << ')';

    handler->SendSysMessage(out.str().c_str());
    return true;
}

static bool(&DisplayHandler)(ChatHandler*, char const*) = HandleDisplay;
class display_commandscript : public CommandScript
{
public:
    display_commandscript() : CommandScript("display_commandscript") { }

    ChatCommandTable GetCommands() const override
    {
        return {
            ChatCommandBuilder("display", DisplayHandler,
                               SEC_PLAYER, Console::No)
        };
    }
};

namespace
{
    void ClearRaidLocksForPlayer(Player* player)
    {
        if (!player)
            return;

        ObjectGuid guid = player->GetGUID();

        for (uint8 diff = 0; diff < MAX_DIFFICULTY; ++diff)
        {
            BoundInstancesMap const& binds =
                sInstanceSaveMgr->PlayerGetBoundInstances(guid, Difficulty(diff));

            /*  First gather relevant map-IDs (we unbind inside a
             *  second loop, because PlayerUnbindInstance mutates
             *  the container).                                   */
            std::vector<uint32> raidMaps;
            raidMaps.reserve(binds.size());

            for (auto const& [mapId, bind] : binds)
            {
                if (MapEntry const* me = sMapStore.LookupEntry(mapId))
                    if (me->IsRaid())
                        raidMaps.push_back(mapId);
            }

            /*  Now unbind every collected raid instance.          */
            for (uint32 mapId : raidMaps)
                sInstanceSaveMgr->PlayerUnbindInstance(
                    guid, mapId, Difficulty(diff), /*deleteFromDB=*/true, player);
        }

        /*  Personal feedback. */
        ChatHandler(player->GetSession())
            .SendSysMessage("[ResetID] All raid IDs have been cleared.");
    }
} // namespace

class resetid_commandscript final : public CommandScript
{
public:
    resetid_commandscript() : CommandScript("resetid_commandscript") {}

    ChatCommandTable GetCommands() const override
    {
        static ChatCommandTable commandTable =
        {
            { "resetid", HandleResetIdCommand, SEC_GAMEMASTER, Console::No }
        };
        return commandTable;
    }

    static bool HandleResetIdCommand(ChatHandler* handler)
    {
        Player* caller = handler->GetSession()->GetPlayer();
        if (!caller)
            return false;

        std::vector<Player*> targets;
        targets.reserve(caller->GetGroup() && caller->GetGroup()->isRaidGroup() ? 40 : 5);
        targets.push_back(caller);

        if (Group* group = caller->GetGroup())
        {
            for (GroupReference* ref = group->GetFirstMember(); ref; ref = ref->next())
            {
                Player* member = ref->GetSource();
                if (member && member->IsInWorld() && member != caller)
                    targets.push_back(member);
            }
        }

        uint32 totalCleared = 0;

        for (Player* player : targets)
            totalCleared += ClearInstanceLocksForPlayer(player);

        handler->PSendSysMessage("[ResetID] Cleared {} instance lock{} for {} player{}.",
            totalCleared, totalCleared == 1 ? "" : "s",
            targets.size(), targets.size() == 1 ? "" : "s");

        return true;
    }

private:
    static uint32 ClearInstanceLocksForPlayer(Player* player)
    {
        if (!player)
            return 0;

        uint32 cleared = 0;

        for (uint8 i = 0; i < MAX_DIFFICULTY; ++i)
        {
            BoundInstancesMap const& boundInstances = sInstanceSaveMgr->PlayerGetBoundInstances(player->GetGUID(), Difficulty(i));

            for (BoundInstancesMap::const_iterator itr = boundInstances.begin(); itr != boundInstances.end();)
            {
                uint32 mapId = itr->first;

                if (mapId == player->GetMapId())
                {
                    ++itr;
                    continue;
                }

                sInstanceSaveMgr->PlayerUnbindInstance(player->GetGUID(), mapId, Difficulty(i), true, player);
                itr = boundInstances.begin();
                ++cleared;
            }
        }

        return cleared;
    }
};

void AddSC_custom_commandscript()
{
    new repair_commandscript();
    new display_commandscript();
    new resetid_commandscript();
}
