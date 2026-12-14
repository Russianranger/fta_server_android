#include "ScriptMgr.h"
#include "Creature.h"
#include "ScriptedCreature.h"
#include "Player.h"
#include "Map.h"
#include "Group.h"
#include "Log.h"
#include "ObjectAccessor.h"
#include "SpellAuraEffects.h"
#include "SpellScript.h"
#include "World.h"
#include "Config.h"
#include "MotionMaster.h"

#include "botmgr.h"
#include "bot_ai.h"

#include <unordered_map>
#include <vector>
#include <utility>
#include <random>
#include <limits>
#include <cmath>

#include "../../modules/mod-individual-progression/src/naxx40Scripts/naxxramas.h"


enum : uint32
{
    // events/actions used in the base AI:
    EVENT_MINION_POWER_SURGE = 1,
    EVENT_MINION_MAGNETIC_PULL = 2,
    EVENT_MINION_CHECK_DISTANCE = 3,
    EVENT_MINION_STATIC_FIELD = 4,

    EVENT_THADDIUS_INIT = 5,
    EVENT_THADDIUS_ENTER_COMBAT = 6,
    EVENT_THADDIUS_CHAIN_LIGHTNING = 7,
    EVENT_THADDIUS_BERSERK = 8,
    EVENT_THADDIUS_POLARITY_SHIFT = 9,
    EVENT_ALLOW_BALL_LIGHTNING = 10
};

enum : int32
{
    ACTION_MAGNETIC_PULL = 1,
    ACTION_SUMMON_DIED = 2,
    ACTION_RESTORE = 3,
    GO_TESLA_COIL_LEFT = 181478,
    GO_TESLA_COIL_RIGHT = 181477,
    NPC_TESLA_COIL = 16218
};

enum : uint32
{
    SPELL_MAGNETIC_PULL = 28337,
    SPELL_TESLA_SHOCK = 28099,
    SPELL_SHOCK_VISUAL = 28159,

    // Stalagg
    SPELL_POWER_SURGE = 28134,
    SPELL_STALAGG_CHAIN = 28096,

    // Feugen
    SPELL_STATIC_FIELD = 28135,
    SPELL_FEUGEN_CHAIN = 28111,

    // Thaddius
    SPELL_POLARITY_SHIFT = 28089,
    SPELL_BALL_LIGHTNING = 28299,
    SPELL_CHAIN_LIGHTNING = 28167,
    SPELL_BERSERK = 27680,
    SPELL_THADDIUS_VISUAL_LIGHTNING = 28136,
    SPELL_THADDIUS_SPAWN_STUN = 28160,

    SPELL_POSITIVE_CHARGE = 28062,
    SPELL_POSITIVE_CHARGE_STACK = 29659,
    SPELL_NEGATIVE_CHARGE = 28085,
    SPELL_NEGATIVE_CHARGE_STACK = 29660,
    SPELL_POSITIVE_POLARITY = 28059,
    SPELL_NEGATIVE_POLARITY = 28084
};


enum : int32
{
    // Stalagg
    SAY_STAL_AGGRO = 0,
    SAY_STAL_SLAY = 1,
    SAY_STAL_DEATH = 2,
    EMOTE_STAL_DEATH = 3,
    EMOTE_STAL_REVIVE = 4,

    // Feugen
    SAY_FEUG_AGGRO = 0,
    SAY_FEUG_SLAY = 1,
    SAY_FEUG_DEATH = 2,
    EMOTE_FEUG_DEATH = 3,
    EMOTE_FEUG_REVIVE = 4,

    // Thaddius
    SAY_GREET = 0,
    SAY_AGGRO = 1,
    SAY_SLAY = 2,
    SAY_ELECT = 3,
    SAY_DEATH = 4,
    EMOTE_POLARITY_SHIFTED = 6,

    // Tesla Coil
    EMOTE_TESLA_LINK_BREAKS = 0,
    EMOTE_TESLA_OVERLOAD = 1
};

namespace ThaddiusBotPhase
{
    // Random point around a center, same Z/orientation
    static Position RandomAround(Position const& center, float radius)
    {
        static thread_local std::mt19937 rng(std::random_device{}());
        std::uniform_real_distribution<float> dAng(0.0f, float(2.0 * M_PI));
        std::uniform_real_distribution<float> dR(0.0f, radius);

        float ang = dAng(rng);
        float r = dR(rng);

        Position p;
        p.m_positionX = center.GetPositionX() + std::cos(ang) * r;
        p.m_positionY = center.GetPositionY() + std::sin(ang) * r;
        p.m_positionZ = center.GetPositionZ();       // keep same Z
        p.m_orientation = center.GetOrientation();
        return p;
    }

    // Teleport every alive NPCBot to within ±radius of ctx (same Z)
    static void TeleportBotsNear(WorldObject* ctx, float radius)
    {
        if (!ctx) return;
        Map* map = ctx->GetMap();
        if (!map) return;

        auto const& players = map->GetPlayers();
        for (auto const& it : players)
        {
            Player* plr = it.GetSource();
            if (!plr || !plr->IsInWorld()) continue;

            for (Unit* member : BotMgr::GetAllGroupMembers(plr))
            {
                if (!member || !member->IsAlive() || !member->IsInWorld()) continue;
                if (member->FindMap() != map) continue;

                if (Creature* bot = member->ToCreature())
                {
                    if (!bot->IsNPCBot()) continue;

                    Position dest = RandomAround(ctx->GetPosition(), radius);
                    bot->NearTeleportTo(dest.GetPositionX(), dest.GetPositionY(),
                        dest.GetPositionZ(), dest.GetOrientation());
                    // No state change here; you asked to keep existing behavior.
                }
            }
        }
    }

    // Order all alive NPCBots to run to your send spots based on **polarity aura**
    static void SendBotsToPolaritySpots(Map* map)
    {
        if (!map) return;

        // Your coordinates
        static Position positivePos = { 3522.434f, -2934.121f, 302.885f, 2.394f };
        static Position negativePos = { 3508.312f, -2920.059f, 302.860f, 5.468f };

        auto const& players = map->GetPlayers();
        for (auto const& it : players)
        {
            Player* plr = it.GetSource();
            if (!plr || !plr->IsInWorld()) continue;

            for (Unit* member : BotMgr::GetAllGroupMembers(plr))
            {
                if (!member || !member->IsAlive() || !member->IsInWorld()) continue;
                if (member->FindMap() != map) continue;

                Creature* bot = member->ToCreature();
                if (!bot || !bot->IsNPCBot()) continue;

                bot_ai* ai = bot->GetBotAI();
                if (!ai) continue;

                // Positive = 28059, Negative = 28084
                Position const* target = nullptr;
                if (bot->HasAura(SPELL_POSITIVE_POLARITY))
                {
                    if (bot->GetDistance(positivePos) > 1.0f)
                        target = &positivePos;
                }
                else if (bot->HasAura(SPELL_NEGATIVE_POLARITY))
                {
                    if (bot->GetDistance(negativePos) > 1.0f)
                        target = &negativePos;
                }

                if (!target) continue;

                bot->AttackStop();
                bot->InterruptNonMeleeSpells(true);
                ai->MoveToSendPosition(*target);   // your bot_ai API
            }
        }
    }
}

class boss_thaddius_40 : public CreatureScript
{
public:
    boss_thaddius_40() : CreatureScript("boss_thaddius_40") {}

    CreatureAI* GetAI(Creature* pCreature) const override
    {
        return GetNaxxramasAI<boss_thaddius_40AI>(pCreature);
    }

    struct boss_thaddius_40AI : public BossAI
    {
        explicit boss_thaddius_40AI(Creature* c) : BossAI(c, BOSS_THADDIUS), summons(me), ballLightningEnabled(false)
        {
        }

        EventMap events;
        SummonList summons;
        uint32 summonTimer{};
        uint32 reviveTimer{};
        uint32 resetTimer{};
        bool ballLightningEnabled;

        void DoAction(int32 param) override
        {
            if (param == ACTION_SUMMON_DIED)
            {
                if (summonTimer)
                {
                    summonTimer = 0;
                    reviveTimer = 1;
                    return;
                }
                summonTimer = 1;
            }
        }

        void Reset() override
        {
            BossAI::Reset();
            events.Reset();
            summons.DespawnAll();
            me->SetUnitFlag(UNIT_FLAG_NON_ATTACKABLE);
            me->SetControlled(true, UNIT_STATE_ROOT);
            summonTimer = 0;
            reviveTimer = 0;
            resetTimer = 1;
            me->SetPosition(me->GetHomePosition());
            ballLightningEnabled = false;

            me->SummonCreature(NPC_STALAGG_40, 3450.45f, -2931.42f, 312.091f, 5.49779f);
            me->SummonCreature(NPC_FEUGEN_40, 3508.14f, -2988.65f, 312.092f, 2.37365f);
            if (Creature* cr = me->SummonCreature(NPC_TESLA_COIL, 3527.34f, -2951.56f, 318.75f, 0.0f))
            {
                cr->RemoveAllAuras();
                cr->InterruptNonMeleeSpells(true);
                cr->CastSpell(cr, SPELL_FEUGEN_CHAIN, false);
                cr->SetDisableGravity(true);
                cr->SetImmuneToPC(false);
                cr->SetControlled(true, UNIT_STATE_ROOT);
            }
            if (Creature* cr = me->SummonCreature(NPC_TESLA_COIL, 3487.04f, -2911.68f, 318.75f, 0.0f))
            {
                cr->RemoveAllAuras();
                cr->InterruptNonMeleeSpells(true);
                cr->CastSpell(cr, SPELL_STALAGG_CHAIN, false);
                cr->SetDisableGravity(true);
                cr->SetImmuneToPC(false);
                cr->SetControlled(true, UNIT_STATE_ROOT);
            }

            if (GameObject* go = me->FindNearestGameObject(GO_TESLA_COIL_LEFT, 100.0f))
            {
                go->SetGoState(GO_STATE_ACTIVE);
            }
            if (GameObject* go = me->FindNearestGameObject(GO_TESLA_COIL_RIGHT, 100.0f))
            {
                go->SetGoState(GO_STATE_ACTIVE);
            }

            instance->DoRemoveAurasDueToSpellOnPlayers(SPELL_POSITIVE_POLARITY);
            instance->DoRemoveAurasDueToSpellOnPlayers(SPELL_POSITIVE_CHARGE_STACK);
            instance->DoRemoveAurasDueToSpellOnPlayers(SPELL_NEGATIVE_POLARITY);
            instance->DoRemoveAurasDueToSpellOnPlayers(SPELL_NEGATIVE_CHARGE_STACK);
        }

        void KilledUnit(Unit* who) override
        {
            if (!who->IsPlayer())
                return;

            Talk(SAY_SLAY);
            instance->StorePersistentData(PERSISTENT_DATA_IMMORTAL_FAIL, 1);
        }

        void JustDied(Unit* killer) override
        {
            BossAI::JustDied(killer);
            Talk(SAY_DEATH);
            instance->DoRemoveAurasDueToSpellOnPlayers(SPELL_POSITIVE_POLARITY);
            instance->DoRemoveAurasDueToSpellOnPlayers(SPELL_POSITIVE_CHARGE_STACK);
            instance->DoRemoveAurasDueToSpellOnPlayers(SPELL_NEGATIVE_POLARITY);
            instance->DoRemoveAurasDueToSpellOnPlayers(SPELL_NEGATIVE_CHARGE_STACK);
        }

        void JustSummoned(Creature* cr) override
        {
            summons.Summon(cr);
        }

        void JustEngagedWith(Unit* who) override
        {
            BossAI::JustEngagedWith(who);
            me->SetInCombatWithZone();
            summons.DoZoneInCombat(NPC_FEUGEN_40);
            summons.DoZoneInCombat(NPC_STALAGG_40);
        }

        void UpdateAI(uint32 diff) override
        {
            if (resetTimer)
            {
                resetTimer += diff;
                if (resetTimer > 1000)
                {
                    resetTimer = 0;
                    me->CastSpell(me, SPELL_THADDIUS_SPAWN_STUN, true);
                }
                return;
            }
            if (reviveTimer)
            {
                reviveTimer += diff;
                if (reviveTimer >= 12000)
                {
                    for (SummonList::const_iterator itr = summons.begin(); itr != summons.end(); ++itr)
                    {
                        if (Creature* cr = ObjectAccessor::GetCreature(*me, (*itr)))
                        {
                            if (cr->GetEntry() == NPC_TESLA_COIL)
                            {
                                cr->AI()->Talk(EMOTE_TESLA_OVERLOAD);
                                cr->CastSpell(me, SPELL_SHOCK_VISUAL, true);
                            }
                        }
                    }
                    reviveTimer = 0;
                    events.ScheduleEvent(EVENT_THADDIUS_INIT, 750ms);
                }
                return;
            }

            if (!UpdateVictim())
                return;

            events.Update(diff);
            if (me->HasUnitState(UNIT_STATE_CASTING))
                return;

            if (summonTimer) // Revive
            {
                summonTimer += diff;
                if (summonTimer >= 5000)
                {
                    summons.DoAction(ACTION_RESTORE);
                    summonTimer = 0;
                }
            }

            switch (events.ExecuteEvent())
            {
            case EVENT_THADDIUS_INIT:
            {
                me->RemoveAllAuras();
                me->RemoveUnitFlag(UNIT_FLAG_NON_ATTACKABLE);
                for (SummonList::const_iterator itr = summons.begin(); itr != summons.end(); ++itr)
                {
                    if (Creature* cr = ObjectAccessor::GetCreature(*me, (*itr)))
                    {
                        if (cr->GetEntry() == NPC_TESLA_COIL)
                        {
                            Unit::Kill(cr, cr);
                        }
                    }
                }
                if (GameObject* go = me->FindNearestGameObject(GO_TESLA_COIL_LEFT, 100.0f))
                    go->SetGoState(GO_STATE_READY);
                if (GameObject* go = me->FindNearestGameObject(GO_TESLA_COIL_RIGHT, 100.0f))
                    go->SetGoState(GO_STATE_READY);

                me->CastSpell(me, SPELL_THADDIUS_VISUAL_LIGHTNING, true);

                // NEW: pull bots to boss, +/- 10f, same Z
                ThaddiusBotPhase::TeleportBotsNear(me, 10.0f);

                events.ScheduleEvent(EVENT_THADDIUS_ENTER_COMBAT, 1s);
                break;
            }
            case EVENT_THADDIUS_ENTER_COMBAT:
                Talk(SAY_AGGRO);
                me->SetReactState(REACT_AGGRESSIVE);
                me->SetControlled(false, UNIT_STATE_STUNNED);
                me->RemoveUnitFlag(UNIT_FLAG_NON_ATTACKABLE);
                events.ScheduleEvent(EVENT_THADDIUS_CHAIN_LIGHTNING, 14s);
                events.ScheduleEvent(EVENT_THADDIUS_BERSERK, 6min);
                events.ScheduleEvent(EVENT_THADDIUS_POLARITY_SHIFT, 30s);
                events.ScheduleEvent(EVENT_ALLOW_BALL_LIGHTNING, 5s);
                return;
            case EVENT_THADDIUS_BERSERK:
                me->CastSpell(me, SPELL_BERSERK, true);
                break;
            case EVENT_THADDIUS_CHAIN_LIGHTNING:
            {
                CustomSpellValues values;
                int32 customChainLightningDamage = 1850; // (1850, 2150), die 675
                values.AddSpellMod(SPELLVALUE_BASE_POINT0, customChainLightningDamage);
                values.AddSpellMod(SPELLVALUE_MAX_TARGETS, 15);
                me->CastCustomSpell(SPELL_CHAIN_LIGHTNING, values, me->GetVictim(), TRIGGERED_NONE, nullptr, nullptr, ObjectGuid::Empty);
                events.Repeat(15s);
                break;
            }
            case EVENT_THADDIUS_POLARITY_SHIFT:
                me->CastSpell(me, SPELL_POLARITY_SHIFT, false);
                events.Repeat(30s);
                break;
            case EVENT_ALLOW_BALL_LIGHTNING:
                ballLightningEnabled = true;
                break;
            }

            if (me->IsWithinMeleeRange(me->GetVictim()))
            {
                DoMeleeAttackIfReady();
            }
            else if (ballLightningEnabled)
            {
                if (Unit* target = SelectTarget(SelectTargetMethod::MaxThreat))
                {
                    int32 customBallLightningDamage = 6000;
                    me->CastCustomSpell(target, SPELL_BALL_LIGHTNING, &customBallLightningDamage, 0, 0, false);
                }
            }
        }
    };
};

// ---------------------------------------------------------------------
// Shared, per-Map bot plan storage (no cross-map globals).
// ---------------------------------------------------------------------
namespace ThaddiusBotPlan
{
    enum Side : uint8 { SIDE_FEUGEN = 0, SIDE_STALAGG = 1 };

    struct Plan
    {
        bool   initialized = false;
        ObjectGuid stalaggGuid;
        ObjectGuid feugenGuid;

        // assignments
        ObjectGuid tankOnFeugen;      // bot tank assigned to Feugen (if any)
        ObjectGuid tankOnStalagg;     // bot tank assigned to Stalagg (if any)

        // DPS/Healers (kept simple: all non-tank bots get evenly split)
        std::vector<ObjectGuid> healersFeugen;
        std::vector<ObjectGuid> healersStalagg;
        std::vector<ObjectGuid> dpsFeugen;
        std::vector<ObjectGuid> dpsStalagg;

        // anchors and radius (Z of anchors is preserved on teleport)
        Position anchorFeugen;
        Position anchorStalagg;

        // NEW: separate spreads so ranged/healers don’t get cleaved
        float    teleRadiusMelee = 8.0f;   // default if config missing
        float    teleRadiusRanged = 18.0f;  // default if config missing

        // legacy single-radius (kept for backward compat if you still set it)
        float    teleRadius = 10.0f;

        // remember the player who pulled (for single tank logic)
        ObjectGuid pullerGuid;
    };

    // Key by Map* (map thread == single thread per map; safe)
    static std::unordered_map<Map*, Plan> s_Plans;

    static Plan& GetPlan(Map* m) { return s_Plans[m]; }

    static void ClearPlan(Map* m)
    {
        auto it = s_Plans.find(m);
        if (it != s_Plans.end())
            s_Plans.erase(it);
    }

    // ---- role helpers ----
    static bool IsBotTank(Creature* c)
    {
        if (!c || !c->IsNPCBot()) return false;
        if (bot_ai* ai = c->GetBotAI())
            return ai->HasRole(BOT_ROLE_TANK) || ai->IsTank(c);
        return false;
    }
    static bool IsBotHealer(Creature* c)
    {
        if (!c || !c->IsNPCBot()) return false;
        if (bot_ai* ai = c->GetBotAI())
            return ai->HasRole(BOT_ROLE_HEAL);
        return false;
    }
    static bool IsBotDps(Creature* c)
    {
        if (!c || !c->IsNPCBot()) return false;
        if (bot_ai* ai = c->GetBotAI())
            return ai->HasRole(BOT_ROLE_DPS);
        return false;
    }

    // Sample random XY point within radius around anchor; keep Z and orient unchanged.
    static Position RandomPointNear(Position const& anchor, float radius)
    {
        static thread_local std::mt19937 rng(std::random_device{}());
        std::uniform_real_distribution<float> dAng(0.0f, float(2.0 * M_PI));
        std::uniform_real_distribution<float> dR(0.0f, radius);

        float ang = dAng(rng);
        float r = dR(rng);

        Position p;
        p.m_positionX = anchor.GetPositionX() + std::cos(ang) * r;
        p.m_positionY = anchor.GetPositionY() + std::sin(ang) * r;
        p.m_positionZ = anchor.GetPositionZ(); // keep Z
        p.m_orientation = anchor.GetOrientation();
        return p;
    }

    // Teleport + STAY (no forced StartAttack; user requested to script that elsewhere)
    static void TeleAndHold(Creature* bot, Position const& dest)
    {
        if (!bot || !bot->IsNPCBot()) return;
        if (!bot->IsAlive())          return;

        bot->NearTeleportTo(dest.GetPositionX(), dest.GetPositionY(), dest.GetPositionZ(), dest.GetOrientation());

        if (bot_ai* ai = bot->GetBotAI())
        {
            ai->SetBotCommandState(BOT_COMMAND_STAY);
        }
    }

    static void TeleTankOn(Creature* botTank, Creature* boss)
    {
        if (!botTank || !boss) return;
        Position p = boss->GetPosition();
        TeleAndHold(botTank, p);
    }

    // Even split utility
    static void EvenSplit(std::vector<Creature*>& src, std::vector<ObjectGuid>& outA, std::vector<ObjectGuid>& outB)
    {
        size_t total = src.size();
        outA.reserve(outA.size() + (total + 1) / 2);
        outB.reserve(outB.size() + total / 2);
        for (size_t i = 0; i < total; ++i)
            (i % 2 == 0 ? outA : outB).push_back(src[i]->GetGUID());
    }

    static Player* PickPuller(Map* m)
    {
        if (!m) return nullptr;
        auto const& players = m->GetPlayers();
        for (auto const& it : players)
            if (Player* p = it.GetSource())
                if (p->IsInWorld())
                    return p;
        return nullptr;
    }

    // Build plan at first engage
    static void BuildPlan(Creature* whoEngaged, Creature* stalagg, Creature* feugen)
    {
        if (!whoEngaged || !stalagg || !feugen) return;
        Map* map = whoEngaged->GetMap();
        Plan& plan = GetPlan(map);
        if (plan.initialized) return;

        plan.stalaggGuid = stalagg->GetGUID();
        plan.feugenGuid = feugen->GetGUID();

        // anchors: from config or boss homes
        auto getConf = [](char const* key, float def) -> float
            {
                return sConfigMgr->GetOption<float>(key, def);
            };

        Position hFeu = feugen->GetHomePosition();
        Position hSta = stalagg->GetHomePosition();

        Position confFeu, confSta;
        confFeu.Relocate(
            getConf("NpcBots.Thaddius.LeftAnchor.X", hFeu.GetPositionX()),
            getConf("NpcBots.Thaddius.LeftAnchor.Y", hFeu.GetPositionY()),
            getConf("NpcBots.Thaddius.LeftAnchor.Z", hFeu.GetPositionZ()),
            0.0f);
        confSta.Relocate(
            getConf("NpcBots.Thaddius.RightAnchor.X", hSta.GetPositionX()),
            getConf("NpcBots.Thaddius.RightAnchor.Y", hSta.GetPositionY()),
            getConf("NpcBots.Thaddius.RightAnchor.Z", hSta.GetPositionZ()),
            0.0f);

        plan.anchorFeugen = confFeu;
        plan.anchorStalagg = confSta;

        // Legacy radius (kept for compatibility if already configured)
        plan.teleRadius = getConf("NpcBots.Thaddius.TeleportRadius", 10.0f);

        // NEW: separate spreads for melee vs ranged (healers use ranged)
        plan.teleRadiusMelee = getConf("NpcBots.Thaddius.MeleeSpread", 8.0f);
        plan.teleRadiusRanged = getConf("NpcBots.Thaddius.RangedSpread", 18.0f);

        // collect bots in the raid: iterate map players and their BotMgr groups
        std::vector<Creature*> tanks, heals, dps;
        auto const& players = map->GetPlayers();
        for (auto const& it : players)
        {
            Player* plr = it.GetSource();
            if (!plr || !plr->IsInWorld())
                continue;

            for (Unit* member : BotMgr::GetAllGroupMembers(plr))
            {
                if (!member || !member->IsAlive() || !member->IsInWorld())
                    continue;
                if (member->FindMap() != map)
                    continue;

                Creature* bot = member->ToCreature();
                if (!bot || !bot->IsNPCBot())
                    continue;

                if (IsBotTank(bot))        tanks.push_back(bot);
                else if (IsBotHealer(bot)) heals.push_back(bot);
                else if (IsBotDps(bot))    dps.push_back(bot);
            }
        }

        // Choose tanks: ideal = 2
        Creature* tankA = nullptr;
        Creature* tankB = nullptr;

        if (tanks.size() >= 2)
        {
            tankA = tanks[0];
            tankB = tanks[1];
        }
        else if (tanks.size() == 1)
        {
            tankA = tanks[0]; // decide side below
        }

        // Decide single tank side: farthest boss from puller (or whoEngaged)
        Player* puller = whoEngaged->GetThreatMgr().GetCurrentVictim() && whoEngaged->GetThreatMgr().GetCurrentVictim()->GetCharmerOrOwnerPlayerOrPlayerItself()
            ? whoEngaged->GetThreatMgr().GetCurrentVictim()->GetCharmerOrOwnerPlayerOrPlayerItself()
            : PickPuller(map);

        plan.pullerGuid = puller ? puller->GetGUID() : ObjectGuid::Empty;

        if (tankA && !tankB)
        {
            float dFeu = puller ? puller->GetDistance(feugen) : 0.0f;
            float dSta = puller ? puller->GetDistance(stalagg) : 0.0f;
            if (dFeu >= dSta)
                plan.tankOnFeugen = tankA->GetGUID();
            else
                plan.tankOnStalagg = tankA->GetGUID();
        }
        else if (tankA && tankB)
        {
            plan.tankOnFeugen = tankA->GetGUID();
            plan.tankOnStalagg = tankB->GetGUID();
        }

        // split healers evenly
        EvenSplit(heals, plan.healersFeugen, plan.healersStalagg);
        // split DPS evenly
        EvenSplit(dps, plan.dpsFeugen, plan.dpsStalagg);

        plan.initialized = true;
    }

    // Execute the placement/teleport + focus after plan build
    // NOTE: ctx must be a WorldObject on the same Map (e.g. 'me' from the boss AI)
    static void ExecutePlacement(WorldObject* ctx)
    {
        if (!ctx) return;
        Map* map = ctx->GetMap();
        Plan& plan = GetPlan(map);
        if (!plan.initialized) return;

        Creature* stalagg = ObjectAccessor::GetCreature(*ctx, plan.stalaggGuid);
        Creature* feugen = ObjectAccessor::GetCreature(*ctx, plan.feugenGuid);
        if (!stalagg || !feugen) return;

        // Tanks on bosses
        if (Creature* tFeu = ObjectAccessor::GetCreature(*ctx, plan.tankOnFeugen))
            TeleTankOn(tFeu, feugen);
        if (Creature* tSta = ObjectAccessor::GetCreature(*ctx, plan.tankOnStalagg))
            TeleTankOn(tSta, stalagg);

        // Healers/DPS to random points near anchors, STAY
        auto teleSide = [&](std::vector<ObjectGuid> const& guids, Position const& anchor, bool isHealerList)
            {
                for (ObjectGuid g : guids)
                {
                    if (Creature* bot = ObjectAccessor::GetCreature(*ctx, g))
                    {
                        float useRadius = plan.teleRadiusMelee;

                        if (isHealerList)
                        {
                            // Healers always use ranged spread
                            useRadius = plan.teleRadiusRanged;
                        }
                        else
                        {
                            // DPS: pick by role (ranged vs melee)
                            if (bot_ai* ai = bot->GetBotAI())
                                useRadius = ai->HasRole(BOT_ROLE_RANGED) ? plan.teleRadiusRanged : plan.teleRadiusMelee;
                            else
                                useRadius = plan.teleRadiusMelee;
                        }

                        Position p = RandomPointNear(anchor, useRadius);
                        TeleAndHold(bot, p);
                    }
                }
            };

        // Healers -> ranged spread; DPS split by their ranged/melee role
        teleSide(plan.healersFeugen, plan.anchorFeugen,  /*isHealerList=*/true);
        teleSide(plan.healersStalagg, plan.anchorStalagg, /*isHealerList=*/true);
        teleSide(plan.dpsFeugen, plan.anchorFeugen,  /*isHealerList=*/false);
        teleSide(plan.dpsStalagg, plan.anchorStalagg, /*isHealerList=*/false);
    }

    // Swap tanks’ focus marker on plan (Magnetic Pull). Only tanks are affected here.
    static void SwapTanks(WorldObject* ctx)
    {
        if (!ctx) return;
        Map* map = ctx->GetMap();
        Plan& plan = GetPlan(map);
        if (!plan.initialized) return;

        std::swap(plan.tankOnFeugen, plan.tankOnStalagg);

        // Teleport tanks onto the new boss as well:
        Creature* stalagg = ObjectAccessor::GetCreature(*ctx, plan.stalaggGuid);
        Creature* feugen = ObjectAccessor::GetCreature(*ctx, plan.feugenGuid);
        Creature* tFeu = ObjectAccessor::GetCreature(*ctx, plan.tankOnFeugen);
        Creature* tSta = ObjectAccessor::GetCreature(*ctx, plan.tankOnStalagg);

        if (tFeu && feugen) TeleTankOn(tFeu, feugen);
        if (tSta && stalagg) TeleTankOn(tSta, stalagg);
    }

    static void ReturnAllBotsToFollow(Map* map)
    {
        if (!map) return;

        auto const& players = map->GetPlayers();
        for (auto const& it : players)
        {
            Player* plr = it.GetSource();
            if (!plr || !plr->IsInWorld())
                continue;

            for (Unit* member : BotMgr::GetAllGroupMembers(plr))
            {
                if (!member || !member->IsAlive() || !member->IsInWorld())
                    continue;
                if (member->FindMap() != map)
                    continue;

                Creature* bot = member->ToCreature();
                if (!bot || !bot->IsNPCBot())
                    continue;

                if (bot_ai* ai = bot->GetBotAI())
                    ai->SetBotCommandState(BOT_COMMAND_FOLLOW);
            }
        }
    }
}

// ============================================================================
// Boss AI (Stalagg/Feugen) with bot plan hooks and linked health
// ============================================================================
class boss_thaddius_summon_40 : public CreatureScript
{
public:
    boss_thaddius_summon_40() : CreatureScript("boss_thaddius_summon_40") {}

    struct boss_thaddius_summon_40AI : public ScriptedAI
    {
        explicit boss_thaddius_summon_40AI(Creature* c) : ScriptedAI(c) {}

        EventMap events;
        uint32 pullTimer{};
        uint32 visualTimer{};
        bool overload{};
        ObjectGuid myCoil;

        // partner cache for linked health
        ObjectGuid _partnerCachedGuid;

        Creature* GetPartner() const
        {
            InstanceScript* inst = me->GetInstanceScript();
            if (!inst) return nullptr;
            if (me->GetEntry() == NPC_STALAGG_40)
                return inst->GetCreature(DATA_FEUGEN_BOSS);
            else
                return inst->GetCreature(DATA_STALAGG_BOSS);
        }

        void Reset() override
        {
            pullTimer = 0;
            visualTimer = 1;
            overload = false;
            events.Reset();
            me->SetControlled(false, UNIT_STATE_STUNNED);

            if (Creature* cr = me->FindNearestCreature(NPC_TESLA_COIL, 150.0f))
            {
                cr->CastSpell(cr, me->GetEntry() == NPC_STALAGG_40 ? SPELL_STALAGG_CHAIN : SPELL_FEUGEN_CHAIN, false);
                cr->SetImmuneToPC(false);
                myCoil = cr->GetGUID();
            }

            if (Creature* partner = GetPartner())
                _partnerCachedGuid = partner->GetGUID();
            else
                _partnerCachedGuid.Clear();

            // Clear plan if both go back to idle (we’ll rebuild on engage)
            if (!me->IsInCombat() && me->GetMap())
                ThaddiusBotPlan::ClearPlan(me->GetMap());
        }

        void EnterEvadeMode(EvadeReason why) override
        {
            me->SetControlled(false, UNIT_STATE_STUNNED);
            ScriptedAI::EnterEvadeMode(why);
        }

        void JustEngagedWith(Unit* who) override
        {
            me->SetInCombatWithZone();

            if (Creature* cr = me->FindNearestCreature(NPC_TESLA_COIL, 150.f, true))
                myCoil = cr->GetGUID();

            if (me->GetEntry() == NPC_STALAGG_40)
            {
                events.ScheduleEvent(EVENT_MINION_POWER_SURGE, 10s);
                Talk(SAY_STAL_AGGRO);
            }
            else
            {
                events.ScheduleEvent(EVENT_MINION_STATIC_FIELD, 5s);
                Talk(SAY_FEUG_AGGRO);
            }
            events.ScheduleEvent(EVENT_MINION_CHECK_DISTANCE, 5s);

            if (me->GetEntry() == NPC_STALAGG_40) // sync event scheduled once
                events.ScheduleEvent(EVENT_MINION_MAGNETIC_PULL, 20s);

            if (Creature* cr = me->GetInstanceScript()->GetCreature(DATA_THADDIUS_BOSS))
            {
                cr->AI()->AttackStart(who);
                cr->AddThreat(who, 10.0f);
            }

            if (Creature* partner = GetPartner())
                _partnerCachedGuid = partner->GetGUID();

            // -------- BOT ORCHESTRATION (build + execute placement once) --------
            Creature* stalagg = (me->GetEntry() == NPC_STALAGG_40) ? me : GetPartner();
            Creature* feugen = (me->GetEntry() == NPC_FEUGEN_40) ? me : GetPartner();
            if (stalagg && feugen)
            {
                ThaddiusBotPlan::BuildPlan(me, stalagg, feugen);
                ThaddiusBotPlan::ExecutePlacement(me); // pass WorldObject context
            }
        }

        void DoAction(int32 param) override
        {
            if (param == ACTION_MAGNETIC_PULL)
            {
                pullTimer = 1;
                me->SetControlled(true, UNIT_STATE_STUNNED);

                // Also swap the bot tanks' sides (no StartAttack here).
                ThaddiusBotPlan::SwapTanks(me);
            }
            else if (param == ACTION_RESTORE)
            {
                if (!me->IsAlive())
                {
                    me->Respawn();
                    me->SetInCombatWithZone();
                    Talk(me->GetEntry() == NPC_STALAGG_40 ? EMOTE_STAL_REVIVE : EMOTE_FEUG_REVIVE);
                }
                else
                {
                    me->SetHealth(me->GetMaxHealth());
                }
            }
        }

        // ---------- Linked Health ----------
        void DamageTaken(Unit* attacker, uint32& damage, DamageEffectType /*dtype*/, SpellSchoolMask /*school*/) override
        {
            if (!damage) return;

            Creature* partner = nullptr;
            if (_partnerCachedGuid)
                partner = ObjectAccessor::GetCreature(*me, _partnerCachedGuid);
            if (!partner)
                partner = GetPartner();
            if (partner && !_partnerCachedGuid)
                _partnerCachedGuid = partner->GetGUID();

            if (!partner || !partner->IsAlive() || partner->FindMap() != me->FindMap())
                return;

            uint32 pHP = partner->GetHealth();
            if (damage >= pHP)
                Unit::Kill(attacker ? attacker : me, partner);
            else
                partner->SetHealth(pHP - damage);
        }

        void JustDied(Unit* killer) override
        {
            Talk(me->GetEntry() == NPC_STALAGG_40 ? SAY_STAL_DEATH : SAY_FEUG_DEATH);
            Talk(me->GetEntry() == NPC_STALAGG_40 ? EMOTE_STAL_DEATH : EMOTE_FEUG_DEATH);

            if (Creature* partner = GetPartner())
            {
                if (partner->IsAlive())
                    Unit::Kill(killer ? killer : me, partner);
            }

            if (Creature* cr = me->GetInstanceScript()->GetCreature(DATA_THADDIUS_BOSS))
                cr->AI()->DoAction(ACTION_SUMMON_DIED);

            // >>> release bots from STAY back to FOLLOW and clear the plan
            if (Map* m = me->GetMap())
            {
                ThaddiusBotPlan::ReturnAllBotsToFollow(m);
                ThaddiusBotPlan::ClearPlan(m);
            }
        }

        void KilledUnit(Unit* who) override
        {
            if (!who->IsPlayer())
                return;

            if (!urand(0, 2))
                Talk(me->GetEntry() == NPC_STALAGG_40 ? SAY_STAL_SLAY : SAY_FEUG_SLAY);

            me->GetInstanceScript()->StorePersistentData(/*PERSISTENT_DATA_IMMORTAL_FAIL*/ 0, 1);
        }

        void UpdateAI(uint32 diff) override
        {
            if (visualTimer)
            {
                visualTimer += diff;
                if (visualTimer >= 3000)
                {
                    visualTimer = 0;
                    if (Creature* cr = me->FindNearestCreature(NPC_TESLA_COIL, 150.0f))
                        cr->CastSpell(cr, me->GetEntry() == NPC_STALAGG_40 ? SPELL_STALAGG_CHAIN : SPELL_FEUGEN_CHAIN, false);
                }
            }

            if (!UpdateVictim())
                return;

            if (pullTimer) // disable AI during pull
            {
                pullTimer += diff;
                if (pullTimer >= 3000)
                {
                    me->SetControlled(false, UNIT_STATE_STUNNED);
                    pullTimer = 0;
                }
                return;
            }

            events.Update(diff);
            if (me->HasUnitState(UNIT_STATE_CASTING))
                return;

            switch (events.ExecuteEvent())
            {
            case EVENT_MINION_POWER_SURGE:
                me->CastSpell(me, SPELL_POWER_SURGE, false);
                events.Repeat(19s);
                break;

            case EVENT_MINION_STATIC_FIELD:
                me->CastSpell(me, SPELL_STATIC_FIELD, false);
                events.Repeat(3s);
                break;

            case EVENT_MINION_MAGNETIC_PULL:
            {
                events.Repeat(20s);

                // Built-in threat swap, then retarget bot tanks sides:
                if (Creature* feugen = me->GetInstanceScript()->GetCreature(DATA_FEUGEN_BOSS))
                {
                    if (!feugen->IsAlive() || !feugen->GetVictim() || !me->GetVictim())
                        break;

                    float threatFeugen = feugen->GetThreatMgr().GetThreat(feugen->GetVictim());
                    float threatStalagg = me->GetThreatMgr().GetThreat(me->GetVictim());
                    Unit* tankFeugen = feugen->GetVictim();
                    Unit* tankStalagg = me->GetVictim();

                    feugen->GetThreatMgr().ModifyThreatByPercent(tankFeugen, -100);
                    feugen->AddThreat(tankStalagg, threatFeugen);
                    feugen->CastSpell(tankStalagg, SPELL_MAGNETIC_PULL, true);
                    feugen->AI()->DoAction(ACTION_MAGNETIC_PULL);

                    me->GetThreatMgr().ModifyThreatByPercent(tankStalagg, -100);
                    me->AddThreat(tankFeugen, threatStalagg);
                    me->CastSpell(tankFeugen, SPELL_MAGNETIC_PULL, true);
                    DoAction(ACTION_MAGNETIC_PULL);

                    // swap bot tanks now (DPS/heal remain assigned)
                    ThaddiusBotPlan::SwapTanks(me);
                }
                break;
            }

            case EVENT_MINION_CHECK_DISTANCE:
            {
                if (Creature* cr = ObjectAccessor::GetCreature(*me, myCoil))
                {
                    if (!me->GetHomePosition().IsInDist(me, 28) && me->IsInCombat())
                    {
                        if (!overload)
                        {
                            overload = true;
                            cr->AI()->Talk(EMOTE_TESLA_LINK_BREAKS);
                            me->RemoveAurasDueToSpell(me->GetEntry() == NPC_STALAGG_40 ? SPELL_STALAGG_CHAIN : SPELL_FEUGEN_CHAIN);
                            cr->InterruptNonMeleeSpells(true);
                        }
                        if (Unit* target = SelectTarget(SelectTargetMethod::Random, 0, 1000.f, true))
                        {
                            cr->CastStop(SPELL_TESLA_SHOCK);
                            int32 damage = 4374;
                            cr->CastCustomSpell(target, SPELL_TESLA_SHOCK, &damage, 0, 0, true);
                        }
                        events.Repeat(1500ms);
                        break;
                    }
                    else
                    {
                        overload = false;
                        cr->CastSpell(cr, me->GetEntry() == NPC_STALAGG_40 ? SPELL_STALAGG_CHAIN : SPELL_FEUGEN_CHAIN, false);
                    }
                }
                events.Repeat(5s);
                break;
            }
            }

            DoMeleeAttackIfReady();
        }
    };

    CreatureAI* GetAI(Creature* creature) const override
    {
        return new boss_thaddius_summon_40AI(creature);
    }
};

class spell_thaddius_pos_neg_charge : public SpellScript
{
    PrepareSpellScript(spell_thaddius_pos_neg_charge);

    // Treat Charge and Polarity as synonyms for "side"
    static bool IsPositiveId(uint32 id)
    {
        return id == SPELL_POSITIVE_CHARGE || id == SPELL_POSITIVE_POLARITY;
    }
    static bool IsNegativeId(uint32 id)
    {
        return id == SPELL_NEGATIVE_CHARGE || id == SPELL_NEGATIVE_POLARITY;
    }
    static bool HasPositive(Unit* u)
    {
        return u->HasAura(SPELL_POSITIVE_CHARGE) || u->HasAura(SPELL_POSITIVE_POLARITY);
    }
    static bool HasNegative(Unit* u)
    {
        return u->HasAura(SPELL_NEGATIVE_CHARGE) || u->HasAura(SPELL_NEGATIVE_POLARITY);
    }

    bool Validate(SpellInfo const* /*spellInfo*/) override
    {
        // Slightly broader validate so we’re safe on both sides
        return ValidateSpellInfo({
            SPELL_POSITIVE_CHARGE, SPELL_POSITIVE_CHARGE_STACK,
            SPELL_NEGATIVE_CHARGE, SPELL_NEGATIVE_CHARGE_STACK,
            SPELL_POSITIVE_POLARITY, SPELL_NEGATIVE_POLARITY
            });
    }

    void HandleTargets(std::list<WorldObject*>& targets)
    {
        Unit* caster = GetCaster();
        if (!caster)
            return;

        // which side are we processing this tick for?
        const uint32 trigId = GetTriggeringSpell() ? GetTriggeringSpell()->Id : 0;
        const bool trigPos = (trigId == SPELL_POSITIVE_CHARGE || trigId == SPELL_POSITIVE_POLARITY);

        auto hasPositive = [](Unit* u) -> bool {
            return u && (u->HasAura(SPELL_POSITIVE_CHARGE) || u->HasAura(SPELL_POSITIVE_POLARITY));
            };
        auto hasNegative = [](Unit* u) -> bool {
            return u && (u->HasAura(SPELL_NEGATIVE_CHARGE) || u->HasAura(SPELL_NEGATIVE_POLARITY));
            };
        auto sameSide = [&](Unit* u) -> bool {
            return u && u->IsAlive() && (trigPos ? hasPositive(u) : hasNegative(u));
            };
        auto isNPCBot = [](Unit* u) -> bool {
            if (!u || u->GetTypeId() != TYPEID_UNIT) return false;
            if (Creature* c = u->ToCreature()) return c->IsNPCBot();
            return false;
            };
        auto containsGuid = [&](ObjectGuid const& g) -> bool {
            if (g == caster->GetGUID())
                return true;
            for (WorldObject* w : targets)
                if (w && w->GetGUID() == g)
                    return true;
            return false;
            };

        uint8 count = 0;

        // 1) Count players AND NPCBots already in the spell’s ally-area target list
        for (WorldObject* w : targets)
        {
            Unit* u = w ? w->ToUnit() : nullptr;
            if (!u || u->GetGUID() == caster->GetGUID())
                continue;

            // Same side? Count if a player or an NPCBot.
            if (sameSide(u) && (u->IsPlayer() || isNPCBot(u)))
                ++count;
        }

        // 2) Safety pass: manually add nearby NPCBots (some spell targetters only include players)
        float radius = GetSpellInfo()->Effects[EFFECT_0].CalcRadius(caster);
        if (radius <= 0.f)
            radius = 10.f; // fallback

        if (Map* map = caster->GetMap())
        {
            auto const& players = map->GetPlayers();
            for (auto const& it : players)
            {
                Player* plr = it.GetSource();
                if (!plr || !plr->IsInWorld())
                    continue;

                // Pull bots from BotMgr groups; skip ones already in 'targets'
                for (Unit* member : BotMgr::GetAllGroupMembers(plr))
                {
                    Creature* bot = member ? member->ToCreature() : nullptr;
                    if (!bot || !bot->IsNPCBot())
                        continue;
                    if (!bot->IsAlive() || bot->FindMap() != map)
                        continue;
                    if (containsGuid(bot->GetGUID()))
                        continue; // avoid double count
                    if (caster->GetDistance(bot) > radius)
                        continue;
                    // optional visibility/phase check, mirrors your other code style
                    if (!(caster->CanSeeOrDetect(bot) && bot->InSamePhase(caster)))
                        continue;

                    if (sameSide(bot))
                        ++count;
                }
            }
        }

        if (count)
        {
            uint32 stackSpell = trigPos ? SPELL_POSITIVE_CHARGE_STACK : SPELL_NEGATIVE_CHARGE_STACK;
            caster->SetAuraStack(stackSpell, caster, count);
        }
    }

    void HandleDamage(SpellEffIndex /*effIndex*/)
    {
        if (!GetTriggeringSpell())
            return;

        Unit* target = GetHitUnit();
        if (!target)
            return;

        const uint32 trigId = GetTriggeringSpell()->Id;
        const bool sameSide =
            (IsPositiveId(trigId) && HasPositive(target)) ||
            (IsNegativeId(trigId) && HasNegative(target));

        // No damage to same-side targets, and (as in your current code) no damage to non-players.
        if (sameSide || !target->IsPlayer())
        {
            SetHitDamage(0);
        }
        else
        {
            // Opposite side: flag the fail and apply tuned damage
            if (target->GetInstanceScript())
                target->GetInstanceScript()->SetData(DATA_CHARGES_CROSSED, 0);

            if (target->GetMap()->GetDifficulty() == RAID_DIFFICULTY_10MAN_HEROIC)
                SetHitDamage(2000); // your Naxx40 tuning
            // else leave whatever base damage is configured for other modes
        }
    }

    void Register() override
    {
        OnEffectHitTarget += SpellEffectFn(spell_thaddius_pos_neg_charge::HandleDamage, EFFECT_0, SPELL_EFFECT_SCHOOL_DAMAGE);
        OnObjectAreaTargetSelect += SpellObjectAreaTargetSelectFn(spell_thaddius_pos_neg_charge::HandleTargets, EFFECT_0, TARGET_UNIT_SRC_AREA_ALLY);
    }
};

class spell_thaddius_polarity_shift : public SpellScript
{
    PrepareSpellScript(spell_thaddius_polarity_shift);

    bool Validate(SpellInfo const* /*spell*/) override
    {
        return ValidateSpellInfo({ SPELL_POSITIVE_POLARITY, SPELL_NEGATIVE_POLARITY });
    }

    void HandleDummy(SpellEffIndex /* effIndex */)
    {
        Unit* caster = GetCaster();
        if (Unit* target = GetHitUnit())
        {
            target->RemoveAurasDueToSpell(SPELL_POSITIVE_CHARGE_STACK);
            target->RemoveAurasDueToSpell(SPELL_NEGATIVE_CHARGE_STACK);
            target->CastSpell(target, roll_chance_i(50) ? SPELL_POSITIVE_POLARITY : SPELL_NEGATIVE_POLARITY, true, nullptr, nullptr, caster->GetGUID());
        }
    }

    void HandleAfterCast()
    {
        if (Unit* uCaster = GetCaster())
        {
            if (Creature* caster = uCaster->ToCreature())
            {
                const uint32 e = caster->GetEntry();
                if (e == 15928 || e == 29448 || e == 351000)
                {
                    caster->AI()->Talk(SAY_ELECT);
                    caster->AI()->Talk(EMOTE_POLARITY_SHIFTED);

                    // Push bots to their polarity “send” spots
                    if (caster->GetMapId() == 533) // Naxxramas
                        ThaddiusBotPhase::SendBotsToPolaritySpots(caster->GetMap());
                }
            }
        }
    }

    void Register() override
    {
        OnEffectHitTarget += SpellEffectFn(spell_thaddius_polarity_shift::HandleDummy, EFFECT_0, SPELL_EFFECT_DUMMY);
        AfterCast += SpellCastFn(spell_thaddius_polarity_shift::HandleAfterCast);
    }
};

void AddSC_boss_custom_thaddius_40()
{
    new boss_thaddius_40();
    new boss_thaddius_summon_40();
    RegisterSpellScript(spell_thaddius_pos_neg_charge);
    RegisterSpellScript(spell_thaddius_polarity_shift);
}
