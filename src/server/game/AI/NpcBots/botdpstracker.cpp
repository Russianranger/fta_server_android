#include "botdpstracker.h"
#include "Unit.h"

#include <algorithm>
#include <limits>
#include <numeric>

/*
Name: bot_dps_tracker
%Complete: 100
Comment: dps taken tracker for NPCBot system by Trickerer (onlysuffering@gmail.com)
Damage is recorded by the victim's owner; party healers query that owner's tracker through BotMgr.
*/

void DPSTracker::Update(uint32 diff)
{
    if (!_active)
        return;

    // Check before adding diff so a long stall cannot wrap timers or retain obsolete damage.
    if (diff >= DPS_INACTIVE_TIMER - _inactiveTimer)
    {
        _Reset();
        return;
    }
    _inactiveTimer += diff;
    _updateTimer += diff;
    _trackTimer = std::min<uint32>(_trackTimer + diff, MAX_DPS_TRACK_TIME);

    while (_updateTimer >= DPS_UPDATE_TIMER)
    {
        _updateTimer -= DPS_UPDATE_TIMER;
        _Release();
    }
}

void DPSTracker::_Reset()
{
    if (_active)
    {
        _active = false;

        _damages.clear();
        _DPSes.clear();

        _updateTimer = 0;
        _inactiveTimer = 0;
        _trackTimer = 0;
    }
}

void DPSTracker::_Release()
{
    for (auto it = _damages.begin(); it != _damages.end();)
    {
        auto& [guid, damage_array] = *it;
        // Age before computing the rate: the oldest bucket has now left the five-second window.
        std::copy_backward(damage_array.begin(), std::prev(damage_array.end()), damage_array.end());
        damage_array[0] = 0;
        uint64 const totalDamage = std::accumulate(damage_array.cbegin(), damage_array.cend(), uint64(0));
        if (!totalDamage)
        {
            _DPSes.erase(guid);
            it = _damages.erase(it);
            continue;
        }

        uint32 const window = std::max<uint32>(IN_MILLISECONDS, _trackTimer);
        _DPSes.insert_or_assign(guid, uint32(std::min<uint64>(
            totalDamage * IN_MILLISECONDS / window, std::numeric_limits<uint32>::max())));
        ++it;
    }
}

void DPSTracker::_AccumulateDamage(ObjectGuid guid, uint32 damage)
{
    decltype(_damages)::iterator itr = _damages.find(guid);

    if (itr == _damages.end())
    {
        DamageTakenMap::value_type::second_type dmgs{ damage };
        _damages.emplace(guid, std::move(dmgs));
        return;
    }

    itr->second[0] = uint32(std::min<uint64>(
        uint64(itr->second[0]) + damage, std::numeric_limits<uint32>::max()));
}
//victim is bot owner, bot, party player or party bot; checked in Unit::DealDamage()
void DPSTracker::TrackDamage(Unit const* victim, uint32 damage)
{
    if (!victim || !damage)
        return;
    //BOT_LOG_ERROR("entities.player", "DPSTracker::OnDamage(): on %s, damage %u", victim->GetName().c_str(), damage);

    _SetActive();
    _AccumulateDamage(victim->GetGUID(), damage);
}

void DPSTracker::_SetActive()
{
    _inactiveTimer = 0;
    _active = true;
}

uint32 DPSTracker::GetDPSTaken(ObjectGuid guid) const
{
    decltype(_DPSes)::const_iterator itr = _DPSes.find(guid);
    //BOT_LOG_ERROR("entities.player", "DPSTracker::GetDPSTaken(): from %u, damage %u", guid, itr != _DPSes.end() ? itr->second : 0);
    return itr != _DPSes.end() ? itr->second : 0;
}
