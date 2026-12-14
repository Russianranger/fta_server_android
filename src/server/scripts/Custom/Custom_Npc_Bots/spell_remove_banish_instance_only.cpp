#include "ScriptMgr.h"
#include "SpellScript.h"
#include "Unit.h"
#include "Map.h"

class spell_remove_banish_instance_only : public SpellScript
{
    PrepareSpellScript(spell_remove_banish_instance_only);

    void HandleOnHit()
    {
        Unit* caster = GetCaster();
        Unit* target = GetHitUnit();
        if (!caster || !target)
            return;

        Map* map = caster->GetMap();
        if (!map || !(map->IsDungeon() || map->IsRaid()))
            return;

        target->RemoveAurasDueToSpell(710);      // Banish Rank 1
        target->RemoveAurasDueToSpell(18647);    // Banish Rank 2
    }

    void Register() override
    {
        OnHit += SpellHitFn(spell_remove_banish_instance_only::HandleOnHit);
    }
};

void AddSC_spell_remove_banish_instance_only()
{
    RegisterSpellScript(spell_remove_banish_instance_only);
}
