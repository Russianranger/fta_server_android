#include "Guild.h"
#include "Player.h"
#include "LevelingChallengeMgr.h"

#include "mod_guildfunds.h"

void GuildFundsLootScript::OnLootMoney(Player* player, uint32 gold)
{
    GuildFundsSettings const& settings = GetGuildFundsSettings();
    if (Group* group = player->GetGroup())
    {
        uint32 membersInRange = 0;
        for (GroupReference* groupRef = group->GetFirstMember(); groupRef != nullptr; groupRef = groupRef->next())
        {
            if (Player* member = groupRef->GetSource())
            {
                if (member->IsAtLootRewardDistance(player))
                    membersInRange++;
            }
        }

        if (membersInRange == 0 || settings.LootMultiplier < 1)
            return;

        uint32 money = uint32((uint64(gold) / membersInRange) * settings.LootMultiplier / 100);

        if (money < 1)
            return;

        for (GroupReference* groupRef = group->GetFirstMember(); groupRef != nullptr; groupRef = groupRef->next())
        {
            if (Player* member = groupRef->GetSource())
            {
                if (member->IsAtLootRewardDistance(player))
                {
                    if (Guild* guild = member->GetGuild())
                    {
                        if (money > MAX_MONEY_AMOUNT || !member->HasEnoughMoney(money))
                            continue;
                        uint32 const before = member->GetMoney();
                        guild->HandleMemberDepositMoney(member->GetSession(), money);
                        if (member->GetMoney() >= before)
                            continue;
                        member->ModifyMoney(int32(before - member->GetMoney()), true,
                            LevelingChallenges::MoneySource::Internal);

                        if (settings.ShowInfo)
                            SendGuildFundsInformation(member, money);
                    }
                }
            }
        }
    }
    else
    {
        if (Guild* guild = player->GetGuild())
        {
            uint32 money = uint32(uint64(gold) * settings.LootMultiplier / 100);

            if (money < 1 || settings.LootMultiplier < 1 || money > MAX_MONEY_AMOUNT || !player->HasEnoughMoney(money))
                return;

            uint32 const before = player->GetMoney();
            guild->HandleMemberDepositMoney(player->GetSession(), money);
            if (player->GetMoney() >= before)
                return;
            player->ModifyMoney(int32(before - player->GetMoney()), true, LevelingChallenges::MoneySource::Internal);

            if (settings.ShowInfo)
                SendGuildFundsInformation(player, money);
        }
    }
}
