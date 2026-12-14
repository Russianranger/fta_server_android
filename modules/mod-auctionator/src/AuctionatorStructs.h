#include "AuctionHouseMgr.h"

#ifndef AUCTIONATOR_STRUCTS_H
#define AUCTIONATOR_STRUCTS_H

enum class AuctionatorItemOrigin : uint8
{
    Vanilla = 0,
    TBC = 1,
    WotLK = 2,
    Custom = 3,
    Unknown = 255
};

constexpr uint32 AUCTIONATOR_ITEM_ORIGIN_BUCKET_COUNT = 4;

struct AuctionatorEntries
{
    AuctionHouseEntry const* HordeAhEntry;
    AuctionHouseEntry const* AllianceAhEntry;
    AuctionHouseEntry const* NeutralAhEntry;
};

struct AuctionatorHouses
{
    AuctionHouseObject* HordeAh;
    AuctionHouseObject* AllianceAh;
    AuctionHouseObject* NeutralAh;
};

#endif
