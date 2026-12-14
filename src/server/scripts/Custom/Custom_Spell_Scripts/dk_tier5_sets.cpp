/*
 * This file is part of the AzerothCore Project. See AUTHORS file for Copyright information
 * Distributed under the GNU General Public License, version 2 or later.
 */

#include "bot_ai.h"
#include "CellImpl.h"
#include "Creature.h"
#include "GridNotifiersImpl.h"
#include "Player.h"
#include "ScriptMgr.h"
#include "SpellAuraEffects.h"
#include "SpellAuras.h"
#include "SpellInfo.h"
#include "SpellMgr.h"
#include "SpellScript.h"
#include "Unit.h"

#include <algorithm>
#include <array>
#include <limits>
#include <list>

namespace
{
enum DkTier5Spells : uint32
{
    SPELL_DK_T5_BLOOD_2P        = 970320,
    SPELL_DK_T5_BLOOD_4P        = 970321,
    SPELL_DK_T5_FROST_2P        = 970322,
    SPELL_DK_T5_FROST_4P        = 970323,
    SPELL_DK_T5_UNHOLY_2P       = 970324,
    SPELL_DK_T5_UNHOLY_4P       = 970325,
    SPELL_DK_T5_MARROWGUARD     = 970326,
    SPELL_DK_T5_MARROW_HEAL     = 970327,
    SPELL_DK_T5_REPRISAL        = 970328,
    SPELL_DK_T5_BLOOD_DEBT      = 970329,
    SPELL_DK_T5_RIMEFORGE       = 970330,
    SPELL_DK_T5_WINTER_CADENCE  = 970331,
    SPELL_DK_T5_RIME_ECHO       = 970332,
    SPELL_DK_T5_WINTER_WAKE     = 970333,
    SPELL_DK_T5_PLAGUE_RESERVE  = 970334,
    SPELL_DK_T5_PLAGUE_ECHO     = 970335,
    SPELL_DK_T5_ASCENDANCE      = 970336,
    SPELL_DK_T5_REPRISAL_HEAL   = 970337,
    SPELL_DK_T5_MARROW_REST     = 970338,
    SPELL_DK_T5_RIME_REST       = 970339,

    SPELL_DK_HEART_STRIKE      = 55050,
    SPELL_DK_BLOOD_STRIKE      = 45902,
    SPELL_DK_ICY_TOUCH         = 45477,
    SPELL_DK_HOWLING_BLAST     = 49184,
    SPELL_DK_FROST_STRIKE      = 49143,
    SPELL_DK_DEATH_COIL_DAMAGE = 47632,
    SPELL_DK_BLOOD_PLAGUE      = 55078,
    SPELL_DK_FROST_FEVER       = 55095
};

constexpr uint8 MAX_CHARGES = 3;
constexpr uint32 CHARGE_DAMAGE_PCT = 8;
constexpr uint32 WINTER_WAKE_PCT = 20;
constexpr uint32 REPRISAL_AP_PCT = 25;
constexpr uint32 MARROW_HEAL_PCT = 5;
constexpr uint32 REPRISAL_HEAL_PCT = 3;
constexpr float WINTER_WAKE_RADIUS = 8.0f;
constexpr uint8 WINTER_WAKE_TARGETS = 5;
constexpr std::array<uint32, 8> TEMPORARY_BONUSES =
{
    SPELL_DK_T5_MARROWGUARD, SPELL_DK_T5_BLOOD_DEBT, SPELL_DK_T5_RIMEFORGE,
    SPELL_DK_T5_WINTER_CADENCE, SPELL_DK_T5_PLAGUE_RESERVE, SPELL_DK_T5_ASCENDANCE,
    SPELL_DK_T5_MARROW_REST, SPELL_DK_T5_RIME_REST
};

bool IsDeathKnight(Unit* unit)
{
    if (!unit)
        return false;
    if (Player* player = unit->ToPlayer())
        return player->IsClass(CLASS_DEATH_KNIGHT, CLASS_CONTEXT_ABILITY);
    if (unit->IsNPCBot())
        if (bot_ai* ai = unit->ToCreature()->GetBotAI())
            return ai->GetBotClass() == BOT_CLASS_DEATH_KNIGHT;
    return false;
}

bool IsMainHandAbility(SpellInfo const* info, uint32 firstRank)
{
    return info && info->GetFirstRankSpell()->Id == firstRank &&
        !info->HasAttribute(SPELL_ATTR3_REQUIRES_OFF_HAND_WEAPON);
}

uint32 PercentageOf(uint32 amount, uint32 percentage)
{
    return uint32(uint64(amount) * percentage / 100);
}

uint8 ConsumeCharges(Unit* caster, uint32 spellId)
{
    if (Aura* aura = caster->GetAura(spellId))
    {
        uint8 charges = aura->GetStackAmount();
        aura->Remove();
        return charges;
    }
    return 0;
}

bool AddCharge(Unit* caster, uint32 spellId, AuraEffect const* source)
{
    caster->CastSpell(caster, spellId, true, nullptr, source);
    Aura* aura = caster->GetAura(spellId);
    return aura && aura->GetStackAmount() >= MAX_CHARGES;
}

void HealPercent(Unit* caster, uint32 spellId, uint32 percentage, AuraEffect const* source)
{
    if (!caster->IsAlive())
        return;
    int32 amount = int32(std::min(PercentageOf(caster->GetMaxHealth(), percentage),
        uint32(std::numeric_limits<int32>::max())));
    caster->CastCustomSpell(spellId, SPELLVALUE_BASE_POINT0, amount, caster, true, nullptr, source);
}

void DealBonusDamage(Unit* caster, Unit* victim, uint32 spellId, uint32 amount,
    DamageInfo const* proportionalSource = nullptr)
{
    SpellInfo const* info = sSpellMgr->GetSpellInfo(spellId);
    if (!caster || !caster->IsAlive() || !victim || !victim->IsAlive() || !info || !amount ||
        !caster->IsValidAttackTarget(victim) || !caster->IsWithinLOSInMap(victim))
        return;
    if (victim->IsImmunedToDamage(caster, info))
    {
        caster->SendSpellDamageImmune(victim, spellId);
        return;
    }

    // A proportional payload already contains the original class, bot and damage modifiers.
    // A flat AP reprisal instead enters the native caster-bonus path exactly once.
    if (!proportionalSource)
        amount = caster->SpellDamageBonusDone(victim, info, amount, SPELL_DIRECT_DAMAGE, EFFECT_0);
    DamageInfo damage(caster, victim, amount, info, info->GetSchoolMask(), SPELL_DIRECT_DAMAGE);
    if (proportionalSource && proportionalSource->IsChallengeAdjusted())
        damage.SetChallengeAdjusted(proportionalSource->GetChallengeIncomingFactor());
    // CalcAbsorbResist replaces the old target's incoming challenge factor for secondary targets.
    Unit::CalcAbsorbResist(damage);
    SpellNonMeleeDamage log(caster, victim, info, info->GetSchoolMask());
    log.damage = damage.GetDamage();
    log.absorb = damage.GetAbsorb();
    log.resist = damage.GetResist();
    log.challengeAdjusted = damage.IsChallengeAdjusted();
    Unit::DealDamageMods(victim, log.damage, &log.absorb);
    caster->SendSpellNonMeleeDamageLog(&log);
    caster->DealSpellDamage(&log, true);
    // No secondary proc event is emitted, so charge grants and discharges cannot recurse.
}

void ReleaseWinterWake(Unit* caster, DamageInfo const& source)
{
    Unit* center = source.GetVictim();
    if (!center || !center->IsInWorld())
        return;
    std::list<Unit*> targets;
    Acore::AnyUnitInObjectRangeCheck check(center, WINTER_WAKE_RADIUS);
    Acore::UnitListSearcher<Acore::AnyUnitInObjectRangeCheck> searcher(center, targets, check);
    Cell::VisitObjects(center, searcher, WINTER_WAKE_RADIUS);
    targets.remove_if([caster, center](Unit* target)
    {
        return !target->IsAlive() || !caster->IsValidAttackTarget(target) || !center->IsWithinLOSInMap(target);
    });
    targets.sort([center](Unit* first, Unit* second)
    {
        return center->GetExactDist(first) < center->GetExactDist(second);
    });
    uint8 hitCount = 0;
    for (Unit* target : targets)
    {
        if (hitCount++ == WINTER_WAKE_TARGETS)
            break;
        DealBonusDamage(caster, target, SPELL_DK_T5_WINTER_WAKE,
            PercentageOf(source.GetDamage(), WINTER_WAKE_PCT), &source);
    }
}

void ClearTemporaryBonuses(Unit* unit)
{
    if (!IsDeathKnight(unit))
        return;
    for (uint32 id : TEMPORARY_BONUSES)
        unit->RemoveAurasDueToSpell(id);
    for (uint32 id = SPELL_DK_T5_BLOOD_2P; id <= SPELL_DK_T5_UNHOLY_4P; ++id)
        if (Aura* aura = unit->GetAura(id))
            aura->ResetProcCooldown();
}
}

class spell_dk_tier5_set_bonus : public AuraScript
{
    PrepareAuraScript(spell_dk_tier5_set_bonus);

    bool Load() override
    {
        return IsDeathKnight(GetUnitOwner());
    }

    bool Validate(SpellInfo const* /*spellInfo*/) override
    {
        return ValidateSpellInfo({ SPELL_DK_T5_MARROWGUARD, SPELL_DK_T5_BLOOD_DEBT, SPELL_DK_T5_RIMEFORGE,
            SPELL_DK_T5_WINTER_CADENCE, SPELL_DK_T5_RIME_ECHO, SPELL_DK_T5_WINTER_WAKE,
            SPELL_DK_T5_PLAGUE_RESERVE, SPELL_DK_T5_PLAGUE_ECHO, SPELL_DK_T5_ASCENDANCE,
            SPELL_DK_T5_MARROW_REST, SPELL_DK_T5_RIME_REST });
    }

    bool CheckProc(ProcEventInfo& event)
    {
        Unit* caster = GetTarget();
        DamageInfo* damage = event.GetDamageInfo();
        SpellInfo const* info = event.GetSpellInfo();
        if (!caster->IsAlive() || event.GetActor() != caster || !damage ||
            damage->GetAttacker() != caster || !damage->GetDamage() || !damage->GetVictim() || !info)
            return false;
        switch (GetId())
        {
            case SPELL_DK_T5_BLOOD_2P:
                return IsMainHandAbility(info, SPELL_DK_HEART_STRIKE) ||
                    IsMainHandAbility(info, SPELL_DK_BLOOD_STRIKE);
            case SPELL_DK_T5_FROST_2P:
                if (IsMainHandAbility(info, SPELL_DK_FROST_STRIKE))
                    return caster->HasAura(SPELL_DK_T5_RIMEFORGE);
                return (IsMainHandAbility(info, SPELL_DK_ICY_TOUCH) ||
                    IsMainHandAbility(info, SPELL_DK_HOWLING_BLAST)) &&
                    !caster->HasAura(SPELL_DK_T5_RIME_REST);
            case SPELL_DK_T5_FROST_4P:
                return IsMainHandAbility(info, SPELL_DK_FROST_STRIKE);
            case SPELL_DK_T5_UNHOLY_2P:
                if (info->Id == SPELL_DK_DEATH_COIL_DAMAGE)
                    return caster->HasAura(SPELL_DK_T5_PLAGUE_RESERVE);
                return (event.GetTypeMask() & PROC_FLAG_DONE_PERIODIC) &&
                    (info->Id == SPELL_DK_BLOOD_PLAGUE || info->Id == SPELL_DK_FROST_FEVER);
            default:
                return false;
        }
    }

    void HandleProc(AuraEffect const* effect, ProcEventInfo& event)
    {
        PreventDefaultAction();
        Unit* caster = GetTarget();
        DamageInfo const& damage = *event.GetDamageInfo();
        switch (GetId())
        {
            case SPELL_DK_T5_BLOOD_2P:
                AddCharge(caster, SPELL_DK_T5_MARROWGUARD, effect);
                break;
            case SPELL_DK_T5_FROST_2P:
                if (IsMainHandAbility(event.GetSpellInfo(), SPELL_DK_FROST_STRIKE))
                {
                    uint8 charges = ConsumeCharges(caster, SPELL_DK_T5_RIMEFORGE);
                    DealBonusDamage(caster, damage.GetVictim(), SPELL_DK_T5_RIME_ECHO,
                        PercentageOf(damage.GetDamage(), charges * CHARGE_DAMAGE_PCT), &damage);
                }
                else
                {
                    caster->CastSpell(caster, SPELL_DK_T5_RIME_REST, true, nullptr, effect);
                    AddCharge(caster, SPELL_DK_T5_RIMEFORGE, effect);
                }
                break;
            case SPELL_DK_T5_FROST_4P:
                if (AddCharge(caster, SPELL_DK_T5_WINTER_CADENCE, effect))
                {
                    ConsumeCharges(caster, SPELL_DK_T5_WINTER_CADENCE);
                    ReleaseWinterWake(caster, damage);
                }
                break;
            case SPELL_DK_T5_UNHOLY_2P:
                if (event.GetSpellInfo()->Id == SPELL_DK_DEATH_COIL_DAMAGE)
                {
                    uint8 charges = ConsumeCharges(caster, SPELL_DK_T5_PLAGUE_RESERVE);
                    // The charge state belongs to the caster, so a killing blow still grants Ascendance.
                    if (charges == MAX_CHARGES && caster->HasAura(SPELL_DK_T5_UNHOLY_4P))
                        caster->CastSpell(caster, SPELL_DK_T5_ASCENDANCE, true, nullptr, effect);
                    DealBonusDamage(caster, damage.GetVictim(), SPELL_DK_T5_PLAGUE_ECHO,
                        PercentageOf(damage.GetDamage(), charges * CHARGE_DAMAGE_PCT), &damage);
                }
                else
                    AddCharge(caster, SPELL_DK_T5_PLAGUE_RESERVE, effect);
                break;
            default:
                break;
        }
    }

    void HandleRemove(AuraEffect const* /*effect*/, AuraEffectHandleModes /*mode*/)
    {
        Unit* caster = GetTarget();
        switch (GetId())
        {
            case SPELL_DK_T5_BLOOD_2P:
                caster->RemoveAurasDueToSpell(SPELL_DK_T5_MARROWGUARD);
                caster->RemoveAurasDueToSpell(SPELL_DK_T5_MARROW_REST);
                break;
            case SPELL_DK_T5_BLOOD_4P:
                caster->RemoveAurasDueToSpell(SPELL_DK_T5_BLOOD_DEBT);
                break;
            case SPELL_DK_T5_FROST_2P:
                caster->RemoveAurasDueToSpell(SPELL_DK_T5_RIMEFORGE);
                caster->RemoveAurasDueToSpell(SPELL_DK_T5_RIME_REST);
                break;
            case SPELL_DK_T5_FROST_4P:
                caster->RemoveAurasDueToSpell(SPELL_DK_T5_WINTER_CADENCE);
                break;
            case SPELL_DK_T5_UNHOLY_2P:
                caster->RemoveAurasDueToSpell(SPELL_DK_T5_PLAGUE_RESERVE);
                break;
            case SPELL_DK_T5_UNHOLY_4P:
                caster->RemoveAurasDueToSpell(SPELL_DK_T5_ASCENDANCE);
                break;
        }
    }

    void Register() override
    {
        DoCheckProc += AuraCheckProcFn(spell_dk_tier5_set_bonus::CheckProc);
        OnEffectProc += AuraEffectProcFn(spell_dk_tier5_set_bonus::HandleProc,
            EFFECT_0, SPELL_AURA_PROC_TRIGGER_SPELL);
        AfterEffectRemove += AuraEffectRemoveFn(spell_dk_tier5_set_bonus::HandleRemove,
            EFFECT_0, SPELL_AURA_PROC_TRIGGER_SPELL, AURA_EFFECT_HANDLE_REAL);
    }
};

class spell_dk_tier5_marrowguard : public AuraScript
{
    PrepareAuraScript(spell_dk_tier5_marrowguard);

    bool Load() override
    {
        return IsDeathKnight(GetUnitOwner());
    }

    bool Validate(SpellInfo const* /*spellInfo*/) override
    {
        return ValidateSpellInfo({ SPELL_DK_T5_BLOOD_2P, SPELL_DK_T5_BLOOD_4P,
            SPELL_DK_T5_MARROW_HEAL, SPELL_DK_T5_REPRISAL_HEAL, SPELL_DK_T5_REPRISAL,
            SPELL_DK_T5_BLOOD_DEBT, SPELL_DK_T5_MARROW_REST });
    }

    bool CheckProc(ProcEventInfo& event)
    {
        Unit* caster = GetTarget();
        DamageInfo* damage = event.GetDamageInfo();
        return caster->IsAlive() && caster->HasAura(SPELL_DK_T5_BLOOD_2P) &&
            !caster->HasAura(SPELL_DK_T5_MARROW_REST) && damage &&
            damage->GetVictim() == caster && damage->GetAttacker() && damage->GetAttacker() != caster &&
            damage->GetDamage() && damage->GetSchoolMask() == SPELL_SCHOOL_MASK_NORMAL &&
            (event.GetTypeMask() & (PROC_FLAG_TAKEN_MELEE_AUTO_ATTACK | PROC_FLAG_TAKEN_SPELL_MELEE_DMG_CLASS));
    }

    void HandleProc(AuraEffect const* /*effect*/, ProcEventInfo& event)
    {
        PreventDefaultAction();
        Unit* caster = GetTarget();
        // The rest marker survives the final bone's removal and cannot throttle the builder.
        caster->CastSpell(caster, SPELL_DK_T5_MARROW_REST, true);
        GetAura()->ModStackAmount(-1);
        HealPercent(caster, SPELL_DK_T5_MARROW_HEAL, MARROW_HEAL_PCT, nullptr);
        if (caster->IsAlive() && caster->HasAura(SPELL_DK_T5_BLOOD_4P) &&
            AddCharge(caster, SPELL_DK_T5_BLOOD_DEBT, nullptr))
        {
            ConsumeCharges(caster, SPELL_DK_T5_BLOOD_DEBT);
            HealPercent(caster, SPELL_DK_T5_REPRISAL_HEAL, REPRISAL_HEAL_PCT, nullptr);
            float attackPower = std::max(0.0f, caster->GetTotalAttackPowerValue(BASE_ATTACK));
            uint32 amount = uint32(std::min(double(attackPower) * REPRISAL_AP_PCT / 100,
                double(std::numeric_limits<int32>::max())));
            DealBonusDamage(caster, event.GetDamageInfo()->GetAttacker(), SPELL_DK_T5_REPRISAL, amount);
        }
    }

    void Register() override
    {
        DoCheckProc += AuraCheckProcFn(spell_dk_tier5_marrowguard::CheckProc);
        OnEffectProc += AuraEffectProcFn(spell_dk_tier5_marrowguard::HandleProc,
            EFFECT_0, SPELL_AURA_PROC_TRIGGER_SPELL);
    }
};

class dk_tier5_bonus_cleanup : public UnitScript
{
public:
    dk_tier5_bonus_cleanup() : UnitScript("dk_tier5_bonus_cleanup", true,
        { UNITHOOK_ON_UNIT_DEATH, UNITHOOK_ON_UNIT_ENTER_EVADE_MODE }) { }

    void OnUnitDeath(Unit* unit, Unit* /*killer*/) override
    {
        ClearTemporaryBonuses(unit);
    }

    void OnUnitEnterEvadeMode(Unit* unit, uint8 /*reason*/) override
    {
        ClearTemporaryBonuses(unit);
    }
};

void AddSC_dk_tier5_sets()
{
    RegisterSpellScript(spell_dk_tier5_set_bonus);
    RegisterSpellScript(spell_dk_tier5_marrowguard);
    new dk_tier5_bonus_cleanup();
}
