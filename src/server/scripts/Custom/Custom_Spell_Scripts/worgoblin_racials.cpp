#include "Player.h"
#include "ScriptMgr.h"
#include "Spell.h"
#include "SpellMgr.h"
#include "SpellScript.h"

#include <algorithm>
#include <cmath>
#include <limits>

namespace
{
enum WorgoblinSpells : uint32
{
    SPELL_BEST_DEALS_ANYWHERE = 69044,
    SPELL_TWO_FORMS_HUMAN_FORM = 68995,
    SPELL_APPRENTICE_RIDING = 33388,
    SPELL_JOURNEYMAN_RIDING = 33391,
    SPELL_RUNNING_WILD_MALE_60 = 87840,
    SPELL_RUNNING_WILD_FEMALE_60 = 87841,
    SPELL_RUNNING_WILD_MALE_100 = 110010,
    SPELL_RUNNING_WILD_FEMALE_100 = 110011
};

uint32 GetRunningWildSpell(Player const* player, bool fast)
{
    bool const male = player->getGender() == GENDER_MALE;
    if (fast)
        return male ? SPELL_RUNNING_WILD_MALE_100 : SPELL_RUNNING_WILD_FEMALE_100;

    return male ? SPELL_RUNNING_WILD_MALE_60 : SPELL_RUNNING_WILD_FEMALE_60;
}

bool IsRunningWildSpell(uint32 spellId)
{
    return spellId == SPELL_RUNNING_WILD_MALE_60 || spellId == SPELL_RUNNING_WILD_FEMALE_60 ||
        spellId == SPELL_RUNNING_WILD_MALE_100 || spellId == SPELL_RUNNING_WILD_FEMALE_100;
}

void RemoveRunningWildChain(Player* player, bool male)
{
    uint32 const fastSpell = male ? SPELL_RUNNING_WILD_MALE_100 : SPELL_RUNNING_WILD_FEMALE_100;
    uint32 const slowSpell = male ? SPELL_RUNNING_WILD_MALE_60 : SPELL_RUNNING_WILD_FEMALE_60;

    // Remove the higher rank first: removing a first-rank spell recursively removes its higher ranks.
    if (player->HasSpell(fastSpell))
        player->removeSpell(fastSpell, SPEC_MASK_ALL, false);
    if (player->HasSpell(slowSpell))
        player->removeSpell(slowSpell, SPEC_MASK_ALL, false);
}

void SyncRunningWild(Player* player)
{
    if (!player)
        return;

    if (player->getRace(true) != RACE_WORGEN)
    {
        RemoveRunningWildChain(player, true);
        RemoveRunningWildChain(player, false);
        player->RemoveAurasDueToSpell(SPELL_TWO_FORMS_HUMAN_FORM);
        return;
    }

    uint16 const ridingSkill = player->GetSkillValue(SKILL_RIDING);
    bool const hasJourneyman = player->getClass() == CLASS_DEATH_KNIGHT ||
        player->HasSpell(SPELL_JOURNEYMAN_RIDING) || ridingSkill >= 150;
    bool const hasApprentice = hasJourneyman || player->HasSpell(SPELL_APPRENTICE_RIDING) || ridingSkill >= 75;
    if (!hasApprentice)
    {
        RemoveRunningWildChain(player, true);
        RemoveRunningWildChain(player, false);
        return;
    }

    bool const male = player->getGender() == GENDER_MALE;
    RemoveRunningWildChain(player, !male);

    uint32 const slowSpell = GetRunningWildSpell(player, false);
    uint32 const fastSpell = GetRunningWildSpell(player, true);
    if (!sSpellMgr->GetSpellInfo(slowSpell))
        return;

    if (hasJourneyman && sSpellMgr->GetSpellInfo(fastSpell))
    {
        if (!player->HasSpell(slowSpell))
            player->learnSpell(slowSpell, false);
        if (!player->HasActiveSpell(fastSpell))
        {
            if (player->HasSpell(fastSpell))
                player->removeSpell(fastSpell, SPEC_MASK_ALL, false);
            player->learnSpell(fastSpell, false);
        }
    }
    else
    {
        if (player->HasSpell(fastSpell))
            player->removeSpell(fastSpell, SPEC_MASK_ALL, false);
        if (!player->HasActiveSpell(slowSpell))
        {
            if (player->HasSpell(slowSpell))
                player->removeSpell(slowSpell, SPEC_MASK_ALL, false);
            player->learnSpell(slowSpell, false);
        }
    }
}
}

// Bound to the final direct-damage spell (1011111), which is triggered by racial spell 69041.
class spell_worgoblin_rocket_barrage : public SpellScript
{
    PrepareSpellScript(spell_worgoblin_rocket_barrage);

    void HandleDamage(SpellEffIndex /*effIndex*/)
    {
        Unit* caster = GetCaster();
        if (!caster)
            return;

        double damage = double(caster->GetLevel()) * 2.0;
        damage += double(caster->SpellBaseDamageBonusDone(GetSpellInfo()->GetSchoolMask())) * 0.429;
        WeaponAttackType const attackType = caster->getClass() == CLASS_HUNTER ? RANGED_ATTACK : BASE_ATTACK;
        damage += double(caster->GetTotalAttackPowerValue(attackType)) * 0.25;

        int32 effectValue = 0;
        if (std::isfinite(damage))
        {
            double const maxDamage = double(std::numeric_limits<int32>::max());
            effectValue = int32(std::clamp(damage, 0.0, maxDamage));
        }
        else if (damage > 0.0)
            effectValue = std::numeric_limits<int32>::max();

        SetEffectValue(effectValue);
    }

    void Register() override
    {
        OnEffectLaunchTarget += SpellEffectFn(
            spell_worgoblin_rocket_barrage::HandleDamage, EFFECT_0, SPELL_EFFECT_SCHOOL_DAMAGE);
    }
};

// 68996 is the player-facing dummy selector; 68995 is the active human-form transform aura.
class spell_worgoblin_two_forms : public SpellScript
{
    PrepareSpellScript(spell_worgoblin_two_forms);

    bool Validate(SpellInfo const* /*spellInfo*/) override
    {
        return ValidateSpellInfo({ SPELL_TWO_FORMS_HUMAN_FORM });
    }

    SpellCastResult CheckCast()
    {
        Player* player = GetCaster()->ToPlayer();
        if (!player || player->getRace(true) != RACE_WORGEN)
            return SPELL_FAILED_BAD_TARGETS;

        if (player->IsInCombat())
            return SPELL_FAILED_AFFECTING_COMBAT;

        return SPELL_CAST_OK;
    }

    void HandleDummy(SpellEffIndex effIndex)
    {
        PreventHitDefaultEffect(effIndex);

        Player* player = GetCaster()->ToPlayer();
        if (!player)
            return;

        if (player->HasAura(SPELL_TWO_FORMS_HUMAN_FORM))
            player->RemoveAurasDueToSpell(SPELL_TWO_FORMS_HUMAN_FORM);
        else
            player->CastSpell(player, SPELL_TWO_FORMS_HUMAN_FORM, true);
    }

    void Register() override
    {
        OnCheckCast += SpellCheckCastFn(spell_worgoblin_two_forms::CheckCast);
        OnEffectHitTarget += SpellEffectFn(spell_worgoblin_two_forms::HandleDummy, EFFECT_0, SPELL_EFFECT_DUMMY);
    }
};

class worgoblin_player_script final : public PlayerScript
{
public:
    worgoblin_player_script()
        : PlayerScript("worgoblin_player_script", {
            PLAYERHOOK_ON_LEVEL_CHANGED,
            PLAYERHOOK_ON_LEARN_SPELL,
            PLAYERHOOK_ON_LOGIN,
            PLAYERHOOK_ON_PLAYER_ENTER_COMBAT,
            PLAYERHOOK_ON_SPELL_CAST,
            PLAYERHOOK_ON_SET_SKILL,
            PLAYERHOOK_ON_GET_REPUTATION_PRICE_DISCOUNT
        })
    {
    }

    void OnPlayerLogin(Player* player) override
    {
        SyncRunningWild(player);
    }

    void OnPlayerLevelChanged(Player* player, uint8 /*oldLevel*/) override
    {
        SyncRunningWild(player);
    }

    void OnPlayerLearnSpell(Player* player, uint32 spellId) override
    {
        if (spellId == SPELL_APPRENTICE_RIDING || spellId == SPELL_JOURNEYMAN_RIDING)
            SyncRunningWild(player);
    }

    void OnPlayerSetSkill(Player* player, uint32 skillId, uint32 /*value*/, uint32 /*max*/, uint32 /*step*/,
        uint32 /*newValue*/) override
    {
        if (skillId == SKILL_RIDING)
            SyncRunningWild(player);
    }

    void OnPlayerEnterCombat(Player* player, Unit* /*enemy*/) override
    {
        if (player && player->getRace(true) == RACE_WORGEN)
            player->RemoveAurasDueToSpell(SPELL_TWO_FORMS_HUMAN_FORM);
    }

    void OnPlayerSpellCast(Player* player, Spell* spell, bool /*skipCheck*/) override
    {
        if (player && spell && player->getRace(true) == RACE_WORGEN &&
            IsRunningWildSpell(spell->GetSpellInfo()->Id))
            player->RemoveAurasDueToSpell(SPELL_TWO_FORMS_HUMAN_FORM);
    }

    void OnPlayerGetReputationPriceDiscount(Player const* player, FactionTemplateEntry const* /*factionTemplate*/,
        float& discount) override
    {
        if (player && player->getRace(true) == RACE_GOBLIN && player->HasSpell(SPELL_BEST_DEALS_ANYWHERE))
            discount = std::min(discount, 0.8f);
    }
};

void AddSC_worgoblin_racials()
{
    RegisterSpellScript(spell_worgoblin_rocket_barrage);
    RegisterSpellScript(spell_worgoblin_two_forms);
    new worgoblin_player_script();
}
