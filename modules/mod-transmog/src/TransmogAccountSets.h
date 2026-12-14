#ifndef TRANSMOG_ACCOUNT_SETS_H
#define TRANSMOG_ACCOUNT_SETS_H

#include <string_view>

class Player;

// Returns true only for commands owned by the account-set protocol.
bool HandleTransmogAccountSets(Player* player, std::string_view payload);

#endif
