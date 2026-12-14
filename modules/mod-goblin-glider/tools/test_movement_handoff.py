"""Compile the production movement callbacks against a small deterministic engine adapter.

Emit a C++20 regression fixture; do not copy the callback implementations. The adapter
only supplies core services and records cancellation/correction, while the real envelope,
launch policy and MovementHandlerScript methods decide whether movement is accepted.
"""

import argparse
import re
from pathlib import Path


PREAMBLE = r'''
#include "GlideEnvelope.h"
#include "GlideCorrection.h"
#include "GliderVariants.h"
#include <algorithm>
#include <deque>
#include <iostream>
#include <memory>
#include <stdexcept>
#include <string>
#include <source_location>
using namespace GoblinGlider;
using uint32 = std::uint32_t;
using uint64 = std::uint64_t;
using int32 = std::int32_t;
enum : uint32
{
    MOVEMENTHOOK_ON_PLAYER_MOVE, MOVEMENTHOOK_CAN_PROCESS_MOVEMENT, MOVEMENTHOOK_CAN_PROCESS_KNOCKBACK_ACK,
    MSG_MOVE_HEARTBEAT, MSG_MOVE_FALL_LAND, MSG_MOVE_START_SWIM, CMSG_MOVE_KNOCK_BACK_ACK,
    MSG_MOVE_JUMP, MOVE_RUN, SPELL_CAST_OK,
    UNITHOOK_ON_BEFORE_MOUNT, UNITHOOK_ON_BEFORE_ENTER_VEHICLE, UNITHOOK_ON_BEFORE_KNOCKBACK,
    UNITHOOK_ON_UNIT_DEATH, UNITHOOK_ON_UNIT_ENTER_COMBAT
};
enum : uint32
{
    MOVEMENTFLAG_FALLING = 1, MOVEMENTFLAG_FLYING = 2, MOVEMENTFLAG_CAN_FLY = 4,
    MOVEMENTFLAG_DISABLE_GRAVITY = 8, MOVEMENTFLAG_HOVER = 16, MOVEMENTFLAG_ONTRANSPORT = 32,
    MOVEMENTFLAG_SWIMMING = 64
};
struct Position
{
    double X = 0, Y = 0, Z = 0;
    float GetPositionX() const { return static_cast<float>(X); }
    float GetPositionY() const { return static_cast<float>(Y); }
    float GetPositionZ() const { return static_cast<float>(Z); }
    bool IsPositionValid() const { return std::isfinite(X) && std::isfinite(Y) && std::isfinite(Z); }
};
struct MovementInfo
{
    Position pos;
    struct { double xyspeed = 30, zspeed = 0, cosAngle = 1, sinAngle = 0; } jump;
    uint32 fallTime = 0, flags = MOVEMENTFLAG_FALLING;
    bool HasMovementFlag(uint32 mask) const { return (flags & mask) != 0; }
};
struct Settings
{
    double Speed = 30, TerminalDescent = 7;
    float LaunchVerticalSpeed = 15;
    uint32 DurationMs = 180000;
    uint32 AckTimeoutMs = 1500;
    bool Debug = false, CheckLineOfSight = true, AllowCombat = false;
};
std::shared_ptr<Settings> settings = std::make_shared<Settings>();
struct State
{
    bool Active = true, ImpulseSent = true, NativeAckSeen = false, FlightObserved = false;
    bool ContactPending = false, ExternalTrajectory = false, ExternalImpulseAckSeen = false;
    bool IssuingImpulse = false, ClientAckSeen = false;
    bool NativeFlight = false;
    uint64 GroundContactSinceMs = 0;
    uint32 Counter = 42, ExternalImpulseCounter = 41;
    uint32 Token = 1, MapId = 0, PhaseMask = 1, GrantedDurationMs = 180000;
    uint32 GliderItem = 109076;
    uint64 StartedMs = 1000;
    uint64 ExternalImpulseMs = 0, GroundJumpMs = 0;
    float ExternalImpulseVelocity = -25, ExternalImpulseStartZ = 13.590822f, GroundJumpStartZ = 0;
    float NativeInitialVelocity = 0;
    Position ContactPosition;
    GlideEnvelope Envelope;
    GlideLaunch Launch;
    GlideCorrection Correction;
    std::deque<uint32> RetiredCounters;
    std::shared_ptr<Settings> Config = settings;
};
struct Map
{
    bool water = false;
    bool nearbyRaisedFloor = false;
    bool IsUnderWater(uint32, double, double, double, double) const { return water; }
};
struct Player
{
    State state;
    Map map;
    bool compatible = true, allowed = true, los = true;
    bool flightAura = false, gm = false;
    unsigned corrections = 0, stops = 0;
    bool removalConsumesCounter = false;
    Position position;
    MovementInfo m_movementInfo;
    struct Session
    {
        uint32 counter = 42;
        uint32 GetLatency() const { return 0; }
        uint32 GetOrderCounter() const { return counter; }
    } session;
    struct Guid { std::string ToString() const { return "fixture"; } };
    Guid GetGUID() const { return {}; }
    Map* GetMap() { return &map; }
    Session* GetSession() { return &session; }
    Position const& GetPosition() const { return position; }
    float GetPositionX() const { return position.GetPositionX(); }
    float GetPositionY() const { return position.GetPositionY(); }
    float GetPositionZ() const { return position.GetPositionZ(); }
    uint32 GetMapId() const { return 0; }
    uint32 GetPhaseMask() const { return 1; }
    float GetSpeed(uint32) const { return 7; }
    double GetExactDist(Position const* pos) const
    {
        return std::hypot(pos->X - position.X, pos->Y - position.Y, pos->Z - position.Z);
    }
    bool IsFalling() const { return m_movementInfo.HasMovementFlag(MOVEMENTFLAG_FALLING); }
    bool IsFreeFlying() const { return flightAura; }
    bool IsGameMaster() const { return gm; }
    double GetCollisionHeight() const { return 2; }
    bool IsWithinLOS(double, double, double) const { return los; }
};
uint64 clockNow = 1000;
uint64 NowMs() { return clockNow; }
State* FindState(Player* player) { return player ? &player->state : nullptr; }
std::shared_ptr<Settings> GetSettings() { return settings; }
bool IsNearGround(Player* player, Position const& pos)
{
    return std::abs(pos.Z) < 0.5 || (player->map.nearbyRaisedFloor && std::abs(pos.Z - 100) < 0.5);
}
bool IsCompatible(Player* player, Settings const&) { return player->compatible; }
bool IsLocationAllowed(Player* player, Settings const&, Position const&) { return player->allowed; }
void Stop(Player* player, char const*)
{
    if (!player) return;
    if (player->state.Active && player->removalConsumesCounter) ++player->session.counter;
    player->state.Active = false;
    ++player->stops;
}
void StopForTransition(Player* player, char const* reason, bool = false) { Stop(player, reason); }
uint32 CheckActivation(Player*, Settings const&, bool) { return SPELL_CAST_OK; }
struct Aura
{
    int32 duration = 0;
    uint32 GetCastItemEntry() const { return 109076; }
    void SetMaxDuration(int32) { }
    void SetDuration(int32 value) { duration = value; }
};
GliderVariant const* FindOwnedGlider(Player*) { return &GliderVariants.front(); }
bool ApplyGliderVisual(Player*, GliderVariant const&, uint32) { return true; }
struct Unit
{
    Player* player;
    Player* ToPlayer() const { return player; }
};
struct UnitScript
{
    UnitScript(char const*, bool, std::initializer_list<uint32>) { }
    virtual void OnBeforeMount(Unit*) { }
    virtual void OnBeforeEnterVehicle(Unit*) { }
    virtual void OnUnitDeath(Unit*, Unit*) { }
    virtual void OnUnitEnterCombat(Unit*, Unit*) { }
    /* ACTUAL_UNIT_KNOCKBACK_VIRTUALS */
    virtual ~UnitScript() = default;
};
bool RejectMovement(Player* player, char const* reason)
{
    Stop(player, reason);
    player->state.Correction.Begin(clockNow);
    ++player->corrections;
    return false;
}
struct MovementHandlerScript
{
    MovementHandlerScript(char const*, std::initializer_list<uint32>) { }
    virtual bool CanProcessKnockbackAck(Player*, uint32, MovementInfo const&) = 0;
    virtual bool CanProcessMovement(Player*, MovementInfo const&, uint32) = 0;
    virtual void OnPlayerMove(Player*, MovementInfo, uint32) { }
    virtual ~MovementHandlerScript() = default;
};
template<class... Args> void IgnoreLog(Args const&...) { }
#define LOG_INFO(...) IgnoreLog(__VA_ARGS__)
'''

TESTS = r'''
unsigned checks = 0;
void Require(bool result, std::source_location const& location = std::source_location::current())
{
    ++checks;
    if (!result)
        throw std::runtime_error("production movement handoff check " + std::to_string(checks)
            + " failed at line " + std::to_string(location.line()));
}
Player MakePlayer(double sourceZ = 13.590822, double initial = 0, double prior = -7.955547)
{
    clockNow = 1000;
    Player player;
    player.position.Z = sourceZ;
    player.m_movementInfo.flags = 0;
    player.state.NativeInitialVelocity = static_cast<float>(initial);
    player.state.Launch.Commit(clockNow, initial, 180000);
    player.state.Envelope.Begin({0, 0, sourceZ}, clockNow, 30, 0, 7, std::max(0.0, -initial), prior);
    return player;
}
void RunChecks()
{
    GliderMovementScript callback;
    MovementInfo ack;
    ack.pos.Z = 15.217517852783203;
    Player player = MakePlayer();
    MovementInfo previous = ack;
    previous.jump.zspeed = -25;
    Require(!callback.CanProcessKnockbackAck(&player, 41, previous));
    Require(player.state.Active && !player.corrections && !player.state.NativeAckSeen);
    Require(std::abs(player.state.Envelope.PriorJumpPeakZ - (13.590822f + 25 * 25 / (2 * GlideGravity))) < 0.00001);
    previous.flags = 0;
    previous.pos.Z = 0;
    for (uint32 opcode : {MSG_MOVE_FALL_LAND, MSG_MOVE_JUMP, MSG_MOVE_HEARTBEAT})
    {
        Require(!callback.CanProcessMovement(&player, previous, opcode));
        Require(player.state.Active && !player.corrections && !player.state.ContactPending);
    }
    Require(callback.CanProcessKnockbackAck(&player, 42, ack));
    Require(callback.CanProcessMovement(&player, ack, CMSG_MOVE_KNOCK_BACK_ACK));
    Require(player.state.NativeAckSeen && player.state.FlightObserved);
    double const anchor = player.state.Envelope.StartZ;
    for (unsigned i = 0; i < 10000; ++i)
        Require(!callback.CanProcessKnockbackAck(&player, 42, ack));
    Require(player.state.Envelope.StartZ == anchor && player.state.Active && !player.corrections);
    clockNow = 1532;
    MovementInfo travel = ack;
    travel.pos.Y = 15.96;
    travel.pos.Z -= 2.463;
    Require(callback.CanProcessMovement(&player, travel, MSG_MOVE_HEARTBEAT));
    Require(player.state.Active && !player.corrections);

    // Run actual aura initialization after the core accepted a ground-sample MSG_MOVE_JUMP.
    player = MakePlayer(0, -15, 0);
    player.state.Active = false;
    player.state.NativeAckSeen = true; // The preceding glide had a confirmed native handoff.
    callback.OnPlayerMove(&player, previous, MSG_MOVE_JUMP);
    Require(!player.state.Launch.Used && player.state.GroundJumpMs == clockNow);
    Aura aura;
    Begin(&player, &aura);
    Require(player.state.NativeInitialVelocity == -15 && aura.duration == 180000);
    Require(player.state.Envelope.PriorJumpPeakZ > 1.64);
    player.state.ImpulseSent = true;
    ack.pos = {0, 0, 2};
    ack.jump.zspeed = -15;
    Require(callback.CanProcessKnockbackAck(&player, 42, ack));
    Require(callback.CanProcessMovement(&player, ack, CMSG_MOVE_KNOCK_BACK_ACK));

    // The real unit callback records Holy Leap before any client falling sample/ACK exists.
    player = MakePlayer(0, -15, 0);
    player.state.Active = false;
    player.state.Launch.Reset();
    Unit unit{&player};
    GliderUnitScript unitCallback;
    struct LegacyUnit final : UnitScript
    {
        unsigned calls = 0;
        LegacyUnit() : UnitScript("legacy", true, {}) { }
        void OnBeforeKnockback(Unit*) override { ++calls; }
    } legacy;
    static_cast<UnitScript&>(legacy).OnBeforeKnockback(&unit, 30, 25);
    Require(legacy.calls == 1);
    unitCallback.OnBeforeKnockback(&unit, 30, 25);
    Require(player.state.ExternalImpulseCounter == player.session.counter);
    Require(player.state.ExternalImpulseVelocity == -25 && player.state.ExternalImpulseStartZ == 0);
    Begin(&player, &aura);
    Require(player.state.NativeInitialVelocity == -15 && player.state.Envelope.PriorJumpPeakZ > 16.19);
    player.state.ImpulseSent = true;
    player.state.Counter = ++player.session.counter;
    previous.jump.zspeed = -500; // A superseded ACK cannot invent stronger server-issued lift.
    Require(!callback.CanProcessKnockbackAck(&player, player.state.ExternalImpulseCounter, previous));
    Require(player.state.Envelope.PriorJumpPeakZ < 16.21);
    ack.pos.Z = 4;
    Require(callback.CanProcessKnockbackAck(&player, player.state.Counter, ack));
    Require(callback.CanProcessMovement(&player, ack, CMSG_MOVE_KNOCK_BACK_ACK));
    Require(!player.state.ExternalImpulseMs);
    player.state.Active = false;
    Require(!callback.CanProcessKnockbackAck(&player, player.state.ExternalImpulseCounter, previous));
    player.state.Launch.Reset();
    Begin(&player, &aura);
    Require(player.state.Envelope.PriorJumpPeakZ == 0); // A landing/new trip cannot reuse the old leap ceiling.

    // The shared native callback is independent of spell identity: cover rising/downward knockbacks and leaps.
    for (float vertical : {-10.0f, 0.0f, 8.0f, 20.0f, 35.0f, 60.0f})
    {
        player = MakePlayer(0, -15, 0);
        player.state.Launch.Reset();
        unitCallback.OnBeforeKnockback(&unit, 45, vertical);
        Require(!player.state.Active && player.state.ExternalImpulseVelocity == -vertical);
        Begin(&player, &aura);
        double const rising = std::max(0.0f, vertical);
        double const priorPeak = rising * rising / (2 * GlideGravity);
        Require(std::abs(player.state.Envelope.PriorJumpPeakZ - priorPeak) < 0.00001);
        Require(player.state.NativeInitialVelocity == -15 && aura.duration == 180000);
        player.state.ImpulseSent = true;
        player.state.Counter = ++player.session.counter;
        ack.pos = {0, 0, std::min(3.0, priorPeak + 0.4)};
        Require(callback.CanProcessKnockbackAck(&player, player.state.Counter, ack));
        Require(callback.CanProcessMovement(&player, ack, CMSG_MOVE_KNOCK_BACK_ACK));
        Require(!player.state.ExternalImpulseMs && player.state.Active && !player.corrections);
    }

    player = MakePlayer(0, -15, 0);
    player.removalConsumesCounter = true;
    uint32 const beforeRemoval = player.session.counter;
    unitCallback.OnBeforeKnockback(&unit, 30, 25);
    Require(player.session.counter == beforeRemoval + 1);
    Require(player.state.ExternalImpulseCounter == player.session.counter);
    player = MakePlayer(5, -15, 0);
    player.state.Active = false;
    previous.pos.Z = 5;
    callback.OnPlayerMove(&player, previous, MSG_MOVE_JUMP);
    Require(player.state.Launch.Used && !player.state.GroundJumpMs);

    // A remembered jump is bounded by time and by terrain; a remote ground packet cannot renew lift.
    player = MakePlayer(0, -15, 0);
    player.state.Active = false;
    previous.pos = {1000, 0, 0};
    callback.OnPlayerMove(&player, previous, MSG_MOVE_JUMP);
    Require(player.state.Launch.Used && !player.state.GroundJumpMs);
    player.map.nearbyRaisedFloor = true;
    previous.pos = {1, 0, 100};
    callback.OnPlayerMove(&player, previous, MSG_MOVE_JUMP);
    Require(player.state.Launch.Used && !player.state.GroundJumpMs);
    player.state.Launch.Reset();
    player.state.GroundJumpMs = 1;
    player.state.GroundJumpStartZ = 100;
    clockNow = 3000;
    Begin(&player, &aura);
    Require(player.state.Envelope.PriorJumpPeakZ == 0);

    player = MakePlayer(0, -15, 0);
    player.state.Active = false;
    previous.pos = {0, 0, 0};
    callback.OnPlayerMove(&player, previous, MSG_MOVE_JUMP);
    Require(player.state.Launch.Used); // A canceled launch's stale pre-ACK ground sample cannot renew lift.
    player.state.ExternalImpulseMs = clockNow;
    player.state.ExternalImpulseAckSeen = true;
    callback.OnPlayerMove(&player, previous, MSG_MOVE_FALL_LAND);
    Require(!player.state.ExternalImpulseMs && !player.state.GroundJumpMs);

    // Ground deployment uses the new native -15 initial velocity and only one fixed apex.
    player = MakePlayer(0, -15, 0);
    ack.pos.Z = 0;
    ack.jump.zspeed = -15;
    Require(callback.CanProcessKnockbackAck(&player, 42, ack));
    Require(callback.CanProcessMovement(&player, ack, CMSG_MOVE_KNOCK_BACK_ACK));
    clockNow = 1778;
    travel = ack;
    travel.pos.Y = 23.34;
    travel.pos.Z = 5.8318;
    Require(callback.CanProcessMovement(&player, travel, MSG_MOVE_HEARTBEAT));
    Require(player.state.Active && !player.corrections);
    Require(!callback.CanProcessKnockbackAck(&player, 41, previous));
    Require(player.state.Active && player.state.Envelope.PriorRisingVelocity == 0);

    // A queued space-jump packet can still contain the ground sample, without falling fields.
    player = MakePlayer(0, -15, 0);
    previous.pos = {0, 0, 0};
    previous.flags = 0;
    previous.jump.zspeed = 0;
    Require(!callback.CanProcessMovement(&player, previous, MSG_MOVE_JUMP));
    ack.pos = {0, 0, 2};
    Require(callback.CanProcessKnockbackAck(&player, 42, ack));
    Require(callback.CanProcessMovement(&player, ack, CMSG_MOVE_KNOCK_BACK_ACK));
    Require(player.state.Active && !player.corrections);

    // Jump, Holy Leap and descending handoffs retain their actual height and receive the first boost.
    for (double const prior : {-7.955547, -25.0, 7.0})
    {
        player = MakePlayer(1000, -15, prior);
        ack.pos = {0, 0, 1000 + std::max(0.0, -prior * 0.2 - 0.5 * GlideGravity * 0.2 * 0.2)};
        Require(callback.CanProcessKnockbackAck(&player, 42, ack));
        Require(callback.CanProcessMovement(&player, ack, CMSG_MOVE_KNOCK_BACK_ACK));
        clockNow = 1778;
        travel = ack;
        travel.pos.Y = 23.34;
        travel.pos.Z += 5.8318;
        Require(callback.CanProcessMovement(&player, travel, MSG_MOVE_HEARTBEAT));
        Require(player.state.Active && !player.corrections);
    }

    player = MakePlayer(0, -15, 0);
    ack.pos.Z = 5;
    Require(!callback.CanProcessKnockbackAck(&player, 42, ack));
    Require(player.corrections == 1 && !player.state.NativeAckSeen);
    player = MakePlayer(0, -15, 0);
    ack.pos.Z = 0;
    ack.jump.zspeed = -16;
    Require(!callback.CanProcessKnockbackAck(&player, 42, ack));
    Require(player.corrections == 1);
    player = MakePlayer(0, -15, 0);
    ack.jump.zspeed = -15;
    Require(!callback.CanProcessKnockbackAck(&player, 43, ack));
    Require(player.corrections == 1);
    player = MakePlayer(0, -15, 0);
    Require(callback.CanProcessKnockbackAck(&player, 42, ack));
    player.allowed = false;
    Require(!callback.CanProcessMovement(&player, ack, CMSG_MOVE_KNOCK_BACK_ACK));
    Require(player.corrections == 1);
    player = MakePlayer(0, -15, 0);
    Require(callback.CanProcessKnockbackAck(&player, 42, ack));
    ack.pos.X = 10000;
    Require(!callback.CanProcessMovement(&player, ack, CMSG_MOVE_KNOCK_BACK_ACK));
    Require(player.corrections == 1);
    player = MakePlayer(100, 0, 0);
    player.state.NativeAckSeen = player.state.FlightObserved = true;
    player.map.nearbyRaisedFloor = true;
    previous.pos = {0, 0, 100};
    previous.flags = 0;
    Require(callback.CanProcessMovement(&player, previous, MSG_MOVE_FALL_LAND));
    Require(player.state.Active && player.state.ContactPending && player.state.Launch.Used);
    Require(callback.CanProcessMovement(&player, previous, MSG_MOVE_HEARTBEAT));
    Require(player.state.Active && !player.corrections);
    clockNow += 100;
    previous.flags = MOVEMENTFLAG_FALLING | MOVEMENTFLAG_HOVER | MOVEMENTFLAG_CAN_FLY;
    previous.pos.Z -= 0.1;
    Require(callback.CanProcessMovement(&player, previous, MSG_MOVE_HEARTBEAT));
    Require(player.state.Active && player.state.Launch.Used);
    player.flightAura = true;
    previous.flags = MOVEMENTFLAG_FLYING;
    previous.pos.Z = 120;
    auto const lifetime = player.state.Launch.ExpiresMs;
    Require(callback.CanProcessMovement(&player, previous, MSG_MOVE_HEARTBEAT));
    player.position = previous.pos; // Normal core movement acceptance.
    Require(player.state.NativeFlight && player.state.Active);
    previous.flags = MOVEMENTFLAG_FALLING;
    clockNow += 100;
    previous.pos.Z -= 0.1;
    Require(callback.CanProcessMovement(&player, previous, MSG_MOVE_HEARTBEAT));
    Require(!player.state.NativeFlight && player.state.Active && player.state.Launch.ExpiresMs == lifetime);
    player.flightAura = false;
    previous.flags = MOVEMENTFLAG_FLYING;
    Require(!callback.CanProcessMovement(&player, previous, MSG_MOVE_HEARTBEAT));
    Require(!player.state.Active && player.corrections == 1);
    std::cout << "PASS: " << checks << " production movement callback checks; stale jump/landing/ACK discard, "
        "ground/air 30/15 launch, bounded airborne handoff, replay and invalid movement correction.\n";
}
int main()
{
    try { RunChecks(); }
    catch (std::exception const& error)
    {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source", type=Path,
                        default=Path(__file__).resolve().parents[1] / "src/GoblinGlider.cpp")
    args = parser.parse_args()
    source = args.source.read_text(encoding="utf-8")
    repo = Path(__file__).resolve().parents[3]
    unit_header = (repo / "src/server/game/Scripting/ScriptDefines/UnitScript.h").read_text(encoding="utf-8")
    virtuals = re.findall(r"    virtual void OnBeforeKnockback\(Unit\*[^\n]+", unit_header)
    assert len(virtuals) == 2, "Both legacy and parameter-aware native impulse hooks must be retained"
    preamble = PREAMBLE.replace("    /* ACTUAL_UNIT_KNOCKBACK_VIRTUALS */", "\n".join(virtuals))
    counter_limit = re.search(r"constexpr std::size_t RetiredCounterLimit[^\n]+", source).group(0) + "\n"
    constants = counter_limit + source[source.index("constexpr double GroundJumpInitialVelocity"):
                       source.index("\n", source.index("constexpr uint64 GroundJumpHistoryMs")) + 1]
    def function(name):
        start = source.index(name)
        return source[start:source.index("\n}\n", start) + 3]
    observe = function("void ObserveGroundJump(")
    begin = function("void Begin(")
    unit_start = source.index("class GliderUnitScript final : public UnitScript")
    unit = source[unit_start:source.index("\n};", unit_start) + 3]
    start = source.index("class GliderMovementScript final : public MovementHandlerScript")
    callbacks = source[start:source.index("\n};", start) + 3]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(preamble + constants + observe + begin + unit + callbacks + TESTS,
                          encoding="utf-8", newline="\n")
    print(args.output)


if __name__ == "__main__":
    main()
