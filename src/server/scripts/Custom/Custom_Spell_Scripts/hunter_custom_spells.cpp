#include <algorithm>

#include "Chat.h"
#include "Creature.h"
#include "Pet.h"
#include "Player.h"
#include "PlayerScript.h"
#include "ScriptMgr.h"
#include "Spell.h"
#include "SpellAuraEffects.h"
#include "SpellScript.h"
#include "UnitScript.h"

namespace
{
enum HunterCustomSpells : uint32
{
    SPELL_HUNTER_COBRA_SHOT              = 601650,
    SPELL_HUNTER_CHIMERA_SHOT            = 53209,
    SPELL_HUNTER_LONE_WOLF               = 601666,
    SPELL_HUNTER_LONE_WOLF_PET_ENFORCER  = 601667
};

constexpr int32 COBRA_SHOT_RANGED_ATTACK_POWER_PCT = 15;
constexpr int32 COBRA_SHOT_SERPENT_STING_BONUS_PCT = 20;
constexpr int32 COBRA_SHOT_MANA_RESTORE_PCT = 2;
constexpr int32 COBRA_SHOT_PET_FOCUS_RESTORE = 10;
constexpr int32 LONE_WOLF_RANGED_DAMAGE_PCT = 15;
constexpr uint32 LONE_WOLF_SHOT_MASK_0 = 0x00077A01;
constexpr uint32 LONE_WOLF_SHOT_MASK_1 = 0x88800001;
constexpr uint32 LONE_WOLF_SHOT_MASK_2 = 0x00200001;

bool HasLoneWolf(Player const* player)
{
    return player && player->IsClass(CLASS_HUNTER) && player->HasAura(SPELL_HUNTER_LONE_WOLF);
}

void EnforceLoneWolf(Player* player)
{
    if (HasLoneWolf(player))
    {
        if (Pet* pet = player->GetPet())
        {
            if (pet->getPetType() != HUNTER_PET || pet->isBeingLoaded())
                return;
        }

        player->RemovePet(nullptr, PET_SAVE_NOT_IN_SLOT, true);
        player->SetTemporaryUnsummonedPetNumber(0);
    }
}

bool IsLoneWolfShot(SpellInfo const* spellInfo)
{
    return spellInfo && spellInfo->SpellFamilyName == SPELLFAMILY_HUNTER &&
        ((spellInfo->SpellFamilyFlags[0] & LONE_WOLF_SHOT_MASK_0) ||
            (spellInfo->SpellFamilyFlags[1] & LONE_WOLF_SHOT_MASK_1) ||
            (spellInfo->SpellFamilyFlags[2] & LONE_WOLF_SHOT_MASK_2));
}

AuraEffect* GetOwnedSerpentSting(Unit* target, Unit const* caster)
{
    if (!target || !caster)
        return nullptr;

    return target->GetAuraEffect(
        SPELL_AURA_MOD_DAMAGE_FROM_CASTER, SPELLFAMILY_HUNTER, 0x4000, 0x0, 0x0, caster->GetGUID());
}

Unit* GetActiveHunterPet(Unit* caster)
{
    if (!caster)
        return nullptr;

    if (Player* player = caster->ToPlayer())
        return player->GetPet();

    if (caster->IsNPCBot())
        return caster->ToCreature()->GetBotsPet();

    return caster->GetGuardianPet();
}

void RestorePower(Unit* source, Unit* target, Powers powerType, uint32 amount,
    uint32 spellId = SPELL_HUNTER_COBRA_SHOT)
{
    if (!source || !target || !target->IsAlive() || target->GetPowerType() != powerType || !amount)
        return;

    uint32 currentPower = target->GetPower(powerType);
    uint32 maximumPower = target->GetMaxPower(powerType);
    if (currentPower >= maximumPower)
        return;

    source->EnergizeBySpell(target, spellId, std::min(amount, maximumPower - currentPower), powerType);
}

bool UsesChimeraShot(Player const* player)
{
    return player->HasActiveSpell(SPELL_HUNTER_CHIMERA_SHOT);
}

void SynchronizeHunterShots(Player* player, bool sendState = false)
{
    if (!player->IsClass(CLASS_HUNTER))
        return;

    // Keep ownership of this baseline spell across both specs. Active is deliberately transient;
    // removing ownership would discard saved Cobra buttons before a dual-spec action-bar load.
    if (!player->HasSpell(SPELL_HUNTER_COBRA_SHOT))
        player->learnSpell(SPELL_HUNTER_COBRA_SHOT, false);

    auto const& spells = player->GetSpellMap();
    auto const cobra = spells.find(SPELL_HUNTER_COBRA_SHOT);
    if (cobra == spells.end() || cobra->second->State == PLAYERSPELL_REMOVED)
        return;

    bool useChimera = UsesChimeraShot(player);
    bool stateChanged = cobra->second->Active == useChimera;
    cobra->second->Active = !useChimera;

    uint32 oldSpell = useChimera ? SPELL_HUNTER_COBRA_SHOT : SPELL_HUNTER_CHIMERA_SHOT;
    uint32 newSpell = useChimera ? SPELL_HUNTER_CHIMERA_SHOT : SPELL_HUNTER_COBRA_SHOT;
    bool buttonsChanged = false;
    for (uint8 button = 0; button < MAX_ACTION_BUTTONS; ++button)
        if (ActionButton const* action = player->GetActionButton(button))
            if (action->GetType() == ACTION_BUTTON_SPELL && action->GetAction() == oldSpell)
                if (player->addActionButton(button, newSpell, ACTION_BUTTON_SPELL))
                    buttonsChanged = true;

    if (!player->IsInWorld() || (!stateChanged && !buttonsChanged && !sendState))
        return;

    // The core sends Chimera's own learn/remove notification. Only update Cobra's visibility here;
    // sending another learnt packet or treating unrelated spells as ranks creates duplicate book entries.
    // Login sends the initial spell list before this hook, so remove Cobra again for a talented hunter.
    if (stateChanged || (sendState && useChimera))
        player->SendLearnPacket(SPELL_HUNTER_COBRA_SHOT, !useChimera);
    if (buttonsChanged)
        player->SendActionButtons(1);
}
}

// Cobra Shot - injects 15% ranged attack power as the flat part of the core's weapon-damage calculation, gains
// 20% total damage against the caster's own Serpent Sting, refreshes that sting, and restores resources on damage.
class spell_hun_cobra_shot : public SpellScript
{
    PrepareSpellScript(spell_hun_cobra_shot);

    bool _eligibleForAuxiliaryEffects = false;

    bool Validate(SpellInfo const* spellInfo) override
    {
        if (spellInfo->Effects[EFFECT_0].Effect != SPELL_EFFECT_WEAPON_PERCENT_DAMAGE ||
            spellInfo->Effects[EFFECT_1].Effect != SPELL_EFFECT_WEAPON_DAMAGE)
        {
            LOG_ERROR("spells", "spell_hun_cobra_shot: Spell {} does not have the required weapon-percent and "
                "weapon-damage effects.", spellInfo->Id);
            return false;
        }

        if (!(spellInfo->GetSchoolMask() & SPELL_SCHOOL_MASK_NATURE) ||
            spellInfo->DmgClass != SPELL_DAMAGE_CLASS_RANGED || spellInfo->SpellFamilyName != SPELLFAMILY_HUNTER)
        {
            LOG_ERROR("spells", "spell_hun_cobra_shot: Spell {} is not a ranged Hunter Nature spell.", spellInfo->Id);
            return false;
        }

        return true;
    }

    void HandleRangedAttackPower(SpellEffIndex /*effIndex*/)
    {
        Unit* caster = GetCaster();
        Unit* target = GetHitUnit();
        if (!caster || !target)
            return;

        float rangedAttackPower = std::max(0.0f, caster->GetTotalAttackPowerValue(RANGED_ATTACK, target));
        GetSpell()->SetSpellValue(
            SPELLVALUE_BASE_POINT1, int32(CalculatePct(rangedAttackPower, COBRA_SHOT_RANGED_ATTACK_POWER_PCT)));
    }

    void HandleDamage()
    {
        _eligibleForAuxiliaryEffects = false;

        Unit* caster = GetCaster();
        Unit* target = GetHitUnit();
        if (!caster || !target || caster == target || !target->IsAlive())
            return;

        SpellInfo const* spellInfo = GetSpellInfo();
        if (target->IsImmunedToDamage(caster, spellInfo))
            return;

        int32 damage = GetHitDamage();
        if (damage <= 0)
            return;

        if (GetOwnedSerpentSting(target, caster))
            AddPct(damage, COBRA_SHOT_SERPENT_STING_BONUS_PCT);

        SetHitDamage(damage);
        _eligibleForAuxiliaryEffects = true;
    }

    void HandleAfterHit()
    {
        if (!_eligibleForAuxiliaryEffects)
            return;

        Unit* caster = GetCaster();
        Unit* target = GetHitUnit();
        if (!caster || !target)
            return;

        if (AuraEffect* serpentStingMarker = GetOwnedSerpentSting(target, caster))
        {
            Aura* serpentSting = serpentStingMarker->GetBase();
            serpentSting->RefreshDuration();
            if (AuraEffect* damageEffect = serpentSting->GetEffect(EFFECT_0))
                damageEffect->ChangeAmount(damageEffect->CalculateAmount(caster), false);
        }

        uint32 maximumMana = caster->GetMaxPower(POWER_MANA);
        RestorePower(caster, caster, POWER_MANA, CalculatePct(maximumMana, COBRA_SHOT_MANA_RESTORE_PCT));
        RestorePower(caster, GetActiveHunterPet(caster), POWER_FOCUS, COBRA_SHOT_PET_FOCUS_RESTORE);
    }

    void Register() override
    {
        OnEffectLaunchTarget += SpellEffectFn(
            spell_hun_cobra_shot::HandleRangedAttackPower, EFFECT_0, SPELL_EFFECT_WEAPON_PERCENT_DAMAGE);
        OnHit += SpellHitFn(spell_hun_cobra_shot::HandleDamage);
        AfterHit += SpellHitFn(spell_hun_cobra_shot::HandleAfterHit);
    }
};

// Preserve Chimera's existing damage and Sting script. Reward only its own damaging hit,
// using the core's resolved per-target critical result rather than a second critical roll.
class spell_hun_chimera_shot_resources : public SpellScript
{
    PrepareSpellScript(spell_hun_chimera_shot_resources);

    bool Validate(SpellInfo const* spellInfo) override
    {
        return spellInfo->Id == SPELL_HUNTER_CHIMERA_SHOT &&
            spellInfo->DmgClass == SPELL_DAMAGE_CLASS_RANGED;
    }

    void HandleAfterHit()
    {
        Unit* caster = GetCaster();
        Unit* target = GetHitUnit();
        if (!caster || !target || caster == target || GetHitDamage() <= 0)
            return;

        for (auto const& hit : *GetSpell()->GetUniqueTargetInfo())
        {
            if (hit.targetGUID != target->GetGUID() || hit.missCondition != SPELL_MISS_NONE)
                continue;

            if (hit.crit)
                RestorePower(caster, caster, POWER_MANA,
                    CalculatePct(caster->GetMaxPower(POWER_MANA), COBRA_SHOT_MANA_RESTORE_PCT),
                    SPELL_HUNTER_CHIMERA_SHOT);
            RestorePower(caster, GetActiveHunterPet(caster), POWER_FOCUS,
                COBRA_SHOT_PET_FOCUS_RESTORE, SPELL_HUNTER_CHIMERA_SHOT);
            break;
        }
    }

    void Register() override
    {
        AfterHit += SpellHitFn(spell_hun_chimera_shot_resources::HandleAfterHit);
    }
};

class player_hun_chimera_replaces_cobra : public PlayerScript
{
public:
    player_hun_chimera_replaces_cobra() : PlayerScript("player_hun_chimera_replaces_cobra",
        { PLAYERHOOK_ON_LOGIN, PLAYERHOOK_ON_LEARN_SPELL, PLAYERHOOK_ON_FORGOT_SPELL,
            PLAYERHOOK_ON_AFTER_SPEC_SLOT_CHANGED, PLAYERHOOK_ON_BEFORE_ADD_ACTION_BUTTON }) { }

    void OnPlayerLogin(Player* player) override
    {
        SynchronizeHunterShots(player, true);
    }

    void OnPlayerLearnSpell(Player* player, uint32 spellId) override
    {
        if (spellId == SPELL_HUNTER_COBRA_SHOT || spellId == SPELL_HUNTER_CHIMERA_SHOT)
            SynchronizeHunterShots(player);
    }

    void OnPlayerForgotSpell(Player* player, uint32 spellId) override
    {
        // The reset-talent hook runs before removal (and even before the reset's money check).
        // This notification runs after the actual spell spec-mask change, including GM unlearning.
        if (spellId == SPELL_HUNTER_CHIMERA_SHOT)
            SynchronizeHunterShots(player);
    }

    void OnPlayerAfterSpecSlotChanged(Player* player, uint8 /*newSlot*/) override
    {
        SynchronizeHunterShots(player, true);
    }

    void OnPlayerBeforeAddActionButton(Player* player, uint8 /*button*/, uint32& action, uint8 type) override
    {
        if (!player->IsClass(CLASS_HUNTER) || type != ACTION_BUTTON_SPELL)
            return;

        if (action == SPELL_HUNTER_COBRA_SHOT && UsesChimeraShot(player))
            action = SPELL_HUNTER_CHIMERA_SHOT;
        else if (action == SPELL_HUNTER_CHIMERA_SHOT && !UsesChimeraShot(player) &&
            player->HasSpell(SPELL_HUNTER_COBRA_SHOT))
            action = SPELL_HUNTER_COBRA_SHOT;
    }
};

// Lone Wolf replaces Silencing Shot in the Marksmanship tree. Its DBC effects provide the ranged damage,
// shot-cost, and ranged-haste bonuses; server scripts exclusively enforce the no-pet contract.
class spell_hun_lone_wolf : public AuraScript
{
    PrepareAuraScript(spell_hun_lone_wolf);

    bool Validate(SpellInfo const* spellInfo) override
    {
        return spellInfo->Effects[EFFECT_0].ApplyAuraName == SPELL_AURA_ADD_PCT_MODIFIER &&
            spellInfo->Effects[EFFECT_1].ApplyAuraName == SPELL_AURA_ADD_PCT_MODIFIER &&
            spellInfo->Effects[EFFECT_2].ApplyAuraName == SPELL_AURA_MOD_RANGED_HASTE;
    }

    void HandleApply(AuraEffect const* /*aurEff*/, AuraEffectHandleModes /*mode*/)
    {
        EnforceLoneWolf(GetTarget()->ToPlayer());
    }

    void Register() override
    {
        AfterEffectApply += AuraEffectApplyFn(
            spell_hun_lone_wolf::HandleApply, EFFECT_0, SPELL_AURA_ADD_PCT_MODIFIER, AURA_EFFECT_HANDLE_REAL);
    }
};

class spell_hun_lone_wolf_pet_enforcer : public AuraScript
{
    PrepareAuraScript(spell_hun_lone_wolf_pet_enforcer);

    bool Validate(SpellInfo const* spellInfo) override
    {
        return spellInfo->Id == SPELL_HUNTER_LONE_WOLF_PET_ENFORCER &&
            spellInfo->Effects[EFFECT_0].ApplyAuraName == SPELL_AURA_PERIODIC_DUMMY;
    }

    void HandlePeriodic(AuraEffect const* /*aurEff*/)
    {
        EnforceLoneWolf(GetTarget()->ToPlayer());
    }

    void Register() override
    {
        OnEffectPeriodic += AuraEffectPeriodicFn(
            spell_hun_lone_wolf_pet_enforcer::HandlePeriodic, EFFECT_0, SPELL_AURA_PERIODIC_DUMMY);
    }
};

class spell_hun_lone_wolf_pet_command : public SpellScript
{
    PrepareSpellScript(spell_hun_lone_wolf_pet_command);

    SpellCastResult CheckCast()
    {
        Player* player = GetCaster()->ToPlayer();
        if (!HasLoneWolf(player))
            return SPELL_CAST_OK;

        ChatHandler(player->GetSession()).SendNotification("You cannot use Call Pet while Lone Wolf is active");
        return SPELL_FAILED_DONT_REPORT;
    }

    void Register() override
    {
        OnCheckCast += SpellCheckCastFn(spell_hun_lone_wolf_pet_command::CheckCast);
    }
};

// Periodic shot damage uses SPELLMOD_DOT rather than SPELLMOD_DAMAGE, so cover those ticks here while the
// DBC spell modifier handles Auto Shot and all direct shot damage.
class unit_hun_lone_wolf : public UnitScript
{
public:
    unit_hun_lone_wolf() : UnitScript("unit_hun_lone_wolf", true,
        { UNITHOOK_MODIFY_PERIODIC_DAMAGE_AURAS_TICK }) { }

    void ModifyPeriodicDamageAurasTick(
        Unit* /*target*/, Unit* attacker, uint32& damage, SpellInfo const* spellInfo) override
    {
        Player* player = attacker ? attacker->ToPlayer() : nullptr;
        if (player && player->HasAura(SPELL_HUNTER_LONE_WOLF) && IsLoneWolfShot(spellInfo) &&
            spellInfo->DmgClass == SPELL_DAMAGE_CLASS_RANGED)
        {
            AddPct(damage, LONE_WOLF_RANGED_DAMAGE_PCT);
        }
    }
};

void AddSC_hunter_custom_spells()
{
    RegisterSpellScript(spell_hun_cobra_shot);
    RegisterSpellScript(spell_hun_chimera_shot_resources);
    RegisterSpellScript(spell_hun_lone_wolf);
    RegisterSpellScript(spell_hun_lone_wolf_pet_enforcer);
    RegisterSpellScript(spell_hun_lone_wolf_pet_command);
    new unit_hun_lone_wolf();
    new player_hun_chimera_replaces_cobra();
}
