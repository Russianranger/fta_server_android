#ifndef AUCTIONATORBASE_H
#define AUCTIONATORBASE_H

#include "Log.h"

#include <string>

class AuctionatorBase
{
private:
    std::string logPrefix = "[Auctionator] ";

public:
    void logDebug(std::string const& message) const
    {
        LOG_DEBUG("auctionator", logPrefix + message);
    }

    void logError(std::string const& message) const
    {
        LOG_ERROR("auctionator", logPrefix + message);
    }

    void logInfo(std::string const& message) const
    {
        LOG_INFO("auctionator", logPrefix + message);
    }

    void logTrace(std::string const& message) const
    {
        LOG_TRACE("auctionator", logPrefix + message);
    }

    void SetLogPrefix(std::string const& prefix)
    {
        logPrefix = prefix;
    }
};

#endif
