#include "LedgerAccess.h"
#include "ConditionMgr.h"
#include "Creature.h"
#include "CreatureAI.h"
#include "CreatureScript.h"
#include "DBCStores.h"
#include "GameTime.h"
#include "GossipDef.h"
#include "Map.h"
#include "ObjectMgr.h"
#include "Player.h"
#include "QuestDef.h"
#include "ScriptMgr.h"
#include <algorithm>
#include <map>
#include <set>
#include <vector>

namespace LedgerAccess
{
namespace
{
class MerchantContext final : public Creature
{
public:
    ~MerchantContext() override
    {
        // Template addons can apply auras during Create, even though this object never enters the world.
        if (GetGUID())
            CleanupsBeforeDelete();
    }
};

std::string Join(std::vector<std::string> const& parts, std::string const& separator)
{
    std::string text;
    for (auto const& part : parts)
        if (!part.empty())
        {
            if (!text.empty())
                text += separator;
            text += part;
            if (text.size() > 512)
            {
                size_t end = 512;
                while (end && (static_cast<unsigned char>(text[end]) & 0xC0) == 0x80)
                    --end;
                text.resize(end);
                return text + "...";
            }
        }
    return text;
}

std::string Describe(ConditionList const& conditions, uint32 depth = 0)
{
    if (depth >= 16)
        return "Additional merchant requirements";
    std::map<uint32, std::vector<std::string>> groups;
    for (Condition const* condition : conditions)
    {
        std::string text = "Additional merchant requirements";
        if (condition->ReferenceId)
            text = Describe(sConditionMgr->GetConditionReferences(condition->ReferenceId), depth + 1);
        if (!condition->ReferenceId && !condition->ConditionTarget)
        {
            if (condition->ConditionType == CONDITION_ACHIEVEMENT)
            {
                if (auto entry = sAchievementStore.LookupEntry(condition->ConditionValue1))
                    text = entry->name[0];
            }
            else if (condition->ConditionType == CONDITION_QUESTREWARDED ||
                condition->ConditionType == CONDITION_QUESTTAKEN ||
                condition->ConditionType == CONDITION_QUEST_COMPLETE)
            {
                if (auto quest = sObjectMgr->GetQuestTemplate(condition->ConditionValue1))
                    text = std::string(condition->ConditionType == CONDITION_QUESTTAKEN ? "Quest in progress: " :
                        "Complete quest: ") + quest->GetTitle();
            }
            else if (condition->ConditionType == CONDITION_REPUTATION_RANK)
            {
                if (auto faction = sFactionStore.LookupEntry(condition->ConditionValue1))
                {
                    static char const* ranks[] = {"Hated", "Hostile", "Unfriendly", "Neutral", "Friendly",
                        "Honored", "Revered", "Exalted"};
                    std::vector<std::string> accepted;
                    for (uint32 rank = 0; rank < 8; ++rank)
                        if (condition->ConditionValue2 & (1u << rank))
                            accepted.emplace_back(ranks[rank]);
                    text = std::string(faction->name[0]) + ": " + Join(accepted, "/");
                }
            }
        }
        if (condition->NegativeCondition)
            text = "Must not meet: " + text;
        groups[condition->ElseGroup].push_back(text);
    }
    std::vector<std::string> alternatives;
    for (auto const& [group, parts] : groups)
        alternatives.push_back("(" + Join(parts, " and ") + ")");
    return Join(alternatives, " or ");
}

bool ReputationCondition(ConditionList const& conditions, uint32 depth = 0)
{
    if (depth >= 16)
        return false;
    for (auto condition : conditions)
    {
        if (condition->ConditionType == CONDITION_REPUTATION_RANK)
            return true;
        if (condition->ReferenceId &&
            ReputationCondition(sConditionMgr->GetConditionReferences(condition->ReferenceId), depth + 1))
            return true;
    }
    return false;
}

bool ReputationMenu(uint32 menu, std::set<uint32>& visited)
{
    if (!menu || visited.size() >= 32 || !visited.insert(menu).second)
        return false;
    auto bounds = sObjectMgr->GetGossipMenuItemsMapBounds(menu);
    for (auto it = bounds.first; it != bounds.second; ++it)
    {
        auto const& option = it->second;
        if (option.OptionType == GOSSIP_OPTION_VENDOR && ReputationCondition(option.Conditions))
            return true;
        if (option.OptionType == GOSSIP_OPTION_GOSSIP && option.ActionMenuID &&
            (ReputationCondition(option.Conditions) || ReputationMenu(option.ActionMenuID, visited)))
            return true;
    }
    return false;
}

struct MenuAccess
{
    bool Found = false;
    bool Allowed = false;
    std::string Requirements;
};

MenuAccess Menu(Player* player, uint32 menu, std::set<uint32>& path)
{
    if (!menu)
        return {};
    if (path.size() >= 16 || !path.insert(menu).second)
        return {true, false, "Merchant access unavailable"};
    MenuAccess result;
    bool unrestricted = false;
    std::vector<std::string> alternatives;
    auto bounds = sObjectMgr->GetGossipMenuItemsMapBounds(menu);
    for (auto it = bounds.first; it != bounds.second; ++it)
    {
        auto const& option = it->second;
        MenuAccess child;
        if (option.OptionType == GOSSIP_OPTION_VENDOR)
            child = {true, true, ""};
        else if (option.OptionType == GOSSIP_OPTION_GOSSIP && option.ActionMenuID)
            child = Menu(player, option.ActionMenuID, path);
        if (!child.Found)
            continue;
        result.Found = true;
        // Use the core evaluator: ElseGroup alternatives, references, negative checks and quests stay intact.
        // A remote storefront never fabricates a world object to satisfy vendor-dependent conditions.
        bool allowed = sConditionMgr->IsObjectMeetToConditions(player, option.Conditions);
        bool special = option.BoxCoded || option.BoxMoney;
        result.Allowed = result.Allowed || (child.Allowed && allowed && !special);
        unrestricted = unrestricted || (child.Allowed && option.Conditions.empty() &&
            child.Requirements.empty() && !special);
        auto text = Join({Describe(option.Conditions), child.Requirements}, " and ");
        if (special)
            text = Join({text, "Special merchant access required"}, " and ");
        alternatives.push_back(text);
    }
    path.erase(menu);
    result.Requirements = unrestricted ? "" : Join(alternatives, " or ");
    return result;
}

struct StockState
{
    uint32 Remaining;
    uint32 Maximum;
    uint32 Interval;
    time_t Updated;
};
// One Ledger storefront per vendor, shared across players. UI/config reloads do not refill stock.
std::map<std::pair<uint32, uint32>, StockState> StorefrontStock;
}

std::unique_ptr<Creature> Merchant(Player* player, uint32 entry)
{
    auto merchant = std::make_unique<MerchantContext>();
    if (!merchant->Create(player->GetMap()->GenerateLowGuid<HighGuid::Unit>(), player->GetMap(),
        player->GetPhaseMask(), entry, 0, player->GetPositionX(), player->GetPositionY(),
        player->GetPositionZ(), player->GetOrientation()) || merchant->GetEntry() != entry ||
        !merchant->HasNpcFlag(UNIT_NPC_FLAG_VENDOR))
        return nullptr;
    // Never add this context to the map, start its AI, summon it or retain it past the request.
    return merchant;
}

Result Check(Player* player, Creature* merchant)
{
    if (!merchant)
        return {false, "", "This merchant is unavailable"};
    Result result;
    if (merchant->IsHostileTo(player))
        return {false, "Friendly standing with this merchant", "This merchant will not trade with you"};
    auto script = merchant->GetScriptName();
    if (!script.empty() && script != "0")
    {
        // These awareness scripts have side-effect-free constructors and expose their live IPP gate in CanBeSeen.
        static std::set<std::string> const awareness = {"npc_ipp_pre_tbc", "npc_ipp_preaq", "npc_ipp_tbc",
            "npc_ipp_wotlk", "npc_ipp_wotlk_ulduar", "npc_ipp_wotlk_totc", "npc_ipp_wotlk_icc"};
        if (!awareness.count(script))
            return {false, "Special merchant access required",
                "This merchant's special access is unavailable remotely"};
        auto awarenessScript = ScriptRegistry<CreatureScript>::GetScriptById(merchant->GetScriptId());
        std::unique_ptr<CreatureAI> ai(awarenessScript ? awarenessScript->GetAI(merchant) : nullptr);
        result.Requirements = "Your current progression must unlock this merchant";
        if (!ai || !ai->CanBeSeen(player))
        {
            result.Allowed = false;
            result.Failure = "Your progression has not unlocked this merchant";
        }
    }
    std::set<uint32> path;
    auto menu = Menu(player, merchant->GetCreatureTemplate()->GossipMenuId, path);
    result.Requirements = Join({result.Requirements, menu.Requirements}, "; ");
    if (menu.Found && !menu.Allowed)
    {
        result.Allowed = false;
        result.Failure = "Requires " + (menu.Requirements.empty() ? "merchant access" : menu.Requirements);
    }
    auto vendorConditions = sConditionMgr->GetConditionsForNpcVendorEvent(merchant->GetEntry(), 0);
    result.Requirements = Join({result.Requirements, Describe(vendorConditions)}, "; ");
    if (!sConditionMgr->IsObjectMeetToConditions(player, vendorConditions))
    {
        result.Allowed = false;
        result.Failure = "Requires " + Describe(vendorConditions);
    }
    return result;
}

std::string ItemConditions(Player* player, uint32 vendor, uint32 item)
{
    auto conditions = sConditionMgr->GetConditionsForNpcVendorEvent(vendor, item);
    return sConditionMgr->IsObjectMeetToConditions(player, conditions) ? "" : "Requires " + Describe(conditions);
}

std::string ItemRequirements(uint32 vendor, uint32 item)
{
    return Describe(sConditionMgr->GetConditionsForNpcVendorEvent(vendor, item));
}

uint32 Stock(uint32 vendor, VendorItem const* offer)
{
    if (!offer->maxcount)
        return UINT32_MAX;
    if (!offer->incrtime)
        return 0;
    time_t now = GameTime::GetGameTime().count();
    auto it = StorefrontStock.try_emplace(std::make_pair(vendor, offer->item),
        StockState{offer->maxcount, offer->maxcount, offer->incrtime, now}).first;
    auto& stock = it->second;
    // Changed stock limits clamp the remaining supply; they do not refill it on every reload.
    stock.Remaining = std::min(stock.Remaining, offer->maxcount);
    if (stock.Interval != offer->incrtime || stock.Maximum != offer->maxcount)
        stock.Updated = now;
    stock.Interval = offer->incrtime;
    stock.Maximum = offer->maxcount;
    if (now > stock.Updated)
    {
        uint64 increments = uint64(now - stock.Updated) / stock.Interval;
        auto item = sObjectMgr->GetItemTemplate(offer->item);
        if (item && increments)
        {
            stock.Remaining = uint32(std::min<uint64>(stock.Maximum,
                uint64(stock.Remaining) + increments * item->BuyCount));
            stock.Updated += increments * stock.Interval;
        }
    }
    return stock.Remaining;
}

void RecordStock(uint32 vendor, VendorItem const* offer, uint32 remaining)
{
    if (offer->maxcount)
        StorefrontStock.insert_or_assign(std::make_pair(vendor, offer->item),
            StockState{remaining, offer->maxcount, offer->incrtime, GameTime::GetGameTime().count()});
}

uint32 FactionExpansion(uint32 faction, uint32 fallback)
{
    // Follow the actual reputation UI hierarchy, not the reseller NPC's combat-stat expansion.
    for (uint32 depth = 0; faction && depth < 16; ++depth)
    {
        if (faction == 980 || faction == 911 || faction == 930)
            return 1;
        if (faction == 1097)
            return 2;
        if (faction == 1118)
            return 0;
        auto entry = sFactionStore.LookupEntry(faction);
        if (!entry || entry->team == faction)
            break;
        faction = entry->team;
    }
    return fallback;
}

bool HasReputationGate(uint32 vendor)
{
    if (ReputationCondition(sConditionMgr->GetConditionsForNpcVendorEvent(vendor, 0)))
        return true;
    if (auto inventory = sObjectMgr->GetNpcVendorItemList(vendor))
        for (auto offer : inventory->m_items)
            if (ReputationCondition(sConditionMgr->GetConditionsForNpcVendorEvent(vendor, offer->item)))
                return true;
    std::set<uint32> visited;
    auto creature = sObjectMgr->GetCreatureTemplate(vendor);
    return creature && ReputationMenu(creature->GossipMenuId, visited);
}
}
