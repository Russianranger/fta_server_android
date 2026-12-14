#include "ScriptMgr.h"
#include "SpellAuraEffects.h"
#include "SpellScript.h"

namespace
{
    enum CustomPalTierSpells : uint32
    {
        // Ret set auras
        SPELL_PAL_T4_RET_2P = 600400,
        SPELL_PAL_T4_RET_4P = 600401,
        SPELL_PAL_T5_RET_2P = 600402,
        SPELL_PAL_T5_RET_4P = 600403,
        SPELL_PAL_T6_RET_2P = 600404,
        SPELL_PAL_T6_RET_4P = 600405,

        // Prot set auras
        SPELL_PAL_T4_PROT_2P = 600410,
        SPELL_PAL_T4_PROT_4P = 600411,
        SPELL_PAL_T5_PROT_2P = 600412,
        SPELL_PAL_T5_PROT_4P = 600413,
        SPELL_PAL_T6_PROT_2P = 600414,
        SPELL_PAL_T6_PROT_4P = 600415,

        // Holy set auras
        SPELL_PAL_T4_HOLY_2P = 600420,
        SPELL_PAL_T4_HOLY_4P = 600421,
        SPELL_PAL_T5_HOLY_2P = 600422,
        SPELL_PAL_T5_HOLY_4P = 600423,
        SPELL_PAL_T6_HOLY_2P = 600424,
        SPELL_PAL_T6_HOLY_4P = 600425,

        // Triggered buffs / effects
        SPELL_PAL_RET_JUDGEMENT_EMPOWER_10 = 600430,
        SPELL_PAL_RET_STRENGTH_PROC = 600431,
        SPELL_PAL_RET_MELEE_EMPOWER_T5 = 600432,
        SPELL_PAL_RET_JUDGEMENT_EMPOWER_12 = 600433,
        SPELL_PAL_RET_MELEE_EMPOWER_T6 = 600434,
        SPELL_PAL_HOLY_COST_REDUCTION = 600435,
        SPELL_PAL_HOLY_HL_CASTTIME_REDUCTION = 600436,
        SPELL_PAL_PROT_HOLY_BURST = 600437,
        SPELL_PAL_PROT_BLOCKVALUE_BUFF = 600438,

        // Stock/custom paladin spells used by conditions
        SPELL_PAL_HOLY_VENGEANCE_R1 = 31803,
        SPELL_PAL_BLOOD_CORRUPTION_R1 = 53742,
        SPELL_PAL_FLASH_OF_LIGHT_HOT = 66922,
        SPELL_PAL_SACRED_SHIELD_R3 = 53601,
        SPELL_PAL_SACRED_SHIELD_ABSORB_R3 = 58597,
        SPELL_PAL_SACRED_SHIELD_R1_CUSTOM = 300366,
        SPELL_PAL_SACRED_SHIELD_R2_CUSTOM = 300367,
        SPELL_PAL_SACRED_SHIELD_ABSORB_R1_CUSTOM = 300368,
        SPELL_PAL_SACRED_SHIELD_ABSORB_R2_CUSTOM = 300369
    };

    inline bool HasAnyAura(Unit* unit, std::initializer_list<uint32> spells)
    {
        if (!unit)
            return false;

        for (uint32 spellId : spells)
            if (unit->HasAura(spellId))
                return true;

        return false;
    }

    inline Aura* GetAuraByCasterFromList(Unit* unit, ObjectGuid casterGuid, std::initializer_list<uint32> spells)
    {
        if (!unit)
            return nullptr;

        for (uint32 spellId : spells)
            if (Aura* aura = unit->GetAura(spellId, casterGuid))
                return aura;

        return nullptr;
    }

    inline bool HasHolyShield(Unit* unit)
    {
        return HasAnyAura(unit, { 20925, 20927, 20928, 27179, 48951, 48952 });
    }

    inline bool HasSacredShieldFromCaster(Unit* unit, ObjectGuid casterGuid)
    {
        return GetAuraByCasterFromList(unit, casterGuid, {
            SPELL_PAL_SACRED_SHIELD_R3,
            SPELL_PAL_SACRED_SHIELD_R1_CUSTOM,
            SPELL_PAL_SACRED_SHIELD_R2_CUSTOM,
            SPELL_PAL_SACRED_SHIELD_ABSORB_R3,
            SPELL_PAL_SACRED_SHIELD_ABSORB_R1_CUSTOM,
            SPELL_PAL_SACRED_SHIELD_ABSORB_R2_CUSTOM
            }) != nullptr;
    }

    inline void RefreshOrApplyWithDuration(Unit* unit, uint32 spellId, int32 durationMs)
    {
        if (!unit)
            return;

        unit->CastSpell(unit, spellId, true);
        if (Aura* aura = unit->GetAura(spellId))
        {
            aura->RefreshDuration();
            aura->SetDuration(durationMs);
        }
    }

}

// Ret T4 2P
class spell_custom_pal_t4_ret_2p : public AuraScript
{
    PrepareAuraScript(spell_custom_pal_t4_ret_2p);

    bool Validate(SpellInfo const*) override
    {
        return ValidateSpellInfo({ SPELL_PAL_RET_JUDGEMENT_EMPOWER_10 });
    }

    void HandleProc(AuraEffect const* aurEff, ProcEventInfo&)
    {
        PreventDefaultAction();
        if (Unit* paladin = GetTarget())
            paladin->CastSpell(paladin, SPELL_PAL_RET_JUDGEMENT_EMPOWER_10, true, nullptr, aurEff);
    }

    void Register() override
    {
        OnEffectProc += AuraEffectProcFn(spell_custom_pal_t4_ret_2p::HandleProc, EFFECT_0, SPELL_AURA_PROC_TRIGGER_SPELL);
    }
};

// Ret T4 4P
class spell_custom_pal_t4_ret_4p : public AuraScript
{
    PrepareAuraScript(spell_custom_pal_t4_ret_4p);

    bool Validate(SpellInfo const*) override
    {
        return ValidateSpellInfo({ SPELL_PAL_RET_STRENGTH_PROC });
    }

    void HandleProc(AuraEffect const* aurEff, ProcEventInfo&)
    {
        PreventDefaultAction();
        if (Unit* paladin = GetTarget())
            paladin->CastSpell(paladin, SPELL_PAL_RET_STRENGTH_PROC, true, nullptr, aurEff);
    }

    void Register() override
    {
        OnEffectProc += AuraEffectProcFn(spell_custom_pal_t4_ret_4p::HandleProc, EFFECT_0, SPELL_AURA_PROC_TRIGGER_SPELL);
    }
};

// Ret T5 4P
class spell_custom_pal_t5_ret_4p : public SpellScript
{
    PrepareSpellScript(spell_custom_pal_t5_ret_4p);

    bool Validate(SpellInfo const*) override
    {
        return ValidateSpellInfo({ SPELL_PAL_T5_RET_4P, SPELL_PAL_RET_MELEE_EMPOWER_T5, SPELL_PAL_HOLY_VENGEANCE_R1, SPELL_PAL_BLOOD_CORRUPTION_R1 });
    }

    void HandleJudgement()
    {
        Unit* paladin = GetCaster();
        Unit* victim = GetHitUnit();
        if (!paladin || !victim || !paladin->HasAura(SPELL_PAL_T5_RET_4P))
            return;

        ObjectGuid paladinGuid = paladin->GetGUID();
        if (Aura* holyVengeance = victim->GetAura(SPELL_PAL_HOLY_VENGEANCE_R1, paladinGuid))
            if (holyVengeance->GetStackAmount() >= 5)
            {
                paladin->CastSpell(paladin, SPELL_PAL_RET_MELEE_EMPOWER_T5, true);
                return;
            }

        if (Aura* bloodCorruption = victim->GetAura(SPELL_PAL_BLOOD_CORRUPTION_R1, paladinGuid))
            if (bloodCorruption->GetStackAmount() >= 5)
                paladin->CastSpell(paladin, SPELL_PAL_RET_MELEE_EMPOWER_T5, true);
    }

    void Register() override
    {
        AfterHit += SpellHitFn(spell_custom_pal_t5_ret_4p::HandleJudgement);
    }
};

// Ret T6 2P
class spell_custom_pal_t6_ret_2p : public AuraScript
{
    PrepareAuraScript(spell_custom_pal_t6_ret_2p);

    bool Validate(SpellInfo const*) override
    {
        return ValidateSpellInfo({ SPELL_PAL_RET_JUDGEMENT_EMPOWER_12 });
    }

    void HandleProc(AuraEffect const* aurEff, ProcEventInfo&)
    {
        PreventDefaultAction();
        if (Unit* paladin = GetTarget())
            paladin->CastSpell(paladin, SPELL_PAL_RET_JUDGEMENT_EMPOWER_12, true, nullptr, aurEff);
    }

    void Register() override
    {
        OnEffectProc += AuraEffectProcFn(spell_custom_pal_t6_ret_2p::HandleProc, EFFECT_0, SPELL_AURA_PROC_TRIGGER_SPELL);
    }
};

// Ret T6 4P
class spell_custom_pal_t6_ret_4p : public AuraScript
{
    PrepareAuraScript(spell_custom_pal_t6_ret_4p);

    bool Validate(SpellInfo const*) override
    {
        return ValidateSpellInfo({ SPELL_PAL_RET_MELEE_EMPOWER_T6 });
    }

    void HandleProc(AuraEffect const* aurEff, ProcEventInfo&)
    {
        PreventDefaultAction();
        if (Unit* paladin = GetTarget())
            paladin->CastSpell(paladin, SPELL_PAL_RET_MELEE_EMPOWER_T6, true, nullptr, aurEff);
    }

    void Register() override
    {
        OnEffectProc += AuraEffectProcFn(spell_custom_pal_t6_ret_4p::HandleProc, EFFECT_0, SPELL_AURA_PROC_TRIGGER_SPELL);
    }
};

// Prot T4 4P: Holy Shield gains 2 charges
class spell_custom_pal_t4_prot_4p_holy_shield : public SpellScript
{
    PrepareSpellScript(spell_custom_pal_t4_prot_4p_holy_shield);

    bool Validate(SpellInfo const*) override
    {
        return ValidateSpellInfo({ SPELL_PAL_T4_PROT_4P });
    }

    void HandleAfterCast()
    {
        Unit* caster = GetCaster();
        if (!caster || !caster->HasAura(SPELL_PAL_T4_PROT_4P))
            return;

        if (Aura* holyShield = caster->GetAura(GetSpellInfo()->Id))
            holyShield->SetCharges(uint8(holyShield->GetCharges() + 2));
    }

    void Register() override
    {
        AfterCast += SpellCastFn(spell_custom_pal_t4_prot_4p_holy_shield::HandleAfterCast);
    }
};

// Prot T5 4P
class spell_custom_pal_t5_prot_4p : public AuraScript
{
    PrepareAuraScript(spell_custom_pal_t5_prot_4p);

    bool Validate(SpellInfo const*) override
    {
        return ValidateSpellInfo({ SPELL_PAL_PROT_HOLY_BURST });
    }

    bool CheckProc(ProcEventInfo& eventInfo)
    {
        return HasHolyShield(GetTarget()) && eventInfo.GetDamageInfo() && eventInfo.GetDamageInfo()->GetBlock();
    }

    void HandleProc(AuraEffect const* aurEff, ProcEventInfo& eventInfo)
    {
        PreventDefaultAction();

        Unit* paladin = GetTarget();
        Unit* attacker = eventInfo.GetActor();
        DamageInfo* dmg = eventInfo.GetDamageInfo();
        if (!paladin || !attacker || !dmg)
            return;

        int32 amount = CalculatePct(int32(dmg->GetBlock()), 10);
        paladin->CastCustomSpell(SPELL_PAL_PROT_HOLY_BURST, SPELLVALUE_BASE_POINT0, amount, attacker, true, nullptr, aurEff);
    }

    void Register() override
    {
        DoCheckProc += AuraCheckProcFn(spell_custom_pal_t5_prot_4p::CheckProc);
        OnEffectProc += AuraEffectProcFn(spell_custom_pal_t5_prot_4p::HandleProc, EFFECT_0, SPELL_AURA_PROC_TRIGGER_SPELL);
    }
};

// Prot T6 4P
class spell_custom_pal_t6_prot_4p : public AuraScript
{
    PrepareAuraScript(spell_custom_pal_t6_prot_4p);

    bool Validate(SpellInfo const*) override
    {
        return ValidateSpellInfo({ SPELL_PAL_PROT_BLOCKVALUE_BUFF });
    }

    void CalculateAbsorb(AuraEffect const*, int32& amount, bool&) { amount = -1; }

    void Absorb(AuraEffect*, DamageInfo& dmgInfo, uint32& absorbAmount)
    {
        Unit* paladin = GetTarget();
        if (!paladin || !HasHolyShield(paladin))
            return;

        if (!(dmgInfo.GetSchoolMask() & SPELL_SCHOOL_MASK_MAGIC))
            return;

        absorbAmount = CalculatePct(dmgInfo.GetDamage(), 3);
    }

    bool CheckProc(ProcEventInfo& eventInfo)
    {
        return HasHolyShield(GetTarget()) && eventInfo.GetDamageInfo() && eventInfo.GetDamageInfo()->GetBlock();
    }

    void HandleProc(AuraEffect const* aurEff, ProcEventInfo& eventInfo)
    {
        PreventDefaultAction();

        Unit* paladin = GetTarget();
        DamageInfo* dmg = eventInfo.GetDamageInfo();
        if (!paladin || !dmg)
            return;

        int32 bonusBlock = CalculatePct(int32(dmg->GetBlock()), 10);
        paladin->CastCustomSpell(SPELL_PAL_PROT_BLOCKVALUE_BUFF, SPELLVALUE_BASE_POINT0, bonusBlock, paladin, true, nullptr, aurEff);
        if (Aura* aura = paladin->GetAura(SPELL_PAL_PROT_BLOCKVALUE_BUFF))
            aura->SetDuration(8000);
    }

    void Register() override
    {
        DoEffectCalcAmount += AuraEffectCalcAmountFn(spell_custom_pal_t6_prot_4p::CalculateAbsorb, EFFECT_0, SPELL_AURA_SCHOOL_ABSORB);
        OnEffectAbsorb += AuraEffectAbsorbFn(spell_custom_pal_t6_prot_4p::Absorb, EFFECT_0);
        DoCheckProc += AuraCheckProcFn(spell_custom_pal_t6_prot_4p::CheckProc);
        OnEffectProc += AuraEffectProcFn(spell_custom_pal_t6_prot_4p::HandleProc, EFFECT_1, SPELL_AURA_PROC_TRIGGER_SPELL);
    }
};

// Holy T4 4P
class spell_custom_pal_t4_holy_4p : public AuraScript
{
    PrepareAuraScript(spell_custom_pal_t4_holy_4p);

    bool Validate(SpellInfo const*) override
    {
        return ValidateSpellInfo({ SPELL_PAL_HOLY_COST_REDUCTION });
    }

    void HandleProc(AuraEffect const* aurEff, ProcEventInfo&)
    {
        PreventDefaultAction();
        if (Unit* paladin = GetTarget())
            paladin->CastSpell(paladin, SPELL_PAL_HOLY_COST_REDUCTION, true, nullptr, aurEff);
    }

    void Register() override
    {
        OnEffectProc += AuraEffectProcFn(spell_custom_pal_t4_holy_4p::HandleProc, EFFECT_0, SPELL_AURA_PROC_TRIGGER_SPELL);
    }
};

// Holy T5 4P: Flash of Light bonus only while target has your Sacred Shield
class spell_custom_pal_t5_holy_4p_flash_of_light : public SpellScript
{
    PrepareSpellScript(spell_custom_pal_t5_holy_4p_flash_of_light);

    bool Validate(SpellInfo const*) override
    {
        return ValidateSpellInfo({ SPELL_PAL_T5_HOLY_4P });
    }

    void HandleHit()
    {
        Unit* caster = GetCaster();
        Unit* target = GetHitUnit();
        if (!caster || !target || !GetHitHeal())
            return;

        if (caster->HasAura(SPELL_PAL_T5_HOLY_4P) && HasSacredShieldFromCaster(target, caster->GetGUID()))
            SetHitHeal(GetHitHeal() + CalculatePct(GetHitHeal(), 8));
    }

    void Register() override
    {
        OnHit += SpellHitFn(spell_custom_pal_t5_holy_4p_flash_of_light::HandleHit);
    }
};

// Holy T6 2P
class spell_custom_pal_t6_holy_2p : public AuraScript
{
    PrepareAuraScript(spell_custom_pal_t6_holy_2p);

    bool Validate(SpellInfo const*) override
    {
        return ValidateSpellInfo({ SPELL_PAL_HOLY_HL_CASTTIME_REDUCTION });
    }

    void HandleProc(AuraEffect const* aurEff, ProcEventInfo&)
    {
        PreventDefaultAction();
        if (Unit* paladin = GetTarget())
            paladin->CastSpell(paladin, SPELL_PAL_HOLY_HL_CASTTIME_REDUCTION, true, nullptr, aurEff);
    }

    void Register() override
    {
        OnEffectProc += AuraEffectProcFn(spell_custom_pal_t6_holy_2p::HandleProc, EFFECT_0, SPELL_AURA_PROC_TRIGGER_SPELL);
    }
};

// Holy T6 4P
class spell_custom_pal_t6_holy_4p : public AuraScript
{
    PrepareAuraScript(spell_custom_pal_t6_holy_4p);

    bool Validate(SpellInfo const*) override
    {
        return ValidateSpellInfo({ SPELL_PAL_FLASH_OF_LIGHT_HOT });
    }

    void HandleProc(AuraEffect const*, ProcEventInfo& eventInfo)
    {
        PreventDefaultAction();

        Unit* paladin = GetTarget();
        Unit* healed = eventInfo.GetActionTarget();
        if (!paladin || !healed)
            return;

        if (!HasSacredShieldFromCaster(healed, paladin->GetGUID()))
            return;

        if (Aura* hot = healed->GetAura(SPELL_PAL_FLASH_OF_LIGHT_HOT, paladin->GetGUID()))
            hot->RefreshDuration();
    }

    void Register() override
    {
        OnEffectProc += AuraEffectProcFn(spell_custom_pal_t6_holy_4p::HandleProc, EFFECT_0, SPELL_AURA_PROC_TRIGGER_SPELL);
    }
};

namespace
{
    constexpr uint32 SPELL_HOLY_ONSLAUGHT_REFRESH = 300316;
}

class spell_custom_holy_onslaught : public AuraScript
{
    PrepareAuraScript(spell_custom_holy_onslaught);

    bool Validate(SpellInfo const* /*spellInfo*/) override
    {
        return ValidateSpellInfo({ SPELL_HOLY_ONSLAUGHT_REFRESH });
    }

    void HandlePeriodic(AuraEffect const* aurEff)
    {
        Unit* target = GetTarget();
        if (!target || !target->IsAlive())
            return;

        // Only refresh while out of combat
        if (target->IsInCombat())
            return;

        target->CastSpell(target, SPELL_HOLY_ONSLAUGHT_REFRESH, true, nullptr, aurEff);
    }

    void Register() override
    {
        OnEffectPeriodic += AuraEffectPeriodicFn(
            spell_custom_holy_onslaught::HandlePeriodic,
            EFFECT_1,
            SPELL_AURA_PERIODIC_DUMMY);
    }
};

void AddSC_custom_holy_onslaught()
{
    RegisterSpellScript(spell_custom_pal_t4_ret_2p);
    RegisterSpellScript(spell_custom_pal_t4_ret_4p);
    RegisterSpellScript(spell_custom_pal_t5_ret_4p);
    RegisterSpellScript(spell_custom_pal_t6_ret_2p);
    RegisterSpellScript(spell_custom_pal_t6_ret_4p);

    RegisterSpellScript(spell_custom_pal_t4_prot_4p_holy_shield);
    RegisterSpellScript(spell_custom_pal_t5_prot_4p);
    RegisterSpellScript(spell_custom_pal_t6_prot_4p);

    RegisterSpellScript(spell_custom_pal_t4_holy_4p);
    RegisterSpellScript(spell_custom_pal_t5_holy_4p_flash_of_light);
    RegisterSpellScript(spell_custom_pal_t6_holy_2p);
    RegisterSpellScript(spell_custom_pal_t6_holy_4p);

    RegisterSpellScript(spell_custom_holy_onslaught);
}
