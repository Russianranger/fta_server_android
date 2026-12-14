/*
 * This file is part of the AzerothCore Project. See AUTHORS file for Copyright information
 *
 * This program is free software; you can redistribute it and/or modify
 * it under the terms of the GNU General Public License as published by
 * the Free Software Foundation; either version 2 of the License, or
 * (at your option) any later version.
 *
 * This program is distributed in the hope that it will be useful, but WITHOUT
 * ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or
 * FITNESS FOR A PARTICULAR PURPOSE. See the GNU General Public License for
 * more details.
 *
 * You should have received a copy of the GNU General Public License along
 * with this program. If not, see <http://www.gnu.org/licenses/>.
 */

#include "AreaTriggerScript.h"
#include "CreatureScript.h"
#include "Player.h"
#include "ScriptedCreature.h"
#include "SpellScript.h"
#include "SpellScriptLoader.h"
#include "ThreatManager.h"
#include "temple_of_ahnqiraj.h"
#include "Config.h"
#include <cmath>

 // NPCBots (module)
#include "bot_ai.h"
#include "botmgr.h" // Player::GetBotMgr(), BotMgr::GetBotMap()

enum Spells
{
    // Both
    SPELL_TWIN_EMPATHY = 1177,
    SPELL_TWIN_TELEPORT_1 = 800,
    SPELL_TWIN_TELEPORT_VISUAL = 26638,
    SPELL_HEAL_BROTHER = 7393,
    SPELL_TWIN_ENRAGE = 300284,

    // Vek'lor
    SPELL_SHADOW_BOLT = 26006,
    SPELL_BLIZZARD = 26607,
    SPELL_FRENZY = 27897,
    SPELL_ARCANE_BURST = 568,
    SPELL_EXPLODE_BUG = 804,
    SPELL_TWIN_TELEPORT_0 = 799,

    // Vek'nilash
    SPELL_UPPERCUT = 26007,
    SPELL_UNBALANCING_STRIKE = 26613,
    SPELL_BERSERK = 27680,
    SPELL_MUTATE_BUG = 802,

    // Bugs
    SPELL_VIRULENT_POISON_PROC = 22413,

    // Your request: Nitro Boosts
    SPELL_NITRO_BOOSTS = 300360
};

enum Actions
{
    ACTION_START_INTRO = 0,
    ACTION_CANCEL_INTRO = 1,
    ACTION_AFTER_TELEPORT = 2
};

enum Say
{
    SAY_INTRO_0 = 0,
    SAY_INTRO_1 = 1,
    SAY_INTRO_2 = 2,
    SAY_KILL = 3,
    SAY_DEATH = 4,
    EMOTE_ENRAGE = 5,

    EMOTE_MASTERS_EYE_AT = 0,
};

enum Sounds
{
    SOUND_VK_AGGRO = 8657,
    SOUND_VN_AGGRO = 8661
};

enum Misc
{
    GROUP_INTRO = 0,
    GROUP_COMBAT = 1,

    NPC_QIRAJI_SCARAB = 15316,
    NPC_QIRAJI_SCORPION = 15317,

    FACTION_HOSTILE = 16
};

constexpr float veklorOrientationIntro = 2.241519f;
constexpr float veknilashOrientationIntro = 1.144451f;

// Helper: burst Nitro Boosts on all NPCBots near 'me'
static void CastNitroOnNearbyBots(Creature* me)
{
    if (!me)
        return;

    // Config, but defaults satisfy your request exactly.
    const bool  enable = sConfigMgr->GetOption<bool>("NpcBot.AQ40Twins.TeleportNitro.Enable", true);
    if (!enable)
        return;

    const float radius = sConfigMgr->GetOption<float>("NpcBot.AQ40Twins.TeleportNitro.Radius", 150.0f);
    uint32      spellId = sConfigMgr->GetOption<uint32>("NpcBot.AQ40Twins.TeleportNitro.SpellId", uint32(SPELL_NITRO_BOOSTS));

    Map* map = me->GetMap();
    if (!map)
        return;

    // Iterate players in the instance; for each, walk their bot map.
    Map::PlayerList const& players = map->GetPlayers();
    for (auto const& it : players)
    {
        Player* plr = it.GetSource();
        if (!plr || !plr->IsInWorld() || !plr->HaveBot())
            continue;

        BotMgr* mgr = plr->GetBotMgr();
        if (!mgr)
            continue;

        auto const* botMap = mgr->GetBotMap();
        if (!botMap)
            continue;

        for (auto const& kv : *botMap)
        {
            Creature* bot = kv.second;
            if (!bot || !bot->IsInWorld() || !bot->IsAlive())
                continue;

            if (bot->GetMapId() != me->GetMapId())
                continue;

            if (bot->GetExactDist2d(me) > radius)
                continue;

            // Don’t double-apply if both twins fire this around the same tick
            if (bot->HasAura(spellId))
                continue;

            bot->CastSpell(bot, spellId, true);
        }
    }
}

struct boss_twinemperorsAI : public BossAI
{
    boss_twinemperorsAI(Creature* creature) : BossAI(creature, DATA_TWIN_EMPERORS), _introDone(false)
    {
        me->SetStandState(UNIT_STAND_STATE_KNEEL);
        _freezeMs = sConfigMgr->GetOption<uint32>("TwinEmperors.PostTeleportFreezeMs", 4000u);
        _snapThreat = sConfigMgr->GetOption<float>("TwinEmperors.TeleportThreatAmount", 200000.0f);
        _linkRange = std::max(0.0f, sConfigMgr->GetOption<float>("TwinEmperors.LinkRange",
            sConfigMgr->GetOption<float>("TwinEmperors.HealRange", 60.0f)));
        std::string const mode = sConfigMgr->GetOption<std::string>("TwinEmperors.LinkMode", "heal");
        _linkEnrage = !mode.empty() && (mode.front() == 'e' || mode.front() == 'E');
    }

    void Reset() override
    {
        BossAI::Reset();
        _assignedTank.Clear();
        _transition = false;
        me->SetControlled(false, UNIT_STATE_ROOT);
        me->SetReactState(REACT_AGGRESSIVE);
        bot_ai::ResetTwinEmperorEncounter(me);
        _botScheduler.CancelAll();
        _botScheduler.Schedule(250ms, [this](TaskContext context)
        {
            if (IAmVeklor())
                bot_ai::UpdateTwinEmperorEncounter(me);
            context.Repeat();
        });
    }

    ObjectGuid GetGUID(int32 type) const override
    {
        return type == BOT_TWINS_ASSIGNED_TANK ? _assignedTank : ObjectGuid::Empty;
    }

    uint32 GetData(uint32 type) const override
    {
        if (type == BOT_TWINS_LINK_RANGE_CM)
            return uint32(std::ceil(GetLinkRange() * 100.0f));
        return type == BOT_TWINS_TRANSITION ? uint32(_transition) : 0;
    }

    float GetLinkRange() const
    {
        Creature* twin = instance->GetCreature(me->GetEntry() == NPC_VEKLOR ? DATA_VEKNILASH : DATA_VEKLOR);
        Position anchor;
        Position twinAnchor;
        if (twin && bot_ai::GetTwinEmperorAnchor(me, anchor) && bot_ai::GetTwinEmperorAnchor(twin, twinAnchor))
        {
            // Distance checks include both combat reaches. Leave twelve yards of slack at the fixed seats.
            float const range = anchor.GetExactDist2d(&twinAnchor) - me->GetCombatReach() -
                twin->GetCombatReach() - 12.0f;
            return std::min(_linkRange, std::max(0.0f, range));
        }
        return _linkRange;
    }

    void GiveTankThreat(Unit* tank)
    {
        float threat = _snapThreat;
        for (ThreatReference const* ref : me->GetThreatMgr().GetSortedThreatList())
            if (ref->GetVictim() != tank)
                threat = std::max(threat, ref->GetThreat() * 1.5f + 1.0f);
        float const current = me->GetThreatMgr().GetThreat(tank, true);
        if (current < threat)
            me->AddThreat(tank, threat - current);
        if (!_transition)
            AttackStart(tank);
    }

    Unit* RefreshTank(bool activate = true)
    {
        Unit* tank = bot_ai::SelectTwinEmperorTank(me);
        ObjectGuid const guid = tank ? tank->GetGUID() : ObjectGuid::Empty;
        bool const changed = guid != _assignedTank;
        _assignedTank = guid;
        if (tank && !_transition && activate)
        {
            bool const moved = bot_ai::AssistTwinEmperorTeam(me, changed);
            if (changed || moved || (tank->IsNPCBot() && me->GetVictim() != tank))
                GiveTankThreat(tank);
        }
        return tank;
    }

    Unit* SelectRaidTarget(float range)
    {
        return SelectTarget(SelectTargetMethod::Random, 0, [this, range](Unit* unit)
        {
            return unit && unit->IsAlive() && (unit->IsPlayer() || unit->IsNPCBot()) &&
                me->IsWithinDistInMap(unit, range) && me->IsWithinLOSInMap(unit);
        });
    }

    Creature* GetTwin()
    {
        return instance->GetCreature(IAmVeklor() ? DATA_VEKNILASH : DATA_VEKLOR);
    }

    void DamageTaken(Unit* attacker, uint32& damage, DamageEffectType, SpellSchoolMask) override
    {
        if (attacker)
        {
            if (attacker->GetEntry() == NPC_VEKLOR || attacker->GetEntry() == NPC_VEKNILASH)
            {
                me->LowerPlayerDamageReq(damage);
                return;
            }

            if (Creature* twin = GetTwin())
            {
                float dmgPct = damage / (float)me->GetMaxHealth();
                int32 actualDmg = dmgPct * twin->GetMaxHealth();
                twin->CastCustomSpell(twin, SPELL_TWIN_EMPATHY, &actualDmg, nullptr, nullptr, true);
            }
        }
    }

    void KilledUnit(Unit* victim) override
    {
        if (victim && victim->IsPlayer())
            Talk(SAY_KILL);
    }

    void EnterEvadeMode(EvadeReason why) override
    {
        CleanupBugs();
        BossAI::EnterEvadeMode(why);

        if (Creature* twin = GetTwin())
            if (!twin->IsInEvadeMode())
                twin->AI()->EnterEvadeMode(why);
    }

    void JustDied(Unit* killer) override
    {
        bot_ai::ResetTwinEmperorEncounter(me);
        CleanupBugs();
        if (Creature* twin = GetTwin())
            if (twin->IsAlive())
                Unit::Kill(me, twin);

        Talk(SAY_DEATH);

        BossAI::JustDied(killer);
    }

    void CleanupBugs()
    {
        std::list<Creature*> bugs;
        me->GetCreatureListWithEntryInGrid(bugs, NPC_QIRAJI_SCARAB, 200.0f);
        me->GetCreatureListWithEntryInGrid(bugs, NPC_QIRAJI_SCORPION, 200.0f);
        for (Creature* bug : bugs)
        {
            if (!bug->IsAlive() || !bug->HasAnyAuras(SPELL_MUTATE_BUG, SPELL_EXPLODE_BUG))
                continue;
            bug->RemoveAurasDueToSpell(SPELL_MUTATE_BUG);
            bug->RemoveAurasDueToSpell(SPELL_EXPLODE_BUG);
            bug->RemoveAurasDueToSpell(SPELL_VIRULENT_POISON_PROC);
            bug->AI()->EnterEvadeMode(EVADE_REASON_OTHER);
        }
    }

    void DoAction(int32 action) override
    {
        if (action == ACTION_CANCEL_INTRO)
        {
            _introDone = true;
            scheduler.CancelGroup(GROUP_INTRO);
            return;
        }

        if (action == ACTION_AFTER_TELEPORT)
        {
            // Publish the transition before clearing threat, keeping bot assignments available during the swap.
            _transition = true;
            Unit* assignedTank = RefreshTank();
            scheduler.DelayGroup(GROUP_COMBAT, Milliseconds(_freezeMs));
            DoResetThreatList();
            me->AttackStop();
            me->GetMotionMaster()->Clear();
            me->SetReactState(REACT_PASSIVE);
            me->SetControlled(true, UNIT_STATE_ROOT);
            DoCastSelf(SPELL_TWIN_TELEPORT_VISUAL, true);

            // >>> Your request: burst Nitro Boosts to nearby NPCBots <<<
            CastNitroOnNearbyBots(me);
            bot_ai::AssistTwinEmperorTeam(me, true);
            if (assignedTank && assignedTank->IsNPCBot())
                GiveTankThreat(assignedTank);

            // Allow a bounded six-second grace period for a bot tank crossing the room after a swap.
            scheduler.Schedule(Milliseconds(_freezeMs), [this, retries = uint8(0)](TaskContext context) mutable
            {
                Unit* tank = RefreshTank();
                float const pickupRange = IAmVeklor() ? 40.0f : 12.0f;
                if (tank && tank->IsNPCBot() && tank->isMoving() && bot_ai::IsTwinEmperorRoamingTank(me) &&
                    (!me->IsWithinDistInMap(tank, pickupRange) || !me->IsWithinLOSInMap(tank)) && retries++ < 24)
                {
                    scheduler.DelayGroup(GROUP_COMBAT, 250ms);
                    context.Repeat(250ms);
                    return;
                }
                _transition = false;
                me->SetReactState(REACT_AGGRESSIVE);
                me->SetControlled(false, UNIT_STATE_ROOT);
                if (tank)
                    GiveTankThreat(tank);
                else if (Unit* victim = me->SelectNearestTarget())
                {
                    me->AddThreat(victim, _snapThreat);
                    AttackStart(victim);
                }
            });

            return;
        }

        if (action != ACTION_START_INTRO)
            return;

        scheduler.Schedule(5s, [this](TaskContext /*context*/)
            {
                me->SetStandState(UNIT_STAND_STATE_STAND);
                me->LoadEquipment(1, true);
            });

        if (IAmVeklor())
        {
            scheduler.Schedule(12s, GROUP_INTRO, [this](TaskContext /*context*/)
                {
                    Talk(SAY_INTRO_0);
                })
                .Schedule(20s, GROUP_INTRO, [this](TaskContext /*context*/)
                    {
                        Talk(SAY_INTRO_1);
                    })
                .Schedule(28s, GROUP_INTRO, [this](TaskContext /*context*/)
                    {
                        me->HandleEmoteCommand(EMOTE_ONESHOT_ROAR);
                    })
                .Schedule(30s, GROUP_INTRO, [this](TaskContext /*context*/)
                    {
                        me->SetFacingTo(veklorOrientationIntro);
                        Talk(SAY_INTRO_2);
                    })
                .Schedule(33s, GROUP_INTRO, [this](TaskContext /*context*/)
                    {
                        me->HandleEmoteCommand(EMOTE_ONESHOT_POINT);
                        _introDone = true;
                    });
        }
        else
        {
            scheduler.Schedule(17s, GROUP_INTRO, [this](TaskContext /*context*/)
                {
                    Talk(SAY_INTRO_0);
                })
                .Schedule(23s, GROUP_INTRO, [this](TaskContext /*context*/)
                    {
                        Talk(SAY_INTRO_1);
                    })
                .Schedule(28s, GROUP_INTRO, [this](TaskContext /*context*/)
                    {
                        me->HandleEmoteCommand(EMOTE_ONESHOT_ROAR);
                    })
                .Schedule(32s, GROUP_INTRO, [this](TaskContext /*context*/)
                    {
                        me->SetFacingTo(veknilashOrientationIntro);
                        Talk(SAY_INTRO_2);
                    })
                .Schedule(33s, GROUP_INTRO, [this](TaskContext /*context*/)
                    {
                        me->HandleEmoteCommand(EMOTE_ONESHOT_POINT);
                        _introDone = true;
                    });
        }
    }

    void JustEngagedWith(Unit* who) override
    {
        // Establish both side teams before linked aggro can send the other emperor toward the puller.
        Unit* tank = RefreshTank(false);
        BossAI::JustEngagedWith(who);

        if (!_introDone)
        {
            DoAction(ACTION_CANCEL_INTRO);
            if (Creature* twin = GetTwin())
                twin->AI()->DoAction(ACTION_CANCEL_INTRO);
        }

        if (Creature* twin = GetTwin())
            if (!twin->IsInCombat())
            {
                Unit* otherTank = bot_ai::SelectTwinEmperorTank(twin);
                twin->AI()->AttackStart(otherTank ? otherTank : who);
            }

        if (tank)
        {
            bot_ai::AssistTwinEmperorTeam(me, true);
            GiveTankThreat(tank);
        }
        scheduler.Schedule(1s, [this](TaskContext context)
        {
            RefreshTank();
            context.Repeat();
        });

        scheduler.Schedule(15min, [this](TaskContext /*context*/)
            {
                if (IAmVeklor())
                {
                    DoCastSelf(SPELL_FRENZY, true);
                    Talk(EMOTE_ENRAGE);
                }
                else
                    DoCastSelf(SPELL_BERSERK, true);
            })
            .Schedule(3600ms, GROUP_COMBAT, [this](TaskContext context)
                {
                    if (Creature* twin = GetTwin())
                    {
                        if (me->IsWithinDist(twin, GetLinkRange()))
                        {
                            if (_linkEnrage)
                            {
                                me->CastSpell(me, SPELL_TWIN_ENRAGE, true);
                                twin->CastSpell(twin, SPELL_TWIN_ENRAGE, true);
                            }
                            else // default: "heal" mode
                            {
                                DoCast(twin, SPELL_HEAL_BROTHER, true);
                            }
                        }
                    }

                    context.Repeat(); // repeat on the same 3600ms cadence
                });
    }

    void UpdateAI(uint32 diff) override
    {
        _botScheduler.Update(diff);
        if (!UpdateVictim() && _introDone)
            return;

        scheduler.Update(diff, [this]
            {
                if (!IAmVeklor())
                    DoMeleeAttackIfReady();
            });
    }

    virtual bool IAmVeklor() = 0;

protected:
    TaskScheduler _botScheduler;
    ObjectGuid _assignedTank;
    uint32 _freezeMs = 4000;
    float _snapThreat = 200000.0f;
    float _linkRange = 60.0f;
    bool _linkEnrage = false;
    bool _transition = false;
    bool _introDone;
};

struct boss_veknilash : public boss_twinemperorsAI
{
    boss_veknilash(Creature* creature) : boss_twinemperorsAI(creature) {}

    bool IAmVeklor() override { return false; }

    void JustEngagedWith(Unit* who) override
    {
        boss_twinemperorsAI::JustEngagedWith(who);

        DoPlaySoundToSet(me, SOUND_VN_AGGRO);

        scheduler.Schedule(14s, GROUP_COMBAT, [this](TaskContext context)
            {
                if (Unit* target = SelectRaidTarget(me->GetMeleeReach()))
                    DoCast(target, SPELL_UPPERCUT);
                context.Repeat(4s, 15s);
            })
            .Schedule(12s, GROUP_COMBAT, [this](TaskContext context)
                {
                    DoCastVictim(SPELL_UNBALANCING_STRIKE);
                    context.Repeat(8s, 20s);
                })
            .Schedule(16s, GROUP_COMBAT, [this](TaskContext context)
                {
                    DoCastAOE(SPELL_MUTATE_BUG);
                    context.Repeat(10s, 20s);
                });
    }
};

struct boss_veklor : public boss_twinemperorsAI, public TwinEmperorsBotEncounter
{
    boss_veklor(Creature* creature) : boss_twinemperorsAI(creature) {}

    bool IAmVeklor() override { return true; }

    void JustEngagedWith(Unit* who) override
    {
        boss_twinemperorsAI::JustEngagedWith(who);

        DoPlaySoundToSet(me, SOUND_VK_AGGRO);

        scheduler.Schedule(4s, GROUP_COMBAT, [this](TaskContext context)
            {
                if (me->GetVictim())
                {
                    if (!me->IsWithinDist(me->GetVictim(), 45.0f))
                    {
                        me->GetMotionMaster()->MoveChase(me->GetVictim(), 45.0f, 0);
                    }
                    else
                    {
                        me->StopMoving();
                        me->GetMotionMaster()->Clear();
                    }
                }

                DoCastVictim(SPELL_SHADOW_BOLT);
                context.Repeat(2500ms);
            })
            .Schedule(10s, 15s, GROUP_COMBAT, [this](TaskContext context)
                {
                    if (Unit* target = SelectRaidTarget(45.0f))
                        DoCast(target, SPELL_BLIZZARD);
                    context.Repeat(10s, 24s);
                })
            .Schedule(1s, GROUP_COMBAT, [this](TaskContext context)
                {
                    if (SelectRaidTarget(NOMINAL_MELEE_RANGE))
                        DoCastAOE(SPELL_ARCANE_BURST);
                    context.Repeat(7s, 12s);
                })
            .Schedule(25s, [this](TaskContext context)
                {
                    bot_ai::PrepareTwinEmperorTeleport(me);
                    scheduler.Schedule(5s, [this](TaskContext /*teleportContext*/)
                    {
                        DoCastSelf(SPELL_TWIN_TELEPORT_0);
                    });
                    context.Repeat(30s, 40s);
                })
            .Schedule(5s, GROUP_COMBAT, [this](TaskContext context)
                {
                    DoCastAOE(SPELL_EXPLODE_BUG);
                    context.Repeat(4500ms, 10s);
                });
    }

    void SpellHit(Unit* /*caster*/, SpellInfo const* spellInfo) override
    {
        if (spellInfo->Id == SPELL_TWIN_TELEPORT_0)
        {
            if (Creature* veknilash = GetTwin())
            {
                DoCastSelf(SPELL_TWIN_TELEPORT_1, true);
                me->SetControlled(true, UNIT_STATE_ROOT);

                Position veklorPos = me->GetPosition();
                Position veknilashPos = veknilash->GetPosition();
                me->NearTeleportTo(veknilashPos);

                veknilash->CastSpell(veknilash, SPELL_TWIN_TELEPORT_1, true);
                veknilash->SetControlled(true, UNIT_STATE_ROOT);
                veknilash->NearTeleportTo(veklorPos);

                bot_ai::TwinEmperorTeleported(me);
                veknilash->AI()->DoAction(ACTION_AFTER_TELEPORT);
                DoAction(ACTION_AFTER_TELEPORT);
            }
        }
    }

    void AttackStart(Unit* who) override
    {
        if (who && who->isTargetableForAttack() && me->GetReactState() != REACT_PASSIVE)
        {
            // VL doesn't melee
            if (me->Attack(who, false))
            {
                me->GetMotionMaster()->MoveChase(who, 45.0f, 0);
                me->AddThreat(who, 0.0f);
            }
        }
    }
};

class at_twin_emperors : public OnlyOnceAreaTriggerScript
{
public:
    at_twin_emperors() : OnlyOnceAreaTriggerScript("at_twin_emperors") {}

    bool _OnTrigger(Player* player, AreaTrigger const* /*at*/) override
    {
        if (InstanceScript* instance = player->GetInstanceScript())
        {
            if (instance->GetBossState(DATA_TWIN_EMPERORS) != DONE)
            {
                if (Creature* mastersEye = instance->GetCreature(DATA_MASTERS_EYE))
                {
                    mastersEye->AI()->Talk(EMOTE_MASTERS_EYE_AT, player);
                    mastersEye->DespawnOrUnsummon(11s);
                    mastersEye->m_Events.AddEventAtOffset([mastersEye, player]()
                        {
                            mastersEye->SetFacingToObject(player);
                        }, 3s);
                }

                if (Creature* veklor = instance->GetCreature(DATA_VEKLOR))
                    veklor->AI()->DoAction(ACTION_START_INTRO);

                if (Creature* veknilash = instance->GetCreature(DATA_VEKNILASH))
                    veknilash->AI()->DoAction(ACTION_START_INTRO);
            }
        }
        return false;
    }
};

class spell_mutate_explode_bug : public SpellScript
{
    PrepareSpellScript(spell_mutate_explode_bug);

    void FilterTargets(std::list<WorldObject*>& targets)
    {
        targets.remove_if([&](WorldObject const* target) -> bool
            {
                if (target->GetEntry() != NPC_QIRAJI_SCARAB && target->GetEntry() != NPC_QIRAJI_SCORPION)
                    return true;
                if (Creature const* creature = target->ToCreature())
                    if (creature->HasAnyAuras(SPELL_EXPLODE_BUG, SPELL_MUTATE_BUG))
                        return true;

                return false;
            });

        Acore::Containers::RandomResize(targets, 1);
    }

    void HandleOnHit()
    {
        if (!GetHitUnit())
            return;

        Creature* target = GetHitUnit()->ToCreature();

        if (!target)
            return;

        if (m_scriptSpellId == SPELL_MUTATE_BUG)
            target->CastSpell(target, SPELL_VIRULENT_POISON_PROC, true);
        target->SetFaction(FACTION_HOSTILE);
        target->SetReactState(REACT_AGGRESSIVE);
        target->SetInCombatWithZone();
    }

    void Register() override
    {
        OnObjectAreaTargetSelect += SpellObjectAreaTargetSelectFn(spell_mutate_explode_bug::FilterTargets, EFFECT_ALL, TARGET_UNIT_SRC_AREA_ENTRY);
        OnHit += SpellHitFn(spell_mutate_explode_bug::HandleOnHit);
    }
};

void AddSC_boss_twinemperors()
{
    RegisterTempleOfAhnQirajCreatureAI(boss_veknilash);
    RegisterTempleOfAhnQirajCreatureAI(boss_veklor);
    new at_twin_emperors();
    RegisterSpellScript(spell_mutate_explode_bug);
}
