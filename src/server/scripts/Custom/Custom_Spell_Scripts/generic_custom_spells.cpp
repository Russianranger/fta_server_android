#include "Config.h"
#include "Player.h"
#include "ScriptMgr.h"
#include "SpellAuraEffects.h"
#include "SpellMgr.h"
#include "Unit.h"

// 25046, 28730, 50613 - Arcane Torrent
class spell_gen_arcane_torrent : public SpellScript
{
    PrepareSpellScript(spell_gen_arcane_torrent);

    static constexpr int32 ARCANE_TORRENT_RESTORE_PCT = 12;

    bool Validate(SpellInfo const* spellInfo) override
    {
        if (spellInfo->Effects[EFFECT_1].Effect != SPELL_EFFECT_ENERGIZE)
        {
            LOG_ERROR("spells", "spell_gen_arcane_torrent: Spell {} effect 1 is not SPELL_EFFECT_ENERGIZE.", spellInfo->Id);
            return false;
        }

        switch (spellInfo->Effects[EFFECT_1].MiscValue)
        {
        case POWER_MANA:
        case POWER_RAGE:
        case POWER_ENERGY:
        case POWER_RUNIC_POWER:
            return true;
        default:
            LOG_ERROR("spells", "spell_gen_arcane_torrent: Spell {} effect 1 has unsupported power type {}.",
                spellInfo->Id, spellInfo->Effects[EFFECT_1].MiscValue);
            return false;
        }
    }

    void HandleEnergize(SpellEffIndex effIndex)
    {
        PreventHitDefaultEffect(effIndex);

        Unit* target = GetHitUnit();
        if (!target)
            target = GetCaster();

        if (!target)
            return;

        Powers const powerType = Powers(GetSpellInfo()->Effects[EFFECT_1].MiscValue);
        int32 const maxPower = target->GetMaxPower(powerType);
        if (maxPower <= 0)
            return;

        int32 const missingPower = maxPower - target->GetPower(powerType);
        if (missingPower <= 0)
            return;

        int32 const restoreAmount = std::min<int32>(CalculatePct(maxPower, ARCANE_TORRENT_RESTORE_PCT), missingPower);
        if (restoreAmount > 0)
            target->ModifyPower(powerType, restoreAmount);
    }

    void Register() override
    {
        OnEffectHitTarget += SpellEffectFn(spell_gen_arcane_torrent::HandleEnergize, EFFECT_1, SPELL_EFFECT_ENERGIZE);
    }
};

// Generic opt-in level gate for TBC leatherworking drums or any spell it is attached to.
class spell_custom_disable_above_level_70 : public SpellScript
{
    PrepareSpellScript(spell_custom_disable_above_level_70);

    SpellCastResult CheckCast()
    {
        if (!sConfigMgr->GetOption<bool>("LeatherworkingDrums.DisableAboveLevel70", false))
            return SPELL_CAST_OK;

        Player* player = GetCaster() ? GetCaster()->ToPlayer() : nullptr;
        if (!player || player->GetLevel() <= 70)
            return SPELL_CAST_OK;

        SetCustomCastResultMessage(SPELL_CUSTOM_ERROR_MISSING_ITEM_REQUIREMENS);
        return SPELL_FAILED_CUSTOM_ERROR;
    }

    void Register() override
    {
        OnCheckCast += SpellCheckCastFn(spell_custom_disable_above_level_70::CheckCast);
    }
};

// Optional gate for custom DBs that mark Disenchant castable while moving.
class spell_custom_disenchant_disable_moving : public SpellScript
{
    PrepareSpellScript(spell_custom_disenchant_disable_moving);

    SpellCastResult CheckCast()
    {
        if (!sConfigMgr->GetOption<bool>("Disenchant.DisableWhileMoving", false))
            return SPELL_CAST_OK;

        Player* player = GetCaster() ? GetCaster()->ToPlayer() : nullptr;
        if (!player || !player->isMoving())
            return SPELL_CAST_OK;

        return SPELL_FAILED_MOVING;
    }

    void Register() override
    {
        OnCheckCast += SpellCheckCastFn(spell_custom_disenchant_disable_moving::CheckCast);
    }
};

void AddSC_generic_custom_spells()
{
    RegisterSpellScript(spell_gen_arcane_torrent);
    RegisterSpellScript(spell_custom_disable_above_level_70);
    RegisterSpellScript(spell_custom_disenchant_disable_moving);
}
