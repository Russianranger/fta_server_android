#include "Chat.h"
#include "Guild.h"
#include "Player.h"
#include "LevelingChallengeMgr.h"

#include "mod_guildfunds.h"

void GuildFundsPlayerScript::OnPlayerCompleteQuest(Player* player, Quest const* quest)
{
    GuildFundsSettings const& settings = GetGuildFundsSettings();
    if (Guild* guild = player->GetGuild())
    {
        if (settings.QuestMultiplier < 1)
            return;

        uint32 playerLevel = player->GetLevel();

        if (quest->GetRewOrReqMoney(playerLevel) < 1)
            return;

        uint32 money = uint32(uint64(quest->GetRewOrReqMoney(playerLevel)) * settings.QuestMultiplier / 100);

        if (money < 1 || money > MAX_MONEY_AMOUNT || !player->HasEnoughMoney(money))
            return;

        uint32 const before = player->GetMoney();
        guild->HandleMemberDepositMoney(player->GetSession(), money);
        if (player->GetMoney() >= before)
            return; // A full guild bank rejected the deposit; no wallet money needs restoring.
        player->ModifyMoney(int32(before - player->GetMoney()), true, LevelingChallenges::MoneySource::Internal);

        if (settings.ShowInfo)
            SendGuildFundsInformation(player, money);
    }
}

void SendGuildFundsInformation(Player* player, uint32 money)
{
    uint32 gold = money / GOLD;
    uint32 silver = (money % GOLD) / SILVER;
    uint32 copper = (money % GOLD) % SILVER;
    std::string info;

    if (money < SILVER)
        info = Acore::StringFormat("{} copper was deposited to the guild bank.", copper);
    else if (money < GOLD)
        info = Acore::StringFormat("{} silver, {} copper was deposited to the guild bank.", silver, copper);
    else
        info = Acore::StringFormat("{} gold, {} silver, {} copper was deposited to the guild bank.", gold, silver, copper);

    ChatHandler(player->GetSession()).SendSysMessage(info);
}
