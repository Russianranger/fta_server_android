/*
 * This file is part of the AzerothCore Project. See AUTHORS file for Copyright information
 *
 * This program is free software; you can redistribute it and/or modify
 * it under the terms of the GNU General Public License as published by
 * the Free Software Foundation; either version 2 of the License, or
 * (at your option) any later version.
 *
 * This program is distributed in the hope that it will be useful,
 * but WITHOUT ANY WARRANTY; without even the implied warranty of
 * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
 * GNU General Public License for more details.
 *
 * You should have received a copy of the GNU General Public License
 * along with this program. If not, see <http://www.gnu.org/licenses/>.
 */

#ifndef SUNWELL_PLATEAU_BOT_HELPERS_H
#define SUNWELL_PLATEAU_BOT_HELPERS_H

#include "bot_ai.h"
#include "Creature.h"
#include "Group.h"
#include "Player.h"
#include "SpellAuras.h"
#include "SpellMgr.h"
#include "Unit.h"

namespace SunwellPlateau::NpcBots
{
inline bool IsOwnedNpcBot(Unit const* unit)
{
    Creature const* creature = unit ? unit->ToCreature() : nullptr;
    return creature && creature->IsNPCBot() && !creature->IsTempBot() && !creature->IsFreeBot() && creature->GetBotAI();
}

inline bool IsAliveOwnedNpcBot(Unit const* unit)
{
    return unit && unit->IsAlive() && unit->IsInWorld() && IsOwnedNpcBot(unit);
}

inline bool IsPlayerOrOwnedNpcBot(Unit const* unit, bool requireAliveInWorld = false, bool excludeGameMasters = false)
{
    if (!unit)
        return false;

    if (requireAliveInWorld && (!unit->IsAlive() || !unit->IsInWorld()))
        return false;

    if (Player const* player = unit->ToPlayer())
        return !excludeGameMasters || !player->IsGameMaster();

    return IsOwnedNpcBot(unit);
}

inline Player* GetOwnerPlayer(Unit* unit)
{
    if (!unit)
        return nullptr;

    if (Player* player = unit->ToPlayer())
        return player;

    Creature* creature = unit->ToCreature();
    return creature && creature->IsNPCBot() ? creature->GetBotOwner() : nullptr;
}

inline Group* GetGroup(Unit* unit)
{
    if (!unit)
        return nullptr;

    if (Player* player = unit->ToPlayer())
        return player->GetGroup();

    Creature* creature = unit->ToCreature();
    return creature && creature->IsNPCBot() ? creature->GetBotGroup() : nullptr;
}

inline bool HasFlaskAura(Unit const* unit)
{
    if (!unit)
        return false;

    for (Unit::AuraApplicationMap::value_type const& pair : unit->GetAppliedAuras())
    {
        Aura const* aura = pair.second ? pair.second->GetBase() : nullptr;
        if (!aura)
            continue;

        uint32 const spellId = aura->GetId();
        if (sSpellMgr->IsSpellMemberOfSpellGroup(spellId, SPELL_GROUP_ELIXIR_BATTLE) &&
            sSpellMgr->IsSpellMemberOfSpellGroup(spellId, SPELL_GROUP_ELIXIR_GUARDIAN))
            return true;
    }

    return false;
}

inline void CastKnownSelfSpell(Creature* bot, uint32 spellId)
{
    if (bot && sSpellMgr->GetSpellInfo(spellId))
        bot->CastSpell(bot, spellId, true);
}

inline bool IsNpcBotTank(Unit const* unit)
{
    Creature const* creature = unit ? unit->ToCreature() : nullptr;
    bot_ai const* ai = creature && creature->IsNPCBot() ? creature->GetBotAI() : nullptr;
    return ai && (ai->IsTank(creature) || ai->IsOffTank(creature) || ai->HasRole(BOT_ROLE_TANK | BOT_ROLE_TANK_OFF));
}

inline bool IsMarkedPlayerTank(Unit const* unit, bool includeMainAssist = true)
{
    Player const* player = unit ? unit->ToPlayer() : nullptr;
    Group const* group = player ? player->GetGroup() : nullptr;
    if (!group)
        return false;

    uint8 const flags = includeMainAssist ? (MEMBER_FLAG_MAINTANK | MEMBER_FLAG_MAINASSIST) : MEMBER_FLAG_MAINTANK;
    for (auto const& slot : group->GetMemberSlots())
        if (slot.guid == player->GetGUID())
            return (slot.flags & flags) != 0;

    return false;
}

inline bool IsCurrentOrRecentTankTarget(Creature const* source, Unit const* unit)
{
    if (!source || !unit)
        return false;

    Creature* mutableSource = const_cast<Creature*>(source);
    return mutableSource->GetVictim() == unit ||
        mutableSource->GetThreatMgr().GetCurrentVictim() == unit ||
        mutableSource->GetThreatMgr().GetLastVictim() == unit;
}
}

#endif // SUNWELL_PLATEAU_BOT_HELPERS_H
