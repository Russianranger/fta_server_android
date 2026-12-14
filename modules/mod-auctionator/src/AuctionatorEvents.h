#ifndef AUCTIONATOR_EVENTS_H
#define AUCTIONATOR_EVENTS_H

#include "AuctionatorBase.h"
#include "AuctionatorConfig.h"
#include "AuctionatorStructs.h"
#include "EventMap.h"
#include "ObjectMgr.h"

#include <chrono>

class AuctionatorEvents : public AuctionatorBase
{
private:
    enum EventIds : uint32
    {
        EVENT_ALLIANCE_BIDDER = 1,
        EVENT_HORDE_BIDDER = 2,
        EVENT_NEUTRAL_BIDDER = 3,
        EVENT_ALLIANCE_SELLER = 4,
        EVENT_HORDE_SELLER = 5,
        EVENT_NEUTRAL_SELLER = 6
    };

    ObjectGuid auctionatorGuid{};
    EventMap events;
    AuctionatorConfig* config = nullptr;
    AuctionatorHouses* houses = nullptr;

    char const* GetEventName(uint32 eventId) const;
    bool IsEventEnabled(uint32 eventId) const;
    std::chrono::milliseconds GetEventDelay(uint32 eventId) const;

    bool ShouldHardSkipSellerRun(uint32 auctionCount, uint32 maxAuctions, char const* houseLabel) const;
    bool IsNearSellerFillThreshold(uint32 auctionCount, uint32 maxAuctions) const;
    void RunSeller(AuctionHouseObject* house, uint32 maxAuctions, char const* houseLabel, uint32 houseId);

public:
    AuctionatorEvents() = default;
    explicit AuctionatorEvents(AuctionatorConfig* auctionatorConfig);
    ~AuctionatorEvents();

    void InitializeEvents();
    void ExecuteEvents();

    void EventAllianceBidder();
    void EventHordeBidder();
    void EventNeutralBidder();
    void EventAllianceSeller();
    void EventHordeSeller();
    void EventNeutralSeller();

    void Update(std::chrono::milliseconds diff);
    void Update(uint32 deltaMinutes = 1);

    void SetHouses(AuctionatorHouses* auctionatorHouses);
    void SetPlayerGuid(ObjectGuid playerGuid);

    EventMap GetEvents() const { return events; }
};

#endif // AUCTIONATOR_EVENTS_H
