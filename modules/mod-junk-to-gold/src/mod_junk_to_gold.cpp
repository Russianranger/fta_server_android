/*
 * Adapted from noisiver/mod-junk-to-gold, commit 2134690bb03899e5c9e44d0682e8e6abf0bbbaf2.
 * Copyright the upstream contributors. AGPL-3.0-or-later; see LICENSE.
 */

#include "Bag.h"
#include "Chat.h"
#include "Config.h"
#include "DatabaseEnv.h"
#include "Item.h"
#include "ItemTemplate.h"
#include "LevelingChallengeMgr.h"
#include "Log.h"
#include "Player.h"
#include "ScriptMgr.h"

#include <algorithm>
#include <atomic>
#include <limits>
#include <memory>
#include <sstream>
#include <unordered_set>
#include <vector>

namespace JunkToGold
{
    struct Settings
    {
        bool enabled = false;
        bool message = true;
        std::unordered_set<uint32> keepItems;
    };

    std::atomic<std::shared_ptr<Settings const>> Config{std::make_shared<Settings>()};
    char const* const StateKey = "mod-junk-to-gold.state";

    struct PendingSale
    {
        ObjectGuid itemGuid;
        uint32 entry;
        uint32 count;
        int32 randomProperty;
    };

    struct State : DataMap::Base
    {
        bool enabled = true;
        std::vector<PendingSale> sales;
    };

    bool CanSell(Player* player, Item const* item, Settings const& config)
    {
        if (!item || item->GetOwnerGUID() != player->GetGUID() || !Player::IsInventoryPos(item->GetPos()) ||
            item->IsInTrade() || item->IsWrapped() || item->IsRefundable() || item->IsBOPTradable())
            return false;
        ItemTemplate const* proto = item->GetTemplate();
        return proto && proto->Quality == ITEM_QUALITY_POOR && proto->SellPrice &&
            proto->Class != ITEM_CLASS_QUEST && proto->Class != ITEM_CLASS_CONTAINER &&
            proto->Bonding != BIND_QUEST_ITEM && proto->Bonding != BIND_QUEST_ITEM1 &&
            !proto->HasFlag(ITEM_FLAG_HAS_LOOT) && !player->HasQuestForItem(proto->ItemId) &&
            !config.keepItems.count(proto->ItemId);
    }

    void Flush(Player* player)
    {
        State* state = player->CustomData.Get<State>(StateKey);
        if (!state || state->sales.empty())
            return;

        // Never delete Item* while OnPlayerLootItem or its caller is still using it. GUIDs are resolved
        // at the next player update (or before logout); no raw pointer survives the loot callback.
        std::vector<PendingSale> sales;
        sales.swap(state->sales);
        auto const config = Config.load();
        if (!config->enabled || !state->enabled)
            return;

        bool changed = false;
        for (PendingSale const& sale : sales)
        {
            Item* item = player->GetItemByGuid(sale.itemGuid);
            if (!CanSell(player, item, *config) || item->GetEntry() != sale.entry ||
                item->GetItemRandomPropertyId() != sale.randomProperty || item->GetCount() < sale.count)
                continue;
            uint64 const value = uint64(item->GetTemplate()->SellPrice) * sale.count;
            if (!value || value > uint64(std::numeric_limits<int32>::max()))
                continue;

            // Match this core's vendor award path, including ALE money hooks, economic challenge
            // bonuses, the deferred Privation reserve, trial cap and wallet cap. Plan before removing items.
            int32 adjusted = int32(value);
            sScriptMgr->OnPlayerMoneyChanged(player, adjusted);
            if (adjusted <= 0)
                continue;
            LevelingChallenges::MoneyAward const award =
                sLevelingChallengeMgr->PrepareMoney(player, uint32(adjusted), true);
            if (award.gross > MAX_MONEY_AMOUNT || !player->CanApplyMoneyAward(award, false))
                continue;

            std::string const name = item->GetTemplate()->Name1;
            uint32 remaining = sale.count;
            player->DestroyItemCount(item, remaining, true);
            player->ApplyMoneyAward(award);
            player->UpdateAchievementCriteria(ACHIEVEMENT_CRITERIA_TYPE_MONEY_FROM_VENDORS, uint32(value));
            changed = true;
            if (config->message)
                ChatHandler(player->GetSession()).PSendSysMessage(
                    "Junk to Gold: sold {}x [{}] for {}g {}s {}c{}.", sale.count, name,
                    award.gross / GOLD, (award.gross % GOLD) / SILVER, award.gross % SILVER,
                    award.withheld ? " (a portion went to your deferred gold reserve)" : "");
        }

        if (changed && (player->GetLevelingChallengeState().reserve || sLevelingChallengeMgr->HasAny(player)))
        {
            CharacterDatabaseTransaction transaction = CharacterDatabase.BeginTransaction();
            player->SaveInventoryAndGoldToDB(transaction);
            CharacterDatabase.CommitTransaction(transaction);
        }
    }
}

class JunkToGoldPlayerScript : public PlayerScript
{
public:
    JunkToGoldPlayerScript() : PlayerScript("JunkToGoldPlayerScript",
        {PLAYERHOOK_ON_LOOT_ITEM, PLAYERHOOK_ON_UPDATE, PLAYERHOOK_ON_BEFORE_LOGOUT}) { }

    void OnPlayerLootItem(Player* player, Item* item, uint32 count, ObjectGuid /*lootGuid*/) override
    {
        auto const config = JunkToGold::Config.load();
        if (!config->enabled || !count || !JunkToGold::CanSell(player, item, *config))
            return;
        auto state = player->CustomData.GetDefault<JunkToGold::State>(JunkToGold::StateKey);
        if (!state->enabled)
            return;

        uint32 const entry = item->GetEntry();
        int32 const property = item->GetItemRandomPropertyId();
        auto queue = [&](Item* piece)
        {
            if (!count || !JunkToGold::CanSell(player, piece, *config) || piece->GetEntry() != entry ||
                piece->GetItemRandomPropertyId() != property)
                return;
            uint32 reserved = 0;
            for (auto const& pending : state->sales)
                if (pending.itemGuid == piece->GetGUID())
                    reserved += pending.count;
            uint32 const available = piece->GetCount() > reserved ? piece->GetCount() - reserved : 0;
            uint32 const quantity = std::min(count, available);
            if (!quantity)
                return;
            state->sales.push_back({piece->GetGUID(), entry, quantity, property});
            count -= quantity;
        };
        queue(item);
        // StoreNewItem can split the loot count across stacks. Reserve exact GUID/count pieces now,
        // so moving, selling or banking one piece before the next tick cannot consume a different stack.
        if (count && item->GetTemplate()->GetMaxStackSize() > 1)
        {
            for (uint8 slot = INVENTORY_SLOT_ITEM_START; slot < INVENTORY_SLOT_ITEM_END; ++slot)
                queue(player->GetItemByPos(INVENTORY_SLOT_BAG_0, slot));
            for (uint8 bagSlot = INVENTORY_SLOT_BAG_START; bagSlot < INVENTORY_SLOT_BAG_END; ++bagSlot)
                if (Bag* bag = player->GetBagByPos(bagSlot))
                    for (uint32 slot = 0; slot < bag->GetBagSize(); ++slot)
                        queue(player->GetItemByPos(bagSlot, uint8(slot)));
        }
    }

    void OnPlayerUpdate(Player* player, uint32 /*diff*/) override { JunkToGold::Flush(player); }
    void OnPlayerBeforeLogout(Player* player) override { JunkToGold::Flush(player); }
};

class JunkToGoldWorldScript : public WorldScript
{
public:
    JunkToGoldWorldScript() : WorldScript("JunkToGoldWorldScript", {WORLDHOOK_ON_AFTER_CONFIG_LOAD}) { }

    void OnAfterConfigLoad(bool /*reload*/) override
    {
        auto config = std::make_shared<JunkToGold::Settings>();
        config->enabled = sConfigMgr->GetOption<bool>("JunkToGold.Enable", false);
        config->message = sConfigMgr->GetOption<bool>("JunkToGold.Message", true);
        std::string ids = sConfigMgr->GetOption<std::string>("JunkToGold.KeepItems", "");
        std::replace(ids.begin(), ids.end(), ',', ' ');
        std::istringstream stream(ids);
        uint32 id;
        while (stream >> id)
            config->keepItems.insert(id);
        if (!stream.eof())
            LOG_WARN("module", "mod-junk-to-gold: stopped parsing malformed JunkToGold.KeepItems list");
        LOG_INFO("module", "mod-junk-to-gold: {} (new grey loot only, native economic challenges, {} exclusions)",
            config->enabled ? "enabled" : "disabled", config->keepItems.size());
        JunkToGold::Config.store(std::move(config));
    }
};

class JunkToGoldCommandScript : public CommandScript
{
public:
    JunkToGoldCommandScript() : CommandScript("JunkToGoldCommandScript") { }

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
            {"junktogold", preferences}
        };
        return commands;
    }

    static bool SetEnabled(ChatHandler* handler, bool enabled)
    {
        Player* player = handler->GetPlayer();
        if (!player)
            return false;
        auto state = player->CustomData.GetDefault<JunkToGold::State>(JunkToGold::StateKey);
        state->enabled = enabled;
        if (!enabled)
            state->sales.clear();
        handler->SendSysMessage(enabled ? "Junk to Gold enabled for this login session." :
            "Junk to Gold disabled for this login session.");
        return true;
    }

    static bool Enable(ChatHandler* handler) { return SetEnabled(handler, true); }
    static bool Disable(ChatHandler* handler) { return SetEnabled(handler, false); }
};

void Addmod_junk_to_goldScripts()
{
    new JunkToGoldPlayerScript();
    new JunkToGoldWorldScript();
    new JunkToGoldCommandScript();
}
