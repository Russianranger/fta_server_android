#include "ScriptMgr.h"
#include "SpellScript.h"
#include "Unit.h"
#include "Common.h"

enum ShamanCustomSpells : uint32
{
    SPELL_SHAMAN_CHAIN_LIGHTNING_DAMAGE = 502651
};

// Custom - Lava Burst Execute Bonus
// Lava Burst deals 20% increased damage to targets below 35% health.
class spell_sha_lava_burst_execute_bonus : public SpellScript
{
    PrepareSpellScript(spell_sha_lava_burst_execute_bonus);

    static constexpr float LAVA_BURST_EXECUTE_HEALTH_PCT = 35.0f;
    static constexpr int32 LAVA_BURST_EXECUTE_DAMAGE_BONUS_PCT = 20;

    void HandleHit()
    {
        Unit* target = GetHitUnit();
        if (!target)
            return;

        if (!target->IsAlive())
            return;

        if (target->GetHealthPct() >= LAVA_BURST_EXECUTE_HEALTH_PCT)
            return;

        int32 damage = GetHitDamage();
        if (damage <= 0)
            return;

        SetHitDamage(damage + CalculatePct(damage, LAVA_BURST_EXECUTE_DAMAGE_BONUS_PCT));
    }

    void Register() override
    {
        OnHit += SpellHitFn(spell_sha_lava_burst_execute_bonus::HandleHit);
    }
};

// Custom - Chain Lightning Bonus Damage
// Chain Lightning deals an additional 20% of its direct damage over 4 seconds.
class spell_sha_chain_lightning_bonus_damage : public SpellScript
{
    PrepareSpellScript(spell_sha_chain_lightning_bonus_damage);

    static constexpr int32 CHAIN_LIGHTNING_BONUS_DAMAGE_PCT = 20;

    bool Validate(SpellInfo const* /*spellInfo*/) override
    {
        return ValidateSpellInfo({ SPELL_SHAMAN_CHAIN_LIGHTNING_DAMAGE });
    }

    void HandleHit()
    {
        Unit* caster = GetCaster();
        Unit* target = GetHitUnit();

        if (!caster || !target)
            return;

        if (!target->IsAlive())
            return;

        int32 damage = GetHitDamage();
        if (damage <= 0)
            return;

        SpellInfo const* spellInfo = sSpellMgr->GetSpellInfo(SPELL_SHAMAN_CHAIN_LIGHTNING_DAMAGE);
        if (!spellInfo)
            return;

        uint32 ticks = spellInfo->GetMaxTicks();
        if (!ticks)
            return;

        int32 amount = CalculatePct(damage, CHAIN_LIGHTNING_BONUS_DAMAGE_PCT);
        amount /= ticks;

        if (amount <= 0)
            return;

        target->CastDelayedSpellWithPeriodicAmount(caster, SPELL_SHAMAN_CHAIN_LIGHTNING_DAMAGE, SPELL_AURA_PERIODIC_DAMAGE, amount);
    }

    void Register() override
    {
        OnHit += SpellHitFn(spell_sha_chain_lightning_bonus_damage::HandleHit);
    }
};

void AddSC_shaman_custom_spell_scripts()
{
    RegisterSpellScript(spell_sha_lava_burst_execute_bonus);
    RegisterSpellScript(spell_sha_chain_lightning_bonus_damage);
}
