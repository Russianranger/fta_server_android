/*
 * This file is part of the AzerothCore Project. See AUTHORS file for Copyright information
 *
 * This program is free software; you can redistribute it and/or modify
 * it under the terms of the GNU General Public License as published by
 * the Free Software Foundation; either version 2 of the License, or
 * (at your option) any later version.
 */

#include "bot_ai.h"
#include "Creature.h"
#include "DBCStores.h"
#include "GameTime.h"
#include "Player.h"
#include "ScriptMgr.h"
#include "SpellAuraEffects.h"
#include "SpellAuras.h"
#include "SpellMgr.h"
#include "Unit.h"

#include <algorithm>
#include <cmath>
#include <deque>

namespace
{
enum MetaGemSpells : uint32
{
    SPELL_META_EXECUTIONER_PROC            = 600700,
    SPELL_META_EXECUTIONER_BONUS           = 600701,
    SPELL_META_LEYLINE_BUFF                = 600713,
    SPELL_META_DEEP_FOCUS_BUFF             = 600715,
    SPELL_META_VOIDCALLER_PROC             = 600716,
    SPELL_META_VOIDCALLER_BONUS            = 600717,
    SPELL_META_FLAMEHEART_PROC             = 600718,
    SPELL_META_FLAMEHEART_BONUS            = 600719,
    SPELL_META_UNSTABLE_SKY_MONITOR        = 600739,
    SPELL_META_UNSTABLE_SKY_CRIT           = 600740,
    SPELL_META_UNSTABLE_SKY_HASTE          = 600741,
    SPELL_META_UNSTABLE_EARTH_MONITOR      = 600742,
    SPELL_META_UNSTABLE_EARTH_EXPERTISE    = 600743,
    SPELL_META_UNSTABLE_EARTH_HASTE        = 600744,
    SPELL_META_MOMENTUM_STACK              = 600748,
    SPELL_META_CALCULATED_CRIT             = 600750,
};

constexpr uint32 META_BONUS_DAMAGE_PCT = 2;
constexpr uint32 LOW_HEALTH_THRESHOLD_PCT = 35;
}

class spell_meta_conditional_bonus_damage : public AuraScript
{
    PrepareAuraScript(spell_meta_conditional_bonus_damage);

    bool Validate(SpellInfo const* /*spellInfo*/) override
    {
        return ValidateSpellInfo({
            SPELL_META_EXECUTIONER_BONUS,
            SPELL_META_VOIDCALLER_BONUS,
            SPELL_META_FLAMEHEART_BONUS,
        });
    }

    bool CheckProc(ProcEventInfo& eventInfo)
    {
        DamageInfo* damageInfo = eventInfo.GetDamageInfo();
        if (!damageInfo || !damageInfo->GetDamage())
            return false;

        Unit* victim = damageInfo->GetVictim();
        if (!victim || !victim->IsAlive())
            return false;

        if (SpellInfo const* damageSpell = damageInfo->GetSpellInfo())
        {
            switch (damageSpell->Id)
            {
                case SPELL_META_EXECUTIONER_BONUS:
                case SPELL_META_VOIDCALLER_BONUS:
                case SPELL_META_FLAMEHEART_BONUS:
                    return false;
                default:
                    break;
            }
        }

        return GetId() != SPELL_META_EXECUTIONER_PROC || victim->HealthBelowPct(LOW_HEALTH_THRESHOLD_PCT);
    }

    void HandleProc(AuraEffect const* aurEff, ProcEventInfo& eventInfo)
    {
        PreventDefaultAction();

        DamageInfo* damageInfo = eventInfo.GetDamageInfo();
        Unit* owner = GetTarget();
        Unit* victim = damageInfo ? damageInfo->GetVictim() : nullptr;
        if (!owner || !victim)
            return;

        uint32 triggerSpell = 0;
        switch (GetId())
        {
            case SPELL_META_EXECUTIONER_PROC:
                triggerSpell = SPELL_META_EXECUTIONER_BONUS;
                break;
            case SPELL_META_VOIDCALLER_PROC:
                triggerSpell = SPELL_META_VOIDCALLER_BONUS;
                break;
            case SPELL_META_FLAMEHEART_PROC:
                triggerSpell = SPELL_META_FLAMEHEART_BONUS;
                break;
            default:
                return;
        }

        int32 bonusDamage = std::max<int32>(1, CalculatePct(static_cast<int32>(damageInfo->GetDamage()), META_BONUS_DAMAGE_PCT));
        owner->CastCustomSpell(triggerSpell, SPELLVALUE_BASE_POINT0, bonusDamage, victim, true, nullptr, aurEff);
    }

    void Register() override
    {
        DoCheckProc += AuraCheckProcFn(spell_meta_conditional_bonus_damage::CheckProc);
        OnEffectProc += AuraEffectProcFn(
            spell_meta_conditional_bonus_damage::HandleProc, EFFECT_0, SPELL_AURA_PROC_TRIGGER_SPELL);
    }
};

class spell_meta_leyline : public AuraScript
{
    PrepareAuraScript(spell_meta_leyline);

    bool Validate(SpellInfo const* /*spellInfo*/) override
    {
        return ValidateSpellInfo({ SPELL_META_LEYLINE_BUFF });
    }

    void HandleProc(AuraEffect const* aurEff, ProcEventInfo& eventInfo)
    {
        PreventDefaultAction();

        if (!eventInfo.GetSpellInfo())
            return;

        uint64 now = GameTime::GetGameTimeMS().count();
        while (!_casts.empty() && _casts.front() + 6000 < now)
            _casts.pop_front();

        _casts.push_back(now);
        if (_casts.size() < 3)
            return;

        _casts.clear();
        GetTarget()->CastSpell(GetTarget(), SPELL_META_LEYLINE_BUFF, true, nullptr, aurEff);
    }

    void Register() override
    {
        OnEffectProc += AuraEffectProcFn(spell_meta_leyline::HandleProc, EFFECT_0, SPELL_AURA_PROC_TRIGGER_SPELL);
    }

private:
    std::deque<uint64> _casts;
};

class spell_meta_deep_focus : public AuraScript
{
    PrepareAuraScript(spell_meta_deep_focus);

    bool Validate(SpellInfo const* /*spellInfo*/) override
    {
        return ValidateSpellInfo({ SPELL_META_DEEP_FOCUS_BUFF });
    }

    void HandlePeriodic(AuraEffect const* aurEff)
    {
        Unit* owner = GetTarget();
        if (!owner || !owner->IsAlive())
            return;

        if (_granted && !owner->HasAura(SPELL_META_DEEP_FOCUS_BUFF))
        {
            _stationaryTicks = 0;
            _granted = false;
        }

        if (owner->isMoving())
        {
            _stationaryTicks = 0;
            _granted = false;
            owner->RemoveAurasDueToSpell(SPELL_META_DEEP_FOCUS_BUFF);
            return;
        }

        if (_granted)
            return;

        if (++_stationaryTicks < 3)
            return;

        owner->CastSpell(owner, SPELL_META_DEEP_FOCUS_BUFF, true, nullptr, aurEff);
        _granted = owner->HasAura(SPELL_META_DEEP_FOCUS_BUFF);
    }

    void HandleRemove(AuraEffect const* /*aurEff*/, AuraEffectHandleModes /*mode*/)
    {
        GetTarget()->RemoveAurasDueToSpell(SPELL_META_DEEP_FOCUS_BUFF);
    }

    void Register() override
    {
        OnEffectPeriodic += AuraEffectPeriodicFn(
            spell_meta_deep_focus::HandlePeriodic, EFFECT_0, SPELL_AURA_PERIODIC_DUMMY);
        AfterEffectRemove += AuraEffectRemoveFn(
            spell_meta_deep_focus::HandleRemove, EFFECT_0, SPELL_AURA_PERIODIC_DUMMY, AURA_EFFECT_HANDLE_REAL);
    }

private:
    uint8 _stationaryTicks = 0;
    bool _granted = false;
};

class spell_meta_overhealing : public AuraScript
{
    PrepareAuraScript(spell_meta_overhealing);

    bool CheckProc(ProcEventInfo& eventInfo)
    {
        HealInfo* healInfo = eventInfo.GetHealInfo();
        return healInfo && healInfo->GetHeal() > healInfo->GetEffectiveHeal();
    }

    void Register() override
    {
        DoCheckProc += AuraCheckProcFn(spell_meta_overhealing::CheckProc);
    }
};

class spell_meta_low_health_heal : public AuraScript
{
    PrepareAuraScript(spell_meta_low_health_heal);

    bool CheckProc(ProcEventInfo& eventInfo)
    {
        HealInfo* healInfo = eventInfo.GetHealInfo();
        Unit* target = healInfo ? healInfo->GetTarget() : nullptr;
        if (!target || !target->GetMaxHealth())
            return false;

        uint32 currentHealth = target->GetHealth();
        uint32 effectiveHeal = healInfo->GetEffectiveHeal();
        uint32 healthBeforeHeal = currentHealth > effectiveHeal ? currentHealth - effectiveHeal : 0;
        return uint64(healthBeforeHeal) * 100 < uint64(target->GetMaxHealth()) * LOW_HEALTH_THRESHOLD_PCT;
    }

    void Register() override
    {
        DoCheckProc += AuraCheckProcFn(spell_meta_low_health_heal::CheckProc);
    }
};

class spell_meta_guardian_threshold : public AuraScript
{
    PrepareAuraScript(spell_meta_guardian_threshold);

    bool CheckProc(ProcEventInfo& eventInfo)
    {
        DamageInfo* damageInfo = eventInfo.GetDamageInfo();
        Unit* owner = GetTarget();
        if (!damageInfo || !owner || !owner->GetMaxHealth())
            return false;

        uint64 healthAfterDamage = owner->GetHealth();
        uint64 healthBeforeDamage = std::min<uint64>(
            owner->GetMaxHealth(), healthAfterDamage + damageInfo->GetDamage());
        uint64 threshold = uint64(owner->GetMaxHealth()) * LOW_HEALTH_THRESHOLD_PCT;
        return healthBeforeDamage * 100 >= threshold && healthAfterDamage * 100 < threshold;
    }

    void Register() override
    {
        DoCheckProc += AuraCheckProcFn(spell_meta_guardian_threshold::CheckProc);
    }
};

class spell_meta_unstable : public AuraScript
{
    PrepareAuraScript(spell_meta_unstable);

    bool Validate(SpellInfo const* /*spellInfo*/) override
    {
        return ValidateSpellInfo({
            SPELL_META_UNSTABLE_SKY_CRIT,
            SPELL_META_UNSTABLE_SKY_HASTE,
            SPELL_META_UNSTABLE_EARTH_EXPERTISE,
            SPELL_META_UNSTABLE_EARTH_HASTE,
        });
    }

    void GetChildSpells(uint32& first, uint32& second) const
    {
        if (GetId() == SPELL_META_UNSTABLE_SKY_MONITOR)
        {
            first = SPELL_META_UNSTABLE_SKY_CRIT;
            second = SPELL_META_UNSTABLE_SKY_HASTE;
        }
        else
        {
            first = SPELL_META_UNSTABLE_EARTH_EXPERTISE;
            second = SPELL_META_UNSTABLE_EARTH_HASTE;
        }
    }

    void ClearChildren()
    {
        uint32 first = 0;
        uint32 second = 0;
        GetChildSpells(first, second);
        GetTarget()->RemoveAurasDueToSpell(first);
        GetTarget()->RemoveAurasDueToSpell(second);
    }

    void HandlePeriodic(AuraEffect const* aurEff)
    {
        Unit* owner = GetTarget();
        if (!owner || !owner->IsAlive())
            return;

        uint32 first = 0;
        uint32 second = 0;
        GetChildSpells(first, second);
        if (!owner->IsInCombat())
        {
            ClearChildren();
            _combatSeconds = 0;
            _applied = false;
            _firstActive = true;
            return;
        }

        if (!_applied)
        {
            owner->CastSpell(owner, first, true, nullptr, aurEff);
            _applied = true;
            _firstActive = true;
            return;
        }

        if (++_combatSeconds < 20)
            return;

        _combatSeconds = 0;
        owner->RemoveAurasDueToSpell(_firstActive ? first : second);
        owner->CastSpell(owner, _firstActive ? second : first, true, nullptr, aurEff);
        _firstActive = !_firstActive;
    }

    void HandleRemove(AuraEffect const* /*aurEff*/, AuraEffectHandleModes /*mode*/)
    {
        ClearChildren();
    }

    void Register() override
    {
        OnEffectPeriodic += AuraEffectPeriodicFn(spell_meta_unstable::HandlePeriodic, EFFECT_0, SPELL_AURA_PERIODIC_DUMMY);
        AfterEffectRemove += AuraEffectRemoveFn(
            spell_meta_unstable::HandleRemove, EFFECT_0, SPELL_AURA_PERIODIC_DUMMY, AURA_EFFECT_HANDLE_REAL);
    }

private:
    uint8 _combatSeconds = 0;
    bool _applied = false;
    bool _firstActive = true;
};

class spell_meta_momentum : public AuraScript
{
    PrepareAuraScript(spell_meta_momentum);

    bool Validate(SpellInfo const* /*spellInfo*/) override
    {
        return ValidateSpellInfo({ SPELL_META_MOMENTUM_STACK });
    }

    void HandlePeriodic(AuraEffect const* aurEff)
    {
        Unit* owner = GetTarget();
        if (!owner || !owner->IsAlive())
            return;

        if (!owner->IsInCombat())
        {
            _combatSeconds = 0;
            owner->RemoveAurasDueToSpell(SPELL_META_MOMENTUM_STACK);
            return;
        }

        if (++_combatSeconds < 10)
            return;

        _combatSeconds = 0;
        if (Aura* momentum = owner->GetAura(SPELL_META_MOMENTUM_STACK))
        {
            if (momentum->GetStackAmount() < 5)
                momentum->ModStackAmount(1);
        }
        else
        {
            owner->CastSpell(owner, SPELL_META_MOMENTUM_STACK, true, nullptr, aurEff);
        }
    }

    void HandleRemove(AuraEffect const* /*aurEff*/, AuraEffectHandleModes /*mode*/)
    {
        GetTarget()->RemoveAurasDueToSpell(SPELL_META_MOMENTUM_STACK);
    }

    void Register() override
    {
        OnEffectPeriodic += AuraEffectPeriodicFn(spell_meta_momentum::HandlePeriodic, EFFECT_0, SPELL_AURA_PERIODIC_DUMMY);
        AfterEffectRemove += AuraEffectRemoveFn(
            spell_meta_momentum::HandleRemove, EFFECT_0, SPELL_AURA_PERIODIC_DUMMY, AURA_EFFECT_HANDLE_REAL);
    }

private:
    uint8 _combatSeconds = 0;
};

class spell_meta_calculated : public AuraScript
{
    PrepareAuraScript(spell_meta_calculated);

    bool Validate(SpellInfo const* /*spellInfo*/) override
    {
        return ValidateSpellInfo({ SPELL_META_CALCULATED_CRIT });
    }

    static bool UsesPhysicalCap(Unit* owner, uint8 classId, bot_ai const* botAI)
    {
        if (botAI)
        {
            switch (botAI->GetBotClass())
            {
                case BOT_CLASS_PALADIN:
                    return botAI->GetSpec() != BOT_SPEC_PALADIN_HOLY;
                case BOT_CLASS_SHAMAN:
                    return botAI->GetSpec() == BOT_SPEC_SHAMAN_ENHANCEMENT;
                case BOT_CLASS_DRUID:
                    return botAI->GetSpec() == BOT_SPEC_DRUID_FERAL;
                default:
                    break;
            }
        }

        switch (classId)
        {
            case CLASS_WARRIOR:
            case CLASS_ROGUE:
            case CLASS_HUNTER:
            case CLASS_DEATH_KNIGHT:
                return true;
            case CLASS_PRIEST:
            case CLASS_MAGE:
            case CLASS_WARLOCK:
                return false;
            default:
            {
                float attackPower = owner->GetTotalAttackPowerValue(BASE_ATTACK);
                int32 spellPower = std::max<int32>(0, owner->SpellBaseDamageBonusDone(SPELL_SCHOOL_MASK_MAGIC));
                return attackPower > float(spellPower * 2);
            }
        }
    }

    void HandlePeriodic(AuraEffect const* aurEff)
    {
        Unit* owner = GetTarget();
        Player* player = owner->ToPlayer();
        bot_ai* botAI = owner->IsNPCBot() ? owner->ToCreature()->GetBotAI() : nullptr;
        if (!player && !botAI)
            return;

        uint8 classId = botAI ? botAI->GetPlayerClass() : player->getClass();
        bool physical = UsesPhysicalCap(owner, classId, botAI);
        CombatRating rating = physical
            ? (classId == CLASS_HUNTER ? CR_HIT_RANGED : CR_HIT_MELEE)
            : CR_HIT_SPELL;
        float ratingMultiplier;
        uint32 rawHitRating;
        if (player)
        {
            ratingMultiplier = player->GetRatingMultiplier(rating);
            rawHitRating = player->GetUInt32Value(
                static_cast<uint16>(PLAYER_FIELD_COMBAT_RATING_1) + static_cast<uint16>(rating));
        }
        else
        {
            // Match NPCBot rating conversion and its shared pool of hit-rating item stats.
            GtCombatRatingsEntry const* combatRating = sGtCombatRatingsStore.LookupEntry(
                rating * GT_MAX_LEVEL + owner->GetLevel() - 1);
            GtOCTClassCombatRatingScalarEntry const* classRating = sGtOCTClassCombatRatingScalarStore.LookupEntry(
                (classId - 1) * GT_MAX_RATING + rating + 1);
            ratingMultiplier = combatRating && classRating ? classRating->ratio / combatRating->ratio : 1.0f;

            float hitRating = botAI->GetTotalBotStat(BOT_STAT_MOD_HIT_MELEE_RATING)
                + botAI->GetTotalBotStat(BOT_STAT_MOD_HIT_RANGED_RATING)
                + botAI->GetTotalBotStat(BOT_STAT_MOD_HIT_SPELL_RATING)
                + botAI->GetTotalBotStat(BOT_STAT_MOD_HIT_RATING);
            hitRating += owner->GetTotalAuraModifierByMiscMask(
                SPELL_AURA_MOD_RATING, (1u << CR_HIT_MELEE) | (1u << CR_HIT_RANGED) | (1u << CR_HIT_SPELL));
            rawHitRating = static_cast<uint32>(std::max(0.0f, hitRating));
        }

        if (ratingMultiplier <= 0.0f)
            return;

        float capPct = physical ? 8.0f : 17.0f;
        uint32 capRating = static_cast<uint32>(std::ceil(capPct / ratingMultiplier));
        int32 critBonus = rawHitRating > capRating ? static_cast<int32>((rawHitRating - capRating) / 4) : 0;

        if (critBonus <= 0)
        {
            owner->RemoveAurasDueToSpell(SPELL_META_CALCULATED_CRIT);
            return;
        }

        if (Aura* critAura = owner->GetAura(SPELL_META_CALCULATED_CRIT, owner->GetGUID()))
        {
            if (AuraEffect* critEffect = critAura->GetEffect(EFFECT_0))
                if (critEffect->GetAmount() != critBonus)
                    critEffect->ChangeAmount(critBonus);

            critAura->RefreshDuration();
            return;
        }

        owner->CastCustomSpell(
            SPELL_META_CALCULATED_CRIT, SPELLVALUE_BASE_POINT0, critBonus, owner, true, nullptr, aurEff);
    }

    void HandleRemove(AuraEffect const* /*aurEff*/, AuraEffectHandleModes /*mode*/)
    {
        GetTarget()->RemoveAurasDueToSpell(SPELL_META_CALCULATED_CRIT);
    }

    void Register() override
    {
        OnEffectPeriodic += AuraEffectPeriodicFn(spell_meta_calculated::HandlePeriodic, EFFECT_0, SPELL_AURA_PERIODIC_DUMMY);
        AfterEffectRemove += AuraEffectRemoveFn(
            spell_meta_calculated::HandleRemove, EFFECT_0, SPELL_AURA_PERIODIC_DUMMY, AURA_EFFECT_HANDLE_REAL);
    }
};

void AddSC_meta_gem_scripts()
{
    RegisterSpellScript(spell_meta_conditional_bonus_damage);
    RegisterSpellScript(spell_meta_leyline);
    RegisterSpellScript(spell_meta_deep_focus);
    RegisterSpellScript(spell_meta_overhealing);
    RegisterSpellScript(spell_meta_low_health_heal);
    RegisterSpellScript(spell_meta_guardian_threshold);
    RegisterSpellScript(spell_meta_unstable);
    RegisterSpellScript(spell_meta_momentum);
    RegisterSpellScript(spell_meta_calculated);
}
