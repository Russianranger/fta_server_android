#include "ScriptMgr.h"
#include "Chat.h"
#include "Player.h"
#include "botmgr.h"
#include "bot_ai.h"
#include "GridNotifiers.h"
#include "ChatCommand.h"
#include "SpellScript.h"
#include "Map.h"
#include "ObjectAccessor.h"
#include "Unit.h"
#include "UnitAI.h"

#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <ctime>
#include <cstring>
#include <limits>
#include <list>
#include <string>
#include <unordered_map>
#include <vector>

constexpr float INVALID_BOT_HEIGHT = -20000.0f; // A reasonable invalid height value
constexpr int MAX_HEIGHT_ATTEMPTS = 10; // Maximum attempts to find a valid height
constexpr int MAX_POSITION_ATTEMPTS = 10; // Maximum attempts to find a valid position
constexpr int BOT_MOVE_DELAY = 50; // Delay in milliseconds between bot movements

using Acore::ChatCommands::ChatCommandTable;
using Acore::ChatCommands::Console;

class spread_command : public CommandScript
{
public:
    spread_command() : CommandScript("spread_command") {}

    Acore::ChatCommands::ChatCommandTable GetCommands() const override
    {
        static Acore::ChatCommands::ChatCommandTable spreadCommandTable =
        {
            { "spread",     HandleSpreadCommand,    SEC_PLAYER, Acore::ChatCommands::Console::No },
            { "spreadio",   HandleSpreadioCommand,  SEC_PLAYER, Acore::ChatCommands::Console::No },
            { "spreadtwo",  HandleSpreadtwoCommand, SEC_PLAYER, Acore::ChatCommands::Console::No }
        };

        return spreadCommandTable;
    }

    static bool HandleSpreadCommand(ChatHandler* handler, const char* args)
    {
        Player* player = handler->GetSession()->GetPlayer();
        Unit* target = player->GetSelectedUnit();
        if (!target)
            target = player;

        // Check range to target anchor
        if (player->GetDistance(target) > 45.0f)
        {
            handler->SendSysMessage("Target is too far away. Please select a target within 45.0f.");
            return false;
        }

        float initialDistance = 25.0f;
        const float maxSpreadDistance = 50.0f;
        const float minDistance = 1.0f;

        if (args && *args)
        {
            initialDistance = atof(args);
            if (initialDistance <= 0.0f || initialDistance > maxSpreadDistance)
            {
                handler->SendSysMessage("Invalid distance. Please provide a positive number up to 50.");
                return false;
            }
        }

        // Build list from group members, not proximity
        std::list<Unit*> rangedBots;
        for (Unit* member : BotMgr::GetAllGroupMembers(player))
        {
            if (!member || !member->IsInWorld() || !member->IsAlive() || player->GetMap() != member->FindMap())
                continue;

            Creature* c = member->ToCreature();
            if (!c || !c->IsNPCBot())
                continue;

            if (c->IsWandererBot())
                continue;

            if (!c->GetBotAI() || !c->GetBotAI()->HasRole(BOT_ROLE_RANGED))
                continue;

            if (member == target)
                continue;

            rangedBots.push_back(member);
        }

        if (rangedBots.empty())
        {
            handler->SendSysMessage("No valid NPC Bots found.");
            return true;
        }

        // If only one bot, just nudge it to initialDistance in front of target to avoid divide-by-zero on angle step
        if (rangedBots.size() == 1)
        {
            Unit* unit = rangedBots.front();
            float angle = target->GetOrientation();
            float x = target->GetPositionX() + initialDistance * cos(angle);
            float y = target->GetPositionY() + initialDistance * sin(angle);
            float z = GetValidHeight(target, unit, x, y);
            if (z <= INVALID_BOT_HEIGHT || !target->IsWithinLOS(x, y, z))
                handler->SendSysMessage("No valid position found, skipping.");
            else
                unit->ToCreature()->GetBotAI()->MoveToSendPosition({ x, y, z, 0.0f });
            return true;
        }

        SpreadBots(handler, rangedBots, target, initialDistance, maxSpreadDistance, minDistance);
        return true;
    }

    static bool HandleSpreadioCommand(ChatHandler* handler, const char* args)
    {
        Player* player = handler->GetSession()->GetPlayer();
        Unit* target = player->GetSelectedUnit();
        if (!target)
            target = player;

        if (player->GetDistance(target) > 45.0f)
        {
            handler->SendSysMessage("Target is too far away. Please select a target within 45.0f.");
            return false;
        }

        float innerDist = 25.0f;
        float outerDist = 35.0f;
        const float maxSpreadDistance = 50.0f;
        const float minDistance = 1.0f;

        if (args && *args)
        {
            char* innerDistStr = strtok((char*)args, " ");
            char* outerDistStr = strtok(nullptr, " ");

            if (innerDistStr)
            {
                innerDist = atof(innerDistStr);
                if (innerDist <= 0.0f || innerDist > maxSpreadDistance)
                {
                    handler->SendSysMessage("Invalid inner distance. Please provide a positive number up to 50.");
                    return false;
                }
            }

            if (outerDistStr)
            {
                outerDist = atof(outerDistStr);
                if (outerDist <= 0.0f || outerDist > maxSpreadDistance)
                {
                    handler->SendSysMessage("Invalid outer distance. Please provide a positive number up to 50.");
                    return false;
                }
            }
        }

        std::list<Unit*> rangedBots;
        for (Unit* member : BotMgr::GetAllGroupMembers(player))
        {
            if (!member || !member->IsInWorld() || !member->IsAlive() || player->GetMap() != member->FindMap())
                continue;

            Creature* c = member->ToCreature();
            if (!c || !c->IsNPCBot())
                continue;

            if (c->IsWandererBot())
                continue;

            if (!c->GetBotAI() || !c->GetBotAI()->HasRole(BOT_ROLE_RANGED))
                continue;

            if (member == target)
                continue;

            rangedBots.push_back(member);
        }

        if (rangedBots.empty())
        {
            handler->SendSysMessage("No valid NPC Bots found.");
            return true;
        }

        // Guard tiny counts: with one bot, treat like single-ring spread
        if (rangedBots.size() == 1)
        {
            float d = innerDist;
            Unit* unit = rangedBots.front();
            float angle = target->GetOrientation();
            float x = target->GetPositionX() + d * cos(angle);
            float y = target->GetPositionY() + d * sin(angle);
            float z = GetValidHeight(target, unit, x, y);
            if (z <= INVALID_BOT_HEIGHT || !target->IsWithinLOS(x, y, z))
                handler->SendSysMessage("No valid position found, skipping.");
            else
                unit->ToCreature()->GetBotAI()->MoveToSendPosition({ x, y, z, 0.0f });
            return true;
        }

        SpreadBotsInCircles(handler, rangedBots, target, innerDist, outerDist, maxSpreadDistance, minDistance);
        return true;
    }

    static bool HandleSpreadtwoCommand(ChatHandler* handler, const char* args)
    {
        Player* player = handler->GetSession()->GetPlayer();
        Unit* target = player->GetSelectedUnit();
        if (!target)
            target = player;

        if (player->GetDistance(target) > 45.0f)
        {
            handler->SendSysMessage("Target is too far away. Please select a target within 45.0f.");
            return false;
        }

        float leftRightDistance = 10.0f;
        float frontBackDistance = 20.0f;
        const float maxSpreadDistance = 50.0f;
        const float minDistance = 1.0f;

        if (args && *args)
        {
            char* leftRightDistStr = strtok((char*)args, " ");
            char* frontBackDistStr = strtok(nullptr, " ");

            if (leftRightDistStr)
            {
                leftRightDistance = atof(leftRightDistStr);
                if (leftRightDistance <= 0.0f || leftRightDistance > maxSpreadDistance)
                {
                    handler->SendSysMessage("Invalid left/right distance. Please provide a positive number up to 50.");
                    return false;
                }
            }

            if (frontBackDistStr)
            {
                frontBackDistance = atof(frontBackDistStr);
                if (frontBackDistance > maxSpreadDistance || frontBackDistance < -maxSpreadDistance)
                {
                    handler->SendSysMessage("Invalid front/back distance. Please provide a number between -50 and 50.");
                    return false;
                }
            }
        }

        std::list<Unit*> rangedBots;
        for (Unit* member : BotMgr::GetAllGroupMembers(player))
        {
            if (!member || !member->IsInWorld() || !member->IsAlive() || player->GetMap() != member->FindMap())
                continue;

            Creature* c = member->ToCreature();
            if (!c || !c->IsNPCBot())
                continue;

            if (c->IsWandererBot())
                continue;

            if (!c->GetBotAI() || !c->GetBotAI()->HasRole(BOT_ROLE_RANGED))
                continue;

            if (member == target)
                continue;

            rangedBots.push_back(member);
        }

        if (rangedBots.empty())
        {
            handler->SendSysMessage("No valid NPC Bots found.");
            return true;
        }

        SpreadBotsLeftRight(handler, rangedBots, player, target, leftRightDistance, frontBackDistance, maxSpreadDistance, minDistance);
        return true;
    }

private:
    static float GetValidHeight(Unit* target, Unit* unit, float x, float y)
    {
        float z = target->GetMap()->GetHeight(unit->GetPhaseMask(), x, y, target->GetPositionZ() + 2.0f, true);

        if (z <= INVALID_BOT_HEIGHT)
        {
            for (int attempt = 1; attempt <= MAX_HEIGHT_ATTEMPTS; ++attempt)
            {
                z = target->GetMap()->GetHeight(unit->GetPhaseMask(), x, y, target->GetPositionZ() + attempt, true);
                if (z > INVALID_BOT_HEIGHT)
                    break;
            }
        }

        return z;
    }

    static void SpreadBots(ChatHandler* handler, std::list<Unit*>& bots, Unit* target, float initialDistance, float /*maxDistance*/, float minDistance)
    {
        // bots.size() >= 2 at this point (callers guard)
        float angleStep = 2.0f * float(M_PI) / float(bots.size());
        float angle = 0.0f;

        uint32 movementDelay = 0;
        for (Unit* unit : bots)
        {
            float distance = initialDistance;
            float x, y, z;
            bool inLoS;
            int attempts = MAX_POSITION_ATTEMPTS;

            do
            {
                x = target->GetPositionX() + distance * cos(angle);
                y = target->GetPositionY() + distance * sin(angle);
                z = GetValidHeight(target, unit, x, y);
                inLoS = target->IsWithinLOS(x, y, z);

                if (!inLoS && distance > minDistance)
                {
                    distance -= 5.0f;
                    if (distance < minDistance)
                        distance = minDistance;
                }
            } while ((--attempts > 0) && (!inLoS || z <= INVALID_BOT_HEIGHT));

            if (!inLoS || z <= INVALID_BOT_HEIGHT)
            {
                handler->SendSysMessage("No valid position found, skipping.");
            }
            else
            {
                unit->ToCreature()->GetBotAI()->QueueSendPosition({ x, y, z, 0.0f }, movementDelay);
            }

            angle += angleStep;
            movementDelay += BOT_MOVE_DELAY;
        }
    }

    static void SpreadBotsInCircles(ChatHandler* handler, std::list<Unit*>& bots, Unit* target, float innerDistance, float outerDistance, float /*maxDistance*/, float minDistance)
    {
        size_t n = bots.size();
        if (n == 1)
        {
            SpreadBots(handler, bots, target, innerDistance, outerDistance, minDistance);
            return;
        }

        size_t halfBots = n / 2;
        // Guard: if halfBots == 0 (n == 1) handled above; if halfBots == n, outer ring would be empty — that can only happen when n==1, already handled.
        float innerAngleStep = (halfBots > 0) ? (2.0f * float(M_PI) / float(halfBots)) : 0.0f;
        float outerCount = float(n - halfBots);
        float outerAngleStep = (outerCount > 0.0f) ? (2.0f * float(M_PI) / outerCount) : 0.0f;

        float innerAngle = 0.0f;
        float outerAngle = 0.0f;

        size_t count = 0;
        uint32 movementDelay = 0;
        for (Unit* unit : bots)
        {
            bool onInner = count < halfBots;
            float distance = onInner ? innerDistance : outerDistance;
            float angle = onInner ? innerAngle : outerAngle;

            float x, y, z;
            bool inLoS;
            int attempts = MAX_POSITION_ATTEMPTS;

            do
            {
                x = target->GetPositionX() + distance * cos(angle);
                y = target->GetPositionY() + distance * sin(angle);
                z = GetValidHeight(target, unit, x, y);
                inLoS = target->IsWithinLOS(x, y, z);

                if (!inLoS && distance > minDistance)
                {
                    distance -= 5.0f;
                    if (distance < minDistance)
                        distance = minDistance;
                }
            } while ((--attempts > 0) && (!inLoS || z <= INVALID_BOT_HEIGHT));

            if (!inLoS || z <= INVALID_BOT_HEIGHT)
            {
                handler->SendSysMessage("No valid position found, skipping.");
            }
            else
            {
                unit->ToCreature()->GetBotAI()->QueueSendPosition({ x, y, z, 0.0f }, movementDelay);
            }

            if (onInner)
                innerAngle += innerAngleStep;
            else
                outerAngle += outerAngleStep;

            ++count;
            movementDelay += BOT_MOVE_DELAY;
        }
    }

    static void SpreadBotsLeftRight(ChatHandler* handler, std::list<Unit*>& bots, Player* player, Unit* target, float leftRightDistance, float frontBackDistance, float /*maxDistance*/, float minDistance)
    {
        size_t halfBots = bots.size() / 2;
        float leftAngle = player->GetOrientation() + float(M_PI_2);
        float rightAngle = player->GetOrientation() - float(M_PI_2);

        size_t count = 0;
        uint32 movementDelay = 0;
        for (Unit* unit : bots)
        {
            float distanceFromTarget = frontBackDistance;
            float angle = (count < halfBots) ? leftAngle : rightAngle;

            float x, y, z;
            bool inLoS;
            int attempts = MAX_POSITION_ATTEMPTS;

            do
            {
                x = target->GetPositionX() + distanceFromTarget * cos(player->GetOrientation()) + leftRightDistance * cos(angle);
                y = target->GetPositionY() + distanceFromTarget * sin(player->GetOrientation()) + leftRightDistance * sin(angle);
                z = GetValidHeight(target, unit, x, y);
                inLoS = target->IsWithinLOS(x, y, z);

                if (!inLoS && distanceFromTarget > minDistance)
                {
                    distanceFromTarget -= 5.0f;
                    if (distanceFromTarget < minDistance)
                        distanceFromTarget = minDistance;
                }
            } while ((--attempts > 0) && (!inLoS || z <= INVALID_BOT_HEIGHT));

            if (!inLoS || z <= INVALID_BOT_HEIGHT)
            {
                handler->SendSysMessage("No valid position found, skipping.");
            }
            else
            {
                unit->ToCreature()->GetBotAI()->QueueSendPosition({ x, y, z, 0.0f }, movementDelay);
            }

            ++count;
            movementDelay += BOT_MOVE_DELAY;
        }
    }
};

class stack_command : public CommandScript
{
public:
    stack_command() : CommandScript("stack_command") {}

    Acore::ChatCommands::ChatCommandTable GetCommands() const override
    {
        static Acore::ChatCommands::ChatCommandTable stackCommandTable =
        {
            { "stack", HandleStackCommand, SEC_PLAYER, Acore::ChatCommands::Console::No }
        };

        return stackCommandTable;
    }

    static bool HandleStackCommand(ChatHandler* handler, const char* /*args*/)
    {
        Player* player = handler->GetSession()->GetPlayer();
        Unit* target = player->GetSelectedUnit();

        if (!target)
            target = player;

        std::list<Unit*> targetList;

        // Get bots from player's group instead of scanning the map
        for (Unit* member : BotMgr::GetAllGroupMembers(player))
        {
            if (!member || !member->IsInWorld() || !member->IsAlive() || player->GetMap() != member->FindMap())
                continue;

            if (member == target)
                continue;

            Creature* creature = member->ToCreature();
            if (!creature)
                continue;

            if (!creature->IsNPCBot())
                continue;

            if (creature->IsWandererBot())
                continue;

            if (creature->GetBotAI() && creature->GetBotAI()->HasRole(BOT_ROLE_TANK))
                continue;

            targetList.push_back(member);
        }

        if (targetList.empty())
        {
            handler->SendSysMessage("No valid NPC Bots found.");
            return true;
        }

        StackBots(handler, targetList, target);
        return true;
    }

private:
    static float GetValidHeight(Unit* target, Unit* unit, float x, float y)
    {
        float z = target->GetMap()->GetHeight(unit->GetPhaseMask(), x, y, target->GetPositionZ() + 2.0f, true);

        if (z <= INVALID_BOT_HEIGHT)
        {
            for (int attempt = 1; attempt <= MAX_HEIGHT_ATTEMPTS; ++attempt)
            {
                z = target->GetMap()->GetHeight(unit->GetPhaseMask(), x, y, target->GetPositionZ() + attempt, true);
                if (z > INVALID_BOT_HEIGHT)
                    break;
            }
        }

        return z;
    }

    static void StackBots(ChatHandler* handler, std::list<Unit*>& bots, Unit* target)
    {
        uint32 movementDelay = 0;
        for (Unit* unit : bots)
        {
            float x, y, z;

            if (target->GetTypeId() == TYPEID_PLAYER || !target)
            {
                x = target->GetPositionX();
                y = target->GetPositionY();
                z = target->GetPositionZ();
            }
            else
            {
                float angle = Position::NormalizeOrientation(target->GetAbsoluteAngle(unit) + float(M_PI));
                float dist = unit->GetCombatReach();

                Position pos;
                target->GetNearPoint(unit, pos.m_positionX, pos.m_positionY, pos.m_positionZ, 0.f, dist, angle);

                x = pos.m_positionX;
                y = pos.m_positionY;
                z = GetValidHeight(target, unit, x, y);

                if (z <= INVALID_BOT_HEIGHT)
                {
                    handler->PSendSysMessage("No valid position found for %s, skipping.", unit->GetName().c_str());
                    continue;
                }
            }

            Position targetPosition = { x, y, z, target->GetOrientation() };
            unit->ToCreature()->GetBotAI()->QueueSendPosition(targetPosition, movementDelay);

            // Stagger starts through the bot event queue without blocking the map thread.
            movementDelay += BOT_MOVE_DELAY;
        }

        handler->SendSysMessage("Bot stacking has been queued.");
    }
};


class pull_command : public CommandScript
{
public:
    pull_command() : CommandScript("pull_command") {}

    Acore::ChatCommands::ChatCommandTable GetCommands() const override
    {
        static Acore::ChatCommands::ChatCommandTable pullCommandTable =
        {
            { "pull", HandlePullCommand, SEC_PLAYER, Acore::ChatCommands::Console::No }
        };

        return pullCommandTable;
    }

    static bool HandlePullCommand(ChatHandler* handler, const char* /*args*/)
    {
        if (!handler || !handler->GetSession())
            return false;

        Player* player = handler->GetSession()->GetPlayer();
        if (!player || !player->IsInWorld() || !player->IsAlive())
            return false;

        uint32 const now = static_cast<uint32>(std::time(nullptr));
        uint32 const ownerLowGuid = player->GetGUID().GetCounter();
        auto const cooldownItr = sCooldowns.find(ownerLowGuid);
        if (cooldownItr != sCooldowns.end() && now < cooldownItr->second)
        {
            handler->PSendSysMessage("You cannot use the pull command yet. Please wait %u second(s).", cooldownItr->second - now);
            return false;
        }

        Unit* target = player->GetSelectedUnit();
        if (!ValidatePullTarget(handler, player, target))
            return false;

        Creature* hunterBot = SelectBestHunterBot(player, target);
        if (!hunterBot)
        {
            handler->SendSysMessage("No usable Hunter Bot found in your group.");
            return false;
        }

        Creature* tankBot = SelectBestTankBot(player, target);
        if (!tankBot)
            handler->SendSysMessage("No tank bot found; Misdirection will fall back to you.");

        if (!hunterBot->IsWithinDistInMap(player, PULL_MAX_OWNER_RANGE_YD))
        {
            handler->PSendSysMessage("Hunter Bot must be within %.1f yd of you to pull.", PULL_MAX_OWNER_RANGE_YD);
            return false;
        }

        // Bring the party back to the player before the pull, but do not yank the hunter away
        // from an already-good firing position. The scheduled pull-finish nudges include the hunter.
        MoveGroupBotsToPlayer(player, hunterBot->GetGUID(), false);

        ObjectGuid const hunterGuid = hunterBot->GetGUID();
        ObjectGuid const targetGuid = target->GetGUID();
        ObjectGuid const tankGuid = tankBot ? tankBot->GetGUID() : ObjectGuid::Empty;
        Position const searchCenter = player->GetPosition();
        Position const retreatPosition = FindHunterRetreatPosition(player, hunterBot, target);

        if (HunterCanShootTarget(hunterBot, target))
        {
            PerformPull(hunterGuid, targetGuid, player, tankGuid, retreatPosition);
        }
        else
        {
            player->m_Events.AddEvent(
                new CheckLOSAndMoveEvent(hunterGuid, targetGuid, player, tankGuid, 0u, false, 0u, searchCenter, retreatPosition),
                player->m_Events.CalculateTime(0));
        }

        sCooldowns[ownerLowGuid] = now + PULL_COOLDOWN_SECONDS;
        return true;
    }

private:
    static constexpr uint32 SPELL_HUNTER_AUTO_SHOT       = 75;
    static constexpr uint32 SPELL_HUNTER_ARCANE_SHOT     = 3044;
    static constexpr uint32 SPELL_HUNTER_CONCUSSIVE_SHOT = 5116;
    static constexpr uint32 SPELL_CUSTOM_MISDIRECTION    = 834477;

    static constexpr float PULL_MAX_OWNER_RANGE_YD = 45.0f;
    static constexpr float PULL_MAX_SHOT_RANGE_YD  = 45.0f;
    static constexpr float PULL_MIN_TARGET_RANGE_YD = 6.0f;

    static constexpr uint32 PULL_COOLDOWN_SECONDS = 8u;
    static constexpr uint32 LOS_MOVE_WAIT_MS = 350u;
    static constexpr uint32 LOS_MOVE_MAX_WAIT_TICKS = 8u;
    static constexpr uint32 LOS_SEARCH_POINTS_PER_RING = 12u;
    static constexpr uint32 PULL_RETREAT_DELAY_MS = 175u;
    static constexpr uint32 PULL_RETREAT_RETRY_MS = 300u;
    static constexpr uint32 PULL_RETREAT_MAX_TICKS = 8u;
    static constexpr uint32 RETREAT_SEARCH_POINTS_PER_RING = 16u;

    static std::unordered_map<uint32, uint32> sCooldowns;

    static bool IsInvalidHeight(float z)
    {
        return !std::isfinite(z) || z <= INVALID_BOT_HEIGHT;
    }

    static float ResolvePullHeight(Unit* reference, float x, float y, float refZ, float maxTravelDistZ = 8.0f)
    {
        if (!reference || !reference->GetMap())
            return refZ;

        Map* map = reference->GetMap();
        uint32 phaseMask = reference->GetPhaseMask();

        float z1 = map->GetHeight(phaseMask, x, y, refZ + maxTravelDistZ, true, 25.0f);
        float z2 = map->GetHeight(phaseMask, x, y, refZ, true, 25.0f);
        float z3 = map->GetHeight(phaseMask, x, y, refZ - maxTravelDistZ * 0.5f, true, 25.0f);

        bool const v1 = !IsInvalidHeight(z1);
        bool const v2 = !IsInvalidHeight(z2);
        bool const v3 = !IsInvalidHeight(z3);

        if (!v1 && !v2 && !v3)
            return INVALID_BOT_HEIGHT;

        float bestZ = refZ;
        float bestD = std::numeric_limits<float>::max();
        auto accept = [&](float z)
        {
            float const d = std::fabs(z - refZ);
            if (d < bestD)
            {
                bestD = d;
                bestZ = z;
            }
        };

        if (v1) accept(z1);
        if (v2) accept(z2);
        if (v3) accept(z3);

        return bestZ;
    }

    static bool ValidatePullTarget(ChatHandler* handler, Player* player, Unit* target)
    {
        if (!target || !target->IsAlive())
        {
            handler->SendSysMessage("You must select a living hostile target to pull.");
            return false;
        }

        if (target == player)
        {
            handler->SendSysMessage("You cannot target yourself.");
            return false;
        }

        if (!target->IsInWorld() || target->FindMap() != player->GetMap())
        {
            handler->SendSysMessage("Target is not on your map.");
            return false;
        }

        if (!target->IsVisible() || !target->isTargetableForAttack(false) || !target->IsHostileTo(player))
        {
            handler->SendSysMessage("Selected target cannot be pulled.");
            return false;
        }

        if (target->HasUnitState(UNIT_STATE_EVADE | UNIT_STATE_IN_FLIGHT))
        {
            handler->SendSysMessage("Selected target cannot be pulled right now.");
            return false;
        }

        if (!player->IsWithinDistInMap(target, PULL_MAX_OWNER_RANGE_YD + PULL_MAX_SHOT_RANGE_YD))
        {
            handler->PSendSysMessage("Target is too far away for a controlled pull. Move within %.1f yd.", PULL_MAX_OWNER_RANGE_YD + PULL_MAX_SHOT_RANGE_YD);
            return false;
        }

        return true;
    }

    static bool IsUsableNpcBot(Player* player, Unit* member, Creature*& creature, bot_ai*& ai)
    {
        creature = nullptr;
        ai = nullptr;

        if (!player || !member || !member->IsInWorld() || !member->IsAlive())
            return false;

        if (member->FindMap() != player->GetMap())
            return false;

        creature = member->ToCreature();
        if (!creature || !creature->IsNPCBot() || creature->IsWandererBot())
            return false;

        ai = creature->GetBotAI();
        return ai != nullptr;
    }

    static Creature* SelectBestHunterBot(Player* player, Unit* target)
    {
        Creature* best = nullptr;
        float bestScore = -std::numeric_limits<float>::max();

        for (Unit* member : BotMgr::GetAllGroupMembers(player))
        {
            Creature* creature = nullptr;
            bot_ai* ai = nullptr;
            if (!IsUsableNpcBot(player, member, creature, ai))
                continue;

            if (ai->GetBotClass() != BOT_CLASS_HUNTER)
                continue;

            if (!member->IsWithinDistInMap(player, PULL_MAX_OWNER_RANGE_YD + 10.0f))
                continue;

            float score = 1000.0f;
            score -= member->GetDistance(player) * 4.0f;
            score -= member->GetDistance(target) * 2.0f;

            if (HunterCanShootTarget(member, target))
                score += 5000.0f;
            if (ai->HasRole(BOT_ROLE_DPS))
                score += 100.0f;

            if (!best || score > bestScore)
            {
                best = creature;
                bestScore = score;
            }
        }

        return best;
    }

    static Creature* SelectBestTankBot(Player* player, Unit* target)
    {
        Creature* best = nullptr;
        float bestScore = -std::numeric_limits<float>::max();

        for (Unit* member : BotMgr::GetAllGroupMembers(player))
        {
            Creature* creature = nullptr;
            bot_ai* ai = nullptr;
            if (!IsUsableNpcBot(player, member, creature, ai))
                continue;

            if (!ai->HasRole(BOT_ROLE_TANK) && !ai->IsTank(creature))
                continue;

            float score = 1000.0f;
            score -= member->GetDistance(player) * 3.0f;
            score -= member->GetDistance(target);
            if (ai->IsTank(creature))
                score += 250.0f;

            if (!best || score > bestScore)
            {
                best = creature;
                bestScore = score;
            }
        }

        return best;
    }

    static bool HunterCanShootTarget(Unit* hunterBot, Unit* target)
    {
        return hunterBot && target && hunterBot->IsAlive() && target->IsAlive() &&
            hunterBot->FindMap() == target->FindMap() &&
            hunterBot->IsWithinDistInMap(target, PULL_MAX_SHOT_RANGE_YD) &&
            hunterBot->IsWithinLOSInMap(target);
    }

    static void MoveGroupBotsToPlayer(Player* player, ObjectGuid exceptGuid = ObjectGuid::Empty, bool includeExcept = true)
    {
        if (!player)
            return;

        Position const playerPos = player->GetPosition();
        for (Unit* member : BotMgr::GetAllGroupMembers(player))
        {
            if (!member || !member->IsInWorld() || !member->IsAlive() || member->FindMap() != player->GetMap())
                continue;

            if (!includeExcept && member->GetGUID() == exceptGuid)
                continue;

            Creature* creature = member->ToCreature();
            if (!creature || !creature->IsNPCBot() || creature->IsWandererBot())
                continue;

            if (bot_ai* ai = creature->GetBotAI())
                ai->MoveToSendPosition(playerPos);
        }
    }

    static bool BuildPullCandidate(Player* player, Unit* hunterBot, Unit* target, Position const& center, uint32 attempt, Position& out)
    {
        if (!player || !hunterBot || !target)
            return false;

        static constexpr float radii[] = { 0.0f, 6.0f, 10.0f, 14.0f, 20.0f, 26.0f };
        static constexpr uint32 radiusCount = sizeof(radii) / sizeof(float);

        float x = center.GetPositionX();
        float y = center.GetPositionY();

        if (attempt > 0)
        {
            uint32 const idx = attempt - 1u;
            uint32 const ring = idx / LOS_SEARCH_POINTS_PER_RING + 1u;
            if (ring >= radiusCount)
                return false;

            uint32 const point = idx % LOS_SEARCH_POINTS_PER_RING;
            float const baseAngle = std::atan2(target->GetPositionY() - center.GetPositionY(), target->GetPositionX() - center.GetPositionX());
            float const stagger = (ring & 1u) ? 0.0f : 0.5f;
            float const angle = baseAngle + (float(point) + stagger) * (2.0f * float(M_PI) / float(LOS_SEARCH_POINTS_PER_RING));

            x += radii[ring] * std::cos(angle);
            y += radii[ring] * std::sin(angle);
        }

        if (target->GetExactDist2d(x, y) < PULL_MIN_TARGET_RANGE_YD)
            return false;

        if (target->GetExactDist2d(x, y) > PULL_MAX_SHOT_RANGE_YD)
            return false;

        float z = ResolvePullHeight(hunterBot, x, y, player->GetPositionZ());
        if (IsInvalidHeight(z))
            return false;

        if (!player->IsWithinLOS(x, y, z) || !target->IsWithinLOS(x, y, z))
            return false;

        Creature* hunterCreature = hunterBot->ToCreature();
        if (hunterCreature && !hunterCreature->CanFly())
            hunterCreature->UpdateAllowedPositionZ(x, y, z);

        if (!player->IsWithinLOS(x, y, z) || !target->IsWithinLOS(x, y, z))
            return false;

        out.Relocate(x, y, z, hunterBot->GetOrientation());
        return true;
    }

    static bool BuildRetreatCandidate(Player* player, Unit* hunterBot, Unit* target, uint32 attempt, Position& out)
    {
        if (!player || !hunterBot || !target)
            return false;

        static constexpr float radii[] = { 0.0f, 4.0f, 7.0f, 11.0f, 16.0f, 22.0f };
        static constexpr uint32 radiusCount = sizeof(radii) / sizeof(float);

        float x = player->GetPositionX();
        float y = player->GetPositionY();

        if (attempt > 0)
        {
            uint32 const idx = attempt - 1u;
            uint32 const ring = idx / RETREAT_SEARCH_POINTS_PER_RING + 1u;
            if (ring >= radiusCount)
                return false;

            uint32 const point = idx % RETREAT_SEARCH_POINTS_PER_RING;
            // Bias the first half of each ring behind the player, away from the pulled target.
            float const awayAngle = std::atan2(player->GetPositionY() - target->GetPositionY(), player->GetPositionX() - target->GetPositionX());
            float const spread = float(M_PI) * 1.35f;
            float const centered = (float(point) / float(RETREAT_SEARCH_POINTS_PER_RING - 1u)) - 0.5f;
            float const angle = attempt <= RETREAT_SEARCH_POINTS_PER_RING * 3u ?
                awayAngle + centered * spread :
                awayAngle + float(point) * (2.0f * float(M_PI) / float(RETREAT_SEARCH_POINTS_PER_RING));

            x += radii[ring] * std::cos(angle);
            y += radii[ring] * std::sin(angle);
        }

        if (player->GetExactDist2d(x, y) > PULL_MAX_OWNER_RANGE_YD)
            return false;

        if (target->GetExactDist2d(x, y) < PULL_MIN_TARGET_RANGE_YD)
            return false;

        float z = ResolvePullHeight(hunterBot, x, y, player->GetPositionZ());
        if (IsInvalidHeight(z))
            return false;

        Creature* hunterCreature = hunterBot->ToCreature();
        if (hunterCreature && !hunterCreature->CanFly())
            hunterCreature->UpdateAllowedPositionZ(x, y, z);

        if (!player->IsWithinLOS(x, y, z))
            return false;

        out.Relocate(x, y, z, hunterBot->GetOrientation());
        return true;
    }

    static Position FindHunterRetreatPosition(Player* player, Unit* hunterBot, Unit* target)
    {
        Position fallback = player ? player->GetPosition() : Position();
        if (!player || !hunterBot || !target)
            return fallback;

        Position best = fallback;
        float bestScore = -std::numeric_limits<float>::max();
        bool found = false;

        uint32 const maxAttempts = 1u + RETREAT_SEARCH_POINTS_PER_RING * 5u;
        for (uint32 attempt = 0u; attempt < maxAttempts; ++attempt)
        {
            Position candidate;
            if (!BuildRetreatCandidate(player, hunterBot, target, attempt, candidate))
                continue;

            bool const hiddenFromTarget = !target->IsWithinLOS(
                candidate.GetPositionX(), candidate.GetPositionY(), candidate.GetPositionZ());

            float score = 0.0f;
            if (hiddenFromTarget)
                score += 10000.0f;

            // Prefer staying close to the player, but not standing directly on top of them if
            // another nearby point also breaks line of sight.
            score -= player->GetExactDist2d(candidate.GetPositionX(), candidate.GetPositionY()) * 25.0f;
            score += target->GetExactDist2d(candidate.GetPositionX(), candidate.GetPositionY()) * 2.0f;
            score -= hunterBot->GetExactDist2d(candidate.GetPositionX(), candidate.GetPositionY()) * 0.5f;

            if (!found || score > bestScore)
            {
                best = candidate;
                bestScore = score;
                found = true;
            }
        }

        return found ? best : fallback;
    }

    class CheckLOSAndMoveEvent : public BasicEvent
    {
    public:
        CheckLOSAndMoveEvent(ObjectGuid hunterGuid, ObjectGuid targetGuid, Player* player, ObjectGuid tankGuid,
            uint32 attempt, bool waitingForMove, uint32 waitTicks, Position searchCenter, Position retreatPosition)
            : _hunterGuid(hunterGuid), _targetGuid(targetGuid), _player(player), _tankGuid(tankGuid),
            _attempt(attempt), _waitingForMove(waitingForMove), _waitTicks(waitTicks), _searchCenter(searchCenter),
            _retreatPosition(retreatPosition) { }

        bool Execute(uint64 /*time*/, uint32 /*diff*/) override
        {
            if (!_player || !_player->IsInWorld() || !_player->IsAlive())
                return true;

            Unit* hunterBot = ObjectAccessor::GetUnit(*_player, _hunterGuid);
            Unit* target = ObjectAccessor::GetUnit(*_player, _targetGuid);
            if (!hunterBot || !hunterBot->IsAlive())
            {
                ChatHandler(_player->GetSession()).SendSysMessage("Hunter failed to pull target: hunter is no longer available.");
                return true;
            }

            if (!ValidatePullTargetForEvent(_player, target))
                return true;

            if (HunterCanShootTarget(hunterBot, target))
            {
                PerformPull(_hunterGuid, _targetGuid, _player, _tankGuid, _retreatPosition);
                return true;
            }

            if (_waitingForMove)
            {
                if (_waitTicks < LOS_MOVE_MAX_WAIT_TICKS)
                {
                    _player->m_Events.AddEvent(
                        new CheckLOSAndMoveEvent(_hunterGuid, _targetGuid, _player, _tankGuid, _attempt, true, _waitTicks + 1u, _searchCenter, _retreatPosition),
                        _player->m_Events.CalculateTime(LOS_MOVE_WAIT_MS));
                    return true;
                }

                _player->m_Events.AddEvent(
                    new CheckLOSAndMoveEvent(_hunterGuid, _targetGuid, _player, _tankGuid, _attempt + 1u, false, 0u, _searchCenter, _retreatPosition),
                    _player->m_Events.CalculateTime(100));
                return true;
            }

            Position candidate;
            while (BuildPullCandidate(_player, hunterBot, target, _searchCenter, _attempt, candidate))
            {
                if (Creature* hunterCreature = hunterBot->ToCreature())
                {
                    if (bot_ai* ai = hunterCreature->GetBotAI())
                    {
                        ai->MoveToSendPosition(candidate);
                        _player->m_Events.AddEvent(
                            new CheckLOSAndMoveEvent(_hunterGuid, _targetGuid, _player, _tankGuid, _attempt, true, 0u, _searchCenter, _retreatPosition),
                            _player->m_Events.CalculateTime(LOS_MOVE_WAIT_MS));
                        return true;
                    }
                }

                break;
            }

            if (_attempt >= MaxSearchAttempts())
            {
                ChatHandler(_player->GetSession()).SendSysMessage("Hunter failed to find line of sight. Reposition and try again.");
                return true;
            }

            _player->m_Events.AddEvent(
                new CheckLOSAndMoveEvent(_hunterGuid, _targetGuid, _player, _tankGuid, _attempt + 1u, false, 0u, _searchCenter, _retreatPosition),
                _player->m_Events.CalculateTime(50));
            return true;
        }

    private:
        static bool ValidatePullTargetForEvent(Player* player, Unit* target)
        {
            if (!player || !target || !target->IsAlive() || !target->IsInWorld() || target->FindMap() != player->GetMap())
            {
                if (player && player->GetSession())
                    ChatHandler(player->GetSession()).SendSysMessage("Pull target is no longer valid.");
                return false;
            }

            if (!target->IsVisible() || !target->isTargetableForAttack(false) || !target->IsHostileTo(player))
            {
                ChatHandler(player->GetSession()).SendSysMessage("Pull target can no longer be attacked.");
                return false;
            }

            return true;
        }

        static constexpr uint32 MaxSearchAttempts()
        {
            return 1u + LOS_SEARCH_POINTS_PER_RING * 5u;
        }

        ObjectGuid _hunterGuid;
        ObjectGuid _targetGuid;
        Player* _player;
        ObjectGuid _tankGuid;
        uint32 _attempt;
        bool _waitingForMove;
        uint32 _waitTicks;
        Position _searchCenter;
        Position _retreatPosition;
    };

    class PullHunterRetreatEvent : public BasicEvent
    {
    public:
        PullHunterRetreatEvent(Player* player, ObjectGuid hunterGuid, ObjectGuid targetGuid, Position retreatPosition, uint32 tick = 0u)
            : _player(player), _hunterGuid(hunterGuid), _targetGuid(targetGuid), _retreatPosition(retreatPosition), _tick(tick) { }

        bool Execute(uint64 /*time*/, uint32 /*diff*/) override
        {
            if (!_player || !_player->IsInWorld() || !_player->IsAlive())
                return true;

            Unit* hunterBot = ObjectAccessor::GetUnit(*_player, _hunterGuid);
            if (!hunterBot || !hunterBot->IsAlive())
                return true;

            Unit* target = ObjectAccessor::GetUnit(*_player, _targetGuid);

            if (Creature* hunterCreature = hunterBot->ToCreature())
                if (bot_ai* ai = hunterCreature->GetBotAI())
                    ai->MoveToSendPosition(_retreatPosition);

            if (!target || !target->IsAlive() || target->FindMap() != _player->GetMap())
                return true;

            if (!target->IsWithinLOSInMap(hunterBot))
                return true;

            if (_tick >= PULL_RETREAT_MAX_TICKS)
                return true;

            _player->m_Events.AddEvent(
                new PullHunterRetreatEvent(_player, _hunterGuid, _targetGuid, _retreatPosition, _tick + 1u),
                _player->m_Events.CalculateTime(PULL_RETREAT_RETRY_MS));
            return true;
        }

    private:
        Player* _player;
        ObjectGuid _hunterGuid;
        ObjectGuid _targetGuid;
        Position _retreatPosition;
        uint32 _tick;
    };

    class DelayedMoveEvent : public BasicEvent
    {
    public:
        DelayedMoveEvent(Player* player, ObjectGuid hunterGuid, bool isFinalMove = false)
            : _player(player), _hunterGuid(hunterGuid), _isFinalMove(isFinalMove) { }

        bool Execute(uint64 /*time*/, uint32 /*diff*/) override
        {
            if (_player && _player->IsInWorld() && _player->IsAlive())
            {
                MoveGroupBotsToPlayer(_player, _hunterGuid, true);

                if (_isFinalMove)
                    ChatHandler(_player->GetSession()).SendSysMessage("Pull event has ended.");
            }
            return true;
        }

    private:
        Player* _player;
        ObjectGuid _hunterGuid;
        bool _isFinalMove;
    };

    static void PerformPull(ObjectGuid hunterGuid, ObjectGuid targetGuid, Player* player, ObjectGuid tankGuid, Position const& retreatPosition)
    {
        if (!player || !player->IsInWorld() || !player->IsAlive())
            return;

        Unit* hunterBot = ObjectAccessor::GetUnit(*player, hunterGuid);
        Unit* target = ObjectAccessor::GetUnit(*player, targetGuid);
        Unit* tankBot = tankGuid ? ObjectAccessor::GetUnit(*player, tankGuid) : nullptr;

        if (!hunterBot || !hunterBot->IsAlive() || !target || !target->IsAlive())
            return;

        if (!HunterCanShootTarget(hunterBot, target))
        {
            ChatHandler(player->GetSession()).SendSysMessage("Hunter does not have line of sight for the pull.");
            return;
        }

        Unit* misdirectTarget = (tankBot && tankBot->IsAlive() && tankBot->FindMap() == player->GetMap()) ? tankBot : static_cast<Unit*>(player);
        if (hunterBot->GetLevel() >= 35 && misdirectTarget)
        {
            hunterBot->CastSpell(misdirectTarget, SPELL_CUSTOM_MISDIRECTION, true);

            std::string msg = "|cffFFFFFFMisdirecting " + std::string(target->GetName()) +
                " to " + std::string(misdirectTarget->GetName()) + "|r";
            hunterBot->Say(msg, LANG_UNIVERSAL);

            if (misdirectTarget == player)
                ChatHandler(player->GetSession()).SendSysMessage(msg.c_str());
        }

        // Arcane Shot is the reliable damage tag. Auto Shot is kept to wake ranged combat state,
        // and Concussive Shot slows the incoming target if the spell lands.
        hunterBot->CastSpell(target, SPELL_HUNTER_AUTO_SHOT, true);
        hunterBot->CastSpell(target, SPELL_HUNTER_ARCANE_SHOT, true);
        hunterBot->CastSpell(target, SPELL_HUNTER_CONCUSSIVE_SHOT, true);

        player->GetSession()->SendAreaTriggerMessage("Hunter Bot is pulling the target.");

        // Peek-shot-retreat: once the pull packet is fired, get the hunter back behind the
        // selected anchor instead of waiting for normal combat positioning to drift there.
        player->m_Events.AddEvent(
            new PullHunterRetreatEvent(player, hunterGuid, targetGuid, retreatPosition),
            player->m_Events.CalculateTime(PULL_RETREAT_DELAY_MS));

        player->m_Events.AddEvent(new DelayedMoveEvent(player, hunterGuid), player->m_Events.CalculateTime(1800));
        player->m_Events.AddEvent(new DelayedMoveEvent(player, hunterGuid), player->m_Events.CalculateTime(3500));
        player->m_Events.AddEvent(new DelayedMoveEvent(player, hunterGuid, true), player->m_Events.CalculateTime(5500));
    }
};

// Initialize the cooldown map
std::unordered_map<uint32, uint32> pull_command::sCooldowns;

// This command is obsolete. I am keeping it for reference. It is replaced by direct bot_ai.cpp scripting. Search for // Thadius in bot_ai.cpp
// I probably over-coded it but oh well. It was fun to write.
class ThaddiusCommand : public CommandScript
{
public:
    ThaddiusCommand() : CommandScript("ThaddiusCommand") { }

    std::vector<ChatCommand> GetCommands() const override
    {
        static Acore::ChatCommands::ChatCommandTable ThaddiusCommandTable =
        {
            { "thaddiustactics", HandleThaddiusCommand, SEC_PLAYER, Acore::ChatCommands::Console::No }
        };

        return ThaddiusCommandTable;
    }

    static bool HandleThaddiusCommand(ChatHandler* handler, const char* /*args*/)
    {
        Player* player = handler->GetSession()->GetPlayer();
        std::list<Unit*> targetList;
        Acore::AnyUnitInObjectRangeCheck checker(player, 80.0f); // Arbitrary large range to find bots
        Acore::UnitListSearcher<Acore::AnyUnitInObjectRangeCheck> searcher(player, targetList, checker);
        Cell::VisitObjects(player, searcher, 80.0f);

        targetList.remove_if([](Unit* unit) {
            return !unit->IsNPCBot() || (unit->ToCreature() && unit->ToCreature()->IsWandererBot());
            });

        if (targetList.empty())
        {
            handler->SendSysMessage("No valid NPC Bots found.");
            return true;
        }

        bool hasAura = false;
        for (Unit* unit : targetList)
        {
            if (unit->HasAura(28059) || unit->HasAura(28084)) // Positive or Negative charge
            {
                hasAura = true;
                break;
            }
        }

        if (!hasAura)
        {
            handler->SendSysMessage("This command is for moving bots to the correct positions during the Thaddius fight when they have positive or negative charges. It must be executed each time Thaddius performs a polarity shift.");
            return true;
        }

        ThadMoveBots(handler, targetList);

        return true;
    }

private:
    static void ThadMoveBots(ChatHandler* handler, std::list<Unit*>& bots)
    {
        Position positivePos = { 3522.4340820312f, -2934.12109375f, 302.88565063477f, 2.3949143886566f };
        Position negativePos = { 3508.3127441406f, -2920.0598144531f, 302.86047363281f, 5.4680323600769f };

        uint32 movementDelay = 0;
        for (Unit* unit : bots)
        {
            float x, y, z;
            bool inLoS;
            int attempts = MAX_POSITION_ATTEMPTS;

            if (unit->HasAura(28059)) // Positive charge
            {
                do {
                    x = positivePos.GetPositionX();
                    y = positivePos.GetPositionY();
                    z = GetValidHeight(unit, x, y);

                    inLoS = unit->IsWithinLOS(x, y, z);

                    attempts--;
                    if (attempts <= 0)
                    {
                        handler->SendSysMessage("Failed to find a valid position for a bot with positive charge after maximum attempts, skipping.");
                        break;
                    }
                } while ((!inLoS || z <= INVALID_BOT_HEIGHT) && attempts > 0);

                if (!inLoS || z <= INVALID_BOT_HEIGHT)
                {
                    handler->SendSysMessage("No valid position found for a bot with positive charge, skipping.");
                    continue;
                }

                unit->ToCreature()->GetBotAI()->QueueSendPosition(
                    { x, y, z, positivePos.GetOrientation() }, movementDelay);
            }
            else if (unit->HasAura(28084)) // Negative charge
            {
                do {
                    x = negativePos.GetPositionX();
                    y = negativePos.GetPositionY();
                    z = GetValidHeight(unit, x, y);

                    inLoS = unit->IsWithinLOS(x, y, z);

                    attempts--;
                    if (attempts <= 0)
                    {
                        handler->SendSysMessage("Failed to find a valid position for a bot with negative charge after maximum attempts, skipping.");
                        break;
                    }
                } while ((!inLoS || z <= INVALID_BOT_HEIGHT) && attempts > 0);

                if (!inLoS || z <= INVALID_BOT_HEIGHT)
                {
                    handler->SendSysMessage("No valid position found for a bot with negative charge, skipping.");
                    continue;
                }

                unit->ToCreature()->GetBotAI()->QueueSendPosition(
                    { x, y, z, negativePos.GetOrientation() }, movementDelay);
            }

            // Preserve the per-bot stagger without blocking the map thread.
            movementDelay += BOT_MOVE_DELAY;
        }
    }

    static float GetValidHeight(Unit* unit, float x, float y)
    {
        float z = unit->GetMap()->GetHeight(unit->GetPhaseMask(), x, y, unit->GetPositionZ() + 2.0f, true);

        if (z <= INVALID_BOT_HEIGHT)
        {
            for (int attempt = 1; attempt <= MAX_HEIGHT_ATTEMPTS; ++attempt)
            {
                z = unit->GetMap()->GetHeight(unit->GetPhaseMask(), x, y, unit->GetPositionZ() + attempt, true);
                if (z > INVALID_BOT_HEIGHT)
                {
                    break;
                }
            }
        }

        return z;
    }
};

class spell_bot_flask_custom : public SpellScriptLoader
{
public:
    spell_bot_flask_custom() : SpellScriptLoader("spell_bot_flask_custom") {}

    class spell_bot_flask_custom_SpellScript : public SpellScript
    {
        PrepareSpellScript(spell_bot_flask_custom_SpellScript);

        void HandleDummy(SpellEffIndex /*effIndex*/)
        {
            if (Unit* caster = GetCaster())
            {
                const uint32 FLASK_OF_DISTILLED_WISDOM = 17627;
                const uint32 FLASK_OF_SUPREME_POWER = 17628;
                const uint32 FLASK_OF_TITANS = 17626;
                const uint32 CUSTOM_FLASK = 817628;

                // Remove specific flask auras by spell ID (from caster, same as original behavior)
                const std::vector<uint32> flaskSpellIds = {
                    17627, 17628, 17626, 817628, 811728, 811729, 53760, 53755, 62380, 67016, 67017, 67018, 67019, 53758,
                    53752, 54212, 28518, 28519, 28520, 28521, 28540, 40567, 40568, 40572, 40573, 40575, 40576, 40577, 40579,
                    40580, 40586, 40582, 40587, 40588, 40763, 41604, 41605, 41606, 41607, 41608, 41609, 41610, 41611, 46837,
                    46838, 46839, 46840
                };

                for (uint32 spellId : flaskSpellIds)
                    caster->RemoveAura(spellId);

                if (caster->GetTypeId() != TYPEID_PLAYER)
                    return;

                Player* playerCaster = caster->ToPlayer();

                // Build targets from the player's group (alive, in-world, same map, NPC bots)
                std::list<Unit*> targets;
                for (Unit* member : BotMgr::GetAllGroupMembers(playerCaster))
                {
                    if (!member || !member->IsInWorld() || !member->IsAlive())
                        continue;

                    if (playerCaster->GetMap() != member->FindMap())
                        continue;

                    Creature* creature = member->ToCreature();
                    if (!creature || !creature->IsNPCBot())
                        continue;

                    targets.push_back(member);
                }

                // Apply appropriate flask per bot class/role
                for (Unit* target : targets)
                {
                    Creature* creature = target->ToCreature();
                    if (!creature)
                        continue;

                    uint32 spellId = 0;

                    switch (creature->GetBotClass())
                    {
                    case BOT_CLASS_MAGE:
                    case BOT_CLASS_PRIEST:
                    case BOT_CLASS_WARLOCK:
                        spellId = FLASK_OF_SUPREME_POWER;
                        break;

                    case BOT_CLASS_ROGUE:
                    case BOT_CLASS_HUNTER:
                        spellId = CUSTOM_FLASK;
                        break;

                    case BOT_CLASS_WARRIOR:
                    case BOT_CLASS_DEATH_KNIGHT:
                    case BOT_CLASS_PALADIN:
                        if (creature->GetBotAI()->HasRole(BOT_ROLE_TANK))
                            spellId = FLASK_OF_TITANS;
                        else if (creature->GetBotClass() == BOT_CLASS_PALADIN && creature->GetBotAI()->HasRole(BOT_ROLE_HEAL))
                            spellId = FLASK_OF_DISTILLED_WISDOM;
                        else
                            spellId = CUSTOM_FLASK;
                        break;

                    case BOT_CLASS_DRUID:
                        if (creature->GetBotAI()->HasRole(BOT_ROLE_HEAL))
                            spellId = FLASK_OF_SUPREME_POWER;
                        else if (creature->GetBotAI()->HasRole(BOT_ROLE_TANK))
                            spellId = FLASK_OF_TITANS;
                        else if (creature->GetBotAI()->HasRole(BOT_ROLE_RANGED) && !creature->GetBotAI()->HasRole(BOT_ROLE_HEAL))
                            spellId = FLASK_OF_SUPREME_POWER;
                        else
                            spellId = CUSTOM_FLASK;
                        break;

                    case BOT_CLASS_SHAMAN:
                        if (creature->GetBotAI()->HasRole(BOT_ROLE_RANGED))
                            spellId = FLASK_OF_SUPREME_POWER;
                        else
                            spellId = CUSTOM_FLASK;
                        break;

                    default:
                        break;
                    }

                    if (spellId != 0)
                        target->CastSpell(target, spellId, true);
                }
            }
        }

        void Register() override
        {
            OnEffectHit += SpellEffectFn(spell_bot_flask_custom_SpellScript::HandleDummy, EFFECT_0, SPELL_EFFECT_ANY);
        }
    };

    SpellScript* GetSpellScript() const override
    {
        return new spell_bot_flask_custom_SpellScript();
    }
};

class spell_unified_might : public SpellScriptLoader
{
public:
    spell_unified_might() : SpellScriptLoader("spell_unified_might") { }

    class spell_unified_might_SpellScript : public SpellScript
    {
        PrepareSpellScript(spell_unified_might_SpellScript);

        void HandleRemoveAuras(SpellEffIndex /*effIndex*/)
        {
            if (Unit* caster = GetCaster())
            {
                // Remove specific flask auras by spell ID
                const std::vector<uint32> flaskSpellIds = {
                    17627, 17628, 17626, 817628, 53760, 53755, 62380, 67016, 67017, 67018, 67019, 53758,
                    53752, 54212, 28518, 28519, 28520, 28521, 28540, 40567, 40568, 40572, 40573, 40575, 40576, 40577, 40579,
                    40580, 40586, 40582, 40587, 40588, 40763, 41604, 41605, 41606, 41607, 41608, 41609, 41610, 41611, 46837,
                    46838, 46839, 46840
                };

                for (uint32 spellId : flaskSpellIds)
                {
                    caster->RemoveAura(spellId);
                }
            }
        }

        void Register() override
        {
            OnEffectHit += SpellEffectFn(spell_unified_might_SpellScript::HandleRemoveAuras, EFFECT_0, SPELL_EFFECT_ANY);
        }
    };

    SpellScript* GetSpellScript() const override
    {
        return new spell_unified_might_SpellScript();
    }
};

class spell_bot_flask_tbc_custom : public SpellScriptLoader
{
public:
    spell_bot_flask_tbc_custom() : SpellScriptLoader("spell_bot_flask_tbc_custom") { }

    class spell_bot_flask_tbc_custom_SpellScript : public SpellScript
    {
        PrepareSpellScript(spell_bot_flask_tbc_custom_SpellScript);

        void HandleDummy(SpellEffIndex /*effIndex*/)
        {
            if (Unit* caster = GetCaster())
            {

                const uint32 FLASK_OF_DISTILLED_WISDOM = 17627;
                const uint32 FLASK_OF_SUPREME_POWER = 17628;
                const uint32 FLASK_OF_FORTIFICATION = 28518;
                const uint32 FLASK_OF_RELENTLESS_ASSAULT = 28520;

                // Remove specific flask auras by spell ID
                const std::vector<uint32> flaskSpellIds = {
                    17627, 17628, 17626, 817628, 811728, 811729, 53760, 53755, 62380, 67016, 67017, 67018, 67019, 53758,
                    53752, 54212, 28518, 28519, 28520, 28521, 28540, 40567, 40568, 40572, 40573, 40575, 40576, 40577, 40579,
                    40580, 40586, 40582, 40587, 40588, 40763, 41604, 41605, 41606, 41607, 41608, 41609, 41610, 41611, 46837,
                    46838, 46839, 46840
                };

                for (uint32 spellId : flaskSpellIds)
                {
                    caster->RemoveAura(spellId);
                }

                if (caster->GetTypeId() != TYPEID_PLAYER)
                    return;

                const float range = 50.0f;

                std::list<Unit*> targets;
                Acore::AnyUnitInObjectRangeCheck check(caster, range);
                Acore::UnitListSearcher<Acore::AnyUnitInObjectRangeCheck> searcher(caster, targets, check);
                Cell::VisitObjects(caster, searcher, range);

                targets.remove_if([caster](Unit* unit) -> bool {
                    return !unit->IsAlive() || !unit->IsNPCBot();
                    });

                for (Unit* target : targets)
                {
                    Creature* creature = target->ToCreature();
                    if (!creature)
                        continue;

                    uint32 spellId = 0;

                    switch (creature->GetBotClass())
                    {
                    case BOT_CLASS_MAGE:
                    case BOT_CLASS_PRIEST:
                    case BOT_CLASS_WARLOCK:
                        spellId = FLASK_OF_SUPREME_POWER;
                        break;
                    case BOT_CLASS_ROGUE:
                    case BOT_CLASS_HUNTER:
                        spellId = FLASK_OF_RELENTLESS_ASSAULT;
                        break;
                    case BOT_CLASS_WARRIOR:
                    case BOT_CLASS_DEATH_KNIGHT:
                    case BOT_CLASS_PALADIN:
                        if (creature->GetBotAI()->HasRole(BOT_ROLE_TANK))
                            spellId = FLASK_OF_FORTIFICATION;
                        else if (creature->GetBotClass() == BOT_CLASS_PALADIN && creature->GetBotAI()->HasRole(BOT_ROLE_HEAL))
                            spellId = FLASK_OF_DISTILLED_WISDOM;
                        else
                            spellId = FLASK_OF_RELENTLESS_ASSAULT;
                        break;
                    case BOT_CLASS_DRUID:
                        if (creature->GetBotAI()->HasRole(BOT_ROLE_HEAL))
                            spellId = FLASK_OF_SUPREME_POWER;
                        else if (creature->GetBotAI()->HasRole(BOT_ROLE_TANK))
                            spellId = FLASK_OF_FORTIFICATION;
                        else if (creature->GetBotAI()->HasRole(BOT_ROLE_RANGED) && !creature->GetBotAI()->HasRole(BOT_ROLE_HEAL))
                            spellId = FLASK_OF_SUPREME_POWER;
                        else
                            spellId = FLASK_OF_RELENTLESS_ASSAULT;
                        break;
                    case BOT_CLASS_SHAMAN:
                        if (creature->GetBotAI()->HasRole(BOT_ROLE_RANGED))
                            spellId = FLASK_OF_SUPREME_POWER;
                        else
                            spellId = FLASK_OF_RELENTLESS_ASSAULT;
                        break;
                    default:
                        break;
                    }

                    if (spellId != 0)
                    {
                        // Apply the new flask aura
                        target->CastSpell(target, spellId, true);
                    }
                }
            }
        }

        void Register() override
        {
            OnEffectHit += SpellEffectFn(spell_bot_flask_tbc_custom_SpellScript::HandleDummy, EFFECT_0, SPELL_EFFECT_ANY);
        }
    };

    SpellScript* GetSpellScript() const override
    {
        return new spell_bot_flask_tbc_custom_SpellScript();
    }
};

class spell_bot_flask_wotlk_custom : public SpellScriptLoader
{
public:
    spell_bot_flask_wotlk_custom() : SpellScriptLoader("spell_bot_flask_wotlk_custom") { }

    class spell_bot_flask_wotlk_custom_SpellScript : public SpellScript
    {
        PrepareSpellScript(spell_bot_flask_wotlk_custom_SpellScript);

        void HandleDummy(SpellEffIndex /*effIndex*/)
        {
            if (Unit* caster = GetCaster())
            {
                const uint32 FLASK_OF_DISTILLED_WISDOM = 17627;
                const uint32 FLASK_OF_THE_FROST_WYRM = 53775;
                const uint32 FLASK_OF_STONEBLOOD = 53758;
                const uint32 FLASK_OF_ENDLESS_RAGE = 53760;

                // Remove specific flask auras by spell ID
                const std::vector<uint32> flaskSpellIds = {
                    17627, 17628, 17626, 817628, 811728, 811729, 53760, 53755, 62380, 67016, 67017, 67018, 67019, 53758,
                    53752, 54212, 28518, 28519, 28520, 28521, 28540, 40567, 40568, 40572, 40573, 40575, 40576, 40577, 40579,
                    40580, 40586, 40582, 40587, 40588, 40763, 41604, 41605, 41606, 41607, 41608, 41609, 41610, 41611, 46837,
                    46838, 46839, 46840
                };

                for (uint32 spellId : flaskSpellIds)
                {
                    caster->RemoveAura(spellId);
                }

                if (caster->GetTypeId() != TYPEID_PLAYER)
                    return;

                const float range = 50.0f;

                std::list<Unit*> targets;
                Acore::AnyUnitInObjectRangeCheck check(caster, range);
                Acore::UnitListSearcher<Acore::AnyUnitInObjectRangeCheck> searcher(caster, targets, check);
                Cell::VisitObjects(caster, searcher, range);

                targets.remove_if([caster](Unit* unit) -> bool {
                    return !unit->IsAlive() || !unit->IsNPCBot();
                    });

                for (Unit* target : targets)
                {
                    Creature* creature = target->ToCreature();
                    if (!creature)
                        continue;

                    uint32 spellId = 0;

                    switch (creature->GetBotClass())
                    {
                    case BOT_CLASS_MAGE:
                    case BOT_CLASS_PRIEST:
                    case BOT_CLASS_WARLOCK:
                        spellId = FLASK_OF_THE_FROST_WYRM;
                        break;
                    case BOT_CLASS_ROGUE:
                    case BOT_CLASS_HUNTER:
                        spellId = FLASK_OF_ENDLESS_RAGE;
                        break;
                    case BOT_CLASS_WARRIOR:
                    case BOT_CLASS_DEATH_KNIGHT:
                    case BOT_CLASS_PALADIN:
                        if (creature->GetBotAI()->HasRole(BOT_ROLE_TANK))
                            spellId = FLASK_OF_STONEBLOOD;
                        else if (creature->GetBotClass() == BOT_CLASS_PALADIN && creature->GetBotAI()->HasRole(BOT_ROLE_HEAL))
                            spellId = FLASK_OF_DISTILLED_WISDOM;
                        else
                            spellId = FLASK_OF_ENDLESS_RAGE;
                        break;
                    case BOT_CLASS_DRUID:
                        if (creature->GetBotAI()->HasRole(BOT_ROLE_HEAL))
                            spellId = FLASK_OF_THE_FROST_WYRM;
                        else if (creature->GetBotAI()->HasRole(BOT_ROLE_TANK))
                            spellId = FLASK_OF_STONEBLOOD;
                        else if (creature->GetBotAI()->HasRole(BOT_ROLE_RANGED) && !creature->GetBotAI()->HasRole(BOT_ROLE_HEAL))
                            spellId = FLASK_OF_THE_FROST_WYRM;
                        else
                            spellId = FLASK_OF_ENDLESS_RAGE;
                        break;
                    case BOT_CLASS_SHAMAN:
                        if (creature->GetBotAI()->HasRole(BOT_ROLE_RANGED))
                            spellId = FLASK_OF_THE_FROST_WYRM;
                        else
                            spellId = FLASK_OF_ENDLESS_RAGE;
                        break;
                    default:
                        break;
                    }

                    if (spellId != 0)
                    {
                        // Apply the new flask aura
                        target->CastSpell(target, spellId, true);
                    }
                }
            }
        }

        void Register() override
        {
            OnEffectHit += SpellEffectFn(spell_bot_flask_wotlk_custom_SpellScript::HandleDummy, EFFECT_0, SPELL_EFFECT_ANY);
        }
    };

    SpellScript* GetSpellScript() const override
    {
        return new spell_bot_flask_wotlk_custom_SpellScript();
    }
};

class spell_remove_exhaustion_debuffs : public SpellScriptLoader
{
public:
    spell_remove_exhaustion_debuffs() : SpellScriptLoader("spell_remove_exhaustion_debuffs") { }

    class spell_remove_exhaustion_debuffs_SpellScript : public SpellScript
    {
        PrepareSpellScript(spell_remove_exhaustion_debuffs_SpellScript);

        void HandleDummy(SpellEffIndex /*effIndex*/)
        {
            if (Unit* caster = GetCaster())
            {
                const uint32 EXHAUSTION_SPELL_ID = 57723;
                const uint32 SATED_SPELL_ID = 57724;
                const float range = 200.0f; // Adjust range as needed

                std::list<Unit*> targets;
                Acore::AnyUnitInObjectRangeCheck check(caster, range);
                Acore::UnitListSearcher<Acore::AnyUnitInObjectRangeCheck> searcher(caster, targets, check);
                Cell::VisitObjects(caster, searcher, range);

                targets.remove_if([caster](Unit* unit) -> bool {
                    return !unit->IsAlive() || !(unit->GetTypeId() == TYPEID_PLAYER || (unit->GetTypeId() == TYPEID_UNIT && static_cast<Creature*>(unit)->IsNPCBot()));
                    });

                for (Unit* target : targets)
                {
                    target->RemoveAura(EXHAUSTION_SPELL_ID);
                    target->RemoveAura(SATED_SPELL_ID);
                }
            }
        }

        void Register() override
        {
            OnEffectHitTarget += SpellEffectFn(spell_remove_exhaustion_debuffs_SpellScript::HandleDummy, EFFECT_0, SPELL_EFFECT_DUMMY);
        }
    };

    SpellScript* GetSpellScript() const override
    {
        return new spell_remove_exhaustion_debuffs_SpellScript();
    }
};

namespace
{
    static constexpr uint32 SMOKE_FLARE_VISUAL_ID = 300321; // instant ground visual

    // Treat a VMAP miss as "deep void"
    inline bool IsInvalidVMapZ(float z) { return z < -5000.0f; }

    // Tri-ray VMAP probe around a reference height (prevZ) to pick the correct floor.
    // Mirrors the approach used by Spell.cpp for jumps/leaps to resolve WMO floors:
    // - ray from prevZ + maxZ
    // - ray from prevZ
    // - ray from prevZ - maxZ/2
    // Choose the result minimizing 3D distance to the reference point.
    inline float ResolveHeightTriRay(Map* map, uint32 phaseMask, float x, float y, float prevZ, float maxTravelDistZ = 6.0f)
    {
        if (!map)
            return prevZ;

        // Probe heights with a bounded VMAP search distance (same constant as used by core code paths)
        float z1 = map->GetHeight(phaseMask, x, y, prevZ + maxTravelDistZ, /*useVmaps=*/true, /*searchDist=*/25.0f);
        float z2 = map->GetHeight(phaseMask, x, y, prevZ,                 /*useVmaps=*/true, /*searchDist=*/25.0f);
        float z3 = map->GetHeight(phaseMask, x, y, prevZ - maxTravelDistZ / 2.0f, /*useVmaps=*/true, /*searchDist=*/25.0f);

        bool v1 = !IsInvalidVMapZ(z1);
        bool v2 = !IsInvalidVMapZ(z2);
        bool v3 = !IsInvalidVMapZ(z3);

        // If all failed, keep previous Z (don’t drop to terrain void)
        if (!v1 && !v2 && !v3)
            return prevZ;

        auto dist3D = [&](float zr) -> float
            {
                // XY distance is zero in our probe; include Z delta to match Spell.cpp selection logic
                float dz = zr - prevZ;
                return std::sqrt(dz * dz);
            };

        // Pick the smallest |dz| among valid samples
        float bestZ = prevZ;
        float bestD = std::numeric_limits<float>::max();

        if (v1) { float d = dist3D(z1); if (d < bestD) { bestD = d; bestZ = z1; } }
        if (v2) { float d = dist3D(z2); if (d < bestD) { bestD = d; bestZ = z2; } }
        if (v3) { float d = dist3D(z3); if (d < bestD) { bestD = d; bestZ = z3; } }

        return bestZ;
    }

    inline Unit* GetPlayerSelectedUnit(Player* player)
    {
        if (!player)
            return nullptr;

        ObjectGuid selGuid = player->GetTarget();
        if (!selGuid)
            return nullptr;

        return ObjectAccessor::GetUnit(*player, selGuid);
    }

    inline bool IsGroupNpcBotOf(Player* player, Unit* unit)
    {
        if (!player || !unit)
            return false;

        Creature* c = unit->ToCreature();
        if (!c || !c->IsNPCBot())
            return false;

        for (Unit* member : BotMgr::GetAllGroupMembers(player))
            if (member && member->GetGUID() == unit->GetGUID())
                return true;

        return false;
    }

    // Safety: snap target Z to allowed surface for THIS bot before movement command
    inline void SafeMoveOneBotTo(Creature* bot, Position const& dest)
    {
        if (!bot || !bot->IsAlive())
            return;

        float x = dest.GetPositionX();
        float y = dest.GetPositionY();
        float z = dest.GetPositionZ();

        // Adjust 'z' to nearest allowed ground/water surface under VMAPs.
        bot->UpdateAllowedPositionZ(x, y, z);

        Position finalPos;
        finalPos.Relocate(x, y, z, dest.GetOrientation());

        if (bot_ai* ai = bot->GetBotAI())
            ai->MoveToSendPosition(finalPos);
    }

    inline void SafeMoveAllGroupBotsTo(Player* player, Position const& dest)
    {
        if (!player)
            return;

        Map* playerMap = player->GetMap();

        for (Unit* member : BotMgr::GetAllGroupMembers(player))
        {
            if (!member || !member->IsInWorld() || !member->IsAlive())
                continue;

            if (member->FindMap() != playerMap) // cross-map/phase safety
                continue;

            Creature* c = member->ToCreature();
            if (!c || !c->IsNPCBot())
                continue;

            SafeMoveOneBotTo(c, dest);
        }
    }

    // Helper: fire the instant ground visual 300321 (no travel time)
    inline void FireVisual(Player* player, Position const& pos)
    {
        if (!player)
            return;
        player->CastSpell(pos.GetPositionX(), pos.GetPositionY(), pos.GetPositionZ(), SMOKE_FLARE_VISUAL_ID, false);
    }

    // Shared implementation: extracts destination, resolves height using tri-ray,
    // fires visual, and issues movement.
    inline void DoSmokeFlareMoveFrom(SpellScript* self)
    {
        Unit* caster = self->GetCaster();
        if (!caster || caster->GetTypeId() != TYPEID_PLAYER)
            return;

        Player* playerCaster = caster->ToPlayer();

        // 1) Pull the raw click destination from spell targets
        float x, y, z;
        if (auto loc = self->GetExplTargetDest())
        {
            x = loc->GetPositionX();
            y = loc->GetPositionY();
            z = loc->GetPositionZ();
        }
        else if (GameObject* go = self->GetHitGObj())
        {
            x = go->GetPositionX(); y = go->GetPositionY(); z = go->GetPositionZ();
        }
        else if (Unit* hu = self->GetHitUnit())
        {
            x = hu->GetPositionX(); y = hu->GetPositionY(); z = hu->GetPositionZ();
        }
        else
        {
            x = playerCaster->GetPositionX();
            y = playerCaster->GetPositionY();
            z = playerCaster->GetPositionZ();
        }

        // 2) Resolve Z against WMOs using tri-ray around the PLAYER’s current Z.
        float prevZ = playerCaster->GetPositionZ();
        z = ResolveHeightTriRay(playerCaster->GetMap(), playerCaster->GetPhaseMask(), x, y, prevZ /*refZ*/);

        Position finalPos;
        finalPos.Relocate(x, y, z);

        // 3) Visual FX
        FireVisual(playerCaster, finalPos);

        // 4) Prefer selected NPCBot override
        if (Unit* selected = GetPlayerSelectedUnit(playerCaster))
        {
            if (IsGroupNpcBotOf(playerCaster, selected))
            {
                if (Creature* bot = selected->ToCreature())
                {
                    LOG_DEBUG("npcbots.smokeflare",
                        "SmokeFlare: moving SELECTED bot [{}] to ({:.2f},{:.2f},{:.2f})",
                        bot->GetGUID().ToString().c_str(),
                        finalPos.GetPositionX(), finalPos.GetPositionY(), finalPos.GetPositionZ());

                    SafeMoveOneBotTo(bot, finalPos);
                    return;
                }
            }
        }

        LOG_DEBUG("npcbots.smokeflare",
            "SmokeFlare: moving ALL group bots to ({:.2f},{:.2f},{:.2f})",
            finalPos.GetPositionX(), finalPos.GetPositionY(), finalPos.GetPositionZ());

        SafeMoveAllGroupBotsTo(playerCaster, finalPos);
    }
}

// ============================================================================
// Smoke flare: move bots at LAUNCH only (impact stage removed).
// ============================================================================
class spell_npc_bot_smoke_flare : public SpellScriptLoader
{
public:
    spell_npc_bot_smoke_flare() : SpellScriptLoader("spell_npc_bot_smoke_flare") {}

    class spell_npc_bot_smoke_flare_SpellScript : public SpellScript
    {
        PrepareSpellScript(spell_npc_bot_smoke_flare_SpellScript);

        bool Validate(SpellInfo const* /*sp*/) override
        {
            // We only use the visual ID for sanity (optional).
            // Binding to SMOKE_FLARE_SPELL_ID happens via DB (spell_script_names).
            return true;
        }

        void HandleLaunch(SpellEffIndex /*effIndex*/)
        {
            // Earliest stable destination; single source of truth for movement.
            DoSmokeFlareMoveFrom(this);
        }

        void Register() override
        {
            OnEffectLaunch += SpellEffectFn(spell_npc_bot_smoke_flare_SpellScript::HandleLaunch, EFFECT_0, SPELL_EFFECT_ANY);
            // NOTE: OnEffectHit intentionally NOT registered to prevent double movement on projectile impact.
        }
    };

    SpellScript* GetSpellScript() const override
    {
        return new spell_npc_bot_smoke_flare_SpellScript();
    }
};

void AddSC_spread_command()
{
    new spread_command();
    new stack_command();
    new ThaddiusCommand();
    new pull_command();
   //new spell_bot_flask_custom();
   // new spell_bot_flask_wotlk_custom();
    //new spell_bot_flask_tbc_custom();
    //new spell_unified_might();
    // new spell_remove_exhaustion_debuffs();
    new spell_npc_bot_smoke_flare();
}
