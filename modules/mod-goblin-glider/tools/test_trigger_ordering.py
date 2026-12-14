"""Generate a small C++ regression executable from the production spell callbacks.

The adapter models the verified core phase order, not client physics. It compiles the
actual main/helper class bodies without copying their callback implementations. Build
the emitted .cpp with C++20; its exit status is the test result. --source permits a
pre-fix source file as a negative control without editing the working tree.
"""

import argparse
from pathlib import Path


def function(source, signature, following):
    return source[source.index(signature):source.index(following, source.index(signature))]


def spell_class(source, name):
    start = source.index(f"class {name} : public SpellScript")
    return source[start:source.index("\n};", start) + 3]


PREAMBLE = r'''
#include <cstdint>
#include <functional>
#include <iostream>
#include <memory>
#include <stdexcept>
#include <string>
#include <vector>
#include "GliderVariants.h"
using namespace GoblinGlider;

using uint32 = std::uint32_t;
enum SpellEffIndex { EFFECT_0, EFFECT_1, EFFECT_2 };
enum SpellCastResult { SPELL_CAST_OK, SPELL_FAILED_ONLY_ABOVEWATER, SPELL_FAILED_ITEM_NOT_READY };
constexpr uint32 SPELL_GOBLIN_GLIDER = 126389;
constexpr uint32 SPELL_FORWARD_THRUST = 126408;
constexpr uint32 SPELL_EFFECT_DUMMY = 3;
constexpr uint32 SPELL_EFFECT_TRIGGER_SPELL = 64;
constexpr uint32 SPELL_AURA_MOUNTED = 78;
std::size_t checks = 0;
void Require(bool result)
{
    ++checks;
    if (!result)
        throw std::runtime_error("production spell phase regression failed");
}
struct Settings { bool Debug = true; uint32 CooldownMs = 0; };
struct State
{
    bool Active = false;
    bool ImpulseSent = false;
    uint32 Token = 1;
    std::shared_ptr<Settings> Config = std::make_shared<Settings>();
};
struct Player;
struct Unit
{
    virtual ~Unit() = default;
    virtual Player* ToPlayer() { return nullptr; }
};
struct Player : Unit
{
    State state;
    bool aura = false;
    bool featherFall = false;
    bool mounted = false;
    unsigned dismounts = 0;
    void RemoveAurasByType(uint32 type) { Require(type == SPELL_AURA_MOUNTED); mounted = false; }
    void Dismount() { ++dismounts; mounted = false; }
    unsigned helperCasts = 0;
    unsigned impulses = 0;
    unsigned cooldowns = 0;
    std::vector<std::string> events;
    Player* ToPlayer() override { return this; }
    bool HasAura(uint32 spell) const { return spell == SPELL_GOBLIN_GLIDER && aura; }
    void CastSpell(Player*, uint32, bool);
};
State* FindState(Player* player) { return player ? &player->state : nullptr; }
std::shared_ptr<Settings> GetSettings() { return std::make_shared<Settings>(); }
SpellCastResult CheckActivation(Player*, Settings const&, bool) { return SPELL_CAST_OK; }
GliderVariant const* FindOwnedGlider(Player*) { return &GliderVariants.front(); }
void ReportWaterRestriction(Player* player) { player->events.push_back("water restriction"); }
void ApplyCooldown(Player* player, uint32)
{
    ++player->cooldowns;
    player->events.push_back("cooldown");
}
// The existing impulse path is represented only as an observable sink. The callbacks below are real source.
void ApplyInitialImpulse(Player* player)
{
    if (!player || !player->state.Active || !player->aura || player->state.ImpulseSent)
        return;
    Require(player->featherFall);
    player->state.ImpulseSent = true;
    ++player->impulses;
    player->events.push_back("impulse");
    player->events.push_back("START");
}
struct SpellScript;
template<class Callback> struct Hooks
{
    std::vector<Callback> callbacks;
    void operator+=(Callback callback) { callbacks.push_back(callback); }
};
using Action = std::function<void(SpellScript*)>;
using Check = std::function<SpellCastResult(SpellScript*)>;
struct Effect
{
    std::function<void(SpellScript*, SpellEffIndex)> call;
    SpellEffIndex index;
    uint32 effect;
};
struct SpellScript
{
    virtual ~SpellScript() = default;
    virtual void Register() = 0;
    Unit* caster = nullptr;
    Unit* hit = nullptr;
    uint32 prevented = 0;
    Hooks<Check> OnCheckCast;
    Hooks<Effect> OnEffectLaunch, OnEffectLaunchTarget, OnEffectHitTarget;
    Hooks<Action> BeforeCast, AfterHit, AfterCast;
    Unit* GetCaster() { return caster; }
    void* GetCastItem() { return nullptr; }
    Unit* GetHitUnit() { return hit; }
    void PreventHitDefaultEffect(SpellEffIndex index) { prevented |= 1u << index; }
};
template<class T> Action MakeAction(void (T::*method)())
{
    return [method](SpellScript* script) { (static_cast<T*>(script)->*method)(); };
}
template<class T> Check MakeCheck(SpellCastResult (T::*method)())
{
    return [method](SpellScript* script) { return (static_cast<T*>(script)->*method)(); };
}
template<class T> Effect MakeEffect(void (T::*method)(SpellEffIndex), SpellEffIndex index, uint32 effect)
{
    return { [method](SpellScript* script, SpellEffIndex i) { (static_cast<T*>(script)->*method)(i); }, index, effect };
}
#define PrepareSpellScript(Name) public:
#define SpellCheckCastFn(Method) MakeCheck(&Method)
#define SpellCastFn(Method) MakeAction(&Method)
#define SpellHitFn(Method) MakeAction(&Method)
#define SpellEffectFn(Method, Index, EffectId) MakeEffect(&Method, Index, EffectId)
#define LOG_INFO(...) ((void)0)
'''

DRIVER = r'''
void Fire(SpellScript& script, Hooks<Action>& hooks)
{
    for (auto const& callback : hooks.callbacks)
        callback(&script);
}
void Fire(SpellScript& script, Hooks<Effect>& hooks, SpellEffIndex index, uint32 effect)
{
    for (auto const& callback : hooks.callbacks)
        if (callback.index == index && callback.effect == effect)
            callback.call(&script, index);
}
void Player::CastSpell(Player* target, uint32 spell, bool triggered)
{
    Require(target == this && spell == SPELL_FORWARD_THRUST && triggered);
    ++helperCasts;
    events.push_back("helper");
    spell_goblin_glider_forward_thrust helper;
    helper.caster = this;
    helper.hit = target;
    helper.Register();
    Fire(helper, helper.OnEffectHitTarget, EFFECT_0, SPELL_EFFECT_DUMMY);
}
void Prepare(spell_goblin_glider& script, Player& player)
{
    script.caster = &player;
    script.hit = &player;
    script.Register();
}
void CoreLaunchPhases(spell_goblin_glider& script, Player& player)
{
    // Spell::cast calls HandleLaunchPhase BEFORE handle_immediate / aura HIT_TARGET.
    for (auto* hooks : { &script.OnEffectLaunch, &script.OnEffectLaunchTarget })
    {
        script.prevented = 0;
        Fire(script, *hooks, EFFECT_2, SPELL_EFFECT_TRIGGER_SPELL);
        if (!(script.prevented & (1u << EFFECT_2)))
            player.CastSpell(&player, SPELL_FORWARD_THRUST, true);
        Require(script.prevented == (1u << EFFECT_2));
    }
    Require(player.helperCasts == 0 && player.impulses == 0);
}
int main()
{
    try
    {
        Player player;
        spell_goblin_glider script;
        Prepare(script, player);
        player.mounted = true;
        Fire(script, script.BeforeCast);
        Require(!player.mounted && player.dismounts == 1 && !player.aura && !player.helperCasts);
        CoreLaunchPhases(script, player);
        // Actual ordered aura effects in DoSpellHitOnUnit establish these before AfterHit.
        player.featherFall = true;
        player.aura = true;
        player.state.Active = true;
        player.events.push_back("begin");
        Fire(script, script.AfterHit);
        Fire(script, script.AfterCast);
        Require(player.events == std::vector<std::string>({ "begin", "helper", "impulse", "START", "cooldown" }));
        Require(player.helperCasts == 1 && player.impulses == 1 && player.cooldowns == 1);
        for (unsigned i = 0; i < 10000; ++i)
            Fire(script, script.AfterHit);
        Require(player.helperCasts == 1 && player.impulses == 1);

        for (unsigned mode = 0; mode < 3; ++mode)
        {
            Player canceled;
            Unit foreign;
            spell_goblin_glider refused;
            Prepare(refused, canceled);
            CoreLaunchPhases(refused, canceled);
            canceled.featherFall = true;
            canceled.aura = mode != 0;
            canceled.state.Active = mode != 1;
            if (mode == 2)
                refused.hit = &foreign;
            Fire(refused, refused.AfterHit);
            Fire(refused, refused.AfterCast);
            Require(canceled.helperCasts == 0 && canceled.impulses == 0 && canceled.cooldowns == 0);
        }
        std::cout << "Production spell callback sequencing: " << checks
            << " checks passed; both launch modes suppressed, one post-aura helper/impulse/START, "
            << "10000 replays and canceled/foreign-hit cases passed.\n";
        return 0;
    }
    catch (std::exception const& error)
    {
        std::cerr << error.what() << " at check " << checks << '\n';
        return 1;
    }
}
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source", type=Path)
    args = parser.parse_args()
    module = Path(__file__).resolve().parents[1]
    root = module.parents[1]
    spell = (root / "src/server/game/Spells/Spell.cpp").read_text(encoding="utf-8")
    effects = (root / "src/server/game/Spells/SpellEffects.cpp").read_text(encoding="utf-8")
    cast = function(spell, "void Spell::cast(", "void Spell::handle_immediate()")
    assert cast.index("HandleLaunchPhase();") < cast.index("handle_immediate();")
    assert cast.index("CallScriptBeforeCastHandlers();") < cast.index("HandleLaunchPhase();")
    trigger = function(effects, "void Spell::EffectTriggerSpell(", "void Spell::EffectTriggerMissileSpell(")
    assert "effectHandleMode != SPELL_EFFECT_HANDLE_LAUNCH_TARGET" in trigger
    assert "effectHandleMode != SPELL_EFFECT_HANDLE_LAUNCH)" in trigger
    aura = function(effects, "void Spell::EffectApplyAura(", "void Spell::EffectApplyAreaAura(")
    assert "effectHandleMode != SPELL_EFFECT_HANDLE_HIT_TARGET" in aura
    hit = function(spell, "void Spell::DoAllEffectOnTarget(TargetInfo*", "SpellMissInfo Spell::DoSpellHitOnUnit(")
    assert hit.index("DoSpellHitOnUnit(") < hit.index("CallScriptAfterHitHandlers();")
    source = (args.source or module / "src/GoblinGlider.cpp").read_text(encoding="utf-8")
    body = "\n".join(spell_class(source, name) for name in
                     ["spell_goblin_glider", "spell_goblin_glider_forward_thrust"])
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(PREAMBLE + body + DRIVER, encoding="utf-8", newline="\n")
    print(f"Verified core phase contract; generated actual production callback harness: {args.output}")


if __name__ == "__main__":
    main()
