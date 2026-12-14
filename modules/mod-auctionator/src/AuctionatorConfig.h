#ifndef AUCTIONATOR_CONFIG_H
#define AUCTIONATOR_CONFIG_H

#include "Common.h"

struct AuctionatorHouseConfig
{
public:
    uint32 enabled = 0;
    uint32 maxAuctions = 100;

    // Seller house cycle time in minutes. Only used by seller configs.
    uint32 cycleMinutes = 1;

    // Final per-house seller price multiplier. Only used by seller configs.
    // Applied after market/fallback price calculation and normal fluctuation.
    float priceMultiplier = 1.0f;
};

struct AuctionatorBidderConfig
{
public:
    uint32 enabled = 0;
    uint32 cycleMinutes = 30;
    uint32 maxPerCycle = 1;
};

struct AuctionatorPriceMultiplierConfig
{
public:
    // Quality multipliers
    float poor = 1.0f;
    float normal = 1.0f;
    float uncommon = 1.0f;
    float rare = 1.0f;
    float epic = 1.0f;
    float legendary = 1.0f;

    // Class multipliers
    float container = 1.0f;
    float weapon = 1.0f;
    float gem = 1.0f;
    float armor = 1.0f;
    float reagent = 1.0f;
    float projectile = 1.0f;
    float tradeGoods = 1.0f;
    float consumables = 1.0f;
    float recipe = 1.0f;
    float quiver = 1.0f;
    float key = 1.0f;
    float miscellaneous = 1.0f;
    float glyph = 1.0f;
};

struct AuctionatorSellerConfig
{
public:
    uint32 queryLimit = 1000;
    uint32 defaultPrice = 10000;
    uint32 auctionsPerRun = 100;
    float fluctuationMin = 0.94f;
    float fluctuationMax = 1.06f;

    // Generated auctions now start with a real start bid and no fake current bidder.
    // If AuctionatorItem.bid is 0, start bid becomes buyout * auctionStartBidPct.
    float auctionStartBidPct = 0.80f;

    // 0 means auto-detect from item_template. Useful for custom item ranges.
    uint32 maxItemEntry = 0;

    // Category-aware refill lets near-full auction houses still refill empty buckets.
    uint32 categoryAwareFill = 1;
    uint32 categoryRefillThreshold = 5;

    // Duplicate guards prevent a full house of the same sword while still allowing
    // larger commodity depth for stackable materials and consumables.
    uint32 maxDuplicateAuctionsPerItem = 4;
    uint32 maxDuplicateAuctionsPerCommodity = 12;

    // Bidder candidate query is bounded so a large AH does not shuffle every auction ID.
    uint32 bidderCandidateLimitMultiplier = 20;
    uint32 bidderCandidateMinimumLimit = 50;

    // When enabled, bidder first scans for market-priced buyouts before falling back to
    // random browsing.
    uint32 bidderPrioritizeMarketPriceAuctions = 1;

    // Extra willingness above the imported market-table value.
    float bidderMarketPricePadding = 1.15f;

    // Near-full threshold. 0 disables it.
    uint32 skipIfHouseAtOrAbovePct = 95;

    uint32 excludePoorQualityItems = 0;
    uint32 prioritizeTradeGoods = 0;
    uint32 excludeVanillaItems = 0;
    uint32 excludeTBCItems = 0;
    uint32 excludeWotLKItems = 0;
    uint32 excludeCustomItems = 1;
    uint32 includeGlyphsWithExpansionFilters = 1;
};

struct AuctionatorItemOriginConfig
{
    // Use world.item_origin_manifest as the authoritative expansion source.
    uint32 useManifest = 1;

    // Fail closed for expansion-filtered seller/bidder queries if the table is unavailable.
    uint32 requireManifest = 1;

    // Refuse obviously partial imports. The supplied manifest contains 36,737 rows.
    uint32 minimumRows = 30000;

    // Entries absent from the manifest are treated as the Custom bucket when enabled.
    // When disabled, absent entries are Unknown and fail expansion eligibility checks.
    uint32 missingItemsAreCustom = 1;

    // Apply Auctionator.Exclude.*Items to bidder candidates as well as seller candidates.
    uint32 bidderRespectExpansionExclusions = 1;

    // Count class/subclass refill buckets separately by item origin.
    uint32 expansionAwareCategoryFill = 1;

    // Relative seller candidate shares. A weight of 0 produces no seller-generated
    // auctions from that origin. Exclusion switches still take precedence.
    uint32 vanillaSellerWeight = 55;
    uint32 tbcSellerWeight = 40;
    uint32 wotlkSellerWeight = 5;
    uint32 customSellerWeight = 0;
};

struct AuctionatorExpansionQualityMultiplierConfig
{
    float vanillaPoor = 1.0f;
    float vanillaNormal = 1.0f;
    float vanillaUncommon = 1.0f;
    float vanillaRare = 1.0f;
    float vanillaEpic = 1.0f;
    float vanillaLegendary = 1.0f;

    float tbcPoor = 1.0f;
    float tbcNormal = 1.0f;
    float tbcUncommon = 1.0f;
    float tbcRare = 1.0f;
    float tbcEpic = 1.0f;
    float tbcLegendary = 1.0f;

    float wotlkPoor = 1.0f;
    float wotlkNormal = 1.0f;
    float wotlkUncommon = 1.0f;
    float wotlkRare = 1.0f;
    float wotlkEpic = 1.0f;
    float wotlkLegendary = 1.0f;

    float customPoor = 1.0f;
    float customNormal = 1.0f;
    float customUncommon = 1.0f;
    float customRare = 1.0f;
    float customEpic = 1.0f;
    float customLegendary = 1.0f;
};

struct AuctionatorLoggingConfig
{
public:
    bool cycleSummaryInfo = true;
    bool itemActionInfo = false;
};

class AuctionatorConfig
{
public:
    AuctionatorConfig()
        : isEnabled(false),
          characterId(0),
          characterGuid(0),
          auctionHouseId(7),
          hordeSeller(),
          allianceSeller(),
          neutralSeller(),
          allianceBidder(),
          hordeBidder(),
          neutralBidder(),
          sellerMultipliers(),
          bidderMultipliers(),
          sellerConfig(),
          itemOriginConfig(),
          expansionQualityMultipliers(),
          loggingConfig(),
          bidOnOwn(0),
          excludeGems(false),
          excludeEpicGems(false),
          excludeArmorAndWeapons(false),
          excludeEnchants(false),
          excludeTradeGoods(false),
          excludeGlyphs(false)
    {
    }

    bool isEnabled;
    uint32 characterId;
    uint32 characterGuid;
    uint32 auctionHouseId;

    AuctionatorHouseConfig hordeSeller;
    AuctionatorHouseConfig allianceSeller;
    AuctionatorHouseConfig neutralSeller;

    AuctionatorBidderConfig allianceBidder;
    AuctionatorBidderConfig hordeBidder;
    AuctionatorBidderConfig neutralBidder;

    AuctionatorPriceMultiplierConfig sellerMultipliers;
    AuctionatorPriceMultiplierConfig bidderMultipliers;

    AuctionatorSellerConfig sellerConfig;
    AuctionatorItemOriginConfig itemOriginConfig;

    AuctionatorExpansionQualityMultiplierConfig expansionQualityMultipliers;
    AuctionatorLoggingConfig loggingConfig;

    uint32 bidOnOwn;

    bool excludeGems;
    bool excludeEpicGems;
    bool excludeArmorAndWeapons;
    bool excludeEnchants;
    bool excludeTradeGoods;
    bool excludeGlyphs;
};

#endif // AUCTIONATOR_CONFIG_H
