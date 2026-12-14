/* Custom Outland glyph mechanics. GPL-2.0-or-later. */
#include "OutlandGlyphs.h"
#include "CellImpl.h"
#include "GridNotifiers.h"
#include "GridNotifiersImpl.h"
#include "ObjectAccessor.h"
#include "Player.h"
#include "ScriptMgr.h"
#include "Spell.h"
#include "SpellAuraEffects.h"
#include "SpellScript.h"
#include "UnitScript.h"

namespace
{
using namespace OutlandGlyphs;

enum TriggerSpells : uint32
{
    REND = 772,
    THUNDER_CLAP = 6343,
    JUDGEMENT_LIGHT = 20271,
    JUDGEMENT_WISDOM = 53408,
    JUDGEMENT_JUSTICE = 53407,
    HOLY_SHOCK_HEAL = 25914,
    DIVINE_STORM_HEAL = 54172,
    COBRA_SHOT = 601650,
    CHIMERA_SHOT = 53209,
    AIMED_SHOT = 19434,
    MULTI_SHOT = 2643,
    LONE_WOLF = 601666,
    ADRENALINE_RUSH = 13750,
    SHIV = 5938,
    ENVENOM = 32645,
    SHADOW_DANCE = 51713,
    AMBUSH = 8676,
    COMBUSTION = 11129,
    ICE_LANCE = 30455,
    SEED_EXPLOSION = 601418,
    FELGUARD_INTERCEPT_IMPACT = 30153,
    FELGUARD_CLEAVE = 30213,
    SEARING_PAIN = 5676,
    MOONFIRE = 8921,
    CAT_MANGLE = 33876,
    SHRED = 5221,
    LIFEBLOOM_BLOOM = 33778,
    SOLAR_ECLIPSE = 48517,
    LUNAR_ECLIPSE = 48518,
    DETERRENCE = 19263,
    SHADOW_WORD_PAIN = 589,
    MIND_SEAR_TICK = 601404,
    WRAITH_WALK = 979600,
    HAUNT_RETURN = 48210,
    DEMONIC_EMPOWERMENT = 47193
};

std::list<Unit*> Nearby(Unit* center, float radius)
{
    std::list<Unit*> units;
    Acore::AnyUnitInObjectRangeCheck check(center, radius);
    Acore::UnitListSearcher<Acore::AnyUnitInObjectRangeCheck> searcher(center, units, check);
    Cell::VisitObjects(center, searcher, radius);
    return units;
}

Unit* InjuredAlly(Unit* caster, Unit* center, Unit* excluded, bool groupOnly)
{
    Unit* best = nullptr;
    for (Unit* unit : Nearby(center, 15.0f))
    {
        if (unit == excluded || !unit->IsAlive() || unit->IsFullHealth() ||
            !caster->IsValidAssistTarget(unit) || !caster->InSamePhase(unit) ||
            !caster->IsWithinLOSInMap(unit) || (groupOnly && !caster->IsInRaidWith(unit)))
            continue;
        if (!best || unit->GetHealthPct() < best->GetHealthPct() ||
            (unit->GetHealthPct() == best->GetHealthPct() && unit->GetGUID() < best->GetGUID()))
            best = unit;
    }
    return best;
}

void Shield(Unit* caster, Unit* target, uint32 spell, uint32 amount, bool accumulate = false)
{
    if (!caster || !target || !target->IsAlive() || !amount)
        return;
    if (accumulate)
    {
        if (AuraEffect* old = target->GetAuraEffect(spell, EFFECT_0, caster->GetGUID()))
            amount += std::max(0, old->GetAmount());
        amount = std::min(amount, caster->CountPctFromMaxHealth(5));
    }
    caster->CastCustomSpell(spell, SPELLVALUE_BASE_POINT0, int32(amount), target, true);
}

bool Critical(Spell* spell, Unit* target)
{
    for (TargetInfo const& hit : *spell->GetUniqueTargetInfo())
        if (hit.targetGUID == target->GetGUID())
            return hit.crit;
    return false;
}

bool Landed(Spell* spell, Unit* target)
{
    for (TargetInfo const& hit : *spell->GetUniqueTargetInfo())
        if (hit.targetGUID == target->GetGUID())
            return hit.missCondition == SPELL_MISS_NONE;
    return false;
}
}

// The state belongs to this Moonfire application, including refreshes by a new Moonfire cast.
class spell_outland_moonfire : public AuraScript
{
    PrepareAuraScript(spell_outland_moonfire);

    uint32 _extended = 0;

    void Reset(AuraEffect const*, AuraEffectHandleModes)
    {
        _extended = 0;
    }

public:
    void Extend()
    {
        if (_extended >= 6000)
            return;
        _extended += 2000;
        GetAura()->SetMaxDuration(GetMaxDuration() + 2000);
        GetAura()->SetDuration(GetDuration() + 2000);
    }

    void Register() override
    {
        AfterEffectApply += AuraEffectApplyFn(spell_outland_moonfire::Reset, EFFECT_0,
            SPELL_AURA_PERIODIC_DAMAGE, AURA_EFFECT_HANDLE_REAL_OR_REAPPLY_MASK);
    }
};

class spell_outland_shadow_dance : public AuraScript
{
    PrepareAuraScript(spell_outland_shadow_dance);

    bool _spent = false;

    void Reset(AuraEffect const*, AuraEffectHandleModes)
    {
        _spent = false;
    }

public:
    bool Spend()
    {
        if (_spent)
            return false;
        _spent = true;
        return true;
    }

    void Register() override
    {
        AfterEffectApply += AuraEffectApplyFn(spell_outland_shadow_dance::Reset, EFFECT_0,
            SPELL_AURA_MOD_IGNORE_SHAPESHIFT, AURA_EFFECT_HANDLE_REAL_OR_REAPPLY_MASK);
    }
};

class spell_outland_glyph_hits : public SpellScript
{
    PrepareSpellScript(spell_outland_glyph_hits);

    bool _quiver = false;
    bool _cleave = false;
    uint32 _secondaryBase = 0;
    uint32 _rend = 0;
    int32 _rendAmount = 0;
    int32 _rendDuration = 0;

    bool Validate(SpellInfo const*) override
    {
        return ValidateSpellInfo({ GUIDING_HEAL, QUIVER_AIMED, QUIVER_MULTI,
            FANGS_NATURE, FANGS_CHIMERA, SPLITTING_FROST, VENOMOUS_READY, SEARING_STACK,
            LEGION_READY, LEGION_COOLDOWN, PURSUIT_SPEED, PURSUIT_COOLDOWN, BOND_DEFENSE });
    }

    void Before()
    {
        Unit* caster = GetCaster();
        uint32 root = GetSpellInfo()->GetFirstRankSpell()->Id;
        if (caster->HasAura(SHARED_QUIVER))
            _quiver = (root == AIMED_SHOT && caster->HasAura(QUIVER_MULTI)) ||
                (root == MULTI_SHOT && caster->HasAura(QUIVER_AIMED));
        if (root == FELGUARD_CLEAVE && caster->HasAura(LEGION_READY))
            if (Unit* owner = caster->GetOwner())
                _cleave = owner->HasAura(LEGIONS_ADVANCE);
        if (root == THUNDER_CLAP && caster->HasAura(ROLLING_THUNDER))
        {
            Unit* main = caster->GetVictim();
            if (Player* player = caster->ToPlayer())
                if (player->GetSelectedUnit())
                    main = player->GetSelectedUnit();
            float const radius = GetSpellInfo()->Effects[EFFECT_0].CalcRadius(caster);
            std::list<Unit*> candidates = Nearby(caster, radius);
            if (main)
            {
                candidates.remove(main);
                candidates.push_front(main);
            }
            for (Unit* unit : candidates)
            {
                if (!caster->IsValidAttackTarget(unit) || !caster->IsWithinDistInMap(unit, radius) ||
                    !caster->IsWithinLOSInMap(unit))
                    continue;
                if (Aura* rend = unit->GetAuraOfRankedSpell(REND, caster->GetGUID()))
                    if (AuraEffect* effect = rend->GetEffect(EFFECT_0))
                    {
                        _rend = rend->GetId();
                        _rendAmount = effect->GetAmount() / 2;
                        _rendDuration = rend->GetDuration();
                        break;
                    }
            }
        }
    }

    void Hit()
    {
        Unit* caster = GetCaster();
        Unit* target = GetHitUnit();
        if (!target)
            return;
        uint32 root = GetSpellInfo()->GetFirstRankSpell()->Id;
        if (_quiver || _cleave)
            SetHitDamage(CalculatePct(GetHitDamage(), _quiver ? 115 : 125));
        if (root == HOLY_SHOCK_HEAL && caster->HasAura(GUIDING_JUDGEMENT) && caster->HasAura(GUIDING_HEAL))
        {
            SetHitHeal(CalculatePct(GetHitHeal(), 115));
            caster->RemoveAurasDueToSpell(GUIDING_HEAL);
        }
        if (root == SEED_EXPLOSION && caster->HasAura(CONCENTRATED_SEED))
            SetHitDamage(CalculatePct(GetHitDamage(), 115));
        // Copy before the primary target's armor, resists and absorbs. The second target mitigates once.
        _secondaryBase = std::max(0, GetHitDamage());
        if (_secondaryBase && Critical(GetSpell(), target))
            _secondaryBase = Unit::SpellCriticalDamageBonus(caster, GetSpellInfo(), _secondaryBase, target);
    }

    void Secondary(Unit* primary, uint32 spell, uint32 percent)
    {
        Unit* caster = GetCaster();
        Unit* best = nullptr;
        for (Unit* unit : Nearby(primary, 8.0f))
            if (unit != primary && unit->IsAlive() && caster->IsValidAttackTarget(unit) &&
                caster->InSamePhase(unit) && primary->IsWithinLOSInMap(unit) && caster->IsWithinLOSInMap(unit) &&
                (!caster->IsNPCBot() || (!unit->HasBreakableByDamageCrowdControlAura() &&
                    unit->IsInCombat() && (unit->IsInCombatWith(caster) ||
                        (unit->GetVictim() && caster->IsInRaidWith(unit->GetVictim()))))))
                if (!best || primary->GetExactDist(unit) < primary->GetExactDist(best) ||
                    (primary->GetExactDist(unit) == primary->GetExactDist(best) && unit->GetGUID() < best->GetGUID()))
                    best = unit;
        if (best)
            caster->CastCustomSpell(spell, SPELLVALUE_BASE_POINT0,
                CalculatePct(_secondaryBase, percent), best, true);
    }

    void AfterHitTarget()
    {
        Unit* caster = GetCaster();
        Unit* target = GetHitUnit();
        if (!target || !Landed(GetSpell(), target))
            return;
        uint32 root = GetSpellInfo()->GetFirstRankSpell()->Id;
        if ((root == JUDGEMENT_LIGHT || root == JUDGEMENT_WISDOM || root == JUDGEMENT_JUSTICE) &&
            caster->HasAura(GUIDING_JUDGEMENT) && caster->IsValidAttackTarget(target))
            caster->CastSpell(caster, GUIDING_HEAL, true);
        if (root == THUNDER_CLAP && _rend && _rendAmount > 0 && target->IsAlive() &&
            caster->IsValidAttackTarget(target) && !target->GetAuraOfRankedSpell(REND, caster->GetGUID()))
        {
            caster->CastSpell(target, _rend, true);
            if (Aura* spread = target->GetAura(_rend, caster->GetGUID()))
            {
                if (AuraEffect* damage = spread->GetEffect(EFFECT_0))
                    damage->ChangeAmount(_rendAmount);
                spread->SetMaxDuration(_rendDuration);
                spread->SetDuration(_rendDuration);
            }
        }
        if (_secondaryBase && (root == COBRA_SHOT || root == CHIMERA_SHOT) && caster->HasAura(SPLIT_FANGS))
            Secondary(target, root == COBRA_SHOT ? FANGS_NATURE : FANGS_CHIMERA, 30);
        if (_secondaryBase && root == ICE_LANCE && caster->HasAura(GLACIAL_SPLITTING))
            Secondary(target, SPLITTING_FROST, 70);
        if (root == SHIV && caster->HasAura(VENOMOUS_SHIV))
            caster->CastSpell(caster, VENOMOUS_READY, true);
        if (root == AMBUSH && caster->HasAura(SHADOW_REHEARSAL))
            if (Aura* dance = caster->GetAura(SHADOW_DANCE))
                if (auto* script = dance->GetScript<spell_outland_shadow_dance>("spell_outland_shadow_dance"))
                    if (script->Spend())
                        caster->EnergizeBySpell(caster, SHADOW_REHEARSAL, 10, POWER_ENERGY);
        if (root == SEARING_PAIN && caster->HasAura(SEARING_FOCUS) && Critical(GetSpell(), target))
            caster->CastSpell(caster, SEARING_STACK, true);
        if (root == FELGUARD_INTERCEPT_IMPACT)
            if (Unit* owner = caster->GetOwner())
                if (owner->HasAura(LEGIONS_ADVANCE) && !caster->HasAura(LEGION_COOLDOWN))
                {
                    caster->CastSpell(caster, LEGION_READY, true);
                    caster->CastSpell(caster, LEGION_COOLDOWN, true);
                }
        if ((root == CAT_MANGLE || root == SHRED) && caster->HasAura(LUNAR_CLAWS) &&
            caster->GetShapeshiftForm() == FORM_CAT)
            if (Aura* moonfire = target->GetAuraOfRankedSpell(MOONFIRE, caster->GetGUID()))
                if (auto* script = moonfire->GetScript<spell_outland_moonfire>("spell_outland_moonfire"))
                    script->Extend();
        if (root == MIND_SEAR_TICK && caster->HasAura(STILL_MIND) &&
            !target->GetAuraOfRankedSpell(SHADOW_WORD_PAIN, caster->GetGUID()))
        {
            Unit* main = ObjectAccessor::GetUnit(*caster, caster->GetGuidValue(UNIT_FIELD_CHANNEL_OBJECT));
            if (main)
                if (Aura* pain = main->GetAuraOfRankedSpell(SHADOW_WORD_PAIN, caster->GetGUID()))
                {
                    caster->CastSpell(target, pain->GetId(), true);
                    if (Aura* applied = target->GetAura(pain->GetId(), caster->GetGUID()))
                    {
                        applied->SetMaxDuration(applied->GetMaxDuration() / 2);
                        applied->SetDuration(applied->GetMaxDuration());
                    }
                }
        }
    }

    void After()
    {
        Unit* caster = GetCaster();
        uint32 root = GetSpellInfo()->GetFirstRankSpell()->Id;
        if (root == AIMED_SHOT || root == MULTI_SHOT)
        {
            if (caster->HasAura(SHARED_QUIVER))
            {
                caster->RemoveAurasDueToSpell(root == AIMED_SHOT ? QUIVER_MULTI : QUIVER_AIMED);
                caster->CastSpell(caster, root == AIMED_SHOT ? QUIVER_AIMED : QUIVER_MULTI, true);
            }
            if (caster->HasAura(SOLITARY_PURSUIT) && caster->HasAura(LONE_WOLF) &&
                !caster->GetGuardianPet() && !caster->HasAura(PURSUIT_COOLDOWN))
            {
                caster->CastSpell(caster, PURSUIT_SPEED, true);
                caster->CastSpell(caster, PURSUIT_COOLDOWN, true);
            }
        }
        if (_cleave)
            caster->RemoveAurasDueToSpell(LEGION_READY);
        if (root == DEMONIC_EMPOWERMENT && caster->HasAura(EMPOWERED_BOND))
            caster->CastSpell(caster, BOND_DEFENSE, true);
    }

    void Register() override
    {
        BeforeCast += SpellCastFn(spell_outland_glyph_hits::Before);
        OnHit += SpellHitFn(spell_outland_glyph_hits::Hit);
        AfterHit += SpellHitFn(spell_outland_glyph_hits::AfterHitTarget);
        AfterCast += SpellCastFn(spell_outland_glyph_hits::After);
    }
};

// Accurate excess healing is available after heal absorbs and encounter healing modifiers.
class outland_glyph_units : public UnitScript
{
public:
    outland_glyph_units() : UnitScript("outland_glyph_units", true,
        { UNITHOOK_AFTER_SPELL_HEAL, UNITHOOK_ON_MELEE_HIT_REDIRECT }) { }

    void AfterSpellHeal(HealInfo const& heal) override
    {
        Unit* caster = heal.GetHealer();
        Unit* target = heal.GetTarget();
        if (!caster || !target || !caster->IsAlive() || !heal.GetSpellInfo())
            return;
        uint32 excess = heal.GetHeal() - std::min(heal.GetHeal(), heal.GetEffectiveHeal());
        if (!excess)
            return;
        switch (heal.GetSpellInfo()->Id)
        {
            case DIVINE_STORM_HEAL:
                if (caster->HasAura(OVERFLOWING_STORM))
                    Shield(caster, caster, OVERFLOWING_ABSORB, CalculatePct(excess, 20), true);
                break;
            case LIFEBLOOM_BLOOM:
                if (caster->HasAura(GROVES_EXCHANGE))
                    if (Unit* ally = InjuredAlly(caster, target, target, false))
                        caster->CastCustomSpell(RETURNED_HEAL, SPELLVALUE_BASE_POINT0,
                            CalculatePct(excess, 25), ally, true);
                break;
            case HAUNT_RETURN:
                if (caster->HasAura(RETURNING_HAUNT))
                    if (Unit* ally = InjuredAlly(caster, caster, caster, true))
                        caster->CastCustomSpell(RETURNED_HEAL, SPELLVALUE_BASE_POINT0,
                            CalculatePct(excess, 25), ally, true);
                break;
            default:
                break;
        }
    }

    void OnMeleeHitRedirect(Unit*, Unit* ally, Unit* interceptor) override
    {
        if (interceptor->HasAura(INTERVENING_GUARD))
            Shield(interceptor, ally, INTERVENING_ABSORB, interceptor->CountPctFromMaxHealth(5));
    }
};

class spell_outland_rush_tail : public AuraScript
{
    PrepareAuraScript(spell_outland_rush_tail);

    uint32 _energy = 0;

    void BeforeRemove(AuraEffect const*, AuraEffectHandleModes)
    {
        _energy = GetTarget()->GetPower(POWER_ENERGY);
    }

    void AfterRemove(AuraEffect const*, AuraEffectHandleModes)
    {
        Unit* target = GetTarget();
        if (!target->IsAlive() || !target->HasAura(CONTROLLED_RUSH))
            return;
        target->CastSpell(target, RUSH_TAIL, true);
        // Recover only pre-existing Energy lost when the original maximum was clamped.
        target->SetPower(POWER_ENERGY, std::min(_energy, target->GetMaxPower(POWER_ENERGY)));
    }

    void Register() override
    {
        OnEffectRemove += AuraEffectRemoveFn(spell_outland_rush_tail::BeforeRemove, EFFECT_1,
            SPELL_AURA_MOD_INCREASE_ENERGY, AURA_EFFECT_HANDLE_REAL);
        AfterEffectRemove += AuraEffectRemoveFn(spell_outland_rush_tail::AfterRemove, EFFECT_1,
            SPELL_AURA_MOD_INCREASE_ENERGY, AURA_EFFECT_HANDLE_REAL);
    }
};

class spell_outland_envenom : public AuraScript
{
    PrepareAuraScript(spell_outland_envenom);

    void Apply(AuraEffect const*, AuraEffectHandleModes)
    {
        Unit* target = GetTarget();
        if (!target->HasAura(VENOMOUS_SHIV) || !target->HasAura(VENOMOUS_READY))
            return;
        target->RemoveAurasDueToSpell(VENOMOUS_READY);
        SetMaxDuration(GetMaxDuration() + 2000);
        SetDuration(GetDuration() + 2000);
    }

    void Register() override
    {
        AfterEffectApply += AuraEffectApplyFn(spell_outland_envenom::Apply, EFFECT_1,
            SPELL_AURA_ADD_PCT_MODIFIER, AURA_EFFECT_HANDLE_REAL_OR_REAPPLY_MASK);
    }
};

class spell_outland_combustion : public AuraScript
{
    PrepareAuraScript(spell_outland_combustion);

    void Amount(AuraEffect const*, int32& amount, bool&)
    {
        if (GetUnitOwner()->HasAura(TEMPERED_COMBUSTION))
            amount = CalculatePct(amount, 80);
    }

    void Apply(AuraEffect const*, AuraEffectHandleModes)
    {
        if (GetTarget()->HasAura(TEMPERED_COMBUSTION))
        {
            SetMaxDuration(GetMaxDuration() + 5000);
            SetDuration(GetDuration() + 5000);
        }
    }

    void Register() override
    {
        DoEffectCalcAmount += AuraEffectCalcAmountFn(spell_outland_combustion::Amount,
            EFFECT_0, SPELL_AURA_ADD_PCT_MODIFIER);
        DoEffectCalcAmount += AuraEffectCalcAmountFn(spell_outland_combustion::Amount,
            EFFECT_1, SPELL_AURA_ADD_FLAT_MODIFIER);
        AfterEffectApply += AuraEffectApplyFn(spell_outland_combustion::Apply, EFFECT_0,
            SPELL_AURA_ADD_PCT_MODIFIER, AURA_EFFECT_HANDLE_REAL_OR_REAPPLY_MASK);
    }
};

class spell_outland_eclipse : public AuraScript
{
    PrepareAuraScript(spell_outland_eclipse);

    void End(AuraEffect const*, AuraEffectHandleModes)
    {
        Unit* target = GetTarget();
        if (target->IsAlive() && target->HasAura(TURNING_MOON) &&
            GetTargetApplication()->GetRemoveMode() == AURA_REMOVE_BY_EXPIRE)
            target->CastSpell(target, GetId() == SOLAR_ECLIPSE ? TURNING_STARFIRE : TURNING_WRATH, true);
    }

    void Register() override
    {
        AfterEffectRemove += AuraEffectRemoveFn(spell_outland_eclipse::End, EFFECT_0,
            SPELL_AURA_ANY, AURA_EFFECT_HANDLE_REAL);
    }
};

class spell_outland_wraithward : public AuraScript
{
    PrepareAuraScript(spell_outland_wraithward);

    void End(AuraEffect const*, AuraEffectHandleModes)
    {
        Unit* target = GetTarget();
        if (target->IsAlive() && target->HasAura(WRAITHWARD))
            Shield(target, target, WRAITHWARD_ABSORB, target->CountPctFromMaxHealth(10));
    }

    void Register() override
    {
        AfterEffectRemove += AuraEffectRemoveFn(spell_outland_wraithward::End, EFFECT_0,
            SPELL_AURA_MOD_INCREASE_SPEED, AURA_EFFECT_HANDLE_REAL);
    }
};

class spell_outland_refuge : public AuraScript
{
    PrepareAuraScript(spell_outland_refuge);

    void Periodic(AuraEffect const*, bool& periodic, int32& amplitude)
    {
        periodic = true;
        amplitude = 1000;
    }

    void Heal(AuraEffect const*)
    {
        Unit* target = GetTarget();
        if (target->IsAlive() && target->HasAura(HUNTERS_REFUGE))
            target->CastCustomSpell(REFUGE_HEAL, SPELLVALUE_BASE_POINT0,
                target->CountPctFromMaxHealth(3), target, true);
    }

    void Register() override
    {
        DoEffectCalcPeriodic += AuraEffectCalcPeriodicFn(spell_outland_refuge::Periodic,
            EFFECT_0, SPELL_AURA_MOD_PARRY_PERCENT);
        OnEffectPeriodic += AuraEffectPeriodicFn(spell_outland_refuge::Heal,
            EFFECT_0, SPELL_AURA_MOD_PARRY_PERCENT);
    }
};

class spell_outland_seed_radius : public SpellScript
{
    PrepareSpellScript(spell_outland_seed_radius);

    void Before()
    {
        if (!GetCaster()->HasAura(CONCENTRATED_SEED))
            return;
        float radius = GetSpellInfo()->Effects[EFFECT_0].CalcRadius(GetCaster());
        if (radius > 0.0f)
            GetSpell()->SetSpellValue(SPELLVALUE_RADIUS_MOD, int32(std::max(0.0f, radius - 3.0f) / radius * 10000));
    }

    void Register() override
    {
        BeforeCast += SpellCastFn(spell_outland_seed_radius::Before);
    }
};

void AddSC_outland_glyphs()
{
    RegisterSpellScript(spell_outland_moonfire);
    RegisterSpellScript(spell_outland_shadow_dance);
    RegisterSpellScript(spell_outland_glyph_hits);
    RegisterSpellScript(spell_outland_rush_tail);
    RegisterSpellScript(spell_outland_envenom);
    RegisterSpellScript(spell_outland_combustion);
    RegisterSpellScript(spell_outland_eclipse);
    RegisterSpellScript(spell_outland_wraithward);
    RegisterSpellScript(spell_outland_refuge);
    RegisterSpellScript(spell_outland_seed_radius);
    new outland_glyph_units();
}
