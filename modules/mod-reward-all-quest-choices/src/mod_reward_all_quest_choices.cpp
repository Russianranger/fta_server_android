/*
 * Rewards are identified by their quest and chosen slot, never by a later item grant.
 * Extra bag items and overflow mail share the core quest-completion transaction.
 * Historical mod_reward_all_quest_choices_pending snapshots are intentionally left
 * untouched: their old count-based format cannot prove which rewards were delivered.
 */

#include "Chat.h"
#include "Config.h"
#include "Item.h"
#include "Log.h"
#include "ObjectMgr.h"
#include "Player.h"
#include "QuestDef.h"
#include "QuestRewardPolicy.h"
#include "ScriptMgr.h"
#include "botdatamgr.h"

#include <algorithm>
#include <atomic>
#include <charconv>
#include <cctype>
#include <limits>
#include <memory>
#include <sstream>
#include <string>
#include <unordered_map>
#include <unordered_set>

namespace RewardAllQuestChoices
{
    struct Settings
    {
        bool Enabled = true;
        bool DenyIfFull = true;
        bool Announce = true;
        bool LogGranted = false;
        std::unordered_set<uint32> ExcludedQuestIds;
    };

    std::shared_ptr<Settings const> gSettings = std::make_shared<Settings>();

    void LoadSettings()
    {
        auto settings = std::make_shared<Settings>();
        settings->Enabled = sConfigMgr->GetOption<bool>("Quests.RewardAllChoiceItems.Enable", true);
        settings->DenyIfFull = sConfigMgr->GetOption<bool>("Quests.RewardAllChoiceItems.DenyIfFull", true);
        settings->Announce = sConfigMgr->GetOption<bool>("Quests.RewardAllChoiceItems.Announce", true);
        settings->LogGranted = sConfigMgr->GetOption<bool>("Quests.RewardAllChoiceItems.LogGranted", false);

        std::stringstream list(sConfigMgr->GetOption<std::string>("Quests.RewardAllChoiceItems.ExcludedQuestIds", ""));
        std::string token;
        while (std::getline(list, token, ','))
        {
            token.erase(std::remove_if(token.begin(), token.end(), [](unsigned char ch)
            {
                return std::isspace(ch);
            }), token.end());
            if (token.empty())
                continue;

            uint32 questId = 0;
            auto const parsed = std::from_chars(token.data(), token.data() + token.size(), questId);
            if (parsed.ec != std::errc() || parsed.ptr != token.data() + token.size() || !questId)
            {
                LOG_ERROR("module.reward_all_quest_choices", "Ignoring invalid excluded quest ID '{}'.", token);
                continue;
            }
            settings->ExcludedQuestIds.insert(questId);
        }

        std::atomic_store(&gSettings, std::shared_ptr<Settings const>(settings));
        LOG_INFO("module.reward_all_quest_choices", "Quest-aware choice rewards: enabled={}, denyIfFull={}.",
            settings->Enabled, settings->DenyIfFull);
    }

    bool Applies(Settings const& settings, Quest const* quest)
    {
        return settings.Enabled && quest->GetRewChoiceItemsCount() > 1 &&
            settings.ExcludedQuestIds.find(quest->GetQuestId()) == settings.ExcludedQuestIds.end();
    }

    uint32 ExtraCount(Player* player, uint32 itemId, uint32 count, uint64 reserved)
    {
        ItemTemplate const* item = sObjectMgr->GetItemTemplate(itemId);
        if (!item)
            return 0;
        // Currency uses the core's owner cap and independent alt-bot mirror policy.
        if (itemId == LUCKY_COIN_ITEM_ID)
            return count;
        uint64 const owned = uint64(player->GetItemCount(itemId, true)) + player->GetItemCountInMail(itemId);
        return ExtraRewardCount(count, item->MaxCount, owned, reserved);
    }

    bool CanReward(Player* player, Quest const* quest, uint32 selected, bool msg)
    {
        if (uint32 head = RepeatHeadCost(quest->GetQuestId(), player->IsQuestRewarded(quest->GetQuestId())))
        {
            if (!player->HasItemCount(head, 1))
            {
                if (msg)
                {
                    player->SendEquipError(EQUIP_ERR_ITEM_NOT_FOUND, nullptr, nullptr, head);
                    ChatHandler(player->GetSession()).SendSysMessage(
                        "Each repeat of this quest requires a fresh boss head in your bags.");
                }
                return false;
            }
        }

        auto const settings = std::atomic_load(&gSettings);
        if (!Applies(*settings, quest))
            return true;
        if (selected >= QUEST_REWARD_CHOICES_COUNT || !quest->RewardChoiceItemId[selected])
            return false;

        // Automatic rewards must not become stuck COMPLETE with no turn-in to retry.
        bool const requireSpace = settings->DenyIfFull && !quest->HasFlag(QUEST_FLAGS_TRACKING) && !quest->IsDFQuest();
        ItemPosCountVec destinations;
        std::unordered_map<uint32, uint64> reserved;
        std::vector<uint32> itemOrder;
        auto reserve = [&](uint32 itemId, uint32 count)
        {
            if (!itemId || !count)
                return;
            if (reserved.find(itemId) == reserved.end())
                itemOrder.push_back(itemId);
            reserved[itemId] += count;
        };
        auto check = [&](uint32 itemId, uint32 count)
        {
            if (!itemId || !count)
                return true;
            ItemTemplate const* item = sObjectMgr->GetItemTemplate(itemId);
            if (!item || (itemId != LUCKY_COIN_ITEM_ID && item->MaxCount > 0 && count > uint32(item->MaxCount)))
            {
                if (msg)
                    player->SendEquipError(EQUIP_ERR_ITEM_NOT_FOUND, nullptr, nullptr, itemId);
                LOG_ERROR("module.reward_all_quest_choices", "Invalid reward {} x{} for quest {}.",
                    itemId, count, quest->GetQuestId());
                return false;
            }
            if (!requireSpace)
                return true;
            InventoryResult const result = player->CanStoreNewItem(NULL_BAG, NULL_SLOT, destinations, itemId, count);
            if (result == EQUIP_ERR_OK ||
                (itemId == LUCKY_COIN_ITEM_ID && result == EQUIP_ERR_CANT_CARRY_MORE_OF_THIS))
                return true;
            if (msg)
                player->SendEquipError(result, nullptr, nullptr, itemId);
            return false;
        };

        // Core rewards take priority. Reserve their counts before limiting unique extras,
        // including duplicate item IDs across selected, mandatory and extra slots.
        uint32 const selectedItem = quest->RewardChoiceItemId[selected];
        reserve(selectedItem, quest->RewardChoiceItemCount[selected]);
        for (uint8 slot = 0; slot < QUEST_REWARDS_COUNT; ++slot)
            reserve(quest->RewardItemId[slot], quest->RewardItemIdCount[slot]);
        for (auto const& [itemId, requested] : ExtraChoices(quest->RewardChoiceItemId,
            quest->RewardChoiceItemCount, selected))
        {
            if (!sObjectMgr->GetItemTemplate(itemId))
                return check(itemId, requested);
            auto const entry = reserved.find(itemId);
            uint64 const count = entry == reserved.end() ? 0 : entry->second;
            reserve(itemId, ExtraCount(player, itemId, requested, count));
        }
        // Combining identical IDs also lets multiple reward slots share one stack.
        for (uint32 itemId : itemOrder)
        {
            if (reserved[itemId] > std::numeric_limits<uint32>::max() || !check(itemId, uint32(reserved[itemId])))
                return false;
        }
        return true;
    }

    void Reward(Player* player, Quest const* quest, uint32 selected, bool previouslyRewarded,
        CharacterDatabaseTransaction trans)
    {
        // The first reward follows the original introduction, which already consumed its head.
        // IsQuestRewarded is durable even for repeatable quests; GetQuestRewardStatus is not.
        if (uint32 head = RepeatHeadCost(quest->GetQuestId(), previouslyRewarded))
            player->DestroyItemCount(head, 1, true);

        auto const settings = std::atomic_load(&gSettings);
        if (!Applies(*settings, quest))
            return;

        auto const extra = ExtraChoices(quest->RewardChoiceItemId, quest->RewardChoiceItemCount, selected);
        std::vector<std::pair<uint32, uint32>> mailed;
        std::unordered_map<uint32, uint64> reservedMail;
        uint32 stored = 0;
        for (auto const& [itemId, requested] : extra)
        {
            uint32 const count = ExtraCount(player, itemId, requested, reservedMail[itemId]);
            if (!count)
                continue;
            bool const preMirrorAltBotCurrency = itemId == LUCKY_COIN_ITEM_ID;
            if (preMirrorAltBotCurrency)
                BotDataMgr::RewardAltBotCurrencyItem(player, itemId, count);

            ItemPosCountVec destinations;
            Item* item = nullptr;
            if (player->CanStoreNewItem(NULL_BAG, NULL_SLOT, destinations, itemId, count) == EQUIP_ERR_OK)
                item = player->StoreNewItem(destinations, itemId, true, 0, false, !preMirrorAltBotCurrency);
            if (item)
            {
                player->SendNewItem(item, count, true, false, true);
                ++stored;
            }
            else
            {
                mailed.emplace_back(itemId, count);
                reservedMail[itemId] += count;
            }

            if (settings->LogGranted)
                LOG_INFO("module.reward_all_quest_choices", "Quest {} extra {} x{} for {}: {}.",
                    quest->GetQuestId(), itemId, count, player->GetGUID().ToString(), item ? "bags" : "mail");
        }

        if (!mailed.empty())
            player->SendItemRetrievalMail(mailed, false, trans);
        if (settings->Announce && (stored || !mailed.empty()))
            ChatHandler(player->GetSession()).PSendSysMessage(
                "Additional quest choices: {} delivered to your bags, {} sent by the Postmaster.", stored, mailed.size());
    }
}

class mod_reward_all_quest_choices_world : public WorldScript
{
public:
    mod_reward_all_quest_choices_world() : WorldScript("mod_reward_all_quest_choices_world") { }

    void OnAfterConfigLoad(bool /*reload*/) override
    {
        RewardAllQuestChoices::LoadSettings();
    }
};

class mod_reward_all_quest_choices_player : public PlayerScript
{
public:
    mod_reward_all_quest_choices_player() : PlayerScript("mod_reward_all_quest_choices_player",
        { PLAYERHOOK_CAN_REWARD_QUEST, PLAYERHOOK_ON_QUEST_REWARD }) { }

    bool OnPlayerCanRewardQuest(Player* player, Quest const* quest, uint32 reward, bool msg) override
    {
        return RewardAllQuestChoices::CanReward(player, quest, reward, msg);
    }

    void OnPlayerQuestReward(Player* player, Quest const* quest, uint32 reward, bool previouslyRewarded,
        CharacterDatabaseTransaction trans) override
    {
        RewardAllQuestChoices::Reward(player, quest, reward, previouslyRewarded, trans);
    }
};

void AddSC_mod_reward_all_quest_choices()
{
    new mod_reward_all_quest_choices_world();
    new mod_reward_all_quest_choices_player();
}
