#ifndef GOBLIN_GLIDE_LAUNCH_H
#define GOBLIN_GLIDE_LAUNCH_H

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <limits>

namespace GoblinGlider
{
// Same gravity used by Movement::computeFallElevation and build 12340's native fall solver.
constexpr double GlideGravity = 19.291105270385742;
constexpr float MaximumLaunchSpeed = 15.0f;

// Persists across aura cancellation/redeployment. Only a verified landing or world teardown resets it.
// Native knockback uses downward-positive initial velocity, unlike Unit::KnockbackFrom's upward argument.
struct GlideLaunch
{
    bool Used = false;
    double InitialVelocity = 0.0;
    std::uint64_t IssuedMs = 0;
    std::uint64_t ExpiresMs = 0;
    bool GroundObserved = false;
    std::uint64_t GroundSinceMs = 0;

    double NextVelocity(std::uint64_t now, double upwardSpeed, double terminal) const
    {
        if (!std::isfinite(upwardSpeed) || upwardSpeed < 0.0 || upwardSpeed > MaximumLaunchSpeed
            || !std::isfinite(terminal) || terminal < 3.0 || terminal > 15.0
            || (Used && (now < IssuedMs || !std::isfinite(InitialVelocity)
                || InitialVelocity < -MaximumLaunchSpeed || InitialVelocity > 15.0)))
            return std::numeric_limits<double>::quiet_NaN();
        if (!Used)
            return -upwardSpeed;
        // Reusing zero here would restart gravity on every click and permit sustained hovering.
        return std::min(terminal, InitialVelocity + GlideGravity * double(now - IssuedMs) / 1000.0);
    }

    std::uint32_t RemainingMs(std::uint64_t now, std::uint32_t duration) const
    {
        if (!Used)
            return duration;
        if (now < IssuedMs || now >= ExpiresMs)
            return 0;
        return static_cast<std::uint32_t>(std::min<std::uint64_t>(duration, ExpiresMs - now));
    }

    void Commit(std::uint64_t now, double velocity, std::uint32_t duration)
    {
        if (!Used)
            ExpiresMs = now + duration;
        Used = true;
        GroundObserved = false;
        InitialVelocity = velocity;
        IssuedMs = now;
    }

    void ObserveGround(std::uint64_t now, bool confirmed)
    {
        if (!Used || !confirmed)
        {
            GroundObserved = false;
            return;
        }
        if (!GroundObserved || now < GroundSinceMs)
        {
            GroundObserved = true;
            GroundSinceMs = now;
        }
        else if (now - GroundSinceMs >= 500)
            Reset();
    }

    void Reset() { *this = GlideLaunch{}; }
};
}

#endif
