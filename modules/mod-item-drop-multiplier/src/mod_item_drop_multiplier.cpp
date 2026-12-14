#include "ScriptMgr.h"
#include "Player.h"
#include "ObjectMgr.h"
#include "Configuration/Config.h"
#include "Chat.h"
#include "Log.h"
#include "Random.h"

#include <algorithm>
#include <cctype>
#include <cmath>
#include <limits>
#include <mutex>
#include <sstream>
#include <string>
#include <unordered_map>

namespace ItemDropMultiplier
{
    struct Rule
    {
        float Multiplier = 1.0f;
    };

    std::unordered_map<uint32, Rule> Rules;
    std::mutex RulesMutex;

    bool Enabled = true;
    bool ApplyToNormalLoot = true;
    bool ApplyToGroupRollLoot = true;
    bool AnnounceOnLogin = false;

    std::string Trim(std::string value)
    {
        auto notSpace = [](unsigned char c) { return !std::isspace(c); };

        value.erase(value.begin(), std::find_if(value.begin(), value.end(), notSpace));
        value.erase(std::find_if(value.rbegin(), value.rend(), notSpace).base(), value.end());

        return value;
    }

    char const* GetItemQualityColor(uint32 quality)
    {
        switch (quality)
        {
            case 0: return "|cff9d9d9d"; // Poor
            case 1: return "|cffffffff"; // Common
            case 2: return "|cff1eff00"; // Uncommon
            case 3: return "|cff0070dd"; // Rare
            case 4: return "|cffa335ee"; // Epic
            case 5: return "|cffff8000"; // Legendary
            case 6: return "|cffe6cc80"; // Artifact
            case 7: return "|cffe6cc80"; // Heirloom
            default: return "|cffffffff";
        }
    }

    std::string BuildItemLink(uint32 itemId, ItemTemplate const* itemTemplate)
    {
        if (!itemTemplate)
            return std::to_string(itemId);

        std::ostringstream link;
        link << GetItemQualityColor(itemTemplate->Quality)
             << "|Hitem:" << itemId << ":0:0:0:0:0:0:0:0|h["
             << itemTemplate->Name1
             << "]|h|r";

        return link.str();
    }

    bool ParseRule(std::string const& token, uint32& itemId, float& multiplier)
    {
        std::string clean = Trim(token);
        if (clean.empty())
            return false;

        std::size_t separator = clean.find(':');
        if (separator == std::string::npos)
            separator = clean.find('=');

        if (separator == std::string::npos)
            return false;

        std::string itemText = Trim(clean.substr(0, separator));
        std::string multiplierText = Trim(clean.substr(separator + 1));

        if (itemText.empty() || multiplierText.empty())
            return false;

        try
        {
            unsigned long parsedItem = std::stoul(itemText);
            float parsedMultiplier = std::stof(multiplierText);

            if (parsedItem == 0 || parsedItem > std::numeric_limits<uint32>::max())
                return false;

            if (!std::isfinite(parsedMultiplier) || parsedMultiplier <= 1.0f)
                return false;

            itemId = static_cast<uint32>(parsedItem);
            multiplier = parsedMultiplier;
            return true;
        }
        catch (...)
        {
            return false;
        }
    }

    void LoadConfig(bool reload)
    {
        Enabled = sConfigMgr->GetOption<bool>("ItemDropMultiplier.Enabled", true);
        ApplyToNormalLoot = sConfigMgr->GetOption<bool>("ItemDropMultiplier.ApplyToNormalLoot", true);
        ApplyToGroupRollLoot = sConfigMgr->GetOption<bool>("ItemDropMultiplier.ApplyToGroupRollLoot", true);
        AnnounceOnLogin = sConfigMgr->GetOption<bool>("ItemDropMultiplier.AnnounceOnLogin", false);

        std::unordered_map<uint32, Rule> loadedRules;

        std::string rulesText = sConfigMgr->GetOption<std::string>("ItemDropMultiplier.Rules", "");
        std::replace(rulesText.begin(), rulesText.end(), ',', ';');

        std::stringstream stream(rulesText);
        std::string token;

        while (std::getline(stream, token, ';'))
        {
            uint32 itemId = 0;
            float multiplier = 1.0f;

            if (!ParseRule(token, itemId, multiplier))
            {
                if (!Trim(token).empty())
                    LOG_ERROR("module", "ItemDropMultiplier: ignored invalid rule '{}'. Expected itemId:multiplier, for example 32569:2", token);

                continue;
            }

            loadedRules[itemId] = Rule{ multiplier };
        }

        {
            std::lock_guard<std::mutex> guard(RulesMutex);
            Rules.swap(loadedRules);
        }

        LOG_INFO("module", "ItemDropMultiplier: {} with {} configured item rule(s){}.",
                 Enabled ? "enabled" : "disabled",
                 Rules.size(),
                 reload ? " after config reload" : "");
    }

    bool GetRule(uint32 itemId, Rule& rule)
    {
        std::lock_guard<std::mutex> guard(RulesMutex);

        auto itr = Rules.find(itemId);
        if (itr == Rules.end())
            return false;

        rule = itr->second;
        return true;
    }

    uint32 CalculateBonusCount(uint32 originalCount, float multiplier)
    {
        if (originalCount == 0 || multiplier <= 1.0f)
            return 0;

        float rawBonus = static_cast<float>(originalCount) * (multiplier - 1.0f);
        if (rawBonus <= 0.0f || !std::isfinite(rawBonus))
            return 0;

        uint32 bonus = static_cast<uint32>(std::floor(rawBonus));
        float fractional = rawBonus - static_cast<float>(bonus);

        if (fractional > 0.0f && rand_chance() < (fractional * 100.0f))
            ++bonus;

        return bonus;
    }

    void SendBonusMessage(Player* player, uint32 bonusCount, uint32 itemId, ItemTemplate const* itemTemplate)
    {
        if (!player || !player->GetSession())
            return;

        std::ostringstream message;
        message << "|cff40ff40Bonus item:|r You received +"
                << bonusCount
                << "x "
                << BuildItemLink(itemId, itemTemplate)
                << " from the server drop bonus.";

        ChatHandler(player->GetSession()).SendSysMessage(message.str());
    }

    void GiveBonus(Player* player, Item* item, uint32 originalCount)
    {
        if (!Enabled || !player || !item || originalCount == 0)
            return;

        uint32 itemId = item->GetEntry();

        Rule rule;
        if (!GetRule(itemId, rule))
            return;

        ItemTemplate const* itemTemplate = sObjectMgr->GetItemTemplate(itemId);
        if (!itemTemplate)
            return;

        uint32 bonusCount = CalculateBonusCount(originalCount, rule.Multiplier);
        if (bonusCount == 0)
            return;

        ItemPosCountVec destination;
        uint32 noSpaceCount = 0;
        InventoryResult result = player->CanStoreNewItem(NULL_BAG, NULL_SLOT, destination, itemId, bonusCount, &noSpaceCount);

        if (result != EQUIP_ERR_OK || noSpaceCount != 0)
        {
            player->SendEquipError(result, nullptr, nullptr, itemId);

            std::ostringstream message;
            message << "|cffff2020ItemDropMultiplier:|r Could not award bonus "
                    << bonusCount
                    << "x "
                    << BuildItemLink(itemId, itemTemplate)
                    << " because your bags do not have enough room.";

            ChatHandler(player->GetSession()).SendSysMessage(message.str());
            return;
        }

        Item* bonusItem = player->StoreNewItem(destination, itemId, true, Item::GenerateItemRandomPropertyId(itemId));
        if (!bonusItem)
            return;

        player->SendNewItem(bonusItem, bonusCount, true, false);
        SendBonusMessage(player, bonusCount, itemId, itemTemplate);
    }
}

class ItemDropMultiplierWorldScript : public WorldScript
{
public:
    ItemDropMultiplierWorldScript() : WorldScript("ItemDropMultiplierWorldScript", { WORLDHOOK_ON_AFTER_CONFIG_LOAD }) { }

    void OnAfterConfigLoad(bool reload) override
    {
        ItemDropMultiplier::LoadConfig(reload);
    }
};

class ItemDropMultiplierPlayerScript : public PlayerScript
{
public:
    ItemDropMultiplierPlayerScript() : PlayerScript("ItemDropMultiplierPlayerScript", {
        PLAYERHOOK_ON_LOGIN,
        PLAYERHOOK_ON_LOOT_ITEM,
        PLAYERHOOK_ON_GROUP_ROLL_REWARD_ITEM
    }) { }

    void OnPlayerLogin(Player* player) override
    {
        if (ItemDropMultiplier::Enabled && ItemDropMultiplier::AnnounceOnLogin)
            ChatHandler(player->GetSession()).SendSysMessage("This server is running the ItemDropMultiplier module.");
    }

    void OnPlayerLootItem(Player* player, Item* item, uint32 count, ObjectGuid /*lootguid*/) override
    {
        if (!ItemDropMultiplier::ApplyToNormalLoot)
            return;

        ItemDropMultiplier::GiveBonus(player, item, count);
    }

    void OnPlayerGroupRollRewardItem(Player* player, Item* item, uint32 count, RollVote /*voteType*/, Roll* /*roll*/) override
    {
        if (!ItemDropMultiplier::ApplyToGroupRollLoot)
            return;

        ItemDropMultiplier::GiveBonus(player, item, count);
    }
};

void AddSC_mod_item_drop_multiplier()
{
    new ItemDropMultiplierWorldScript();
    new ItemDropMultiplierPlayerScript();
}
