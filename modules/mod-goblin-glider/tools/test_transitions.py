"""Generate a regression fixture from the actual per-player update callback, including phase changes."""
import argparse
from pathlib import Path

from test_activation import function


PREAMBLE = r'''
#include "GlideCorrection.h"
#include "GlideLaunch.h"
#include "GliderVariants.h"
#include <cmath>
#include <cstdint>
#include <iostream>
#include <memory>
#include <stdexcept>
#include <string>
using namespace GoblinGlider;
using uint32 = std::uint32_t;
using uint64 = std::uint64_t;
constexpr uint32 SPELL_GOBLIN_GLIDER = 126389;
struct Position
{
    float x = 0, y = 0, z = 100;
    float GetPositionX() const { return x; }
    float GetPositionY() const { return y; }
    float GetPositionZ() const { return z; }
    float GetOrientation() const { return 0; }
    double GetExactDist(Position const* other) const
    { return std::hypot(x - other->x, y - other->y, z - other->z); }
};
struct WorldLocation : Position
{
    uint32 map = 530;
    uint32 GetMapId() const { return map; }
};
struct Settings { uint32 CooldownMs = 180000, AckTimeoutMs = 1500, LandingConfirmationMs = 200; };
std::shared_ptr<Settings> testSettings = std::make_shared<Settings>();
auto GetSettings() { return testSettings; }
uint64 now = 3000;
uint64 NowMs() { return now; }
struct State
{
    bool Active = true, TeleportPending = false, ContactPending = false, ExternalTrajectory = false;
    bool FlightObserved = true, ImpulseSent = true, NativeAckSeen = true, ClientAckSeen = true;
    uint64 GroundContactSinceMs = 0;
    uint32 MapId = 530, PhaseMask = 1, GliderItem = 109076, GrantedDurationMs = 180000;
    uint64 ExternalImpulseMs = 0, GroundJumpMs = 0, StartedMs = 1000;
    Position TeleportSource, ContactPosition, CorrectionPosition;
    WorldLocation TeleportDestination;
    GlideLaunch Launch;
    GlideCorrection Correction;
    std::shared_ptr<Settings> Config = testSettings, CooldownConfig = testSettings;
};
struct Map { bool water = false; bool IsUnderWater(uint32,float,float,float,float) const { return water; } };
struct Player : Position
{
    State state;
    Map map;
    uint32 mapId = 530, phase = 1, stops = 0;
    bool compatible = true, allowed = true, mainAura = true, visualAura = true;
    bool alive = true, world = true, teleport = false, falling = true, nearGround = false;
    std::string reason;
    struct Session { bool kicked = false; void KickPlayer(char const*) { kicked = true; } } session;
    Map* FindMap() { return &map; }
    uint32 GetMapId() const { return mapId; }
    uint32 GetPhaseMask() const { return phase; }
    WorldLocation const& GetTeleportDest() const { return state.TeleportDestination; }
    Position const& GetPosition() const { return *this; }
    float GetCollisionHeight() const { return 2; }
    bool IsAlive() const { return alive; }
    bool IsInWorld() const { return world; }
    bool IsBeingTeleported() const { return teleport; }
    bool IsFlying() const { return false; }
    bool GetTransport() const { return false; }
    bool IsFalling() const { return falling; }
    bool HasAura(uint32 id) const { return id == SPELL_GOBLIN_GLIDER ? mainAura : visualAura; }
    bool TeleportTo(uint32,float,float,float,float) { teleport = true; return true; }
    Session* GetSession() { return &session; }
    void RemoveSpellCooldown(uint32, bool) { }
};
State* FindState(Player* player) { return &player->state; }
void ResetConfiguredCooldown(Player*) { }
bool IsCompatible(Player* player, Settings const&) { return player->compatible; }
bool IsLocationAllowed(Player* player, Settings const&, Position const&) { return player->allowed; }
bool IsNearGround(Player* player, Position const&) { return player->nearGround; }
void Stop(Player* player, char const* reason) { ++player->stops; player->state.Active = false; player->reason = reason; }
#define LOG_WARN(...) ((void)0)
#define LOG_ERROR(...) ((void)0)
struct Callback
{
    /* PRODUCTION_CALLBACK */
};
'''

TESTS = r'''
unsigned checks = 0;
void Require(bool value)
{
    ++checks;
    if (!value) throw std::runtime_error("transition check " + std::to_string(checks));
}
int main()
{
    try
    {
        Callback callback;
        Player player;
        player.state.Launch.Commit(1000, -15, 180000);
        auto const expiry = player.state.Launch.ExpiresMs;
        for (uint32 phase : {2u, 1u, 16u, 32u, 0xFFFFFFFFu, 1u})
        {
            player.phase = phase;
            callback.OnPlayerBeforeUpdate(&player, 16);
            Require(player.state.Active && player.stops == 0);
            Require(player.state.PhaseMask == phase);
            Require(player.state.StartedMs == 1000 && player.state.GrantedDurationMs == 180000);
            Require(player.state.Launch.Used && player.state.Launch.ExpiresMs == expiry);
            Require(player.state.ImpulseSent && player.state.NativeAckSeen && player.state.ClientAckSeen);
        }
        for (unsigned kind = 0; kind < 7; ++kind)
        {
            Player restricted;
            if (kind == 0) restricted.mapId = 1;
            if (kind == 1) restricted.allowed = false;
            if (kind == 2) restricted.compatible = false;
            if (kind == 3) restricted.mainAura = false;
            if (kind == 4) restricted.visualAura = false;
            if (kind == 5) restricted.state.Config = std::make_shared<Settings>();
            if (kind == 6) restricted.state.ClientAckSeen = false;
            callback.OnPlayerBeforeUpdate(&restricted, 16);
            Require(!restricted.state.Active && restricted.stops == 1);
        }
        now = 181000;
        callback.OnPlayerBeforeUpdate(&player, 16);
        Require(!player.state.Active && player.reason == "duration expired");
        now = 3000;
        Player correction;
        correction.state.Active = false;
        correction.state.Correction.Begin(now);
        correction.phase = 2;
        callback.OnPlayerBeforeUpdate(&correction, 16);
        Require(!correction.state.Correction.IsPending() && !correction.teleport);
        Player landing;
        landing.falling = false;
        landing.nearGround = true;
        landing.state.ContactPending = true;
        landing.state.ContactPosition = landing;
        landing.state.Launch.Commit(1000, 7, 180000);
        callback.OnPlayerBeforeUpdate(&landing, 16);
        Require(landing.state.Active && landing.state.Launch.Used);
        now += 100;
        landing.falling = true;
        callback.OnPlayerBeforeUpdate(&landing, 16);
        Require(landing.state.Active && !landing.state.GroundContactSinceMs && landing.state.Launch.Used);
        landing.falling = false;
        callback.OnPlayerBeforeUpdate(&landing, 16);
        now += testSettings->LandingConfirmationMs + 649;
        callback.OnPlayerBeforeUpdate(&landing, 16);
        Require(landing.state.Active);
        now += 1;
        callback.OnPlayerBeforeUpdate(&landing, 16);
        Require(!landing.state.Active && !landing.state.Launch.Used && landing.reason == "confirmed landing");
        std::cout << "PASS: " << checks << " phase continuity, unchanged trip limits, cancellation and correction checks.\n";
    }
    catch (std::exception const& error) { std::cerr << error.what() << '\n'; return 1; }
}
'''


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path(__file__).resolve().parents[1] / "src/GoblinGlider.cpp")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    source = args.source.read_text(encoding="utf-8")
    callback = function(source, "void OnPlayerBeforeUpdate(", "    ").replace(" override", "")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(PREAMBLE.replace("    /* PRODUCTION_CALLBACK */", callback) + TESTS,
                          encoding="utf-8", newline="\n")
    print(args.output)
