// SPDX-License-Identifier: AGPL-3.0-or-later
/*
 * Fake Player Ambience for AzerothCore 3.3.5
 *
 * Full rewrite, same public contract:
 * - Same creature script name: npc_fake_player_ambience
 * - Same world script / command script names
 * - Same DB table structure:
 *   mod_fake_player_ambience_profile
 *   mod_fake_player_ambience_mount
 *   mod_fake_player_ambience_spell
 *   mod_fake_player_ambience_go_target
 *   mod_fake_player_ambience_npc_target
 *   mod_fake_player_ambience_text
 *
 * Design goal:
 * - Movement first. Fake players should go from meaningful city marker to meaningful city marker.
 * - NPCs and gameobjects are used as soft anchors, not as mandatory perfect interaction targets.
 * - Path points are split into short movement segments so long city paths do not rot into door/bridge traps.
 * - If a marker target is already in LOS and on the same vertical layer, use one direct movement leg instead of breadcrumbing short points.
 * - Stationary actions are only short garnish after movement, not a competing lifestyle.
 * - No automatic random hearthstone. Hearthstone only happens if forced by GM command.
 * - Hard reset is last-ditch, invisible if possible, heavily throttled, and casts spell 836 before and after teleport.
 */

#include "ScriptMgr.h"
#include "CreatureScript.h"
#include "ScriptedCreature.h"
#include "Creature.h"
#include "CreatureAI.h"
#include "GameObject.h"
#include "Map.h"
#include "MotionMaster.h"
#include "ObjectAccessor.h"
#include "ObjectGuid.h"
#include "PathGenerator.h"
#include "Player.h"
#include "Chat.h"
#include "ChatCommand.h"
#include "Config.h"
#include "DatabaseEnv.h"
#include "GameTime.h"
#include "QueryResult.h"
#include "GridNotifiers.h"
#include "CellImpl.h"
#include "Log.h"
#include "Random.h"
#include "SharedDefines.h"
#include "SpellInfo.h"
#include "SpellMgr.h"
#include "StringFormat.h"
#include "Tokenize.h"
#include "World.h"

#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <cctype>
#include <cstdint>
#include <cstddef>
#include <limits>
#include <list>
#include <memory>
#include <mutex>
#include <string>
#include <string_view>
#include <unordered_map>
#include <vector>

using namespace std::chrono_literals;
using Acore::ChatCommands::ChatCommandTable;
using Acore::ChatCommands::Console;

namespace FakePlayerAmbience
{
    constexpr char const* LOG_FILTER = "mod.fakeplayerambience";
    constexpr char const* SCRIPT_NAME = "npc_fake_player_ambience";

    constexpr float PI = 3.14159265359f;
    constexpr float TWO_PI = 6.28318530718f;

    constexpr uint32 SPELL_HEARTHSTONE = 54318;
    constexpr uint32 SPELL_HARD_RESET_VISUAL = 836;

    constexpr uint32 INDOOR_MOUNT_CONFIRM_MS = 1500;
    constexpr uint32 INDOOR_OUTDOOR_SAMPLE_MS = 500;

    constexpr float VISIBLE_PLAYER_LOD_RADIUS = 120.0f;
    constexpr uint32 VISIBLE_PLAYER_CACHE_MS = 1500;

    constexpr float MARKER_SCAN_MIN_RADIUS = 35.0f;
    constexpr float MARKER_SCAN_MAX_RADIUS = 180.0f;
    constexpr float MARKER_MIN_TRAVEL_VISIBLE = 18.0f;
    constexpr float MARKER_MIN_TRAVEL_HIDDEN = 22.0f;
    constexpr float MARKER_PREFERRED_TRAVEL_MIN = 25.0f;
    constexpr float MARKER_PREFERRED_TRAVEL_MAX = 80.0f;
    constexpr uint8 MARKER_SELECTION_ATTEMPTS = 24;
    constexpr uint8 STAND_POSITION_ATTEMPTS = 10;
    constexpr uint32 MARKER_RECENT_REJECT_MS = 180000;
    constexpr uint32 MARKER_FAILED_REJECT_MS = 45000;
    constexpr uint32 MARKER_GO_TYPE_RECENT_REJECT_MS = 90000;
    constexpr std::size_t MARKER_RECENT_PRUNE_THRESHOLD = 128;

    constexpr float RANDOM_TRIP_MIN_DISTANCE = 24.0f;
    constexpr float RANDOM_TRIP_MAX_DISTANCE = 110.0f;
    constexpr uint8 RANDOM_TRIP_ATTEMPTS = 28;
    constexpr float LOCAL_NUDGE_MIN_DISTANCE = 4.0f;
    constexpr float LOCAL_NUDGE_MAX_DISTANCE = 16.0f;
    constexpr uint8 LOCAL_NUDGE_ATTEMPTS = 32;

    constexpr float ROUTE_DIRECT_LOS_ENDPOINT_2D = 5.5f;
    constexpr float ROUTE_DIRECT_LOS_ENDPOINT_Z = 3.0f;
    constexpr float ROUTE_DIRECT_LOS_MAX_VERTICAL_DELTA = 2.0f;
    constexpr float ROUTE_MIN_REAL_PROGRESS = 1.25f;
    constexpr float ROUTE_GROUND_MAX_LAYER_DELTA = 6.0f;

    constexpr uint32 FAKE_PLAYER_TARGET_WEIGHT_DIVISOR = 75;
    constexpr uint32 FAKE_PLAYER_TARGET_WITH_REAL_MARKERS_DIVISOR = 120;
    constexpr uint32 FALLBACK_TARGET_WITH_PURPOSEFUL_MARKERS_DIVISOR = 8;
    constexpr uint32 CLOSE_TARGET_WITH_ERRAND_TARGET_DIVISOR = 8;
    constexpr uint32 FAR_TARGET_WITH_ERRAND_TARGET_DIVISOR = 2;
    constexpr float MARKER_SCAN_MOVEMENT_BUDGET_FACTOR = 1.20f;
    constexpr float MARKER_CONTINUE_IDLE_MIN_SCALE = 0.25f;
    constexpr float MARKER_CONTINUE_IDLE_MAX_SCALE = 0.55f;
    constexpr float MARKER_COMMITTED_MIN_PROGRESS = 4.0f;
    constexpr uint8 MARKER_COMMITTED_MAX_NON_PROGRESS = 3;
    constexpr float MARKER_COMMITTED_MAX_Z_JUMP = 8.0f;
    constexpr float FAKE_PLAYER_DEST_CROWD_RADIUS = 5.0f;
    constexpr uint8 FAKE_PLAYER_DEST_CROWD_SOFT_LIMIT = 1;
    constexpr uint8 FAKE_PLAYER_DEST_CROWD_HARD_LIMIT = 2;
    constexpr uint8 MARKER_TRAVEL_ANCHOR_CROWD_LIMIT = FAKE_PLAYER_DEST_CROWD_HARD_LIMIT + 3;
    constexpr uint32 TARGET_CROWD_WEIGHT_DIVISOR = 7;

    constexpr uint32 SPELL_CRAFTING_VISUAL_FALLBACK = 32990;
    constexpr uint32 SPELL_ENGINEERING_VISUAL_FALLBACK = 45643;
    constexpr uint32 SPELL_SMELTING_VISUAL_FALLBACK = 61422;
    constexpr uint32 SPELL_DISENCHANT_VISUAL_FALLBACK = 61335;
    constexpr uint32 SPELL_EAT_VISUAL_FALLBACK = 45120;
    constexpr uint32 SPELL_DRINK_VISUAL_FALLBACK = 45121;
    constexpr uint8 CRAFTING_PERSONA_CHANCE = 60;
    constexpr uint8 DISENCHANT_PERSONA_CHANCE = 20;
    constexpr uint8 MAILBOX_FOLLOWUP_CHANCE = 10;
    constexpr uint8 MAILBOX_CRAFTER_FOLLOWUP_CHANCE = 20;
    constexpr uint8 MAILBOX_FOLLOWUP_DISENCHANT_SHARE = 25;
    constexpr uint8 CRAFTING_PULSE_MIN = 1;
    constexpr uint8 CRAFTING_PULSE_MAX = 3;
    constexpr uint32 CRAFTING_PULSE_MIN_MS = 2800;
    constexpr uint32 CRAFTING_PULSE_MAX_MS = 4800;
    constexpr uint8 CONSUME_PULSE_MIN = 1;
    constexpr uint8 CONSUME_PULSE_MAX = 3;
    constexpr uint32 CONSUME_PULSE_MIN_MS = 4400;
    constexpr uint32 CONSUME_PULSE_MAX_MS = 5600;

    constexpr uint32 SPELL_FOCUS_ANVIL = 1;
    constexpr uint32 SPELL_FOCUS_FORGE = 3;
    constexpr uint32 SPELL_FOCUS_MACHINE_SHOP = 10;

    constexpr uint32 PERSONA_MIN_SECONDS = 240;
    constexpr uint32 PERSONA_MAX_SECONDS = 420;

    constexpr float CONVERSATION_MAX_DISTANCE = 35.0f;
    constexpr float CONVERSATION_STAND_DISTANCE = 2.4f;
    constexpr uint32 CONVERSATION_CLAIM_TIMEOUT_MS = 40000;
    constexpr uint32 CONVERSATION_DURATION_MIN_MS = 8000;
    constexpr uint32 CONVERSATION_DURATION_MAX_MS = 16000;
    constexpr uint32 CONVERSATION_INITIAL_ATTEMPT_MIN_MS = 30000;
    constexpr uint32 CONVERSATION_INITIAL_ATTEMPT_MAX_MS = 120000;
    constexpr uint32 CONVERSATION_FAILED_ATTEMPT_MIN_MS = 20000;
    constexpr uint32 CONVERSATION_FAILED_ATTEMPT_MAX_MS = 45000;
    constexpr uint32 CONVERSATION_COMPLETE_COOLDOWN_MIN_MS = 180000;
    constexpr uint32 CONVERSATION_COMPLETE_COOLDOWN_MAX_MS = 480000;
    constexpr uint32 CONVERSATION_PARTNER_COOLDOWN_MIN_MS = 600000;
    constexpr uint32 CONVERSATION_PARTNER_COOLDOWN_MAX_MS = 900000;

    constexpr uint32 MOVEMENT_WATCHDOG_INTERVAL_MS = 2000;
    constexpr uint32 MOVEMENT_STALL_ABORT_MS = 6500;
    constexpr float MOVEMENT_WATCHDOG_MIN_STEP_2D = 0.45f;
    constexpr float MOVEMENT_WATCHDOG_MIN_STEP_Z = 0.60f;
    constexpr uint32 MOVEMENT_TIMEOUT_MIN_MS = 4500;
    constexpr uint32 MOVEMENT_TIMEOUT_MAX_MS = 30000;
    constexpr float MOVEMENT_TIMEOUT_MS_PER_YARD = 1100.0f;

    constexpr uint32 VISIBLE_DECISION_MIN_MS = 700;
    constexpr uint32 VISIBLE_DECISION_MAX_MS = 2400;
    constexpr uint32 HIDDEN_DECISION_MIN_MS = 3000;
    constexpr uint32 HIDDEN_DECISION_MAX_MS = 12000;
    constexpr uint32 FAILED_PLAN_RETRY_MIN_MS = 600;
    constexpr uint32 FAILED_PLAN_RETRY_MAX_MS = 1800;
    constexpr uint32 FAILED_PLAN_RETRY_CAP_MS = 30000;

    constexpr uint32 ACTION_VISIBLE_MIN_MS = 1300;
    constexpr uint32 ACTION_VISIBLE_MAX_MS = 5200;
    constexpr uint32 ACTION_HIDDEN_MIN_MS = 1800;
    constexpr uint32 ACTION_HIDDEN_MAX_MS = 8500;
    constexpr uint32 SIT_VISIBLE_MAX_MS = 8500;
    constexpr uint32 SIT_HIDDEN_MAX_MS = 14000;
    constexpr uint32 ACTION_HOME_RETURN_CHANCE_PER_MILLE = 8;
    constexpr uint8 POST_MOVE_ACTION_CHANCE_VISIBLE = 62;
    constexpr uint8 POST_MOVE_ACTION_CHANCE_HIDDEN = 38;

    constexpr uint32 MOUNT_START_RETRY_MS = 500;
    constexpr uint8 MOUNT_START_MAX_RETRIES = 5;
    constexpr uint32 MOUNT_ROUTE_MIN_MS = 10000;
    constexpr uint32 MOUNT_ROUTE_MAX_MS = 30000;

    constexpr uint32 HEARTHSTONE_INSTANT_DELAY_MS = 1000;

    // The reset numbers are intentionally severe. Reset is a janitor with a mop, not a stage magician.
    constexpr uint32 HARD_RESET_SPAWN_GRACE_MS = 10 * 60 * 1000;
    constexpr uint32 HARD_RESET_NO_SUCCESS_MS = 15 * 60 * 1000;
    constexpr uint32 HARD_RESET_NO_PROGRESS_MS = 8 * 60 * 1000;
    constexpr uint32 HARD_RESET_COOLDOWN_MS = 30 * 60 * 1000;
    constexpr uint16 HARD_RESET_FAILURES_VISIBLE = 200;
    constexpr uint16 HARD_RESET_FAILURES_HIDDEN = 140;

    enum Behavior : uint32
    {
        BEHAVIOR_NONE = 0,
        BEHAVIOR_TALK_NPC = 1,
        BEHAVIOR_PAUSE_NPC = 2,
        BEHAVIOR_USE_GO = 3,
        BEHAVIOR_CAST_SELF = 4,
        BEHAVIOR_CAST_GO = 5,
        BEHAVIOR_CAST_NPC = 6,
        BEHAVIOR_SIT = 7,
        BEHAVIOR_DANCE = 8,
        BEHAVIOR_MOUNT = 9,
        BEHAVIOR_WANDER = 10,
        BEHAVIOR_PAUSE = 11,
        BEHAVIOR_HEARTHSTONE = 12,
        BEHAVIOR_CRAFT = 13,
        BEHAVIOR_DISENCHANT = 14,
        BEHAVIOR_EAT = 15,
        BEHAVIOR_DRINK = 16,
        BEHAVIOR_CONVERSATION = 17
    };

    enum Persona : uint8
    {
        PERSONA_TRADER = 0,
        PERSONA_CRAFTER,
        PERSONA_SOCIAL,
        PERSONA_TRAVELER,
        PERSONA_LOITERER,
        PERSONA_COUNT
    };

    enum ChatMode : uint8
    {
        CHAT_NONE = 0,
        CHAT_SAY = 1,
        CHAT_TEXT_EMOTE = 2
    };

    enum Events : uint32
    {
        EVENT_DECIDE = 1,
        EVENT_MOVEMENT_TIMEOUT,
        EVENT_MOVEMENT_WATCHDOG,
        EVENT_ACTION_DONE,
        EVENT_START_MOUNT_ROUTE,
        EVENT_HEARTHSTONE_TELEPORT,
        EVENT_ACTION_PULSE,
        EVENT_CONVERSATION_TIMEOUT,
        EVENT_CONVERSATION_CUE,
        EVENT_CONVERSATION_REPLY,
        EVENT_CONVERSATION_DONE
    };

    enum Points : uint32
    {
        POINT_ROUTE = 1001
    };

    enum DataIds : uint32
    {
        DATA_FORCE_BEHAVIOR = 1,
        DATA_STOP_BEHAVIOR = 2,
        DATA_COMMITTED_MARKER = 3,
        DATA_CURRENT_PERSONA = 4,
        DATA_PERSONA_SECONDS_REMAINING = 5,
        DATA_CONVERSATION_AVAILABLE = 6,
        DATA_CONVERSATION_STATE = 7,
        DATA_CONVERSATION_BEGIN = 8,
        DATA_CONVERSATION_CUE = 9,
        DATA_CONVERSATION_PARTNER = 20,
        DATA_CONVERSATION_REQUEST = 21,
        DATA_CONVERSATION_FORCE_REQUEST = 22,
        DATA_CONVERSATION_RELEASE_ABORT = 23,
        DATA_CONVERSATION_RELEASE_COMPLETE = 24
    };

    enum ConversationState : uint8
    {
        CONVERSATION_NONE = 0,
        CONVERSATION_WAITING,
        CONVERSATION_APPROACHING,
        CONVERSATION_ACTIVE
    };

    static char const* PersonaName(Persona persona)
    {
        switch (persona)
        {
        case PERSONA_TRADER:   return "Trader";
        case PERSONA_CRAFTER:  return "Crafter";
        case PERSONA_SOCIAL:   return "Social";
        case PERSONA_TRAVELER: return "Traveler";
        case PERSONA_LOITERER: return "Loiterer";
        default:               return "Unknown";
        }
    }

    static char const* ConversationStateName(uint32 state)
    {
        switch (state)
        {
        case CONVERSATION_NONE:        return "none";
        case CONVERSATION_WAITING:     return "waiting";
        case CONVERSATION_APPROACHING: return "approaching";
        case CONVERSATION_ACTIVE:      return "active";
        default:                       return "unknown";
        }
    }

    enum RoutePurpose : uint8
    {
        ROUTE_NONE = 0,
        ROUTE_MARKER = 1,
        ROUTE_RANDOM = 2,
        ROUTE_LOCAL_NUDGE = 3,
        ROUTE_MOUNTED = 4
    };

    struct Settings
    {
        std::atomic<bool> enable = true;
        bool requireProfile = true;
        bool makeNonAttackable = true;
        bool reloadDbOnConfigReload = false;
        bool debug = false;

        bool dynamicHomeRebase = true;
        bool dynamicHomeRequireIdle = false;
        bool dynamicHomeWhileMounted = true;
        uint32 dynamicHomeMinMs = 12000;
        uint32 dynamicHomeMaxMs = 45000;
        float dynamicHomeMinDistance = 4.0f;
        float dynamicHomeMaxZCorrection = 8.0f;

        uint32 maxBehaviorMs = 180000;
        uint32 minDecisionDelayMs = 250;
        uint32 maxDecisionDelayMs = 300000;

        void Load()
        {
            enable = sConfigMgr->GetOption<bool>("FakePlayerAmbience.Enable", true);
            requireProfile = sConfigMgr->GetOption<bool>("FakePlayerAmbience.RequireProfile", true);
            makeNonAttackable = sConfigMgr->GetOption<bool>("FakePlayerAmbience.MakeNonAttackable", true);
            reloadDbOnConfigReload = sConfigMgr->GetOption<bool>("FakePlayerAmbience.ReloadDbOnConfigReload", false);
            debug = sConfigMgr->GetOption<bool>("FakePlayerAmbience.Debug", false);

            dynamicHomeRebase = sConfigMgr->GetOption<bool>("FakePlayerAmbience.DynamicHomeRebase.Enable", true);
            dynamicHomeRequireIdle = sConfigMgr->GetOption<bool>("FakePlayerAmbience.DynamicHomeRebase.RequireIdle", false);
            dynamicHomeWhileMounted = sConfigMgr->GetOption<bool>("FakePlayerAmbience.DynamicHomeRebase.WhileMounted", true);
            dynamicHomeMinMs = sConfigMgr->GetOption<uint32>("FakePlayerAmbience.DynamicHomeRebase.MinMs", 12000u);
            dynamicHomeMaxMs = sConfigMgr->GetOption<uint32>("FakePlayerAmbience.DynamicHomeRebase.MaxMs", 45000u);
            dynamicHomeMinDistance = sConfigMgr->GetOption<float>("FakePlayerAmbience.DynamicHomeRebase.MinDistance", 4.0f);
            dynamicHomeMaxZCorrection = sConfigMgr->GetOption<float>("FakePlayerAmbience.DynamicHomeRebase.MaxZCorrection", 8.0f);

            maxBehaviorMs = sConfigMgr->GetOption<uint32>("FakePlayerAmbience.MaxBehaviorMs", 180000u);
            minDecisionDelayMs = sConfigMgr->GetOption<uint32>("FakePlayerAmbience.MinDecisionDelayMs", 250u);
            maxDecisionDelayMs = sConfigMgr->GetOption<uint32>("FakePlayerAmbience.MaxDecisionDelayMs", 300000u);

            dynamicHomeMinMs = std::max<uint32>(dynamicHomeMinMs, 1000);
            dynamicHomeMaxMs = std::max<uint32>(dynamicHomeMaxMs, dynamicHomeMinMs);
            dynamicHomeMinDistance = std::clamp(dynamicHomeMinDistance, 0.0f, 50.0f);
            dynamicHomeMaxZCorrection = std::clamp(dynamicHomeMaxZCorrection, 0.0f, 50.0f);
            maxBehaviorMs = std::max<uint32>(maxBehaviorMs, 1000);
            minDecisionDelayMs = std::max<uint32>(minDecisionDelayMs, 100);
            maxDecisionDelayMs = std::max<uint32>(maxDecisionDelayMs, minDecisionDelayMs);
        }
    };

    Settings gSettings;

    struct Profile
    {
        uint32 entry = 0;
        bool enabled = true;
        std::string name;

        float scanRadius = 35.0f;
        float homeRadius = 35.0f;
        float wanderDistance = 25.0f;
        float interactDistance = 2.3f;

        uint32 minIdleMs = 4000;
        uint32 maxIdleMs = 15000;
        uint32 minBehaviorMs = 3500;
        uint32 maxBehaviorMs = 12000;

        uint8 longSitChance = 8;
        uint32 longSitMinMs = 45000;
        uint32 longSitMaxMs = 180000;

        uint8 dismountForInteractChance = 85;
        uint32 mountMinMs = 20000;
        uint32 mountMaxMs = 70000;

        float runSpeed = 1.0f;

        uint16 weightTalkNpc = 16;
        uint16 weightPauseNpc = 20;
        uint16 weightUseGo = 22;
        uint16 weightCastSelf = 12;
        uint16 weightCastGo = 18;
        uint16 weightCastNpc = 8;
        uint16 weightSit = 14;
        uint16 weightDance = 4;
        uint16 weightMount = 8;
        uint16 weightWander = 36;
        uint16 weightPause = 20;

        bool allowSayText = false;
        bool debug = false;
    };

    struct MountRow
    {
        uint32 spellId = 0;
        uint16 weight = 1;
        uint8 minLevel = 1;
        uint8 maxLevel = 80;
    };

    struct SpellRow
    {
        uint32 behavior = BEHAVIOR_NONE;
        uint32 spellId = 0;
        uint32 targetEntry = 0;
        uint16 weight = 1;
        uint32 minDurationMs = 2500;
        uint32 maxDurationMs = 8000;
        uint32 emoteState = 0;
        bool triggered = true;
        uint32 cooldownMs = 0;
    };

    struct GoTarget
    {
        uint32 goEntry = 0;
        int16 goType = -1;
        uint16 weight = 1;
        float standDistance = 2.3f;
    };

    struct NpcTarget
    {
        uint32 creatureEntry = 0;
        uint32 requiredNpcFlag = 0;
        uint16 weight = 1;
        float standDistance = 2.4f;
    };

    struct TextRow
    {
        uint32 behavior = BEHAVIOR_NONE;
        uint8 chatMode = CHAT_NONE;
        uint16 weight = 1;
        std::string text;
    };

    struct Store
    {
        std::unordered_map<uint32, Profile> profiles;
        std::unordered_map<uint32, std::vector<MountRow>> mounts;
        std::unordered_map<uint32, std::vector<SpellRow>> spells;
        std::vector<GoTarget> goTargets;
        std::vector<NpcTarget> npcTargets;
        std::unordered_map<uint32, std::vector<TextRow>> texts;
    };

    std::mutex gStoreMutex;
    std::shared_ptr<Store const> gStore;

    static float NormalizeAngle(float angle)
    {
        while (angle < 0.0f)
            angle += TWO_PI;
        while (angle >= TWO_PI)
            angle -= TWO_PI;
        return angle;
    }

    static float Distance2d(float ax, float ay, float bx, float by)
    {
        float const dx = ax - bx;
        float const dy = ay - by;
        return std::sqrt(dx * dx + dy * dy);
    }

    static uint32 ClampBehaviorMs(uint32 value)
    {
        return std::min(value, gSettings.maxBehaviorMs);
    }

    static uint32 RandomMs(uint32 minMs, uint32 maxMs)
    {
        if (maxMs < minMs)
            maxMs = minMs;
        return urand(minMs, maxMs);
    }

    static Position MakePosition(float x, float y, float z, float o)
    {
        Position pos;
        pos.Relocate(x, y, z, o);
        return pos;
    }

    static std::shared_ptr<Store const> GetStoreSnapshot()
    {
        std::lock_guard<std::mutex> lock(gStoreMutex);
        return gStore;
    }

    template <typename Container, typename Pred, typename Weight>
    static typename Container::value_type const* SelectWeighted(Container const& container, Pred pred, Weight weight)
    {
        uint32 total = 0;
        for (auto const& row : container)
        {
            if (!pred(row))
                continue;
            uint32 const w = uint32(weight(row));
            if (!w)
                continue;
            if (std::numeric_limits<uint32>::max() - total < w)
                total = std::numeric_limits<uint32>::max();
            else
                total += w;
        }

        if (!total)
            return nullptr;

        uint32 pick = urand(1, total);
        uint32 running = 0;
        for (auto const& row : container)
        {
            if (!pred(row))
                continue;
            uint32 const w = uint32(weight(row));
            if (!w)
                continue;
            running += w;
            if (pick <= running)
                return &row;
        }

        return nullptr;
    }

    static Profile const* FindProfile(Store const& store, uint32 entry)
    {
        auto itr = store.profiles.find(entry);
        return itr != store.profiles.end() ? &itr->second : nullptr;
    }

    static std::vector<MountRow> const* FindMountRows(Store const& store, uint32 entry)
    {
        auto itr = store.mounts.find(entry);
        if (itr != store.mounts.end() && !itr->second.empty())
            return &itr->second;
        itr = store.mounts.find(0);
        return itr != store.mounts.end() && !itr->second.empty() ? &itr->second : nullptr;
    }

    template <typename ExtraPred>
    static SpellRow const* SelectSpellIf(Store const& store, uint32 casterEntry, uint32 behavior, uint32 targetEntry, ExtraPred extraPred)
    {
        auto selectFromEntry = [&store, behavior, targetEntry, &extraPred](uint32 entry) -> SpellRow const*
        {
            auto itr = store.spells.find(entry);
            if (itr == store.spells.end() || itr->second.empty())
                return nullptr;

            return SelectWeighted(
                itr->second,
                [behavior, targetEntry, &extraPred](SpellRow const& row)
                {
                    if (row.behavior != behavior)
                        return false;
                    if (!row.spellId || !sSpellMgr->GetSpellInfo(row.spellId))
                        return false;
                    if (behavior != BEHAVIOR_CAST_SELF && behavior != BEHAVIOR_CRAFT && behavior != BEHAVIOR_DISENCHANT &&
                        row.targetEntry && row.targetEntry != targetEntry)
                        return false;
                    return extraPred(row);
                },
                [](SpellRow const& row) { return row.weight; });
        };

        // Entry-specific rows override generic rows for the same behavior, but an
        // unrelated entry-specific spell must not suppress the behavior-0 fallback.
        if (casterEntry)
        {
            if (SpellRow const* row = selectFromEntry(casterEntry))
                return row;
        }

        return selectFromEntry(0);
    }

    static SpellRow const* SelectSpell(Store const& store, uint32 casterEntry, uint32 behavior, uint32 targetEntry)
    {
        return SelectSpellIf(
            store,
            casterEntry,
            behavior,
            targetEntry,
            [](SpellRow const&) { return true; });
    }

    static GoTarget const* SelectGoTarget(Store const& store, GameObject const* go)
    {
        if (!go)
            return nullptr;

        return SelectWeighted(
            store.goTargets,
            [go](GoTarget const& row)
            {
                if (row.goEntry && row.goEntry != go->GetEntry())
                    return false;
                if (row.goType >= 0 && uint32(row.goType) != uint32(go->GetGoType()))
                    return false;
                return true;
            },
            [](GoTarget const& row)
            {
                uint32 weight = row.weight;
                if (row.goEntry)
                    weight *= 4u;
                if (row.goType >= 0)
                    weight *= 2u;
                return weight;
            });
    }

    static NpcTarget const* SelectNpcTarget(Store const& store, Creature const* creature)
    {
        if (!creature)
            return nullptr;

        return SelectWeighted(
            store.npcTargets,
            [creature](NpcTarget const& row)
            {
                if (row.creatureEntry && row.creatureEntry != creature->GetEntry())
                    return false;
                if (row.requiredNpcFlag && !creature->HasNpcFlag(NPCFlags(row.requiredNpcFlag)))
                    return false;
                return true;
            },
            [](NpcTarget const& row)
            {
                uint32 weight = row.weight;
                if (row.creatureEntry)
                    weight *= 4u;
                if (row.requiredNpcFlag)
                    weight *= 3u;
                return weight;
            });
    }

    static TextRow const* SelectText(Store const& store, uint32 entry, uint32 behavior)
    {
        auto selectFromEntry = [&store, behavior](uint32 textEntry) -> TextRow const*
        {
            auto itr = store.texts.find(textEntry);
            if (itr == store.texts.end() || itr->second.empty())
                return nullptr;

            return SelectWeighted(
                itr->second,
                [behavior](TextRow const& row)
                {
                    return row.behavior == behavior && row.weight && !row.text.empty();
                },
                [](TextRow const& row) { return row.weight; });
        };

        if (entry)
        {
            if (TextRow const* row = selectFromEntry(entry))
                return row;
        }

        return selectFromEntry(0);
    }

    static void LoadStore()
    {
        auto store = std::make_shared<Store>();

        if (QueryResult result = WorldDatabase.Query(
            "SELECT `entry`, `enabled`, `profile_name`, `scan_radius`, `home_radius`, `wander_distance`, "
            "`interact_distance`, `min_idle_ms`, `max_idle_ms`, `min_behavior_ms`, `max_behavior_ms`, "
            "`long_sit_chance`, `long_sit_min_ms`, `long_sit_max_ms`, `dismount_for_interact_chance`, "
            "`mount_min_ms`, `mount_max_ms`, `run_speed`, "
            "`weight_talk_npc`, `weight_pause_npc`, `weight_use_go`, `weight_cast_self`, `weight_cast_go`, "
            "`weight_cast_npc`, `weight_sit`, `weight_dance`, `weight_mount`, `weight_wander`, `weight_pause`, "
            "`allow_say_text`, `debug` "
            "FROM `mod_fake_player_ambience_profile`"))
        {
            do
            {
                Field* fields = result->Fetch();
                uint8 i = 0;

                Profile row;
                row.entry = fields[i++].Get<uint32>();
                row.enabled = fields[i++].Get<bool>();
                row.name = fields[i++].Get<std::string>();
                row.scanRadius = fields[i++].Get<float>();
                row.homeRadius = fields[i++].Get<float>();
                row.wanderDistance = fields[i++].Get<float>();
                row.interactDistance = fields[i++].Get<float>();
                row.minIdleMs = fields[i++].Get<uint32>();
                row.maxIdleMs = fields[i++].Get<uint32>();
                row.minBehaviorMs = fields[i++].Get<uint32>();
                row.maxBehaviorMs = fields[i++].Get<uint32>();
                row.longSitChance = fields[i++].Get<uint8>();
                row.longSitMinMs = fields[i++].Get<uint32>();
                row.longSitMaxMs = fields[i++].Get<uint32>();
                row.dismountForInteractChance = fields[i++].Get<uint8>();
                row.mountMinMs = fields[i++].Get<uint32>();
                row.mountMaxMs = fields[i++].Get<uint32>();
                row.runSpeed = fields[i++].Get<float>();
                row.weightTalkNpc = fields[i++].Get<uint16>();
                row.weightPauseNpc = fields[i++].Get<uint16>();
                row.weightUseGo = fields[i++].Get<uint16>();
                row.weightCastSelf = fields[i++].Get<uint16>();
                row.weightCastGo = fields[i++].Get<uint16>();
                row.weightCastNpc = fields[i++].Get<uint16>();
                row.weightSit = fields[i++].Get<uint16>();
                row.weightDance = fields[i++].Get<uint16>();
                row.weightMount = fields[i++].Get<uint16>();
                row.weightWander = fields[i++].Get<uint16>();
                row.weightPause = fields[i++].Get<uint16>();
                row.allowSayText = fields[i++].Get<bool>();
                row.debug = fields[i++].Get<bool>();

                row.scanRadius = std::clamp(row.scanRadius, 5.0f, MARKER_SCAN_MAX_RADIUS);
                row.homeRadius = std::clamp(row.homeRadius, 1.0f, 240.0f);
                row.wanderDistance = std::clamp(row.wanderDistance, 1.0f, 180.0f);
                row.interactDistance = std::clamp(row.interactDistance, 1.0f, 8.0f);
                row.runSpeed = std::clamp(row.runSpeed, 0.25f, 3.0f);
                row.maxIdleMs = std::max(row.maxIdleMs, row.minIdleMs);
                row.maxBehaviorMs = std::max(row.maxBehaviorMs, row.minBehaviorMs);
                row.longSitMaxMs = std::max(row.longSitMaxMs, row.longSitMinMs);
                row.mountMaxMs = std::max(row.mountMaxMs, row.mountMinMs);

                store->profiles[row.entry] = row;
            } while (result->NextRow());
        }

        if (QueryResult result = WorldDatabase.Query(
            "SELECT `entry`, `spell_id`, `weight`, `min_level`, `max_level` "
            "FROM `mod_fake_player_ambience_mount` WHERE `enabled` = 1"))
        {
            do
            {
                Field* fields = result->Fetch();
                uint8 i = 0;

                uint32 entry = fields[i++].Get<uint32>();
                MountRow row;
                row.spellId = fields[i++].Get<uint32>();
                row.weight = fields[i++].Get<uint16>();
                row.minLevel = fields[i++].Get<uint8>();
                row.maxLevel = fields[i++].Get<uint8>();

                if (row.spellId && row.weight)
                    store->mounts[entry].push_back(row);
                else
                    LOG_ERROR(LOG_FILTER, "Skipping fake-player mount row with empty spell/weight: entry={} spell_id={} weight={}", entry, row.spellId, row.weight);
            } while (result->NextRow());
        }

        if (QueryResult result = WorldDatabase.Query(
            "SELECT `entry`, `behavior`, `spell_id`, `target_entry`, `weight`, "
            "`min_duration_ms`, `max_duration_ms`, `emote_state`, `triggered`, `cooldown_ms` "
            "FROM `mod_fake_player_ambience_spell` WHERE `enabled` = 1"))
        {
            do
            {
                Field* fields = result->Fetch();
                uint8 i = 0;

                uint32 entry = fields[i++].Get<uint32>();
                SpellRow row;
                row.behavior = fields[i++].Get<uint32>();
                row.spellId = fields[i++].Get<uint32>();
                row.targetEntry = fields[i++].Get<uint32>();
                row.weight = fields[i++].Get<uint16>();
                row.minDurationMs = fields[i++].Get<uint32>();
                row.maxDurationMs = fields[i++].Get<uint32>();
                row.emoteState = fields[i++].Get<uint32>();
                row.triggered = fields[i++].Get<bool>();
                row.cooldownMs = fields[i++].Get<uint32>();
                row.maxDurationMs = std::max(row.maxDurationMs, row.minDurationMs);

                if (row.spellId && row.weight)
                    store->spells[entry].push_back(row);
                else
                    LOG_ERROR(LOG_FILTER, "Skipping fake-player spell row with empty spell/weight: entry={} behavior={} spell_id={} weight={}", entry, row.behavior, row.spellId, row.weight);
            } while (result->NextRow());
        }

        if (QueryResult result = WorldDatabase.Query(
            "SELECT `go_entry`, `go_type`, `weight`, `stand_distance` "
            "FROM `mod_fake_player_ambience_go_target` WHERE `enabled` = 1"))
        {
            do
            {
                Field* fields = result->Fetch();
                uint8 i = 0;

                GoTarget row;
                row.goEntry = fields[i++].Get<uint32>();
                row.goType = fields[i++].Get<int16>();
                row.weight = fields[i++].Get<uint16>();
                row.standDistance = std::clamp(fields[i++].Get<float>(), 1.0f, 8.0f);

                if (row.weight)
                    store->goTargets.push_back(row);
            } while (result->NextRow());
        }

        if (QueryResult result = WorldDatabase.Query(
            "SELECT `creature_entry`, `required_npcflag`, `weight`, `stand_distance` "
            "FROM `mod_fake_player_ambience_npc_target` WHERE `enabled` = 1"))
        {
            do
            {
                Field* fields = result->Fetch();
                uint8 i = 0;

                NpcTarget row;
                row.creatureEntry = fields[i++].Get<uint32>();
                row.requiredNpcFlag = fields[i++].Get<uint32>();
                row.weight = fields[i++].Get<uint16>();
                row.standDistance = std::clamp(fields[i++].Get<float>(), 1.0f, 8.0f);

                if (row.weight)
                    store->npcTargets.push_back(row);
            } while (result->NextRow());
        }

        if (QueryResult result = WorldDatabase.Query(
            "SELECT `entry`, `behavior`, `chat_mode`, `weight`, `text` "
            "FROM `mod_fake_player_ambience_text` WHERE `enabled` = 1"))
        {
            do
            {
                Field* fields = result->Fetch();
                uint8 i = 0;

                uint32 entry = fields[i++].Get<uint32>();
                TextRow row;
                row.behavior = fields[i++].Get<uint32>();
                row.chatMode = fields[i++].Get<uint8>();
                row.weight = fields[i++].Get<uint16>();
                row.text = fields[i++].Get<std::string>();

                if (row.weight && !row.text.empty())
                    store->texts[entry].push_back(row);
            } while (result->NextRow());
        }

        {
            std::lock_guard<std::mutex> lock(gStoreMutex);
            gStore = store;
        }

        LOG_INFO(LOG_FILTER,
            "Loaded fake-player ambience DB: profiles={} mountEntries={} spellEntries={} goTargets={} npcTargets={} textEntries={}",
            store->profiles.size(),
            store->mounts.size(),
            store->spells.size(),
            store->goTargets.size(),
            store->npcTargets.size(),
            store->texts.size());
    }

    class fake_player_ambience_worldscript : public WorldScript
    {
    public:
        fake_player_ambience_worldscript() : WorldScript("fake_player_ambience_worldscript") {}

        void OnAfterConfigLoad(bool reload) override
        {
            gSettings.Load();

            LOG_INFO(LOG_FILTER,
                "Config: enable={} requireProfile={} makeNonAttackable={} reloadDbOnConfigReload={} debug={} dynamicHomeRebase={}",
                gSettings.enable ? "true" : "false",
                gSettings.requireProfile ? "true" : "false",
                gSettings.makeNonAttackable ? "true" : "false",
                gSettings.reloadDbOnConfigReload ? "true" : "false",
                gSettings.debug ? "true" : "false",
                gSettings.dynamicHomeRebase ? "true" : "false");

            if (reload && gSettings.reloadDbOnConfigReload)
                LoadStore();
        }

        void OnStartup() override
        {
            LoadStore();
        }
    };
}

class npc_fake_player_ambience : public CreatureScript
{
public:
    npc_fake_player_ambience() : CreatureScript(FakePlayerAmbience::SCRIPT_NAME) {}

    bool CanSpawn(Creature const* /*creature*/) const override
    {
        return FakePlayerAmbience::gSettings.enable.load();
    }

    void OnUpdate(Creature* creature, uint32 /*diff*/) override
    {
        if (!FakePlayerAmbience::gSettings.enable.load())
        {
            // A config reload removes existing ambience on its own map thread. Do not delete DB spawns
            // or save a new respawn delay; creation/respawn gates keep them absent while disabled.
            creature->SetVisible(false);
            creature->AddObjectToRemoveList();
        }
    }

    struct npc_fake_player_ambienceAI : public ScriptedAI
    {
        explicit npc_fake_player_ambienceAI(Creature* creature) : ScriptedAI(creature) {}

        EventMap events;
        std::shared_ptr<FakePlayerAmbience::Store const> store;
        FakePlayerAmbience::Profile profile;

        Position originalHome;
        Position home;
        Position routeStartPosition;
        Position currentSegmentStart;
        Position currentSegmentDest;
        Position watchdogLastPosition;

        bool active = false;
        bool homeInitialized = false;
        bool routeActive = false;
        bool currentSegmentValid = false;
        bool hearthPending = false;

        uint32 forcedBehavior = FakePlayerAmbience::BEHAVIOR_NONE;
        uint32 routePurpose = FakePlayerAmbience::ROUTE_NONE;
        uint32 routeBehavior = FakePlayerAmbience::BEHAVIOR_NONE;
        ObjectGuid routeTargetGuid;
        bool routeTargetIsGo = false;
        float routeInteractionDistance = 0.0f;
        uint32 routeSpellId = 0;
        uint32 routeEmoteState = 0;
        bool routeSpellTriggered = true;
        uint32 routeSpellCooldownMs = 0;
        uint32 routeActionDurationMinMs = 0;
        uint32 routeActionDurationMaxMs = 0;

        ObjectGuid committedTargetGuid;
        Position committedTargetPosition;
        bool committedTargetIsGo = false;
        uint32 committedBehavior = FakePlayerAmbience::BEHAVIOR_NONE;
        float committedStandDistance = 0.0f;
        uint32 committedSpellId = 0;
        uint32 committedEmoteState = 0;
        bool committedSpellTriggered = true;
        uint32 committedSpellCooldownMs = 0;
        uint32 committedActionDurationMinMs = 0;
        uint32 committedActionDurationMaxMs = 0;
        uint32 committedStartedMs = 0;
        float committedLastDistance2d = 0.0f;
        uint8 committedAttempts = 0;
        bool committedActive = false;

        std::vector<Position> route;
        std::size_t routeIndex = 0;
        uint8 routeStalls = 0;
        uint8 mountStartRetries = 0;

        uint32 spawnMs = 0;
        uint32 lastMoveSuccessMs = 0;
        uint32 lastAnyProgressMs = 0;
        uint32 lastHardResetMs = 0;
        uint32 segmentStartMs = 0;
        uint32 watchdogLastSampleMs = 0;
        uint32 watchdogStallMs = 0;
        uint32 lastHomeRebaseMs = 0;
        uint32 lastHearthstoneMs = 0;
        uint32 mountHoldUntilMs = 0;

        uint16 consecutivePlanFailures = 0;
        uint16 consecutiveMovementFailures = 0;
        uint8 stationaryChain = 0;
        FakePlayerAmbience::Persona currentPersona = FakePlayerAmbience::PERSONA_TRADER;
        uint64 personaSlot = std::numeric_limits<uint64>::max();
        uint64 personaNextChangeSeconds = 0;
        ObjectGuid conversationPartnerGuid;
        FakePlayerAmbience::ConversationState conversationState = FakePlayerAmbience::CONVERSATION_NONE;
        bool conversationInitiator = false;
        uint32 conversationExpiresMs = 0;
        uint32 nextConversationAttemptMs = 0;
        uint8 conversationExchangesRemaining = 0;
        uint32 actionPulseBehavior = FakePlayerAmbience::BEHAVIOR_NONE;
        uint32 actionPulseSpellId = 0;
        bool actionPulseTriggered = true;
        uint8 actionPulsesRemaining = 0;
        uint32 queuedPostActionBehavior = FakePlayerAmbience::BEHAVIOR_NONE;
        bool lastCompletedErrandWasMailbox = false;

        uint32 indoorsTimer = 0;
        uint32 outdoorsTimer = 0;
        uint32 indoorOutdoorSampleMs = 0;

        mutable uint32 visiblePlayerCacheMs = 0;
        mutable bool visiblePlayerCacheValue = true;

        struct FakePlayerCrowdActor
        {
            Position position;
            ObjectGuid committedTargetGuid;
            ObjectGuid conversationPartnerGuid;
        };

        mutable bool fakePlayerCrowdSnapshotActive = false;
        mutable std::vector<FakePlayerCrowdActor> fakePlayerCrowdSnapshot;

        std::unordered_map<uint32, uint32> localSpellCooldowns;
        std::unordered_map<ObjectGuid, uint32> recentMarkerCooldowns;
        std::unordered_map<ObjectGuid, uint32> failedMarkerCooldowns;
        std::unordered_map<uint32, uint32> recentGoTypeCooldowns;
        std::unordered_map<ObjectGuid, uint32> recentConversationPartners;

        struct BehaviorChoice
        {
            uint32 behavior = FakePlayerAmbience::BEHAVIOR_NONE;
            uint32 weight = 0;
            uint32 spellId = 0;
            uint32 emoteState = 0;
            bool triggered = true;
            uint32 cooldownMs = 0;
            uint32 durationMinMs = 0;
            uint32 durationMaxMs = 0;
        };

        struct MarkerCandidate
        {
            WorldObject* target = nullptr;
            bool isGo = false;
            uint32 targetEntry = 0;
            float standDistance = 0.0f;
            float distance = 0.0f;
            uint32 selectionWeight = 0;
            uint16 ruleWeight = 0;
            bool ruleIsSpecific = false;
            bool targetIsFakePlayer = false;
            BehaviorChoice action;
        };

        bool DebugEnabled() const
        {
            return FakePlayerAmbience::gSettings.debug || profile.debug;
        }

        uint32 NowMs() const
        {
            return GameTime::GetGameTimeMS().count();
        }

        static bool IsExpired(uint32 now, uint32 expiryMs)
        {
            return int32(now - expiryMs) >= 0;
        }

        void InitializeAI() override
        {
            ScriptedAI::InitializeAI();
            InitializeFakePlayer();
        }

        void JustRespawned() override
        {
            InitializeFakePlayer();
        }

        void Reset() override
        {
            EndConversation(true, false, false);
            SeedIndoorOutdoorState();
            me->AttackStop();
            me->CombatStop(true);
            me->SetReactState(REACT_PASSIVE);
            ClearVisualState();
            ClearRouteState();
            ClearCommittedMarkerState();
            consecutivePlanFailures = 0;
            consecutiveMovementFailures = 0;
            stationaryChain = 0;
            queuedPostActionBehavior = FakePlayerAmbience::BEHAVIOR_NONE;

            events.Reset();

            if (active)
                ScheduleNextDecision(RandomIdleDelay());
        }

        void DamageTaken(Unit* /*attacker*/, uint32& damage, DamageEffectType /*damageType*/, SpellSchoolMask /*schoolMask*/) override
        {
            if (FakePlayerAmbience::gSettings.makeNonAttackable)
                damage = 0;
        }

        void JustEngagedWith(Unit* /*who*/) override
        {
            EndConversation(true, false, false);
            me->AttackStop();
            me->CombatStop(true);
            me->SetReactState(REACT_PASSIVE);
            AbortRoute("combat interrupt", true);
            ScheduleNextDecision(1000);
        }

        void JustDied(Unit* /*killer*/) override
        {
            EndConversation(true, false, false);
            StopEverything(true);
        }

        void MovementInform(uint32 type, uint32 pointId) override
        {
            if (type != POINT_MOTION_TYPE || pointId != FakePlayerAmbience::POINT_ROUTE)
                return;

            if (!routeActive)
                return;

            FinishCurrentSegment(true);
            ++routeIndex;
            MoveNextRouteSegment(true);
        }

        void SetData(uint32 type, uint32 data) override
        {
            if (type == FakePlayerAmbience::DATA_CONVERSATION_BEGIN)
            {
                BeginConversationAsRecipient(data);
                return;
            }

            if (type == FakePlayerAmbience::DATA_CONVERSATION_CUE)
            {
                QueueConversationReply(data);
                return;
            }

            if (type == FakePlayerAmbience::DATA_FORCE_BEHAVIOR)
            {
                forcedBehavior = data;
                StopEverything(false);
                events.ScheduleEvent(FakePlayerAmbience::EVENT_DECIDE, 1ms);
                return;
            }

            if (type == FakePlayerAmbience::DATA_STOP_BEHAVIOR)
            {
                forcedBehavior = FakePlayerAmbience::BEHAVIOR_NONE;
                StopEverything(true);
                ScheduleNextDecision(2000);
            }
        }

        uint32 GetData(uint32 type = 0) const override
        {
            if (type == FakePlayerAmbience::DATA_CURRENT_PERSONA)
                return uint32(currentPersona);

            if (type == FakePlayerAmbience::DATA_PERSONA_SECONDS_REMAINING)
            {
                uint64 const nowSeconds = uint64(GameTime::GetGameTime().count());
                if (personaNextChangeSeconds <= nowSeconds)
                    return 0;
                return uint32(std::min<uint64>(personaNextChangeSeconds - nowSeconds, std::numeric_limits<uint32>::max()));
            }

            if (type == FakePlayerAmbience::DATA_CONVERSATION_AVAILABLE)
                return CanAcceptConversation(false) ? 1u : 0u;

            if (type == FakePlayerAmbience::DATA_CONVERSATION_STATE)
                return uint32(conversationState);

            return 0;
        }

        void SetGUID(ObjectGuid const& guid, int32 type = 0) override
        {
            if (type == int32(FakePlayerAmbience::DATA_CONVERSATION_REQUEST) ||
                type == int32(FakePlayerAmbience::DATA_CONVERSATION_FORCE_REQUEST))
            {
                AcceptConversationRequest(guid, type == int32(FakePlayerAmbience::DATA_CONVERSATION_FORCE_REQUEST));
                return;
            }

            if (type == int32(FakePlayerAmbience::DATA_CONVERSATION_RELEASE_ABORT) ||
                type == int32(FakePlayerAmbience::DATA_CONVERSATION_RELEASE_COMPLETE))
            {
                if (guid == conversationPartnerGuid)
                {
                    bool const completed = type == int32(FakePlayerAmbience::DATA_CONVERSATION_RELEASE_COMPLETE);
                    EndConversation(false, completed, true);
                }
            }
        }

        ObjectGuid GetGUID(int32 type = 0) const override
        {
            if (type == FakePlayerAmbience::DATA_COMMITTED_MARKER && committedActive)
                return committedTargetGuid;

            if (type == FakePlayerAmbience::DATA_CONVERSATION_PARTNER)
                return conversationPartnerGuid;

            return ObjectGuid::Empty;
        }

        void UpdateAI(uint32 diff) override
        {
            if (!active || !FakePlayerAmbience::gSettings.enable)
                return;

            if (!me->IsAlive())
                return;

            UpdateIndoorOutdoorState(diff);

            if (me->IsInCombat())
            {
                EndConversation(true, false, false);
                me->AttackStop();
                me->CombatStop(true);
                me->SetReactState(REACT_PASSIVE);
            }

            if (DismountIfIndoors())
            {
                AbortRoute("indoor dismount", true);
                ScheduleNextDecision(1000);
                return;
            }

            events.Update(diff);

            while (uint32 eventId = events.ExecuteEvent())
            {
                switch (eventId)
                {
                case FakePlayerAmbience::EVENT_DECIDE:
                    DecideNextBehavior();
                    break;
                case FakePlayerAmbience::EVENT_MOVEMENT_TIMEOUT:
                    HandleSegmentFailed("movement timeout");
                    break;
                case FakePlayerAmbience::EVENT_MOVEMENT_WATCHDOG:
                    MovementWatchdogTick();
                    break;
                case FakePlayerAmbience::EVENT_ACTION_DONE:
                    FinishAction();
                    break;
                case FakePlayerAmbience::EVENT_START_MOUNT_ROUTE:
                    StartMountedRouteAfterCast();
                    break;
                case FakePlayerAmbience::EVENT_HEARTHSTONE_TELEPORT:
                    FinishForcedHearthstoneTeleport();
                    break;
                case FakePlayerAmbience::EVENT_ACTION_PULSE:
                    RunActionPulse();
                    break;
                case FakePlayerAmbience::EVENT_CONVERSATION_TIMEOUT:
                    EndConversation(true, false, true);
                    break;
                case FakePlayerAmbience::EVENT_CONVERSATION_CUE:
                    RunConversationCue();
                    break;
                case FakePlayerAmbience::EVENT_CONVERSATION_REPLY:
                    RunConversationReply();
                    break;
                case FakePlayerAmbience::EVENT_CONVERSATION_DONE:
                    EndConversation(true, true, true);
                    break;
                default:
                    break;
                }
            }

            RecoverIfIdleAndEventless();
        }

        bool RefreshStoreAndProfile()
        {
            store = FakePlayerAmbience::GetStoreSnapshot();
            if (!store)
                return false;

            FakePlayerAmbience::Profile const* loaded = FakePlayerAmbience::FindProfile(*store, me->GetEntry());
            if (!loaded)
            {
                if (FakePlayerAmbience::gSettings.requireProfile)
                    return false;

                profile = FakePlayerAmbience::Profile();
                profile.entry = me->GetEntry();
                profile.name = "implicit-default";
                return true;
            }

            profile = *loaded;
            return profile.enabled;
        }

        void InitializeFakePlayer()
        {
            active = false;

            if (!FakePlayerAmbience::gSettings.enable)
                return;

            if (!RefreshStoreAndProfile())
            {
                LOG_DEBUG(FakePlayerAmbience::LOG_FILTER, "Fake-player ambience inactive for entry={} guid={}", me->GetEntry(), me->GetGUID().ToString());
                return;
            }

            if (!homeInitialized)
            {
                originalHome = me->GetHomePosition();
                home = originalHome;
                homeInitialized = true;
            }
            else
            {
                home = me->GetHomePosition();
            }

            me->SetReactState(REACT_PASSIVE);
            me->AttackStop();
            me->CombatStop(true);
            me->SetSpeed(MOVE_RUN, profile.runSpeed, true);

            if (FakePlayerAmbience::gSettings.makeNonAttackable)
                me->SetUnitFlag(UNIT_FLAG_NON_ATTACKABLE);

            uint32 const now = NowMs();
            spawnMs = now;
            lastMoveSuccessMs = now;
            lastAnyProgressMs = now;
            lastHomeRebaseMs = now;
            nextConversationAttemptMs = now + FakePlayerAmbience::RandomMs(
                FakePlayerAmbience::CONVERSATION_INITIAL_ATTEMPT_MIN_MS,
                FakePlayerAmbience::CONVERSATION_INITIAL_ATTEMPT_MAX_MS);
            visiblePlayerCacheMs = 0;
            RefreshTemporaryPersona();
            active = true;

            if (DebugEnabled())
            {
                LOG_INFO(FakePlayerAmbience::LOG_FILTER,
                    "Initialized fake-player ambience rewrite: entry={} guid={} profile='{}'",
                    me->GetEntry(), me->GetGUID().ToString(), profile.name);
            }

            Reset();
        }

        void SeedIndoorOutdoorState()
        {
            indoorOutdoorSampleMs = 0;

            if (!sWorld->getBoolConfig(CONFIG_VMAP_INDOOR_CHECK))
            {
                indoorsTimer = 0;
                outdoorsTimer = FakePlayerAmbience::INDOOR_MOUNT_CONFIRM_MS;
                return;
            }

            if (me->IsOutdoors())
            {
                indoorsTimer = 0;
                outdoorsTimer = FakePlayerAmbience::INDOOR_MOUNT_CONFIRM_MS;
            }
            else
            {
                indoorsTimer = FakePlayerAmbience::INDOOR_MOUNT_CONFIRM_MS;
                outdoorsTimer = 0;
            }
        }

        void UpdateIndoorOutdoorState(uint32 diff)
        {
            if (!sWorld->getBoolConfig(CONFIG_VMAP_INDOOR_CHECK))
            {
                indoorsTimer = 0;
                outdoorsTimer = FakePlayerAmbience::INDOOR_MOUNT_CONFIRM_MS;
                indoorOutdoorSampleMs = 0;
                return;
            }

            indoorOutdoorSampleMs = std::min<uint32>(indoorOutdoorSampleMs + diff, FakePlayerAmbience::INDOOR_MOUNT_CONFIRM_MS);
            if (indoorOutdoorSampleMs < FakePlayerAmbience::INDOOR_OUTDOOR_SAMPLE_MS)
                return;

            uint32 const elapsedMs = indoorOutdoorSampleMs;
            indoorOutdoorSampleMs = 0;

            if (me->IsOutdoors())
            {
                indoorsTimer = 0;
                outdoorsTimer = std::min<uint32>(outdoorsTimer + elapsedMs, FakePlayerAmbience::INDOOR_MOUNT_CONFIRM_MS);
            }
            else
            {
                indoorsTimer = std::min<uint32>(indoorsTimer + elapsedMs, FakePlayerAmbience::INDOOR_MOUNT_CONFIRM_MS);
                outdoorsTimer = 0;
            }
        }

        bool IsConfirmedIndoorsForMount() const
        {
            return sWorld->getBoolConfig(CONFIG_VMAP_INDOOR_CHECK) &&
                indoorsTimer >= FakePlayerAmbience::INDOOR_MOUNT_CONFIRM_MS &&
                outdoorsTimer == 0;
        }

        bool CanUseMountHere() const
        {
            return !sWorld->getBoolConfig(CONFIG_VMAP_INDOOR_CHECK) || me->IsOutdoors();
        }

        bool IsMountedNow() const
        {
            return me->HasAuraType(SPELL_AURA_MOUNTED) || me->IsMounted();
        }

        void DismountNow()
        {
            mountHoldUntilMs = 0;
            if (me->HasAuraType(SPELL_AURA_MOUNTED))
                me->RemoveAurasByType(SPELL_AURA_MOUNTED);
            if (me->IsMounted())
                me->Dismount();
        }

        void StartMountHold()
        {
            uint32 minMs = std::max<uint32>(profile.mountMinMs, 5000);
            uint32 maxMs = std::max<uint32>(profile.mountMaxMs, minMs);
            minMs = uint32(std::max<float>(1000.0f, float(minMs) * frand(0.85f, 1.10f)));
            maxMs = uint32(std::max<float>(float(minMs), float(maxMs) * frand(0.95f, 1.25f)));
            mountHoldUntilMs = NowMs() + FakePlayerAmbience::RandomMs(minMs, maxMs);
        }

        void EnsureMountHoldStarted()
        {
            if (!mountHoldUntilMs || IsExpired(NowMs(), mountHoldUntilMs))
                StartMountHold();
        }

        bool MountHoldExpired() const
        {
            return !mountHoldUntilMs || IsExpired(NowMs(), mountHoldUntilMs);
        }

        bool ShouldKeepMounted() const
        {
            return IsMountedNow() && CanUseMountHere() && !MountHoldExpired();
        }

        bool DismountIfIndoors()
        {
            if (!me->HasAuraType(SPELL_AURA_MOUNTED) && !me->IsMounted())
                return false;
            if (!IsConfirmedIndoorsForMount())
                return false;

            me->RemoveAurasWithAttribute(SPELL_ATTR0_ONLY_OUTDOORS);
            DismountNow();
            return true;
        }

        bool HasRealPlayerNearby(float radius) const
        {
            if (!me->GetMap() || radius <= 0.0f)
                return true;

            uint32 const now = NowMs();
            if (visiblePlayerCacheMs && now - visiblePlayerCacheMs <= FakePlayerAmbience::VISIBLE_PLAYER_CACHE_MS)
                return visiblePlayerCacheValue;

            std::list<Player*> players;
            Acore::AnyPlayerInObjectRangeCheck check(me, radius);
            Acore::PlayerListSearcher<Acore::AnyPlayerInObjectRangeCheck> searcher(me, players, check);
            Cell::VisitObjects(me, searcher, radius);

            visiblePlayerCacheMs = now;
            visiblePlayerCacheValue = !players.empty();
            return visiblePlayerCacheValue;
        }

        void ClearVisualState()
        {
            events.CancelEvent(FakePlayerAmbience::EVENT_ACTION_PULSE);
            actionPulseBehavior = FakePlayerAmbience::BEHAVIOR_NONE;
            actionPulseSpellId = 0;
            actionPulseTriggered = true;
            actionPulsesRemaining = 0;
            me->SetUInt32Value(UNIT_NPC_EMOTESTATE, 0);
            if (!me->IsStandState())
                me->SetStandState(UNIT_STAND_STATE_STAND);
            if (me->IsNonMeleeSpellCast(false))
                me->InterruptNonMeleeSpells(false);
        }

        void StopMotionIdle()
        {
            me->GetMotionMaster()->Clear(false);
            me->StopMoving();
            me->GetMotionMaster()->MoveIdle();
        }

        void StopEverything(bool clearForced)
        {
            EndConversation(true, false, false);
            events.Reset();
            ClearVisualState();
            StopMotionIdle();
            ClearRouteState();
            ClearCommittedMarkerState();
            hearthPending = false;
            queuedPostActionBehavior = FakePlayerAmbience::BEHAVIOR_NONE;
            if (clearForced)
                forcedBehavior = FakePlayerAmbience::BEHAVIOR_NONE;
        }

        void ClearRouteState()
        {
            routeActive = false;
            currentSegmentValid = false;
            routePurpose = FakePlayerAmbience::ROUTE_NONE;
            routeBehavior = FakePlayerAmbience::BEHAVIOR_NONE;
            routeTargetGuid.Clear();
            routeTargetIsGo = false;
            routeInteractionDistance = 0.0f;
            routeSpellId = 0;
            routeEmoteState = 0;
            routeSpellTriggered = true;
            routeSpellCooldownMs = 0;
            routeActionDurationMinMs = 0;
            routeActionDurationMaxMs = 0;
            route.clear();
            routeIndex = 0;
            routeStalls = 0;
            mountStartRetries = 0;
            events.CancelEvent(FakePlayerAmbience::EVENT_MOVEMENT_TIMEOUT);
            events.CancelEvent(FakePlayerAmbience::EVENT_MOVEMENT_WATCHDOG);
        }

        void ClearCommittedMarkerState()
        {
            committedTargetGuid.Clear();
            committedTargetPosition.Relocate(0.0f, 0.0f, 0.0f, 0.0f);
            committedTargetIsGo = false;
            committedBehavior = FakePlayerAmbience::BEHAVIOR_NONE;
            committedStandDistance = 0.0f;
            committedSpellId = 0;
            committedEmoteState = 0;
            committedSpellTriggered = true;
            committedSpellCooldownMs = 0;
            committedActionDurationMinMs = 0;
            committedActionDurationMaxMs = 0;
            committedStartedMs = 0;
            committedLastDistance2d = 0.0f;
            committedAttempts = 0;
            committedActive = false;
        }

        float DistanceToTarget2d(WorldObject const* target) const
        {
            if (!target)
                return std::numeric_limits<float>::max();

            return FakePlayerAmbience::Distance2d(
                me->GetPositionX(), me->GetPositionY(),
                target->GetPositionX(), target->GetPositionY());
        }

        bool IsCommittedMarkerTarget(ObjectGuid const& guid, bool isGo) const
        {
            return committedActive && !guid.IsEmpty() && guid == committedTargetGuid && isGo == committedTargetIsGo;
        }

        bool CurrentRouteUsesCommittedMarker() const
        {
            return IsCommittedMarkerTarget(routeTargetGuid, routeTargetIsGo);
        }

        void CommitMarkerTarget(MarkerCandidate const& candidate)
        {
            if (!candidate.target || candidate.action.behavior == FakePlayerAmbience::BEHAVIOR_NONE)
            {
                ClearCommittedMarkerState();
                return;
            }

            committedTargetGuid = candidate.target->GetGUID();
            committedTargetPosition.Relocate(
                candidate.target->GetPositionX(),
                candidate.target->GetPositionY(),
                candidate.target->GetPositionZ(),
                candidate.target->GetOrientation());
            committedTargetIsGo = candidate.isGo;
            committedBehavior = candidate.action.behavior;
            committedStandDistance = candidate.standDistance;
            committedSpellId = candidate.action.spellId;
            committedEmoteState = candidate.action.emoteState;
            committedSpellTriggered = candidate.action.triggered;
            committedSpellCooldownMs = candidate.action.cooldownMs;
            committedActionDurationMinMs = candidate.action.durationMinMs;
            committedActionDurationMaxMs = candidate.action.durationMaxMs;
            committedStartedMs = NowMs();
            committedLastDistance2d = DistanceToTarget2d(candidate.target);
            committedAttempts = 0;
            committedActive = true;

            if (DebugEnabled())
            {
                LOG_INFO(FakePlayerAmbience::LOG_FILTER,
                    "Committed fake-player marker: entry={} guid={} target={} behavior={} distance={}",
                    me->GetEntry(), me->GetGUID().ToString(), committedTargetGuid.ToString(), committedBehavior, committedLastDistance2d);
            }
        }

        bool UpdateCommittedMarkerProgress(WorldObject* target, bool countNoProgress, char const* reason)
        {
            if (!committedActive)
                return false;

            float const distance = DistanceToTarget2d(target);
            if (!std::isfinite(distance))
            {
                AbandonCommittedMarker(reason ? reason : "invalid target distance", false);
                return false;
            }

            if (!std::isfinite(committedLastDistance2d) ||
                committedLastDistance2d <= 0.0f ||
                committedLastDistance2d - distance >= FakePlayerAmbience::MARKER_COMMITTED_MIN_PROGRESS)
            {
                committedLastDistance2d = distance;
                committedAttempts = 0;
                return true;
            }

            if (!countNoProgress)
                return true;

            if (committedAttempts < std::numeric_limits<uint8>::max())
                ++committedAttempts;

            if (DebugEnabled())
            {
                LOG_INFO(FakePlayerAmbience::LOG_FILTER,
                    "Committed fake-player marker did not progress: entry={} guid={} target={} distance={} lastDistance={} attempts={} reason={}",
                    me->GetEntry(), me->GetGUID().ToString(), committedTargetGuid.ToString(), distance, committedLastDistance2d, committedAttempts, reason ? reason : "unknown");
            }

            if (committedAttempts >= FakePlayerAmbience::MARKER_COMMITTED_MAX_NON_PROGRESS)
            {
                AbandonCommittedMarker(reason ? reason : "committed marker non-progress", true);
                return false;
            }

            return true;
        }

        uint32 RandomProfileRangeMs(uint32 minMs, uint32 maxMs, float minJitter = 0.90f, float maxJitter = 1.20f) const
        {
            minMs = std::max<uint32>(minMs, FakePlayerAmbience::gSettings.minDecisionDelayMs);
            maxMs = std::max<uint32>(maxMs, minMs);

            uint32 const jitteredMin = uint32(std::max<float>(float(FakePlayerAmbience::gSettings.minDecisionDelayMs), float(minMs) * frand(minJitter, 1.05f)));
            uint32 const jitteredMax = uint32(std::max<float>(float(jitteredMin), float(maxMs) * frand(0.95f, maxJitter)));
            return FakePlayerAmbience::RandomMs(jitteredMin, jitteredMax);
        }

        uint32 RandomIdleDelay(float minScale = 1.0f, float maxScale = 1.0f) const
        {
            uint32 minMs = std::max<uint32>(profile.minIdleMs, FakePlayerAmbience::gSettings.minDecisionDelayMs);
            uint32 maxMs = std::max<uint32>(profile.maxIdleMs, minMs);

            minMs = uint32(std::max<float>(float(FakePlayerAmbience::gSettings.minDecisionDelayMs), float(minMs) * minScale));
            maxMs = uint32(std::max<float>(float(minMs), float(maxMs) * maxScale));

            bool const visible = HasRealPlayerNearby(FakePlayerAmbience::VISIBLE_PLAYER_LOD_RADIUS);
            return RandomProfileRangeMs(minMs, maxMs, visible ? 0.70f : 0.90f, visible ? 1.10f : 1.30f);
        }

        void ScheduleNextDecision()
        {
            ScheduleNextDecision(RandomIdleDelay());
        }

        void ScheduleNextDecision(uint32 delayMs)
        {
            delayMs = std::max(delayMs, FakePlayerAmbience::gSettings.minDecisionDelayMs);
            delayMs = std::min(delayMs, FakePlayerAmbience::gSettings.maxDecisionDelayMs);
            events.CancelEvent(FakePlayerAmbience::EVENT_DECIDE);
            events.ScheduleEvent(FakePlayerAmbience::EVENT_DECIDE, Milliseconds(delayMs));
        }

        void RecoverIfIdleAndEventless()
        {
            if (!active || !FakePlayerAmbience::gSettings.enable)
                return;
            if (!events.Empty())
                return;
            if (conversationState != FakePlayerAmbience::CONVERSATION_NONE)
            {
                EndConversation(true, false, true);
                return;
            }
            if (routeActive)
            {
                AbortRoute("eventless active route", false);
                ScheduleNextDecision(500);
                return;
            }
            ScheduleNextDecision(1000);
        }

        bool IsSpellOnLocalCooldown(uint32 spellId)
        {
            if (!spellId)
                return false;

            auto itr = localSpellCooldowns.find(spellId);
            if (itr == localSpellCooldowns.end())
                return false;

            if (!IsExpired(NowMs(), itr->second))
                return true;

            localSpellCooldowns.erase(itr);
            return false;
        }

        void SetLocalSpellCooldown(uint32 spellId, uint32 cooldownMs)
        {
            if (spellId && cooldownMs)
                localSpellCooldowns[spellId] = NowMs() + cooldownMs;
        }

        void PruneRecentMarkers(uint32 now)
        {
            for (auto itr = recentMarkerCooldowns.begin(); itr != recentMarkerCooldowns.end();)
            {
                if (IsExpired(now, itr->second))
                    itr = recentMarkerCooldowns.erase(itr);
                else
                    ++itr;
            }
        }

        void PruneFailedMarkers(uint32 now)
        {
            for (auto itr = failedMarkerCooldowns.begin(); itr != failedMarkerCooldowns.end();)
            {
                if (IsExpired(now, itr->second))
                    itr = failedMarkerCooldowns.erase(itr);
                else
                    ++itr;
            }
        }

        bool IsRecentMarker(ObjectGuid const& guid)
        {
            if (guid.IsEmpty())
                return false;

            auto itr = recentMarkerCooldowns.find(guid);
            if (itr == recentMarkerCooldowns.end())
                return false;

            uint32 const now = NowMs();
            if (!IsExpired(now, itr->second))
                return true;

            recentMarkerCooldowns.erase(itr);
            return false;
        }

        void MarkRecentMarker(ObjectGuid const& guid)
        {
            if (guid.IsEmpty())
                return;

            uint32 const now = NowMs();
            if (recentMarkerCooldowns.size() >= FakePlayerAmbience::MARKER_RECENT_PRUNE_THRESHOLD)
                PruneRecentMarkers(now);

            recentMarkerCooldowns[guid] = now + FakePlayerAmbience::MARKER_RECENT_REJECT_MS;
        }

        bool IsRecentGoType(uint32 goType)
        {
            auto itr = recentGoTypeCooldowns.find(goType);
            if (itr == recentGoTypeCooldowns.end())
                return false;

            uint32 const now = NowMs();
            if (!IsExpired(now, itr->second))
                return true;

            recentGoTypeCooldowns.erase(itr);
            return false;
        }

        void MarkRecentGoType(uint32 goType)
        {
            recentGoTypeCooldowns[goType] = NowMs() + FakePlayerAmbience::MARKER_GO_TYPE_RECENT_REJECT_MS;
        }

        uint64 StablePersonaHash(uint64 salt) const
        {
            uint64 value = me->GetGUID().GetRawValue() ^ (uint64(me->GetEntry()) << 32) ^ salt;
            value += 0x9E3779B97F4A7C15ULL;
            value = (value ^ (value >> 30)) * 0xBF58476D1CE4E5B9ULL;
            value = (value ^ (value >> 27)) * 0x94D049BB133111EBULL;
            return value ^ (value >> 31);
        }

        bool HasPersonaTrait(uint64 salt, uint8 chance) const
        {
            return chance >= 100 || (StablePersonaHash(salt) % 100u) < chance;
        }

        void RefreshTemporaryPersona()
        {
            uint32 const durationSeconds = FakePlayerAmbience::PERSONA_MIN_SECONDS +
                uint32(StablePersonaHash(0x504552534F4E4144ULL) %
                    (FakePlayerAmbience::PERSONA_MAX_SECONDS - FakePlayerAmbience::PERSONA_MIN_SECONDS + 1u));
            uint64 const phaseSeconds = StablePersonaHash(0x504552534F4E4150ULL) % durationSeconds;
            uint64 const nowSeconds = uint64(GameTime::GetGameTime().count());
            uint64 const slot = (nowSeconds + phaseSeconds) / durationSeconds;

            if (slot != personaSlot)
            {
                uint32 const basePersona = uint32(StablePersonaHash(0x504552534F4E4142ULL) % FakePlayerAmbience::PERSONA_COUNT);
                uint32 const stride = 1u + uint32(StablePersonaHash(0x504552534F4E4153ULL) % (FakePlayerAmbience::PERSONA_COUNT - 1u));
                currentPersona = FakePlayerAmbience::Persona(
                    (basePersona + uint32(slot % FakePlayerAmbience::PERSONA_COUNT) * stride) % FakePlayerAmbience::PERSONA_COUNT);
                personaSlot = slot;

                if (DebugEnabled())
                {
                    LOG_INFO(FakePlayerAmbience::LOG_FILTER,
                        "Fake-player persona rotated: entry={} guid={} persona={}",
                        me->GetEntry(), me->GetGUID().ToString(), FakePlayerAmbience::PersonaName(currentPersona));
                }
            }

            personaNextChangeSeconds = (slot + 1u) * uint64(durationSeconds) - phaseSeconds;
        }

        uint32 ScaleWeightPercent(uint32 weight, uint32 percent) const
        {
            if (!weight || !percent)
                return 0;

            uint64 const scaled = (uint64(weight) * uint64(percent) + 50u) / 100u;
            return std::max<uint32>(1, uint32(std::min<uint64>(scaled, std::numeric_limits<uint32>::max())));
        }

        uint32 PersonaActionWeight(uint32 behavior, uint32 weight) const
        {
            if (!weight)
                return 0;

            uint32 percent = 100;
            switch (currentPersona)
            {
            case FakePlayerAmbience::PERSONA_TRADER:
                if (behavior == FakePlayerAmbience::BEHAVIOR_USE_GO)
                    percent = 180;
                else if (behavior == FakePlayerAmbience::BEHAVIOR_CRAFT || behavior == FakePlayerAmbience::BEHAVIOR_DISENCHANT)
                    percent = 65;
                break;
            case FakePlayerAmbience::PERSONA_CRAFTER:
                if (behavior == FakePlayerAmbience::BEHAVIOR_CRAFT)
                    percent = 250;
                else if (behavior == FakePlayerAmbience::BEHAVIOR_DISENCHANT)
                    percent = 180;
                else if (behavior == FakePlayerAmbience::BEHAVIOR_CAST_SELF)
                    percent = 125;
                break;
            case FakePlayerAmbience::PERSONA_SOCIAL:
                if (behavior == FakePlayerAmbience::BEHAVIOR_TALK_NPC)
                    percent = 220;
                else if (behavior == FakePlayerAmbience::BEHAVIOR_PAUSE_NPC)
                    percent = 160;
                else if (behavior == FakePlayerAmbience::BEHAVIOR_DANCE)
                    percent = 140;
                else if (behavior == FakePlayerAmbience::BEHAVIOR_CONVERSATION)
                    percent = 300;
                break;
            case FakePlayerAmbience::PERSONA_TRAVELER:
                if (behavior == FakePlayerAmbience::BEHAVIOR_PAUSE || behavior == FakePlayerAmbience::BEHAVIOR_SIT ||
                    behavior == FakePlayerAmbience::BEHAVIOR_EAT || behavior == FakePlayerAmbience::BEHAVIOR_DRINK)
                    percent = 55;
                break;
            case FakePlayerAmbience::PERSONA_LOITERER:
                if (behavior == FakePlayerAmbience::BEHAVIOR_PAUSE || behavior == FakePlayerAmbience::BEHAVIOR_SIT)
                    percent = 220;
                else if (behavior == FakePlayerAmbience::BEHAVIOR_EAT || behavior == FakePlayerAmbience::BEHAVIOR_DRINK)
                    percent = 250;
                else if (behavior == FakePlayerAmbience::BEHAVIOR_CRAFT || behavior == FakePlayerAmbience::BEHAVIOR_DISENCHANT)
                    percent = 60;
                break;
            default:
                break;
            }

            return ScaleWeightPercent(weight, percent);
        }

        uint32 PersonaMarkerPlanWeight(uint32 weight) const
        {
            uint32 percent = 100;
            switch (currentPersona)
            {
            case FakePlayerAmbience::PERSONA_TRADER:   percent = 150; break;
            case FakePlayerAmbience::PERSONA_CRAFTER:  percent = 120; break;
            case FakePlayerAmbience::PERSONA_SOCIAL:   percent = 145; break;
            case FakePlayerAmbience::PERSONA_TRAVELER: percent = 65; break;
            case FakePlayerAmbience::PERSONA_LOITERER: percent = 70; break;
            default: break;
            }
            return ScaleWeightPercent(weight, percent);
        }

        uint32 PersonaWanderWeight(uint32 weight) const
        {
            uint32 percent = 100;
            switch (currentPersona)
            {
            case FakePlayerAmbience::PERSONA_TRADER:   percent = 65; break;
            case FakePlayerAmbience::PERSONA_SOCIAL:   percent = 70; break;
            case FakePlayerAmbience::PERSONA_TRAVELER: percent = 190; break;
            case FakePlayerAmbience::PERSONA_LOITERER: percent = 60; break;
            default: break;
            }
            return ScaleWeightPercent(weight, percent);
        }

        uint32 PersonaMountWeight(uint32 weight) const
        {
            uint32 percent = 100;
            switch (currentPersona)
            {
            case FakePlayerAmbience::PERSONA_TRADER:   percent = 75; break;
            case FakePlayerAmbience::PERSONA_CRAFTER:  percent = 75; break;
            case FakePlayerAmbience::PERSONA_SOCIAL:   percent = 65; break;
            case FakePlayerAmbience::PERSONA_TRAVELER: percent = 220; break;
            case FakePlayerAmbience::PERSONA_LOITERER: percent = 35; break;
            default: break;
            }
            return ScaleWeightPercent(weight, percent);
        }

        uint32 ApplyTargetAffinity(uint32 weight, WorldObject const* target) const
        {
            if (!weight || !target)
                return weight;

            // A stable per-actor preference keeps nearby actors from ranking an
            // otherwise-identical set of markers in exactly the same order.
            uint32 const percent = 75u + uint32(StablePersonaHash(target->GetGUID().GetRawValue()) % 51u);
            uint64 const adjusted = (uint64(weight) * uint64(percent)) / 100u;
            return std::max<uint32>(1, uint32(std::min<uint64>(adjusted, std::numeric_limits<uint32>::max())));
        }

        bool IsFailedMarker(ObjectGuid const& guid)
        {
            if (guid.IsEmpty())
                return false;

            auto itr = failedMarkerCooldowns.find(guid);
            if (itr == failedMarkerCooldowns.end())
                return false;

            uint32 const now = NowMs();
            if (!IsExpired(now, itr->second))
                return true;

            failedMarkerCooldowns.erase(itr);
            return false;
        }

        void MarkFailedMarker(ObjectGuid const& guid)
        {
            if (guid.IsEmpty())
                return;

            uint32 const now = NowMs();
            if (failedMarkerCooldowns.size() >= FakePlayerAmbience::MARKER_RECENT_PRUNE_THRESHOLD)
                PruneFailedMarkers(now);

            failedMarkerCooldowns[guid] = now + FakePlayerAmbience::MARKER_FAILED_REJECT_MS;
        }

        void AbandonCommittedMarker(char const* reason, bool blacklist)
        {
            ObjectGuid const guid = committedTargetGuid;
            bool const conversation = committedBehavior == FakePlayerAmbience::BEHAVIOR_CONVERSATION;

            if (DebugEnabled() && committedActive)
            {
                LOG_INFO(FakePlayerAmbience::LOG_FILTER,
                    "Abandoning committed fake-player marker: entry={} guid={} target={} attempts={} reason={}",
                    me->GetEntry(), me->GetGUID().ToString(), guid.ToString(), committedAttempts, reason ? reason : "unknown");
            }

            ClearCommittedMarkerState();

            if (conversation && conversationState != FakePlayerAmbience::CONVERSATION_NONE)
                EndConversation(true, false, false);

            if (blacklist)
                MarkFailedMarker(guid);
        }

        uint32 DistanceSelectionWeight(float distance, float minTravel) const
        {
            if (distance < minTravel)
                return 0;

            // Ambience looks more convincing when bots choose destinations far enough away
            // to imply intent: mailbox, banker, vendor, auctioneer, innkeeper, then action.
            uint32 weight = 3;
            if (distance < FakePlayerAmbience::MARKER_PREFERRED_TRAVEL_MIN)
                weight = 3;
            else if (distance <= FakePlayerAmbience::MARKER_PREFERRED_TRAVEL_MAX)
                weight = 14;
            else if (distance < 120.0f)
                weight = 10;
            else if (distance < 150.0f)
                weight = 6;

            if (currentPersona == FakePlayerAmbience::PERSONA_TRAVELER)
            {
                if (distance >= 40.0f && distance <= 120.0f)
                    weight = ScaleWeightPercent(weight, 140);
                else if (distance < 25.0f)
                    weight = ScaleWeightPercent(weight, 60);
            }

            return weight;
        }

        uint32 SafeMulWeight(uint32 a, uint32 b) const
        {
            uint64 value = uint64(a) * uint64(b);
            return uint32(std::min<uint64>(value, std::numeric_limits<uint32>::max()));
        }

        uint32 RandomActionDuration(uint32 behavior, uint32 minMs = 0, uint32 maxMs = 0) const
        {
            if (!minMs)
                minMs = profile.minBehaviorMs;
            else
                minMs = std::max<uint32>(minMs, std::max<uint32>(500, profile.minBehaviorMs / 2u));

            if (!maxMs)
                maxMs = profile.maxBehaviorMs;
            else
                maxMs = std::max<uint32>(maxMs, minMs);

            if (behavior == FakePlayerAmbience::BEHAVIOR_SIT && profile.longSitChance && roll_chance_i(profile.longSitChance))
            {
                minMs = std::max<uint32>(minMs, profile.longSitMinMs);
                maxMs = std::max<uint32>(maxMs, profile.longSitMaxMs);
            }

            maxMs = std::max<uint32>(maxMs, minMs);

            bool const visible = HasRealPlayerNearby(FakePlayerAmbience::VISIBLE_PLAYER_LOD_RADIUS);
            uint32 duration = RandomProfileRangeMs(minMs, maxMs, visible ? 0.85f : 0.95f, visible ? 1.20f : 1.35f);
            return FakePlayerAmbience::ClampBehaviorMs(duration);
        }

        void DecideNextBehavior()
        {
            events.CancelEvent(FakePlayerAmbience::EVENT_DECIDE);

            if (!RefreshStoreAndProfile())
            {
                StopEverything(true);
                active = false;
                return;
            }

            if (!me->IsAlive())
            {
                ScheduleNextDecision(2000);
                return;
            }

            me->AttackStop();
            me->CombatStop(true);
            me->SetReactState(REACT_PASSIVE);

            uint32 behavior = forcedBehavior;
            forcedBehavior = FakePlayerAmbience::BEHAVIOR_NONE;

            if (behavior != FakePlayerAmbience::BEHAVIOR_NONE)
            {
                if (StartForcedBehavior(behavior))
                    return;

                ScheduleNextDecision(1000);
                return;
            }

            if (!committedActive)
                RefreshTemporaryPersona();

            if (committedActive && TryContinueCommittedMarkerPursuit("decision", false))
                return;

            StartLivingMovementCycle();
        }

        bool StartForcedBehavior(uint32 behavior)
        {
            ClearVisualState();

            switch (behavior)
            {
            case FakePlayerAmbience::BEHAVIOR_CONVERSATION:
                DismountNow();
                return TryStartMarkerRoute(behavior, false);

            case FakePlayerAmbience::BEHAVIOR_TALK_NPC:
            case FakePlayerAmbience::BEHAVIOR_PAUSE_NPC:
            case FakePlayerAmbience::BEHAVIOR_USE_GO:
            case FakePlayerAmbience::BEHAVIOR_CAST_GO:
            case FakePlayerAmbience::BEHAVIOR_CAST_NPC:
                if (TryStartMarkerRoute(behavior, false))
                    return true;
                if (TryStartRandomRoute(FakePlayerAmbience::ROUTE_RANDOM))
                    return true;
                return TryStartLocalNudgeRoute();

            case FakePlayerAmbience::BEHAVIOR_CAST_SELF:
            case FakePlayerAmbience::BEHAVIOR_SIT:
            case FakePlayerAmbience::BEHAVIOR_DANCE:
            case FakePlayerAmbience::BEHAVIOR_PAUSE:
            case FakePlayerAmbience::BEHAVIOR_DISENCHANT:
                StartStationaryAction(behavior, nullptr);
                return true;

            case FakePlayerAmbience::BEHAVIOR_CRAFT:
                if (TryStartMarkerRoute(behavior, false))
                    return true;
                StartStationaryAction(behavior, nullptr);
                return true;

            case FakePlayerAmbience::BEHAVIOR_EAT:
            case FakePlayerAmbience::BEHAVIOR_DRINK:
                if (TryStartMarkerRoute(behavior, false))
                    return true;
                StartStationaryAction(behavior, nullptr);
                return true;

            case FakePlayerAmbience::BEHAVIOR_MOUNT:
                if (TryStartMountTrip())
                    return true;
                return TryStartRandomRoute(FakePlayerAmbience::ROUTE_RANDOM) || TryStartLocalNudgeRoute();

            case FakePlayerAmbience::BEHAVIOR_WANDER:
                return TryStartMarkerRoute(FakePlayerAmbience::BEHAVIOR_NONE, false) ||
                    TryStartRandomRoute(FakePlayerAmbience::ROUTE_RANDOM) ||
                    TryStartLocalNudgeRoute();

            case FakePlayerAmbience::BEHAVIOR_HEARTHSTONE:
                return TryStartForcedHearthstone();

            default:
                return false;
            }
        }

        uint8 MountStartChance() const
        {
            if (!profile.weightMount || !CanUseMountHere())
                return 0;

            uint32 const markerWeight = MarkerPlanWeight();
            uint32 const wanderWeight = PersonaWanderWeight(profile.weightWander);
            uint32 const mountWeight = PersonaMountWeight(profile.weightMount);
            uint32 const total = std::max<uint32>(markerWeight + wanderWeight + mountWeight, 1);
            uint32 chance = (mountWeight * 100u) / total;

            // Mounting is a noticeable action. Profile weight should matter, but it should not become a circus.
            if (HasRealPlayerNearby(FakePlayerAmbience::VISIBLE_PLAYER_LOD_RADIUS))
                chance = std::min<uint32>(chance + 3u, 18u);
            else
                chance = std::min<uint32>(chance + 1u, 12u);

            return uint8(chance);
        }

        uint32 MarkerPlanWeight() const
        {
            uint32 const actionWeight = PersonaActionWeight(FakePlayerAmbience::BEHAVIOR_TALK_NPC, profile.weightTalkNpc) +
                PersonaActionWeight(FakePlayerAmbience::BEHAVIOR_PAUSE_NPC, profile.weightPauseNpc) +
                PersonaActionWeight(FakePlayerAmbience::BEHAVIOR_USE_GO, profile.weightUseGo) +
                PersonaActionWeight(FakePlayerAmbience::BEHAVIOR_CAST_GO, profile.weightCastGo) +
                PersonaActionWeight(FakePlayerAmbience::BEHAVIOR_CAST_NPC, profile.weightCastNpc);
            return PersonaMarkerPlanWeight(actionWeight);
        }

        bool PreferMarkerPlanFirst() const
        {
            uint32 const markerWeight = MarkerPlanWeight();
            uint32 const wanderWeight = PersonaWanderWeight(profile.weightWander);
            if (!wanderWeight)
                return markerWeight != 0;
            if (!markerWeight)
                return false;

            uint32 const total = markerWeight + wanderWeight;
            return urand(1, total) <= markerWeight;
        }

        void StartLivingMovementCycle()
        {
            ClearVisualState();

            if (IsMountedNow())
            {
                if (!CanUseMountHere())
                {
                    DismountNow();
                }
                else if (!MountHoldExpired())
                {
                    if (TryStartMarkerRoute(FakePlayerAmbience::BEHAVIOR_NONE, true))
                        return;
                    if (TryStartRandomRoute(FakePlayerAmbience::ROUTE_MOUNTED))
                        return;
                    if (TryStartLocalNudgeRoute())
                        return;

                    ScheduleNextDecision(RandomIdleDelay(0.35f, 0.65f));
                    return;
                }
                else
                {
                    DismountNow();
                }
            }

            uint8 const mountChance = MountStartChance();

            if (mountChance && urand(1, 100) <= mountChance && TryStartMountTrip())
                return;

            // The old marker-first order made weight_wander a fallback-only field.
            // Let the profile actually choose between a purposeful errand and a
            // free-form trip, then retain the other plan as a graceful fallback.
            if (PreferMarkerPlanFirst())
            {
                if (TryStartMarkerRoute(FakePlayerAmbience::BEHAVIOR_NONE, false))
                    return;
                if (profile.weightWander && TryStartRandomRoute(FakePlayerAmbience::ROUTE_RANDOM))
                    return;
            }
            else
            {
                if (profile.weightWander && TryStartRandomRoute(FakePlayerAmbience::ROUTE_RANDOM))
                    return;
                if (TryStartMarkerRoute(FakePlayerAmbience::BEHAVIOR_NONE, false))
                    return;
            }

            if (TryStartLocalNudgeRoute())
                return;

            PlanFailed("no movement plan");
            ScheduleNextDecision(FailedPlanRetryDelay());
        }

        uint32 FailedPlanRetryDelay() const
        {
            uint16 const failures = std::max(consecutivePlanFailures, consecutiveMovementFailures);
            uint32 const shift = std::min<uint32>(failures / 3u, 4u);
            uint32 const multiplier = 1u << shift;
            uint32 const minMs = std::min<uint32>(FakePlayerAmbience::FAILED_PLAN_RETRY_MIN_MS * multiplier, FakePlayerAmbience::FAILED_PLAN_RETRY_CAP_MS);
            uint32 const maxMs = std::min<uint32>(FakePlayerAmbience::FAILED_PLAN_RETRY_MAX_MS * multiplier, FakePlayerAmbience::FAILED_PLAN_RETRY_CAP_MS);
            return FakePlayerAmbience::RandomMs(minMs, std::max(minMs, maxMs));
        }

        void PlanFailed(char const* reason)
        {
            if (consecutivePlanFailures < std::numeric_limits<uint16>::max())
                ++consecutivePlanFailures;
            if (consecutiveMovementFailures < std::numeric_limits<uint16>::max())
                ++consecutiveMovementFailures;

            if (DebugEnabled())
            {
                LOG_INFO(FakePlayerAmbience::LOG_FILTER,
                    "Fake-player plan failed: entry={} guid={} planFailures={} moveFailures={} reason={}",
                    me->GetEntry(), me->GetGUID().ToString(), consecutivePlanFailures, consecutiveMovementFailures, reason ? reason : "unknown");
            }

            TryEmergencyHardReset(reason ? reason : "plan failed");
        }

        bool TryStartMarkerRoute(uint32 forcedBehavior, bool mounted)
        {
            if (!store)
                return false;

            BeginFakePlayerCrowdSnapshot();

            std::vector<MarkerCandidate> candidates;
            CollectMarkerCandidates(candidates, forcedBehavior);
            if (candidates.empty())
            {
                EndFakePlayerCrowdSnapshot();
                return false;
            }

            for (uint8 attempt = 0; attempt < FakePlayerAmbience::MARKER_SELECTION_ATTEMPTS; ++attempt)
            {
                MarkerCandidate const* picked = FakePlayerAmbience::SelectWeighted(
                    candidates,
                    [](MarkerCandidate const& candidate) { return candidate.target && candidate.selectionWeight; },
                    [](MarkerCandidate const& candidate) { return candidate.selectionWeight; });

                if (!picked)
                    break;

                MarkerCandidate selected = *picked;
                std::vector<Position> builtRoute;
                Position finalStand;
                bool exactStand = false;

                if (BuildRouteToMarker(selected, builtRoute, finalStand, exactStand))
                {
                    bool const conversation = selected.action.behavior == FakePlayerAmbience::BEHAVIOR_CONVERSATION;
                    if (conversation)
                    {
                        Creature* partner = selected.target ? ObjectAccessor::GetCreature(*me, selected.target->GetGUID()) : nullptr;
                        bool const forcedConversation = forcedBehavior == FakePlayerAmbience::BEHAVIOR_CONVERSATION;
                        if (!exactStand || mounted || !TryClaimConversationPartner(partner, forcedConversation))
                        {
                            ObjectGuid const rejectedGuid = selected.target ? selected.target->GetGUID() : ObjectGuid();
                            for (MarkerCandidate& candidate : candidates)
                            {
                                if (candidate.target && candidate.target->GetGUID() == rejectedGuid)
                                    candidate.selectionWeight = 0;
                            }
                            continue;
                        }
                    }

                    CommitMarkerTarget(selected);
                    bool const routeCanAction = exactStand && !(mounted && ShouldKeepMounted());

                    StartRoute(
                        builtRoute,
                        mounted ? FakePlayerAmbience::ROUTE_MOUNTED : FakePlayerAmbience::ROUTE_MARKER,
                        routeCanAction ? selected.action.behavior : FakePlayerAmbience::BEHAVIOR_NONE,
                        selected.target ? selected.target->GetGUID() : ObjectGuid(),
                        selected.isGo,
                        selected.standDistance,
                        selected.action.spellId,
                        selected.action.emoteState,
                        selected.action.triggered,
                        selected.action.cooldownMs,
                        selected.action.durationMinMs,
                        selected.action.durationMaxMs);
                    EndFakePlayerCrowdSnapshot();
                    return true;
                }

                ObjectGuid failedGuid = selected.target ? selected.target->GetGUID() : ObjectGuid();
                for (MarkerCandidate& candidate : candidates)
                {
                    if (candidate.target && candidate.target->GetGUID() == failedGuid)
                        candidate.selectionWeight = 0;
                }
            }

            EndFakePlayerCrowdSnapshot();
            return false;
        }

        bool TryRunCommittedMarkerAction(WorldObject* target)
        {
            if (!committedActive || !target || committedBehavior == FakePlayerAmbience::BEHAVIOR_NONE)
                return false;

            if (!IsCloseEnoughForAction(target, committedStandDistance))
                return false;

            if (CountFakePlayersAtOrClaimingTarget(target, FakePlayerAmbience::FAKE_PLAYER_DEST_CROWD_RADIUS) >=
                FakePlayerAmbience::FAKE_PLAYER_DEST_CROWD_HARD_LIMIT)
            {
                ObjectGuid const crowdedGuid = target->GetGUID();
                AbandonCommittedMarker("marker became crowded", false);
                MarkRecentMarker(crowdedGuid);
                return false;
            }

            if (IsMountedNow())
            {
                if (MountHoldExpired())
                {
                    if (roll_chance_i(profile.dismountForInteractChance))
                        DismountNow();
                }
                else
                {
                    ScheduleNextDecision(RandomIdleDelay(
                        FakePlayerAmbience::MARKER_CONTINUE_IDLE_MIN_SCALE,
                        FakePlayerAmbience::MARKER_CONTINUE_IDLE_MAX_SCALE));
                    return true;
                }
            }

            StartMarkerAction(
                committedBehavior,
                target,
                committedTargetIsGo,
                committedSpellId,
                committedEmoteState,
                committedSpellTriggered,
                committedSpellCooldownMs,
                committedActionDurationMinMs,
                committedActionDurationMaxMs);
            return true;
        }

        bool TryStartCommittedMarkerRoute(WorldObject* target)
        {
            if (!committedActive || !target)
                return false;

            BeginFakePlayerCrowdSnapshot();

            MarkerCandidate candidate;
            candidate.target = target;
            candidate.isGo = committedTargetIsGo;
            candidate.standDistance = committedStandDistance > 0.0f ? committedStandDistance : profile.interactDistance;
            candidate.distance = DistanceToTarget2d(target);
            candidate.selectionWeight = 1;
            candidate.ruleWeight = 1;
            candidate.ruleIsSpecific = true;
            candidate.action.behavior = committedBehavior;
            candidate.action.spellId = committedSpellId;
            candidate.action.emoteState = committedEmoteState;
            candidate.action.triggered = committedSpellTriggered;
            candidate.action.cooldownMs = committedSpellCooldownMs;
            candidate.action.durationMinMs = committedActionDurationMinMs;
            candidate.action.durationMaxMs = committedActionDurationMaxMs;

            std::vector<Position> builtRoute;
            Position finalStand;
            bool exactStand = false;

            if (!BuildRouteToMarker(candidate, builtRoute, finalStand, exactStand))
            {
                EndFakePlayerCrowdSnapshot();
                return false;
            }

            bool const mounted = IsMountedNow();
            if (committedBehavior == FakePlayerAmbience::BEHAVIOR_CONVERSATION && (!exactStand || mounted))
            {
                EndFakePlayerCrowdSnapshot();
                AbandonCommittedMarker("conversation route no longer exact", false);
                return false;
            }
            bool const routeCanAction = exactStand && !ShouldKeepMounted();

            StartRoute(
                builtRoute,
                mounted ? FakePlayerAmbience::ROUTE_MOUNTED : FakePlayerAmbience::ROUTE_MARKER,
                routeCanAction ? committedBehavior : FakePlayerAmbience::BEHAVIOR_NONE,
                committedTargetGuid,
                committedTargetIsGo,
                committedStandDistance,
                committedSpellId,
                committedEmoteState,
                committedSpellTriggered,
                committedSpellCooldownMs,
                committedActionDurationMinMs,
                committedActionDurationMaxMs);
            EndFakePlayerCrowdSnapshot();
            return true;
        }

        bool TryContinueCommittedMarkerPursuit(char const* reason, bool countNoProgress)
        {
            if (!committedActive)
                return false;

            if (committedBehavior == FakePlayerAmbience::BEHAVIOR_CONVERSATION &&
                (conversationState != FakePlayerAmbience::CONVERSATION_APPROACHING ||
                    IsExpired(NowMs(), conversationExpiresMs) || !ConversationPairIsValid(false, 0.0f)))
            {
                AbandonCommittedMarker("conversation claim expired", false);
                return false;
            }

            WorldObject* target = ResolveTarget(committedTargetGuid, committedTargetIsGo);
            if (!target || !target->IsInWorld())
            {
                AbandonCommittedMarker("committed marker target missing", false);
                return false;
            }

            if (!committedTargetIsGo)
            {
                Creature* creature = target->ToCreature();
                if (!creature || !IsEligibleAmbientNpcTarget(creature))
                {
                    AbandonCommittedMarker("committed NPC no longer ambient-safe", true);
                    return false;
                }
            }

            if (TryRunCommittedMarkerAction(target))
                return true;

            if (!UpdateCommittedMarkerProgress(target, countNoProgress, reason))
                return false;

            if (TryStartCommittedMarkerRoute(target))
                return true;

            if (!countNoProgress && !UpdateCommittedMarkerProgress(target, true, reason ? reason : "route rebuild failed"))
                return false;

            ScheduleNextDecision(FailedPlanRetryDelay());
            return true;
        }

        void CollectMarkerCandidates(std::vector<MarkerCandidate>& candidates, uint32 forcedBehavior)
        {
            candidates.clear();

            float const movementBudget = std::max(profile.homeRadius, profile.wanderDistance);
            float const requestedRadius = std::max(profile.scanRadius, movementBudget * FakePlayerAmbience::MARKER_SCAN_MOVEMENT_BUDGET_FACTOR);
            float const radius = std::clamp(requestedRadius, FakePlayerAmbience::MARKER_SCAN_MIN_RADIUS, FakePlayerAmbience::MARKER_SCAN_MAX_RADIUS);
            bool const visible = HasRealPlayerNearby(FakePlayerAmbience::VISIBLE_PLAYER_LOD_RADIUS);
            float const minTravel = forcedBehavior != FakePlayerAmbience::BEHAVIOR_NONE ? 0.0f :
                (visible ? FakePlayerAmbience::MARKER_MIN_TRAVEL_VISIBLE : FakePlayerAmbience::MARKER_MIN_TRAVEL_HIDDEN);

            bool const allowNpc = forcedBehavior == FakePlayerAmbience::BEHAVIOR_NONE ||
                forcedBehavior == FakePlayerAmbience::BEHAVIOR_TALK_NPC ||
                forcedBehavior == FakePlayerAmbience::BEHAVIOR_PAUSE_NPC ||
                forcedBehavior == FakePlayerAmbience::BEHAVIOR_CAST_NPC ||
                forcedBehavior == FakePlayerAmbience::BEHAVIOR_EAT ||
                forcedBehavior == FakePlayerAmbience::BEHAVIOR_DRINK ||
                forcedBehavior == FakePlayerAmbience::BEHAVIOR_CONVERSATION;

            bool const allowGo = forcedBehavior == FakePlayerAmbience::BEHAVIOR_NONE ||
                forcedBehavior == FakePlayerAmbience::BEHAVIOR_USE_GO ||
                forcedBehavior == FakePlayerAmbience::BEHAVIOR_CAST_GO ||
                forcedBehavior == FakePlayerAmbience::BEHAVIOR_CRAFT;

            if (allowNpc)
            {
                std::list<Creature*> creatures;
                auto check = [this, radius, forcedBehavior](Creature const* creature) -> bool
                {
                    if (!creature || creature == me || !creature->IsInWorld() || !creature->IsAlive() || creature->IsInCombat() ||
                        !me->InSamePhase(creature))
                        return false;
                    if (creature->GetGUID() == me->GetGUID())
                        return false;
                    if (!IsEligibleAmbientNpcTarget(creature))
                        return false;
                    if (forcedBehavior == FakePlayerAmbience::BEHAVIOR_NONE)
                    {
                        if (IsRecentMarker(creature->GetGUID()))
                            return false;
                        if (IsFailedMarker(creature->GetGUID()))
                            return false;
                    }
                    return me->IsWithinDistInMap(creature, radius);
                };

                Acore::CreatureListSearcher<decltype(check)> searcher(me, creatures, check);
                Cell::VisitObjects(me, searcher, radius);

                for (Creature* creature : creatures)
                    MaybeAddNpcMarkerCandidate(candidates, creature, forcedBehavior, minTravel);
            }

            if (allowGo)
            {
                std::list<GameObject*> gameObjects;
                auto check = [this, radius, forcedBehavior](GameObject const* go) -> bool
                {
                    if (!go || !go->IsInWorld() || !go->isSpawned() || !me->InSamePhase(go))
                        return false;
                    if (go->HasGameObjectFlag(GO_FLAG_NOT_SELECTABLE))
                        return false;
                    if (forcedBehavior == FakePlayerAmbience::BEHAVIOR_NONE)
                    {
                        if (IsRecentMarker(go->GetGUID()))
                            return false;
                        if (IsFailedMarker(go->GetGUID()))
                            return false;
                    }
                    return me->IsWithinDistInMap(go, radius);
                };

                Acore::GameObjectListSearcher<decltype(check)> searcher(me, gameObjects, check);
                Cell::VisitObjects(me, searcher, radius);

                for (GameObject* go : gameObjects)
                    MaybeAddGoMarkerCandidate(candidates, go, forcedBehavior, minTravel);
            }

            PreferPurposefulMarkersOverFallback(candidates);
            PreferRealMarkersOverFakePlayers(candidates);
            PreferErrandDistanceTargets(candidates);
        }

        void PreferPurposefulMarkersOverFallback(std::vector<MarkerCandidate>& candidates) const
        {
            bool hasPurposefulMarker = false;
            for (MarkerCandidate const& candidate : candidates)
            {
                if (candidate.target && candidate.selectionWeight && !candidate.targetIsFakePlayer &&
                    candidate.ruleIsSpecific && candidate.ruleWeight >= 12)
                {
                    hasPurposefulMarker = true;
                    break;
                }
            }

            if (!hasPurposefulMarker)
                return;

            for (MarkerCandidate& candidate : candidates)
            {
                if (!candidate.target || !candidate.selectionWeight || candidate.ruleIsSpecific || candidate.targetIsFakePlayer)
                    continue;

                candidate.selectionWeight = DivideWeight(candidate.selectionWeight, FakePlayerAmbience::FALLBACK_TARGET_WITH_PURPOSEFUL_MARKERS_DIVISOR);
            }
        }

        void PreferRealMarkersOverFakePlayers(std::vector<MarkerCandidate>& candidates) const
        {
            bool hasRealMarker = false;
            for (MarkerCandidate const& candidate : candidates)
            {
                if (candidate.target && candidate.selectionWeight && !candidate.targetIsFakePlayer)
                {
                    hasRealMarker = true;
                    break;
                }
            }

            if (!hasRealMarker)
                return;

            for (MarkerCandidate& candidate : candidates)
            {
                if (!candidate.targetIsFakePlayer || !candidate.selectionWeight)
                    continue;

                if (candidate.action.behavior == FakePlayerAmbience::BEHAVIOR_CONVERSATION &&
                    currentPersona == FakePlayerAmbience::PERSONA_SOCIAL)
                    continue;

                candidate.selectionWeight = std::max<uint32>(1, candidate.selectionWeight / FakePlayerAmbience::FAKE_PLAYER_TARGET_WITH_REAL_MARKERS_DIVISOR);
            }
        }

        void PreferErrandDistanceTargets(std::vector<MarkerCandidate>& candidates) const
        {
            bool hasErrandDistanceTarget = false;
            for (MarkerCandidate const& candidate : candidates)
            {
                if (candidate.target && candidate.selectionWeight && !candidate.targetIsFakePlayer &&
                    candidate.distance >= FakePlayerAmbience::MARKER_PREFERRED_TRAVEL_MIN &&
                    candidate.distance <= FakePlayerAmbience::MARKER_PREFERRED_TRAVEL_MAX)
                {
                    hasErrandDistanceTarget = true;
                    break;
                }
            }

            if (!hasErrandDistanceTarget)
                return;

            for (MarkerCandidate& candidate : candidates)
            {
                if (!candidate.target || !candidate.selectionWeight)
                    continue;

                if (candidate.action.behavior == FakePlayerAmbience::BEHAVIOR_CONVERSATION)
                    continue;

                if (candidate.distance < FakePlayerAmbience::MARKER_PREFERRED_TRAVEL_MIN)
                    candidate.selectionWeight = DivideWeight(candidate.selectionWeight, FakePlayerAmbience::CLOSE_TARGET_WITH_ERRAND_TARGET_DIVISOR);
                else if (candidate.distance > FakePlayerAmbience::MARKER_PREFERRED_TRAVEL_MAX)
                    candidate.selectionWeight = DivideWeight(candidate.selectionWeight, FakePlayerAmbience::FAR_TARGET_WITH_ERRAND_TARGET_DIVISOR);
            }
        }

        bool IsFakePlayerTarget(Creature const* creature) const
        {
            return creature && creature->GetScriptName() == FakePlayerAmbience::SCRIPT_NAME;
        }

        bool IsExplicitlyNonCombatAmbientNpc(Creature const* creature) const
        {
            if (!creature)
                return false;

            // Some city/service actors use a hostile faction but are expressly
            // marked as ambient or unavailable for player combat.
            return creature->IsCivilian() ||
                creature->HasFlagsExtra(CREATURE_FLAG_EXTRA_CANNOT_ENTER_COMBAT) ||
                creature->HasUnitState(UNIT_STATE_UNATTACKABLE) ||
                creature->IsImmuneToPC() ||
                creature->HasUnitFlag(
                    UNIT_FLAG_NON_ATTACKABLE |
                    UNIT_FLAG_NOT_ATTACKABLE_1 |
                    UNIT_FLAG_NON_ATTACKABLE_2);
        }

        bool IsEligibleAmbientNpcTarget(Creature const* creature) const
        {
            if (!creature)
                return false;
            if (IsFakePlayerTarget(creature))
                return true;
            if (creature->IsTrigger() || creature->HasUnitFlag(UNIT_FLAG_NOT_SELECTABLE))
                return false;

            bool const hostile = me->IsHostileTo(creature) || creature->IsHostileTo(me) ||
                creature->IsHostileToPlayers();
            return !hostile || IsExplicitlyNonCombatAmbientNpc(creature);
        }

        Creature* ResolveConversationPartner() const
        {
            if (conversationPartnerGuid.IsEmpty())
                return nullptr;
            return ObjectAccessor::GetCreature(*me, conversationPartnerGuid);
        }

        void PruneConversationPartners(uint32 now)
        {
            for (auto itr = recentConversationPartners.begin(); itr != recentConversationPartners.end();)
            {
                if (IsExpired(now, itr->second))
                    itr = recentConversationPartners.erase(itr);
                else
                    ++itr;
            }
        }

        bool IsRecentConversationPartner(ObjectGuid const& guid)
        {
            if (guid.IsEmpty())
                return false;

            auto itr = recentConversationPartners.find(guid);
            if (itr == recentConversationPartners.end())
                return false;

            uint32 const now = NowMs();
            if (!IsExpired(now, itr->second))
                return true;

            recentConversationPartners.erase(itr);
            return false;
        }

        void MarkRecentConversationPartner(ObjectGuid const& guid)
        {
            if (guid.IsEmpty())
                return;

            uint32 const now = NowMs();
            if (recentConversationPartners.size() >= 64)
                PruneConversationPartners(now);
            recentConversationPartners[guid] = now + FakePlayerAmbience::RandomMs(
                FakePlayerAmbience::CONVERSATION_PARTNER_COOLDOWN_MIN_MS,
                FakePlayerAmbience::CONVERSATION_PARTNER_COOLDOWN_MAX_MS);
        }

        bool CanAcceptConversation(bool forced) const
        {
            if (!active || !me->IsAlive() || !me->IsInWorld() || me->IsInCombat() || IsMountedNow() ||
                me->IsNonMeleeSpellCast(false) || routeActive || committedActive || hearthPending ||
                forcedBehavior != FakePlayerAmbience::BEHAVIOR_NONE ||
                conversationState != FakePlayerAmbience::CONVERSATION_NONE || stationaryChain != 0)
                return false;

            if (events.HasTimeUntilEvent(FakePlayerAmbience::EVENT_ACTION_DONE) ||
                events.HasTimeUntilEvent(FakePlayerAmbience::EVENT_ACTION_PULSE) ||
                events.HasTimeUntilEvent(FakePlayerAmbience::EVENT_START_MOUNT_ROUTE) ||
                events.HasTimeUntilEvent(FakePlayerAmbience::EVENT_HEARTHSTONE_TELEPORT))
                return false;

            return forced || !nextConversationAttemptMs || IsExpired(NowMs(), nextConversationAttemptMs);
        }

        bool CanOfferConversationTo(Creature* partner, bool forced)
        {
            if (!partner || !IsFakePlayerTarget(partner) || !partner->AI() || !partner->IsAlive() ||
                partner->IsInCombat() || partner->GetMap() != me->GetMap() || !me->InSamePhase(partner))
                return false;
            if (!forced && (currentPersona != FakePlayerAmbience::PERSONA_SOCIAL ||
                !HasRealPlayerNearby(FakePlayerAmbience::VISIBLE_PLAYER_LOD_RADIUS)))
                return false;
            if (!forced && (!nextConversationAttemptMs || !IsExpired(NowMs(), nextConversationAttemptMs)))
                return false;
            if (!forced && IsRecentConversationPartner(partner->GetGUID()))
                return false;
            if (me->GetDistance(partner) > FakePlayerAmbience::CONVERSATION_MAX_DISTANCE ||
                std::fabs(me->GetPositionZ() - partner->GetPositionZ()) > 5.0f)
                return false;

            // A forced request still goes through the recipient's synchronous
            // CanAcceptConversation(true) check. Skipping its normal cooldown
            // here lets a GM test the feature immediately without overriding
            // any busy/combat/pathing guard.
            return forced || partner->AI()->GetData(FakePlayerAmbience::DATA_CONVERSATION_AVAILABLE) != 0;
        }

        void AcceptConversationRequest(ObjectGuid const& requesterGuid, bool forced)
        {
            if (requesterGuid.IsEmpty() || !CanAcceptConversation(forced) || (!forced && IsRecentConversationPartner(requesterGuid)))
                return;

            Creature* requester = ObjectAccessor::GetCreature(*me, requesterGuid);
            if (!requester || !IsFakePlayerTarget(requester) || !requester->AI() ||
                requester->AI()->GetGUID(FakePlayerAmbience::DATA_CONVERSATION_PARTNER) != me->GetGUID())
                return;

            events.CancelEvent(FakePlayerAmbience::EVENT_DECIDE);
            ClearVisualState();
            StopMotionIdle();
            me->SetStandState(UNIT_STAND_STATE_STAND);

            conversationPartnerGuid = requesterGuid;
            conversationState = FakePlayerAmbience::CONVERSATION_WAITING;
            conversationInitiator = false;
            conversationExpiresMs = NowMs() + FakePlayerAmbience::CONVERSATION_CLAIM_TIMEOUT_MS;
            events.ScheduleEvent(
                FakePlayerAmbience::EVENT_CONVERSATION_TIMEOUT,
                Milliseconds(FakePlayerAmbience::CONVERSATION_CLAIM_TIMEOUT_MS));
        }

        bool TryClaimConversationPartner(Creature* partner, bool forced)
        {
            if (conversationState != FakePlayerAmbience::CONVERSATION_NONE || !CanOfferConversationTo(partner, forced))
                return false;

            conversationPartnerGuid = partner->GetGUID();
            conversationState = FakePlayerAmbience::CONVERSATION_APPROACHING;
            conversationInitiator = true;
            conversationExpiresMs = NowMs() + FakePlayerAmbience::CONVERSATION_CLAIM_TIMEOUT_MS;

            partner->AI()->SetGUID(
                me->GetGUID(),
                forced ? FakePlayerAmbience::DATA_CONVERSATION_FORCE_REQUEST : FakePlayerAmbience::DATA_CONVERSATION_REQUEST);

            if (partner->AI()->GetGUID(FakePlayerAmbience::DATA_CONVERSATION_PARTNER) == me->GetGUID())
            {
                events.ScheduleEvent(
                    FakePlayerAmbience::EVENT_CONVERSATION_TIMEOUT,
                    Milliseconds(FakePlayerAmbience::CONVERSATION_CLAIM_TIMEOUT_MS));
                return true;
            }

            conversationPartnerGuid.Clear();
            conversationState = FakePlayerAmbience::CONVERSATION_NONE;
            conversationInitiator = false;
            conversationExpiresMs = 0;
            nextConversationAttemptMs = NowMs() + FakePlayerAmbience::RandomMs(
                FakePlayerAmbience::CONVERSATION_FAILED_ATTEMPT_MIN_MS,
                FakePlayerAmbience::CONVERSATION_FAILED_ATTEMPT_MAX_MS);
            return false;
        }

        bool ConversationPairIsValid(bool requireActive, float maxDistance) const
        {
            Creature* partner = ResolveConversationPartner();
            if (!partner || !partner->IsAlive() || !partner->IsInWorld() || partner->IsInCombat() || !partner->AI())
                return false;
            if (partner->GetMap() != me->GetMap() || !me->InSamePhase(partner))
                return false;
            if (partner->AI()->GetGUID(FakePlayerAmbience::DATA_CONVERSATION_PARTNER) != me->GetGUID())
                return false;
            if (requireActive && partner->AI()->GetData(FakePlayerAmbience::DATA_CONVERSATION_STATE) !=
                uint32(FakePlayerAmbience::CONVERSATION_ACTIVE))
                return false;
            if (maxDistance > 0.0f)
                return me->IsWithinDistInMap(partner, maxDistance) && me->IsWithinLOSInMap(partner);
            return true;
        }

        void EndConversation(bool notifyPartner, bool completed, bool scheduleDecision)
        {
            if (conversationState == FakePlayerAmbience::CONVERSATION_NONE)
                return;

            ObjectGuid const oldPartnerGuid = conversationPartnerGuid;
            bool const wasActive = conversationState == FakePlayerAmbience::CONVERSATION_ACTIVE;
            bool const routeBelongedToConversation = routeActive &&
                (routeBehavior == FakePlayerAmbience::BEHAVIOR_CONVERSATION || routeTargetGuid == oldPartnerGuid);

            events.CancelEvent(FakePlayerAmbience::EVENT_CONVERSATION_TIMEOUT);
            events.CancelEvent(FakePlayerAmbience::EVENT_CONVERSATION_CUE);
            events.CancelEvent(FakePlayerAmbience::EVENT_CONVERSATION_REPLY);
            events.CancelEvent(FakePlayerAmbience::EVENT_CONVERSATION_DONE);

            conversationPartnerGuid.Clear();
            conversationState = FakePlayerAmbience::CONVERSATION_NONE;
            conversationInitiator = false;
            conversationExpiresMs = 0;
            conversationExchangesRemaining = 0;

            if (committedActive && committedBehavior == FakePlayerAmbience::BEHAVIOR_CONVERSATION)
                ClearCommittedMarkerState();
            if (routeBelongedToConversation)
            {
                StopMotionIdle();
                ClearRouteState();
            }

            ClearVisualState();

            if (completed)
            {
                MarkRecentConversationPartner(oldPartnerGuid);
                nextConversationAttemptMs = NowMs() + FakePlayerAmbience::RandomMs(
                    FakePlayerAmbience::CONVERSATION_COMPLETE_COOLDOWN_MIN_MS,
                    FakePlayerAmbience::CONVERSATION_COMPLETE_COOLDOWN_MAX_MS);
                if (wasActive)
                    me->HandleEmoteCommand(EMOTE_ONESHOT_WAVE);
            }
            else
            {
                MarkFailedMarker(oldPartnerGuid);
                nextConversationAttemptMs = NowMs() + FakePlayerAmbience::RandomMs(
                    FakePlayerAmbience::CONVERSATION_FAILED_ATTEMPT_MIN_MS,
                    FakePlayerAmbience::CONVERSATION_FAILED_ATTEMPT_MAX_MS);
            }

            if (notifyPartner && !oldPartnerGuid.IsEmpty())
            {
                if (Creature* partner = ObjectAccessor::GetCreature(*me, oldPartnerGuid))
                {
                    if (partner->AI())
                    {
                        partner->AI()->SetGUID(
                            me->GetGUID(),
                            completed ? FakePlayerAmbience::DATA_CONVERSATION_RELEASE_COMPLETE :
                                FakePlayerAmbience::DATA_CONVERSATION_RELEASE_ABORT);
                    }
                }
            }

            if (scheduleDecision && active && me->IsAlive())
            {
                events.CancelEvent(FakePlayerAmbience::EVENT_DECIDE);
                ScheduleNextDecision(FakePlayerAmbience::RandomMs(1200, 3500));
            }
        }

        bool BeginConversationAtMarker(Creature* partner)
        {
            if (!partner || partner->GetGUID() != conversationPartnerGuid ||
                conversationState != FakePlayerAmbience::CONVERSATION_APPROACHING ||
                !ConversationPairIsValid(false, 3.25f))
                return false;

            uint32 const durationMs = FakePlayerAmbience::RandomMs(
                FakePlayerAmbience::CONVERSATION_DURATION_MIN_MS,
                FakePlayerAmbience::CONVERSATION_DURATION_MAX_MS);

            StopMotionIdle();
            me->SetStandState(UNIT_STAND_STATE_STAND);
            me->SetFacingTo(me->GetAngle(partner));
            conversationState = FakePlayerAmbience::CONVERSATION_ACTIVE;
            conversationExpiresMs = NowMs() + durationMs;
            conversationExchangesRemaining = uint8(urand(2, 4));
            events.CancelEvent(FakePlayerAmbience::EVENT_CONVERSATION_TIMEOUT);

            partner->AI()->SetData(FakePlayerAmbience::DATA_CONVERSATION_BEGIN, durationMs);
            if (!ConversationPairIsValid(true, 3.25f))
                return false;

            me->HandleEmoteCommand(urand(0, 1) ? EMOTE_ONESHOT_WAVE : EMOTE_ONESHOT_TALK);
            if (roll_chance_i(30))
                SendAmbientText(FakePlayerAmbience::BEHAVIOR_CONVERSATION, partner);
            events.ScheduleEvent(FakePlayerAmbience::EVENT_CONVERSATION_CUE, Milliseconds(FakePlayerAmbience::RandomMs(1500, 2600)));
            events.ScheduleEvent(FakePlayerAmbience::EVENT_CONVERSATION_DONE, Milliseconds(durationMs));
            return true;
        }

        void BeginConversationAsRecipient(uint32 durationMs)
        {
            if (conversationState != FakePlayerAmbience::CONVERSATION_WAITING || !ConversationPairIsValid(false, 3.25f))
                return;

            Creature* partner = ResolveConversationPartner();
            if (!partner)
                return;

            durationMs = std::clamp<uint32>(durationMs,
                FakePlayerAmbience::CONVERSATION_DURATION_MIN_MS,
                FakePlayerAmbience::CONVERSATION_DURATION_MAX_MS);
            events.CancelEvent(FakePlayerAmbience::EVENT_CONVERSATION_TIMEOUT);
            StopMotionIdle();
            me->SetStandState(UNIT_STAND_STATE_STAND);
            me->SetFacingTo(me->GetAngle(partner));
            conversationState = FakePlayerAmbience::CONVERSATION_ACTIVE;
            conversationExpiresMs = NowMs() + durationMs;
            me->HandleEmoteCommand(urand(0, 1) ? EMOTE_ONESHOT_WAVE : EMOTE_ONESHOT_BOW);
            events.ScheduleEvent(FakePlayerAmbience::EVENT_CONVERSATION_DONE, Milliseconds(durationMs));
        }

        void QueueConversationReply(uint32 /*cue*/)
        {
            if (conversationState != FakePlayerAmbience::CONVERSATION_ACTIVE || conversationInitiator)
                return;
            events.CancelEvent(FakePlayerAmbience::EVENT_CONVERSATION_REPLY);
            events.ScheduleEvent(FakePlayerAmbience::EVENT_CONVERSATION_REPLY, Milliseconds(FakePlayerAmbience::RandomMs(500, 1400)));
        }

        void RunConversationCue()
        {
            if (conversationState != FakePlayerAmbience::CONVERSATION_ACTIVE || !conversationInitiator ||
                !ConversationPairIsValid(true, 4.0f))
            {
                EndConversation(true, false, true);
                return;
            }

            Creature* partner = ResolveConversationPartner();
            if (!partner)
            {
                EndConversation(true, false, true);
                return;
            }

            me->SetFacingTo(me->GetAngle(partner));
            uint32 const gesture = urand(1, 100);
            if (gesture <= 45)
                me->HandleEmoteCommand(EMOTE_ONESHOT_TALK);
            else if (gesture <= 68)
                me->HandleEmoteCommand(EMOTE_ONESHOT_QUESTION);
            else if (gesture <= 86)
                me->HandleEmoteCommand(EMOTE_ONESHOT_POINT);
            else
                me->HandleEmoteCommand(EMOTE_ONESHOT_LAUGH);

            partner->AI()->SetData(FakePlayerAmbience::DATA_CONVERSATION_CUE, gesture);
            if (conversationExchangesRemaining)
                --conversationExchangesRemaining;
            if (conversationExchangesRemaining)
                events.ScheduleEvent(FakePlayerAmbience::EVENT_CONVERSATION_CUE, Milliseconds(FakePlayerAmbience::RandomMs(2300, 3900)));
        }

        void RunConversationReply()
        {
            if (conversationState != FakePlayerAmbience::CONVERSATION_ACTIVE || conversationInitiator ||
                !ConversationPairIsValid(true, 4.0f))
            {
                EndConversation(true, false, true);
                return;
            }

            Creature* partner = ResolveConversationPartner();
            if (!partner)
            {
                EndConversation(true, false, true);
                return;
            }

            me->SetFacingTo(me->GetAngle(partner));
            uint32 const gesture = urand(1, 100);
            if (gesture <= 38)
                me->HandleEmoteCommand(EMOTE_ONESHOT_TALK);
            else if (gesture <= 58)
                me->HandleEmoteCommand(EMOTE_ONESHOT_YES);
            else if (gesture <= 73)
                me->HandleEmoteCommand(EMOTE_ONESHOT_NO);
            else if (gesture <= 90)
                me->HandleEmoteCommand(EMOTE_ONESHOT_LAUGH);
            else
                me->HandleEmoteCommand(EMOTE_ONESHOT_SALUTE);
        }

        uint32 DivideWeight(uint32 weight, uint32 divisor) const
        {
            if (!weight || divisor <= 1)
                return weight;
            return std::max<uint32>(1, weight / divisor);
        }

        uint8 CountFakePlayersNearPosition(Position const& pos, float radius) const
        {
            if (!me->GetMap() || radius <= 0.0f)
                return 0;

            if (fakePlayerCrowdSnapshotActive)
            {
                uint8 count = 0;
                for (FakePlayerCrowdActor const& actor : fakePlayerCrowdSnapshot)
                {
                    Position const& fakePos = actor.position;
                    if (FakePlayerAmbience::Distance2d(fakePos.GetPositionX(), fakePos.GetPositionY(), pos.GetPositionX(), pos.GetPositionY()) > radius ||
                        std::fabs(fakePos.GetPositionZ() - pos.GetPositionZ()) > 5.0f)
                        continue;

                    if (count < std::numeric_limits<uint8>::max())
                        ++count;
                }

                return count;
            }

            float const searchRadius = std::clamp(
                FakePlayerAmbience::Distance2d(me->GetPositionX(), me->GetPositionY(), pos.GetPositionX(), pos.GetPositionY()) + radius + 4.0f,
                radius,
                FakePlayerAmbience::MARKER_SCAN_MAX_RADIUS + radius + 25.0f);

            std::list<Creature*> creatures;
            auto check = [this, &pos, radius](Creature const* creature) -> bool
            {
                if (!creature || creature == me || !creature->IsInWorld() || !creature->IsAlive())
                    return false;
                if (!IsFakePlayerTarget(creature) || !me->InSamePhase(creature))
                    return false;

                return FakePlayerAmbience::Distance2d(creature->GetPositionX(), creature->GetPositionY(), pos.GetPositionX(), pos.GetPositionY()) <= radius &&
                    std::fabs(creature->GetPositionZ() - pos.GetPositionZ()) <= 5.0f;
            };

            Acore::CreatureListSearcher<decltype(check)> searcher(me, creatures, check);
            Cell::VisitObjects(me, searcher, searchRadius);
            return uint8(std::min<std::size_t>(creatures.size(), std::numeric_limits<uint8>::max()));
        }

        void BeginFakePlayerCrowdSnapshot() const
        {
            if (fakePlayerCrowdSnapshotActive)
                return;

            fakePlayerCrowdSnapshotActive = true;
            fakePlayerCrowdSnapshot.clear();

            if (!me->GetMap())
                return;

            constexpr float snapshotRadius = FakePlayerAmbience::MARKER_SCAN_MAX_RADIUS +
                FakePlayerAmbience::FAKE_PLAYER_DEST_CROWD_RADIUS + 25.0f;

            std::list<Creature*> creatures;
            auto check = [this, snapshotRadius](Creature const* creature) -> bool
            {
                return creature && creature != me && creature->IsInWorld() && creature->IsAlive() &&
                    IsFakePlayerTarget(creature) && me->InSamePhase(creature) &&
                    me->IsWithinDistInMap(creature, snapshotRadius);
            };

            Acore::CreatureListSearcher<decltype(check)> searcher(me, creatures, check);
            Cell::VisitObjects(me, searcher, snapshotRadius);

            fakePlayerCrowdSnapshot.reserve(creatures.size());
            for (Creature* creature : creatures)
            {
                FakePlayerCrowdActor actor;
                actor.position = creature->GetPosition();
                if (CreatureAI* ai = creature->AI())
                {
                    actor.committedTargetGuid = ai->GetGUID(FakePlayerAmbience::DATA_COMMITTED_MARKER);
                    actor.conversationPartnerGuid = ai->GetGUID(FakePlayerAmbience::DATA_CONVERSATION_PARTNER);
                }
                fakePlayerCrowdSnapshot.push_back(actor);
            }
        }

        void EndFakePlayerCrowdSnapshot() const
        {
            fakePlayerCrowdSnapshotActive = false;
            fakePlayerCrowdSnapshot.clear();
        }

        uint8 CountFakePlayersNearObject(WorldObject const* object, float radius) const
        {
            if (!object)
                return 0;

            Position pos = FakePlayerAmbience::MakePosition(object->GetPositionX(), object->GetPositionY(), object->GetPositionZ(), object->GetOrientation());
            return CountFakePlayersNearPosition(pos, radius);
        }

        uint8 CountFakePlayersAtOrClaimingTarget(WorldObject const* target, float radius) const
        {
            if (!target || !me->GetMap() || radius <= 0.0f)
                return 0;

            bool const ownsSnapshot = !fakePlayerCrowdSnapshotActive;
            if (ownsSnapshot)
                BeginFakePlayerCrowdSnapshot();

            uint8 count = 0;
            ObjectGuid const targetGuid = target->GetGUID();
            for (FakePlayerCrowdActor const& actor : fakePlayerCrowdSnapshot)
            {
                Position const& fakePos = actor.position;
                bool const physicallyNear =
                    FakePlayerAmbience::Distance2d(fakePos.GetPositionX(), fakePos.GetPositionY(), target->GetPositionX(), target->GetPositionY()) <= radius &&
                    std::fabs(fakePos.GetPositionZ() - target->GetPositionZ()) <= 5.0f;
                bool const hasClaim = (!actor.committedTargetGuid.IsEmpty() && actor.committedTargetGuid == targetGuid) ||
                    (!actor.conversationPartnerGuid.IsEmpty() && actor.conversationPartnerGuid == targetGuid);
                if (!physicallyNear && !hasClaim)
                    continue;

                if (count < std::numeric_limits<uint8>::max())
                    ++count;
            }

            if (ownsSnapshot)
                EndFakePlayerCrowdSnapshot();

            return count;
        }

        uint32 ProfessionStationFocus(GameObject const* go) const
        {
            if (!go || go->GetGoType() != GAMEOBJECT_TYPE_SPELL_FOCUS || !go->GetGOInfo())
                return 0;

            uint32 const focusId = go->GetGOInfo()->spellFocus.focusId;
            switch (focusId)
            {
            case FakePlayerAmbience::SPELL_FOCUS_ANVIL:
            case FakePlayerAmbience::SPELL_FOCUS_FORGE:
            case FakePlayerAmbience::SPELL_FOCUS_MACHINE_SHOP:
                return focusId;
            default:
                return 0;
            }
        }

        bool IsProfessionStation(GameObject const* go) const
        {
            return ProfessionStationFocus(go) != 0;
        }

        bool IsStationOnlyProfessionSpell(uint32 spellId) const
        {
            return spellId == FakePlayerAmbience::SPELL_ENGINEERING_VISUAL_FALLBACK ||
                spellId == FakePlayerAmbience::SPELL_SMELTING_VISUAL_FALLBACK;
        }

        bool IsProfessionSpellAllowedAtStation(GameObject const* go, uint32 spellId) const
        {
            uint32 const focusId = ProfessionStationFocus(go);
            if (!focusId)
                return false;

            if (spellId == FakePlayerAmbience::SPELL_ENGINEERING_VISUAL_FALLBACK)
                return true;
            return focusId == FakePlayerAmbience::SPELL_FOCUS_FORGE &&
                spellId == FakePlayerAmbience::SPELL_SMELTING_VISUAL_FALLBACK;
        }

        bool IsFoodServiceNpc(Creature const* creature) const
        {
            if (!creature)
                return false;
            uint32 const npcFlags = uint32(creature->GetNpcFlags());
            return (npcFlags & uint32(UNIT_NPC_FLAG_INNKEEPER | UNIT_NPC_FLAG_VENDOR_FOOD)) != 0;
        }

        uint32 ApplyPersonaNpcTargetBias(uint32 weight, Creature const* creature, bool fakeTarget, uint32 behavior) const
        {
            if (!weight || !creature)
                return weight;

            uint32 const flags = uint32(creature->GetNpcFlags());
            uint32 percent = 100;
            switch (currentPersona)
            {
            case FakePlayerAmbience::PERSONA_TRADER:
                if (flags & uint32(UNIT_NPC_FLAG_BANKER | UNIT_NPC_FLAG_AUCTIONEER | UNIT_NPC_FLAG_GUILD_BANKER))
                    percent = 200;
                else if (flags & uint32(UNIT_NPC_FLAG_VENDOR | UNIT_NPC_FLAG_VENDOR_AMMO |
                    UNIT_NPC_FLAG_VENDOR_FOOD | UNIT_NPC_FLAG_VENDOR_POISON | UNIT_NPC_FLAG_VENDOR_REAGENT))
                    percent = 150;
                break;
            case FakePlayerAmbience::PERSONA_CRAFTER:
                if (flags & uint32(UNIT_NPC_FLAG_TRAINER_PROFESSION | UNIT_NPC_FLAG_VENDOR_REAGENT))
                    percent = 180;
                break;
            case FakePlayerAmbience::PERSONA_SOCIAL:
                if (fakeTarget && behavior == FakePlayerAmbience::BEHAVIOR_CONVERSATION)
                    percent = 250;
                else if (!fakeTarget && behavior == FakePlayerAmbience::BEHAVIOR_TALK_NPC)
                    percent = 150;
                break;
            case FakePlayerAmbience::PERSONA_LOITERER:
                if (flags & uint32(UNIT_NPC_FLAG_INNKEEPER | UNIT_NPC_FLAG_VENDOR_FOOD))
                    percent = 180;
                break;
            default:
                break;
            }

            return ScaleWeightPercent(weight, percent);
        }

        uint32 ApplyPersonaGoTargetBias(uint32 weight, GameObject const* go) const
        {
            if (!weight || !go)
                return weight;

            uint32 percent = 100;
            if (currentPersona == FakePlayerAmbience::PERSONA_TRADER &&
                (go->GetGoType() == GAMEOBJECT_TYPE_MAILBOX || go->GetGoType() == GAMEOBJECT_TYPE_GUILD_BANK))
            {
                percent = 250;
            }
            else if (currentPersona == FakePlayerAmbience::PERSONA_CRAFTER && IsProfessionStation(go))
            {
                percent = 160;
            }

            return ScaleWeightPercent(weight, percent);
        }

        bool IsPlausibleAmbientGoTarget(GameObject const* go) const
        {
            if (!go)
                return false;

            switch (go->GetGoType())
            {
            case GAMEOBJECT_TYPE_QUESTGIVER:
            case GAMEOBJECT_TYPE_CHEST:
            case GAMEOBJECT_TYPE_BINDER:
            case GAMEOBJECT_TYPE_GENERIC:
            case GAMEOBJECT_TYPE_TEXT:
            case GAMEOBJECT_TYPE_GOOBER:
            case GAMEOBJECT_TYPE_MAILBOX:
            case GAMEOBJECT_TYPE_SPELLCASTER:
            case GAMEOBJECT_TYPE_MEETINGSTONE:
            case GAMEOBJECT_TYPE_GUILD_BANK:
                return true;
            case GAMEOBJECT_TYPE_SPELL_FOCUS:
                return IsProfessionStation(go);
            default:
                return false;
            }
        }


        void MaybeAddNpcMarkerCandidate(std::vector<MarkerCandidate>& candidates, Creature* creature, uint32 forcedBehavior, float minTravel)
        {
            FakePlayerAmbience::NpcTarget const* rule = FakePlayerAmbience::SelectNpcTarget(*store, creature);
            if (!rule || !rule->weight)
                return;

            bool const fakeTarget = IsFakePlayerTarget(creature);
            if (!fakeTarget)
            {
                if (!IsEligibleAmbientNpcTarget(creature))
                    return;
                if (!uint32(creature->GetNpcFlags()))
                {
                    bool explicitlyConfigured = false;
                    for (FakePlayerAmbience::NpcTarget const& configuredRule : store->npcTargets)
                    {
                        if (configuredRule.creatureEntry && configuredRule.creatureEntry == creature->GetEntry())
                        {
                            explicitlyConfigured = true;
                            break;
                        }
                    }

                    if (!explicitlyConfigured)
                        return;
                }
            }

            BehaviorChoice action;
            if (!PickNpcBehavior(creature, forcedBehavior, action))
                return;

            float const distance = me->GetDistance(creature);
            bool const conversation = action.behavior == FakePlayerAmbience::BEHAVIOR_CONVERSATION;
            uint32 distanceWeight = 0;
            if (conversation)
            {
                if (distance <= FakePlayerAmbience::CONVERSATION_MAX_DISTANCE)
                    distanceWeight = distance <= 10.0f ? 10u : (distance <= 25.0f ? 16u : 8u);
            }
            else
            {
                distanceWeight = DistanceSelectionWeight(distance, minTravel);
            }
            if (!distanceWeight)
                return;

            uint8 const targetUsers = CountFakePlayersAtOrClaimingTarget(creature, FakePlayerAmbience::FAKE_PLAYER_DEST_CROWD_RADIUS);
            if (targetUsers >= FakePlayerAmbience::FAKE_PLAYER_DEST_CROWD_HARD_LIMIT)
                return;

            // Specificity already influences which matching rule is chosen in
            // SelectNpcTarget. Applying it again here caused service NPCs to
            // dominate the whole destination pool.
            uint32 weight = rule->weight;
            weight = SafeMulWeight(weight, action.weight ? action.weight : 1);
            weight = SafeMulWeight(weight, distanceWeight);
            weight = ApplyPersonaNpcTargetBias(weight, creature, fakeTarget, action.behavior);

            uint8 const crowdUsers = conversation && targetUsers ? targetUsers - 1u : targetUsers;
            if (crowdUsers >= FakePlayerAmbience::FAKE_PLAYER_DEST_CROWD_SOFT_LIMIT)
                weight = DivideWeight(weight, 1u + uint32(crowdUsers) * FakePlayerAmbience::TARGET_CROWD_WEIGHT_DIVISOR);

            if (fakeTarget && !conversation)
                weight = DivideWeight(weight, FakePlayerAmbience::FAKE_PLAYER_TARGET_WEIGHT_DIVISOR);

            weight = ApplyTargetAffinity(weight, creature);

            if (!weight)
                return;

            MarkerCandidate candidate;
            candidate.target = creature;
            candidate.isGo = false;
            candidate.targetEntry = creature->GetEntry();
            candidate.standDistance = conversation ? FakePlayerAmbience::CONVERSATION_STAND_DISTANCE :
                (rule->standDistance > 0.0f ? rule->standDistance : profile.interactDistance);
            candidate.distance = distance;
            candidate.selectionWeight = weight;
            candidate.ruleWeight = rule->weight;
            candidate.ruleIsSpecific = rule->creatureEntry || rule->requiredNpcFlag;
            candidate.targetIsFakePlayer = fakeTarget;
            candidate.action = action;
            candidates.push_back(candidate);
        }

        void MaybeAddGoMarkerCandidate(std::vector<MarkerCandidate>& candidates, GameObject* go, uint32 forcedBehavior, float minTravel)
        {
            if (!go || !go->isSpawned())
                return;

            bool explicitlyConfigured = false;
            if (!IsPlausibleAmbientGoTarget(go))
            {
                for (FakePlayerAmbience::GoTarget const& configuredRule : store->goTargets)
                {
                    if ((configuredRule.goEntry && configuredRule.goEntry == go->GetEntry()) ||
                        (configuredRule.goType >= 0 && uint32(configuredRule.goType) == uint32(go->GetGoType())))
                    {
                        explicitlyConfigured = true;
                        break;
                    }
                }

                if (!explicitlyConfigured)
                    return;
            }

            uint32 const goType = uint32(go->GetGoType());
            if (forcedBehavior == FakePlayerAmbience::BEHAVIOR_NONE &&
                goType == uint32(GAMEOBJECT_TYPE_MAILBOX) && lastCompletedErrandWasMailbox)
            {
                return;
            }
            if (forcedBehavior == FakePlayerAmbience::BEHAVIOR_NONE && IsRecentGoType(goType))
                return;

            FakePlayerAmbience::GoTarget const* rule = FakePlayerAmbience::SelectGoTarget(*store, go);
            if (!rule || !rule->weight)
                return;

            BehaviorChoice action;
            if (!PickGoBehavior(go, forcedBehavior, action))
                return;

            float const distance = me->GetDistance(go);
            uint32 distanceWeight = DistanceSelectionWeight(distance, minTravel);
            if (!distanceWeight)
                return;

            uint8 const targetUsers = CountFakePlayersAtOrClaimingTarget(go, FakePlayerAmbience::FAKE_PLAYER_DEST_CROWD_RADIUS);
            if (targetUsers >= FakePlayerAmbience::FAKE_PLAYER_DEST_CROWD_HARD_LIMIT)
                return;

            // SelectGoTarget has already preferred the more specific matching
            // row. A second multiplier was the main mailbox amplification bug.
            uint32 weight = rule->weight;
            weight = SafeMulWeight(weight, action.weight ? action.weight : 1);
            weight = SafeMulWeight(weight, distanceWeight);
            weight = ApplyPersonaGoTargetBias(weight, go);

            if (targetUsers >= FakePlayerAmbience::FAKE_PLAYER_DEST_CROWD_SOFT_LIMIT)
                weight = DivideWeight(weight, 1u + uint32(targetUsers) * FakePlayerAmbience::TARGET_CROWD_WEIGHT_DIVISOR);

            weight = ApplyTargetAffinity(weight, go);

            if (!weight)
                return;

            MarkerCandidate candidate;
            candidate.target = go;
            candidate.isGo = true;
            candidate.targetEntry = go->GetEntry();
            candidate.standDistance = rule->standDistance > 0.0f ? rule->standDistance : profile.interactDistance;
            candidate.distance = distance;
            candidate.selectionWeight = weight;
            candidate.ruleWeight = rule->weight;
            candidate.ruleIsSpecific = rule->goEntry || rule->goType >= 0;
            candidate.targetIsFakePlayer = false;
            candidate.action = action;
            candidates.push_back(candidate);
        }

        bool PickNpcBehavior(Creature* creature, uint32 forcedBehavior, BehaviorChoice& choice)
        {
            std::vector<BehaviorChoice> choices;

            auto addSimple = [&choices](uint32 behavior, uint32 weight)
            {
                if (!weight)
                    return;
                BehaviorChoice c;
                c.behavior = behavior;
                c.weight = weight;
                choices.push_back(c);
            };

            auto addCast = [this, creature, &choices](uint32 behavior, uint32 weight)
            {
                weight = PersonaActionWeight(behavior, weight);
                if (!weight)
                    return;
                FakePlayerAmbience::SpellRow const* spell = SelectAvailableSpell(behavior, creature->GetEntry());
                if (!spell)
                    return;
                BehaviorChoice c;
                c.behavior = behavior;
                c.weight = SafeMulWeight(weight, spell->weight ? spell->weight : 1);
                c.spellId = spell->spellId;
                c.emoteState = spell->emoteState;
                c.triggered = spell->triggered;
                c.cooldownMs = spell->cooldownMs;
                c.durationMinMs = spell->minDurationMs;
                c.durationMaxMs = spell->maxDurationMs;
                choices.push_back(c);
            };

            auto addConsume = [this, creature, &choices](uint32 behavior, uint32 weight)
            {
                if (!IsFoodServiceNpc(creature))
                    return;

                weight = PersonaActionWeight(behavior, weight);
                if (!weight)
                    return;

                FakePlayerAmbience::SpellRow const* spell = SelectAvailableSpell(behavior, creature->GetEntry());
                uint32 const fallbackSpellId = behavior == FakePlayerAmbience::BEHAVIOR_EAT ?
                    FakePlayerAmbience::SPELL_EAT_VISUAL_FALLBACK : FakePlayerAmbience::SPELL_DRINK_VISUAL_FALLBACK;
                if (!spell && store && FakePlayerAmbience::SelectSpell(*store, me->GetEntry(), behavior, creature->GetEntry()))
                    return;
                if (!spell && (!sSpellMgr->GetSpellInfo(fallbackSpellId) || IsSpellOnLocalCooldown(fallbackSpellId)))
                    return;

                BehaviorChoice c;
                FillSpellBehaviorChoice(
                    c, behavior, weight, spell, fallbackSpellId, true, 45000u,
                    behavior == FakePlayerAmbience::BEHAVIOR_EAT ? 8000u : 5000u,
                    behavior == FakePlayerAmbience::BEHAVIOR_EAT ? 14000u : 9000u);
                choices.push_back(c);
            };

            bool const fakeTarget = IsFakePlayerTarget(creature);
            if (fakeTarget)
            {
                bool const forcedConversation = forcedBehavior == FakePlayerAmbience::BEHAVIOR_CONVERSATION;
                if ((forcedConversation || forcedBehavior == FakePlayerAmbience::BEHAVIOR_NONE) &&
                    CanOfferConversationTo(creature, forcedConversation))
                {
                    addSimple(
                        FakePlayerAmbience::BEHAVIOR_CONVERSATION,
                        PersonaActionWeight(FakePlayerAmbience::BEHAVIOR_CONVERSATION, forcedConversation ? 100u : 20u));
                }
            }
            else
            {

                if (forcedBehavior == FakePlayerAmbience::BEHAVIOR_TALK_NPC)
                    addSimple(FakePlayerAmbience::BEHAVIOR_TALK_NPC,
                        PersonaActionWeight(FakePlayerAmbience::BEHAVIOR_TALK_NPC, std::max<uint16>(profile.weightTalkNpc, 1)));
                else if (forcedBehavior == FakePlayerAmbience::BEHAVIOR_PAUSE_NPC)
                    addSimple(FakePlayerAmbience::BEHAVIOR_PAUSE_NPC,
                        PersonaActionWeight(FakePlayerAmbience::BEHAVIOR_PAUSE_NPC, std::max<uint16>(profile.weightPauseNpc, 1)));
                else if (forcedBehavior == FakePlayerAmbience::BEHAVIOR_CAST_NPC)
                    addCast(FakePlayerAmbience::BEHAVIOR_CAST_NPC, std::max<uint16>(profile.weightCastNpc, 1));
                else if (forcedBehavior == FakePlayerAmbience::BEHAVIOR_EAT)
                    addConsume(FakePlayerAmbience::BEHAVIOR_EAT, 10);
                else if (forcedBehavior == FakePlayerAmbience::BEHAVIOR_DRINK)
                    addConsume(FakePlayerAmbience::BEHAVIOR_DRINK, 10);
                else if (forcedBehavior == FakePlayerAmbience::BEHAVIOR_NONE)
                {
                    addSimple(FakePlayerAmbience::BEHAVIOR_TALK_NPC,
                        PersonaActionWeight(FakePlayerAmbience::BEHAVIOR_TALK_NPC, profile.weightTalkNpc));
                    addSimple(FakePlayerAmbience::BEHAVIOR_PAUSE_NPC,
                        PersonaActionWeight(FakePlayerAmbience::BEHAVIOR_PAUSE_NPC, profile.weightPauseNpc));
                    addCast(FakePlayerAmbience::BEHAVIOR_CAST_NPC, profile.weightCastNpc);
                    addConsume(FakePlayerAmbience::BEHAVIOR_EAT, 5);
                    addConsume(FakePlayerAmbience::BEHAVIOR_DRINK, 6);
                }
            }

            BehaviorChoice const* selected = FakePlayerAmbience::SelectWeighted(
                choices,
                [](BehaviorChoice const& c) { return c.behavior && c.weight; },
                [](BehaviorChoice const& c) { return c.weight; });

            if (!selected)
                return false;

            choice = *selected;
            return true;
        }

        bool PickGoBehavior(GameObject* go, uint32 forcedBehavior, BehaviorChoice& choice)
        {
            std::vector<BehaviorChoice> choices;

            auto addSimple = [&choices](uint32 behavior, uint32 weight)
            {
                if (!weight)
                    return;
                BehaviorChoice c;
                c.behavior = behavior;
                c.weight = weight;
                choices.push_back(c);
            };

            auto addCast = [this, go, &choices](uint32 behavior, uint32 weight)
            {
                weight = PersonaActionWeight(behavior, weight);
                if (!weight)
                    return;
                FakePlayerAmbience::SpellRow const* spell = SelectAvailableSpell(behavior, go->GetEntry());
                if (!spell)
                    return;
                BehaviorChoice c;
                c.behavior = behavior;
                c.weight = SafeMulWeight(weight, spell->weight ? spell->weight : 1);
                c.spellId = spell->spellId;
                c.emoteState = spell->emoteState;
                c.triggered = spell->triggered;
                c.cooldownMs = spell->cooldownMs;
                c.durationMinMs = spell->minDurationMs;
                c.durationMaxMs = spell->maxDurationMs;
                choices.push_back(c);
            };

            auto addProfession = [this, go, &choices](uint32 weight)
            {
                if (!IsProfessionStation(go))
                    return;

                weight = PersonaActionWeight(FakePlayerAmbience::BEHAVIOR_CRAFT, weight);
                if (!weight)
                    return;

                FakePlayerAmbience::SpellRow const* spell = SelectAvailableSpellIf(
                    FakePlayerAmbience::BEHAVIOR_CRAFT,
                    go->GetEntry(),
                    [this, go](FakePlayerAmbience::SpellRow const& row)
                    {
                        return IsProfessionSpellAllowedAtStation(go, row.spellId);
                    });

                FakePlayerAmbience::SpellRow const* configured = store ? FakePlayerAmbience::SelectSpellIf(
                    *store,
                    me->GetEntry(),
                    FakePlayerAmbience::BEHAVIOR_CRAFT,
                    go->GetEntry(),
                    [this, go](FakePlayerAmbience::SpellRow const& row)
                    {
                        return IsProfessionSpellAllowedAtStation(go, row.spellId);
                    }) : nullptr;
                if (!spell && configured)
                    return;

                uint32 fallbackSpellId = FakePlayerAmbience::SPELL_ENGINEERING_VISUAL_FALLBACK;
                if (ProfessionStationFocus(go) == FakePlayerAmbience::SPELL_FOCUS_FORGE &&
                    sSpellMgr->GetSpellInfo(FakePlayerAmbience::SPELL_SMELTING_VISUAL_FALLBACK) && roll_chance_i(60))
                {
                    fallbackSpellId = FakePlayerAmbience::SPELL_SMELTING_VISUAL_FALLBACK;
                }

                if (!spell && (!sSpellMgr->GetSpellInfo(fallbackSpellId) || IsSpellOnLocalCooldown(fallbackSpellId)))
                    return;

                BehaviorChoice c;
                FillSpellBehaviorChoice(c, FakePlayerAmbience::BEHAVIOR_CRAFT, weight, spell,
                    fallbackSpellId, false, 60000u, 12000u, 24000u);
                choices.push_back(c);
            };

            if (forcedBehavior == FakePlayerAmbience::BEHAVIOR_USE_GO)
                addSimple(FakePlayerAmbience::BEHAVIOR_USE_GO,
                    PersonaActionWeight(FakePlayerAmbience::BEHAVIOR_USE_GO, std::max<uint16>(profile.weightUseGo, 1)));
            else if (forcedBehavior == FakePlayerAmbience::BEHAVIOR_CAST_GO)
                addCast(FakePlayerAmbience::BEHAVIOR_CAST_GO, std::max<uint16>(profile.weightCastGo, 1));
            else if (forcedBehavior == FakePlayerAmbience::BEHAVIOR_CRAFT)
                addProfession(10);
            else if (forcedBehavior == FakePlayerAmbience::BEHAVIOR_NONE)
            {
                addSimple(FakePlayerAmbience::BEHAVIOR_USE_GO,
                    PersonaActionWeight(FakePlayerAmbience::BEHAVIOR_USE_GO, profile.weightUseGo));
                addCast(FakePlayerAmbience::BEHAVIOR_CAST_GO, profile.weightCastGo);
                uint32 const professionWeight = currentPersona == FakePlayerAmbience::PERSONA_CRAFTER ? 18u :
                    (HasPersonaTrait(0x53544154494F4E43ULL, 30) ? 5u : 0u);
                addProfession(professionWeight);
            }

            BehaviorChoice const* selected = FakePlayerAmbience::SelectWeighted(
                choices,
                [](BehaviorChoice const& c) { return c.behavior && c.weight; },
                [](BehaviorChoice const& c) { return c.weight; });

            if (!selected)
                return false;

            choice = *selected;
            return true;
        }

        bool IsStrictUsablePath(PathType pathType) const
        {
            uint32 const pathBits = uint32(pathType);
            uint32 const badPathBits =
                uint32(PATHFIND_NOPATH) |
                uint32(PATHFIND_INCOMPLETE) |
                uint32(PATHFIND_SHORTCUT) |
                uint32(PATHFIND_NOT_USING_PATH);

            return (pathBits & badPathBits) == 0;
        }

        bool IsRouteUsablePath(PathType pathType) const
        {
            uint32 const pathBits = uint32(pathType);
            uint32 const fatalPathBits =
                uint32(PATHFIND_NOPATH) |
                uint32(PATHFIND_SHORTCUT) |
                uint32(PATHFIND_NOT_USING_PATH);

            return (pathBits & fatalPathBits) == 0;
        }

        bool IsRouteExactEnoughForAction(PathType pathType) const
        {
            uint32 const pathBits = uint32(pathType);
            uint32 const fuzzyPathBits =
                uint32(PATHFIND_INCOMPLETE) |
                uint32(PATHFIND_SHORT) |
                uint32(PATHFIND_FARFROMPOLY);

            return (pathBits & fuzzyPathBits) == 0;
        }

        bool TryResolveNearbyWalkableZ(float x, float y, float referenceZ, float& resolvedZ) const
        {
            if (!me->GetMap() || !std::isfinite(x) || !std::isfinite(y) || !std::isfinite(referenceZ))
                return false;

            // Preserve the existing water/flying handling first. Ground-only actors then use the same
            // two-height choice as WorldObject::MovePosition and NPCBot wanderers: the floor around the
            // intended layer versus the surface probe from MAX_HEIGHT. This catches uphill rolls whose
            // initial Z is already below terrain without blindly snapping actors onto roofs or bridges.
            resolvedZ = referenceZ;
            me->UpdateAllowedPositionZ(x, y, resolvedZ);
            if (!std::isfinite(resolvedZ) || resolvedZ <= INVALID_HEIGHT)
                return false;

            if (me->CanFly() || me->GetMap()->IsInWater(
                me->GetPhaseMask(), x, y, resolvedZ, me->GetCollisionHeight()))
                return true;

            float const upperGround = me->GetMapHeight(x, y, MAX_HEIGHT);
            float const localFloor = me->GetMapHeight(x, y, referenceZ);
            bool const hasUpperGround = std::isfinite(upperGround) && upperGround > INVALID_HEIGHT;
            bool const hasLocalFloor = std::isfinite(localFloor) && localFloor > INVALID_HEIGHT;
            if (!hasUpperGround && !hasLocalFloor)
                return false;

            // Prefer the local floor on an exact tie; it is the safer layer inside buildings and caves.
            float walkableZ = localFloor;
            if (hasUpperGround && (!hasLocalFloor ||
                std::fabs(upperGround - referenceZ) < std::fabs(localFloor - referenceZ)))
                walkableZ = upperGround;

            walkableZ += me->GetHoverHeight();
            if (!std::isfinite(walkableZ) ||
                std::fabs(walkableZ - referenceZ) > FakePlayerAmbience::ROUTE_GROUND_MAX_LAYER_DELTA)
                return false;

            resolvedZ = walkableZ;
            me->UpdateAllowedPositionZ(x, y, resolvedZ);
            return std::isfinite(resolvedZ) && resolvedZ > INVALID_HEIGHT;
        }

        bool HasStrictUsablePathTo(Position const& destination) const
        {
            if (!me->GetMap())
                return false;

            float const destX = destination.GetPositionX();
            float const destY = destination.GetPositionY();
            float const destZ = destination.GetPositionZ();
            if (!std::isfinite(destX) || !std::isfinite(destY) || !std::isfinite(destZ))
                return false;

            PathGenerator path(me);
            if (!path.CalculatePath(destX, destY, destZ, false))
                return false;

            if (!IsStrictUsablePath(path.GetPathType()))
                return false;

            return path.GetPath().size() >= 2;
        }

        bool IsSameVerticalLayerForDirectLos(WorldObject const* target, Position const& destination) const
        {
            if (!target)
                return false;

            float const currentZ = me->GetPositionZ();
            float const targetZ = target->GetPositionZ();
            float const destZ = destination.GetPositionZ();
            if (!std::isfinite(currentZ) || !std::isfinite(targetZ) || !std::isfinite(destZ))
                return false;

            return std::fabs(currentZ - targetZ) <= FakePlayerAmbience::ROUTE_DIRECT_LOS_MAX_VERTICAL_DELTA &&
                std::fabs(currentZ - destZ) <= FakePlayerAmbience::ROUTE_DIRECT_LOS_MAX_VERTICAL_DELTA &&
                std::fabs(destZ - targetZ) <= FakePlayerAmbience::ROUTE_DIRECT_LOS_MAX_VERTICAL_DELTA;
        }

        bool IsUsefulMarkerTravelEndpoint(MarkerCandidate const& candidate, Position const& end, PathType pathType) const
        {
            if (!candidate.target || !IsRouteUsablePath(pathType))
                return false;

            float const currentToTarget = FakePlayerAmbience::Distance2d(
                me->GetPositionX(), me->GetPositionY(),
                candidate.target->GetPositionX(), candidate.target->GetPositionY());
            float const endToTarget = FakePlayerAmbience::Distance2d(
                end.GetPositionX(), end.GetPositionY(),
                candidate.target->GetPositionX(), candidate.target->GetPositionY());

            if (!std::isfinite(currentToTarget) || !std::isfinite(endToTarget))
                return false;

            if (currentToTarget - endToTarget < FakePlayerAmbience::MARKER_COMMITTED_MIN_PROGRESS)
                return false;

            if (std::fabs(end.GetPositionZ() - me->GetPositionZ()) > FakePlayerAmbience::MARKER_COMMITTED_MAX_Z_JUMP)
                return false;

            if (CountFakePlayersNearPosition(end, FakePlayerAmbience::FAKE_PLAYER_DEST_CROWD_RADIUS) >= FakePlayerAmbience::MARKER_TRAVEL_ANCHOR_CROWD_LIMIT)
                return false;

            return true;
        }

        bool BuildTravelRouteToMarkerTarget(MarkerCandidate const& candidate, std::vector<Position>& outRoute) const
        {
            outRoute.clear();

            if (!candidate.target)
                return false;

            float x = candidate.target->GetPositionX();
            float y = candidate.target->GetPositionY();
            float z = candidate.target->GetPositionZ();
            if (!TryResolveNearbyWalkableZ(x, y, z, z))
                return false;

            float const o = me->GetAngle(candidate.target);
            Position destination = FakePlayerAmbience::MakePosition(x, y, z, o);
            bool exactPath = false;
            PathType pathType = PATHFIND_BLANK;

            if (!BuildRouteToPosition(destination, outRoute, exactPath, &pathType))
                return false;

            if (outRoute.empty())
                return false;

            return IsUsefulMarkerTravelEndpoint(candidate, outRoute.back(), pathType);
        }

        bool BuildRouteToMarker(MarkerCandidate const& candidate, std::vector<Position>& builtRoute, Position& finalStand, bool& exactStand)
        {
            if (!candidate.target)
                return false;

            builtRoute.clear();
            exactStand = false;

            struct RouteOption
            {
                std::vector<Position> route;
                Position stand;
                bool exact = false;
                bool direct = false;
                float score = std::numeric_limits<float>::max();
            };

            RouteOption best;
            bool found = false;
            bool const targetVisible = candidate.target->IsInWorld() && me->IsWithinLOSInMap(candidate.target);
            float const randomStart = frand(0.0f, FakePlayerAmbience::TWO_PI);
            float const preferredAngle = candidate.target->GetAngle(me);

            for (uint8 attempt = 0; attempt < FakePlayerAmbience::STAND_POSITION_ATTEMPTS; ++attempt)
            {
                float angle;
                if (attempt == 0)
                    angle = preferredAngle;
                else
                    angle = randomStart + (FakePlayerAmbience::TWO_PI * float(attempt) / float(FakePlayerAmbience::STAND_POSITION_ATTEMPTS));

                float const distanceJitter = frand(-0.35f, 0.95f);
                float const standDistance = std::clamp(candidate.standDistance + distanceJitter, 1.2f, 8.0f);

                float x = candidate.target->GetPositionX() + std::cos(angle) * standDistance;
                float y = candidate.target->GetPositionY() + std::sin(angle) * standDistance;
                float z = candidate.target->GetPositionZ();
                if (!TryResolveNearbyWalkableZ(x, y, z, z))
                    continue;

                float const o = FakePlayerAmbience::NormalizeAngle(angle + FakePlayerAmbience::PI);
                Position stand = FakePlayerAmbience::MakePosition(x, y, z, o);
                uint8 const nearbyFakes = CountFakePlayersNearPosition(stand, FakePlayerAmbience::FAKE_PLAYER_DEST_CROWD_RADIUS);

                std::vector<Position> candidateRoute;
                bool optionExact = false;
                bool direct = false;

                if (targetVisible && BuildDirectLosRouteToMarker(candidate, stand, candidateRoute))
                {
                    optionExact = true;
                    direct = true;
                }
                else
                {
                    bool pathExact = false;
                    PathType pathType = PATHFIND_BLANK;
                    if (!BuildRouteToPosition(stand, candidateRoute, pathExact, &pathType))
                        continue;

                    if (candidateRoute.empty())
                        continue;

                    Position const& end = candidateRoute.back();
                    float const endToStand = FakePlayerAmbience::Distance2d(end.GetPositionX(), end.GetPositionY(), stand.GetPositionX(), stand.GetPositionY());
                    float const endZ = std::fabs(end.GetPositionZ() - stand.GetPositionZ());
                    optionExact = endToStand <= FakePlayerAmbience::ROUTE_DIRECT_LOS_ENDPOINT_2D &&
                        endZ <= FakePlayerAmbience::ROUTE_DIRECT_LOS_ENDPOINT_Z;

                    if (pathExact)
                        optionExact = true;

                    if (!optionExact && !IsUsefulMarkerTravelEndpoint(candidate, end, pathType))
                        continue;
                }

                float const actualStandDistance = FakePlayerAmbience::Distance2d(candidate.target->GetPositionX(), candidate.target->GetPositionY(), stand.GetPositionX(), stand.GetPositionY());
                float score = std::fabs(actualStandDistance - candidate.standDistance) * 4.0f;
                score += std::fabs(stand.GetPositionZ() - candidate.target->GetPositionZ()) * 3.0f;
                score += float(nearbyFakes) * 35.0f;
                score += float(attempt) * 0.75f;

                if (candidate.targetIsFakePlayer)
                    score += 45.0f;
                if (direct)
                    score -= 30.0f;
                if (optionExact)
                    score -= 10.0f;
                if (candidate.ruleIsSpecific)
                    score -= 8.0f;
                if (nearbyFakes >= FakePlayerAmbience::FAKE_PLAYER_DEST_CROWD_SOFT_LIMIT + 2u)
                    score += 80.0f;

                if (!found || score < best.score)
                {
                    best.route = candidateRoute;
                    best.stand = stand;
                    best.exact = optionExact;
                    best.direct = direct;
                    best.score = score;
                    found = true;
                }
            }

            if (!found)
            {
                std::vector<Position> targetRoute;
                if (BuildTravelRouteToMarkerTarget(candidate, targetRoute))
                {
                    builtRoute = targetRoute;
                    finalStand = targetRoute.back();
                    exactStand = false;
                    return true;
                }
            }

            if (!found || best.route.empty())
                return false;

            builtRoute = best.route;
            finalStand = best.stand;
            exactStand = best.exact;
            return true;
        }

        bool BuildDirectLosRouteToMarker(MarkerCandidate const& candidate, Position const& stand, std::vector<Position>& outRoute) const
        {
            outRoute.clear();

            if (!candidate.target || !candidate.target->IsInWorld() || !me->IsWithinLOSInMap(candidate.target))
                return false;

            if (!IsSameVerticalLayerForDirectLos(candidate.target, stand))
                return false;

            if (!HasStrictUsablePathTo(stand))
                return false;

            float const destX = stand.GetPositionX();
            float const destY = stand.GetPositionY();
            float const destZ = stand.GetPositionZ();
            if (!std::isfinite(destX) || !std::isfinite(destY) || !std::isfinite(destZ))
                return false;

            float const totalMove = FakePlayerAmbience::Distance2d(me->GetPositionX(), me->GetPositionY(), destX, destY);
            if (totalMove < FakePlayerAmbience::ROUTE_MIN_REAL_PROGRESS)
                return false;

            // Same-room / open-plaza case. If the marker itself is visible, do not breadcrumb the walk.
            // MovePoint can still use movement/pathing internally; the ambience AI just avoids visible stutter-points.
            outRoute.push_back(stand);
            return true;
        }

        bool BuildRouteToPosition(Position const& destination, std::vector<Position>& outRoute, bool& exactPath, PathType* outPathType = nullptr) const
        {
            outRoute.clear();
            exactPath = false;
            if (outPathType)
                *outPathType = PATHFIND_BLANK;

            if (!me->GetMap())
                return false;

            float const destX = destination.GetPositionX();
            float const destY = destination.GetPositionY();
            float const destZ = destination.GetPositionZ();
            if (!std::isfinite(destX) || !std::isfinite(destY) || !std::isfinite(destZ))
                return false;

            PathGenerator path(me);
            if (!path.CalculatePath(destX, destY, destZ, false))
                return false;

            PathType const pathType = path.GetPathType();
            if (outPathType)
                *outPathType = pathType;

            if (!IsRouteUsablePath(pathType))
                return false;

            auto const& points = path.GetPath();
            if (points.size() < 2)
                return false;

            exactPath = IsRouteExactEnoughForAction(pathType);

            // Always hand MovePoint the endpoint the navmesh actually resolved. For a two-point path the
            // movement generator may use a direct spline, so retaining the uncorrected requested Z here can
            // put the creature beneath an uphill surface even though the preflight path itself was valid.
            auto const& endPoint = points.back();
            if (!std::isfinite(endPoint.x) || !std::isfinite(endPoint.y) || !std::isfinite(endPoint.z))
                return false;

            float routeEndZ = endPoint.z;
            if (!TryResolveNearbyWalkableZ(endPoint.x, endPoint.y, endPoint.z, routeEndZ))
                return false;

            Position routeEnd = FakePlayerAmbience::MakePosition(
                endPoint.x, endPoint.y, routeEndZ, destination.GetOrientation());

            outRoute.push_back(routeEnd);

            Position const& end = outRoute.back();
            float const totalMove = FakePlayerAmbience::Distance2d(me->GetPositionX(), me->GetPositionY(), end.GetPositionX(), end.GetPositionY());
            return totalMove >= FakePlayerAmbience::ROUTE_MIN_REAL_PROGRESS;
        }

        bool TryStartRandomRoute(uint32 purpose)
        {
            float const maxDistance = std::clamp(
                profile.wanderDistance > 1.0f ? profile.wanderDistance : profile.homeRadius,
                FakePlayerAmbience::LOCAL_NUDGE_MAX_DISTANCE,
                FakePlayerAmbience::RANDOM_TRIP_MAX_DISTANCE);

            std::vector<Position> bestRoute;
            float bestScore = -1.0f;

            for (uint8 attempt = 0; attempt < FakePlayerAmbience::RANDOM_TRIP_ATTEMPTS; ++attempt)
            {
                float const distance = frand(FakePlayerAmbience::RANDOM_TRIP_MIN_DISTANCE, maxDistance);
                float const angle = frand(0.0f, FakePlayerAmbience::TWO_PI);
                float x = me->GetPositionX() + std::cos(angle) * distance;
                float y = me->GetPositionY() + std::sin(angle) * distance;
                float z = me->GetPositionZ();
                if (!TryResolveNearbyWalkableZ(x, y, z, z))
                    continue;

                // The home radius is a soft governor, not a prison. Let them breathe, but do not let one bad roll leave town.
                float const fromHome = FakePlayerAmbience::Distance2d(x, y, home.GetPositionX(), home.GetPositionY());
                if (fromHome > std::max(60.0f, profile.homeRadius * 1.75f))
                    continue;

                Position dest = FakePlayerAmbience::MakePosition(x, y, z, angle);
                std::vector<Position> candidateRoute;
                bool exact = false;
                if (!BuildRouteToPosition(dest, candidateRoute, exact))
                    continue;

                Position const& end = candidateRoute.back();
                float const travel = FakePlayerAmbience::Distance2d(me->GetPositionX(), me->GetPositionY(), end.GetPositionX(), end.GetPositionY());
                if (travel < FakePlayerAmbience::RANDOM_TRIP_MIN_DISTANCE)
                    continue;

                float score = travel;
                if (exact)
                    score += 8.0f;
                score -= std::fabs(end.GetPositionZ() - me->GetPositionZ()) * 0.75f;

                if (score > bestScore)
                {
                    bestScore = score;
                    bestRoute = candidateRoute;
                }
            }

            if (bestRoute.empty())
                return false;

            StartRoute(bestRoute, purpose, FakePlayerAmbience::BEHAVIOR_NONE, ObjectGuid(), false, 0.0f, 0, 0, true, 0, 0, 0);
            return true;
        }

        bool TryStartLocalNudgeRoute()
        {
            for (uint8 attempt = 0; attempt < FakePlayerAmbience::LOCAL_NUDGE_ATTEMPTS; ++attempt)
            {
                float const distance = frand(FakePlayerAmbience::LOCAL_NUDGE_MIN_DISTANCE, FakePlayerAmbience::LOCAL_NUDGE_MAX_DISTANCE);
                float const angle = frand(0.0f, FakePlayerAmbience::TWO_PI);
                float x = me->GetPositionX() + std::cos(angle) * distance;
                float y = me->GetPositionY() + std::sin(angle) * distance;
                float z = me->GetPositionZ();
                if (!TryResolveNearbyWalkableZ(x, y, z, z))
                    continue;

                Position dest = FakePlayerAmbience::MakePosition(x, y, z, angle);
                std::vector<Position> candidateRoute;
                bool exact = false;
                if (!BuildRouteToPosition(dest, candidateRoute, exact))
                    continue;

                StartRoute(candidateRoute, FakePlayerAmbience::ROUTE_LOCAL_NUDGE, FakePlayerAmbience::BEHAVIOR_NONE, ObjectGuid(), false, 0.0f, 0, 0, true, 0, 0, 0);
                return true;
            }

            return false;
        }

        bool TryStartMountTrip()
        {
            if (!store || !CanUseMountHere())
                return false;

            std::vector<FakePlayerAmbience::MountRow> const* rows = FakePlayerAmbience::FindMountRows(*store, me->GetEntry());
            if (!rows)
                return false;

            uint8 const level = me->GetLevel();
            FakePlayerAmbience::MountRow const* mount = FakePlayerAmbience::SelectWeighted(
                *rows,
                [level](FakePlayerAmbience::MountRow const& row)
                {
                    return row.spellId && row.weight && level >= row.minLevel && level <= row.maxLevel && sSpellMgr->GetSpellInfo(row.spellId);
                },
                [](FakePlayerAmbience::MountRow const& row) { return row.weight; });

            if (!mount)
                return false;

            SpellInfo const* spellInfo = sSpellMgr->GetSpellInfo(mount->spellId);
            if (!spellInfo)
                return false;

            StopEverything(false);
            ClearVisualState();
            StopMotionIdle();

            routeSpellId = mount->spellId;
            mountStartRetries = 0;
            mountHoldUntilMs = 0;

            SendAmbientText(FakePlayerAmbience::BEHAVIOR_MOUNT, nullptr);
            me->CastSpell(me, mount->spellId, false);

            uint32 castTimeMs = 0;
            int32 const rawCastTime = spellInfo->CalcCastTime();
            if (rawCastTime > 0)
                castTimeMs = uint32(rawCastTime);

            uint32 const startDelay = castTimeMs ? castTimeMs + 250u : 750u;
            events.ScheduleEvent(FakePlayerAmbience::EVENT_START_MOUNT_ROUTE, Milliseconds(startDelay));
            return true;
        }

        void StartMountedRouteAfterCast()
        {
            if (!me->IsAlive() || me->IsInCombat())
            {
                ScheduleNextDecision(1000);
                return;
            }

            if (!CanUseMountHere() || DismountIfIndoors())
            {
                ScheduleNextDecision(1000);
                return;
            }

            if (!me->HasAuraType(SPELL_AURA_MOUNTED) && !me->IsMounted())
            {
                if (mountStartRetries < FakePlayerAmbience::MOUNT_START_MAX_RETRIES)
                {
                    ++mountStartRetries;
                    events.ScheduleEvent(FakePlayerAmbience::EVENT_START_MOUNT_ROUTE, Milliseconds(FakePlayerAmbience::MOUNT_START_RETRY_MS));
                    return;
                }

                ScheduleNextDecision(1500);
                return;
            }

            EnsureMountHoldStarted();

            if (TryStartMarkerRoute(FakePlayerAmbience::BEHAVIOR_NONE, true))
                return;
            if (TryStartRandomRoute(FakePlayerAmbience::ROUTE_MOUNTED))
                return;
            if (TryStartLocalNudgeRoute())
                return;

            PlanFailed("mounted route failed");
            ScheduleNextDecision(1000);
        }

        void StartRoute(
            std::vector<Position> const& newRoute,
            uint32 purpose,
            uint32 behavior,
            ObjectGuid const& targetGuid,
            bool targetIsGo,
            float interactionDistance,
            uint32 spellId,
            uint32 emoteState,
            bool triggered,
            uint32 cooldownMs,
            uint32 durationMinMs,
            uint32 durationMaxMs)
        {
            if (newRoute.empty())
            {
                PlanFailed("empty route");
                ScheduleNextDecision(500);
                return;
            }

            events.CancelEvent(FakePlayerAmbience::EVENT_ACTION_DONE);
            events.CancelEvent(FakePlayerAmbience::EVENT_DECIDE);
            events.CancelEvent(FakePlayerAmbience::EVENT_MOVEMENT_TIMEOUT);
            events.CancelEvent(FakePlayerAmbience::EVENT_MOVEMENT_WATCHDOG);

            route = newRoute;
            routeIndex = 0;
            routeActive = true;
            currentSegmentValid = false;
            routePurpose = purpose;
            routeBehavior = behavior;
            routeTargetGuid = targetGuid;
            routeTargetIsGo = targetIsGo;
            routeInteractionDistance = interactionDistance;
            routeSpellId = spellId;
            routeEmoteState = emoteState;
            routeSpellTriggered = triggered;
            routeSpellCooldownMs = cooldownMs;
            routeActionDurationMinMs = durationMinMs;
            routeActionDurationMaxMs = durationMaxMs;
            routeStalls = 0;
            routeStartPosition = FakePlayerAmbience::MakePosition(me->GetPositionX(), me->GetPositionY(), me->GetPositionZ(), me->GetOrientation());

            ClearVisualState();
            me->SetStandState(UNIT_STAND_STATE_STAND);
            MoveNextRouteSegment(false);
        }

        void MoveNextRouteSegment(bool chainedFromMovementInform)
        {
            if (!routeActive)
                return;

            if (routeIndex >= route.size())
            {
                OnRouteArrived();
                return;
            }

            Position const& dest = route[routeIndex];
            currentSegmentStart = FakePlayerAmbience::MakePosition(me->GetPositionX(), me->GetPositionY(), me->GetPositionZ(), me->GetOrientation());
            currentSegmentDest = dest;
            currentSegmentValid = true;
            segmentStartMs = NowMs();
            watchdogLastSampleMs = segmentStartMs;
            watchdogStallMs = 0;
            watchdogLastPosition = currentSegmentStart;

            float const segmentDistance = me->GetDistance(dest);
            uint32 timeoutMs = uint32(float(FakePlayerAmbience::MOVEMENT_TIMEOUT_MIN_MS) + segmentDistance * FakePlayerAmbience::MOVEMENT_TIMEOUT_MS_PER_YARD);
            timeoutMs = std::clamp(timeoutMs, FakePlayerAmbience::MOVEMENT_TIMEOUT_MIN_MS, FakePlayerAmbience::MOVEMENT_TIMEOUT_MAX_MS);

            events.CancelEvent(FakePlayerAmbience::EVENT_MOVEMENT_TIMEOUT);
            events.CancelEvent(FakePlayerAmbience::EVENT_MOVEMENT_WATCHDOG);
            events.ScheduleEvent(FakePlayerAmbience::EVENT_MOVEMENT_TIMEOUT, Milliseconds(timeoutMs));
            events.ScheduleEvent(FakePlayerAmbience::EVENT_MOVEMENT_WATCHDOG, Milliseconds(FakePlayerAmbience::MOVEMENT_WATCHDOG_INTERVAL_MS));

            if (!chainedFromMovementInform)
                me->GetMotionMaster()->Clear(false);
            me->GetMotionMaster()->MovePoint(
                FakePlayerAmbience::POINT_ROUTE,
                dest.GetPositionX(),
                dest.GetPositionY(),
                dest.GetPositionZ(),
                FORCED_MOVEMENT_NONE,
                0.0f,
                0.0f,
                true,
                false);
        }

        void FinishCurrentSegment(bool movementInform)
        {
            events.CancelEvent(FakePlayerAmbience::EVENT_MOVEMENT_TIMEOUT);
            events.CancelEvent(FakePlayerAmbience::EVENT_MOVEMENT_WATCHDOG);

            if (!currentSegmentValid)
                return;

            float const moved = FakePlayerAmbience::Distance2d(
                currentSegmentStart.GetPositionX(),
                currentSegmentStart.GetPositionY(),
                me->GetPositionX(),
                me->GetPositionY());

            float const movedZ = std::fabs(me->GetPositionZ() - currentSegmentStart.GetPositionZ());

            if (movementInform || moved >= FakePlayerAmbience::ROUTE_MIN_REAL_PROGRESS || movedZ >= 0.75f)
            {
                lastAnyProgressMs = NowMs();
                consecutiveMovementFailures = 0;
            }

            currentSegmentValid = false;
        }

        void MovementWatchdogTick()
        {
            if (!routeActive || !currentSegmentValid)
                return;

            uint32 const now = NowMs();

            float const moved = FakePlayerAmbience::Distance2d(
                me->GetPositionX(), me->GetPositionY(),
                watchdogLastPosition.GetPositionX(), watchdogLastPosition.GetPositionY());
            float const movedZ = std::fabs(me->GetPositionZ() - watchdogLastPosition.GetPositionZ());

            uint32 const elapsed = watchdogLastSampleMs ? now - watchdogLastSampleMs : FakePlayerAmbience::MOVEMENT_WATCHDOG_INTERVAL_MS;
            watchdogLastSampleMs = now;

            if (moved >= FakePlayerAmbience::MOVEMENT_WATCHDOG_MIN_STEP_2D || movedZ >= FakePlayerAmbience::MOVEMENT_WATCHDOG_MIN_STEP_Z)
            {
                watchdogStallMs = 0;
                watchdogLastPosition.Relocate(me->GetPositionX(), me->GetPositionY(), me->GetPositionZ(), me->GetOrientation());
                lastAnyProgressMs = now;
                events.ScheduleEvent(FakePlayerAmbience::EVENT_MOVEMENT_WATCHDOG, Milliseconds(FakePlayerAmbience::MOVEMENT_WATCHDOG_INTERVAL_MS));
                return;
            }

            watchdogStallMs += elapsed;
            if (watchdogStallMs < FakePlayerAmbience::MOVEMENT_STALL_ABORT_MS)
            {
                events.ScheduleEvent(FakePlayerAmbience::EVENT_MOVEMENT_WATCHDOG, Milliseconds(FakePlayerAmbience::MOVEMENT_WATCHDOG_INTERVAL_MS));
                return;
            }

            HandleSegmentFailed("movement stalled");
        }

        void HandleSegmentFailed(char const* reason)
        {
            if (!routeActive)
                return;

            if (consecutiveMovementFailures < std::numeric_limits<uint16>::max())
                ++consecutiveMovementFailures;

            events.CancelEvent(FakePlayerAmbience::EVENT_MOVEMENT_TIMEOUT);
            events.CancelEvent(FakePlayerAmbience::EVENT_MOVEMENT_WATCHDOG);
            me->StopMoving();
            me->GetMotionMaster()->Clear(false);
            me->GetMotionMaster()->MoveIdle();

            bool const committedRoute = CurrentRouteUsesCommittedMarker();
            ++routeStalls;

            if (DebugEnabled())
            {
                LOG_INFO(FakePlayerAmbience::LOG_FILTER,
                    "Fake-player segment failed: entry={} guid={} routeIndex={} routeSize={} stalls={} failures={} reason={}",
                    me->GetEntry(), me->GetGUID().ToString(), routeIndex, route.size(), routeStalls, consecutiveMovementFailures, reason ? reason : "unknown");
            }

            if (conversationState == FakePlayerAmbience::CONVERSATION_APPROACHING)
            {
                EndConversation(true, false, false);
                ScheduleNextDecision(FakePlayerAmbience::RandomMs(1200, 3000));
                return;
            }

            if (committedRoute)
            {
                ClearRouteState();
                if (TryContinueCommittedMarkerPursuit(reason ? reason : "segment failed", true))
                    return;
            }

            AbortRoute(reason ? reason : "segment failed", false);

            // Do not let one bad segment collapse the whole actor into doorway shuffling.
            // Try a fresh marker/routed plan first; local nudges are the last ditch, not the lifestyle.
            if (TryStartMarkerRoute(FakePlayerAmbience::BEHAVIOR_NONE, IsMountedNow()))
                return;

            if (TryStartRandomRoute(IsMountedNow() ? FakePlayerAmbience::ROUTE_MOUNTED : FakePlayerAmbience::ROUTE_RANDOM))
                return;

            if (TryStartLocalNudgeRoute())
                return;

            TryEmergencyHardReset(reason ? reason : "segment failed");
            ScheduleNextDecision(FailedPlanRetryDelay());
        }

        void AbortRoute(char const* reason, bool clearMotion)
        {
            if (DebugEnabled() && routeActive)
            {
                LOG_INFO(FakePlayerAmbience::LOG_FILTER,
                    "Aborting fake-player route: entry={} guid={} reason={}",
                    me->GetEntry(), me->GetGUID().ToString(), reason ? reason : "unknown");
            }

            if (clearMotion)
                StopMotionIdle();

            if (conversationState == FakePlayerAmbience::CONVERSATION_APPROACHING)
                EndConversation(true, false, false);

            ClearRouteState();
        }

        void OnRouteArrived()
        {
            FinishCurrentSegment(true);
            StopMotionIdle();

            uint32 const now = NowMs();
            lastMoveSuccessMs = now;
            lastAnyProgressMs = now;
            consecutivePlanFailures = 0;
            consecutiveMovementFailures = 0;
            stationaryChain = 0;

            bool const wasMountedRoute = routePurpose == FakePlayerAmbience::ROUTE_MOUNTED;
            bool const wasMarkerTravelAnchor = (routePurpose == FakePlayerAmbience::ROUTE_MARKER || routePurpose == FakePlayerAmbience::ROUTE_MOUNTED) &&
                routeBehavior == FakePlayerAmbience::BEHAVIOR_NONE && !routeTargetGuid.IsEmpty();
            bool const wasCommittedMarkerRoute = CurrentRouteUsesCommittedMarker();
            uint32 const behavior = routeBehavior;
            ObjectGuid const targetGuid = routeTargetGuid;
            bool const targetIsGo = routeTargetIsGo;
            float const interactionDistance = routeInteractionDistance;
            uint32 const spellId = routeSpellId;
            uint32 const emoteState = routeEmoteState;
            bool const spellTriggered = routeSpellTriggered;
            uint32 const spellCooldownMs = routeSpellCooldownMs;
            uint32 const actionDurationMinMs = routeActionDurationMinMs;
            uint32 const actionDurationMaxMs = routeActionDurationMaxMs;

            ClearRouteState();

            if (behavior != FakePlayerAmbience::BEHAVIOR_NONE && !targetGuid.IsEmpty())
            {
                WorldObject* target = ResolveTarget(targetGuid, targetIsGo);
                if (target && IsCloseEnoughForAction(target, interactionDistance))
                {
                    // Exact marker routes are committed errands too. Use the
                    // common arrival path so a crowd that formed while this
                    // actor was traveling can still make it yield the target.
                    if (wasCommittedMarkerRoute)
                    {
                        if (TryRunCommittedMarkerAction(target))
                            return;
                    }
                    else
                    {
                        if (wasMountedRoute && IsMountedNow())
                        {
                            if (MountHoldExpired())
                            {
                                if (roll_chance_i(profile.dismountForInteractChance))
                                    DismountNow();
                            }
                            else
                            {
                                ScheduleNextDecision(RandomIdleDelay(0.35f, 0.65f));
                                return;
                            }
                        }

                        StartMarkerAction(behavior, target, targetIsGo, spellId, emoteState, spellTriggered, spellCooldownMs, actionDurationMinMs, actionDurationMaxMs);
                        return;
                    }
                }
            }

            if (wasCommittedMarkerRoute)
            {
                if (TryContinueCommittedMarkerPursuit("marker travel anchor arrived", true))
                    return;

                ScheduleNextDecision(RandomIdleDelay(
                    FakePlayerAmbience::MARKER_CONTINUE_IDLE_MIN_SCALE,
                    FakePlayerAmbience::MARKER_CONTINUE_IDLE_MAX_SCALE));
                return;
            }

            if (wasMarkerTravelAnchor)
            {
                // This was a legitimate leg toward a real marker, not a place to stop and do jazz hands.
                ScheduleNextDecision(RandomIdleDelay(
                    FakePlayerAmbience::MARKER_CONTINUE_IDLE_MIN_SCALE,
                    FakePlayerAmbience::MARKER_CONTINUE_IDLE_MAX_SCALE));
                return;
            }

            if (wasMountedRoute && IsMountedNow())
            {
                if (!CanUseMountHere())
                {
                    DismountNow();
                }
                else if (!MountHoldExpired())
                {
                    RebaseHomeHere(false);
                    ScheduleNextDecision(RandomIdleDelay(0.35f, 0.65f));
                    return;
                }
                else
                {
                    DismountNow();
                }
            }

            RebaseHomeHere(false);

            if (MaybeStartPostMoveAction())
                return;

            ScheduleNextDecision();
        }

        WorldObject* ResolveTarget(ObjectGuid const& guid, bool isGo) const
        {
            if (guid.IsEmpty())
                return nullptr;
            if (isGo)
                return me->GetMap() ? me->GetMap()->GetGameObject(guid) : nullptr;
            return ObjectAccessor::GetCreature(*me, guid);
        }

        bool IsCloseEnoughForAction(WorldObject* target, float interactionDistance) const
        {
            if (!target)
                return false;

            float const allowed = std::clamp(interactionDistance + 0.45f, 2.3f, 3.25f);
            if (!me->IsWithinDistInMap(target, allowed))
                return false;

            // LOS is preferred for the actual emote/cast, but do not let a missing LOS force a reset or punish movement.
            if (!me->IsWithinLOSInMap(target))
                return false;

            return true;
        }

        bool BeginProfessionVisualAction(
            uint32 behavior,
            uint32 spellId,
            uint32 emoteState,
            bool triggered,
            uint32 cooldownMs,
            uint32 minDurationMs,
            uint32 maxDurationMs,
            WorldObject* textTarget)
        {
            if (!spellId || !sSpellMgr->GetSpellInfo(spellId) || IsSpellOnLocalCooldown(spellId))
                return false;

            bool const crafting = behavior == FakePlayerAmbience::BEHAVIOR_CRAFT;
            if (emoteState)
                me->SetUInt32Value(UNIT_NPC_EMOTESTATE, emoteState);
            me->CastSpell(me, spellId, triggered);
            SetLocalSpellCooldown(spellId, cooldownMs ? cooldownMs : (crafting ? 60000u : 180000u));
            SendAmbientText(behavior, textTarget ? textTarget : me);

            uint32 actionDurationMs = RandomActionDuration(
                behavior,
                minDurationMs ? minDurationMs : (crafting ? 12000u : 3500u),
                maxDurationMs ? maxDurationMs : (crafting ? 24000u : 7000u));
            if (crafting)
            {
                actionPulseBehavior = behavior;
                actionPulseSpellId = spellId;
                actionPulseTriggered = triggered;
                actionPulsesRemaining = uint8(urand(FakePlayerAmbience::CRAFTING_PULSE_MIN, FakePlayerAmbience::CRAFTING_PULSE_MAX));
                uint32 const pulseDelayMs = CraftingPulseDelay(spellId, triggered);
                actionDurationMs = std::max(
                    actionDurationMs,
                    CraftingBatchMinDuration(spellId, triggered, actionPulsesRemaining));
                events.ScheduleEvent(FakePlayerAmbience::EVENT_ACTION_PULSE, Milliseconds(pulseDelayMs));
            }

            actionDurationMs = FakePlayerAmbience::ClampBehaviorMs(actionDurationMs);
            events.ScheduleEvent(FakePlayerAmbience::EVENT_ACTION_DONE, Milliseconds(actionDurationMs));
            return true;
        }

        bool BeginConsumeVisualAction(
            uint32 behavior,
            uint32 spellId,
            uint32 emoteState,
            bool triggered,
            uint32 cooldownMs,
            uint32 minDurationMs,
            uint32 maxDurationMs,
            WorldObject* textTarget)
        {
            if (!spellId || !sSpellMgr->GetSpellInfo(spellId) || IsSpellOnLocalCooldown(spellId))
                return false;

            bool const eating = behavior == FakePlayerAmbience::BEHAVIOR_EAT;
            DismountNow();
            me->SetStandState(UNIT_STAND_STATE_SIT);
            if (eating)
                me->SetUInt32Value(UNIT_NPC_EMOTESTATE, emoteState ? emoteState : EMOTE_STATE_EAT);
            else if (emoteState)
                me->SetUInt32Value(UNIT_NPC_EMOTESTATE, emoteState);

            me->CastSpell(me, spellId, triggered);
            SetLocalSpellCooldown(spellId, cooldownMs ? cooldownMs : 45000u);
            SendAmbientText(behavior, textTarget ? textTarget : me);

            actionPulseBehavior = behavior;
            actionPulseSpellId = spellId;
            actionPulseTriggered = triggered;
            actionPulsesRemaining = uint8(urand(FakePlayerAmbience::CONSUME_PULSE_MIN, FakePlayerAmbience::CONSUME_PULSE_MAX));
            events.ScheduleEvent(
                FakePlayerAmbience::EVENT_ACTION_PULSE,
                Milliseconds(FakePlayerAmbience::RandomMs(
                    FakePlayerAmbience::CONSUME_PULSE_MIN_MS,
                    FakePlayerAmbience::CONSUME_PULSE_MAX_MS)));

            uint32 actionDurationMs = RandomActionDuration(
                behavior,
                minDurationMs ? minDurationMs : (eating ? 8000u : 5000u),
                maxDurationMs ? maxDurationMs : (eating ? 14000u : 9000u));
            uint32 const pulseWindowMs = uint32(actionPulsesRemaining) * FakePlayerAmbience::CONSUME_PULSE_MAX_MS + 750u;
            actionDurationMs = std::max(actionDurationMs, pulseWindowMs);
            actionDurationMs = FakePlayerAmbience::ClampBehaviorMs(actionDurationMs);
            events.ScheduleEvent(FakePlayerAmbience::EVENT_ACTION_DONE, Milliseconds(actionDurationMs));
            return true;
        }

        uint32 SelectMailboxFollowupBehavior()
        {
            uint8 const chance = currentPersona == FakePlayerAmbience::PERSONA_CRAFTER ?
                FakePlayerAmbience::MAILBOX_CRAFTER_FOLLOWUP_CHANCE :
                FakePlayerAmbience::MAILBOX_FOLLOWUP_CHANCE;
            if (!roll_chance_i(chance))
                return FakePlayerAmbience::BEHAVIOR_NONE;

            bool const canCraft = HasAvailableStationaryVisual(FakePlayerAmbience::BEHAVIOR_CRAFT);
            bool const canDisenchant = HasAvailableStationaryVisual(FakePlayerAmbience::BEHAVIOR_DISENCHANT);
            if (!canCraft && !canDisenchant)
                return FakePlayerAmbience::BEHAVIOR_NONE;
            if (!canCraft)
                return FakePlayerAmbience::BEHAVIOR_DISENCHANT;
            if (!canDisenchant)
                return FakePlayerAmbience::BEHAVIOR_CRAFT;

            return roll_chance_i(FakePlayerAmbience::MAILBOX_FOLLOWUP_DISENCHANT_SHARE) ?
                FakePlayerAmbience::BEHAVIOR_DISENCHANT : FakePlayerAmbience::BEHAVIOR_CRAFT;
        }

        void StartMarkerAction(uint32 behavior, WorldObject* target, bool targetIsGo, uint32 spellId, uint32 emoteState, bool spellTriggered, uint32 spellCooldownMs, uint32 actionDurationMinMs, uint32 actionDurationMaxMs)
        {
            if (!target)
            {
                ScheduleNextDecision();
                return;
            }

            Creature* actionCreature = !targetIsGo ? ObjectAccessor::GetCreature(*me, target->GetGUID()) : nullptr;
            if (!targetIsGo && (!actionCreature || !IsEligibleAmbientNpcTarget(actionCreature)))
            {
                AbandonCommittedMarker("NPC no longer ambient-safe before arrival", true);
                ScheduleNextDecision(500);
                return;
            }

            GameObject* actionGo = targetIsGo && me->GetMap() ? me->GetMap()->GetGameObject(target->GetGUID()) : nullptr;
            if (behavior == FakePlayerAmbience::BEHAVIOR_CRAFT &&
                (!actionGo || !actionGo->isSpawned() || !IsProfessionStation(actionGo) ||
                    !IsProfessionSpellAllowedAtStation(actionGo, spellId)))
            {
                AbandonCommittedMarker("profession station changed before arrival", true);
                ScheduleNextDecision(500);
                return;
            }

            if (behavior == FakePlayerAmbience::BEHAVIOR_EAT || behavior == FakePlayerAmbience::BEHAVIOR_DRINK)
            {
                if (!actionCreature || !actionCreature->IsAlive() || !IsFoodServiceNpc(actionCreature))
                {
                    AbandonCommittedMarker("food service target changed before arrival", true);
                    ScheduleNextDecision(500);
                    return;
                }
            }

            ClearVisualState();
            StopMotionIdle();
            me->SetFacingTo(me->GetAngle(target));
            RebaseHomeHere(false);
            ClearCommittedMarkerState();
            ++stationaryChain;
            MarkRecentMarker(target->GetGUID());

            bool const isMailbox = actionGo && actionGo->GetGoType() == GAMEOBJECT_TYPE_MAILBOX;
            lastCompletedErrandWasMailbox = isMailbox;
            queuedPostActionBehavior = isMailbox ? SelectMailboxFollowupBehavior() :
                FakePlayerAmbience::BEHAVIOR_NONE;

            if (actionGo)
                MarkRecentGoType(uint32(actionGo->GetGoType()));

            uint32 minDuration = actionDurationMinMs;
            uint32 maxDuration = actionDurationMaxMs;

            switch (behavior)
            {
            case FakePlayerAmbience::BEHAVIOR_CONVERSATION:
            {
                if (BeginConversationAtMarker(actionCreature))
                    return;
                EndConversation(true, false, true);
                return;
            }

            case FakePlayerAmbience::BEHAVIOR_TALK_NPC:
                me->SetUInt32Value(UNIT_NPC_EMOTESTATE, EMOTE_STATE_TALK);
                me->HandleEmoteCommand(EMOTE_ONESHOT_TALK);
                actionPulseBehavior = FakePlayerAmbience::BEHAVIOR_TALK_NPC;
                actionPulsesRemaining = uint8(urand(1, 2));
                events.ScheduleEvent(FakePlayerAmbience::EVENT_ACTION_PULSE, Milliseconds(FakePlayerAmbience::RandomMs(2200, 3800)));
                SendAmbientText(behavior, target);
                break;

            case FakePlayerAmbience::BEHAVIOR_PAUSE_NPC:
            {
                uint32 const gesture = urand(1, 100);
                if (gesture <= 55)
                {
                    me->SetUInt32Value(UNIT_NPC_EMOTESTATE, EMOTE_STATE_TALK);
                    me->HandleEmoteCommand(EMOTE_ONESHOT_TALK);
                }
                else if (gesture <= 78)
                    me->HandleEmoteCommand(EMOTE_ONESHOT_YES);
                else if (gesture <= 90)
                    me->HandleEmoteCommand(EMOTE_ONESHOT_POINT);
                SendAmbientText(behavior, target);
                break;
            }

            case FakePlayerAmbience::BEHAVIOR_USE_GO:
                me->SetUInt32Value(UNIT_NPC_EMOTESTATE, EMOTE_STATE_USE_STANDING);
                SendAmbientText(behavior, target);
                break;

            case FakePlayerAmbience::BEHAVIOR_CAST_GO:
                me->SetUInt32Value(UNIT_NPC_EMOTESTATE, emoteState ? emoteState : EMOTE_STATE_USE_STANDING);
                if (actionGo && spellId)
                {
                    me->CastSpell(actionGo, spellId, spellTriggered);
                    SetLocalSpellCooldown(spellId, spellCooldownMs);
                }
                SendAmbientText(behavior, target);
                break;

            case FakePlayerAmbience::BEHAVIOR_CAST_NPC:
                me->SetUInt32Value(UNIT_NPC_EMOTESTATE, emoteState ? emoteState : EMOTE_STATE_READY_SPELL_OMNI);
                if (!targetIsGo && spellId)
                {
                    if (actionCreature)
                    {
                        me->CastSpell(actionCreature, spellId, spellTriggered);
                        SetLocalSpellCooldown(spellId, spellCooldownMs);
                    }
                }
                SendAmbientText(behavior, target);
                break;

            case FakePlayerAmbience::BEHAVIOR_CRAFT:
                if (BeginProfessionVisualAction(behavior, spellId, emoteState, spellTriggered,
                    spellCooldownMs, actionDurationMinMs, actionDurationMaxMs, target))
                    return;
                break;

            case FakePlayerAmbience::BEHAVIOR_EAT:
            case FakePlayerAmbience::BEHAVIOR_DRINK:
                if (BeginConsumeVisualAction(behavior, spellId, emoteState, spellTriggered,
                    spellCooldownMs, actionDurationMinMs, actionDurationMaxMs, target))
                    return;
                break;

            default:
                break;
            }

            events.ScheduleEvent(FakePlayerAmbience::EVENT_ACTION_DONE, Milliseconds(RandomActionDuration(behavior, minDuration, maxDuration)));
        }

        uint32 CraftingPulseDelay(uint32 spellId, bool triggered) const
        {
            uint32 delayMs = FakePlayerAmbience::RandomMs(
                FakePlayerAmbience::CRAFTING_PULSE_MIN_MS,
                FakePlayerAmbience::CRAFTING_PULSE_MAX_MS);
            if (!triggered)
            {
                if (SpellInfo const* spellInfo = sSpellMgr->GetSpellInfo(spellId))
                    delayMs = std::max(delayMs, spellInfo->CalcCastTime(me) + FakePlayerAmbience::RandomMs(600, 1400));
            }

            return delayMs;
        }

        uint32 CraftingBatchMinDuration(uint32 spellId, bool triggered, uint8 additionalCasts) const
        {
            if (!additionalCasts)
                return 0;

            uint32 castTimeMs = 0;
            if (!triggered)
            {
                if (SpellInfo const* spellInfo = sSpellMgr->GetSpellInfo(spellId))
                    castTimeMs = spellInfo->CalcCastTime(me);
            }

            uint32 const longestPulseGapMs = std::max(
                FakePlayerAmbience::CRAFTING_PULSE_MAX_MS,
                castTimeMs + 1400u);
            return uint32(additionalCasts) * longestPulseGapMs + castTimeMs + 750u;
        }

        void RunActionPulse()
        {
            if (!me->IsAlive() || me->IsInCombat() || !actionPulsesRemaining)
            {
                actionPulseBehavior = FakePlayerAmbience::BEHAVIOR_NONE;
                actionPulseSpellId = 0;
                actionPulseTriggered = true;
                actionPulsesRemaining = 0;
                return;
            }

            // Non-triggered cosmetic visuals can have real cast times.
            // Never interrupt one merely because its next batch pulse became due.
            if (!actionPulseTriggered && me->IsNonMeleeSpellCast(false))
            {
                events.ScheduleEvent(FakePlayerAmbience::EVENT_ACTION_PULSE, Milliseconds(500));
                return;
            }

            switch (actionPulseBehavior)
            {
            case FakePlayerAmbience::BEHAVIOR_TALK_NPC:
                me->SetUInt32Value(UNIT_NPC_EMOTESTATE, EMOTE_STATE_TALK);
                me->HandleEmoteCommand(EMOTE_ONESHOT_TALK);
                break;
            case FakePlayerAmbience::BEHAVIOR_CRAFT:
                if (actionPulseSpellId && sSpellMgr->GetSpellInfo(actionPulseSpellId))
                    me->CastSpell(me, actionPulseSpellId, actionPulseTriggered);
                break;
            case FakePlayerAmbience::BEHAVIOR_EAT:
            case FakePlayerAmbience::BEHAVIOR_DRINK:
                if (actionPulseSpellId && sSpellMgr->GetSpellInfo(actionPulseSpellId))
                    me->CastSpell(me, actionPulseSpellId, actionPulseTriggered);
                break;
            default:
                actionPulsesRemaining = 0;
                return;
            }

            --actionPulsesRemaining;
            if (!actionPulsesRemaining)
                return;

            uint32 delayMs = FakePlayerAmbience::RandomMs(2200, 3800);
            if (actionPulseBehavior == FakePlayerAmbience::BEHAVIOR_CRAFT)
                delayMs = CraftingPulseDelay(actionPulseSpellId, actionPulseTriggered);
            else if (actionPulseBehavior == FakePlayerAmbience::BEHAVIOR_EAT ||
                actionPulseBehavior == FakePlayerAmbience::BEHAVIOR_DRINK)
            {
                delayMs = FakePlayerAmbience::RandomMs(
                    FakePlayerAmbience::CONSUME_PULSE_MIN_MS,
                    FakePlayerAmbience::CONSUME_PULSE_MAX_MS);
            }
            events.ScheduleEvent(FakePlayerAmbience::EVENT_ACTION_PULSE, Milliseconds(delayMs));
        }

        bool MaybeStartPostMoveAction()
        {
            if (stationaryChain > 0)
                return false;
            if (ShouldKeepMounted())
                return false;

            bool const visible = HasRealPlayerNearby(FakePlayerAmbience::VISIBLE_PLAYER_LOD_RADIUS);
            uint8 const chance = visible ? FakePlayerAmbience::POST_MOVE_ACTION_CHANCE_VISIBLE : FakePlayerAmbience::POST_MOVE_ACTION_CHANCE_HIDDEN;
            if (!roll_chance_i(chance))
                return false;

            struct Option
            {
                uint32 behavior;
                uint32 weight;
            };

            std::vector<Option> options;
            if (profile.weightPause)
                options.push_back({ FakePlayerAmbience::BEHAVIOR_PAUSE,
                    PersonaActionWeight(FakePlayerAmbience::BEHAVIOR_PAUSE, std::min<uint32>(profile.weightPause, 24)) });
            if (profile.weightCastSelf && HasAvailableSelfCast())
                options.push_back({ FakePlayerAmbience::BEHAVIOR_CAST_SELF,
                    PersonaActionWeight(FakePlayerAmbience::BEHAVIOR_CAST_SELF, std::min<uint32>(profile.weightCastSelf, 20)) });
            if (profile.weightDance)
                options.push_back({ FakePlayerAmbience::BEHAVIOR_DANCE,
                    PersonaActionWeight(FakePlayerAmbience::BEHAVIOR_DANCE, std::min<uint32>(profile.weightDance, 10)) });
            if (profile.weightSit)
                options.push_back({ FakePlayerAmbience::BEHAVIOR_SIT,
                    PersonaActionWeight(FakePlayerAmbience::BEHAVIOR_SIT, std::min<uint32>(profile.weightSit, visible ? 4 : 8)) });
            if ((currentPersona == FakePlayerAmbience::PERSONA_CRAFTER ||
                HasPersonaTrait(0x4352414654ULL, FakePlayerAmbience::CRAFTING_PERSONA_CHANCE / 2u)) &&
                HasAvailableStationaryVisual(FakePlayerAmbience::BEHAVIOR_CRAFT))
            {
                options.push_back({ FakePlayerAmbience::BEHAVIOR_CRAFT,
                    PersonaActionWeight(FakePlayerAmbience::BEHAVIOR_CRAFT, currentPersona == FakePlayerAmbience::PERSONA_CRAFTER ? 12u : 6u) });
            }
            if (HasPersonaTrait(0x444953454E4348ULL, FakePlayerAmbience::DISENCHANT_PERSONA_CHANCE) &&
                HasAvailableStationaryVisual(FakePlayerAmbience::BEHAVIOR_DISENCHANT))
            {
                options.push_back({ FakePlayerAmbience::BEHAVIOR_DISENCHANT,
                    PersonaActionWeight(FakePlayerAmbience::BEHAVIOR_DISENCHANT, 5) });
            }
            if (HasAvailableStationaryVisual(FakePlayerAmbience::BEHAVIOR_EAT))
                options.push_back({ FakePlayerAmbience::BEHAVIOR_EAT,
                    PersonaActionWeight(FakePlayerAmbience::BEHAVIOR_EAT, 4) });
            if (HasAvailableStationaryVisual(FakePlayerAmbience::BEHAVIOR_DRINK))
                options.push_back({ FakePlayerAmbience::BEHAVIOR_DRINK,
                    PersonaActionWeight(FakePlayerAmbience::BEHAVIOR_DRINK, 5) });

            Option const* selected = FakePlayerAmbience::SelectWeighted(
                options,
                [](Option const& option) { return option.behavior && option.weight; },
                [](Option const& option) { return option.weight; });

            if (!selected)
                return false;

            StartStationaryAction(selected->behavior, nullptr);
            return true;
        }

        template <typename ExtraPred>
        FakePlayerAmbience::SpellRow const* SelectAvailableSpellIf(uint32 behavior, uint32 targetEntry, ExtraPred extraPred)
        {
            if (!store)
                return nullptr;

            return FakePlayerAmbience::SelectSpellIf(
                *store,
                me->GetEntry(),
                behavior,
                targetEntry,
                [this, &extraPred](FakePlayerAmbience::SpellRow const& row)
                {
                    return !IsSpellOnLocalCooldown(row.spellId) && extraPred(row);
                });
        }

        FakePlayerAmbience::SpellRow const* SelectAvailableSpell(uint32 behavior, uint32 targetEntry = 0)
        {
            return SelectAvailableSpellIf(
                behavior,
                targetEntry,
                [](FakePlayerAmbience::SpellRow const&) { return true; });
        }

        void FillSpellBehaviorChoice(
            BehaviorChoice& choice,
            uint32 behavior,
            uint32 weight,
            FakePlayerAmbience::SpellRow const* spell,
            uint32 fallbackSpellId,
            bool fallbackTriggered,
            uint32 fallbackCooldownMs,
            uint32 fallbackDurationMinMs,
            uint32 fallbackDurationMaxMs) const
        {
            choice.behavior = behavior;
            choice.weight = weight;
            choice.spellId = spell ? spell->spellId : fallbackSpellId;
            choice.emoteState = spell ? spell->emoteState : 0;
            choice.triggered = spell ? spell->triggered : fallbackTriggered;
            choice.cooldownMs = spell && spell->cooldownMs ? spell->cooldownMs : fallbackCooldownMs;
            choice.durationMinMs = spell ? spell->minDurationMs : fallbackDurationMinMs;
            choice.durationMaxMs = spell ? spell->maxDurationMs : fallbackDurationMaxMs;
        }

        bool HasAvailableSelfCast()
        {
            return SelectAvailableSpell(FakePlayerAmbience::BEHAVIOR_CAST_SELF) != nullptr;
        }

        uint32 FallbackVisualSpellForBehavior(uint32 behavior) const
        {
            if (behavior == FakePlayerAmbience::BEHAVIOR_CRAFT)
                return FakePlayerAmbience::SPELL_CRAFTING_VISUAL_FALLBACK;
            if (behavior == FakePlayerAmbience::BEHAVIOR_DISENCHANT)
                return FakePlayerAmbience::SPELL_DISENCHANT_VISUAL_FALLBACK;
            if (behavior == FakePlayerAmbience::BEHAVIOR_EAT)
                return FakePlayerAmbience::SPELL_EAT_VISUAL_FALLBACK;
            if (behavior == FakePlayerAmbience::BEHAVIOR_DRINK)
                return FakePlayerAmbience::SPELL_DRINK_VISUAL_FALLBACK;
            return 0;
        }

        bool HasAvailableStationaryVisual(uint32 behavior)
        {
            auto genericPredicate = [this, behavior](FakePlayerAmbience::SpellRow const& row)
            {
                return behavior != FakePlayerAmbience::BEHAVIOR_CRAFT || !IsStationOnlyProfessionSpell(row.spellId);
            };

            FakePlayerAmbience::SpellRow const* spell = SelectAvailableSpellIf(behavior, 0, genericPredicate);
            FakePlayerAmbience::SpellRow const* configured = store ? FakePlayerAmbience::SelectSpellIf(
                *store, me->GetEntry(), behavior, 0, genericPredicate) : nullptr;
            if (!spell && configured)
                return false;

            uint32 const spellId = spell ? spell->spellId : FallbackVisualSpellForBehavior(behavior);
            return spellId && sSpellMgr->GetSpellInfo(spellId) && !IsSpellOnLocalCooldown(spellId);
        }

        void StartStationaryAction(uint32 behavior, WorldObject* target)
        {
            ClearVisualState();
            StopMotionIdle();

            ++stationaryChain;

            switch (behavior)
            {
            case FakePlayerAmbience::BEHAVIOR_CAST_SELF:
            {
                if (!store)
                    break;
                FakePlayerAmbience::SpellRow const* spell = SelectAvailableSpell(FakePlayerAmbience::BEHAVIOR_CAST_SELF);
                if (!spell)
                    break;

                me->SetUInt32Value(UNIT_NPC_EMOTESTATE, spell->emoteState ? spell->emoteState : EMOTE_STATE_READY_SPELL_OMNI);
                me->CastSpell(me, spell->spellId, spell->triggered);
                SetLocalSpellCooldown(spell->spellId, spell->cooldownMs);
                SendAmbientText(behavior, me);
                events.ScheduleEvent(FakePlayerAmbience::EVENT_ACTION_DONE, Milliseconds(RandomActionDuration(behavior, spell->minDurationMs, spell->maxDurationMs)));
                return;
            }

            case FakePlayerAmbience::BEHAVIOR_CRAFT:
            case FakePlayerAmbience::BEHAVIOR_DISENCHANT:
            {
                auto genericPredicate = [this, behavior](FakePlayerAmbience::SpellRow const& row)
                {
                    return behavior != FakePlayerAmbience::BEHAVIOR_CRAFT || !IsStationOnlyProfessionSpell(row.spellId);
                };
                FakePlayerAmbience::SpellRow const* spell = SelectAvailableSpellIf(behavior, 0, genericPredicate);
                FakePlayerAmbience::SpellRow const* configured = store ? FakePlayerAmbience::SelectSpellIf(
                    *store, me->GetEntry(), behavior, 0, genericPredicate) : nullptr;
                if (!spell && configured)
                    break;
                uint32 const spellId = spell ? spell->spellId : FallbackVisualSpellForBehavior(behavior);
                bool const crafting = behavior == FakePlayerAmbience::BEHAVIOR_CRAFT;
                uint32 const emoteState = spell ? spell->emoteState : 0;
                bool const triggered = spell ? spell->triggered : false;
                uint32 const cooldownMs = spell && spell->cooldownMs ? spell->cooldownMs : (crafting ? 60000u : 180000u);
                uint32 const minDurationMs = spell ? spell->minDurationMs : (crafting ? 12000u : 3500u);
                uint32 const maxDurationMs = spell ? spell->maxDurationMs : (crafting ? 24000u : 7000u);

                if (BeginProfessionVisualAction(behavior, spellId, emoteState, triggered,
                    cooldownMs, minDurationMs, maxDurationMs, me))
                    return;
                break;
            }

            case FakePlayerAmbience::BEHAVIOR_EAT:
            case FakePlayerAmbience::BEHAVIOR_DRINK:
            {
                FakePlayerAmbience::SpellRow const* spell = SelectAvailableSpell(behavior);
                if (!spell && store && FakePlayerAmbience::SelectSpell(*store, me->GetEntry(), behavior, 0))
                    break;

                uint32 const spellId = spell ? spell->spellId : FallbackVisualSpellForBehavior(behavior);
                bool const eating = behavior == FakePlayerAmbience::BEHAVIOR_EAT;
                bool const triggered = spell ? spell->triggered : true;
                uint32 const cooldownMs = spell && spell->cooldownMs ? spell->cooldownMs : 45000u;
                uint32 const minDurationMs = spell ? spell->minDurationMs : (eating ? 8000u : 5000u);
                uint32 const maxDurationMs = spell ? spell->maxDurationMs : (eating ? 14000u : 9000u);
                if (BeginConsumeVisualAction(behavior, spellId, spell ? spell->emoteState : 0, triggered,
                    cooldownMs, minDurationMs, maxDurationMs, me))
                    return;
                break;
            }

            case FakePlayerAmbience::BEHAVIOR_SIT:
                DismountNow();
                me->SetStandState(UNIT_STAND_STATE_SIT);
                SendAmbientText(behavior, target);
                events.ScheduleEvent(FakePlayerAmbience::EVENT_ACTION_DONE, Milliseconds(RandomActionDuration(behavior)));
                return;

            case FakePlayerAmbience::BEHAVIOR_DANCE:
                DismountNow();
                me->SetStandState(UNIT_STAND_STATE_STAND);
                me->SetUInt32Value(UNIT_NPC_EMOTESTATE, EMOTE_STATE_DANCE);
                SendAmbientText(behavior, target);
                events.ScheduleEvent(FakePlayerAmbience::EVENT_ACTION_DONE, Milliseconds(RandomActionDuration(behavior)));
                return;

            case FakePlayerAmbience::BEHAVIOR_PAUSE:
            default:
            {
                uint32 const idleGesture = urand(1, 100);
                if (idleGesture <= 18)
                    me->SetUInt32Value(UNIT_NPC_EMOTESTATE, EMOTE_STATE_EAT);
                else if (idleGesture <= 30)
                    me->HandleEmoteCommand(EMOTE_ONESHOT_LOOT);
                else if (idleGesture <= 40)
                    me->HandleEmoteCommand(EMOTE_ONESHOT_KNEEL);
                SendAmbientText(FakePlayerAmbience::BEHAVIOR_PAUSE, target);
                events.ScheduleEvent(FakePlayerAmbience::EVENT_ACTION_DONE, Milliseconds(RandomActionDuration(FakePlayerAmbience::BEHAVIOR_PAUSE)));
                return;
            }
            }

            ScheduleNextDecision(500);
        }

        void FinishAction()
        {
            ClearVisualState();

            uint32 const followupBehavior = queuedPostActionBehavior;
            queuedPostActionBehavior = FakePlayerAmbience::BEHAVIOR_NONE;
            if (followupBehavior != FakePlayerAmbience::BEHAVIOR_NONE &&
                HasAvailableStationaryVisual(followupBehavior))
            {
                StartStationaryAction(followupBehavior, nullptr);
                return;
            }

            if (TryStartPostActionHomeReturn())
                return;

            ScheduleNextDecision(RandomIdleDelay(0.85f, 1.15f));
        }

        bool TryStartPostActionHomeReturn()
        {
            if (!homeInitialized || urand(1, 1000) > FakePlayerAmbience::ACTION_HOME_RETURN_CHANCE_PER_MILLE)
                return false;

            bool const preferHearthstone = urand(0, 1) == 0;
            if (preferHearthstone && TryStartForcedHearthstone())
                return true;

            if (TryStartVisualHomeReturn())
                return true;

            return !preferHearthstone && TryStartForcedHearthstone();
        }

        bool TryStartForcedHearthstone()
        {
            SpellInfo const* spellInfo = sSpellMgr->GetSpellInfo(FakePlayerAmbience::SPELL_HEARTHSTONE);
            if (!homeInitialized || !spellInfo)
                return false;

            StopEverything(false);
            hearthPending = true;
            lastHearthstoneMs = NowMs();

            SpellCastResult const castResult = me->CastSpell(me, FakePlayerAmbience::SPELL_HEARTHSTONE, false);
            if (castResult != SPELL_CAST_OK)
            {
                hearthPending = false;
                return false;
            }

            uint32 castTimeMs = 0;
            int32 const rawCastTime = spellInfo->CalcCastTime();
            if (rawCastTime > 0)
                castTimeMs = uint32(rawCastTime);

            events.ScheduleEvent(
                FakePlayerAmbience::EVENT_HEARTHSTONE_TELEPORT,
                Milliseconds(castTimeMs ? castTimeMs + 250u : FakePlayerAmbience::HEARTHSTONE_INSTANT_DELAY_MS));
            return true;
        }

        void FinishForcedHearthstoneTeleport()
        {
            if (!hearthPending || !homeInitialized)
            {
                hearthPending = false;
                ScheduleNextDecision(1000);
                return;
            }

            float x = originalHome.GetPositionX();
            float y = originalHome.GetPositionY();
            float z = originalHome.GetPositionZ();
            float const o = originalHome.GetOrientation();
            me->UpdateAllowedPositionZ(x, y, z);

            if (std::isfinite(x) && std::isfinite(y) && std::isfinite(z))
            {
                me->NearTeleportTo(x, y, z, o, true);
                home.Relocate(x, y, z, o);
                me->SetHomePosition(home);
            }

            hearthPending = false;
            ClearVisualState();
            lastMoveSuccessMs = NowMs();
            lastAnyProgressMs = lastMoveSuccessMs;
            consecutiveMovementFailures = 0;
            consecutivePlanFailures = 0;
            ScheduleNextDecision(FakePlayerAmbience::RandomMs(1200, 3500));
        }

        bool TryStartVisualHomeReturn()
        {
            if (!homeInitialized || !sSpellMgr->GetSpellInfo(FakePlayerAmbience::SPELL_HARD_RESET_VISUAL))
                return false;

            StopEverything(false);
            me->CastSpell(me, FakePlayerAmbience::SPELL_HARD_RESET_VISUAL, true);

            float x = originalHome.GetPositionX();
            float y = originalHome.GetPositionY();
            float z = originalHome.GetPositionZ();
            float const o = originalHome.GetOrientation();
            me->UpdateAllowedPositionZ(x, y, z);

            if (!std::isfinite(x) || !std::isfinite(y) || !std::isfinite(z))
            {
                ScheduleNextDecision(1000);
                return true;
            }

            me->NearTeleportTo(x, y, z, o, true);
            home.Relocate(x, y, z, o);
            me->SetHomePosition(home);
            me->CastSpell(me, FakePlayerAmbience::SPELL_HARD_RESET_VISUAL, true);

            lastMoveSuccessMs = NowMs();
            lastAnyProgressMs = lastMoveSuccessMs;
            consecutiveMovementFailures = 0;
            consecutivePlanFailures = 0;
            stationaryChain = 0;
            ScheduleNextDecision(FakePlayerAmbience::RandomMs(1200, 3500));
            return true;
        }

        bool TryEmergencyHardReset(char const* reason)
        {
            if (!homeInitialized)
                return false;

            uint32 const now = NowMs();
            bool const visible = HasRealPlayerNearby(FakePlayerAmbience::VISIBLE_PLAYER_LOD_RADIUS);

            if (now - spawnMs < FakePlayerAmbience::HARD_RESET_SPAWN_GRACE_MS)
                return false;
            if (lastHardResetMs && now - lastHardResetMs < FakePlayerAmbience::HARD_RESET_COOLDOWN_MS)
                return false;
            if (lastMoveSuccessMs && now - lastMoveSuccessMs < FakePlayerAmbience::HARD_RESET_NO_SUCCESS_MS)
                return false;
            if (lastAnyProgressMs && now - lastAnyProgressMs < FakePlayerAmbience::HARD_RESET_NO_PROGRESS_MS)
                return false;

            uint16 const requiredFailures = visible ? FakePlayerAmbience::HARD_RESET_FAILURES_VISIBLE : FakePlayerAmbience::HARD_RESET_FAILURES_HIDDEN;
            if (consecutiveMovementFailures < requiredFailures)
                return false;

            // If a player is watching, keep trying boring local recovery unless the bot has been dead-still for a very long time.
            if (visible && lastAnyProgressMs && now - lastAnyProgressMs < (FakePlayerAmbience::HARD_RESET_NO_PROGRESS_MS * 2u))
                return false;

            if (DebugEnabled())
            {
                LOG_INFO(FakePlayerAmbience::LOG_FILTER,
                    "Emergency hard reset fake-player: entry={} guid={} failures={} reason={}",
                    me->GetEntry(), me->GetGUID().ToString(), consecutiveMovementFailures, reason ? reason : "unknown");
            }

            StopEverything(false);

            if (sSpellMgr->GetSpellInfo(FakePlayerAmbience::SPELL_HARD_RESET_VISUAL))
                me->CastSpell(me, FakePlayerAmbience::SPELL_HARD_RESET_VISUAL, true);

            float x = originalHome.GetPositionX();
            float y = originalHome.GetPositionY();
            float z = originalHome.GetPositionZ();
            float const o = originalHome.GetOrientation();
            me->UpdateAllowedPositionZ(x, y, z);

            if (std::isfinite(x) && std::isfinite(y) && std::isfinite(z))
            {
                me->NearTeleportTo(x, y, z, o, true);
                home.Relocate(x, y, z, o);
                me->SetHomePosition(home);
            }

            if (sSpellMgr->GetSpellInfo(FakePlayerAmbience::SPELL_HARD_RESET_VISUAL))
                me->CastSpell(me, FakePlayerAmbience::SPELL_HARD_RESET_VISUAL, true);

            lastHardResetMs = now;
            lastMoveSuccessMs = now;
            lastAnyProgressMs = now;
            consecutivePlanFailures = 0;
            consecutiveMovementFailures = 0;
            stationaryChain = 0;
            ScheduleNextDecision(FakePlayerAmbience::RandomMs(2000, 6000));
            return true;
        }

        void RebaseHomeHere(bool force)
        {
            if (!FakePlayerAmbience::gSettings.dynamicHomeRebase || !active || !me->IsAlive() || me->IsInCombat())
                return;

            if (!force && FakePlayerAmbience::gSettings.dynamicHomeRequireIdle)
            {
                MotionMaster* motion = me->GetMotionMaster();
                if (!motion || motion->GetCurrentMovementGeneratorType() != IDLE_MOTION_TYPE)
                    return;
            }

            if (!FakePlayerAmbience::gSettings.dynamicHomeWhileMounted && (me->HasAuraType(SPELL_AURA_MOUNTED) || me->IsMounted()))
                return;

            uint32 const now = NowMs();
            if (!force && lastHomeRebaseMs && now - lastHomeRebaseMs < FakePlayerAmbience::gSettings.dynamicHomeMinMs)
                return;

            float x = me->GetPositionX();
            float y = me->GetPositionY();
            float z = me->GetPositionZ();
            float const o = me->GetOrientation();
            float correctedZ = z;
            me->UpdateAllowedPositionZ(x, y, correctedZ);
            if (std::isfinite(correctedZ) && std::fabs(correctedZ - z) <= FakePlayerAmbience::gSettings.dynamicHomeMaxZCorrection)
                z = correctedZ;

            Position newHome = FakePlayerAmbience::MakePosition(x, y, z, o);
            float const moved = FakePlayerAmbience::Distance2d(home.GetPositionX(), home.GetPositionY(), newHome.GetPositionX(), newHome.GetPositionY());
            if (moved < FakePlayerAmbience::gSettings.dynamicHomeMinDistance && std::fabs(home.GetPositionZ() - newHome.GetPositionZ()) < 1.0f)
                return;

            home = newHome;
            me->SetHomePosition(home.GetPositionX(), home.GetPositionY(), home.GetPositionZ(), home.GetOrientation());
            lastHomeRebaseMs = now;
        }

        void SendAmbientText(uint32 behavior, WorldObject* target)
        {
            if (!store)
                return;

            FakePlayerAmbience::TextRow const* text = FakePlayerAmbience::SelectText(*store, me->GetEntry(), behavior);
            if (!text)
                return;

            switch (text->chatMode)
            {
            case FakePlayerAmbience::CHAT_SAY:
                if (profile.allowSayText)
                    me->Say(text->text, LANG_UNIVERSAL, target);
                break;

            case FakePlayerAmbience::CHAT_TEXT_EMOTE:
            {
                std::string message;
                if (!text->text.empty() && text->text.front() == '\'')
                    message = Acore::StringFormat("{}{}", me->GetName(), text->text);
                else
                    message = Acore::StringFormat("{} {}", me->GetName(), text->text);
                me->TextEmote(message, target);
                break;
            }

            case FakePlayerAmbience::CHAT_NONE:
            default:
                break;
            }
        }
    };

    CreatureAI* GetAI(Creature* creature) const override
    {
        return new npc_fake_player_ambienceAI(creature);
    }
};

class fake_player_ambience_commandscript : public CommandScript
{
public:
    fake_player_ambience_commandscript() : CommandScript("fake_player_ambience_commandscript") {}

    ChatCommandTable GetCommands() const override
    {
        static ChatCommandTable table =
        {
            { "fakeambience",        HandleHelp,   SEC_GAMEMASTER, Console::No },
            { "fakeambience reload", HandleReload, SEC_GAMEMASTER, Console::No },
            { "fakeambience info",   HandleInfo,   SEC_GAMEMASTER, Console::No },
            { "fakeambience stop",   HandleStop,   SEC_GAMEMASTER, Console::No },
            { "fakeambience force",  HandleForce,  SEC_GAMEMASTER, Console::No }
        };

        return table;
    }

    static Creature* GetSelectedFake(ChatHandler* handler)
    {
        if (!handler || !handler->GetSession())
            return nullptr;

        Player* player = handler->GetSession()->GetPlayer();
        if (!player)
            return nullptr;

        Unit* selected = player->GetSelectedUnit();
        if (!selected || selected->GetTypeId() != TYPEID_UNIT)
            return nullptr;

        Creature* creature = selected->ToCreature();
        if (!creature || !creature->AI())
            return nullptr;

        if (std::string(creature->GetScriptName()) != FakePlayerAmbience::SCRIPT_NAME)
            return nullptr;

        return creature;
    }

    static bool HandleHelp(ChatHandler* handler, char const* /*args*/)
    {
        handler->SendSysMessage("Fake ambience commands:");
        handler->SendSysMessage(".fakeambience reload");
        handler->SendSysMessage(".fakeambience info - target a fake player");
        handler->SendSysMessage(".fakeambience stop - target a fake player");
        handler->SendSysMessage(".fakeambience force <talk|pause_npc|go|selfcast|gocast|npccast|sit|dance|craft|disenchant|eat|drink|conversation|mount|wander|pause|hearthstone>");
        return true;
    }

    static bool HandleReload(ChatHandler* handler, char const* /*args*/)
    {
        FakePlayerAmbience::LoadStore();
        handler->SendSysMessage("Fake player ambience DB reloaded.");
        return true;
    }

    static bool HandleInfo(ChatHandler* handler, char const* /*args*/)
    {
        Creature* creature = GetSelectedFake(handler);
        if (!creature)
        {
            handler->SendSysMessage("Target a creature using ScriptName='npc_fake_player_ambience'.");
            return false;
        }

        auto store = FakePlayerAmbience::GetStoreSnapshot();
        FakePlayerAmbience::Profile const* profile = store ? FakePlayerAmbience::FindProfile(*store, creature->GetEntry()) : nullptr;

        handler->PSendSysMessage("Fake ambience creature: name={} entry={} guid={} script={}",
            creature->GetName(),
            creature->GetEntry(),
            creature->GetGUID().ToString(),
            creature->GetScriptName());

        ObjectGuid const committedTarget = creature->AI()->GetGUID(FakePlayerAmbience::DATA_COMMITTED_MARKER);
        handler->PSendSysMessage("Committed errand target: {}",
            committedTarget.IsEmpty() ? std::string("none") : committedTarget.ToString());

        uint32 const persona = creature->AI()->GetData(FakePlayerAmbience::DATA_CURRENT_PERSONA);
        uint32 const personaSeconds = creature->AI()->GetData(FakePlayerAmbience::DATA_PERSONA_SECONDS_REMAINING);
        handler->PSendSysMessage("Temporary persona: {} (changes in {}m {}s)",
            persona < FakePlayerAmbience::PERSONA_COUNT ?
                FakePlayerAmbience::PersonaName(FakePlayerAmbience::Persona(persona)) : "unknown",
            personaSeconds / 60,
            personaSeconds % 60);

        uint32 const conversationState = creature->AI()->GetData(FakePlayerAmbience::DATA_CONVERSATION_STATE);
        ObjectGuid const conversationPartner = creature->AI()->GetGUID(FakePlayerAmbience::DATA_CONVERSATION_PARTNER);
        handler->PSendSysMessage("Conversation: state={} partner={}",
            FakePlayerAmbience::ConversationStateName(conversationState),
            conversationPartner.IsEmpty() ? std::string("none") : conversationPartner.ToString());

        if (profile)
        {
            handler->PSendSysMessage("Profile: enabled={} name='{}' scanRadius={:.1f} homeRadius={:.1f} wanderDistance={:.1f}",
                profile->enabled ? "true" : "false",
                profile->name,
                profile->scanRadius,
                profile->homeRadius,
                profile->wanderDistance);

            handler->PSendSysMessage("Weights: talk={} pauseNpc={} useGo={} castSelf={} castGo={} castNpc={} sit={} dance={} mount={} wander={} pause={}",
                profile->weightTalkNpc,
                profile->weightPauseNpc,
                profile->weightUseGo,
                profile->weightCastSelf,
                profile->weightCastGo,
                profile->weightCastNpc,
                profile->weightSit,
                profile->weightDance,
                profile->weightMount,
                profile->weightWander,
                profile->weightPause);
        }
        else
        {
            handler->SendSysMessage("No DB profile row exists for this creature entry.");
        }

        return true;
    }

    static bool HandleStop(ChatHandler* handler, char const* /*args*/)
    {
        Creature* creature = GetSelectedFake(handler);
        if (!creature)
        {
            handler->SendSysMessage("Target a creature using ScriptName='npc_fake_player_ambience'.");
            return false;
        }

        creature->AI()->SetData(FakePlayerAmbience::DATA_STOP_BEHAVIOR, 1);
        handler->SendSysMessage("Fake ambience behavior stopped.");
        return true;
    }

    static bool HandleForce(ChatHandler* handler, char const* args)
    {
        Creature* creature = GetSelectedFake(handler);
        if (!creature)
        {
            handler->SendSysMessage("Target a creature using ScriptName='npc_fake_player_ambience'.");
            return false;
        }

        if (!args || !*args)
        {
            handler->SendSysMessage("Usage: .fakeambience force <talk|pause_npc|go|selfcast|gocast|npccast|sit|dance|craft|disenchant|eat|drink|conversation|mount|wander|pause|hearthstone>");
            return false;
        }

        std::vector<std::string_view> tokens = Acore::Tokenize(args, ' ', false);
        if (tokens.empty())
        {
            handler->SendSysMessage("Usage: .fakeambience force <talk|pause_npc|go|selfcast|gocast|npccast|sit|dance|craft|disenchant|eat|drink|conversation|mount|wander|pause|hearthstone>");
            return false;
        }

        std::string behaviorName(tokens.front());
        std::transform(behaviorName.begin(), behaviorName.end(), behaviorName.begin(), [](unsigned char c)
        {
            return char(std::tolower(c));
        });

        uint32 behavior = FakePlayerAmbience::BEHAVIOR_NONE;

        if (behaviorName == "talk")
            behavior = FakePlayerAmbience::BEHAVIOR_TALK_NPC;
        else if (behaviorName == "pause_npc")
            behavior = FakePlayerAmbience::BEHAVIOR_PAUSE_NPC;
        else if (behaviorName == "go")
            behavior = FakePlayerAmbience::BEHAVIOR_USE_GO;
        else if (behaviorName == "selfcast")
            behavior = FakePlayerAmbience::BEHAVIOR_CAST_SELF;
        else if (behaviorName == "gocast")
            behavior = FakePlayerAmbience::BEHAVIOR_CAST_GO;
        else if (behaviorName == "npccast")
            behavior = FakePlayerAmbience::BEHAVIOR_CAST_NPC;
        else if (behaviorName == "sit")
            behavior = FakePlayerAmbience::BEHAVIOR_SIT;
        else if (behaviorName == "dance")
            behavior = FakePlayerAmbience::BEHAVIOR_DANCE;
        else if (behaviorName == "craft" || behaviorName == "crafting")
            behavior = FakePlayerAmbience::BEHAVIOR_CRAFT;
        else if (behaviorName == "disenchant" || behaviorName == "de")
            behavior = FakePlayerAmbience::BEHAVIOR_DISENCHANT;
        else if (behaviorName == "eat" || behaviorName == "food")
            behavior = FakePlayerAmbience::BEHAVIOR_EAT;
        else if (behaviorName == "drink")
            behavior = FakePlayerAmbience::BEHAVIOR_DRINK;
        else if (behaviorName == "conversation" || behaviorName == "chat" || behaviorName == "social")
            behavior = FakePlayerAmbience::BEHAVIOR_CONVERSATION;
        else if (behaviorName == "mount")
            behavior = FakePlayerAmbience::BEHAVIOR_MOUNT;
        else if (behaviorName == "wander")
            behavior = FakePlayerAmbience::BEHAVIOR_WANDER;
        else if (behaviorName == "pause")
            behavior = FakePlayerAmbience::BEHAVIOR_PAUSE;
        else if (behaviorName == "hearth" || behaviorName == "hearthstone")
            behavior = FakePlayerAmbience::BEHAVIOR_HEARTHSTONE;

        if (!behavior)
        {
            handler->SendSysMessage("Unknown fake ambience behavior.");
            return false;
        }

        creature->AI()->SetData(FakePlayerAmbience::DATA_FORCE_BEHAVIOR, behavior);
        handler->PSendSysMessage("Forced fake ambience behavior {} on {}.", behaviorName, creature->GetName());
        return true;
    }
};

void AddFakePlayerAmbienceScripts()
{
    new FakePlayerAmbience::fake_player_ambience_worldscript();
    new npc_fake_player_ambience();
    new fake_player_ambience_commandscript();
}
