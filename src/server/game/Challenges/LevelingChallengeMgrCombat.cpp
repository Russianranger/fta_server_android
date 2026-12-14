/*
 * This file is part of the AzerothCore Project. See AUTHORS file for Copyright information
 * This program is free software; you can redistribute it and/or modify it under the terms of the
 * GNU General Public License as published by the Free Software Foundation; either version 2 of
 * the License, or (at your option) any later version.
 */

#include "LevelingChallengeMgr.h"
#include "Creature.h"
#include "Group.h"
#include "Map.h"
#include "Player.h"
#include "QuestDef.h"
#include "StringFormat.h"
#include "SpellAuras.h"
#include "SpellInfo.h"
#include "SpellMgr.h"
#include "Unit.h"

namespace
{
Player const* ChallengeActor(Unit const* actor)
{
    if (!actor)
        return nullptr;
    if (Player const* player = actor->ToPlayer())
        return player;
    if (Player const* player = actor->GetAffectingPlayer())
        return player;
    return actor->m_movedByPlayer ? actor->m_movedByPlayer->ToPlayer() : nullptr;
}

Player const* SoloActor(Unit const* actor)
{
    if (!actor || actor->IsNPCBotOrPet())
        return nullptr;
    if (Player const* player = actor->ToPlayer())
        return player;
    if (actor->IsPet() || actor->IsTotem())
        return actor->GetAffectingPlayer();
    if (actor->IsGuardian())
        if (SpellInfo const* summon = sSpellMgr->GetSpellInfo(actor->GetUInt32Value(UNIT_CREATED_BY_SPELL)))
            if (summon->SpellFamilyName != SPELLFAMILY_GENERIC)
                return actor->GetAffectingPlayer();
    return nullptr;
}

bool DungeonCreature(Creature const* creature)
{
    return creature && creature->FindMap() && creature->GetMap()->IsDungeon()
        && !creature->GetMap()->IsRaid() && !creature->IsControlledByPlayer() && !creature->IsNPCBotOrPet();
}
}

bool LevelingChallengeMgr::SoloContext(Player const* player) const
{
    if (!player || !player->FindMap() || !player->GetMap()->IsDungeon() || player->GetMap()->IsRaid()
        || player->GetVehicle() || player->HaveBot())
        return false;
    if (Group const* group = player->GetGroup())
        if (group->GetMembersCount() > 1)
            return false; // Offline members and late departures do not create a solo group.
    for (auto const& reference : player->GetMap()->GetPlayers())
        if (Player const* other = reference.GetSource())
            if (other != player)
                return false;
    for (auto const& [spell, application] : player->GetAppliedAuras())
    {
        if (!application->IsPositive())
            continue;
        ObjectGuid const caster = application->GetBase()->GetCasterGUID();
        if (caster.IsPlayer() && caster != player->GetGUID())
            return false; // A helper's pre-pull buffs remain assistance after the helper leaves.
        if (Unit const* source = application->GetBase()->GetCaster())
            if (source != player && SoloActor(source) != player)
                return false;
    }
    return true;
}

bool LevelingChallengeMgr::SoloVictim(Player const* player, Creature const* victim) const
{
    return SoloContext(player) && DungeonCreature(victim) && player->FindMap() == victim->FindMap()
        && !victim->WasLevelingChallengeAssisted()
        && victim->GetLevelingChallengeCombatOwner() == player->GetGUID();
}

void LevelingChallengeMgr::RecordDamage(Unit* attacker, Unit* victim) const
{
    if (!attacker || !victim || attacker == victim)
        return;
    Creature* creature = victim->ToCreature();
    Player const* actor = SoloActor(attacker);
    if (!DungeonCreature(creature))
    {
        // A helper tanking or kiting a dungeon enemy is assistance even without dealing damage.
        creature = attacker->ToCreature();
        actor = SoloActor(victim);
    }
    if (!DungeonCreature(creature))
        return;
    creature->RecordLevelingChallengeActor(actor ? actor->GetGUID() : ObjectGuid::Empty);
    // Once assisted, the encounter stays assisted until its normal evade/respawn reset.
    if (actor && IsActive(actor, LevelingChallenges::Id::Dungeoneer) && actor->GetLevel() >= 17
        && !SoloContext(actor))
        creature->MarkLevelingChallengeAssisted();
}

void LevelingChallengeMgr::RecordSupport(Unit* source, Unit* target) const
{
    if (!source || !target || source == target)
        return;
    Player const* helper = SoloActor(source);
    Player* player = target->ToPlayer();
    if (!player)
        player = const_cast<Player*>(SoloActor(target));
    if (!player || (helper && helper == player)
        || !IsActive(player, LevelingChallenges::Id::Dungeoneer) || player->GetLevel() < 17)
        return;
    if (!player->FindMap() || !player->GetMap()->IsDungeon())
        return;
    for (auto const& [guid, reference] : player->GetCombatManager().GetPvECombatRefs())
        if (Creature* creature = reference->GetOther(player)->ToCreature())
            if (DungeonCreature(creature))
                creature->MarkLevelingChallengeAssisted();
    // Pets can tank the encounter without their owner having a direct combat reference.
    for (Unit* controlled : player->m_Controlled)
        for (auto const& [guid, reference] : controlled->GetCombatManager().GetPvECombatRefs())
            if (Creature* creature = reference->GetOther(controlled)->ToCreature())
                if (DungeonCreature(creature))
                    creature->MarkLevelingChallengeAssisted();
}

void LevelingChallengeMgr::RecordQuestKill(Player* player, uint32 questId, Creature const* victim,
    uint8 objective, uint32 count) const
{
    if (!player || player->GetLevel() < 17 || objective >= QUEST_OBJECTIVES_COUNT
        || !IsActive(player, LevelingChallenges::Id::Dungeoneer))
        return;
    auto& state = player->GetLevelingChallengeState();
    state.dirty = true;
    std::string const prefix = Acore::StringFormat("quest.{}.{}.", uint32(state.campaign), questId);
    if (!SoloVictim(player, victim))
    {
        state.progress[prefix + "invalid"] = 1;
        state.soloQuests.erase(questId);
        return;
    }
    if (!state.progress[prefix + "invalid"])
        state.progress[prefix + std::to_string(objective)] += count;
}

float LevelingChallengeMgr::OutgoingDamageFactor(Unit const* attacker, Unit const* victim) const
{
    Player const* player = ChallengeActor(attacker);
    if (!player)
        return 1.0f;
    float factor = IsActive(player, LevelingChallenges::Id::Adversity) ? 0.6f : 1.0f;
    if (Creature const* creature = victim ? victim->ToCreature() : nullptr)
        if (creature->isElite() || creature->IsDungeonBoss())
            factor *= 1.0f + float(GetBonuses(player).eliteDamage) / 100.0f;
    return factor;
}

float LevelingChallengeMgr::IncomingDamageFactor(Unit const* attacker, Unit const* victim) const
{
    Player const* player = ChallengeActor(victim);
    if (!player)
        return 1.0f;
    float factor = IsActive(player, LevelingChallenges::Id::Adversity) ? 3.0f : 1.0f;
    if (attacker && attacker->IsCreature() && !ChallengeActor(attacker))
        factor *= 1.0f - float(std::min<uint32>(GetBonuses(player).npcReduction, 100)) / 100.0f;
    return factor;
}

float LevelingChallengeMgr::HealingReceivedFactor(Unit const* victim) const
{
    Player const* player = ChallengeActor(victim);
    return player && IsActive(player, LevelingChallenges::Id::Adversity) ? 0.5f : 1.0f;
}
