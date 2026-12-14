"""Compile the real glider water predicate, item-use gate and spell check against engine adapters."""
import argparse
from pathlib import Path


def function(source, name, indent=""):
    start = source.index(indent + name)
    return source[start:source.index("\n" + indent + "}", start) + len(indent) + 2]


PREAMBLE = r'''
#include <algorithm>
#include <atomic>
#include <cstdint>
#include <iostream>
#include <memory>
#include <stdexcept>
#include <string>
#include <vector>
#include "GliderVariants.h"
using namespace GoblinGlider;
using uint8 = std::uint8_t;
using uint32 = std::uint32_t;
using uint64 = std::uint64_t;
enum SpellCastResult
{
    SPELL_CAST_OK, SPELL_FAILED_CANT_DO_THAT_RIGHT_NOW, SPELL_FAILED_NOT_READY,
    SPELL_FAILED_ITEM_NOT_READY, SPELL_FAILED_AFFECTING_COMBAT, SPELL_FAILED_NOT_IN_CONTROL,
    SPELL_FAILED_NOT_HERE, SPELL_FAILED_ONLY_ABOVEWATER
};
enum : uint32
{
    SPELL_GOBLIN_GLIDER = 126389, ITEM_GOBLIN_GLIDER = 109076,
    MOVEMENTFLAG_SWIMMING = 1, MOVEMENTFLAG_WATERWALKING = 2,
    UNIT_STATE_ROOT = 1, UNIT_STATE_STUNNED = 2, UNIT_STATE_FLEEING = 4, UNIT_STATE_CONFUSED = 8,
    PLAYERHOOK_CAN_PLAYER_USE_PRIVATE_CHAT, PLAYERHOOK_ON_BEFORE_UPDATE, PLAYERHOOK_ON_LOGIN,
    PLAYERHOOK_ON_BEFORE_LOGOUT, PLAYERHOOK_ON_PLAYER_JUST_DIED, PLAYERHOOK_ON_MAP_CHANGED,
    PLAYERHOOK_ON_BEFORE_TELEPORT, PLAYERHOOK_CAN_CAST_ITEM_USE_SPELL
};
struct Settings { bool Enabled = true, AllowCombat = false; uint32 DurationMs = 180000; };
std::atomic<bool> SpellDataReady = true;
std::shared_ptr<Settings> GetSettings() { return std::make_shared<Settings>(); }
uint64 NowMs() { return 1000; }
struct State
{
    bool ClientReady = true, Active = false;
    struct { bool IsPending() const { return false; } } Correction;
    struct { uint32 RemainingMs(uint64, uint32 duration) const { return duration; } } Launch;
};
struct Player;
struct Unit
{
    virtual ~Unit() = default;
    virtual Player* ToPlayer() { return nullptr; }
};
struct Session
{
    bool PlayerLogout() const { return false; }
    std::vector<std::string> messages;
    std::vector<uint8> castCounts;
    std::vector<SpellCastResult> failures;
};
struct Position { };
struct Player : Unit
{
    bool inWater = false, underWater = false, compatible = true, allowed = true, hasItem = true;
    bool cooldown = false, combat = false;
    bool mounted = false, taxi = false, vehicle = false, transport = false, rooted = false, charmed = false;
    uint32 unitState = 0;
    Player* m_mover = this;
    struct Spline { bool Finalized() const { return true; } } spline;
    Spline* movespline = &spline;
    uint32 ownedItem = 109076;
    uint32 movementFlags = 0;
    struct { LiquidStatus Status = LIQUID_MAP_NO_WATER; } liquid;
    State state;
    Session session;
    Player* ToPlayer() override { return this; }
    bool IsInWater() const { return inWater; }
    bool IsUnderWater() const { return underWater; }
    bool HasUnitMovementFlag(uint32 mask) const { return (movementFlags & mask) != 0; }
    auto const& GetLiquidData() const { return liquid; }
    Session* GetSession() { return &session; }
    Position GetPosition() const { return {}; }
    bool IsInCombat() const { return combat; }
    bool HasSpellCooldown(uint32) const { return cooldown; }
    bool HasItemCount(uint32 item, uint32) const { return hasItem && item == ownedItem; }
    bool IsInWorld() const { return compatible; }
    bool IsDuringRemoveFromWorld() const { return false; }
    bool IsAlive() const { return true; }
    bool IsBeingTeleported() const { return false; }
    bool IsClientControlled(Player*) const { return true; }
    bool IsCharmed() const { return charmed; }
    bool IsMounted() const { return mounted; }
    bool IsInFlight() const { return taxi; }
    bool GetVehicle() const { return vehicle; }
    bool GetTransport() const { return transport; }
    bool IsRooted() const { return rooted; }
    bool HasUnitState(uint32 mask) const { return (unitState & mask) != 0; }
};
State* FindState(Player* player) { return player ? &player->state : nullptr; }
bool IsLocationAllowed(Player* player, Settings const&, Position const&) { return player->allowed; }
struct ChatHandler
{
    Session* session;
    explicit ChatHandler(Session* value) : session(value) { }
    void SendSysMessage(char const* message) { session->messages.emplace_back(message); }
};
struct Item
{
    uint32 entry = ITEM_GOBLIN_GLIDER;
    uint32 GetEntry() const { return entry; }
};
struct SpellCastTargets { };
struct SpellInfo { uint32 Id = SPELL_GOBLIN_GLIDER; };
struct SpellMgr
{
    SpellInfo info;
    SpellInfo const* GetSpellInfo(uint32 id) const { return id == info.Id ? &info : nullptr; }
} manager;
SpellMgr* sSpellMgr = &manager;
struct Spell
{
    static void SendCastResult(Player* player, SpellInfo const* info, uint8 count, SpellCastResult result)
    {
        if (info->Id != SPELL_GOBLIN_GLIDER) throw std::runtime_error("wrong failed spell");
        player->session.castCounts.push_back(count);
        player->session.failures.push_back(result);
    }
};
struct PlayerScript
{
    std::vector<uint32> enabled;
    PlayerScript(char const*, std::initializer_list<uint32> hooks) : enabled(hooks) { }
    virtual bool OnPlayerCanCastItemUseSpell(Player*, Item*, SpellCastTargets const&, uint8, uint32) { return true; }
    virtual ~PlayerScript() = default;
};
struct CastCheck
{
    Unit* caster = nullptr;
    Item* castItem = nullptr;
    Unit* GetCaster() const { return caster; }
    Item* GetCastItem() const { return castItem; }
    /* ACTUAL_CHECK_CAST */
};
'''

TESTS = r'''
unsigned checks = 0;
void Require(bool value)
{
    ++checks;
    if (!value) throw std::runtime_error("activation check " + std::to_string(checks) + " failed");
}
int main()
{
    try
    {
        GliderPlayerScript gate;
        Require(std::find(gate.enabled.begin(), gate.enabled.end(), PLAYERHOOK_CAN_CAST_ITEM_USE_SPELL)
            != gate.enabled.end());
        Item glider, other{123};
        SpellCastTargets targets;
        for (unsigned scenario = 0; scenario < 6; ++scenario)
        {
            Player player;
            player.inWater = scenario == 0;
            player.underWater = scenario == 1;
            player.movementFlags = scenario == 2 ? MOVEMENTFLAG_SWIMMING : 0;
            if (scenario >= 3)
                player.liquid.Status = scenario == 3 ? LIQUID_MAP_IN_WATER
                    : scenario == 4 ? LIQUID_MAP_UNDER_WATER : LIQUID_MAP_WATER_WALK;
            CastCheck direct{&player};
            Require(CheckActivation(&player, *GetSettings(), true) == SPELL_FAILED_ONLY_ABOVEWATER);
            Require(!gate.OnPlayerCanCastItemUseSpell(&player, &glider, targets, 17, 0));
            Require(player.session.failures == std::vector<SpellCastResult>({SPELL_FAILED_ONLY_ABOVEWATER}));
            Require(player.session.castCounts == std::vector<uint8>({17}));
            Require(player.session.messages.size() == 1);
            Require(player.session.messages[0]
                == "You cannot deploy your Goblin Glider while in or walking on water.");
            Require(!player.state.Active && !player.cooldown);
            Require(gate.OnPlayerCanCastItemUseSpell(&player, &other, targets, 18, 0));
            Require(player.session.messages.size() == 1 && player.session.failures.size() == 1);
            Require(direct.CheckCast() == SPELL_FAILED_ONLY_ABOVEWATER);
            Require(player.session.messages.size() == 2);
            player.inWater = player.underWater = false;
            player.movementFlags = 0;
            player.liquid.Status = LIQUID_MAP_ABOVE_WATER;
            Require(gate.OnPlayerCanCastItemUseSpell(&player, &glider, targets, 19, 0));
            Require(direct.CheckCast() == SPELL_CAST_OK);
            Require(player.session.messages.size() == 2 && player.session.failures.size() == 1);
        }
        Player dry;
        dry.movementFlags = MOVEMENTFLAG_WATERWALKING; // The aura on land is not water-surface contact.
        CastCheck direct{&dry};
        Require(gate.OnPlayerCanCastItemUseSpell(&dry, &glider, targets, 20, 0));
        Require(direct.CheckCast() == SPELL_CAST_OK && dry.session.messages.empty());
        dry.liquid.Status = LIQUID_MAP_WATER_WALK;
        for (uint8 count = 0; count < 100; ++count)
            Require(!gate.OnPlayerCanCastItemUseSpell(&dry, &glider, targets, count, 0));
        Require(!dry.cooldown && !dry.state.Active && dry.session.failures.size() == 100);
        for (auto const& variant : GliderVariants)
        {
            Player player;
            player.ownedItem = variant.Item;
            Item themed{variant.Item};
            CastCheck variantCast{&player};
            Require(variantCast.CheckCast() == (variant.Consumable ? SPELL_FAILED_ITEM_NOT_READY : SPELL_CAST_OK));
            variantCast.castItem = &themed;
            Require(variantCast.CheckCast() == SPELL_CAST_OK);
            Require(gate.OnPlayerCanCastItemUseSpell(&player, &themed, targets, 1, 0));
            player.liquid.Status = LIQUID_MAP_WATER_WALK;
            Require(!gate.OnPlayerCanCastItemUseSpell(&player, &themed, targets, 2, 0));
            Require(player.session.failures == std::vector<SpellCastResult>({SPELL_FAILED_ONLY_ABOVEWATER}));
        }
        Player mounted;
        mounted.mounted = true;
        Require(CheckActivation(&mounted, *GetSettings(), true) == SPELL_CAST_OK);
        Require(CheckActivation(&mounted, *GetSettings(), false) == SPELL_FAILED_NOT_IN_CONTROL);
        mounted.cooldown = true;
        Require(CheckActivation(&mounted, *GetSettings(), true) == SPELL_FAILED_NOT_READY && mounted.mounted);
        mounted.cooldown = false;
        mounted.taxi = true;
        Require(CheckActivation(&mounted, *GetSettings(), true) == SPELL_FAILED_NOT_IN_CONTROL);
        mounted.taxi = false;
        mounted.vehicle = true;
        Require(CheckActivation(&mounted, *GetSettings(), true) == SPELL_FAILED_NOT_IN_CONTROL);
        mounted.vehicle = false;
        mounted.transport = true;
        Require(CheckActivation(&mounted, *GetSettings(), true) == SPELL_FAILED_NOT_IN_CONTROL);
        std::cout << "PASS: " << checks << " production activation checks; swimming, submersion, water walking, "
            "native failure identity, private message, dry/air recovery and unaffected other items.\n";
        return 0;
    }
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
    args = parser.parse_args()
    module = Path(__file__).resolve().parents[1]
    repo = module.parents[1]
    source = (module / "src/GoblinGlider.cpp").read_text(encoding="utf-8")
    player = (repo / "src/server/game/Entities/Player/Player.cpp").read_text(encoding="utf-8")
    start = player.index("void Player::CastItemUseSpell(")
    item_path = player[start:player.index("\n}", start)]
    assert item_path.index("OnPlayerCanCastItemUseSpell(") < item_path.index("new Spell(")
    liquid = (repo / "src/server/game/Grids/GridTerrainData.h").read_text(encoding="utf-8")
    start = liquid.index("enum LiquidStatus : uint32")
    liquid_enum = liquid[start:liquid.index("\n};", start) + 3]
    masks = "\n".join(line for line in liquid.splitlines() if line.startswith("#define MAP_LIQUID_STATUS_"))
    preamble = PREAMBLE.replace("struct Settings", liquid_enum + "\n" + masks + "\nstruct Settings", 1)
    preamble = preamble.replace("    /* ACTUAL_CHECK_CAST */", "    /* CHECK_CAST_BODY */")
    # Place the cast adapter after the production functions it calls.
    preamble, cast = preamble.split("struct CastCheck", 1)
    cast = "struct CastCheck" + cast
    cast = cast.replace("    /* CHECK_CAST_BODY */", function(source, "SpellCastResult CheckCast()", "    "))
    constructor = source[source.index("    GliderPlayerScript()"):
                         source.index("    bool OnPlayerCanCastItemUseSpell(")]
    item_gate = function(source, "bool OnPlayerCanCastItemUseSpell(", "    ")
    body = "\n".join(function(source, name) for name in
                     ("GliderVariant const* FindOwnedGlider(", "bool HasWaterContact(",
                      "void ReportWaterRestriction(", "bool IsCompatible(", "SpellCastResult CheckActivation("))
    item_class = "class GliderPlayerScript final : public PlayerScript\n{\npublic:\n"
    item_class += constructor + item_gate + "\n};\n"
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(preamble + body + cast + item_class + TESTS, encoding="utf-8", newline="\n")
    print("Verified pre-spell item gate; generated production activation callbacks: " + str(args.output))


if __name__ == "__main__":
    main()
