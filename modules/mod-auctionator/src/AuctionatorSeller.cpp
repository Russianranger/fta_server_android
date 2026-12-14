#include "Auctionator.h"
#include "AuctionHouseMgr.h"
#include "AuctionatorSeller.h"
#include "Item.h"
#include "DatabaseEnv.h"
#include "QueryResult.h"
#include "StringFormat.h"

#include <algorithm>
#include <cmath>
#include <limits>
#include <optional>
#include <random>
#include <string>
#include <utility>
#include <vector>

namespace
{
    constexpr uint32 AUCTIONATOR_FALLBACK_MAX_ITEM_ENTRY = 56000;

    std::mt19937& GetSellerRng()
    {
        static thread_local std::mt19937 rng(std::random_device{}());
        return rng;
    }

    uint32 DetermineStackSize(uint32 itemClass, uint32 stackable)
    {
        if (itemClass == 6) // projectiles
            return 1000;

        if (stackable >= 20)
        {
            std::uniform_int_distribution<uint32> stackDist(1, 20);
            return stackDist(GetSellerRng());
        }

        return std::max<uint32>(stackable, 1u);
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

    uint32 GetOriginIndex(AuctionatorItemOrigin origin)
    {
        uint32 const raw = static_cast<uint32>(origin);
        return raw < AUCTIONATOR_ITEM_ORIGIN_BUCKET_COUNT ? raw : AUCTIONATOR_ITEM_ORIGIN_BUCKET_COUNT;
    }
}

AuctionatorSeller::AuctionatorSeller(Auctionator* natorParam, uint32 auctionHouseIdParam)
{
    SetLogPrefix("[AuctionatorSeller] ");
    nator = natorParam;
    auctionHouseId = auctionHouseIdParam;
    ahMgr = nator ? nator->GetAuctionMgr(auctionHouseId) : nullptr;
}

AuctionatorSeller::~AuctionatorSeller() = default;

void AuctionatorSeller::LogCycleSummary(AuctionatorSellerStats const& stats) const
{
    if (!nator || !nator->config || !nator->config->loggingConfig.cycleSummaryInfo)
        return;

    logInfo(Acore::StringFormat(
        "{} seller cycle summary: requested={}, query_limit={}, candidates={}, created={}, "
        "candidate_origins=[vanilla:{},tbc:{},wotlk:{},custom:{}], "
        "created_origins=[vanilla:{},tbc:{},wotlk:{},custom:{}], "
        "market_priced={}, fallback_priced={}, skipped_duplicate={}, skipped_category_full={}, deficit_only={}",
        GetAuctionHouseLabel(stats.houseId),
        stats.requestedAuctions,
        stats.queryLimit,
        stats.candidatesFetched,
        stats.auctionsCreated,
        stats.candidatesByOrigin[0],
        stats.candidatesByOrigin[1],
        stats.candidatesByOrigin[2],
        stats.candidatesByOrigin[3],
        stats.createdByOrigin[0],
        stats.createdByOrigin[1],
        stats.createdByOrigin[2],
        stats.createdByOrigin[3],
        stats.marketPricedAuctions,
        stats.fallbackPricedAuctions,
        stats.skippedDuplicateCap,
        stats.skippedCategoryFull,
        stats.deficitOnly
    ));
}

float AuctionatorSeller::GetQualityMultiplier(uint32 quality)
{
    AuctionatorPriceMultiplierConfig const& multiplierConfig = nator->config->sellerMultipliers;
    switch (quality)
    {
    case 0: return multiplierConfig.poor;
    case 1: return multiplierConfig.normal;
    case 2: return multiplierConfig.uncommon;
    case 3: return multiplierConfig.rare;
    case 4: return multiplierConfig.epic;
    case 5: return multiplierConfig.legendary;
    default: return 1.0f;
    }
}

std::optional<float> AuctionatorSeller::GetClassMultiplier(uint32 itemClass)
{
    AuctionatorPriceMultiplierConfig const& multiplierConfig = nator->config->sellerMultipliers;
    switch (itemClass)
    {
    case 0: return multiplierConfig.consumables;
    case 1: return multiplierConfig.container;
    case 2: return multiplierConfig.weapon;
    case 3: return multiplierConfig.gem;
    case 4: return multiplierConfig.armor;
    case 5: return multiplierConfig.reagent;
    case 6: return multiplierConfig.projectile;
    case 7: return multiplierConfig.tradeGoods;
    case 9: return multiplierConfig.recipe;
    case 11: return multiplierConfig.quiver;
    case 13: return multiplierConfig.key;
    case 15: return multiplierConfig.miscellaneous;
    case 16: return multiplierConfig.glyph;
    default: return std::nullopt;
    }
}

uint32 AuctionatorSeller::GetMaxItemEntry() const
{
    if (nator && nator->config && nator->config->sellerConfig.maxItemEntry > 0)
        return nator->config->sellerConfig.maxItemEntry;

    QueryResult result = WorldDatabase.Query("SELECT MAX(entry) FROM item_template");
    if (result)
    {
        uint32 const maxEntry = result->Fetch()[0].Get<uint32>();
        if (maxEntry > 0)
            return maxEntry;
    }

    return AUCTIONATOR_FALLBACK_MAX_ITEM_ENTRY;
}

uint32 AuctionatorSeller::GetOriginWeight(AuctionatorItemOrigin origin) const
{
    if (!nator || !nator->config)
        return 0;

    AuctionatorItemOriginConfig const& values = nator->config->itemOriginConfig;
    switch (origin)
    {
        case AuctionatorItemOrigin::Vanilla: return values.vanillaSellerWeight;
        case AuctionatorItemOrigin::TBC: return values.tbcSellerWeight;
        case AuctionatorItemOrigin::WotLK: return values.wotlkSellerWeight;
        case AuctionatorItemOrigin::Custom: return values.customSellerWeight;
        default: return 0;
    }
}

uint64 AuctionatorSeller::MakeCategoryKey(uint32 itemClass, uint32 itemSubclass, AuctionatorItemOrigin origin) const
{
    uint64 key = (static_cast<uint64>(itemClass) << 32) | static_cast<uint64>(itemSubclass);

    if (nator && nator->config && nator->config->itemOriginConfig.expansionAwareCategoryFill != 0)
    {
        uint32 const rawOrigin = static_cast<uint32>(origin);
        uint32 const safeOrigin = rawOrigin <= static_cast<uint32>(AuctionatorItemOrigin::Custom)
            ? rawOrigin
            : static_cast<uint32>(AuctionatorItemOrigin::Custom);
        key |= static_cast<uint64>(safeOrigin + 1u) << 56;
    }

    return key;
}

bool AuctionatorSeller::IsCommodity(SellerCandidate const& candidate) const
{
    switch (candidate.itemClass)
    {
    case 0:  // consumables
    case 3:  // gems
    case 5:  // reagents
    case 6:  // projectiles
    case 7:  // trade goods
        return true;
    default:
        return false;
    }
}

uint32 AuctionatorSeller::GetDuplicateLimit(SellerCandidate const& candidate) const
{
    if (!nator || !nator->config)
        return 0;

    return IsCommodity(candidate)
        ? nator->config->sellerConfig.maxDuplicateAuctionsPerCommodity
        : nator->config->sellerConfig.maxDuplicateAuctionsPerItem;
}

bool AuctionatorSeller::HasCategoryDeficit(AuctionHouseSnapshot const& snapshot, SellerCandidate const& candidate) const
{
    if (!nator || !nator->config || nator->config->sellerConfig.categoryRefillThreshold == 0)
        return true;

    uint64 const categoryKey = MakeCategoryKey(candidate.itemClass, candidate.itemSubclass, candidate.origin);
    auto const itr = snapshot.categoryCounts.find(categoryKey);
    uint32 const current = itr != snapshot.categoryCounts.end() ? itr->second : 0u;

    return current < nator->config->sellerConfig.categoryRefillThreshold;
}

AuctionatorSeller::AuctionHouseSnapshot AuctionatorSeller::BuildAuctionHouseSnapshot(uint32 houseId) const
{
    AuctionHouseSnapshot snapshot;

    std::string const characterDbName = CharacterDatabase.GetConnectionInfo()->database;

    std::string query = R"(
SELECT
    it.class,
    it.subclass,
    ii.itemEntry,
    it.RequiredLevel,
    COUNT(*)
FROM
    )" + characterDbName + R"(.auctionhouse ah
    INNER JOIN )" + characterDbName + R"(.item_instance ii ON ii.guid = ah.itemguid
    INNER JOIN item_template it ON it.entry = ii.itemEntry
WHERE
    ah.houseid = )" + std::to_string(houseId) + R"(
GROUP BY
    it.class,
    it.subclass,
    ii.itemEntry,
    it.RequiredLevel;
)";

    QueryResult result = WorldDatabase.Query(query);
    if (!result)
        return snapshot;

    do
    {
        Field* fields = result->Fetch();
        uint32 const itemClass = fields[0].Get<uint32>();
        uint32 const itemSubclass = fields[1].Get<uint32>();
        uint32 const itemId = fields[2].Get<uint32>();
        uint32 const requiredLevel = fields[3].Get<uint32>();
        uint32 const count = fields[4].Get<uint32>();
        AuctionatorItemOrigin const origin = nator
            ? nator->ResolveItemOrigin(itemId, requiredLevel)
            : AuctionatorItemOrigin::Unknown;

        snapshot.categoryCounts[MakeCategoryKey(itemClass, itemSubclass, origin)] += count;
        snapshot.itemCounts[itemId] += count;

        uint32 const originIndex = GetOriginIndex(origin);
        if (originIndex < snapshot.originCounts.size())
            snapshot.originCounts[originIndex] += count;
    } while (result->NextRow());

    return snapshot;
}

std::string AuctionatorSeller::BuildAdditionalConditions() const
{
    return nator ? nator->BuildItemTemplateEligibilityConditions("it", "iom", true) : std::string();
}

void AuctionatorSeller::AppendCandidatesFromRange(std::vector<SellerCandidate>& out, uint32 /*houseId*/,
    std::string const& additionalConditions, AuctionatorItemOrigin originFilter,
    uint32 minEntryInclusive, uint32 maxEntryExclusive, uint32 limit) const
{
    if (!nator || limit == 0 || minEntryInclusive >= maxEntryExclusive)
        return;

    std::string const characterDbName = CharacterDatabase.GetConnectionInfo()->database;
    bool const useManifest = nator->IsItemOriginManifestAvailable();
    std::string const manifestJoin = useManifest
        ? " LEFT JOIN item_origin_manifest iom ON iom.entry = it.entry "
        : std::string();
    std::string const originSelect = useManifest
        ? "COALESCE(iom.origin_expansion, 3)"
        : "255";
    std::string const originCondition = useManifest
        ? " AND COALESCE(iom.origin_expansion, 3) = " + std::to_string(static_cast<uint32>(originFilter))
        : std::string();

    std::string itemQuery = R"(
SELECT
    it.entry,
    it.name,
    it.BuyPrice,
    it.stackable,
    it.quality,
    mp.average_price,
    it.class,
    it.subclass,
    it.ItemLevel,
    it.RequiredLevel,
    it.SellPrice,
    )" + originSelect + R"( AS origin_expansion
FROM
    mod_auctionator_itemclass_config aicconf
    INNER JOIN item_template it ON
        aicconf.class = it.class AND
        aicconf.subclass = it.subclass AND
        it.bonding != 1 AND
        it.bonding != 4 AND
        (it.bonding >= aicconf.bonding OR it.bonding = 0)
    )" + manifestJoin + R"(
    LEFT JOIN mod_auctionator_disabled_items dis ON it.entry = dis.item
    LEFT JOIN (
        SELECT
            mpa.entry,
            mpa.average_price
        FROM
            )" + characterDbName + R"(.mod_auctionator_market_price mpa
        INNER JOIN (
            SELECT
                entry,
                MAX(scan_datetime) AS max_scan
            FROM
                )" + characterDbName + R"(.mod_auctionator_market_price
            GROUP BY
                entry
        ) mps ON mpa.entry = mps.entry AND mpa.scan_datetime = mps.max_scan
    ) mp ON it.entry = mp.entry
WHERE
    dis.item IS NULL
    AND it.entry >= )" + std::to_string(minEntryInclusive) + R"(
    AND it.entry < )" + std::to_string(maxEntryExclusive) + R"(
)" + originCondition + additionalConditions + R"(
ORDER BY
    it.entry
LIMIT )" + std::to_string(limit) + R"(;
)";

    QueryResult result = WorldDatabase.Query(itemQuery);
    if (!result)
        return;

    do
    {
        Field* fields = result->Fetch();

        SellerCandidate candidate;
        candidate.itemId = fields[0].Get<uint32>();
        candidate.itemName = fields[1].Get<std::string>();
        candidate.buyPrice = fields[2].Get<uint32>();
        candidate.stackable = fields[3].Get<uint32>();
        candidate.quality = fields[4].Get<uint32>();
        candidate.marketPrice = fields[5].Get<uint32>();
        candidate.itemClass = fields[6].Get<uint32>();
        candidate.itemSubclass = fields[7].Get<uint32>();
        candidate.itemLevel = fields[8].Get<uint32>();
        candidate.requiredLevel = fields[9].Get<uint32>();
        candidate.sellPrice = fields[10].Get<uint32>();

        uint32 const rawOrigin = fields[11].Get<uint32>();
        candidate.origin = rawOrigin <= static_cast<uint32>(AuctionatorItemOrigin::Custom)
            ? static_cast<AuctionatorItemOrigin>(rawOrigin)
            : nator->ResolveItemOrigin(candidate.itemId, candidate.requiredLevel);

        if (candidate.origin != originFilter)
            continue;

        out.push_back(std::move(candidate));
    } while (result->NextRow());
}

void AuctionatorSeller::AppendCandidatesForOrigin(std::vector<SellerCandidate>& out, uint32 houseId,
    std::string const& additionalConditions, AuctionatorItemOrigin origin,
    uint32 maxItemEntry, uint32 limit) const
{
    if (limit == 0 || maxItemEntry == 0)
        return;

    std::uniform_int_distribution<uint32> pivotDist(1, maxItemEntry);
    uint32 const pivot = pivotDist(GetSellerRng());
    uint32 const maxEntryExclusive = maxItemEntry == std::numeric_limits<uint32>::max()
        ? maxItemEntry
        : maxItemEntry + 1u;

    size_t const startingSize = out.size();
    AppendCandidatesFromRange(out, houseId, additionalConditions, origin, pivot, maxEntryExclusive, limit);

    uint32 const fetched = static_cast<uint32>(out.size() - startingSize);
    if (fetched < limit && pivot > 1)
        AppendCandidatesFromRange(out, houseId, additionalConditions, origin, 1, pivot, limit - fetched);
}

void AuctionatorSeller::ShuffleCandidates(std::vector<SellerCandidate>& candidates, AuctionHouseSnapshot const& snapshot, bool deficitOnly) const
{
    if (candidates.empty())
        return;

    std::shuffle(candidates.begin(), candidates.end(), GetSellerRng());

    if (!nator || !nator->config || nator->config->sellerConfig.categoryAwareFill == 0)
        return;

    std::vector<SellerCandidate> deficitCandidates;
    std::vector<SellerCandidate> normalCandidates;
    deficitCandidates.reserve(candidates.size());
    normalCandidates.reserve(candidates.size());

    for (SellerCandidate& candidate : candidates)
    {
        if (HasCategoryDeficit(snapshot, candidate))
            deficitCandidates.push_back(std::move(candidate));
        else if (!deficitOnly)
            normalCandidates.push_back(std::move(candidate));
    }

    if (nator->config->sellerConfig.prioritizeTradeGoods == 1)
    {
        auto const tradeGoodsFirst = [](SellerCandidate const& left, SellerCandidate const& right)
        {
            return left.itemClass == 7 && right.itemClass != 7;
        };

        std::stable_sort(deficitCandidates.begin(), deficitCandidates.end(), tradeGoodsFirst);
        std::stable_sort(normalCandidates.begin(), normalCandidates.end(), tradeGoodsFirst);
    }

    candidates.clear();
    candidates.reserve(deficitCandidates.size() + normalCandidates.size());

    for (SellerCandidate& candidate : deficitCandidates)
        candidates.push_back(std::move(candidate));
    for (SellerCandidate& candidate : normalCandidates)
        candidates.push_back(std::move(candidate));
}

AuctionatorSellerStats AuctionatorSeller::LetsGetToIt(uint32 maxCount, uint32 houseId, bool deficitOnly)
{
    AuctionatorSellerStats stats;
    stats.houseId = houseId;
    stats.requestedAuctions = maxCount;
    stats.deficitOnly = deficitOnly ? 1u : 0u;

    if (!nator || !nator->config || !nator->config->isEnabled || !ahMgr || maxCount == 0)
        return stats;

    uint32 const maxItemEntry = GetMaxItemEntry();
    if (maxItemEntry == 0)
        return stats;

    AuctionHouseSnapshot snapshot = BuildAuctionHouseSnapshot(houseId);

    std::string const additionalConditions = BuildAdditionalConditions();
    uint32 const queryLimit = std::max<uint32>(nator->config->sellerConfig.queryLimit, maxCount);
    stats.queryLimit = queryLimit;

    std::array<AuctionatorItemOrigin, AUCTIONATOR_ITEM_ORIGIN_BUCKET_COUNT> const origins = {
        AuctionatorItemOrigin::Vanilla,
        AuctionatorItemOrigin::TBC,
        AuctionatorItemOrigin::WotLK,
        AuctionatorItemOrigin::Custom
    };
    std::array<uint32, AUCTIONATOR_ITEM_ORIGIN_BUCKET_COUNT> weights{};
    std::array<uint32, AUCTIONATOR_ITEM_ORIGIN_BUCKET_COUNT> quotas{};
    std::array<uint64, AUCTIONATOR_ITEM_ORIGIN_BUCKET_COUNT> remainders{};

    uint64 totalWeight = 0;
    for (uint32 i = 0; i < origins.size(); ++i)
    {
        weights[i] = GetOriginWeight(origins[i]);
        totalWeight += weights[i];
    }

    if (totalWeight == 0)
    {
        logError("Seller cycle skipped: all expansion seller weights are zero or excluded.");
        LogCycleSummary(stats);
        return stats;
    }

    uint32 assigned = 0;
    for (uint32 i = 0; i < origins.size(); ++i)
    {
        uint64 const product = static_cast<uint64>(queryLimit) * static_cast<uint64>(weights[i]);
        quotas[i] = static_cast<uint32>(product / totalWeight);
        remainders[i] = product % totalWeight;
        assigned += quotas[i];
    }

    while (assigned < queryLimit)
    {
        uint32 bestIndex = AUCTIONATOR_ITEM_ORIGIN_BUCKET_COUNT;
        uint64 bestRemainder = 0;
        for (uint32 i = 0; i < origins.size(); ++i)
        {
            if (weights[i] > 0 && remainders[i] >= bestRemainder)
            {
                bestIndex = i;
                bestRemainder = remainders[i];
            }
        }

        if (bestIndex >= origins.size())
            break;

        ++quotas[bestIndex];
        remainders[bestIndex] = 0;
        ++assigned;
    }

    std::vector<SellerCandidate> candidates;
    candidates.reserve(queryLimit);

    for (uint32 i = 0; i < origins.size(); ++i)
    {
        if (quotas[i] == 0)
            continue;

        AppendCandidatesForOrigin(candidates, houseId, additionalConditions, origins[i], maxItemEntry, quotas[i]);
    }

    stats.candidatesFetched = static_cast<uint32>(candidates.size());
    for (SellerCandidate const& candidate : candidates)
    {
        uint32 const originIndex = GetOriginIndex(candidate.origin);
        if (originIndex < stats.candidatesByOrigin.size())
            ++stats.candidatesByOrigin[originIndex];
    }

    if (candidates.empty())
    {
        LogCycleSummary(stats);
        return stats;
    }

    ShuffleCandidates(candidates, snapshot, deficitOnly);

    std::uniform_real_distribution<float> fluctuationDist(
        nator->config->sellerConfig.fluctuationMin,
        nator->config->sellerConfig.fluctuationMax
    );

    for (SellerCandidate const& candidate : candidates)
    {
        uint32 const duplicateLimit = GetDuplicateLimit(candidate);
        if (duplicateLimit > 0)
        {
            auto const itemCountItr = snapshot.itemCounts.find(candidate.itemId);
            uint32 const currentItemAuctions = itemCountItr != snapshot.itemCounts.end() ? itemCountItr->second : 0u;
            if (currentItemAuctions >= duplicateLimit)
            {
                ++stats.skippedDuplicateCap;
                continue;
            }
        }

        if (nator->config->sellerConfig.categoryAwareFill != 0 && deficitOnly && !HasCategoryDeficit(snapshot, candidate))
        {
            ++stats.skippedCategoryFull;
            continue;
        }

        uint32 const stackSize = DetermineStackSize(candidate.itemClass, candidate.stackable);
        uint32 const quality = candidate.quality;

        float const qualityMultiplier = GetQualityMultiplier(quality);
        std::optional<float> const classMultiplierOpt = GetClassMultiplier(candidate.itemClass);
        float const expansionQualityMultiplier = nator->GetExpansionQualityMultiplier(candidate.origin, quality);

        uint64 const basePrice = candidate.buyPrice > 0 ? static_cast<uint64>(candidate.buyPrice) :
            candidate.sellPrice > 0 ? 4u * static_cast<uint64>(candidate.sellPrice) :
            3u * static_cast<uint64>(candidate.itemId);

        float const fluctuationFactor = fluctuationDist(GetSellerRng());

        float finalPricePerItem = 0.0f;
        if (candidate.marketPrice > 0)
        {
            ++stats.marketPricedAuctions;
            finalPricePerItem = static_cast<float>(candidate.marketPrice) * fluctuationFactor;
        }
        else
        {
            ++stats.fallbackPricedAuctions;
            finalPricePerItem = static_cast<float>(std::min<uint64>(basePrice, std::numeric_limits<uint32>::max())) *
                qualityMultiplier *
                (classMultiplierOpt ? *classMultiplierOpt : 1.0f) *
                expansionQualityMultiplier *
                fluctuationFactor;
        }

        float const housePriceMultiplier = GetHousePriceMultiplier(nator->config, houseId);
        finalPricePerItem *= housePriceMultiplier;

        uint32 const totalPriceForStack = std::max<uint32>(
            1u,
            static_cast<uint32>(std::min<double>(
                static_cast<double>(std::numeric_limits<uint32>::max()),
                std::lround(static_cast<double>(finalPricePerItem) * static_cast<double>(stackSize))
            ))
        );

        AuctionatorItem newItem;
        newItem.itemId = candidate.itemId;
        newItem.quantity = 1;
        newItem.buyout = totalPriceForStack;
        newItem.time = 60 * 60 * 12;
        newItem.stackSize = stackSize;

        if (!nator->CreateAuction(newItem, houseId))
            continue;

        ++stats.auctionsCreated;
        ++snapshot.itemCounts[candidate.itemId];
        ++snapshot.categoryCounts[MakeCategoryKey(candidate.itemClass, candidate.itemSubclass, candidate.origin)];

        uint32 const originIndex = GetOriginIndex(candidate.origin);
        if (originIndex < stats.createdByOrigin.size())
        {
            ++stats.createdByOrigin[originIndex];
            ++snapshot.originCounts[originIndex];
        }

        if (stats.auctionsCreated >= maxCount)
            break;
    }

    LogCycleSummary(stats);
    return stats;
}
