#ifndef AUCTIONATORSELLER_H
#define AUCTIONATORSELLER_H

#include "Auctionator.h"
#include "AuctionHouseMgr.h"

#include <array>
#include <optional>
#include <string>
#include <unordered_map>
#include <vector>

struct AuctionatorSellerStats
{
    uint32 houseId = 0;
    uint32 requestedAuctions = 0;
    uint32 queryLimit = 0;
    uint32 candidatesFetched = 0;
    uint32 auctionsCreated = 0;
    uint32 marketPricedAuctions = 0;
    uint32 fallbackPricedAuctions = 0;
    uint32 skippedDuplicateCap = 0;
    uint32 skippedCategoryFull = 0;
    uint32 deficitOnly = 0;

    std::array<uint32, AUCTIONATOR_ITEM_ORIGIN_BUCKET_COUNT> candidatesByOrigin{};
    std::array<uint32, AUCTIONATOR_ITEM_ORIGIN_BUCKET_COUNT> createdByOrigin{};
};

class AuctionatorSeller : public AuctionatorBase
{
private:
    struct SellerCandidate
    {
        uint32 itemId = 0;
        std::string itemName;
        uint32 buyPrice = 0;
        uint32 stackable = 0;
        uint32 quality = 0;
        uint32 marketPrice = 0;
        uint32 itemClass = 0;
        uint32 itemSubclass = 0;
        uint32 itemLevel = 0;
        uint32 requiredLevel = 0;
        uint32 sellPrice = 0;
        AuctionatorItemOrigin origin = AuctionatorItemOrigin::Unknown;
    };

    struct AuctionHouseSnapshot
    {
        std::unordered_map<uint64, uint32> categoryCounts;
        std::unordered_map<uint32, uint32> itemCounts;
        std::array<uint32, AUCTIONATOR_ITEM_ORIGIN_BUCKET_COUNT> originCounts{};
    };

    Auctionator* nator = nullptr;
    uint32 auctionHouseId = 0;
    AuctionHouseObject* ahMgr = nullptr;

    float GetQualityMultiplier(uint32 quality);
    std::optional<float> GetClassMultiplier(uint32 itemClass);

    uint32 GetMaxItemEntry() const;
    uint32 GetOriginWeight(AuctionatorItemOrigin origin) const;
    uint64 MakeCategoryKey(uint32 itemClass, uint32 itemSubclass, AuctionatorItemOrigin origin) const;
    bool IsCommodity(SellerCandidate const& candidate) const;
    uint32 GetDuplicateLimit(SellerCandidate const& candidate) const;
    bool HasCategoryDeficit(AuctionHouseSnapshot const& snapshot, SellerCandidate const& candidate) const;
    AuctionHouseSnapshot BuildAuctionHouseSnapshot(uint32 houseId) const;

    std::string BuildAdditionalConditions() const;
    void AppendCandidatesFromRange(std::vector<SellerCandidate>& out, uint32 houseId,
        std::string const& additionalConditions, AuctionatorItemOrigin originFilter,
        uint32 minEntryInclusive, uint32 maxEntryExclusive, uint32 limit) const;
    void AppendCandidatesForOrigin(std::vector<SellerCandidate>& out, uint32 houseId,
        std::string const& additionalConditions, AuctionatorItemOrigin origin,
        uint32 maxItemEntry, uint32 limit) const;
    void ShuffleCandidates(std::vector<SellerCandidate>& candidates, AuctionHouseSnapshot const& snapshot, bool deficitOnly) const;
    void LogCycleSummary(AuctionatorSellerStats const& stats) const;

public:
    AuctionatorSeller(Auctionator* natorParam, uint32 auctionHouseIdParam);
    ~AuctionatorSeller();

    AuctionatorSellerStats LetsGetToIt(uint32 maxCount, uint32 houseId, bool deficitOnly = false);
};

#endif  // AUCTIONATORSELLER_H
