/*
 * This file is part of the AzerothCore Project. See AUTHORS file for Copyright information
 *
 * This program is free software; you can redistribute it and/or modify it under the terms of the
 * GNU General Public License as published by the Free Software Foundation; either version 2 of the
 * License, or (at your option) any later version.
 */

#include "bot_ai.h"
#include "Creature.h"
#include "LevelingChallengeMgr.h"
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
#include <cmath>
#include <limits>
#include <memory>
#include <vector>

namespace
{
enum DkTier4Spells : uint32
{
    SPELL_DK_T4_BLOOD_2P       = 970300,
    SPELL_DK_T4_BLOOD_4P       = 970301,
    SPELL_DK_T4_FROST_2P       = 970302,
    SPELL_DK_T4_FROST_4P       = 970303,
    SPELL_DK_T4_UNHOLY_2P      = 970304,
    SPELL_DK_T4_UNHOLY_4P      = 970305,
    SPELL_DK_T4_BLOOD_SHIELD   = 970306,
    SPELL_DK_T4_BLOOD_GUARD    = 970307,
    SPELL_DK_T4_RUNIC_RETURN   = 970308,
    SPELL_DK_T4_FROZEN_TEMPO   = 970309,
    SPELL_DK_T4_GRAVE_EMPOWER  = 970310,
    SPELL_DK_T4_GRAVE_ECHO     = 970311,

    SPELL_DK_DEATH_STRIKE_HEAL = 45470,
    SPELL_DK_RUNE_STRIKE       = 56815,
    SPELL_DK_OBLITERATE        = 49020,
    SPELL_DK_FROST_STRIKE      = 49143,
    SPELL_DK_SCOURGE_STRIKE    = 55090,
    SPELL_DK_DEATH_COIL_DAMAGE = 47632,
    SPELL_DK_BLOOD_PLAGUE      = 55078,
    SPELL_DK_FROST_FEVER       = 55095
};

constexpr uint32 BLOOD_SHIELD_HEAL_PCT = 20;
constexpr uint32 BLOOD_SHIELD_HEALTH_CAP_PCT = 5;
constexpr uint32 DISEASE_ECHO_PCT = 10;
constexpr uint32 SCOURGE_ECHO_PCT = 20;
constexpr char SET_BONUS_SCRIPT_NAME[] = "spell_dk_tier4_set_bonus";

struct DeathCoilHitSnapshot
{
    Spell const* spell = nullptr;
    ObjectGuid casterGUID;
    ObjectGuid targetGUID;
    bool consumed = false;
};

constexpr std::array<uint32, 6> SET_BONUS_SPELLS =
{
    SPELL_DK_T4_BLOOD_2P, SPELL_DK_T4_BLOOD_4P, SPELL_DK_T4_FROST_2P,
    SPELL_DK_T4_FROST_4P, SPELL_DK_T4_UNHOLY_2P, SPELL_DK_T4_UNHOLY_4P
};

constexpr std::array<uint32, 4> TEMPORARY_BONUS_SPELLS =
{
    SPELL_DK_T4_BLOOD_SHIELD, SPELL_DK_T4_BLOOD_GUARD,
    SPELL_DK_T4_FROZEN_TEMPO, SPELL_DK_T4_GRAVE_EMPOWER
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

bool HasOwnDiseases(Unit* target, Unit* caster)
{
    return target && caster && target->HasAura(SPELL_DK_BLOOD_PLAGUE, caster->GetGUID()) &&
        target->HasAura(SPELL_DK_FROST_FEVER, caster->GetGUID());
}

bool IsMainHandAbility(SpellInfo const* spellInfo, uint32 firstRankId)
{
    // Threat of Thassarian's off-hand copies have separate first-rank IDs and the off-hand attribute.
    return spellInfo && spellInfo->GetFirstRankSpell()->Id == firstRankId &&
        !spellInfo->HasAttribute(SPELL_ATTR3_REQUIRES_OFF_HAND_WEAPON);
}

uint32 PercentageOf(uint32 amount, uint32 pct)
{
    return uint32(uint64(amount) * pct / 100);
}

void ClearTemporaryBonuses(Unit* unit)
{
    if (!IsDeathKnight(unit))
        return;

    for (uint32 spellId : TEMPORARY_BONUS_SPELLS)
        unit->RemoveAurasDueToSpell(spellId);

    // Passive item-set auras survive player death. Their proc cooldown must start fresh on resurrection.
    for (uint32 spellId : SET_BONUS_SPELLS)
        if (Aura* aura = unit->GetAura(spellId))
            aura->ResetProcCooldown();
}

void ApplyBloodShield(Unit* caster, uint32 healing)
{
    AuraEffect const* bonus = caster->GetAuraEffect(SPELL_DK_T4_BLOOD_2P, EFFECT_0);
    if (!bonus)
        return;

    // CalcHealAbsorb applies this factor after the Unit heal hook. Match its scaling/rounding
    // for the shield alone so healing-reduction challenges cannot be bypassed by this bonus.
    float const healingFactor = sLevelingChallengeMgr->HealingReceivedFactor(caster);
    if (healingFactor != 1.0f)
    {
        double const scaled = std::round(double(healing) * double(std::max(0.0f, healingFactor)));
        healing = uint32(std::min(scaled, double(std::numeric_limits<int32>::max())));
    }

    uint32 shield = std::min(PercentageOf(healing, BLOOD_SHIELD_HEAL_PCT),
        PercentageOf(caster->GetMaxHealth(), BLOOD_SHIELD_HEALTH_CAP_PCT));
    if (!shield)
        return;

    caster->RemoveAurasDueToSpell(SPELL_DK_T4_BLOOD_SHIELD);
    int32 amount = int32(std::min(shield, uint32(std::numeric_limits<int32>::max())));
    caster->CastCustomSpell(SPELL_DK_T4_BLOOD_SHIELD, SPELLVALUE_BASE_POINT0,
        amount, caster, true, nullptr, bonus);
}

void DealGraveEcho(Unit* caster, DamageInfo const& source, uint32 pct)
{
    Unit* victim = source.GetVictim();
    SpellInfo const* spellInfo = sSpellMgr->GetSpellInfo(SPELL_DK_T4_GRAVE_ECHO);
    uint32 amount = PercentageOf(source.GetDamage(), pct);
    if (!caster || !caster->IsAlive() || !victim || !victim->IsAlive() || !spellInfo || !amount)
        return;

    if (victim->IsImmunedToDamage(caster, spellInfo))
    {
        caster->SendSpellDamageImmune(victim, spellInfo->Id);
        return;
    }

    // The source already includes caster, class, NPCBot and target damage modifiers. Reapplying them
    // to this proportional echo would multiply the set bonus twice. Resolve only its new Shadow
    // resistance/absorb, then use the native damage, threat, AI and combat-log paths.
    DamageInfo echo(caster, victim, amount, spellInfo, SPELL_SCHOOL_MASK_SHADOW, SPELL_DIRECT_DAMAGE);
    if (source.IsChallengeAdjusted())
        echo.SetChallengeAdjusted(source.GetChallengeIncomingFactor());
    Unit::CalcAbsorbResist(echo);

    SpellNonMeleeDamage log(caster, victim, spellInfo, SPELL_SCHOOL_MASK_SHADOW);
    log.damage = echo.GetDamage();
    log.absorb = echo.GetAbsorb();
    log.resist = echo.GetResist();
    log.challengeAdjusted = echo.IsChallengeAdjusted();
    Unit::DealDamageMods(victim, log.damage, &log.absorb);
    caster->SendSpellNonMeleeDamageLog(&log);
    caster->DealSpellDamage(&log, true);
    // No secondary spell/proc event: this echo cannot recurse or trigger a second set bonus.
}
}

class spell_dk_tier4_set_bonus : public AuraScript
{
    PrepareAuraScript(spell_dk_tier4_set_bonus);

public:
    void RecordDeathCoilHit(std::shared_ptr<DeathCoilHitSnapshot> const& snapshot)
    {
        std::erase_if(_deathCoilHits, [](auto const& hit) { return hit.expired(); });
        _deathCoilHits.emplace_back(snapshot);
    }

private:
    std::vector<std::weak_ptr<DeathCoilHitSnapshot>> _deathCoilHits;

    std::shared_ptr<DeathCoilHitSnapshot> GetDeathCoilHit(
        Spell const* spell, ObjectGuid const& casterGUID, ObjectGuid const& targetGUID) const
    {
        if (spell)
            for (auto const& hit : _deathCoilHits)
                if (auto snapshot = hit.lock())
                    if (!snapshot->consumed && snapshot->spell == spell &&
                        snapshot->casterGUID == casterGUID && snapshot->targetGUID == targetGUID)
                        return snapshot;

        return nullptr;
    }

    bool Load() override
    {
        return IsDeathKnight(GetUnitOwner());
    }

    bool Validate(SpellInfo const* /*spellInfo*/) override
    {
        return ValidateSpellInfo({
            SPELL_DK_T4_BLOOD_SHIELD, SPELL_DK_T4_BLOOD_GUARD, SPELL_DK_T4_RUNIC_RETURN,
            SPELL_DK_T4_FROZEN_TEMPO, SPELL_DK_T4_GRAVE_EMPOWER, SPELL_DK_T4_GRAVE_ECHO,
            SPELL_DK_DEATH_STRIKE_HEAL, SPELL_DK_RUNE_STRIKE, SPELL_DK_OBLITERATE,
            SPELL_DK_FROST_STRIKE, SPELL_DK_SCOURGE_STRIKE, SPELL_DK_DEATH_COIL_DAMAGE,
            SPELL_DK_BLOOD_PLAGUE, SPELL_DK_FROST_FEVER
        });
    }

    bool CheckProc(ProcEventInfo& eventInfo)
    {
        Unit* caster = GetTarget();
        if (!caster || !caster->IsAlive() || eventInfo.GetActor() != caster)
            return false;

        SpellInfo const* spellInfo = eventInfo.GetSpellInfo();
        if (!spellInfo)
            return false;

        DamageInfo* damage = eventInfo.GetDamageInfo();
        if (!damage || damage->GetAttacker() != caster || !damage->GetDamage() || !damage->GetVictim())
            return false;

        switch (GetId())
        {
            case SPELL_DK_T4_BLOOD_4P:
                return IsMainHandAbility(spellInfo, SPELL_DK_RUNE_STRIKE);
            case SPELL_DK_T4_FROST_2P:
                return IsMainHandAbility(spellInfo, SPELL_DK_OBLITERATE);
            case SPELL_DK_T4_FROST_4P:
                return IsMainHandAbility(spellInfo, SPELL_DK_FROST_STRIKE) &&
                    (eventInfo.GetHitMask() & PROC_HIT_CRITICAL);
            case SPELL_DK_T4_UNHOLY_2P:
                return (eventInfo.GetTypeMask() & PROC_FLAG_DONE_PERIODIC) &&
                    (spellInfo->Id == SPELL_DK_BLOOD_PLAGUE || spellInfo->Id == SPELL_DK_FROST_FEVER);
            case SPELL_DK_T4_UNHOLY_4P:
                // A killing Death Coil removes diseases before procs. Match this payload's pre-damage snapshot.
                return spellInfo->Id == SPELL_DK_DEATH_COIL_DAMAGE &&
                    GetDeathCoilHit(eventInfo.GetProcSpell(), caster->GetGUID(), damage->GetVictim()->GetGUID());
            default:
                return false;
        }
    }

    void HandleProc(AuraEffect const* aurEff, ProcEventInfo& eventInfo)
    {
        PreventDefaultAction();
        Unit* caster = GetTarget();
        switch (GetId())
        {
            case SPELL_DK_T4_BLOOD_4P:
                caster->CastSpell(caster, SPELL_DK_T4_BLOOD_GUARD, true, nullptr, aurEff);
                break;
            case SPELL_DK_T4_FROST_2P:
                caster->CastSpell(caster, SPELL_DK_T4_RUNIC_RETURN, true, nullptr, aurEff);
                break;
            case SPELL_DK_T4_FROST_4P:
                caster->CastSpell(caster, SPELL_DK_T4_FROZEN_TEMPO, true, nullptr, aurEff);
                break;
            case SPELL_DK_T4_UNHOLY_2P:
                DealGraveEcho(caster, *eventInfo.GetDamageInfo(), DISEASE_ECHO_PCT);
                break;
            case SPELL_DK_T4_UNHOLY_4P:
                if (auto snapshot = GetDeathCoilHit(
                    eventInfo.GetProcSpell(), caster->GetGUID(), eventInfo.GetDamageInfo()->GetVictim()->GetGUID()))
                {
                    snapshot->consumed = true;
                    caster->CastSpell(caster, SPELL_DK_T4_GRAVE_EMPOWER, true, nullptr, aurEff);
                }
                break;
            default:
                break;
        }
    }

    void HandleRemove(AuraEffect const* /*aurEff*/, AuraEffectHandleModes /*mode*/)
    {
        uint32 temporarySpell = 0;
        switch (GetId())
        {
            case SPELL_DK_T4_BLOOD_2P:
                temporarySpell = SPELL_DK_T4_BLOOD_SHIELD;
                break;
            case SPELL_DK_T4_BLOOD_4P:
                temporarySpell = SPELL_DK_T4_BLOOD_GUARD;
                break;
            case SPELL_DK_T4_FROST_4P:
                temporarySpell = SPELL_DK_T4_FROZEN_TEMPO;
                break;
            case SPELL_DK_T4_UNHOLY_4P:
                temporarySpell = SPELL_DK_T4_GRAVE_EMPOWER;
                break;
            default:
                break;
        }
        if (temporarySpell)
            GetTarget()->RemoveAurasDueToSpell(temporarySpell);
    }

    void Register() override
    {
        DoCheckProc += AuraCheckProcFn(spell_dk_tier4_set_bonus::CheckProc);
        OnEffectProc += AuraEffectProcFn(
            spell_dk_tier4_set_bonus::HandleProc, EFFECT_0, SPELL_AURA_PROC_TRIGGER_SPELL);
        AfterEffectRemove += AuraEffectRemoveFn(
            spell_dk_tier4_set_bonus::HandleRemove, EFFECT_0, SPELL_AURA_PROC_TRIGGER_SPELL, AURA_EFFECT_HANDLE_REAL);
    }
};

class spell_dk_tier4_death_coil : public SpellScript
{
    PrepareSpellScript(spell_dk_tier4_death_coil);

    std::shared_ptr<DeathCoilHitSnapshot> _hitSnapshot;

    bool Validate(SpellInfo const* /*spellInfo*/) override
    {
        return ValidateSpellInfo({ SPELL_DK_T4_UNHOLY_4P, SPELL_DK_BLOOD_PLAGUE, SPELL_DK_FROST_FEVER });
    }

    void HandleHit()
    {
        _hitSnapshot.reset();
        Unit* caster = GetOriginalCaster();
        Unit* target = GetHitUnit();
        if (!IsDeathKnight(caster) || !caster->IsAlive() || !target || GetHitDamage() <= 0 ||
            caster->IsFriendlyTo(target) || !HasOwnDiseases(target, caster))
            return;

        if (Aura* bonus = caster->GetAura(SPELL_DK_T4_UNHOLY_4P))
            if (auto* script = bonus->GetScript<spell_dk_tier4_set_bonus>(SET_BONUS_SCRIPT_NAME))
            {
                _hitSnapshot = std::make_shared<DeathCoilHitSnapshot>();
                _hitSnapshot->spell = GetSpell();
                _hitSnapshot->casterGUID = caster->GetGUID();
                _hitSnapshot->targetGUID = target->GetGUID();
                script->RecordDeathCoilHit(_hitSnapshot);
            }
    }

    void HandleAfterHit()
    {
        // The SpellScript owns the snapshot. Misses/no-proc casts also release it when the script is destroyed.
        _hitSnapshot.reset();
    }

    void Register() override
    {
        OnHit += SpellHitFn(spell_dk_tier4_death_coil::HandleHit);
        AfterHit += SpellHitFn(spell_dk_tier4_death_coil::HandleAfterHit);
    }
};

class spell_dk_tier4_grave_empower : public AuraScript
{
    PrepareAuraScript(spell_dk_tier4_grave_empower);

    bool Validate(SpellInfo const* /*spellInfo*/) override
    {
        return ValidateSpellInfo({ SPELL_DK_T4_UNHOLY_4P, SPELL_DK_T4_GRAVE_ECHO, SPELL_DK_SCOURGE_STRIKE });
    }

    bool CheckProc(ProcEventInfo& eventInfo)
    {
        Unit* caster = GetTarget();
        DamageInfo* damage = eventInfo.GetDamageInfo();
        return caster && caster->IsAlive() && caster->HasAura(SPELL_DK_T4_UNHOLY_4P) &&
            eventInfo.GetActor() == caster && damage && damage->GetAttacker() == caster && damage->GetDamage() &&
            damage->GetSchoolMask() == SPELL_SCHOOL_MASK_NORMAL &&
            IsMainHandAbility(eventInfo.GetSpellInfo(), SPELL_DK_SCOURGE_STRIKE);
    }

    void HandleProc(AuraEffect const* /*aurEff*/, ProcEventInfo& eventInfo)
    {
        PreventDefaultAction();
        Unit* caster = GetTarget();
        // Consume before damage so nested damage/AI callbacks cannot use the same empowerment twice.
        GetAura()->Remove();
        DealGraveEcho(caster, *eventInfo.GetDamageInfo(), SCOURGE_ECHO_PCT);
    }

    void Register() override
    {
        DoCheckProc += AuraCheckProcFn(spell_dk_tier4_grave_empower::CheckProc);
        OnEffectProc += AuraEffectProcFn(
            spell_dk_tier4_grave_empower::HandleProc, EFFECT_0, SPELL_AURA_PROC_TRIGGER_SPELL);
    }
};

class dk_tier4_bonus_cleanup : public UnitScript
{
public:
    dk_tier4_bonus_cleanup() : UnitScript("dk_tier4_bonus_cleanup", true,
        { UNITHOOK_MODIFY_HEAL_RECEIVED, UNITHOOK_ON_UNIT_DEATH, UNITHOOK_ON_UNIT_ENTER_EVADE_MODE }) { }

    void ModifyHealReceived(Unit* target, Unit* healer, uint32& heal, SpellInfo const* spellInfo) override
    {
        // Death Strike's heal suppresses native caster procs. This Unit hook also runs for NPCBots,
        // after spell healing modifiers and before absorb/overheal; the heal amount stays unchanged.
        if (target == healer && IsDeathKnight(healer) && healer->IsAlive() && heal && spellInfo &&
            spellInfo->Id == SPELL_DK_DEATH_STRIKE_HEAL)
            ApplyBloodShield(healer, heal);
    }

    void OnUnitDeath(Unit* unit, Unit* /*killer*/) override
    {
        ClearTemporaryBonuses(unit);
    }

    void OnUnitEnterEvadeMode(Unit* unit, uint8 /*evadeReason*/) override
    {
        ClearTemporaryBonuses(unit);
    }
};

void AddSC_dk_tier4_sets()
{
    RegisterSpellScript(spell_dk_tier4_set_bonus);
    RegisterSpellScript(spell_dk_tier4_death_coil);
    RegisterSpellScript(spell_dk_tier4_grave_empower);
    new dk_tier4_bonus_cleanup();
}
