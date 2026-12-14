#include "../src/GlideCorrection.h"
#include "../src/GlideEnvelope.h"

#include <cassert>
#include <iostream>
#include <limits>

using GoblinGlider::GlideEnvelope;
using GoblinGlider::MovementVerdict;

namespace
{
void CheckLaunchAndRedeploy()
{
    using GoblinGlider::GlideLaunch;
    constexpr std::uint64_t start = 1000;
    GlideLaunch launch;
    assert(launch.RemainingMs(start, 120000) == 120000);
    assert(launch.NextVelocity(start, 10.0, 7.0) == -10.0); // Native downward-positive convention.
    assert(launch.NextVelocity(start, 0.0, 7.0) == 0.0);
    assert(launch.NextVelocity(start, 15.0, 7.0) == -15.0);
    assert(std::isnan(launch.NextVelocity(start, 15.01, 7.0)));
    assert(std::isnan(launch.NextVelocity(start, -1.0, 7.0)));
    assert(std::isnan(launch.NextVelocity(start, std::numeric_limits<double>::quiet_NaN(), 7.0)));
    assert(std::isnan(launch.NextVelocity(start, 10.0, std::numeric_limits<double>::infinity())));
    assert(std::isnan(launch.NextVelocity(start, 10.0, 2.99)));
    assert(std::isnan(launch.NextVelocity(start, 10.0, 15.01)));
    launch.Commit(start, -10.0, 120000);
    assert(std::isnan(launch.NextVelocity(start - 1, 10.0, 7.0)));
    assert(launch.RemainingMs(start - 1, 120000) == 0);
    for (unsigned i = 0; i < 10000; ++i)
    {
        double const velocity = launch.NextVelocity(start, 10.0, 7.0);
        assert(velocity == -10.0); // Same-time spam preserves velocity rather than adding another boost.
        launch.Commit(start, velocity, 120000);
        assert(launch.ExpiresMs == 121000);
    }

    // Repeated millisecond redeploys must converge to each terminal speed as one uninterrupted fall does.
    for (double const sink : { 3.0, 7.0, 15.0 })
    {
        launch.Reset();
        launch.Commit(start, launch.NextVelocity(start, 10.0, sink), 120000);
        double previous = -10.0;
        for (unsigned i = 1; i <= 120000; ++i)
        {
            double const velocity = launch.NextVelocity(start + i, 10.0, sink);
            assert(velocity >= previous && velocity <= sink);
            if (i == 500)
                assert(velocity < 0.0 && velocity > -0.36); // Still briefly rising under native gravity.
            if (i == 1000 && sink == 7.0)
                assert(velocity == 7.0);
            launch.Commit(start + i, velocity, 120000);
            previous = velocity;
        }
        assert(previous == sink);
        assert(launch.RemainingMs(121000, 120000) == 0); // Recasts never renew airborne lifetime.
        assert(launch.ExpiresMs == 121000);
        launch.Reset(); // The runtime calls this after validated landing or actual world teardown.
        assert(launch.NextVelocity(121001, 10.0, sink) == -10.0);
    }
    launch.Commit(1000, -10.0, 120000);
    launch.ObserveGround(2000, true);
    launch.ObserveGround(2499, true);
    assert(launch.Used);
    launch.ObserveGround(2500, false); // Another airborne/vehicle/correction observation breaks continuity.
    launch.ObserveGround(5000, true);
    assert(launch.Used);
    launch.ObserveGround(5499, true);
    assert(launch.Used);
    launch.ObserveGround(5500, true);
    assert(!launch.Used);
    assert(launch.NextVelocity(5500, 10.0, 7.0) == -10.0);
    launch.Commit(6000, -10.0, 120000);
    for (unsigned i = 0; i < 1000; ++i)
        launch.ObserveGround(6000 + i, false); // Unconfirmed ground flags cannot rearm.
    assert(launch.Used);

    launch.Reset();
    launch.Commit(start, -15.0, 180000);
    for (unsigned i = 1; i < 180000; ++i)
    {
        double const velocity = launch.NextVelocity(start + i, 15.0, 7.0);
        launch.Commit(start + i, velocity, 180000);
        assert(launch.ExpiresMs == 181000); // Three-minute appearance swaps still cannot renew the trip.
        assert(launch.RemainingMs(start + i, 180000) == 180000 - i);
    }
    assert(launch.RemainingMs(181000, 180000) == 0);
}

void CheckBallisticEnvelope()
{
    constexpr double gravity = GoblinGlider::GlideGravity;
    double const apexTime = 10.0 / gravity;
    double const apexRise = 50.0 / gravity;
    assert(apexRise > 2.59 && apexRise < 2.60);
    for (double const height : { 0.0, 2.0, 1000.0 })
        for (double const sink : { 3.0, 7.0, 15.0 })
            for (std::uint32_t const latency : { 0u, 100u, 500u })
            {
                GlideEnvelope envelope;
                envelope.Begin({ 0.0, 0.0, height }, 0, 35.0, latency, sink, 10.0);
                for (unsigned i = 0; i <= 1200; ++i)
                {
                    double const time = double(i) / 10.0;
                    double const sinceApex = time - apexTime;
                    double const accelerated = std::min(std::max(sinceApex, 0.0), sink / gravity);
                    double const z = sinceApex < 0.0
                        ? height + 10.0 * time - 0.5 * gravity * time * time
                        : height + apexRise - 0.5 * gravity * accelerated * accelerated
                            - sink * std::max(0.0, sinceApex - sink / gravity);
                    GoblinGlider::GlidePoint const point = { 35.0 * time, 0.0, z };
                    assert(envelope.Check(point, i * 100) == MovementVerdict::Accept);
                    if (i % 7 == 0) // Recast during ascent, descent and terminal fall.
                        envelope.Resume(point, i * 100, 35.0, latency, sink);
                    assert(envelope.StartedMs == 0);
                }
            }

    GlideEnvelope abuse;
    abuse.Begin({ 0.0, 0.0, 100.0 }, 0, 35.0, 0, 7.0, 10.0);
    assert(abuse.Check({ 0.0, 0.0, 105.0 }, 100) == MovementVerdict::AltitudeGain);
    assert(abuse.Check({ 0.0, 0.0, 100.0 }, 0) == MovementVerdict::Accept); // Queued initial ground sample.
    for (unsigned i = 0; i < 10000; ++i)
        abuse.Resume({ 0.0, 0.0, 100.0 }, 0, 35.0, 0, 7.0);
    assert(abuse.Check({ 0.0, 0.0, 100.0 }, 4000) == MovementVerdict::InsufficientDescent);

    GlideEnvelope burst;
    burst.Begin({ 0.0, 0.0, 100.0 }, 0, 35.0, 0, 7.0, 10.0);
    assert(burst.Check({ 40.0, 0.0, 100.0 }, 0) == MovementVerdict::Accept);
    double const credit = burst.Credit;
    for (unsigned i = 0; i < 10000; ++i)
        burst.Resume({ 40.0, 0.0, 100.0 }, 0, 35.0, 0, 7.0);
    assert(burst.Credit == credit && burst.PathLength == 40.0);
    assert(burst.Check({ 80.0, 0.0, 100.0 }, 0) == MovementVerdict::HorizontalBudget);
    burst.Resume({ 40.0, 0.0, 50.0 }, 10000, 35.0, 0, 7.0);
    assert(burst.Check({ 40.0, 0.0, 51.6 }, 10000) == MovementVerdict::AltitudeGain);
    assert(burst.Check({ 40.0, 0.0, 105.0 }, 10000) == MovementVerdict::AltitudeGain);
}

void CheckNativePacketCadence()
{
    for (std::uint32_t const interval : { 100u, 500u, 1000u })
        for (std::uint32_t const latency : { 0u, 100u, 250u, 500u })
            for (double const speed : { 25.0, 30.0, 35.0, 40.0 })
            {
                GlideEnvelope envelope;
                envelope.Begin({ 0.0, 0.0, 1000.0 }, 0, speed, latency);
                for (std::uint32_t now = interval; now <= 120000; now += interval)
                {
                    double const seconds = double(now) / 1000.0;
                    assert(envelope.Check({ seconds * speed, 0.0, 1000.0 - 7.0 * seconds }, now)
                        == MovementVerdict::Accept);
                }
                assert(envelope.Check({ 120000.0, 0.0, 0.0 }, 120001) == MovementVerdict::HorizontalBudget);
            }
}

void CheckAirborneHandoff()
{
    using GoblinGlider::GlidePoint;
    constexpr double gravity = GoblinGlider::GlideGravity;

    // Recorded failed glide 8: the ACK anchor is 1.6267 yards above the prior jump sample.
    GlidePoint const source = { -238.57229614257812, 4656.6240234375, 13.590822 };
    GlidePoint const ack = { source.X, source.Y, 15.217517852783203 };
    GlidePoint const first = { -238.58444, 4674.1255, 17.80613 };
    GlideEnvelope old;
    old.Begin(source, 0, 35.0, 0, 7.0, 10.0);
    assert(old.Check(ack, 1) == MovementVerdict::Accept);
    assert(old.Check(first, 532) == MovementVerdict::AltitudeGain); // Negative control reproduces the snapback.
    GlideEnvelope repaired;
    repaired.Begin(source, 0, 35.0, 0, 7.0, 10.0, -7.955547, 0);
    assert(repaired.AcknowledgeLaunch(ack, 1, -10.0, 0, 7.0) == MovementVerdict::Accept);
    assert(repaired.Check(ack, 1) == MovementVerdict::Accept);
    assert(repaired.Check(first, 532) == MovementVerdict::Accept);

    // Ground, ordinary jump, Holy Leap and descent at the new 30/15 tuning.
    for (double const prior : { 0.0, -7.955547, -25.0, 7.0 })
        for (std::uint32_t const ackDelay : { 0u, 100u, 500u, 1000u })
        {
            double const v0 = -15.0; // First deployment supplies the same boost from ground or air.
            double const priorRise = std::max(0.0, -prior * 0.2 - 0.5 * gravity * 0.2 * 0.2);
            GlideEnvelope envelope;
            envelope.Begin({ 0.0, 0.0, 1000.0 }, 0, 30.0, 100, 7.0, std::max(0.0, -v0), prior);
            double const time = double(ackDelay) / 1000.0;
            double const accelerated = std::min(time, (7.0 - v0) / gravity);
            double const drop = v0 * accelerated + 0.5 * gravity * accelerated * accelerated
                + 7.0 * (time - accelerated);
            GlidePoint const launchAck = { 30.0 * time, 0.0, 1000.0 + priorRise - drop };
            assert(envelope.AcknowledgeLaunch(launchAck, ackDelay, v0, ackDelay, 7.0) == MovementVerdict::Accept);
            assert(std::abs(envelope.StartZ - (1000.0 + priorRise)) < 0.000001);
            assert(envelope.Check(launchAck, ackDelay) == MovementVerdict::Accept);
            double const originalPeak = envelope.PeakZ;
            double const originalCredit = envelope.Credit;
            for (unsigned i = 0; i < 10000; ++i)
                assert(envelope.AcknowledgeLaunch({ 0.0, 0.0, 2000.0 }, ackDelay, v0, 0, 7.0)
                    == MovementVerdict::Accept);
            assert(envelope.PeakZ == originalPeak && envelope.Credit == originalCredit);
            envelope.Resume(launchAck, ackDelay, 30.0, 100, 7.0);
            envelope.ObservePriorImpulse(-60.0, 0);
            assert(envelope.PeakZ == originalPeak && !envelope.LaunchAnchorPending);
            assert(envelope.Check({ launchAck.X, 0.0, originalPeak + 1.6 }, ackDelay)
                == MovementVerdict::AltitudeGain);
            for (std::uint32_t now = ackDelay + 500; now <= 120000; now += 500)
            {
                double const t = double(now) / 1000.0;
                double const a = std::min(t, (7.0 - v0) / gravity);
                double const d = v0 * a + 0.5 * gravity * a * a + 7.0 * (t - a);
                assert(envelope.Check({ 30.0 * t, 0.0, 1000.0 + priorRise - d }, now) == MovementVerdict::Accept);
            }
        }

    GlideEnvelope malicious;
    malicious.Begin({ 0.0, 0.0, 100.0 }, 0, 30.0, 0, 7.0, 15.0);
    assert(malicious.AcknowledgeLaunch({ 0.0, 0.0, 102.0 }, 10, -15.0, 0, 7.0)
        == MovementVerdict::AltitudeGain); // Ground launch ACK cannot invent a preceding jump.
    assert(malicious.LaunchAnchorPending && malicious.StartZ == 100.0);
    assert(malicious.AcknowledgeLaunch({ 0.0, 0.0, 100.0 }, 10, -15.0, 5000, 7.0)
        == MovementVerdict::ClockRegression);
    malicious.ObservePriorImpulse(-25.0, 0); // Only the tracked preceding server impulse reaches this path.
    assert(malicious.AcknowledgeLaunch({ 0.0, 0.0, 104.0 }, 10, 0.0, 0, 7.0) == MovementVerdict::Accept);
    GlideEnvelope descending;
    descending.Begin({ 0.0, 0.0, 100.0 }, 0, 30.0, 0, 15.0);
    assert(descending.AcknowledgeLaunch({ 0.0, 0.0, 99.3 }, 100, 15.0, 100, 7.0) == MovementVerdict::Accept);
    assert(std::abs(descending.StartZ - 100.0) < 0.000001); // Native ACK precedes the tuned-terminal boundary.
}
}

int main()
{
    CheckLaunchAndRedeploy();
    CheckBallisticEnvelope();
    CheckNativePacketCadence();
    CheckAirborneHandoff();
    GoblinGlider::GlideCorrection correction;
    using GoblinGlider::CorrectionAction;
    assert(!correction.IsPending());
    assert(correction.Next(1000) == CorrectionAction::Wait);
    correction.Begin(1000);
    assert(correction.Next(1000) == CorrectionAction::Attempt);
    assert(correction.IsPending()); // A vetoed correction does not release movement.
    correction.Begin(1001); // Replayed failure cannot renew retry budget or extend its deadline.
    assert(correction.GetAttempts() == 1);
    assert(correction.Next(1249) == CorrectionAction::Wait);
    assert(correction.Next(1250) == CorrectionAction::Attempt);
    assert(correction.Next(1500) == CorrectionAction::Attempt);
    assert(correction.Next(1749) == CorrectionAction::Wait);
    assert(correction.Next(1750) == CorrectionAction::Disconnect);
    assert(correction.IsPending()); // Remain blocked while the socket closes.
    assert(correction.Next(9999) == CorrectionAction::Wait); // Disconnect/log exactly once.
    correction.Clear(); // Accepted native teleport or real trajectory teardown.
    assert(!correction.IsPending());
    correction.Begin(10000);
    assert(correction.Next(10000) == CorrectionAction::Attempt);
    assert(correction.GetAttempts() == 1);

    GlideEnvelope normal;
    normal.Begin({ 0.0, 0.0, 1000.0 }, 1000, 25.0, 100);
    for (unsigned i = 1; i <= 1200; ++i)
    {
        double const seconds = double(i) / 10.0;
        assert(normal.Check({ seconds * 25.0, 0.0, 1000.0 - seconds * 7.0 }, 1000 + i * 100)
            == MovementVerdict::Accept);
    }

    GlideEnvelope burst;
    burst.Begin({ 0.0, 0.0, 1000.0 }, 1000, 25.0, 100);
    unsigned accepted = 0;
    for (unsigned i = 1; i < 100; ++i)
    {
        if (burst.Check({ double(i), 0.0, 1000.0 }, 1000) != MovementVerdict::Accept)
            break;
        ++accepted;
    }
    assert(accepted > 0 && accepted < 50);
    assert(burst.PathLength == accepted);
    assert(burst.Check({ 1000.0, 0.0, 999.0 }, 1001) == MovementVerdict::HorizontalBudget);
    assert(burst.PathLength == accepted); // Rejection cannot refill credit or advance the accepted anchor.

    GlideEnvelope climb;
    climb.Begin({ 0.0, 0.0, 100.0 }, 0, 25.0, 0);
    assert(climb.Check({ 0.0, 0.0, 100.5 }, 100) == MovementVerdict::Accept);
    assert(climb.Check({ 0.0, 0.0, 101.0 }, 200) == MovementVerdict::Accept);
    assert(climb.Check({ 0.0, 0.0, 101.6 }, 300) == MovementVerdict::AltitudeGain);
    assert(climb.MinimumZ == 100.0);
    assert(climb.Check({ 0.0, 0.0, 90.0 }, 400) == MovementVerdict::Accept);
    assert(climb.Check({ 0.0, 0.0, 91.6 }, 500) == MovementVerdict::AltitudeGain);

    GlideEnvelope hover;
    hover.Begin({ 0.0, 0.0, 100.0 }, 0, 25.0, 0);
    assert(hover.Check({ 0.0, 0.0, 100.0 }, 1000) == MovementVerdict::Accept);
    assert(hover.Check({ 0.0, 0.0, 100.0 }, 2500) == MovementVerdict::InsufficientDescent);

    GlideEnvelope banked;
    banked.Begin({ 0.0, 0.0, 1000.0 }, 0, 25.0, 0);
    assert(banked.Check({ 0.0, 0.0, 300.0 }, 100000) == MovementVerdict::Accept);
    assert(banked.Check({ 1000.0, 0.0, 299.0 }, 100001) == MovementVerdict::HorizontalBudget);

    GlideEnvelope invalid;
    invalid.Begin({ 0.0, 0.0, 100.0 }, 1000, 25.0, 100000);
    assert(invalid.DescentGraceMs == 2500); // Claimed latency has a fixed maximum allowance.
    assert(invalid.Check({ std::numeric_limits<double>::infinity(), 0.0, 99.0 }, 1001)
        == MovementVerdict::InvalidPosition);
    assert(invalid.Check({ 0.0, 0.0, std::numeric_limits<double>::quiet_NaN() }, 1001)
        == MovementVerdict::InvalidPosition);
    assert(invalid.Check({ 0.0, 0.0, 99.0 }, 999) == MovementVerdict::ClockRegression);

    for (double const sink : { 3.0, 7.0, 15.0 })
    {
        GlideEnvelope tuned;
        tuned.Begin({ 0.0, 0.0, 1000.0 }, 0, 25.0, 100, sink);
        for (unsigned i = 1; i <= 100; ++i)
            assert(tuned.Check({ 2.5 * i, 0.0, 1000.0 - sink * double(i) / 10.0 }, i * 100)
                == MovementVerdict::Accept);
    }

    std::cout << "Glide envelope: native/tuned descent, burst replay, cumulative climb, hover, credit banking, "
        "latency bounds, invalid input and bounded correction retries passed.\n"
        "Launch/redeploy: ground/ascent/terminal trajectories at 35 yd/s, 539999 timed redeploys, "
        "30000 same-time recasts, two/three-minute lifetime/descent/credit and signed launch bounds passed.\n"
        "Native cadence: 100/500/1000 ms packets at 25/30/35/40 yd/s and 0/100/250/500 ms latency passed.\n"
        "Airborne handoff: recorded rejection reproduced; bounded one-time ACK anchoring, first airborne boost, "
        "30/15 tuning, delayed/duplicate ACKs and persistent recast budgets passed.\n";
}
