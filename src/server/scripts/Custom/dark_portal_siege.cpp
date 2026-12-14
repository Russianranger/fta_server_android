#include "DarkPortalSiege.h"
#include "EncounterTelegraph.h"
#include "Chat.h"
#include "DBCStores.h"
#include "Creature.h"
#include "GameObject.h"
#include "GameObjectScript.h"
#include "GameTime.h"
#include "Group.h"
#include "GroupMgr.h"
#include "InstanceMapScript.h"
#include "InstanceScript.h"
#include "Item.h"
#include "ItemScript.h"
#include "Log.h"
#include "Map.h"
#include "MotionMaster.h"
#include "ObjectAccessor.h"
#include "ObjectMgr.h"
#include "Player.h"
#include "PlayerScript.h"
#include "RBAC.h"
#include "ScriptedCreature.h"
#include "ScriptedGossip.h"
#include "SpellAuraEffects.h"
#include "SpellMgr.h"
#include "SpellScript.h"
#include "SpellScriptLoader.h"
#include "TemporarySummon.h"
#include "Vehicle.h"
#include "WorldStatePackets.h"
#include "WorldSession.h"
#include "botmgr.h"

#include <algorithm>
#include <array>
#include <bit>
#include <cmath>
#include <list>
#include <unordered_map>
#include <unordered_set>
#include <sstream>
#include <vector>

using namespace DarkPortalSiege;

namespace
{
    enum Events : uint32
    {
        EVENT_CHECK_ASSAULT = 1,
        EVENT_NEXT_WAVE,
        EVENT_RESET_ASSAULT,
        EVENT_RECOVER_RAID,
        EVENT_PRIMARY_SPELL,
        EVENT_SECONDARY_SPELL,
        EVENT_REINFORCEMENTS,
        EVENT_ENRAGE,
        EVENT_COMPLETE_BOSS,
        EVENT_RESTORE_GARRISON,
        EVENT_FORM_UP,
        EVENT_ADVENTURER_SUPPORT,
        EVENT_INFERNUS_HEAT,
        EVENT_INFERNUS_PULSE,
        EVENT_SUPPLY_READY,
        EVENT_RESTORE_AMBIENT_CAMP,
        EVENT_FIRE_WARD,
        EVENT_COMMAND_BANNER,
        EVENT_COMMAND_EXPIRE,
        EVENT_COMMAND_FOCUS,
        EVENT_COMMAND_FOCUS_END,
        EVENT_BOMBARDMENT,
        EVENT_PLAYER_OBJECTIVE,
        EVENT_OBJECTIVE_CHECK,
        EVENT_OBJECTIVE_FEEDBACK,
        EVENT_OBJECTIVE_COMPLETE,
        EVENT_OBJECTIVE_EXPIRE,
        EVENT_EXPOSURE_END
    };

    enum Spells : uint32
    {
        SPELL_VANGUARD_CLEAVE = 902300,
        SPELL_VANGUARD_REND = 902301,
        SPELL_VANGUARD_STOMP = 902302,
        SPELL_VANGUARD_RAIN = 902303,
        SPELL_VANGUARD_SHADOW_BOLT = 902304,
        SPELL_VANGUARD_FIREBALL = 902305,
        SPELL_VANGUARD_FIRE_WARD = 902306,
        SPELL_VANGUARD_THROW = 902307,
        SPELL_VANGUARD_FLASH_HEAL = 902308,
        SPELL_VANGUARD_PULSE = 902309,
        SPELL_VANGUARD_FEL_IMPACT = 902310,
        SPELL_VANGUARD_SHADOW_IMPACT = 902311,
        SPELL_VANGUARD_FEL_SOLDIER = 902312,
        SPELL_VANGUARD_SHADOW_SOLDIER = 902313,
        SPELL_VANGUARD_MEDICAL_SUPPLIES = 902401,
        SPELL_TEAR_DOWN_COMMAND_BANNER = 901402,

        SPELL_LEGION_CLEAVE = 903300,
        SPELL_LEGION_REND = 903301,
        SPELL_LEGION_STOMP = 903302,
        SPELL_LEGION_RAIN = 903303,
        SPELL_LEGION_SHADOW_BOLT = 903304,
        SPELL_LEGION_FIREBALL = 903305,
        SPELL_LEGION_SHIVAN_SLASH = 903306,
        SPELL_LEGION_PULSE = 903307,
        SPELL_LEGION_FEL_IMPACT = 903308,
        SPELL_LEGION_SHADOW_IMPACT = 903309,
        SPELL_LEGION_FEL_SOLDIER = 903310,
        SPELL_LEGION_SHADOW_SOLDIER = 903311,
        SPELL_VANGUARD_ENEMY_CLEAVE = 903320,
        SPELL_VANGUARD_ENEMY_REND = 903321,
        SPELL_VANGUARD_ENEMY_STOMP = 903322,
        SPELL_VANGUARD_ENEMY_RAIN = 903323,
        SPELL_VANGUARD_ENEMY_SHADOW_BOLT = 903324,
        SPELL_VANGUARD_ENEMY_FIREBALL = 903325,
        SPELL_VANGUARD_ENEMY_SHIVAN_SLASH = 903326,
        SPELL_VANGUARD_ENEMY_PULSE = 903327,
        SPELL_VANGUARD_ENEMY_FEL_IMPACT = 903328,
        SPELL_VANGUARD_ENEMY_SHADOW_IMPACT = 903329,
        SPELL_VANGUARD_ENEMY_FEL_SOLDIER = 903330,
        SPELL_VANGUARD_ENEMY_SHADOW_SOLDIER = 903331,

        SPELL_CLEAVE = 15284,
        SPELL_REND = 29578,
        SPELL_WAR_STOMP = 16727,
        SPELL_RAIN_OF_FIRE = 31340,
        SPELL_SHADOW_BOLT = 31618,
        SPELL_FIREBALL = 33417,
        SPELL_FIRE_WARD = 27128,
        SPELL_SHOOT = 6660,
        SPELL_THROW = 15607,
        SPELL_FLASH_HEAL = 10917,
        SPELL_BERSERK = 26662,
        SPELL_DEMONIC_ARRIVAL = 19484,
        SPELL_NETHER_PORTAL_VISUAL = 900201,
        SPELL_SHIVAN_SLASH = 66378,
        SPELL_INFERNUS_HEAT = 900202,
        SPELL_INFERNUS_PULSE = 900203,
        SPELL_DEFENDER_WARD = 900204,
        SPELL_DEFENDER_MENDING = 900205,
        SPELL_KARGAN_DEMORALIZE = 900206,
        SPELL_KARGAN_RALLY = 900207,
        SPELL_SERADUS_HEAL = 900208,
        // Existing native damage and cosmetic-only impact records used by Well of Eternity.
        SPELL_FEL_IMPACT = 939100,
        SPELL_SHADOW_IMPACT = 939104,
        SPELL_FEL_EXPLOSION_VISUAL = 976030,
        SPELL_VOID_EXPLOSION_VISUAL = 939116,
        SPELL_BREACH_CHARGE = 901303,
        SPELL_BREACH_RELEASE = 901304,
        SPELL_EXPEDITION_LAST_LIGHT = 901306,
        SPELL_EXPEDITION_MEDICAL_SUPPLIES = 901401
    };

    enum GossipActions : uint32
    {
        GOSSIP_ENTER = 1,
        GOSSIP_FORM_RAID,
        GOSSIP_BEGIN_ASSAULT,
        GOSSIP_LEAVE,
        GOSSIP_CALL_CHAMPION,
        GOSSIP_DECLINE,
        GOSSIP_RESTART_EXPEDITION,
        GOSSIP_USE_WARD,
        GOSSIP_USE_MENDING,
        GOSSIP_COLLECT_MEDICAL_SUPPLIES,
        GOSSIP_ENTER_VANGUARD,
        GOSSIP_FORM_VANGUARD
    };

    enum Movement : uint32
    {
        POINT_MARCH = 1,
        POINT_BATTLE_LINE,
        POINT_AMBIENT,
        POINT_FORMATION
    };

    constexpr uint32 GossipTextId = 68000;
    constexpr uint32 AidCacheEntry = 68001;
    constexpr uint32 MendingFocusEntry = 68002;
    constexpr uint32 AidCacheText = 68038;
    constexpr uint32 SupplyCharges = 4;
    constexpr uint32 MedicalSuppliesEntry = 901401;
    constexpr uint32 MedicalSupplyUses = 5;
    constexpr uint32 MedicalSupplyTargets = 5;
    constexpr int32 MedicalSupplyHealing = 20000;
    constexpr uint32 MedicalSupplyCooldownSeconds = 180;
    // SpellVisualKit IDs from Divine Shield's cast and Renew's impact, respectively.
    constexpr uint32 AegisActivationVisual = 417;
    constexpr uint32 MendingActivationVisual = 435;
    // Flash Heal's impact kit has no cast animation and does not interrupt the player's visual channel.
    constexpr uint32 ObjectiveCompletionVisual = 2730;
    constexpr uint32 WaveCount = 3;
    constexpr uint32 WaveSizes[EncounterCount] = { 12, 15, 18 };
    constexpr uint32 VanguardWaveSizes[EncounterCount] = { 6, 8, 10 };
    constexpr uint32 NoStage = EncounterCount;

    constexpr uint32 GarrisonSpawnFirst = 9100100;
    constexpr uint32 VanguardGarrisonFirst = 9200100;
    constexpr uint32 VanguardMedicalSupplies = 902401;
    constexpr uint32 GarrisonSpawnCount = 36;
    constexpr uint32 CombatGarrisonCount = 18;
    constexpr uint64 CombatGarrisonMask = (uint64(1) << CombatGarrisonCount) - 1;
    constexpr uint32 WorldStateFirst = 9100;
    constexpr uint32 WorldStateCount = 7;
    struct MusicTrack
    {
        uint32 soundId;
        uint32 durationMs;
    };

    // MP3 durations measured from the delivered files; the extra second between tracks avoids clipping the tail.
    constexpr std::array<MusicTrack, 5> RaidMusic = {{
        { 992300, 240730 }, // Beyond the Obsidian Gate
        { 992301, 127760 }, // Demon Hunter, Part 1
        { 992302, 154940 }, // Tomb of Sargeras
        { 992303, 111110 }, // Fel Titan
        { 992304, 122860 }  // Argus, Part 2
    }};
    // The vertices are the playable inner edge; client/VMAP collision extends outward.
    Position const BattlefieldBoundary[] =
    {
        { -244.68f, 1193.00f, 42.96f, 0.0f },
        { -264.18f, 1188.81f, 41.96f, 0.0f },
        { -266.01f, 1180.69f, 41.88f, 0.0f },
        { -280.27f, 1180.99f, 42.80f, 0.0f },
        { -296.49f, 1175.19f, 42.04f, 0.0f },
        { -327.22f, 1164.06f, 41.61f, 0.0f },
        { -315.80f, 1151.29f, 41.55f, 0.0f },
        { -322.05f, 1134.02f, 41.66f, 0.0f },
        { -323.81f, 1111.83f, 41.65f, 0.0f },
        { -323.52f, 1097.68f, 42.92f, 0.0f },
        { -323.32f, 1095.21f, 43.35f, 0.0f },
        { -289.96f, 1082.81f, 54.33f, 0.0f },
        { -292.14f, 1064.61f, 53.92f, 0.0f },
        { -291.64f, 1034.20f, 53.83f, 0.0f },
        { -323.76f, 1032.75f, 53.58f, 0.0f },
        { -376.39f, 1028.62f, 54.12f, 0.0f },
        { -377.12f, 938.17f, 53.82f, 0.0f },
        { -355.61f, 938.30f, 54.29f, 0.0f },
        { -144.35f, 960.00f, 54.28f, 0.0f },
        { -143.73f, 938.84f, 54.29f, 0.0f },
        { -119.58f, 939.54f, 53.69f, 0.0f },
        { -121.42f, 1035.98f, 53.81f, 0.0f },
        { -175.86f, 1033.06f, 54.13f, 0.0f },
        { -207.02f, 1034.24f, 53.75f, 0.0f },
        { -208.72f, 1085.15f, 53.80f, 0.0f },
        { -220.82f, 1086.49f, 53.75f, 0.0f },
        { -218.09f, 1095.22f, 42.75f, 0.0f },
        { -174.73f, 1097.25f, 42.59f, 0.0f },
        { -174.71f, 1146.99f, 41.52f, 0.0f },
        { -184.55f, 1185.57f, 41.75f, 0.0f },
        { -228.00f, 1192.31f, 42.22f, 0.0f },
    };

    bool IsInsideBattlefield(Position const& position)
    {
        if (position.GetPositionZ() < 1.0f || position.GetPositionZ() > 95.0f)
            return false;

        bool inside = false;
        float const x = position.GetPositionX();
        float const y = position.GetPositionY();
        for (uint32 i = 0, j = std::size(BattlefieldBoundary) - 1; i < std::size(BattlefieldBoundary); j = i++)
        {
            Position const& a = BattlefieldBoundary[i];
            Position const& b = BattlefieldBoundary[j];
            if ((a.GetPositionY() > y) != (b.GetPositionY() > y) &&
                x < (b.GetPositionX() - a.GetPositionX()) * (y - a.GetPositionY()) /
                    (b.GetPositionY() - a.GetPositionY()) + a.GetPositionX())
                inside = !inside;
        }
        return inside;
    }

    Unit const* GetSiegePlayerBody(Player const* player)
    {
        if (!player)
            return nullptr;
        if (Unit const* body = player->GetVehicleBase())
            if (body->GetEntry() == NPC_WARFRAME_60 || body->GetEntry() == NPC_WARFRAME_70)
            {
                Vehicle const* vehicle = player->GetVehicle();
                if (!body->IsInWorld() || !body->IsAlive() || !vehicle || vehicle->GetPassenger(0) != player)
                    return nullptr;
                return body;
            }
        return player;
    }

    bool IsActiveSiegePlayer(Player const* player, Creature const& source)
    {
        Unit const* body = GetSiegePlayerBody(player);
        return player && player->IsInWorld() && player->FindMap() == source.FindMap() && player->IsAlive() &&
            !player->IsGameMaster() && !player->HasSpiritOfRedemptionAura() && !player->IsBeingTeleported() &&
            !player->IsInFlight() && body && body->FindMap() == source.FindMap() &&
            source.InSamePhase(body) && IsInsideBattlefield(*body);
    }

    bool FindObjectivePosition(Creature& boss, Position& result)
    {
        std::list<Creature*> warnings;
        boss.GetCreatureListWithEntryInGrid(warnings, EncounterTelegraph::HELPER_ENTRY, 60.0f);
        uint32 const start = urand(0, 15);
        for (float distance : { 20.0f, 16.0f, 24.0f })
            for (uint32 index = 0; index < 16; ++index)
            {
                float const angle = float(start + index) * float(M_PI) / 8.0f;
                Position position = boss.GetPosition();
                boss.GetNearPoint(nullptr, position.m_positionX, position.m_positionY, position.m_positionZ,
                    0.0f, distance, angle);
                boss.UpdateAllowedPositionZ(position.m_positionX, position.m_positionY, position.m_positionZ);
                if (!IsInsideBattlefield(position) || boss.GetExactDist2d(&position) < 15.0f ||
                    std::abs(position.GetPositionZ() - boss.GetPositionZ()) > 4.0f ||
                    std::any_of(warnings.begin(), warnings.end(), [&position](Creature const* warning)
                    {
                        return warning->GetExactDist2d(&position) < 12.0f;
                    }))
                    continue;
                for (auto const& ref : boss.GetMap()->GetPlayers())
                    if (Player* player = ref.GetSource())
                        if (Unit const* body = GetSiegePlayerBody(player))
                            if (IsActiveSiegePlayer(player, boss) && body->GetExactDist2d(&position) <= 35.0f &&
                                std::abs(body->GetPositionZ() - position.GetPositionZ()) <= 4.0f &&
                                body->IsWithinLOS(position.GetPositionX(), position.GetPositionY(),
                                    position.GetPositionZ() + 1.0f))
                            {
                                result = position;
                                return true;
                            }
            }
        return false;
    }

    bool IsEnemy(uint32 entry);

    uint32 SiegeSpell(WorldObject const* caster, uint32 spell)
    {
        bool const vanguard = caster->GetMapId() == VanguardMapId;
        if (IsEnemy(caster->GetEntry()))
            switch (spell)
            {
                case SPELL_CLEAVE: return vanguard ? SPELL_VANGUARD_ENEMY_CLEAVE : SPELL_LEGION_CLEAVE;
                case SPELL_REND: return vanguard ? SPELL_VANGUARD_ENEMY_REND : SPELL_LEGION_REND;
                case SPELL_WAR_STOMP: return vanguard ? SPELL_VANGUARD_ENEMY_STOMP : SPELL_LEGION_STOMP;
                case SPELL_RAIN_OF_FIRE: return vanguard ? SPELL_VANGUARD_ENEMY_RAIN : SPELL_LEGION_RAIN;
                case SPELL_SHADOW_BOLT:
                    return vanguard ? SPELL_VANGUARD_ENEMY_SHADOW_BOLT : SPELL_LEGION_SHADOW_BOLT;
                case SPELL_FIREBALL: return vanguard ? SPELL_VANGUARD_ENEMY_FIREBALL : SPELL_LEGION_FIREBALL;
                case SPELL_SHIVAN_SLASH:
                    return vanguard ? SPELL_VANGUARD_ENEMY_SHIVAN_SLASH : SPELL_LEGION_SHIVAN_SLASH;
                case SPELL_INFERNUS_PULSE: return vanguard ? SPELL_VANGUARD_ENEMY_PULSE : SPELL_LEGION_PULSE;
                default: break;
            }
        if (caster->GetMapId() != VanguardMapId)
            return spell;
        switch (spell)
        {
            case SPELL_CLEAVE: return SPELL_VANGUARD_CLEAVE;
            case SPELL_REND: return SPELL_VANGUARD_REND;
            case SPELL_WAR_STOMP: return SPELL_VANGUARD_STOMP;
            case SPELL_RAIN_OF_FIRE: return SPELL_VANGUARD_RAIN;
            case SPELL_SHADOW_BOLT: return SPELL_VANGUARD_SHADOW_BOLT;
            case SPELL_FIREBALL: return SPELL_VANGUARD_FIREBALL;
            case SPELL_FIRE_WARD: return SPELL_VANGUARD_FIRE_WARD;
            case SPELL_THROW: return SPELL_VANGUARD_THROW;
            case SPELL_FLASH_HEAL: return SPELL_VANGUARD_FLASH_HEAL;
            case SPELL_INFERNUS_PULSE: return SPELL_VANGUARD_PULSE;
            default: return spell;
        }
    }

    bool IsGarrison(uint32 entry)
    {
        entry = BaseEntry(entry);
        return entry >= NPC_GARRISON_FIRST && entry <= NPC_GARRISON_COMBAT_LAST;
    }

    bool IsAmbientCamp(uint32 entry)
    {
        entry = BaseEntry(entry);
        return entry > NPC_GARRISON_COMBAT_LAST && entry <= NPC_GARRISON_LAST;
    }

    constexpr uint32 BossEntries[EncounterCount] = { NPC_WRATH_LORD, NPC_INFERNUS, NPC_PIT_COMMANDER };
    constexpr uint32 WaveEntries[EncounterCount][8] =
    {
        { NPC_FEL_SOLDIER, NPC_DREADCALLER, NPC_LEGION_NETHERHOUND, NPC_LEGION_FLAME_IMP,
            NPC_LEGION_FELGUARD, NPC_LEGION_DOOMGUARD, NPC_FEL_SOLDIER, NPC_DREADCALLER },
        { NPC_FEL_SOLDIER, NPC_DREADCALLER, NPC_LEGION_NETHERHOUND, NPC_LEGION_FLAME_IMP,
            NPC_LEGION_FELGUARD, NPC_LEGION_DOOMGUARD, NPC_LEGION_SHIVAN, NPC_LEGION_SHIVAN },
        { NPC_FEL_SOLDIER, NPC_DREADCALLER, NPC_LEGION_NETHERHOUND, NPC_LEGION_FLAME_IMP,
            NPC_LEGION_FELGUARD, NPC_LEGION_DOOMGUARD, NPC_LEGION_SHIVAN, NPC_LEGION_EREDAR }
    };
    constexpr uint32 ChampionEntries[] = { NPC_VINDICATOR_SERADUS, NPC_WARLORD_KARGAN };
    Position const AttackApproaches[] =
    {
        EnemySpawn,
        { -307.0f, 1145.0f, 41.7f, 4.71f },
        { -184.0f, 1146.0f, 41.6f, 4.71f }
    };
    constexpr uint32 DefenderEntries[] =
    {
        NPC_ALLIANCE_INFANTRY, NPC_HORDE_GRUNT, NPC_ALLIANCE_INFANTRY,
        NPC_HORDE_GRUNT, NPC_ALLIANCE_MAGE, NPC_HORDE_MAGE
    };

    uint32 GetEncounter(uint32 entry)
    {
        entry = BaseEntry(entry);
        for (uint32 index = 0; index < EncounterCount; ++index)
            if (BossEntries[index] == entry)
                return index;

        return NoStage;
    }

    bool IsDefender(uint32 entry)
    {
        entry = BaseEntry(entry);
        return entry >= NPC_ALLIANCE_INFANTRY && entry <= NPC_HORDE_MAGE;
    }

    bool IsChampion(uint32 entry)
    {
        entry = BaseEntry(entry);
        return entry == NPC_VINDICATOR_SERADUS || entry == NPC_WARLORD_KARGAN;
    }

    void ApplyEnemyImmunities(Creature* creature)
    {
        creature->ApplySpellImmune(0, IMMUNITY_MECHANIC, MECHANIC_BANISH, true);
        uint32 const entry = BaseEntry(creature->GetEntry());
        if (GetEncounter(entry) != NoStage || entry == NPC_LEGION_FELGUARD ||
            entry == NPC_LEGION_DOOMGUARD || entry == NPC_LEGION_SHIVAN || entry == NPC_LEGION_EREDAR)
        {
            creature->ApplySpellImmune(0, IMMUNITY_MECHANIC, MECHANIC_STUN, true);
            creature->ApplySpellImmune(0, IMMUNITY_STATE, SPELL_AURA_MOD_STUN, true);
        }
    }

    bool IsEnemy(uint32 entry)
    {
        entry = BaseEntry(entry);
        return (entry >= NPC_WRATH_LORD && entry <= NPC_DREADCALLER) ||
            (entry >= NPC_LEGION_NETHERHOUND && entry <= NPC_LEGION_EREDAR);
    }

    bool ReacquireEnemyTarget(Creature* enemy, CreatureAI::EvadeReason why, float zoneRange)
    {
        if ((why != CreatureAI::EVADE_REASON_NO_HOSTILES && why != CreatureAI::EVADE_REASON_OTHER) ||
            !enemy->IsAlive() || !IsInsideBattlefield(enemy->GetPosition()))
            return false;
        if (Unit* victim = enemy->GetVictim())
            if (victim->IsAlive())
                return false;
        InstanceScript* script = enemy->GetInstanceScript();
        if (!script || !script->IsEncounterInProgress() || script->GetData(DATA_DEFENSE_FAILED))
            return false;

        // A slain coalition target is not an encounter wipe. Preserve the enemy's damage and timers.
        enemy->AttackStop();
        enemy->GetMotionMaster()->Clear(false);
        enemy->StopMoving();
        enemy->GetMotionMaster()->MoveIdle();
        enemy->AI()->DoZoneInCombat(enemy, zoneRange);
        if (Unit* victim = enemy->GetThreatMgr().GetCurrentVictim())
            if (victim->IsAlive() && enemy->CanCreatureAttack(victim))
            {
                enemy->AI()->AttackStart(victim);
                return true;
            }
        script->SetGuidData(DATA_REACQUIRE_ENEMY_TARGET, enemy->GetGUID());
        // If no replacement exists, the instance's five-second raid-wipe check owns the reset.
        return true;
    }

    Position GetCheckpoint(InstanceScript const* /*script*/)
    {
        // Keep corpse recovery behind the formation, clear of the marshal's gossip hitbox.
        return Entrance;
    }

    bool HasLivingSiegeRaid(Map const& map)
    {
        for (auto const& ref : map.GetPlayers())
            if (Player* player = ref.GetSource())
            {
                if (player->IsAlive() && !player->HasSpiritOfRedemptionAura())
                    return true;
                if (player->HaveBot())
                    for (auto const& [guid, bot] : *player->GetBotMgr()->GetBotMap())
                        if (bot && bot->IsInWorld() && bot->FindMap() == &map && bot->IsAlive() &&
                            !bot->HasSpiritOfRedemptionAura())
                            return true;
            }
        return false;
    }

    void RecoverPlayer(Player* player, InstanceScript* script)
    {
        if (!player || player->IsAlive() || player->IsBeingTeleported())
            return;

        player->ResurrectPlayer(1.0f);
        if (!player->IsAlive())
            return;
        player->SpawnCorpseBones();
        Position const checkpoint = GetCheckpoint(script);
        player->NearTeleportTo(checkpoint.GetPositionX(), checkpoint.GetPositionY(),
            checkpoint.GetPositionZ(), checkpoint.GetOrientation());
    }

    uint32 CountRaidMembersAndBots(Player* player)
    {
        std::unordered_set<ObjectGuid> members;
        auto addOwnedBots = [&members](Player* member)
        {
            if (!member)
                return;
            members.insert(member->GetGUID());
            if (member->HaveBot())
                for (auto const& [guid, bot] : *member->GetBotMgr()->GetBotMap())
                    if (bot && !bot->IsTempBot())
                        members.insert(guid);
        };

        if (Group* group = player->GetGroup())
        {
            for (Group::MemberSlot const& member : group->GetMemberSlots())
                members.insert(member.guid);
            group->DoForAllMembers(addOwnedBots);
        }
        else
            addOwnedBots(player);

        return uint32(members.size());
    }
}

class instance_dark_portal_siege : public InstanceMapScript
{
public:
    instance_dark_portal_siege(char const* name = "instance_dark_portal_siege", uint32 mapId = MapId) :
        InstanceMapScript(name, mapId) { }

    struct instance_dark_portal_siege_InstanceMapScript : InstanceScript
    {
        explicit instance_dark_portal_siege_InstanceMapScript(Map* map) : InstanceScript(map)
        {
            SetHeaders("DPS");
            SetBossNumber(EncounterCount);
            _events.ScheduleEvent(EVENT_CHECK_ASSAULT, 1s);
            _events.ScheduleEvent(EVENT_RESTORE_AMBIENT_CAMP, 1s);
        }

        bool IsVanguard() const { return instance->GetId() == VanguardMapId; }
        uint32 GarrisonFirst() const { return IsVanguard() ? VanguardGarrisonFirst : GarrisonSpawnFirst; }
        uint64 GarrisonMask() const
        {
            // Twelve garrison troops plus six stair defenders in the ten-player expedition.
            return IsVanguard() ? 0x17D5B : CombatGarrisonMask;
        }
        uint32 StairMask() const { return 0x3F; }
        uint32 ArmySize() const { return std::popcount(GarrisonMask()) + std::popcount(StairMask()); }
        uint32 SupplyEntry() const { return IsVanguard() ? VanguardMedicalSupplies : MedicalSuppliesEntry; }
        uint32 SupplySpell() const
        {
            return IsVanguard() ? SPELL_VANGUARD_MEDICAL_SUPPLIES : SPELL_EXPEDITION_MEDICAL_SUPPLIES;
        }

        uint32 CurrentStage() const
        {
            for (uint32 stage = 0; stage < EncounterCount; ++stage)
                if (GetBossState(stage) != DONE)
                    return stage;

            return NoStage;
        }

        uint32 GetData(uint32 type) const override
        {
            if (type >= DATA_GARRISON_DEAD_BASE && type < DATA_GARRISON_DEAD_BASE + GarrisonSpawnCount)
                return (_garrisonDeadMask & (uint64(1) << (type - DATA_GARRISON_DEAD_BASE))) != 0;

            switch (type)
            {
                case DATA_HARD_MODE:
                    return IsHardModeEligible();
                case DATA_WARFRAME_USED:
                    return _warframeUsed;
                case DATA_CHAMPION_AVAILABLE:
                    return IsEncounterInProgress() && !_defenseFailed && !_championCalledThisAssault;
                case DATA_CHAMPION_ACTIVE:
                    return !_activeChampion.IsEmpty();
                case DATA_RESTART_AVAILABLE:
                    return _restartAvailable;
                case DATA_SUPPLY_CHARGES:
                    return _supplyCharges;
                case DATA_SUPPLY_COOLDOWN:
                    return _supplyCoolingDown;
                case DATA_MEDICAL_SUPPLIES_ISSUED:
                    return _medicalSuppliesIssued;
                case DATA_MEDICAL_SUPPLIES_REMAINING:
                    return _medicalSupplyUses;
                case DATA_CURRENT_STAGE:
                    return CurrentStage();
                case DATA_DEFENSE_FAILED:
                    return _defenseFailed;
                default:
                    return 0;
            }
        }

        ObjectGuid GetGuidData(uint32 type) const override
        {
            if (type == DATA_COMMAND_BANNER)
                return _commandBanner;
            return type == DATA_MARSHAL ? _marshal : InstanceScript::GetGuidData(type);
        }

        void SetGuidData(uint32 type, ObjectGuid guid) override
        {
            if (type == DATA_BEGIN_ASSAULT)
            {
                BeginAssault(guid);
                return;
            }
            if (type == DATA_COLLECT_MEDICAL_SUPPLIES)
            {
                if (_medicalSuppliesIssued)
                    if (Player* player = ObjectAccessor::FindPlayer(guid))
                        GiveMedicalSupplies(player);
                return;
            }
            if (type == DATA_DESTROY_COMMAND_BANNER)
            {
                DestroyCommandBanner(guid);
                return;
            }
            if (type == DATA_USE_WARD || type == DATA_USE_MENDING)
            {
                UseSupplies(type, guid);
                return;
            }
            if (type == DATA_CALL_SERADUS || type == DATA_CALL_KARGAN)
            {
                CallChampion(type == DATA_CALL_SERADUS ? 0u : 1u, guid);
                return;
            }
            if (type != DATA_REACQUIRE_ENEMY_TARGET)
            {
                InstanceScript::SetGuidData(type, guid);
                return;
            }
            if (!IsEncounterInProgress() || _defenseFailed ||
                std::find(_enemies.begin(), _enemies.end(), guid) == _enemies.end())
                return;
            Creature* enemy = instance->GetCreature(guid);
            if (!enemy || !enemy->IsAlive() || !IsEnemy(enemy->GetEntry()))
                return;
            if (Unit* victim = enemy->GetVictim())
                if (victim->IsAlive())
                    return;

            Creature* nearest = nullptr;
            auto consider = [this, enemy, &nearest](ObjectGuid allyGuid)
            {
                if (Creature* ally = instance->GetCreature(allyGuid))
                    if (ally->IsAlive() && enemy->CanCreatureAttack(ally) &&
                        (!nearest || enemy->GetDistance(ally) < enemy->GetDistance(nearest)))
                        nearest = ally;
            };
            for (ObjectGuid ally : _defenders)
                consider(ally);
            for (ObjectGuid ally : _garrison)
                consider(ally);
            consider(_activeChampion);
            if (nearest)
            {
                enemy->AddThreat(nearest, 1.0f);
                enemy->AI()->AttackStart(nearest);
            }
        }

        void OnCreatureCreate(Creature* creature) override
        {
            InstanceScript::OnCreatureCreate(creature);
            if (IsGarrison(creature->GetEntry()))
            {
                _garrison.insert(creature->GetGUID());
                creature->setActive(true);
                uint32 const spawn = creature->GetSpawnId();
                if (GetBossState(DATA_PIT_COMMANDER) == DONE)
                    creature->AI()->DoAction(ACTION_RESTORE_GARRISON);
                else if (spawn >= GarrisonFirst() && spawn < GarrisonFirst() + GarrisonSpawnCount &&
                    GetData(DATA_GARRISON_DEAD_BASE + spawn - GarrisonFirst()))
                    creature->DespawnOrUnsummon(1ms, 7 * 24h);
                else if (IsEncounterInProgress())
                    MarchGarrison(creature);
            }
            else if (BaseEntry(creature->GetEntry()) == NPC_MARSHAL)
            {
                _marshal = creature->GetGUID();
                creature->SetHomePosition(Rally);
                creature->NearTeleportTo(Rally.GetPositionX(), Rally.GetPositionY(), Rally.GetPositionZ(),
                    Rally.GetOrientation());
            }
        }

        void OnCreatureRemove(Creature* creature) override
        {
            if (creature->GetGUID() == _boss && BaseEntry(creature->GetEntry()) == NPC_WRATH_LORD)
                ClearCommandOrders();
            _garrison.erase(creature->GetGUID());
            InstanceScript::OnCreatureRemove(creature);
        }

        void WriteSaveDataMore(std::ostringstream& data) override
        {
            for (uint32 slot = 0; slot < _defenders.size(); ++slot)
                if (Creature* defender = instance->GetCreature(_defenders[slot]))
                    _defenderHealth[slot] = defender->IsAlive() ? defender->GetHealth() : 0;
            data << " V8 " << _championsUsedMask << ' ' << _garrisonDeadMask << ' ' << _defenderDeadMask;
            for (uint32 health : _defenderHealth)
                data << ' ' << health;
            data << ' ' << _bossLootMask << ' ' << _assistanceUsed << ' ' << _supplyCharges
                << ' ' << _restartAvailable << ' ' << _medicalSuppliesIssued << ' ' << _medicalSupplyUses
                << ' ' << _medicalSupplyOwner.GetRawValue() << ' ' << _medicalSupplyReadyAt
                << ' ' << _defenderLost << ' ' << _warframeUsed;
        }

        void ReadSaveDataMore(std::istringstream& data) override
        {
            std::string version;
            if (data >> version)
            {
                if (version == "V4" || version == "V5" || version == "V6" || version == "V7" || version == "V8")
                {
                    data >> _championsUsedMask >> _garrisonDeadMask >> _defenderDeadMask;
                    for (uint32& health : _defenderHealth)
                        data >> health;
                    if (version == "V5" || version == "V6" || version == "V7" || version == "V8")
                        data >> _bossLootMask >> _assistanceUsed >> _supplyCharges >> _restartAvailable;
                    if (version == "V6" || version == "V7" || version == "V8")
                    {
                        uint64 owner = 0;
                        data >> _medicalSuppliesIssued >> _medicalSupplyUses >> owner;
                        _medicalSupplyOwner = ObjectGuid(owner);
                        data >> _medicalSupplyReadyAt;
                    }
                    if (version == "V7" || version == "V8")
                        data >> _defenderLost;
                    if (version == "V8" && !(data >> _warframeUsed))
                        _warframeUsed = true;
                }
                else if (version == "V2" || version == "V3")
                {
                    bool oldHardMode = false;
                    bool oldModeLocked = false;
                    data >> oldHardMode >> oldModeLocked >> _garrisonDeadMask;
                    if (version == "V3")
                    {
                        data >> _defenderDeadMask;
                        // V3 included two automatic champions in its eight defender slots.
                        for (uint32 slot = 0; slot < 8; ++slot)
                        {
                            uint32 health = 0;
                            data >> health;
                            if (slot < _defenderHealth.size())
                                _defenderHealth[slot] = health;
                        }
                    }
                    if (oldModeLocked || CurrentStage() != DATA_WRATH_LORD)
                        _championsUsedMask = 3; // Do not award unassisted credit or refund old automatic assistance.
                }
            }
            _championsUsedMask &= 3;
            _assistanceUsed = _assistanceUsed || _championsUsedMask != 0;
            // Legacy saves already marked these bosses DONE; never refund their loot on a new attempt.
            for (uint32 stage = 0; stage < EncounterCount; ++stage)
                if (GetBossState(stage) == DONE)
                    _bossLootMask |= 1u << stage;
            _bossLootMask &= (1u << EncounterCount) - 1;
            _supplyCharges = std::min(_supplyCharges, SupplyCharges);
            _medicalSupplyUses = std::min(_medicalSupplyUses, MedicalSupplyUses);
            if (_supplyCharges < SupplyCharges)
            {
                _supplyCoolingDown = true;
                _events.RescheduleEvent(EVENT_SUPPLY_READY, 20s);
            }
            // Older saves counted camp workers and wounded NPCs. Retain only fighting-troop casualties.
            _garrisonDeadMask &= GarrisonMask();
            _defenderDeadMask &= StairMask();
            _defenderLost = _defenderLost || _garrisonDeadMask != 0 || _defenderDeadMask != 0 || _restartAvailable;
            if (!LivingDefenders() && CurrentStage() != NoStage)
                _restartAvailable = true;
            if (GetBossState(DATA_PIT_COMMANDER) == DONE)
                _events.RescheduleEvent(EVENT_RESTORE_GARRISON, 1ms);
        }

        void FillInitialWorldStates(WorldPackets::WorldState::InitWorldStates& packet) override
        {
            auto const values = GetWorldStates();
            for (uint32 index = 0; index < values.size(); ++index)
                packet.Worldstates.emplace_back(WorldStateFirst + index, values[index]);
        }

        void OnPlayerEnter(Player* player) override
        {
            InstanceScript::OnPlayerEnter(player);
            _musicPlayers[player->GetGUID()] = { 0, 2000 };
            ChatHandler(player->GetSession()).PSendSysMessage(
                "Battle for the Dark Portal: begin each assault at Marshal Auric Dawnward. Protect all {} defenders.",
                ArmySize());
            if (Unit* vehicle = player->GetVehicleBase())
                if (vehicle->GetEntry() == NPC_WARFRAME_60 || vehicle->GetEntry() == NPC_WARFRAME_70 ||
                    vehicle->GetEntry() == NPC_PERSONAL_WARFRAME)
                    RecordWarframeUse();
            ChatHandler(player->GetSession()).SendSysMessage(IsHardModeEligible() ?
                "Overcome all three assaults without calling either champion or piloting a Lightforged Warframe "
                "to earn the hard-mode rewards." :
                "Your expedition has received aid. Hard-mode rewards are no longer available for this raid.");
            if (!IsEncounterInProgress())
                RecoverPlayer(player, this);
            if (!IsEncounterInProgress() && !_armyReady)
                PrepareArmy();
            PrepareWarframes();
            // Supplies belong to this saved instance, never to an item carried in from another raid.
            player->DestroyItemCount(SupplyEntry(), MedicalSupplyUses, true);
            if (_medicalSuppliesIssued && IsMedicalSupplyLeader(player))
                GiveMedicalSupplies(player);
            UpdateWorldStates();
        }

        void OnPlayerLeave(Player* player) override
        {
            player->DestroyItemCount(SupplyEntry(), MedicalSupplyUses, true);
            SaveToDB();
            _safePositions.erase(player->GetGUID());
            _musicPlayers.erase(player->GetGUID());
            InstanceScript::OnPlayerLeave(player);
        }

        bool CheckRequiredBosses(uint32 bossId, Player const* /*player*/ = nullptr) const override
        {
            return bossId < EncounterCount && (bossId == 0 || GetBossState(bossId - 1) == DONE);
        }

        void DoAction(int32 action) override
        {
            switch (action)
            {
                case ACTION_USE_WARFRAME:
                    RecordWarframeUse();
                    break;
                case ACTION_START_COMMAND_ORDERS:
                    if (!_commandsRunning && CommandBoss())
                    {
                        _commandsRunning = true;
                        _events.RescheduleEvent(EVENT_COMMAND_BANNER, 8s);
                    }
                    break;
                case ACTION_CLEAR_COMMAND_ORDERS:
                    ClearCommandOrders();
                    break;
                case ACTION_RESTART_EXPEDITION:
                    RestartExpedition();
                    break;
                case ACTION_SERADUS_SUPPORT:
                case ACTION_KARGAN_SUPPORT:
                    AdventurerSupport(action);
                    break;
                case ACTION_INFERNUS_PULSE:
                    PulseInfernus();
                    break;
                case ACTION_RESET_ASSAULT:
                    if (IsEncounterInProgress())
                        _events.RescheduleEvent(EVENT_RESET_ASSAULT, 1ms);
                    break;
                case ACTION_REINFORCEMENTS:
                    if (IsEncounterInProgress() && CurrentStage() > DATA_WRATH_LORD)
                        SummonReinforcements();
                    break;
                case ACTION_REACQUIRE_ALLIES:
                    if (IsEncounterInProgress() && !_defenseFailed)
                    {
                        for (ObjectGuid guid : _enemies)
                            if (Creature* enemy = instance->GetCreature(guid))
                                if (enemy->IsAlive())
                                    EngageDefenders(enemy);
                        EngageGarrison(false);
                    }
                    break;
                default:
                    break;
            }
        }

        void OnUnitDeath(Unit* unit) override
        {
            Creature* creature = unit->ToCreature();
            if (!creature)
                return;

            if (IsGarrison(creature->GetEntry()) || IsDefender(creature->GetEntry()))
            {
                if (IsGarrison(creature->GetEntry()))
                {
                    uint32 const spawn = creature->GetSpawnId();
                    if (spawn < GarrisonFirst() || spawn >= GarrisonFirst() + GarrisonSpawnCount)
                        return;
                    _garrisonDeadMask |= uint64(1) << (spawn - GarrisonFirst());
                }
                else
                {
                    auto const found = std::find(_defenders.begin(), _defenders.end(), creature->GetGUID());
                    if (found == _defenders.end())
                        return;
                    uint32 const slot = uint32(std::distance(_defenders.begin(), found));
                    _defenderDeadMask |= 1u << slot;
                    _defenderHealth[slot] = 0;
                }
                _defenderLost = _defenderLost || (_garrisonDeadMask & GarrisonMask()) != 0 ||
                    (_defenderDeadMask & StairMask()) != 0;
                SaveToDB();
                UpdateWorldStates();
                if (!IsEncounterInProgress() || _defenseFailed)
                    return;
                uint32 const remaining = LivingDefenders();
                if (!remaining)
                {
                    _defenseFailed = true;
                    _events.CancelEvent(EVENT_NEXT_WAVE);
                    Announce("Our coalition has fallen! This expedition is lost. Return through the portals!");
                    _events.RescheduleEvent(EVENT_RESET_ASSAULT, 1ms);
                }
                else if (remaining == 1)
                    Announce("Only one coalition defender remains! Keep them alive!");
                else if (remaining == ArmySize() / 2)
                    Announce("Half our defenders have fallen! Protect those still standing!");
                return;
            }

            uint32 const killedStage = GetEncounter(creature->GetEntry());
            if (killedStage != NoStage && creature->GetGUID() == _boss)
            {
                // Core generates loot before this callback, including simultaneous boss/defender deaths.
                _bossLootMask |= 1u << killedStage;
                SaveToDB();
            }
            if (_defenseFailed)
                return;

            uint32 const stage = GetEncounter(creature->GetEntry());
            if (stage == NoStage || stage != CurrentStage() || GetBossState(stage) != IN_PROGRESS)
                return;

            // Finish after JustDied and other deaths in this update, never from inside Unit::setDeathState.
            _events.RescheduleEvent(EVENT_COMPLETE_BOSS, 1ms);
        }

        void CompleteBossDeath()
        {
            Creature* creature = instance->GetCreature(_boss);
            if (!creature || creature->IsAlive() || _defenseFailed)
                return;
            uint32 const stage = GetEncounter(creature->GetEntry());
            if (stage == NoStage || stage != CurrentStage() || GetBossState(stage) != IN_PROGRESS)
                return;

            if (!creature->AI()->GetData(DATA_GM_DEFEAT) &&
                (!creature->AI()->GetData(DATA_RAID_PARTICIPATED) ||
                    !creature->IsDamageEnoughForLootingAndReward()))
            {
                Announce("The raid must engage the commander. Regroup and lead the next assault yourselves!");
                _events.RescheduleEvent(EVENT_RESET_ASSAULT, 1ms);
                return;
            }

            SetBossState(stage, DONE);
            if (stage == DATA_PIT_COMMANDER && IsHardModeEligible() &&
                !creature->AI()->GetData(DATA_GM_DEFEAT))
            {
                AchievementEntry const* unassisted = sAchievementStore.LookupEntry(
                    IsVanguard() ? AchievementUnassisted10 : AchievementUnassisted25);
                AchievementEntry const* unbroken = !_defenderLost ? sAchievementStore.LookupEntry(
                    IsVanguard() ? AchievementUnbroken10 : AchievementUnbroken25) : nullptr;
                Group const* raid = creature->GetLootRecipientGroup();
                for (auto const& ref : instance->GetPlayers())
                    if (Player* player = ref.GetSource())
                        if (raid && raid->isRaidGroup() && player->GetGroup() == raid &&
                            !player->IsGameMaster() && player->InSamePhase(creature) &&
                            player->IsAtGroupRewardDistance(creature))
                        {
                            if (unassisted)
                                player->CompletedAchievement(unassisted);
                            if (unbroken)
                                player->CompletedAchievement(unbroken);
                        }
            }
            ClearSupportAuras();
            DismissChampion();
            _events.CancelEvent(EVENT_FORM_UP);
            _events.CancelEvent(EVENT_NEXT_WAVE);
            _events.CancelEvent(EVENT_RESET_ASSAULT);
            ClearEnemies();
            _waveGuids.clear();
            _wave = 0;
            _events.RescheduleEvent(EVENT_RECOVER_RAID, 8s);
            if (stage == DATA_PIT_COMMANDER)
            {
                ClearWarframes();
                Announce("The Legion line is broken! The Dark Portal stands. Claim your spoils, adventurers!");
                _events.RescheduleEvent(EVENT_RESTORE_GARRISON, 8s);
            }
            else
            {
                Announce(stage == DATA_WRATH_LORD ?
                    "Their first commander has fallen! Regroup at the stairs; their siege engine approaches!" :
                    "Their siege engine is broken! Hold this ground. The Pit Commander comes for us!");
                RallySurvivors();
            }
            UpdateWorldStates();
        }

        void Update(uint32 diff) override
        {
            InstanceScript::Update(diff);
            UpdateMusic(diff);
            _events.Update(diff);
            while (uint32 const event = _events.ExecuteEvent())
            {
                switch (event)
                {
                    case EVENT_COMMAND_BANNER:
                        RaiseCommandBanner();
                        break;
                    case EVENT_COMMAND_EXPIRE:
                        FailCommandBanner();
                        break;
                    case EVENT_COMMAND_FOCUS:
                        FocusCommandTroops();
                        break;
                    case EVENT_COMMAND_FOCUS_END:
                        ClearCommandFocus();
                        break;
                    case EVENT_SUPPLY_READY:
                        _supplyCoolingDown = false;
                        break;
                    case EVENT_RESTORE_AMBIENT_CAMP:
                        RestoreGarrison(false, true);
                        break;
                    case EVENT_CHECK_ASSAULT:
                        EnforceBoundary();
                        CheckAssault();
                        UpdateWorldStates();
                        _events.ScheduleEvent(EVENT_CHECK_ASSAULT, 1s);
                        break;
                    case EVENT_NEXT_WAVE:
                        if (CurrentStage() < EncounterCount && IsEncounterInProgress() && !_defenseFailed)
                        {
                            if (_wave < WaveCount)
                                SummonWave();
                            else
                                SummonBoss();
                        }
                        break;
                    case EVENT_COMPLETE_BOSS:
                        CompleteBossDeath();
                        break;
                    case EVENT_FORM_UP:
                        FormUpSurvivors();
                        break;
                    case EVENT_RESTORE_GARRISON:
                        RestoreGarrison();
                        break;
                    case EVENT_RESET_ASSAULT:
                        ResetAssault();
                        break;
                    case EVENT_RECOVER_RAID:
                        if (!IsEncounterInProgress())
                            for (auto const& ref : instance->GetPlayers())
                                RecoverPlayer(ref.GetSource(), this);
                        break;
                    default:
                        break;
                }
            }
        }

        void UseMedicalSupplies(Player* player, Item* item)
        {
            SpellInfo const* supplySpell = sSpellMgr->GetSpellInfo(SupplySpell());
            if (!item || item->GetEntry() != SupplyEntry() || item->GetOwnerGUID() != player->GetGUID() ||
                !IsMedicalSupplyLeader(player) || !_medicalSuppliesIssued ||
                _medicalSupplyOwner != player->GetGUID() || !_medicalSupplyUses || _defenseFailed ||
                CurrentStage() == NoStage || !supplySpell)
            {
                ChatHandler(player->GetSession()).SendSysMessage(
                    "Only this expedition's raid leader can use these medical supplies.");
                player->SendEquipError(EQUIP_ERR_CANT_DO_RIGHT_NOW, item, nullptr);
                return;
            }
            uint32 const remaining = std::max(MedicalSupplyCooldownRemaining(),
                player->GetSpellCooldownDelay(SupplySpell()));
            if (remaining)
            {
                player->AddSpellCooldown(SupplySpell(), SupplyEntry(), remaining, true);
                ChatHandler(player->GetSession()).PSendSysMessage(
                    "Medical supplies will be ready again in {} seconds.", (remaining + 999) / 1000);
                player->SendEquipError(EQUIP_ERR_NONE, item, nullptr);
                return;
            }

            std::vector<Creature*> wounded;
            ForLivingDefenders([player, &wounded](Creature* soldier)
            {
                uint32 const entry = BaseEntry(soldier->GetEntry());
                if ((IsDefender(entry) || (entry >= NPC_GARRISON_FIRST && entry <= NPC_GARRISON_COMBAT_LAST)) &&
                    soldier->IsInWorld() && soldier->InSamePhase(player) &&
                    soldier->GetHealth() < soldier->GetMaxHealth())
                    wounded.push_back(soldier);
            });
            std::sort(wounded.begin(), wounded.end(), [](Creature const* left, Creature const* right)
            {
                uint64 const leftRatio = uint64(left->GetHealth()) * right->GetMaxHealth();
                uint64 const rightRatio = uint64(right->GetHealth()) * left->GetMaxHealth();
                return leftRatio != rightRatio ? leftRatio < rightRatio : left->GetGUID() < right->GetGUID();
            });
            if (wounded.empty())
            {
                ChatHandler(player->GetSession()).SendSysMessage("No living expedition soldiers need healing.");
                player->SendEquipError(EQUIP_ERR_CANT_DO_RIGHT_NOW, item, nullptr);
                return;
            }
            uint32 const targetCount = IsVanguard() ? uint32(supplySpell->Effects[EFFECT_1].CalcValue()) :
                MedicalSupplyTargets;
            if (wounded.size() > targetCount)
                wounded.resize(targetCount);

            --_medicalSupplyUses;
            _medicalSupplyReadyAt = GameTime::GetGameTime().count() + MedicalSupplyCooldownSeconds;
            player->SendCooldownEvent(supplySpell, SupplyEntry());
            // Release the client use request before destroying the last item in its stack.
            player->SendEquipError(EQUIP_ERR_NONE, item, nullptr);
            uint32 consume = 1;
            player->DestroyItemCount(item, consume, true);
            for (Creature* soldier : wounded)
            {
                soldier->ModifyHealth(IsVanguard() ? supplySpell->Effects[EFFECT_0].CalcValue() :
                    MedicalSupplyHealing);
                soldier->SendPlaySpellVisual(ObjectiveCompletionVisual);
            }
            SaveToDB();
            ChatHandler(player->GetSession()).PSendSysMessage(
                "Medical supplies delivered to {} soldiers. Supplies remaining: {}.",
                wounded.size(), _medicalSupplyUses);
        }

    private:
        uint32 MedicalSupplyCooldownRemaining() const
        {
            uint64 const now = GameTime::GetGameTime().count();
            return _medicalSupplyReadyAt > now ? uint32(std::min(_medicalSupplyReadyAt - now,
                uint64(MedicalSupplyCooldownSeconds))) * IN_MILLISECONDS : 0;
        }

        bool IsMedicalSupplyLeader(Player const* player) const
        {
            return player && player->IsInWorld() && player->FindMap() == instance && player->IsAlive() &&
                !player->IsInFlight() && !player->IsBeingTeleported() && player->GetGroup() &&
                player->GetGroup()->isRaidGroup() && player->GetGroup()->IsLeader(player->GetGUID());
        }

        bool GiveMedicalSupplies(Player* player)
        {
            if (!IsMedicalSupplyLeader(player))
                return false;
            if (!_medicalSupplyUses || CurrentStage() == NoStage)
                return true;
            if (uint32 const remaining = MedicalSupplyCooldownRemaining())
                player->AddSpellCooldown(SupplySpell(), SupplyEntry(), remaining, true);
            if (_medicalSuppliesIssued && _medicalSupplyOwner == player->GetGUID() &&
                player->GetItemCount(SupplyEntry()) == _medicalSupplyUses)
                return true;

            // Replace only unspent supplies. Splitting, discarding, relogging or changing leader cannot refund uses.
            player->DestroyItemCount(SupplyEntry(), MedicalSupplyUses, true);
            ItemPosCountVec positions;
            InventoryResult const result = player->CanStoreNewItem(NULL_BAG, NULL_SLOT, positions,
                SupplyEntry(), _medicalSupplyUses);
            if (result != EQUIP_ERR_OK)
            {
                player->SendEquipError(result, nullptr, nullptr, SupplyEntry());
                ChatHandler(player->GetSession()).SendSysMessage(
                    "Free a bag slot, then ask the Marshal for your medical supplies.");
                return false;
            }
            Item* supplies = player->StoreNewItem(positions, SupplyEntry(), true);
            if (!supplies)
                return false;
            if (_medicalSupplyOwner != player->GetGUID())
                if (Player* oldLeader = ObjectAccessor::FindPlayer(_medicalSupplyOwner))
                    if (oldLeader->FindMap() == instance)
                        oldLeader->DestroyItemCount(SupplyEntry(), MedicalSupplyUses, true);
            _medicalSuppliesIssued = true;
            _medicalSupplyOwner = player->GetGUID();
            SaveToDB();
            player->SendNewItem(supplies, _medicalSupplyUses, true, false);
            ChatHandler(player->GetSession()).PSendSysMessage(
                "The expedition has entrusted you with {} medical supplies. Each supply instantly restores "
                "up to 20,000 health to five wounded soldiers. Use them wisely.", _medicalSupplyUses);
            return true;
        }

        Creature* CommandBoss() const
        {
            Creature* boss = instance->GetCreature(_boss);
            return !_defenseFailed && GetBossState(DATA_WRATH_LORD) == IN_PROGRESS &&
                boss && boss->IsAlive() && BaseEntry(boss->GetEntry()) == NPC_WRATH_LORD ? boss : nullptr;
        }

        void RemoveCommandBanner()
        {
            ObjectGuid const guid = _commandBanner;
            _commandBanner.Clear(); // Claim resolution before callbacks or another click can consume it.
            _events.CancelEvent(EVENT_COMMAND_EXPIRE);
            if (Creature* banner = instance->GetCreature(guid))
                banner->DespawnOrUnsummon();
        }

        void ClearCommandFocus()
        {
            _events.CancelEvent(EVENT_COMMAND_FOCUS);
            _events.CancelEvent(EVENT_COMMAND_FOCUS_END);
            for (ObjectGuid guid : _commandFocusedEnemies)
                if (Creature* enemy = instance->GetCreature(guid))
                    enemy->GetThreatMgr().ClearFixate();
            _commandFocusedEnemies.clear();
            _commandDefenders.clear();
        }

        void ClearCommandOrders()
        {
            _commandsRunning = false;
            _events.CancelEvent(EVENT_COMMAND_BANNER);
            RemoveCommandBanner();
            ClearCommandFocus();
        }

        void RaiseCommandBanner()
        {
            Creature* boss = CommandBoss();
            if (!boss)
            {
                ClearCommandOrders();
                return;
            }

            RemoveCommandBanner();
            ClearCommandFocus();
            std::vector<Creature*> defenders;
            auto gather = [this, &defenders](ObjectGuid guid)
            {
                if (Creature* defender = instance->GetCreature(guid))
                    if (defender->IsAlive() && IsInsideBattlefield(defender->GetPosition()))
                        defenders.push_back(defender);
            };
            for (ObjectGuid guid : _defenders)
                gather(guid);
            for (ObjectGuid guid : _garrison)
                gather(guid);

            Position position;
            if (!FindObjectivePosition(*boss, position) || defenders.empty())
            {
                _events.RescheduleEvent(EVENT_COMMAND_BANNER, 5s);
                return;
            }

            Creature* anchor = *std::min_element(defenders.begin(), defenders.end(),
                [&position](Creature const* left, Creature const* right)
                {
                    return left->GetExactDist2d(&position) < right->GetExactDist2d(&position);
                });
            Creature* banner = boss->SummonCreature(EntryForMap(instance->GetId(), NPC_FEL_COMMAND_BANNER),
                position, TEMPSUMMON_TIMED_DESPAWN, 60000);
            if (!banner)
            {
                LOG_ERROR("scripts", "Dark Portal siege: failed to summon command banner {}.",
                    uint32(NPC_FEL_COMMAND_BANNER));
                _events.RescheduleEvent(EVENT_COMMAND_BANNER, 5s);
                return;
            }
            _commandBanner = banner->GetGUID();
            for (Creature* defender : defenders)
                if (anchor->IsWithinDistInMap(defender, 18.0f) &&
                    std::abs(anchor->GetPositionZ() - defender->GetPositionZ()) <= 6.0f)
                    _commandDefenders.push_back(defender->GetGUID());
            anchor->CastSpell(anchor, SPELL_DEMONIC_ARRIVAL, true);
            boss->Yell("Beneath my banner, your line will break!", LANG_UNIVERSAL);
            Announce("Drazkul's banner calls reinforcements. Tear it down to leave him vulnerable!");
            _events.RescheduleEvent(EVENT_COMMAND_EXPIRE, 12s);
            _events.RescheduleEvent(EVENT_COMMAND_BANNER, 35s);
        }

        void DestroyCommandBanner(ObjectGuid playerGuid)
        {
            Creature* boss = CommandBoss();
            Player* player = ObjectAccessor::FindPlayer(playerGuid);
            Unit const* body = GetSiegePlayerBody(player);
            Creature* banner = instance->GetCreature(_commandBanner);
            if (!boss || !banner || !banner->IsAlive() || !body || !IsActiveSiegePlayer(player, *boss) ||
                !banner->IsWithinDistInMap(body, INTERACTION_DISTANCE) || !banner->IsWithinLOSInMap(body) ||
                !_events.HasTimeUntilEvent(EVENT_COMMAND_EXPIRE) ||
                _events.GetTimeUntilEvent(EVENT_COMMAND_EXPIRE) <= 0ms)
                return;

            RemoveCommandBanner();
            _commandDefenders.clear();
            boss->AI()->DoAction(ACTION_DISRUPT_COMMAND_ORDERS);
            boss->Yell("You dare defy my command?", LANG_UNIVERSAL);
            boss->TextEmote("Drazkul falters as his banner falls!", nullptr, true);
        }

        void FocusCommandTroops()
        {
            if (!CommandBoss())
            {
                ClearCommandOrders();
                return;
            }
            for (ObjectGuid guid : _enemies)
                if (Creature* enemy = instance->GetCreature(guid))
                {
                    if (!enemy->IsAlive() || GetEncounter(enemy->GetEntry()) != NoStage)
                        continue;
                    Creature* target = nullptr;
                    for (ObjectGuid defenderGuid : _commandDefenders)
                        if (Creature* defender = instance->GetCreature(defenderGuid))
                            if (defender->IsAlive() && enemy->CanCreatureAttack(defender) &&
                                (!target || enemy->GetDistance(defender) < enemy->GetDistance(target)))
                                target = defender;
                    if (!target)
                    {
                        if (_commandFocusedEnemies.contains(guid))
                            enemy->GetThreatMgr().ClearFixate();
                        continue;
                    }
                    enemy->AddThreat(target, 1.0f);
                    enemy->GetThreatMgr().FixateTarget(target);
                    if (enemy->GetVictim() != target)
                        enemy->AI()->AttackStart(target);
                    _commandFocusedEnemies.insert(guid);
                }
            _events.RescheduleEvent(EVENT_COMMAND_FOCUS, 1s);
        }

        void FailCommandBanner()
        {
            Creature* boss = CommandBoss();
            if (!boss)
            {
                ClearCommandOrders();
                return;
            }
            if (_commandBanner.IsEmpty())
                return;
            RemoveCommandBanner();
            boss->AI()->DoAction(ACTION_COMMAND_FAILURE);
            boss->Yell("Legion! Crush the marked defenders!", LANG_UNIVERSAL);
            Announce("His orders have reached the Legion! Reinforcements are targeting the marked defenders!");
            OpenSidePortals();
            for (uint32 index = 0; index < (IsVanguard() ? 2u : 4u); ++index)
                if (Creature* add = Summon(index < 2 ? NPC_FEL_SOLDIER : NPC_LEGION_FELGUARD,
                    AttackApproaches[1 + index % 2]))
                {
                    add->CastSpell(add, SPELL_DEMONIC_ARRIVAL, true);
                    add->SetWalk(false);
                    add->GetMotionMaster()->MovePoint(POINT_BATTLE_LINE, Rally);
                    add->AI()->DoZoneInCombat(add, 160.0f);
                    EngageDefenders(add);
                }
            FocusCommandTroops();
            _events.RescheduleEvent(EVENT_COMMAND_FOCUS_END, 15s);
            EngageGarrison(true);
        }

        template <typename Visitor>
        void ForLivingDefenders(Visitor&& visit)
        {
            // Snapshot GUIDs: spell callbacks may kill/despawn a unit while visiting the roster.
            std::vector<ObjectGuid> roster = _defenders;
            roster.insert(roster.end(), _garrison.begin(), _garrison.end());
            for (ObjectGuid guid : roster)
                if (Creature* defender = instance->GetCreature(guid))
                    if (defender->IsAlive())
                        visit(defender);
        }

        void ClearSupportAuras()
        {
            ForLivingDefenders([](Creature* defender)
            {
                for (uint32 spell : { SPELL_DEFENDER_WARD, SPELL_DEFENDER_MENDING, SPELL_KARGAN_RALLY })
                    defender->RemoveAurasDueToSpell(spell);
            });
        }

        void UseSupplies(uint32 type, ObjectGuid playerGuid)
        {
            Player* player = ObjectAccessor::FindPlayer(playerGuid);
            if (!player || player->FindMap() != instance || !player->IsAlive())
                return;

            ChatHandler chat(player->GetSession());
            if (!player->GetGroup() || !player->GetGroup()->isRaidGroup())
            {
                chat.SendSysMessage("Join the expedition raid before using its supplies.");
                return;
            }
            if (!IsEncounterInProgress() || _defenseFailed)
            {
                chat.SendSysMessage("Supplies can only be deployed during an active assault.");
                return;
            }
            if (!_supplyCharges || _supplyCoolingDown)
            {
                chat.SendSysMessage(_supplyCharges ?
                    "The caches are recharging. Both caches share a 20-second cooldown." :
                    "The expedition has no supply charges remaining.");
                return;
            }

            // Reserve before applying effects so concurrent clicks consume exactly one shared charge.
            --_supplyCharges;
            _supplyCoolingDown = true;
            _events.RescheduleEvent(EVENT_SUPPLY_READY, 20s);
            SaveToDB();
            uint32 affected = 0;
            ForLivingDefenders([type, &affected](Creature* defender)
            {
                bool const ward = type == DATA_USE_WARD;
                uint32 const spell = ward ? SPELL_DEFENDER_WARD : SPELL_DEFENDER_MENDING;
                // Battlefield support must reach allies behind terrain and must not inherit the
                // clicker's talents, healing bonuses or duration modifiers.
                if (Aura* aura = defender->AddAura(spell, defender))
                {
                    if (!ward)
                        if (AuraEffect* heal = aura->GetEffect(EFFECT_0))
                            heal->ChangeAmount(int32(defender->CountPctFromMaxHealth(4)));
                    int32 const duration = ward ? 15000 : 12000;
                    aura->SetMaxDuration(duration);
                    aura->SetDuration(duration);
                    defender->SendPlaySpellVisual(ward ? AegisActivationVisual : MendingActivationVisual);
                    ++affected;
                }
            });
            if (!affected)
            {
                ++_supplyCharges;
                _supplyCoolingDown = false;
                _events.CancelEvent(EVENT_SUPPLY_READY);
                SaveToDB();
                chat.SendSysMessage("No living defenders could receive supplies. No charge was spent.");
                return;
            }
            Announce(type == DATA_USE_WARD ?
                "Aegis charges deployed! Shields of the Light cover our defenders!" :
                "Field mending deployed! Hold the line while our wounded recover!");
            for (auto const& ref : instance->GetPlayers())
                if (Player* member = ref.GetSource())
                    ChatHandler(member->GetSession()).PSendSysMessage(
                        "{} applied to {} defenders. Expedition supplies remaining: {} of {}. "
                        "Caches ready in 20 seconds.",
                        type == DATA_USE_WARD ? "Aegis (15 seconds)" : "Field Mending (12 seconds)",
                        affected, _supplyCharges, SupplyCharges);
        }

        void AdventurerSupport(int32 action)
        {
            Creature* adventurer = instance->GetCreature(_activeChampion);
            if (!adventurer || !adventurer->IsAlive() || !IsEncounterInProgress() || _defenseFailed)
                return;
            if (action == ACTION_SERADUS_SUPPORT && BaseEntry(adventurer->GetEntry()) == NPC_VINDICATOR_SERADUS)
            {
                if (Creature* boss = instance->GetCreature(_boss))
                    if (boss->IsAlive() && BaseEntry(boss->GetEntry()) == NPC_INFERNUS)
                        boss->AI()->DoAction(ACTION_COOL_INFERNUS);
                ForLivingDefenders([adventurer](Creature* defender)
                {
                    if (defender->HealthBelowPct(90))
                        adventurer->CastCustomSpell(SPELL_SERADUS_HEAL, SPELLVALUE_BASE_POINT0,
                            int32(defender->CountPctFromMaxHealth(10)), defender, true);
                });
                adventurer->Yell("Light, quench this fel fire! Let our wounded stand again!", LANG_UNIVERSAL);
            }
            else if (action == ACTION_KARGAN_SUPPORT && BaseEntry(adventurer->GetEntry()) == NPC_WARLORD_KARGAN)
            {
                ForLivingDefenders([adventurer](Creature* defender)
                {
                    adventurer->CastSpell(defender, SPELL_KARGAN_RALLY, true);
                });
                for (ObjectGuid guid : _enemies)
                    if (Creature* enemy = instance->GetCreature(guid))
                        if (enemy->IsAlive())
                            adventurer->CastSpell(enemy, SPELL_KARGAN_DEMORALIZE, true);
                adventurer->Yell("Your fire does not frighten us! Break their strength!", LANG_UNIVERSAL);
            }
        }

        void PulseInfernus()
        {
            Creature* boss = instance->GetCreature(_boss);
            if (!boss || !boss->IsAlive() || BaseEntry(boss->GetEntry()) != NPC_INFERNUS ||
                !IsEncounterInProgress() || _defenseFailed)
                return;
            int32 const heat = std::max<int32>(1, int32(boss->AI()->GetData(DATA_INFERNUS_HEAT)));
            uint32 const pulse = SiegeSpell(boss, SPELL_INFERNUS_PULSE);
            SpellInfo const* pulseInfo = sSpellMgr->GetSpellInfo(pulse);
            if (!pulseInfo)
                return;
            int32 const baseDamage = pulseInfo->Effects[EFFECT_0].CalcValue() +
                pulseInfo->Effects[EFFECT_1].CalcValue() * (heat - 1);
            int32 const damage = IsVanguard() ? baseDamage : baseDamage * 125 / 100;
            auto burn = [this, boss, damage, pulse](Unit* unit)
            {
                if (!_defenseFailed && unit && unit->IsInWorld() && unit->FindMap() == instance &&
                    unit->IsAlive() && IsInsideBattlefield(unit->GetPosition()) &&
                    !(unit->IsPlayer() && unit->ToPlayer()->IsGameMaster()))
                    boss->CastCustomSpell(pulse, SPELLVALUE_BASE_POINT0, damage, unit, true);
            };
            ForLivingDefenders(burn);
            burn(instance->GetCreature(_activeChampion));
            for (auto const& ref : instance->GetPlayers())
                if (Player* player = ref.GetSource())
                {
                    burn(player);
                    if (player->HaveBot())
                        for (auto const& [guid, bot] : *player->GetBotMgr()->GetBotMap())
                            burn(bot);
                }
        }

        void RestartExpedition()
        {
            if (!_restartAvailable || IsEncounterInProgress() || CurrentStage() == NoStage)
                return;
            ClearSupportAuras();
            ClearEnemies();
            ClearWarframes();
            _events.CancelEvent(EVENT_RECOVER_RAID);
            _events.CancelEvent(EVENT_RESTORE_GARRISON);
            _events.CancelEvent(EVENT_SUPPLY_READY);
            for (ObjectGuid guid : _defenders)
                if (Creature* defender = instance->GetCreature(guid))
                    defender->DespawnOrUnsummon();
            _defenders.clear();
            for (ObjectGuid guid : _champions)
                if (Creature* adventurer = instance->GetCreature(guid))
                    adventurer->DespawnOrUnsummon();
            _champions.fill(ObjectGuid::Empty);
            _activeChampion.Clear();
            _championsUsedMask = 0;
            _championCalledThisAssault = false;
            _defenderDeadMask = 0;
            _defenderHealth.fill(0);
            _garrisonDeadMask = 0;
            _supplyCharges = SupplyCharges;
            _supplyCoolingDown = false;
            _defenseFailed = false;
            _restartAvailable = false;
            // Loot, assistance and defender losses survive every retry and save/reload.
            for (uint32 stage = 0; stage < EncounterCount; ++stage)
                SetBossState(stage, NOT_STARTED);
            PrepareArmy();
            PrepareWarframes();
            RestoreGarrison(true);
            RallySurvivors();
            for (auto const& ref : instance->GetPlayers())
                RecoverPlayer(ref.GetSource(), this);
            SaveToDB();
            UpdateWorldStates();
            Announce("Fresh defenders, fresh supplies! We begin at the first assault. "
                "Commanders already defeated will yield no further spoils.");
        }

        void Announce(char const* text)
        {
            if (Creature* marshal = instance->GetCreature(_marshal))
                marshal->Yell(text, LANG_UNIVERSAL);

            for (auto const& ref : instance->GetPlayers())
                if (Player* player = ref.GetSource())
                    ChatHandler(player->GetSession()).SendSysMessage(text);
        }

        Creature* Summon(uint32 entry, Position const& position)
        {
            Position groundedPosition = position;
            float const ground = instance->GetHeight(PHASEMASK_NORMAL, position.GetPositionX(),
                position.GetPositionY(), position.GetPositionZ() + 5.0f);
            if (ground > INVALID_HEIGHT)
                groundedPosition.m_positionZ = ground;
            TempSummon* creature = instance->SummonCreature(EntryForMap(instance->GetId(), entry),
                groundedPosition, nullptr, 15 * MINUTE * IN_MILLISECONDS);
            if (!creature)
            {
                LOG_ERROR("scripts", "Dark Portal siege: failed to summon creature {} on map {}.", entry, MapId);
                _events.RescheduleEvent(EVENT_RESET_ASSAULT, 1ms);
                return nullptr;
            }

            if (GetEncounter(entry) != NoStage)
            {
                // Keep defeated commanders available for looting; phase cleanup must not remove their corpses.
                creature->SetTempSummonType(TEMPSUMMON_MANUAL_DESPAWN);
                creature->SetCorpseDelay(DAY);
                creature->SetLootRewardDisabled((_bossLootMask & (1u << GetEncounter(entry))) != 0);
                if (GetEncounter(entry) == DATA_PIT_COMMANDER && IsHardModeEligible())
                    creature->AddLootMode(LOOT_MODE_HARD_MODE_1);
            }
            else
                creature->SetTempSummonType(TEMPSUMMON_CORPSE_TIMED_DESPAWN);
            creature->SetRegeneratingHealth(false);
            creature->setActive(true);
            creature->SetHomePosition(groundedPosition);
            if (IsEnemy(entry))
                _enemies.push_back(creature->GetGUID());
            return creature;
        }

        void ClearEnemies()
        {
            ClearCommandOrders();
            for (ObjectGuid guid : _portals)
                if (Creature* portal = instance->GetCreature(guid))
                    portal->DespawnOrUnsummon();
            _portals.clear();
            std::vector<ObjectGuid> const enemies = std::move(_enemies);
            _enemies.clear();
            for (ObjectGuid guid : enemies)
                if (Creature* creature = instance->GetCreature(guid))
                {
                    if (!creature->IsAlive() && GetEncounter(creature->GetEntry()) != NoStage)
                        continue;
                    if (GetEncounter(creature->GetEntry()) != NoStage)
                        creature->AI()->DoAction(ACTION_CLEAR_SIEGE_MECHANICS);
                    creature->DespawnOrUnsummon();
                }
            _boss.Clear();
        }

        uint32 LivingDefenders() const
        {
            // Count roster slots, including grids not yet loaded; corpses and champions never inflate this count.
            return ArmySize() - std::popcount(_defenderDeadMask) -
                std::popcount(_garrisonDeadMask & GarrisonMask());
        }

        void PrepareChampions()
        {
            if (CurrentStage() == NoStage)
                return;
            for (uint32 slot = 0; slot < _champions.size(); ++slot)
            {
                if ((_championsUsedMask & (1u << slot)) || instance->GetCreature(_champions[slot]))
                    continue;
                Position position = Rally;
                position.m_positionX += slot ? 12.0f : -12.0f;
                position.m_positionY -= 12.0f;
                if (Creature* champion = Summon(ChampionEntries[slot], position))
                    _champions[slot] = champion->GetGUID();
            }
        }

        void CallChampion(uint32 slot, ObjectGuid playerGuid)
        {
            if (slot >= _champions.size() || !GetData(DATA_CHAMPION_AVAILABLE) ||
                (_championsUsedMask & (1u << slot)))
                return;
            Player* player = ObjectAccessor::FindPlayer(playerGuid);
            Creature* champion = instance->GetCreature(_champions[slot]);
            if (!player || player->FindMap() != instance || !player->IsAlive() ||
                !player->GetGroup() || !player->GetGroup()->isRaidGroup() ||
                (!player->GetGroup()->IsLeader(player->GetGUID()) &&
                    !player->GetGroup()->IsAssistant(player->GetGUID())) ||
                player->IsBeingTeleported() || player->IsInFlight() || !champion || !champion->IsAlive() ||
                !champion->IsWithinDistInMap(player, INTERACTION_DISTANCE) || !champion->IsWithinLOSInMap(player))
                return;

            // Reserve the one-per-assault choice before activating; simultaneous gossip clicks cannot call both.
            _championsUsedMask |= 1u << slot;
            _assistanceUsed = true;
            if (Creature* boss = instance->GetCreature(_boss))
                boss->RemoveLootMode(LOOT_MODE_HARD_MODE_1);
            _championCalledThisAssault = true;
            _activeChampion = champion->GetGUID();
            SaveToDB();
            champion->AI()->DoAction(ACTION_ACTIVATE_CHAMPION);
            champion->Yell(slot == 0 ?
                "By the Light, I stand with you! Lead on; I will hold nothing back!" :
                "My axe is yours for this battle! Show me where the Legion bleeds!", LANG_UNIVERSAL);
            Announce("An adventurer joins the battle! We will claim this victory together, not unaided.");
            champion->SetWalk(false);
            champion->GetMotionMaster()->MoveFollow(player, 3.0f, float(M_PI));
            DoAction(ACTION_REACQUIRE_ALLIES);
            UpdateWorldStates();
        }

        void DismissChampion()
        {
            if (Creature* champion = instance->GetCreature(_activeChampion))
            {
                if (champion->IsAlive())
                    champion->Yell(BaseEntry(champion->GetEntry()) == NPC_VINDICATOR_SERADUS ?
                        "My strength is spent. The next stand belongs to you. Light guide your blades." :
                        "That was my last charge. Finish this fight, and make the Legion remember us!", LANG_UNIVERSAL);
                champion->AI()->DoAction(ACTION_DISMISS_CHAMPION);
                champion->CastSpell(champion, SPELL_DEMONIC_ARRIVAL, true);
                champion->DespawnOrUnsummon(2s);
            }
            _activeChampion.Clear();
            // The persistent used mask never resets on a wipe, reload or completed assault.
        }

        void FormUpSurvivors()
        {
            if (!IsEncounterInProgress() || _defenseFailed)
                return;
            for (ObjectGuid guid : _enemies)
                if (Creature* enemy = instance->GetCreature(guid))
                    if (enemy->IsAlive())
                        return;

            std::array<std::vector<Creature*>, 2> groups;
            auto collect = [this, &groups](ObjectGuid guid)
            {
                if (Creature* ally = instance->GetCreature(guid))
                    if (ally->IsAlive())
                        groups[ally->GetPositionZ() >= 48.0f ? 1 : 0].push_back(ally);
            };
            for (ObjectGuid guid : _defenders)
                collect(guid);
            // Stable slot ordering keeps both factions interleaved instead of shuffling every wave.
            for (uint32 spawn = GarrisonFirst(); spawn < GarrisonFirst() + GarrisonSpawnCount; ++spawn)
                for (ObjectGuid guid : _garrison)
                    if (Creature* ally = instance->GetCreature(guid))
                        if (ally->GetSpawnId() == spawn)
                            collect(guid);
            collect(_activeChampion);

            for (auto const& group : groups)
            {
                if (group.empty())
                    continue;
                Position center;
                center.Relocate(0.0f, 0.0f, 0.0f, EnemySpawn.GetOrientation() + float(M_PI));
                for (Creature* ally : group)
                {
                    center.m_positionX += ally->GetPositionX() / float(group.size());
                    center.m_positionY += ally->GetPositionY() / float(group.size());
                    center.m_positionZ += ally->GetPositionZ() / float(group.size());
                }
                uint32 const columns = std::min(6u, uint32(group.size()));
                uint32 const rows = (uint32(group.size()) + columns - 1) / columns;
                for (uint32 slot = 0; slot < group.size(); ++slot)
                {
                    Creature* ally = group[slot];
                    Position destination = ally->GetPosition();
                    for (float spacing : { 4.0f, 3.0f, 2.0f })
                    {
                        Position candidate = center;
                        candidate.m_positionX += (float(slot % columns) - float(columns - 1) / 2.0f) * spacing;
                        candidate.m_positionY -= (float(slot / columns) - float(rows - 1) / 2.0f) * spacing;
                        ally->UpdateAllowedPositionZ(candidate.m_positionX, candidate.m_positionY,
                            candidate.m_positionZ);
                        if (IsInsideBattlefield(candidate) &&
                            std::abs(candidate.GetPositionZ() - ally->GetPositionZ()) < 4.0f)
                        {
                            destination = candidate;
                            break;
                        }
                    }
                    destination.SetOrientation(1.57f);
                    ally->AI()->DoAction(ACTION_HOLD_FORMATION);
                    ally->SetWalk(false);
                    ally->GetMotionMaster()->MovePoint(POINT_FORMATION, destination);
                }
            }
            Announce("Close ranks where you stand! Shields forward; another wave is coming!");
        }

        void OpenSidePortals()
        {
            for (uint32 approach = 1; approach < std::size(AttackApproaches); ++approach)
                if (Creature* portal = Summon(NPC_NETHER_PORTAL, AttackApproaches[approach]))
                {
                    _portals.push_back(portal->GetGUID());
                    portal->CastSpell(portal, SPELL_NETHER_PORTAL_VISUAL, true);
                    portal->DespawnOrUnsummon(10s);
                }
        }

        void ClearWarframes()
        {
            for (ObjectGuid guid : _warframes)
                if (Creature* warframe = instance->GetCreature(guid))
                    warframe->DespawnOrUnsummon();
            _warframes.fill(ObjectGuid::Empty);
            _warframesReady = false;
        }

        void PrepareWarframes()
        {
            if (_warframesReady || GetBossState(DATA_PIT_COMMANDER) == DONE)
                return;
            for (uint32 slot = 0; slot < (IsVanguard() ? 1u : 2u); ++slot)
            {
                Position position = Rally;
                position.m_positionX += slot == 0 ? -19.0f : 19.0f;
                position.m_positionY -= 13.0f;
                if (TempSummon* warframe = instance->SummonCreature(
                    IsVanguard() ? NPC_WARFRAME_60 : NPC_WARFRAME_70, position))
                {
                    warframe->SetTempSummonType(TEMPSUMMON_MANUAL_DESPAWN);
                    warframe->setActive(true);
                    _warframes[slot] = warframe->GetGUID();
                }
            }
            _warframesReady = true;
        }

        void PrepareArmy()
        {
            // Fixed slots survive every stage and retry. Only a fresh instance receives a fresh army.
            _defenders.resize(std::size(DefenderEntries));
            Position const checkpoint = Rally;
            for (uint32 slot = 0; slot < std::size(DefenderEntries); ++slot)
            {
                if (!(StairMask() & (1u << slot)) || (_defenderDeadMask & (1u << slot)) ||
                    instance->GetCreature(_defenders[slot]))
                    continue;
                Position position = checkpoint;
                position.m_positionX += (slot % 2 ? 1.0f : -1.0f) * 7.0f;
                position.m_positionY -= 2.0f + float(slot / 2) * 4.0f;
                if (Creature* defender = Summon(DefenderEntries[slot], position))
                {
                    defender->AI()->SetData(DATA_MARCH_SLOT, slot);
                    _defenders[slot] = defender->GetGUID();
                    if (_defenderHealth[slot])
                        defender->SetHealth(std::min(_defenderHealth[slot], defender->GetMaxHealth()));
                }
            }

            PrepareChampions();
            _armyReady = true;
        }

        void RallySurvivors()
        {
            for (ObjectGuid guid : _defenders)
                if (Creature* defender = instance->GetCreature(guid))
                    if (defender->IsAlive())
                    {
                        defender->AI()->DoAction(ACTION_HOLD_FORMATION);
                        defender->GetMotionMaster()->MovePoint(POINT_MARCH, defender->GetHomePosition());
                    }
            for (ObjectGuid guid : _garrison)
                if (Creature* defender = instance->GetCreature(guid))
                    if (defender->IsAlive())
                    {
                        defender->AI()->DoAction(ACTION_HOLD_FORMATION);
                        MarchGarrison(defender);
                    }
        }

        void RestoreGarrison(bool restart = false, bool ambientOnly = false)
        {
            if (!ambientOnly && !restart && GetBossState(DATA_PIT_COMMANDER) != DONE)
                return;

            // Recover old camp casualties on load; actual defenders retain their deaths until victory/reset.
            if (!ambientOnly)
            {
                _garrisonDeadMask = 0;
                SaveToDB();
            }
            for (uint32 spawn = GarrisonFirst(); spawn < GarrisonFirst() + GarrisonSpawnCount; ++spawn)
            {
                CreatureData const* data = sObjectMgr->GetCreatureData(spawn);
                if (!data || data->mapid != instance->GetId() ||
                    !(ambientOnly ? IsAmbientCamp(data->id) : IsGarrison(data->id)))
                    continue;

                instance->RemoveCreatureRespawnTime(spawn);
                std::vector<ObjectGuid> loaded;
                auto const bounds = instance->GetCreatureBySpawnIdStore().equal_range(spawn);
                for (auto itr = bounds.first; itr != bounds.second; ++itr)
                    loaded.push_back(itr->second->GetGUID());

                bool living = false;
                ObjectGuid fallen;
                for (ObjectGuid guid : loaded)
                    if (Creature* garrison = instance->GetCreature(guid))
                    {
                        if (garrison->IsAlive())
                        {
                            living = true;
                            if (ambientOnly)
                                continue;
                            if (restart)
                            {
                                garrison->AI()->DoAction(ACTION_HOLD_FORMATION);
                                garrison->AI()->Reset();
                                garrison->SetFullHealth();
                                MarchGarrison(garrison);
                            }
                            else
                                garrison->AI()->DoAction(ACTION_RESTORE_GARRISON);
                        }
                        else if (fallen.IsEmpty())
                            fallen = guid;
                    }
                if (living)
                    continue;
                if (Creature* garrison = instance->GetCreature(fallen))
                {
                    // Compatibility mode respawns in place; dynamic mode queues its replacement.
                    // Do not force-respawn living units or touch the object after this call.
                    garrison->Respawn(true);
                    continue;
                }

                // Unloaded grids will use the cleared respawn timer on their normal load path.
                if (instance->IsGridLoaded(data->posX, data->posY))
                {
                    Creature* garrison = new Creature();
                    if (!garrison->LoadCreatureFromDB(spawn, instance, true, false))
                        delete garrison;
                }
            }
        }

        void MarchGarrison(Creature* defender)
        {
            if (!defender->IsAlive())
                return;
            uint32 const spawn = defender->GetSpawnId();
            if (spawn < GarrisonFirst() || spawn >= GarrisonFirst() + GarrisonSpawnCount)
                return;

            defender->AI()->DoAction(ACTION_READY_DEFENDER);

            // Bring the rear portal posts into the fight without stacking or replenishing their troops.
            uint32 const slot = spawn - GarrisonFirst();
            Position position = Rally;
            position.m_positionX += (float(slot % 6) - 2.5f) * 8.0f;
            position.m_positionY -= 6.0f + float(slot / 6) * 5.0f;
            defender->UpdateAllowedPositionZ(position.m_positionX, position.m_positionY, position.m_positionZ);
            defender->SetHomePosition(position);
            defender->SetWalk(false);
            if (!defender->GetVictim())
                defender->GetMotionMaster()->MovePoint(POINT_MARCH, position);
        }

        void BeginAssault(ObjectGuid leaderGuid)
        {
            Player* leader = ObjectAccessor::FindPlayer(leaderGuid);
            uint32 const stage = CurrentStage();
            if (!IsMedicalSupplyLeader(leader) || stage == NoStage || IsEncounterInProgress() ||
                !HasLivingRaid() || _restartAvailable)
                return;

            if (LivingDefenders() == 0)
            {
                Announce("No defenders remain. Ask me to reform the expedition before we march again.");
                return;
            }
            if (!GiveMedicalSupplies(leader))
                return;

            _events.CancelEvent(EVENT_RECOVER_RAID);
            _events.CancelEvent(EVENT_RESET_ASSAULT);
            _events.CancelEvent(EVENT_COMPLETE_BOSS);
            for (auto const& ref : instance->GetPlayers())
                RecoverPlayer(ref.GetSource(), this);
            _defenseFailed = false;
            _championCalledThisAssault = false;
            PrepareArmy();
            SetBossState(stage, IN_PROGRESS);
            ForLivingDefenders([](Creature* defender)
            {
                defender->AI()->DoAction(ACTION_READY_DEFENDER);
            });
            SaveToDB();
            for (ObjectGuid guid : _garrison)
                if (Creature* defender = instance->GetCreature(guid))
                    MarchGarrison(defender);
            _emptyChecks = 0;
            _wave = 0;
            _waveGuids.clear();
            Announce("Protect our coalition! At least one defender must survive this assault.");
            if (stage == DATA_WRATH_LORD)
                Announce("Hold the stair! Let the demons break against our line!");
            else
                Announce(stage == DATA_INFERNUS ?
                    "Their siege engine approaches! Break its escort before Infernus reaches our line!" :
                    "The Pit Commander's vanguard is advancing! Hold fast for Azeroth!");
            _events.RescheduleEvent(EVENT_NEXT_WAVE, 5s);
        }

        void EngageDefenders(Creature* enemy)
        {
            auto engage = [enemy](ObjectGuid guid)
            {
                if (Creature* defender = enemy->GetMap()->GetCreature(guid))
                    if (defender->IsAlive() && !defender->GetVictim() &&
                        defender->IsWithinDistInMap(enemy, 45.0f) && defender->IsWithinLOSInMap(enemy))
                        defender->AI()->AttackStart(enemy);
            };
            for (ObjectGuid guid : _defenders)
                engage(guid);
            if (Creature* champion = instance->GetCreature(_activeChampion))
                if (champion->IsAlive() && !champion->GetVictim())
                    champion->AI()->AttackStart(enemy);
        }

        void EngageGarrison(bool newAttackers)
        {
            std::vector<Creature*> enemies;
            for (ObjectGuid guid : _enemies)
                if (Creature* enemy = instance->GetCreature(guid))
                    if (enemy->IsAlive())
                        enemies.push_back(enemy);
            if (enemies.empty())
                return;

            // The portal garrison advances immediately. The six stair defenders still engage nearby threats.
            // Spread support over all attackers instead of sending every soldier onto the first spawn.
            std::unordered_map<ObjectGuid, uint32> assigned;
            if (!newAttackers)
                for (ObjectGuid guid : _garrison)
                    if (Creature* ally = instance->GetCreature(guid))
                        if (ally->IsAlive())
                            if (Unit* victim = ally->GetVictim())
                                if (victim->IsAlive() && IsEnemy(victim->GetEntry()))
                                    ++assigned[victim->GetGUID()];
            for (ObjectGuid guid : _garrison)
                if (Creature* ally = instance->GetCreature(guid))
                {
                    if (!ally->IsAlive() || (!newAttackers && ally->GetVictim() && ally->GetVictim()->IsAlive()))
                        continue;
                    Creature* target = *std::min_element(enemies.begin(), enemies.end(),
                        [&assigned, ally](Creature* left, Creature* right)
                        {
                            if (assigned[left->GetGUID()] != assigned[right->GetGUID()])
                                return assigned[left->GetGUID()] < assigned[right->GetGUID()];
                            return ally->GetDistance(left) < ally->GetDistance(right);
                        });
                    ++assigned[target->GetGUID()];
                    if (newAttackers)
                        ally->GetThreatMgr().ClearAllThreat();
                    ally->AI()->AttackStart(target);
                    ally->AddThreat(target, 1000000.0f);
                }
        }

        void SummonWave()
        {
            uint32 const stage = CurrentStage();
            if (stage == NoStage || _wave >= WaveCount)
                return;
            ++_wave;
            _events.CancelEvent(EVENT_FORM_UP);
            OpenSidePortals();
            for (uint32 index = 0; index < (IsVanguard() ? VanguardWaveSizes[stage] : WaveSizes[stage]); ++index)
            {
                uint32 const approach = index % std::size(AttackApproaches);
                uint32 const laneSlot = index / std::size(AttackApproaches);
                Position position = AttackApproaches[approach];
                position.m_positionX += (float(laneSlot % 2) - 0.5f) * 4.0f;
                position.m_positionY -= float(laneSlot / 2) * 4.0f;
                uint32 const entry = WaveEntries[stage][(index + _wave - 1) % std::size(WaveEntries[stage])];
                if (Creature* enemy = Summon(entry, position))
                {
                    _waveGuids.push_back(enemy->GetGUID());
                    if (approach)
                        enemy->CastSpell(enemy, SPELL_DEMONIC_ARRIVAL, true);
                    enemy->SetWalk(false);
                    enemy->GetMotionMaster()->MovePoint(POINT_BATTLE_LINE, Rally);
                    EngageDefenders(enemy);
                }
            }
            EngageGarrison(true);
            if (_wave < WaveCount)
                _events.RescheduleEvent(EVENT_NEXT_WAVE, 60s);
        }

        void SummonBoss()
        {
            uint32 const stage = CurrentStage();
            if (stage == NoStage || !_boss.IsEmpty())
                return;

            if (Creature* boss = Summon(BossEntries[stage], EnemySpawn))
            {
                _boss = boss->GetGUID();
                boss->SetWalk(false);
                boss->GetMotionMaster()->MovePoint(POINT_BATTLE_LINE, Rally);
                EngageDefenders(boss);
                EngageGarrison(true);
            }
        }

        void SummonReinforcements()
        {
            if (_defenseFailed)
                return;

            uint32 aliveAdds = 0;
            for (ObjectGuid guid : _enemies)
                if (Creature* creature = instance->GetCreature(guid))
                    if (creature->IsAlive() && GetEncounter(creature->GetEntry()) == NoStage)
                        ++aliveAdds;

            uint32 const limit = IsVanguard() ? 4u : 8u;
            if (aliveAdds >= limit)
                return;

            Creature* boss = instance->GetCreature(_boss);
            if (!boss || !boss->IsAlive())
                return;

            OpenSidePortals();
            for (uint32 index = 0; index < std::min(IsVanguard() ? 2u : 4u, limit - aliveAdds); ++index)
            {
                uint32 const approach = (index + _wave) % std::size(AttackApproaches);
                Position position = AttackApproaches[approach];
                position.m_positionX += (float(index % 2) - 0.5f) * 4.0f;
                position.m_positionY -= 5.0f;
                if (Creature* add = Summon(WaveEntries[CurrentStage()][(index + 4) % 8], position))
                {
                    if (approach)
                        add->CastSpell(add, SPELL_DEMONIC_ARRIVAL, true);
                    if (Unit* victim = boss->GetVictim())
                        add->AI()->AttackStart(victim);
                    else
                        add->GetMotionMaster()->MovePoint(POINT_BATTLE_LINE, Rally);
                    add->SetWalk(false);
                    add->AI()->DoZoneInCombat(add, 160.0f);
                    EngageDefenders(add);
                }
            }
            EngageGarrison(true);
        }

        bool HasLivingRaid() const
        {
            return HasLivingSiegeRaid(*instance);
        }

        void CheckAssault()
        {
            if (!IsEncounterInProgress() || _defenseFailed)
                return;

            if (!HasLivingRaid())
            {
                if (++_emptyChecks >= 5)
                    ResetAssault();
                return;
            }
            _emptyChecks = 0;

            for (ObjectGuid guid : _enemies)
                if (Creature* enemy = instance->GetCreature(guid))
                    if (enemy->IsAlive())
                        EngageDefenders(enemy);
            EngageGarrison(false);

            if (!_waveGuids.empty())
            {
                bool alive = false;
                for (ObjectGuid guid : _waveGuids)
                    if (Creature* enemy = instance->GetCreature(guid))
                        if (enemy->IsAlive())
                            alive = true;
                if (!alive)
                {
                    _waveGuids.clear();
                    _events.RescheduleEvent(EVENT_FORM_UP, 1ms);
                    // Never push an imminent timed wave back when the raid clears the field.
                    _events.RescheduleEvent(EVENT_NEXT_WAVE,
                        std::min(8000ms, _events.GetTimeUntilEvent(EVENT_NEXT_WAVE)));
                }
            }
        }

        void ResetAssault()
        {
            uint32 const stage = CurrentStage();
            _restartAvailable = true;
            ClearSupportAuras();
            ClearWarframes();
            DismissChampion();
            _events.CancelEvent(EVENT_FORM_UP);
            _events.CancelEvent(EVENT_NEXT_WAVE);
            _events.CancelEvent(EVENT_RESET_ASSAULT);
            _events.CancelEvent(EVENT_COMPLETE_BOSS);
            if (stage != NoStage)
                SetBossState(stage, NOT_STARTED);
            _defenseFailed = false;
            ClearEnemies();
            _waveGuids.clear();
            _emptyChecks = 0;
            _wave = 0;
            if (Creature* marshal = instance->GetCreature(_marshal))
            {
                Position const checkpoint = Rally;
                marshal->GetMotionMaster()->Clear();
                marshal->SetHomePosition(checkpoint);
                marshal->NearTeleportTo(checkpoint.GetPositionX(), checkpoint.GetPositionY(),
                    checkpoint.GetPositionZ(), checkpoint.GetOrientation());
            }
            PrepareArmy();
            PrepareWarframes();
            RallySurvivors();
            Announce("The assault has failed. Raid leader, speak to me to reform the expedition. "
                "We can fight again, but defeated commanders hold no new spoils.");
            SaveToDB();
            _events.RescheduleEvent(EVENT_RECOVER_RAID, 5s);
        }

        bool IsHardModeEligible() const
        {
            return !_assistanceUsed && !_warframeUsed;
        }

        void RecordWarframeUse()
        {
            if (_warframeUsed || GetBossState(DATA_PIT_COMMANDER) == DONE)
                return;
            _warframeUsed = true;
            if (Creature* boss = instance->GetCreature(_boss))
                if (boss->IsAlive())
                    boss->RemoveLootMode(LOOT_MODE_HARD_MODE_1);
            Announce("A Lightforged Warframe joins the battle. Your expedition can no longer earn hard-mode rewards.");
            UpdateWorldStates();
            SaveToDB();
        }

        std::array<uint32, WorldStateCount> GetWorldStates() const
        {
            return { CurrentStage() < EncounterCount ? 1u : 0u, _wave,
                CurrentStage() < EncounterCount ? WaveCount : 0u,
                std::min(CurrentStage() + 1, EncounterCount), LivingDefenders(), ArmySize(),
                CurrentStage() < EncounterCount && IsHardModeEligible() ? 1u : 0u };
        }

        void UpdateWorldStates()
        {
            auto const values = GetWorldStates();
            for (uint32 index = 0; index < values.size(); ++index)
                if (_worldStates[index] != values[index])
                    DoUpdateWorldState(WorldStateFirst + index, values[index]);
            _worldStates = values;
        }

        void EnforceBoundary()
        {
            auto contain = [this](Unit* unit)
            {
                if (!unit || !unit->IsInWorld() || unit->FindMap() != instance)
                    return;
                if (IsInsideBattlefield(unit->GetPosition()))
                    _safePositions[unit->GetGUID()] = unit->GetPosition();
                else
                {
                    auto const safe = _safePositions.find(unit->GetGUID());
                    Position const& destination = safe == _safePositions.end() ? Entrance : safe->second;
                    unit->NearTeleportTo(destination.GetPositionX(), destination.GetPositionY(),
                        destination.GetPositionZ(), destination.GetOrientation());
                }
            };
            for (auto const& ref : instance->GetPlayers())
                if (Player* player = ref.GetSource())
                {
                    if (player->IsGameMaster())
                        continue;
                    if (!player->IsBeingTeleported())
                        contain(player);
                    if (player->HaveBot())
                        for (auto const& [guid, bot] : *player->GetBotMgr()->GetBotMap())
                            contain(bot);
                }
        }

        struct MusicPlayback
        {
            uint8 nextTrack;
            uint32 remainingMs;
        };

        void UpdateMusic(uint32 diff)
        {
            for (auto itr = _musicPlayers.begin(); itr != _musicPlayers.end();)
            {
                Player* player = ObjectAccessor::FindPlayer(itr->first);
                if (!player || player->FindMap() != instance)
                {
                    itr = _musicPlayers.erase(itr);
                    continue;
                }

                MusicPlayback& playback = itr->second;
                if (diff < playback.remainingMs)
                    playback.remainingMs -= diff;
                else
                {
                    MusicTrack const& track = RaidMusic[playback.nextTrack];
                    player->PlayDirectMusic(track.soundId, player);
                    playback.nextTrack = (playback.nextTrack + 1) % RaidMusic.size();
                    playback.remainingMs = track.durationMs + 1000;
                }
                ++itr;
            }
        }

        EventMap _events;
        std::array<ObjectGuid, 2> _warframes = {};
        bool _warframesReady = false;
        std::unordered_map<ObjectGuid, MusicPlayback> _musicPlayers;
        ObjectGuid _commandBanner;
        std::vector<ObjectGuid> _commandDefenders;
        std::unordered_set<ObjectGuid> _commandFocusedEnemies;
        bool _commandsRunning = false;
        std::unordered_set<ObjectGuid> _garrison;
        std::unordered_map<ObjectGuid, Position> _safePositions;
        std::array<uint32, WorldStateCount> _worldStates = {};
        uint64 _garrisonDeadMask = 0;
        uint32 _defenderDeadMask = 0;
        std::array<uint32, std::size(DefenderEntries)> _defenderHealth = {};
        uint32 _championsUsedMask = 0;
        uint32 _bossLootMask = 0;
        uint32 _supplyCharges = SupplyCharges;
        uint32 _medicalSupplyUses = MedicalSupplyUses;
        uint64 _medicalSupplyReadyAt = 0;
        bool _medicalSuppliesIssued = false;
        ObjectGuid _medicalSupplyOwner;
        bool _assistanceUsed = false;
        bool _warframeUsed = false;
        bool _defenderLost = false;
        bool _restartAvailable = false;
        bool _supplyCoolingDown = false;
        bool _championCalledThisAssault = false;
        std::array<ObjectGuid, 2> _champions = {};
        ObjectGuid _activeChampion;
        std::vector<ObjectGuid> _portals;
        ObjectGuid _marshal;
        ObjectGuid _boss;
        std::vector<ObjectGuid> _enemies;
        std::vector<ObjectGuid> _waveGuids;
        std::vector<ObjectGuid> _defenders;
        uint32 _wave = 0;
        uint32 _emptyChecks = 0;
        bool _armyReady = false;
        bool _defenseFailed = false;
    };

    InstanceScript* GetInstanceScript(InstanceMap* map) const override
    {
        return new instance_dark_portal_siege_InstanceMapScript(map);
    }
};

struct npc_dark_portal_siege_ally : ScriptedAI
{
    explicit npc_dark_portal_siege_ally(Creature* creature) : ScriptedAI(creature) { }

    void ReadyForBattle()
    {
        if (!me->IsAlive())
            return;

        scheduler.CancelAll();
        // A living defender must not retain the client-only corpse state after recovery.
        me->RemoveAurasByType(SPELL_AURA_FEIGN_DEATH);
        me->RemoveUnitFlag2(UNIT_FLAG2_FEIGN_DEATH);
        me->RemoveDynamicFlag(UNIT_DYNFLAG_DEAD);
        me->SetStandState(UNIT_STAND_STATE_STAND);
        me->ClearEmoteState();
        me->SetSheath(SHEATH_STATE_MELEE);
        me->SetWalk(false);
    }

    void RestoreLivingPose()
    {
        if (me->IsAlive() && (me->HasDynamicFlag(UNIT_DYNFLAG_DEAD) ||
            me->HasUnitFlag2(UNIT_FLAG2_FEIGN_DEATH) || me->GetStandState() == UNIT_STAND_STATE_DEAD))
            ReadyForBattle();
    }

    void DamageTaken(Unit* /*attacker*/, uint32& damage, DamageEffectType /*type*/,
        SpellSchoolMask /*school*/) override
    {
        if (IsDefender(me->GetEntry()) || IsGarrison(me->GetEntry()))
            damage = damage / 2 + damage % 2;
    }

    void DoAction(int32 action) override
    {
        if (action == ACTION_READY_DEFENDER && me->IsAlive())
        {
            ReadyForBattle();
            return;
        }
        if (action != ACTION_HOLD_FORMATION || !me->IsAlive())
            return;
        ReadyForBattle();
        me->CombatStop(true);
        me->GetThreatMgr().ClearAllThreat();
        if (IsEngaged())
            EngagementOver();
        me->ClearUnitState(UNIT_STATE_EVADE);
        me->GetMotionMaster()->Clear(false);
        me->StopMoving();
        me->GetMotionMaster()->MoveIdle();
    }

    void MovementInform(uint32 type, uint32 id) override
    {
        if (type == POINT_MOTION_TYPE && id == POINT_FORMATION)
            me->SetFacingTo(1.57f);
        if (type != POINT_MOTION_TYPE || id != POINT_MARCH || !me->IsAlive() || me->IsInCombat() ||
            (!IsDefender(me->GetEntry()) && !IsGarrison(me->GetEntry())))
            return;
        InstanceScript* script = me->GetInstanceScript();
        if (!script || script->IsEncounterInProgress())
            return;

        me->SetStandState(UNIT_STAND_STATE_SIT);
        me->SetSheath(SHEATH_STATE_UNARMED);
        scheduler.CancelAll();
        scheduler.Schedule(1s, [this](TaskContext context)
        {
            InstanceScript* instance = me->GetInstanceScript();
            if (!me->IsAlive() || me->IsInCombat() || me->GetStandState() != UNIT_STAND_STATE_SIT ||
                !instance || instance->IsEncounterInProgress())
                return;
            uint32 const entry = BaseEntry(me->GetEntry());
            bool const drinks = entry == NPC_ALLIANCE_MAGE || entry == NPC_HORDE_MAGE ||
                entry == NPC_GARRISON_ALLIANCE_MAGE || entry == NPC_GARRISON_HORDE_MAGE;
            me->SendPlaySpellVisual(drinks ? SPELL_VISUAL_KIT_DRINK : SPELL_VISUAL_KIT_FOOD);
            me->ModifyHealth(int32(me->CountPctFromMaxHealth(10)));
            if (drinks)
                me->ModifyPower(POWER_MANA, int32(CalculatePct(me->GetMaxPower(POWER_MANA), 10)));
            context.Repeat(5s);
        });
    }

    void EnterEvadeMode(EvadeReason why = EVADE_REASON_OTHER) override
    {
        InstanceScript* script = me->GetInstanceScript();
        bool const lostTarget = why == EVADE_REASON_NO_HOSTILES || why == EVADE_REASON_OTHER;
        if (!lostTarget || !me->IsAlive() || !IsSiegeMap(me->GetMapId()) ||
            (!IsDefender(me->GetEntry()) && !IsGarrison(me->GetEntry()) && !IsChampion(me->GetEntry())) ||
            !script || !script->IsEncounterInProgress() || script->GetData(DATA_DEFENSE_FAILED) ||
            (me->GetVictim() && me->GetVictim()->IsAlive()))
        {
            ScriptedAI::EnterEvadeMode(why);
            return;
        }

        // Losing one demon is not a formation reset. Preserve engagement, injuries and ability timers.
        // Reacquire here, before the default evade can start home movement and block the next attack.
        me->AttackStop();
        me->GetMotionMaster()->Clear(false);
        me->GetMotionMaster()->MoveIdle();
        script->DoAction(ACTION_REACQUIRE_ALLIES);
        if (!me->GetVictim())
            me->StopMoving();
    }
};

struct npc_dark_portal_siege_defender : npc_dark_portal_siege_ally
{
    explicit npc_dark_portal_siege_defender(Creature* creature) : npc_dark_portal_siege_ally(creature)
    {
        me->SetReactState(REACT_DEFENSIVE);
        me->SetRegeneratingHealth(false);
        if (BaseEntry(me->GetEntry()) == NPC_VINDICATOR_SERADUS || BaseEntry(me->GetEntry()) == NPC_WARLORD_KARGAN)
            me->SetObjectScale(1.15f);
    }

    void Reset() override
    {
        events.Reset();
        ReadyForBattle();
        me->SetRegeneratingHealth(false);
    }

    void AttackStart(Unit* victim) override
    {
        ReadyForBattle();
        if (BaseEntry(me->GetEntry()) == NPC_ALLIANCE_MAGE || BaseEntry(me->GetEntry()) == NPC_HORDE_MAGE)
            AttackStartCaster(victim, 25.0f);
        else if (IsDefender(me->GetEntry()) || IsChampion(me->GetEntry()))
            ScriptedAI::AttackStart(victim);
    }

    void DamageTaken(Unit* attacker, uint32& damage, DamageEffectType damageType,
        SpellSchoolMask school) override
    {
        npc_dark_portal_siege_ally::DamageTaken(attacker, damage, damageType, school);
        if (!_warned && (IsDefender(me->GetEntry()) || IsChampion(me->GetEntry())) &&
            me->HealthBelowPctDamaged(30, damage))
        {
            _warned = true;
            me->Yell(BaseEntry(me->GetEntry()) == NPC_VINDICATOR_SERADUS ?
                "My strength wanes, but my oath endures! Keep the Legion from our wounded!" :
                BaseEntry(me->GetEntry()) == NPC_WARLORD_KARGAN ?
                "I will not yield! Adventurers, break their charge!" :
                "I cannot hold much longer! Stand with us, adventurers!", LANG_UNIVERSAL);
        }
    }

    void JustDied(Unit* /*killer*/) override
    {
        if (IsDefender(me->GetEntry()) || IsChampion(me->GetEntry()))
            me->Yell(BaseEntry(me->GetEntry()) == NPC_VINDICATOR_SERADUS ?
                "Let the Light... guide you home..." : BaseEntry(me->GetEntry()) == NPC_WARLORD_KARGAN ?
                "For Azeroth... hold the line!" : "Do not let them... through...", LANG_UNIVERSAL);
    }

    void MoveInLineOfSight(Unit* who) override
    {
        if (who && IsEnemy(who->GetEntry()) && IsDefender(me->GetEntry()))
            ScriptedAI::MoveInLineOfSight(who);
    }

    void JustEngagedWith(Unit* /*who*/) override
    {
        events.RescheduleEvent(EVENT_PRIMARY_SPELL, 1s);
        if (BaseEntry(me->GetEntry()) == NPC_ALLIANCE_MAGE || BaseEntry(me->GetEntry()) == NPC_HORDE_MAGE)
            events.RescheduleEvent(EVENT_FIRE_WARD, 2s);
    }

    void UpdateAI(uint32 diff) override
    {
        RestoreLivingPose();
        scheduler.Update(diff);
        if (!UpdateVictim())
            return;
        events.Update(diff);
        if (me->HasUnitState(UNIT_STATE_CASTING))
            return;
        uint32 const event = events.ExecuteEvent();
        if (event == EVENT_PRIMARY_SPELL)
        {
            bool const mage = BaseEntry(me->GetEntry()) == NPC_ALLIANCE_MAGE ||
                BaseEntry(me->GetEntry()) == NPC_HORDE_MAGE;
            DoCastVictim(SiegeSpell(me, mage ? SPELL_FIREBALL : SPELL_CLEAVE));
            events.ScheduleEvent(EVENT_PRIMARY_SPELL, mage ? 4s : 8s);
        }
        else if (event == EVENT_FIRE_WARD)
        {
            DoCastSelf(SiegeSpell(me, SPELL_FIRE_WARD));
            events.ScheduleEvent(EVENT_FIRE_WARD, 35s);
        }
        DoMeleeAttackIfReady();
    }

private:
    bool _warned = false;
};

struct dark_portal_championAI : npc_dark_portal_siege_defender
{
    explicit dark_portal_championAI(Creature* creature) : npc_dark_portal_siege_defender(creature)
    {
        me->SetReactState(REACT_PASSIVE);
        me->SetImmuneToNPC(true);
        me->SetImmuneToPC(true);
        me->ApplySpellImmune(0, IMMUNITY_EFFECT, SPELL_EFFECT_HEAL, true);
        me->ApplySpellImmune(0, IMMUNITY_EFFECT, SPELL_EFFECT_HEAL_MAX_HEALTH, true);
        me->ApplySpellImmune(0, IMMUNITY_EFFECT, SPELL_EFFECT_HEAL_PCT, true);
        me->ApplySpellImmune(0, IMMUNITY_STATE, SPELL_AURA_PERIODIC_HEAL, true);
        me->ApplySpellImmune(0, IMMUNITY_STATE, SPELL_AURA_OBS_MOD_HEALTH, true);
    }

    uint32 GetData(uint32 type) const override
    {
        return type == DATA_CHAMPION_ACTIVE && _active;
    }

    void HealReceived(Unit* /*healer*/, uint32& healing) override
    {
        healing = 0;
    }

    void DoAction(int32 action) override
    {
        if (action == ACTION_ACTIVATE_CHAMPION)
        {
            _active = true;
            _supportEvents.RescheduleEvent(EVENT_ADVENTURER_SUPPORT, 5s);
            me->RemoveNpcFlag(UNIT_NPC_FLAG_GOSSIP);
            me->SetImmuneToNPC(false);
            me->SetReactState(REACT_DEFENSIVE);
        }
        else if (action == ACTION_DISMISS_CHAMPION)
        {
            _active = false;
            _supportEvents.Reset();
            me->SetReactState(REACT_PASSIVE);
            me->SetImmuneToNPC(true);
            npc_dark_portal_siege_ally::DoAction(ACTION_HOLD_FORMATION);
        }
        else
            npc_dark_portal_siege_ally::DoAction(action);
    }

    void AttackStart(Unit* victim) override
    {
        if (_active && victim && IsEnemy(victim->GetEntry()))
            npc_dark_portal_siege_defender::AttackStart(victim);
    }

    void MoveInLineOfSight(Unit* who) override
    {
        if (_active && who && IsEnemy(who->GetEntry()))
            ScriptedAI::MoveInLineOfSight(who);
    }

    void UpdateAI(uint32 diff) override
    {
        if (!_active)
            return;
        _supportEvents.Update(diff);
        if (_supportEvents.ExecuteEvent() == EVENT_ADVENTURER_SUPPORT)
        {
            if (InstanceScript* script = me->GetInstanceScript())
                script->DoAction(BaseEntry(me->GetEntry()) == NPC_VINDICATOR_SERADUS ?
                    ACTION_SERADUS_SUPPORT : ACTION_KARGAN_SUPPORT);
            _supportEvents.ScheduleEvent(EVENT_ADVENTURER_SUPPORT, 25s);
        }
        npc_dark_portal_siege_defender::UpdateAI(diff);
    }

private:
    EventMap _supportEvents;
    bool _active = false;
};

class npc_dark_portal_siege_champion : public CreatureScript
{
public:
    npc_dark_portal_siege_champion() : CreatureScript("npc_dark_portal_siege_champion") { }

    CreatureAI* GetAI(Creature* creature) const override
    {
        return new dark_portal_championAI(creature);
    }

    bool OnGossipHello(Player* player, Creature* creature) override
    {
        ClearGossipMenuFor(player);
        Group* group = player->GetGroup();
        bool const authorized = group && (group->IsLeader(player->GetGUID()) || group->IsAssistant(player->GetGUID()));
        if (InstanceScript* script = creature->GetInstanceScript())
            if (authorized && player->IsAlive() && script->GetData(DATA_CHAMPION_AVAILABLE) &&
                !creature->AI()->GetData(DATA_CHAMPION_ACTIVE))
                AddGossipItemFor(player, GOSSIP_ICON_CHAT,
                    "Stand with us for this assault. We accept your aid and forfeit hard mode.",
                    GOSSIP_SENDER_MAIN, GOSSIP_CALL_CHAMPION,
                    "Call this adventurer for this assault? This spends their aid and permanently forfeits hard mode.",
                    0, false);
        AddGossipItemFor(player, GOSSIP_ICON_CHAT, "Remain in reserve. We will hold for now.",
            GOSSIP_SENDER_MAIN, GOSSIP_DECLINE);
        SendGossipMenuFor(player, BaseEntry(creature->GetEntry()), creature->GetGUID());
        return true;
    }

    bool OnGossipSelect(Player* player, Creature* creature, uint32 sender, uint32 action) override
    {
        ClearGossipMenuFor(player);
        CloseGossipMenuFor(player);
        // Combat is deliberately allowed: these champions are requested during the assault.
        if (sender == GOSSIP_SENDER_MAIN && action == GOSSIP_CALL_CHAMPION &&
            IsSiegeMap(creature->GetMapId()) && IsChampion(creature->GetEntry()))
            if (InstanceScript* script = creature->GetInstanceScript())
                script->SetGuidData(BaseEntry(creature->GetEntry()) == NPC_VINDICATOR_SERADUS ?
                    DATA_CALL_SERADUS : DATA_CALL_KARGAN, player->GetGUID());
        return true;
    }
};

struct npc_dark_portal_siege_portal : ScriptedAI
{
    explicit npc_dark_portal_siege_portal(Creature* creature) : ScriptedAI(creature)
    {
        me->SetReactState(REACT_PASSIVE);
        me->SetRegeneratingHealth(false);
    }

    void AttackStart(Unit* /*victim*/) override { }
    void MoveInLineOfSight(Unit* /*who*/) override { }
    void UpdateAI(uint32 /*diff*/) override { }
};

struct npc_dark_portal_siege_garrison : npc_dark_portal_siege_ally
{
    explicit npc_dark_portal_siege_garrison(Creature* creature) : npc_dark_portal_siege_ally(creature)
    {
        me->SetReactState(REACT_DEFENSIVE);
        me->SetRegeneratingHealth(false);
        me->SetRespawnTime(7 * DAY);
    }

    uint32 GarrisonFirst() const
    {
        return me->GetMapId() == VanguardMapId ? VanguardGarrisonFirst : GarrisonSpawnFirst;
    }

    void Reset() override
    {
        events.Reset();
        ReadyForBattle();
        me->SetRegeneratingHealth(false);
        uint32 const spawn = me->GetSpawnId();
        if (spawn >= GarrisonFirst() && spawn < GarrisonFirst() + GarrisonSpawnCount)
            if (InstanceScript* script = me->GetInstanceScript())
            {
                if (script->GetBossState(DATA_PIT_COMMANDER) == DONE)
                    DoAction(ACTION_RESTORE_GARRISON);
                else if (script->GetData(DATA_GARRISON_DEAD_BASE + spawn - GarrisonFirst()))
                    me->DespawnOrUnsummon(1ms, 7 * 24h);
            }
    }

    void ApplyAmbientPose()
    {
        InstanceScript* script = me->GetInstanceScript();
        uint32 const spawn = me->GetSpawnId();
        if (!me->IsAlive() || !script || script->GetBossState(DATA_PIT_COMMANDER) != DONE ||
            spawn < GarrisonFirst() || spawn >= GarrisonFirst() + GarrisonSpawnCount)
            return;

        // Preserve the original ambient migration's per-spawn worker, guard and wounded poses.
        uint32 const slot = spawn - GarrisonFirst();
        UnitStandStateType stand = UNIT_STAND_STATE_STAND;
        Emote emote = EMOTE_ONESHOT_NONE;
        if (slot >= 10 && slot <= 17)
            emote = EMOTE_STATE_READY1H;
        else if (slot == 22)
            emote = EMOTE_STATE_WORK;
        else if (slot == 23 || slot == 24 || slot == 25 || slot == 27)
            emote = EMOTE_STATE_USE_STANDING;
        else if (slot == 30 || slot == 31)
            stand = UNIT_STAND_STATE_SIT;
        else if (slot == 32)
            stand = UNIT_STAND_STATE_DEAD;
        else if (slot == 33)
            stand = UNIT_STAND_STATE_SLEEP;

        me->SetStandState(stand);
        me->SetSheath(slot < 6 ? SHEATH_STATE_RANGED : SHEATH_STATE_MELEE);
        me->SetEmoteState(emote);
        if (CreatureData const* data = me->GetCreatureData())
            me->SetFacingTo(data->orientation);
    }

    void DoAction(int32 action) override
    {
        if (action == ACTION_HOLD_FORMATION || action == ACTION_READY_DEFENDER)
        {
            npc_dark_portal_siege_ally::DoAction(action);
            return;
        }
        InstanceScript* script = me->GetInstanceScript();
        CreatureData const* data = me->GetCreatureData();
        if (action != ACTION_RESTORE_GARRISON || !me->IsAlive() || !script || !data ||
            script->GetBossState(DATA_PIT_COMMANDER) != DONE)
            return;

        events.Reset();
        ReadyForBattle();
        me->CombatStop(true);
        if (IsEngaged())
            EngagementOver();
        me->GetMotionMaster()->Clear(false);
        me->ClearUnitState(UNIT_STATE_EVADE);
        me->StopMoving();
        me->SetReactState(REACT_PASSIVE);
        me->SetStandState(UNIT_STAND_STATE_STAND);
        me->ClearEmoteState();
        Position const home = { data->posX, data->posY, data->posZ, data->orientation };
        me->SetHomePosition(home);
        me->SetWalk(true);
        if (me->IsWithinDist3d(home.GetPositionX(), home.GetPositionY(), home.GetPositionZ(), 1.0f))
        {
            me->GetMotionMaster()->MoveIdle();
            ApplyAmbientPose();
        }
        else
            me->GetMotionMaster()->MovePoint(POINT_AMBIENT, home);
    }

    void MovementInform(uint32 type, uint32 id) override
    {
        npc_dark_portal_siege_ally::MovementInform(type, id);
        if (type == POINT_MOTION_TYPE && id == POINT_AMBIENT)
            ApplyAmbientPose();
    }

    void JustReachedHome() override
    {
        ApplyAmbientPose();
    }

    void MoveInLineOfSight(Unit* who) override
    {
        if (who && IsEnemy(who->GetEntry()))
            ScriptedAI::MoveInLineOfSight(who);
    }

    void JustEngagedWith(Unit* /*who*/) override
    {
        events.RescheduleEvent(EVENT_PRIMARY_SPELL, 2s);
        if (IsMage())
            events.RescheduleEvent(EVENT_FIRE_WARD, 1s);
    }

    bool IsMage() const
    {
        uint32 const entry = BaseEntry(me->GetEntry());
        return entry == NPC_GARRISON_ALLIANCE_MAGE || entry == NPC_GARRISON_HORDE_MAGE;
    }

    bool IsMedic() const
    {
        return BaseEntry(me->GetEntry()) == NPC_GARRISON_MEDIC || BaseEntry(me->GetEntry()) == NPC_GARRISON_CLERIC;
    }

    void AttackStart(Unit* victim) override
    {
        ReadyForBattle();
        if (IsMage() || IsMedic() || BaseEntry(me->GetEntry()) == NPC_GARRISON_ARCHER ||
            BaseEntry(me->GetEntry()) == NPC_GARRISON_AXE_THROWER)
            AttackStartCaster(victim, 25.0f);
        else
            ScriptedAI::AttackStart(victim);
    }

    void UpdateAI(uint32 diff) override
    {
        RestoreLivingPose();
        scheduler.Update(diff);
        if (!UpdateVictim())
            return;
        events.Update(diff);
        if (me->HasUnitState(UNIT_STATE_CASTING))
            return;
        uint32 const event = events.ExecuteEvent();
        if (event == EVENT_PRIMARY_SPELL)
        {
            uint32 const entry = BaseEntry(me->GetEntry());
            if (IsMage())
                DoCastVictim(SiegeSpell(me, SPELL_FIREBALL));
            else if (entry == NPC_GARRISON_ARCHER || entry == NPC_GARRISON_AXE_THROWER)
                DoCastVictim(SiegeSpell(me, entry == NPC_GARRISON_ARCHER ? SPELL_SHOOT : SPELL_THROW));
            else if (IsMedic())
            {
                if (Unit* wounded = DoSelectLowestHpFriendly(40.0f, 500))
                {
                    if (!IsChampion(wounded->GetEntry()))
                        DoCast(wounded, SiegeSpell(me, SPELL_FLASH_HEAL));
                }
            }
            events.ScheduleEvent(EVENT_PRIMARY_SPELL, IsMedic() ? 6s : 4s);
        }
        else if (event == EVENT_FIRE_WARD)
        {
            DoCastSelf(SiegeSpell(me, SPELL_FIRE_WARD));
            events.ScheduleEvent(EVENT_FIRE_WARD, 35s);
        }
        DoMeleeAttackIfReady();
    }
};

struct boss_dark_portal_siege : ScriptedAI
{
    explicit boss_dark_portal_siege(Creature* creature) : ScriptedAI(creature)
    {
        me->SetRegeneratingHealth(false);
        ApplyEnemyImmunities(me);
    }

    uint32 GetData(uint32 type) const override
    {
        if (type == DATA_INFERNUS_HEAT)
            return _heat;
        if (type == DATA_GM_DEFEAT)
            return _gmDefeat;
        return type == DATA_RAID_PARTICIPATED && _raidParticipated;
    }

    void DoAction(int32 action) override
    {
        if (action == ACTION_CLEAR_SIEGE_MECHANICS)
        {
            ClearMechanics();
            return;
        }
        if (action == ACTION_COMMAND_FAILURE && BaseEntry(me->GetEntry()) == NPC_WRATH_LORD && me->IsAlive())
        {
            _pressure = std::min(_pressure + 1, 4u);
            return;
        }
        if (action == ACTION_DISRUPT_COMMAND_ORDERS && BaseEntry(me->GetEntry()) == NPC_WRATH_LORD && me->IsAlive())
        {
            _ordersDisrupted = true;
            RewardObjective();
            return;
        }
        if (action != ACTION_COOL_INFERNUS || BaseEntry(me->GetEntry()) != NPC_INFERNUS || !me->IsAlive())
            return;
        _heat = _heat > 3 ? _heat - 3 : 1;
        if (Aura* heat = me->GetAura(SPELL_INFERNUS_HEAT))
            heat->SetStackAmount(uint8(_heat));
    }

    void DamageTaken(Unit* attacker, uint32& damage, DamageEffectType damageType,
        SpellSchoolMask school) override
    {
        ScriptedAI::DamageTaken(attacker, damage, damageType, school);
        if (InstanceScript* script = me->GetInstanceScript())
            if (script->GetData(DATA_DEFENSE_FAILED))
            {
                damage = 0;
                return;
            }

        if (damage && attacker && attacker->IsInMap(me) &&
            (attacker->GetCharmerOrOwnerPlayerOrPlayerItself() || attacker->IsNPCBotOrPet()))
            _raidParticipated = true;

        if (_exposed)
            damage = uint32(std::min<uint64>(uint64(damage) * 125 / 100, UINT32_MAX));

        if (attacker && attacker->IsCreature() &&
            (IsDefender(attacker->GetEntry()) || IsGarrison(attacker->GetEntry()) ||
                IsChampion(attacker->GetEntry())) && attacker->IsInMap(me))
            me->LowerPlayerDamageReq(std::min(damage, me->GetHealth()), false);
    }

    void DamageDealt(Unit* /*victim*/, uint32& damage, DamageEffectType /*type*/,
        SpellSchoolMask /*school*/) override
    {
        damage = uint32(std::min<uint64>(uint64(damage) * (100 + 15 * _pressure) / 100, UINT32_MAX));
    }

    void ClearMechanics()
    {
        scheduler.CancelAll();
        _warnings.Clear(*me);
        EncounterTelegraph::DespawnTelegraph(*me, _objectiveWarning);
        _objectiveWarning.Clear();
        _objectivePlayer.Clear();
        _objectiveActive = false;
        events.Reset();
    }

    void Reset() override
    {
        ClearMechanics();
        me->SetRegeneratingHealth(false);
        _raidParticipated = false;
        _gmDefeat = false;
        _heat = 1;
        _ordersDisrupted = false;
        _pressure = 0;
        _exposed = false;
        if (BaseEntry(me->GetEntry()) == NPC_WRATH_LORD)
            if (InstanceScript* script = me->GetInstanceScript())
                script->DoAction(ACTION_CLEAR_COMMAND_ORDERS);
        me->RemoveAurasDueToSpell(SPELL_INFERNUS_HEAT);
    }

    void JustDied(Unit* killer) override
    {
        ClearMechanics();
        if (BaseEntry(me->GetEntry()) == NPC_WRATH_LORD)
            if (InstanceScript* script = me->GetInstanceScript())
                script->DoAction(ACTION_CLEAR_COMMAND_ORDERS);
        // .die can bypass DamageTaken. Only an authorized GM kill may bypass participation for testing.
        if (killer)
            if (Player* player = killer->ToPlayer())
                _gmDefeat = player->GetSession()->HasPermission(rbac::RBAC_PERM_COMMAND_DIE);
    }

    void JustEngagedWith(Unit* /*who*/) override
    {
        me->SetCombatPulseDelay(5);
        DoZoneInCombat(me, 180.0f);
        events.ScheduleEvent(EVENT_PRIMARY_SPELL, 5s);
        events.ScheduleEvent(EVENT_SECONDARY_SPELL, 12s);
        events.ScheduleEvent(EVENT_ENRAGE, 8min);
        events.ScheduleEvent(EVENT_BOMBARDMENT, 6s);
        if (BaseEntry(me->GetEntry()) == NPC_WRATH_LORD)
            if (InstanceScript* script = me->GetInstanceScript())
                script->DoAction(ACTION_START_COMMAND_ORDERS);
        if (BaseEntry(me->GetEntry()) == NPC_INFERNUS)
        {
            DoCastSelf(SPELL_INFERNUS_HEAT, true);
            events.ScheduleEvent(EVENT_INFERNUS_HEAT, 15s);
            events.ScheduleEvent(EVENT_INFERNUS_PULSE, 3s);
            me->Yell("I will burn the strength from your bones!", LANG_UNIVERSAL);
        }
        if (BaseEntry(me->GetEntry()) != NPC_WRATH_LORD)
        {
            events.ScheduleEvent(EVENT_REINFORCEMENTS, 30s);
            events.ScheduleEvent(EVENT_PLAYER_OBJECTIVE, 10s);
        }
    }

    void EnterEvadeMode(EvadeReason why = EVADE_REASON_OTHER) override
    {
        if (ReacquireEnemyTarget(me, why, 180.0f))
            return;
        ClearMechanics();
        if (InstanceScript* script = me->GetInstanceScript())
            script->DoAction(ACTION_RESET_ASSAULT);
    }

    void UpdateAI(uint32 diff) override
    {
        scheduler.Update(diff);
        if (!UpdateVictim())
            return;

        // Collision is authoritative for movement; this catches teleports or knockback escape.
        if (!IsInsideBattlefield(me->GetPosition()))
        {
            EnterEvadeMode(EVADE_REASON_BOUNDARY);
            return;
        }
        events.Update(diff);

        while (uint32 const event = events.ExecuteEvent())
        {
            switch (event)
            {
                case EVENT_BOMBARDMENT:
                    Bombardment();
                    events.ScheduleEvent(EVENT_BOMBARDMENT, me->HealthBelowPct(30) ? 15s : 22s);
                    break;
                case EVENT_PLAYER_OBJECTIVE:
                    StartPlayerObjective();
                    break;
                case EVENT_OBJECTIVE_CHECK:
                    CheckPlayerObjective();
                    break;
                case EVENT_OBJECTIVE_FEEDBACK:
                    ShowPlayerObjectiveFeedback();
                    break;
                case EVENT_OBJECTIVE_COMPLETE:
                    if (Player* player = ObjectAccessor::FindPlayer(_objectivePlayer))
                        if (IsPlayerInObjective(player))
                            FinishPlayerObjective(true);
                    break;
                case EVENT_OBJECTIVE_EXPIRE:
                    FinishPlayerObjective(false);
                    break;
                case EVENT_EXPOSURE_END:
                    _exposed = false;
                    break;
                case EVENT_INFERNUS_HEAT:
                    _heat = std::min(_heat + 1, 30u);
                    if (Aura* heat = me->GetAura(SPELL_INFERNUS_HEAT))
                        heat->SetStackAmount(uint8(_heat));
                    events.ScheduleEvent(EVENT_INFERNUS_HEAT, 15s);
                    break;
                case EVENT_INFERNUS_PULSE:
                    if (InstanceScript* script = me->GetInstanceScript())
                        script->DoAction(ACTION_INFERNUS_PULSE);
                    events.ScheduleEvent(EVENT_INFERNUS_PULSE, 3s);
                    break;
                case EVENT_PRIMARY_SPELL:
                    if (me->HasUnitState(UNIT_STATE_CASTING))
                    {
                        events.ScheduleEvent(EVENT_PRIMARY_SPELL, 500ms);
                        break;
                    }
                    if (_ordersDisrupted)
                        _ordersDisrupted = false;
                    else
                        DoCastVictim(SiegeSpell(me, BaseEntry(me->GetEntry()) == NPC_INFERNUS ?
                            SPELL_WAR_STOMP : SPELL_CLEAVE));
                    events.ScheduleEvent(EVENT_PRIMARY_SPELL, 8s);
                    break;
                case EVENT_SECONDARY_SPELL:
                    if (me->HasUnitState(UNIT_STATE_CASTING))
                    {
                        events.ScheduleEvent(EVENT_SECONDARY_SPELL, 500ms);
                        break;
                    }
                    if (BaseEntry(me->GetEntry()) == NPC_WRATH_LORD)
                    {
                        if (_ordersDisrupted)
                            _ordersDisrupted = false;
                        else
                            DoCastVictim(SiegeSpell(me, SPELL_REND));
                    }
                    else if (BaseEntry(me->GetEntry()) != NPC_INFERNUS)
                        if (Unit* target = SelectTarget(SelectTargetMethod::Random, 0, 100.0f))
                            DoCast(target, SiegeSpell(me, SPELL_RAIN_OF_FIRE));
                    events.ScheduleEvent(EVENT_SECONDARY_SPELL, 18s);
                    break;
                case EVENT_REINFORCEMENTS:
                    if (InstanceScript* script = me->GetInstanceScript())
                        script->DoAction(ACTION_REINFORCEMENTS);
                    events.ScheduleEvent(EVENT_REINFORCEMENTS, 40s);
                    break;
                case EVENT_ENRAGE:
                    DoCastSelf(SPELL_BERSERK);
                    break;
                default:
                    break;
            }
        }
        DoMeleeAttackIfReady();
    }

private:
    bool MechanicsActive() const
    {
        InstanceScript* script = me->GetInstanceScript();
        return me->IsAlive() && script && script->IsEncounterInProgress() &&
            !script->GetData(DATA_DEFENSE_FAILED);
    }

    std::vector<ObjectGuid> Targets() const
    {
        std::unordered_set<ObjectGuid> seen;
        std::vector<ObjectGuid> targets;
        auto append = [this, &seen, &targets](Unit* unit)
        {
            if (unit && unit->IsInWorld() && unit->FindMap() == me->FindMap() && unit->IsAlive() &&
                !unit->HasSpiritOfRedemptionAura() && me->InSamePhase(unit) &&
                me->IsWithinDistInMap(unit, 180.0f) && IsInsideBattlefield(*unit) &&
                !(unit->IsPlayer() && unit->ToPlayer()->IsGameMaster()) && seen.insert(unit->GetGUID()).second)
                targets.push_back(unit->GetGUID());
        };
        for (auto const& ref : me->GetMap()->GetPlayers())
            if (Player* player = ref.GetSource())
            {
                append(player);
                if (!player->IsGameMaster() && player->HaveBot())
                    for (auto const& [guid, bot] : *player->GetBotMgr()->GetBotMap())
                        append(bot);
            }
        std::list<Creature*> defenders;
        for (uint32 entry = NPC_ALLIANCE_INFANTRY; entry <= NPC_GARRISON_COMBAT_LAST; ++entry)
            me->GetCreatureListWithEntryInGrid(defenders, EntryForMap(me->GetMapId(), entry), 180.0f);
        for (uint32 entry : { NPC_VINDICATOR_SERADUS, NPC_WARLORD_KARGAN })
            me->GetCreatureListWithEntryInGrid(defenders, EntryForMap(me->GetMapId(), entry), 180.0f);
        for (Creature* defender : defenders)
            append(defender);
        return targets;
    }

    void Explode(Position const& position)
    {
        if (!MechanicsActive())
            return;
        bool const shadow = BaseEntry(me->GetEntry()) == NPC_PIT_COMMANDER;
        me->CastSpell(position.GetPositionX(), position.GetPositionY(), position.GetPositionZ(),
            shadow ? SPELL_VOID_EXPLOSION_VISUAL : SPELL_FEL_EXPLOSION_VISUAL, true);
        auto const* circle = EncounterTelegraph::GetDefinition(EncounterTelegraph::Geometry::Circle,
            EncounterTelegraph::Purpose::Danger, shadow ? EncounterTelegraph::Theme::Void :
                EncounterTelegraph::Theme::Fel);
        if (!circle)
            return;
        for (ObjectGuid guid : Targets())
            if (Unit* target = ObjectAccessor::GetUnit(*me, guid))
                if (std::abs(target->GetPositionZ() - position.GetPositionZ()) <= 4.0f &&
                    EncounterTelegraph::ContainsPoint2D(position, *target, *circle, 6.0f))
                {
                    bool const soldier = IsDefender(target->GetEntry()) || IsGarrison(target->GetEntry());
                    bool const vanguard = me->GetMapId() == VanguardMapId;
                    uint32 const spell = shadow ?
                        (vanguard ? (soldier ? SPELL_VANGUARD_ENEMY_SHADOW_SOLDIER :
                            SPELL_VANGUARD_ENEMY_SHADOW_IMPACT) :
                            (soldier ? SPELL_LEGION_SHADOW_SOLDIER : SPELL_LEGION_SHADOW_IMPACT)) :
                        (vanguard ? (soldier ? SPELL_VANGUARD_ENEMY_FEL_SOLDIER :
                            SPELL_VANGUARD_ENEMY_FEL_IMPACT) :
                            (soldier ? SPELL_LEGION_FEL_SOLDIER : SPELL_LEGION_FEL_IMPACT));
                    me->CastSpell(target, spell, true);
                }
    }

    void Bombardment()
    {
        if (!MechanicsActive())
            return;
        std::vector<ObjectGuid> targets = Targets();
        // At least one circle follows a human's last position: bait it away from the defender line.
        std::stable_partition(targets.begin(), targets.end(), [](ObjectGuid guid) { return guid.IsPlayer(); });
        uint32 count = 0;
        std::vector<Position> impacts;
        for (ObjectGuid guid : targets)
        {
            Unit* target = ObjectAccessor::GetUnit(*me, guid);
            if (!target || (_objectiveActive && target->GetExactDist2d(&_objectivePosition) < 12.0f))
                continue;
            Position const position = target->GetPosition();
            if (std::any_of(impacts.begin(), impacts.end(), [&position](Position const& previous)
                {
                    return previous.GetExactDist2d(&position) < 8.0f;
                }))
                continue;
            bool const shadow = BaseEntry(me->GetEntry()) == NPC_PIT_COMMANDER;
            uint32 const delay = 5000 + (shadow ? count * 1000 : 0);
            ObjectGuid const warning = _warnings.Spawn(*me, position, EncounterTelegraph::Geometry::Circle,
                EncounterTelegraph::Purpose::Danger, shadow ? EncounterTelegraph::Theme::Void :
                    EncounterTelegraph::Theme::Fel, 6.0f, delay + 250);
            if (!warning)
                continue; // Missing visuals must never cause invisible damage.
            impacts.push_back(position);
            scheduler.Schedule(Milliseconds(delay), [this, position, warning](TaskContext)
            {
                EncounterTelegraph::DespawnTelegraph(*me, warning);
                Explode(position);
            });
            if (++count >= (me->GetMapId() == VanguardMapId ?
                (me->HealthBelowPct(30) ? 2u : 1u) : (me->HealthBelowPct(30) ? 3u : 2u)))
                break;
        }
    }

    void RewardObjective()
    {
        _pressure = _pressure ? _pressure - 1 : 0;
        _exposed = true;
        events.RescheduleEvent(EVENT_EXPOSURE_END, 10s);
    }

    void StartPlayerObjective()
    {
        if (!MechanicsActive() || _objectiveActive)
            return;
        if (!FindObjectivePosition(*me, _objectivePosition))
        {
            events.ScheduleEvent(EVENT_PLAYER_OBJECTIVE, 3s);
            return;
        }
        bool const cooling = BaseEntry(me->GetEntry()) == NPC_INFERNUS;
        _objectiveWarning = EncounterTelegraph::SpawnTelegraph(*me, _objectivePosition,
            EncounterTelegraph::Geometry::Circle, EncounterTelegraph::Purpose::Soak,
            cooling ? EncounterTelegraph::Theme::Frost : EncounterTelegraph::Theme::Void, 4.5f, 16000);
        if (!_objectiveWarning)
        {
            events.ScheduleEvent(EVENT_PLAYER_OBJECTIVE, 3s);
            return;
        }
        _objectiveActive = true;
        _objectivePlayer.Clear();
        events.ScheduleEvent(EVENT_OBJECTIVE_CHECK, 250ms);
        events.ScheduleEvent(EVENT_OBJECTIVE_EXPIRE, 16s);
        me->TextEmote(cooling ?
            "The vents of Infernus' furnace open!" : "An unstable breach tears through Vorath's barrier!",
            nullptr, true);
    }

    bool IsPlayerInObjective(Player const* player) const
    {
        Unit const* body = GetSiegePlayerBody(player);
        return _objectiveActive && IsActiveSiegePlayer(player, *me) &&
            body && body->GetExactDist2d(&_objectivePosition) <= 4.5f &&
            std::abs(body->GetPositionZ() - _objectivePosition.GetPositionZ()) <= 4.0f;
    }

    void CheckPlayerObjective()
    {
        if (!_objectiveActive || !MechanicsActive())
            return;
        if (!IsPlayerInObjective(ObjectAccessor::FindPlayer(_objectivePlayer)))
        {
            _objectivePlayer.Clear();
            events.CancelEvent(EVENT_OBJECTIVE_COMPLETE);
            events.CancelEvent(EVENT_OBJECTIVE_FEEDBACK);
            for (auto const& ref : me->GetMap()->GetPlayers())
                if (IsPlayerInObjective(ref.GetSource()))
                {
                    _objectivePlayer = ref.GetSource()->GetGUID();
                    events.ScheduleEvent(EVENT_OBJECTIVE_COMPLETE, 3s);
                    ShowPlayerObjectiveFeedback();
                    break;
                }
        }
        events.ScheduleEvent(EVENT_OBJECTIVE_CHECK, 250ms);
    }

    void ShowPlayerObjectiveFeedback()
    {
        if (!_objectiveActive || !MechanicsActive())
            return;
        if (Player* player = ObjectAccessor::FindPlayer(_objectivePlayer))
            if (IsPlayerInObjective(player))
            {
                player->SendPlaySpellVisual(MendingActivationVisual);
                events.RescheduleEvent(EVENT_OBJECTIVE_FEEDBACK, 1s);
            }
    }

    void FinishPlayerObjective(bool success)
    {
        if (!_objectiveActive || !MechanicsActive())
            return;
        if (success)
            if (Player* player = ObjectAccessor::FindPlayer(_objectivePlayer))
                if (IsPlayerInObjective(player))
                    player->SendPlaySpellVisual(ObjectiveCompletionVisual);
        _objectiveActive = false;
        _objectivePlayer.Clear();
        EncounterTelegraph::DespawnTelegraph(*me, _objectiveWarning);
        _objectiveWarning.Clear();
        events.CancelEvent(EVENT_OBJECTIVE_CHECK);
        events.CancelEvent(EVENT_OBJECTIVE_COMPLETE);
        events.CancelEvent(EVENT_OBJECTIVE_FEEDBACK);
        events.CancelEvent(EVENT_OBJECTIVE_EXPIRE);
        bool const cooling = BaseEntry(me->GetEntry()) == NPC_INFERNUS;
        if (success)
        {
            RewardObjective();
            if (cooling)
                _heat = _heat > 5 ? _heat - 5 : 1;
            else
                events.RescheduleEvent(EVENT_REINFORCEMENTS, 35s);
            me->TextEmote(cooling ?
                "Infernus staggers as heat escapes his furnace!" : "Vorath's breach collapses!",
                nullptr, true);
        }
        else
        {
            _pressure = std::min(_pressure + 1, 4u);
            if (cooling)
                _heat = std::min(_heat + 3, 30u);
            else if (InstanceScript* script = me->GetInstanceScript())
                script->DoAction(ACTION_REINFORCEMENTS);
            me->TextEmote(cooling ?
                "The furnace roars with renewed fury!" : "Legion reinforcements surge through the breach!",
                nullptr, true);
        }
        if (cooling)
            if (Aura* heat = me->GetAura(SPELL_INFERNUS_HEAT))
                heat->SetStackAmount(uint8(_heat));
        events.ScheduleEvent(EVENT_PLAYER_OBJECTIVE, 22s);
    }

    EncounterTelegraph::Collection _warnings;
    Position _objectivePosition;
    ObjectGuid _objectiveWarning;
    ObjectGuid _objectivePlayer;
    uint32 _pressure = 0;
    uint32 _heat = 1;
    bool _objectiveActive = false;
    bool _exposed = false;
    bool _raidParticipated = false;
    bool _gmDefeat = false;
    bool _ordersDisrupted = false;
};

struct npc_dark_portal_siege_enemy : ScriptedAI
{
    explicit npc_dark_portal_siege_enemy(Creature* creature) : ScriptedAI(creature)
    {
        me->SetRegeneratingHealth(false);
        ApplyEnemyImmunities(me);
    }

    void Reset() override
    {
        events.Reset();
        me->SetRegeneratingHealth(false);
    }

    void JustEngagedWith(Unit* /*who*/) override
    {
        events.ScheduleEvent(EVENT_PRIMARY_SPELL, 2s);
        DoZoneInCombat(me, 160.0f);
    }

    void AttackStart(Unit* victim) override
    {
        uint32 const entry = BaseEntry(me->GetEntry());
        if (entry == NPC_DREADCALLER || entry == NPC_LEGION_FLAME_IMP || entry == NPC_LEGION_DOOMGUARD ||
            entry == NPC_LEGION_EREDAR)
            AttackStartCaster(victim, 25.0f);
        else
            ScriptedAI::AttackStart(victim);
    }

    void EnterEvadeMode(EvadeReason why = EVADE_REASON_OTHER) override
    {
        if (ReacquireEnemyTarget(me, why, 160.0f))
            return;
        if (InstanceScript* script = me->GetInstanceScript())
            script->DoAction(ACTION_RESET_ASSAULT);
    }

    void UpdateAI(uint32 diff) override
    {
        if (!UpdateVictim())
            return;
        events.Update(diff);
        if (me->HasUnitState(UNIT_STATE_CASTING))
            return;
        if (events.ExecuteEvent() == EVENT_PRIMARY_SPELL)
        {
            uint32 const entry = BaseEntry(me->GetEntry());
            bool const caster = entry == NPC_DREADCALLER || entry == NPC_LEGION_FLAME_IMP ||
                entry == NPC_LEGION_DOOMGUARD || entry == NPC_LEGION_EREDAR;
            uint32 const spell = entry == NPC_LEGION_FLAME_IMP ? SPELL_FIREBALL : caster ? SPELL_SHADOW_BOLT :
                entry == NPC_LEGION_NETHERHOUND ? SPELL_REND :
                entry == NPC_LEGION_SHIVAN ? SPELL_SHIVAN_SLASH : SPELL_CLEAVE;
            DoCastVictim(SiegeSpell(me, spell));
            events.ScheduleEvent(EVENT_PRIMARY_SPELL, caster ? 4s : 8s);
        }
        DoMeleeAttackIfReady();
    }
};

class item_dark_portal_medical_supplies : public ItemScript
{
public:
    item_dark_portal_medical_supplies() : ItemScript("item_dark_portal_medical_supplies") { }

    bool OnUse(Player* player, Item* item, SpellCastTargets const& /*targets*/) override
    {
        InstanceScript* script = player->GetInstanceScript();
        if (IsSiegeMap(player->GetMapId()) && script &&
            player->GetMap()->ToInstanceMap()->GetScriptId() == sObjectMgr->GetScriptId(
                player->GetMapId() == VanguardMapId ? "instance_dark_portal_vanguard" : "instance_dark_portal_siege"))
            static_cast<instance_dark_portal_siege::instance_dark_portal_siege_InstanceMapScript*>(script)->
                UseMedicalSupplies(player, item);
        else
        {
            ChatHandler(player->GetSession()).SendSysMessage(
                "These medical supplies can only be used in the Battle for the Dark Portal.");
            player->SendEquipError(EQUIP_ERR_CANT_DO_RIGHT_NOW, item, nullptr);
        }
        return true;
    }
};

class npc_dark_portal_siege_marshal : public CreatureScript
{
public:
    npc_dark_portal_siege_marshal() : CreatureScript("npc_dark_portal_siege_marshal") { }

    CreatureAI* GetAI(Creature* creature) const override
    {
        return new npc_dark_portal_siege_defender(creature);
    }

    bool OnGossipHello(Player* player, Creature* creature) override
    {
        ClearGossipMenuFor(player);
        Group* group = player->GetGroup();
        bool const leader = !group || group->IsLeader(player->GetGUID());
        if (IsSiegeMap(creature->GetMapId()))
        {
            if (InstanceScript* script = creature->GetInstanceScript())
                if (leader && !script->IsEncounterInProgress() &&
                    script->GetData(DATA_CURRENT_STAGE) < EncounterCount)
                {
                    if (script->GetData(DATA_RESTART_AVAILABLE))
                        AddGossipItemFor(player, GOSSIP_ICON_CHAT, "Reform the expedition. Restart all three assaults.",
                            GOSSIP_SENDER_MAIN, GOSSIP_RESTART_EXPEDITION,
                            "Restore defenders and supplies and return to Assault 1? "
                            "Defeated bosses give no more loot.",
                            0, false);
                    else
                        AddGossipItemFor(player, GOSSIP_ICON_CHAT, "We are ready. Begin the next assault.",
                            GOSSIP_SENDER_MAIN, GOSSIP_BEGIN_ASSAULT);
                    if (script->GetData(DATA_MEDICAL_SUPPLIES_ISSUED) &&
                        script->GetData(DATA_MEDICAL_SUPPLIES_REMAINING))
                        AddGossipItemFor(player, GOSSIP_ICON_CHAT, "Collect our remaining medical supplies.",
                            GOSSIP_SENDER_MAIN, GOSSIP_COLLECT_MEDICAL_SUPPLIES);
                }
            AddGossipItemFor(player, GOSSIP_ICON_CHAT, "Return me to Hellfire Peninsula.",
                GOSSIP_SENDER_MAIN, GOSSIP_LEAVE);
        }
        else if (!player->IsAlive())
        {
            if (player->HasPlayerFlag(PLAYER_FLAGS_GHOST) && player->HasCorpse() &&
                IsSiegeMap(player->GetCorpseLocation().GetMapId()))
                AddGossipItemFor(player, GOSSIP_ICON_CHAT, "Guide my spirit back to my companions.",
                    GOSSIP_SENDER_MAIN, player->GetCorpseLocation().GetMapId() == VanguardMapId ?
                        GOSSIP_ENTER_VANGUARD : GOSSIP_ENTER);
        }
        else if (leader || group->isRaidGroup())
        {
            AddGossipItemFor(player, GOSSIP_ICON_CHAT,
                "We are ready to defend the Dark Portal. (10 players, level 60)",
                GOSSIP_SENDER_MAIN, leader ? GOSSIP_FORM_VANGUARD : GOSSIP_ENTER_VANGUARD,
                "The expedition awaits on the other side. Are you ready to face the Legion?", 0, false);
            AddGossipItemFor(player, GOSSIP_ICON_CHAT,
                "We are ready to defend the Dark Portal. (25 players, level 70)",
                GOSSIP_SENDER_MAIN, leader ? GOSSIP_FORM_RAID : GOSSIP_ENTER,
                "The expedition awaits on the other side. Are you ready to face the Legion?", 0, false);
        }
        else
            ChatHandler(player->GetSession()).SendSysMessage("Ask your group leader to form a raid before entering.");

        // Keep an explicit choice even with addons that auto-select a lone gossip option.
        if (BaseEntry(creature->GetEntry()) == NPC_RIFTWARDEN && creature->GetMapId() == OutlandMapId)
            AddGossipItemFor(player, GOSSIP_ICON_CHAT, "I need more time, Vaelira.",
                GOSSIP_SENDER_MAIN, GOSSIP_DECLINE);

        SendGossipMenuFor(player, BaseEntry(creature->GetEntry()) == NPC_RIFTWARDEN ? NPC_RIFTWARDEN : GossipTextId,
            creature->GetGUID());
        return true;
    }

    bool OnGossipSelect(Player* player, Creature* creature, uint32 sender, uint32 action) override
    {
        ClearGossipMenuFor(player);
        CloseGossipMenuFor(player);
        if (action == GOSSIP_DECLINE)
            return true;

        if (sender != GOSSIP_SENDER_MAIN || player->IsInCombat() || player->IsInFlight() ||
            player->IsBeingTeleported())
            return true;

        InstanceScript* script = creature->GetInstanceScript();
        if (IsSiegeMap(creature->GetMapId()))
        {
            if (!player->IsAlive() || !script || script->IsEncounterInProgress())
            {
                ChatHandler(player->GetSession()).SendSysMessage("Finish the assault before using the rally point.");
                return true;
            }
            if (action == GOSSIP_BEGIN_ASSAULT && player->GetGroup() &&
                player->GetGroup()->IsLeader(player->GetGUID()))
                script->SetGuidData(DATA_BEGIN_ASSAULT, player->GetGUID());
            else if (action == GOSSIP_COLLECT_MEDICAL_SUPPLIES)
                script->SetGuidData(DATA_COLLECT_MEDICAL_SUPPLIES, player->GetGUID());
            else if (action == GOSSIP_RESTART_EXPEDITION && player->GetGroup() &&
                player->GetGroup()->IsLeader(player->GetGUID()))
                script->DoAction(ACTION_RESTART_EXPEDITION);
            else if (action == GOSSIP_LEAVE)
                player->TeleportTo(OutlandMapId, Exit.GetPositionX(), Exit.GetPositionY(),
                    Exit.GetPositionZ(), Exit.GetOrientation());
            return true;
        }

        if (BaseEntry(creature->GetEntry()) != NPC_RIFTWARDEN || creature->GetMapId() != OutlandMapId ||
            (action != GOSSIP_ENTER && action != GOSSIP_FORM_RAID && action != GOSSIP_ENTER_VANGUARD &&
                action != GOSSIP_FORM_VANGUARD))
            return true;
        bool const vanguard = action == GOSSIP_ENTER_VANGUARD || action == GOSSIP_FORM_VANGUARD;
        uint32 const mapId = vanguard ? VanguardMapId : MapId;
        uint32 const minimumLevel = vanguard ? VanguardMinimumLevel : MinimumLevel;
        uint32 const maximumPlayers = vanguard ? VanguardMaximumPlayers : MaximumPlayers;
        if (!player->IsAlive() && (!player->HasPlayerFlag(PLAYER_FLAGS_GHOST) ||
            !player->HasCorpse() || player->GetCorpseLocation().GetMapId() != mapId))
            return true;
        if (player->GetLevel() < minimumLevel)
        {
            ChatHandler(player->GetSession()).PSendSysMessage(
                "You must be level {} to join this battle.", minimumLevel);
            return true;
        }

        Group* group = player->GetGroup();
        if ((group && (group->isLFGGroup() || group->isBGGroup())) ||
            CountRaidMembersAndBots(player) > maximumPlayers)
        {
            ChatHandler(player->GetSession()).PSendSysMessage(
                "Your force may include no more than {} adventurers and their companions.", maximumPlayers);
            return true;
        }
        bool const formRaid = action == GOSSIP_FORM_RAID || action == GOSSIP_FORM_VANGUARD;
        if (formRaid)
        {
            if (group && !group->IsLeader(player->GetGUID()))
                return true;
            if (!group)
            {
                group = new Group();
                if (!group->Create(player))
                {
                    delete group;
                    return true;
                }
                sGroupMgr->AddGroup(group);
            }
            if (!group->isRaidGroup())
                group->ConvertToRaid();
        }
        if (!group || !group->isRaidGroup())
            return true;

        // Core checks preserve raid bindings and reject entry during combat.
        player->TeleportTo(mapId, Entrance.GetPositionX(), Entrance.GetPositionY(),
            Entrance.GetPositionZ(), Entrance.GetOrientation());
        return true;
    }
};

class npc_dark_portal_command_banner : public CreatureScript
{
public:
    npc_dark_portal_command_banner() : CreatureScript("npc_dark_portal_command_banner") { }

    struct bannerAI : ScriptedAI
    {
        explicit bannerAI(Creature* creature) : ScriptedAI(creature) { }

        void Reset() override
        {
            me->SetReactState(REACT_PASSIVE);
            me->SetImmuneToNPC(true);
            me->SetImmuneToPC(true);
            me->SetCombatMovement(false);
        }
    };

    CreatureAI* GetAI(Creature* creature) const override
    {
        return new bannerAI(creature);
    }

    bool OnGossipHello(Player* player, Creature* creature) override
    {
        CloseGossipMenuFor(player);
        // The native work cast must finish before the tracked banner can be torn down.
        if (IsSiegeMap(creature->GetMapId()) && BaseEntry(creature->GetEntry()) == NPC_FEL_COMMAND_BANNER)
            if (InstanceScript* script = creature->GetInstanceScript())
                if (script->GetGuidData(DATA_COMMAND_BANNER) == creature->GetGUID())
                    player->CastSpell(creature, SPELL_TEAR_DOWN_COMMAND_BANNER,
                        GetSiegePlayerBody(player) != player ?
                            TRIGGERED_IGNORE_CASTER_MOUNTED_OR_ON_VEHICLE : TRIGGERED_NONE);
        return true;
    }
};

class spell_dark_portal_tear_down_banner : public SpellScript
{
    PrepareSpellScript(spell_dark_portal_tear_down_banner);

    SpellCastResult CheckCast()
    {
        Player* player = GetCaster()->ToPlayer();
        Unit const* body = GetSiegePlayerBody(player);
        Creature* banner = GetExplTargetUnit() ? GetExplTargetUnit()->ToCreature() : nullptr;
        if (!player || !banner || !IsSiegeMap(banner->GetMapId()) ||
            BaseEntry(banner->GetEntry()) != NPC_FEL_COMMAND_BANNER || !banner->IsAlive() ||
            !IsActiveSiegePlayer(player, *banner))
            return SPELL_FAILED_BAD_TARGETS;
        InstanceScript* script = banner->GetInstanceScript();
        if (!script || !script->IsEncounterInProgress() ||
            script->GetGuidData(DATA_COMMAND_BANNER) != banner->GetGUID())
            return SPELL_FAILED_BAD_TARGETS;
        if (!body || !banner->IsWithinDistInMap(body, INTERACTION_DISTANCE))
            return SPELL_FAILED_OUT_OF_RANGE;
        if (!banner->IsWithinLOSInMap(body))
            return SPELL_FAILED_LINE_OF_SIGHT;
        return SPELL_CAST_OK;
    }

    void HandleHit(SpellEffIndex /*effect*/)
    {
        if (CheckCast() != SPELL_CAST_OK)
            return;
        if (InstanceScript* script = GetCaster()->GetInstanceScript())
            script->SetGuidData(DATA_DESTROY_COMMAND_BANNER, GetCaster()->GetGUID());
    }

    void Register() override
    {
        OnCheckCast += SpellCheckCastFn(spell_dark_portal_tear_down_banner::CheckCast);
        OnEffectHitTarget += SpellEffectFn(spell_dark_portal_tear_down_banner::HandleHit, EFFECT_0, SPELL_EFFECT_DUMMY);
    }
};

class go_dark_portal_siege_supplies : public GameObjectScript
{
public:
    go_dark_portal_siege_supplies() : GameObjectScript("go_dark_portal_siege_supplies") { }

    bool OnGossipHello(Player* player, GameObject* cache) override
    {
        ClearGossipMenuFor(player);
        if (InstanceScript* script = cache->GetInstanceScript())
        {
            ChatHandler(player->GetSession()).PSendSysMessage("Shared expedition supplies: {} of {} remaining.",
                script->GetData(DATA_SUPPLY_CHARGES), SupplyCharges);
            if (script->IsEncounterInProgress() && script->GetData(DATA_SUPPLY_CHARGES) &&
                !script->GetData(DATA_SUPPLY_COOLDOWN))
            {
                if (cache->GetEntry() == AidCacheEntry)
                    AddGossipItemFor(player, GOSSIP_ICON_CHAT, "Channel the beacon: protect defenders for 15 seconds.",
                        GOSSIP_SENDER_MAIN, GOSSIP_USE_WARD,
                        "Spend one shared charge? All living defenders take 40% less damage for 15 seconds.", 0, false);
                else if (cache->GetEntry() == MendingFocusEntry)
                    AddGossipItemFor(player, GOSSIP_ICON_CHAT, "Invoke the Lightwell: heal defenders over 12 seconds.",
                        GOSSIP_SENDER_MAIN, GOSSIP_USE_MENDING,
                        "Spend one shared charge? All living defenders recover 4% health every 2 seconds.", 0, false);
            }
            else
                ChatHandler(player->GetSession()).SendSysMessage(!script->IsEncounterInProgress() ?
                    "Supplies can only be deployed during an active assault." :
                    script->GetData(DATA_SUPPLY_CHARGES) ?
                    "The caches are recharging. Both caches share a 20-second cooldown." :
                    "The expedition has no supply charges remaining.");
        }
        AddGossipItemFor(player, GOSSIP_ICON_CHAT, "Save our supplies for later.", GOSSIP_SENDER_MAIN, GOSSIP_DECLINE);
        SendGossipMenuFor(player, AidCacheText, cache->GetGUID());
        return true;
    }

    bool OnGossipSelect(Player* player, GameObject* cache, uint32 sender, uint32 action) override
    {
        ClearGossipMenuFor(player);
        CloseGossipMenuFor(player);
        bool const validChoice = (cache->GetEntry() == AidCacheEntry && action == GOSSIP_USE_WARD) ||
            (cache->GetEntry() == MendingFocusEntry && action == GOSSIP_USE_MENDING);
        if (sender != GOSSIP_SENDER_MAIN || !validChoice || !IsSiegeMap(cache->GetMapId()) ||
            !player->IsAlive() || player->IsBeingTeleported() || player->IsInFlight() ||
            (action != GOSSIP_USE_WARD && action != GOSSIP_USE_MENDING))
            return true;
        // Match GameObject::Use. GO collision height is zero, so an origin LOS check can hit
        // the platform floor or the crate itself even when the player can open its menu.
        if (!cache->IsWithinDistInMap(player, cache->GetInteractionDistance()))
        {
            ChatHandler(player->GetSession()).SendSysMessage("Move closer to the support focus to channel its power.");
            return true;
        }
        if (InstanceScript* script = cache->GetInstanceScript())
            script->SetGuidData(action == GOSSIP_USE_WARD ? DATA_USE_WARD : DATA_USE_MENDING, player->GetGUID());
        return true;
    }
};

class go_dark_portal_siege_exit : public GameObjectScript
{
public:
    go_dark_portal_siege_exit() : GameObjectScript("go_dark_portal_siege_exit") { }

    bool OnGossipHello(Player* player, GameObject* portal) override
    {
        InstanceScript* script = portal->GetInstanceScript();
        if (!IsSiegeMap(portal->GetMapId()) || !script || !player->IsAlive() ||
            player->IsBeingTeleported() || player->IsInFlight())
            return true;
        if (player->IsInCombat() || script->IsEncounterInProgress())
        {
            ChatHandler(player->GetSession()).SendSysMessage("The passage will stabilize when the assault ends.");
            return true;
        }
        player->TeleportTo(OutlandMapId, Exit.GetPositionX(), Exit.GetPositionY(),
            Exit.GetPositionZ(), Exit.GetOrientation());
        return true;
    }
};

class player_dark_portal_siege_recovery : public PlayerScript
{
public:
    player_dark_portal_siege_recovery() : PlayerScript("player_dark_portal_siege_recovery",
        { PLAYERHOOK_ON_PLAYER_JUST_DIED }) { }

    void OnPlayerJustDied(Player* player) override
    {
        if (!IsSiegeMap(player->GetMapId()) || !player->IsInWorld() || !player->FindMap())
            return;
        InstanceScript* script = player->GetInstanceScript();
        // EasyRespawn owns release and resurrection. Preserve a total wipe before its entrance
        // recovery can make the five-second living-raid check miss that all players and bots died.
        if (script && script->IsEncounterInProgress() && !HasLivingSiegeRaid(*player->FindMap()))
            script->DoAction(ACTION_RESET_ASSAULT);
    }
};

// Item procs work for both players and NPCBots and remain available outside map 901.
class spell_dark_portal_chain_command : public AuraScript
{
    PrepareAuraScript(spell_dark_portal_chain_command);

    bool CheckProc(ProcEventInfo& eventInfo)
    {
        DamageInfo* damage = eventInfo.GetDamageInfo();
        return damage && damage->GetDamage() > 0;
    }

    void Register() override
    {
        DoCheckProc += AuraCheckProcFn(spell_dark_portal_chain_command::CheckProc);
    }
};

class spell_dark_portal_breach_heart : public AuraScript
{
    PrepareAuraScript(spell_dark_portal_breach_heart);

    bool Validate(SpellInfo const* /*spellInfo*/) override
    {
        return ValidateSpellInfo({ SPELL_BREACH_CHARGE, SPELL_BREACH_RELEASE });
    }

    bool CheckProc(ProcEventInfo& eventInfo)
    {
        DamageInfo* damage = eventInfo.GetDamageInfo();
        return damage && damage->GetDamage() > 0 && eventInfo.GetSpellInfo() &&
            eventInfo.GetSpellInfo()->Id != SPELL_BREACH_RELEASE &&
            (eventInfo.GetSchoolMask() & SPELL_SCHOOL_MASK_MAGIC) && eventInfo.GetActionTarget();
    }

    void HandleProc(AuraEffect const* aurEff, ProcEventInfo& eventInfo)
    {
        PreventDefaultAction();
        Unit* wearer = GetTarget();
        wearer->CastSpell(wearer, SPELL_BREACH_CHARGE, aurEff);
        Aura* charges = wearer->GetAura(SPELL_BREACH_CHARGE);
        if (!charges || charges->GetStackAmount() < 3)
            return;

        wearer->RemoveAurasDueToSpell(SPELL_BREACH_CHARGE);
        if (Unit* target = eventInfo.GetActionTarget(); target && target->IsAlive())
            wearer->CastSpell(target, SPELL_BREACH_RELEASE, aurEff);
    }

    void OnRemove(AuraEffect const* /*aurEff*/, AuraEffectHandleModes /*mode*/)
    {
        GetTarget()->RemoveAurasDueToSpell(SPELL_BREACH_CHARGE);
    }

    void Register() override
    {
        DoCheckProc += AuraCheckProcFn(spell_dark_portal_breach_heart::CheckProc);
        OnEffectProc += AuraEffectProcFn(spell_dark_portal_breach_heart::HandleProc,
            EFFECT_0, SPELL_AURA_PROC_TRIGGER_SPELL);
        AfterEffectRemove += AuraEffectRemoveFn(spell_dark_portal_breach_heart::OnRemove,
            EFFECT_0, SPELL_AURA_PROC_TRIGGER_SPELL, AURA_EFFECT_HANDLE_REAL);
    }
};

class spell_dark_portal_last_light : public AuraScript
{
    PrepareAuraScript(spell_dark_portal_last_light);

    bool Validate(SpellInfo const* /*spellInfo*/) override
    {
        return ValidateSpellInfo({ SPELL_EXPEDITION_LAST_LIGHT });
    }

    bool CheckProc(ProcEventInfo& eventInfo)
    {
        HealInfo* heal = eventInfo.GetHealInfo();
        Unit* target = heal ? heal->GetTarget() : nullptr;
        // Check after the effective heal: overhealing and allies already rescued above half
        // health must not consume the cooldown. NPCBots and expedition soldiers are eligible.
        return heal && heal->GetEffectiveHeal() > 0 && target && target->IsAlive() &&
            target->HealthBelowPct(50) && GetTarget()->IsFriendlyTo(target);
    }

    void HandleProc(AuraEffect const* aurEff, ProcEventInfo& eventInfo)
    {
        PreventDefaultAction();
        if (HealInfo* heal = eventInfo.GetHealInfo())
            GetTarget()->CastSpell(heal->GetTarget(), SPELL_EXPEDITION_LAST_LIGHT, aurEff);
    }

    void Register() override
    {
        DoCheckProc += AuraCheckProcFn(spell_dark_portal_last_light::CheckProc);
        OnEffectProc += AuraEffectProcFn(spell_dark_portal_last_light::HandleProc,
            EFFECT_0, SPELL_AURA_PROC_TRIGGER_SPELL);
    }
};

void AddSC_dark_portal_siege()
{
    new instance_dark_portal_siege();
    new instance_dark_portal_siege("instance_dark_portal_vanguard", VanguardMapId);
    new item_dark_portal_medical_supplies();
    new npc_dark_portal_siege_marshal();
    new npc_dark_portal_siege_champion();
    new player_dark_portal_siege_recovery();
    new go_dark_portal_siege_exit();
    new go_dark_portal_siege_supplies();
    new npc_dark_portal_command_banner();
    RegisterSpellScript(spell_dark_portal_tear_down_banner);
    RegisterSpellScript(spell_dark_portal_chain_command);
    RegisterSpellScript(spell_dark_portal_breach_heart);
    RegisterSpellScript(spell_dark_portal_last_light);
    RegisterCreatureAI(boss_dark_portal_siege);
    RegisterCreatureAI(npc_dark_portal_siege_enemy);
    RegisterCreatureAI(npc_dark_portal_siege_defender);
    RegisterCreatureAI(npc_dark_portal_siege_garrison);
    RegisterCreatureAI(npc_dark_portal_siege_portal);
}
