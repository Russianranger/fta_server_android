#ifndef DBM_FTA_BRIDGE_H
#define DBM_FTA_BRIDGE_H

#include "Define.h"

#include <cstddef>
#include <string>

class Player;

namespace DBMFTABridge
{
    void LoadConfig();
    std::size_t GetPayloadCount();
    bool IsEnabled();
    bool IsDebugEnabled();
    bool GetSendOnLogin();
    bool GetSendOnMapChanged();
    bool GetSendLeotheras();
    bool GetSendVashj();
    bool GetSendMalacrass();
    bool GetSendNefarian();
    bool GetSendSkeram();
    bool GetSendBlackMorass();
    bool GetSendPathaleon();
    uint32 GetMaxMessagesPerPlayerPerMinute();
    std::string const& GetPrefix();
    std::string GetPayloadTypeSummary();
    bool SendPayloadToPlayer(Player* player, std::string const& payload);
    std::size_t SendManifestToPlayer(Player* player, bool allMaps, char const* reason);
}

#endif // DBM_FTA_BRIDGE_H
