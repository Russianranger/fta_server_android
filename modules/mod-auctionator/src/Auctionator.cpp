#include "Log.h"
#include "Auctionator.h"
#include "Config.h"
#include "WorldSession.h"
#include "AuctionHouseMgr.h"
#include "GameTime.h"
#include "ObjectMgr.h"
#include "DatabaseEnv.h"
#include "Player.h"
#include "AuctionatorConfig.h"
#include "AuctionatorSeller.h"
#include "AuctionatorBidder.h"
#include "AuctionatorEvents.h"
#include "AuctionatorStructs.h"
#include "EventMap.h"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <ctime>
#include <memory>
#include <limits>
#include <random>
#include <utility>
#include <vector>

namespace
{
    class PlayerObjectAccessorGuard
    {
    public:
        explicit PlayerObjectAccessorGuard(Player& player) : _player(&player)
        {
            ObjectAccessor::AddObject(_player);
        }

        ~PlayerObjectAccessorGuard()
        {
            if (_player)
                ObjectAccessor::RemoveObject(_player);
        }

        PlayerObjectAccessorGuard(PlayerObjectAccessorGuard const&) = delete;
        PlayerObjectAccessorGuard& operator=(PlayerObjectAccessorGuard const&) = delete;

    private:
        Player* _player = nullptr;
    };

    uint32 ClampStackSize(ItemTemplate const* itemTemplate, uint32 requestedStackSize)
    {
        uint32 const requested = std::max<uint32>(requestedStackSize, 1u);
        if (!itemTemplate)
            return requested;

        uint32 const maxStack = std::max<uint32>(itemTemplate->GetMaxStackSize(), 1u);
        return std::min<uint32>(requested, maxStack);
    }

    bool IsGlyphClass(uint32 itemClass)
    {
        return itemClass == 16;
    }

    bool ShouldBypassExpansionFiltersForGlyph(uint32 itemClass, AuctionatorConfig const* config)
    {
        return config
            && config->sellerConfig.includeGlyphsWithExpansionFilters != 0
            && !config->excludeGlyphs
            && IsGlyphClass(itemClass);
    }

    uint32 GetOriginIndex(AuctionatorItemOrigin origin)
    {
        switch (origin)
        {
            case AuctionatorItemOrigin::Vanilla: return 0;
            case AuctionatorItemOrigin::TBC: return 1;
            case AuctionatorItemOrigin::WotLK: return 2;
            case AuctionatorItemOrigin::Custom: return 3;
            default: return AUCTIONATOR_ITEM_ORIGIN_BUCKET_COUNT;
        }
    }

    AuctionatorItemOrigin ResolveLegacyItemOrigin(uint32 entry, uint32 requiredLevel)
    {
        // Backward-compatible fallback only. Manifest mode is authoritative when enabled.
        if (requiredLevel >= 71 || (entry >= 34051 && entry <= 58000))
            return AuctionatorItemOrigin::WotLK;
        if ((requiredLevel >= 61 && requiredLevel <= 70) || (entry >= 21840 && entry <= 34050))
            return AuctionatorItemOrigin::TBC;
        if ((requiredLevel >= 2 && requiredLevel <= 60) || (entry >= 1 && entry <= 21839))
            return AuctionatorItemOrigin::Vanilla;

        return AuctionatorItemOrigin::Custom;
    }
}

Auctionator::Auctionator()
{
    SetLogPrefix("[Auctionator] ");

    InitializeConfig(sConfigMgr);
    Initialize();

    _houses = std::make_unique<AuctionatorHouses>();
    _houses->HordeAh = HordeAh;
    _houses->AllianceAh = AllianceAh;
    _houses->NeutralAh = NeutralAh;

    ObjectGuid buyerGuid = ObjectGuid::Create<HighGuid::Player>(config ? config->characterGuid : 0);
    events = AuctionatorEvents(config);
    events.SetPlayerGuid(buyerGuid);
    events.SetHouses(_houses.get());

    _lastUpdateTime = std::chrono::steady_clock::now();
    _hasLastUpdateTime = true;
}

Auctionator::~Auctionator() = default;

bool Auctionator::CreateAuction(AuctionatorItem newItem, uint32 houseId)
{
    std::vector<bool> const results = CreateAuctions({newItem}, houseId);
    return !results.empty() && results.front();
}

std::vector<bool> Auctionator::CreateAuctions(std::vector<AuctionatorItem> const& newItems, uint32 houseId)
{
    std::vector<bool> created(newItems.size(), false);

    if (!config || !config->isEnabled)
        return created;

    if (newItems.empty())
        return created;

    if (!IsValidAuctionHouseId(houseId))
    {
        logError("CreateAuctions skipped: invalid houseId " + std::to_string(houseId));
        return created;
    }

    AuctionHouseObject* house = GetAuctionHouse(houseId);
    AuctionHouseEntry const* houseEntry = GetAuctionHouseEntry(houseId);
    if (!house || !houseEntry)
    {
        logError("CreateAuctions skipped: missing auction house object/entry for houseId " + std::to_string(houseId));
        return created;
    }

    // Reuse one seller player and one transaction for this bounded batch. Items and
    // auctions are still individually registered with the same managers as before.
    std::unique_ptr<Player> playerPtr = std::make_unique<Player>(Session_.get());
    Player& player = *playerPtr;

    player.Initialize(config->characterGuid);
    PlayerObjectAccessorGuard playerGuard(player);

    CharacterDatabaseTransaction transaction = CharacterDatabase.BeginTransaction();

    for (size_t index = 0; index < newItems.size(); ++index)
    {
        AuctionatorItem const& newItem = newItems[index];
        ItemTemplate const* itemTemplate = sObjectMgr->GetItemTemplate(newItem.itemId);
        if (!itemTemplate)
        {
            logError("CreateAuction skipped: missing item template for itemId " + std::to_string(newItem.itemId));
            continue;
        }

        uint32 const stackSize = ClampStackSize(itemTemplate, newItem.stackSize);
        uint32 const buyout = std::max<uint32>(newItem.buyout, 1u);
        float const startBidPct = std::clamp(config->sellerConfig.auctionStartBidPct, 0.01f, 1.0f);
        uint32 startBid = newItem.bid > 0
            ? newItem.bid
            : static_cast<uint32>(std::lround(static_cast<double>(buyout) * static_cast<double>(startBidPct)));

        startBid = std::clamp<uint32>(startBid, 1u, buyout);

        Item* item = Item::CreateItem(newItem.itemId, stackSize, &player);
        if (!item)
        {
            logError("CreateItem failed for itemId: " + std::to_string(newItem.itemId));
            continue;
        }

        item->AddToUpdateQueueOf(&player);

        uint32 randomPropertyId = Item::GenerateItemRandomPropertyId(newItem.itemId);
        if (randomPropertyId != 0)
            item->SetItemRandomProperties(randomPropertyId);

        item->SetCount(stackSize);

        AuctionEntry* auctionEntry = new AuctionEntry();
        auctionEntry->Id = sObjectMgr->GenerateAuctionID();
        auctionEntry->houseId = static_cast<AuctionHouseId>(houseId);
        auctionEntry->item_guid = item->GetGUID();
        auctionEntry->item_template = item->GetEntry();
        auctionEntry->itemCount = stackSize;
        auctionEntry->owner = player.GetGUID();
        auctionEntry->startbid = startBid;
        auctionEntry->buyout = buyout;

        // Fresh seller auctions should not pretend they already have a bidder.
        auctionEntry->bid = 0;
        auctionEntry->bidder.Clear();

        // Keep this conservative. Some core forks differ in deposit helpers, and a small
        // seller-owned deposit is safer than a hard dependency on one exact core method.
        uint64 const depositSource = itemTemplate->SellPrice > 0
            ? (static_cast<uint64>(itemTemplate->SellPrice) * static_cast<uint64>(stackSize)) / 20u
            : 100u;
        auctionEntry->deposit = static_cast<uint32>(std::min<uint64>(std::max<uint64>(100u, depositSource), std::numeric_limits<uint32>::max()));
        auctionEntry->expire_time = static_cast<time_t>(newItem.time) + std::time(nullptr);
        auctionEntry->auctionHouseEntry = houseEntry;

        item->SaveToDB(transaction);
        item->RemoveFromUpdateQueueOf(&player);

        sAuctionMgr->AddAItem(item);
        house->AddAuction(auctionEntry);

        auctionEntry->SaveToDB(transaction);
        created[index] = true;
    }

    if (transaction->GetSize() != 0)
        CharacterDatabase.CommitTransaction(transaction);

    return created;
}

/**
 * Use this to get access to the AuctionHouseEntry object pointer
 * for a specific auction house.
 */
AuctionHouseEntry const* Auctionator::GetAuctionHouseEntry(uint32 houseId)
{
    switch (houseId)
    {
        case (uint32)AuctionHouseId::Alliance:
            return AllianceAhEntry;
        case (uint32)AuctionHouseId::Horde:
            return HordeAhEntry;
        case (uint32)AuctionHouseId::Neutral:
            return NeutralAhEntry;
        default:
            return nullptr;
    }
}

/**
 * Use this to get access to the AuctionHouseObject pointer for a
 * specific auction house.
 */
AuctionHouseObject* Auctionator::GetAuctionHouse(uint32 houseId)
{
    switch (houseId)
    {
        case (uint32)AuctionHouseId::Alliance:
            return AllianceAh;
        case (uint32)AuctionHouseId::Horde:
            return HordeAh;
        case (uint32)AuctionHouseId::Neutral:
            return NeutralAh;
        default:
            return nullptr;
    }
}

void Auctionator::Initialize()
{
    // 1) Grab AH maps/entries
    HordeAh = sAuctionMgr->GetAuctionsMapByHouseId(AuctionHouseId::Horde);
    HordeAhEntry = sAuctionHouseStore.LookupEntry(static_cast<uint32>(AuctionHouseId::Horde));

    AllianceAh = sAuctionMgr->GetAuctionsMapByHouseId(AuctionHouseId::Alliance);
    AllianceAhEntry = sAuctionHouseStore.LookupEntry(static_cast<uint32>(AuctionHouseId::Alliance));

    NeutralAh = sAuctionMgr->GetAuctionsMapByHouseId(AuctionHouseId::Neutral);
    NeutralAhEntry = sAuctionHouseStore.LookupEntry(static_cast<uint32>(AuctionHouseId::Neutral));

    // 2) Create an offline/admin-ish WorldSession for scripted use
    uint32 const accountId = (config && config->characterId != 0) ? config->characterId : 1u;
    std::string accountName = "Auctionator";
    uint32 const accountFlags = 0u;
    std::shared_ptr<WorldSocket> sock;
    AccountTypes const sec = SEC_GAMEMASTER;
    uint8 const exp = static_cast<uint8>(sWorld->getIntConfig(CONFIG_EXPANSION));
    time_t const mute = static_cast<time_t>(0);
    LocaleConstant const loc = LOCALE_enUS;
    uint32 const recruiterId = 0u;
    bool const isRecruiter = false;
    bool const skipQueue = false;
    uint32 const totalTime = 0u;

    Session_ = std::make_unique<WorldSession>(
        accountId,
        std::move(accountName),
        accountFlags,
        sock,
        sec,
        exp,
        mute,
        loc,
        recruiterId,
        isRecruiter,
        skipQueue,
        totalTime
    );
}

void Auctionator::InitializeConfig(ConfigMgr* configMgr)
{
    logInfo("Initializing Auctionator Config");

    _configOwner = std::make_unique<AuctionatorConfig>();
    config = _configOwner.get();

    config->isEnabled = configMgr->GetOption<bool>("Auctionator.Enabled", false);
    logInfo("config->isEnabled: " + std::to_string(config->isEnabled));

    config->characterId = configMgr->GetOption<uint32>("Auctionator.CharacterId", 0);
    config->characterGuid = configMgr->GetOption<uint32>("Auctionator.CharacterGuid", 0);
    logInfo("CharacterIds: " + std::to_string(config->characterId) + "::" + std::to_string(config->characterGuid));

    config->hordeSeller.enabled = configMgr->GetOption<uint32>("Auctionator.HordeSeller.Enabled", 0);
    config->allianceSeller.enabled = configMgr->GetOption<uint32>("Auctionator.AllianceSeller.Enabled", 0);
    config->neutralSeller.enabled = configMgr->GetOption<uint32>("Auctionator.NeutralSeller.Enabled", 0);

    config->hordeSeller.maxAuctions = configMgr->GetOption<uint32>("Auctionator.HordeSeller.MaxAuctions", 50);
    config->allianceSeller.maxAuctions = configMgr->GetOption<uint32>("Auctionator.AllianceSeller.MaxAuctions", 50);
    config->neutralSeller.maxAuctions = configMgr->GetOption<uint32>("Auctionator.NeutralSeller.MaxAuctions", 50);

    config->hordeSeller.cycleMinutes = std::max<uint32>(
        configMgr->GetOption<uint32>("Auctionator.HordeSeller.CycleMinutes", 1),
        1u
    );
    config->allianceSeller.cycleMinutes = std::max<uint32>(
        configMgr->GetOption<uint32>("Auctionator.AllianceSeller.CycleMinutes", 1),
        1u
    );
    config->neutralSeller.cycleMinutes = std::max<uint32>(
        configMgr->GetOption<uint32>("Auctionator.NeutralSeller.CycleMinutes", 1),
        1u
    );

    config->hordeSeller.priceMultiplier = std::max<float>(
        configMgr->GetOption<float>("Auctionator.HordeSeller.PriceMultiplier", 1.0f),
        0.01f
    );
    config->allianceSeller.priceMultiplier = std::max<float>(
        configMgr->GetOption<float>("Auctionator.AllianceSeller.PriceMultiplier", 1.0f),
        0.01f
    );
    config->neutralSeller.priceMultiplier = std::max<float>(
        configMgr->GetOption<float>("Auctionator.NeutralSeller.PriceMultiplier", 1.0f),
        0.01f
    );

    config->sellerConfig.auctionsPerRun = configMgr->GetOption<uint32>("Auctionator.Seller.AuctionsPerRun", 100);
    config->sellerConfig.defaultPrice = configMgr->GetOption<uint32>("Auctionator.Seller.DefaultPrice", 10000000);
    config->sellerConfig.queryLimit = configMgr->GetOption<uint32>(
        "Auctionator.Seller.QueryLimit",
        config->sellerConfig.auctionsPerRun
    );

    config->allianceBidder.enabled = configMgr->GetOption<uint32>("Auctionator.AllianceBidder.Enabled", 0);
    config->allianceBidder.cycleMinutes = configMgr->GetOption<uint32>("Auctionator.AllianceBidder.CycleMinutes", 30);
    config->allianceBidder.maxPerCycle = configMgr->GetOption<uint32>("Auctionator.AllianceBidder.MaxPerCycle", 1);

    config->hordeBidder.enabled = configMgr->GetOption<uint32>("Auctionator.HordeBidder.Enabled", 0);
    config->hordeBidder.cycleMinutes = configMgr->GetOption<uint32>("Auctionator.HordeBidder.CycleMinutes", 30);
    config->hordeBidder.maxPerCycle = configMgr->GetOption<uint32>("Auctionator.HordeBidder.MaxPerCycle", 1);

    config->neutralBidder.enabled = configMgr->GetOption<uint32>("Auctionator.NeutralBidder.Enabled", 0);
    config->neutralBidder.cycleMinutes = configMgr->GetOption<uint32>("Auctionator.NeutralBidder.CycleMinutes", 30);
    config->neutralBidder.maxPerCycle = configMgr->GetOption<uint32>("Auctionator.NeutralBidder.MaxPerCycle", 1);

    config->bidOnOwn = configMgr->GetOption<uint32>("Auctionator.Bidder.BidOnOwn", 0);

    config->loggingConfig.cycleSummaryInfo = configMgr->GetOption<bool>("Auctionator.Logging.CycleSummaryInfo", true);
    config->loggingConfig.itemActionInfo = configMgr->GetOption<bool>("Auctionator.Logging.ItemActionInfo", false);

    config->sellerMultipliers.poor = configMgr->GetOption<float>("Auctionator.Multipliers.Seller.Poor", 1.0f);
    config->sellerMultipliers.normal = configMgr->GetOption<float>("Auctionator.Multipliers.Seller.Normal", 1.0f);
    config->sellerMultipliers.uncommon = configMgr->GetOption<float>("Auctionator.Multipliers.Seller.Uncommon", 1.0f);
    config->sellerMultipliers.rare = configMgr->GetOption<float>("Auctionator.Multipliers.Seller.Rare", 1.0f);
    config->sellerMultipliers.epic = configMgr->GetOption<float>("Auctionator.Multipliers.Seller.Epic", 1.0f);
    config->sellerMultipliers.legendary = configMgr->GetOption<float>("Auctionator.Multipliers.Seller.Legendary", 1.0f);

    config->bidderMultipliers.poor = configMgr->GetOption<float>("Auctionator.Multipliers.Bidder.Poor", 1.0f);
    config->bidderMultipliers.normal = configMgr->GetOption<float>("Auctionator.Multipliers.Bidder.Normal", 1.0f);
    config->bidderMultipliers.uncommon = configMgr->GetOption<float>("Auctionator.Multipliers.Bidder.Uncommon", 1.0f);
    config->bidderMultipliers.rare = configMgr->GetOption<float>("Auctionator.Multipliers.Bidder.Rare", 1.0f);
    config->bidderMultipliers.epic = configMgr->GetOption<float>("Auctionator.Multipliers.Bidder.Epic", 1.0f);
    config->bidderMultipliers.legendary = configMgr->GetOption<float>("Auctionator.Multipliers.Bidder.Legendary", 1.0f);

    config->excludeGems = configMgr->GetOption<bool>("Auctionator.Exclude.Gems", false);
    config->excludeEpicGems = configMgr->GetOption<bool>("Auctionator.Exclude.EpicGems", false);
    config->excludeArmorAndWeapons = configMgr->GetOption<bool>("Auctionator.Exclude.ArmorAndWeapons", false);
    config->excludeEnchants = configMgr->GetOption<bool>("Auctionator.Exclude.Enchants", false);
    config->excludeTradeGoods = configMgr->GetOption<bool>("Auctionator.Exclude.TradeGoods", false);
    config->excludeGlyphs = configMgr->GetOption<bool>("Auctionator.Exclude.Glyphs", false);

    config->sellerMultipliers.container = configMgr->GetOption<float>("Auctionator.Multipliers.Seller.Container", 1.0f);
    config->sellerMultipliers.weapon = configMgr->GetOption<float>("Auctionator.Multipliers.Seller.Weapon", 1.0f);
    config->sellerMultipliers.gem = configMgr->GetOption<float>("Auctionator.Multipliers.Seller.Gem", 1.0f);
    config->sellerMultipliers.armor = configMgr->GetOption<float>("Auctionator.Multipliers.Seller.Armor", 1.0f);
    config->sellerMultipliers.reagent = configMgr->GetOption<float>("Auctionator.Multipliers.Seller.Reagent", 1.0f);
    config->sellerMultipliers.projectile = configMgr->GetOption<float>("Auctionator.Multipliers.Seller.Projectile", 1.0f);
    config->sellerMultipliers.tradeGoods = configMgr->GetOption<float>("Auctionator.Multipliers.Seller.TradeGoods", 1.0f);
    config->sellerMultipliers.recipe = configMgr->GetOption<float>("Auctionator.Multipliers.Seller.Recipe", 1.0f);
    config->sellerMultipliers.quiver = configMgr->GetOption<float>("Auctionator.Multipliers.Seller.Quiver", 1.0f);
    config->sellerMultipliers.key = configMgr->GetOption<float>("Auctionator.Multipliers.Seller.Key", 1.0f);
    config->sellerMultipliers.miscellaneous = configMgr->GetOption<float>("Auctionator.Multipliers.Seller.Miscellaneous", 1.0f);
    config->sellerMultipliers.glyph = configMgr->GetOption<float>("Auctionator.Multipliers.Seller.Glyph", 1.0f);
    config->sellerMultipliers.consumables = configMgr->GetOption<float>("Auctionator.Multipliers.Seller.Consumables", 1.0f);

    config->sellerConfig.fluctuationMin = configMgr->GetOption<float>("Auctionator.Seller.FluctuationMin", 1.0f);
    config->sellerConfig.fluctuationMax = configMgr->GetOption<float>("Auctionator.Seller.FluctuationMax", 1.0f);
    config->sellerConfig.auctionStartBidPct = std::clamp<float>(
        configMgr->GetOption<float>("Auctionator.Seller.AuctionStartBidPct", 0.80f),
        0.01f,
        1.0f
    );
    config->sellerConfig.maxItemEntry = configMgr->GetOption<uint32>("Auctionator.Seller.MaxItemEntry", 0);
    config->sellerConfig.categoryAwareFill = configMgr->GetOption<uint32>("Auctionator.Seller.CategoryAwareFill", 1);
    config->sellerConfig.categoryRefillThreshold = configMgr->GetOption<uint32>("Auctionator.Seller.CategoryRefillThreshold", 5);
    config->sellerConfig.maxDuplicateAuctionsPerItem = configMgr->GetOption<uint32>("Auctionator.Seller.MaxDuplicateAuctionsPerItem", 4);
    config->sellerConfig.maxDuplicateAuctionsPerCommodity = configMgr->GetOption<uint32>("Auctionator.Seller.MaxDuplicateAuctionsPerCommodity", 12);
    config->sellerConfig.bidderCandidateLimitMultiplier = configMgr->GetOption<uint32>("Auctionator.Bidder.CandidateLimitMultiplier", 20);
    config->sellerConfig.bidderCandidateMinimumLimit = configMgr->GetOption<uint32>("Auctionator.Bidder.CandidateMinimumLimit", 50);
    config->sellerConfig.bidderPrioritizeMarketPriceAuctions = configMgr->GetOption<uint32>("Auctionator.Bidder.PrioritizeMarketPriceAuctions", 1);
    config->sellerConfig.bidderMarketPricePadding = std::max<float>(
        configMgr->GetOption<float>("Auctionator.Bidder.MarketPricePadding", 1.15f),
        0.01f
    );

    config->sellerConfig.skipIfHouseAtOrAbovePct = std::clamp<uint32>(
        configMgr->GetOption<uint32>("Auctionator.Seller.SkipIfHouseAtOrAbovePct", 95),
        0u,
        100u
    );

    config->expansionQualityMultipliers.vanillaPoor = configMgr->GetOption<float>("Auctionator.ExpansionQualityMultipliers.Vanilla.Poor", 1.0f);
    config->expansionQualityMultipliers.vanillaNormal = configMgr->GetOption<float>("Auctionator.ExpansionQualityMultipliers.Vanilla.Normal", 1.0f);
    config->expansionQualityMultipliers.vanillaUncommon = configMgr->GetOption<float>("Auctionator.ExpansionQualityMultipliers.Vanilla.Uncommon", 1.0f);
    config->expansionQualityMultipliers.vanillaRare = configMgr->GetOption<float>("Auctionator.ExpansionQualityMultipliers.Vanilla.Rare", 1.0f);
    config->expansionQualityMultipliers.vanillaEpic = configMgr->GetOption<float>("Auctionator.ExpansionQualityMultipliers.Vanilla.Epic", 1.0f);
    config->expansionQualityMultipliers.vanillaLegendary = configMgr->GetOption<float>("Auctionator.ExpansionQualityMultipliers.Vanilla.Legendary", 1.0f);

    config->expansionQualityMultipliers.tbcPoor = configMgr->GetOption<float>("Auctionator.ExpansionQualityMultipliers.TBC.Poor", 1.0f);
    config->expansionQualityMultipliers.tbcNormal = configMgr->GetOption<float>("Auctionator.ExpansionQualityMultipliers.TBC.Normal", 1.0f);
    config->expansionQualityMultipliers.tbcUncommon = configMgr->GetOption<float>("Auctionator.ExpansionQualityMultipliers.TBC.Uncommon", 1.0f);
    config->expansionQualityMultipliers.tbcRare = configMgr->GetOption<float>("Auctionator.ExpansionQualityMultipliers.TBC.Rare", 1.0f);
    config->expansionQualityMultipliers.tbcEpic = configMgr->GetOption<float>("Auctionator.ExpansionQualityMultipliers.TBC.Epic", 1.0f);
    config->expansionQualityMultipliers.tbcLegendary = configMgr->GetOption<float>("Auctionator.ExpansionQualityMultipliers.TBC.Legendary", 1.0f);

    config->expansionQualityMultipliers.wotlkPoor = configMgr->GetOption<float>("Auctionator.ExpansionQualityMultipliers.WotLK.Poor", 1.0f);
    config->expansionQualityMultipliers.wotlkNormal = configMgr->GetOption<float>("Auctionator.ExpansionQualityMultipliers.WotLK.Normal", 1.0f);
    config->expansionQualityMultipliers.wotlkUncommon = configMgr->GetOption<float>("Auctionator.ExpansionQualityMultipliers.WotLK.Uncommon", 1.0f);
    config->expansionQualityMultipliers.wotlkRare = configMgr->GetOption<float>("Auctionator.ExpansionQualityMultipliers.WotLK.Rare", 1.0f);
    config->expansionQualityMultipliers.wotlkEpic = configMgr->GetOption<float>("Auctionator.ExpansionQualityMultipliers.WotLK.Epic", 1.0f);
    config->expansionQualityMultipliers.wotlkLegendary = configMgr->GetOption<float>("Auctionator.ExpansionQualityMultipliers.WotLK.Legendary", 1.0f);

    config->expansionQualityMultipliers.customPoor = configMgr->GetOption<float>("Auctionator.ExpansionQualityMultipliers.Custom.Poor", 1.0f);
    config->expansionQualityMultipliers.customNormal = configMgr->GetOption<float>("Auctionator.ExpansionQualityMultipliers.Custom.Normal", 1.0f);
    config->expansionQualityMultipliers.customUncommon = configMgr->GetOption<float>("Auctionator.ExpansionQualityMultipliers.Custom.Uncommon", 1.0f);
    config->expansionQualityMultipliers.customRare = configMgr->GetOption<float>("Auctionator.ExpansionQualityMultipliers.Custom.Rare", 1.0f);
    config->expansionQualityMultipliers.customEpic = configMgr->GetOption<float>("Auctionator.ExpansionQualityMultipliers.Custom.Epic", 1.0f);
    config->expansionQualityMultipliers.customLegendary = configMgr->GetOption<float>("Auctionator.ExpansionQualityMultipliers.Custom.Legendary", 1.0f);

    config->sellerConfig.excludePoorQualityItems = configMgr->GetOption<uint32>("Auctionator.Seller.ExcludePoorQualityItems", 0);
    config->sellerConfig.prioritizeTradeGoods = configMgr->GetOption<uint32>("Auctionator.Prioritize.TradeGoods", 0);
    config->sellerConfig.excludeVanillaItems = configMgr->GetOption<uint32>("Auctionator.Exclude.VanillaItems", 0);
    config->sellerConfig.excludeTBCItems = configMgr->GetOption<uint32>("Auctionator.Exclude.TBCItems", 0);
    config->sellerConfig.excludeWotLKItems = configMgr->GetOption<uint32>("Auctionator.Exclude.WotLKItems", 0);
    config->sellerConfig.excludeCustomItems = configMgr->GetOption<uint32>("Auctionator.Exclude.CustomItems", 1);
    config->sellerConfig.includeGlyphsWithExpansionFilters = configMgr->GetOption<uint32>("Auctionator.Seller.IncludeGlyphsWithExpansionFilters", 1);

    config->itemOriginConfig.useManifest = configMgr->GetOption<uint32>("Auctionator.ItemOriginManifest.Enabled", 1);
    config->itemOriginConfig.requireManifest = configMgr->GetOption<uint32>("Auctionator.ItemOriginManifest.Required", 1);
    config->itemOriginConfig.minimumRows = configMgr->GetOption<uint32>("Auctionator.ItemOriginManifest.MinimumRows", 30000);
    config->itemOriginConfig.missingItemsAreCustom = configMgr->GetOption<uint32>("Auctionator.ItemOriginManifest.MissingItemsAreCustom", 1);
    config->itemOriginConfig.bidderRespectExpansionExclusions = configMgr->GetOption<uint32>("Auctionator.Bidder.RespectExpansionExclusions", 1);
    config->itemOriginConfig.expansionAwareCategoryFill = configMgr->GetOption<uint32>("Auctionator.Seller.ExpansionAwareCategoryFill", 1);
    config->itemOriginConfig.vanillaSellerWeight = configMgr->GetOption<uint32>("Auctionator.Seller.ExpansionWeight.Vanilla", 55);
    config->itemOriginConfig.tbcSellerWeight = configMgr->GetOption<uint32>("Auctionator.Seller.ExpansionWeight.TBC", 40);
    config->itemOriginConfig.wotlkSellerWeight = configMgr->GetOption<uint32>("Auctionator.Seller.ExpansionWeight.WotLK", 5);
    config->itemOriginConfig.customSellerWeight = configMgr->GetOption<uint32>("Auctionator.Seller.ExpansionWeight.Custom", 0);

    logInfo("Logging.CycleSummaryInfo: " + std::to_string(config->loggingConfig.cycleSummaryInfo));
    logInfo("Logging.ItemActionInfo: " + std::to_string(config->loggingConfig.itemActionInfo));
    logInfo("Auctionator config initialized");
}

void Auctionator::RebuildEventSchedule()
{
    if (config)
    {
        events.InitializeEvents();
        _lastUpdateTime = std::chrono::steady_clock::now();
        _hasLastUpdateTime = true;
        logInfo("Auctionator event schedule rebuilt from current runtime config.");
    }
}

/**
 * Update gets called from the global world update hook.
 *
 * Important performance fix:
 * The old implementation advanced the scheduler by a synthetic full minute on
 * every AH manager tick. This version advances using the real elapsed wall time
 * between calls so bidder/seller cadence matches the configured intervals.
 */
void Auctionator::Update()
{
    if (!config || !config->isEnabled)
        return;

    auto const now = std::chrono::steady_clock::now();

    if (!_hasLastUpdateTime)
    {
        _lastUpdateTime = now;
        _hasLastUpdateTime = true;
        return;
    }

    std::chrono::milliseconds const diff =
        std::chrono::duration_cast<std::chrono::milliseconds>(now - _lastUpdateTime);

    _lastUpdateTime = now;

    if (diff <= std::chrono::milliseconds::zero())
        return;

    events.Update(diff);
}

AuctionHouseObject* Auctionator::GetAuctionMgr(uint32 auctionHouseId)
{
    switch (auctionHouseId)
    {
        case (uint32)AuctionHouseId::Alliance:
            return AllianceAh;
        case (uint32)AuctionHouseId::Horde:
            return HordeAh;
        case (uint32)AuctionHouseId::Neutral:
            return NeutralAh;
        default:
            return nullptr;
    }
}

bool Auctionator::IsValidAuctionHouseId(uint32 houseId)
{
    return houseId == static_cast<uint32>(AuctionHouseId::Alliance) ||
        houseId == static_cast<uint32>(AuctionHouseId::Horde) ||
        houseId == static_cast<uint32>(AuctionHouseId::Neutral);
}

void Auctionator::ExpireAllAuctions(uint32 houseId)
{
    if (houseId != (uint32)AuctionHouseId::Alliance &&
        houseId != (uint32)AuctionHouseId::Horde &&
        houseId != (uint32)AuctionHouseId::Neutral)
    {
        logDebug("Invalid houseId: " + std::to_string(houseId));
        return;
    }

    AuctionHouseObject* ah = sAuctionMgr->GetAuctionsMapByHouseId((AuctionHouseId)houseId);
    for (AuctionHouseObject::AuctionEntryMap::iterator itr, iter = ah->GetAuctionsBegin(); iter != ah->GetAuctionsEnd();)
    {
        itr = iter++;
        AuctionEntry* auction = (*itr).second;
        auction->expire_time = 0;
    }

    logDebug("House auctions expired: " + std::to_string(houseId));
}

float Auctionator::GetQualityMultiplier(AuctionatorPriceMultiplierConfig configValues, uint32 quality)
{
    switch (quality)
    {
        case ITEM_QUALITY_POOR:
            return configValues.poor;
        case ITEM_QUALITY_NORMAL:
            return configValues.normal;
        case ITEM_QUALITY_UNCOMMON:
            return configValues.uncommon;
        case ITEM_QUALITY_RARE:
            return configValues.rare;
        case ITEM_QUALITY_EPIC:
            return configValues.epic;
        case ITEM_QUALITY_LEGENDARY:
            return configValues.legendary;
        default:
            return 1.0f;
    }
}

char const* Auctionator::GetItemOriginLabel(AuctionatorItemOrigin origin)
{
    switch (origin)
    {
        case AuctionatorItemOrigin::Vanilla: return "Vanilla";
        case AuctionatorItemOrigin::TBC: return "TBC";
        case AuctionatorItemOrigin::WotLK: return "WotLK";
        case AuctionatorItemOrigin::Custom: return "Custom";
        default: return "Unknown";
    }
}

bool Auctionator::ReloadItemOriginManifest()
{
    _itemOrigins.clear();
    _itemOriginCounts.fill(0);
    _missingManifestItemCount = 0;
    _itemOriginManifestAvailable = false;

    if (!config || config->itemOriginConfig.useManifest == 0)
    {
        logInfo("item_origin_manifest integration is disabled; using legacy expansion fallback logic.");
        return true;
    }

    QueryResult result = WorldDatabase.Query(R"(
        SELECT entry, origin_expansion
        FROM item_origin_manifest
    )");

    if (!result)
    {
        logError("Unable to load world.item_origin_manifest. Expansion-aware seller/bidder filtering will fail closed when Required=1.");
        return false;
    }

    uint32 invalidRows = 0;
    do
    {
        Field* fields = result->Fetch();
        uint32 const entry = fields[0].Get<uint32>();
        uint32 const rawOrigin = fields[1].Get<uint32>();

        AuctionatorItemOrigin origin = AuctionatorItemOrigin::Unknown;
        switch (rawOrigin)
        {
            case 0: origin = AuctionatorItemOrigin::Vanilla; break;
            case 1: origin = AuctionatorItemOrigin::TBC; break;
            case 2: origin = AuctionatorItemOrigin::WotLK; break;
            case 3: origin = AuctionatorItemOrigin::Custom; break;
            default:
                ++invalidRows;
                continue;
        }

        _itemOrigins[entry] = origin;
        uint32 const index = GetOriginIndex(origin);
        if (index < _itemOriginCounts.size())
            ++_itemOriginCounts[index];
    } while (result->NextRow());

    _itemOriginManifestAvailable = !_itemOrigins.empty();

    if (invalidRows > 0)
    {
        _itemOriginManifestAvailable = false;
        logError("item_origin_manifest contains " + std::to_string(invalidRows) +
            " row(s) with an unsupported origin_expansion value. Expected 0, 1, 2, or 3.");
    }

    if (_itemOrigins.size() < config->itemOriginConfig.minimumRows)
    {
        _itemOriginManifestAvailable = false;
        logError("item_origin_manifest appears incomplete: loaded " + std::to_string(_itemOrigins.size()) +
            " rows, below configured MinimumRows=" + std::to_string(config->itemOriginConfig.minimumRows) + ".");
    }

    if (_itemOriginManifestAvailable)
    {
        QueryResult missingResult = WorldDatabase.Query(R"(
            SELECT COUNT(*)
            FROM item_template it
            LEFT JOIN item_origin_manifest iom ON iom.entry = it.entry
            WHERE iom.entry IS NULL
        )");

        if (missingResult)
            _missingManifestItemCount = missingResult->Fetch()[0].Get<uint32>();
    }

    if (!_itemOriginManifestAvailable)
    {
        logError("item_origin_manifest is unavailable, empty, invalid, or below the configured minimum row count.");
        return false;
    }

    logInfo(
        "Loaded item_origin_manifest: vanilla=" + std::to_string(_itemOriginCounts[0]) +
        ", tbc=" + std::to_string(_itemOriginCounts[1]) +
        ", wotlk=" + std::to_string(_itemOriginCounts[2]) +
        ", custom_manifest_rows=" + std::to_string(_itemOriginCounts[3]) +
        ", item_template_missing_from_manifest=" + std::to_string(_missingManifestItemCount) +
        ", invalid_rows=" + std::to_string(invalidRows));

    return true;
}

uint32 Auctionator::GetManifestOriginCount(AuctionatorItemOrigin origin) const
{
    uint32 const index = GetOriginIndex(origin);
    return index < _itemOriginCounts.size() ? _itemOriginCounts[index] : 0u;
}

AuctionatorItemOrigin Auctionator::ResolveItemOrigin(uint32 itemId, uint32 requiredLevel) const
{
    if (config && config->itemOriginConfig.useManifest != 0)
    {
        if (_itemOriginManifestAvailable)
        {
            auto const itr = _itemOrigins.find(itemId);
            if (itr != _itemOrigins.end())
                return itr->second;

            return config->itemOriginConfig.missingItemsAreCustom != 0
                ? AuctionatorItemOrigin::Custom
                : AuctionatorItemOrigin::Unknown;
        }

        if (config->itemOriginConfig.requireManifest != 0)
            return AuctionatorItemOrigin::Unknown;
    }

    return ResolveLegacyItemOrigin(itemId, requiredLevel);
}

float Auctionator::GetExpansionQualityMultiplier(AuctionatorItemOrigin origin, uint32 quality) const
{
    if (!config)
        return 1.0f;

    auto const SelectByQuality = [quality](float poor, float normal, float uncommon, float rare, float epic, float legendary)
    {
        switch (quality)
        {
            case 0: return poor;
            case 1: return normal;
            case 2: return uncommon;
            case 3: return rare;
            case 4: return epic;
            case 5: return legendary;
            default: return 1.0f;
        }
    };

    AuctionatorExpansionQualityMultiplierConfig const& values = config->expansionQualityMultipliers;
    switch (origin)
    {
        case AuctionatorItemOrigin::Vanilla:
            return SelectByQuality(values.vanillaPoor, values.vanillaNormal, values.vanillaUncommon,
                values.vanillaRare, values.vanillaEpic, values.vanillaLegendary);
        case AuctionatorItemOrigin::TBC:
            return SelectByQuality(values.tbcPoor, values.tbcNormal, values.tbcUncommon,
                values.tbcRare, values.tbcEpic, values.tbcLegendary);
        case AuctionatorItemOrigin::WotLK:
            return SelectByQuality(values.wotlkPoor, values.wotlkNormal, values.wotlkUncommon,
                values.wotlkRare, values.wotlkEpic, values.wotlkLegendary);
        case AuctionatorItemOrigin::Custom:
            return SelectByQuality(values.customPoor, values.customNormal, values.customUncommon,
                values.customRare, values.customEpic, values.customLegendary);
        default:
            return 1.0f;
    }
}

bool Auctionator::IsItemTemplateEligible(ItemTemplate const* itemTemplate, bool applyExpansionFilters) const
{
    if (!itemTemplate || !config)
        return false;

    if (config->excludeGems && itemTemplate->BagFamily == 512)
        return false;
    if (itemTemplate->Bonding == 1 || itemTemplate->Bonding == 4)
        return false;
    if (config->excludeEpicGems && itemTemplate->Class == 3 && itemTemplate->Quality == 4)
        return false;
    if (config->excludeArmorAndWeapons && (itemTemplate->Class == 2 || itemTemplate->Class == 4))
        return false;
    if (config->excludeEnchants && itemTemplate->Class == 0 && itemTemplate->SubClass == 6)
        return false;
    if (config->excludeTradeGoods && itemTemplate->Class == 7)
        return false;
    if (config->excludeGlyphs && IsGlyphClass(itemTemplate->Class))
        return false;
    if (config->sellerConfig.excludePoorQualityItems == 1 && itemTemplate->Quality == 0)
        return false;

    if (!applyExpansionFilters)
        return true;

    AuctionatorItemOrigin const origin = ResolveItemOrigin(itemTemplate->ItemId, itemTemplate->RequiredLevel);
    if (origin == AuctionatorItemOrigin::Unknown)
        return false;

    if (origin == AuctionatorItemOrigin::WotLK && ShouldBypassExpansionFiltersForGlyph(itemTemplate->Class, config))
        return true;

    if (origin == AuctionatorItemOrigin::Vanilla && config->sellerConfig.excludeVanillaItems != 0)
        return false;
    if (origin == AuctionatorItemOrigin::TBC && config->sellerConfig.excludeTBCItems != 0)
        return false;
    if (origin == AuctionatorItemOrigin::WotLK && config->sellerConfig.excludeWotLKItems != 0)
        return false;
    if (origin == AuctionatorItemOrigin::Custom && config->sellerConfig.excludeCustomItems != 0)
        return false;

    return true;
}

std::string Auctionator::BuildItemTemplateEligibilityConditions(char const* itemAlias, char const* originAlias,
    bool applyExpansionFilters) const
{
    if (!itemAlias || !*itemAlias || !config)
        return {};

    std::string const prefix = std::string(itemAlias) + ".";
    std::string conditions;

    if (config->excludeGems)
        conditions += " AND " + prefix + "bagFamily != 512";
    if (config->excludeEpicGems)
        conditions += " AND NOT (" + prefix + "class = 3 AND " + prefix + "quality = 4)";
    if (config->excludeArmorAndWeapons)
        conditions += " AND " + prefix + "class NOT IN (2, 4)";
    if (config->excludeEnchants)
        conditions += " AND (" + prefix + "class != 0 OR " + prefix + "subclass != 6)";
    if (config->excludeTradeGoods)
        conditions += " AND " + prefix + "class != 7";
    if (config->excludeGlyphs)
        conditions += " AND " + prefix + "class != 16";
    if (config->sellerConfig.excludePoorQualityItems == 1)
        conditions += " AND " + prefix + "quality != 0";

    if (!applyExpansionFilters)
        return conditions;

    bool const includeGlyphBypass = config->sellerConfig.includeGlyphsWithExpansionFilters != 0 && !config->excludeGlyphs;
    auto const AppendExclusion = [&](std::string const& excludedExpression, bool allowGlyphBypass)
    {
        if (includeGlyphBypass && allowGlyphBypass)
            conditions += " AND (" + prefix + "class = 16 OR NOT (" + excludedExpression + "))";
        else
            conditions += " AND NOT (" + excludedExpression + ")";
    };

    if (config->itemOriginConfig.useManifest != 0)
    {
        if (!_itemOriginManifestAvailable)
        {
            if (config->itemOriginConfig.requireManifest != 0)
            {
                conditions += " AND 1 = 0";
                return conditions;
            }
        }
        else
        {
            if (!originAlias || !*originAlias)
            {
                conditions += " AND 1 = 0";
                return conditions;
            }

            std::string const originPrefix = std::string(originAlias) + ".";
            std::string originExpression;
            if (config->itemOriginConfig.missingItemsAreCustom != 0)
                originExpression = "COALESCE(" + originPrefix + "origin_expansion, 3)";
            else
            {
                conditions += " AND " + originPrefix + "entry IS NOT NULL";
                originExpression = originPrefix + "origin_expansion";
            }

            if (config->sellerConfig.excludeVanillaItems != 0)
                AppendExclusion(originExpression + " = 0", false);
            if (config->sellerConfig.excludeTBCItems != 0)
                AppendExclusion(originExpression + " = 1", false);
            if (config->sellerConfig.excludeWotLKItems != 0)
                AppendExclusion(originExpression + " = 2", true);
            if (config->sellerConfig.excludeCustomItems != 0)
                AppendExclusion(originExpression + " = 3", false);

            return conditions;
        }
    }

    // Compatibility fallback when manifest mode is explicitly disabled or optional and unavailable.
    if (config->sellerConfig.excludeVanillaItems != 0)
        AppendExclusion("(" + prefix + "entry BETWEEN 1 AND 21839 OR " + prefix + "RequiredLevel BETWEEN 2 AND 60)", false);
    if (config->sellerConfig.excludeTBCItems != 0)
        AppendExclusion("(" + prefix + "entry BETWEEN 21840 AND 34050 OR " + prefix + "RequiredLevel BETWEEN 61 AND 70)", false);
    if (config->sellerConfig.excludeWotLKItems != 0)
        AppendExclusion("(" + prefix + "entry BETWEEN 34051 AND 58000 OR " + prefix + "RequiredLevel >= 71)", true);
    if (config->sellerConfig.excludeCustomItems != 0)
        AppendExclusion("(" + prefix + "entry = 0 OR " + prefix + "entry > 58000)", false);

    return conditions;
}
