/*
 * This file is part of the AzerothCore Project. See AUTHORS file for Copyright information
 *
 * This program is free software; you can redistribute it and/or modify
 * it under the terms of the GNU General Public License as published by
 * the Free Software Foundation; either version 2 of the License, or
 * (at your option) any later version.
 *
 * This program is distributed in the hope that it will be useful, but WITHOUT
 * ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or
 * FITNESS FOR A PARTICULAR PURPOSE. See the GNU General Public License for
 * more details.
 *
 * You should have received a copy of the GNU General Public License along
 * with this program. If not, see <http://www.gnu.org/licenses/>.
 */

#ifndef AC_SPELL_CHARGE_STATE_H
#define AC_SPELL_CHARGE_STATE_H

#include <algorithm>
#include <cstdint>
#include <vector>

// Recovery deadlines use a monotonic millisecond clock. Each spent charge
// recharges independently; deadlines stay sorted so the next return is first.
class SpellChargeState
{
public:
    struct Recovery
    {
        int64_t End;
        uint32_t Duration;
    };

    explicit SpellChargeState(uint8_t maxCharges = 2) : _maxCharges(maxCharges) { }

    uint8_t MaxCharges() const { return _maxCharges; }

    bool Update(int64_t now)
    {
        bool changed = false;
        while (!_recoveries.empty() && _recoveries.front().End <= now)
        {
            _recoveries.erase(_recoveries.begin());
            changed = true;
        }
        return changed;
    }

    uint8_t Available(int64_t now) const
    {
        uint8_t missing = 0;
        for (Recovery const& recovery : _recoveries)
            if (recovery.End > now)
                ++missing;
        return _maxCharges - missing;
    }

    uint32_t Cooldown(int64_t now) const
    {
        return Available(now) == 0 ? uint32_t(_recoveries.front().End - now) : 0;
    }

    bool Consume(int64_t now, uint32_t duration)
    {
        Update(now);
        if (_recoveries.size() >= _maxCharges)
            return false;
        if (duration)
            Restore(now + duration, duration);
        return true;
    }

    void Reset() { _recoveries.clear(); }

    void Modify(int64_t now, int32_t delta)
    {
        Update(now);
        for (Recovery& recovery : _recoveries)
            recovery.End += delta;
        Update(now);
    }

    bool Restore(int64_t end, uint32_t duration)
    {
        if (!duration || _recoveries.size() >= _maxCharges)
            return false;
        auto position = std::upper_bound(_recoveries.begin(), _recoveries.end(), end,
            [](int64_t deadline, Recovery const& recovery) { return deadline < recovery.End; });
        _recoveries.insert(position, {end, duration});
        return true;
    }

    std::vector<Recovery> const& Recoveries() const { return _recoveries; }

private:
    uint8_t _maxCharges;
    std::vector<Recovery> _recoveries;
};

#endif
