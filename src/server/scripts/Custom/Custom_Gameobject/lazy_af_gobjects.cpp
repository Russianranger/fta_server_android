/*
 * Custom GameObject Scripts: Astral Indexes
 *
 * When clicked, teleport the player to their respective Outland locations.
 */

#include "GameObject.h"
#include "Player.h"
#include "ScriptMgr.h"

class custom_astral_index_of_shattrath : public GameObjectScript
{
public:
    custom_astral_index_of_shattrath() : GameObjectScript("custom_astral_index_of_shattrath") {}

    bool OnGossipHello(Player* player, GameObject* /*go*/) override
    {
        if (!player)
            return true;

        player->TeleportTo(530, -1873.53f, 5431.50f, 79.14f, 0.0f);
        return true;
    }
};

class custom_astral_index_of_hellfire : public GameObjectScript
{
public:
    custom_astral_index_of_hellfire() : GameObjectScript("custom_astral_index_of_hellfire") {}

    bool OnGossipHello(Player* player, GameObject* /*go*/) override
    {
        if (!player)
            return true;

        player->TeleportTo(530, -308.07f, 3070.27f, -3.46f, 0.0f);
        return true;
    }
};

class custom_astral_mug_of_netherstorm : public GameObjectScript
{
public:
    custom_astral_mug_of_netherstorm() : GameObjectScript("custom_astral_mug_of_netherstorm") {}

    bool OnGossipHello(Player* player, GameObject* /*go*/) override
    {
        if (!player)
            return true;

        player->TeleportTo(530, 3043.33f, 3681.33f, 143.04f, 0.0f);
        return true;
    }
};

class custom_astral_cheese_of_shadowmoon_valley : public GameObjectScript
{
public:
    custom_astral_cheese_of_shadowmoon_valley() : GameObjectScript("custom_astral_cheese_of_shadowmoon_valley") {}

    bool OnGossipHello(Player* player, GameObject* /*go*/) override
    {
        if (!player)
            return true;

        if (player->GetTeamId() == TEAM_HORDE)
            player->TeleportTo(530, -3055.49f, 2533.69f, 62.52f, 0.0f);
        else
            player->TeleportTo(530, 4046.06f, 2172.46f, 110.72f, 0.0f);

        return true;
    }
};

namespace
{
    enum CustomMiningDepositSpells : uint32
    {
        SPELL_FEL_IRON_DEPOSIT_BUFF = 502648,
        SPELL_ADAMANTITE_DEPOSIT_BUFF = 502649,
        SPELL_KHORIUM_DEPOSIT_BUFF = 502650
    };

    void CastMiningDepositBuffOnLoot(GameObject* go, uint32 state, Unit* unit, uint32 spellId)
    {
        if (!go)
            return;

        // GO_JUST_DEACTIVATED is usually too late.
        // GO_ACTIVATED fires when the chest-like mining node is opened/looted.
        if (state != GO_ACTIVATED)
            return;

        Player* player = unit ? unit->ToPlayer() : nullptr;
        if (!player || !player->IsInWorld())
            return;

        player->CastSpell(player, spellId, true);
    }
}

class go_custom_fel_iron_deposit : public GameObjectScript
{
public:
    go_custom_fel_iron_deposit() : GameObjectScript("go_custom_fel_iron_deposit") {}

    void OnLootStateChanged(GameObject* go, uint32 state, Unit* unit) override
    {
        CastMiningDepositBuffOnLoot(go, state, unit, SPELL_FEL_IRON_DEPOSIT_BUFF);
    }
};

class go_custom_adamantite_deposit : public GameObjectScript
{
public:
    go_custom_adamantite_deposit() : GameObjectScript("go_custom_adamantite_deposit") {}

    void OnLootStateChanged(GameObject* go, uint32 state, Unit* unit) override
    {
        CastMiningDepositBuffOnLoot(go, state, unit, SPELL_ADAMANTITE_DEPOSIT_BUFF);
    }
};

class go_custom_khorium_deposit : public GameObjectScript
{
public:
    go_custom_khorium_deposit() : GameObjectScript("go_custom_khorium_deposit") {}

    void OnLootStateChanged(GameObject* go, uint32 state, Unit* unit) override
    {
        CastMiningDepositBuffOnLoot(go, state, unit, SPELL_KHORIUM_DEPOSIT_BUFF);
    }
};


void AddSC_custom_lazy_af_gobjects()
{
    new custom_astral_index_of_shattrath();
    new custom_astral_index_of_hellfire();
    new custom_astral_mug_of_netherstorm();
    new custom_astral_cheese_of_shadowmoon_valley();
    new go_custom_fel_iron_deposit();
    new go_custom_adamantite_deposit();
    new go_custom_khorium_deposit();
}
