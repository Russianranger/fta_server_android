/*
 * Adapted from azerothcore/mod-aoe-loot, commit 57279b660a278e9b3a1afa425e7c7a5edc72b7bb.
 * Copyright the AzerothCore Project contributors. GPL-2.0-or-later.
 */

#include "Chat.h"
#include "Config.h"
#include "Creature.h"
#include "Group.h"
#include "ItemTemplate.h"
#include "Log.h"
#include "LootMgr.h"
#include "Map.h"
#include "ObjectMgr.h"
#include "Player.h"
#include "ScriptMgr.h"

#include <algorithm>
#include <atomic>
#include <cmath>
#include <limits>
#include <list>
#include <memory>

namespace AoeLoot
{
    struct Settings
    {
        bool enabled = false;
        bool message = true;
        bool group = true;
        float range = 55.0f;
        uint32 maxCorpses = 10;
    };

    std::atomic<std::shared_ptr<Settings const>> Config{std::make_shared<Settings>()};
    char const* const PreferenceKey = "mod-aoe-loot.preference";

    struct Preference : DataMap::Base
    {
        bool enabled = true;
    };

    bool HasOtherOpenWindow(Player const* player, ObjectGuid guid)
    {
        for (auto const& reference : player->GetMap()->GetPlayers())
            if (Player const* other = reference.GetSource(); other && other != player && other->GetLootGUID() == guid)
                return true;
        return false;
    }

    bool ReservedForGroup(Player const* player, Loot const& loot, LootItem const& item)
    {
        Group const* group = player->GetGroup();
        if (!group || group->GetLootMethod() == FREE_FOR_ALL)
            return false;

        if (group->GetLootMethod() != ROUND_ROBIN && !item.is_underthreshold)
            return true;

        return loot.roundRobinPlayer && loot.roundRobinPlayer != player->GetGUID();
    }

    bool QuestSensitive(Player* player, ItemTemplate const* proto)
    {
        if (proto->Class == ITEM_CLASS_QUEST || proto->Bonding == BIND_QUEST_ITEM ||
            proto->Bonding == BIND_QUEST_ITEM1 || player->HasQuestForItem(proto->ItemId))
            return true;

        if (Group* group = player->GetGroup())
            for (GroupReference* member = group->GetFirstMember(); member; member = member->next())
                if (Player* other = member->GetSource(); other && other->HasQuestForItem(proto->ItemId))
                    return true;

        return false;
    }

    bool CanMoveItem(Player* player, Loot const& source, Loot const& destination, LootItem const& item)
    {
        ItemTemplate const* proto = sObjectMgr->GetItemTemplate(item.itemid);
        return proto && !proto->IsCurrencyToken() && item.count && !item.is_looted &&
            !item.is_blocked && !item.rollWinnerGUID &&
            !item.freeforall && !item.needs_quest && !item.follow_loot_rules && item.conditions.empty() &&
            !QuestSensitive(player, proto) && item.AllowedForPlayer(player, source.sourceWorldObjectGUID) &&
            item.AllowedForPlayer(player, destination.sourceWorldObjectGUID) &&
            !ReservedForGroup(player, source, item) && !ReservedForGroup(player, destination, item);
    }

    void BeginCorpseLoot(Creature* creature)
    {
        Loot& loot = creature->loot;
        if (loot.loot_type != LOOT_NONE)
            return;

        // Match Player::SendLoot: rolls are created once, before the first corpse window.
        if (Group* group = creature->GetLootRecipientGroup())
            switch (group->GetLootMethod())
            {
                case GROUP_LOOT:
                    group->GroupLoot(&loot, creature);
                    break;
                case NEED_BEFORE_GREED:
                    group->NeedBeforeGreed(&loot, creature);
                    break;
                case MASTER_LOOT:
                    group->MasterLoot(&loot, creature);
                    break;
                default:
                    break;
            }
        loot.loot_type = LOOT_CORPSE;
    }

    void CollectQuestItems(Player* player, Creature* source)
    {
        Loot& loot = source->loot;
        auto const found = loot.GetPlayerQuestItems().find(player->GetGUID());
        if (found == loot.GetPlayerQuestItems().end() || !found->second)
            return;

        ObjectGuid const originalGuid = player->GetLootGUID();
        player->SetLootGUID(source->GetGUID());
        for (size_t index = 0; index < found->second->size(); ++index)
        {
            uint32 const slot = uint32(loot.items.size() + index);
            QuestItem* personal = nullptr;
            LootItem* item = loot.LootItemInSlot(slot, player, &personal);
            if (!item || !personal || !player->HasQuestForItem(item->itemid) || item->follow_loot_rules ||
                item->is_blocked || item->rollWinnerGUID ||
                !item->AllowedForPlayer(player, loot.sourceWorldObjectGUID))
                continue;

            // StoreLootItem preserves personal/FFA quest state, random properties, hooks, achievements,
            // and Dungeoneer's actual corpse provenance. A full bag leaves the source row unchanged.
            InventoryResult result;
            sScriptMgr->OnPlayerAfterCreatureLoot(player);
            player->StoreLootItem(uint8(slot), &loot, result);
        }
        player->SetLootGUID(originalGuid);
    }

    void MergeCorpse(Player* player, Creature* source, Loot& destination)
    {
        Loot& loot = source->loot;
        BeginCorpseLoot(source);
        CollectQuestItems(player, source);

        // The container-check hook prepares each source's map gold multiplier before merging it.
        // Keep differently processed piles separate, so a reload or another module cannot multiply twice.
        if (loot.gold && (!destination.gold || loot.goldProcessedByScript == destination.goldProcessedByScript) &&
            destination.gold < MAX_MONEY_AMOUNT && loot.gold < MAX_MONEY_AMOUNT - destination.gold)
        {
            if (!destination.gold)
                destination.goldProcessedByScript = loot.goldProcessedByScript;
            destination.gold += loot.gold;
            loot.gold = 0;
        }

        for (LootItem& item : loot.items)
        {
            // Reserve all quest rows, including rows another group member can see. Never renumber,
            // compact, sort, or stack existing rows: quest maps and live rolls retain their indices.
            if (destination.items.size() + destination.quest_items.size() >= MAX_NR_LOOT_ITEMS ||
                destination.unlootedCount == std::numeric_limits<uint8>::max() || !loot.unlootedCount ||
                std::any_of(destination.quest_items.begin(), destination.quest_items.end(),
                    [](LootItem const& quest) { return quest.follow_loot_rules; }))
                break;
            if (!CanMoveItem(player, loot, destination, item))
                continue;

            LootItem transferred = item;
            transferred.itemIndex = uint32(destination.items.size());
            destination.items.push_back(transferred);
            ++destination.unlootedCount;
            item.is_looted = true;
            --loot.unlootedCount;
        }

        if (loot.isLooted())
        {
            source->AllLootRemovedFromCorpse();
            source->RemoveDynamicFlag(UNIT_DYNFLAG_LOOTABLE);
            loot.clear();
        }
        else
            source->ForceValuesUpdateAtIndex(UNIT_DYNAMIC_FLAGS);
    }
}

class AoeLootPlayerScript : public PlayerScript
{
public:
    AoeLootPlayerScript() : PlayerScript("AoeLootPlayerScript",
        {PLAYERHOOK_ON_LOGIN, PLAYERHOOK_ON_BEFORE_SEND_LOOT}) { }

    void OnPlayerLogin(Player* player) override
    {
        auto const config = AoeLoot::Config.load();
        if (config->enabled && config->message)
            ChatHandler(player->GetSession()).SendSysMessage(
                "AOE loot is enabled. Use .aoeloot off or .aoeloot on for this login session.");
    }

    void OnPlayerBeforeSendLoot(Player* player, ObjectGuid guid, Loot* loot) override
    {
        auto const config = AoeLoot::Config.load();
        auto const preference = player->CustomData.Get<AoeLoot::Preference>(AoeLoot::PreferenceKey);
        if (!config->enabled || (preference && !preference->enabled) || !guid.IsCreatureOrVehicle() ||
            !loot || loot->loot_type != LOOT_CORPSE || !player->IsAlive() ||
            player->HasPlayerFlag(PLAYER_FLAGS_NO_PLAY_TIME) || (!config->group && player->GetGroup()))
            return;

        Creature* main = player->GetMap()->GetCreature(guid);
        if (!main || main->IsAlive() || main->IsNPCBotOrPet() || main->IsPet() ||
            !main->IsWithinDistInMap(player, INTERACTION_DISTANCE) || !player->isAllowedToLoot(main) ||
            AoeLoot::HasOtherOpenWindow(player, guid))
            return;

        std::list<Creature*> corpses;
        player->GetDeadCreatureListInGrid(corpses, config->range);
        corpses.remove_if([&](Creature* corpse)
        {
            return !corpse || corpse == main || corpse->IsAlive() || corpse->IsNPCBotOrPet() || corpse->IsPet() ||
                (corpse->loot.loot_type != LOOT_NONE && corpse->loot.loot_type != LOOT_CORPSE) ||
                !corpse->HasDynamicFlag(UNIT_DYNFLAG_LOOTABLE) ||
                AoeLoot::HasOtherOpenWindow(player, corpse->GetGUID()) ||
                !player->InSamePhase(corpse) || !corpse->IsWithinDistInMap(player, config->range) ||
                !player->isAllowedToLoot(corpse) ||
                corpse->GetLootRecipientGroup() != main->GetLootRecipientGroup() ||
                (!main->GetLootRecipientGroup() && corpse->GetLootRecipientGUID() != main->GetLootRecipientGUID());
        });
        corpses.sort([&](Creature const* left, Creature const* right)
        {
            return player->GetExactDist(left) < player->GetExactDist(right);
        });

        uint32 processed = 0;
        for (Creature* corpse : corpses)
        {
            if (processed >= config->maxCorpses)
                break;
            if (!player->IsWithinLOSInMap(corpse) ||
                !sScriptMgr->OnAllowedToLootContainerCheck(player, corpse->GetGUID()))
                continue;
            ++processed;
            AoeLoot::MergeCorpse(player, corpse, *loot);
        }
    }
};

class AoeLootWorldScript : public WorldScript
{
public:
    AoeLootWorldScript() : WorldScript("AoeLootWorldScript", {WORLDHOOK_ON_AFTER_CONFIG_LOAD}) { }

    void OnAfterConfigLoad(bool /*reload*/) override
    {
        auto config = std::make_shared<AoeLoot::Settings>();
        config->enabled = sConfigMgr->GetOption<bool>("AOELoot.Enable", false);
        config->message = sConfigMgr->GetOption<bool>("AOELoot.Message", true);
        config->group = sConfigMgr->GetOption<bool>("AOELoot.Group", true);
        config->range = sConfigMgr->GetOption<float>("AOELoot.Range", 55.0f);
        if (!std::isfinite(config->range))
            config->range = 55.0f;
        config->range = std::clamp(config->range, 5.0f, 100.0f);
        config->maxCorpses = std::clamp(sConfigMgr->GetOption<uint32>("AOELoot.MaxCorpses", 10), 1u, 50u);
        LOG_INFO("module", "mod-aoe-loot: {} ({} yards, {} additional corpses, native NPCBot/group loot rules)",
            config->enabled ? "enabled" : "disabled", config->range, config->maxCorpses);
        AoeLoot::Config.store(std::move(config));
    }
};

class AoeLootCommandScript : public CommandScript
{
public:
    AoeLootCommandScript() : CommandScript("AoeLootCommandScript") { }

    Acore::ChatCommands::ChatCommandTable GetCommands() const override
    {
        using namespace Acore::ChatCommands;
        // The core retains a reference to child tables; their storage must outlive GetCommands.
        static ChatCommandTable const preferences =
        {
            {"on", Enable, SEC_PLAYER, Console::No},
            {"off", Disable, SEC_PLAYER, Console::No}
        };
        static ChatCommandTable const commands =
        {
            {"aoeloot", preferences}
        };
        return commands;
    }

    static bool SetEnabled(ChatHandler* handler, bool enabled)
    {
        Player* player = handler->GetPlayer();
        if (!player)
            return false;
        player->CustomData.GetDefault<AoeLoot::Preference>(AoeLoot::PreferenceKey)->enabled = enabled;
        handler->SendSysMessage(enabled ? "AOE loot enabled for this login session." :
            "AOE loot disabled for this login session.");
        return true;
    }

    static bool Enable(ChatHandler* handler) { return SetEnabled(handler, true); }
    static bool Disable(ChatHandler* handler) { return SetEnabled(handler, false); }
};

void AddSC_aoe_loot()
{
    new AoeLootPlayerScript();
    new AoeLootWorldScript();
    new AoeLootCommandScript();
}
