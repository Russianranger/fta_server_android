#include "Config.h"

#include "mod_guildfunds.h"

void GuildFundsWorldScript::OnAfterConfigLoad(bool /*reload*/)
{
    GuildFundsSettings& settings = GetGuildFundsSettings();
    settings.ShowInfo = sConfigMgr->GetOption<bool>("GuildFunds.ShowInfo", true);
    settings.LootMultiplier = sConfigMgr->GetOption<uint32>("GuildFunds.Looted", 10);
    settings.QuestMultiplier = sConfigMgr->GetOption<uint32>("GuildFunds.Quests", 3);
}
