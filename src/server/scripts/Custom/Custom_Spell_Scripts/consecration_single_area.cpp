#include "SpellInfo.h"
#include "SpellScript.h"
#include "SpellScriptLoader.h"
#include "Unit.h"

namespace
{
enum ConsecrationSpells : uint32
{
    SPELL_CONSECRATION_RANK_1 = 26573
};
}

// One active Consecration per caster, shared across every rank in its spell chain.
class spell_custom_consecration_single_area : public SpellScript
{
    PrepareSpellScript(spell_custom_consecration_single_area);

    bool Validate(SpellInfo const* spellInfo) override
    {
        return spellInfo->GetFirstRankSpell()->Id == SPELL_CONSECRATION_RANK_1 &&
            spellInfo->HasEffect(SPELL_EFFECT_PERSISTENT_AREA_AURA);
    }

    void HandleCast()
    {
        // OnCast runs after cast validation and before the new ground effect is created.
        // RemoveDynObject only visits this caster's objects, leaving other casters alone.
        for (SpellInfo const* rank = GetSpellInfo()->GetFirstRankSpell(); rank; rank = rank->GetNextRankSpell())
            GetCaster()->RemoveDynObject(rank->Id);
    }

    void Register() override
    {
        OnCast += SpellCastFn(spell_custom_consecration_single_area::HandleCast);
    }
};

void AddSC_consecration_single_area()
{
    RegisterSpellScript(spell_custom_consecration_single_area);
}
