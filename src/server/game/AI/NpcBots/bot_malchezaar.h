#ifndef NPCBOT_MALCHEZAAR_H
#define NPCBOT_MALCHEZAAR_H

#include <algorithm>
#include <cmath>
#include <cstdint>

namespace MalchezaarBot
{
    inline constexpr std::uint32_t MapId = 532;
    inline constexpr std::uint32_t PrinceEntry = 15690;
    inline constexpr std::uint32_t InfernalEntry = 17646;
    inline constexpr std::uint32_t ShadowNova = 30852;
    inline constexpr std::uint32_t Enfeeble = 30843;
    inline constexpr std::uint32_t HellfireEffect = 30860;
    inline constexpr std::uint32_t NovaImpactData = 0xA1A10002;
    inline constexpr float Clearance = 3.0f;
    inline constexpr float HeightTolerance = 6.0f;
    inline constexpr std::uint32_t MaxPathQueries = 24;

    // Include the 200ms encounter cadence and time to turn/start a normal run spline.
    inline bool NovaWarning(std::uint32_t impactMs, float escapeDistance, float runSpeed, bool enfeebled)
    {
        if (enfeebled)
            return true;
        if (!impactMs || !std::isfinite(runSpeed) || runSpeed <= 0.0f)
            return false;
        float const escapeMs = std::max(0.0f, escapeDistance) * 1000.0f / runSpeed + 1250.0f;
        return float(impactMs) <= escapeMs;
    }

    // Unlike endpoint-only avoidance, reject a path that cuts across a clear hazard circle.
    // A bot already inside one may leave it, provided its route never moves farther inward.
    inline bool CanTraverseHazard(float fromX, float fromY, float toX, float toY,
        float centerX, float centerY, float radius)
    {
        float const x = fromX - centerX;
        float const y = fromY - centerY;
        float const dx = toX - fromX;
        float const dy = toY - fromY;
        float const lengthSquared = dx * dx + dy * dy;
        float const distanceSquared = x * x + y * y;
        float const radiusSquared = radius * radius;
        if (distanceSquared < radiusSquared)
            return x * dx + y * dy >= -0.01f;
        float const t = lengthSquared > 0.0001f ?
            std::clamp(-(x * dx + y * dy) / lengthSquared, 0.0f, 1.0f) : 0.0f;
        float const nearestX = x + dx * t;
        float const nearestY = y + dy * t;
        return nearestX * nearestX + nearestY * nearestY >= radiusSquared;
    }
}

#endif
