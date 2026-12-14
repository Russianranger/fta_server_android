"""Focused fixtures that execute the Paladin/Druid production decision blocks."""

DRUID = "src/server/game/AI/NpcBots/bot_druid_ai.cpp"
PALADIN = "src/server/game/AI/NpcBots/bot_paladin_ai.cpp"


def between(text, first, following):
    start = text.index(first)
    return text[start:text.index(following, start)]


def build_cases(definition):
    attack = definition(DRUID, "void Attack(uint32 diff)")
    bear = definition(DRUID, "void doBearActions(Unit* mytar, uint32 diff)")
    cat = definition(DRUID, "void doCatActions(Unit* mytar, uint32 diff)")
    balance = definition(DRUID, "void doBalanceActions(Unit* mytar, uint32 diff)")
    hit = definition(DRUID, "void SpellHit(Unit* wcaster, SpellInfo const* spell) override")
    heal = definition(PALADIN, "bool HealTarget(Unit* target, uint32 diff) override")

    bash = between(attack, "//Bash", "BotStances need_form")
    mangle = between(bear, "// Mangle is a regular", "//Swipe (Bear)")
    roar = between(cat, "// Refresh Roar before", "\n            }\n\n            MoveBehind")
    bite = between(cat, "AuraEffect const* rip =", "//Finishers")
    pool = between(cat, "// Pool for the next finisher", "//Shred")
    solar = between(balance, "// Solar boosts Wrath", "//TODO: balance starfire")
    duration = between(hit, "// Extend the visible finisher only", "//Glyph of Berserk")
    plea = between(heal, "// Conserve mana during Plea", "//Lay on Hands")

    support = r'''
#include <map>
#include <vector>
namespace HybridRotationCases
{
enum
{
    BASH_1 = 5211, BEAR_FORM_1 = 5487, MANGLE_BEAR_1 = 33878, SAVAGE_ROAR_1 = 52610,
    SAVAGE_ROAR_BUFF = 62071, RIP_1 = 1079, FEROCIOUS_BITE_1 = 22568,
    WRATH_1 = 5176, ECLIPSE_SOLAR_BUFF = 48517, DIVINE_PLEA = 54428, OMEN_OF_CLARITY_BUFF = 16870,
    SPELL_AURA_DUMMY, SPELL_AURA_PERIODIC_DAMAGE, SPELL_AURA_MOD_STEALTH,
    SPELL_AURA_OBS_MOD_POWER, SPELLFAMILY_DRUID, SPELLFAMILY_PALADIN,
    DIMINISHING_STUN, DIMINISHING_LEVEL_IMMUNE = 3, SPELL_CAST_OK = 0,
    DRUID_BEAR_FORM = 5, EFFECT_0 = 0, POWER_ENERGY = 3
};
struct Aura
{
    int32 duration = 0, maximum = 0, amount = 30;
    uint32 id = 0;
    int32 GetDuration() const { return duration; }
    void SetDuration(int32 value) { duration = value; }
    void SetMaxDuration(int32 value) { maximum = value; }
    Aura* GetBase() const { return const_cast<Aura*>(this); }
    int32 GetAmount() const { return amount; }
    void ChangeAmount(int32 value) { amount = value; }
    uint32 GetId() const { return id; }
};
using AuraEffect = Aura;
struct SpellInfo;
struct Unit
{
    bool combat = true, melee = true, stunned = false, immune = false, stealth = false;
    bool casting = false;
    int dr = 0, power = 0;
    std::map<uint32, Aura> auras;
    bool IsInCombat() const { return combat; }
    bool IsNonMeleeSpellCast(bool, bool, bool) const { return casting; }
    bool IsWithinMeleeRange(Unit const*) const { return melee; }
    int GetDiminishing(int) const { return dr; }
    int GetMaxPower(int) const { return 100; }
    uint32 GetGUID() const { return 1; }
    bool HasAuraType(int) const { return stealth; }
    bool IsImmunedToSpell(SpellInfo const*, Unit const*) const { return immune; }
    bool HasAura(uint32 id) const { return auras.count(id); }
    Aura* GetAura(uint32 id)
    {
        auto found = auras.find(id);
        return found == auras.end() ? nullptr : &found->second;
    }
    AuraEffect* GetAuraEffect(uint32 id, int) { return GetAura(id); }
    AuraEffect* GetAuraEffect(int type, int, uint32, uint32, uint32, uint32 = 0)
    {
        return GetAura(type == SPELL_AURA_PERIODIC_DAMAGE ? RIP_1 :
            type == SPELL_AURA_OBS_MOD_POWER ? DIVINE_PLEA : SAVAGE_ROAR_1);
    }
    void RemoveAurasDueToSpell(uint32 id) { auras.erase(id); }
    void AddAura(uint32 id, int duration, int amount = 30)
    {
        auras[id] = { duration, duration, amount, id };
    }
};
struct SpellInfo
{
    SpellInfo const* TryGetSpellInfoOverride(Unit const*) const { return this; }
};
struct SpellManager
{
    SpellInfo spell;
    SpellInfo const* GetSpellInfo(uint32 id) const { return id ? &spell : nullptr; }
} manager;
SpellManager const* sSpellMgr = &manager;
struct Fixture
{
    Unit* me;
    int32 rage = 0, energy = 100, comboPoints = 0;
    int _form = 0;
    std::map<uint32, bool> enabled;
    std::map<uint32, int32> costs;
    std::vector<uint32> casts;
    bool failCast = false;
    uint32 GetSpell(uint32 id) const
    {
        auto found = enabled.find(id);
        return found == enabled.end() || found->second ? id : 0;
    }
    bool IsSpellReady(uint32 id, uint32, bool = true) const { return GetSpell(id) != 0; }
    int32 acost(uint32 id) const
    {
        auto found = costs.find(id);
        return found == costs.end() ? 0 : found->second;
    }
    bool CCed(Unit const* target, bool) const { return target->stunned; }
    bool CanApplyControlSpell(Unit const* target, SpellInfo const*) const { return !target->immune; }
    bool IsImmunedToMySpellEffect(Unit const* target, SpellInfo const*, int) const { return target->immune; }
    void getrage() { rage = me->power; }
    bool doCast(Unit*, uint32 id)
    {
        if (failCast || !id)
            return false;
        if (id == BASH_1 && me->power < acost(BASH_1))
            return false;
        casts.push_back(id);
        if (id == BEAR_FORM_1)
        {
            _form = DRUID_BEAR_FORM;
            me->power = 100;
        }
        return true;
    }
    bool Bash(Unit* mytar, uint32 diff);
    bool Mangle(Unit* mytar, uint32 diff, bool isRegenActive);
    bool Roar(Unit* mytar, uint32 diff);
    bool SafeBite(Unit* mytar);
    bool Pool(bool canRip);
    bool Solar(Unit* mytar, uint32 diff, bool can_do_nature);
    bool HealDuringPlea(int hp, int xppct);
    void RoarDuration(uint32 spellId);
};
}
'''
    bodies = "\nnamespace HybridRotationCases\n{\n"
    for signature, source in (
        ("bool Fixture::Bash(Unit* mytar, uint32 diff)", bash),
        ("bool Fixture::Mangle(Unit* mytar, uint32 diff, bool isRegenActive)", mangle),
        ("bool Fixture::Roar(Unit* mytar, uint32 diff)", roar),
        ("bool Fixture::Pool(bool canRip)", pool),
        ("bool Fixture::Solar(Unit* mytar, uint32 diff, bool can_do_nature)", solar),
    ):
        bodies += signature + "\n{\n" + source.replace("return;", "return true;") + "return false;\n}\n"
    bodies += "bool Fixture::SafeBite(Unit* mytar)\n{\n" + bite + "return safeBite;\n}\n"
    bodies += "bool Fixture::HealDuringPlea(int hp, int xppct)\n{\n" + plea + "return true;\n}\n"
    bodies += "void Fixture::RoarDuration(uint32 spellId)\n{\n" + duration + "\n}\n}\n"
    tests = r'''
{
    using namespace HybridRotationCases;
    HybridRotationCases::Unit caster, target;
    Fixture ai{ &caster };
    caster.AddAura(SAVAGE_ROAR_BUFF, -1);
    ai.RoarDuration(SAVAGE_ROAR_BUFF);
    expect(caster.auras[SAVAGE_ROAR_BUFF].duration == -1 &&
        caster.auras[SAVAGE_ROAR_BUFF].maximum == -1, "Roar helper remains permanent");
    expect(caster.auras[SAVAGE_ROAR_BUFF].amount == 50, "Roar preserves the custom damage bonus");
    caster.AddAura(SAVAGE_ROAR_1, 14000);
    ai.RoarDuration(SAVAGE_ROAR_1);
    expect(caster.auras[SAVAGE_ROAR_1].duration == 20000, "Visible Roar keeps its six-second extension");
    caster.AddAura(SAVAGE_ROAR_1, -1);
    ai.RoarDuration(SAVAGE_ROAR_1);
    expect(caster.auras[SAVAGE_ROAR_1].duration == -1, "A permanent custom Roar is not truncated");

    ai.rage = 200;
    ai.costs[MANGLE_BEAR_1] = 200;
    expect(ai.Mangle(&target, 100, false), "Ready Mangle is used without needing a missing debuff");
    expect(!ai.Mangle(&target, 100, true), "Mangle preserves regeneration rage reserve");
    ai.rage = 400;
    expect(ai.Mangle(&target, 100, true), "Mangle uses available rage above reserve");
    ai.enabled[MANGLE_BEAR_1] = false;
    expect(!ai.Mangle(&target, 100, false), "Disabled Mangle stays disabled");

    ai.casts.clear();
    target.immune = true;
    expect(!ai.Bash(&target, 100) && ai.casts.empty(), "Immune Bash target does not trigger Bear Form");
    target.immune = false;
    target.dr = DIMINISHING_LEVEL_IMMUNE;
    expect(!ai.Bash(&target, 100) && ai.casts.empty(), "Fully diminished Bash does not trigger Bear Form");
    target.dr = 0;
    ai.rage = 0;
    caster.power = 0;
    ai._form = 0;
    ai.costs[BASH_1] = 100;
    expect(ai.Bash(&target, 100) && ai.casts.size() == 2 && ai.casts[0] == BEAR_FORM_1 &&
        ai.casts[1] == BASH_1, "Valid Bash refreshes the rage gained by shifting");
    ai.casts.clear();
    caster.power = 0;
    ai.rage = 100;
    expect(!ai.Bash(&target, 100) && ai.casts.empty(), "Bash still needs actual rage once already in Bear Form");

    caster.auras.clear();
    ai.costs[SAVAGE_ROAR_1] = 25;
    for (int points = 1; points <= 5; ++points)
    {
        ai.comboPoints = points;
        expect(ai.Roar(&target, 100), "Missing Roar works at every positive combo-point count");
    }
    ai.comboPoints = 0;
    expect(!ai.Roar(&target, 100), "Roar requires combo points");
    ai.comboPoints = 5;
    caster.AddAura(SAVAGE_ROAR_1, 2000);
    expect(ai.Roar(&target, 100), "Roar refreshes at five points before expiry");
    caster.AddAura(SAVAGE_ROAR_1, 3000);
    expect(!ai.Roar(&target, 100), "Healthy Roar is not clipped");
    caster.AddAura(SAVAGE_ROAR_1, -1);
    expect(!ai.Roar(&target, 100), "Permanent Roar is not refreshed continuously");

    caster.AddAura(SAVAGE_ROAR_1, 14000);
    target.AddAura(RIP_1, 12000);
    ai.costs[FEROCIOUS_BITE_1] = 35;
    ai.energy = 60;
    expect(ai.SafeBite(&target), "Five-point Bite is allowed while both maintenance effects have time");
    ai.energy = 59;
    expect(!ai.SafeBite(&target), "Bite preserves rebuilding energy");
    ai.energy = 60;
    target.AddAura(RIP_1, 10000);
    expect(!ai.SafeBite(&target) && ai.Pool(true), "Expiring Rip pools capped points for refresh");
    ai.energy = 100;
    expect(!ai.Pool(true), "Capped energy permits useful damage while waiting for a finisher refresh");
    ai.energy = 60;
    caster.AddAura(OMEN_OF_CLARITY_BUFF, 15000);
    expect(!ai.Pool(true), "Clearcasting is spent rather than pooled away");
    caster.RemoveAurasDueToSpell(OMEN_OF_CLARITY_BUFF);
    target.AddAura(RIP_1, 12000);
    caster.AddAura(SAVAGE_ROAR_1, 10000);
    expect(!ai.SafeBite(&target), "Expiring Roar prevents spare-point Bite");
    caster.AddAura(SAVAGE_ROAR_1, 14000);
    target.auras.clear();
    expect(!ai.SafeBite(&target), "Missing Rip is prioritized over spare-point Bite");
    target.immune = true;
    expect(ai.SafeBite(&target), "Bleed immunity does not trap the cat waiting for Rip");
    target.immune = false;
    ai.enabled[RIP_1] = false;
    expect(ai.SafeBite(&target), "Disabled Rip does not trap capped points");
    ai.enabled[SAVAGE_ROAR_1] = false;
    ai.enabled[FEROCIOUS_BITE_1] = false;
    expect(!ai.Pool(false), "Disabling all damage and maintenance finishers does not stop builders");

    caster.auras.clear();
    caster.AddAura(ECLIPSE_SOLAR_BUFF, 15000);
    expect(ai.Solar(&target, 100, true), "Solar Eclipse selects Wrath before Starfire");
    expect(!ai.Solar(&target, 100, false), "Solar respects Nature immunity");
    ai.enabled[WRATH_1] = false;
    expect(!ai.Solar(&target, 100, true), "Solar respects disabled Wrath");

    caster.auras.clear();
    caster.AddAura(DIVINE_PLEA, 15000);
    expect(!ai.HealDuringPlea(65, 70) && caster.HasAura(DIVINE_PLEA), "Plea conserves mana on a safe target");
    expect(ai.HealDuringPlea(65, 45) && caster.HasAura(DIVINE_PLEA), "Forecast damage permits healing through Plea");
    expect(ai.HealDuringPlea(65, 15) && !caster.HasAura(DIVINE_PLEA), "Forecast emergency cancels Plea before healing");
    caster.AddAura(DIVINE_PLEA, 15000);
    expect(ai.HealDuringPlea(30, 45) && !caster.HasAura(DIVINE_PLEA), "Current emergency cancels Plea");
}
'''
    bodies += "\nnamespace HybridRotationCases\n{\nvoid Run()\n" + tests + "\n}\n"
    return support, bodies, "HybridRotationCases::Run();"
