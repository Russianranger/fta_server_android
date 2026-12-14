#include "well_of_eternity_raid.h"
#include "bot_ai.h"
#include "botmgr.h"
#include "Chat.h"
#include "Creature.h"
#include "CreatureScript.h"
#include "GameObject.h"
#include "GameObjectScript.h"
#include "InstanceSaveMgr.h"
#include "InstanceScript.h"
#include "Log.h"
#include "Map.h"
#include "MotionMaster.h"
#include "MoveSplineInit.h"
#include "ObjectAccessor.h"
#include "Player.h"
#include "PlayerScript.h"
#include "ScriptedCreature.h"
#include "ScriptedGossip.h"
#include "ScriptMgr.h"
#include "SpellMgr.h"
#include "TemporarySummon.h"
#include "ThreatManager.h"

#include <algorithm>
#include <array>
#include <cmath>
#include <map>
#include <sstream>
#include <string>

using namespace FTAWell;

CreatureAI* CreateFTAWellCourtyardIllidanAI(Creature* creature);
CreatureAI* CreateFTAWellFinaleAllyAI(Creature* creature);
void AddSC_fta_well_of_eternity_courtyard();
void AddSC_fta_well_of_eternity_palace();

namespace
{
    constexpr uint32 CourtyardConduitSpawn = 9390101;
    constexpr uint32 PalaceConduitSpawn = 9390102;

    Position const Entrance = { 3238.55f, -4998.39f, 194.093f, 2.35619f };
    Position const IntroBoundary = { 3193.50f, -4942.63f, 189.52f };
    Position const Courtyard = { 3335.07f, -4891.54f, 181.16f, 5.28f };
    Position const Palace = { 3487.29f, -5194.99f, 229.949f, 4.79f };
    Position const PalaceConduit = { 3456.81f, -5240.0f, 230.57f, 0.0f };
    Position const Shore = { 3062.66f, -5561.66f, 18.125f, 6.05f };
    Position const Defense = { 3145.0f, -5570.0f, 18.1f, 5.8f };
    Position const SoulOverlook = { 3455.0f, -5250.0f, 256.0f, 0.0f };
    Position const SoulFallStart = { 3421.29f, -5467.88f, 64.59f, 0.0f };
    constexpr float SoulFallEndZ = -267.0f;
    // The portal visual is raised; Illidan uses the shore's supported navigation surface (Z 14.808).
    Position const OutroWellPosition = { 3314.0f, -5652.0f, 14.8f, 1.5708f };

    // The original shore escort stops beside the Well for the vial scene before approaching Mannoroth.
    std::array<Position, 4> const ShoreRoad = {{
        { 3200.72f, -5598.49f, 15.41f, 5.5f },
        { 3239.16f, -5638.94f, 14.21f, 5.5f },
        { 3260.0f, -5660.0f, 12.80f, 5.5f },
        { 3300.0f, -5700.0f, 15.70f, 5.5f }
    }};
    std::array<uint32, 3> const ShoreActors = {{ NPC_ILLIDAN_FINALE, NPC_TYRANDE, NPC_MALFURION }};
    std::array<Position, 3> const FinalePosts = {{
        { 3342.0f, -5728.0f, 17.0f, 5.9f },
        { 3311.5f, -5680.5f, 14.6f, 0.95f },
        { 3290.5f, -5672.5f, 15.8f, 5.5f }
    }};
    constexpr float ShoreWitnessRange = 220.0f;
    constexpr float FinaleWitnessRange = 125.0f;
    constexpr float ShoreTravelSpeed = 6.0f;
    constexpr uint32 ShoreVialRoadPoint = 2;

    enum WellSpells : uint32
    {
        // Private dummy channel with the native alchemy kit; no recipe, reagents, or created items.
        SPELL_WELL_WATER_CHANNEL = 939155,
        SPELL_WELL_WATER_SPLASH = 69657
    };

    enum AspectSpells : uint32
    {
        SPELL_ASPECT_RED_BEAM = 55824,
        SPELL_ASPECT_GREEN_BEAM = 55838,
        SPELL_ASPECT_BRONZE_BEAM = 55841,
        SPELL_SOUL_CORRUPTION_BEAM = 59661
    };

    enum StoryPoints : uint32
    {
        POINT_ASPECT_ARRIVAL = 1,
        POINT_ASPECT_DEPARTURE,
        POINT_OUTRO_SOUL,
        POINT_SHORE_ROAD,
        POINT_FINALE_POST,
        POINT_OUTRO_WELL
    };

    enum AspectSteps : uint32
    {
        STEP_ASPECT_PURIFY = 0,
        STEP_ASPECT_REBUFF = 1,
        STEP_NELTHARION_ARRIVAL = 2,
        STEP_OLD_GOD_WARNING = 7,
        STEP_NELTHARION_BANISH = 9
    };

    struct AspectMark
    {
        uint32 Entry;
        Position Location;
        uint32 Beam;
    };

    // Keep the flight scene in view from the palace's overlook, clear of the bridge and platform.
    std::array<AspectMark, 4> const AspectMarks =
    {{
        { NPC_ALEXSTRASZA, { 3470.0f, -5280.0f, 273.0f, 0.0f }, SPELL_ASPECT_RED_BEAM },
        { NPC_YSERA, { 3426.0f, -5263.0f, 276.0f, 0.0f }, SPELL_ASPECT_GREEN_BEAM },
        { NPC_SORIDORMI, { 3442.0f, -5227.0f, 277.0f, 0.0f }, SPELL_ASPECT_BRONZE_BEAM },
        { NPC_NELTHARION, { 3507.0f, -5278.0f, 282.0f, 0.0f }, SPELL_SOUL_CORRUPTION_BEAM }
    }};

    std::array<uint32, 6> const AspectActors = {{ NPC_DRAGON_SOUL, NPC_ALEXSTRASZA, NPC_YSERA,
        NPC_SORIDORMI, NPC_NELTHARION, NPC_OLD_GOD_VOICE }};
    std::array<Position, 3> const PortalPositions =
    {{
        { 3290.06f, -4990.85f, 181.157f, 0.15708f },
        { 3448.94f, -4883.71f, 181.128f, 2.79253f },
        { 3478.31f, -4851.18f, 193.777f, 1.20428f }
    }};

    enum StoryEvents : uint32
    {
        EVENT_INTRO_ILLIDAN = 1,
        EVENT_INTRO_PLAN,
        EVENT_PEROTHARN_READY,
        EVENT_DRAGON_SOUL_SCENE,
        EVENT_SHORE_WAVE,
        EVENT_SHORE_CHECK,
        EVENT_SHORE_DIALOGUE,
        EVENT_VIAL_DIALOGUE,
        EVENT_OUTRO_ONE,
        EVENT_AMBIENT_CHECK,
        EVENT_COURTYARD_START_CHECK,
        EVENT_SHORE_ADVANCE,
        EVENT_SHORE_MOVEMENT_TIMEOUT,
        EVENT_OUTRO_VIAL_CHECK,
        EVENT_OUTRO_VIAL_TIMEOUT
    };

    enum WatersSteps : uint32
    {
        STEP_WELL_CHANNEL = 2,
        STEP_WELL_DOUSE = 5
    };

    enum SunderingSteps : uint32
    {
        STEP_OUTRO_FILL_VIAL = 8,
        STEP_OUTRO_FINISH_VIAL = 9
    };

    struct SceneLine
    {
        uint32 Entry;
        uint8 Group;
        uint32 DelayMs;
    };

    std::array<SceneLine, 5> const EntranceScene =
    {{
        { NPC_NOZDORMU, 0, 11500 },
        { NPC_NOZDORMU, 1, 6800 },
        { NPC_NOZDORMU, 3, 12500 },
        { NPC_NOZDORMU, 4, 2800 },
        { NPC_ILLIDAN, 0, 8000 }
    }};

    // Delays include the measured English voice duration plus a short conversational pause.
    std::array<SceneLine, 7> const ShoreIntro =
    {{
        { NPC_ILLIDAN_FINALE, 0, 3000 },
        { NPC_MALFURION, 0, 6500 },
        { NPC_MALFURION, 1, 3500 },
        { NPC_ILLIDAN_FINALE, 1, 4500 },
        { NPC_TYRANDE, 0, 6500 },
        { NPC_TYRANDE, 1, 4000 },
        { NPC_ILLIDAN_FINALE, 2, 3000 }
    }};

    std::array<SceneLine, 10> const AspectsScene =
    {{
        { NPC_ALEXSTRASZA, 0, 8200 },
        { NPC_YSERA, 0, 2300 },
        { NPC_NELTHARION, 0, 8300 },
        { NPC_ALEXSTRASZA, 1, 8300 },
        { NPC_NELTHARION, 1, 3600 },
        { NPC_YSERA, 1, 5500 },
        { NPC_ALEXSTRASZA, 2, 3900 },
        { NPC_OLD_GOD_VOICE, 0, 12300 },
        { NPC_NELTHARION, 2, 9800 },
        { NPC_OLD_GOD_VOICE, 1, 7500 }
    }};

    std::array<SceneLine, 7> const WatersScene =
    {{
        { NPC_ILLIDAN_FINALE, 3, 7000 },
        { NPC_ILLIDAN_FINALE, 4, 4000 },
        { NPC_ILLIDAN_FINALE, 5, 4000 },
        { NPC_TYRANDE, 2, 5000 },
        { NPC_ILLIDAN_FINALE, 6, 3000 },
        { NPC_ILLIDAN_FINALE, 7, 2500 },
        { NPC_ILLIDAN_FINALE, 8, 14000 }
    }};

    std::array<SceneLine, 15> const SunderingScene =
    {{
        { NPC_TYRANDE, 13, 5500 },
        { NPC_MALFURION, 2, 3000 },
        { NPC_ILLIDAN_FINALE, 14, 2500 },
        { NPC_TYRANDE, 14, 2500 },
        { NPC_MALFURION, 3, 5000 },
        { NPC_TYRANDE, 15, 2500 },
        { NPC_MALFURION, 4, 4500 },
        { NPC_ILLIDAN_FINALE, 15, 4500 },
        { NPC_ILLIDAN_FINALE, 16, 30500 },
        { NPC_MALFURION, 5, 8500 },
        { NPC_ILLIDAN_FINALE, 17, 10000 },
        { NPC_MALFURION, 6, 2500 },
        { NPC_TYRANDE, 16, 13500 },
        { NPC_NOZDORMU, 2, 15000 },
        { NPC_CHROMIE, 0, 3500 }
    }};

    enum ActorActions : uint32
    {
        ACTION_INTRO = GOSSIP_ACTION_INFO_DEF + 1,
        ACTION_ENTRANCE,
        ACTION_COURTYARD,
        ACTION_PALACE,
        ACTION_SHORE,
        ACTION_DEFENSE,
        ACTION_EXIT
    };

    enum CourtyardActions : int32
    {
        ACTION_RESTART_COURTYARD = 3003
    };

    enum IllidanCrystalTexts : uint8
    {
        SAY_DESTROY_PORTAL_CRYSTAL = 9
    };

    enum PortalEvents : uint32
    {
        EVENT_PORTAL_WAVE = 1,
        EVENT_PORTAL_CHECK,
        EVENT_PORTAL_WARNING,
        EVENT_PORTAL_IMPACT
    };

    enum PortalGuids : int32
    {
        DATA_PORTAL_ASSAULT_LEADER = 1
    };

    enum TrashEvents : uint32
    {
        EVENT_TRASH_WARNING = 1,
        EVENT_TRASH_IMPACT,
        EVENT_TRASH_BOLT
    };

    constexpr float TrashHazardExtent = 6.0f;

    bool IsStoryActor(uint32 entry)
    {
        return entry == NPC_NOZDORMU || entry == NPC_ILLIDAN || entry == NPC_ILLIDAN_FINALE
            || entry == NPC_TYRANDE || entry == NPC_MALFURION || entry == NPC_CHROMIE
            || (entry >= NPC_DRAGON_SOUL && entry <= NPC_OLD_GOD_VOICE);
    }

    bool IsLocalScenePlayer(Player const* player, Creature const& witness, float range)
    {
        return player && player->IsInWorld() && !player->IsGameMaster() && !player->IsBeingTeleported()
            && player->FindMap() == witness.FindMap() && witness.InSamePhase(player)
            && player->GetExactDist2d(&witness) <= range
            && std::abs(player->GetPositionZ() - witness.GetPositionZ()) <= 25.0f;
    }

    bool IsTimewayUnlocked(GameObject const& go, InstanceScript const& instance)
    {
        if (go.GetSpawnId() == CourtyardConduitSpawn)
            return instance.GetBossState(BOSS_PEROTHARN) == DONE;
        if (go.GetSpawnId() == PalaceConduitSpawn || (go.GetEntry() == GO_TRANSIT_DEVICE
            && !go.GetSpawnId() && go.GetExactDist2d(&PalaceConduit) < 5.0f))
            return instance.GetBossState(BOSS_AZSHARA) == DONE;
        return true;
    }

    void BringGroup(Player* player, Position const& destination)
    {
        Map* map = player->FindMap();
        if (!map || !player->IsInWorld() || player->IsBeingTeleported())
            return;

        player->NearTeleportTo(destination.GetPositionX(), destination.GetPositionY(), destination.GetPositionZ(),
            destination.GetOrientation());
        if (player->HaveBot())
            for (auto const& [guid, bot] : *player->GetBotMgr()->GetBotMap())
            {
                // Owned bots remain in the roster while a map transfer temporarily detaches them.
                if (!bot || !bot->IsInWorld() || bot->FindMap() != map || !bot->IsAlive() || bot->IsInCombat())
                    continue;

                bot_ai* ai = bot->GetBotAI();
                if (!ai || ai->IsDuringTeleport())
                    continue;

                bot->NearTeleportTo(destination.GetPositionX(), destination.GetPositionY(),
                    destination.GetPositionZ(), destination.GetOrientation());
            }
    }
}

class player_fta_well_of_eternity_recovery : public PlayerScript
{
public:
    player_fta_well_of_eternity_recovery() : PlayerScript("player_fta_well_of_eternity_recovery",
        { PLAYERHOOK_ON_PLAYER_JUST_DIED }) { }

    void OnPlayerJustDied(Player* player) override
    {
        if (player->GetMapId() != MAP_ID || !player->IsInWorld() || !player->FindMap())
            return;
        InstanceScript* instance = player->GetInstanceScript();
        if (!instance)
            return;
        bool const finale = instance->GetBossState(BOSS_MANNOROTH) == IN_PROGRESS;
        bool const shore = instance->GetData(DATA_SHORE_DEFENSE) == IN_PROGRESS
            || (instance->GetData(DATA_SHORE_READY) && !instance->GetData(DATA_FINALE_READY));
        if (finale || shore)
        {
            Creature* witness = player->FindMap()->GetCreature(instance->GetGuidData(
                finale ? NPC_MANNOROTH : NPC_ILLIDAN_FINALE));
            float const range = finale ? FinaleWitnessRange : ShoreWitnessRange;
            if (!witness || !IsLocalScenePlayer(player, *witness, range))
                return;
            for (auto const& ref : player->FindMap()->GetPlayers())
                if (Player* survivor = ref.GetSource())
                    if (survivor->IsAlive() && IsLocalScenePlayer(survivor, *witness, range))
                        return;
            // Latch before EasyRespawn revives the last participant; allied actors and bots cannot cancel a wipe.
            instance->SetData(DATA_FINALE_WIPE, 1);
            return;
        }
        if (!instance->GetData(DATA_COURTYARD_ESCORT) || instance->GetBossState(BOSS_PEROTHARN) == DONE)
            return;
        for (auto const& ref : player->FindMap()->GetPlayers())
        {
            Player* survivor = ref.GetSource();
            if (survivor && survivor->IsInWorld() && survivor->FindMap() == player->FindMap()
                && survivor->IsAlive() && !survivor->IsGameMaster() && !survivor->IsBeingTeleported())
                return;
        }
        // Record a wipe before EasyRespawn can revive the last player between Illidan's pulses.
        // The module owns resurrection and entrance relocation; the instance owns escort cleanup.
        instance->SetData(DATA_COURTYARD_RESET, 1);
    }
};

class instance_fta_well_of_eternity : public InstanceMapScript
{
public:
    instance_fta_well_of_eternity() : InstanceMapScript(INSTANCE_SCRIPT, MAP_ID) { }

    struct instance_fta_well_of_eternity_InstanceMapScript : InstanceScript
    {
        explicit instance_fta_well_of_eternity_InstanceMapScript(Map* map) : InstanceScript(map)
        {
            SetHeaders("FTAW");
            SetBossNumber(BOSS_COUNT);
            _events.ScheduleEvent(EVENT_AMBIENT_CHECK, 3s);
            _events.ScheduleEvent(EVENT_COURTYARD_START_CHECK, 500ms);
        }

        Creature* Actor(uint32 entry) const
        {
            auto itr = _actors.find(entry);
            return itr == _actors.end() ? nullptr : instance->GetCreature(itr->second);
        }

        void Say(uint32 entry, uint8 group)
        {
            if (Creature* actor = Actor(entry))
                actor->AI()->Talk(group);
        }

        void Emote(uint32 entry, char const* text, bool raidWarning = true)
        {
            if (Creature* actor = Actor(entry))
                actor->TextEmote(text, nullptr, raidWarning);
        }

        template<std::size_t N>
        bool AdvanceScene(std::array<SceneLine, N> const& scene, uint32& step, uint32 event)
        {
            if (step >= scene.size())
                return false;
            SceneLine const& line = scene[step++];
            Say(line.Entry, line.Group);
            _events.ScheduleEvent(event, Milliseconds(line.DelayMs));
            return true;
        }

        void FinishOutroWalk(bool arrived)
        {
            if (!_outroVialWalking)
                return;

            _outroVialWalking = false;
            _events.CancelEvent(EVENT_OUTRO_VIAL_CHECK);
            _events.CancelEvent(EVENT_OUTRO_VIAL_TIMEOUT);
            if (Creature* illidan = Actor(NPC_ILLIDAN_FINALE))
            {
                illidan->GetMotionMaster()->Clear();
                if (arrived)
                {
                    illidan->SetFacingTo(OutroWellPosition.GetOrientation());
                    illidan->SetEmoteState(EMOTE_STATE_USE_STANDING);
                }
            }
            if (!arrived)
                LOG_WARN("scripts.wellofeternity", "Illidan could not reach the Well during the outro;"
                    " continuing the dialogue without the vial animation.");

            AdvanceScene(SunderingScene, _outroStep, EVENT_OUTRO_ONE);
        }

        void BeginOutroWalk()
        {
            _outroVialWalking = true;
            Creature* illidan = Actor(NPC_ILLIDAN_FINALE);
            if (!illidan || !illidan->IsAlive())
            {
                FinishOutroWalk(false);
                return;
            }

            illidan->SetEmoteState(EMOTE_STATE_NONE);
            illidan->GetMotionMaster()->MovePoint(POINT_OUTRO_WELL, OutroWellPosition, FORCED_MOVEMENT_WALK);
            _events.ScheduleEvent(EVENT_OUTRO_VIAL_CHECK, 500ms);
            _events.ScheduleEvent(EVENT_OUTRO_VIAL_TIMEOUT, 90s);
        }

        void CheckOutroWalk()
        {
            if (!_outroVialWalking)
                return;

            Creature* illidan = Actor(NPC_ILLIDAN_FINALE);
            if (!illidan || !illidan->IsAlive())
                FinishOutroWalk(false);
            else if (illidan->GetExactDist(&OutroWellPosition) <= 2.0f)
                FinishOutroWalk(true);
            else
                _events.ScheduleEvent(EVENT_OUTRO_VIAL_CHECK, 500ms);
        }

        ObjectGuid GetGuidData(uint32 type) const override
        {
            if (type < BOSS_COUNT)
                type = NPC_PEROTHARN + type;
            auto itr = _actors.find(type);
            return itr == _actors.end() ? InstanceScript::GetGuidData(type) : itr->second;
        }

        uint32 GetData(uint32 type) const override
        {
            switch (type)
            {
                case DATA_PORTALS_CLOSED: return _portals;
                case DATA_RAID_INTRO: return _intro;
                case DATA_SHORE_DEFENSE: return _shore;
                case DATA_SHORE_READY: return _shore == DONE;
                case DATA_FINALE_READY: return _finaleReady;
                case DATA_FINALE_WIPE: return _finaleWipe;
                case DATA_OUTRO: return _outro;
                case DATA_PORTAL_ACTIVE: return _activePortal;
                case DATA_ASPECTS_DONE: return _aspectsDone;
                case DATA_INTRO_READY: return _introDone;
                case DATA_COURTYARD_ESCORT: return _courtyardState == IN_PROGRESS;
                case DATA_COURTYARD_RESTART_REQUIRED: return _courtyardState == FAIL;
                default: return 0;
            }
        }

        void SetData(uint32 type, uint32 value) override
        {
            switch (type)
            {
                case DATA_RAID_INTRO:
                    if (_intro || !value || _courtyardState == FAIL || GetBossState(BOSS_PEROTHARN) == DONE)
                        return;
                    _intro = 1;
                    _courtyardState = IN_PROGRESS;
                    _events.ScheduleEvent(EVENT_INTRO_ILLIDAN, 1s);
                    break;
                case DATA_COURTYARD_RESTART:
                    if (!value || _courtyardState != FAIL || GetBossState(BOSS_PEROTHARN) == DONE)
                        return;
                    _courtyardState = IN_PROGRESS;
                    if (!_introDone)
                    {
                        _intro = 1;
                        _introStep = 0;
                        _events.RescheduleEvent(EVENT_INTRO_ILLIDAN, 1s);
                    }
                    break;
                case DATA_COURTYARD_RESET:
                    if (!value || _courtyardState != IN_PROGRESS || GetBossState(BOSS_PEROTHARN) == DONE)
                        return;
                    _courtyardState = FAIL;
                    _activePortal = 0;
                    _events.CancelEvent(EVENT_INTRO_ILLIDAN);
                    _events.CancelEvent(EVENT_INTRO_PLAN);
                    if (Creature* illidan = Actor(NPC_ILLIDAN))
                        illidan->AI()->DoAction(ACTION_RESET_COURTYARD_ESCORT);
                    for (ObjectGuid guid : _portalFoci)
                        if (Creature* focus = instance->GetCreature(guid))
                            if (focus->IsAlive() && focus->IsAIEnabled)
                                focus->AI()->Reset();
                    break;
                case DATA_PORTAL_ACTIVE:
                    _activePortal = value;
                    return;
                case DATA_PORTAL_CLOSED:
                    if (value >= PortalPositions.size() || (_portals & (1u << value)))
                        return;
                    _portals |= 1u << value;
                    _activePortal = 0;
                    Say(NPC_ILLIDAN, _portals == 7 ? 18 : 13);
                    if (_portals == 7)
                        _events.ScheduleEvent(EVENT_PEROTHARN_READY, 6s);
                    break;
                case DATA_ASPECTS_DONE:
                    if (!value || _aspectsDone || GetBossState(BOSS_AZSHARA) != DONE)
                        return;
                    CompleteAspectsScene();
                    break;
                case DATA_START_SHORE:
                    if (!value || !_aspectsDone || GetBossState(BOSS_AZSHARA) != DONE
                        || _shore == IN_PROGRESS || _shoreAdvance || _wellRitualActive || _finaleReady)
                        return;
                    _wellSceneAutoPending = false;
                    _finaleReady = false;
                    _finaleWipe = false;
                    _vialStep = 0;
                    if (_shore == DONE)
                    {
                        BeginShoreAdvance(false);
                        break;
                    }
                    _shore = IN_PROGRESS;
                    _shoreWave = 0;
                    _shoreStep = 0;
                    Emote(NPC_MALFURION, "Malfurion begins unravelling the Legion's wards. Defend the shore!");
                    _events.ScheduleEvent(EVENT_SHORE_DIALOGUE, 1s);
                    _events.ScheduleEvent(EVENT_SHORE_CHECK, 2s);
                    break;
                case DATA_FINALE_WIPE:
                    if (value && (_shore == IN_PROGRESS || _shoreAdvance || _wellRitualActive
                        || GetBossState(BOSS_MANNOROTH) == IN_PROGRESS))
                        _finaleWipe = true;
                    return;
                case DATA_FINALE_RESET:
                    if (value && ((!_shoreAdvance && !_wellRitualActive && _shore != IN_PROGRESS)
                        || _finaleWipe || GetBossState(BOSS_MANNOROTH) == IN_PROGRESS))
                        ResetFinaleActors();
                    return;
                default:
                    return;
            }
            SaveToDB();
            RefreshActors();
        }

        bool CheckRequiredBosses(uint32 boss, Player const* /*player*/ = nullptr) const override
        {
            switch (boss)
            {
                case BOSS_PEROTHARN: return _portals == 7;
                case BOSS_AZSHARA: return GetBossState(BOSS_PEROTHARN) == DONE;
                case BOSS_MANNOROTH: return GetBossState(BOSS_AZSHARA) == DONE && _shore == DONE && _finaleReady;
                default: return false;
            }
        }

        bool IsEncounterInProgress() const override
        {
            return _activePortal || _shore == IN_PROGRESS || _shoreAdvance || _wellRitualActive
                || InstanceScript::IsEncounterInProgress();
        }

        bool SetBossState(uint32 boss, EncounterState state) override
        {
            EncounterState previous = GetBossState(boss);
            if (!InstanceScript::SetBossState(boss, state))
                return false;
            LOG_INFO("scripts.woe", "Well of Eternity instance {} boss {} state {}",
                instance->GetInstanceId(), boss, uint32(state));
            if (boss == BOSS_PEROTHARN && (state == FAIL || (state == NOT_STARTED && previous == IN_PROGRESS)))
                SetData(DATA_COURTYARD_RESET, 1);
            if (boss == BOSS_MANNOROTH && previous == IN_PROGRESS && (state == FAIL || state == NOT_STARTED))
                ResetFinaleActors();
            if (state == DONE)
            {
                // Nonlethal council victory must bind late arrivals before their cache unlocks.
                // Binding here also covers boss deaths credited to an allied creature or NPCBot.
                instance->ToInstanceMap()->PermBindAllPlayers();
                if (boss == BOSS_PEROTHARN)
                {
                    _courtyardState = DONE;
                    Say(NPC_ILLIDAN, 26);
                }
                else if (boss == BOSS_AZSHARA)
                {
                    if (previous == IN_PROGRESS)
                        DoUpdateAchievementCriteria(ACHIEVEMENT_CRITERIA_TYPE_KILL_CREATURE, NPC_AZSHARA, 1);
                    _events.ScheduleEvent(EVENT_DRAGON_SOUL_SCENE, 30s);
                    EnsurePalaceTimeway();
                }
                else if (boss == BOSS_MANNOROTH)
                {
                    _outro = 1;
                    _events.ScheduleEvent(EVENT_OUTRO_ONE, 10s);
                    SaveToDB();
                }
            }
            RefreshActors();
            RefreshCaches();
            return true;
        }

        void OnCreatureCreate(Creature* creature) override
        {
            InstanceScript::OnCreatureCreate(creature);
            uint32 entry = creature->GetEntry();
            if (entry == NPC_PORTAL_CORE)
                _portalFoci.push_back(creature->GetGUID());
            if (entry >= NPC_NOZDORMU && entry <= NPC_OLD_GOD_VOICE && entry != NPC_PORTAL_CORE)
                _actors[entry] = creature->GetGUID();
            if (IsStoryActor(entry))
                creature->setActive(true);
            if (_shore == DONE && _finaleReady && GetBossState(BOSS_MANNOROTH) != IN_PROGRESS && !_outro)
                for (std::size_t index = 0; index < ShoreActors.size(); ++index)
                    if (entry == ShoreActors[index])
                        RestoreShoreActor(*creature, FinalePosts[index]);
            RefreshActor(creature);
        }

        void OnCreatureRemove(Creature* creature) override
        {
            InstanceScript::OnCreatureRemove(creature);
            if (creature->GetEntry() == NPC_PORTAL_CORE)
                std::erase(_portalFoci, creature->GetGUID());
        }

        void OnGameObjectCreate(GameObject* go) override
        {
            InstanceScript::OnGameObjectCreate(go);
            if (go->GetSpawnId() == CourtyardConduitSpawn)
            {
                _courtyardConduit = go->GetGUID();
                // AddToWorld calls this hook before inserting the object into the map's GUID store.
                RefreshCourtyardConduit(*go);
            }
            if (go->GetSpawnId() == PalaceConduitSpawn)
            {
                _palaceConduit = go->GetGUID();
                RefreshTimeway(*go);
                if (GameObject* fallback = instance->GetGameObject(_palaceFallback))
                    fallback->Delete();
                _palaceFallback.Clear();
            }
            else if (go->GetEntry() == GO_TRANSIT_DEVICE && !go->GetSpawnId()
                && go->GetExactDist2d(&PalaceConduit) < 5.0f)
            {
                _palaceConduit = go->GetGUID();
                _palaceFallback = go->GetGUID();
                RefreshTimeway(*go);
            }
            if (go->GetEntry() == GO_ROYAL_CACHE || go->GetEntry() == GO_ASPECT_CACHE)
            {
                _caches[go->GetEntry()] = go->GetGUID();
                RefreshCaches();
            }
        }

        void OnGameObjectRemove(GameObject* go) override
        {
            InstanceScript::OnGameObjectRemove(go);
            if (_palaceConduit == go->GetGUID())
                _palaceConduit.Clear();
            if (_palaceFallback == go->GetGUID())
                _palaceFallback.Clear();
        }

        void RefreshCaches()
        {
            RefreshCourtyardConduit();
            for (auto const& [entry, guid] : _caches)
                if (GameObject* cache = instance->GetGameObject(guid))
                {
                    uint32 boss = entry == GO_ROYAL_CACHE ? BOSS_AZSHARA : BOSS_MANNOROTH;
                    if (GetBossState(boss) == DONE)
                    {
                        cache->RemoveGameObjectFlag(GO_FLAG_LOCKED | GO_FLAG_NOT_SELECTABLE);
                        cache->SetLootRecipient(instance);
                    }
                    else
                        cache->SetGameObjectFlag(GO_FLAG_LOCKED | GO_FLAG_NOT_SELECTABLE);
                }
        }

        void RefreshCourtyardConduit()
        {
            if (GameObject* conduit = instance->GetGameObject(_courtyardConduit))
                RefreshCourtyardConduit(*conduit);
        }

        void RefreshCourtyardConduit(GameObject& conduit)
        {
            RefreshTimeway(conduit);
        }

        void RefreshTimeway(GameObject& conduit)
        {
            GameObjectData const* data = conduit.GetGameObjectData();
            uint32 phase = IsTimewayUnlocked(conduit, *this) ? (data ? data->phaseMask : 1u) : 0u;
            if (conduit.GetPhaseMask() != phase)
                conduit.SetPhaseMask(phase, true);
        }

        void EnsurePalaceTimeway()
        {
            if (GetBossState(BOSS_AZSHARA) != DONE)
                return;
            instance->LoadGrid(PalaceConduit.GetPositionX(), PalaceConduit.GetPositionY());
            if (GameObject* conduit = instance->GetGameObject(_palaceConduit))
            {
                RefreshTimeway(*conduit);
                return;
            }
            // Reuse the shipped portal template if an older installation lacks its palace spawn.
            // A zero respawn time leaves this map-owned fallback available until instance unload.
            instance->SummonGameObject(GO_TRANSIT_DEVICE, PalaceConduit, 0.0f, 0.0f, 0.0f, 1.0f, 0);
        }

        void OnPlayerEnter(Player* /*player*/) override
        {
            RefreshActors();
            RefreshCourtyardConduit();
            EnsurePalaceTimeway();
        }

        void OnPlayerLeave(Player* player) override
        {
            for (auto const& ref : instance->GetPlayers())
                if (Player* remaining = ref.GetSource())
                    if (remaining != player && remaining->IsInWorld() && remaining->FindMap() == instance)
                        return;
            if (_shore == IN_PROGRESS)
                ResetDefense();
            else if (_shoreAdvance || _wellRitualActive)
                ResetDefense();
            else
                ClearWellInteraction();
        }

        void WriteSaveDataMore(std::ostringstream& data) override
        {
            data << ' ' << _portals << ' ' << (_introDone ? 1 : 0) << ' ' << (_shore == DONE ? 1 : 0) << ' ' << _outro
                << ' ' << (_aspectsDone ? 1 : 0) << ' ' << (_courtyardState == FAIL ? 1 : 0)
                << ' ' << (_wellSceneDone ? 1 : 0);
        }

        void ReadSaveDataMore(std::istringstream& data) override
        {
            uint32 shoreDone = 0;
            uint32 aspectsDone = 0;
            uint32 courtyardRestart = 0;
            std::string wellSceneState;
            data >> _portals >> _intro >> shoreDone >> _outro;
            data >> aspectsDone;
            data >> courtyardRestart;
            bool const hasLegacyState = static_cast<bool>(data);
            bool const hasWellSceneState = static_cast<bool>(data >> wellSceneState);
            _portals &= 7;
            _intro = std::min(_intro, 1u);
            _introDone = _intro != 0;
            // An escort cannot retain its leader across unloading. Old saves with a completed intro
            // also require Illidan's restart gossip rather than silently resuming at the courtyard.
            _courtyardState = GetBossState(BOSS_PEROTHARN) == DONE ? DONE
                : courtyardRestart || _introDone ? FAIL : NOT_STARTED;
            _shore = shoreDone ? DONE : NOT_STARTED;
            // Missing appended flag in old saves replays only the new vial scene, preserving cleared defense.
            _wellSceneDone = (hasWellSceneState && wellSceneState == "1") || GetBossState(BOSS_MANNOROTH) == DONE;
            _finaleReady = _shore == DONE && _wellSceneDone;
            _finaleRestorePending = _shore == DONE;
            _wellSceneAutoPending = _shore == DONE && !_wellSceneDone && hasLegacyState && !hasWellSceneState;
            _outro = std::min(_outro, 2u);
            _aspectsDone = aspectsDone || GetBossState(BOSS_MANNOROTH) == DONE;
            if (GetBossState(BOSS_AZSHARA) == DONE && !_aspectsDone)
                _events.ScheduleEvent(EVENT_DRAGON_SOUL_SCENE, 5s);
            if (GetBossState(BOSS_MANNOROTH) == DONE && _outro < 2)
            {
                _outro = 1;
                _events.ScheduleEvent(EVENT_OUTRO_ONE, 5s);
            }
        }

        void RefreshActor(Creature* creature)
        {
            uint32 entry = creature->GetEntry();
            if (entry == NPC_PEROTHARN)
                creature->SetVisible(_portals == 7);
            else if (entry == NPC_CHROMIE)
                creature->SetVisible(GetBossState(BOSS_MANNOROTH) == DONE);
            else if (entry == NPC_DRAGON_SOUL)
                creature->SetVisible(_aspectsActive || (_outro == 1 && _outroStep > 1));
            else if (entry >= NPC_NELTHARION && entry <= NPC_SORIDORMI)
                creature->SetVisible(_aspectsActive && (entry != NPC_NELTHARION || _neltharionArrived));
            else if (entry == NPC_OLD_GOD_VOICE)
                creature->SetVisible(_aspectsActive);
            else if (entry == NPC_ILLIDAN_FINALE || entry == NPC_TYRANDE || entry == NPC_MALFURION)
                creature->SetVisible(GetBossState(BOSS_AZSHARA) == DONE);
        }

        void RefreshActors()
        {
            for (auto const& [entry, guid] : _actors)
                if (Creature* creature = instance->GetCreature(guid))
                    RefreshActor(creature);
            if (_finaleRestorePending && std::all_of(ShoreActors.begin(), ShoreActors.end(),
                [this](uint32 entry) { return Actor(entry) != nullptr; }))
                ResetFinaleActors();
        }

        void ClearAspectChannels()
        {
            for (uint32 entry : AspectActors)
                if (Creature* actor = Actor(entry))
                {
                    actor->InterruptNonMeleeSpells(true);
                    for (uint32 spell : { SPELL_ASPECT_RED_BEAM, SPELL_ASPECT_GREEN_BEAM,
                        SPELL_ASPECT_BRONZE_BEAM, SPELL_SOUL_CORRUPTION_BEAM })
                        actor->RemoveAurasDueToSpell(spell);
                }
        }

        void SceneBeam(Creature* caster, Creature* target, uint32 spell)
        {
            // These Wrath channels contain only a dummy aura; Cata's scene spells are unavailable.
            if (caster && target && sSpellMgr->GetSpellInfo(spell))
            {
                caster->SetFacingToObject(target);
                caster->CastSpell(target, spell, false);
            }
        }

        void FlyAspect(AspectMark const& mark)
        {
            if (Creature* actor = Actor(mark.Entry))
            {
                actor->NearTeleportTo(mark.Location.GetPositionX(), mark.Location.GetPositionY() - 40.0f,
                    mark.Location.GetPositionZ() + 20.0f, mark.Location.GetOrientation());
                actor->SetCanFly(true);
                actor->SetDisableGravity(true);
                actor->SetAnimTier(AnimTier::Fly);
                actor->SetWalk(false);
                actor->SetVisible(true);
                actor->GetMotionMaster()->MovePoint(POINT_ASPECT_ARRIVAL, mark.Location,
                    FORCED_MOVEMENT_RUN, 12.0f, false, true, AnimTier::Fly);
            }
        }

        bool BeginAspectsScene()
        {
            if (GetBossState(BOSS_AZSHARA) != DONE || _aspectsDone)
                return false;
            for (uint32 entry : AspectActors)
                if (!Actor(entry))
                    return false;
            _aspectsActive = true;
            Creature* soul = Actor(NPC_DRAGON_SOUL);
            soul->SetCanFly(true);
            soul->SetDisableGravity(true);
            soul->NearTeleportTo(SoulOverlook.GetPositionX(), SoulOverlook.GetPositionY(),
                SoulOverlook.GetPositionZ(), SoulOverlook.GetOrientation());
            for (AspectMark const& mark : AspectMarks)
                if (mark.Entry != NPC_NELTHARION)
                    FlyAspect(mark);
            Creature* voice = Actor(NPC_OLD_GOD_VOICE);
            voice->NearTeleportTo(SoulOverlook.GetPositionX(), SoulOverlook.GetPositionY(),
                SoulOverlook.GetPositionZ(), SoulOverlook.GetOrientation());
            RefreshActors();
            return true;
        }

        void CompleteAspectsScene()
        {
            _events.CancelEvent(EVENT_DRAGON_SOUL_SCENE);
            ClearAspectChannels();
            _aspectsActive = false;
            _aspectsDeparting = false;
            _aspectsDone = true;
            for (uint32 entry : AspectActors)
                if (Creature* actor = Actor(entry))
                {
                    actor->GetMotionMaster()->Clear();
                    actor->StopMoving();
                }
            RefreshActors();
            EnsurePalaceTimeway();
        }

        void UpdateAspectsScene()
        {
            if (_aspectsDone || GetBossState(BOSS_AZSHARA) != DONE)
                return;
            if (instance->GetPlayers().IsEmpty())
            {
                _events.ScheduleEvent(EVENT_DRAGON_SOUL_SCENE, 5s);
                return;
            }
            if (!_aspectsActive)
            {
                BeginAspectsScene();
                _events.ScheduleEvent(EVENT_DRAGON_SOUL_SCENE, 5s);
                return;
            }
            if (_aspectsDeparting)
            {
                CompleteAspectsScene();
                Say(NPC_NOZDORMU, 1);
                Emote(NPC_NOZDORMU, "The Aspects cannot cleanse the Dragon Soul."
                    " Use the palace timeway to reach the shore and break Mannoroth's hold on the Well!", false);
                SaveToDB();
                return;
            }

            Creature* soul = Actor(NPC_DRAGON_SOUL);
            switch (_aspectsStep)
            {
                case STEP_ASPECT_PURIFY:
                    for (AspectMark const& mark : AspectMarks)
                        if (mark.Entry != NPC_NELTHARION)
                            SceneBeam(Actor(mark.Entry), soul, mark.Beam);
                    break;
                case STEP_ASPECT_REBUFF:
                    ClearAspectChannels();
                    SceneBeam(soul, Actor(NPC_ALEXSTRASZA), SPELL_SOUL_CORRUPTION_BEAM);
                    Emote(NPC_ALEXSTRASZA, "The Dragon Soul recoils against the Aspects' purification!", false);
                    break;
                case STEP_NELTHARION_ARRIVAL:
                    ClearAspectChannels();
                    _neltharionArrived = true;
                    for (AspectMark const& mark : AspectMarks)
                        if (mark.Entry == NPC_NELTHARION)
                            FlyAspect(mark);
                    break;
                case STEP_OLD_GOD_WARNING:
                    ClearAspectChannels();
                    SceneBeam(soul, Actor(NPC_NELTHARION), SPELL_SOUL_CORRUPTION_BEAM);
                    break;
                case STEP_NELTHARION_BANISH:
                    ClearAspectChannels();
                    SceneBeam(Actor(NPC_OLD_GOD_VOICE), Actor(NPC_NELTHARION), SPELL_SOUL_CORRUPTION_BEAM);
                    break;
                default:
                    break;
            }
            if (AdvanceScene(AspectsScene, _aspectsStep, EVENT_DRAGON_SOUL_SCENE))
                return;

            ClearAspectChannels();
            _aspectsDeparting = true;
            for (AspectMark const& mark : AspectMarks)
                if (Creature* actor = Actor(mark.Entry))
                {
                    Position departure(mark.Location.GetPositionX(), mark.Location.GetPositionY() - 110.0f,
                        mark.Location.GetPositionZ() + 40.0f, mark.Location.GetOrientation());
                    actor->GetMotionMaster()->MovePoint(POINT_ASPECT_DEPARTURE, departure,
                        FORCED_MOVEMENT_RUN, 18.0f, false, true, AnimTier::Fly);
                }
            _events.ScheduleEvent(EVENT_DRAGON_SOUL_SCENE, 8s);
        }

        void ClearWellInteraction()
        {
            if (Creature* illidan = Actor(NPC_ILLIDAN_FINALE))
            {
                illidan->InterruptNonMeleeSpells(true);
                illidan->RemoveAurasDueToSpell(SPELL_WELL_WATER_CHANNEL);
                illidan->SetEmoteState(EMOTE_STATE_NONE);
            }
        }

        void StartWellInteraction()
        {
            ClearWellInteraction();
            if (Creature* illidan = Actor(NPC_ILLIDAN_FINALE))
            {
                // This source scene uses an already-filled vial; the inland road point is not the water's edge.
                illidan->CastSpell(illidan, SPELL_WELL_WATER_CHANNEL, false);
                illidan->TextEmote("Illidan uncorks a vial filled with the waters of the Well of Eternity.",
                    nullptr, true);
            }
        }

        void DropDragonSoul()
        {
            if (Creature* soul = Actor(NPC_DRAGON_SOUL))
            {
                soul->InterruptNonMeleeSpells(true);
                soul->StopMoving();
                soul->GetMotionMaster()->Clear();
                soul->SetCanFly(true);
                soul->SetDisableGravity(true);
                soul->SetVisibilityDistanceOverride(VisibilityDistanceType::Gigantic);
                soul->NearTeleportTo(SoulFallStart.GetPositionX(), SoulFallStart.GetPositionY(),
                    SoulFallStart.GetPositionZ(), SoulFallStart.GetOrientation());
                soul->SetVisible(true);
                // The native falling spline accelerates downward and bypasses floor/navigation projection.
                Movement::MoveSplineInit fall(soul);
                fall.MoveTo(SoulFallStart.GetPositionX(), SoulFallStart.GetPositionY(), SoulFallEndZ, false);
                fall.SetFall();
                fall.Launch();
            }
        }

        void RestoreShoreActor(Creature& actor, Position const& destination)
        {
            if (!actor.IsAlive())
                actor.Respawn(true);
            actor.InterruptNonMeleeSpells(true);
            actor.CombatStop(true);
            actor.GetThreatMgr().ClearAllThreat();
            actor.GetMotionMaster()->Clear();
            actor.StopMoving();
            actor.SetEmoteState(EMOTE_STATE_NONE);
            actor.SetReactState(REACT_PASSIVE);
            actor.SetHealth(actor.GetMaxHealth());
            actor.SetHomePosition(destination);
            actor.NearTeleportTo(destination.GetPositionX(), destination.GetPositionY(),
                destination.GetPositionZ(), destination.GetOrientation());
        }

        void ResetFinaleActors(bool atShore = false)
        {
            ClearWellInteraction();
            _events.CancelEvent(EVENT_SHORE_ADVANCE);
            _events.CancelEvent(EVENT_SHORE_MOVEMENT_TIMEOUT);
            _events.CancelEvent(EVENT_VIAL_DIALOGUE);
            _shoreAdvance = false;
            _shoreMoving = false;
            _wellRitualActive = false;
            _finaleWipe = false;
            _finaleReady = !atShore && _shore == DONE && _wellSceneDone;
            _finaleRestorePending = false;
            for (std::size_t index = 0; index < ShoreActors.size(); ++index)
                if (Creature* actor = Actor(ShoreActors[index]))
                {
                    if (_finaleReady)
                        RestoreShoreActor(*actor, FinalePosts[index]);
                    else if (CreatureData const* spawn = actor->GetCreatureData())
                        RestoreShoreActor(*actor, Position(spawn->posX, spawn->posY, spawn->posZ, spawn->orientation));
                }
        }

        void BeginShoreAdvance(bool toFinale)
        {
            ClearWellInteraction();
            _finaleReady = false;
            _shoreAdvance = true;
            _shoreMoving = false;
            _wellRitualActive = false;
            _shoreRoadPoint = toFinale ? ShoreVialRoadPoint + 1 : 0;
            Emote(NPC_ILLIDAN_FINALE, toFinale ? "Follow me! Mannoroth must be stopped."
                : "Illidan leads the way along the shore toward Mannoroth.");
            _events.RescheduleEvent(EVENT_SHORE_ADVANCE, 500ms);
        }

        bool HasShoreWitness(Creature const& actor) const
        {
            for (auto const& ref : instance->GetPlayers())
                if (Player* player = ref.GetSource())
                    if (player->IsAlive() && IsLocalScenePlayer(player, actor, ShoreWitnessRange))
                        return true;
            return false;
        }

        void TryStartSavedWellScene()
        {
            if (!_wellSceneAutoPending || _shore != DONE || _wellSceneDone || _shoreAdvance || _wellRitualActive
                || GetBossState(BOSS_MANNOROTH) == IN_PROGRESS || GetBossState(BOSS_MANNOROTH) == DONE)
                return;
            if (Creature* illidan = Actor(NPC_ILLIDAN_FINALE))
                for (auto const& ref : instance->GetPlayers())
                    if (Player* player = ref.GetSource())
                        if (player->IsAlive() && IsLocalScenePlayer(player, *illidan, 85.0f))
                        {
                            SetData(DATA_START_SHORE, 1);
                            return;
                        }
        }

        void FailShoreAdvance()
        {
            Emote(NPC_ILLIDAN_FINALE, "The shore advance has stopped. Regroup and try again.");
            // A blocked new escort must fail rather than teleporting forward and silently arming the boss.
            ResetDefense();
        }

        void UpdateShoreAdvance()
        {
            if (!_shoreAdvance)
                return;
            Creature* illidan = Actor(NPC_ILLIDAN_FINALE);
            if (!illidan || !HasShoreWitness(*illidan) || _finaleWipe)
            {
                FailShoreAdvance();
                return;
            }
            std::array<Creature*, ShoreActors.size()> actors;
            for (std::size_t index = 0; index < actors.size(); ++index)
            {
                actors[index] = Actor(ShoreActors[index]);
                if (!actors[index] || !actors[index]->IsAlive())
                {
                    FailShoreAdvance();
                    return;
                }
            }
            if (!_shoreMoving)
            {
                bool const staging = _shoreRoadPoint >= ShoreRoad.size();
                for (std::size_t index = 0; index < actors.size(); ++index)
                {
                    Position destination = staging ? FinalePosts[index] : ShoreRoad[_shoreRoadPoint];
                    if (!staging && index)
                    {
                        destination.m_positionX -= float(index) * 3.0f;
                        destination.m_positionY += index == 1 ? -3.0f : 3.0f;
                    }
                    Creature* actor = actors[index];
                    actor->UpdateGroundPositionZ(destination.m_positionX, destination.m_positionY,
                        destination.m_positionZ);
                    _shoreDestinations[index] = destination;
                    actor->SetReactState(REACT_PASSIVE);
                    actor->GetMotionMaster()->Clear();
                    actor->GetMotionMaster()->MovePoint(staging ? POINT_FINALE_POST : POINT_SHORE_ROAD,
                        destination, FORCED_MOVEMENT_RUN, ShoreTravelSpeed);
                }
                _shoreMoving = true;
                _events.RescheduleEvent(EVENT_SHORE_MOVEMENT_TIMEOUT, 60s);
            }
            else if (std::all_of(actors.begin(), actors.end(), [&](Creature const* actor)
                {
                    auto index = std::find(actors.begin(), actors.end(), actor) - actors.begin();
                    return actor->IsStopped() && actor->GetExactDist(&_shoreDestinations[index]) <= 2.0f;
                }))
            {
                _events.CancelEvent(EVENT_SHORE_MOVEMENT_TIMEOUT);
                _shoreMoving = false;
                if (_shoreRoadPoint == ShoreVialRoadPoint && !_wellSceneDone)
                {
                    _shoreAdvance = false;
                    _wellRitualActive = true;
                    _events.ScheduleEvent(EVENT_VIAL_DIALOGUE, 2s);
                    return;
                }
                if (_shoreRoadPoint >= ShoreRoad.size())
                {
                    _shoreAdvance = false;
                    _finaleReady = _shore == DONE && _wellSceneDone;
                    for (std::size_t index = 0; index < actors.size(); ++index)
                    {
                        actors[index]->SetHomePosition(_shoreDestinations[index]);
                        actors[index]->SetFacingTo(_shoreDestinations[index].GetOrientation());
                    }
                    Emote(NPC_ILLIDAN_FINALE, "Illidan takes his position before Mannoroth. The raid can advance!");
                    return;
                }
                ++_shoreRoadPoint;
            }
            _events.ScheduleEvent(EVENT_SHORE_ADVANCE, 500ms);
        }

        void ResetDefense()
        {
            for (ObjectGuid guid : _defenders)
                if (Creature* creature = instance->GetCreature(guid))
                {
                    creature->AI()->Reset();
                    creature->DespawnOrUnsummon();
                }
            _defenders.clear();
            if (_shore != DONE)
                _shore = NOT_STARTED;
            _wellSceneAutoPending = false;
            _events.CancelEvent(EVENT_SHORE_WAVE);
            _events.CancelEvent(EVENT_SHORE_CHECK);
            _events.CancelEvent(EVENT_SHORE_DIALOGUE);
            _events.CancelEvent(EVENT_VIAL_DIALOGUE);
            if (Creature* tyrande = Actor(NPC_TYRANDE))
                _support.Clear(*tyrande);
            ResetFinaleActors(true);
            SaveToDB();
        }

        void SpawnDefenseWave()
        {
            Creature* source = Actor(NPC_TYRANDE);
            if (!source)
            {
                ResetDefense();
                return;
            }
            ++_shoreWave;
            source->TextEmote(_shoreWave == 3 ? "An Abyssal leads the final assault! Hold the shore!"
                : "Legion reinforcements pour onto the shore!", nullptr, true);
            auto targets = GetRaidTargets(source, 180.0f);
            for (uint32 i = 0; i < 5; ++i)
            {
                uint32 entry = i == 4 && _shoreWave == 3 ? NPC_ABYSSAL
                    : i % 2 ? NPC_FELHOUND : FTAWell::NPC_DOOMGUARD;
                Position position(Defense.GetPositionX() + 20.0f + float(i) * 3.0f,
                    Defense.GetPositionY() - 10.0f + float(i) * 4.0f, Defense.GetPositionZ(), 3.0f);
                source->UpdateGroundPositionZ(position.m_positionX, position.m_positionY, position.m_positionZ);
                if (Creature* enemy = source->SummonCreature(entry, position, TEMPSUMMON_CORPSE_TIMED_DESPAWN, 15000))
                {
                    _defenders.push_back(enemy->GetGUID());
                    for (Unit* target : targets)
                        enemy->EngageWithTarget(target);
                }
            }
            PowerUps::SpawnOptions options;
            options.MinLevel = 70;
            options.LifetimeMs = 45000;
            _support.Spawn(*source, source->GetNearPosition(4.0f, 0.0f), PowerUps::Type::LifeOrb, options);
        }

        void Update(uint32 diff) override
        {
            if (_finaleWipe && GetBossState(BOSS_MANNOROTH) != IN_PROGRESS)
                ResetDefense();
            if (!_storyGridsLoaded && !instance->GetPlayers().IsEmpty())
            {
                // Timed story scenes refer to actors outside the entering player's visibility grid.
                // Load their authored anchors once; OnCreatureCreate keeps the story actors active.
                _storyGridsLoaded = true;
                std::array<Position, 6> const anchors = {{ Entrance, Courtyard, Palace, Shore,
                    { 3455.0f, -5250.0f, 230.0f, 0.0f }, { 3353.07f, -5736.21f, 17.8132f, 0.0f } }};
                for (Position const& anchor : anchors)
                    instance->LoadGrid(anchor.GetPositionX(), anchor.GetPositionY());
                RefreshActors();
                RefreshCaches();
            }

            _events.Update(diff);
            while (uint32 event = _events.ExecuteEvent())
            {
                switch (event)
                {
                    case EVENT_INTRO_ILLIDAN:
                        if (_courtyardState != IN_PROGRESS)
                            break;
                        if (!AdvanceScene(EntranceScene, _introStep, EVENT_INTRO_ILLIDAN))
                        {
                            Say(NPC_ILLIDAN, 1);
                            _events.ScheduleEvent(EVENT_INTRO_PLAN, 10s);
                        }
                        break;
                    case EVENT_INTRO_PLAN:
                        if (_courtyardState != IN_PROGRESS)
                            break;
                        _introDone = true;
                        Emote(NPC_ILLIDAN, "Shatter the three portal foci. Each breach draws a Legion counterattack.");
                        SaveToDB();
                        break;
                    case EVENT_PEROTHARN_READY:
                        if (Creature* boss = Actor(NPC_PEROTHARN))
                        {
                            boss->SetVisible(true);
                            Say(NPC_PEROTHARN, 3);
                        }
                        break;
                    case EVENT_DRAGON_SOUL_SCENE:
                        UpdateAspectsScene();
                        break;
                    case EVENT_SHORE_ADVANCE:
                        UpdateShoreAdvance();
                        break;
                    case EVENT_SHORE_MOVEMENT_TIMEOUT:
                        if (_shoreAdvance)
                            FailShoreAdvance();
                        break;
                    case EVENT_SHORE_WAVE:
                        SpawnDefenseWave();
                        break;
                    case EVENT_SHORE_DIALOGUE:
                        if (!AdvanceScene(ShoreIntro, _shoreStep, EVENT_SHORE_DIALOGUE))
                            _events.ScheduleEvent(EVENT_SHORE_WAVE, 1s);
                        break;
                    case EVENT_VIAL_DIALOGUE:
                    {
                        Creature* tyrande = Actor(NPC_TYRANDE);
                        if (!tyrande || !HasShoreWitness(*tyrande))
                        {
                            ResetDefense();
                            break;
                        }
                        if (_vialStep == STEP_WELL_CHANNEL)
                            StartWellInteraction();
                        if (_vialStep == STEP_WELL_DOUSE)
                        {
                            ClearWellInteraction();
                            if (Creature* illidan = Actor(NPC_ILLIDAN_FINALE))
                            {
                                illidan->CastSpell(illidan, SPELL_WELL_WATER_SPLASH, true);
                                illidan->HandleEmoteCommand(EMOTE_ONESHOT_SPELL_CAST_OMNI);
                            }
                        }
                        if (!AdvanceScene(WatersScene, _vialStep, EVENT_VIAL_DIALOGUE))
                        {
                            _shore = DONE;
                            _wellSceneDone = true;
                            _wellRitualActive = false;
                            SaveToDB();
                            BeginShoreAdvance(true);
                        }
                        break;
                    }
                    case EVENT_SHORE_CHECK:
                    {
                        Creature* tyrande = Actor(NPC_TYRANDE);
                        if (!tyrande || !HasLivingPlayer(*tyrande, 180.0f))
                        {
                            ResetDefense();
                            break;
                        }
                        bool alive = std::any_of(_defenders.begin(), _defenders.end(), [this](ObjectGuid guid)
                        {
                            Creature* enemy = instance->GetCreature(guid);
                            return enemy && enemy->IsAlive();
                        });
                        if (!alive && _shoreWave)
                        {
                            if (_shoreWave >= 3)
                            {
                                _support.Clear(*tyrande);
                                _shore = DONE;
                                SaveToDB();
                                BeginShoreAdvance(false);
                                break;
                            }
                            if (!_events.HasTimeUntilEvent(EVENT_SHORE_WAVE))
                                _events.ScheduleEvent(EVENT_SHORE_WAVE, 6s);
                        }
                        HealRaid(*tyrande, *tyrande, 15.0f, 600);
                        _events.ScheduleEvent(EVENT_SHORE_CHECK, 2s);
                        break;
                    }
                    case EVENT_OUTRO_ONE:
                        if (_outroStep == 1)
                            DropDragonSoul();
                        if (_outroStep == STEP_OUTRO_FILL_VIAL)
                        {
                            BeginOutroWalk();
                            break;
                        }
                        if (_outroStep == STEP_OUTRO_FINISH_VIAL)
                            if (Creature* illidan = Actor(NPC_ILLIDAN_FINALE))
                                illidan->SetEmoteState(EMOTE_STATE_NONE);
                        if (_outroStep == 13)
                        {
                            if (Creature* nozdormu = Actor(NPC_NOZDORMU))
                                nozdormu->NearTeleportTo(3336.0f, -5707.0f, 17.0f, 5.9f);
                            Emote(NPC_NOZDORMU, "The Dragon Soul is secured for the battle yet to come."
                                " Escape the timeway before the Sundering!");
                        }
                        if (!AdvanceScene(SunderingScene, _outroStep, EVENT_OUTRO_ONE))
                        {
                            _outro = 2;
                            Say(NPC_CHROMIE, 1);
                            SaveToDB();
                            RefreshActors();
                        }
                        break;
                    case EVENT_OUTRO_VIAL_CHECK:
                        CheckOutroWalk();
                        break;
                    case EVENT_OUTRO_VIAL_TIMEOUT:
                        FinishOutroWalk(false);
                        break;
                    case EVENT_AMBIENT_CHECK:
                        RefreshActors();
                        EnsurePalaceTimeway();
                        TryStartSavedWellScene();
                        _events.ScheduleEvent(EVENT_AMBIENT_CHECK, 5s);
                        break;
                    case EVENT_COURTYARD_START_CHECK:
                        CheckCourtyardStart();
                        _events.ScheduleEvent(EVENT_COURTYARD_START_CHECK, 500ms);
                        break;
                    default:
                        break;
                }
            }
        }

    private:
        void CheckCourtyardStart()
        {
            if (_intro || _courtyardState != NOT_STARTED || GetBossState(BOSS_PEROTHARN) == DONE)
                return;
            float dx = IntroBoundary.GetPositionX() - Entrance.GetPositionX();
            float dy = IntroBoundary.GetPositionY() - Entrance.GetPositionY();
            for (auto const& ref : instance->GetPlayers())
            {
                Player* player = ref.GetSource();
                if (!player || !player->IsAlive() || player->IsGameMaster() || player->IsBeingTeleported()
                    || !player->IsInWorld() || player->FindMap() != instance
                    || player->GetExactDist2d(&Entrance) > 240.0f
                    || std::abs(player->GetPositionZ() - IntroBoundary.GetPositionZ()) > 20.0f)
                    continue;
                // Cross the plane through the requested point in the entrance-to-courtyard direction.
                // Checking its forward side also catches players entering beyond it between updates.
                if ((player->GetPositionX() - IntroBoundary.GetPositionX()) * dx
                    + (player->GetPositionY() - IntroBoundary.GetPositionY()) * dy >= 0.0f)
                {
                    if (Creature* illidan = Actor(NPC_ILLIDAN))
                        illidan->AI()->SetGUID(player->GetGUID(), DATA_COURTYARD_LEADER);
                    SetData(DATA_RAID_INTRO, 1);
                    break;
                }
            }
        }

        EventMap _events;
        std::map<uint32, ObjectGuid> _actors;
        std::map<uint32, ObjectGuid> _caches;
        ObjectGuid _courtyardConduit;
        ObjectGuid _palaceConduit;
        ObjectGuid _palaceFallback;
        std::vector<ObjectGuid> _defenders;
        std::vector<ObjectGuid> _portalFoci;
        PowerUps::Collection _support;
        uint32 _portals = 0;
        uint32 _intro = 0;
        uint32 _activePortal = 0;
        uint32 _outro = 0;
        EncounterState _shore = NOT_STARTED;
        EncounterState _courtyardState = NOT_STARTED;
        uint32 _shoreWave = 0;
        uint32 _shoreStep = 0;
        uint32 _vialStep = 0;
        uint32 _outroStep = 0;
        bool _outroVialWalking = false;
        uint32 _aspectsStep = 0;
        uint32 _introStep = 0;
        uint32 _shoreRoadPoint = 0;
        std::array<Position, ShoreActors.size()> _shoreDestinations;
        bool _aspectsDone = false;
        bool _aspectsActive = false;
        bool _aspectsDeparting = false;
        bool _neltharionArrived = false;
        bool _introDone = false;
        bool _storyGridsLoaded = false;
        bool _shoreAdvance = false;
        bool _shoreMoving = false;
        bool _finaleReady = false;
        bool _finaleWipe = false;
        bool _finaleRestorePending = false;
        bool _wellSceneDone = false;
        bool _wellRitualActive = false;
        bool _wellSceneAutoPending = false;
    };

    InstanceScript* GetInstanceScript(InstanceMap* map) const override
    {
        return new instance_fta_well_of_eternity_InstanceMapScript(map);
    }
};

struct npc_fta_raid_ally : ScriptedAI
{
    explicit npc_fta_raid_ally(Creature* creature) : ScriptedAI(creature) { }
    void Reset() override { me->SetReactState(REACT_PASSIVE); }
    void AttackStart(Unit* /*target*/) override { }
    void DamageTaken(Unit* /*attacker*/, uint32& damage, DamageEffectType /*type*/, SpellSchoolMask /*school*/) override
    {
        damage = 0;
    }
    void UpdateAI(uint32 /*diff*/) override { }
};

class npc_fta_raid_story : public CreatureScript
{
public:
    npc_fta_raid_story() : CreatureScript("npc_fta_raid_story") { }
    CreatureAI* GetAI(Creature* creature) const override
    {
        if (creature->GetEntry() == NPC_ILLIDAN)
            return CreateFTAWellCourtyardIllidanAI(creature);
        if (std::find(ShoreActors.begin(), ShoreActors.end(), creature->GetEntry()) != ShoreActors.end())
            return CreateFTAWellFinaleAllyAI(creature);
        return new npc_fta_raid_ally(creature);
    }

    bool OnGossipHello(Player* player, Creature* creature) override
    {
        ClearGossipMenuFor(player);
        InstanceScript* instance = creature->GetInstanceScript();
        if (!instance || player->IsInCombat() || instance->IsEncounterInProgress())
            return true;
        if (!instance->GetData(DATA_RAID_INTRO) && !instance->GetData(DATA_COURTYARD_RESTART_REQUIRED))
            AddGossipItemFor(player, GOSSIP_ICON_CHAT, "We are ready. Tell us what must be done.",
                GOSSIP_SENDER_MAIN, ACTION_INTRO);
        if (creature->GetEntry() == NPC_ILLIDAN && instance->GetData(DATA_COURTYARD_RESTART_REQUIRED)
            && instance->GetBossState(BOSS_PEROTHARN) != DONE)
            AddGossipItemFor(player, GOSSIP_ICON_CHAT, "We are ready to try again. Lead us, Illidan.",
                GOSSIP_SENDER_MAIN, ACTION_RESTART_COURTYARD);
        if (creature->GetEntry() == NPC_ILLIDAN && instance->GetData(DATA_COURTYARD_ESCORT)
            && instance->GetData(DATA_PORTALS_CLOSED) != 7)
            AddGossipItemFor(player, GOSSIP_ICON_CHAT, "Hold back the marching demons. We are ready to cross.",
                GOSSIP_SENDER_MAIN, ACTION_HOLD_COURTYARD_TRAFFIC);
        AddGossipItemFor(player, GOSSIP_ICON_CHAT, "Return to the timeway entrance.",
            GOSSIP_SENDER_MAIN, ACTION_ENTRANCE);
        if (instance->GetData(DATA_PORTALS_CLOSED) == 7)
            AddGossipItemFor(player, GOSSIP_ICON_CHAT, "Take me to the courtyard.",
                GOSSIP_SENDER_MAIN, ACTION_COURTYARD);
        if (creature->GetEntry() != NPC_ILLIDAN && creature->GetEntry() != NPC_ILLIDAN_FINALE
            && instance->GetBossState(BOSS_AZSHARA) == DONE)
            AddGossipItemFor(player, GOSSIP_ICON_CHAT, "Take me to Azshara's palace.",
                GOSSIP_SENDER_MAIN, ACTION_PALACE);
        if (instance->GetBossState(BOSS_AZSHARA) == DONE)
            AddGossipItemFor(player, GOSSIP_ICON_CHAT, "Take me to the shores of the Well.",
                GOSSIP_SENDER_MAIN, ACTION_SHORE);
        if (creature->GetEntry() == NPC_TYRANDE && instance->GetData(DATA_ASPECTS_DONE)
            && instance->GetData(DATA_SHORE_DEFENSE) != IN_PROGRESS && !instance->GetData(DATA_SHORE_READY))
            AddGossipItemFor(player, GOSSIP_ICON_CHAT, "Begin the defense. We will hold the Legion.",
                GOSSIP_SENDER_MAIN, ACTION_DEFENSE);
        if ((creature->GetEntry() == NPC_ILLIDAN_FINALE || creature->GetEntry() == NPC_TYRANDE)
            && instance->GetData(DATA_SHORE_READY) && !instance->GetData(DATA_FINALE_READY))
            AddGossipItemFor(player, GOSSIP_ICON_CHAT, "We are ready. Lead us along the shore to Mannoroth.",
                GOSSIP_SENDER_MAIN, ACTION_DEFENSE);
        if (instance->GetBossState(BOSS_MANNOROTH) == DONE)
            AddGossipItemFor(player, GOSSIP_ICON_CHAT, "Return us to the Caverns of Time.",
                GOSSIP_SENDER_MAIN, ACTION_EXIT);
        SendGossipMenuFor(player, 939000, creature->GetGUID());
        return true;
    }

    bool OnGossipSelect(Player* player, Creature* creature, uint32 sender, uint32 action) override
    {
        ClearGossipMenuFor(player);
        CloseGossipMenuFor(player);
        InstanceScript* instance = creature->GetInstanceScript();
        if (sender != GOSSIP_SENDER_MAIN || !instance || !player->IsAlive() || player->IsInCombat()
            || !player->IsWithinDistInMap(creature, 8.0f) || instance->IsEncounterInProgress())
            return true;
        switch (action)
        {
            case ACTION_INTRO:
                if (Creature* illidan = GetActor(*creature, NPC_ILLIDAN))
                    illidan->AI()->SetGUID(player->GetGUID(), DATA_COURTYARD_LEADER);
                instance->SetData(DATA_RAID_INTRO, 1);
                break;
            case ACTION_RESTART_COURTYARD:
                if (creature->GetEntry() == NPC_ILLIDAN && instance->GetData(DATA_COURTYARD_RESTART_REQUIRED))
                {
                    creature->AI()->SetGUID(player->GetGUID(), DATA_COURTYARD_LEADER);
                    instance->SetData(DATA_COURTYARD_RESTART, 1);
                }
                break;
            case ACTION_HOLD_COURTYARD_TRAFFIC:
                if (creature->GetEntry() == NPC_ILLIDAN && instance->GetData(DATA_COURTYARD_ESCORT)
                    && instance->GetData(DATA_PORTALS_CLOSED) != 7)
                    creature->AI()->DoAction(ACTION_HOLD_COURTYARD_TRAFFIC);
                break;
            case ACTION_ENTRANCE: BringGroup(player, Entrance); break;
            case ACTION_COURTYARD:
                if (instance->GetData(DATA_PORTALS_CLOSED) == 7) BringGroup(player, Courtyard);
                break;
            case ACTION_PALACE:
                if (creature->GetEntry() != NPC_ILLIDAN && creature->GetEntry() != NPC_ILLIDAN_FINALE
                    && instance->GetBossState(BOSS_AZSHARA) == DONE)
                    BringGroup(player, Palace);
                break;
            case ACTION_SHORE:
                if (instance->GetBossState(BOSS_AZSHARA) == DONE)
                {
                    instance->SetData(DATA_ASPECTS_DONE, 1);
                    BringGroup(player, Shore);
                }
                break;
            case ACTION_DEFENSE:
                if (creature->GetEntry() == NPC_TYRANDE || (creature->GetEntry() == NPC_ILLIDAN_FINALE
                    && instance->GetData(DATA_SHORE_READY)))
                    instance->SetData(DATA_START_SHORE, 1);
                break;
            case ACTION_EXIT:
                if (instance->GetBossState(BOSS_MANNOROTH) == DONE)
                    player->TeleportTo(1, -8173.0f, -4746.0f, 33.7f, 4.9f);
                break;
            default: break;
        }
        return true;
    }
};

class go_fta_timeway : public GameObjectScript
{
public:
    go_fta_timeway() : GameObjectScript("go_fta_timeway") { }

    bool OnGossipHello(Player* player, GameObject* go) override
    {
        ClearGossipMenuFor(player);
        InstanceScript* instance = go->GetInstanceScript();
        if (!instance || !IsTimewayUnlocked(*go, *instance) || !player->IsAlive() || player->IsInCombat()
            || !player->IsWithinDistInMap(go, 8.0f) || instance->IsEncounterInProgress())
            return true;
        AddGossipItemFor(player, GOSSIP_ICON_CHAT, "Return to the timeway entrance.",
            GOSSIP_SENDER_MAIN, ACTION_ENTRANCE);
        if (instance->GetData(DATA_PORTALS_CLOSED) == 7)
            AddGossipItemFor(player, GOSSIP_ICON_CHAT, "Travel to the courtyard.",
                GOSSIP_SENDER_MAIN, ACTION_COURTYARD);
        if (instance->GetBossState(BOSS_AZSHARA) == DONE)
            AddGossipItemFor(player, GOSSIP_ICON_CHAT, "Travel to Azshara's palace.",
                GOSSIP_SENDER_MAIN, ACTION_PALACE);
        if (instance->GetBossState(BOSS_AZSHARA) == DONE)
            AddGossipItemFor(player, GOSSIP_ICON_CHAT, "Travel to the shores of the Well.",
                GOSSIP_SENDER_MAIN, ACTION_SHORE);
        if (instance->GetBossState(BOSS_MANNOROTH) == DONE)
            AddGossipItemFor(player, GOSSIP_ICON_CHAT, "Return to the Caverns of Time.",
                GOSSIP_SENDER_MAIN, ACTION_EXIT);
        SendGossipMenuFor(player, 939000, go->GetGUID());
        return true;
    }

    bool OnGossipSelect(Player* player, GameObject* go, uint32 sender, uint32 action) override
    {
        ClearGossipMenuFor(player);
        CloseGossipMenuFor(player);
        InstanceScript* instance = go->GetInstanceScript();
        if (!instance || !IsTimewayUnlocked(*go, *instance) || sender != GOSSIP_SENDER_MAIN
            || !player->IsAlive() || player->IsInCombat()
            || !player->IsWithinDistInMap(go, 8.0f) || instance->IsEncounterInProgress())
            return true;
        switch (action)
        {
            case ACTION_ENTRANCE: BringGroup(player, Entrance); break;
            case ACTION_COURTYARD:
                if (instance->GetData(DATA_PORTALS_CLOSED) == 7) BringGroup(player, Courtyard);
                break;
            case ACTION_PALACE:
                if (instance->GetBossState(BOSS_AZSHARA) == DONE) BringGroup(player, Palace);
                break;
            case ACTION_SHORE:
                if (instance->GetBossState(BOSS_AZSHARA) == DONE)
                {
                    instance->SetData(DATA_ASPECTS_DONE, 1);
                    BringGroup(player, Shore);
                }
                break;
            case ACTION_EXIT:
                if (instance->GetBossState(BOSS_MANNOROTH) == DONE)
                    player->TeleportTo(1, -8173.0f, -4746.0f, 33.7f, 4.9f);
                break;
            default: break;
        }
        return true;
    }
};

class go_fta_raid_cache : public GameObjectScript
{
public:
    go_fta_raid_cache() : GameObjectScript("go_fta_raid_cache") { }

    bool OnGossipHello(Player* player, GameObject* go) override
    {
        uint32 boss;
        switch (go->GetEntry())
        {
            case GO_ROYAL_CACHE: boss = BOSS_AZSHARA; break;
            case GO_ASPECT_CACHE: boss = BOSS_MANNOROTH; break;
            default: return true;
        }

        InstanceScript* instance = go->GetInstanceScript();
        if (go->GetMapId() != MAP_ID || !instance || instance->GetBossState(boss) != DONE)
        {
            ChatHandler(player->GetSession()).SendNotification(
                "This cache opens only after its raid encounter has been completed.");
            return true;
        }

        if (player->HasPendingBind())
        {
            ChatHandler(player->GetSession()).SendNotification(
                "Confirm the raid lockout before opening this cache, or wait for the confirmation timer.");
            return true;
        }

        // Native chest recipient checks can bypass pending binding. Require this exact saved instance,
        // including for solo entrants who did not receive the grouped player's confirmation prompt.
        InstancePlayerBind const* bind = sInstanceSaveMgr->PlayerGetBoundInstance(player->GetGUID(),
            MAP_ID, go->GetMap()->GetDifficulty());
        if (!bind || !bind->perm || !bind->save || bind->save->GetInstanceId() != go->GetInstanceId())
        {
            ChatHandler(player->GetSession()).SendNotification(
                "You must be permanently saved to this Well of Eternity raid to loot its cache.");
            return true;
        }

        // Allow the core to generate and distribute the normal group-loot chest contents.
        return false;
    }
};

class npc_fta_portal_focus : public CreatureScript
{
public:
    npc_fta_portal_focus() : CreatureScript("npc_fta_portal_focus") { }

    struct npc_fta_portal_focusAI : ScriptedAI
    {
        explicit npc_fta_portal_focusAI(Creature* creature) : ScriptedAI(creature), _summons(me)
        {
            _portal = 0;
            for (uint32 i = 1; i < PortalPositions.size(); ++i)
            {
                float distance = me->GetExactDist2d(PortalPositions[i].GetPositionX(),
                    PortalPositions[i].GetPositionY());
                float selected = me->GetExactDist2d(PortalPositions[_portal].GetPositionX(),
                    PortalPositions[_portal].GetPositionY());
                if (distance < selected)
                    _portal = i;
            }
        }

        void Reset() override
        {
            _events.Reset();
            _warnings.Clear(*me);
            _powerups.Clear(*me);
            _summons.DespawnAll();
            _assaultLeader.Clear();
            _running = false;
            _exposed = false;
            _wave = 0;
            me->CombatStop(true);
            me->GetThreatMgr().ClearAllThreat();
            EngagementOver();
            me->SetReactState(REACT_PASSIVE);
            me->SetFaction(35);
            me->SetNpcFlag(UNIT_NPC_FLAG_GOSSIP);
            // The template supplies native health; MCR owns any scaled health base.
            me->SetFullHealth();
            if (InstanceScript* instance = me->GetInstanceScript())
            {
                me->SetVisible(!(instance->GetData(DATA_PORTALS_CLOSED) & (1u << _portal)));
                if (instance->GetData(DATA_PORTAL_ACTIVE) == _portal + 1)
                    instance->SetData(DATA_PORTAL_ACTIVE, 0);
            }
        }

        void AttackStart(Unit* /*target*/) override { }
        void DamageTaken(Unit* /*attacker*/, uint32& damage, DamageEffectType /*type*/,
            SpellSchoolMask /*school*/) override
        {
            if (!_exposed)
                damage = 0;
        }

        void JustDied(Unit* /*killer*/) override
        {
            _running = false;
            _exposed = false;
            _events.Reset();
            _warnings.Clear(*me);
            _summons.DespawnAll();
            if (InstanceScript* instance = me->GetInstanceScript())
                instance->SetData(DATA_PORTAL_CLOSED, _portal);
            me->CastSpell(me->GetPositionX(), me->GetPositionY(), me->GetPositionZ(),
                SPELL_FTA_FEL_TRASH_EXPLOSION, true);
            me->TextEmote("The crystal shatters! Its stream of marching demons is severed.", nullptr, true);
            PowerUps::SpawnOptions options;
            options.MinLevel = 70;
            options.PhaseMask = me->GetPhaseMask();
            PowerUps::SpawnPowerUp(*me->GetMap(), me->GetNearPosition(3.0f, 0.0f),
                PowerUps::Type::BerserkerBlade, options);
            me->DespawnOrUnsummon(5s);
        }

        void JustSummoned(Creature* summon) override
        {
            if (summon->GetEntry() != EncounterTelegraph::HELPER_ENTRY)
                _summons.Summon(summon);
        }

        void SummonedCreatureDespawn(Creature* summon) override
        {
            if (summon->IsAIEnabled && summon->GetEntry() != EncounterTelegraph::HELPER_ENTRY)
                summon->AI()->Reset();
            _summons.Despawn(summon);
        }

        void SetGUID(ObjectGuid const& guid, int32 type) override
        {
            if (type == DATA_PORTAL_ASSAULT_LEADER)
                _assaultLeader = guid;
        }

        Player* AssaultLeader(std::vector<Unit*> const& targets) const
        {
            auto valid = [&](Player* player)
            {
                return player && player->IsInWorld() && player->IsAlive() && !player->IsGameMaster()
                    && !player->IsBeingTeleported() && player->FindMap() == me->FindMap()
                    && me->InSamePhase(player) && me->IsWithinDistInMap(player, 100.0f)
                    && me->IsWithinLOSInMap(player);
            };
            Player* leader = ObjectAccessor::GetPlayer(*me, _assaultLeader);
            if (valid(leader))
                return leader;

            leader = nullptr;
            for (Unit* target : targets)
                if (Player* player = target->ToPlayer())
                    if (valid(player) && (!leader || me->GetExactDist2d(player) < me->GetExactDist2d(leader)))
                        leader = player;
            return leader;
        }

        bool DefenderPositions(Player& leader, std::array<Position, 4>& positions) const
        {
            constexpr std::array<float, 7> offsets = {-0.75f, -0.25f, 0.25f, 0.75f, -1.1f, 1.1f, 0.0f};
            float angle = me->GetAbsoluteAngle(&leader) - me->GetOrientation();
            for (float spacing : {2.0f, 1.0f})
            {
                std::size_t count = 0;
                for (float distance : {9.0f, 6.0f, 3.0f, 1.5f})
                    for (float offset : offsets)
                    {
                        Position candidate = me->GetFirstCollisionPosition(distance,
                            Position::NormalizeOrientation(angle + offset));
                        if (!candidate.IsPositionValid() || candidate.GetExactDist2d(me) < 1.0f
                            || std::abs(candidate.GetPositionZ() - me->GetPositionZ()) > 3.0f
                            || !me->IsWithinLOS(candidate.GetPositionX(), candidate.GetPositionY(),
                                candidate.GetPositionZ())
                            || !leader.IsWithinLOS(candidate.GetPositionX(), candidate.GetPositionY(),
                                candidate.GetPositionZ()))
                            continue;

                        bool overlaps = false;
                        for (std::size_t index = 0; index < count; ++index)
                            if (candidate.GetExactDist2d(&positions[index]) < spacing)
                            {
                                overlaps = true;
                                break;
                            }
                        if (overlaps)
                            continue;

                        candidate.SetOrientation(candidate.GetAbsoluteAngle(&leader));
                        positions[count++] = candidate;
                        if (count == positions.size())
                            return true;
                    }
            }
            return false;
        }

        void DoAction(int32 /*action*/) override
        {
            InstanceScript* instance = me->GetInstanceScript();
            if (!instance || _running || instance->GetData(DATA_PORTAL_ACTIVE)
                || (instance->GetData(DATA_PORTALS_CLOSED) & (1u << _portal)))
                return;
            if (instance->GetData(DATA_COURTYARD_RESTART_REQUIRED))
            {
                me->TextEmote("Return to Illidan at the entrance and ask him to lead you again.", nullptr, true);
                return;
            }
            if (!instance->GetData(DATA_INTRO_READY))
            {
                instance->SetData(DATA_RAID_INTRO, 1);
                me->TextEmote("Listen to Nozdormu and Illidan before breaching the Legion's defenses.", nullptr, true);
                return;
            }
            instance->SetData(DATA_RAID_INTRO, 1);
            instance->SetData(DATA_PORTAL_ACTIVE, _portal + 1);
            _running = true;
            _wave = 0;
            me->TextEmote("The portal destabilizes! Defeat the counterattack to sever its power.", nullptr, true);
            if (Creature* illidan = GetActor(*me, NPC_ILLIDAN))
                illidan->AI()->Talk(7);
            _events.ScheduleEvent(EVENT_PORTAL_WAVE, 2s);
            _events.ScheduleEvent(EVENT_PORTAL_CHECK, 3s);
            _events.ScheduleEvent(EVENT_PORTAL_WARNING, 8s);
        }

        void UpdateAI(uint32 diff) override
        {
            if (!_running)
                return;
            _events.Update(diff);
            while (uint32 event = _events.ExecuteEvent())
            {
                switch (event)
                {
                    case EVENT_PORTAL_WAVE:
                    {
                        auto targets = GetRaidTargets(me, 100.0f);
                        Player* leader = AssaultLeader(targets);
                        std::array<Position, 4> positions;
                        if (!leader || !DefenderPositions(*leader, positions))
                        {
                            Reset();
                            me->TextEmote("Move into clear space beside the crystal and try again.", nullptr, true);
                            return;
                        }

                        ++_wave;
                        for (uint32 i = 0; i < 4; ++i)
                        {
                            uint32 entry = i == 3 ? NPC_DREADLORD
                                : i == 2 ? NPC_LEGION_ARCANIST : NPC_LEGION_GUARD;
                            if (Creature* enemy = me->SummonCreature(entry, positions[i], TEMPSUMMON_MANUAL_DESPAWN))
                                for (Unit* target : targets)
                                    enemy->EngageWithTarget(target);
                            else
                            {
                                Reset();
                                return;
                            }
                        }
                        break;
                    }
                    case EVENT_PORTAL_CHECK:
                        if (!HasLivingPlayer(*me, 110.0f))
                        {
                            Reset();
                            if (InstanceScript* instance = me->GetInstanceScript())
                                instance->SetData(DATA_COURTYARD_RESET, 1);
                            return;
                        }
                        if (!_exposed && _wave && !_summons.HasEntry(NPC_LEGION_GUARD)
                            && !_summons.HasEntry(NPC_LEGION_ARCANIST)
                            && !_summons.HasEntry(NPC_DREADLORD))
                        {
                            if (_wave >= 2)
                            {
                                _exposed = true;
                                _events.CancelEvent(EVENT_PORTAL_WARNING);
                                _events.CancelEvent(EVENT_PORTAL_IMPACT);
                                _warnings.Clear(*me);
                                me->SetFaction(14);
                                me->RemoveNpcFlag(UNIT_NPC_FLAG_GOSSIP);
                                me->TextEmote("The defenders have fallen. Destroy the exposed portal crystal!",
                                    nullptr, true);
                                if (Creature* illidan = GetActor(*me, NPC_ILLIDAN))
                                    illidan->AI()->Talk(SAY_DESTROY_PORTAL_CRYSTAL);
                                for (Unit* target : GetRaidTargets(me, 100.0f))
                                    me->EngageWithTarget(target);
                            }
                            else if (!_events.HasTimeUntilEvent(EVENT_PORTAL_WAVE))
                                _events.ScheduleEvent(EVENT_PORTAL_WAVE, 4s);
                        }
                        _events.ScheduleEvent(EVENT_PORTAL_CHECK, 2s);
                        break;
                    case EVENT_PORTAL_WARNING:
                    {
                        auto targets = GetRaidTargets(me, 80.0f);
                        if (!targets.empty())
                        {
                            _impact = *targets[urand(0, uint32(targets.size() - 1))];
                            WarnHazard(*me, _warnings, _impact, EncounterTelegraph::Geometry::Circle,
                                EncounterTelegraph::Theme::Fel, 6.0f, 3000);
                            _events.ScheduleEvent(EVENT_PORTAL_IMPACT, 3s);
                        }
                        _events.ScheduleEvent(EVENT_PORTAL_WARNING, 12s);
                        break;
                    }
                    case EVENT_PORTAL_IMPACT:
                        // The focus remains friendly for gossip. A living invader owns hostile spell damage.
                        for (ObjectGuid guid : _summons)
                            if (Creature* invader = ObjectAccessor::GetCreature(*me, guid))
                                if (invader->IsAlive())
                                {
                                    HitHazard(*invader, _impact, EncounterTelegraph::Geometry::Circle,
                                        EncounterTelegraph::Theme::Fel, 6.0f, SPELL_FEL_IMPACT, 3125);
                                    break;
                                }
                        break;
                    default: break;
                }
            }
        }

        void SummonedCreatureDies(Creature* summon, Unit* /*killer*/) override
        {
            _summons.Despawn(summon);
            summon->DespawnOrUnsummon(10s);
        }

    private:
        EventMap _events;
        SummonList _summons;
        EncounterTelegraph::Collection _warnings;
        PowerUps::Collection _powerups;
        ObjectGuid _assaultLeader;
        Position _impact;
        uint32 _portal = 0;
        uint32 _wave = 0;
        bool _running = false;
        bool _exposed = false;
    };

    CreatureAI* GetAI(Creature* creature) const override { return new npc_fta_portal_focusAI(creature); }
    bool OnGossipHello(Player* player, Creature* creature) override
    {
        if (player->IsAlive() && !player->IsInCombat() && player->IsWithinDistInMap(creature, 8.0f))
        {
            creature->AI()->SetGUID(player->GetGUID(), DATA_PORTAL_ASSAULT_LEADER);
            creature->AI()->DoAction(ACTION_INTRO);
        }
        CloseGossipMenuFor(player);
        return true;
    }
};

struct npc_fta_legion_soldier : ScriptedAI
{
    explicit npc_fta_legion_soldier(Creature* creature) : ScriptedAI(creature) { }
    void Reset() override { _events.Reset(); _warnings.Clear(*me); }
    void JustEngagedWith(Unit* who) override
    {
        // The first authored pack is beside the boundary. Combat starts the escort immediately,
        // including a pull by an owned bot, without relying on Nozdormu's gossip being selected.
        if (who && me->GetHomePosition().GetExactDist2d(&IntroBoundary) < 35.0f)
            if (InstanceScript* instance = me->GetInstanceScript())
                instance->SetData(DATA_RAID_INTRO, 1);
        _events.ScheduleEvent(EVENT_TRASH_WARNING, 6s);
        _events.ScheduleEvent(EVENT_TRASH_BOLT, 3s);
    }
    void JustDied(Unit* /*killer*/) override { _events.Reset(); _warnings.Clear(*me); }
    void EnterEvadeMode(EvadeReason why) override
    {
        Reset();
        ScriptedAI::EnterEvadeMode(why);
    }
    void UpdateAI(uint32 diff) override
    {
        if (!UpdateVictim())
            return;
        _events.Update(diff);
        while (uint32 event = _events.ExecuteEvent())
        {
            switch (event)
            {
                case EVENT_TRASH_WARNING:
                {
                    bool caster = me->GetEntry() == NPC_LEGION_ARCANIST || me->GetEntry() == NPC_DREADLORD;
                    if (caster)
                    {
                        _impact = me->GetVictim()->GetPosition();
                        WarnHazard(*me, _warnings, _impact, EncounterTelegraph::Geometry::Circle,
                            EncounterTelegraph::Theme::Fel, TrashHazardExtent, 2500);
                        _events.ScheduleEvent(EVENT_TRASH_IMPACT, 2500ms);
                    }
                    else
                        HitFrontal(*me, TrashHazardExtent, SPELL_FEL_IMPACT,
                            me->GetEntry() == NPC_ABYSSAL ? 5000 : 2750);
                    _events.ScheduleEvent(EVENT_TRASH_WARNING, 15s);
                    break;
                }
                case EVENT_TRASH_IMPACT:
                    me->CastSpell(_impact.GetPositionX(), _impact.GetPositionY(), _impact.GetPositionZ(),
                        SPELL_FTA_FEL_TRASH_EXPLOSION, true);
                    HitHazard(*me, _impact, EncounterTelegraph::Geometry::Circle,
                        EncounterTelegraph::Theme::Fel, TrashHazardExtent,
                        SPELL_FEL_IMPACT, me->GetEntry() == NPC_ABYSSAL ? 5000 : 2750);
                    break;
                case EVENT_TRASH_BOLT:
                    if (me->GetEntry() == NPC_LEGION_ARCANIST)
                        me->CastCustomSpell(SPELL_ARCANE_IMPACT, SPELLVALUE_BASE_POINT0, 1000, me->GetVictim(), true);
                    _events.ScheduleEvent(EVENT_TRASH_BOLT, 5s);
                    break;
                default: break;
            }
        }
        DoMeleeAttackIfReady();
    }
private:
    EventMap _events;
    EncounterTelegraph::Collection _warnings;
    Position _impact;
};

void AddSC_instance_fta_well_of_eternity()
{
    new instance_fta_well_of_eternity();
    new player_fta_well_of_eternity_recovery();
    new npc_fta_raid_story();
    new go_fta_timeway();
    new go_fta_raid_cache();
    new npc_fta_portal_focus();
    RegisterCreatureAI(npc_fta_raid_ally);
    RegisterCreatureAI(npc_fta_legion_soldier);
    AddSC_fta_well_of_eternity_courtyard();
    AddSC_fta_well_of_eternity_palace();
}
