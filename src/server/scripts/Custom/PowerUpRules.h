#ifndef CUSTOM_POWER_UP_RULES_H
#define CUSTOM_POWER_UP_RULES_H

#include <cmath>
#include <cstdint>

namespace PowerUps
{
    enum class State : std::uint8_t { Waiting, Available, Claimed, CoolingDown, Expired };
    enum class StackingPolicy : std::uint8_t { Refresh, Ignore };
    enum class CollectionMode : std::uint8_t { SinglePlayer, Party, Raid, Personal };

    class ClaimState
    {
    public:
        bool TryClaim()
        {
            if (_state != State::Available)
                return false;
            _state = State::Claimed;
            return true;
        }
        void Set(State state) { _state = state; }
        State Get() const { return _state; }
        bool Available() const { return _state == State::Available; }

    private:
        State _state = State::Waiting;
    };

    inline bool WithinTrigger(float dx, float dy, float dz, float radius, float heightTolerance)
    {
        return std::isfinite(dx) && std::isfinite(dy) && std::isfinite(dz)
            && std::isfinite(radius) && radius > 0.0f && std::isfinite(heightTolerance)
            && heightTolerance > 0.0f && dx * dx + dy * dy <= radius * radius
            && std::abs(dz) <= heightTolerance;
    }
}

#endif
