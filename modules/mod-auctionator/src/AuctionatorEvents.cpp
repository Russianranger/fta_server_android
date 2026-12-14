#include "AuctionatorEvents.h"
#include "AuctionatorBidder.h"
#include "AuctionatorSeller.h"
#include "Log.h"
#include "StringFormat.h"

#include <algorithm>
#include <chrono>
#include <exception>

using namespace std::chrono_literals;

namespace
{
    std::chrono::minutes ClampCycleMinutes(uint32 minutes)
    {
        return std::chrono::minutes(std::max<uint32>(minutes, 1u));
    }

    std::chrono::milliseconds GetInitialEventStagger(uint32 eventId)
    {
        // Event IDs are contiguous from 1 through 6. Unique five-second offsets
        // keep initially aligned house jobs apart while staying below one minute.
        if (eventId < 1u || eventId > 6u)
            return 0ms;

        return std::chrono::duration_cast<std::chrono::milliseconds>(
            std::chrono::seconds((eventId - 1u) * 5u));
    }
}

AuctionatorEvents::AuctionatorEvents(AuctionatorConfig* auctionatorConfig)
{
    SetLogPrefix("[AuctionatorEvents] ");
    config = auctionatorConfig;
    InitializeEvents();
}

AuctionatorEvents::~AuctionatorEvents() = default;

char const* AuctionatorEvents::GetEventName(uint32 eventId) const
{
    switch (eventId)
    {
        case EVENT_ALLIANCE_BIDDER:
            return "AllianceBidder";
        case EVENT_HORDE_BIDDER:
            return "HordeBidder";
        case EVENT_NEUTRAL_BIDDER:
            return "NeutralBidder";
        case EVENT_ALLIANCE_SELLER:
            return "AllianceSeller";
        case EVENT_HORDE_SELLER:
            return "HordeSeller";
        case EVENT_NEUTRAL_SELLER:
            return "NeutralSeller";
        default:
            return "Unknown";
    }
}

bool AuctionatorEvents::IsEventEnabled(uint32 eventId) const
{
    if (!config)
        return false;

    switch (eventId)
    {
        case EVENT_ALLIANCE_BIDDER:
            return config->allianceBidder.enabled != 0;
        case EVENT_HORDE_BIDDER:
            return config->hordeBidder.enabled != 0;
        case EVENT_NEUTRAL_BIDDER:
            return config->neutralBidder.enabled != 0;
        case EVENT_ALLIANCE_SELLER:
            return config->allianceSeller.enabled != 0;
        case EVENT_HORDE_SELLER:
            return config->hordeSeller.enabled != 0;
        case EVENT_NEUTRAL_SELLER:
            return config->neutralSeller.enabled != 0;
        default:
            return false;
    }
}

std::chrono::milliseconds AuctionatorEvents::GetEventDelay(uint32 eventId) const
{
    if (!config)
        return 1min;

    switch (eventId)
    {
        case EVENT_ALLIANCE_BIDDER:
            return std::chrono::duration_cast<std::chrono::milliseconds>(ClampCycleMinutes(config->allianceBidder.cycleMinutes));
        case EVENT_HORDE_BIDDER:
            return std::chrono::duration_cast<std::chrono::milliseconds>(ClampCycleMinutes(config->hordeBidder.cycleMinutes));
        case EVENT_NEUTRAL_BIDDER:
            return std::chrono::duration_cast<std::chrono::milliseconds>(ClampCycleMinutes(config->neutralBidder.cycleMinutes));
        case EVENT_ALLIANCE_SELLER:
            return std::chrono::duration_cast<std::chrono::milliseconds>(ClampCycleMinutes(config->allianceSeller.cycleMinutes));
        case EVENT_HORDE_SELLER:
            return std::chrono::duration_cast<std::chrono::milliseconds>(ClampCycleMinutes(config->hordeSeller.cycleMinutes));
        case EVENT_NEUTRAL_SELLER:
            return std::chrono::duration_cast<std::chrono::milliseconds>(ClampCycleMinutes(config->neutralSeller.cycleMinutes));
        default:
            return 1min;
    }
}

bool AuctionatorEvents::ShouldHardSkipSellerRun(uint32 auctionCount, uint32 maxAuctions, char const* houseLabel) const
{
    if (!config)
        return true;

    if (maxAuctions == 0)
    {
        logInfo(std::string(houseLabel) + " seller skipped: MaxAuctions is 0.");
        return true;
    }

    if (auctionCount >= maxAuctions)
    {
        logInfo(std::string(houseLabel) + " seller skipped: current auctions "
            + std::to_string(auctionCount) + " / " + std::to_string(maxAuctions)
            + " has reached the configured hard cap.");
        return true;
    }

    return false;
}

bool AuctionatorEvents::IsNearSellerFillThreshold(uint32 auctionCount, uint32 maxAuctions) const
{
    if (!config || maxAuctions == 0)
        return false;

    uint32 const skipPct = std::clamp<uint32>(config->sellerConfig.skipIfHouseAtOrAbovePct, 0u, 100u);
    if (skipPct == 0)
        return false;

    uint32 const skipCount = static_cast<uint32>(
        std::min<uint64>((static_cast<uint64>(maxAuctions) * skipPct + 99u) / 100u, maxAuctions)
    );

    return auctionCount >= skipCount;
}

void AuctionatorEvents::InitializeEvents()
{
    events = EventMap();

    if (!config)
        return;

    if (IsEventEnabled(EVENT_ALLIANCE_BIDDER))
        events.ScheduleEvent(EVENT_ALLIANCE_BIDDER,
            GetEventDelay(EVENT_ALLIANCE_BIDDER) + GetInitialEventStagger(EVENT_ALLIANCE_BIDDER));

    if (IsEventEnabled(EVENT_HORDE_BIDDER))
        events.ScheduleEvent(EVENT_HORDE_BIDDER,
            GetEventDelay(EVENT_HORDE_BIDDER) + GetInitialEventStagger(EVENT_HORDE_BIDDER));

    if (IsEventEnabled(EVENT_NEUTRAL_BIDDER))
        events.ScheduleEvent(EVENT_NEUTRAL_BIDDER,
            GetEventDelay(EVENT_NEUTRAL_BIDDER) + GetInitialEventStagger(EVENT_NEUTRAL_BIDDER));

    if (IsEventEnabled(EVENT_ALLIANCE_SELLER))
        events.ScheduleEvent(EVENT_ALLIANCE_SELLER,
            GetEventDelay(EVENT_ALLIANCE_SELLER) + GetInitialEventStagger(EVENT_ALLIANCE_SELLER));

    if (IsEventEnabled(EVENT_HORDE_SELLER))
        events.ScheduleEvent(EVENT_HORDE_SELLER,
            GetEventDelay(EVENT_HORDE_SELLER) + GetInitialEventStagger(EVENT_HORDE_SELLER));

    if (IsEventEnabled(EVENT_NEUTRAL_SELLER))
        events.ScheduleEvent(EVENT_NEUTRAL_SELLER,
            GetEventDelay(EVENT_NEUTRAL_SELLER) + GetInitialEventStagger(EVENT_NEUTRAL_SELLER));
}

void AuctionatorEvents::ExecuteEvents()
{
    // Run at most one due job per world update. The world hook is frequent, so
    // catch-up remains prompt without combining multiple house bursts in one tick.
    uint32 const currentEvent = events.ExecuteEvent();
    if (currentEvent == 0)
        return;

    try
    {
        if (!IsEventEnabled(currentEvent))
        {
            logDebug(std::string("Skipping disabled event ") + GetEventName(currentEvent));
            return;
        }

        switch (currentEvent)
        {
            case EVENT_ALLIANCE_BIDDER:
                EventAllianceBidder();
                break;
            case EVENT_HORDE_BIDDER:
                EventHordeBidder();
                break;
            case EVENT_NEUTRAL_BIDDER:
                EventNeutralBidder();
                break;
            case EVENT_ALLIANCE_SELLER:
                EventAllianceSeller();
                break;
            case EVENT_HORDE_SELLER:
                EventHordeSeller();
                break;
            case EVENT_NEUTRAL_SELLER:
                EventNeutralSeller();
                break;
            default:
                logError("Unknown event id: " + std::to_string(currentEvent));
                break;
        }

        if (IsEventEnabled(currentEvent))
            events.ScheduleEvent(currentEvent, GetEventDelay(currentEvent));
    }
    catch (std::exception const& e)
    {
        logError(std::string("Issue calling handler for ") + GetEventName(currentEvent) + ": " + e.what());
    }
}

void AuctionatorEvents::Update(std::chrono::milliseconds diff)
{
    events.Update(diff);
    ExecuteEvents();
}

void AuctionatorEvents::Update(uint32 deltaMinutes)
{
    Update(std::chrono::duration_cast<std::chrono::milliseconds>(deltaMinutes * 1min));
}

void AuctionatorEvents::SetPlayerGuid(ObjectGuid playerGuid)
{
    auctionatorGuid = playerGuid;
}

void AuctionatorEvents::SetHouses(AuctionatorHouses* auctionatorHouses)
{
    houses = auctionatorHouses;
}

void AuctionatorEvents::EventAllianceBidder()
{
    if (!config || !config->allianceBidder.enabled)
        return;

    AuctionatorBidder bidder(static_cast<uint32>(AuctionHouseId::Alliance), auctionatorGuid, config);
    bidder.SpendSomeCash();
}

void AuctionatorEvents::EventHordeBidder()
{
    if (!config || !config->hordeBidder.enabled)
        return;

    AuctionatorBidder bidder(static_cast<uint32>(AuctionHouseId::Horde), auctionatorGuid, config);
    bidder.SpendSomeCash();
}

void AuctionatorEvents::EventNeutralBidder()
{
    if (!config || !config->neutralBidder.enabled)
        return;

    AuctionatorBidder bidder(static_cast<uint32>(AuctionHouseId::Neutral), auctionatorGuid, config);
    bidder.SpendSomeCash();
}

void AuctionatorEvents::RunSeller(AuctionHouseObject* house, uint32 maxAuctions, char const* houseLabel, uint32 houseId)
{
    if (!config || !house)
        return;

    uint32 const currentAuctions = house->Getcount();
    if (ShouldHardSkipSellerRun(currentAuctions, maxAuctions, houseLabel))
        return;

    uint32 const remainingCapacity = maxAuctions - currentAuctions;
    uint32 const requestedAuctions = std::min<uint32>(config->sellerConfig.auctionsPerRun, remainingCapacity);
    bool const nearFull = IsNearSellerFillThreshold(currentAuctions, maxAuctions);
    bool const deficitOnly = nearFull && config->sellerConfig.categoryAwareFill != 0;

    if (nearFull && !deficitOnly)
    {
        logInfo(std::string(houseLabel) + " seller skipped: near configured fill threshold and category-aware refill is disabled.");
        return;
    }

    if (requestedAuctions == 0)
        return;

    if (config->loggingConfig.cycleSummaryInfo)
    {
        logInfo(Acore::StringFormat(
            "{} seller cycle starting: current={}/{}, requested={}, query_limit={}, skip_pct={}, near_full={}, deficit_only={}",
            houseLabel,
            currentAuctions,
            maxAuctions,
            requestedAuctions,
            std::max<uint32>(config->sellerConfig.queryLimit, requestedAuctions),
            config->sellerConfig.skipIfHouseAtOrAbovePct,
            nearFull ? 1 : 0,
            deficitOnly ? 1 : 0
        ));
    }

    AuctionatorSeller seller(gAuctionator, houseId);
    seller.LetsGetToIt(requestedAuctions, houseId, deficitOnly);
}

void AuctionatorEvents::EventAllianceSeller()
{
    if (!config || !config->allianceSeller.enabled || !houses)
        return;

    RunSeller(houses->AllianceAh, config->allianceSeller.maxAuctions, "Alliance", static_cast<uint32>(AuctionHouseId::Alliance));
}

void AuctionatorEvents::EventHordeSeller()
{
    if (!config || !config->hordeSeller.enabled || !houses)
        return;

    RunSeller(houses->HordeAh, config->hordeSeller.maxAuctions, "Horde", static_cast<uint32>(AuctionHouseId::Horde));
}

void AuctionatorEvents::EventNeutralSeller()
{
    if (!config || !config->neutralSeller.enabled || !houses)
        return;

    RunSeller(houses->NeutralAh, config->neutralSeller.maxAuctions, "Neutral", static_cast<uint32>(AuctionHouseId::Neutral));
}
