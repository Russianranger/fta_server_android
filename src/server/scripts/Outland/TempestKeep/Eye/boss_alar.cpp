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

#include "CreatureScript.h"
#include "GameObjectScript.h"
#include "Group.h"
#include "Log.h"
#include "Map.h"
#include "MoveSplineInit.h"
#include "MotionMaster.h"
#include "ObjectAccessor.h"
#include "ScriptedCreature.h"
#include "SpellScriptLoader.h"
#include "ThreatManager.h"
#include "WaypointMgr.h"
#include "bot_ai.h"
#include "botmgr.h"
#include "the_eye.h"
#include <algorithm>
#include <array>
#include <cmath>
#include <limits>
#include <vector>

#include "Player.h"
#include "SpellScript.h"

enum Spells
{
    SPELL_BERSERK                   = 45078,
    SPELL_FLAME_QUILLS              = 34229,
    SPELL_QUILL_MISSILE_1           = 34269, // 21
    SPELL_QUILL_MISSILE_2           = 34314, // 3
    SPELL_CLEAR_ALL_DEBUFFS         = 34098,
    SPELL_FLAME_BUFFET              = 34121,
    SPELL_EMBER_BLAST               = 34341,
    SPELL_REBIRTH_PHASE2            = 34342,
    SPELL_MELT_ARMOR                = 35410,
    SPELL_CHARGE                    = 35412,
    SPELL_REBIRTH_DIVE              = 35369,
    SPELL_DIVE_BOMB_VISUAL          = 35367,
    SPELL_DIVE_BOMB                 = 35181,
    SPELL_ALAR_SHIELDING_PROTECTION = 600445,
    SPELL_ALAR_SHIELDING_CUBE       = 600446,

    SPELL_ALAR_BOT_TELEPORT_VISUAL  = 51347,
    SPELL_GREATER_FIRE_PROTECTION   = 17543,
    SPELL_HUNTER_DISTRACTING_SHOT   = 20736,

    SPELL_MODEL_VISIBILITY          = 24401 // Might not be accurate
};

// @todo: Alar doesnt seem to move to waypoints but instead to the triggers in p1
const Position alarPoints[9] =
{
    {337.06f, 71.56f, 19.26f, 4.60f}, //first platform
    {398.84f, 39.14f, 20.18f, 1.61f},
    {400.90f, -40.36f, 20.18f, 0.52f},
    {337.02, -73.43, 20.31f, 5.71f},
    {258.959015f, -38.687099f, 20.262899f, 5.21f}, //pre-nerf only
    {259.2277997, 35.879002f, 20.263f, 4.81f}, //pre-nerf only
    {332.0f, 0.01f, 43.0f, 0.0f}, //quill
    {331.0f, 0.01f, -2.38f, 0.0f}, //middle (p2)
    {332.0f, 0.01f, 43.0f, 0.0f} // dive
};

enum Misc
{
    DISPLAYID_INVISIBLE         = 23377,
    NPC_EMBER_OF_ALAR           = 19551,
    NPC_FLAME_PATCH             = 20602,

    POINT_PLATFORM              = 0,
    POINT_QUILL                 = 6,
    POINT_MIDDLE                = 7,
    POINT_DIVE                  = 8,

    EVENT_RELOCATE_MIDDLE       = 1,
    EVENT_REBIRTH               = 2,

    EVENT_MOVE_TO_PHASE_2       = 3,
    EVENT_FINISH_DIVE           = 4,
    EVENT_INVISIBLE             = 5
};

enum GroupAlar
{
    GROUP_FLAME_BUFFET              = 1,
    GROUP_ALAR_BOT_PLATFORM_SUPPORT = 2,
    GROUP_ALAR_BOT_EMBER_SUPPORT    = 3,
    GROUP_ALAR_BOT_HATCHLING_SUPPORT = 4
};

// Xinef: Ruse of the Ashtongue (10946)
enum qruseoftheAshtongue
{
    SPELL_ASHTONGUE_RUSE        = 42090,
    QUEST_RUSE_OF_THE_ASHTONGUE = 10946,
};

const float INNER_CIRCLE_RADIUS = 60.0f;

namespace
{
    Position const AlarPlatforms[4] =
    {
        { 338.65f,  61.57f, 18.07f, 4.60f },
        { 393.42f,  34.25f, 20.18f, 1.61f },
        { 391.83f, -34.97f, 20.18f, 0.52f },
        { 340.26f, -63.58f, 18.12f, 5.71f }
    };

    Position const AlarRangedMarks[4] =
    {
        { 338.12f,  89.27f, 20.27f, 0.0f },
        { 411.80f,  44.68f, 20.18f, 0.0f },
        { 412.99f, -45.93f, 20.18f, 0.0f },
        { 340.67f, -92.48f, 20.25f, 0.0f }
    };

    std::array<std::array<Position, 8>, 2> const AlarHatchlingKiteRoutes =
    {{
        {{
            { 370.0f, 35.0f, -2.39f, 0.0f },
            { 351.0f, 35.0f, -2.39f, 0.0f },
            { 350.0f, 48.0f, -2.39f, 0.0f },
            { 325.0f, 48.0f, -2.39f, 0.0f },
            { 300.0f, 42.0f, -2.39f, 0.0f },
            { 280.0f, 32.0f, -2.39f, 0.0f },
            { 260.0f, 20.0f, -2.39f, 0.0f },
            { 250.0f, 15.0f, -2.39f, 0.0f }
        }},
        {{
            { 370.0f, -35.0f, -2.39f, 0.0f },
            { 351.0f, -35.0f, -2.39f, 0.0f },
            { 350.0f, -48.0f, -2.39f, 0.0f },
            { 325.0f, -48.0f, -2.39f, 0.0f },
            { 300.0f, -42.0f, -2.39f, 0.0f },
            { 280.0f, -32.0f, -2.39f, 0.0f },
            { 260.0f, -20.0f, -2.39f, 0.0f },
            { 250.0f, -15.0f, -2.39f, 0.0f }
        }}
    }};

    constexpr float ALAR_BOT_SCAN_RANGE = 180.0f;
    constexpr float ALAR_PLATFORM_RADIUS = 13.0f;
    constexpr float ALAR_PLATFORM_Z_TOLERANCE = 8.0f;
    constexpr float ALAR_PLATFORM_TANK_MELEE_RANGE = 9.0f;
    constexpr float ALAR_MIN_BOT_PLATFORM_OFFSET = 4.0f;
    constexpr float ALAR_RANGED_MARK_SPREAD_RADIUS = 3.0f;
    constexpr float ALAR_PHASE_ONE_EMBER_SPAWN_SPREAD_RADIUS = 4.0f;
    constexpr float ALAR_TWO_PI = 6.28318530717958647692f;
    constexpr float ALAR_EMBER_PICKUP_DISTANCE = 3.0f;
    constexpr float ALAR_EMBER_EXPLOSION_CLEAR_DISTANCE = 20.0f;
    constexpr float ALAR_HATCHLING_FLOOR_Z = -2.39f;
    constexpr float ALAR_HATCHLING_FLOOR_Z_TOLERANCE = 2.0f;
    constexpr float ALAR_HATCHLING_KITE_MIN_PICKUP_DISTANCE = 20.0f;
    constexpr float ALAR_HATCHLING_KITE_MAX_PICKUP_DISTANCE = 35.0f;
    constexpr float ALAR_HATCHLING_KITE_ADVANCE_DISTANCE = 22.0f;
    constexpr float ALAR_HATCHLING_KITE_POINT_TOLERANCE = 4.0f;
    constexpr uint32 ALAR_EMBER_AVOID_HEALTH_PCT = 20;
    constexpr uint32 ALAR_PLATFORM_TANK_TELEPORT_COOLDOWN_MS = 4000;
    constexpr uint32 ALAR_SHIELDING_CUBE_BOT_HOLD_MS = 13000;
    constexpr uint32 ALAR_SHIELDING_CUBE_COOLDOWN_MS = 45000;
    constexpr float ALAR_PLATFORM_TANK_THREAT = 500000.0f;
    constexpr float ALAR_EMBER_HANDLER_THREAT = 75000.0f;
    constexpr float ALAR_HATCHLING_KITER_THREAT = 250000.0f;
    constexpr uint32 NPC_PHOENIX_HAWK_HATCHLING = 20038;

    struct AlarRangedFormationRecord
    {
        ObjectGuid Guid;
        uint32 OriginalCommandState = 0;
    };

    struct AlarHatchlingKiteRecord
    {
        ObjectGuid HunterGuid;
        ObjectGuid HatchlingGuid;
        uint32 OriginalCommandState = 0;
        uint32 DistractingShotSpellId = 0;
        uint8 Route = 0;
        uint8 RouteIndex = 0;
        uint8 DistractingShotGraceTicks = 4;
        int8 RouteDirection = 1;
        bool FixateEstablished = false;
    };

    Position const& GetAlarPlatformPosition(uint8 platformIndex)
    {
        return AlarPlatforms[std::min<uint8>(platformIndex, 3)];
    }

    bool IsValidEncounterNPCBot(Creature* creature)
    {
        return creature && creature->IsNPCBot() && !creature->IsTempBot() && !creature->IsFreeBot() && creature->GetBotAI();
    }

    bool IsEncounterParticipantFor(Creature const* source, Unit* unit, float range = ALAR_BOT_SCAN_RANGE)
    {
        if (!source || !unit || !unit->IsInWorld() || !unit->IsAlive() || unit->GetMap() != source->GetMap())
            return false;

        if (unit->HasUnitState(UNIT_STATE_ISOLATED) || !unit->IsWithinDist(source, range))
            return false;

        if (unit->IsPlayer())
            return true;

        return IsValidEncounterNPCBot(unit->ToCreature());
    }

    std::vector<Unit*> GatherAlarEncounterUnits(Creature const* source, float range = ALAR_BOT_SCAN_RANGE)
    {
        std::vector<Unit*> units;
        GuidSet seen;

        auto addUnit = [&](Unit* unit)
        {
            if (!unit || seen.count(unit->GetGUID()) || !IsEncounterParticipantFor(source, unit, range))
                return;

            seen.insert(unit->GetGUID());
            units.push_back(unit);
        };

        if (!source || !source->GetMap())
            return units;

        Map::PlayerList const& players = source->GetMap()->GetPlayers();
        for (Map::PlayerList::const_iterator itr = players.begin(); itr != players.end(); ++itr)
        {
            Player* player = itr->GetSource();
            if (!player)
                continue;

            addUnit(player);

            if (Group* group = player->GetGroup())
                for (Unit* member : BotMgr::GetAllGroupMembers(group))
                    addUnit(member);

            if (BotMgr* botMgr = player->GetBotMgr())
                if (BotMap const* botMap = botMgr->GetBotMap())
                    for (BotMap::value_type const& pair : *botMap)
                        addUnit(pair.second);
        }

        return units;
    }

    std::vector<Creature*> GatherAlarEncounterBots(Creature const* source, float range = ALAR_BOT_SCAN_RANGE)
    {
        std::vector<Creature*> bots;

        for (Unit* unit : GatherAlarEncounterUnits(source, range))
            if (Creature* creature = unit->ToCreature())
                if (IsValidEncounterNPCBot(creature))
                    bots.push_back(creature);

        return bots;
    }

    bool IsPlayerMarkedTank(Player* player)
    {
        if (!player)
            return false;

        Group* group = player->GetGroup();
        if (!group)
            return false;

        Group::MemberSlotList const& slots = group->GetMemberSlots();
        for (Group::member_citerator itr = slots.begin(); itr != slots.end(); ++itr)
            if (itr->guid == player->GetGUID())
                return itr->flags & (MEMBER_FLAG_MAINTANK | MEMBER_FLAG_MAINASSIST);

        return false;
    }

    bool IsAlarNpcBotTank(Creature* bot)
    {
        bot_ai* ai = IsValidEncounterNPCBot(bot) ? bot->GetBotAI() : nullptr;
        return ai && (ai->IsTank() || ai->IsOffTank() || ai->HasRole(BOT_ROLE_TANK));
    }

    bool IsAlarMeleeBot(Creature* bot)
    {
        bot_ai* ai = IsValidEncounterNPCBot(bot) ? bot->GetBotAI() : nullptr;
        if (!ai)
            return false;

        if (!ai->HasRole(BOT_ROLE_DPS) || ai->IsTank() || ai->IsOffTank() ||
            ai->HasRole(BOT_ROLE_HEAL) || ai->HasRole(BOT_ROLE_RANGED))
            return false;

        return true;
    }

    bool IsAlarRangedBot(Creature* bot)
    {
        bot_ai* ai = IsValidEncounterNPCBot(bot) ? bot->GetBotAI() : nullptr;
        return ai && ai->HasRole(BOT_ROLE_DPS) && ai->HasRole(BOT_ROLE_RANGED) &&
            !ai->IsTank() && !ai->IsOffTank() && !ai->HasRole(BOT_ROLE_HEAL);
    }

    bool IsAlarHunterKiter(Creature* bot)
    {
        bot_ai* ai = IsValidEncounterNPCBot(bot) ? bot->GetBotAI() : nullptr;
        return ai && ai->GetBotClass() == BOT_CLASS_HUNTER && IsAlarRangedBot(bot);
    }

    bool IsUnitOnAlarPlatform(Unit* unit, uint8 platformIndex)
    {
        if (!unit || platformIndex >= 4)
            return false;

        Position const& platform = GetAlarPlatformPosition(platformIndex);
        return unit->GetExactDist2d(platform.GetPositionX(), platform.GetPositionY()) <= ALAR_PLATFORM_RADIUS &&
            std::abs(unit->GetPositionZ() - platform.GetPositionZ()) <= ALAR_PLATFORM_Z_TOLERANCE;
    }

    bool IsUnitInAlarPlatformTankRange(Creature* alar, Unit* unit, uint8 platformIndex)
    {
        if (!alar || !unit || !IsUnitOnAlarPlatform(unit, platformIndex))
            return false;

        return alar->IsWithinMeleeRange(unit) || unit->GetExactDist2d(alar) <= ALAR_PLATFORM_TANK_MELEE_RANGE;
    }

    Player* SelectHumanAlarPlatformTank(Creature* alar, uint8 platformIndex)
    {
        if (!alar)
            return nullptr;

        for (Unit* unit : GatherAlarEncounterUnits(alar))
        {
            Player* player = unit ? unit->ToPlayer() : nullptr;
            if (!player)
                continue;

            if (unit != alar->GetVictim() && !IsPlayerMarkedTank(player))
                continue;

            if (IsUnitInAlarPlatformTankRange(alar, unit, platformIndex))
                return player;
        }

        return nullptr;
    }

    bool HasValidAlarPlatformTank(Creature* alar, uint8 platformIndex)
    {
        if (!alar)
            return false;

        bool primaryNpcBotAvailable = false;
        bool fallbackTankInRange = false;
        for (Unit* unit : GatherAlarEncounterUnits(alar))
        {
            if (!unit)
                continue;

            bool const currentHumanVictim = unit->IsPlayer() && unit == alar->GetVictim();
            if (unit->IsPlayer())
            {
                if ((currentHumanVictim || IsPlayerMarkedTank(unit->ToPlayer())) &&
                    IsUnitInAlarPlatformTankRange(alar, unit, platformIndex))
                    return true;

                continue;
            }

            Creature* bot = unit->ToCreature();
            bot_ai* ai = IsValidEncounterNPCBot(bot) ? bot->GetBotAI() : nullptr;
            if (!ai || !IsAlarNpcBotTank(bot) ||
                ai->HasBotCommandState(BOT_COMMAND_MASK_UNMOVING | BOT_COMMAND_INACTION))
                continue;

            bool const primaryTank = ai->IsTank() && !ai->IsOffTank();
            primaryNpcBotAvailable = primaryNpcBotAvailable || primaryTank;
            if (!IsUnitInAlarPlatformTankRange(alar, unit, platformIndex))
                continue;

            if (primaryTank)
                return true;

            fallbackTankInRange = true;
        }

        return !primaryNpcBotAvailable && fallbackTankInRange;
    }

    Creature* SelectAlarPlatformTank(Creature* alar, uint8 platformIndex)
    {
        Creature* bestPrimary = nullptr;
        Creature* bestFallback = nullptr;
        float bestPrimaryScore = std::numeric_limits<float>::max();
        float bestFallbackScore = std::numeric_limits<float>::max();
        Position const& platform = GetAlarPlatformPosition(platformIndex);

        for (Creature* bot : GatherAlarEncounterBots(alar))
        {
            bot_ai* ai = bot ? bot->GetBotAI() : nullptr;
            if (!ai || !IsAlarNpcBotTank(bot) ||
                ai->HasBotCommandState(BOT_COMMAND_MASK_UNMOVING | BOT_COMMAND_INACTION))
                continue;

            float score = bot->GetExactDist2d(platform.GetPositionX(), platform.GetPositionY());
            if (bot == alar->GetVictim())
                score -= 15.0f;
            if (IsUnitOnAlarPlatform(bot, platformIndex))
                score -= 10.0f;

            if (ai->IsTank() && !ai->IsOffTank())
            {
                if (!bestPrimary || score < bestPrimaryScore)
                {
                    bestPrimary = bot;
                    bestPrimaryScore = score;
                }
            }
            else if (!bestFallback || score < bestFallbackScore)
            {
                bestFallback = bot;
                bestFallbackScore = score;
            }
        }

        return bestPrimary ? bestPrimary : bestFallback;
    }

    void ApplyAlarFireProtection(Creature* bot)
    {
        if (!IsValidEncounterNPCBot(bot) || bot->HasAura(SPELL_GREATER_FIRE_PROTECTION))
            return;

        bot->CastSpell(bot, SPELL_GREATER_FIRE_PROTECTION, true);
    }

    uint32 ApplyAlarFireProtectionToBots(Creature* source, char const* reason)
    {
        uint32 applied = 0;

        for (Creature* bot : GatherAlarEncounterBots(source))
        {
            if (bot->HasAura(SPELL_GREATER_FIRE_PROTECTION))
                continue;

            ApplyAlarFireProtection(bot);
            ++applied;
        }

        if (applied)
            LOG_DEBUG("scripts", "Al'ar NPCBot: applied Greater Fire Protection ({}) to {} bot(s)", reason ? reason : "encounter", applied);

        return applied;
    }

    Position GetAlarPlatformBotDestination(Creature* alar, uint8 platformIndex)
    {
        Position destination = GetAlarPlatformPosition(platformIndex);

        if (!alar)
            return destination;

        if (destination.GetExactDist2d(alar->GetPositionX(), alar->GetPositionY()) < ALAR_MIN_BOT_PLATFORM_OFFSET)
        {
            float const angle = alar->GetAngle(&destination);
            destination.Relocate(
                alar->GetPositionX() + std::cos(angle) * ALAR_MIN_BOT_PLATFORM_OFFSET,
                alar->GetPositionY() + std::sin(angle) * ALAR_MIN_BOT_PLATFORM_OFFSET,
                destination.GetPositionZ());
        }

        destination.SetOrientation(destination.GetAngle(alar));
        return destination;
    }

    Position GetAlarRangedFormationPosition(Creature* alar, uint8 platformIndex, uint32 slot, uint32 count)
    {
        Position destination = AlarRangedMarks[std::min<uint8>(platformIndex, 3)];
        float const angle = count > 1 ? ALAR_TWO_PI * float(slot) / float(count) : 0.0f;

        destination.Relocate(
            destination.GetPositionX() + std::cos(angle) * ALAR_RANGED_MARK_SPREAD_RADIUS,
            destination.GetPositionY() + std::sin(angle) * ALAR_RANGED_MARK_SPREAD_RADIUS,
            destination.GetPositionZ());
        destination.SetOrientation(alar ? destination.GetAngle(alar) : angle);
        return destination;
    }

    Position GetAlarPhaseOneEmberSpawnPosition(uint8 platformIndex)
    {
        Position position = AlarRangedMarks[std::min<uint8>(platformIndex, 3)];
        float const angle = frand(0.0f, ALAR_TWO_PI);
        float const radius = frand(0.0f, ALAR_PHASE_ONE_EMBER_SPAWN_SPREAD_RADIUS);

        position.Relocate(
            position.GetPositionX() + std::cos(angle) * radius,
            position.GetPositionY() + std::sin(angle) * radius,
            position.GetPositionZ());
        return position;
    }

    Position GetAlarEmberBotDestination(Creature* bot, Creature* ember, bool avoidExplosion)
    {
        Position destination = ember ? ember->GetPosition() : Position();
        if (!ember)
            return destination;

        float const distance = avoidExplosion ? ALAR_EMBER_EXPLOSION_CLEAR_DISTANCE : ALAR_EMBER_PICKUP_DISTANCE;
        float angle = bot ? ember->GetAngle(bot) : ember->GetOrientation();

        float x = ember->GetPositionX() + std::cos(angle) * distance;
        float y = ember->GetPositionY() + std::sin(angle) * distance;
        float z = ember->GetPositionZ();

        if (bot && !bot->CanFly())
            bot->UpdateAllowedPositionZ(x, y, z);

        destination.Relocate(x, y, z);
        destination.SetOrientation(destination.GetAngle(ember));
        return destination;
    }

    void TeleportBotWithAlarVisual(Creature* bot, Position const& destination)
    {
        if (!IsValidEncounterNPCBot(bot))
            return;

        bot->CastSpell(bot, SPELL_ALAR_BOT_TELEPORT_VISUAL, true);
        bot->InterruptNonMeleeSpells(false);
        bot->AttackStop();
        bot->BotStopMovement();
        bot->NearTeleportTo(destination.GetPositionX(), destination.GetPositionY(), destination.GetPositionZ(), destination.GetOrientation(), false);
    }

    void ForceAlarBotEngage(Creature* bot, Creature* target, float threat)
    {
        bot_ai* ai = IsValidEncounterNPCBot(bot) ? bot->GetBotAI() : nullptr;
        if (!ai || !target || !target->IsAlive() ||
            ai->HasBotCommandState(BOT_COMMAND_MASK_UNMOVING | BOT_COMMAND_INACTION))
            return;

        ai->RemoveBotCommandState(BOT_COMMAND_FOLLOW | BOT_COMMAND_ATTACK);
        ai->SetBotCommandState(BOT_COMMAND_COMBATRESET);
        bot->SetInCombatWith(target);
        target->SetInCombatWith(bot);
        target->GetThreatMgr().AddThreat(bot, threat, nullptr, true, true);
        bot->Attack(target, !ai->HasRole(BOT_ROLE_RANGED));
        bot->SetInFront(target);
    }

    void LowerOtherAlarTankBotThreat(Creature* alar, Creature* activeTank)
    {
        if (!alar || !activeTank)
            return;

        for (Creature* bot : GatherAlarEncounterBots(alar))
        {
            if (bot == activeTank || !IsAlarNpcBotTank(bot))
                continue;

            alar->GetThreatMgr().ModifyThreatByPercent(bot, -75);
        }
    }

    Creature* SelectAlarEmberHandler(Creature* ember)
    {
        Creature* best = nullptr;
        float bestScore = std::numeric_limits<float>::max();

        for (Creature* bot : GatherAlarEncounterBots(ember))
        {
            bot_ai* ai = bot ? bot->GetBotAI() : nullptr;
            if (!ai || !IsAlarMeleeBot(bot) ||
                ai->HasBotCommandState(BOT_COMMAND_MASK_UNMOVING | BOT_COMMAND_INACTION))
                continue;

            float score = bot->GetDistance(ember);
            if (bot == ember->GetVictim())
                score -= 20.0f;

            if (!best || score < bestScore)
            {
                best = bot;
                bestScore = score;
            }
        }

        return best;
    }

    void SendMeleeBotToAlarEmber(Creature* bot, Creature* ember)
    {
        if (!IsValidEncounterNPCBot(bot) || !ember || !ember->IsAlive())
            return;

        bool const avoidExplosion = ember->HealthBelowPct(ALAR_EMBER_AVOID_HEALTH_PCT);
        ApplyAlarFireProtection(bot);
        TeleportBotWithAlarVisual(bot, GetAlarEmberBotDestination(bot, ember, avoidExplosion));

        if (!avoidExplosion)
            ForceAlarBotEngage(bot, ember, ALAR_EMBER_HANDLER_THREAT);

        if (ember->AI())
            ember->AI()->AttackStart(bot);

        LOG_DEBUG("scripts", "Al'ar NPCBot: ember handler {} ({}) sent to Ember {} at {:.2f} {:.2f} {:.2f}",
            bot->GetName(), bot->GetEntry(), ember->GetGUID().GetCounter(), ember->GetPositionX(), ember->GetPositionY(), ember->GetPositionZ());
    }

    void MoveBotsAwayFromDyingAlarEmber(Creature* ember)
    {
        if (!ember)
            return;

        for (Creature* bot : GatherAlarEncounterBots(ember))
        {
            if ((!IsAlarMeleeBot(bot) && !IsAlarRangedBot(bot)) ||
                bot->GetDistance(ember) > ALAR_EMBER_EXPLOSION_CLEAR_DISTANCE)
                continue;

            ApplyAlarFireProtection(bot);
            TeleportBotWithAlarVisual(bot, GetAlarEmberBotDestination(bot, ember, true));
            bot->AttackStop();
            bot->GetBotAI()->RemoveBotCommandState(BOT_COMMAND_ATTACK);

            LOG_DEBUG("scripts", "Al'ar NPCBot: moved bot {} ({}) away from dying Ember {}",
                bot->GetName(), bot->GetEntry(), ember->GetGUID().GetCounter());
        }
    }

    void AddAlarShieldingCubeBot(std::vector<Creature*>& bots, GuidSet& seen, Player* clicker, Creature* bot)
    {
        if (!clicker || !IsValidEncounterNPCBot(bot) || !bot->IsAlive() || !bot->IsInWorld() || bot->GetMap() != clicker->GetMap())
            return;

        if (seen.count(bot->GetGUID()))
            return;

        seen.insert(bot->GetGUID());
        bots.push_back(bot);
    }

    void AddAlarShieldingCubeOwnerBots(std::vector<Creature*>& bots, GuidSet& seen, Player* clicker, Player* owner)
    {
        if (!owner)
            return;

        if (BotMgr* botMgr = owner->GetBotMgr())
            if (BotMap const* botMap = botMgr->GetBotMap())
                for (BotMap::value_type const& pair : *botMap)
                    AddAlarShieldingCubeBot(bots, seen, clicker, pair.second);
    }

    std::vector<Creature*> GatherAlarShieldingCubeBots(Player* clicker)
    {
        std::vector<Creature*> bots;
        GuidSet seen;

        if (!clicker)
            return bots;

        if (Group* group = clicker->GetGroup())
        {
            for (Unit* member : BotMgr::GetAllGroupMembers(group))
            {
                if (Player* player = member ? member->ToPlayer() : nullptr)
                    AddAlarShieldingCubeOwnerBots(bots, seen, clicker, player);
                else if (Creature* bot = member ? member->ToCreature() : nullptr)
                    AddAlarShieldingCubeBot(bots, seen, clicker, bot);
            }
        }
        else
        {
            AddAlarShieldingCubeOwnerBots(bots, seen, clicker, clicker);
        }

        return bots;
    }

    void ReleaseAlarShieldingCubeBot(Creature* bot)
    {
        if (!IsValidEncounterNPCBot(bot))
            return;

        bot->SetStandState(UNIT_STAND_STATE_STAND);

        if (bot_ai* ai = bot->GetBotAI())
        {
            uint32 const restoreCommand = ai->GetAlarShieldingCubeRestoreCommand();
            ai->SetAlarShieldingCubeScriptCommand(true);
            ai->RemoveBotCommandState(BOT_COMMAND_STAY | BOT_COMMAND_FULLSTOP | BOT_COMMAND_INACTION | BOT_COMMAND_ATTACK | BOT_COMMAND_COMBATRESET);

            if (restoreCommand & BOT_COMMAND_INACTION)
                ai->SetBotCommandState(BOT_COMMAND_INACTION);
            else if (restoreCommand & BOT_COMMAND_FULLSTOP)
                ai->SetBotCommandState(BOT_COMMAND_FULLSTOP);
            else if (restoreCommand & BOT_COMMAND_STAY)
                ai->SetBotCommandState(BOT_COMMAND_STAY);
            else
                ai->SetBotCommandState(BOT_COMMAND_FOLLOW, true);

            ai->SetAlarShieldingCubeScriptCommand(false);
            ai->SetAlarShieldingCubeControl(false);
        }
    }

    void HoldAlarShieldingCubeBot(Creature* bot, Player* clicker)
    {
        if (!IsValidEncounterNPCBot(bot) || !clicker)
            return;

        Position destination = clicker->GetPosition();
        destination.SetOrientation(clicker->GetOrientation());

        TeleportBotWithAlarVisual(bot, destination);
        bot->SetStandState(UNIT_STAND_STATE_STAND);

        if (bot_ai* ai = bot->GetBotAI())
        {
            ai->SetAlarShieldingCubeControl(true);
            ai->SetAlarShieldingCubeScriptCommand(true);
            ai->RemoveBotCommandState(BOT_COMMAND_FOLLOW | BOT_COMMAND_FULLSTOP | BOT_COMMAND_INACTION | BOT_COMMAND_ATTACK | BOT_COMMAND_COMBATRESET);
            ai->SetBotCommandState(BOT_COMMAND_STAY);
            ai->SetAlarShieldingCubeScriptCommand(false);
        }

        bot->m_Events.AddEventAtOffset([bot]
        {
            ReleaseAlarShieldingCubeBot(bot);
        }, Milliseconds(ALAR_SHIELDING_CUBE_BOT_HOLD_MS));
    }
}

struct boss_alar : public BossAI
{

    boss_alar(Creature* creature) : BossAI(creature, DATA_ALAR)
    {
        me->SetCombatMovement(false);
    }

    uint32 GetData(uint32 type) const override
    {
        if (type == BOT_ENCOUNTER_DATA_ALAR_PHASE_ONE)
            return _platform < POINT_MIDDLE && !_hasPretendedToDie;

        return 0;
    }

    void Reset() override
    {
        ReleaseAlarHatchlingKiters();
        ReleaseAlarRangedFormationBots();
        ClearAlarHatchlingManualOverrides();
        BossAI::Reset();
        _canAttackCooldown = true;
        _baseAttackOverride = false;
        _spawnPhoenixes = false;
        _hasPretendedToDie = false;
        _transitionScheduler.CancelAll();
        _platform = 0;
        _noMelee = false;
        _platformRoll = 0;
        _noQuillTimes = 0;
        _platformMoveRepeatTimer = 16s;
        _currentPlatform = 0;
        _platformTankTeleportCooldown = 0;
        me->SetModelVisible(true);
        me->SetReactState(REACT_AGGRESSIVE);
        ConstructWaypointsAndMove();
        me->m_Events.KillAllEvents(false);
    }

    void JustReachedHome() override
    {
        BossAI::JustReachedHome();
        if (me->IsEngaged())
            ConstructWaypointsAndMove();
    }

    void JustEngagedWith(Unit* who) override
    {
        BossAI::JustEngagedWith(who);
        scheduler.Schedule(0s, [this](TaskContext context)
        {
            if (roll_chance_i(20 * _noQuillTimes))
            {
                _noQuillTimes = 0;
                _platformRoll = RAND(0, 1);
                _platform = _platformRoll ? 0 : 3;
                scheduler.CancelGroup(GROUP_ALAR_BOT_HATCHLING_SUPPORT);
                ReleaseAlarHatchlingKiters();
                ReleaseAlarRangedFormationBots();
                me->GetMotionMaster()->MovePoint(POINT_QUILL, alarPoints[POINT_QUILL], FORCED_MOVEMENT_NONE, 0.f, false, true);
                _platformMoveRepeatTimer = 16s;
            }
            else
            {
                uint8 const destinationPlatform = _platform;
                if (_noQuillTimes++ > 0)
                {
                    me->SetOrientation(alarPoints[_platform].GetOrientation());
                    SpawnPhaseOneEmber(destinationPlatform);
                }
                me->GetMotionMaster()->MovePoint(POINT_PLATFORM, alarPoints[_platform], FORCED_MOVEMENT_NONE, 0.f, false, true);
                ScheduleAlarPlatformSupport(destinationPlatform);
                _platform = (_platform+1)%4;
                _platformMoveRepeatTimer = 30s;
            }
            context.Repeat(_platformMoveRepeatTimer);
        });

        ScheduleMainSpellAttack(0s);
    }

    bool CanAIAttack(Unit const* victim) const override
    {
        if (me->isMoving())
            return true;

        return _hasPretendedToDie || me->IsWithinMeleeRange(victim);
    }

    void EnterEvadeMode(EvadeReason why) override
    {
        if (why == EVADE_REASON_BOUNDARY)
            BossAI::EnterEvadeMode(why);
        else if (me->GetThreatMgr().IsThreatListEmpty(true))
            BossAI::EnterEvadeMode(why);
    }

    void JustDied(Unit* killer) override
    {
        ReleaseAlarHatchlingKiters();
        ReleaseAlarRangedFormationBots();
        ClearAlarHatchlingManualOverrides();
        BossAI::JustDied(killer);
        me->SetModelVisible(true);

        me->GetMap()->DoForAllPlayers([&](Player* player)
        {
            if (player->GetQuestStatus(QUEST_RUSE_OF_THE_ASHTONGUE) == QUEST_STATUS_INCOMPLETE && player->HasAura(SPELL_ASHTONGUE_RUSE))
                player->AreaExploredOrEventHappens(QUEST_RUSE_OF_THE_ASHTONGUE);
        });
    }

    void MoveInLineOfSight(Unit* /*who*/) override { }

    void DamageTaken(Unit* /*attacker*/, uint32& damage, DamageEffectType /*damagetype*/, SpellSchoolMask /*damageSchoolMask*/) override
    {
        if (damage >= me->GetHealth() && _platform < POINT_MIDDLE)
        {
            damage = 0;
            if (!_hasPretendedToDie)
            {
                _hasPretendedToDie = true;
                scheduler.CancelGroup(GROUP_ALAR_BOT_PLATFORM_SUPPORT);
                scheduler.CancelGroup(GROUP_ALAR_BOT_HATCHLING_SUPPORT);
                ReleaseAlarHatchlingKiters();
                ReleaseAlarRangedFormationBots();
                ClearAlarHatchlingManualOverrides();
                DoCastSelf(SPELL_EMBER_BLAST, true);
                PretendToDie(me);
                _transitionScheduler.Schedule(1s, [this](TaskContext)
                {
                    me->SetVisible(false);
                }).Schedule(8s, [this](TaskContext)
                {
                    me->SetPosition(alarPoints[POINT_MIDDLE]);
                }).Schedule(12s, [this](TaskContext)
                {
                    me->SetStandState(UNIT_STAND_STATE_STAND);
                    me->SetVisible(true);
                    DoCastSelf(SPELL_CLEAR_ALL_DEBUFFS, true);
                    DoCastSelf(SPELL_REBIRTH_PHASE2);
                }).Schedule(16001ms, [this](TaskContext)
                {
                    me->SetHealth(me->GetMaxHealth());
                    me->SetReactState(REACT_AGGRESSIVE);
                    _noMelee = false;
                    me->RemoveUnitFlag(UNIT_FLAG_NOT_SELECTABLE);
                    _platform = POINT_MIDDLE;
                    _currentPlatform = POINT_MIDDLE;
                    me->ResumeChasingVictim();
                    ScheduleAbilities();
                });
            }
        }
    }

    void PretendToDie(Creature* creature)
    {
        _noMelee = true;
        scheduler.CancelAll();
        creature->InterruptNonMeleeSpells(true);
        creature->RemoveAllAuras();
        creature->SetUnitFlag(UNIT_FLAG_NOT_SELECTABLE);
        creature->SetReactState(REACT_PASSIVE);
        creature->GetMotionMaster()->MovementExpired(false);
        creature->GetMotionMaster()->MoveIdle();
        creature->SetStandState(UNIT_STAND_STATE_DEAD);
    }

    void ScheduleAbilities()
    {
        _transitionScheduler.CancelAll();
        ScheduleTimedEvent(57s, [&]
        {
            DoCastVictim(SPELL_MELT_ARMOR);
        }, 60s);
        ScheduleTimedEvent(10s, [&]
        {
            DoCastRandomTarget(SPELL_CHARGE, 0, 50.0f);
        }, 30s);
        ScheduleTimedEvent(20s, [&]
        {
            // find spell from sniffs?
            if (Unit* target = SelectTarget(SelectTargetMethod::Random, 0, 50.0f, true))
                me->SummonCreature(NPC_FLAME_PATCH, *target, TEMPSUMMON_TIMED_DESPAWN, 2 * MINUTE * IN_MILLISECONDS);
        }, 30s);
        ScheduleTimedEvent(34s, [&]
        {
            me->GetMotionMaster()->MovePoint(POINT_DIVE, alarPoints[POINT_DIVE], FORCED_MOVEMENT_NONE, 0.f, false, true);
            scheduler.DelayAll(15s);
        }, 57s);

        me->m_Events.AddEventAtOffset([&] {
            DoCastSelf(SPELL_BERSERK, true);
        }, 10min);

        ScheduleMainSpellAttack(0s);
    }

    void SpawnPhoenixes(uint8 count, Unit* targetToSpawnAt)
    {
        if (targetToSpawnAt)
        {
            Position spawnPosition = DeterminePhoenixPosition(targetToSpawnAt->GetPosition());
            for (uint8 i = 0; i < count; ++i)
            {
                me->SummonCreature(NPC_EMBER_OF_ALAR, spawnPosition, TEMPSUMMON_CORPSE_TIMED_DESPAWN, 6000);
            }
        }
    }

    void SpawnPhaseOneEmber(uint8 platformIndex)
    {
        if (platformIndex >= 4)
            return;

        Position const spawnPosition = GetAlarPhaseOneEmberSpawnPosition(platformIndex);
        if (Creature* ember = me->SummonCreature(
                NPC_EMBER_OF_ALAR, spawnPosition, TEMPSUMMON_CORPSE_TIMED_DESPAWN, 6000))
            HandleAlarEmberSpawn(ember);

        LOG_DEBUG("scripts", "Al'ar NPCBot: spawned phase 1 Ember near platform {} at {:.2f} {:.2f} {:.2f}",
            uint32(platformIndex + 1),
            spawnPosition.GetPositionX(), spawnPosition.GetPositionY(), spawnPosition.GetPositionZ());
    }

    void DoDiveBomb()
    {
        _noMelee = true;
        ApplyAlarFireProtectionToBots(me, "Dive Bomb");
        scheduler.Schedule(2s, [this](TaskContext)
        {
            if (Unit* target = SelectTarget(SelectTargetMethod::Random, 0, 110.0f, true))
                SpawnPhoenixes(2, target);
        }).Schedule(6s, [this](TaskContext)
        {
            me->SetModelVisible(true);
            DoCastSelf(SPELL_REBIRTH_DIVE);
        }).Schedule(10s, [this](TaskContext)
        {
            me->ResumeChasingVictim();
            _noMelee = false;
        });
        if (Unit* target = SelectTarget(SelectTargetMethod::Random, 0, 90.0f, true))
        {
            DoCast(target, SPELL_DIVE_BOMB);
            me->SetPosition(*target);
            me->StopMovingOnCurrentPos();
        }
        me->RemoveAurasDueToSpell(SPELL_DIVE_BOMB_VISUAL);

    }

    void MovementInform(uint32 type, uint32 id) override
    {
        if (type != POINT_MOTION_TYPE)
        {
            if (type == ESCORT_MOTION_TYPE && me->movespline->Finalized() && !me->IsInCombat())
                ConstructWaypointsAndMove();

            return;
        }

        switch (id)
        {
            case POINT_QUILL:
                scheduler.CancelGroup(GROUP_FLAME_BUFFET);
                scheduler.CancelGroup(GROUP_ALAR_BOT_PLATFORM_SUPPORT);
                scheduler.CancelGroup(GROUP_ALAR_BOT_HATCHLING_SUPPORT);
                ReleaseAlarHatchlingKiters();
                ReleaseAlarRangedFormationBots();
                ApplyAlarFireProtectionToBots(me, "Flame Quills");
                scheduler.Schedule(1s, [this](TaskContext)
                {
                    DoCastSelf(SPELL_FLAME_QUILLS);
                });
                ScheduleMainSpellAttack(13s);
                break;
            case POINT_DIVE:
                scheduler.Schedule(1s, [this](TaskContext)
                {
                    DoCastSelf(SPELL_DIVE_BOMB_VISUAL);
                }).Schedule(5s, [this](TaskContext)
                {
                    DoDiveBomb();
                });
                break;
            default:
                return;
        }
    }

    void ScheduleMainSpellAttack(std::chrono::seconds timer)
    {
        scheduler.Schedule(timer, GROUP_FLAME_BUFFET, [this](TaskContext context)
        {
            if (!me->SelectNearestTarget(me->GetCombatReach()) && !me->isMoving())
                DoCastAOE(SPELL_FLAME_BUFFET);

            context.Repeat(2s);
        });
    }

    void ConstructWaypointsAndMove()
    {
        me->StopMoving();
        me->GetMotionMaster()->MovePath(me->GetWaypointPath(), FORCED_MOVEMENT_NONE, PathSource::WAYPOINT_MGR);
    }

    void UpdateAI(uint32 diff) override
    {
        _transitionScheduler.Update(diff);

        if (_platformTankTeleportCooldown > diff)
            _platformTankTeleportCooldown -= diff;
        else
            _platformTankTeleportCooldown = 0;

        scheduler.Update(diff);

        if (!UpdateVictim())
            return;

        if (me->HasUnitState(UNIT_STATE_CASTING))
            return;

        if (!_noMelee)
            DoMeleeAttackIfReady();
    }

    Position DeterminePhoenixPosition(Position playerPosition)
    {
        // set finalPosition to playerPosition in case the fraction fails
        Position finalPosition = playerPosition;
        float playerXPosition = playerPosition.GetPositionX();
        float playerYPosition = playerPosition.GetPositionY();
        float centreXPosition = alarPoints[POINT_MIDDLE].GetPositionX();
        float centreYPosition = alarPoints[POINT_MIDDLE].GetPositionY();
        float deltaX = std::abs(playerXPosition-centreXPosition);
        float deltaY = std::abs(playerYPosition-centreYPosition);
        int8 signMultiplier[2] = {1, 1};
        // if fraction has x position 0.0f we get nan as a result
        if (float playerFraction = deltaX/deltaY)
        {
            // player angle based on delta X and delta Y
            float playerAngle = std::atan(playerFraction);
            float phoenixDeltaYPosition = std::cos(playerAngle)*INNER_CIRCLE_RADIUS;
            float phoenixDeltaXPosition = std::sin(playerAngle)*INNER_CIRCLE_RADIUS;
            // as calculations are absolute values we have to multiply in the end
            // should be negative if player position was further down than centre
            if (playerXPosition < centreXPosition)
                signMultiplier[0] = -1;
            if (playerYPosition < centreYPosition)
                signMultiplier[1] = -1;
            // phoenix position based on set distance
            finalPosition = {centreXPosition+signMultiplier[0]*phoenixDeltaXPosition, centreYPosition+signMultiplier[1]*phoenixDeltaYPosition, 0.0f, 0.0f};
        }
        return finalPosition;
    }

    void ScheduleAlarPlatformSupport(uint8 platformIndex)
    {
        _currentPlatform = platformIndex;
        scheduler.CancelGroup(GROUP_ALAR_BOT_PLATFORM_SUPPORT);
        AssignAlarRangedFormation(platformIndex);
        ScheduleAlarHatchlingKiteSupport();

        LOG_DEBUG("scripts", "Al'ar NPCBot: phase 1 platform transition to {} ({:.2f} {:.2f} {:.2f})",
            uint32(platformIndex + 1),
            GetAlarPlatformPosition(platformIndex).GetPositionX(),
            GetAlarPlatformPosition(platformIndex).GetPositionY(),
            GetAlarPlatformPosition(platformIndex).GetPositionZ());

        scheduler.Schedule(2500ms, GROUP_ALAR_BOT_PLATFORM_SUPPORT, [this, platformIndex](TaskContext context)
        {
            if (!me->IsInCombat() || _hasPretendedToDie || _platform >= POINT_MIDDLE || _currentPlatform != platformIndex)
                return;

            if (!IsUnitOnAlarPlatform(me, platformIndex))
            {
                context.Repeat(500ms);
                return;
            }

            HandleAlarPlatformTankSupport(platformIndex);

            scheduler.Schedule(2s, GROUP_ALAR_BOT_PLATFORM_SUPPORT, [this, platformIndex](TaskContext repeatContext)
            {
                if (!me->IsInCombat() || _hasPretendedToDie || _platform >= POINT_MIDDLE ||
                    _currentPlatform != platformIndex)
                    return;

                HandleAlarPlatformTankSupport(platformIndex);
                repeatContext.Repeat(2s);
            });
        });
    }

    void HandleAlarPlatformTankSupport(uint8 platformIndex)
    {
        if (platformIndex >= 4)
            return;

        if (SelectHumanAlarPlatformTank(me, platformIndex))
            return;

        if (HasValidAlarPlatformTank(me, platformIndex))
            return;

        if (_platformTankTeleportCooldown)
            return;

        Creature* tank = SelectAlarPlatformTank(me, platformIndex);
        if (!tank)
            return;

        TeleportBotToAlarPlatform(tank, platformIndex);
    }

    void ScheduleAlarHatchlingKiteSupport()
    {
        scheduler.CancelGroup(GROUP_ALAR_BOT_HATCHLING_SUPPORT);
        scheduler.Schedule(500ms, GROUP_ALAR_BOT_HATCHLING_SUPPORT, [this](TaskContext context)
        {
            if (!me->IsInCombat() || _hasPretendedToDie || _platform >= POINT_MIDDLE || _currentPlatform >= 4)
            {
                ReleaseAlarHatchlingKiters();
                return;
            }

            UpdateAlarHatchlingKiteSupport();
            context.Repeat(500ms);
        });
    }

    bool GetValidatedAlarHatchlingKitePosition(
        Creature* source, Creature* hatchling, Position const& requested, Position& validated) const
    {
        if (!source || !hatchling || !source->GetMap() || source->GetMap() != hatchling->GetMap())
            return false;

        float x = requested.GetPositionX();
        float y = requested.GetPositionY();
        float z = requested.GetPositionZ();
        source->UpdateAllowedPositionZ(x, y, z);

        if (!source->GetMap()->CanReachPositionAndGetValidCoords(source, x, y, z, true, true))
            return false;

        if (std::abs(z - ALAR_HATCHLING_FLOOR_Z) > ALAR_HATCHLING_FLOOR_Z_TOLERANCE)
            return false;

        if (!source->IsWithinLOS(x, y, z))
            return false;

        validated.Relocate(x, y, z, 0.0f);
        validated.SetOrientation(validated.GetAngle(hatchling));
        return true;
    }

    bool SelectAlarHatchlingKitePickup(
        Creature* hatchling, uint8& route, uint8& routeIndex, Position& pickup) const
    {
        if (!hatchling)
            return false;

        route = hatchling->GetPositionY() >= 0.0f ? 0 : 1;
        float bestScore = std::numeric_limits<float>::max();
        bool found = false;

        for (uint8 i = 0; i < AlarHatchlingKiteRoutes[route].size(); ++i)
        {
            Position candidate;
            if (!GetValidatedAlarHatchlingKitePosition(
                    hatchling, hatchling, AlarHatchlingKiteRoutes[route][i], candidate))
                continue;

            float const distance = hatchling->GetExactDist2d(&candidate);
            if (distance < ALAR_HATCHLING_KITE_MIN_PICKUP_DISTANCE ||
                distance > ALAR_HATCHLING_KITE_MAX_PICKUP_DISTANCE)
                continue;

            float score = std::abs(distance - 28.0f);
            if (candidate.GetPositionX() > hatchling->GetPositionX() + 3.0f)
                score += 100.0f;

            if (!found || score < bestScore)
            {
                pickup = candidate;
                routeIndex = i;
                bestScore = score;
                found = true;
            }
        }

        return found;
    }

    uint32 DetachAlarRangedFormationBot(Creature* bot)
    {
        bot_ai* ai = bot ? bot->GetBotAI() : nullptr;
        uint32 originalCommandState = ai ? ai->GetBotCommandState() : 0;

        for (auto itr = _alarRangedFormation.begin(); itr != _alarRangedFormation.end(); ++itr)
        {
            if (itr->Guid != bot->GetGUID())
                continue;

            originalCommandState = itr->OriginalCommandState;
            _alarRangedFormation.erase(itr);
            break;
        }

        if (ai)
            ai->SetAlarRangedFormationControl(false);

        return originalCommandState;
    }

    bool IsAlarRangedFormationBot(ObjectGuid guid) const
    {
        return std::any_of(_alarRangedFormation.begin(), _alarRangedFormation.end(),
            [guid](AlarRangedFormationRecord const& record) { return record.Guid == guid; });
    }

    bool AssignAlarHatchlingKiter(
        Creature* hunter, Creature* hatchling, uint8 route, uint8 routeIndex, Position const& pickup)
    {
        bot_ai* ai = IsAlarHunterKiter(hunter) ? hunter->GetBotAI() : nullptr;
        bool const formationControlled = ai && IsAlarRangedFormationBot(hunter->GetGUID()) &&
            ai->HasAlarRangedFormationControl();
        if (!ai || !hatchling || !hatchling->IsAlive() || !hatchling->IsInCombat() ||
            ai->HasAlarHatchlingKiteCancellationPending() ||
            (ai->HasBotCommandState(BOT_COMMAND_MASK_UNMOVING) && !formationControlled) ||
            ai->HasBotCommandState(BOT_COMMAND_ISSUED_ORDER) ||
            bot_ai::CCed(hunter, true) || !ai->CanBotAttack(hatchling))
            return false;

        uint32 const distractingShotSpellId = ai->GetBotSpellId(SPELL_HUNTER_DISTRACTING_SHOT);
        if (!distractingShotSpellId)
            return false;

        if (std::any_of(_alarHatchlingKiters.begin(), _alarHatchlingKiters.end(),
                [route](AlarHatchlingKiteRecord const& record) { return record.Route == route; }))
            return false;

        AlarHatchlingKiteRecord record;
        record.HunterGuid = hunter->GetGUID();
        record.HatchlingGuid = hatchling->GetGUID();
        record.OriginalCommandState = DetachAlarRangedFormationBot(hunter);
        record.DistractingShotSpellId = distractingShotSpellId;
        record.Route = route;
        record.RouteIndex = routeIndex;
        ai->SetBotPetCombatMovementOverride(true);
        ai->RemoveBotCommandState(BOT_COMMAND_FOLLOW);
        ai->SetBotCommandState(BOT_COMMAND_STAY);
        ai->SetAlarHatchlingKiteTarget(hatchling->GetGUID());
        _alarHatchlingKiters.push_back(record);

        TeleportBotWithAlarVisual(hunter, pickup);

        if (Creature* pet = ai->GetBotsPet(); pet && pet->IsAlive() && pet->IsInWorld())
        {
            Position petPosition = pickup;
            petPosition.RelocateOffset({ 2.0f, 0.0f, 0.0f, 0.0f });
            pet->AttackStop();
            pet->BotStopMovement();
            pet->NearTeleportTo(petPosition.GetPositionX(), petPosition.GetPositionY(),
                petPosition.GetPositionZ(), petPosition.GetOrientation(), false);
        }

        hunter->SetInCombatWith(hatchling);
        hatchling->SetInCombatWith(hunter);
        hunter->Attack(hatchling, false);

        LOG_DEBUG("scripts",
            "Al'ar NPCBot: hunter {} ({}) assigned Hatchling {} on lower-floor kite route {} point {}",
            hunter->GetName(), hunter->GetEntry(), hatchling->GetGUID().ToString(), uint32(route),
            uint32(routeIndex));
        return true;
    }

    void ReleaseAlarHatchlingKiter(AlarHatchlingKiteRecord const& record, bool returnToPlatform)
    {
        Creature* hunter = ObjectAccessor::GetCreature(*me, record.HunterGuid);
        bot_ai* ai = hunter ? hunter->GetBotAI() : nullptr;
        Creature* hatchling = ObjectAccessor::GetCreature(*me, record.HatchlingGuid);
        if (!ai)
            return;

        bool const commandCancelled = ai->HasAlarHatchlingKiteCancellationPending() &&
            ai->GetAlarHatchlingKiteTarget() != record.HatchlingGuid;
        uint32 const cancellationCommand = ai->GetAlarHatchlingKiteCancellationCommand();
        if (commandCancelled)
            _alarHatchlingManualOverrides.insert(record.HunterGuid);

        bool const preserveCurrentOrder = commandCancelled || ai->HasAlarShieldingCubeControl() ||
            ai->HasBotCommandState(BOT_COMMAND_FOLLOW | BOT_COMMAND_FULLSTOP |
                BOT_COMMAND_INACTION | BOT_COMMAND_ISSUED_ORDER);

        if (hunter->GetVictim() == hatchling)
            hunter->AttackStop();

        Creature* pet = ai->GetBotsPet();
        bool const mustReselectVictim = hatchling &&
            (hatchling->GetVictim() == hunter || hatchling->GetVictim() == pet);

        if (hatchling)
        {
            if (record.DistractingShotSpellId)
                hatchling->RemoveAurasDueToSpell(record.DistractingShotSpellId, hunter->GetGUID());
            if (hatchling->CanHaveThreatList())
            {
                hatchling->GetThreatMgr().ClearThreat(hunter);
                if (pet)
                    hatchling->GetThreatMgr().ClearThreat(pet);
            }
        }

        if (pet)
        {
            if (pet->GetVictim() == hatchling)
                pet->AttackStop();
        }

        if (mustReselectVictim && hatchling)
        {
            hatchling->AttackStop();
            if (Unit* nextVictim = hatchling->SelectVictim(); nextVictim && hatchling->AI())
                hatchling->AI()->AttackStart(nextVictim);
        }

        ai->SetAlarHatchlingKiteTarget(ObjectGuid::Empty);
        if (!commandCancelled)
            ai->ClearAlarHatchlingKiteCancellation();
        ai->SetBotPetCombatMovementOverride(false);

        if (commandCancelled && (cancellationCommand & BOT_COMMAND_ISSUED_ORDER) &&
            !(cancellationCommand & BOT_COMMAND_STAY) &&
            !(record.OriginalCommandState & BOT_COMMAND_STAY))
            ai->RemoveBotCommandState(BOT_COMMAND_STAY);

        if (commandCancelled && (cancellationCommand & BOT_COMMAND_FOLLOW) &&
            !(record.OriginalCommandState & BOT_COMMAND_STAY))
            ai->RemoveBotCommandState(BOT_COMMAND_STAY);

        if (!preserveCurrentOrder && hunter->isMoving())
            hunter->BotStopMovement();

        if (!preserveCurrentOrder)
        {
            if (record.OriginalCommandState & BOT_COMMAND_STAY)
                ai->SetBotCommandState(BOT_COMMAND_STAY);
            else
                ai->RemoveBotCommandState(BOT_COMMAND_STAY);

            if (hunter->IsAlive() && !ai->IAmFree() &&
                (record.OriginalCommandState & BOT_COMMAND_FOLLOW))
                ai->SetBotCommandState(BOT_COMMAND_FOLLOW, true);
        }
        else if (commandCancelled && (cancellationCommand & BOT_COMMAND_FOLLOW) &&
            hunter->IsAlive() && !ai->IAmFree())
        {
            // FOLLOW may have been issued while the encounter was moving or casting the Hunter,
            // in which case the normal non-forced command path records the bit without moving.
            ai->SetBotCommandState(BOT_COMMAND_FOLLOW, true);
        }

        if (returnToPlatform && !preserveCurrentOrder && hunter->IsAlive() && !ai->IAmFree() &&
            _currentPlatform < 4)
        {
            Position destination = AlarRangedMarks[_currentPlatform];
            destination.SetOrientation(destination.GetAngle(me));
            TeleportBotWithAlarVisual(hunter, destination);

            if (Creature* pet = ai->GetBotsPet(); pet && pet->IsAlive() && pet->IsInWorld())
                pet->NearTeleportTo(destination.GetPositionX(), destination.GetPositionY(),
                    destination.GetPositionZ(), destination.GetOrientation(), false);
        }
    }

    void ReleaseAlarHatchlingKiters()
    {
        for (AlarHatchlingKiteRecord const& record : _alarHatchlingKiters)
            ReleaseAlarHatchlingKiter(record, false);

        _alarHatchlingKiters.clear();
    }

    void ClearAlarHatchlingManualOverrides()
    {
        for (ObjectGuid guid : _alarHatchlingManualOverrides)
            if (Creature* hunter = ObjectAccessor::GetCreature(*me, guid))
                if (bot_ai* ai = hunter->GetBotAI())
                    ai->ClearAlarHatchlingKiteCancellation();

        _alarHatchlingManualOverrides.clear();
    }

    bool IsAlarHatchlingKitePairValid(AlarHatchlingKiteRecord const& record) const
    {
        Creature* hunter = ObjectAccessor::GetCreature(*me, record.HunterGuid);
        Creature* hatchling = ObjectAccessor::GetCreature(*me, record.HatchlingGuid);
        bot_ai* ai = hunter ? hunter->GetBotAI() : nullptr;

        return ai && IsAlarHunterKiter(hunter) && hunter->IsAlive() && hunter->IsInWorld() &&
            hatchling && hatchling->IsAlive() && hatchling->IsInCombat() && hatchling->IsInWorld() &&
            hatchling->GetEntry() == NPC_PHOENIX_HAWK_HATCHLING && hunter->GetMap() == hatchling->GetMap() &&
            ai->GetAlarHatchlingKiteTarget() == hatchling->GetGUID() &&
            ai->HasBotCommandState(BOT_COMMAND_STAY) &&
            !ai->HasBotCommandState(BOT_COMMAND_FOLLOW | BOT_COMMAND_FULLSTOP |
                BOT_COMMAND_INACTION | BOT_COMMAND_ISSUED_ORDER);
    }

    void MaintainAlarHatchlingKiter(AlarHatchlingKiteRecord& record)
    {
        Creature* hunter = ObjectAccessor::GetCreature(*me, record.HunterGuid);
        Creature* hatchling = ObjectAccessor::GetCreature(*me, record.HatchlingGuid);
        bot_ai* ai = hunter ? hunter->GetBotAI() : nullptr;
        if (!ai || !hatchling)
            return;

        if (hunter->GetVictim() != hatchling)
            hunter->Attack(hatchling, false);

        if (!record.FixateEstablished)
        {
            bool const distractingShotActive = hatchling->GetAura(
                record.DistractingShotSpellId, hunter->GetGUID()) != nullptr;
            if (distractingShotActive || hatchling->GetVictim() == hunter)
                record.FixateEstablished = true;
            else if (record.DistractingShotGraceTicks)
            {
                --record.DistractingShotGraceTicks;
                return;
            }
            else
                record.FixateEstablished = true;
        }

        if (hatchling->CanHaveThreatList())
        {
            float const currentThreat = hatchling->GetThreatMgr().GetThreat(hunter);
            if (currentThreat < ALAR_HATCHLING_KITER_THREAT)
                hatchling->GetThreatMgr().AddThreat(
                    hunter, ALAR_HATCHLING_KITER_THREAT - currentThreat, nullptr, true, true);
        }

        if (hatchling->GetVictim() != hunter && !hatchling->HasAuraType(SPELL_AURA_MOD_TAUNT) && hatchling->AI())
            hatchling->AI()->AttackStart(hunter);

        Position destination;
        bool foundDestination = false;
        Position const& currentRoutePoint = AlarHatchlingKiteRoutes[record.Route][record.RouteIndex];
        if (hatchling->GetDistance(hunter) <= ALAR_HATCHLING_KITE_ADVANCE_DISTANCE &&
            !hunter->isMoving() &&
            hunter->GetExactDist2d(&currentRoutePoint) <= ALAR_HATCHLING_KITE_POINT_TOLERANCE)
        {
            auto findNextRoutePoint = [&](int8 direction)
            {
                int32 const pointCount = int32(AlarHatchlingKiteRoutes[record.Route].size());
                for (int32 i = int32(record.RouteIndex) + direction;
                     i >= 0 && i < pointCount; i += direction)
                {
                    if (!GetValidatedAlarHatchlingKitePosition(
                            hunter, hatchling, AlarHatchlingKiteRoutes[record.Route][i], destination))
                        continue;

                    record.RouteIndex = uint8(i);
                    record.RouteDirection = direction;
                    return true;
                }

                return false;
            };

            foundDestination = findNextRoutePoint(record.RouteDirection);
            if (!foundDestination)
                foundDestination = findNextRoutePoint(-record.RouteDirection);
        }

        if (!foundDestination)
            foundDestination = GetValidatedAlarHatchlingKitePosition(
                hunter, hatchling, AlarHatchlingKiteRoutes[record.Route][record.RouteIndex], destination);

        if (!foundDestination)
            return;

        if (hunter->GetExactDist2d(&destination) > ALAR_HATCHLING_KITE_POINT_TOLERANCE &&
            !hunter->isMoving() && !hunter->HasUnitState(UNIT_STATE_CASTING) && !bot_ai::CCed(hunter, true))
            ai->BotMovement(BOT_MOVE_POINT, &destination, nullptr, true);
    }

    void UpdateAlarHatchlingKiteSupport()
    {
        bool refreshFormation = false;
        for (auto itr = _alarHatchlingKiters.begin(); itr != _alarHatchlingKiters.end();)
        {
            if (IsAlarHatchlingKitePairValid(*itr))
            {
                ++itr;
                continue;
            }

            ReleaseAlarHatchlingKiter(*itr, true);
            itr = _alarHatchlingKiters.erase(itr);
            refreshFormation = true;
        }

        GuidSet assignedHunters;
        GuidSet assignedHatchlings;
        for (AlarHatchlingKiteRecord const& record : _alarHatchlingKiters)
        {
            assignedHunters.insert(record.HunterGuid);
            assignedHatchlings.insert(record.HatchlingGuid);
        }

        std::list<Creature*> hatchlingList;
        me->GetCreatureListWithEntryInGrid(
            hatchlingList, NPC_PHOENIX_HAWK_HATCHLING, ALAR_BOT_SCAN_RANGE);
        std::vector<Creature*> hatchlings;
        for (Creature* hatchling : hatchlingList)
        {
            if (!hatchling || !hatchling->IsAlive() || !hatchling->IsInCombat() ||
                assignedHatchlings.count(hatchling->GetGUID()) ||
                std::abs(hatchling->GetPositionZ() - ALAR_HATCHLING_FLOOR_Z) >
                    ALAR_HATCHLING_FLOOR_Z_TOLERANCE)
                continue;

            hatchlings.push_back(hatchling);
        }

        std::vector<Creature*> hunters;
        for (Creature* hunter : GatherAlarEncounterBots(me))
        {
            bot_ai* ai = hunter ? hunter->GetBotAI() : nullptr;
            if (!ai || !IsAlarHunterKiter(hunter) || assignedHunters.count(hunter->GetGUID()) ||
                _alarHatchlingManualOverrides.count(hunter->GetGUID()) ||
                ai->HasAlarHatchlingKiteCancellationPending() ||
                ai->HasAlarShieldingCubeControl() ||
                (ai->HasBotCommandState(BOT_COMMAND_MASK_UNMOVING) &&
                 !(IsAlarRangedFormationBot(hunter->GetGUID()) &&
                   ai->HasAlarRangedFormationControl())) ||
                ai->HasBotCommandState(BOT_COMMAND_ISSUED_ORDER) ||
                bot_ai::CCed(hunter, true))
                continue;

            hunters.push_back(hunter);
        }

        auto guidLess = [](Creature const* left, Creature const* right)
        {
            return left->GetGUID() < right->GetGUID();
        };
        std::sort(hatchlings.begin(), hatchlings.end(), guidLess);
        std::sort(hunters.begin(), hunters.end(), guidLess);

        for (Creature* hatchling : hatchlings)
        {
            if (hunters.empty())
                break;

            uint8 route = hatchling->GetPositionY() >= 0.0f ? 0 : 1;
            if (std::any_of(_alarHatchlingKiters.begin(), _alarHatchlingKiters.end(),
                    [route](AlarHatchlingKiteRecord const& record) { return record.Route == route; }))
                continue;

            uint8 routeIndex = 0;
            Position pickup;
            if (!SelectAlarHatchlingKitePickup(hatchling, route, routeIndex, pickup))
                continue;

            for (auto hunterItr = hunters.begin(); hunterItr != hunters.end(); ++hunterItr)
            {
                if (!AssignAlarHatchlingKiter(
                        *hunterItr, hatchling, route, routeIndex, pickup))
                    continue;

                hunters.erase(hunterItr);
                refreshFormation = true;
                break;
            }
        }

        for (AlarHatchlingKiteRecord& record : _alarHatchlingKiters)
            MaintainAlarHatchlingKiter(record);

        if (refreshFormation && _currentPlatform < 4)
            AssignAlarRangedFormation(_currentPlatform);
    }

    void AssignAlarRangedFormation(uint8 platformIndex)
    {
        if (platformIndex >= 4)
            return;

        std::vector<AlarRangedFormationRecord> const previousFormation = _alarRangedFormation;
        ReleaseAlarRangedFormationBots(false);

        std::vector<Creature*> rangedBots;
        for (Creature* bot : GatherAlarEncounterBots(me))
        {
            if (!IsAlarRangedBot(bot) || _alarHatchlingManualOverrides.count(bot->GetGUID()))
                continue;

            bot_ai* ai = bot->GetBotAI();
            if (ai && (!ai->GetAlarHatchlingKiteTarget().IsEmpty() ||
                ai->HasAlarHatchlingKiteCancellationPending() ||
                ai->HasAlarShieldingCubeControl()))
                continue;

            rangedBots.push_back(bot);
        }

        std::sort(rangedBots.begin(), rangedBots.end(), [](Creature const* left, Creature const* right)
        {
            return left->GetGUID() < right->GetGUID();
        });

        for (uint32 i = 0; i < rangedBots.size(); ++i)
        {
            Creature* bot = rangedBots[i];
            bot_ai* ai = bot ? bot->GetBotAI() : nullptr;
            if (!ai || ai->HasBotCommandState(BOT_COMMAND_MASK_UNMOVING | BOT_COMMAND_INACTION))
                continue;

            Position destination = GetAlarRangedFormationPosition(me, platformIndex, i, uint32(rangedBots.size()));
            AlarRangedFormationRecord record;
            record.Guid = bot->GetGUID();
            record.OriginalCommandState = ai->GetBotCommandState();

            auto previousRecord = std::find_if(previousFormation.begin(), previousFormation.end(),
                [bot](AlarRangedFormationRecord const& candidate) { return candidate.Guid == bot->GetGUID(); });
            if (previousRecord != previousFormation.end())
                record.OriginalCommandState = previousRecord->OriginalCommandState;

            _alarRangedFormation.push_back(record);

            bot->InterruptNonMeleeSpells(false);
            ai->SetAlarRangedFormationControl(false);
            ai->SetBotCommandState(BOT_COMMAND_STAY);
            ai->SetBotPetCombatMovementOverride(true);
            ai->BotMovement(BOT_MOVE_POINT, &destination, nullptr, true);
            ai->SetAlarRangedFormationControl(true);

            LOG_DEBUG("scripts",
                "Al'ar NPCBot: sent ranged bot {} ({}) to platform {} formation at {:.2f} {:.2f} {:.2f}",
                bot->GetName(), bot->GetEntry(), uint32(platformIndex + 1),
                destination.GetPositionX(), destination.GetPositionY(), destination.GetPositionZ());
        }
    }

    void ReleaseAlarRangedFormationBots(bool restoreFollow = true)
    {
        for (AlarRangedFormationRecord const& record : _alarRangedFormation)
        {
            Creature* bot = ObjectAccessor::GetCreature(*me, record.Guid);
            bot_ai* ai = bot ? bot->GetBotAI() : nullptr;
            if (!ai)
                continue;

            bool const commandCancelled = ai->HasAlarHatchlingKiteCancellationPending() &&
                !ai->HasAlarRangedFormationControl();
            uint32 const cancellationCommand = ai->GetAlarHatchlingKiteCancellationCommand();
            if (commandCancelled)
                _alarHatchlingManualOverrides.insert(record.Guid);

            ai->SetAlarRangedFormationControl(false);
            ai->SetBotPetCombatMovementOverride(false);

            if (ai->HasAlarShieldingCubeControl())
                continue;

            if (commandCancelled)
            {
                if ((cancellationCommand & BOT_COMMAND_ISSUED_ORDER) &&
                    !(cancellationCommand & BOT_COMMAND_STAY) &&
                    !(record.OriginalCommandState & BOT_COMMAND_STAY))
                    ai->RemoveBotCommandState(BOT_COMMAND_STAY);

                if ((cancellationCommand & BOT_COMMAND_FOLLOW) &&
                    !(record.OriginalCommandState & BOT_COMMAND_STAY))
                {
                    ai->RemoveBotCommandState(BOT_COMMAND_STAY);
                    if (bot->IsAlive() && !ai->IAmFree())
                        ai->SetBotCommandState(BOT_COMMAND_FOLLOW, true);
                }

                continue;
            }

            if (ai->HasBotCommandState(BOT_COMMAND_FULLSTOP | BOT_COMMAND_INACTION))
                continue;

            bool const issuedOrder = ai->HasBotCommandState(BOT_COMMAND_ISSUED_ORDER);
            if (!issuedOrder && bot->isMoving())
                bot->BotStopMovement();

            if (!(record.OriginalCommandState & BOT_COMMAND_STAY))
                ai->RemoveBotCommandState(BOT_COMMAND_STAY);

            if (restoreFollow && !issuedOrder && bot->IsAlive() && !ai->IAmFree() &&
                (record.OriginalCommandState & BOT_COMMAND_FOLLOW))
                ai->SetBotCommandState(BOT_COMMAND_FOLLOW, true);
        }

        _alarRangedFormation.clear();
    }

    void TeleportBotToAlarPlatform(Creature* bot, uint8 platformIndex)
    {
        if (!IsValidEncounterNPCBot(bot) || platformIndex >= 4)
            return;

        Position destination = GetAlarPlatformBotDestination(me, platformIndex);
        ApplyAlarFireProtection(bot);
        TeleportBotWithAlarVisual(bot, destination);
        ForceAlarBotEngage(bot, me, ALAR_PLATFORM_TANK_THREAT);
        LowerOtherAlarTankBotThreat(me, bot);

        _platformTankTeleportCooldown = ALAR_PLATFORM_TANK_TELEPORT_COOLDOWN_MS;

        LOG_DEBUG("scripts", "Al'ar NPCBot: teleported tank bot {} ({}) to platform {} at {:.2f} {:.2f} {:.2f}",
            bot->GetName(), bot->GetEntry(), uint32(platformIndex + 1),
            destination.GetPositionX(), destination.GetPositionY(), destination.GetPositionZ());
    }

    void HandleAlarEmberSpawn(Creature* ember)
    {
        Creature* handler = SelectAlarEmberHandler(ember);
        if (!handler)
        {
            LOG_DEBUG("scripts", "Al'ar NPCBot: no melee bot handler available for Ember {}", ember ? ember->GetGUID().GetCounter() : 0);
            return;
        }

        SendMeleeBotToAlarEmber(handler, ember);

        ObjectGuid const emberGuid = ember->GetGUID();
        scheduler.Schedule(1s, GROUP_ALAR_BOT_EMBER_SUPPORT, [this, emberGuid](TaskContext context)
        {
            Creature* ember = ObjectAccessor::GetCreature(*me, emberGuid);
            if (!ember || !ember->IsAlive())
                return;

            if (ember->HealthBelowPct(ALAR_EMBER_AVOID_HEALTH_PCT))
            {
                MoveBotsAwayFromDyingAlarEmber(ember);
                return;
            }

            context.Repeat(1s);
        });
    }

private:
    bool _hasPretendedToDie;
    bool _canAttackCooldown;
    bool _baseAttackOverride;
    bool _spawnPhoenixes;
    bool _noMelee;
    uint8 _platform;
    uint8 _currentPlatform;
    uint8 _platformRoll;
    uint8 _noQuillTimes;
    uint32 _platformTankTeleportCooldown;
    std::chrono::seconds _platformMoveRepeatTimer;
    std::vector<AlarRangedFormationRecord> _alarRangedFormation;
    std::vector<AlarHatchlingKiteRecord> _alarHatchlingKiters;
    GuidSet _alarHatchlingManualOverrides;
    TaskScheduler _transitionScheduler;
};

class CastQuill : public BasicEvent
{
public:
    CastQuill(Unit* caster, uint32 spellId) : _caster(caster), _spellId(spellId){ }

    bool Execute(uint64 /*execTime*/, uint32 /*diff*/) override
    {
        _caster->CastSpell(_caster, _spellId, true);
        return true;
    }
private:
    Unit* _caster;
    uint32 _spellId;
};

class spell_alar_flame_quills : public AuraScript
{
    PrepareAuraScript(spell_alar_flame_quills);

    void HandlePeriodic(AuraEffect const*  /*aurEff*/)
    {
        PreventDefaultAction();

        // 24 spells in total
        for (uint8 i = 0; i < 21; ++i)
            GetUnitOwner()->m_Events.AddEventAtOffset(new CastQuill(GetUnitOwner(), SPELL_QUILL_MISSILE_1 + i), Milliseconds(i * 40));
        GetUnitOwner()->m_Events.AddEventAtOffset(new CastQuill(GetUnitOwner(), SPELL_QUILL_MISSILE_2 + 0), Milliseconds(22 * 40));
        GetUnitOwner()->m_Events.AddEventAtOffset(new CastQuill(GetUnitOwner(), SPELL_QUILL_MISSILE_2 + 1), Milliseconds(23 * 40));
        GetUnitOwner()->m_Events.AddEventAtOffset(new CastQuill(GetUnitOwner(), SPELL_QUILL_MISSILE_2 + 2), Milliseconds(24 * 40));
    }

    void Register() override
    {
        OnEffectPeriodic += AuraEffectPeriodicFn(spell_alar_flame_quills::HandlePeriodic, EFFECT_0, SPELL_AURA_PERIODIC_TRIGGER_SPELL);
    }
};

class spell_alar_quill_missile : public SpellScript
{
    PrepareSpellScript(spell_alar_quill_missile);

    void ReduceShieldedTargetDamage()
    {
        Unit* target = GetHitUnit();
        if (!target || (!target->IsPlayer() && !target->IsNPCBot()) || !target->HasAura(SPELL_ALAR_SHIELDING_PROTECTION))
            return;

        int32 damage = GetHitDamage();
        if (damage <= 0)
            return;

        SetHitDamage(std::max<int32>(1, damage * 5 / 100));
    }

    void Register() override
    {
        OnHit += SpellHitFn(spell_alar_quill_missile::ReduceShieldedTargetDamage);
    }
};

class spell_alar_ember_blast : public SpellScript
{
    PrepareSpellScript(spell_alar_ember_blast);

    void HandleCast()
    {
        if (InstanceScript* instance = GetCaster()->GetInstanceScript())
            if (Creature* alar = instance->GetCreature(DATA_ALAR))
                if (!alar->HasAura(SPELL_MODEL_VISIBILITY))
                    Unit::DealDamage(GetCaster(), alar, alar->CountPctFromMaxHealth(2));
    }

    void Register() override
    {
        AfterCast += SpellCastFn(spell_alar_ember_blast::HandleCast);
    }
};

class spell_alar_dive_bomb : public AuraScript
{
    PrepareAuraScript(spell_alar_dive_bomb);

    void OnApply(AuraEffect const* /*aurEff*/, AuraEffectHandleModes /*mode*/)
    {
        GetUnitOwner()->SetModelVisible(false);
        GetUnitOwner()->SetDisplayId(DISPLAYID_INVISIBLE);
    }

    void Register() override
    {
        OnEffectApply += AuraEffectApplyFn(spell_alar_dive_bomb::OnApply, EFFECT_0, SPELL_AURA_DUMMY, AURA_EFFECT_HANDLE_REAL);
    }
};

class go_alar_shielding_cube : public GameObjectScript
{
public:
    go_alar_shielding_cube() : GameObjectScript("go_alar_shielding_cube") { }

    bool OnGossipHello(Player* player, GameObject* go) override
    {
        if (!player || !go)
            return true;

        if (go->HasGameObjectFlag(GO_FLAG_NOT_SELECTABLE))
            return true;

        go->SetGameObjectFlag(GO_FLAG_NOT_SELECTABLE);
        go->m_Events.AddEventAtOffset([go]
        {
            if (go->IsInWorld())
                go->RemoveGameObjectFlag(GO_FLAG_NOT_SELECTABLE);
        }, Milliseconds(ALAR_SHIELDING_CUBE_COOLDOWN_MS));

        player->CastSpell(player, SPELL_ALAR_SHIELDING_CUBE, true);

        uint32 movedBots = 0;
        for (Creature* bot : GatherAlarShieldingCubeBots(player))
        {
            HoldAlarShieldingCubeBot(bot, player);
            ++movedBots;
        }

        LOG_DEBUG("scripts", "Al'ar Shielding Cube: {} clicked cube, gathered {} NPCBot(s), and disabled cube for {} ms", player->GetName(), movedBots, ALAR_SHIELDING_CUBE_COOLDOWN_MS);

        return true;
    }
};

void AddSC_boss_alar()
{
    RegisterTheEyeAI(boss_alar);
    RegisterSpellScript(spell_alar_flame_quills);
    RegisterSpellScript(spell_alar_quill_missile);
    RegisterSpellScript(spell_alar_ember_blast);
    RegisterSpellScript(spell_alar_dive_bomb);
    new go_alar_shielding_cube();
}
