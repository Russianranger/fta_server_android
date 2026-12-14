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
enum DkTier6Spells : uint32
{
    SPELL_CRIMSON_COURT        = 970350,
    SPELL_DEATHLESS_REIGN      = 970351,
    SPELL_RIMEBLADE_RHYTHM     = 970352,
    SPELL_WHITEOUT            = 970353,
    SPELL_GRAVE_ROT_SET        = 970354,
    SPELL_CONTAGION_CROWN      = 970355,
    SPELL_COURT_HEAL           = 970356,
    SPELL_DEATHLESS_HEAL       = 970357,
    SPELL_DEATHLESS_GUARD      = 970358,
    SPELL_DEATHLESS_REST       = 970359,
    SPELL_RHYTHM_STRENGTH      = 970360,
    SPELL_OBLITERATE_MEMORY    = 970361,
    SPELL_FROST_STRIKE_MEMORY  = 970362,
    SPELL_WHITEOUT_FIELD       = 970363,
    SPELL_WHITEOUT_DAMAGE      = 970364,
    SPELL_GRAVE_ROT            = 970365,
    SPELL_CONTAGION_BURST      = 970366,

    SPELL_DEATH_STRIKE         = 49998,
    SPELL_OBLITERATE           = 49020,
    SPELL_FROST_STRIKE         = 49143,
    SPELL_SCOURGE_STRIKE       = 55090,
    SPELL_DEATH_COIL_DAMAGE    = 47632
};

constexpr uint32 DEATHLESS_COOLDOWN = 90 * IN_MILLISECONDS;
constexpr std::array<uint32, 5> TEMPORARY_AURAS =
{
    SPELL_DEATHLESS_GUARD, SPELL_RHYTHM_STRENGTH, SPELL_OBLITERATE_MEMORY,
    SPELL_FROST_STRIKE_MEMORY, SPELL_WHITEOUT_FIELD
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

bool IsMainHand(SpellInfo const* info, uint32 firstRank)
{
    return info && info->GetFirstRankSpell()->Id == firstRank &&
        !info->HasAttribute(SPELL_ATTR3_REQUIRES_OFF_HAND_WEAPON);
}

int32 BoundedAmount(double value)
{
    return int32(std::clamp(value, 0.0, double(std::numeric_limits<int32>::max())));
}

Player* GroupOwner(Unit* unit)
{
    if (unit->IsNPCBot())
        if (bot_ai* ai = unit->ToCreature()->GetBotAI())
            return ai->IAmFree() ? nullptr : ai->GetBotOwner();
    return unit->GetCharmerOrOwnerPlayerOrPlayerItself();
}

std::list<Unit*> Nearby(Unit* center, float radius)
{
    std::list<Unit*> targets;
    Acore::AnyUnitInObjectRangeCheck check(center, radius);
    Acore::UnitListSearcher<Acore::AnyUnitInObjectRangeCheck> searcher(center, targets, check);
    Cell::VisitObjects(center, searcher, radius);
    return targets;
}

std::list<Unit*> Enemies(Unit* caster, Unit* center)
{
    auto targets = Nearby(center, 8.0f);
    targets.remove_if([caster, center](Unit* unit)
    {
        return !unit->IsAlive() || !caster->IsValidAttackTarget(unit) ||
            !center->IsWithinLOSInMap(unit) || !caster->IsWithinLOSInMap(unit);
    });
    targets.sort([center](Unit* a, Unit* b)
    {
        return center->GetExactDist(a) < center->GetExactDist(b);
    });
    return targets;
}

void CourtPulse(Unit* caster, AuraEffect const* effect)
{
    int32 amount = BoundedAmount(double(caster->GetMaxHealth()) * 0.04);
    caster->CastCustomSpell(SPELL_COURT_HEAL, SPELLVALUE_BASE_POINT0, amount, caster, true, nullptr, effect);
    Player* owner = GroupOwner(caster);
    if (!owner)
        return;
    auto targets = Nearby(caster, 15.0f);
    targets.remove_if([caster, owner](Unit* unit)
    {
        Player* other = GroupOwner(unit);
        return unit == caster || !unit->IsAlive() || !other || !owner->IsInSameRaidWith(other) ||
            !caster->IsValidAssistTarget(unit) || !caster->IsWithinLOSInMap(unit);
    });
    targets.sort([](Unit* a, Unit* b)
    {
        return a->GetHealthPct() < b->GetHealthPct();
    });
    uint8 healed = 0;
    for (Unit* target : targets)
    {
        if (healed++ == 2)
            break;
        caster->CastCustomSpell(SPELL_COURT_HEAL, SPELLVALUE_BASE_POINT0, amount, target, true, nullptr, effect);
    }
}

void ApplyRot(Unit* caster, Unit* target)
{
    int32 amount = BoundedAmount(double(caster->GetTotalAttackPowerValue(BASE_ATTACK)) * 0.10);
    caster->CastCustomSpell(SPELL_GRAVE_ROT, SPELLVALUE_BASE_POINT0, amount, target, true);
}

void DetonateRot(Unit* caster, Unit* target)
{
    AuraEffect* rot = target->GetAuraEffect(SPELL_GRAVE_ROT, EFFECT_0, caster->GetGUID());
    if (!rot)
        return;
    int32 ticks = std::max<int32>(0, rot->GetTotalTicks() - int32(rot->GetTickNumber()));
    int32 amount = BoundedAmount(double(std::max(0, rot->GetAmount())) * ticks);
    // Capture neighbors before the primary can die, consume first, and never emit a new proc event.
    auto targets = Enemies(caster, target);
    targets.remove(target);
    rot->GetBase()->Remove();
    SpellInfo const* info = sSpellMgr->GetSpellInfo(SPELL_CONTAGION_BURST);
    if (amount && info && !target->IsImmunedToDamage(caster, info))
    {
        // Rot's amount already contains caster/NPCBot modifiers. Apply target mitigation exactly once.
        uint32 damage = target->SpellDamageBonusTaken(caster, info, uint32(amount), SPELL_DIRECT_DAMAGE);
        DamageInfo hit(caster, target, damage, info, SPELL_SCHOOL_MASK_SHADOW, SPELL_DIRECT_DAMAGE);
        Unit::CalcAbsorbResist(hit);
        SpellNonMeleeDamage log(caster, target, info, SPELL_SCHOOL_MASK_SHADOW);
        log.damage = hit.GetDamage();
        log.absorb = hit.GetAbsorb();
        log.resist = hit.GetResist();
        log.challengeAdjusted = hit.IsChallengeAdjusted();
        Unit::DealDamageMods(target, log.damage, &log.absorb);
        caster->SendSpellNonMeleeDamageLog(&log);
        caster->DealSpellDamage(&log, true);
    }
    uint8 infected = 0;
    for (Unit* other : targets)
    {
        if (infected++ == 4 || !caster->IsAlive())
            break;
        if (other->IsAlive())
            ApplyRot(caster, other);
    }
}
}

class spell_dk_tier6_set_bonus : public AuraScript
{
    PrepareAuraScript(spell_dk_tier6_set_bonus);

    bool Load() override
    {
        return IsDeathKnight(GetUnitOwner());
    }

    bool Validate(SpellInfo const* /*info*/) override
    {
        return ValidateSpellInfo({ SPELL_COURT_HEAL, SPELL_RHYTHM_STRENGTH, SPELL_OBLITERATE_MEMORY,
            SPELL_FROST_STRIKE_MEMORY, SPELL_WHITEOUT_FIELD, SPELL_GRAVE_ROT, SPELL_CONTAGION_BURST });
    }

    bool CheckProc(ProcEventInfo& event)
    {
        Unit* caster = GetTarget();
        DamageInfo* damage = event.GetDamageInfo();
        SpellInfo const* info = event.GetSpellInfo();
        if (!caster->IsAlive() || event.GetActor() != caster || !damage ||
            damage->GetAttacker() != caster || !damage->GetDamage() || !damage->GetVictim())
            return false;
        switch (GetId())
        {
            case SPELL_CRIMSON_COURT:
                return IsMainHand(info, SPELL_DEATH_STRIKE);
            case SPELL_RIMEBLADE_RHYTHM:
                return IsMainHand(info, SPELL_OBLITERATE) || IsMainHand(info, SPELL_FROST_STRIKE);
            case SPELL_WHITEOUT:
                return IsMainHand(info, SPELL_OBLITERATE) && (event.GetHitMask() & PROC_HIT_CRITICAL);
            case SPELL_GRAVE_ROT_SET:
                return damage->GetVictim()->IsAlive() && damage->GetSchoolMask() == SPELL_SCHOOL_MASK_NORMAL &&
                    IsMainHand(info, SPELL_SCOURGE_STRIKE);
            case SPELL_CONTAGION_CROWN:
                return info && info->Id == SPELL_DEATH_COIL_DAMAGE && damage->GetVictim()->IsAlive() &&
                    damage->GetVictim()->HasAura(SPELL_GRAVE_ROT, caster->GetGUID());
            default:
                return false;
        }
    }

    void HandleProc(AuraEffect const* effect, ProcEventInfo& event)
    {
        PreventDefaultAction();
        Unit* caster = GetTarget();
        switch (GetId())
        {
            case SPELL_CRIMSON_COURT:
                CourtPulse(caster, effect);
                break;
            case SPELL_RIMEBLADE_RHYTHM:
            {
                bool obliterate = IsMainHand(event.GetSpellInfo(), SPELL_OBLITERATE);
                uint32 own = obliterate ? SPELL_OBLITERATE_MEMORY : SPELL_FROST_STRIKE_MEMORY;
                uint32 other = obliterate ? SPELL_FROST_STRIKE_MEMORY : SPELL_OBLITERATE_MEMORY;
                if (caster->HasAura(other))
                    caster->CastSpell(caster, SPELL_RHYTHM_STRENGTH, true, nullptr, effect);
                caster->RemoveAurasDueToSpell(other);
                caster->CastSpell(caster, own, true, nullptr, effect);
                break;
            }
            case SPELL_WHITEOUT:
                caster->CastSpell(caster, SPELL_WHITEOUT_FIELD, true, nullptr, effect);
                break;
            case SPELL_GRAVE_ROT_SET:
                ApplyRot(caster, event.GetDamageInfo()->GetVictim());
                break;
            case SPELL_CONTAGION_CROWN:
                DetonateRot(caster, event.GetDamageInfo()->GetVictim());
                break;
        }
    }

    void HandleRemove(AuraEffect const* /*effect*/, AuraEffectHandleModes /*mode*/)
    {
        if (GetId() == SPELL_RIMEBLADE_RHYTHM)
            for (uint32 id : { SPELL_RHYTHM_STRENGTH, SPELL_OBLITERATE_MEMORY, SPELL_FROST_STRIKE_MEMORY })
                GetTarget()->RemoveAurasDueToSpell(id);
        if (GetId() == SPELL_WHITEOUT)
            GetTarget()->RemoveAurasDueToSpell(SPELL_WHITEOUT_FIELD);
    }

    void Register() override
    {
        DoCheckProc += AuraCheckProcFn(spell_dk_tier6_set_bonus::CheckProc);
        OnEffectProc += AuraEffectProcFn(spell_dk_tier6_set_bonus::HandleProc,
            EFFECT_0, SPELL_AURA_PROC_TRIGGER_SPELL);
        AfterEffectRemove += AuraEffectRemoveFn(spell_dk_tier6_set_bonus::HandleRemove,
            EFFECT_0, SPELL_AURA_PROC_TRIGGER_SPELL, AURA_EFFECT_HANDLE_REAL);
    }
};

class spell_dk_tier6_deathless : public AuraScript
{
    PrepareAuraScript(spell_dk_tier6_deathless);

    bool Load() override
    {
        return IsDeathKnight(GetUnitOwner());
    }

    bool Validate(SpellInfo const* /*info*/) override
    {
        return ValidateSpellInfo({ SPELL_DEATHLESS_HEAL, SPELL_DEATHLESS_GUARD, SPELL_DEATHLESS_REST });
    }

    void CalculateAmount(AuraEffect const* /*effect*/, int32& amount, bool& /*recalculate*/)
    {
        amount = -1;
    }

    void Absorb(AuraEffect* /*effect*/, DamageInfo& damage, uint32& amount)
    {
        amount = 0;
        Unit* caster = GetTarget();
        if (!caster->IsAlive() || damage.GetDamage() < caster->GetHealth() || caster->HasAura(SPELL_DEATHLESS_REST))
            return;
        if (Player* player = caster->ToPlayer())
        {
            if (player->HasSpellCooldown(SPELL_DEATHLESS_REST))
                return;
            player->AddSpellCooldown(SPELL_DEATHLESS_REST, 0, DEATHLESS_COOLDOWN);
        }
        else if (bot_ai* ai = caster->ToCreature()->GetBotAI())
        {
            // A private cooldown is not an AI castable spell; inspect its timer directly.
            if (ai->GetSpellCooldown(SPELL_DEATHLESS_REST))
                return;
            ai->SetSpellCooldown(SPELL_DEATHLESS_REST, DEATHLESS_COOLDOWN);
        }
        caster->CastSpell(caster, SPELL_DEATHLESS_REST, true);
        amount = damage.GetDamage();
        caster->CastSpell(caster, SPELL_DEATHLESS_GUARD, true);
        caster->CastCustomSpell(SPELL_DEATHLESS_HEAL, SPELLVALUE_BASE_POINT0,
            BoundedAmount(double(caster->GetMaxHealth()) * 0.35), caster, true);
    }

    void HandleRemove(AuraEffect const* /*effect*/, AuraEffectHandleModes /*mode*/)
    {
        GetTarget()->RemoveAurasDueToSpell(SPELL_DEATHLESS_GUARD);
        // The 90-second rest and cooldown survive unequip, death, and equipment swaps.
    }

    void Register() override
    {
        DoEffectCalcAmount += AuraEffectCalcAmountFn(spell_dk_tier6_deathless::CalculateAmount,
            EFFECT_0, SPELL_AURA_SCHOOL_ABSORB);
        OnEffectAbsorb += AuraEffectAbsorbFn(spell_dk_tier6_deathless::Absorb, EFFECT_0);
        AfterEffectRemove += AuraEffectRemoveFn(spell_dk_tier6_deathless::HandleRemove,
            EFFECT_0, SPELL_AURA_SCHOOL_ABSORB, AURA_EFFECT_HANDLE_REAL);
    }
};

class spell_dk_tier6_whiteout : public AuraScript
{
    PrepareAuraScript(spell_dk_tier6_whiteout);

    bool Validate(SpellInfo const* /*info*/) override
    {
        return ValidateSpellInfo({ SPELL_WHITEOUT, SPELL_WHITEOUT_DAMAGE });
    }

    void Tick(AuraEffect const* effect)
    {
        PreventDefaultAction();
        Unit* caster = GetTarget();
        if (!IsDeathKnight(caster) || !caster->IsAlive() || !caster->HasAura(SPELL_WHITEOUT))
        {
            Remove();
            return;
        }
        if (!caster->IsInCombat())
            return;
        int32 amount = BoundedAmount(double(caster->GetTotalAttackPowerValue(BASE_ATTACK)) * 0.30);
        uint8 hits = 0;
        for (Unit* target : Enemies(caster, caster))
        {
            if (hits++ == 5)
                break;
            caster->CastCustomSpell(SPELL_WHITEOUT_DAMAGE, SPELLVALUE_BASE_POINT0,
                amount, target, true, nullptr, effect);
        }
    }

    void Register() override
    {
        OnEffectPeriodic += AuraEffectPeriodicFn(spell_dk_tier6_whiteout::Tick, EFFECT_0, SPELL_AURA_PERIODIC_DUMMY);
    }
};

class spell_dk_tier6_rot : public AuraScript
{
    PrepareAuraScript(spell_dk_tier6_rot);

    void Tick(AuraEffect const* /*effect*/)
    {
        Unit* caster = GetCaster();
        if (!IsDeathKnight(caster) || !caster->IsAlive() || !caster->HasAura(SPELL_GRAVE_ROT_SET))
        {
            PreventDefaultAction();
            Remove();
        }
    }

    void Register() override
    {
        OnEffectPeriodic += AuraEffectPeriodicFn(spell_dk_tier6_rot::Tick, EFFECT_0, SPELL_AURA_PERIODIC_DAMAGE);
    }
};

class dk_tier6_cleanup : public UnitScript
{
public:
    dk_tier6_cleanup() : UnitScript("dk_tier6_cleanup", true,
        { UNITHOOK_ON_UNIT_DEATH, UNITHOOK_ON_UNIT_ENTER_EVADE_MODE }) { }

    static void Clear(Unit* unit)
    {
        if (!IsDeathKnight(unit))
            return;
        for (uint32 id : TEMPORARY_AURAS)
            unit->RemoveAurasDueToSpell(id);
    }

    void OnUnitDeath(Unit* unit, Unit* /*killer*/) override
    {
        Clear(unit);
    }

    void OnUnitEnterEvadeMode(Unit* unit, uint8 /*reason*/) override
    {
        Clear(unit);
    }
};

void AddSC_dk_tier6_sets()
{
    RegisterSpellScript(spell_dk_tier6_set_bonus);
    RegisterSpellScript(spell_dk_tier6_deathless);
    RegisterSpellScript(spell_dk_tier6_whiteout);
    RegisterSpellScript(spell_dk_tier6_rot);
    new dk_tier6_cleanup();
}
