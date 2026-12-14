/*
 * This file is part of the AzerothCore Project. See AUTHORS file for Copyright information
 *
 * This program is free software; you can redistribute it and/or modify it
 * under the terms of the GNU General Public License as published by the
 * Free Software Foundation; either version 2 of the License, or (at your
 * option) any later version.
 */

#include "Config.h"
#include "InstanceScript.h"
#include "InstanceMapScript.h"
#include "Map.h"
#include "Player.h"
#include "ScriptMgr.h"

#include <cmath>

namespace
{
    constexpr uint32 HallOfThanesMap = 903;
    constexpr float DefaultVoidDeathZ = -80.0f;
}

class instance_hall_of_thanes : public InstanceMapScript
{
public:
    instance_hall_of_thanes() : InstanceMapScript("instance_hall_of_thanes", HallOfThanesMap) { }

    struct instance_hall_of_thanes_InstanceMapScript : public InstanceScript
    {
        explicit instance_hall_of_thanes_InstanceMapScript(InstanceMap* map) : InstanceScript(map)
        {
            SetHeaders("HT");
            // Encounter state is added when the dungeon's encounters are authored.
            SetBossNumber(0);
            voidDeathEnabled = sConfigMgr->GetOption<bool>("HallOfThanes.VoidDeath.Enable", true);
            voidDeathZ = sConfigMgr->GetOption<float>("HallOfThanes.VoidDeath.Z", DefaultVoidDeathZ);
            if (!std::isfinite(voidDeathZ))
                voidDeathZ = DefaultVoidDeathZ;
        }

        void Update(uint32 /*diff*/) override
        {
            if (!voidDeathEnabled)
                return;

            for (MapReference const& reference : instance->GetPlayers())
                if (Player* player = reference.GetSource(); player && player->IsAlive() && !player->IsGameMaster()
                    && player->GetPositionZ() < voidDeathZ)
                    player->KillSelf();
        }

        bool voidDeathEnabled = true;
        float voidDeathZ = DefaultVoidDeathZ;
    };

    InstanceScript* GetInstanceScript(InstanceMap* map) const override
    {
        return new instance_hall_of_thanes_InstanceMapScript(map);
    }
};

void AddSC_instance_hall_of_thanes()
{
    new instance_hall_of_thanes();
}
