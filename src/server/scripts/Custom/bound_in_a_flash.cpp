#include "BoundInAFlash.h"
#include "MiscScript.h"

class bound_in_a_flash_loot : public MiscScript
{
public:
    bound_in_a_flash_loot() : MiscScript("bound_in_a_flash_loot", { MISCHOOK_ON_AFTER_LOOT_TEMPLATE_PROCESS }) { }

    void OnAfterLootTemplateProcess(Loot* loot, LootTemplate const* /*tab*/, LootStore const& store,
        Player* owner, bool personal, bool /*noEmptyError*/, uint16 /*lootMode*/) override
    {
        if (personal || &store != &LootTemplates_Creature || owner->GetMapId() != BoundInAFlash::MapId)
            return;

        Creature* boss = owner->GetMap()->GetCreature(loot->sourceWorldObjectGUID);
        if (!boss || loot != &boss->loot ||
            (boss->GetEntry() != BoundInAFlash::GarrEntry && boss->GetEntry() != BoundInAFlash::GeddonEntry))
            return;

        if (InstanceScript* instance = boss->GetInstanceScript())
            instance->SetData(BoundInAFlash::LootData, boss->GetEntry());
    }
};

void AddSC_bound_in_a_flash()
{
    new bound_in_a_flash_loot();
}
