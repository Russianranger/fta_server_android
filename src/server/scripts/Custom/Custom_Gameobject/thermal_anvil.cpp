#include "Player.h"
#include "ScriptMgr.h"
#include "SpellScript.h"
#include "WorldSession.h"

namespace
{
    constexpr uint16 THERMAL_ANVIL_LOOT_SKILL = 275;
    constexpr uint32 THERMAL_ANVIL_SPELL = 978100;
}

class go_thermal_anvil_schematic : public GameObjectScript
{
public:
    go_thermal_anvil_schematic() : GameObjectScript("go_thermal_anvil_schematic") { }

    bool OnGossipHello(Player* player, GameObject* /*go*/) override
    {
        if (player->GetBaseSkillValue(SKILL_ENGINEERING) >= THERMAL_ANVIL_LOOT_SKILL)
            return false;

        player->GetSession()->SendAreaTriggerMessage("Requires Engineering (275).");
        return true;
    }
};

class spell_thermal_anvil_single_active : public SpellScript
{
    PrepareSpellScript(spell_thermal_anvil_single_active);

    SpellCastResult CheckCast()
    {
        Player* player = GetCaster()->ToPlayer();
        if (player && player->GetGameObject(THERMAL_ANVIL_SPELL))
            return SPELL_FAILED_ALREADY_HAVE_SUMMON;

        return SPELL_CAST_OK;
    }

    void Register() override
    {
        OnCheckCast += SpellCheckCastFn(spell_thermal_anvil_single_active::CheckCast);
    }
};

void AddSC_thermal_anvil()
{
    new go_thermal_anvil_schematic();
    RegisterSpellScript(spell_thermal_anvil_single_active);
}
