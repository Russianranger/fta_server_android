"""Shared production cooldown and queued-counter fixtures, including custom charge pools."""


def build_cases(definition):
    support = r'''
namespace SharedRotationCases
{
using Milliseconds = std::chrono::milliseconds;
using TimePoint = std::chrono::steady_clock::time_point;
int64 now = 0;
namespace GameTime { TimePoint Now() { return TimePoint{Milliseconds{now}}; } }
constexpr uint32 DAY = 86400, IN_MILLISECONDS = 1000, SPELL_ATTR6_NO_CATEGORY_COOLDOWN_MODS = 1;
constexpr uint32 SPELL_CAST_OK = 0;
enum class BotActionTypes { BOT_ACTION_SPELLCAST };
#define BOT_LOG_ERROR(...) do {} while (false)
struct Unit
{
    bool world = true, alive = true, phase = true, casting = true, los = true, melee = true;
    int map = 1;
    float distance = 10.0f;
    bool IsInWorld() const { return world; }
    bool IsAlive() const { return alive; }
    bool InSamePhase(Unit const*) const { return phase; }
    int FindMap() const { return map; }
    bool IsNonMeleeSpellCast(bool, bool, bool) const { return casting; }
    bool IsWithinLOSInMap(Unit const* target) const { return target->los; }
    bool IsWithinMeleeRange(Unit const* target) const { return target->melee; }
    float GetDistance(Unit const* target) const { return target->distance; }
};
struct SpellEffectInfo
{
    float radius = 0;
    bool IsEffect() const { return radius > 0; }
    float CalcRadius(Unit*) const { return radius; }
};
struct SpellInfo
{
    uint32 Id = 0, RecoveryTime = 0, CategoryRecoveryTime = 0, category = 0;
    uint32 StartRecoveryCategory = 0, StartRecoveryTime = 0, castTime = 0;
    bool noCategoryMods = false;
    float maxRange = 30, minRange = 0;
    SpellInfo const* base = nullptr;
    std::array<SpellEffectInfo, 3> Effects{};
    uint32 GetCategory() const { return category; }
    uint32 GetRecoveryTime() const { return std::max(RecoveryTime, CategoryRecoveryTime); }
    uint32 CalcCastTime() const { return castTime; }
    bool HasAttribute(uint32) const { return noCategoryMods; }
    SpellInfo const* GetFirstRankSpell() const { return base ? base : this; }
    SpellInfo const* TryGetSpellInfoOverride(Unit*) const { return this; }
    float GetMinRange() const { return minRange; }
};
struct SpellChargeDefinition
{
    uint32 SpellId = 0;
    uint8 MaxCharges = 2;
    uint32 RecoveryTime = 0, Category = 0;
};
struct Manager
{
    std::map<uint32, SpellInfo> spells;
    std::map<uint32, SpellChargeDefinition> definitions;
    SpellChargeDefinition const* GetSpellChargeDefinition(uint32 id) const
    {
        auto found = definitions.find(id);
        return found == definitions.end() ? nullptr : &found->second;
    }
    SpellInfo const* GetSpellInfo(uint32 id) const
    {
        auto found = spells.find(id);
        return found == spells.end() ? nullptr : &found->second;
    }
} manager;
Manager* sSpellMgr = &manager;
struct CastingUnitCheck
{
    static bool allowed;
    static bool CastInterruptionCheck(Unit const*, SpellInfo const*) { return allowed; }
};
bool CastingUnitCheck::allowed = true;
struct SharedBot
{
    struct BotSpell { uint32 spellId = 0, cooldown = 0; bool enabled = true; };
    Unit* me;
    std::map<uint32, BotSpell> _spells;
    std::unordered_map<uint32, SpellChargeState> _spellCharges;
    uint32 GC_Timer = 0, lastdiff = 0, recoveryReduction = 0, categoryReduction = 0;
    bool controlAllowed = true, castAllowed = true, free = false, queued = false;
    bool IAmFree() const { return free; }
    bool IsActionNext(BotActionTypes, uint32) const { return queued; }
    uint32 GetSpell(uint32 id) const
    {
        auto found = _spells.find(id);
        return found != _spells.end() && found->second.enabled ? found->second.spellId : 0;
    }
    uint32 GetSpellCooldown(uint32) const;
    uint32 GetSpellChargeCooldown(uint32) const;
    bool IsSpellReady(uint32, uint32, bool = true) const;
    void SetSpellCooldown(uint32, uint32);
    void ResetSpellCooldown(uint32);
    void SetSpellCategoryCooldown(SpellInfo const*, uint32, uint32 = 0);
    void _startSpellCooldown(SpellInfo const*, bool);
    uint32 GetItemSpellCooldown(uint32) const { return 0; }
    void ApplyBotSpellCooldownMods(SpellInfo const*, uint32& time)
    { time -= std::min(time, recoveryReduction); }
    void ApplyBotSpellCategoryCooldownMods(SpellInfo const*, uint32& time)
    { time -= std::min(time, categoryReduction); }
    bool CanExecuteQueuedCounter(Unit const*, SpellInfo const*) const;
    bool CanApplyControlSpell(Unit const*, SpellInfo const*, bool) const { return controlAllowed; }
    uint32 CheckBotCast(Unit const*, uint32) const { return castAllowed ? SPELL_CAST_OK : 1; }
    float CalcSpellMaxRange(uint32 id) const { return manager.spells.at(id).maxRange; }
};
'''
    path = "src/server/game/AI/NpcBots/bot_ai.cpp"
    bodies = definition(path, "static int64 GetBotSpellChargeTime()") + "\n"
    for signature in [
        "uint32 bot_ai::GetSpellCooldown(", "uint32 bot_ai::GetSpellChargeCooldown(",
        "bool bot_ai::IsSpellReady(", "void bot_ai::SetSpellCooldown(",
        "void bot_ai::ResetSpellCooldown(", "void bot_ai::_startSpellCooldown(",
        "void bot_ai::SetSpellCategoryCooldown(", "bool bot_ai::CanExecuteQueuedCounter(",
    ]:
        bodies += definition(path, signature).replace("bot_ai::", "SharedBot::") + "\n"
    bodies += r'''
void Run()
{
    Unit caster, target;
    SharedBot ai{&caster};
    auto spell = [](uint32 id, uint32 rec, uint32 category, uint32 catrec)
    {
        SpellInfo info;
        info.Id = id; info.RecoveryTime = rec; info.category = category; info.CategoryRecoveryTime = catrec;
        info.StartRecoveryCategory = 133; info.StartRecoveryTime = 1500;
        return info;
    };
    manager.spells[980] = spell(980, 0, 0, 0);
    manager.spells[686] = spell(686, 0, 0, 0);
    ai._spells[980].spellId = 980; ai._spells[686].spellId = 686;
    ai._startSpellCooldown(&manager.spells.at(980), true);
    expect(ai.GetSpellCooldown(686) == 0, "instant curse recreated an unhasted category GCD");
    ai.GC_Timer = 1000;
    expect(!ai.IsSpellReady(686, 0), "hasted GCD was bypassed");
    ai.GC_Timer = 0;
    expect(ai.IsSpellReady(686, 0), "hasted GCD left a hidden 1500ms lockout");

    manager.spells[19434] = spell(19434, 0, 85, 10000);
    manager.spells[2643] = spell(2643, 0, 85, 10000);
    manager.spells[999] = spell(999, 0, 85, 10000);
    for (uint32 id : {19434, 2643, 999}) ai._spells[id].spellId = id;
    manager.definitions[19434] = {19434, 2, 0, 85};
    manager.definitions[2643] = manager.definitions.at(19434);
    ai._startSpellCooldown(&manager.spells.at(19434), false);
    expect(ai.IsSpellReady(19434, 0) && ai.IsSpellReady(2643, 0), "first charge blocked shared pool members");
    expect(ai.GetSpellCooldown(999) == 10000, "unlinked category member escaped ordinary lockout");
    now = 3000;
    ai._startSpellCooldown(&manager.spells.at(2643), true);
    expect(!ai.IsSpellReady(19434, 0) && !ai.IsSpellReady(2643, 0), "shared two-charge pool exceeded capacity");
    expect(ai.GetSpellCooldown(19434) == 7000, "shared cooldown did not show earliest independent recovery");
    now = 9999;
    expect(!ai.IsSpellReady(19434, 100), "borrowed a future charge using update diff");
    now = 10000;
    expect(ai.IsSpellReady(19434, 0), "first independent charge did not recover");
    ai._startSpellCooldown(&manager.spells.at(19434), false);
    now = 13000;
    expect(ai.IsSpellReady(2643, 0), "second independent recovery was restarted by recast");
    ai._startSpellCooldown(&manager.spells.at(2643), true);
    expect(!ai.IsSpellReady(2643, 0), "third recast did not consume restored charge");
    ai.ResetSpellCooldown(19434);
    expect(ai.IsSpellReady(2643, 0), "Readiness did not reset linked charge pool");
    ai.SetSpellCooldown(2643, 4000);
    expect(!ai.IsSpellReady(2643, 0), "available charge bypassed an ordinary lockout");
    ai.SetSpellCooldown(2643, 0);
    manager.definitions[19434].RecoveryTime = 6000;
    manager.definitions[2643].RecoveryTime = 6000;
    ai.categoryReduction = 1000;
    ai._startSpellCooldown(&manager.spells.at(19434), false);
    auto const& state = ai._spellCharges.at(19434);
    expect(state.Recoveries().front().Duration == 5000, "SQL override did not precede category modifiers");
    ai.ResetSpellCooldown(19434);
    manager.spells[19434].RecoveryTime = 12000;
    ai.recoveryReduction = 2000;
    ai._startSpellCooldown(&manager.spells.at(19434), false);
    expect(ai._spellCharges.at(19434).Recoveries().front().Duration == 4000,
        "SQL override left a longer personal cooldown masking shared recovery");

    manager.spells[16166] = spell(16166, 0, 1202, 180000);
    manager.spells[16188] = spell(16188, 0, 1202, 120000);
    for (uint32 id : {16166, 16188}) ai._spells[id].spellId = id;
    manager.definitions[16166] = {16166, 3, 0, 1202};
    manager.definitions[16188] = manager.definitions.at(16166);
    ai.categoryReduction = 0;
    ai.recoveryReduction = 0;
    now = 20000;
    ai._startSpellCooldown(&manager.spells.at(16166), true);
    now = 21000;
    ai._startSpellCooldown(&manager.spells.at(16188), true);
    expect(ai.IsSpellReady(16166, 0) && ai.IsSpellReady(16188, 0),
        "two uses exhausted the three-charge Elemental Mastery/Nature's Swiftness pool");
    now = 22000;
    ai._startSpellCooldown(&manager.spells.at(16166), true);
    expect(!ai.IsSpellReady(16166, 0) && !ai.IsSpellReady(16188, 0),
        "Elemental Mastery/Nature's Swiftness exceeded their shared capacity");
    expect(ai.GetSpellCooldown(16166) == 119000,
        "the shared pool lost Nature's Swiftness's shorter native recovery");
    now = 141000;
    expect(ai.IsSpellReady(16166, 0) && ai.IsSpellReady(16188, 0),
        "Nature's Swiftness did not restore a charge usable by Elemental Mastery");
    ai._startSpellCooldown(&manager.spells.at(16188), true);
    now = 200000;
    expect(ai.IsSpellReady(16166, 0), "recasting the shared pool restarted the first Mastery charge");

    manager.spells[601394] = spell(601394, 12000, 1169, 0);
    manager.spells[601395] = spell(601395, 12000, 1169, 0);
    manager.spells[601395].base = &manager.spells.at(601394);
    manager.definitions[601394] = {601394, 2, 12000, 0};
    manager.definitions[601395] = manager.definitions.at(601394);
    ai._spells[601394].spellId = 601395;
    ai._startSpellCooldown(&manager.spells.at(601395), true);
    expect(ai.IsSpellReady(601394, 0), "higher custom rank failed to share first-rank pool");
    ai._startSpellCooldown(&manager.spells.at(601395), true);
    expect(!ai.IsSpellReady(601394, 0), "higher rank escaped pool exhaustion");
    ai.ResetSpellCooldown(601394);
    ai._spells[601394].enabled = false;
    expect(!ai.IsSpellReady(601394, 0), "available charges enabled a user-disabled spell");

    SpellInfo& fear = manager.spells[5782];
    fear = spell(5782, 0, 0, 0); ai._spells[5782].spellId = 5782;
    expect(ai.CanExecuteQueuedCounter(&target, &fear), "valid counter rejected");
    target.casting = false;
    expect(!ai.CanExecuteQueuedCounter(&target, &fear), "stale counter can cancel own cast");
    target.casting = true; target.alive = false;
    expect(!ai.CanExecuteQueuedCounter(&target, &fear), "dead counter target accepted");
    target.alive = true; target.los = false;
    expect(!ai.CanExecuteQueuedCounter(&target, &fear), "blocked LOS counter accepted");
    target.los = true; target.distance = 31;
    expect(!ai.CanExecuteQueuedCounter(&target, &fear), "out-of-range counter accepted");
    target.distance = 10; ai.controlAllowed = false;
    expect(!ai.CanExecuteQueuedCounter(&target, &fear), "immune control counter accepted");
    ai.controlAllowed = true; ai.castAllowed = false;
    expect(!ai.CanExecuteQueuedCounter(&target, &fear), "unaffordable or otherwise invalid counter accepted");
    ai.castAllowed = true; ai.GC_Timer = 1000;
    expect(!ai.CanExecuteQueuedCounter(&target, &fear), "counter bypassed GCD");
    ai.GC_Timer = 0; ai._spells[5782].enabled = false;
    expect(!ai.CanExecuteQueuedCounter(&target, &fear), "queued counter bypassed disabled ability");
    ai._spells[5782].enabled = true; CastingUnitCheck::allowed = false;
    expect(!ai.CanExecuteQueuedCounter(&target, &fear), "uninterruptible cast accepted");
    CastingUnitCheck::allowed = true; fear.maxRange = 0; fear.Effects[0].radius = 8;
    target.distance = 9;
    expect(!ai.CanExecuteQueuedCounter(&target, &fear), "self-centred control accepted beyond radius");
    target.distance = 7;
    expect(ai.CanExecuteQueuedCounter(&target, &fear), "valid self-centred counter rejected");
}
}
#undef BOT_LOG_ERROR
'''
    return support, bodies, "SharedRotationCases::Run();"
