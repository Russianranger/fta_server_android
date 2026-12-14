#include "../src/LedgerCatalogue.h"

using LedgerCatalogue::Factions;

// Alurmi's custom Classic enchants retain their requirements but also belong to Keepers of Time.
static_assert(Factions(270, 989, true).Includes(989));
static_assert(Factions(270, 989, true).Includes(270));
static_assert(Factions(529, 989, true).Includes(989));
static_assert(Factions(529, 989, true).RequiredOrVendor == 529);
static_assert(!Factions(270, 989, true).Includes(529));
static_assert(Factions(270, 989, true).Includes(0));

// Normal rewards and ungated quartermaster stock remain discoverable.
static_assert(Factions(989, 989, true).Includes(989));
static_assert(Factions(0, 989, true).Includes(989));

// A city tabard reseller cannot claim every reputation reward for its city.
static_assert(!Factions(989, 72, false).Includes(72));
static_assert(Factions(989, 72, false).Includes(989));
static_assert(Factions(989, 0, true).Includes(989));
