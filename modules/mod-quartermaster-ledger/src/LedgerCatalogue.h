#ifndef QUARTERMASTER_LEDGER_CATALOGUE_H
#define QUARTERMASTER_LEDGER_CATALOGUE_H

#include <cstdint>

namespace LedgerCatalogue
{
struct FactionMembership
{
    std::uint32_t RequiredOrVendor;
    std::uint32_t Quartermaster;

    constexpr bool Includes(std::uint32_t filter) const
    {
        return !filter || filter == RequiredOrVendor || filter == Quartermaster;
    }
};

// An item's purchase reputation and its quartermaster's faction need not match.
// Broad resellers must not add their entire stock to their home city's rewards.
constexpr FactionMembership Factions(std::uint32_t required, std::uint32_t vendor, bool dedicated)
{
    return {required ? required : vendor, dedicated ? vendor : 0};
}
}

#endif
