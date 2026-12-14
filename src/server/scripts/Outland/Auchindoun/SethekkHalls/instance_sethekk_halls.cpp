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

#include "Config.h"
#include "Creature.h"
#include "InstanceMapScript.h"
#include "InstanceScript.h"
#include "Map.h"
#include "Player.h"
#include "sethekk_halls.h"

#include <unordered_set>

namespace
{
    constexpr uint32 AnzuSummonEventId = 14797;
    constexpr char const* CONFIG_ANZU_ALWAYS_VISIBLE = "SethekkHalls.Anzu.AlwaysVisible";

    constexpr uint32 SETHEKK_STASIS_AURA = 300334;
    constexpr uint32 SETHEKK_STASIS_UPDATE_INTERVAL_MS = 2 * IN_MILLISECONDS;
    constexpr uint32 SETHEKK_STASIS_REFRESH_INTERVAL_MS = 10 * IN_MILLISECONDS;
    constexpr float SETHEKK_STASIS_MAX_HEIGHT_ABOVE_PLAYER = 2.5f;

    Position const AnzuSummonPosition = { -88.02f, 288.18f, 75.2f, 6.0f };

    bool IsSethekkStasisCreature(Creature const* creature)
    {
        if (!creature || !creature->GetSpawnId() || creature->IsNPCBotOrPet() || creature->IsPet() ||
            creature->IsTotem() || creature->IsSummon())
            return false;

        return !creature->IsTrigger() && !creature->IsCritter() &&
            creature->GetCreatureType() != CREATURE_TYPE_NON_COMBAT_PET;
    }
}

DoorData const doorData[] =
{
    { GO_IKISS_DOOR, DATA_IKISS, DOOR_TYPE_PASSAGE },
    { 0,                      0, DOOR_TYPE_ROOM    }  // END
};

ObjectData const gameObjectData[] =
{
    { GO_THE_TALON_KINGS_COFFER, DATA_GO_TALON_KING_COFFER },
    { 0,                         0                         }
};

ObjectData const creatureData[] =
{
    { NPC_VOICE_OF_THE_RAVEN_GOD, DATA_VOICE_OF_THE_RAVEN_GOD },
    { NPC_ANZU,                   DATA_ANZU_CREATURE          },
    { 0,                          0                           }
};

class instance_sethekk_halls : public InstanceMapScript
{
public:
    instance_sethekk_halls() : InstanceMapScript("instance_sethekk_halls", MAP_AUCHINDOUN_SETHEKK_HALLS) { }

    InstanceScript* GetInstanceScript(InstanceMap* map) const override
    {
        return new instance_sethekk_halls_InstanceMapScript(map);
    }

    struct instance_sethekk_halls_InstanceMapScript : public InstanceScript
    {
        instance_sethekk_halls_InstanceMapScript(Map* map) : InstanceScript(map)
        {
            SetHeaders(DataHeaders);
            SetBossNumber(EncounterCount);
            LoadDoorData(doorData);
            LoadObjectData(creatureData, gameObjectData);
            _stasisUpdateTimer = SETHEKK_STASIS_UPDATE_INTERVAL_MS;
            _stasisRefreshTimer = SETHEKK_STASIS_REFRESH_INTERVAL_MS;
        }

        void OnCreatureCreate(Creature* creature) override
        {
            InstanceScript::OnCreatureCreate(creature);

            if (!IsSethekkStasisCreature(creature))
                return;

            ObjectGuid::LowType const spawnId = creature->GetSpawnId();
            if (_awakenedCreatureSpawnIds.find(spawnId) != _awakenedCreatureSpawnIds.end())
            {
                creature->RemoveAurasDueToSpell(SETHEKK_STASIS_AURA);
                return;
            }

            if (creature->IsAlive() && HasPlayerInWakeLineOfSight(creature))
            {
                creature->RemoveAurasDueToSpell(SETHEKK_STASIS_AURA);
                _awakenedCreatureSpawnIds.insert(spawnId);
                return;
            }

            _stasisCreatureGuids.insert(creature->GetGUID());
            if (creature->IsAlive() && !creature->HasAura(SETHEKK_STASIS_AURA))
                creature->CastSpell(creature, SETHEKK_STASIS_AURA, true);
        }

        void OnCreatureRemove(Creature* creature) override
        {
            if (creature)
                _stasisCreatureGuids.erase(creature->GetGUID());

            InstanceScript::OnCreatureRemove(creature);
        }

        void OnPlayerEnter(Player* /*player*/) override
        {
            if (sConfigMgr->GetOption<bool>(CONFIG_ANZU_ALWAYS_VISIBLE, false))
            {
                TrySummonAnzu();
            }
        }

        void ProcessEvent(WorldObject* /*obj*/, uint32 eventId) override
        {
            if (eventId == AnzuSummonEventId)
            {
                TrySummonAnzu();
            }
        }

        void Update(uint32 diff) override
        {
            InstanceScript::Update(diff);

            if (_stasisRefreshTimer > diff)
                _stasisRefreshTimer -= diff;
            else
                _stasisRefreshTimer = 0;

            if (_stasisUpdateTimer > diff)
            {
                _stasisUpdateTimer -= diff;
                return;
            }

            _stasisUpdateTimer = SETHEKK_STASIS_UPDATE_INTERVAL_MS;
            bool const refreshStasis = _stasisRefreshTimer == 0;
            UpdateCreatureStasis(refreshStasis);
            if (refreshStasis)
                _stasisRefreshTimer = SETHEKK_STASIS_REFRESH_INTERVAL_MS;
        }

    private:
        bool HasPlayerInWakeLineOfSight(Creature const* creature) const
        {
            float const visibilityRange = instance->GetVisibilityRange();
            Map::PlayerList const& players = instance->GetPlayers();
            for (Map::PlayerList::const_iterator itr = players.begin(); itr != players.end(); ++itr)
            {
                Player const* player = itr->GetSource();
                if (!player || !player->IsInWorld() || !player->IsAlive() || player->IsBeingTeleported() ||
                    player->FindMap() != instance)
                    continue;

                // Do not wake mobs on a floor or ledge at least 2.5 units
                // above this player, even when the VMAP ray reports line of sight.
                if (creature->GetPositionZ() - player->GetPositionZ() >= SETHEKK_STASIS_MAX_HEIGHT_ABOVE_PLAYER)
                    continue;

                if (!player->IsWithinDistInMap(creature, visibilityRange))
                    continue;

                if (player->IsWithinLOSInMap(creature))
                    return true;
            }

            return false;
        }

        void UpdateCreatureStasis(bool refreshStasis)
        {
            for (auto itr = _stasisCreatureGuids.begin(); itr != _stasisCreatureGuids.end();)
            {
                ObjectGuid const guid = *itr;
                Creature* creature = instance->GetCreature(guid);
                if (!creature || !creature->IsInWorld())
                {
                    ++itr;
                    continue;
                }

                if (!IsSethekkStasisCreature(creature))
                {
                    creature->RemoveAurasDueToSpell(SETHEKK_STASIS_AURA);
                    if (creature->GetSpawnId())
                        _awakenedCreatureSpawnIds.insert(creature->GetSpawnId());
                    itr = _stasisCreatureGuids.erase(itr);
                    continue;
                }

                if (!creature->IsAlive())
                {
                    ++itr;
                    continue;
                }

                if (HasPlayerInWakeLineOfSight(creature))
                {
                    creature->RemoveAurasDueToSpell(SETHEKK_STASIS_AURA);
                    _awakenedCreatureSpawnIds.insert(creature->GetSpawnId());
                    itr = _stasisCreatureGuids.erase(itr);
                    continue;
                }

                // Missing auras are restored on the two-second visibility tick;
                // the normal ten-second refresh keeps the finite aura continuous
                // without recasting it on every pending creature every tick.
                if (refreshStasis || !creature->HasAura(SETHEKK_STASIS_AURA))
                    creature->CastSpell(creature, SETHEKK_STASIS_AURA, true);
                ++itr;
            }
        }

        void TrySummonAnzu()
        {
            if (GetBossState(DATA_ANZU) == DONE)
            {
                return;
            }

            if (GetCreature(DATA_VOICE_OF_THE_RAVEN_GOD) || GetCreature(DATA_ANZU_CREATURE))
            {
                return;
            }

            instance->SummonCreature(NPC_VOICE_OF_THE_RAVEN_GOD, AnzuSummonPosition);
        }

        uint32 _stasisUpdateTimer;
        uint32 _stasisRefreshTimer;
        std::unordered_set<ObjectGuid> _stasisCreatureGuids;
        std::unordered_set<ObjectGuid::LowType> _awakenedCreatureSpawnIds;
    };
};

void AddSC_instance_sethekk_halls()
{
    new instance_sethekk_halls();
}
