#include "CreatureScript.h"
#include "Player.h"
#include "ScriptMgr.h"
#include "ScriptedCreature.h"
#include "SpellScript.h"
#include "ObjectAccessor.h"
#include "Map.h"
#include "Unit.h"
#include "ObjectGuid.h"
#include "Containers.h"
#include "Config.h" // for sConfigMgr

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
    void AnnounceMoveAwayFromMeForModule(Creature* bot, uint32 spellId, char const* moduleFolder, char const* moduleId, std::string const& mechanicName, uint32 cooldownMs = 5000);
    void AnnounceCustomForModule(Creature* bot, uint32 spellId, char const* moduleFolder, char const* moduleId, std::string const& message, uint32 cooldownMs = 5000);
}

enum Yells
{
    SAY_ANSWER_REQUEST = 3,
    SAY_TAUNT = 6,
    SAY_AGGRO = 7,
    SAY_SLAY = 8,
    SAY_DEATH = 9,
    SAY_CHAIN = 10,
    SAY_FROST_BLAST = 11,
    SAY_REQUEST_AID = 12,
    EMOTE_PHASE_TWO = 13,
    SAY_SUMMON_MINIONS = 14,
    SAY_SPECIAL = 15,

    EMOTE_GUARDIAN_FLEE = 0,
    EMOTE_GUARDIAN_APPEAR = 1
};

enum Spells
{
    // Kel'Thuzad
    SPELL_FROST_BOLT_SINGLE = 28478,
    SPELL_FROST_BOLT_MULTI = 28479,
    SPELL_SHADOW_FISURE = 27810,
    SPELL_VOID_BLAST = 27812,
    SPELL_DETONATE_MANA = 27819,
    SPELL_FROST_BLAST = 27808,
    SPELL_CHAINS_OF_KELTHUZAD = 300352, // custom
    SPELL_BERSERK = 28498,
    SPELL_KELTHUZAD_CHANNEL = 29423,

    // Minions (for completeness)
    SPELL_FRENZY = 28468,
    SPELL_MORTAL_WOUND = 28467,
    SPELL_BLOOD_TAP = 28470
};

enum Misc
{
    ACTION_CALL_HELP_ON = 1,
    ACTION_CALL_HELP_OFF = 2,
    ACTION_SECOND_PHASE = 3,
    ACTION_GUARDIANS_OFF = 4
};

enum Event
{
    // Kel'Thuzad
    EVENT_SUMMON_SOLDIER = 1,
    EVENT_SUMMON_UNSTOPPABLE_ABOMINATION,
    EVENT_SUMMON_SOUL_WEAVER,
    EVENT_PHASE_2,
    EVENT_FROST_BOLT_SINGLE,
    EVENT_FROST_BOLT_MULTI,
    EVENT_DETONATE_MANA,
    EVENT_PHASE_3,
    EVENT_P3_LICH_KING_SAY,
    EVENT_SHADOW_FISSURE,
    EVENT_FROST_BLAST,
    EVENT_CHAINS,
    EVENT_SUMMON_GUARDIAN_OF_ICECROWN,
    EVENT_FLOOR_CHANGE,
    EVENT_ENRAGE,
    EVENT_SPAWN_POOL,

    // Minions
    EVENT_MINION_FRENZY,
    EVENT_MINION_MORTAL_WOUND,
    EVENT_MINION_BLOOD_TAP,

    // Director (bots)
    EVENT_DIR_SPREAD_TICK = 1001,
    EVENT_DIR_RECENTER_MT = 1002, 
};

static constexpr uint32 ENTRY_SHADOW_FISSURE_MINION = 16129;
static constexpr float  SPREAD_MIN_DIST = 12.0f;
static constexpr float  R_BACK = 28.0f;
static constexpr float  FISSURE_DANGER = 12.0f;
static constexpr float  FROST_BLAST_MIN_RANGE = 10.0f;

// NEW: hard room center (requested)
static Position const K_ROOM_CENTER = { 3717.86f, -5098.70f, 141.29f, 0.0f };

const Position SummonGroups[12] =
{
    // Portals
    {3783.272705f, -5062.697266f, 143.711203f, 3.617599f}, // LEFT_FAR
    {3730.291260f, -5027.239258f, 143.956909f, 4.461900f}, // LEFT_MIDDLE
    {3683.868652f, -5057.281250f, 143.183884f, 5.237086f}, // LEFT_NEAR
    {3759.355225f, -5174.128418f, 143.802383f, 2.170104f}, // RIGHT_FAR
    {3700.724365f, -5185.123047f, 143.928024f, 1.309310f}, // RIGHT_MIDDLE
    {3665.121094f, -5138.679199f, 143.183212f, 0.604023f}, // RIGHT_NEAR

    // Middle
    {3769.34f, -5071.80f, 143.2082f, 3.658f},
    {3729.78f, -5043.56f, 143.3867f, 4.475f},
    {3682.75f, -5055.26f, 143.1848f, 5.295f},
    {3752.58f, -5161.82f, 143.2944f, 2.126f},
    {3702.83f, -5171.70f, 143.4356f, 1.305f},
    {3665.30f, -5141.55f, 143.1846f, 0.566f}
};

const Position SpawnPool[7] =
{
    // Portals
    {3783.272705f, -5062.697266f, 143.711203f, 3.617599f}, // LEFT_FAR
    {3730.291260f, -5027.239258f, 143.956909f, 4.461900f}, // LEFT_MIDDLE
    {3683.868652f, -5057.281250f, 143.183884f, 5.237086f}, // LEFT_NEAR
    {3759.355225f, -5174.128418f, 143.802383f, 2.170104f}, // RIGHT_FAR
    {3700.724365f, -5185.123047f, 143.928024f, 1.309310f}, // RIGHT_MIDDLE
    {3665.121094f, -5138.679199f, 143.183212f, 0.604023f}, // RIGHT_NEAR
    {3651.729980f, -5092.620117f, 143.380005f, 6.050000f}  // GATE
};

// -----------------------------------------------------------------------------
// Helpers
// -----------------------------------------------------------------------------
static inline void SafeBotMoveTo(Creature* bot, Position const& dest)
{
    if (!bot || !bot->IsAlive() || !bot->IsNPCBot())
        return;

    float x = dest.GetPositionX();
    float y = dest.GetPositionY();
    float z = dest.GetPositionZ();
    if (!bot->CanFly())
        bot->UpdateAllowedPositionZ(x, y, z);

    Position p; p.Relocate(x, y, z, dest.GetOrientation());
    if (bot_ai* ai = bot->GetBotAI())
        ai->MoveToSendPosition(p);
}

static inline bool IsNPCBot(Unit* u)
{
    return u && u->GetTypeId() == TYPEID_UNIT && u->ToCreature() && u->ToCreature()->IsNPCBot();
}

static bool IsManaUser(Unit* u)
{
    if (!u) return false;
    if (u->getPowerType() != POWER_MANA) return false;
    return u->GetPower(POWER_MANA) > 0;
}

// Prefer threat list; include NPCBots
static Unit* SelectRandomHostilePlayerOrNPCBot(Creature* me, float range, bool excludeVictim = false)
{
    std::vector<Unit*> pool;

    for (ThreatReference const* ref : me->GetThreatMgr().GetUnsortedThreatList())
    {
        if (!ref || ref->IsOffline())
            continue;

        Unit* u = ref->GetVictim();
        if (!u || !u->IsAlive())
            continue;

        if (excludeVictim && u == me->GetVictim())
            continue;

        if ((u->IsPlayer() || IsNPCBot(u)) && me->IsWithinDistInMap(u, range))
            pool.push_back(u);
    }

    if (pool.empty())
    {
        std::list<Unit*> nearby;
        Bcore::AnyUnitInObjectRangeCheck chk(me, range);
        Bcore::UnitListSearcher<Bcore::AnyUnitInObjectRangeCheck> srch(me, nearby, chk);
        Cell::VisitObjects(me, srch, range);

        for (Unit* u : nearby)
        {
            if (!u->IsAlive())
                continue;

            if (!(u->IsPlayer() || IsNPCBot(u)))
                continue;

            if (!u->IsHostileTo(me))
                continue;

            if (excludeVictim && u == me->GetVictim())
                continue;

            pool.push_back(u);
        }
    }

    if (pool.empty())
        return nullptr;

    return pool[urand(0, pool.size() - 1)];
}

static float NormalizeOrientation(float o)
{
    float twoPi = 2.0f * static_cast<float>(M_PI);
    o = std::fmod(o, twoPi);
    if (o < 0.0f) o += twoPi;
    return o;
}

// New: select a valid Frost Blast target — not the current tank and not within 10y of KT.
static Unit* SelectFrostBlastTarget(Creature* me, float minRange)
{
    std::vector<Unit*> pool;

    for (ThreatReference const* ref : me->GetThreatMgr().GetUnsortedThreatList())
    {
        if (!ref || ref->IsOffline())
            continue;

        Unit* u = ref->GetVictim();
        if (!u || !u->IsAlive())
            continue;

        if (!(u->IsPlayer() || IsNPCBot(u)))
            continue;

        if (u == me->GetVictim())
            continue;

        if (me->GetExactDist2d(u) < minRange)
            continue;

        pool.push_back(u);
    }

    if (pool.empty())
    {
        // Fallback scan (still obey minRange and exclude victim)
        std::list<Unit*> nearby;
        Bcore::AnyUnitInObjectRangeCheck chk(me, 200.0f);
        Bcore::UnitListSearcher<Bcore::AnyUnitInObjectRangeCheck> srch(me, nearby, chk);
        Cell::VisitObjects(me, srch, 200.0f);

        for (Unit* u : nearby)
        {
            if (!u->IsAlive())
                continue;

            if (!(u->IsPlayer() || IsNPCBot(u)))
                continue;

            if (!u->IsHostileTo(me))
                continue;

            if (u == me->GetVictim())
                continue;

            if (me->GetExactDist2d(u) < minRange)
                continue;

            pool.push_back(u);
        }
    }

    if (pool.empty())
        return nullptr;

    return pool[urand(0, pool.size() - 1)];
}

// Find the nearest NPCBot *offtank*
static Creature* FindOfftankBot(Creature* me, float radius)
{
    std::list<Unit*> nearby;
    Bcore::AnyUnitInObjectRangeCheck chk(me, radius);
    Bcore::UnitListSearcher<Bcore::AnyUnitInObjectRangeCheck> srch(me, nearby, chk);
    Cell::VisitObjects(me, srch, radius);

    Creature* best = nullptr;
    float bestDist = radius;

    for (Unit* u : nearby)
    {
        if (!IsNPCBot(u) || !u->IsAlive()) continue;
        Creature* c = u->ToCreature();
        if (bot_ai* ai = c->GetBotAI())
        {
            if (ai->HasRole(BOT_ROLE_TANK) && ai->IsOffTank())
            {
                float d = me->GetExactDist(c);
                if (d < bestDist)
                {
                    bestDist = d;
                    best = c;
                }
            }
        }
    }
    return best;
}

// Find a primary (non-offtank) NPCBot tank. Prefer current victim if that fits
static Creature* FindMainTankBot(Creature* me, float radius)
{
    if (Unit* v = me->GetVictim())
    {
        if (IsNPCBot(v))
        {
            Creature* c = v->ToCreature();
            if (bot_ai* ai = c->GetBotAI())
            {
                if (ai->HasRole(BOT_ROLE_TANK) && !ai->IsOffTank())
                    return c;
            }
        }
    }

    std::list<Unit*> nearby;
    Bcore::AnyUnitInObjectRangeCheck chk(me, radius);
    Bcore::UnitListSearcher<Bcore::AnyUnitInObjectRangeCheck> srch(me, nearby, chk);
    Cell::VisitObjects(me, srch, radius);

    for (Unit* u : nearby)
    {
        if (!IsNPCBot(u) || !u->IsAlive()) continue;
        Creature* c = u->ToCreature();
        if (bot_ai* ai = c->GetBotAI())
            if (ai->HasRole(BOT_ROLE_TANK) && !ai->IsOffTank())
                return c;
    }
    return nullptr;
}

// -----------------------------------------------------------------------------
// Boss AI
// -----------------------------------------------------------------------------
class boss_kelthuzad_40 : public CreatureScript
{
public:
    boss_kelthuzad_40() : CreatureScript("boss_kelthuzad_40") {}

    CreatureAI* GetAI(Creature* pCreature) const override
    {
        return GetNaxxramasAI<boss_kelthuzad_40AI>(pCreature);
    }

    struct boss_kelthuzad_40AI : public BossAI
    {
        explicit boss_kelthuzad_40AI(Creature* c) : BossAI(c, BOSS_KELTHUZAD), summons(me) {}

        EventMap   events;
        SummonList summons;

        // Director state (movement throttling)
        uint32   spreadTickMs = 2500; // keep from over-spamming moves
        Position lastCenter{};
        bool     haveLastCenter = false; // NEW: safer than IsPositionValid()

        // Config cache
        uint32 p1DurationMs = 228000u; // default 228s; overridden from worldserver.conf

        // ---------- Spawn packs ----------
        void SpawnHelpers()
        {
            me->SummonCreature(NPC_UNSTOPPABLE_ABOMINATION_40, 3656.19f, -5093.78f, 143.33f, 6.08f, TEMPSUMMON_CORPSE_TIMED_DESPAWN, 2000);
            me->SummonCreature(NPC_UNSTOPPABLE_ABOMINATION_40, 3657.94f, -5087.68f, 143.60f, 6.08f, TEMPSUMMON_CORPSE_TIMED_DESPAWN, 2000);
            me->SummonCreature(NPC_UNSTOPPABLE_ABOMINATION_40, 3655.48f, -5100.05f, 143.53f, 6.08f, TEMPSUMMON_CORPSE_TIMED_DESPAWN, 2000);
            me->SummonCreature(NPC_SOUL_WEAVER_40, 3651.73f, -5092.62f, 143.38f, 6.05f, TEMPSUMMON_CORPSE_TIMED_DESPAWN, 2000);
            me->SummonCreature(NPC_SOLDIER_OF_THE_FROZEN_WASTES_40, 3660.17f, -5092.45f, 143.37f, 6.07f, TEMPSUMMON_CORPSE_TIMED_DESPAWN, 2000);
            me->SummonCreature(NPC_SOLDIER_OF_THE_FROZEN_WASTES_40, 3659.39f, -5096.21f, 143.29f, 6.07f, TEMPSUMMON_CORPSE_TIMED_DESPAWN, 2000);
            me->SummonCreature(NPC_SOLDIER_OF_THE_FROZEN_WASTES_40, 3659.29f, -5090.19f, 143.48f, 6.07f, TEMPSUMMON_CORPSE_TIMED_DESPAWN, 2000);
            me->SummonCreature(NPC_SOLDIER_OF_THE_FROZEN_WASTES_40, 3657.43f, -5098.03f, 143.41f, 6.07f, TEMPSUMMON_CORPSE_TIMED_DESPAWN, 2000);
            me->SummonCreature(NPC_SOLDIER_OF_THE_FROZEN_WASTES_40, 3654.36f, -5090.51f, 143.48f, 6.09f, TEMPSUMMON_CORPSE_TIMED_DESPAWN, 2000);
            me->SummonCreature(NPC_SOLDIER_OF_THE_FROZEN_WASTES_40, 3653.35f, -5095.91f, 143.41f, 6.09f, TEMPSUMMON_CORPSE_TIMED_DESPAWN, 2000);

            for (uint8 i = 6; i < 12; ++i)
            {
                for (uint8 j = 0; j < 8; ++j)
                {
                    float angle = float(M_PI) * 2.0f / 8.0f * j;
                    me->SummonCreature(NPC_SOLDIER_OF_THE_FROZEN_WASTES_40,
                        SummonGroups[i].GetPositionX() + 6.0f * std::cos(angle),
                        SummonGroups[i].GetPositionY() + 6.0f * std::sin(angle),
                        SummonGroups[i].GetPositionZ(),
                        SummonGroups[i].GetOrientation(),
                        TEMPSUMMON_CORPSE_TIMED_DESPAWN, 20000);
                }
            }
            for (uint8 i = 6; i < 12; ++i)
            {
                for (uint8 j = 1; j < 4; ++j)
                {
                    float dist = (j == 2) ? 0.0f : 8.0f; // second in middle
                    float angle = SummonGroups[i].GetOrientation() + float(M_PI) * 2.0f / 4.0f * j;
                    me->SummonCreature(NPC_UNSTOPPABLE_ABOMINATION_40,
                        SummonGroups[i].GetPositionX() + dist * std::cos(angle),
                        SummonGroups[i].GetPositionY() + dist * std::sin(angle),
                        SummonGroups[i].GetPositionZ(),
                        SummonGroups[i].GetOrientation(),
                        TEMPSUMMON_CORPSE_TIMED_DESPAWN, 20000);
                }
            }
            for (uint8 i = 6; i < 12; ++i)
            {
                float angle = SummonGroups[i].GetOrientation() + float(M_PI);
                me->SummonCreature(NPC_SOUL_WEAVER_40,
                    SummonGroups[i].GetPositionX() + 6.0f * std::cos(angle),
                    SummonGroups[i].GetPositionY() + 6.0f * std::sin(angle),
                    SummonGroups[i].GetPositionZ() + 0.5f,
                    SummonGroups[i].GetOrientation(),
                    TEMPSUMMON_CORPSE_TIMED_DESPAWN, 20000);
            }
        }

        void SummonHelper(uint32 entry, uint32 count)
        {
            for (uint8 i = 0; i < count; ++i)
            {
                if (Creature* cr = me->SummonCreature(entry, SpawnPool[urand(0, 6)], TEMPSUMMON_CORPSE_TIMED_DESPAWN, 20000))
                {
                    if (Unit* target = SelectRandomHostilePlayerOrNPCBot(me, 100.0f))
                    {
                        cr->AI()->DoAction(ACTION_CALL_HELP_OFF);
                        cr->AI()->AttackStart(target);
                    }
                }
            }
        }

        // ---------- Director: fissures backline spread ----------
        void FindFissures(std::vector<Position>& out)
        {
            out.clear();
            std::list<Creature*> fissures;
            me->GetCreatureListWithEntryInGrid(fissures, ENTRY_SHADOW_FISSURE_MINION, 200.0f);
            for (Creature* f : fissures)
                if (f->IsAlive())
                    out.push_back(f->GetPosition());
        }

        bool HandleFissureEvade(Creature* bot, std::vector<Position> const& fissures)
        {
            Position const* nearest = nullptr;
            float best = FISSURE_DANGER;
            for (auto const& p : fissures)
            {
                float d = bot->GetExactDist2d(p.GetPositionX(), p.GetPositionY());
                if (d < best)
                {
                    best = d;
                    nearest = &p;
                }
            }
            if (!nearest)
                return false;

            float bx = bot->GetPositionX(), by = bot->GetPositionY(), bz = bot->GetPositionZ();
            float fx = nearest->GetPositionX(), fy = nearest->GetPositionY();
            float vx = bx - fx, vy = by - fy;
            float len = std::sqrt(vx * vx + vy * vy);
            if (len < 0.001f) { vx = 1.0f; vy = 0.0f; len = 1.0f; }
            vx /= len; vy /= len;

            float desired = SPREAD_MIN_DIST + 1.4f;
            float nx = fx + vx * desired;
            float ny = fy + vy * desired;

            Position dst; dst.Relocate(nx, ny, bz, bot->GetOrientation());
            SafeBotMoveTo(bot, dst);
            return true;
        }

        void BuildCircleNodes(Position const& center, float r, size_t n, std::vector<Position>& out, float startAngle = 0.f)
        {
            out.clear();
            if (n == 0) return;

            float need = 8.5f;
            float minStep = 2.0f * std::asin(std::min(1.0f, need / (2.0f * r)));
            float step = std::max(minStep, float(2.0 * M_PI) / float(n));

            float angle = NormalizeOrientation(startAngle);
            for (size_t i = 0; i < n; ++i)
            {
                float x = center.GetPositionX() + r * std::cos(angle);
                float y = center.GetPositionY() + r * std::sin(angle);
                Position p; p.Relocate(x, y, center.GetPositionZ(), angle);
                out.push_back(p);
                angle = NormalizeOrientation(angle + step);
            }
        }

        void Director_SpreadTick()
        {
            // Always: fissure avoidance
            std::vector<Position> fissures;
            FindFissures(fissures);

            // Collect bots + roles (so we can special-case melee non-tanks)
            std::vector<Creature*> backline, allBots, meleeNonTanks, tanks;
            {
                std::list<Unit*> nearby;
                Bcore::AnyUnitInObjectRangeCheck chk(me, 120.0f);
                Bcore::UnitListSearcher<Bcore::AnyUnitInObjectRangeCheck> srch(me, nearby, chk);
                Cell::VisitObjects(me, srch, 120.0f);

                for (Unit* u : nearby)
                {
                    if (!IsNPCBot(u) || !u->IsAlive()) continue;
                    Creature* c = u->ToCreature();
                    allBots.push_back(c);
                    if (bot_ai* ai = c->GetBotAI())
                    {
                        bool isRanged = ai->HasRole(BOT_ROLE_RANGED);
                        bool isHeal = ai->HasRole(BOT_ROLE_HEAL);
                        bool isTank = ai->HasRole(BOT_ROLE_TANK);

                        if (isTank) tanks.push_back(c);
                        else if (isRanged || isHeal) backline.push_back(c);
                        else meleeNonTanks.push_back(c); // non-tank melee
                    }
                }
            }

            // High priority: fissure avoidance for all; melee DPS -> set follow after dodging
            for (Creature* b : meleeNonTanks)
            {
                if (HandleFissureEvade(b, fissures))
                {
                    if (bot_ai* ai = b->GetBotAI())
                        ai->SetBotCommandState(BOT_COMMAND_FOLLOW, true); // melee follow after dodge
                }
            }
            for (Creature* b : backline) (void)HandleFissureEvade(b, fissures);
            for (Creature* b : tanks)    (void)HandleFissureEvade(b, fissures);

            // If still in Phase 1 (channel), do not spread at all
            if (me->HasAura(SPELL_KELTHUZAD_CHANNEL))
                return;

            if (backline.empty())
                return;

            // Stable placement: stick to lastCenter unless KT moved >6y
            Position center = me->GetPosition();
            if (haveLastCenter && lastCenter.GetExactDist2d(center) <= 6.0f)
                center = lastCenter;
            else
            {
                lastCenter = center;
                haveLastCenter = true;
            }

            std::sort(backline.begin(), backline.end(),
                [](Creature* a, Creature* b) { return a->GetGUID() < b->GetGUID(); });

            std::vector<Position> nodes;
            BuildCircleNodes(center, R_BACK, backline.size(),
                nodes, NormalizeOrientation(me->GetOrientation() + float(M_PI)));

            constexpr float kArrived2D = 2.0f;
            for (size_t i = 0; i < backline.size(); ++i)
            {
                Creature* b = backline[i];

                bool nearFissure = false;
                for (auto const& fp : fissures)
                    if (b->GetExactDist2d(fp.GetPositionX(), fp.GetPositionY()) < FISSURE_DANGER)
                    {
                        nearFissure = true; break;
                    }
                if (nearFissure)
                    continue;

                if (b->HasUnitState(UNIT_STATE_CASTING))
                    continue;

                Position const& want = nodes[i];
                if (b->GetExactDist2d(want.GetPositionX(), want.GetPositionY()) > kArrived2D)
                    SafeBotMoveTo(b, want);
            }
        }

        // MT periodic recenter tick (only affects non-offtank NPCBot tank)
        void Director_RecenterMainTank()
        {
            // Only in P2/P3
            if (me->HasAura(SPELL_KELTHUZAD_CHANNEL))
                return;

            // Find the current MT bot (victim, non-offtank)
            Creature* mt = FindMainTankBot(me, 120.0f);
            if (!mt)
                return;

            // Avoid recentering if MT is already near the center, or dodging a fissure
            float distToCenter = mt->GetExactDist2d(K_ROOM_CENTER.GetPositionX(), K_ROOM_CENTER.GetPositionY());
            if (distToCenter <= 7.0f)
                return;

            // Don’t override if casting
            if (mt->HasUnitState(UNIT_STATE_CASTING))
                return;

            // If a fissure is near MT, let fissure avoidance take precedence
            std::vector<Position> fissures;
            FindFissures(fissures);
            for (auto const& fp : fissures)
                if (mt->GetExactDist2d(fp.GetPositionX(), fp.GetPositionY()) < FISSURE_DANGER)
                    return;

            // Nudge MT toward the room center (this will naturally pull KT there)
            SafeBotMoveTo(mt, K_ROOM_CENTER);
        }

        // ---------- Base AI ----------
        void Reset() override
        {
            BossAI::Reset();
            events.Reset();
            summons.DespawnAll();
            me->RemoveUnitFlag(UNIT_FLAG_NON_ATTACKABLE | UNIT_FLAG_DISABLE_MOVE);
            me->SetReactState(REACT_AGGRESSIVE);
            lastCenter.Relocate(0.f, 0.f, 0.f, 0.f);
            haveLastCenter = false;

            if (GameObject* go = instance->GetGameObject(DATA_KELTHUZAD_FLOOR))
            {
                go->SetPhaseMask(1, true);
                go->SetGoState(GO_STATE_READY);
            }
            if (GameObject* go = instance->GetGameObject(DATA_KELTHUZAD_PORTAL_1)) go->SetGoState(GO_STATE_READY);
            if (GameObject* go = instance->GetGameObject(DATA_KELTHUZAD_PORTAL_2)) go->SetGoState(GO_STATE_READY);
            if (GameObject* go = instance->GetGameObject(DATA_KELTHUZAD_PORTAL_3)) go->SetGoState(GO_STATE_READY);
            if (GameObject* go = instance->GetGameObject(DATA_KELTHUZAD_PORTAL_4)) go->SetGoState(GO_STATE_READY);

            // Read + clamp P1 duration (worldserver.conf)
            //   Kelthuzad.P1DurationMs = <milliseconds, default 228000, clamped to [10000, 1800000]>
            uint32 conf = sConfigMgr->GetOption<uint32>("Kelthuzad.P1DurationMs", 228000u);
            if (conf < 10000u)   conf = 10000u;     // min 10s, no insta-P2
            if (conf > 1800000u) conf = 1800000u;   // max 30m guard-rail
            p1DurationMs = conf;
        }

        void EnterEvadeMode(EvadeReason why) override
        {
            me->RemoveUnitFlag(UNIT_FLAG_NON_ATTACKABLE | UNIT_FLAG_DISABLE_MOVE);
            ScriptedAI::EnterEvadeMode(why);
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
            summons.DoAction(ACTION_GUARDIANS_OFF);
            if (Creature* guardian = summons.GetCreatureWithEntry(NPC_GUARDIAN_OF_ICECROWN_40))
                guardian->AI()->Talk(EMOTE_GUARDIAN_FLEE);
            Talk(SAY_DEATH);
        }

        void MoveInLineOfSight(Unit* who) override
        {
            if (!me->IsInCombat() && who->IsPlayer() && who->IsAlive() && me->GetDistance(who) <= 50.0f)
                AttackStart(who);
        }

        void JustEngagedWith(Unit* who) override
        {
            BossAI::JustEngagedWith(who);
            Talk(SAY_SUMMON_MINIONS);
            me->SetUnitFlag(UNIT_FLAG_NON_ATTACKABLE | UNIT_FLAG_DISABLE_MOVE);
            me->RemoveAllAttackers();
            me->SetTarget();
            me->SetReactState(REACT_PASSIVE);
            me->CastSpell(me, SPELL_KELTHUZAD_CHANNEL, false);

            // Director (P1: fissure avoidance only)
            events.ScheduleEvent(EVENT_DIR_SPREAD_TICK, 1500ms);

            events.ScheduleEvent(EVENT_SPAWN_POOL, 5s);
            events.ScheduleEvent(EVENT_SUMMON_SOLDIER, 6400ms);
            events.ScheduleEvent(EVENT_SUMMON_UNSTOPPABLE_ABOMINATION, 10s);
            events.ScheduleEvent(EVENT_SUMMON_SOUL_WEAVER, 12s);

            // Phase 1 duration from config (clamped in Reset)
            events.ScheduleEvent(EVENT_PHASE_2, Milliseconds(p1DurationMs));

            events.ScheduleEvent(EVENT_ENRAGE, 15min);

            if (GameObject* go = instance->GetGameObject(DATA_KELTHUZAD_FLOOR))
            {
                events.ScheduleEvent(EVENT_FLOOR_CHANGE, 15s);
                go->SetGoState(GO_STATE_ACTIVE);
            }
        }

        void JustSummoned(Creature* cr) override
        {
            summons.Summon(cr);
            if (!cr->IsInCombat())
                cr->GetMotionMaster()->MoveRandom(5.0f);

            if (cr->GetEntry() == NPC_GUARDIAN_OF_ICECROWN_40)
                cr->SetHomePosition(cr->GetPositionX(), cr->GetPositionY(), cr->GetPositionZ(), cr->GetOrientation());
        }

        void AnnounceTargetCallout(Unit* target, uint32 spellId, char const* mechanicName, char const* message, bool moveAway)
        {
            Creature* bot = DBMFTABotCallouts::AsNPCBotCreature(target);
            if (!bot)
                return;

            if (moveAway)
                DBMFTABotCallouts::AnnounceMoveAwayFromMeForModule(bot, spellId, "DBM-VanillaNaxx", "Kel'Thuzad-Vanilla", mechanicName ? mechanicName : "", DBMFTABotCallouts::GetCooldownMs());
            else
                DBMFTABotCallouts::AnnounceCustomForModule(bot, spellId, "DBM-VanillaNaxx", "Kel'Thuzad-Vanilla", message ? message : "", DBMFTABotCallouts::GetCooldownMs());
        }

        void UpdateAI(uint32 diff) override
        {
            if (!UpdateVictim())
                return;

            events.Update(diff);

            if (!me->HasAura(SPELL_KELTHUZAD_CHANNEL))
                if (me->HasUnitState(UNIT_STATE_CASTING))
                    return;

            switch (events.ExecuteEvent())
            {
                // ---- Director ----
            case EVENT_DIR_SPREAD_TICK:
                Director_SpreadTick();
                events.ScheduleEvent(EVENT_DIR_SPREAD_TICK, std::chrono::milliseconds(spreadTickMs));
                break;

            case EVENT_DIR_RECENTER_MT: // NEW
                Director_RecenterMainTank();
                events.ScheduleEvent(EVENT_DIR_RECENTER_MT, 6s);
                break;

                // ---- P1 helpers ----
            case EVENT_FLOOR_CHANGE:
                if (GameObject* go = instance->GetGameObject(DATA_KELTHUZAD_FLOOR))
                {
                    events.ScheduleEvent(EVENT_FLOOR_CHANGE, 15s);
                    go->SetGoState(GO_STATE_READY);
                    go->SetPhaseMask(2, true);
                }
                break;

            case EVENT_SPAWN_POOL:
                SpawnHelpers();
                break;

            case EVENT_SUMMON_SOLDIER:
                SummonHelper(NPC_SOLDIER_OF_THE_FROZEN_WASTES_40, 1);
                events.Repeat(3100ms);
                break;

            case EVENT_SUMMON_UNSTOPPABLE_ABOMINATION:
                SummonHelper(NPC_UNSTOPPABLE_ABOMINATION_40, 1);
                events.Repeat(18s + 500ms);
                break;

            case EVENT_SUMMON_SOUL_WEAVER:
                SummonHelper(NPC_SOUL_WEAVER_40, 1);
                events.Repeat(30s);
                break;

                // ---- Phase change ----
            case EVENT_PHASE_2:
                Talk(EMOTE_PHASE_TWO);
                Talk(SAY_AGGRO);
                events.Reset(); // re-queue timers below
                summons.DoAction(ACTION_SECOND_PHASE);
                me->RemoveUnitFlag(UNIT_FLAG_NON_ATTACKABLE | UNIT_FLAG_DISABLE_MOVE);
                me->GetMotionMaster()->MoveChase(me->GetVictim());
                me->RemoveAura(SPELL_KELTHUZAD_CHANNEL);
                me->SetReactState(REACT_AGGRESSIVE);

                // Give initial threat to a main-tank NPCBot if present (not an offtank)
                if (Creature* mt = FindMainTankBot(me, 120.0f))
                {
                    me->AddThreat(mt, 5000.0f);
                    me->AI()->AttackStart(mt);
                }

                events.ScheduleEvent(EVENT_FROST_BOLT_SINGLE, 2s);
                events.ScheduleEvent(EVENT_FROST_BOLT_MULTI, 15s);
                events.ScheduleEvent(EVENT_DETONATE_MANA, 30s);
                events.ScheduleEvent(EVENT_PHASE_3, 1s);
                events.ScheduleEvent(EVENT_SHADOW_FISSURE, 25s);
                events.ScheduleEvent(EVENT_FROST_BLAST, 45s);
                if (Is25ManRaid())
                    events.ScheduleEvent(EVENT_CHAINS, 90s);

                events.ScheduleEvent(EVENT_DIR_SPREAD_TICK, 1500ms);
                events.ScheduleEvent(EVENT_DIR_RECENTER_MT, 5s); // NEW: start MT recenter pulses
                events.ScheduleEvent(EVENT_ENRAGE, 15min);
                break;

            case EVENT_ENRAGE:
                me->CastSpell(me, SPELL_BERSERK, true);
                break;

                // ---- Core kit ----
            case EVENT_FROST_BOLT_SINGLE:
                me->CastSpell(me->GetVictim(), SPELL_FROST_BOLT_SINGLE, false);
                events.Repeat(Seconds(urand(2, 10)));
                break;

            case EVENT_FROST_BOLT_MULTI:
                me->CastSpell(me, SPELL_FROST_BOLT_MULTI, false);
                events.Repeat(Seconds(urand(15, 30)));
                break;

            case EVENT_SHADOW_FISSURE:
            {
                if (Unit* target = SelectRandomHostilePlayerOrNPCBot(me, 100.0f))
                {
                    me->CastSpell(target, SPELL_SHADOW_FISURE, false);
                    AnnounceTargetCallout(target, SPELL_SHADOW_FISURE, "Shadow Fissure", nullptr, true);
                }
                events.ScheduleEvent(EVENT_DIR_SPREAD_TICK, 500ms); // quick reaction poke
                events.Repeat(25s);
                break;
            }

            case EVENT_FROST_BLAST:
            {
                // Never tank, never <10y
                if (Unit* target = SelectFrostBlastTarget(me, FROST_BLAST_MIN_RANGE))
                {
                    me->CastSpell(target, SPELL_FROST_BLAST, false);
                    Talk(SAY_FROST_BLAST);
                    AnnounceTargetCallout(target, SPELL_FROST_BLAST, "Frost Blast", "Frost Blast on me, heal me!", false);
                }
                events.Repeat(45s);
                break;
            }

            case EVENT_CHAINS:
            {
                std::vector<Unit*> picks;
                for (int i = 0; i < 3; ++i)
                {
                    Unit* u = SelectRandomHostilePlayerOrNPCBot(me, 200.0f, /*excludeVictim*/true);
                    if (!u) break;
                    if (std::find(picks.begin(), picks.end(), u) != picks.end()) { --i; continue; }
                    picks.push_back(u);
                }
                for (Unit* u : picks)
                {
                    me->CastSpell(u, SPELL_CHAINS_OF_KELTHUZAD, true);
                    AnnounceTargetCallout(u, SPELL_CHAINS_OF_KELTHUZAD, "Chains of Kel'Thuzad", "Chains on me!", false);
                }
                Talk(SAY_CHAIN);
                events.Repeat(90s);
                break;
            }

            case EVENT_DETONATE_MANA:
            {
                std::vector<Unit*> candidates;

                for (ThreatReference const* ref : me->GetThreatMgr().GetUnsortedThreatList())
                {
                    if (!ref || ref->IsOffline())
                        continue;

                    Unit* u = ref->GetVictim();
                    if (!u || !u->IsAlive())
                        continue;

                    if ((u->IsPlayer() || IsNPCBot(u)) && IsManaUser(u))
                        candidates.push_back(u);
                }

                if (candidates.empty())
                {
                    std::list<Unit*> nearby;
                    Bcore::AnyUnitInObjectRangeCheck chk(me, 100.0f);
                    Bcore::UnitListSearcher<Bcore::AnyUnitInObjectRangeCheck> srch(me, nearby, chk);
                    Cell::VisitObjects(me, srch, 100.0f);

                    for (Unit* u : nearby)
                    {
                        if (!u->IsAlive())
                            continue;

                        if (!(u->IsPlayer() || IsNPCBot(u)))
                            continue;

                        if (!u->IsHostileTo(me))
                            continue;

                        if (!IsManaUser(u))
                            continue;

                        candidates.push_back(u);
                    }
                }

                if (!candidates.empty())
                {
                    Unit* target = candidates[urand(0, candidates.size() - 1)];
                    me->CastSpell(target, SPELL_DETONATE_MANA, false);
                    Talk(SAY_SPECIAL);
                    AnnounceTargetCallout(target, SPELL_DETONATE_MANA, "Detonate Mana", nullptr, true);
                }

                events.Repeat(30s);
                break;
            }
            // ---- Phase 3 (Guardians) ----
            case EVENT_PHASE_3:
                if (me->HealthBelowPct(45))
                {
                    Talk(SAY_REQUEST_AID);
                    events.DelayEvents(5500ms);
                    events.ScheduleEvent(EVENT_P3_LICH_KING_SAY, 5s);

                    if (GameObject* go = instance->GetGameObject(DATA_KELTHUZAD_PORTAL_1)) go->SetGoState(GO_STATE_ACTIVE);
                    if (GameObject* go = instance->GetGameObject(DATA_KELTHUZAD_PORTAL_2)) go->SetGoState(GO_STATE_ACTIVE);
                    if (GameObject* go = instance->GetGameObject(DATA_KELTHUZAD_PORTAL_3)) go->SetGoState(GO_STATE_ACTIVE);
                    if (GameObject* go = instance->GetGameObject(DATA_KELTHUZAD_PORTAL_4)) go->SetGoState(GO_STATE_ACTIVE);
                }
                else
                    events.Repeat(1s);
                break;

            case EVENT_P3_LICH_KING_SAY:
            {
                if (Creature* cr = instance->GetCreature(DATA_LICH_KING_BOSS))
                    cr->AI()->Talk(SAY_ANSWER_REQUEST);

                // Reduce guardians by ~40% (floor(0.6 * base)), min 1
                uint8 base = RAID_MODE(2, 4, 4, 4);
                uint8 reduced = (uint8)std::max<uint32>(1u, (base * 3u) / 5u);

                for (uint8 i = 0; i < reduced; ++i)
                    events.ScheduleEvent(EVENT_SUMMON_GUARDIAN_OF_ICECROWN, Milliseconds(10000 + (i * 5000)));
                break;
            }

            case EVENT_SUMMON_GUARDIAN_OF_ICECROWN:
                if (Creature* cr = me->SummonCreature(NPC_GUARDIAN_OF_ICECROWN_40, SpawnPool[RAND(0, 1, 3, 4)]))
                {
                    cr->AI()->Talk(EMOTE_GUARDIAN_APPEAR);

                    // Prefer NPCBot offtank if available, add a pinch of initial threat
                    if (Creature* offtank = FindOfftankBot(me, 120.0f))
                    {
                        cr->AddThreat(offtank, 1500.0f); // gentle magnet
                        cr->AI()->AttackStart(offtank);
                    }
                    else if (Unit* v = me->GetVictim())
                    {
                        cr->AI()->AttackStart(v);
                    }
                }
                break;
            }

            if (!me->HasUnitFlag(UNIT_FLAG_DISABLE_MOVE))
                DoMeleeAttackIfReady();
        }
    };
};

class boss_kelthuzad_minion_40 : public CreatureScript
{
public:
    boss_kelthuzad_minion_40() : CreatureScript("boss_kelthuzad_minion_40") { }

    CreatureAI* GetAI(Creature* pCreature) const override
    {
        return GetNaxxramasAI<boss_kelthuzad_minion_40AI>(pCreature);
    }

    struct boss_kelthuzad_minion_40AI : public ScriptedAI
    {
        explicit boss_kelthuzad_minion_40AI(Creature* c) : ScriptedAI(c) { }

        EventMap events;
        bool callHelp{};

        void Reset() override
        {
            me->SetNoCallAssistance(true);
            callHelp = true;
            events.Reset();
        }

        void DoAction(int32 param) override
        {
            if (param == ACTION_CALL_HELP_ON)
            {
                callHelp = true;
            }
            else if (param == ACTION_CALL_HELP_OFF)
            {
                callHelp = false;
            }
            else if (param == ACTION_SECOND_PHASE)
            {
                if (!me->IsInCombat())
                {
                    me->DespawnOrUnsummon(500ms);
                }
            }
            if (param == ACTION_GUARDIANS_OFF)
            {
                me->SetUnitFlag(UNIT_FLAG_NON_ATTACKABLE);
                me->SetUnitFlag(UNIT_FLAG_NOT_SELECTABLE);
                me->RemoveAllAuras();
                EnterEvadeMode();
                me->SetPosition(me->GetHomePosition());
            }
        }

        void MoveInLineOfSight(Unit* who) override
        {
            if (!who->IsPlayer() && !who->IsPet())
                return;

            ScriptedAI::MoveInLineOfSight(who);
        }

        void JustDied(Unit* /*killer*/) override
        {
            if (me->GetEntry() == NPC_UNSTOPPABLE_ABOMINATION_40)
                me->GetInstanceScript()->SetData(DATA_ABOMINATION_KILLED, 0);
        }

        void AttackStart(Unit* who) override
        {
            ScriptedAI::AttackStart(who);
            if (callHelp)
            {
                std::list<Creature*> targets;
                me->GetCreaturesWithEntryInRange(targets, 15.0f, me->GetEntry());
                for (std::list<Creature*>::const_iterator itr = targets.begin(); itr != targets.end(); ++itr)
                {
                    if ((*itr)->GetGUID() != me->GetGUID())
                    {
                        (*itr)->ToCreature()->AI()->DoAction(ACTION_CALL_HELP_OFF);
                        (*itr)->ToCreature()->AI()->AttackStart(who);
                    }
                }
            }

            if (me->GetEntry() != NPC_UNSTOPPABLE_ABOMINATION_40 && me->GetEntry() != NPC_GUARDIAN_OF_ICECROWN_40)
            {
                me->AddThreat(who, 1000000.0f);
            }
        }

        void JustEngagedWith(Unit*  /*who*/) override
        {
            me->SetInCombatWithZone();
            if (me->GetEntry() == NPC_UNSTOPPABLE_ABOMINATION_40)
            {
                events.ScheduleEvent(EVENT_MINION_FRENZY, 1s);
                events.ScheduleEvent(EVENT_MINION_MORTAL_WOUND, 5s);
            }
            else if (me->GetEntry() == NPC_GUARDIAN_OF_ICECROWN_40)
            {
                events.ScheduleEvent(EVENT_MINION_BLOOD_TAP, 15s);
            }
        }

        void KilledUnit(Unit* who) override
        {
            if (who->IsPlayer())
                me->GetInstanceScript()->StorePersistentData(PERSISTENT_DATA_IMMORTAL_FAIL, 1);
        }

        void JustReachedHome() override
        {
            if (me->GetEntry() == NPC_GUARDIAN_OF_ICECROWN_40)
            {
                me->DespawnOrUnsummon();
            }
        }

        void UpdateAI(uint32 diff) override
        {
            if (!UpdateVictim())
                return;

            events.Update(diff);
            if (me->HasUnitState(UNIT_STATE_CASTING))
                return;

            switch (events.ExecuteEvent())
            {
                case EVENT_MINION_MORTAL_WOUND:
                    me->CastSpell(me->GetVictim(), SPELL_MORTAL_WOUND, false);
                    events.Repeat(15s);
                    break;
                case EVENT_MINION_FRENZY:
                    if (me->HealthBelowPct(35))
                    {
                        me->CastSpell(me, SPELL_FRENZY, true);
                        break;
                    }
                    events.Repeat(1s);
                    break;
                case EVENT_MINION_BLOOD_TAP:
                    me->CastSpell(me->GetVictim(), SPELL_BLOOD_TAP, false);
                    events.Repeat(15s);
                    break;
            }
            DoMeleeAttackIfReady();
        }
    };
};

void AddSC_boss_custom_kelthuzad_40()
{
    new boss_kelthuzad_40();
    new boss_kelthuzad_minion_40();
}
