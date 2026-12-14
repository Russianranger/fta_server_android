#include "TransmogEyeHalo.h"

#include "DatabaseEnv.h"
#include "Player.h"
#include "SpellMgr.h"

#include <mutex>
#include <unordered_map>

namespace TransmogEyeHalo
{
namespace
{
struct Preference
{
    uint8 theme = 0;
    uint32 elapsed = 0;
    bool queued = true;
};

std::mutex preferenceMutex;
std::unordered_map<uint32, Preference> preferences;
constexpr uint32 SyncInterval = 1000;
}

void Load(Player* player)
{
    if (!player)
        return;

    auto* statement = CharacterDatabase.GetPreparedStatement(CHAR_SEL_TRANSMOG_EYE_HALO);
    statement->SetData(0, player->GetGUID().GetCounter());
    PreparedQueryResult result = CharacterDatabase.Query(statement);
    uint8 theme = result ? result->Fetch()[0].Get<uint8>() : 0;
    std::lock_guard<std::mutex> lock(preferenceMutex);
    preferences[player->GetGUID().GetCounter()] = { theme <= ThemeCount ? theme : uint8(0), 0 };
}

uint8 GetTheme(uint32 ownerId)
{
    std::lock_guard<std::mutex> lock(preferenceMutex);
    auto const found = preferences.find(ownerId);
    return found == preferences.end() ? 0 : found->second.theme;
}

void Forget(uint32 ownerId)
{
    std::lock_guard<std::mutex> lock(preferenceMutex);
    preferences.erase(ownerId);
}

bool SetTheme(Player* player, uint32 theme)
{
    if (!player || theme > ThemeCount)
        return false;

    // Do not save a choice whose client/server spell graph is missing from this installation.
    if (theme && (!sSpellMgr->GetSpellInfo(FirstSpell + (theme - 1) * 2)
        || !sSpellMgr->GetSpellInfo(FirstSpell + (theme - 1) * 2 + 1)))
    {
        return false;
    }

    uint32 const ownerId = player->GetGUID().GetCounter();
    auto* statement = CharacterDatabase.GetPreparedStatement(CHAR_REP_TRANSMOG_EYE_HALO);
    statement->SetData(0, ownerId);
    statement->SetData(1, static_cast<uint8>(theme));
    CharacterDatabase.DirectExecute(statement);
    std::lock_guard<std::mutex> lock(preferenceMutex);
    preferences[ownerId] = { static_cast<uint8>(theme), 0 };
    return true;
}

void QueueSync(uint32 ownerId)
{
    std::lock_guard<std::mutex> lock(preferenceMutex);
    auto const found = preferences.find(ownerId);
    if (found != preferences.end())
        found->second.queued = true;
}

void Sync(Player* player, uint8 race, uint8 gender, bool humanoid, uint32 diff)
{
    if (!player || !player->IsInWorld())
        return;

    uint8 theme = 0;
    {
        std::lock_guard<std::mutex> lock(preferenceMutex);
        auto const found = preferences.find(player->GetGUID().GetCounter());
        if (found == preferences.end())
            return;
        Preference& preference = found->second;
        if (!preference.queued && diff && diff < SyncInterval - preference.elapsed)
        {
            preference.elapsed += diff;
            return;
        }
        preference.elapsed = 0;
        preference.queued = false;
        theme = preference.theme;
    }

    uint32 const selected = ResolveSpell(theme, race, gender, humanoid && player->IsAlive());
    for (uint32 spell = FirstSpell; spell < FirstSpell + SpellCount; ++spell)
    {
        if (spell != selected)
            player->RemoveAurasDueToSpell(spell);
    }
    if (selected && !player->HasAura(selected))
        player->AddAura(selected, player);
}
}
