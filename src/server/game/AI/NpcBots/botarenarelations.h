#ifndef BOTARENARELATIONS_H
#define BOTARENARELATIONS_H

#include "Battleground.h"
#include "Creature.h"
#include "Map.h"
#include "Player.h"
#include "Unit.h"
#include "bpet_ai.h"
#include <optional>

namespace NPCBots
{
// Arena colors are match teams, not racial factions. Resolve pets and charms to
// their current controller, and never infer membership from a faction template.
inline Unit const* GetArenaActor(Unit const* unit)
{
    Unit const* actor = unit->GetCharmerOrOwnerOrSelf();
    if (actor->IsNPCBotPet())
        if (bot_pet_ai* petAI = actor->ToCreature()->GetBotPetAI())
            if (Creature const* owner = petAI->GetPetsOwner())
                actor = owner->GetCharmerOrOwnerOrSelf();
    return actor;
}

inline std::optional<ReputationRank> GetArenaBotReaction(Unit const* source, Unit const* target)
{
    if (!source || !target || !source->IsInWorld() || !target->IsInWorld() ||
        source->GetMap() != target->GetMap() || !source->GetMap()->IsBattleArena())
        return std::nullopt;

    Unit const* sourceActor = GetArenaActor(source);
    Unit const* targetActor = GetArenaActor(target);
    if (!source->IsNPCBotOrPet() && !target->IsNPCBotOrPet() &&
        !sourceActor->IsNPCBot() && !targetActor->IsNPCBot())
        return std::nullopt;

    BattlegroundMap* map = source->GetMap()->ToBattlegroundMap();
    Battleground const* arena = map ? map->GetBG() : nullptr;
    if (!arena || !arena->isArena())
        return std::nullopt;

    auto teamFor = [arena](Unit const* actor)
    {
        if (actor->IsNPCBot())
            return arena->GetBotTeamId(actor->GetGUID());
        if (actor->IsPlayer())
        {
            auto const player = arena->GetPlayers().find(actor->GetGUID());
            if (player != arena->GetPlayers().end())
                return player->second->GetBgTeamId();
        }
        return TEAM_NEUTRAL;
    };
    TeamId sourceTeam = teamFor(sourceActor);
    TeamId targetTeam = teamFor(targetActor);
    if (sourceTeam == TEAM_NEUTRAL || targetTeam == TEAM_NEUTRAL)
        return std::nullopt;

    return sourceTeam == targetTeam ? REP_FRIENDLY : REP_HOSTILE;
}
}

#endif
