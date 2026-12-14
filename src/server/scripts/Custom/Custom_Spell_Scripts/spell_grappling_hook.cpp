#include "Map.h"
#include "SpellScript.h"
#include "SpellScriptLoader.h"
#include "Unit.h"

// 100192, 301668 - Grappling Hook
class spell_custom_grappling_hook : public SpellScript
{
    PrepareSpellScript(spell_custom_grappling_hook);

    SpellCastResult CheckCast()
    {
        if (GetCaster()->GetMap()->IsBattleground())
            return SPELL_FAILED_NOT_IN_BATTLEGROUND;

        return SPELL_CAST_OK;
    }

    void Register() override
    {
        OnCheckCast += SpellCheckCastFn(spell_custom_grappling_hook::CheckCast);
    }
};

void AddSC_spell_grappling_hook()
{
    RegisterSpellScript(spell_custom_grappling_hook);
}
