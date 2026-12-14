#ifndef AUCTIONATORBIDDER_H
#define AUCTIONATORBIDDER_H

#include "Auctionator.h"
#include "AuctionatorBase.h"
#include "ObjectMgr.h"

#include <unordered_map>
#include <vector>

struct AuctionatorBidderStats
{
    uint32 auctionHouseId = 0;
    uint32 visibleAuctionIds = 0;
    uint32 cycleBudget = 0;
    uint32 consideredAuctions = 0;
    uint32 missingAuctions = 0;
    uint32 missingTemplates = 0;
    uint32 skippedAlreadyBid = 0;
    uint32 skippedTooExpensive = 0;
    uint32 bidsPlaced = 0;
    uint32 buyoutsCompleted = 0;
    uint32 marketPriceLookups = 0;
    uint32 marketPriceHits = 0;
    uint32 candidateAuctionIds = 0;
    uint32 priorityMarketCandidateAuctionIds = 0;
    uint32 skippedIneligibleItems = 0;
};

class AuctionatorBidder : public AuctionatorBase
{
private:
    uint32 auctionHouseId = 0;
    AuctionHouseObject* ahMgr = nullptr;
    ObjectGuid buyerGuid;
    AuctionatorConfig* config = nullptr;
    uint32 bidOnOwn = 0;

    std::unordered_map<uint32, uint32> marketPriceCache;

    uint32 GetAuctionsPerCycle();
    uint32 GetCachedMarketPrice(uint32 itemId, AuctionatorBidderStats* stats = nullptr);
    void AppendCandidateAuctionIds(std::vector<uint32>& auctionIds, uint32 ownerToSkip, uint32 startAuctionId,
        bool greaterOrEqual, uint32 limit) const;
    void AppendPriorityMarketAuctionIds(std::vector<uint32>& auctionIds, uint32 ownerToSkip, uint32 limit) const;
    bool TrySpendOnAuctionQueue(std::vector<uint32>& auctionIds, uint32& purchasePerCycle, AuctionatorBidderStats& stats);
    void LogCycleSummary(AuctionatorBidderStats const& stats) const;
    void LogItemAction(std::string const& message) const;

public:
    AuctionatorBidder(uint32 auctionHouseIdParam, ObjectGuid buyer, AuctionatorConfig* auctionatorConfig);
    ~AuctionatorBidder();

    AuctionatorBidderStats SpendSomeCash();
    AuctionEntry* GetAuctionForPurchase(std::vector<uint32>& biddableAuctionIds);

    bool BidOnAuction(AuctionEntry* auction, ItemTemplate const* itemTemplate, AuctionatorBidderStats& stats);
    bool BuyoutAuction(AuctionEntry* auction, ItemTemplate const* itemTemplate, AuctionatorBidderStats& stats);
    uint32 CalculateBuyPrice(AuctionEntry* auction, ItemTemplate const* item, AuctionatorBidderStats* stats = nullptr);
};

#endif  // AUCTIONATORBIDDER_H
