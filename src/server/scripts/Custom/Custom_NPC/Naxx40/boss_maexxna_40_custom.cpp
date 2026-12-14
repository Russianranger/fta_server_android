/*
 * This file is part of the AzerothCore Project. See AUTHORS file for Copyright information
 *
 * This program is free software; you can redistribute it and/or modify it
 * under the terms of the GNU Affero General Public License as published by the
 * Free Software Foundation; either version 3 of the License, or (at your
 * option) any later version.
 *
 * This program is distributed in the hope that it will be useful, but WITHOUT
 * ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or
 * FITNESS FOR A PARTICULAR PURPOSE. See the GNU Affero General Public License for
 * more details.
 *
 * You should have received a copy of the GNU General Public License along
 * with this program. If not, see <http://www.gnu.org/licenses/>.
 */

#include "CreatureScript.h"
#include "PassiveAI.h"
#include "Player.h"
#include "ScriptedCreature.h"
#include "SpellAuraEffects.h"
#include "SpellScript.h"
#include "SpellScriptLoader.h"
#include "../../modules/mod-individual-progression/src/naxx40Scripts/naxxramas.h"

#include "CellImpl.h"
#include "GridNotifiers.h"
#include "Containers.h"

#include <string>

namespace DBMFTABotCallouts
{
    Creature* AsNPCBotCreature(Unit* unit);
    uint32 GetCooldownMs();
    void AnnounceCustomForModule(Creature* bot, uint32 spellId, char const* moduleFolder, char const* moduleId, std::string const& message, uint32 cooldownMs = 5000);
}

enum Spells
{
    SPELL_WEB_SPRAY_10 = 29484,
    SPELL_WEB_SPRAY_25 = 54125,
    SPELL_POISON_SHOCK_10 = 28741,
    SPELL_POISON_SHOCK_25 = 54122,
    SPELL_NECROTIC_POISON_10 = 54121,
    SPELL_NECROTIC_POISON_25 = 28776,
    SPELL_FRENZY_10 = 54123,
    SPELL_FRENZY_25 = 54124,
    SPELL_WEB_WRAP_STUN = 28622,
    SPELL_WEB_WRAP_SUMMON = 28627,
    SPELL_WEB_WRAP_KILL_WEBS = 52512,
    SPELL_WEB_WRAP_PACIFY_5 = 28618 // 5 seconds pacify silence
};

enum Events
{
    EVENT_WEB_SPRAY = 1,
    EVENT_POISON_SHOCK = 2,
    EVENT_NECROTIC_POISON = 3,
    EVENT_WEB_WRAP = 4,
    EVENT_HEALTH_CHECK = 5,
    EVENT_SUMMON_SPIDERLINGS = 6,
    EVENT_WEB_WRAP_APPLY_STUN = 7
};

enum Emotes
{
    EMOTE_SPIDERS = 0,
    EMOTE_WEB_WRAP = 1,
    EMOTE_WEB_SPRAY = 2
};

enum Misc
{
    // NPC_WEB_WRAP                        = 16486,
    // NPC_MAEXXNA_SPIDERLING              = 17055
};

const Position PosWrap[7] =
{
    {3496.615f,  -3834.182f,  320.7863f},
    {3509.108f,  -3833.922f,  320.4750f},
    {3523.644f,  -3838.309f,  320.5775f},
    {3538.152f,  -3846.353f,  320.5188f},
    {3546.219f,  -3856.167f,  320.9324f},
    {3555.135f,  -3869.507f,  320.8307f},
    {3560.282f,  -3886.143f,  321.2827f}
};

struct WebTargetSelector
{
    WebTargetSelector(Unit* maexxna) : _maexxna(maexxna) {}

    bool operator()(Unit const* target) const
    {
        if (!target || !target->IsAlive())
            return false;

        // Accept players OR creatures marked as NPCBots
        bool isPlayer = target->GetTypeId() == TYPEID_PLAYER;
        bool isNpcBot = (target->GetTypeId() == TYPEID_UNIT) && target->ToCreature() && target->ToCreature()->IsNPCBot();
        if (!isPlayer && !isNpcBot)
            return false;

        // Never target the current tank
        if (_maexxna->GetVictim() == target)
            return false;

        // Never target units already webbed
        if (target->HasAura(SPELL_WEB_WRAP_STUN))
            return false;

        // Must be a valid hostile target
        if (!_maexxna->IsValidAttackTarget(target))
            return false;

        return true;
    }

private:
    Unit const* _maexxna;
};

class boss_maexxna_40 : public CreatureScript
{
public:
    boss_maexxna_40() : CreatureScript("boss_maexxna_40") {}

    CreatureAI* GetAI(Creature* pCreature) const override
    {
        return GetNaxxramasAI<boss_maexxna_40AI>(pCreature);
    }

    struct boss_maexxna_40AI : public BossAI
    {
        explicit boss_maexxna_40AI(Creature* c) : BossAI(c, BOSS_MAEXXNA), summons(me) {}

        EventMap events;
        SummonList summons;

        GuidList wraps;

        bool IsInRoom()
        {
            if (me->GetExactDist(3486.6f, -3890.6f, 291.8f) > 100.0f)
            {
                EnterEvadeMode();
                return false;
            }
            return true;
        }

        void Reset() override
        {
            BossAI::Reset();
            events.Reset();
            summons.DespawnAll();
        }

        void JustEngagedWith(Unit* who) override
        {
            BossAI::JustEngagedWith(who);
            me->SetInCombatWithZone();
            events.ScheduleEvent(EVENT_WEB_WRAP, 20s);
            events.ScheduleEvent(EVENT_WEB_SPRAY, 40s);
            events.ScheduleEvent(EVENT_POISON_SHOCK, 10s);
            events.ScheduleEvent(EVENT_NECROTIC_POISON, 5s);
            events.ScheduleEvent(EVENT_HEALTH_CHECK, 1s);
            events.ScheduleEvent(EVENT_SUMMON_SPIDERLINGS, 30s);
        }

        void JustSummoned(Creature* cr) override
        {
            if (cr->GetEntry() == NPC_MAEXXNA_SPIDERLING_40)
            {
                cr->SetInCombatWithZone();
                // Select a random hostile PLAYER or NPCBOT
                if (Unit* target = SelectRandomHostilePlayerOrBot(60.0f))
                    cr->AI()->AttackStart(target);
            }
            summons.Summon(cr);
        }

        void KilledUnit(Unit* who) override
        {
            if (who->IsPlayer())
                instance->StorePersistentData(PERSISTENT_DATA_IMMORTAL_FAIL, 1);
        }

        void JustDied(Unit* killer) override
        {
            BossAI::JustDied(killer);
        }

        // ---- NEW: unified launch helper (players: KnockbackFrom, bots: MoveJump) -----------------
        void LaunchToWrap(Unit* target, Position const& dest)
        {
            if (!target)
                return;

            // Compute planar distance and choose speed profile (same as before)
            float dx = dest.GetPositionX() - target->GetPositionX();
            float dy = dest.GetPositionY() - target->GetPositionY();
            float distXY = std::hypotf(dx, dy);

            float horizontalSpeed = distXY / 1.5f;
            float verticalSpeed = 28.0f;
            if (distXY <= 10.0f)      verticalSpeed = 12.0f;
            else if (distXY <= 20.0f) verticalSpeed = 16.0f;
            else if (distXY <= 30.0f) verticalSpeed = 20.0f;
            else if (distXY <= 40.0f) verticalSpeed = 24.0f;

            Position land = dest;
            // Snap landing Z to ground to avoid hovering
            float lx = land.GetPositionX();
            float ly = land.GetPositionY();
            float lz = land.GetPositionZ();
            if (!target->CanFly())
                target->UpdateAllowedPositionZ(lx, ly, lz);
            land.Relocate(lx, ly, lz, 0.0f);

            // If it's an NPCBot (creature), prefer MoveJump directly to the destination.
            if (Creature* c = target->ToCreature())
            {
                if (c->IsNPCBot())
                {
                    // Reduce interference from current movement generators
                    c->GetMotionMaster()->Clear(false);
                    c->GetMotionMaster()->MoveJump(land, horizontalSpeed, verticalSpeed);
                    return;
                }
            }

            // Players (and non-bot units): use radial knockback FROM the destination point.
            // IMPORTANT: speed must be POSITIVE; engine computes opposite direction automatically.
            target->KnockbackFrom(land.GetPositionX(), land.GetPositionY(), horizontalSpeed, verticalSpeed);
        }
        // ------------------------------------------------------------------------------------------

        void DoCastWebWrap()
        {
            std::list<Unit*> candidates;
            SelectTargetList(candidates, RAID_MODE(1, 2, 2, 2), SelectTargetMethod::Random, 0, WebTargetSelector(me));

            std::vector<uint32> positions{ 0, 1, 2, 3, 4, 5, 6 };
            Acore::Containers::RandomShuffle(positions);

            if (candidates.empty())
                return;

            for (int i = 0; i < RAID_MODE(1, 2, 2, 2); i++)
            {
                if (candidates.empty())
                    break;
                const Position& randomPos = PosWrap[positions[i]];

                auto itr = candidates.begin();
                if (candidates.size() > 1)
                    std::advance(itr, urand(0, candidates.size() - 1));

                Unit* target = *itr;
                candidates.erase(itr);

                // Launch (players: knockback; bots: jump) then apply brief pacify
                LaunchToWrap(target, randomPos);
                me->CastSpell(target, SPELL_WEB_WRAP_PACIFY_5, true); // pacify silence for 5 seconds

                wraps.push_back(target->GetGUID());
            }
            events.ScheduleEvent(EVENT_WEB_WRAP_APPLY_STUN, 2s);
        }

        void UpdateAI(uint32 diff) override
        {
            if (!IsInRoom())
                return;

            if (!UpdateVictim())
                return;

            events.Update(diff);
            if (me->HasUnitState(UNIT_STATE_CASTING))
                return;

            switch (events.ExecuteEvent())
            {
            case EVENT_WEB_SPRAY:
                Talk(EMOTE_WEB_SPRAY);
                me->CastSpell(me, RAID_MODE(SPELL_WEB_SPRAY_10, SPELL_WEB_SPRAY_25, SPELL_WEB_SPRAY_10, SPELL_WEB_SPRAY_25), true);
                events.Repeat(40s);
                break;
            case EVENT_POISON_SHOCK:
                me->CastSpell(me->GetVictim(), RAID_MODE(SPELL_POISON_SHOCK_10, SPELL_POISON_SHOCK_25, SPELL_POISON_SHOCK_10, SPELL_POISON_SHOCK_25), false);
                events.Repeat(10s);
                break;
            case EVENT_NECROTIC_POISON:
                me->CastSpell(me->GetVictim(), RAID_MODE(SPELL_NECROTIC_POISON_10, SPELL_NECROTIC_POISON_25, SPELL_NECROTIC_POISON_10, SPELL_NECROTIC_POISON_25), false);
                events.Repeat(30s);
                break;
            case EVENT_SUMMON_SPIDERLINGS:
                Talk(EMOTE_SPIDERS);
                for (uint8 i = 0; i < 8; ++i)
                    me->SummonCreature(NPC_MAEXXNA_SPIDERLING_40, me->GetPositionX(), me->GetPositionY(), me->GetPositionZ(), me->GetOrientation());
                events.Repeat(40s);
                break;
            case EVENT_HEALTH_CHECK:
                if (me->GetHealthPct() < 30)
                {
                    me->CastSpell(me, RAID_MODE(SPELL_FRENZY_10, SPELL_FRENZY_25, SPELL_FRENZY_10, SPELL_FRENZY_25), true);
                    break;
                }
                events.Repeat(1s);
                break;
            case EVENT_WEB_WRAP:
                Talk(EMOTE_WEB_WRAP);
                DoCastWebWrap();
                events.Repeat(40s);
                break;
            case EVENT_WEB_WRAP_APPLY_STUN:
            {
                // Apply stun to any stored Unit (players OR NPCBots)
                for (auto& guid : wraps)
                    if (Unit* u = ObjectAccessor::GetUnit(*me, guid))
                    {
                        u->CastSpell(u, SPELL_WEB_WRAP_STUN, true);
                        if (Creature* bot = DBMFTABotCallouts::AsNPCBotCreature(u))
                            DBMFTABotCallouts::AnnounceCustomForModule(bot, SPELL_WEB_WRAP_STUN, "DBM-VanillaNaxx", "Maexxna-Vanilla", "Web Wrap on me!", DBMFTABotCallouts::GetCooldownMs());
                    }

                wraps.clear();
                break;
            }
            }
            DoMeleeAttackIfReady();
        }

    private:
        // === Helper: select a random hostile Player OR NPCBot in range ===
        Unit* SelectRandomHostilePlayerOrBot(float range)
        {
            std::list<Unit*> targets;
            Acore::AnyUnitInObjectRangeCheck check(me, range);
            Acore::UnitListSearcher<Acore::AnyUnitInObjectRangeCheck> searcher(me, targets, check);
            Cell::VisitObjects(me, searcher, range);

            targets.remove_if([this](Unit* unit) -> bool
                {
                    if (!unit || !unit->IsAlive())
                        return true;

                    bool isPlayer = unit->GetTypeId() == TYPEID_PLAYER;
                    bool isNpcBot = (unit->GetTypeId() == TYPEID_UNIT) && unit->ToCreature() && unit->ToCreature()->IsNPCBot();
                    if (!isPlayer && !isNpcBot)
                        return true;

                    if (!me->IsValidAttackTarget(unit))
                        return true;

                    return false;
                });

            if (targets.empty())
                return nullptr;

            return Acore::Containers::SelectRandomContainerElement(targets);
        }
    };
};

class boss_maexxna_webwrap_40 : public CreatureScript
{
public:
    boss_maexxna_webwrap_40() : CreatureScript("boss_maexxna_webwrap_40") {}

    CreatureAI* GetAI(Creature* pCreature) const override
    {
        return GetNaxxramasAI<boss_maexxna_webwrap_40AI>(pCreature);
    }

    struct boss_maexxna_webwrap_40AI : public NullCreatureAI
    {
        explicit boss_maexxna_webwrap_40AI(Creature* c) : NullCreatureAI(c) {}

        ObjectGuid victimGUID;

        void IsSummonedBy(WorldObject* summoner) override
        {
            if (!summoner)
                return;
            victimGUID = summoner->GetGUID();
        }

        void JustDied(Unit* /*killer*/) override
        {
            if (victimGUID)
            {
                if (Unit* victim = ObjectAccessor::GetUnit(*me, victimGUID))
                {
                    if (victim->IsAlive())
                    {
                        victim->RemoveAurasDueToSpell(SPELL_WEB_WRAP_STUN);
                        victim->RemoveAurasDueToSpell(SPELL_WEB_WRAP_SUMMON_40);
                    }
                }
            }
        }

        void UpdateAI(uint32 /*diff*/) override
        {
            if (victimGUID)
            {
                if (Unit* victim = ObjectAccessor::GetUnit(*me, victimGUID))
                {
                    if (!victim->IsAlive())
                        me->CastSpell(me, SPELL_WEB_WRAP_KILL_WEBS, true);
                }
            }
        }
    };
};

class spell_web_wrap_damage : public AuraScript
{
public:
    PrepareAuraScript(spell_web_wrap_damage);

    bool Validate(SpellInfo const* /*spellInfo*/) override
    {
        return ValidateSpellInfo({ SPELL_WEB_WRAP_SUMMON_40 });
    }

    void OnPeriodic(AuraEffect const* aurEff)
    {
        if (GetCaster() && GetCaster()->GetMap() && GetCaster()->GetMap()->GetDifficulty() == RAID_DIFFICULTY_10MAN_HEROIC)
        {
            AuraEffect* eff = const_cast<AuraEffect*>(aurEff);
            eff->SetAmount(static_cast<int32>(urand(657, 843)));
        }
        if (aurEff->GetTickNumber() == 2)
        {
            if (GetCaster()->GetMap()->GetDifficulty() == RAID_DIFFICULTY_10MAN_HEROIC)
                GetTarget()->CastSpell(GetTarget(), SPELL_WEB_WRAP_SUMMON_40, true);
            else
                GetTarget()->CastSpell(GetTarget(), SPELL_WEB_WRAP_SUMMON, true);
        }
    }

    void Register() override
    {
        OnEffectPeriodic += AuraEffectPeriodicFn(spell_web_wrap_damage::OnPeriodic, EFFECT_1, SPELL_AURA_PERIODIC_DAMAGE);
    }
};

void AddSC_boss_custom_maexxna_40()
{
    new boss_maexxna_40();
    new boss_maexxna_webwrap_40();
    RegisterSpellScript(spell_web_wrap_damage);
}
