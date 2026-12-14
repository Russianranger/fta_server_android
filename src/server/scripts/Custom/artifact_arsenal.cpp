/*
 * This file is part of the AzerothCore Project. See AUTHORS file for Copyright information
 * SPDX-License-Identifier: GPL-2.0-or-later
 */

#include "ArtifactArsenal.h"
#include "Creature.h"
#include "Item.h"
#include "Player.h"
#include "ScriptMgr.h"
#include "SpellAuraEffects.h"
#include "SpellMgr.h"
#include "SpellScript.h"
#include "bot_ai.h"

namespace
{
    using namespace ArtifactArsenal;

    Item* EquippedItem(Unit* wearer, WeaponAttackType attack)
    {
        if (!wearer || attack == RANGED_ATTACK || wearer->IsInFeralForm())
            return nullptr;
        if (Player* player = wearer->ToPlayer())
        {
            return player->GetItemByPos(INVENTORY_SLOT_BAG_0,
                attack == OFF_ATTACK ? EQUIPMENT_SLOT_OFFHAND : EQUIPMENT_SLOT_MAINHAND);
        }
        if (Creature* creature = wearer->ToCreature(); creature && creature->IsNPCBot())
            if (bot_ai* ai = creature->GetBotAI())
                return ai->GetEquips(attack == OFF_ATTACK ? BOT_SLOT_OFFHAND : BOT_SLOT_MAINHAND);
        return nullptr;
    }

    bool HasItem(Unit* wearer, uint32 entry)
    {
        for (WeaponAttackType attack : { BASE_ATTACK, OFF_ATTACK })
            if (Item* item = EquippedItem(wearer, attack); item && item->GetEntry() == entry && !item->IsBroken())
                return true;
        return false;
    }

    bool WeaponHit(Aura const* aura, Unit* wearer, ProcEventInfo& eventInfo, uint32 entry)
    {
        DamageInfo const* damage = eventInfo.GetDamageInfo();
        Unit* victim = eventInfo.GetActionTarget();
        if (!wearer->IsAlive() || eventInfo.GetActor() != wearer || !damage || !damage->GetDamage() ||
            !victim || !victim->IsAlive() || !wearer->IsValidAttackTarget(victim))
            return false;
        if (SpellInfo const* spell = eventInfo.GetSpellInfo())
            if (spell->DmgClass != SPELL_DAMAGE_CLASS_MELEE ||
                (spell->Id >= SPELL_DRAGONSLAYERS_HEART && spell->Id <= SPELL_EARTHWARDERS_REPRISAL))
                return false;
        Item* item = EquippedItem(wearer, damage->GetAttackType());
        return item && item->GetEntry() == entry && !item->IsBroken() &&
            item->GetGUID() == aura->GetCastItemGUID();
    }

    void CancelAura(Unit* wearer, uint32 spell)
    {
        if (Aura* aura = wearer->GetAura(spell, wearer->GetGUID()))
            aura->Remove(AURA_REMOVE_BY_CANCEL);
    }

    uint32 RequiredItem(uint32 spell)
    {
        switch (spell)
        {
            case SPELL_WYRMFALL:
                return ITEM_DRAGONSLAYERS_EDGE;
            case SPELL_SUNDERING_IMPACT:
            case SPELL_AFTERSHOCK:
                return ITEM_LEGIONBREAKER_MACE;
            case SPELL_EARTHWARDERS_REPRISAL:
                return ITEM_LEGIONBREAKER_SHIELD;
            default:
                return 0;
        }
    }
}

// Each weapon aura belongs to its actual equipped item and only accepts that hand's direct melee hits.
class spell_artifact_dragonslayers_heart : public AuraScript
{
    PrepareAuraScript(spell_artifact_dragonslayers_heart);

    bool Validate(SpellInfo const* /*spellInfo*/) override
    {
        return ValidateSpellInfo({ SPELL_CINDERBRAND, SPELL_WYRMFALL, SPELL_SLAYERS_MOMENTUM });
    }

    bool CheckProc(ProcEventInfo& eventInfo)
    {
        return WeaponHit(GetAura(), GetTarget(), eventInfo, ITEM_DRAGONSLAYERS_EDGE);
    }

    void HandleProc(AuraEffect const* effect, ProcEventInfo& eventInfo)
    {
        PreventDefaultAction();
        Unit* wearer = GetTarget();
        Unit* victim = eventInfo.GetActionTarget();
        wearer->CastSpell(victim, SPELL_CINDERBRAND, true, nullptr, effect);
        Aura* brand = victim->GetAura(SPELL_CINDERBRAND, wearer->GetGUID());
        if (!brand || brand->GetStackAmount() < BrandThreshold(victim->HealthBelowPct(20)))
            return;

        // Remove before the burst. Only this wielder's brands are consumed.
        brand->Remove();
        int32 damage = ScaledAmount(2400., .60, wearer->GetTotalAttackPowerValue(BASE_ATTACK));
        wearer->CastCustomSpell(SPELL_WYRMFALL, SPELLVALUE_BASE_POINT0, damage, victim, true, nullptr, effect);
        wearer->CastSpell(wearer, SPELL_SLAYERS_MOMENTUM, true, nullptr, effect);
    }

    void OnRemove(AuraEffect const* /*effect*/, AuraEffectHandleModes /*mode*/)
    {
        CancelAura(GetTarget(), SPELL_SLAYERS_MOMENTUM);
    }

    void Register() override
    {
        DoCheckProc += AuraCheckProcFn(spell_artifact_dragonslayers_heart::CheckProc);
        OnEffectProc += AuraEffectProcFn(spell_artifact_dragonslayers_heart::HandleProc, EFFECT_0, SPELL_AURA_DUMMY);
        AfterEffectRemove += AuraEffectRemoveFn(spell_artifact_dragonslayers_heart::OnRemove,
            EFFECT_0, SPELL_AURA_DUMMY, AURA_EFFECT_HANDLE_REAL);
    }
};

class spell_artifact_heart_of_deep_earth : public AuraScript
{
    PrepareAuraScript(spell_artifact_heart_of_deep_earth);

    bool Validate(SpellInfo const* /*spellInfo*/) override
    {
        return ValidateSpellInfo({ SPELL_FAULTLINE, SPELL_SUNDERING_IMPACT, SPELL_AFTERSHOCK,
            SPELL_OBSIDIAN_SCALES, SPELL_DEEP_EARTH_REPOSE, SPELL_STONEHEARTS_REPOSE });
    }

    bool CheckProc(ProcEventInfo& eventInfo)
    {
        return !GetTarget()->HasAura(SPELL_DEEP_EARTH_REPOSE) &&
            (eventInfo.GetHitMask() & PROC_HIT_CRITICAL) &&
            WeaponHit(GetAura(), GetTarget(), eventInfo, ITEM_LEGIONBREAKER_MACE);
    }

    void HandleProc(AuraEffect const* effect, ProcEventInfo& eventInfo)
    {
        PreventDefaultAction();
        Unit* wearer = GetTarget();
        Unit* victim = eventInfo.GetActionTarget();
        double attackPower = wearer->GetTotalAttackPowerValue(BASE_ATTACK);
        wearer->CastSpell(wearer, SPELL_DEEP_EARTH_REPOSE, true, nullptr, effect);
        int32 aftershock = ScaledAmount(900., .20, attackPower);
        wearer->CastCustomSpell(SPELL_FAULTLINE, SPELLVALUE_BASE_POINT0, aftershock, victim, true, nullptr, effect);
        int32 impact = ScaledAmount(1500., .40, attackPower);
        wearer->CastCustomSpell(SPELL_SUNDERING_IMPACT, SPELLVALUE_BASE_POINT0, impact, victim, true, nullptr, effect);
        wearer->CastSpell(wearer, SPELL_OBSIDIAN_SCALES, true, nullptr, effect);

        if (HasItem(wearer, ITEM_LEGIONBREAKER_SHIELD))
            if (Aura* repose = wearer->GetAura(SPELL_STONEHEARTS_REPOSE, wearer->GetGUID()))
            {
                int32 remaining = repose->GetDuration() - ResonanceReductionMs;
                if (remaining > 0)
                    repose->SetDuration(remaining);
                else
                    repose->Remove(AURA_REMOVE_BY_EXPIRE);
            }
    }

    void OnRemove(AuraEffect const* /*effect*/, AuraEffectHandleModes /*mode*/)
    {
        CancelAura(GetTarget(), SPELL_OBSIDIAN_SCALES);
    }

    void Register() override
    {
        DoCheckProc += AuraCheckProcFn(spell_artifact_heart_of_deep_earth::CheckProc);
        OnEffectProc += AuraEffectProcFn(spell_artifact_heart_of_deep_earth::HandleProc, EFFECT_0, SPELL_AURA_DUMMY);
        AfterEffectRemove += AuraEffectRemoveFn(spell_artifact_heart_of_deep_earth::OnRemove,
            EFFECT_0, SPELL_AURA_DUMMY, AURA_EFFECT_HANDLE_REAL);
    }
};

class spell_artifact_faultline : public AuraScript
{
    PrepareAuraScript(spell_artifact_faultline);

    bool Validate(SpellInfo const* /*spellInfo*/) override
    {
        return ValidateSpellInfo({ SPELL_AFTERSHOCK });
    }

    void Tick(AuraEffect const* effect)
    {
        Unit* caster = GetCaster();
        Unit* victim = GetTarget();
        // Native periodic scheduling owns both delayed pulses; no stored Unit pointers or detached tasks.
        if (effect->GetTickNumber() > 2 || !caster || !caster->IsAlive() || !victim->IsAlive() ||
            !caster->IsInWorld() || !HasItem(caster, ITEM_LEGIONBREAKER_MACE) ||
            !caster->IsWithinDistInMap(victim, 40.f))
            return;
        caster->CastCustomSpell(SPELL_AFTERSHOCK, SPELLVALUE_BASE_POINT0, effect->GetAmount(),
            victim, true, nullptr, effect);
    }

    void Register() override
    {
        OnEffectPeriodic += AuraEffectPeriodicFn(spell_artifact_faultline::Tick, EFFECT_0, SPELL_AURA_PERIODIC_DUMMY);
    }
};

class spell_artifact_earthwarders_covenant : public AuraScript
{
    PrepareAuraScript(spell_artifact_earthwarders_covenant);
    uint64 _pressure = 0;

    bool Validate(SpellInfo const* /*spellInfo*/) override
    {
        return ValidateSpellInfo({ SPELL_LAST_BASTION, SPELL_STONEHEARTS_REPOSE });
    }

    bool CheckProc(ProcEventInfo& eventInfo)
    {
        Unit* wearer = GetTarget();
        Unit* attacker = eventInfo.GetActor();
        DamageInfo const* damage = eventInfo.GetDamageInfo();
        Item* shield = EquippedItem(wearer, OFF_ATTACK);
        return wearer->IsAlive() && attacker && attacker != wearer && damage && damage->GetDamage() &&
            wearer->IsValidAttackTarget(attacker) && shield && !shield->IsBroken() &&
            shield->GetEntry() == ITEM_LEGIONBREAKER_SHIELD && shield->GetGUID() == GetAura()->GetCastItemGUID() &&
            !wearer->HasAura(SPELL_STONEHEARTS_REPOSE) && !wearer->HasAura(SPELL_LAST_BASTION);
    }

    void HandleProc(AuraEffect const* effect, ProcEventInfo& eventInfo)
    {
        PreventDefaultAction();
        Unit* wearer = GetTarget();
        if (!AddPressure(_pressure, eventInfo.GetDamageInfo()->GetDamage(), wearer->GetMaxHealth(),
            wearer->HealthBelowPct(35)))
            return;
        _pressure = 0;
        wearer->CastSpell(wearer, SPELL_LAST_BASTION, true, nullptr, effect);
        if (wearer->HasAura(SPELL_LAST_BASTION))
            wearer->CastSpell(wearer, SPELL_STONEHEARTS_REPOSE, true, nullptr, effect);
    }

    void Tick(AuraEffect const* /*effect*/)
    {
        if (!GetTarget()->IsInCombat())
            _pressure = 0;
    }

    void OnRemove(AuraEffect const* /*effect*/, AuraEffectHandleModes /*mode*/)
    {
        // Unequipping cancels the stored blast; it cannot be used as a free detonation button.
        CancelAura(GetTarget(), SPELL_LAST_BASTION);
    }

    void Register() override
    {
        DoCheckProc += AuraCheckProcFn(spell_artifact_earthwarders_covenant::CheckProc);
        OnEffectProc += AuraEffectProcFn(spell_artifact_earthwarders_covenant::HandleProc,
            EFFECT_0, SPELL_AURA_DUMMY);
        OnEffectPeriodic += AuraEffectPeriodicFn(spell_artifact_earthwarders_covenant::Tick,
            EFFECT_1, SPELL_AURA_PERIODIC_DUMMY);
        AfterEffectRemove += AuraEffectRemoveFn(spell_artifact_earthwarders_covenant::OnRemove,
            EFFECT_0, SPELL_AURA_DUMMY, AURA_EFFECT_HANDLE_REAL);
    }
};

class spell_artifact_arsenal_absorb : public AuraScript
{
    PrepareAuraScript(spell_artifact_arsenal_absorb);
    uint64 _absorbed = 0;
    uint32 _capacity = 0;

    bool Validate(SpellInfo const* /*spellInfo*/) override
    {
        return ValidateSpellInfo({ SPELL_EARTHWARDERS_REPRISAL });
    }

    void CalculateAmount(AuraEffect const* /*effect*/, int32& amount, bool& canRecalculate)
    {
        canRecalculate = false;
        Unit* wearer = GetUnitOwner();
        double attackPower = wearer->GetTotalAttackPowerValue(BASE_ATTACK);
        amount = GetId() == SPELL_LAST_BASTION ? BastionCapacity(wearer->GetMaxHealth(), attackPower) :
            ScaledAmount(wearer->GetMaxHealth() * .06, .25, attackPower);
        _capacity = amount;
    }

    void AfterAbsorb(AuraEffect* /*effect*/, DamageInfo& /*damage*/, uint32& absorbed)
    {
        _absorbed = std::min<uint64>(_capacity, _absorbed + absorbed);
    }

    void OnRemove(AuraEffect const* effect, AuraEffectHandleModes /*mode*/)
    {
        if (GetId() != SPELL_LAST_BASTION || !_absorbed)
            return;
        AuraRemoveMode removeMode = GetTargetApplication()->GetRemoveMode();
        Unit* wearer = GetTarget();
        if (removeMode == AURA_REMOVE_BY_CANCEL || removeMode == AURA_REMOVE_BY_DEATH ||
            !wearer->IsAlive() || !wearer->IsInWorld() || !wearer->IsInCombat() ||
            !wearer->HasAura(SPELL_EARTHWARDERS_COVENANT) || !HasItem(wearer, ITEM_LEGIONBREAKER_SHIELD))
            return;
        int32 damage = ReprisalDamage(_absorbed, wearer->GetMaxHealth(),
            wearer->GetTotalAttackPowerValue(BASE_ATTACK));
        wearer->CastCustomSpell(SPELL_EARTHWARDERS_REPRISAL, SPELLVALUE_BASE_POINT0, damage,
            wearer, true, nullptr, effect);
    }

    void Register() override
    {
        DoEffectCalcAmount += AuraEffectCalcAmountFn(spell_artifact_arsenal_absorb::CalculateAmount,
            EFFECT_0, SPELL_AURA_SCHOOL_ABSORB);
        AfterEffectAbsorb += AuraEffectAbsorbFn(spell_artifact_arsenal_absorb::AfterAbsorb, EFFECT_0);
        AfterEffectRemove += AuraEffectRemoveFn(spell_artifact_arsenal_absorb::OnRemove,
            EFFECT_0, SPELL_AURA_SCHOOL_ABSORB, AURA_EFFECT_HANDLE_REAL);
    }
};

class spell_artifact_arsenal_burst : public SpellScript
{
    PrepareSpellScript(spell_artifact_arsenal_burst);

    SpellCastResult CheckCast()
    {
        return HasItem(GetCaster(), RequiredItem(GetSpellInfo()->Id)) ? SPELL_CAST_OK : SPELL_FAILED_EQUIPPED_ITEM;
    }

    void SelectTargets(std::list<WorldObject*>& targets)
    {
        Unit* caster = GetCaster();
        targets.remove_if([caster](WorldObject* object)
        {
            Unit* target = object->ToUnit();
            return !target || !target->IsAlive() || !caster->IsValidAttackTarget(target) ||
                !caster->IsInCombatWith(target) || target->HasBreakableByDamageCrowdControlAura();
        });
        WorldObject* center = GetExplTargetUnit() ? GetExplTargetUnit() : caster;
        targets.sort([center](WorldObject* left, WorldObject* right)
        {
            return center->GetExactDistSq(left) < center->GetExactDistSq(right);
        });
        if (targets.size() > MaximumBurstTargets)
            targets.resize(MaximumBurstTargets);
    }

    void HandleHit()
    {
        if (GetSpellInfo()->Id == SPELL_WYRMFALL && GetHitUnit()->GetCreatureType() == CREATURE_TYPE_DRAGONKIN)
            SetHitDamage(BoundedAmount(GetHitDamage() * 1.25));
    }

    void Register() override
    {
        OnCheckCast += SpellCheckCastFn(spell_artifact_arsenal_burst::CheckCast);
        OnObjectAreaTargetSelect += SpellObjectAreaTargetSelectFn(spell_artifact_arsenal_burst::SelectTargets,
            EFFECT_0, TARGET_UNIT_DEST_AREA_ENEMY);
        OnHit += SpellHitFn(spell_artifact_arsenal_burst::HandleHit);
    }
};

void AddSC_artifact_arsenal()
{
    RegisterSpellScript(spell_artifact_dragonslayers_heart);
    RegisterSpellScript(spell_artifact_heart_of_deep_earth);
    RegisterSpellScript(spell_artifact_faultline);
    RegisterSpellScript(spell_artifact_earthwarders_covenant);
    RegisterSpellScript(spell_artifact_arsenal_absorb);
    RegisterSpellScript(spell_artifact_arsenal_burst);
}
