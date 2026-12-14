#ifndef GOBLIN_GLIDE_ENVELOPE_H
#define GOBLIN_GLIDE_ENVELOPE_H

#include "GlideLaunch.h"

#include <algorithm>
#include <cmath>
#include <cstdint>

namespace GoblinGlider
{
// Native heartbeats are about 500 ms apart. Permit two batched heartbeats plus bounded jitter.
constexpr double MovementSampleAllowance = 1.25;

struct GlidePoint
{
    double X = 0.0;
    double Y = 0.0;
    double Z = 0.0;
};

enum class MovementVerdict
{
    Accept,
    InvalidPosition,
    ClockRegression,
    HorizontalBudget,
    AltitudeGain,
    InsufficientDescent
};

// This validates received movement; it never integrates or supplies a position.
// A single bounded allowance is shared by all packets, including duplicate ACKs.
struct GlideEnvelope
{
    GlidePoint Last;
    double StartZ = 0.0;
    double MinimumZ = 0.0;
    double PeakZ = 0.0;
    double PathLength = 0.0;
    double Credit = 0.0;
    double MaximumCredit = 0.0;
    double SpeedLimit = 0.0;
    double MinimumSink = 4.9;
    std::uint64_t StartedMs = 0;
    std::uint64_t LastMs = 0;
    std::uint32_t DescentGraceMs = 0;
    std::uint32_t AscentGraceMs = 0;
    bool LaunchAnchorPending = false;
    double PriorRisingVelocity = 0.0;
    double PriorJumpPeakZ = 0.0;
    double AnchorSampleAllowance = MovementSampleAllowance;

    // A verified ground jump or a server-issued impulse can precede its first airborne movement sample.
    void ObservePriorJump(double startZ, double initialVelocity)
    {
        if (LaunchAnchorPending && std::isfinite(startZ) && std::isfinite(initialVelocity))
        {
            double const upward = std::clamp(-initialVelocity, 0.0, 60.0);
            PriorJumpPeakZ = std::max(PriorJumpPeakZ, startZ + upward * upward / (2.0 * GlideGravity));
        }
    }

    void ObservePriorImpulse(double velocity, std::uint32_t fallTime)
    {
        if (LaunchAnchorPending && std::isfinite(velocity))
            PriorRisingVelocity = std::max(PriorRisingVelocity,
                std::clamp(-velocity - GlideGravity * double(fallTime) / 1000.0, 0.0, 60.0));
    }

    void Begin(GlidePoint const& point, std::uint64_t now, double speed, std::uint32_t latency,
        double sink = 7.0, double upwardLaunch = 0.0, double priorVelocity = 0.0,
        std::uint32_t priorFallTime = 0)
    {
        Last = point;
        StartZ = MinimumZ = point.Z;
        PriorJumpPeakZ = point.Z;
        PathLength = 0.0;
        StartedMs = LastMs = now;
        latency = std::min<std::uint32_t>(latency, 500);
        LaunchAnchorPending = true;
        AnchorSampleAllowance = MovementSampleAllowance + double(latency) / 1000.0;
        PriorRisingVelocity = std::isfinite(priorVelocity)
            ? std::clamp(-priorVelocity - GlideGravity * double(priorFallTime) / 1000.0, 0.0, 60.0) : 0.0;
        SpeedLimit = speed * 1.10;
        MinimumSink = sink * 0.70;
        MaximumCredit = 2.0 + SpeedLimit * (MovementSampleAllowance + double(latency) / 1000.0);
        Credit = MaximumCredit;
        DescentGraceMs = 1500 + 2 * latency;
        upwardLaunch = std::clamp(upwardLaunch, 0.0, double(MaximumLaunchSpeed));
        PeakZ = StartZ + upwardLaunch * upwardLaunch / (2.0 * GlideGravity);
        AscentGraceMs = upwardLaunch > 0.0
            ? DescentGraceMs + static_cast<std::uint32_t>(std::ceil(upwardLaunch / GlideGravity * 1000.0)) : 0;
        if (AscentGraceMs)
            MinimumZ = PeakZ;
    }

    MovementVerdict AcknowledgeLaunch(GlidePoint const& point, std::uint64_t now, double initialVelocity,
        std::uint32_t fallTime, double sink)
    {
        if (!LaunchAnchorPending)
            return MovementVerdict::Accept; // Same-flight redeploys cannot shift the original height budget.
        if (!std::isfinite(point.Z) || !std::isfinite(initialVelocity) || !std::isfinite(sink)
            || initialVelocity < -MaximumLaunchSpeed || initialVelocity > 15.0 || sink < 3.0 || sink > 15.0)
            return MovementVerdict::InvalidPosition;
        if (now < StartedMs || double(fallTime) > double(now - StartedMs) + AnchorSampleAllowance * 1000.0)
            return MovementVerdict::ClockRegression;

        // The ACK is the client's actual handoff position, which can be above the last server sample.
        // Remove any travel already made under our impulse; delayed ACKs cannot grant a second apex.
        double const seconds = double(fallTime) / 1000.0;
        double const nativeVelocity = std::min(initialVelocity, sink);
        double const accelerated = std::min(seconds, std::max(0.0, (sink - nativeVelocity) / GlideGravity));
        double const distance = nativeVelocity * accelerated + 0.5 * GlideGravity * accelerated * accelerated
            + sink * (seconds - accelerated);
        double const launchZ = point.Z + distance;
        double const priorSeconds = std::min(AnchorSampleAllowance + double(now - StartedMs) / 1000.0,
            PriorRisingVelocity / GlideGravity);
        double const priorRise = PriorRisingVelocity * priorSeconds
            - 0.5 * GlideGravity * priorSeconds * priorSeconds;
        if (launchZ > std::max(StartZ + priorRise, PriorJumpPeakZ) + 1.5)
            return MovementVerdict::AltitudeGain;

        double const shift = launchZ - StartZ;
        StartZ = launchZ;
        PeakZ += shift;
        MinimumZ += shift;
        LaunchAnchorPending = false;
        return MovementVerdict::Accept;
    }

    void Resume(GlidePoint const& point, std::uint64_t now, double speed, std::uint32_t latency, double sink)
    {
        // Reanchor accepted movement outside the aura, retaining the original vertical/time budget
        // and remaining burst credit. Cancel/recast cannot renew ascent or startup grace.
        LaunchAnchorPending = false;
        if (now >= LastMs)
            Credit = std::min(MaximumCredit, Credit + SpeedLimit * double(now - LastMs) / 1000.0);
        Last = point;
        LastMs = now;
        SpeedLimit = speed * 1.10;
        MaximumCredit = 2.0 + SpeedLimit
            * (MovementSampleAllowance + double(std::min<std::uint32_t>(latency, 500)) / 1000.0);
        Credit = std::min(Credit, MaximumCredit);
        MinimumSink = std::min(MinimumSink, sink * 0.70);
        if (now >= StartedMs && now - StartedMs >= AscentGraceMs)
            MinimumZ = std::min(MinimumZ, point.Z);
    }

    MovementVerdict Check(GlidePoint const& point, std::uint64_t now)
    {
        if (!std::isfinite(point.X) || !std::isfinite(point.Y) || !std::isfinite(point.Z))
            return MovementVerdict::InvalidPosition;
        if (now < LastMs || now < StartedMs)
            return MovementVerdict::ClockRegression;

        double const distance = std::hypot(point.X - Last.X, point.Y - Last.Y);
        double const credit = std::min(MaximumCredit, Credit + SpeedLimit * double(now - LastMs) / 1000.0);
        double const totalBudget = MaximumCredit + SpeedLimit * double(now - StartedMs) / 1000.0;
        if (distance > credit || PathLength + distance > totalBudget)
            return MovementVerdict::HorizontalBudget;

        std::uint64_t const elapsed = now - StartedMs;
        // One small native ballistic launch may rise, with a fixed apex independent of packet count.
        // Once its grace expires, the running minimum prevents cumulative uphill packets.
        if (point.Z > (elapsed < AscentGraceMs ? PeakZ : MinimumZ) + 1.5)
            return MovementVerdict::AltitudeGain;

        // Native feather fall converges to the granted sink. This lower validation envelope
        // tolerates startup and packet jitter, while rejecting sustained hovering.
        std::uint32_t const grace = std::max(DescentGraceMs, AscentGraceMs);
        if (elapsed > grace
            && point.Z > PeakZ - MinimumSink * double(elapsed - grace) / 1000.0 + 1.5)
            return MovementVerdict::InsufficientDescent;

        Last = point;
        if (elapsed >= AscentGraceMs)
            MinimumZ = std::min(MinimumZ, point.Z);
        PathLength += distance;
        Credit = credit - distance;
        LastMs = now;
        return MovementVerdict::Accept;
    }
};
}

#endif
