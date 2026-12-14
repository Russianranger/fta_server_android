#include "Player.h"
#include "ScriptMgr.h"
#include "SharedDefines.h"

namespace
{
    constexpr uint8 REQUIRED_LEVEL = 64;
    constexpr uint32 SPELL_HORDE_PALADIN = 53736;
    constexpr uint32 SPELL_ALLIANCE_PALADIN = 31801;

    uint32 GetFactionSpell(Player const* player)
    {
        if (!player)
            return 0;

        switch (player->GetTeamId())
        {
        case TEAM_HORDE:
            return SPELL_HORDE_PALADIN;
        case TEAM_ALLIANCE:
            return SPELL_ALLIANCE_PALADIN;
        default:
            return 0;
        }
    }
}

class paladin_faction_spell_on_level final : public PlayerScript
{
public:
    paladin_faction_spell_on_level()
        : PlayerScript("paladin_faction_spell_on_level", { PLAYERHOOK_ON_LEVEL_CHANGED })
    {
    }

    void OnPlayerLevelChanged(Player* player, uint8 oldLevel) override
    {
        if (!player)
            return;

        // Ignore non-level-up cases.
        if (oldLevel >= player->GetLevel())
            return;

        if (player->GetClass() != CLASS_PALADIN)
            return;

        if (player->GetLevel() < REQUIRED_LEVEL)
            return;

        uint32 spellId = GetFactionSpell(player);
        if (!spellId)
            return;

        if (player->HasSpell(spellId))
            return;

        player->learnSpell(spellId, false);
    }
};

class spell_custom_human_illusion : public AuraScript
{
    PrepareAuraScript(spell_custom_human_illusion);

    void HandleApply(AuraEffect const* /*aurEff*/, AuraEffectHandleModes /*mode*/)
    {
        Unit* target = GetTarget();
        if (!target)
            return;

        if (target->IsNPCBot())
            PreventDefaultAction();
    }

    void Register() override
    {
        OnEffectApply += AuraEffectApplyFn(
            spell_custom_human_illusion::HandleApply,
            EFFECT_0,
            SPELL_AURA_TRANSFORM,
            AURA_EFFECT_HANDLE_REAL);
    }
};

void AddSC_hackfixes()
{
    new paladin_faction_spell_on_level();
    RegisterSpellScript(spell_custom_human_illusion);
}
