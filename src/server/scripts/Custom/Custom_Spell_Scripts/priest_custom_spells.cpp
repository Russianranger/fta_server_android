#include "ScriptMgr.h"
#include "SpellScript.h"
#include "SpellAuraEffects.h"
#include "Unit.h"
#include "Common.h"

// Custom - Devouring Plague Scaling Leech
// Devouring Plague's periodic leech increases based on the target's missing health.
// Bonus scales from 0% at 100% target health to 25% at 0% target health.
class spell_pri_devouring_plague_scaling_leech : public AuraScript
{
    PrepareAuraScript(spell_pri_devouring_plague_scaling_leech);

    static constexpr float DEVOURING_PLAGUE_MAX_BONUS_DAMAGE_PCT = 25.0f;

    int32 _baseTickAmount = 0;

    void StoreBaseAmount(AuraEffect const* aurEff, AuraEffectHandleModes /*mode*/)
    {
        if (!aurEff)
            return;

        _baseTickAmount = aurEff->GetAmount();
    }

    void UpdatePeriodicAmount(AuraEffect* aurEff)
    {
        if (!aurEff)
            return;

        // In OnEffectUpdatePeriodic, use GetUnitOwner() rather than GetTarget().
        Unit* target = GetUnitOwner();
        if (!target || !target->IsAlive())
            return;

        if (_baseTickAmount <= 0)
            _baseTickAmount = aurEff->GetAmount();

        if (_baseTickAmount <= 0)
            return;

        float targetHealthPct = target->GetHealthPct();

        if (targetHealthPct < 0.0f)
            targetHealthPct = 0.0f;
        else if (targetHealthPct > 100.0f)
            targetHealthPct = 100.0f;

        float missingHealthPct = 100.0f - targetHealthPct;

        float bonusDamagePct = DEVOURING_PLAGUE_MAX_BONUS_DAMAGE_PCT * (missingHealthPct / 100.0f);

        int32 bonusAmount = int32(float(_baseTickAmount) * bonusDamagePct / 100.0f);
        int32 scaledAmount = _baseTickAmount + bonusAmount;

        if (scaledAmount <= 0)
            scaledAmount = _baseTickAmount;

        aurEff->SetAmount(scaledAmount);
    }

    void Register() override
    {
        AfterEffectApply += AuraEffectApplyFn(
            spell_pri_devouring_plague_scaling_leech::StoreBaseAmount,
            EFFECT_0,
            SPELL_AURA_PERIODIC_LEECH,
            AURA_EFFECT_HANDLE_REAL
        );

        OnEffectUpdatePeriodic += AuraEffectUpdatePeriodicFn(
            spell_pri_devouring_plague_scaling_leech::UpdatePeriodicAmount,
            EFFECT_0,
            SPELL_AURA_PERIODIC_LEECH
        );
    }
};

void AddSC_priest_custom_spell_scripts()
{
    RegisterSpellScript(spell_pri_devouring_plague_scaling_leech);
}
