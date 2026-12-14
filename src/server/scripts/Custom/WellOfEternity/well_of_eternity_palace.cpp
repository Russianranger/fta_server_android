#include "well_of_eternity_raid.h"
#include "botmgr.h"
#include "Creature.h"
#include "InstanceScript.h"
#include "Map.h"
#include "ObjectAccessor.h"
#include "Player.h"
#include "ScriptedCreature.h"
#include "SpellAuras.h"
#include "SpellDefines.h"
#include "SpellInfo.h"
#include "TemporarySummon.h"
#include "ThreatManager.h"

#include <algorithm>
#include <array>
#include <cmath>
#include <list>
#include <unordered_set>
#include <vector>

using namespace FTAWell;

namespace
{
    constexpr float PackRadius = 18.0f;
    constexpr float GuardLeash = 80.0f;
    constexpr float ShimmerRadius = 8.0f;
    constexpr float PerfumeRadius = 4.0f;
    constexpr float PerfumeRange = 40.0f;
    constexpr uint32 LullabyDuration = 15000;
    constexpr uint32 PiercingThornsChance = 20;
    constexpr int32 PiercingThornsDamage = 600;

    enum PalaceSpells : uint32
    {
        SPELL_HOLY_WEAPON_STRIKE = 20424,
        SPELL_SWEET_LULLABY = 12098,
        // Native Divine Storm 53385 -> SpellVisual 23384 -> casting kit 23552.
        SPELL_VISUAL_KIT_SHIMMERING_STRIKE = 23552
    };

    enum PalaceEvents : uint32
    {
        EVENT_QUEENS_BLADE = 1,
        EVENT_SHIMMERING_STRIKE,
        EVENT_FIREBALL,
        EVENT_CHOKING_PERFUME,
        EVENT_SWEET_LULLABY,
        EVENT_PIERCING_THORNS,
        EVENT_REFLECTION_OWNER_CHECK
    };

    std::array<uint32, 3> const GuardEntries =
    {{NPC_ETERNAL_CHAMPION, NPC_ENCHANTED_HIGHMISTRESS, NPC_ROYAL_HANDMAIDEN}};

    bool IsLocalLiving(Creature const& source, Unit const* target)
    {
        return target && target->IsInWorld() && target->IsAlive() &&
            target->FindMap() == source.FindMap() && source.InSamePhase(target);
    }

    std::vector<Unit*> GuardTargets(Creature& source, float range)
    {
        std::vector<Unit*> targets;
        std::unordered_set<ObjectGuid> seen;
        auto append = [&](Unit* target)
        {
            if (IsLocalLiving(source, target) && source.IsWithinDistInMap(target, range) &&
                source.IsHostileTo(target) && source.IsWithinLOSInMap(target) &&
                source.GetThreatMgr().IsThreatenedBy(target) && seen.insert(target->GetGUID()).second)
                targets.push_back(target);
        };
        if (!source.IsInWorld() || !source.FindMap())
            return targets;
        for (auto const& ref : source.FindMap()->GetPlayers())
        {
            Player* player = ref.GetSource();
            if (!IsLocalLiving(source, player) || player->IsGameMaster() || player->IsBeingTeleported())
                continue;
            append(player);
            if (player->HaveBot())
                for (auto const& [guid, bot] : *player->GetBotMgr()->GetBotMap())
                    append(bot);
        }
        return targets;
    }

    Unit* RandomGuardTarget(Creature& source, float range, bool preferNonVictim = false)
    {
        std::vector<Unit*> targets = GuardTargets(source, range);
        if (preferNonVictim && targets.size() > 1)
            std::erase(targets, source.GetVictim());
        return targets.empty() ? nullptr : targets[urand(0, uint32(targets.size() - 1))];
    }

    void EngagePack(Creature& source, Unit* target)
    {
        if (!IsLocalLiving(source, target))
            return;
        Position const& home = source.GetHomePosition();
        float range = PackRadius + source.GetExactDist2d(&home);
        std::list<Creature*> nearby;
        for (uint32 entry : GuardEntries)
            source.GetCreatureListWithEntryInGrid(nearby, entry, range);
        for (Creature* guard : nearby)
            if (guard != &source && IsLocalLiving(source, guard) && !guard->IsInCombat() && guard->IsAIEnabled &&
                home.GetExactDist2d(&guard->GetHomePosition()) <= PackRadius &&
                std::abs(home.GetPositionZ() - guard->GetHomePosition().GetPositionZ()) <= 5.0f)
                guard->AI()->AttackStart(target);
    }

    void HolyWeaponStrike(Creature& source, Unit* target, int32 percent)
    {
        if (!IsLocalLiving(source, target))
            return;
        CustomSpellValues values;
        values.AddSpellMod(SPELLVALUE_BASE_POINT0, percent);
        // Seal of Command has a stock cleave. The AI selects every intended target explicitly.
        values.AddSpellMod(SPELLVALUE_MAX_TARGETS, 1);
        source.CastCustomSpell(SPELL_HOLY_WEAPON_STRIKE, values, target,
            TriggerCastFlags(TRIGGERED_FULL_MASK | TRIGGERED_IGNORE_EQUIPPED_ITEM_REQUIREMENT));
    }

    struct PalaceGuardAI : ScriptedAI
    {
        explicit PalaceGuardAI(Creature* creature) : ScriptedAI(creature) { }

        void Reset() override
        {
            _events.Reset();
            _rejectedPull = false;
        }
        void JustDied(Unit* /*killer*/) override { _events.Reset(); }

        bool CanEngage() const
        {
            if (InstanceScript* instance = me->GetInstanceScript())
                return instance->GetBossState(BOSS_PEROTHARN) == DONE;
            return true;
        }

        bool CanStartAttack(Unit const* target) const
        {
            return CanEngage() && IsLocalLiving(*me, target) && me->IsValidAttackTarget(target);
        }

        void AttackStart(Unit* target) override
        {
            if (CanStartAttack(target))
                ScriptedAI::AttackStart(target);
        }

        void DamageTaken(Unit* attacker, uint32& damage, DamageEffectType type,
            SpellSchoolMask school) override
        {
            if (!CanEngage())
                damage = 0;
            else
                ScriptedAI::DamageTaken(attacker, damage, type, school);
        }

        bool BeginPull(Unit* target)
        {
            if (!CanEngage())
            {
                _rejectedPull = true;
                return false;
            }
            EngagePack(*me, target);
            return true;
        }

        bool UpdateGuard(uint32 diff)
        {
            if (_rejectedPull || !CanEngage())
            {
                // Incoming damage can engage a guard without AttackStart. Defer its reset until
                // this tick, so the initiating attack cannot replace its return-home movement.
                // Retain a rejected pull even if Peroth'arn finishes before this update.
                if (_rejectedPull || me->IsEngaged() || me->IsInCombat())
                    EnterEvadeMode(EVADE_REASON_SEQUENCE_BREAK);
                return false;
            }
            if (!UpdateVictim())
                return false;
            Position const& home = me->GetHomePosition();
            if (me->GetExactDist2d(&home) > GuardLeash ||
                std::abs(me->GetPositionZ() - home.GetPositionZ()) > 15.0f)
            {
                EnterEvadeMode(EVADE_REASON_BOUNDARY);
                return false;
            }
            _events.Update(diff);
            return !me->HasUnitState(UNIT_STATE_CASTING);
        }

        EventMap _events;
        bool _rejectedPull = false;
    };

    struct npc_fta_eternal_champion : PalaceGuardAI
    {
        explicit npc_fta_eternal_champion(Creature* creature) : PalaceGuardAI(creature) { }

        void JustEngagedWith(Unit* target) override
        {
            if (!BeginPull(target))
                return;
            _events.ScheduleEvent(EVENT_QUEENS_BLADE, 4s);
            _events.ScheduleEvent(EVENT_SHIMMERING_STRIKE, 8s);
        }

        void UpdateAI(uint32 diff) override
        {
            if (!UpdateGuard(diff))
                return;
            while (uint32 event = _events.ExecuteEvent())
            {
                switch (event)
                {
                    case EVENT_QUEENS_BLADE:
                        if (me->IsWithinMeleeRange(me->GetVictim()))
                            HolyWeaponStrike(*me, me->GetVictim(), 75);
                        _events.ScheduleEvent(EVENT_QUEENS_BLADE, Milliseconds(urand(6000, 9000)));
                        break;
                    case EVENT_SHIMMERING_STRIKE:
                    {
                        me->SendPlaySpellVisual(SPELL_VISUAL_KIT_SHIMMERING_STRIKE);
                        std::vector<Unit*> targets = GuardTargets(*me, ShimmerRadius);
                        std::sort(targets.begin(), targets.end(), [&](Unit* left, Unit* right)
                        {
                            return me->GetExactDist2d(left) < me->GetExactDist2d(right);
                        });
                        if (targets.size() > 5)
                            targets.resize(5);
                        for (Unit* target : targets)
                            HolyWeaponStrike(*me, target, 20);
                        _events.ScheduleEvent(EVENT_SHIMMERING_STRIKE, Milliseconds(urand(10000, 14000)));
                        break;
                    }
                    default:
                        break;
                }
            }
            DoMeleeAttackIfReady();
        }
    };

    struct npc_fta_enchanted_highmistress : PalaceGuardAI
    {
        explicit npc_fta_enchanted_highmistress(Creature* creature) : PalaceGuardAI(creature), _summons(creature) { }

        void Reset() override
        {
            _summons.DespawnAll();
            PalaceGuardAI::Reset();
        }

        void EnterEvadeMode(EvadeReason why = EVADE_REASON_OTHER) override
        {
            _summons.DespawnAll();
            ScriptedAI::EnterEvadeMode(why);
        }

        void JustDied(Unit* killer) override
        {
            _summons.DespawnAll();
            PalaceGuardAI::JustDied(killer);
        }

        void AttackStart(Unit* target) override
        {
            if (CanStartAttack(target))
                AttackStartCaster(target, 25.0f);
        }

        void JustEngagedWith(Unit* target) override
        {
            if (!BeginPull(target))
                return;
            Position position = me->GetFirstCollisionPosition(3.0f, 1.57079632679f);
            if (Creature* reflection = me->SummonCreature(NPC_ENCHANTED_REFLECTION, position,
                TEMPSUMMON_MANUAL_DESPAWN))
                if (reflection->IsAIEnabled)
                    reflection->AI()->AttackStart(target);
            _events.ScheduleEvent(EVENT_FIREBALL, 1s);
        }

        void JustSummoned(Creature* summon) override { _summons.Summon(summon); }
        void SummonedCreatureDespawn(Creature* summon) override { _summons.Despawn(summon); }

        void UpdateAI(uint32 diff) override
        {
            if (!UpdateGuard(diff))
                return;
            while (uint32 event = _events.ExecuteEvent())
            {
                if (event == EVENT_FIREBALL)
                {
                    if (Unit* target = RandomGuardTarget(*me, 40.0f))
                    {
                        int32 damage = 1700;
                        me->CastCustomSpell(target, SPELL_MAGUS_FIREBALL, &damage, nullptr, nullptr, false);
                    }
                    _events.ScheduleEvent(EVENT_FIREBALL, Milliseconds(urand(3500, 5000)));
                }
                if (me->HasUnitState(UNIT_STATE_CASTING))
                    break;
            }
            if (!me->HasUnitState(UNIT_STATE_CASTING))
                DoMeleeAttackIfReady();
        }

        SummonList _summons;
    };

    struct npc_fta_royal_handmaiden : PalaceGuardAI
    {
        explicit npc_fta_royal_handmaiden(Creature* creature) : PalaceGuardAI(creature) { }

        void Reset() override
        {
            ClearLullaby();
            _pendingThorns.clear();
            PalaceGuardAI::Reset();
        }

        void EnterEvadeMode(EvadeReason why = EVADE_REASON_OTHER) override
        {
            ClearLullaby();
            ScriptedAI::EnterEvadeMode(why);
        }

        void JustDied(Unit* killer) override
        {
            ClearLullaby();
            _pendingThorns.clear();
            PalaceGuardAI::JustDied(killer);
        }

        void JustEngagedWith(Unit* target) override
        {
            if (!BeginPull(target))
                return;
            _events.ScheduleEvent(EVENT_CHOKING_PERFUME, 4s);
            _events.ScheduleEvent(EVENT_SWEET_LULLABY, 35s);
        }

        void DamageDealt(Unit* victim, uint32& damage, DamageEffectType type,
            SpellSchoolMask school) override
        {
            if (damage && type == DIRECT_DAMAGE && school == SPELL_SCHOOL_MASK_NORMAL)
                TryPiercingThorns(victim);
        }

        void SpellHitTarget(Unit* target, SpellInfo const* spell) override
        {
            if (spell->Id != SPELL_SWEET_LULLABY || !IsLocalLiving(*me, target))
                return;
            if (Aura* aura = target->GetAura(SPELL_SWEET_LULLABY, me->GetGUID()))
            {
                aura->SetMaxDuration(LullabyDuration);
                aura->SetDuration(LullabyDuration);
                _sleeping.insert(target->GetGUID());
            }
        }

        void UpdateAI(uint32 diff) override
        {
            if (!UpdateGuard(diff))
                return;
            while (uint32 event = _events.ExecuteEvent())
            {
                switch (event)
                {
                    case EVENT_CHOKING_PERFUME:
                        if (Unit* victim = RandomGuardTarget(*me, PerfumeRange))
                        {
                            Position impact = victim->GetPosition();
                            me->HandleEmoteCommand(EMOTE_ONESHOT_SPELL_CAST_OMNI);
                            for (Unit* target : GuardTargets(*me, PerfumeRange + PerfumeRadius))
                                if (target->GetExactDist2d(&impact) <= PerfumeRadius &&
                                    std::abs(target->GetPositionZ() - impact.GetPositionZ()) <= 5.0f &&
                                    me->CastCustomSpell(SPELL_NATURE_IMPACT, SPELLVALUE_BASE_POINT0, 1200, target,
                                        true) == SPELL_CAST_OK)
                                    TryPiercingThorns(target);
                        }
                        _events.ScheduleEvent(EVENT_CHOKING_PERFUME, Milliseconds(urand(5000, 8000)));
                        break;
                    case EVENT_SWEET_LULLABY:
                        if (Unit* target = RandomGuardTarget(*me, 30.0f, true))
                            DoCast(target, SPELL_SWEET_LULLABY);
                        _events.ScheduleEvent(EVENT_SWEET_LULLABY, Milliseconds(urand(35000, 45000)));
                        break;
                    case EVENT_PIERCING_THORNS:
                    {
                        std::vector<ObjectGuid> targets;
                        targets.swap(_pendingThorns);
                        for (ObjectGuid guid : targets)
                            if (Unit* target = ObjectAccessor::GetUnit(*me, guid))
                                if (IsLocalLiving(*me, target))
                                    me->CastCustomSpell(SPELL_NATURE_IMPACT, SPELLVALUE_BASE_POINT0,
                                        PiercingThornsDamage, target, true);
                        break;
                    }
                    default:
                        break;
                }
                if (me->HasUnitState(UNIT_STATE_CASTING))
                    break;
            }
            if (!me->HasUnitState(UNIT_STATE_CASTING))
                DoMeleeAttackIfReady();
        }

        void TryPiercingThorns(Unit* target)
        {
            if (IsLocalLiving(*me, target) && roll_chance_i(PiercingThornsChance))
            {
                // DamageDealt runs before the melee hit changes health. Resolve the nature rider
                // afterwards, avoiding a nested lethal hit inside the core's damage operation.
                _pendingThorns.push_back(target->GetGUID());
                _events.RescheduleEvent(EVENT_PIERCING_THORNS, 1ms);
            }
        }

        void ClearLullaby()
        {
            if (me->IsInWorld() && me->FindMap())
                for (ObjectGuid guid : _sleeping)
                    if (Unit* target = ObjectAccessor::GetUnit(*me, guid))
                        if (target->IsInWorld() && target->FindMap() == me->FindMap())
                            target->RemoveAurasDueToSpell(SPELL_SWEET_LULLABY, me->GetGUID());
            _sleeping.clear();
        }

        std::unordered_set<ObjectGuid> _sleeping;
        std::vector<ObjectGuid> _pendingThorns;
    };

    struct npc_fta_enchanted_reflection : ScriptedAI
    {
        explicit npc_fta_enchanted_reflection(Creature* creature) : ScriptedAI(creature) { }

        void Reset() override
        {
            _events.Reset();
            _events.ScheduleEvent(EVENT_REFLECTION_OWNER_CHECK, 1s);
        }

        void IsSummonedBy(WorldObject* summoner) override
        {
            Creature* owner = summoner ? summoner->ToCreature() : nullptr;
            if (!owner || owner->GetEntry() != NPC_ENCHANTED_HIGHMISTRESS)
            {
                me->DespawnOrUnsummon();
                return;
            }
            _owner = owner->GetGUID();
            me->SetDisplayId(owner->GetDisplayId());
            me->SetObjectScale(owner->GetObjectScale());
            for (uint32 slot = 0; slot < 3; ++slot)
                me->SetVirtualItem(slot, owner->GetVirtualItemId(slot));
        }

        void AttackStart(Unit* target) override { AttackStartCaster(target, 20.0f); }
        void EnterEvadeMode(EvadeReason /*why*/ = EVADE_REASON_OTHER) override { me->DespawnOrUnsummon(); }
        void JustDied(Unit* /*killer*/) override { me->DespawnOrUnsummon(2s); }

        void JustEngagedWith(Unit* /*target*/) override
        {
            _events.ScheduleEvent(EVENT_FIREBALL, 2s);
        }

        void UpdateAI(uint32 diff) override
        {
            _events.Update(diff);
            while (uint32 event = _events.ExecuteEvent())
            {
                if (event == EVENT_REFLECTION_OWNER_CHECK)
                {
                    Creature* owner = ObjectAccessor::GetCreature(*me, _owner);
                    if (!IsLocalLiving(*me, owner) || !owner->IsInCombat())
                    {
                        me->DespawnOrUnsummon();
                        return;
                    }
                    _events.ScheduleEvent(EVENT_REFLECTION_OWNER_CHECK, 1s);
                }
                else if (event == EVENT_FIREBALL)
                {
                    if (me->HasUnitState(UNIT_STATE_CASTING))
                        _events.ScheduleEvent(EVENT_FIREBALL, 250ms);
                    else
                    {
                        if (Unit* target = RandomGuardTarget(*me, 40.0f))
                        {
                            int32 damage = 1000;
                            me->CastCustomSpell(target, SPELL_MAGUS_FIREBALL, &damage, nullptr, nullptr, false);
                        }
                        _events.ScheduleEvent(EVENT_FIREBALL, Milliseconds(urand(4000, 5500)));
                    }
                }
            }
            if (UpdateVictim() && !me->HasUnitState(UNIT_STATE_CASTING))
                DoMeleeAttackIfReady();
        }

        EventMap _events;
        ObjectGuid _owner;
    };
}

void AddSC_fta_well_of_eternity_palace()
{
    RegisterCreatureAI(npc_fta_eternal_champion);
    RegisterCreatureAI(npc_fta_enchanted_highmistress);
    RegisterCreatureAI(npc_fta_royal_handmaiden);
    RegisterCreatureAI(npc_fta_enchanted_reflection);
}
