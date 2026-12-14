#include "ScriptMgr.h"
#include "ScriptedCreature.h"
#include "SpellAuraEffects.h"
#include "SpellScript.h"
#include "GameObjectAI.h"
#include "Player.h"
#include "naxxramas.h"
#include "IndividualProgression.h"

class gobject_naxx40_tele : public GameObjectScript
{
public:
    gobject_naxx40_tele() : GameObjectScript("gobject_naxx40_tele") {}

    struct gobject_naxx40_teleAI : GameObjectAI
    {
        explicit gobject_naxx40_teleAI(GameObject* object) : GameObjectAI(object) {}
    };

    GameObjectAI* GetAI(GameObject* object) const override
    {
        return new gobject_naxx40_teleAI(object);
    }

    bool OnGossipHello(Player* player, GameObject* /*go*/) override
    {
        if (!player || !player->IsInWorld())
            return false;

        ChatHandler handler(player->GetSession());
        bool strathSatisfied = !sIndividualProgression->requireNaxxStrath ||
            player->GetQuestStatus(NAXX40_ENTRANCE_FLAG) == QUEST_STATUS_REWARDED ||
            player->GetQuestStatus(NAXX40_ENTRANCE_FLAG) == QUEST_STATUS_COMPLETE ||
            sIndividualProgression->hasPassedProgression(player, PROGRESSION_NAXX40);

        if (!strathSatisfied)
        {
            handler.PSendSysMessage("You need to enter through Stratholme first. (RequireNaxxStrathEntrance is enabled)");
            return false;
        }

        if (!player->IsGameMaster() && !sIndividualProgression->isBotAccount(player) && !sIndividualProgression->isAttuned(player))
        {
            handler.PSendSysMessage("You have not completed the Naxxramas attunement quest.");
            return false;
        }

        Group* group = player->GetGroup();

        if (group)
            group->SetRaidDifficulty(RAID_DIFFICULTY_10MAN_HEROIC);
        else
            player->SetRaidDifficulty(RAID_DIFFICULTY_10MAN_HEROIC);

        player->TeleportTo(533, 3005.51f, -3434.64f, 304.195f, 6.2831f);
        return true;
    }
};

void AddSC_custom_gameobjects_40()
{
    new gobject_naxx40_tele();
}
