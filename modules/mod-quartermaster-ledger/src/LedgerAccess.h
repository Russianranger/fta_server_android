#ifndef QUARTERMASTER_LEDGER_ACCESS_H
#define QUARTERMASTER_LEDGER_ACCESS_H

#include "Define.h"
#include <memory>
#include <string>

class Creature;
class Player;
struct VendorItem;

namespace LedgerAccess
{
struct Result
{
    bool Allowed = true;
    std::string Requirements;
    std::string Failure;
};

std::unique_ptr<Creature> Merchant(Player* player, uint32 entry);
Result Check(Player* player, Creature* merchant);
std::string ItemConditions(Player* player, uint32 vendor, uint32 item);
std::string ItemRequirements(uint32 vendor, uint32 item);
uint32 Stock(uint32 vendor, VendorItem const* offer);
void RecordStock(uint32 vendor, VendorItem const* offer, uint32 remaining);
uint32 FactionExpansion(uint32 faction, uint32 fallback);
bool HasReputationGate(uint32 vendor);
}

#endif
