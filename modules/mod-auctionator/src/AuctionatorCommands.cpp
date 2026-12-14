
#include <algorithm>
#include <array>
#include <iostream>
#include <string>
#include "ScriptMgr.h"
#include "Chat.h"
#include "Auctionator.h"
#include "AuctionatorConfig.h"

using namespace Acore::ChatCommands;

class AuctionatorCommands : public CommandScript
{
public:
    AuctionatorCommands() : CommandScript("AuctionatorCommandScript")
    {
    }

private:
    static bool HandleCommandOptionsNew(ChatHandler* handler, const std::vector<std::string>& args)
    {
        std::string command;
        if (!args.empty())
        {
            command = args[0];
        }
        else
        {
            command = "help";
        }

        std::vector<std::string> commandParams;
        for (size_t i = 1; i < args.size(); ++i)
        {
            commandParams.push_back(args[i]);
        }

        if (command.empty())
        {
            return true;
        }

        gAuctionator->logDebug("Executing command: " + command);

        if (command == "add")
        {
            gAuctionator->logInfo("Adding new Item for GM");
            if (commandParams.size() >= 3)
            {
                uint32 auctionHouseId = std::stoi(commandParams[0]);
                uint32 itemId = std::stoi(commandParams[1]);
                uint32 price = std::stoi(commandParams[2]);
                AddItemForBuyout(auctionHouseId, itemId, price, gAuctionator);
            }
            else
            {
                // Handle invalid command arguments
            }
        }
        else if (command == "auctionspercycle")

        {
            std::vector<const char*> commandParamsArray;
            for (const std::string& param : commandParams)
            {
                commandParamsArray.push_back(param.c_str());
            }
            CommandAuctionsPerCycle(commandParamsArray.data(), handler, gAuctionator);
        }
        else if (command == "bidonown")

        {
            std::vector<const char*> commandParamsArray;
            for (const std::string& param : commandParams)
            {
                commandParamsArray.push_back(param.c_str());
            }
            CommandBidOnOwn(commandParamsArray.data(), handler, gAuctionator);
        }
        else if (command == "bidspercycle")
        {
            std::vector<const char*> commandParamsArray;
            for (const std::string& param : commandParams)
            {
                commandParamsArray.push_back(param.c_str());
            }
            CommandBidsPerCycle(commandParamsArray.data(), handler, gAuctionator);
        }
        else if (command == "disable")
        {
            std::vector<const char*> commandParamsArray;
            for (const std::string& param : commandParams)
            {
                commandParamsArray.push_back(param.c_str());
            }
            CommandDisableSeller(commandParamsArray.data(), handler, gAuctionator);
        }
        else if (command == "enable")
        {
            std::vector<const char*> commandParamsArray;
            for (const std::string& param : commandParams)
            {
                commandParamsArray.push_back(param.c_str());
            }
            CommandEnableSeller(commandParamsArray.data(), handler, gAuctionator);
        }
        else if (command == "expireall")
        {
            std::vector<const char*> commandParamsArray;
            for (const std::string& param : commandParams)
            {
                commandParamsArray.push_back(param.c_str());
            }
            CommandExpireAll(commandParamsArray.data(), handler, gAuctionator);
        }
        else if (command == "multiplier")
        {
            std::vector<const char*> commandParamsArray;
            for (const std::string& param : commandParams)
            {
                commandParamsArray.push_back(param.c_str());
            }
            CommandSetMultiplier(commandParamsArray.data(), handler, gAuctionator);
        }
        else if (command == "status")
        {
            ShowStatus(handler, gAuctionator);
        }
        else if (command == "reloadorigins")
        {
            CommandReloadOrigins(handler, gAuctionator);
        }
        else if (command == "help")
        {
            ShowHelp(handler);
            return true;
        }

        return true;
    }

    ChatCommandTable GetCommands() const override
    {
        static ChatCommandTable commandTableBase =
        {
            { "auctionator", HandleCommandOptionsNew, SEC_GAMEMASTER, Console::Yes }
        };

        return commandTableBase;
    }

    static bool HandleCommandOptions(ChatHandler* handler, const char* args)
    {
        const char* command = strtok((char*)args, " ");

        if (!command)
        {
            command = "help";
        }

        const char* param1 = strtok(NULL, " ");
        const char* param2 = strtok(NULL, " ");
        const char* param3 = strtok(NULL, " ");
        const char* param4 = strtok(NULL, " ");

        // Create an array of const char* items
        const char* commandParams[] = { param1, param2, param3, param4 };

        if (strlen(command) == 0) {
            return true;
        }

        std::string commandString(command);

        gAuctionator->logDebug("Executing command: " + commandString);

        if (commandString.compare("add") == 0) {
            gAuctionator->logInfo("Adding new Item for GM");
            uint32 auctionHouseId = std::stoi(param1);
            uint32 itemId = std::stoi(param2);
            uint32 price = std::stoi(param3);
            AddItemForBuyout(auctionHouseId, itemId, price, gAuctionator);
        }
        else if (commandString == "auctionspercycle") {
            CommandAuctionsPerCycle(commandParams, handler, gAuctionator);
        }
        else if (commandString == "bidonown") {
            CommandBidOnOwn(commandParams, handler, gAuctionator);
        }
        else if (commandString == "bidspercycle") {
            CommandBidsPerCycle(commandParams, handler, gAuctionator);
        }
        else if (commandString == "disable") {
            CommandDisableSeller(commandParams, handler, gAuctionator);
        }
        else if (commandString == "enable") {
            CommandEnableSeller(commandParams, handler, gAuctionator);
        }
        else if (commandString == "expireall") {
            CommandExpireAll(commandParams, handler, gAuctionator);
        }
        else if (commandString == "multiplier") {
            CommandSetMultiplier(commandParams, handler, gAuctionator);
        }
        else if (commandString == "status") {
            ShowStatus(handler, gAuctionator);
        }
        else if (commandString == "reloadorigins") {
            CommandReloadOrigins(handler, gAuctionator);
        }
        else if (commandString == "help") {
            ShowHelp(handler);
            return true;
        }


        return true;
    }

    static void AddItemForBuyout(uint32 auctionHouseId, uint32 itemId, uint32 price, Auctionator* auctionator)
    {
        AuctionatorItem newItem;
        newItem.houseId = auctionHouseId;
        newItem.itemId = itemId;
        newItem.buyout = price;

        auctionator->CreateAuction(newItem, auctionHouseId);
    }

    static void ShowHelp(ChatHandler* handler)
    {
        std::string helpString(R"(
Auctionator Help:
add ...
auctionspercycle ...
bidonown ...
bidspercycle ...
disable ...
enable ...
expireall ...
multiplier ...
reloadorigins
status
help
            )");
        handler->SendSysMessage(helpString);
    }

    static void ShowStatus(ChatHandler* handler, Auctionator* auctionator)
    {
        auto const GetFillPct = [](uint32 currentCount, uint32 maxAuctions) -> uint32
        {
            if (maxAuctions == 0)
                return 0;

            return static_cast<uint32>((static_cast<uint64>(currentCount) * 100u) / maxAuctions);
        };

        auto const GetSkipThresholdCount = [](uint32 maxAuctions, uint32 skipPct) -> uint32
        {
            if (maxAuctions == 0 || skipPct == 0)
                return 0;

            return static_cast<uint32>(std::min<uint64>(
                (static_cast<uint64>(maxAuctions) * std::min<uint32>(skipPct, 100u) + 99u) / 100u,
                maxAuctions
            ));
        };

        auto const GetAuctionOriginCounts = [auctionator](AuctionHouseObject* house)
        {
            std::array<uint32, AUCTIONATOR_ITEM_ORIGIN_BUCKET_COUNT + 1> counts{};
            if (!house)
                return counts;

            for (auto itr = house->GetAuctionsBegin(); itr != house->GetAuctionsEnd(); ++itr)
            {
                AuctionEntry const* auction = itr->second;
                if (!auction)
                    continue;

                AuctionatorItemOrigin const origin = auctionator->ResolveItemOrigin(auction->item_template);
                uint32 const rawOrigin = static_cast<uint32>(origin);
                if (rawOrigin < AUCTIONATOR_ITEM_ORIGIN_BUCKET_COUNT)
                    ++counts[rawOrigin];
                else
                    ++counts[AUCTIONATOR_ITEM_ORIGIN_BUCKET_COUNT];
            }

            return counts;
        };

        auto const FormatOriginCounts = [](std::array<uint32, AUCTIONATOR_ITEM_ORIGIN_BUCKET_COUNT + 1> const& counts)
        {
            return std::string("Vanilla=") + std::to_string(counts[0])
                + ", TBC=" + std::to_string(counts[1])
                + ", WotLK=" + std::to_string(counts[2])
                + ", Custom=" + std::to_string(counts[3])
                + ", Unknown=" + std::to_string(counts[4]);
        };

        std::string statusString = "[Auctionator] Status:\n\n";

        statusString += " Enabled: " + std::to_string(auctionator->config->isEnabled) + "\n\n";
        statusString += " Bid on Own: " + std::to_string(auctionator->config->bidOnOwn) + "\n";
        statusString += " CharacterGuid: " + std::to_string(auctionator->config->characterGuid) + "\n";
        statusString += " Seller Skip Threshold Pct: " + std::to_string(auctionator->config->sellerConfig.skipIfHouseAtOrAbovePct) + "\n";
        statusString += " Logging Cycle Summaries: " + std::to_string(auctionator->config->loggingConfig.cycleSummaryInfo) + "\n";
        statusString += " Logging Item Actions: " + std::to_string(auctionator->config->loggingConfig.itemActionInfo) + "\n";

        statusString += " Item Origin Manifest:\n";
        statusString += "    Enabled: " + std::to_string(auctionator->config->itemOriginConfig.useManifest) + "\n";
        statusString += "    Required: " + std::to_string(auctionator->config->itemOriginConfig.requireManifest) + "\n";
        statusString += "    Minimum Rows: " + std::to_string(auctionator->config->itemOriginConfig.minimumRows) + "\n";
        statusString += "    Available: " + std::to_string(auctionator->IsItemOriginManifestAvailable()) + "\n";
        statusString += "    Missing Items Are Custom: " + std::to_string(auctionator->config->itemOriginConfig.missingItemsAreCustom) + "\n";
        statusString += "    Vanilla Rows: " + std::to_string(auctionator->GetManifestOriginCount(AuctionatorItemOrigin::Vanilla)) + "\n";
        statusString += "    TBC Rows: " + std::to_string(auctionator->GetManifestOriginCount(AuctionatorItemOrigin::TBC)) + "\n";
        statusString += "    WotLK Rows: " + std::to_string(auctionator->GetManifestOriginCount(AuctionatorItemOrigin::WotLK)) + "\n";
        statusString += "    Explicit Custom Rows: " + std::to_string(auctionator->GetManifestOriginCount(AuctionatorItemOrigin::Custom)) + "\n";
        statusString += "    item_template Rows Missing From Manifest: " + std::to_string(auctionator->GetMissingManifestItemCount()) + "\n";
        statusString += "    Bidder Respects Expansion Exclusions: " + std::to_string(auctionator->config->itemOriginConfig.bidderRespectExpansionExclusions) + "\n";
        statusString += "    Expansion-Aware Category Fill: " + std::to_string(auctionator->config->itemOriginConfig.expansionAwareCategoryFill) + "\n";
        statusString += "    Seller Weights [Vanilla/TBC/WotLK/Custom]: "
            + std::to_string(auctionator->config->itemOriginConfig.vanillaSellerWeight) + "/"
            + std::to_string(auctionator->config->itemOriginConfig.tbcSellerWeight) + "/"
            + std::to_string(auctionator->config->itemOriginConfig.wotlkSellerWeight) + "/"
            + std::to_string(auctionator->config->itemOriginConfig.customSellerWeight) + "\n";
        statusString += "    Excluded [Vanilla/TBC/WotLK/Custom]: "
            + std::to_string(auctionator->config->sellerConfig.excludeVanillaItems) + "/"
            + std::to_string(auctionator->config->sellerConfig.excludeTBCItems) + "/"
            + std::to_string(auctionator->config->sellerConfig.excludeWotLKItems) + "/"
            + std::to_string(auctionator->config->sellerConfig.excludeCustomItems) + "\n";

        AuctionHouseObject* const hordeHouse = auctionator->GetAuctionHouse((uint32)AuctionHouseId::Horde);
        AuctionHouseObject* const allianceHouse = auctionator->GetAuctionHouse((uint32)AuctionHouseId::Alliance);
        AuctionHouseObject* const neutralHouse = auctionator->GetAuctionHouse((uint32)AuctionHouseId::Neutral);

        uint32 const hordeAuctions = hordeHouse ? hordeHouse->Getcount() : 0u;
        uint32 const allianceAuctions = allianceHouse ? allianceHouse->Getcount() : 0u;
        uint32 const neutralAuctions = neutralHouse ? neutralHouse->Getcount() : 0u;

        auto const hordeOriginCounts = GetAuctionOriginCounts(hordeHouse);
        auto const allianceOriginCounts = GetAuctionOriginCounts(allianceHouse);
        auto const neutralOriginCounts = GetAuctionOriginCounts(neutralHouse);

        statusString += " Horde:\n";
        statusString += "    Seller Enabled: " + std::to_string(auctionator->config->hordeSeller.enabled) + "\n";
        statusString += "        Max Auctions: " + std::to_string(auctionator->config->hordeSeller.maxAuctions) + "\n";
        statusString += "        Cycle Time: " + std::to_string(auctionator->config->hordeSeller.cycleMinutes) + "\n";
        statusString += "        Price Multiplier: " + std::to_string(auctionator->config->hordeSeller.priceMultiplier) + "\n";
        statusString += "        Auctions: " + std::to_string(hordeAuctions) + "\n";
        statusString += "        Origins: " + FormatOriginCounts(hordeOriginCounts) + "\n";
        statusString += "        Fill Pct: " + std::to_string(GetFillPct(hordeAuctions, auctionator->config->hordeSeller.maxAuctions)) + "\n";
        statusString += "        Skip At Count: " + std::to_string(GetSkipThresholdCount(
            auctionator->config->hordeSeller.maxAuctions,
            auctionator->config->sellerConfig.skipIfHouseAtOrAbovePct)) + "\n";
        statusString += "    Bidder Enabled: " + std::to_string(auctionator->config->hordeBidder.enabled) + "\n";
        statusString += "        Cycle Time: " + std::to_string(auctionator->config->hordeBidder.cycleMinutes) + "\n";
        statusString += "        Per Cycle: " + std::to_string(auctionator->config->hordeBidder.maxPerCycle) + "\n";

        statusString += " Alliance:\n";
        statusString += "    Seller Enabled: " + std::to_string(auctionator->config->allianceSeller.enabled) + "\n";
        statusString += "        Max Auctions: " + std::to_string(auctionator->config->allianceSeller.maxAuctions) + "\n";
        statusString += "        Cycle Time: " + std::to_string(auctionator->config->allianceSeller.cycleMinutes) + "\n";
        statusString += "        Price Multiplier: " + std::to_string(auctionator->config->allianceSeller.priceMultiplier) + "\n";
        statusString += "        Auctions: " + std::to_string(allianceAuctions) + "\n";
        statusString += "        Origins: " + FormatOriginCounts(allianceOriginCounts) + "\n";
        statusString += "        Fill Pct: " + std::to_string(GetFillPct(allianceAuctions, auctionator->config->allianceSeller.maxAuctions)) + "\n";
        statusString += "        Skip At Count: " + std::to_string(GetSkipThresholdCount(
            auctionator->config->allianceSeller.maxAuctions,
            auctionator->config->sellerConfig.skipIfHouseAtOrAbovePct)) + "\n";
        statusString += "    Bidder Enabled: " + std::to_string(auctionator->config->allianceBidder.enabled) + "\n";
        statusString += "        Cycle Time: " + std::to_string(auctionator->config->allianceBidder.cycleMinutes) + "\n";
        statusString += "        Per Cycle: " + std::to_string(auctionator->config->allianceBidder.maxPerCycle) + "\n";

        statusString += " Neutral:\n";
        statusString += "    Seller Enabled: " + std::to_string(auctionator->config->neutralSeller.enabled) + "\n";
        statusString += "        Max Auctions: " + std::to_string(auctionator->config->neutralSeller.maxAuctions) + "\n";
        statusString += "        Cycle Time: " + std::to_string(auctionator->config->neutralSeller.cycleMinutes) + "\n";
        statusString += "        Price Multiplier: " + std::to_string(auctionator->config->neutralSeller.priceMultiplier) + "\n";
        statusString += "        Auctions: " + std::to_string(neutralAuctions) + "\n";
        statusString += "        Origins: " + FormatOriginCounts(neutralOriginCounts) + "\n";
        statusString += "        Fill Pct: " + std::to_string(GetFillPct(neutralAuctions, auctionator->config->neutralSeller.maxAuctions)) + "\n";
        statusString += "        Skip At Count: " + std::to_string(GetSkipThresholdCount(
            auctionator->config->neutralSeller.maxAuctions,
            auctionator->config->sellerConfig.skipIfHouseAtOrAbovePct)) + "\n";
        statusString += "    Bidder Enabled: " + std::to_string(auctionator->config->neutralBidder.enabled) + "\n";
        statusString += "        Cycle Time: " + std::to_string(auctionator->config->neutralBidder.cycleMinutes) + "\n";
        statusString += "        Per Cycle: " + std::to_string(auctionator->config->neutralBidder.maxPerCycle) + "\n";

        statusString += " Seller Multipliers:\n";
        statusString += "    Poor: " + std::to_string(auctionator->config->sellerMultipliers.poor) + "\n";
        statusString += "    Normal: " + std::to_string(auctionator->config->sellerMultipliers.normal) + "\n";
        statusString += "    Uncommon: " + std::to_string(auctionator->config->sellerMultipliers.uncommon) + "\n";
        statusString += "    Rare: " + std::to_string(auctionator->config->sellerMultipliers.rare) + "\n";
        statusString += "    Epic: " + std::to_string(auctionator->config->sellerMultipliers.epic) + "\n";
        statusString += "    Legendary: " + std::to_string(auctionator->config->sellerMultipliers.legendary) + "\n";

        statusString += " Bidder Multipliers:\n";
        statusString += "    Poor: " + std::to_string(auctionator->config->bidderMultipliers.poor) + "\n";
        statusString += "    Normal: " + std::to_string(auctionator->config->bidderMultipliers.normal) + "\n";
        statusString += "    Uncommon: " + std::to_string(auctionator->config->bidderMultipliers.uncommon) + "\n";
        statusString += "    Rare: " + std::to_string(auctionator->config->bidderMultipliers.rare) + "\n";
        statusString += "    Epic: " + std::to_string(auctionator->config->bidderMultipliers.epic) + "\n";
        statusString += "    Legendary: " + std::to_string(auctionator->config->bidderMultipliers.legendary) + "\n";

        statusString += " Seller Config:\n";
        statusString += "    Auctions Per Run: " + std::to_string(auctionator->config->sellerConfig.auctionsPerRun) + "\n";
        statusString += "    Query Limit: " + std::to_string(auctionator->config->sellerConfig.queryLimit) + "\n";
        statusString += "    Default Price: " + std::to_string(auctionator->config->sellerConfig.defaultPrice) + "\n";
        statusString += "    Skip If House At Or Above Pct: " + std::to_string(auctionator->config->sellerConfig.skipIfHouseAtOrAbovePct) + "\n";
        statusString += "    Auction Start Bid Pct: " + std::to_string(auctionator->config->sellerConfig.auctionStartBidPct) + "\n";
        statusString += "    Max Item Entry: " + std::to_string(auctionator->config->sellerConfig.maxItemEntry) + "\n";
        statusString += "    Category Aware Fill: " + std::to_string(auctionator->config->sellerConfig.categoryAwareFill) + "\n";
        statusString += "    Category Refill Threshold: " + std::to_string(auctionator->config->sellerConfig.categoryRefillThreshold) + "\n";
        statusString += "    Max Duplicate Auctions Per Item: " + std::to_string(auctionator->config->sellerConfig.maxDuplicateAuctionsPerItem) + "\n";
        statusString += "    Max Duplicate Auctions Per Commodity: " + std::to_string(auctionator->config->sellerConfig.maxDuplicateAuctionsPerCommodity) + "\n";
        statusString += "    Bidder Candidate Limit Multiplier: " + std::to_string(auctionator->config->sellerConfig.bidderCandidateLimitMultiplier) + "\n";
        statusString += "    Bidder Candidate Minimum Limit: " + std::to_string(auctionator->config->sellerConfig.bidderCandidateMinimumLimit) + "\n";
        statusString += "    Bidder Prioritize Market Price Auctions: " + std::to_string(auctionator->config->sellerConfig.bidderPrioritizeMarketPriceAuctions) + "\n";
        statusString += "    Bidder Market Price Padding: " + std::to_string(auctionator->config->sellerConfig.bidderMarketPricePadding) + "\n";
        statusString += "    Include Glyphs With Expansion Filters: " + std::to_string(auctionator->config->sellerConfig.includeGlyphsWithExpansionFilters) + "\n";

        handler->SendSysMessage(statusString);
    }

    static bool CommandReloadOrigins(ChatHandler* handler, Auctionator* auctionator)
    {
        bool const loaded = auctionator->ReloadItemOriginManifest();
        if (loaded)
        {
            handler->SendSysMessage("[Auctionator] item_origin_manifest reloaded successfully.");
            ShowStatus(handler, auctionator);
        }
        else
        {
            handler->SendSysMessage("[Auctionator] item_origin_manifest reload failed. Check the world database and auctionator log.");
        }

        return true;
    }

    static bool CommandExpireAll(const char** params, ChatHandler* handler, Auctionator* auctionator)
    {
        if (!params[0]) {
            handler->SendSysMessage("[Auctionator] expireall: No Auction House Specified!");
            auctionator->logInfo("expireall: No Auction House Specified!");
            return true;
        }
        uint32 houseId = std::stoi(params[0]);

        handler->SendSysMessage("[Auctionator] Expiring all Auctions for house: "
            + std::to_string(houseId));
        auctionator->logInfo("expireall: Expiring all auctions for house: "
            + std::to_string(houseId));

        auctionator->ExpireAllAuctions(houseId);

        auctionator->logInfo("expireall: All auctions expired for house: "
            + std::to_string(houseId));

        return true;
    }

    static bool CommandEnableSeller(const char** params, ChatHandler* handler, Auctionator* auctionator)
    {
        if (!params[0]) {
            handler->SendSysMessage("[Auctionator] enable: No Auction House Specified! [hordeseller, allianceseller, neutralseller, hordebidder, alliancebidder, neutralbidder, all]");
            auctionator->logInfo("enable: No Auction House Specified!");
            return true;
        }

        std::string toEnable(params[0]);
        bool changed = false;

        if (toEnable == "hordeseller") {
            auctionator->config->hordeSeller.enabled = 1;
            auctionator->logInfo("Horde seller enabled");
            changed = true;
        }
        else if (toEnable == "allianceseller") {
            auctionator->config->allianceSeller.enabled = 1;
            auctionator->logInfo("Alliance seller enabled");
            changed = true;
        }
        else if (toEnable == "neutralseller") {
            auctionator->config->neutralSeller.enabled = 1;
            auctionator->logInfo("Neutral seller enabled");
            changed = true;
        }
        else if (toEnable == "all") {
            auctionator->config->hordeSeller.enabled = 1;
            auctionator->config->allianceSeller.enabled = 1;
            auctionator->config->neutralSeller.enabled = 1;
            auctionator->config->hordeBidder.enabled = 1;
            auctionator->config->allianceBidder.enabled = 1;
            auctionator->config->neutralBidder.enabled = 1;
            auctionator->logInfo("All Auctionator sellers and bidders enabled");
            changed = true;
        }
        else if (toEnable == "hordebidder") {
            auctionator->config->hordeBidder.enabled = 1;
            auctionator->logInfo("Horde bidder enabled");
            changed = true;
        }
        else if (toEnable == "alliancebidder") {
            auctionator->config->allianceBidder.enabled = 1;
            auctionator->logInfo("Alliance bidder enabled");
            changed = true;
        }
        else if (toEnable == "neutralbidder") {
            auctionator->config->neutralBidder.enabled = 1;
            auctionator->logInfo("Neutral bidder enabled");
            changed = true;
        }
        else {
            handler->SendSysMessage("[Auctionator] enable: Unknown target. Use hordeseller, allianceseller, neutralseller, hordebidder, alliancebidder, neutralbidder, or all.");
        }

        if (changed)
        {
            auctionator->RebuildEventSchedule();
            handler->SendSysMessage("[Auctionator] Runtime schedule rebuilt.");
        }

        return true;
    }

    static bool CommandDisableSeller(const char** params, ChatHandler* handler, Auctionator* auctionator)
    {
        if (!params[0]) {
            handler->SendSysMessage("[Auctionator] disable: No Auction House Specified! [hordeseller, allianceseller, neutralseller, hordebidder, alliancebidder, neutralbidder, all]");
            auctionator->logInfo("disable: No Auction House Specified!");
            return true;
        }

        std::string toDisable(params[0]);
        bool changed = false;

        if (toDisable == "hordeseller") {
            auctionator->config->hordeSeller.enabled = 0;
            auctionator->logInfo("Horde seller disabled");
            changed = true;
        }
        else if (toDisable == "allianceseller") {
            auctionator->config->allianceSeller.enabled = 0;
            auctionator->logInfo("Alliance seller disabled");
            changed = true;
        }
        else if (toDisable == "neutralseller") {
            auctionator->config->neutralSeller.enabled = 0;
            auctionator->logInfo("Neutral seller disabled");
            changed = true;
        }
        else if (toDisable == "all") {
            auctionator->config->hordeSeller.enabled = 0;
            auctionator->config->allianceSeller.enabled = 0;
            auctionator->config->neutralSeller.enabled = 0;
            auctionator->config->hordeBidder.enabled = 0;
            auctionator->config->allianceBidder.enabled = 0;
            auctionator->config->neutralBidder.enabled = 0;
            auctionator->logInfo("All Auctionator sellers and bidders disabled");
            changed = true;
        }
        else if (toDisable == "hordebidder") {
            auctionator->config->hordeBidder.enabled = 0;
            auctionator->logInfo("Horde bidder disabled");
            changed = true;
        }
        else if (toDisable == "alliancebidder") {
            auctionator->config->allianceBidder.enabled = 0;
            auctionator->logInfo("Alliance bidder disabled");
            changed = true;
        }
        else if (toDisable == "neutralbidder") {
            auctionator->config->neutralBidder.enabled = 0;
            auctionator->logInfo("Neutral bidder disabled");
            changed = true;
        }
        else {
            handler->SendSysMessage("[Auctionator] disable: Unknown target. Use hordeseller, allianceseller, neutralseller, hordebidder, alliancebidder, neutralbidder, or all.");
        }

        if (changed)
        {
            auctionator->RebuildEventSchedule();
            handler->SendSysMessage("[Auctionator] Runtime schedule rebuilt.");
        }

        return true;
    }

    static bool CommandSetMultiplier(const char** params, ChatHandler* handler, Auctionator* auctionator)
    {
        if (!params[0]) {
            handler->SendSysMessage("[Auctionator] multiplier: No type specified! [seller, bidder]");
            auctionator->logInfo("multiplier: No type specified");
        }

        if (!params[1]) {
            handler->SendSysMessage("[Auctionator] multiplier: No quality specified! [poor, normal, uncommon, rare, epic, legendary]");
            auctionator->logInfo("multiplier: No quality specified");
        }

        if (!params[2]) {
            handler->SendSysMessage("[Auctionator] multiplier: No multiplier specified!");
            auctionator->logInfo("multiplier: No multiplier specified Specified!");
        }

        if (!params[0] || !params[1] || !params[2]) {
            handler->SendSysMessage("[Auctionator] multiplier: Invalid parameters!");
            return true;
        }

        std::string type(params[0]);
        std::string quality(params[1]);

        float newMultiplier = 1.0f;
        try
        {
            newMultiplier = std::stof(params[2]);
        }
        catch (...)
        {
            handler->SendSysMessage("[Auctionator] multiplier: Invalid multiplier. Use a number like 1, 0.75, or 1.25.");
            return true;
        }

        AuctionatorPriceMultiplierConfig* multipliers;

        if (type == "seller") {
            multipliers = &auctionator->config->sellerMultipliers;
        }
        else if (type == "bidder") {
            multipliers = &auctionator->config->bidderMultipliers;
        }
        else {
            handler->SendSysMessage("[Auctionator] multiplier: Invalid type! [seller, bidder]");
            return true;
        }

        bool success = false;

        if (quality == "poor") {
            multipliers->poor = newMultiplier;
            success = true;
        }
        else if (quality == "normal") {
            multipliers->normal = newMultiplier;
            success = true;
        }
        else if (quality == "uncommon") {
            multipliers->uncommon = newMultiplier;
            success = true;
        }
        else if (quality == "rare") {
            multipliers->rare = newMultiplier;
            success = true;
        }
        else if (quality == "epic") {
            multipliers->epic = newMultiplier;
            success = true;
        }
        else if (quality == "legendary") {
            multipliers->legendary = newMultiplier;
            success = true;
        }

        if (success) {
            handler->SendSysMessage("[Auctionator] " + type +
                " multiplier: " + quality + " quality multiplier set to "
                + std::to_string(newMultiplier));
        }
        else {
            handler->SendSysMessage("[Auctionator] unable to set multiplier");
        }

        return true;
    }

    static bool CommandBidOnOwn(const char** params, ChatHandler* handler, Auctionator* auctionator)
    {
        if (!params[0]) {
            handler->SendSysMessage("[Auctionator] bitonown: Need to specify 1 (on) or 0 (off).");
            return true;
        }

        uint32 bidOnOwn = std::stoi(params[0]);

        if (bidOnOwn == 1) {
            auctionator->config->bidOnOwn = 1;
            handler->SendSysMessage("[Auctionator] bidonown: Bid on own enabled.");
        }
        else if (bidOnOwn == 0) {
            auctionator->config->bidOnOwn = 0;
            handler->SendSysMessage("[Auctionator] bidonown: Bid on own disabled.");
        }

        return true;
    }

    static bool CommandBidsPerCycle(const char** params, ChatHandler* handler, Auctionator* auctionator)
    {
        if (!params[0]) {
            handler->SendSysMessage("[Auctionator] bidspercycle: Need to specify number of items to bid on.");
            return true;
        }

        uint32 bidsPerCycle = std::stoi(params[0]);

        auctionator->config->allianceBidder.maxPerCycle = bidsPerCycle;
        auctionator->config->hordeBidder.maxPerCycle = bidsPerCycle;
        auctionator->config->neutralBidder.maxPerCycle = bidsPerCycle;

        handler->SendSysMessage("[Auctionator] bidspercycle: Set bids per cycle to " + std::to_string(bidsPerCycle));

        return true;
    }

    static bool CommandAuctionsPerCycle(const char** params, ChatHandler* handler, Auctionator* auctionator)
    {
        if (!params[0]) {
            handler->SendSysMessage("[Auctionator] auctionspercycle: Need to specify a number.");
            return true;
        }

        uint32 auctionsPerCycle = std::stoi(params[0]);
        auctionator->config->sellerConfig.auctionsPerRun = auctionsPerCycle;
        handler->SendSysMessage("[Auctionator] auctionspercycle: Set auctions per cycle to "
            + std::to_string(auctionsPerCycle));

        return true;
    }
};

void AddAuctionatorCommands()
{
    new AuctionatorCommands();
}
