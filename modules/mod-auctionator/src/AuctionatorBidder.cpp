#include "AuctionatorBidder.h"
#include "Auctionator.h"
#include "AuctionHouseSearcher.h"
#include "DatabaseEnv.h"
#include "QueryResult.h"
#include "ObjectMgr.h"
#include "ScriptMgr.h"
#include "StringFormat.h"

#include <algorithm>
#include <chrono>
#include <limits>
#include <random>

namespace
{
    std::mt19937& GetBidderRng()
    {
        static thread_local std::mt19937 rng(std::random_device{}());
        return rng;
    }

    char const* GetAuctionHouseLabel(uint32 auctionHouseId)
    {
        switch (auctionHouseId)
        {
            case static_cast<uint32>(AuctionHouseId::Alliance):
                return "Alliance";
            case static_cast<uint32>(AuctionHouseId::Horde):
                return "Horde";
            case static_cast<uint32>(AuctionHouseId::Neutral):
                return "Neutral";
            default:
                return "Unknown";
        }
    }

    float GetHousePriceMultiplier(AuctionatorConfig const* config, uint32 auctionHouseId)
    {
        if (!config)
            return 1.0f;

        switch (auctionHouseId)
        {
            case static_cast<uint32>(AuctionHouseId::Alliance):
                return config->allianceSeller.priceMultiplier;
            case static_cast<uint32>(AuctionHouseId::Horde):
                return config->hordeSeller.priceMultiplier;
            case static_cast<uint32>(AuctionHouseId::Neutral):
                return config->neutralSeller.priceMultiplier;
            default:
                return 1.0f;
        }
    }
}

AuctionatorBidder::AuctionatorBidder(uint32 auctionHouseIdParam, ObjectGuid buyer, AuctionatorConfig* auctionatorConfig)
{
    SetLogPrefix("[AuctionatorBidder] ");
    auctionHouseId = auctionHouseIdParam;
    buyerGuid = buyer;
    ahMgr = sAuctionMgr->GetAuctionsMapByHouseId(static_cast<AuctionHouseId>(auctionHouseId));
    config = auctionatorConfig;
    bidOnOwn = config ? config->bidOnOwn : 0;
}

AuctionatorBidder::~AuctionatorBidder() = default;

void AuctionatorBidder::LogItemAction(std::string const& message) const
{
    if (config && config->loggingConfig.itemActionInfo)
        logInfo(message);
    else
        logDebug(message);
}

void AuctionatorBidder::LogCycleSummary(AuctionatorBidderStats const& stats) const
{
    if (!config || !config->loggingConfig.cycleSummaryInfo)
        return;

    logInfo(Acore::StringFormat(
        "{} bidder cycle summary: visible={}, candidates={}, priority_market_candidates={}, budget={}, considered={}, buyouts={}, bids={}, skipped_price={}, skipped_existing_bid={}, skipped_ineligible={}, missing_auction={}, missing_template={}, market_lookups={}, market_hits={}",
        GetAuctionHouseLabel(stats.auctionHouseId),
        stats.visibleAuctionIds,
        stats.candidateAuctionIds,
        stats.priorityMarketCandidateAuctionIds,
        stats.cycleBudget,
        stats.consideredAuctions,
        stats.buyoutsCompleted,
        stats.bidsPlaced,
        stats.skippedTooExpensive,
        stats.skippedAlreadyBid,
        stats.skippedIneligibleItems,
        stats.missingAuctions,
        stats.missingTemplates,
        stats.marketPriceLookups,
        stats.marketPriceHits
    ));
}

void AuctionatorBidder::AppendCandidateAuctionIds(std::vector<uint32>& auctionIds, uint32 ownerToSkip, uint32 startAuctionId,
    bool greaterOrEqual, uint32 limit) const
{
    if (!config || limit == 0)
        return;

    std::string const worldDbName = WorldDatabase.GetConnectionInfo()->database;
    bool const applyExpansionFilters = config->itemOriginConfig.bidderRespectExpansionExclusions != 0;
    std::string const originJoin = gAuctionator->IsItemOriginManifestAvailable()
        ? " LEFT JOIN " + worldDbName + ".item_origin_manifest iom ON iom.entry = it.entry "
        : std::string();
    std::string const eligibilityConditions = gAuctionator->BuildItemTemplateEligibilityConditions(
        "it", "iom", applyExpansionFilters);

    std::string query = greaterOrEqual ? R"(
        SELECT
            ah.id
        FROM auctionhouse ah
            INNER JOIN item_instance ii ON ii.guid = ah.itemguid
            INNER JOIN )" + worldDbName + R"(.item_template it ON it.entry = ii.itemEntry
            )" + originJoin + R"(
            INNER JOIN )" + worldDbName + R"(.mod_auctionator_itemclass_config aicconf ON
                aicconf.class = it.class AND
                aicconf.subclass = it.subclass AND
                it.bonding != 1 AND
                it.bonding != 4 AND
                (it.bonding >= aicconf.bonding OR it.bonding = 0)
            LEFT JOIN )" + worldDbName + R"(.mod_auctionator_disabled_items dis ON it.entry = dis.item
        WHERE ah.itemowner <> {} AND ah.houseid = {} AND ah.id >= {} AND dis.item IS NULL
    )" + eligibilityConditions + R"(
        ORDER BY ah.id
        LIMIT {}
    )" : R"(
        SELECT
            ah.id
        FROM auctionhouse ah
            INNER JOIN item_instance ii ON ii.guid = ah.itemguid
            INNER JOIN )" + worldDbName + R"(.item_template it ON it.entry = ii.itemEntry
            )" + originJoin + R"(
            INNER JOIN )" + worldDbName + R"(.mod_auctionator_itemclass_config aicconf ON
                aicconf.class = it.class AND
                aicconf.subclass = it.subclass AND
                it.bonding != 1 AND
                it.bonding != 4 AND
                (it.bonding >= aicconf.bonding OR it.bonding = 0)
            LEFT JOIN )" + worldDbName + R"(.mod_auctionator_disabled_items dis ON it.entry = dis.item
        WHERE ah.itemowner <> {} AND ah.houseid = {} AND ah.id < {} AND dis.item IS NULL
    )" + eligibilityConditions + R"(
        ORDER BY ah.id
        LIMIT {}
    )";

    QueryResult result = CharacterDatabase.Query(query, ownerToSkip, auctionHouseId, startAuctionId, limit);
    if (!result)
        return;

    do
    {
        auctionIds.push_back(result->Fetch()->Get<uint32>());
    } while (result->NextRow());
}

void AuctionatorBidder::AppendPriorityMarketAuctionIds(std::vector<uint32>& auctionIds, uint32 ownerToSkip, uint32 limit) const
{
    if (!config || limit == 0)
        return;

    std::string const worldDbName = WorldDatabase.GetConnectionInfo()->database;
    bool const applyExpansionFilters = config->itemOriginConfig.bidderRespectExpansionExclusions != 0;
    std::string const originJoin = gAuctionator->IsItemOriginManifestAvailable()
        ? " LEFT JOIN " + worldDbName + ".item_origin_manifest iom ON iom.entry = it.entry "
        : std::string();
    std::string const eligibilityConditions = gAuctionator->BuildItemTemplateEligibilityConditions(
        "it", "iom", applyExpansionFilters);

    float const houseMultiplier = std::max<float>(GetHousePriceMultiplier(config, auctionHouseId), 0.01f);
    float const marketPadding = std::max<float>(config->sellerConfig.bidderMarketPricePadding, 0.01f);

    std::string query = R"(
        SELECT
            ah.id
        FROM auctionhouse ah
            INNER JOIN item_instance ii ON ii.guid = ah.itemguid
            INNER JOIN )" + worldDbName + R"(.item_template it ON it.entry = ii.itemEntry
            )" + originJoin + R"(
            INNER JOIN )" + worldDbName + R"(.mod_auctionator_itemclass_config aicconf ON
                aicconf.class = it.class AND
                aicconf.subclass = it.subclass AND
                it.bonding != 1 AND
                it.bonding != 4 AND
                (it.bonding >= aicconf.bonding OR it.bonding = 0)
            LEFT JOIN )" + worldDbName + R"(.mod_auctionator_disabled_items dis ON it.entry = dis.item
            LEFT JOIN (
                SELECT
                    mpa.entry,
                    mpa.average_price
                FROM mod_auctionator_market_price mpa
                    INNER JOIN (
                        SELECT
                            entry,
                            MAX(scan_datetime) AS max_scan
                        FROM mod_auctionator_market_price
                        GROUP BY entry
                    ) mps ON mpa.entry = mps.entry AND mpa.scan_datetime = mps.max_scan
            ) mp ON mp.entry = ii.itemEntry
        WHERE
            ah.itemowner <> {}
            AND ah.houseid = {}
            AND dis.item IS NULL
            AND ah.buyoutprice > 0
            AND ah.buyoutprice <= (
                CASE
                    WHEN mp.average_price > 0 THEN
                        mp.average_price
                        * (CASE WHEN it.stackable > 1 AND ii.count > 1 THEN ii.count ELSE 1 END)
                        * {}
                        * {}
                    ELSE
                        (
                            CASE
                                WHEN it.BuyPrice > 0 THEN it.BuyPrice
                                WHEN it.SellPrice > 0 THEN CAST(it.SellPrice AS UNSIGNED) * 4
                                ELSE CAST(it.entry AS UNSIGNED) * 3
                            END
                        )
                        * (CASE WHEN it.stackable > 1 AND ii.count > 1 THEN ii.count ELSE 1 END)
                        * (
                            CASE it.quality
                                WHEN 0 THEN {}
                                WHEN 1 THEN {}
                                WHEN 2 THEN {}
                                WHEN 3 THEN {}
                                WHEN 4 THEN {}
                                WHEN 5 THEN {}
                                ELSE 1.0
                            END
                        )
                END
            )
    )" + eligibilityConditions + R"(
        ORDER BY
            ah.id DESC
        LIMIT {}
    )";

    QueryResult result = CharacterDatabase.Query(
        query,
        ownerToSkip,
        auctionHouseId,
        houseMultiplier,
        marketPadding,
        config->bidderMultipliers.poor,
        config->bidderMultipliers.normal,
        config->bidderMultipliers.uncommon,
        config->bidderMultipliers.rare,
        config->bidderMultipliers.epic,
        config->bidderMultipliers.legendary,
        limit
    );

    if (!result)
        return;

    do
    {
        auctionIds.push_back(result->Fetch()->Get<uint32>());
    } while (result->NextRow());
}

bool AuctionatorBidder::TrySpendOnAuctionQueue(std::vector<uint32>& auctionIds, uint32& purchasePerCycle, AuctionatorBidderStats& stats)
{
    while (purchasePerCycle > 0 && !auctionIds.empty())
    {
        AuctionEntry* auction = GetAuctionForPurchase(auctionIds);
        ++stats.consideredAuctions;

        if (!auction)
        {
            ++stats.missingAuctions;
            continue;
        }

        ItemTemplate const* itemTemplate = sObjectMgr->GetItemTemplate(auction->item_template);
        if (!itemTemplate)
        {
            ++stats.missingTemplates;
            continue;
        }

        bool const applyExpansionFilters = config->itemOriginConfig.bidderRespectExpansionExclusions != 0;
        if (!gAuctionator->IsItemTemplateEligible(itemTemplate, applyExpansionFilters))
        {
            ++stats.skippedIneligibleItems;
            continue;
        }

        bool const success = auction->buyout > 0
            ? BuyoutAuction(auction, itemTemplate, stats)
            : BidOnAuction(auction, itemTemplate, stats);

        if (success)
            --purchasePerCycle;
    }

    return purchasePerCycle > 0;
}

AuctionatorBidderStats AuctionatorBidder::SpendSomeCash()
{
    AuctionatorBidderStats stats;
    stats.auctionHouseId = auctionHouseId;
    stats.cycleBudget = GetAuctionsPerCycle();

    if (!config || !ahMgr || stats.cycleBudget == 0)
    {
        LogCycleSummary(stats);
        return stats;
    }

    marketPriceCache.clear();

    uint32 const auctionatorPlayerGuid = buyerGuid.GetCounter();
    uint32 const ownerToSkip = bidOnOwn ? 0 : auctionatorPlayerGuid;

    QueryResult rangeResult = CharacterDatabase.Query(R"(
        SELECT
            COALESCE(MAX(ah.id), 0),
            COUNT(*)
        FROM auctionhouse ah
        WHERE ah.itemowner <> {} AND ah.houseid = {}
    )", ownerToSkip, auctionHouseId);

    if (!rangeResult)
    {
        LogCycleSummary(stats);
        return stats;
    }

    Field* rangeFields = rangeResult->Fetch();
    uint32 const maxAuctionId = rangeFields[0].Get<uint32>();
    stats.visibleAuctionIds = rangeFields[1].Get<uint32>();

    if (stats.visibleAuctionIds == 0 || maxAuctionId == 0)
    {
        LogCycleSummary(stats);
        return stats;
    }

    uint32 const candidateMultiplier = std::max<uint32>(config->sellerConfig.bidderCandidateLimitMultiplier, 1u);
    uint32 const minimumLimit = std::max<uint32>(config->sellerConfig.bidderCandidateMinimumLimit, stats.cycleBudget);
    uint32 const multipliedBudget = stats.cycleBudget > (std::numeric_limits<uint32>::max() / candidateMultiplier)
        ? std::numeric_limits<uint32>::max()
        : stats.cycleBudget * candidateMultiplier;
    uint32 const candidateLimit = std::min<uint32>(stats.visibleAuctionIds, std::max<uint32>(minimumLimit, multipliedBudget));

    uint32 purchasePerCycle = stats.cycleBudget;

    // First pass: buy fair market-priced buyouts directly. This fixes the old behavior where
    // player auctions could be priced correctly but never seen because the bidder only browsed
    // a random auction-id slice. Newest eligible auctions are checked first so fresh player
    // listings churn quickly.
    if (config->sellerConfig.bidderPrioritizeMarketPriceAuctions != 0)
    {
        std::vector<uint32> priorityAuctionIds;
        priorityAuctionIds.reserve(candidateLimit);

        AppendPriorityMarketAuctionIds(priorityAuctionIds, ownerToSkip, candidateLimit);

        stats.priorityMarketCandidateAuctionIds = static_cast<uint32>(priorityAuctionIds.size());
        stats.candidateAuctionIds += stats.priorityMarketCandidateAuctionIds;

        if (!priorityAuctionIds.empty())
        {
            TrySpendOnAuctionQueue(priorityAuctionIds, purchasePerCycle, stats);

            if (purchasePerCycle == 0)
            {
                LogCycleSummary(stats);
                return stats;
            }
        }
    }

    std::uniform_int_distribution<uint32> pivotDist(1, maxAuctionId);
    uint32 const pivotAuctionId = pivotDist(GetBidderRng());

    std::vector<uint32> biddableAuctionIds;
    biddableAuctionIds.reserve(candidateLimit);

    AppendCandidateAuctionIds(biddableAuctionIds, ownerToSkip, pivotAuctionId, true, candidateLimit);

    if (biddableAuctionIds.size() < candidateLimit)
    {
        uint32 const remaining = candidateLimit - static_cast<uint32>(biddableAuctionIds.size());
        AppendCandidateAuctionIds(biddableAuctionIds, ownerToSkip, pivotAuctionId, false, remaining);
    }

    stats.candidateAuctionIds += static_cast<uint32>(biddableAuctionIds.size());

    if (biddableAuctionIds.empty())
    {
        LogCycleSummary(stats);
        return stats;
    }

    std::shuffle(biddableAuctionIds.begin(), biddableAuctionIds.end(), GetBidderRng());
    TrySpendOnAuctionQueue(biddableAuctionIds, purchasePerCycle, stats);

    LogCycleSummary(stats);
    return stats;
}

AuctionEntry* AuctionatorBidder::GetAuctionForPurchase(std::vector<uint32>& auctionIds)
{
    if (auctionIds.empty())
        return nullptr;

    uint32 const auctionId = auctionIds.back();
    auctionIds.pop_back();

    return ahMgr->GetAuction(auctionId);
}

bool AuctionatorBidder::BidOnAuction(AuctionEntry* auction, ItemTemplate const* itemTemplate, AuctionatorBidderStats& stats)
{
    if (auction->bid)
    {
        ++stats.skippedAlreadyBid;
        return false;
    }

    uint32 const currentPrice = auction->startbid;
    uint32 const buyPrice = CalculateBuyPrice(auction, itemTemplate, &stats);

    if (currentPrice > buyPrice)
    {
        ++stats.skippedTooExpensive;
        return false;
    }

    uint32 const bidPrice = currentPrice + (buyPrice - currentPrice) / 2;

    auction->bidder = buyerGuid;
    auction->bid = bidPrice;

    CharacterDatabase.Execute(R"(
        UPDATE
            auctionhouse
        SET
            buyguid = {},
            lastbid = {}
        WHERE
            id = {}
    )",
        auction->bidder.GetCounter(),
        auction->bid,
        auction->Id);

    sAuctionMgr->GetAuctionHouseSearcher()->UpdateBid(auction);

    ++stats.bidsPlaced;

    LogItemAction(Acore::StringFormat(
        "Bid placed: house={}, item={} [{}], stack={}, bid={}, max_buy_price={}",
        GetAuctionHouseLabel(auctionHouseId),
        itemTemplate->Name1,
        auction->Id,
        auction->itemCount,
        bidPrice,
        buyPrice
    ));

    return true;
}

bool AuctionatorBidder::BuyoutAuction(AuctionEntry* auction, ItemTemplate const* itemTemplate, AuctionatorBidderStats& stats)
{
    uint32 const buyPrice = CalculateBuyPrice(auction, itemTemplate, &stats);

    if (auction->buyout > buyPrice)
    {
        // Important behavior fix:
        // A buyout listing can still have a perfectly reasonable starting bid.
        // The old bidder logic treated "has buyout" as "must buyout or ignore,"
        // so overpriced buyouts with cheap starting bids never received bids.
        if (!auction->bid && auction->startbid > 0 && auction->startbid <= buyPrice)
            return BidOnAuction(auction, itemTemplate, stats);

        ++stats.skippedTooExpensive;
        return false;
    }

    auto trans = CharacterDatabase.BeginTransaction();

    if (auction->bidder && auction->bidder != buyerGuid)
        sAuctionMgr->SendAuctionOutbiddedMail(auction, auction->buyout, nullptr, trans);

    auction->bidder = buyerGuid;
    auction->bid = auction->buyout;

    sAuctionMgr->SendAuctionSalePendingMail(auction, trans);
    sAuctionMgr->SendAuctionSuccessfulMail(auction, trans);
    sAuctionMgr->SendAuctionWonMail(auction, trans);
    sScriptMgr->OnAuctionSuccessful(ahMgr, auction);

    auction->DeleteFromDB(trans);

    sAuctionMgr->RemoveAItem(auction->item_guid);
    ahMgr->RemoveAuction(auction);

    CharacterDatabase.CommitTransaction(trans);

    ++stats.buyoutsCompleted;

    LogItemAction(Acore::StringFormat(
        "Buyout completed: house={}, item={} [{}], stack={}, buyout={}, max_buy_price={}",
        GetAuctionHouseLabel(auctionHouseId),
        itemTemplate->Name1,
        auction->Id,
        auction->itemCount,
        auction->buyout,
        buyPrice
    ));

    return true;
}

uint32 AuctionatorBidder::GetAuctionsPerCycle()
{
    if (!config)
        return 0;

    switch (auctionHouseId)
    {
        case static_cast<uint32>(AuctionHouseId::Alliance):
            return config->allianceBidder.maxPerCycle;
        case static_cast<uint32>(AuctionHouseId::Horde):
            return config->hordeBidder.maxPerCycle;
        case static_cast<uint32>(AuctionHouseId::Neutral):
            return config->neutralBidder.maxPerCycle;
        default:
            return 0;
    }
}

uint32 AuctionatorBidder::GetCachedMarketPrice(uint32 itemId, AuctionatorBidderStats* stats)
{
    auto const itr = marketPriceCache.find(itemId);
    if (itr != marketPriceCache.end())
        return itr->second;

    uint32 marketPrice = 0;

    std::string query = R"(
        SELECT
            average_price
        FROM mod_auctionator_market_price
        WHERE entry = {}
        ORDER BY scan_datetime DESC
        LIMIT 1
    )";

    QueryResult result = CharacterDatabase.Query(query, itemId);
    if (result && result->GetRowCount() > 0)
        marketPrice = result->Fetch()[0].Get<uint32>();

    marketPriceCache.emplace(itemId, marketPrice);

    if (stats)
    {
        ++stats->marketPriceLookups;
        if (marketPrice > 0)
            ++stats->marketPriceHits;
    }

    return marketPrice;
}

uint32 AuctionatorBidder::CalculateBuyPrice(AuctionEntry* auction, ItemTemplate const* item, AuctionatorBidderStats* stats)
{
    uint32 const marketPrice = GetCachedMarketPrice(item->ItemId, stats);
    uint32 const stackSize = (item->GetMaxStackSize() > 1 && auction->itemCount > 1) ? auction->itemCount : 1;

    if (marketPrice > 0)
    {
        double const total = static_cast<double>(stackSize)
            * static_cast<double>(marketPrice)
            * static_cast<double>(std::max<float>(GetHousePriceMultiplier(config, auctionHouseId), 0.01f))
            * static_cast<double>(std::max<float>(config->sellerConfig.bidderMarketPricePadding, 0.01f));

        return static_cast<uint32>(std::clamp<double>(total, 1.0, static_cast<double>(std::numeric_limits<uint32>::max())));
    }

    float const qualityMultiplier = Auctionator::GetQualityMultiplier(config->bidderMultipliers, item->Quality);

    uint64 const price = item->BuyPrice > 0 ? static_cast<uint64>(item->BuyPrice) :
        item->SellPrice > 0 ? 4u * static_cast<uint64>(item->SellPrice) :
        3u * static_cast<uint64>(item->ItemId);

    double const total = static_cast<double>(stackSize) * static_cast<double>(price) * static_cast<double>(qualityMultiplier);
    return static_cast<uint32>(std::clamp<double>(total, 1.0, static_cast<double>(std::numeric_limits<uint32>::max())));
}
