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

#include "Player.h"
#include "ScriptMgr.h"
#include "ScriptedCreature.h"
#include "SpellAuraEffects.h"
#include "SpellScript.h"
#include "../../modules/mod-individual-progression/src/naxx40Scripts/naxxramas.h"
#include <unordered_map>
#include <vector>
#include <string>

enum Spells
{
    SPELL_BERSERK                    = 26662,
    // Marks
    SPELL_MARK_OF_KORTHAZZ           = 28832,
    SPELL_MARK_OF_BLAUMEUX           = 28833,
    SPELL_MARK_OF_MOGRAINE           = 28834, // TODO: Requires Spell DBC Edit
    SPELL_MARK_OF_ZELIEK             = 28835,
    SPELL_MARK_DAMAGE                = 28836,
    // Korth'azz
    SPELL_KORTHAZZ_METEOR            = 300350,
    // Blaumeux
    SPELL_BLAUMEUX_SHADOW_BOLT       = 57374,
    SPELL_BLAUMEUX_VOID_ZONE         = 28863,
    // Zeliek
    SPELL_ZELIEK_HOLY_WRATH          = 300351,
    SPELL_ZELIEK_HOLY_BOLT           = 57376,
    // Mograine
    SPELL_RIVENDARE_UNHOLY_SHADOW    = 28882,

    // NX40
    SPELL_SHIELDWALL                 = 29061, // Shield Wall - All 4 horsemen will shield wall at 50% hp and 20% hp for 20 seconds
    SPELL_SUMMON_PLAYER              = 25104,
};

enum Events
{
    EVENT_MARK_CAST                     = 1,
    EVENT_PRIMARY_SPELL                 = 2,
    EVENT_SECONDARY_SPELL               = 3,
    EVENT_BERSERK                       = 4,
    EVENT_HEALTH_CHECK                  = 5
};

enum Misc
{
    // Horseman
    HORSEMAN_ZELIEK                     = 0,
    HORSEMAN_BLAUMEUX                   = 1,
    HORSEMAN_MOGRAINE                   = 2,
    HORSEMAN_KORTHAZZ                   = 3
};

enum Spirits
{
    // Spells
    SPELL_SUMMON_SPIRIT_ZELIEK    = 28934,
    SPELL_SUMMON_SPIRIT_BLAUMEUX  = 28931,
    SPELL_SUMMON_SPIRIT_MOGRAINE  = 28928,
    SPELL_SUMMON_SPIRIT_KORTHAZZ  = 28932,
    // NPCs
    NPC_SPIRIT_ZELIEK             = 16777,
    NPC_SPIRIT_BLAUMEUX           = 16776,
    NPC_SPIRIT_MOGRAINE           = 16775,
    NPC_SPIRIT_KORTHAZZ           = 16778
};

enum FourHorsemen
{
    SAY_AGGRO       = 0,
    SAY_TAUNT       = 1,
    SAY_SPECIAL     = 2,
    SAY_SLAY        = 3,
    SAY_DEATH       = 4,
    EMOTE_RAGECAST  = 7
};

// MARKS
const uint32 TABLE_SPELL_MARK[4] = {SPELL_MARK_OF_ZELIEK, SPELL_MARK_OF_BLAUMEUX, SPELL_MARK_OF_MOGRAINE, SPELL_MARK_OF_KORTHAZZ};
// SPIRITS
const uint32 TABLE_SPELL_SUMMON_SPIRIT[4] = {SPELL_SUMMON_SPIRIT_ZELIEK, SPELL_SUMMON_SPIRIT_BLAUMEUX, SPELL_SUMMON_SPIRIT_MOGRAINE, SPELL_SUMMON_SPIRIT_KORTHAZZ};

namespace FourHorsemenCrystal
{
    static constexpr uint32 FH_NPC_CRYSTAL = 829913;

    struct Cfg
    {
        bool enabled = true;
        uint32 hp = 45000;
        uint32 spawnIntervalMs = 25000;
    };

    struct PerInstance
    {
        bool active = false;                 // running for this encounter
        ObjectGuid driverGuid;               // which boss AI is ticking the timer
        ObjectGuid currentCrystal;           // currently spawned crystal
        uint32 nextSpawnTimer = 0;           // ms until next spawn (used after death)
        std::vector<Position> spots;         // candidate spawn spots
    };

    // keyed by InstanceScript*
    static std::unordered_map<InstanceScript*, PerInstance> s_mgr;

    static Cfg LoadCfg()
    {
        Cfg c;
        c.enabled = sConfigMgr->GetOption<bool>("Naxx40.FourHorsemen.Crystal.Enabled", true);
        c.hp = sConfigMgr->GetOption<uint32>("Naxx40.FourHorsemen.Crystal.Health", 45000u);
        c.spawnIntervalMs = sConfigMgr->GetOption<uint32>("Naxx40.FourHorsemen.Crystal.SpawnIntervalMs", 25000u);
        return c;
    }

    static bool IsNaxx40(InstanceScript* inst)
    {
        if (!inst) return false;
        Map* map = inst->instance;
        return map && map->GetDifficulty() == RAID_DIFFICULTY_10MAN_HEROIC; 
    }

    static PerInstance& Get(InstanceScript* inst)
    {
        auto& st = s_mgr[inst];
        if (st.spots.empty())
        {
            st.spots.emplace_back(Position{ 2535.94f, -3019.80f, 241.34f, 0.0f });
            st.spots.emplace_back(Position{ 2519.77f, -3001.77f, 241.29f, 0.0f });
            st.spots.emplace_back(Position{ 2535.68f, -2984.58f, 241.31f, 0.0f });
            st.spots.emplace_back(Position{ 2546.96f, -2971.35f, 241.32f, 0.0f });
            st.spots.emplace_back(Position{ 2565.95f, -2967.07f, 241.32f, 0.0f });
            st.spots.emplace_back(Position{ 2588.65f, -2957.21f, 241.32f, 0.0f });
            st.spots.emplace_back(Position{ 2594.40f, -2946.12f, 241.34f, 0.0f });
            st.spots.emplace_back(Position{ 2604.87f, -2953.29f, 241.40f, 0.0f });
            st.spots.emplace_back(Position{ 2580.36f, -2988.94f, 241.38f, 0.0f });
            st.spots.emplace_back(Position{ 2556.50f, -2992.19f, 241.39f, 0.0f });
            st.spots.emplace_back(Position{ 2533.01f, -2995.56f, 241.31f, 0.0f });
            st.spots.emplace_back(Position{ 2514.79f, -3016.08f, 241.29f, 0.0f });
            st.spots.emplace_back(Position{ 2527.33f, -3029.52f, 241.34f, 0.0f });
            st.spots.emplace_back(Position{ 2494.37f, -2976.26f, 241.28f, 0.0f });
            st.spots.emplace_back(Position{ 2470.35f, -2974.44f, 241.28f, 0.0f });
            st.spots.emplace_back(Position{ 2474.21f, -2952.07f, 241.28f, 0.0f });
            st.spots.emplace_back(Position{ 2504.51f, -2963.30f, 241.28f, 0.0f });
            st.spots.emplace_back(Position{ 2509.18f, -2950.73f, 245.55f, 0.0f });
            st.spots.emplace_back(Position{ 2531.74f, -2950.42f, 245.55f, 0.0f });
            st.spots.emplace_back(Position{ 2541.50f, -2932.45f, 241.28f, 0.0f });
            st.spots.emplace_back(Position{ 2567.35f, -2942.07f, 241.28f, 0.0f });
            st.spots.emplace_back(Position{ 2547.83f, -2917.69f, 241.28f, 0.0f });
            st.spots.emplace_back(Position{ 2548.84f, -2896.51f, 241.28f, 0.0f });
            st.spots.emplace_back(Position{ 2524.88f, -2893.79f, 241.28f, 0.0f });
            st.spots.emplace_back(Position{ 2514.76f, -2914.61f, 241.28f, 0.0f });
            st.spots.emplace_back(Position{ 2490.48f, -2906.42f, 241.28f, 0.0f });
            st.spots.emplace_back(Position{ 2486.71f, -2933.43f, 241.28f, 0.0f });
            st.spots.emplace_back(Position{ 2465.13f, -2933.77f, 241.28f, 0.0f });
            st.spots.emplace_back(Position{ 2468.83f, -2952.30f, 241.28f, 0.0f });
            st.spots.emplace_back(Position{ 2484.66f, -2948.95f, 241.28f, 0.0f });
            st.spots.emplace_back(Position{ 2537.35f, -2967.80f, 241.29f, 0.0f });
        }
        return st;
    }

    static void Announce(InstanceScript* inst, std::string const& msg)
    {
        if (!inst) return;
        inst->DoSendNotifyToInstance(msg.c_str());
    }

    static Creature* GetCreatureByGuid(WorldObject* ctx, ObjectGuid const& g)
    {
        return (ctx && g) ? ObjectAccessor::GetCreature(*ctx, g) : nullptr;
    }

    static void DespawnCurrent(InstanceScript* inst, WorldObject* ctx)
    {
        if (!inst) return;
        auto& m = Get(inst);
        if (m.currentCrystal)
        {
            if (Creature* cr = GetCreatureByGuid(ctx, m.currentCrystal))
                cr->DespawnOrUnsummon();
            m.currentCrystal.Clear();
        }
    }

    static void RemoveAllMarks(InstanceScript* inst)
    {
        if (!inst) return;
        // Remove current Mark auras from all players (bots are included in this function)
        inst->DoRemoveAurasDueToSpellOnPlayers(SPELL_MARK_OF_ZELIEK);
        inst->DoRemoveAurasDueToSpellOnPlayers(SPELL_MARK_OF_BLAUMEUX);
        inst->DoRemoveAurasDueToSpellOnPlayers(SPELL_MARK_OF_MOGRAINE);
        inst->DoRemoveAurasDueToSpellOnPlayers(SPELL_MARK_OF_KORTHAZZ);
    }

    static void SpawnOne(InstanceScript* inst, WorldObject* ctx)
    {
        if (!inst || !ctx) return;
        auto& m = Get(inst);
        if (m.spots.empty() || m.currentCrystal) return;

        Cfg cfg = LoadCfg();
        if (!cfg.enabled || !IsNaxx40(inst)) return;

        Position spot = m.spots[urand(0u, uint32(m.spots.size() - 1))];

        // Summon via a WorldObject (Creature/GameObject), not Map:
        if (Creature* cr = ctx->SummonCreature(FH_NPC_CRYSTAL, spot, TEMPSUMMON_MANUAL_DESPAWN))
        {
            cr->SetUnitFlag(UNIT_FLAG_DISABLE_MOVE);
            cr->SetReactState(REACT_PASSIVE);
            cr->SetMaxHealth(cfg.hp);
            cr->SetHealth(cfg.hp);
            cr->SetRegeneratingHealth(false);
            cr->SetInCombatWithZone();

            m.currentCrystal = cr->GetGUID();
            Announce(inst, "|cffff3c3cA necrotic crystal has appeared! Destroy it to suppress the Marks!|r");
        }
    }

    static void Start(InstanceScript* inst, Creature* me)
    {
        if (!inst || !me) return;
        if (!IsNaxx40(inst)) return;

        Cfg cfg = LoadCfg();
        if (!cfg.enabled) return;

        auto& m = Get(inst);
        if (!m.active)
        {
            m.active = true;
            m.driverGuid = me->GetGUID();
            m.nextSpawnTimer = 0; // spawn immediately
        }
    }

    static void Stop(InstanceScript* inst, WorldObject* ctx)
    {
        if (!inst) return;
        auto& m = Get(inst);
        m.active = false;
        m.driverGuid.Clear();
        m.nextSpawnTimer = 0;
        DespawnCurrent(inst, ctx);
    }

    static void OnCrystalKilled(InstanceScript* inst, WorldObject* ctx)
    {
        if (!inst) return;
        auto& m = Get(inst);
        m.currentCrystal.Clear();

        RemoveAllMarks(inst);

        Cfg cfg = LoadCfg();
        m.nextSpawnTimer = cfg.spawnIntervalMs;
    }

    // Called from every horseman UpdateAI; only the "driver" decrements timers/spawns.
    static void Tick(InstanceScript* inst, Creature* me, uint32 diff)
    {
        if (!inst || !me) return;
        auto& m = Get(inst);
        if (!m.active) return;

        // elect/refresh driver using WorldObject lookups
        if (!m.driverGuid)
            m.driverGuid = me->GetGUID();
        else
        {
            Creature* driver = GetCreatureByGuid(me, m.driverGuid);
            if (!driver || !driver->IsAlive())
                m.driverGuid = me->GetGUID();
        }

        if (m.driverGuid != me->GetGUID())
            return; // only driver ticks

        if (!m.currentCrystal)
        {
            if (m.nextSpawnTimer == 0)
                SpawnOne(inst, me);
            else
                m.nextSpawnTimer = (m.nextSpawnTimer > diff) ? m.nextSpawnTimer - diff : 0;
        }
    }
}

class boss_four_horsemen_40 : public CreatureScript
{
public:
    boss_four_horsemen_40() : CreatureScript("boss_four_horsemen_40") { }

    CreatureAI* GetAI(Creature* pCreature) const override
    {
        return GetNaxxramasAI<boss_four_horsemen_40AI>(pCreature);
    }

    struct boss_four_horsemen_40AI : public BossAI
    {
        explicit boss_four_horsemen_40AI(Creature* c) : BossAI(c, BOSS_HORSEMAN)
        {
            switch (me->GetEntry())
            {
                case NPC_SIR_ZELIEK_40:
                    horsemanId = HORSEMAN_ZELIEK;
                    break;
                case NPC_LADY_BLAUMEUX_40:
                    horsemanId = HORSEMAN_BLAUMEUX;
                    break;
                case NPC_HIGHLORD_MOGRAINE_40:
                    horsemanId = HORSEMAN_MOGRAINE;
                    break;
                case NPC_THANE_KORTHAZZ_40:
                    horsemanId = HORSEMAN_KORTHAZZ;
                    break;
            }
        }

        EventMap events;
        uint8 horsemanId;
        bool doneFirstShieldWall;

        bool IsInRoom()
        {
            if (me->GetExactDist(2535.1f, -2968.7f, 241.3f) > 100.0f)
            {
                EnterEvadeMode();
                return false;
            }
            return true;
        }

        void Reset() override
        {
            BossAI::Reset();
            FourHorsemenCrystal::Stop(instance, me);
            me->SetPosition(me->GetHomePosition());
            events.Reset();
            events.RescheduleEvent(EVENT_MARK_CAST, 20s);
            events.RescheduleEvent(EVENT_BERSERK, 600s);
            summons.DespawnAll(); // despawn spirits
            if ((me->GetEntry() != NPC_LADY_BLAUMEUX_40 && me->GetEntry() != NPC_SIR_ZELIEK_40))
            {
                events.RescheduleEvent(EVENT_PRIMARY_SPELL, 10s, 15s);
            }
            else
            {
                events.RescheduleEvent(EVENT_SECONDARY_SPELL, 15s);
            }
            doneFirstShieldWall = false;
        }

        void KilledUnit(Unit* who) override
        {
            if (!who->IsPlayer())
                return;

            Talk(SAY_SLAY);
            instance->StorePersistentData(PERSISTENT_DATA_IMMORTAL_FAIL, 1);
        }

        void SpellHitTarget(Unit* target, SpellInfo const* spellInfo) override
        {
            if (spellInfo->Id == TABLE_SPELL_MARK[horsemanId])
                DoModifyThreatByPercent(target, -50);
        }

        void JustDied(Unit*  killer) override
        {
            BossAI::JustDied(killer);
            Talk(SAY_DEATH);

            if (instance->GetBossState(BOSS_HORSEMAN) == DONE)
            {
                FourHorsemenCrystal::Stop(instance, me);
                if (!me->GetMap()->GetPlayers().IsEmpty())
                {
                    if (Creature* spirit = GetClosestCreatureWithEntry(me, NPC_SPIRIT_ZELIEK, 200.0f))
                        spirit->DespawnOrUnsummon();
                    if (Creature* spirit = GetClosestCreatureWithEntry(me, NPC_SPIRIT_BLAUMEUX, 200.0f))
                        spirit->DespawnOrUnsummon();
                    if (Creature* spirit = GetClosestCreatureWithEntry(me, NPC_SPIRIT_MOGRAINE, 200.0f))
                        spirit->DespawnOrUnsummon();
                    if (Creature* spirit = GetClosestCreatureWithEntry(me, NPC_SPIRIT_KORTHAZZ, 200.0f))
                        spirit->DespawnOrUnsummon();
                    if (Player* player = me->GetMap()->GetPlayers().getFirst()->GetSource())
                        if (GameObject* chest = player->SummonGameObject(GO_HORSEMEN_CHEST_40, 2514.8f, -2944.9f, 245.55f, 5.51f, 0, 0, 0, 0, 0))
                            chest->SetLootRecipient(me);
                }
            }
            else
            {
                DoCastSelf(TABLE_SPELL_SUMMON_SPIRIT[horsemanId], true);
            }
        }

        void JustSummoned(Creature* summon) override
        {
            summons.Summon(summon);
            summons.DoZoneInCombat();
            summon->SetUnitFlag(UNIT_FLAG_DISABLE_MOVE);
        }

        void JustEngagedWith(Unit* who) override
        {
            BossAI::JustEngagedWith(who);
            Talk(SAY_AGGRO);
            events.ScheduleEvent(EVENT_HEALTH_CHECK, 1s);
            FourHorsemenCrystal::Start(instance, me);
        }

        void UpdateAI(uint32 diff) override
        {
            if (!IsInRoom())
                return;

            if (!UpdateVictim())
                return;

            FourHorsemenCrystal::Tick(instance, me, diff);

            if (Unit* victim = me->GetVictim())
                if (!me->IsWithinDistInMap(victim, VISIBILITY_DISTANCE_NORMAL))
                    me->CastSpell(victim, SPELL_SUMMON_PLAYER, true);

            events.Update(diff);
            if (me->HasUnitState(UNIT_STATE_CASTING))
                return;

            switch (events.ExecuteEvent())
            {
                case EVENT_MARK_CAST:
                    me->CastSpell(me, TABLE_SPELL_MARK[horsemanId], false);
                    events.Repeat(12s);
                    return;
                case EVENT_BERSERK:
                    Talk(SAY_SPECIAL);
                    me->CastSpell(me, SPELL_BERSERK, true);
                    return;
                case EVENT_PRIMARY_SPELL:
                    Talk(SAY_TAUNT);
                    if (horsemanId == HORSEMAN_ZELIEK)
                    {
                        int32 bp0 = 1010; // spell not used in vanilla, reduced damage from ~2.5 to ~1.2k
                        me->CastCustomSpell(me->GetVictim(), SPELL_ZELIEK_HOLY_BOLT, &bp0, 0, 0, false);
                    }
                    else if (horsemanId == HORSEMAN_BLAUMEUX)
                    {
                        int32 bp0 = 1010; // spell not used in vanilla, reduced damage from ~2.5 to ~1.2k
                        me->CastCustomSpell(me->GetVictim(), SPELL_BLAUMEUX_SHADOW_BOLT, &bp0, 0, 0, false);
                    }
                    else if (horsemanId == HORSEMAN_MOGRAINE)
                    {
                        // same dbc as vanilla. Shadow damage instead of fire
                        me->CastSpell(me->GetVictim(), SPELL_RIVENDARE_UNHOLY_SHADOW, false);
                    }
                    else // HORSEMAN_KORTHAZZ
                    {
                        int32 bp0 = 10200; // 14.5k to 13.5k
                        me->CastCustomSpell(me->GetVictim(), SPELL_KORTHAZZ_METEOR, &bp0, 0, 0, false);
                    }
                    events.Repeat(15s);
                    return;
                case EVENT_SECONDARY_SPELL:
                    if (horsemanId == HORSEMAN_ZELIEK)
                    {
                        me->CastSpell(me->GetVictim(), SPELL_ZELIEK_HOLY_WRATH, false);
                    }
                    else // HORSEMAN_BLAUMEUX
                        me->CastSpell(me->GetVictim(), SPELL_BLAUMEUX_VOID_ZONE, false);
                    events.Repeat(15s);
                    return;
                case EVENT_HEALTH_CHECK:
                    if (!doneFirstShieldWall && me->GetHealthPct() <= 50.0f)
                    {
                        DoCastSelf(SPELL_SHIELDWALL, true);
                        doneFirstShieldWall = true;
                        events.Repeat(1s);
                        break;
                    }
                    if (doneFirstShieldWall && me->GetHealthPct() <= 20.0f)
                    {
                        if (!me->HasAura(SPELL_SHIELDWALL)) // prevent refresh of first shield wall
                            DoCastSelf(SPELL_SHIELDWALL, true);
                        break;
                    }
                    events.Repeat(1s);
                    return;
            }
            DoMeleeAttackIfReady();
        }
    };
};

class npc_four_horsemen_crystal_40 : public CreatureScript
{
public:
    npc_four_horsemen_crystal_40() : CreatureScript("npc_four_horsemen_crystal_40") {}

    struct npc_four_horsemen_crystal_40AI : public ScriptedAI
    {
        using ScriptedAI::ScriptedAI;

        void Reset() override
        {
            me->SetUnitFlag(UNIT_FLAG_DISABLE_MOVE);
            me->SetReactState(REACT_PASSIVE);
            me->SetInCombatWithZone(); // make sure it's in combat even if Reset() is the only callback
        }

        void JustDied(Unit* /*killer*/) override
        {
            if (InstanceScript* inst = me->GetInstanceScript())
                FourHorsemenCrystal::OnCrystalKilled(inst, me);
        }
    };

    CreatureAI* GetAI(Creature* c) const override { return new npc_four_horsemen_crystal_40AI(c); }
};

class spell_four_horsemen_mark_aura : public AuraScript
{
    PrepareAuraScript(spell_four_horsemen_mark_aura);

    // --- Config for Naxx40 (10H) only ---
    // Reads once (on first use). If you want live-reloadable values, remove the 'static' and read every call.
    static int32 GetNaxx40MarkDamageForStacks(uint8 stacks)
    {
        static int32 S1 = sConfigMgr->GetOption<int32>("Naxx40.FourHorsemen.Mark.S1", 0);
        static int32 S2 = sConfigMgr->GetOption<int32>("Naxx40.FourHorsemen.Mark.S2", 250);
        static int32 S3 = sConfigMgr->GetOption<int32>("Naxx40.FourHorsemen.Mark.S3", 1000);
        static int32 S4 = sConfigMgr->GetOption<int32>("Naxx40.FourHorsemen.Mark.S4", 3000);
        static int32 MULT = sConfigMgr->GetOption<int32>("Naxx40.FourHorsemen.Mark.MultiplierPerStack", 1000); // used for stacks >= 5

        switch (stacks)
        {
        case 0:
        case 1: return S1;
        case 2: return S2;
        case 3: return S3;
        case 4: return S4;
        default: return MULT * int32(stacks); // 5+ uses multiplier * stacks
        }
    }

    void OnApply(AuraEffect const* /*aurEff*/, AuraEffectHandleModes /*mode*/)
    {
        Unit* caster = GetCaster();
        if (!caster)
            return;

        int32 damage = 0;
        uint8 stacks = GetStackAmount();

        // Default (non-10H) = your existing values
        switch (stacks)
        {
        case 1: damage = 0; break;
        case 2: damage = 500; break;
        case 3: damage = 1500; break;
        case 4: damage = 4000; break;
        case 5: damage = 12000; break;
        case 6: damage = 20000; break;
        default:
            damage = 20000 + 1000 * int32(stacks - 7);
            break;
        }

        // Override ONLY for Naxx 40 (10H)
        if (caster->GetMap() && caster->GetMap()->GetDifficulty() == RAID_DIFFICULTY_10MAN_HEROIC)
        {
            damage = GetNaxx40MarkDamageForStacks(stacks);
        }

        if (damage > 0)
            caster->CastCustomSpell(SPELL_MARK_DAMAGE, SPELLVALUE_BASE_POINT0, damage, GetTarget());
    }

    void Register() override
    {
        AfterEffectApply += AuraEffectApplyFn(spell_four_horsemen_mark_aura::OnApply, EFFECT_0, SPELL_AURA_DUMMY, AURA_EFFECT_HANDLE_REAL_OR_REAPPLY_MASK);
    }
};

void AddSC_boss_custom_four_horsemen_40()
{
    new boss_four_horsemen_40();
    new npc_four_horsemen_crystal_40();
    RegisterSpellScript(spell_four_horsemen_mark_aura);
}

