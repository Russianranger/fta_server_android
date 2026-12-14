// SPDX-License-Identifier: AGPL-3.0-or-later
#ifndef AZEROTHCORE_REAGENTBANKACCOUNT_H
#define AZEROTHCORE_REAGENTBANKACCOUNT_H

#include "Define.h"

#include <cstdint>

static constexpr uint32 DEFAULT_REAGENT_BANK_ITEMS_PER_PAGE = 12;
// The bundled 3.3.5a addon has fifteen physical list rows. Returning a larger
// server page makes the excess rows unreachable even though they remain stored.
static constexpr uint32 MAX_REAGENT_BANK_ITEMS_PER_PAGE = 15;

extern uint32 g_reagentBankMaxItemsPerPage;
extern bool g_accountWideReagentBank;
extern bool g_reagentBankEnabled;

#endif // AZEROTHCORE_REAGENTBANKACCOUNT_H
