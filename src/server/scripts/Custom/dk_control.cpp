/* AzerothCore custom Death Knight utilities. GPL-2.0-or-later. */
#include "CellImpl.h"
#include "Creature.h"
#include "DeathKnightCustom.h"
#include "DynamicObject.h"
#include "GridNotifiers.h"
#include "GridNotifiersImpl.h"
#include "GameTime.h"
#include "MotionMaster.h"
#include "MoveSplineInit.h"
#include "PathGenerator.h"
#include "Player.h"
#include "PointMovementGenerator.h"
#include "Opcodes.h"
#include "ScriptMgr.h"
#include "Spell.h"
#include "SpellAuraEffects.h"
#include "SpellMgr.h"
#include "SpellScript.h"
#include "WorldPacket.h"
#include "bot_ai.h"
#include "../Spells/DeathGripTarget.h"

namespace
{
enum DeathKnightControlSpells
{
    SPELL_DK_GOREFIENDS_GRASP = 979610,
    SPELL_DK_GRASP_PULL = 979611,
    SPELL_DK_GRASP_TENDRIL = 979612,
    SPELL_DK_GRAVEHOOK = 979613,
    SPELL_DK_GRAVEHOOK_STUN = 979614,
    SPELL_DK_GRAVEHOOK_PULL = 979615,
    SPELL_DK_DEATH_GRIP = 49576,
    SPELL_DK_DEATH_GRIP_PULL = 49560,
    SPELL_DK_BLOOD_PLAGUE = 55078,
    SPELL_DK_UNHOLY_PRESENCE = 48265,
    SPELL_DK_IMPROVED_UNHOLY_PRESENCE_RANK_1 = 50391,
    SPELL_DK_IMPROVED_UNHOLY_PRESENCE_RANK_2 = 50392,
    SPELL_DK_SCOURGE_STRIKE_SHADOW = 70890,
    SPELL_DK_DEATH_AND_DECAY_RANK_1 = 43265,
    SPELL_DK_DEATH_AND_DECAY_RANK_2 = 49936,
    SPELL_DK_DEATH_AND_DECAY_RANK_3 = 49937,
    SPELL_DK_DEATH_AND_DECAY_RANK_4 = 49938
};

constexpr float PLAYER_GRIP_MINIMUM = 8.0f;
constexpr float GRAVEHOOK_STOP_DISTANCE = 3.0f;
constexpr float GRAVEHOOK_ARC_HEIGHT = 1.5f;
constexpr float GRASP_ANCHOR_SHIFT = 0.75f;
constexpr uint32 EVENT_GRAVEHOOK_LANDING = 979615;
constexpr float SCOURGE_CLEAVE_RADIUS = 8.0f;

SpellCastResult CheckControlCaster(Unit* caster, bool allowAirborne = false)
{
    uint8 const casterClass = caster->IsNPCBot() ? caster->ToCreature()->GetBotClass() : caster->GetClass();
    if (casterClass != CLASS_DEATH_KNIGHT)
        return SPELL_FAILED_BAD_TARGETS;
    if (caster->IsInFlight())
        return SPELL_FAILED_NOT_ON_TAXI;
    if (caster->IsMounted() || caster->GetVehicle() || caster->GetVehicleKit())
        return SPELL_FAILED_NOT_ON_MOUNTED;
    if (!allowAirborne &&
        (caster->HasUnitState(UNIT_STATE_JUMPING) || caster->HasUnitMovementFlag(MOVEMENTFLAG_FALLING)))
        return SPELL_FAILED_MOVING;
    return SPELL_CAST_OK;
}

bool CanGrasp(Unit* caster, Unit* anchor, Unit* target, SpellInfo const* grasp, float radius)
{
    if (target == caster || !target->IsAlive() || !caster->IsInMap(target) ||
        !caster->InSamePhase(target) || !caster->IsValidAttackTarget(target) ||
        !caster->CanSeeOrDetect(target) || anchor->GetExactDist(target) > radius ||
        DeathKnightCustom::HasProtectedGraspControl(target))
        return false;

    if (caster->IsNPCBot())
    {
        bot_ai const* ai = caster->ToCreature()->GetBotAI();
        Unit const* victim = target->GetVictim();
        if (!target->IsInCombat() || !victim || !ai->IsInBotParty(victim) ||
            (victim != caster && ai->IsTank(victim)))
            return false;
    }

    // The selected enemy gets a small tug; measure its PvP dead zone from the DK.
    Unit* distanceOrigin = target == anchor ? caster : anchor;
    if (target->IsPlayer() && distanceOrigin->GetExactDist(target) < PLAYER_GRIP_MINIMUM)
        return false;
    if (DeathGrip::IsBossImmune(target) || target->IsInFlight() || target->GetVehicle() || target->GetVehicleKit() ||
        target->HasUnitFlag(UNIT_FLAG_DISABLE_MOVE) || target->IsTotem())
        return false;
    // Area grips must not move encounter anchors, even Death Grip's champion exceptions.
    if (Creature* creature = target->ToCreature())
        if (creature->isWorldBoss() || creature->IsDungeonBoss() || creature->IsTrigger() ||
            creature->IsEvadingAttacks())
            return false;
    if (target->HasDetectSpellsAura() && !target->HasUnitState(UNIT_STATE_STUNNED))
        return false;
    if (!caster->IsWithinLOSInMap(target) || !anchor->IsWithinLOSInMap(target))
        return false;

    return !target->IsImmunedToSpell(grasp, caster) &&
        !target->IsImmunedToSpell(sSpellMgr->GetSpellInfo(SPELL_DK_DEATH_GRIP), caster) &&
        !target->IsImmunedToSpell(sSpellMgr->GetSpellInfo(SPELL_DK_DEATH_GRIP_PULL), caster) &&
        !target->IsImmunedToSpellEffect(sSpellMgr->GetSpellInfo(SPELL_DK_DEATH_GRIP_PULL), EFFECT_0, caster);
}
}

class spell_dk_gorefiends_grasp_custom : public SpellScript
{
    PrepareSpellScript(spell_dk_gorefiends_grasp_custom);

    bool Validate(SpellInfo const*) override
    {
        return ValidateSpellInfo({ SPELL_DK_GRASP_PULL, SPELL_DK_GRASP_TENDRIL,
            SPELL_DK_DEATH_GRIP, SPELL_DK_DEATH_GRIP_PULL });
    }

    SpellCastResult CheckCast()
    {
        Unit* caster = GetCaster();
        SpellCastResult result = CheckControlCaster(caster);
        if (result != SPELL_CAST_OK)
            return result;
        if (caster->IsNPCBot() && !caster->ToCreature()->GetBotAI()->HasRole(BOT_ROLE_TANK))
            return SPELL_FAILED_BAD_TARGETS;
        Unit* anchor = GetExplTargetUnit();
        if (!anchor || !anchor->IsAlive() || !caster->IsInMap(anchor) || !caster->InSamePhase(anchor) ||
            (anchor != caster && !caster->IsValidAttackTarget(anchor) && !caster->IsValidAssistTarget(anchor)))
            return SPELL_FAILED_BAD_TARGETS;
        return caster->IsWithinLOSInMap(anchor) ? SPELL_CAST_OK : SPELL_FAILED_LINE_OF_SIGHT;
    }

    void Pull()
    {
        Unit* caster = GetCaster();
        // An anchor is a location, not a victim. Do not depend on its hit/immunity result.
        Unit* anchor = GetExplTargetUnit();
        if (!anchor || !anchor->IsAlive() || !caster->IsWithinLOSInMap(anchor))
            return;

        std::list<Unit*> targets;
        float const radius = GetSpellInfo()->Effects[EFFECT_0].CalcRadius(caster);
        Acore::AnyUnitInObjectRangeCheck check(anchor, radius);
        Acore::UnitListSearcher<Acore::AnyUnitInObjectRangeCheck> searcher(anchor, targets, check);
        Cell::VisitObjects(anchor, searcher, radius);
        targets.remove(anchor);
        targets.push_back(anchor);
        Position const destination = anchor->GetPosition();
        for (Unit* target : targets)
        {
            if (!CanGrasp(caster, anchor, target, GetSpellInfo(), radius))
                continue;
            SpellCastTargets pull;
            pull.SetUnitTarget(target);
            pull.SetDst(target == anchor ? anchor->GetFirstCollisionPosition(
                GRASP_ANCHOR_SHIFT, anchor->GetRelativeAngle(caster)) : destination);
            if (target != anchor)
            {
                Unit* visualCaster = DeathKnightCustom::HasProtectedGraspControl(anchor) ? caster : anchor;
                visualCaster->CastSpell(target, SPELL_DK_GRASP_TENDRIL, true);
            }
            // Reuse the native Death Grip handler, including interrupt immunity,
            // Deterrence and Ring of Valor landing correction; omit its taunt effects.
            caster->CastSpell(pull, sSpellMgr->GetSpellInfo(SPELL_DK_GRASP_PULL), nullptr, TRIGGERED_FULL_MASK);
        }
    }

    void Register() override
    {
        OnCheckCast += SpellCheckCastFn(spell_dk_gorefiends_grasp_custom::CheckCast);
        AfterCast += SpellCastFn(spell_dk_gorefiends_grasp_custom::Pull);
    }
};

class spell_dk_gravehook : public SpellScript
{
    PrepareSpellScript(spell_dk_gravehook);

    bool Validate(SpellInfo const*) override
    {
        return ValidateSpellInfo({ SPELL_DK_GRAVEHOOK_STUN, SPELL_DK_GRAVEHOOK_PULL });
    }

    SpellCastResult CheckCast()
    {
        Unit* caster = GetCaster();
        SpellCastResult result = CheckControlCaster(caster, true);
        if (result != SPELL_CAST_OK)
            return result;
        Unit* target = GetExplTargetUnit();
        if (!target || !target->IsAlive() || !caster->IsValidAttackTarget(target))
            return SPELL_FAILED_BAD_TARGETS;
        GetSpell()->SetChargeStopDistance(GRAVEHOOK_STOP_DISTANCE);
        // SPELL_EFFECT_CHARGE also checks roots, LoS and the navigation path,
        // stopping on the approach side, with extra clearance for oversized targets.
        return caster->IsWithinLOSInMap(target) ? SPELL_CAST_OK : SPELL_FAILED_LINE_OF_SIGHT;
    }

    void DeferMovement(SpellEffIndex effIndex)
    {
        // Let the thrown weapon reach its target before the chain pulls the DK.
        PreventHitDefaultEffect(effIndex);
    }

    void PullOnHit(SpellEffIndex)
    {
        if (Unit* target = GetHitUnit())
            if (target->IsAlive() && GetCaster()->IsValidAttackTarget(target))
                GetCaster()->CastSpell(target, SPELL_DK_GRAVEHOOK_PULL, true);
    }

    void Register() override
    {
        OnCheckCast += SpellCheckCastFn(spell_dk_gravehook::CheckCast);
        OnEffectLaunchTarget += SpellEffectFn(spell_dk_gravehook::DeferMovement, EFFECT_0, SPELL_EFFECT_CHARGE);
        OnEffectHitTarget += SpellEffectFn(spell_dk_gravehook::PullOnHit, EFFECT_0, SPELL_EFFECT_CHARGE);
    }
};

class spell_dk_gravehook_pull : public SpellScript
{
    PrepareSpellScript(spell_dk_gravehook_pull);

    bool Validate(SpellInfo const*) override
    {
        return ValidateSpellInfo({ SPELL_DK_GRAVEHOOK_STUN });
    }

    SpellCastResult CheckCast()
    {
        // A jump during the weapon's flight must not cancel the impact-triggered pull.
        SpellCastResult result = CheckControlCaster(GetCaster(), true);
        if (result != SPELL_CAST_OK)
            return result;
        GetSpell()->SetChargeStopDistance(GRAVEHOOK_STOP_DISTANCE);
        // The native charge check rebuilds the path at impact, including roots and LoS.
        return SPELL_CAST_OK;
    }

    void LaunchArc(SpellEffIndex effIndex)
    {
        PreventHitDefaultEffect(effIndex);
        Unit* caster = GetCaster();
        Unit* target = GetHitUnit();
        if (!target || !target->IsAlive() || !caster->IsValidAttackTarget(target) ||
            caster->HasUnitFlag(UNIT_FLAG_DISABLE_MOVE) || caster->HasUnitState(UNIT_STATE_NOT_MOVE))
            return;

        // A separate, visible aura respects stun immunity without blocking the hook.
        caster->CastSpell(target, SPELL_DK_GRAVEHOOK_STUN, true);
        float const stopDistance = GetSpell()->GetChargeStopDistance(target);
        if (caster->GetExactDist(target) <= stopDistance)
            return;

        Movement::MoveSplineInit init(caster);
        if (PathGenerator const* path = GetSpell()->GetPreGeneratedPath())
            init.MovebyPath(path->GetPath());
        else
        {
            Position const destination = target->GetFirstCollisionPosition(
                stopDistance, target->GetRelativeAngle(caster));
            init.MoveTo(destination.GetPositionX(), destination.GetPositionY(), destination.GetPositionZ(), false);
        }
        init.SetParabolic(GRAVEHOOK_ARC_HEIGHT, 0);
        init.SetVelocity(GetSpellInfo()->Speed);
        init.SetFacing(target);
        caster->GetMotionMaster()->Add(new EffectMovementGenerator(init, EVENT_GRAVEHOOK_LANDING),
            MOTION_SLOT_CONTROLLED);
        if (Player* player = caster->ToPlayer())
        {
            player->SetFallInformation(GameTime::GetGameTime().count(), caster->GetPositionZ());
            sScriptMgr->AnticheatSetUnderACKmount(player);
        }
    }

    void Register() override
    {
        OnCheckCast += SpellCheckCastFn(spell_dk_gravehook_pull::CheckCast);
        OnEffectLaunchTarget += SpellEffectFn(spell_dk_gravehook_pull::LaunchArc, EFFECT_0, SPELL_EFFECT_CHARGE);
    }
};

class spell_dk_scourge_strike_blood_plague : public SpellScript
{
    PrepareSpellScript(spell_dk_scourge_strike_blood_plague);

    bool _landed = false;

    bool Validate(SpellInfo const*) override
    {
        return ValidateSpellInfo({ SPELL_DK_BLOOD_PLAGUE });
    }

    void HandleStrike(SpellEffIndex /*effIndex*/)
    {
        _landed = true;
    }

    void TriggerBloodPlague()
    {
        Unit* target = GetHitUnit();
        if (!_landed || !target || !target->IsAlive())
            return;

        Unit* caster = GetCaster();
        if (AuraEffect* disease = target->GetAuraEffect(SPELL_DK_BLOOD_PLAGUE, EFFECT_0, caster->GetGUID()))
            if (AuraApplication* application = disease->GetBase()->GetApplicationOfTarget(target->GetGUID()))
                // Execute a normal damage tick without updating its timer, tick count or duration.
                disease->PeriodicTick(application, caster);
    }

    void Register() override
    {
        OnEffectHitTarget += SpellEffectFn(spell_dk_scourge_strike_blood_plague::HandleStrike,
            EFFECT_2, SPELL_EFFECT_DUMMY);
        AfterHit += SpellHitFn(spell_dk_scourge_strike_blood_plague::TriggerBloodPlague);
    }
};

class spell_dk_scourge_strike_cleave : public SpellScript
{
    PrepareSpellScript(spell_dk_scourge_strike_cleave);

    bool Validate(SpellInfo const*) override
    {
        return ValidateSpellInfo({ DeathKnightCustom::SPELL_SCOURGE_CLEAVE_PHYSICAL,
            DeathKnightCustom::SPELL_SCOURGE_CLEAVE_SHADOW });
    }

    void Cleave()
    {
        Unit* caster = GetCaster();
        Unit* primary = GetHitUnit();
        int32 const damage = GetHitDamage() / 2;
        if (!primary || damage <= 0)
            return;

        bool inside = false;
        for (uint32 spell : { SPELL_DK_DEATH_AND_DECAY_RANK_1, SPELL_DK_DEATH_AND_DECAY_RANK_2,
            SPELL_DK_DEATH_AND_DECAY_RANK_3, SPELL_DK_DEATH_AND_DECAY_RANK_4 })
            if (DynamicObject* ground = caster->GetDynObject(spell))
                if (caster->IsInMap(ground) && caster->InSamePhase(ground) &&
                    caster->GetExactDist(ground) <= ground->GetRadius())
                {
                    inside = true;
                    break;
                }
        if (!inside)
            return;

        uint32 const spell = GetSpellInfo()->Id == SPELL_DK_SCOURGE_STRIKE_SHADOW ?
            DeathKnightCustom::SPELL_SCOURGE_CLEAVE_SHADOW : DeathKnightCustom::SPELL_SCOURGE_CLEAVE_PHYSICAL;
        std::list<Unit*> targets;
        Acore::AnyUnitInObjectRangeCheck check(caster, SCOURGE_CLEAVE_RADIUS);
        Acore::UnitListSearcher<Acore::AnyUnitInObjectRangeCheck> searcher(caster, targets, check);
        Cell::VisitObjects(caster, searcher, SCOURGE_CLEAVE_RADIUS);
        for (Unit* target : targets)
            if (target != primary && target->IsAlive() && caster->InSamePhase(target) &&
                caster->GetExactDist(target) <= SCOURGE_CLEAVE_RADIUS && caster->IsValidAttackTarget(target) &&
                caster->IsWithinLOSInMap(target))
                caster->CastCustomSpell(target, spell, &damage, nullptr, nullptr, true);
    }

    void Register() override
    {
        AfterHit += SpellHitFn(spell_dk_scourge_strike_cleave::Cleave);
    }
};

class spell_dk_scourge_cleave_damage : public SpellScript
{
    PrepareSpellScript(spell_dk_scourge_cleave_damage);

    void Damage(SpellEffIndex)
    {
        Unit* caster = GetCaster();
        Unit* target = GetHitUnit();
        if (!target || !target->IsAlive() || target->IsImmunedToDamage(caster, GetSpellInfo()))
            return;
        // This is a share of damage already dealt. Do not apply AP, crit, armour or bot bonuses twice.
        DamageInfo damage(caster, target, uint32(std::max(0, GetEffectValue())), GetSpellInfo(),
            GetSpellInfo()->GetSchoolMask(), SPELL_DIRECT_DAMAGE);
        Unit::CalcAbsorbResist(damage);
        SpellNonMeleeDamage log(caster, target, GetSpellInfo(), GetSpellInfo()->GetSchoolMask());
        log.damage = damage.GetDamage();
        log.absorb = damage.GetAbsorb();
        log.resist = damage.GetResist();
        log.challengeAdjusted = damage.IsChallengeAdjusted();
        Unit::DealDamageMods(target, log.damage, &log.absorb);
        caster->SendSpellNonMeleeDamageLog(&log);
        caster->DealSpellDamage(&log, true, GetSpell());
    }

    void Register() override
    {
        OnEffectHitTarget += SpellEffectFn(spell_dk_scourge_cleave_damage::Damage, EFFECT_0, SPELL_EFFECT_DUMMY);
    }
};

class spell_dk_runic_surge_trigger : public SpellScript
{
    PrepareSpellScript(spell_dk_runic_surge_trigger);

    bool Validate(SpellInfo const*) override
    {
        return ValidateSpellInfo({ DeathKnightCustom::SPELL_RUNIC_SURGE,
            DeathKnightCustom::SPELL_RUNIC_SURGE_COOLDOWN });
    }

    void Trigger()
    {
        Unit* caster = GetCaster();
        if (!caster->HasAura(SPELL_DK_UNHOLY_PRESENCE) ||
            caster->HasAura(DeathKnightCustom::SPELL_RUNIC_SURGE_COOLDOWN) ||
            caster->HasAura(DeathKnightCustom::SPELL_RUNIC_SURGE))
            return;
        int32 duration = 3000;
        if (caster->HasAura(SPELL_DK_IMPROVED_UNHOLY_PRESENCE_RANK_2))
            duration += 2000;
        else if (caster->HasAura(SPELL_DK_IMPROVED_UNHOLY_PRESENCE_RANK_1))
            duration += 1000;
        caster->CastSpell(caster, DeathKnightCustom::SPELL_RUNIC_SURGE_COOLDOWN, true);
        caster->CastCustomSpell(DeathKnightCustom::SPELL_RUNIC_SURGE, SPELLVALUE_AURA_DURATION,
            duration, caster, true);
    }

    void Register() override
    {
        AfterCast += SpellCastFn(spell_dk_runic_surge_trigger::Trigger);
    }
};

class spell_dk_runic_surge : public AuraScript
{
    PrepareAuraScript(spell_dk_runic_surge);

    void Adjust(AuraEffect const* effect, bool apply)
    {
        Player* player = GetTarget()->ToPlayer();
        if (!player || player->getClass() != CLASS_DEATH_KNIGHT)
            return;
        for (uint8 rune = 0; rune < MAX_RUNES; ++rune)
            if (player->GetBaseRune(rune) == effect->GetMiscValueB() && player->GetRuneCooldown(rune))
            {
                uint64 const remaining = player->GetRuneCooldown(rune);
                uint32 const amount = 100 + effect->GetAmount();
                player->SetRuneCooldown(rune, uint32(apply ? (remaining * 100 + amount - 1) / amount :
                    (remaining * amount + 99) / 100));
            }
        if (effect->GetEffIndex() != EFFECT_2)
            return;
        // Preserve progress in the native rune UI after changing an already-recharging rune's rate.
        WorldPacket packet(SMSG_RESYNC_RUNES, 4 + MAX_RUNES * 2);
        packet << uint32(MAX_RUNES);
        for (uint8 rune = 0; rune < MAX_RUNES; ++rune)
        {
            uint32 const base = std::max(1u, player->GetRuneBaseCooldown(rune, true));
            uint32 const remaining = std::min(base, player->GetRuneCooldown(rune));
            packet << uint8(player->GetCurrentRune(rune)) << uint8(255 - uint64(remaining) * 255 / base);
        }
        player->SendDirectMessage(&packet);
    }

    void Apply(AuraEffect const* effect, AuraEffectHandleModes)
    {
        Adjust(effect, true);
    }

    void Remove(AuraEffect const* effect, AuraEffectHandleModes)
    {
        Adjust(effect, false);
    }

    void Register() override
    {
        AfterEffectApply += AuraEffectApplyFn(spell_dk_runic_surge::Apply, EFFECT_ALL,
            SPELL_AURA_MOD_POWER_REGEN_PERCENT, AURA_EFFECT_HANDLE_REAL);
        AfterEffectRemove += AuraEffectRemoveFn(spell_dk_runic_surge::Remove, EFFECT_ALL,
            SPELL_AURA_MOD_POWER_REGEN_PERCENT, AURA_EFFECT_HANDLE_REAL);
    }
};

class spell_dk_runic_surge_presence : public AuraScript
{
    PrepareAuraScript(spell_dk_runic_surge_presence);

    void Remove(AuraEffect const*, AuraEffectHandleModes)
    {
        GetTarget()->RemoveAurasDueToSpell(DeathKnightCustom::SPELL_RUNIC_SURGE);
    }

    void Register() override
    {
        AfterEffectRemove += AuraEffectRemoveFn(spell_dk_runic_surge_presence::Remove,
            EFFECT_0, SPELL_AURA_MOD_MELEE_HASTE, AURA_EFFECT_HANDLE_REAL);
    }
};

class dk_control_baseline : public PlayerScript
{
public:
    dk_control_baseline() : PlayerScript("dk_control_baseline", { PLAYERHOOK_ON_LOGIN }) { }

    void OnPlayerLogin(Player* player) override
    {
        if (player->getClass() != CLASS_DEATH_KNIGHT)
            return;
        for (uint32 spell : { SPELL_DK_GOREFIENDS_GRASP, SPELL_DK_GRAVEHOOK })
            if (!player->HasSpell(spell))
                player->learnSpell(spell);
    }
};

void AddSC_dk_control()
{
    RegisterSpellScript(spell_dk_gorefiends_grasp_custom);
    RegisterSpellScript(spell_dk_gravehook);
    RegisterSpellScript(spell_dk_gravehook_pull);
    RegisterSpellScript(spell_dk_scourge_strike_blood_plague);
    RegisterSpellScript(spell_dk_scourge_strike_cleave);
    RegisterSpellScript(spell_dk_scourge_cleave_damage);
    RegisterSpellScript(spell_dk_runic_surge_trigger);
    RegisterSpellScript(spell_dk_runic_surge);
    RegisterSpellScript(spell_dk_runic_surge_presence);
    new dk_control_baseline();
}
