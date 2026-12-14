#include "ScriptMgr.h"
#include "Player.h"
#include "Log.h"

constexpr uint32 AURA_BLOCK_XP = 300312; 

class no_xp_with_aura_PlayerScript : public PlayerScript
{
public:
    no_xp_with_aura_PlayerScript() : PlayerScript("no_xp_with_aura_PlayerScript") {}

    void OnPlayerGiveXP(Player* player, uint32& amount, Unit* victim, uint8 xpSource)
    {
        if (!player)
            return;

        // Check if the player has the blocking aura
        if (player->HasAura(AURA_BLOCK_XP))
        {
            amount = 0;

            //player->SendDirectMessage("Your experience gain is disabled while this aura is active.");

            //LOG_DEBUG("module", "XP gain blocked for player {} due to aura {}", player->GetName(), AURA_BLOCK_XP);
        }
    }
};

void AddSC_no_xp_with_aura()
{
    new no_xp_with_aura_PlayerScript();
}
