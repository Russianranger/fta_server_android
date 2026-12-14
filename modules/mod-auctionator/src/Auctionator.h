#ifndef AUCTIONATOR_H
#define AUCTIONATOR_H

#include <array>
#include <chrono>
#include <memory>
#include <string>
#include <unordered_map>
#include <vector>

#include "Common.h"
#include "ObjectGuid.h"
#include "ItemTemplate.h"
#include "AuctionatorConfig.h"
#include "AuctionatorStructs.h"
#include "AuctionHouseMgr.h"
#include "Config.h"
#include "EventMap.h"
#include "AuctionatorEvents.h"
#include "AuctionatorBase.h"

// fwd decls to avoid heavy includes
class WorldSession;
class WorldSocket;

struct AuctionatorItem
{
    uint32 itemId;
    uint32 houseId;
    uint32 bid;
    uint32 buyout;
    uint32 time;
    uint32 quantity;
    uint32 stackSize;

    AuctionatorItem() :
        itemId(0),
        houseId((uint32)AuctionHouseId::Neutral),
        bid(0),
        buyout(0),
        time(172800),
        quantity(1),
        stackSize(1) {}
};

class Auctionator : public AuctionatorBase
{
private:
    Auctionator();

    AuctionHouseObject* HordeAh = nullptr;
    AuctionHouseObject* AllianceAh = nullptr;
    AuctionHouseObject* NeutralAh = nullptr;

    AuctionHouseEntry const* HordeAhEntry = nullptr;
    AuctionHouseEntry const* AllianceAhEntry = nullptr;
    AuctionHouseEntry const* NeutralAhEntry = nullptr;

    std::unique_ptr<WorldSession> Session_;
    AuctionatorEvents events;
    std::unique_ptr<AuctionatorConfig> _configOwner;
    std::unique_ptr<AuctionatorHouses> _houses;
    std::chrono::steady_clock::time_point _lastUpdateTime{};
    bool _hasLastUpdateTime = false;

    std::unordered_map<uint32, AuctionatorItemOrigin> _itemOrigins;
    std::array<uint32, AUCTIONATOR_ITEM_ORIGIN_BUCKET_COUNT> _itemOriginCounts{};
    uint32 _missingManifestItemCount = 0;
    bool _itemOriginManifestAvailable = false;

public:
    ~Auctionator();

    bool CreateAuction(AuctionatorItem newItem, uint32 houseId);
    std::vector<bool> CreateAuctions(std::vector<AuctionatorItem> const& newItems, uint32 houseId);
    void ExpireAllAuctions(uint32 houseId);
    AuctionHouseEntry const* GetAuctionHouseEntry(uint32 houseId);
    AuctionHouseObject* GetAuctionHouse(uint32 houseId);
    AuctionHouseObject* GetAuctionMgr(uint32 auctionHouseId);

    void Initialize();
    void InitializeConfig(ConfigMgr* configMgr);
    void RebuildEventSchedule();
    void Update();

    bool ReloadItemOriginManifest();
    bool IsItemOriginManifestAvailable() const { return _itemOriginManifestAvailable; }
    uint32 GetManifestOriginCount(AuctionatorItemOrigin origin) const;
    uint32 GetMissingManifestItemCount() const { return _missingManifestItemCount; }
    AuctionatorItemOrigin ResolveItemOrigin(uint32 itemId, uint32 requiredLevel = 0) const;
    float GetExpansionQualityMultiplier(AuctionatorItemOrigin origin, uint32 quality) const;

    bool IsItemTemplateEligible(ItemTemplate const* itemTemplate, bool applyExpansionFilters = true) const;
    std::string BuildItemTemplateEligibilityConditions(char const* itemAlias, char const* originAlias,
        bool applyExpansionFilters = true) const;

    static bool IsValidAuctionHouseId(uint32 houseId);
    static float GetQualityMultiplier(AuctionatorPriceMultiplierConfig config, uint32 quality);
    static char const* GetItemOriginLabel(AuctionatorItemOrigin origin);

    AuctionatorConfig* config = nullptr;

    static Auctionator* getInstance()
    {
        static Auctionator instance;
        return &instance;
    }
};

#define gAuctionator Auctionator::getInstance()

#endif
