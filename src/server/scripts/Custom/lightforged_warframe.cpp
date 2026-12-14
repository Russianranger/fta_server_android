/* AzerothCore custom Lightforged Warframe. GPL-2.0-or-later. */
#include "CellImpl.h"
#include "CombatAI.h"
#include "Config.h"
#include "EventMap.h"
#include "GameTime.h"
#include "GridNotifiers.h"
#include "GridNotifiersImpl.h"
#include "Log.h"
#include "Map.h"
#include "MotionMaster.h"
#include "MoveSpline.h"
#include "MoveSplineInit.h"
#include "ObjectAccessor.h"
#include "ObjectMgr.h"
#include "PathGenerator.h"
#include "Player.h"
#include "ScriptMgr.h"
#include "ScriptedCreature.h"
#include "Spell.h"
#include "SpellAuraEffects.h"
#include "SpellMgr.h"
#include "SpellScript.h"
#include "TemporarySummon.h"
#include "Vehicle.h"
#include "DarkPortalSiege.h"
#include "LightforgedWarframeScaling.h"
#include <algorithm>
#include <atomic>
#include <cmath>
#include <memory>
#include <sstream>
#include <unordered_set>

namespace
{
    enum WarframeEntries : uint32
    {
        NPC_LIGHTFORGED_WARFRAME = 999130,
        NPC_JUDGMENT_BLAST = 999131
    };

    enum WarframeSpells : uint32
    {
        SPELL_SUMMON_WARFRAME = 250436,
        SPELL_JUDGMENT_BLAST = 250433,
        SPELL_JUDGMENT_DAMAGE = 250889,
        SPELL_PURIFYING_FLAME = 251699,
        SPELL_PURIFYING_DAMAGE = 251700,
        SPELL_CRUSADER_LEAP = 250434,
        SPELL_CRUSADER_IMPACT = 251691,
        SPELL_VINDICATION = 251569,
        SPELL_JUDGMENT_VISUAL = 977100,
        SPELL_SAFE_EXIT = 977101,
        SPELL_LIGHTFORGED_ARMOR = 977103,
        SPELL_RAID_JUDGMENT_BLAST = 977104,
        SPELL_RAID_JUDGMENT_DAMAGE = 977105,
        SPELL_RAID_PURIFYING_FLAME = 977106,
        SPELL_RAID_PURIFYING_DAMAGE = 977107,
        SPELL_RAID_CRUSADER_LEAP = 977108,
        SPELL_RAID_CRUSADER_IMPACT = 977109,
        SPELL_VANGUARD_JUDGMENT_BLAST = 977110,
        SPELL_VANGUARD_JUDGMENT_DAMAGE = 977111,
        SPELL_VANGUARD_PURIFYING_FLAME = 977112,
        SPELL_VANGUARD_PURIFYING_DAMAGE = 977113,
        SPELL_VANGUARD_CRUSADER_LEAP = 977114,
        SPELL_VANGUARD_CRUSADER_IMPACT = 977115
    };

    enum WarframeEvents : uint32
    {
        EVENT_VALIDATE_PILOT = 1,
        EVENT_SWEEP_PROJECTILE = 2
    };

    enum WarframeData : uint32
    {
        DATA_BEGIN_LEAP = 1
    };

    constexpr uint32 WARFRAME_VEHICLE_ID = 4900;
    constexpr float JUDGMENT_RANGE = 70.0f;
    constexpr float JUDGMENT_RADIUS = 6.0f;
    constexpr float JUDGMENT_SPEED = 24.0f;
    constexpr float PURIFYING_ARC = float(M_PI) / 3.0f;

    struct WarframeSettings
    {
        bool enabled = true;
        bool freeFlight = false;
        uint32 duration = 45000;
        uint32 cooldown = 600;
        uint32 health = 24500;
        uint32 healthAt60 = 14000;
        float healthPerStamina = 2.0f;
        float groundSpeed = 1.5f;
        float flightSpeed = 2.0f;
        std::unordered_set<uint32> zones;
    };

    std::shared_ptr<WarframeSettings const> settings = std::make_shared<WarframeSettings>();

    std::shared_ptr<WarframeSettings const> GetSettings()
    {
        return std::atomic_load(&settings);
    }

    bool ZoneAllowed(Player const* player, WarframeSettings const& config)
    {
        return config.zones.empty() || config.zones.contains(player->GetZoneId());
    }

    Creature* GetWarframe(Unit* unit)
    {
        Creature* creature = unit ? unit->ToCreature() : nullptr;
        return creature && (creature->GetEntry() == NPC_LIGHTFORGED_WARFRAME ||
            creature->GetEntry() == DarkPortalSiege::NPC_WARFRAME_60 ||
            creature->GetEntry() == DarkPortalSiege::NPC_WARFRAME_70) ? creature : nullptr;
    }

    Player* GetPilot(Unit* unit)
    {
        if (Creature* vehicle = GetWarframe(unit))
            if (Vehicle* kit = vehicle->GetVehicleKit())
                if (Unit* passenger = kit->GetPassenger(0))
                    return passenger->ToPlayer();
        return nullptr;
    }

    bool ValidEnemy(Unit* caster, Unit* target, bool checkLineOfSight = true)
    {
        return target && target->IsAlive() && !target->IsControlledByPlayer() && !target->IsPlayer() &&
            caster->IsInMap(target) && caster->InSamePhase(target) && caster->IsValidAttackTarget(target) &&
            (!checkLineOfSight || caster->IsWithinLOSInMap(target));
    }

    void Dismiss(Player* player)
    {
        if (Creature* vehicle = GetWarframe(player->GetVehicleBase()))
        {
            player->ExitVehicle();
            if (vehicle->GetEntry() == NPC_LIGHTFORGED_WARFRAME)
                vehicle->DespawnOrUnsummon(100ms);
        }
    }

    float DistanceToSegment(Position const& point, Position const& start, Position const& end)
    {
        float const x = end.GetPositionX() - start.GetPositionX();
        float const y = end.GetPositionY() - start.GetPositionY();
        float const z = end.GetPositionZ() - start.GetPositionZ();
        float const length = x * x + y * y + z * z;
        float const fraction = length > 0.0f ? std::clamp(
            ((point.GetPositionX() - start.GetPositionX()) * x +
             (point.GetPositionY() - start.GetPositionY()) * y +
             (point.GetPositionZ() - start.GetPositionZ()) * z) / length, 0.0f, 1.0f) : 0.0f;
        return point.GetExactDist(start.GetPositionX() + fraction * x,
            start.GetPositionY() + fraction * y, start.GetPositionZ() + fraction * z);
    }
}

struct npc_lightforged_warframe : public VehicleAI
{
    explicit npc_lightforged_warframe(Creature* creature) : VehicleAI(creature) { }

    bool IsRaidVehicle() const { return me->GetEntry() != NPC_LIGHTFORGED_WARFRAME; }

    void InitializeAI() override
    {
        VehicleAI::InitializeAI();
        _config = GetSettings();
        if (IsRaidVehicle())
        {
            uint32 const health = LightforgedWarframe::ScaleForLevel(
                _config->healthAt60, _config->health, me->GetLevel());
            me->SetCreateHealth(health);
            me->SetMaxHealth(health);
            me->SetHealth(health);
            PrepareChassis();
        }
    }

    void IsSummonedBy(WorldObject* summoner) override
    {
        if (IsRaidVehicle())
            return;
        Player* player = summoner ? summoner->ToPlayer() : nullptr;
        if (!player || !me->GetVehicleKit())
        {
            me->DespawnOrUnsummon(100ms);
            return;
        }
        _pilot = player->GetGUID();
        _config = GetSettings();
        me->SetOwnerGUID(_pilot);
        me->SetCreatorGUID(_pilot);
        me->SetFaction(player->GetFaction());
        me->SetLevel(player->GetLevel());
        SetPilotHealth(player);
        PrepareChassis();
        player->EnterVehicle(me, 0);
        _events.ScheduleEvent(EVENT_VALIDATE_PILOT, 250ms);
    }

    bool BeforeSpellClick(Unit* clicker) override
    {
        if (!IsRaidVehicle())
            return clicker && clicker->GetGUID() == _pilot;
        Player* player = clicker ? clicker->ToPlayer() : nullptr;
        auto const config = GetSettings();
        return player && player->IsAlive() && me->IsAlive() && config->enabled &&
            DarkPortalSiege::IsSiegeMap(me->GetMapId()) && player->FindMap() == me->FindMap() &&
            player->InSamePhase(me) && player->IsWithinDistInMap(me, INTERACTION_DISTANCE) &&
            !player->GetVehicle() && !player->GetCharmGUID() && !player->IsMounted() &&
            !player->IsInFlight() && me->GetVehicleKit() && !me->GetVehicleKit()->GetPassenger(0);
    }

    void PassengerBoarded(Unit* passenger, int8 seat, bool apply) override
    {
        if (seat != 0)
            return;
        if (apply)
        {
            if (IsRaidVehicle() && _pilot.IsEmpty() && passenger->IsPlayer())
            {
                _pilot = passenger->GetGUID();
                _config = GetSettings();
                me->SetOwnerGUID(_pilot);
                me->SetCreatorGUID(_pilot);
                me->SetFaction(passenger->GetFaction());
                SetPilotHealth(passenger->ToPlayer());
                _events.RescheduleEvent(EVENT_VALIDATE_PILOT, 250ms);
            }
            if (passenger->GetGUID() != _pilot)
            {
                passenger->ExitVehicle();
                return;
            }
            if (DarkPortalSiege::IsSiegeMap(me->GetMapId()))
                if (InstanceScript* script = me->GetInstanceScript())
                    script->DoAction(DarkPortalSiege::ACTION_USE_WARFRAME);
            me->SetCanFly(!IsRaidVehicle() && _config->freeFlight);
            // Flight is optional movement, rather than an always-hovering, gravity-free transport.
            me->SetDisableGravity(false);
        }
        else
        {
            me->InterruptNonMeleeSpells(true);
            me->GetMotionMaster()->Clear();
            me->StopMoving();
            me->RemoveAurasDueToSpell(SPELL_PURIFYING_FLAME);
            me->RemoveAurasDueToSpell(SPELL_RAID_PURIFYING_FLAME);
            me->RemoveAurasDueToSpell(SPELL_VANGUARD_PURIFYING_FLAME);
            me->RemoveAurasDueToSpell(SPELL_CRUSADER_LEAP);
            me->RemoveAurasDueToSpell(SPELL_RAID_CRUSADER_LEAP);
            me->RemoveAurasDueToSpell(SPELL_VANGUARD_CRUSADER_LEAP);
            if (passenger->IsAlive() && me->GetMap()->IsDungeon() &&
                (me->IsFlying() || me->HasUnitMovementFlag(MOVEMENTFLAG_FALLING)))
                passenger->CastSpell(passenger, SPELL_SAFE_EXIT, true);
            if (IsRaidVehicle() && me->IsAlive())
            {
                _pilot.Clear();
                _events.CancelEvent(EVENT_VALIDATE_PILOT);
                _leaping = false;
                me->AttackStop();
                me->CombatStop(true);
                me->SetOwnerGUID(ObjectGuid::Empty);
                me->SetCreatorGUID(ObjectGuid::Empty);
                me->SetFaction(me->GetCreatureTemplate()->faction);
                me->SetCanFly(false);
            }
            else
                me->DespawnOrUnsummon(100ms);
        }
    }

    void JustDied(Unit*) override
    {
        if (Vehicle* kit = me->GetVehicleKit())
            kit->RemoveAllPassengers();
        me->DespawnOrUnsummon(100ms);
    }

    void AttackStart(Unit* target) override
    {
        if (GetPilot(me) && ValidEnemy(me, target))
            me->Attack(target, true);
    }

    void SetData(uint32 type, uint32) override
    {
        if (type == DATA_BEGIN_LEAP)
        {
            _leaping = true;
            if (Player* player = GetPilot(me))
                player->SetClientControl(me, false);
            me->SetCanFly(false);
        }
    }

    void MovementInform(uint32 type, uint32) override
    {
        if (type == EFFECT_MOTION_TYPE && _leaping)
            FinishLeap();
    }

    void UpdateAI(uint32 diff) override
    {
        VehicleAI::UpdateAI(diff);
        // Despawn events can remove the kit before this final creature update finishes.
        Vehicle* kit = me->GetVehicleKit();
        if (!kit)
            return;
        _events.Update(diff);
        while (uint32 event = _events.ExecuteEvent())
            if (event == EVENT_VALIDATE_PILOT)
            {
                Player* player = ObjectAccessor::GetPlayer(*me, _pilot);
                auto const config = GetSettings();
                if (!player || !player->IsAlive() || !me->IsAlive() || player->GetVehicleBase() != me ||
                    !config->enabled || (!IsRaidVehicle() && !ZoneAllowed(player, *config)) ||
                    !me->InSamePhase(player))
                {
                    kit->RemoveAllPassengers();
                    if (!IsRaidVehicle())
                        me->DespawnOrUnsummon(100ms);
                    return;
                }
                if (_leaping && me->movespline->Finalized())
                    FinishLeap();
                _events.Repeat(250ms);
            }
        // The pilot chooses movement and targets; never let combat AI chase for them.
        if (!_leaping && !me->HasAura(SPELL_VINDICATION) && me->GetVictim())
            DoMeleeAttackIfReady();
    }

private:
    void PrepareChassis()
    {
        me->CastSpell(me, SPELL_LIGHTFORGED_ARMOR, true);
        me->SetReactState(REACT_PASSIVE);
        me->SetWalk(false);
        me->SetSpeed(MOVE_RUN, _config->groundSpeed);
        me->SetSpeed(MOVE_FLIGHT, _config->flightSpeed);
    }

    void SetPilotHealth(Player* player)
    {
        float const percent = me->GetHealthPct();
        me->SetLevel(player->GetLevel());
        CreatureTemplate const* chassis = me->GetCreatureTemplate();
        CreatureBaseStats const* low = sObjectMgr->GetCreatureBaseStats(60, chassis->unit_class);
        CreatureBaseStats const* high = sObjectMgr->GetCreatureBaseStats(70, chassis->unit_class);
        float const weaponDamage = float(LightforgedWarframe::ScaleForLevel(
            low->GenerateBaseDamage(chassis), high->GenerateBaseDamage(chassis), player->GetLevel()));
        me->SetBaseWeaponDamage(BASE_ATTACK, MINDAMAGE, weaponDamage);
        me->SetBaseWeaponDamage(BASE_ATTACK, MAXDAMAGE, weaponDamage * 1.5f);
        me->SetStatFlatModifier(UNIT_MOD_ATTACK_POWER, BASE_VALUE, float(LightforgedWarframe::ScaleForLevel(
            low->AttackPower, high->AttackPower, player->GetLevel())));
        me->UpdateAttackPowerAndDamage();
        uint32 const baseHealth = LightforgedWarframe::ScaleForLevel(
            _config->healthAt60, _config->health, player->GetLevel());
        uint32 const health = uint32(std::clamp(double(baseHealth) +
            std::max(0.0f, player->GetStat(STAT_STAMINA)) * _config->healthPerStamina, 1.0, double(UINT32_MAX)));
        me->SetCreateHealth(health);
        me->SetMaxHealth(health);
        me->SetHealth(IsRaidVehicle() ? std::max(1u, uint32(double(health) * percent / 100.0)) : health);
    }

    void FinishLeap()
    {
        _leaping = false;
        me->RemoveAurasDueToSpell(SPELL_CRUSADER_LEAP);
        me->RemoveAurasDueToSpell(SPELL_RAID_CRUSADER_LEAP);
        me->RemoveAurasDueToSpell(SPELL_VANGUARD_CRUSADER_LEAP);
        me->SetCanFly(!IsRaidVehicle() && _config->freeFlight);
        if (Player* player = GetPilot(me))
            player->SetClientControl(me, true);
    }

    ObjectGuid _pilot;
    std::shared_ptr<WarframeSettings const> _config;
    EventMap _events;
    bool _leaping = false;
};

struct npc_lightforged_judgment : public ScriptedAI
{
    explicit npc_lightforged_judgment(Creature* creature) : ScriptedAI(creature) { }

    void IsSummonedBy(WorldObject* summoner) override
    {
        Creature* vehicle = summoner ? GetWarframe(summoner->ToUnit()) : nullptr;
        if (!vehicle)
        {
            me->DespawnOrUnsummon(100ms);
            return;
        }
        _vehicle = vehicle->GetGUID();
        me->SetFaction(vehicle->GetFaction());
        me->SetReactState(REACT_PASSIVE);
        me->SetImmuneToAll(true);
        me->SetCanFly(true);
        me->SetDisableGravity(true);
        _previous = me->GetPosition();
        float const pitch = vehicle->m_movementInfo.pitch;
        float const yaw = vehicle->GetOrientation();
        Movement::PointsArray path;
        path.emplace_back(me->GetPositionX(), me->GetPositionY(), me->GetPositionZ());
        float clearance = me->GetPositionZ();
        for (float distance = 2.0f; distance <= JUDGMENT_RANGE; distance += 2.0f)
        {
            float const x = me->GetPositionX() + std::cos(yaw) * std::cos(pitch) * distance;
            float const y = me->GetPositionY() + std::sin(yaw) * std::cos(pitch) * distance;
            float const intendedZ = me->GetPositionZ() + std::sin(pitch) * distance;
            // Clear small rises without dipping into every hollow. Buildings still obstruct the blast.
            float const ground = me->GetMap()->GetHeight(me->GetPhaseMask(), x, y, intendedZ + 8.0f, false);
            if (ground > INVALID_HEIGHT && ground <= intendedZ + 5.0f)
                clearance = std::max(clearance, ground + 3.0f);
            G3D::Vector3 const next(x, y, std::max(intendedZ, clearance));
            G3D::Vector3 const& previous = path.back();
            if (!me->GetMap()->isInLineOfSight(previous.x, previous.y, previous.z,
                next.x, next.y, next.z, me->GetPhaseMask(), LINEOFSIGHT_ALL_CHECKS, VMAP::ModelIgnoreFlags::Nothing))
                break;
            path.push_back(next);
        }
        me->CastSpell(me, SPELL_JUDGMENT_VISUAL, true);
        if (path.size() < 2)
        {
            me->DespawnOrUnsummon(100ms);
            return;
        }
        Movement::MoveSplineInit movement(me);
        movement.MovebyPath(path);
        movement.SetFly();
        movement.SetVelocity(JUDGMENT_SPEED);
        movement.Launch();
        _events.ScheduleEvent(EVENT_SWEEP_PROJECTILE, 1ms);
    }

    void AttackStart(Unit*) override { }
    void MoveInLineOfSight(Unit*) override { }

    void UpdateAI(uint32 diff) override
    {
        _events.Update(diff);
        while (uint32 event = _events.ExecuteEvent())
            if (event == EVENT_SWEEP_PROJECTILE)
            {
                Creature* vehicle = ObjectAccessor::GetCreature(*me, _vehicle);
                if (!vehicle || !vehicle->IsAlive() || !GetPilot(vehicle))
                {
                    me->DespawnOrUnsummon();
                    return;
                }
                Position const current = me->GetPosition();
                float const range = JUDGMENT_RADIUS + current.GetExactDist(&_previous);
                std::list<Unit*> candidates;
                Acore::AnyUnitInObjectRangeCheck check(me, range);
                Acore::UnitListSearcher<Acore::AnyUnitInObjectRangeCheck> searcher(me, candidates, check);
                Cell::VisitObjects(me, searcher, range);
                for (Unit* target : candidates)
                    if (!_hit.contains(target->GetGUID()) && ValidEnemy(vehicle, target, false) &&
                        DistanceToSegment(target->GetPosition(), _previous, current) <= JUDGMENT_RADIUS &&
                        me->IsWithinLOSInMap(target))
                    {
                        _hit.insert(target->GetGUID());
                        vehicle->CastSpell(target, vehicle->GetEntry() == DarkPortalSiege::NPC_WARFRAME_70 ?
                            SPELL_RAID_JUDGMENT_DAMAGE : vehicle->GetEntry() == DarkPortalSiege::NPC_WARFRAME_60 ?
                                SPELL_VANGUARD_JUDGMENT_DAMAGE : SPELL_JUDGMENT_DAMAGE, true);
                    }
                _previous = current;
                if (me->movespline->Finalized())
                {
                    me->DespawnOrUnsummon();
                    return;
                }
                _events.Repeat(100ms);
            }
    }

private:
    ObjectGuid _vehicle;
    Position _previous;
    EventMap _events;
    std::unordered_set<ObjectGuid> _hit;
};

class spell_lightforged_summon : public SpellScript
{
    PrepareSpellScript(spell_lightforged_summon);

    bool Validate(SpellInfo const*) override
    {
        return ValidateSpellInfo({ SPELL_JUDGMENT_BLAST, SPELL_PURIFYING_FLAME,
            SPELL_CRUSADER_LEAP, SPELL_VINDICATION, SPELL_SAFE_EXIT, SPELL_LIGHTFORGED_ARMOR,
            SPELL_RAID_JUDGMENT_BLAST, SPELL_RAID_JUDGMENT_DAMAGE, SPELL_RAID_PURIFYING_FLAME,
            SPELL_RAID_PURIFYING_DAMAGE, SPELL_RAID_CRUSADER_LEAP, SPELL_RAID_CRUSADER_IMPACT,
            SPELL_VANGUARD_JUDGMENT_BLAST, SPELL_VANGUARD_JUDGMENT_DAMAGE, SPELL_VANGUARD_PURIFYING_FLAME,
            SPELL_VANGUARD_PURIFYING_DAMAGE, SPELL_VANGUARD_CRUSADER_LEAP, SPELL_VANGUARD_CRUSADER_IMPACT });
    }

    SpellCastResult CheckCast()
    {
        Player* player = GetCaster()->ToPlayer();
        auto const config = GetSettings();
        if (!player || !config->enabled)
            return SPELL_FAILED_SPELL_UNAVAILABLE;
        if (!ZoneAllowed(player, *config))
            return SPELL_FAILED_INCORRECT_AREA;
        if (player->GetVehicle() || player->GetCharmGUID() || player->IsInFlight())
            return SPELL_FAILED_ALREADY_HAVE_CHARM;
        if (player->IsMounted())
            return SPELL_FAILED_NOT_ON_MOUNTED;
        return SPELL_CAST_OK;
    }

    void Summon(SpellEffIndex)
    {
        Player* player = GetCaster()->ToPlayer();
        if (!player)
            return;
        auto const config = GetSettings();
        TempSummonType const type = config->duration ? TEMPSUMMON_TIMED_DESPAWN : TEMPSUMMON_MANUAL_DESPAWN;
        if (TempSummon* vehicle = player->SummonCreature(NPC_LIGHTFORGED_WARFRAME, player->GetPosition(),
            type, config->duration, WARFRAME_VEHICLE_ID))
        {
            if (player->GetVehicleBase() != vehicle)
            {
                vehicle->DespawnOrUnsummon();
                return;
            }
            if (config->cooldown)
                player->AddSpellCooldown(SPELL_SUMMON_WARFRAME, 0,
                    GameTime::GetGameTime().count() + config->cooldown, true);
            else
                player->RemoveSpellCooldown(SPELL_SUMMON_WARFRAME, true);
        }
    }

    void Register() override
    {
        OnCheckCast += SpellCheckCastFn(spell_lightforged_summon::CheckCast);
        OnEffectHitTarget += SpellEffectFn(spell_lightforged_summon::Summon, EFFECT_0, SPELL_EFFECT_DUMMY);
    }
};

class spell_lightforged_judgment : public SpellScript
{
    PrepareSpellScript(spell_lightforged_judgment);

    bool Validate(SpellInfo const*) override
    {
        return ValidateSpellInfo({ SPELL_JUDGMENT_DAMAGE, SPELL_JUDGMENT_VISUAL });
    }

    SpellCastResult CheckCast()
    {
        return GetPilot(GetCaster()) && !GetCaster()->HasAura(SPELL_VINDICATION) ?
            SPELL_CAST_OK : SPELL_FAILED_CASTER_AURASTATE;
    }

    void Launch(SpellEffIndex)
    {
        Unit* caster = GetCaster();
        Position origin = caster->GetPosition();
        origin.RelocateOffset(Position(1.0f, 0.0f, 3.0f));
        caster->SummonCreature(NPC_JUDGMENT_BLAST, origin, TEMPSUMMON_TIMED_DESPAWN, 5500);
    }

    void Register() override
    {
        OnCheckCast += SpellCheckCastFn(spell_lightforged_judgment::CheckCast);
        OnEffectHitTarget += SpellEffectFn(spell_lightforged_judgment::Launch, EFFECT_0, SPELL_EFFECT_DUMMY);
    }
};

class spell_lightforged_leap : public SpellScript
{
    PrepareSpellScript(spell_lightforged_leap);

    bool Validate(SpellInfo const*) override
    {
        return ValidateSpellInfo({ SPELL_CRUSADER_IMPACT });
    }

    SpellCastResult CheckCast()
    {
        Unit* caster = GetCaster();
        WorldLocation const* destination = GetExplTargetDest();
        if (!GetPilot(caster) || !destination)
            return SPELL_FAILED_BAD_TARGETS;
        if (caster->HasUnitState(UNIT_STATE_ROOT | UNIT_STATE_STUNNED))
            return SPELL_FAILED_ROOTED;
        if (!caster->IsWithinLOS(destination->GetPositionX(), destination->GetPositionY(),
            destination->GetPositionZ()))
            return SPELL_FAILED_LINE_OF_SIGHT;
        PathGenerator path(caster);
        if (!path.CalculatePath(destination->GetPositionX(), destination->GetPositionY(),
            destination->GetPositionZ()) || path.GetPathType() & PATHFIND_NOPATH)
            return SPELL_FAILED_NOPATH;
        return SPELL_CAST_OK;
    }

    void BeginLeap()
    {
        if (Creature* vehicle = GetWarframe(GetCaster()))
            vehicle->AI()->SetData(DATA_BEGIN_LEAP, 0);
    }

    void Register() override
    {
        OnCheckCast += SpellCheckCastFn(spell_lightforged_leap::CheckCast);
        BeforeCast += SpellCastFn(spell_lightforged_leap::BeginLeap);
    }
};

class spell_lightforged_flame : public SpellScript
{
    PrepareSpellScript(spell_lightforged_flame);

    SpellCastResult CheckCast()
    {
        if (GetCaster()->isMoving())
            return SPELL_FAILED_MOVING;
        return GetPilot(GetCaster()) && !GetCaster()->HasAura(SPELL_VINDICATION) ?
            SPELL_CAST_OK : SPELL_FAILED_CASTER_AURASTATE;
    }

    void Register() override
    {
        OnCheckCast += SpellCheckCastFn(spell_lightforged_flame::CheckCast);
    }
};

class spell_lightforged_vindication : public SpellScript
{
    PrepareSpellScript(spell_lightforged_vindication);

    SpellCastResult CheckCast()
    {
        return GetPilot(GetCaster()) ? SPELL_CAST_OK : SPELL_FAILED_CASTER_AURASTATE;
    }

    void Register() override
    {
        OnCheckCast += SpellCheckCastFn(spell_lightforged_vindication::CheckCast);
    }
};

class spell_lightforged_damage : public SpellScript
{
    PrepareSpellScript(spell_lightforged_damage);

    bool Load() override
    {
        return GetWarframe(GetCaster());
    }

    bool Validate(SpellInfo const*) override
    {
        return ValidateSpellInfo({ SPELL_VANGUARD_JUDGMENT_DAMAGE, SPELL_RAID_JUDGMENT_DAMAGE,
            SPELL_VANGUARD_PURIFYING_DAMAGE, SPELL_RAID_PURIFYING_DAMAGE,
            SPELL_VANGUARD_CRUSADER_IMPACT, SPELL_RAID_CRUSADER_IMPACT });
    }

    void ScaleDamage(SpellEffIndex)
    {
        Player* pilot = GetPilot(GetCaster());
        if (!pilot)
            return;
        uint32 low = SPELL_VANGUARD_JUDGMENT_DAMAGE;
        uint32 high = SPELL_RAID_JUDGMENT_DAMAGE;
        if (m_scriptSpellId == SPELL_PURIFYING_DAMAGE || m_scriptSpellId == SPELL_RAID_PURIFYING_DAMAGE ||
            m_scriptSpellId == SPELL_VANGUARD_PURIFYING_DAMAGE)
        {
            low = SPELL_VANGUARD_PURIFYING_DAMAGE;
            high = SPELL_RAID_PURIFYING_DAMAGE;
        }
        else if (m_scriptSpellId == SPELL_CRUSADER_IMPACT || m_scriptSpellId == SPELL_RAID_CRUSADER_IMPACT ||
            m_scriptSpellId == SPELL_VANGUARD_CRUSADER_IMPACT)
        {
            low = SPELL_VANGUARD_CRUSADER_IMPACT;
            high = SPELL_RAID_CRUSADER_IMPACT;
        }
        SetEffectValue(int32(LightforgedWarframe::ScaleForLevel(
            sSpellMgr->GetSpellInfo(low)->Effects[EFFECT_0].CalcValue(),
            sSpellMgr->GetSpellInfo(high)->Effects[EFFECT_0].CalcValue(), pilot->GetLevel())));
    }

    void Filter(std::list<WorldObject*>& targets)
    {
        targets.remove_if([this](WorldObject* object)
        {
            Unit* target = object->ToUnit();
            return !ValidEnemy(GetCaster(), target) ||
                ((GetSpellInfo()->Id == SPELL_PURIFYING_DAMAGE ||
                    GetSpellInfo()->Id == SPELL_RAID_PURIFYING_DAMAGE ||
                    GetSpellInfo()->Id == SPELL_VANGUARD_PURIFYING_DAMAGE) &&
                    !GetCaster()->isInFront(target, PURIFYING_ARC));
        });
    }

    void Register() override
    {
        OnEffectLaunchTarget += SpellEffectFn(spell_lightforged_damage::ScaleDamage,
            EFFECT_0, SPELL_EFFECT_SCHOOL_DAMAGE);
        if (m_scriptSpellId == SPELL_CRUSADER_IMPACT || m_scriptSpellId == SPELL_RAID_CRUSADER_IMPACT ||
            m_scriptSpellId == SPELL_VANGUARD_CRUSADER_IMPACT)
            OnObjectAreaTargetSelect += SpellObjectAreaTargetSelectFn(spell_lightforged_damage::Filter,
                EFFECT_ALL, TARGET_UNIT_DEST_AREA_ENEMY);
        else if (m_scriptSpellId == SPELL_PURIFYING_DAMAGE || m_scriptSpellId == SPELL_RAID_PURIFYING_DAMAGE ||
            m_scriptSpellId == SPELL_VANGUARD_PURIFYING_DAMAGE)
            OnObjectAreaTargetSelect += SpellObjectAreaTargetSelectFn(spell_lightforged_damage::Filter,
                EFFECT_0, TARGET_UNIT_CONE_ENEMY_24);
    }
};

class lightforged_warframe_world : public WorldScript
{
public:
    lightforged_warframe_world() : WorldScript("lightforged_warframe_world", { WORLDHOOK_ON_AFTER_CONFIG_LOAD }) { }

    void OnAfterConfigLoad(bool) override
    {
        auto config = std::make_shared<WarframeSettings>();
        config->enabled = sConfigMgr->GetOption<bool>("LightforgedWarframe.Enable", true);
        config->freeFlight = sConfigMgr->GetOption<bool>("LightforgedWarframe.FreeFlight", false);
        config->duration = sConfigMgr->GetOption<uint32>("LightforgedWarframe.DurationMs", 45000);
        config->cooldown = sConfigMgr->GetOption<uint32>("LightforgedWarframe.CooldownSeconds", 600);
        config->health = std::max(1u, sConfigMgr->GetOption<uint32>("LightforgedWarframe.Health", 24500));
        config->healthAt60 = std::max(1u, sConfigMgr->GetOption<uint32>("LightforgedWarframe.HealthAt60", 14000));
        config->healthPerStamina = std::clamp(
            sConfigMgr->GetOption<float>("LightforgedWarframe.HealthPerStamina", 2.0f), 0.0f, 1000.0f);
        config->groundSpeed = std::clamp(sConfigMgr->GetOption<float>("LightforgedWarframe.GroundSpeed", 1.5f),
            0.1f, 10.0f);
        config->flightSpeed = std::clamp(sConfigMgr->GetOption<float>("LightforgedWarframe.FlightSpeed", 2.0f),
            0.1f, 10.0f);
        std::string zones = sConfigMgr->GetOption<std::string>("LightforgedWarframe.AllowedZones", "");
        std::replace(zones.begin(), zones.end(), ',', ' ');
        std::istringstream stream(zones);
        uint32 zone;
        while (stream >> zone)
            config->zones.insert(zone);
        std::atomic_store(&settings, std::shared_ptr<WarframeSettings const>(config));
        LOG_INFO("server.loading", "Lightforged Warframe: enabled={}, duration={}ms, cooldown={}s, free flight={}",
            config->enabled, config->duration, config->cooldown, config->freeFlight);
    }
};

class lightforged_warframe_player : public PlayerScript
{
public:
    lightforged_warframe_player() : PlayerScript("lightforged_warframe_player",
        { PLAYERHOOK_ON_BEFORE_LOGOUT, PLAYERHOOK_ON_BEFORE_TELEPORT }) { }

    void OnPlayerBeforeLogout(Player* player) override
    {
        Dismiss(player);
    }

    bool OnPlayerBeforeTeleport(Player* player, uint32, float, float, float, float, uint32, Unit*) override
    {
        Dismiss(player);
        return true;
    }
};

void AddSC_lightforged_warframe()
{
    RegisterCreatureAI(npc_lightforged_warframe);
    RegisterCreatureAI(npc_lightforged_judgment);
    RegisterSpellScript(spell_lightforged_summon);
    RegisterSpellScript(spell_lightforged_judgment);
    RegisterSpellScript(spell_lightforged_leap);
    RegisterSpellScript(spell_lightforged_flame);
    RegisterSpellScript(spell_lightforged_vindication);
    RegisterSpellScript(spell_lightforged_damage);
    new lightforged_warframe_world();
    new lightforged_warframe_player();
}
