/*
 * AzerothCore - Naxxramas (Sapphiron 40) — cleaned & structured
 */

#include "Player.h"
#include "ScriptMgr.h"
#include "ScriptedCreature.h"
#include "SpellScript.h"
#include "ObjectAccessor.h"
#include "SpellInfo.h"
#include "Map.h"
#include "Unit.h"
#include "ObjectGuid.h"

 // NPCBots
#include "bot_ai.h"
#include "botmgr.h"

#include "../../modules/mod-individual-progression/src/naxx40Scripts/naxxramas.h"

#include <string>

using namespace std::chrono_literals;

namespace DBMFTABotCallouts
{
    Creature* AsNPCBotCreature(Unit* unit);
    uint32 GetCooldownMs();
    void AnnounceDebuffOnMeForModule(Creature* bot, uint32 spellId, char const* moduleFolder, char const* moduleId, std::string const& mechanicName, uint32 cooldownMs = 5000);
}

namespace Sapp40
{
    // Yells / emotes (reusing the original enum values)
    enum Yells
    {
        EMOTE_AIR_PHASE = 0,
        EMOTE_GROUND_PHASE = 1,
        EMOTE_BREATH = 2,
        EMOTE_ENRAGE = 3
    };

    // Spells
    enum Spells
    {
        SPELL_FROST_AURA = 28531,
        SPELL_CLEAVE = 19983,
        SPELL_TAIL_SWEEP = 15847,
        SPELL_SUMMON_BLIZZARD = 28560,
        SPELL_LIFE_DRAIN = 28542,
        SPELL_BERSERK = 26662,

        // Ice block flow
        SPELL_ICEBOLT_CAST = 28526,
        SPELL_ICEBOLT_TRIGGER = 28522,
        SPELL_FROST_MISSILE = 30101,
        SPELL_FROST_EXPLOSION = 28524,

        // Visuals
        SPELL_SAPPHIRON_DIES = 29357,

        // Convenience for bots
        SPELL_MAJOR_HEALTHSTONE = 23477,
        SPELL_GREATER_FROST_PROTECTION_POTION = 17544,
        SPELL_STAMINA_SCROLL = 12178,
        SPELL_SPIRIT_SCROLL = 12177,
        SPELL_MAGIC_RESISTANCE_POTION = 11364,
    };

    // Events
    enum Events
    {
        EVENT_BERSERK = 1,
        EVENT_CLEAVE,
        EVENT_TAIL_SWEEP,
        EVENT_LIFE_DRAIN,
        EVENT_BLIZZARD,
        EVENT_FLIGHT_START,
        EVENT_FLIGHT_LIFTOFF,
        EVENT_FLIGHT_ICEBOLT,
        EVENT_FLIGHT_BREATH,
        EVENT_FLIGHT_EXPLOSION,
        EVENT_FLIGHT_START_LAND,
        EVENT_LAND,
        EVENT_GROUND,
        EVENT_HUNDRED_CLUB,
        EVENT_MOVE_BEHIND_ICEBLOCKS
    };

    // Misc / IDs
    enum Misc
    {
        GO_ICE_BLOCK = 181247,
        NPC_BLIZZARD = 16474,

        POINT_CENTER = 1
    };

    // Safety / geometry
    static constexpr float kRoomCenterX = 3523.5f;
    static constexpr float kRoomCenterY = -5235.3f;
    static constexpr float kRoomCenterZ = 137.6f;
    static constexpr float kRoomMaxDist = 100.0f;

    // Which Sapphiron is this
    inline bool IsNaxx40Sapp(uint32 entry) { return entry == NPC_SAPPHIRON_40; }

    // Predefined bot staging positions used before the air phase
    enum PosIndex
    {
        POSITION_1, POSITION_2, POSITION_3, POSITION_4, POSITION_5, POSITION_6,
        POSITION_7, POSITION_8, POSITION_9, POSITION_10, POSITION_11, POSITION_12,
        POSITION_13, POSITION_14, POSITION_15, POSITION_16, POSITION_17, POSITION_18,
        POSITION_19, POSITION_20, POSITION_21, POSITION_22, POSITION_23, POSITION_24,
        MAX_POSITIONS
    };

    const Position kStagePos[MAX_POSITIONS] =
    {
        {3501.8896f, -5285.8276f, 138.11661f,  -0.97883719f},
        {3517.4492f, -5287.2480f, 138.11185f,   0.34032544f},
        {3531.1570f, -5286.6069f, 138.11717f,   2.49771619f},
        {3549.0439f, -5279.4028f, 137.80981f,   1.76804709f},
        {3553.9663f, -5290.6050f, 137.63631f,   0.43171513f},
        {3537.3223f, -5296.2471f, 138.03822f,   0.32682890f},
        {3526.3320f, -5300.8296f, 138.12173f,  -2.08108544f},
        {3514.6770f, -5299.4976f, 138.11160f,   0.03419855f},
        {3498.8320f, -5297.5244f, 138.11734f,   6.15929508f},
        {3486.9573f, -5289.1265f, 138.12460f,   2.66584158f},
        {3472.8562f, -5277.2910f, 137.72737f,   5.99721718f},
        {3545.0686f, -5250.6963f, 137.59770f,   0.81440634f},
        {3532.7693f, -5253.7383f, 137.31000f,   3.26483178f},
        {3521.8782f, -5257.1787f, 137.29755f,   1.34343648f},
        {3509.6099f, -5255.1914f, 137.29755f,   4.02165031f},
        {3495.3904f, -5248.5596f, 137.53215f,   5.96859121f},
        {3543.9463f, -5269.5532f, 137.99829f,   5.18997717f},
        {3530.7158f, -5275.2695f, 138.11015f,  -0.16509318f},
        {3520.2029f, -5274.6108f, 138.10921f,   0.45487180f},
        {3507.2654f, -5272.9556f, 138.11066f,   0.31121501f},
        {3494.7812f, -5270.3691f, 138.11226f,  -0.57816124f},
        {3487.4573f, -5260.7168f, 137.99457f,   0.65698928f},
        {3477.4175f, -5267.8799f, 137.78506f,   0.60288703f},
        {3490.2083f, -5278.6636f, 138.11826f,   2.34277630f}
    };

    // Helpers -----------------------------------------------------------------

    template <class Container>
    inline auto PickRandom(Container& c) -> typename Container::value_type
    {
        if (c.empty())
            return typename Container::value_type{};
        auto it = c.begin();
        std::advance(it, urand(0, static_cast<uint32>(c.size() - 1)));
        return *it;
    }

    inline bool InRoomBounds(Unit const* me)
    {
        return me->GetExactDist(kRoomCenterX, kRoomCenterY, kRoomCenterZ) <= kRoomMaxDist;
    }

    inline bool IsNPCBot(Unit const* unit)
    {
        return unit && unit->GetTypeId() == TYPEID_UNIT && unit->ToCreature() && unit->ToCreature()->IsNPCBot();
    }

    inline void SafeInterrupt(Unit* u)
    {
        if (!u) return;
        if (u->IsNonMeleeSpellCast(false, false, false, false, false))
            u->InterruptNonMeleeSpells(false, 0, true, false);
    }

    inline void BotMoveTo(Creature* c, Position const& p)
    {
        if (!c || !c->IsAlive() || !c->IsNPCBot()) return;
        if (bot_ai* ai = c->GetBotAI())
            ai->MoveToSendPosition(p);
    }

    // Enumerate all units (players + creatures) in radius, then prune in-place with predicate
    template <class Pred>
    void CollectUnits(Unit* center, float radius, std::list<Unit*>& out, Pred&& keep)
    {
        out.clear();
        Bcore::AnyUnitInObjectRangeCheck chk(center, radius);
        Bcore::UnitListSearcher<Bcore::AnyUnitInObjectRangeCheck> srch(center, out, chk);
        Cell::VisitObjects(center, srch, radius);
        out.remove_if([&](Unit* u) { return !keep(u); });
    }
} // namespace Sapp40

// -----------------------------------------------------------------------------
// Boss AI
// -----------------------------------------------------------------------------
class boss_sapphiron_40 : public CreatureScript
{
public:
    boss_sapphiron_40() : CreatureScript("boss_sapphiron_40") {}

    CreatureAI* GetAI(Creature* creature) const override
    {
        return GetNaxxramasAI<boss_sapphiron_40AI>(creature);
    }

    struct boss_sapphiron_40AI : public BossAI
    {
        explicit boss_sapphiron_40AI(Creature* c) : BossAI(c, BOSS_SAPPHIRON) {}

        // State
        bool         inFlight = false;
        EventMap     events;
        uint8        iceboltCount = 0;
        uint32       spawnTimer = 0;
        GuidList     blockList;
        ObjectGuid   currentTarget;
        bool         airPhaseFrostProtectionUsed = false;

        // ---------------------- Lifecycle ----------------------
        void InitializeAI() override
        {
            // Birth sequence: summon the visual, hide + pacify
            me->SummonGameObject(GO_SAPPHIRON_BIRTH, me->GetPositionX(), me->GetPositionY(), me->GetPositionZ(),
                0.f, 0.f, 0.f, 0.f, 0.f, 0);
            me->SetVisible(false);
            me->SetFlag(UNIT_FIELD_FLAGS, UNIT_FLAG_NON_ATTACKABLE);
            me->SetReactState(REACT_PASSIVE);
            ScriptedAI::InitializeAI();
        }

        void Reset() override
        {
            BossAI::Reset();
            events.Reset();
            iceboltCount = 0;
            spawnTimer = 0;
            currentTarget.Clear();
            blockList.clear();
            inFlight = false;
            airPhaseFrostProtectionUsed = false;

            me->RemoveFlag(UNIT_FIELD_FLAGS, UNIT_FLAG_NOT_SELECTABLE | UNIT_FLAG_IMMUNE_TO_PC);

            if (me->IsVisible())
                me->SetReactState(REACT_AGGRESSIVE);
        }

        bool EnsureInRoom()
        {
            if (!Sapp40::InRoomBounds(me))
            {
                EnterEvadeMode();
                return false;
            }
            return true;
        }

        void DoBirth() // ACTION_SAPPHIRON_BIRTH handler
        {
            spawnTimer = 1; // handled in UpdateAI()
        }

        void DoRoomWideCombatStart()
        {
            Map::PlayerList const& plist = me->GetMap()->GetPlayers();
            for (auto const& itr : plist)
            {
                if (Player* p = itr.GetSource())
                {
                    if (!p->IsAlive() || p->IsGameMaster())
                        continue;
                    if (me->GetDistance(p) < 80.0f)
                    {
                        me->SetInCombatWith(p);
                        p->SetInCombatWith(me);
                        me->AddThreat(p, 0.0f);
                    }
                }
            }
        }

        void JustEngagedWith(Unit* who) override
        {
            BossAI::JustEngagedWith(who);
            DoRoomWideCombatStart();
            UseBotOpeningConsumables();

            if (Sapp40::IsNaxx40Sapp(me->GetEntry()))
                me->CastSpell(me, Sapp40::SPELL_FROST_AURA, true);

            events.ScheduleEvent(Sapp40::EVENT_BERSERK, 15min);
            events.ScheduleEvent(Sapp40::EVENT_CLEAVE, 5s);
            events.ScheduleEvent(Sapp40::EVENT_TAIL_SWEEP, 10s);
            events.ScheduleEvent(Sapp40::EVENT_LIFE_DRAIN, 17s);
            events.ScheduleEvent(Sapp40::EVENT_BLIZZARD, 17s);
            events.ScheduleEvent(Sapp40::EVENT_FLIGHT_START, 45s);
            events.ScheduleEvent(Sapp40::EVENT_HUNDRED_CLUB, 5s);
        }

        void JustDied(Unit* killer) override
        {
            BossAI::JustDied(killer);
            me->CastSpell(me, Sapp40::SPELL_SAPPHIRON_DIES, true);
        }

        void DoAction(int32 action) override
        {
            if (action == ACTION_SAPPHIRON_BIRTH)
                DoBirth();
        }

        // ---------------------- Movement / Spell hooks ----------------------
        void MovementInform(uint32 type, uint32 id) override
        {
            if (type == POINT_MOTION_TYPE && id == Sapp40::POINT_CENTER)
                events.ScheduleEvent(Sapp40::EVENT_FLIGHT_LIFTOFF, 500ms);
        }

        void SpellHitTarget(Unit* target, SpellInfo const* info) override
        {
            if (info && info->Id == Sapp40::SPELL_ICEBOLT_CAST)
                me->CastSpell(target, Sapp40::SPELL_ICEBOLT_TRIGGER, true);
        }

        // ---------------------- Mechanics helpers ----------------------
        bool IsValidExplosionTarget(WorldObject* target)
        {
            // Exclude ice-blocked units & units shielded by an ice block between boss and target
            for (ObjectGuid const& g : blockList)
            {
                if (target->GetGUID() == g)
                    return false;

                if (Unit* block = ObjectAccessor::GetUnit(*me, g))
                {
                    if (block->IsInBetween(me, target, 2.0f) && block->IsWithinDist(target, 10.0f))
                        return false;
                }
            }
            return true;
        }

        Unit* SelectRandomPlayerOrNPCBot(float range)
        {
            std::list<Unit*> pool;
            Sapp40::CollectUnits(me, range, pool, [this](Unit* u)
                {
                    if (!u->IsAlive())
                        return false;

                    // Skip main aggro target (tank)
                    if (u == me->GetVictim())
                        return false;

                    // Only players or NPCBots
                    if (u->GetTypeId() == TYPEID_PLAYER)
                        return true;

                    return Sapp40::IsNPCBot(u);
                });

            if (pool.empty())
                return nullptr;

            return Sapp40::PickRandom(pool);
        }

        void CollectAliveBots(float range, std::list<Unit*>& bots)
        {
            Sapp40::CollectUnits(me, range, bots, [](Unit* u)
                {
                    return u && u->IsAlive() && Sapp40::IsNPCBot(u) && Sapp40::InRoomBounds(u);
                });
        }

        void UseBotOpeningConsumables()
        {
            std::list<Unit*> bots;
            CollectAliveBots(150.0f, bots);

            for (Unit* bot : bots)
            {
                bot->CastSpell(bot, Sapp40::SPELL_GREATER_FROST_PROTECTION_POTION, true);
                bot->CastSpell(bot, Sapp40::SPELL_STAMINA_SCROLL, true);
                bot->CastSpell(bot, Sapp40::SPELL_SPIRIT_SCROLL, true);
                bot->CastSpell(bot, Sapp40::SPELL_MAGIC_RESISTANCE_POTION, true);
            }
        }

        void UseBotAirPhaseFrostProtection()
        {
            if (airPhaseFrostProtectionUsed)
                return;

            airPhaseFrostProtectionUsed = true;

            std::list<Unit*> bots;
            CollectAliveBots(150.0f, bots);

            for (Unit* bot : bots)
                bot->CastSpell(bot, Sapp40::SPELL_GREATER_FROST_PROTECTION_POTION, true);
        }

        void StageBotsAndGiveStones()
        {
            std::list<Unit*> units;
            Sapp40::CollectUnits(me, 150.0f, units, [](Unit* u)
                {
                    return Sapp40::IsNPCBot(u);
                });

            if (units.empty())
                return;

            uint8 idx = 0u;
            for (Unit* u : units)
            {
                if (idx >= Sapp40::MAX_POSITIONS)
                    break;

                Sapp40::SafeInterrupt(u);
                Sapp40::BotMoveTo(u->ToCreature(), Sapp40::kStagePos[idx++]);
                u->CastSpell(u, Sapp40::SPELL_MAJOR_HEALTHSTONE, true);
            }
        }

        void MoveBotsBehindIceBlocks()
        {
            // Gather NPCBots
            std::list<Unit*> bots;
            Sapp40::CollectUnits(me, 150.0f, bots, [](Unit* u)
                {
                    return Sapp40::IsNPCBot(u);
                });
            if (bots.empty())
                return;

            // Gather nearby ice blocks
            std::list<GameObject*> blocks;
            Bcore::GameObjectInRangeCheck gchk(me->GetPositionX(), me->GetPositionY(), me->GetPositionZ(),
                150.0f, Sapp40::GO_ICE_BLOCK);
            Bcore::GameObjectListSearcher<Bcore::GameObjectInRangeCheck> gsrch(me, blocks, gchk);
            Cell::VisitObjects(me->GetPositionX(), me->GetPositionY(), me->GetMap(), gsrch, 150.0f);
            if (blocks.empty())
                return;

            // For each bot, pick nearest block and move slightly "behind" it relative to the boss
            for (Unit* u : bots)
            {
                GameObject* nearest = nullptr;
                float best = std::numeric_limits<float>::max();

                for (GameObject* go : blocks)
                {
                    float d = u->GetDistance(go);
                    if (d < best) { best = d; nearest = go; }
                }

                if (!nearest)
                    continue;

                float ix, iy, iz;
                nearest->GetPosition(ix, iy, iz);

                // Vector from boss -> block
                float bx, by, bz;
                me->GetPosition(bx, by, bz);
                float dx = ix - bx;
                float dy = iy - by;
                float len = std::sqrt(dx * dx + dy * dy);
                if (len < 0.001f) len = 1.f;

                // Step just past the block along the boss->block vector, spacing by bot size
                float step = std::max(1.5f, u->GetObjectSize());
                Position pos;
                pos.m_positionX = ix + (dx / len) * step;
                pos.m_positionY = iy + (dy / len) * step;
                pos.m_positionZ = iz;
                pos.m_orientation = nearest->GetOrientation();

                Sapp40::SafeInterrupt(u);
                Sapp40::BotMoveTo(u->ToCreature(), pos);
            }
        }

        void SetBotsToFollow()
        {
            std::list<Unit*> bots;
            Sapp40::CollectUnits(me, 150.0f, bots, [](Unit* u)
                {
                    return Sapp40::IsNPCBot(u);
                });

            for (Unit* u : bots)
                if (bot_ai* ai = u->ToCreature()->GetBotAI())
                    ai->SetBotCommandState(BOT_COMMAND_FOLLOW, true);
        }

        void UpdateAI(uint32 diff) override
        {
            // Handle delayed spawn fade in
            if (spawnTimer)
            {
                spawnTimer += diff;
                if (spawnTimer >= 21500)
                {
                    me->SetVisible(true);
                    me->RemoveFlag(UNIT_FIELD_FLAGS, UNIT_FLAG_NON_ATTACKABLE);
                    me->SetReactState(REACT_AGGRESSIVE);
                    spawnTimer = 0;
                }
                return;
            }

            if (!EnsureInRoom())
                return;

            if (!UpdateVictim())
                return;

            events.Update(diff);
            if (me->HasUnitState(UNIT_STATE_CASTING))
                return;

            switch (events.ExecuteEvent())
            {
                // --- Ground kit ---
            case Sapp40::EVENT_BERSERK:
                Talk(Sapp40::EMOTE_ENRAGE);
                me->CastSpell(me, Sapp40::SPELL_BERSERK, true);
                break;

            case Sapp40::EVENT_CLEAVE:
                me->CastSpell(me->GetVictim(), Sapp40::SPELL_CLEAVE, false);
                events.Repeat(10s);
                break;

            case Sapp40::EVENT_TAIL_SWEEP:
                if (Sapp40::IsNaxx40Sapp(me->GetEntry()))
                    me->CastSpell(me, Sapp40::SPELL_TAIL_SWEEP, false);
                events.Repeat(10s);
                break;

            case Sapp40::EVENT_LIFE_DRAIN:
            {
                if (Sapp40::IsNaxx40Sapp(me->GetEntry()))
                {
                    CustomSpellValues mods;
                    int32 bp0 = 1700; 
                    mods.AddSpellMod(SPELLVALUE_BASE_POINT0, bp0);
                    mods.AddSpellMod(SPELLVALUE_MAX_TARGETS, 5);
                    me->CastCustomSpell(Sapp40::SPELL_LIFE_DRAIN, mods, me, TRIGGERED_NONE, nullptr, nullptr, ObjectGuid::Empty);
                }
                events.Repeat(24s);
                break;
            }

            case Sapp40::EVENT_BLIZZARD:
            {
                Creature* blizz = nullptr;
                if (Unit* tgt = SelectRandomPlayerOrNPCBot(40.0f))
                    blizz = me->SummonCreature(Sapp40::NPC_BLIZZARD, *tgt, TEMPSUMMON_TIMED_DESPAWN, 16000);
                else
                    blizz = me->SummonCreature(Sapp40::NPC_BLIZZARD, *me, TEMPSUMMON_TIMED_DESPAWN, 16000);

                if (blizz)
                    blizz->GetMotionMaster()->MoveRandom(40.0f);

                events.Repeat(6500ms);
                break;
            }

            // --- Flight phase driver ---
            case Sapp40::EVENT_FLIGHT_START:
                if (!me->HealthBelowPct(11))
                {
                    inFlight = true;
                    events.Repeat(45s);
                    events.DelayEvents(35s); // pause ground events while airborne
                    me->SetReactState(REACT_PASSIVE);
                    me->AttackStop();
                    airPhaseFrostProtectionUsed = false;

                    // Move to room center
                    {
                        float x, y, z, o;
                        me->GetHomePosition(x, y, z, o);
                        me->GetMotionMaster()->MovePoint(Sapp40::POINT_CENTER, x, y, z);
                    }
                }
                break;

            case Sapp40::EVENT_FLIGHT_LIFTOFF:
                Talk(Sapp40::EMOTE_AIR_PHASE);
                StageBotsAndGiveStones();

                me->GetMotionMaster()->MoveIdle();
                me->SendMeleeAttackStop(me->GetVictim());
                me->HandleEmoteCommand(EMOTE_ONESHOT_LIFTOFF);
                me->SetDisableGravity(true);
                me->SetFlag(UNIT_FIELD_FLAGS, UNIT_FLAG_NOT_SELECTABLE | UNIT_FLAG_NON_ATTACKABLE);

                currentTarget.Clear();

                // Icebolt count per mode
                iceboltCount = Sapp40::IsNaxx40Sapp(me->GetEntry()) ? 3u : RAID_MODE(2u, 3u);
                events.ScheduleEvent(Sapp40::EVENT_FLIGHT_ICEBOLT, 8s);
                break;

            case Sapp40::EVENT_FLIGHT_ICEBOLT:
            {
                // Place GO_ICE_BLOCK on the previously iced target (visual timing match)
                if (currentTarget)
                {
                    if (Unit* prev = ObjectAccessor::GetUnit(*me, currentTarget))
                        me->SummonGameObject(Sapp40::GO_ICE_BLOCK, prev->GetPositionX(), prev->GetPositionY(),
                            prev->GetPositionZ(), prev->GetOrientation(),
                            0.f, 0.f, 0.f, 0.f, 0);
                }

                // Build candidate list = threat list filtered to alive player/NPCBot and not already iced
                std::vector<Unit*> candidates;
                for (ThreatReference const* ref : me->GetThreatMgr().GetUnsortedThreatList())
                {
                    if (!ref || ref->IsOffline())
                        continue;

                    Unit* u = ref->GetVictim();
                    if (!u || !u->IsAlive())
                        continue;

                    bool isPlayerOrBot = (u->GetTypeId() == TYPEID_PLAYER) ||
                        (u->GetTypeId() == TYPEID_UNIT && u->ToCreature() && u->ToCreature()->IsNPCBot());
                    if (!isPlayerOrBot)
                        continue;

                    bool alreadyIced = std::find(blockList.begin(), blockList.end(), u->GetGUID()) != blockList.end();
                    if (alreadyIced)
                        continue;

                    candidates.push_back(u);
                }

                if (!candidates.empty() && iceboltCount > 0)
                {
                    UseBotAirPhaseFrostProtection();

                    Unit* tgt = candidates[urand(0, candidates.size() - 1)];
                    // Stun immediately, then cast the missile
                    me->CastSpell(tgt, Sapp40::SPELL_ICEBOLT_TRIGGER, true);
                    me->CastSpell(tgt, Sapp40::SPELL_ICEBOLT_CAST, false);
                    if (Creature* bot = DBMFTABotCallouts::AsNPCBotCreature(tgt))
                        DBMFTABotCallouts::AnnounceDebuffOnMeForModule(bot, Sapp40::SPELL_ICEBOLT_TRIGGER, "DBM-VanillaNaxx", "Sapphiron-Vanilla", "Ice Block", DBMFTABotCallouts::GetCooldownMs());

                    blockList.push_back(tgt->GetGUID());
                    currentTarget = tgt->GetGUID();
                    --iceboltCount;

                    // Delay next icebolt based on missile travel (speed ~13 yds/s)
                    uint32 travelMs = static_cast<uint32>(me->GetExactDist(tgt) / 13.0f * 1000.0f);
                    events.ScheduleEvent(Sapp40::EVENT_FLIGHT_ICEBOLT, std::chrono::milliseconds(std::max<uint32>(700, travelMs)));
                }
                else
                {
                    // Done icebolting > breath wind-up
                    events.ScheduleEvent(Sapp40::EVENT_FLIGHT_BREATH, 1s);
                    events.ScheduleEvent(Sapp40::EVENT_MOVE_BEHIND_ICEBLOCKS, 500ms);
                }
                break;
            }

            case Sapp40::EVENT_MOVE_BEHIND_ICEBLOCKS:
                MoveBotsBehindIceBlocks();
                break;

            case Sapp40::EVENT_FLIGHT_BREATH:
                currentTarget.Clear();
                Talk(Sapp40::EMOTE_BREATH);
                me->CastSpell(me, Sapp40::SPELL_FROST_MISSILE, false);
                events.ScheduleEvent(Sapp40::EVENT_FLIGHT_EXPLOSION, 8500ms);
                break;

            case Sapp40::EVENT_FLIGHT_EXPLOSION:
                me->CastSpell(me, Sapp40::SPELL_FROST_EXPLOSION, true);
                events.ScheduleEvent(Sapp40::EVENT_FLIGHT_START_LAND, 3s);
                break;

            case Sapp40::EVENT_FLIGHT_START_LAND:
            {
                // Clear ice stuns
                for (ObjectGuid const& g : blockList)
                    if (Unit* u = ObjectAccessor::GetUnit(*me, g))
                        u->RemoveAurasDueToSpell(Sapp40::SPELL_ICEBOLT_TRIGGER);

                blockList.clear();
                me->RemoveAllGameObjects();

                // Let bots resume follow to regroup
                SetBotsToFollow();

                events.ScheduleEvent(Sapp40::EVENT_LAND, 1s);
                break;
            }

            case Sapp40::EVENT_LAND:
                me->HandleEmoteCommand(EMOTE_ONESHOT_LAND);
                me->SetDisableGravity(false);
                me->RemoveFlag(UNIT_FIELD_FLAGS, UNIT_FLAG_NOT_SELECTABLE | UNIT_FLAG_NON_ATTACKABLE);
                events.ScheduleEvent(Sapp40::EVENT_GROUND, 1500ms);
                break;

            case Sapp40::EVENT_GROUND:
                Talk(Sapp40::EMOTE_GROUND_PHASE);
                me->SetReactState(REACT_AGGRESSIVE);
                me->SetInCombatWithZone();
                inFlight = false;
                break;

            case Sapp40::EVENT_HUNDRED_CLUB:
                if (InstanceScript* inst = instance)
                {
                    Map::PlayerList const& plist = me->GetMap()->GetPlayers();
                    for (auto const& itr : plist)
                    {
                        if (Player* p = itr.GetSource())
                        {
                            if (p->GetResistance(SPELL_SCHOOL_FROST) > 100)
                            {
                                inst->SetData(DATA_HUNDRED_CLUB, 0);
                                break;
                            }
                        }
                    }
                }
                events.Repeat(5s);
                break;
            }

            if (!inFlight)
                DoMeleeAttackIfReady();
        }
    };
};

class spell_sapphiron_frost_explosion : public SpellScript
{
    PrepareSpellScript(spell_sapphiron_frost_explosion);

    void FilterTargets(std::list<WorldObject*>& targets)
    {
        Unit* caster = GetCaster();
        if (!caster || !caster->ToCreature())
            return;

        std::list<WorldObject*> kept;
        auto* ai = CAST_AI(boss_sapphiron_40::boss_sapphiron_40AI, caster->ToCreature()->AI());
        if (!ai)
            return;

        for (WorldObject* w : targets)
        {
            if (!w) continue;

            // Respect ice block shielding & exclude frozen targets
            if (!ai->IsValidExplosionTarget(w))
                continue;

            // - Player (not an NPCBot)
            // - Or NPCBot <= level 63
            if (w->GetTypeId() == TYPEID_PLAYER)
            {
                Player* pl = w->ToPlayer();
                if (pl && !pl->IsNPCBot())
                    kept.push_back(w);
            }
            else if (w->GetTypeId() == TYPEID_UNIT)
            {
                Creature* cr = w->ToCreature();
                if (cr && cr->IsNPCBot() && cr->GetLevel() <= 63)
                    kept.push_back(w);
            }
        }

        targets.swap(kept);
    }

    void Register() override
    {
        OnObjectAreaTargetSelect += SpellObjectAreaTargetSelectFn(
            spell_sapphiron_frost_explosion::FilterTargets,
            EFFECT_0, TARGET_UNIT_DEST_AREA_ENEMY);
    }
};

void AddSC_boss_custom_sapphiron_40()
{
    new boss_sapphiron_40();
    RegisterSpellScript(spell_sapphiron_frost_explosion);
}
