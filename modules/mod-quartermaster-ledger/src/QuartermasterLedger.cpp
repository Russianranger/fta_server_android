// Live reputation-vendor catalogue. Purchase authority stays with the server.
#include "Chat.h"
#include "Config.h"
#include "ConditionMgr.h"
#include "Creature.h"
#include "DBCStores.h"
#include "GameTime.h"
#include "ItemTemplate.h"
#include "LedgerAccess.h"
#include "LedgerCatalogue.h"
#include "ObjectAccessor.h"
#include "ObjectMgr.h"
#include "Player.h"
#include "Random.h"
#include "ScriptMgr.h"
#include "StringFormat.h"
#include "WorldPacket.h"
#include "WorldSession.h"
#include "Timer.h"

#include <algorithm>
#include <charconv>
#include <cmath>
#include <limits>
#include <map>
#include <set>
#include <string_view>
#include <vector>
#include <tuple>

namespace
{
constexpr char const* Prefix = "QMLedger";
constexpr uint32 PageSize = 8;
bool Enabled = true;
std::set<uint32> ExtraVendors;
std::set<uint32> ExcludedVendors;
std::map<ObjectGuid, uint32> LastRequest;
std::map<ObjectGuid, uint32> LastStatus;
std::set<ObjectGuid> Subscribers;
std::vector<uint32> Vendors;
std::set<uint32> DedicatedVendors;
std::map<uint32, std::set<uint32>> OriginalVendors;
std::map<uint32, uint32> ItemExpansions;
time_t CatalogueTime = 0;
struct PurchaseQuote
{
    uint32 Vendor = 0;
    uint32 Slot = 0;
    uint32 Item = 0;
    uint32 Count = 0;
    uint32 Token = 0;
    uint32 Created = 0;
    std::string Terms;
};
std::map<ObjectGuid, PurchaseQuote> Quotes;
std::map<ObjectGuid, bool> PurchaseDelivered;

std::vector<std::string> Split(std::string_view text, char delimiter = '|')
{
    std::vector<std::string> fields;
    while (true)
    {
        auto end = text.find(delimiter);
        fields.emplace_back(text.substr(0, end));
        if (end == std::string_view::npos)
            break;
        text.remove_prefix(end + 1);
    }
    return fields;
}

bool Number(std::string const& text, uint32& value)
{
    auto result = std::from_chars(text.data(), text.data() + text.size(), value);
    return result.ec == std::errc() && result.ptr == text.data() + text.size();
}

std::string Clean(std::string text, size_t limit = 64)
{
    for (char& ch : text)
        if (static_cast<unsigned char>(ch) < 32 || ch == '|')
            ch = ' ';
    // Do not cut a UTF-8 character in half.
    if (text.size() > limit)
    {
        while (limit && (static_cast<unsigned char>(text[limit]) & 0xC0) == 0x80)
            --limit;
        text.resize(limit);
    }
    return text;
}

std::string CurrencyName(uint32 itemId)
{
    auto item = sObjectMgr->GetItemTemplate(itemId);
    std::string name = item ? Clean(item->Name1) : "Unknown currency";
    std::replace(name.begin(), name.end(), ':', ' ');
    std::replace(name.begin(), name.end(), ',', ' ');
    return name;
}

std::string Lower(std::string text)
{
    for (char& ch : text)
        if (ch >= 'A' && ch <= 'Z')
            ch += 'a' - 'A';
    return text;
}

void Send(Player* player, std::string const& text)
{
    if (text.size() > 240)
        return;
    WorldPacket packet;
    ChatHandler::BuildChatPacket(packet, CHAT_MSG_WHISPER, LANG_ADDON, player, player,
        std::string(Prefix) + '\t' + text);
    player->GetSession()->SendPacket(&packet);
}

void Row(Player* player, uint32 request, uint32 index, std::string const& data)
{
    constexpr size_t ChunkSize = 160;
    size_t chunks = (data.size() + ChunkSize - 1) / ChunkSize;
    for (size_t part = 0; part < chunks; ++part)
        Send(player, Acore::StringFormat("ROW|{}|{}|{}|{}|{}", request, index, part + 1, chunks,
            data.substr(part * ChunkSize, ChunkSize)));
}

std::string FactionName(uint32 id)
{
    if (auto faction = sFactionStore.LookupEntry(id))
        return Clean(faction->name[0]);
    return "Other quartermasters";
}

void RefreshCatalogue()
{
    time_t now = GameTime::GetGameTime().count();
    if (CatalogueTime && now - CatalogueTime < 60)
        return;
    Vendors.clear();
    DedicatedVendors.clear();
    OriginalVendors.clear();
    ItemExpansions.clear();
    for (auto const& [entry, creature] : *sObjectMgr->GetCreatureTemplates())
    {
        if (ExcludedVendors.count(entry))
            continue;
        auto inventory = sObjectMgr->GetNpcVendorItemList(entry);
        if (!inventory || inventory->Empty())
            continue;
        bool dedicated = ExtraVendors.count(entry) ||
            Lower(creature.SubName).find("quartermaster") != std::string::npos ||
            LedgerAccess::HasReputationGate(entry);
        bool quartermaster = dedicated;
        for (auto vendorItem : inventory->m_items)
            if (auto item = sObjectMgr->GetItemTemplate(vendorItem->item))
                quartermaster = quartermaster || item->RequiredReputationFaction != 0;
        if (quartermaster)
        {
            Vendors.push_back(entry);
            if (dedicated)
            {
                DedicatedVendors.insert(entry);
                for (auto offer : inventory->m_items)
                    if (auto item = sObjectMgr->GetItemTemplate(offer->item))
                    {
                        OriginalVendors[item->ItemId].insert(entry);
                        auto faction = sFactionTemplateStore.LookupEntry(creature.faction);
                        if (!item->RequiredReputationFaction ||
                            (faction && faction->faction == item->RequiredReputationFaction))
                        {
                            uint32 expansion = std::max(creature.expansion,
                                LedgerAccess::FactionExpansion(item->RequiredReputationFaction, 0));
                            auto [it, added] = ItemExpansions.emplace(item->ItemId, expansion);
                            if (!added)
                                it->second = std::min(it->second, expansion);
                        }
                    }
            }
        }
    }
    std::sort(Vendors.begin(), Vendors.end());
    CatalogueTime = now;
}

bool ListedOffer(uint32 vendor, ItemTemplate const* item)
{
    return item && (DedicatedVendors.count(vendor) || item->RequiredReputationFaction ||
        OriginalVendors.count(item->ItemId));
}

// Request-local results keep catalogue scans from repeatedly constructing the same merchant context.
// Quotes and purchases always create a fresh cache, so changed unlocks are checked again before charging.
class AccessChecks
{
public:
    explicit AccessChecks(Player* player) : _player(player) { }

    LedgerAccess::Result Vendor(uint32 entry)
    {
        auto found = _vendors.find(entry);
        if (found == _vendors.end())
        {
            auto merchant = LedgerAccess::Merchant(_player, entry);
            found = _vendors.emplace(entry, LedgerAccess::Check(_player, merchant.get())).first;
        }
        return found->second;
    }

    LedgerAccess::Result Offer(uint32 entry, uint32 item)
    {
        auto access = Vendor(entry);
        auto requirement = LedgerAccess::ItemRequirements(entry, item);
        if (!requirement.empty())
        {
            if (!access.Requirements.empty())
                access.Requirements += "; ";
            access.Requirements += requirement;
        }
        auto failure = LedgerAccess::ItemConditions(_player, entry, item);
        if (!failure.empty())
        {
            access.Allowed = false;
            access.Failure = failure;
        }
        // A generic reseller must not turn a Champion/Crusader/IPP reward into an ungated purchase.
        auto originals = OriginalVendors.find(item);
        if (!DedicatedVendors.count(entry) && originals != OriginalVendors.end())
        {
            auto found = _originals.find(item);
            if (found == _originals.end())
            {
                LedgerAccess::Result original;
                original.Allowed = false;
                bool unrestricted = false;
                for (uint32 source : originals->second)
                {
                    auto sourceAccess = Vendor(source);
                    auto itemCondition = LedgerAccess::ItemConditions(_player, source, item);
                    original.Allowed = original.Allowed || (sourceAccess.Allowed && itemCondition.empty());
                    auto text = sourceAccess.Requirements;
                    auto itemText = LedgerAccess::ItemRequirements(source, item);
                    if (!itemText.empty())
                        text += (text.empty() ? "" : " and ") + itemText;
                    unrestricted = unrestricted || (sourceAccess.Allowed && itemCondition.empty() && text.empty());
                    // Bound descriptions; the checks above still evaluate every alternative in full.
                    if (!text.empty() && original.Requirements.size() < 480)
                    {
                        if (!original.Requirements.empty())
                            original.Requirements += " or ";
                        original.Requirements += "(" + text + ")";
                    }
                }
                if (unrestricted)
                    original.Requirements.clear();
                found = _originals.emplace(item, std::move(original)).first;
            }
            auto const& original = found->second;
            if (!original.Requirements.empty())
            {
                if (!access.Requirements.empty())
                    access.Requirements += "; ";
                access.Requirements += "Original quartermaster: " + original.Requirements;
            }
            if (!original.Allowed)
            {
                access.Allowed = false;
                access.Failure = "Unlock an original quartermaster for this reward";
            }
        }
        return access;
    }

private:
    Player* _player; // Borrowed only during this request; the cache never outlives the caller.
    std::map<uint32, LedgerAccess::Result> _vendors;
    std::map<uint32, LedgerAccess::Result> _originals;
};

struct Reward
{
    uint32 Vendor;
    uint32 Slot;
    uint32 Item;
    uint32 Faction;
    uint32 Price;
    uint32 Rank;
    uint32 Expansion;
    uint32 Display;
    uint32 ItemLevel;
    std::string Name;
    std::string VendorName;
    uint32 VendorCount = 1;
    std::string GateText;
    std::string AccessFailure;
};

std::string Requirements(Player* player, Reward const& reward, VendorItem const* vendorItem,
    ItemTemplate const* item)
{
    std::string reason;
    auto add = [&reason](std::string const& text)
    {
        if (!reason.empty())
            reason += "; ";
        reason += text;
    };
    if (item->RequiredReputationFaction &&
        uint32(player->GetReputationRank(item->RequiredReputationFaction)) < item->RequiredReputationRank)
        add("Reputation too low");
    if (!player->HasEnoughMoney(reward.Price))
        add("Not enough gold");
    if (vendorItem->ExtendedCost)
    {
        auto cost = sItemExtendedCostStore.LookupEntry(vendorItem->ExtendedCost);
        if (!cost)
            add("Price unavailable");
        else
        {
            if (player->GetHonorPoints() < cost->reqhonorpoints)
                add("Not enough honor");
            if (player->GetArenaPoints() < cost->reqarenapoints)
                add("Not enough arena points");
            if (player->GetMaxPersonalArenaRatingRequirement(cost->reqarenaslot) < cost->reqpersonalarenarating)
                add("Arena rating too low");
            for (uint32 i = 0; i < MAX_ITEM_EXTENDED_COST_REQUIREMENTS; ++i)
                if (cost->reqitem[i] && !player->HasItemCount(cost->reqitem[i], cost->reqitemcount[i]))
                {
                    add("Missing currency items");
                    break;
                }
        }
    }
    if ((item->HasFlag2(ITEM_FLAG2_FACTION_HORDE) && player->GetTeamId(true) == TEAM_ALLIANCE) ||
        (item->HasFlag2(ITEM_FLAG2_FACTION_ALLIANCE) && player->GetTeamId(true) == TEAM_HORDE))
        add("Opposite faction");
    if (!reward.AccessFailure.empty())
        add(reward.AccessFailure);
    return reason;
}

std::string Encode(Player* player, Reward const& reward)
{
    auto inventory = sObjectMgr->GetNpcVendorItemList(reward.Vendor);
    auto vendorItem = inventory ? inventory->GetItem(reward.Slot) : nullptr;
    auto item = sObjectMgr->GetItemTemplate(reward.Item);
    if (!vendorItem || !item)
        return "";
    auto cost = sItemExtendedCostStore.LookupEntry(vendorItem->ExtendedCost);
    std::string tokens;
    if (cost)
        for (uint32 i = 0; i < MAX_ITEM_EXTENDED_COST_REQUIREMENTS; ++i)
            if (cost->reqitem[i])
            {
                if (!tokens.empty())
                    tokens += ',';
                tokens += Acore::StringFormat("{}:{}:{}:{}", cost->reqitem[i], cost->reqitemcount[i],
                    player->GetItemCount(cost->reqitem[i]), CurrencyName(cost->reqitem[i]));
            }
    auto creature = sObjectMgr->GetCreatureTemplate(reward.Vendor);
    auto vendorFaction = creature ? sFactionTemplateStore.LookupEntry(creature->faction) : nullptr;
    uint32 discountFaction = vendorFaction ? vendorFaction->faction : 0;
    // Fields are bounded and chunked; send exact per-purchase costs, never client-supplied prices.
    return Acore::StringFormat(
        "{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}",
        reward.Vendor, reward.Slot, reward.Item, Clean(item->Name1), item->Quality, reward.VendorName,
        reward.Faction, FactionName(reward.Faction), item->RequiredReputationFaction, item->RequiredReputationRank,
        uint32(player->GetReputationRank(item->RequiredReputationFaction ? item->RequiredReputationFaction : reward.Faction)),
        reward.Price, item->BuyCount, cost ? cost->reqhonorpoints : 0, cost ? cost->reqarenapoints : 0,
        cost ? cost->reqpersonalarenarating : 0, tokens, vendorItem->maxcount,
        Clean(Requirements(player, reward, vendorItem, item), 160), item->RequiredLevel,
        item->RequiredSkill, item->RequiredSkillRank, item->AllowableClass, item->AllowableRace,
        discountFaction, player->CanUseItem(item) == EQUIP_ERR_OK ? 1 : 0, vendorItem->ExtendedCost, reward.Expansion,
        reward.VendorCount, Clean(reward.GateText, 480));
}

void Browse(Player* player, std::vector<std::string> const& args, uint32 request)
{
    uint32 page = 0, vendorFilter = 0, factionFilter = 0, sort = 0, usable = 0, itemFilter = 0;
    if ((args.size() != 8 && args.size() != 9) || !Number(args[2], page) || !Number(args[3], vendorFilter) ||
        !Number(args[4], factionFilter) || !Number(args[5], sort) || !Number(args[6], usable) ||
        (args.size() == 9 && !Number(args[8], itemFilter)) ||
        page == 0 || page > 100000 || sort > 4 || usable > 1 || args[7].size() > 64)
    {
        Send(player, Acore::StringFormat("ERR|{}|Could not load these rewards. Please refresh.", request));
        return;
    }
    RefreshCatalogue();
    std::string query = Lower(args[7]);
    std::vector<Reward> rewards;
    std::map<uint32, std::pair<std::string, uint32>> groups;
    std::set<std::tuple<uint32, std::string, uint32>> groupItems;
    AccessChecks accessChecks(player);
    for (uint32 entry : Vendors)
    {
        auto creature = sObjectMgr->GetCreatureTemplate(entry);
        auto inventory = sObjectMgr->GetNpcVendorItemList(entry);
        if (!creature || !inventory)
            continue;
        auto factionTemplate = sFactionTemplateStore.LookupEntry(creature->faction);
        uint32 vendorFaction = factionTemplate ? factionTemplate->faction : 0;
        if (vendorFilter && vendorFilter != entry)
            continue;
        for (uint32 slot = 0; slot < inventory->m_items.size(); ++slot)
        {
            auto vendorItem = inventory->GetItem(slot);
            auto item = sObjectMgr->GetItemTemplate(vendorItem->item);
            if (!ListedOffer(entry, item) || (itemFilter && itemFilter != item->ItemId))
                continue;
            auto factions = LedgerCatalogue::Factions(item->RequiredReputationFaction, vendorFaction,
                DedicatedVendors.count(entry) != 0);
            uint32 faction = factions.RequiredOrVendor;
            if (!factions.Includes(factionFilter))
                continue;
            if (!query.empty() && Lower(item->Name1).find(query) == std::string::npos &&
                Lower(creature->Name).find(query) == std::string::npos &&
                Lower(FactionName(faction)).find(query) == std::string::npos &&
                (!factions.Quartermaster || Lower(FactionName(factions.Quartermaster)).find(query) == std::string::npos))
                continue;
            auto access = accessChecks.Offer(entry, item->ItemId);
            uint32 expansion = LedgerAccess::FactionExpansion(item->RequiredReputationFaction, creature->expansion);
            if (auto it = ItemExpansions.find(item->ItemId); it != ItemExpansions.end())
                expansion = it->second;
            Reward reward{entry, slot, item->ItemId, faction, 0, item->RequiredReputationRank, expansion,
                item->DisplayInfoID, item->ItemLevel,
                item->Name1, Clean(creature->Name), 1, access.Requirements, access.Failure};
            if (vendorItem->IsGoldRequired(item) && item->BuyPrice > 0)
                reward.Price = uint32(std::floor(item->BuyPrice * player->GetReputationPriceDiscount(factionTemplate)));
            if (usable && (player->CanUseItem(item) != EQUIP_ERR_OK || !Requirements(player, reward, vendorItem, item).empty()))
                continue;
            rewards.push_back(reward);
            auto addGroup = [&](uint32 key)
            {
                auto& group = groups[key];
                group.first = args[0] == "VENDORS" ? Clean(creature->Name) : FactionName(key);
                if (groupItems.emplace(key, Lower(item->Name1), item->DisplayInfoID).second)
                    ++group.second;
            };
            addGroup(args[0] == "VENDORS" ? entry : faction);
            if (args[0] != "VENDORS" && factions.Quartermaster && factions.Quartermaster != faction)
                addGroup(factions.Quartermaster);
        }
    }
    bool grouped = args[0] != "ITEMS";
    if (!grouped && !itemFilter)
    {
        using Presentation = std::tuple<std::string, uint32, uint32>;
        std::map<Presentation, Reward> unique;
        std::map<Presentation, std::set<uint32>> sources;
        for (auto const& reward : rewards)
        {
            Presentation presentation{Lower(reward.Name), reward.Display, reward.Faction};
            sources[presentation].insert(reward.Vendor);
            auto [it, added] = unique.emplace(presentation, reward);
            auto priority = [player](Reward const& candidate)
            {
                auto creature = sObjectMgr->GetCreatureTemplate(candidate.Vendor);
                bool official = creature && Lower(creature->SubName).find("quartermaster") != std::string::npos;
                auto inventory = sObjectMgr->GetNpcVendorItemList(candidate.Vendor);
                auto offer = inventory ? inventory->GetItem(candidate.Slot) : nullptr;
                auto item = sObjectMgr->GetItemTemplate(candidate.Item);
                bool unavailable = !offer || !item || player->CanUseItem(item) != EQUIP_ERR_OK ||
                    !Requirements(player, candidate, offer, item).empty();
                return std::tuple(unavailable, !official, std::numeric_limits<uint32>::max() - candidate.ItemLevel,
                    candidate.Price, candidate.Vendor, candidate.Item);
            };
            if (!added && priority(reward) < priority(it->second))
                it->second = reward;
        }
        rewards.clear();
        for (auto& [presentation, reward] : unique)
        {
            reward.VendorCount = uint32(sources[presentation].size());
            rewards.push_back(std::move(reward));
        }
    }
    std::sort(rewards.begin(), rewards.end(), [sort](Reward const& a, Reward const& b)
    {
        if (sort == 1 && a.VendorName != b.VendorName)
            return a.VendorName < b.VendorName;
        if (sort == 2 && a.Rank != b.Rank)
            return a.Rank < b.Rank;
        if (sort == 3 && a.Price != b.Price)
            return a.Price < b.Price;
        if (sort == 4 && a.Expansion != b.Expansion)
            return a.Expansion < b.Expansion;
        return std::tie(a.Name, a.Vendor, a.Slot) < std::tie(b.Name, b.Vendor, b.Slot);
    });
    std::vector<std::pair<uint32, std::pair<std::string, uint32>>> sortedGroups(groups.begin(), groups.end());
    std::sort(sortedGroups.begin(), sortedGroups.end(), [](auto const& a, auto const& b)
    {
        return std::tie(a.second.first, a.first) < std::tie(b.second.first, b.first);
    });
    uint32 total = grouped ? sortedGroups.size() : rewards.size();
    uint32 pages = std::max(1u, (total + PageSize - 1) / PageSize);
    page = std::min(page, pages);
    Send(player, Acore::StringFormat("BEGIN|{}|{}|{}|{}|{}", request, args[0], page, pages, total));
    uint32 begin = (page - 1) * PageSize;
    for (uint32 index = begin; index < std::min(total, begin + PageSize); ++index)
    {
        if (grouped)
        {
            auto const& group = sortedGroups[index];
            Row(player, request, index - begin + 1,
                Acore::StringFormat("{}|{}|{}", group.first, group.second.first, group.second.second));
        }
        else
            Row(player, request, index - begin + 1, Encode(player, rewards[index]));
    }
    Send(player, Acore::StringFormat("END|{}", request));
}

std::string PurchaseTerms(Player* player, Creature* vendor, VendorItem const* offer,
    ItemTemplate const* item, uint32 count)
{
    uint64 basePrice = offer->IsGoldRequired(item) && item->BuyPrice > 0 ? uint64(item->BuyPrice) * count : 0;
    if (basePrice > MAX_MONEY_AMOUNT || uint64(item->BuyCount) * count > UINT32_MAX)
        return "";
    double discountedPrice = std::floor(basePrice * player->GetReputationPriceDiscount(vendor));
    if (!std::isfinite(discountedPrice) || discountedPrice < 0 || discountedPrice > MAX_MONEY_AMOUNT)
        return "";
    uint32 price = uint32(discountedPrice);
    auto cost = sItemExtendedCostStore.LookupEntry(offer->ExtendedCost);
    if (offer->ExtendedCost && !cost)
        return "";
    if (cost && (uint64(cost->reqhonorpoints) * count > INT32_MAX ||
        uint64(cost->reqarenapoints) * count > INT32_MAX))
        return "";
    std::string tokens;
    if (cost)
        for (uint32 i = 0; i < MAX_ITEM_EXTENDED_COST_REQUIREMENTS; ++i)
            if (cost->reqitem[i])
            {
                if (uint64(cost->reqitemcount[i]) * count > UINT32_MAX)
                    return "";
                if (!tokens.empty())
                    tokens += ',';
                tokens += Acore::StringFormat("{}:{}:{}", cost->reqitem[i],
                    uint64(cost->reqitemcount[i]) * count, CurrencyName(cost->reqitem[i]));
            }
    return Acore::StringFormat("{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{}",
        price, item->BuyCount * count, cost ? uint64(cost->reqhonorpoints) * count : 0,
        cost ? uint64(cost->reqarenapoints) * count : 0, tokens, offer->ExtendedCost,
        cost ? cost->reqpersonalarenarating : 0, cost ? cost->reqarenaslot : 0,
        item->RequiredReputationFaction, item->RequiredReputationRank, offer->maxcount,
        item->AllowableClass, item->AllowableRace);
}

void Purchase(Player* player, std::vector<std::string> const& args, uint32 request)
{
    auto error = [player, request](std::string const& text)
    {
        Send(player, Acore::StringFormat("ERR|{}|{}", request, text));
    };
    if (args[0] == "QUOTE")
    {
        Quotes.erase(player->GetGUID());
        uint32 entry = 0, slot = 0, itemId = 0, extendedCost = 0, count = 0;
        if (args.size() != 7 || !Number(args[2], entry) || !Number(args[3], slot) ||
            !Number(args[4], itemId) || !Number(args[5], extendedCost) || !Number(args[6], count) ||
            count == 0 || count > 20)
        {
            error("Choose between 1 and 20 purchases.");
            return;
        }
        RefreshCatalogue();
        if (!std::binary_search(Vendors.begin(), Vendors.end(), entry))
        {
            error("This quartermaster is no longer listed.");
            return;
        }
        auto vendor = LedgerAccess::Merchant(player, entry);
        auto access = AccessChecks(player).Offer(entry, itemId);
        if (!access.Allowed)
        {
            error(Clean(access.Failure, 160));
            return;
        }
        auto inventory = vendor ? vendor->GetVendorItems() : nullptr;
        auto offer = inventory ? inventory->GetItem(slot) : nullptr;
        auto item = sObjectMgr->GetItemTemplate(itemId);
        if (!vendor || !offer || !ListedOffer(entry, item) || offer->item != itemId ||
            offer->ExtendedCost != extendedCost)
        {
            error("The vendor's stock changed. Refresh and choose the reward again.");
            return;
        }
        auto condition = LedgerAccess::ItemConditions(player, entry, itemId);
        if (!condition.empty())
        {
            error(Clean(condition, 160));
            return;
        }
        if (offer->maxcount && LedgerAccess::Stock(entry, offer) < uint64(item->BuyCount) * count)
        {
            error("The quartermaster does not have enough stock.");
            return;
        }
        auto terms = PurchaseTerms(player, vendor.get(), offer, item, count);
        if (terms.empty())
        {
            error("This quantity or price is unavailable.");
            return;
        }
        uint32 token = urand(1, UINT32_MAX);
        Quotes[player->GetGUID()] = {entry, slot, itemId, count, token, getMSTime(), terms};
        // Long token costs use the same bounded row transport as catalogue details.
        Send(player, Acore::StringFormat("BEGIN|{}|QUOTE|1|1|1", request));
        Row(player, request, 1, Acore::StringFormat("{}|{}", token, terms));
        Send(player, Acore::StringFormat("END|{}", request));
        return;
    }

    uint32 token = 0;
    auto it = Quotes.find(player->GetGUID());
    if (args.size() != 3 || !Number(args[2], token) || it == Quotes.end() || it->second.Token != token)
    {
        error("That purchase confirmation is no longer valid. Please try again.");
        return;
    }
    PurchaseQuote quote = it->second;
    // Consume before every validation and before charging. Duplicate confirmations cannot buy twice.
    Quotes.erase(it);
    if (getMSTimeDiff(quote.Created, getMSTime()) > 30000)
    {
        error("The price confirmation expired. Please try again.");
        return;
    }
    RefreshCatalogue();
    if (!std::binary_search(Vendors.begin(), Vendors.end(), quote.Vendor))
    {
        error("This quartermaster is no longer listed.");
        return;
    }
    auto vendor = LedgerAccess::Merchant(player, quote.Vendor);
    auto access = AccessChecks(player).Offer(quote.Vendor, quote.Item);
    if (!access.Allowed)
    {
        error(Clean(access.Failure, 160));
        return;
    }
    auto inventory = vendor ? vendor->GetVendorItems() : nullptr;
    auto offer = inventory ? inventory->GetItem(quote.Slot) : nullptr;
    auto item = sObjectMgr->GetItemTemplate(quote.Item);
    if (!vendor || !offer || !ListedOffer(quote.Vendor, item) || offer->item != quote.Item ||
        PurchaseTerms(player, vendor.get(), offer, item, quote.Count) != quote.Terms)
    {
        error("The price or requirements changed. Please confirm the purchase again.");
        return;
    }
    auto condition = LedgerAccess::ItemConditions(player, quote.Vendor, quote.Item);
    if (!condition.empty())
    {
        error(Clean(condition, 160));
        return;
    }
    if (offer->maxcount)
    {
        uint32 remaining = LedgerAccess::Stock(quote.Vendor, offer);
        if (remaining < uint64(item->BuyCount) * quote.Count)
        {
            error("The quartermaster does not have enough stock.");
            return;
        }
        vendor->UpdateVendorItemCurrentCount(offer, offer->maxcount - remaining);
    }
    PurchaseDelivered[player->GetGUID()] = false;
    player->BuyItemFromVendorSlot(vendor->GetGUID(), quote.Slot, quote.Item, uint8(quote.Count),
        NULL_BAG, NULL_SLOT, vendor.get());
    bool delivered = PurchaseDelivered[player->GetGUID()];
    PurchaseDelivered.erase(player->GetGUID());
    // BuyItemFromVendorSlot's bool is a limited-stock refresh flag, not a success result.
    if (delivered)
    {
        LedgerAccess::RecordStock(quote.Vendor, offer, vendor->GetVendorItemCurrentCount(offer));
        Send(player, Acore::StringFormat("BOUGHT|{}|{}", request, quote.Item));
    }
    else
        error("Purchase declined. Check the game's vendor error, your requirements and bag space.");
}

class LedgerWorld : public WorldScript
{
public:
    LedgerWorld() : WorldScript("QuartermasterLedgerWorld") { }

    void OnAfterConfigLoad(bool reload) override
    {
        Enabled = sConfigMgr->GetOption<bool>("QuartermasterLedger.Enable", true);
        ExtraVendors.clear();
        ExcludedVendors.clear();
        for (auto const& token : Split(sConfigMgr->GetOption<std::string>("QuartermasterLedger.ExtraVendors", ""), ','))
        {
            uint32 entry = 0;
            if (Number(token, entry))
                ExtraVendors.insert(entry);
        }
        for (auto const& token : Split(sConfigMgr->GetOption<std::string>("QuartermasterLedger.ExcludedVendors", ""), ','))
        {
            uint32 entry = 0;
            if (Number(token, entry))
                ExcludedVendors.insert(entry);
        }
        CatalogueTime = 0;
        Quotes.clear();
        if (reload)
            for (ObjectGuid const guid : Subscribers)
                if (Player* player = ObjectAccessor::FindConnectedPlayer(guid))
                    Send(player, Enabled ? "STATE|0|1" : "STATE|0|0");
    }
};

class LedgerPlayer : public PlayerScript
{
public:
    LedgerPlayer() : PlayerScript("QuartermasterLedgerPlayer",
        {PLAYERHOOK_CAN_PLAYER_USE_PRIVATE_CHAT, PLAYERHOOK_ON_LOGOUT, PLAYERHOOK_ON_AFTER_STORE_OR_EQUIP_NEW_ITEM}) { }

    void OnPlayerLogout(Player* player) override
    {
        LastRequest.erase(player->GetGUID());
        LastStatus.erase(player->GetGUID());
        Subscribers.erase(player->GetGUID());
        Quotes.erase(player->GetGUID());
        PurchaseDelivered.erase(player->GetGUID());
    }

    void OnPlayerAfterStoreOrEquipNewItem(Player* player, uint32 /*vendorslot*/, Item* item, uint8 /*count*/,
        uint8 /*bag*/, uint8 /*slot*/, ItemTemplate const* /*itemTemplate*/, Creature* /*vendor*/,
        VendorItem const* /*vendorItem*/, bool /*store*/) override
    {
        auto pending = PurchaseDelivered.find(player->GetGUID());
        if (pending != PurchaseDelivered.end() && item)
            pending->second = true;
    }

    bool OnPlayerCanUseChat(Player* player, uint32 type, uint32 language, std::string& message,
        Player* receiver) override
    {
        if (!player || receiver != player || type != CHAT_MSG_WHISPER || language != LANG_ADDON ||
            message.rfind(std::string(Prefix) + '\t', 0) != 0)
            return true;
        auto args = Split(std::string_view(message).substr(std::char_traits<char>::length(Prefix) + 1));
        uint32 request = 0;
        if (message.size() > 240 || args.size() < 2 || !Number(args[1], request))
            return false;
        // Availability must be discoverable even when catalogue and purchase requests are blocked.
        if (args[0] == "STATUS" && args.size() == 2)
        {
            uint32 now = getMSTime();
            auto previous = LastStatus.find(player->GetGUID());
            if (previous == LastStatus.end() || getMSTimeDiff(previous->second, now) >= 1000)
            {
                LastStatus[player->GetGUID()] = now;
                Subscribers.insert(player->GetGUID());
                Send(player, Enabled ? "STATE|0|1" : "STATE|0|0");
            }
            return false;
        }
        if (!Enabled)
        {
            Send(player, "STATE|0|0");
            Send(player, Acore::StringFormat("ERR|{}|Quartermaster Ledger is disabled on this server.", request));
            return false;
        }
        uint32 now = getMSTime();
        auto previous = LastRequest.find(player->GetGUID());
        if (previous != LastRequest.end() && getMSTimeDiff(previous->second, now) < 300)
        {
            Send(player, Acore::StringFormat("ERR|{}|Please wait a moment before refreshing.", request));
            return false;
        }
        LastRequest[player->GetGUID()] = now;
        if (args[0] == "ITEMS" || args[0] == "VENDORS" || args[0] == "FACTIONS")
            Browse(player, args, request);
        else if (args[0] == "QUOTE" || args[0] == "BUY")
            Purchase(player, args, request);
        else
            Send(player, Acore::StringFormat("ERR|{}|Unsupported request.", request));
        return false;
    }
};
}

void AddQuartermasterLedgerScripts()
{
    new LedgerWorld();
    new LedgerPlayer();
}
