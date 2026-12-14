#ifndef NPCBOT_HEALING_FORECAST_H
#define NPCBOT_HEALING_FORECAST_H

#include <algorithm>
#include <cstdint>
#include <limits>

namespace NPCBots::Forecast
{
    constexpr std::uint32_t AddHealing(std::uint32_t total, std::uint64_t amount)
    {
        return total + std::uint32_t(std::min<std::uint64_t>(
            amount, std::numeric_limits<std::uint32_t>::max() - total));
    }

    constexpr std::uint32_t PeriodicTicks(std::uint32_t horizon, std::uint32_t period,
        std::int32_t nextTick, std::int32_t duration)
    {
        if (!horizon || !period || duration == 0)
            return 0;
        std::uint32_t const limit = duration < 0 ? horizon : std::min(horizon, std::uint32_t(duration));
        std::uint32_t const first = std::uint32_t(std::max(0, nextTick));
        if (first > limit)
            return 0;
        return AddHealing(1, (limit - first) / period);
    }

    constexpr std::uint32_t PendingHeal(std::uint32_t amount, std::int32_t remaining, std::uint32_t horizon)
    {
        return horizon && remaining >= 0 && std::uint32_t(remaining) <= horizon ? amount : 0;
    }

    constexpr std::int64_t Health(std::uint32_t current, std::uint32_t healing,
        std::uint32_t damagePerSecond, std::uint32_t horizon)
    {
        return std::int64_t(current) + healing - std::int64_t(std::uint64_t(damagePerSecond) * horizon / 1000);
    }

    constexpr std::int32_t Percent(std::int64_t health, std::uint32_t maximum)
    {
        return maximum ? std::int32_t(std::clamp<std::int64_t>(health * 100 / maximum,
            std::numeric_limits<std::int32_t>::min(), std::numeric_limits<std::int32_t>::max())) : 100;
    }
}

#endif
