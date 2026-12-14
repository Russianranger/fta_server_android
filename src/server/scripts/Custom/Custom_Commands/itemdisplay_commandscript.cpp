/*
 * Item Display Exporter bridge for AzerothCore 3.3.5a
 *
 * Commands:
 *   .itemdisplay  - canonical bridge command
 *   .item         - convenient alias
 */

#include "Chat.h"
#include "CommandScript.h"
#include "Item.h"
#include "Player.h"
#include "RBAC.h"
#include "ScriptMgr.h"

#include <array>

using namespace Acore::ChatCommands;

namespace
{
    constexpr char const* PROTOCOL = "ITEMDISPLAY_DUMP";

    struct EquipmentSlotExport
    {
        uint8 Slot;
        char const* Name;
    };

    constexpr std::array<EquipmentSlotExport, EQUIPMENT_SLOT_END> EQUIPMENT_EXPORT_SLOTS =
    {{
        { EQUIPMENT_SLOT_HEAD,      "head" },
        { EQUIPMENT_SLOT_NECK,      "neck" },
        { EQUIPMENT_SLOT_SHOULDERS, "shoulders" },
        { EQUIPMENT_SLOT_BODY,      "shirt" },
        { EQUIPMENT_SLOT_CHEST,     "chest" },
        { EQUIPMENT_SLOT_WAIST,     "waist" },
        { EQUIPMENT_SLOT_LEGS,      "legs" },
        { EQUIPMENT_SLOT_FEET,      "feet" },
        { EQUIPMENT_SLOT_WRISTS,    "wrists" },
        { EQUIPMENT_SLOT_HANDS,     "hands" },
        { EQUIPMENT_SLOT_FINGER1,   "finger1" },
        { EQUIPMENT_SLOT_FINGER2,   "finger2" },
        { EQUIPMENT_SLOT_TRINKET1,  "trinket1" },
        { EQUIPMENT_SLOT_TRINKET2,  "trinket2" },
        { EQUIPMENT_SLOT_BACK,      "cloak" },
        { EQUIPMENT_SLOT_MAINHAND,  "mainhand" },
        { EQUIPMENT_SLOT_OFFHAND,   "offhand" },
        { EQUIPMENT_SLOT_RANGED,    "ranged" },
        { EQUIPMENT_SLOT_TABARD,    "tabard" },
    }};
}

class itemdisplay_commandscript : public CommandScript
{
public:
    itemdisplay_commandscript() : CommandScript("itemdisplay_commandscript") { }

    ChatCommandTable GetCommands() const override
    {
        static ChatCommandTable commandTable =
        {
            { "itemdisplay", HandleItemDisplayCommand, rbac::RBAC_PERM_COMMAND_LOOKUP_ITEM, Console::No },
            { "item",        HandleItemDisplayCommand, rbac::RBAC_PERM_COMMAND_LOOKUP_ITEM, Console::No },
        };
        return commandTable;
    }

private:
    static bool HandleItemDisplayCommand(ChatHandler* handler)
    {
        if (!handler)
            return false;

        Player* player = handler->GetPlayer();
        if (!player)
        {
            handler->PSendSysMessage("{}|ERROR|No player session is available.", PROTOCOL);
            handler->SetSentErrorMessage(true);
            return false;
        }

        handler->PSendSysMessage("{}|BEGIN|{}", PROTOCOL, player->GetName());
        uint32 exported = 0;

        for (EquipmentSlotExport const& definition : EQUIPMENT_EXPORT_SLOTS)
        {
            Item* item = player->GetItemByPos(INVENTORY_SLOT_BAG_0, definition.Slot);
            if (!item)
                continue;

            ItemTemplate const* itemTemplate = item->GetTemplate();
            if (!itemTemplate)
                continue;

            handler->PSendSysMessage("{}|ROW|{}|{}", PROTOCOL, definition.Name, itemTemplate->DisplayInfoID);
            ++exported;
        }

        handler->PSendSysMessage("{}|END|{}", PROTOCOL, exported);
        return true;
    }
};

void AddSC_itemdisplay_commandscript()
{
    new itemdisplay_commandscript();
}
