#ifndef MOD_GUILDFUNDS
#define MOD_GUILDFUNDS

#include "ScriptMgr.h"

struct GuildFundsSettings
{
    bool ShowInfo = true;
    uint32 LootMultiplier = 10;
    uint32 QuestMultiplier = 3;
};

GuildFundsSettings& GetGuildFundsSettings();
void SendGuildFundsInformation(Player* player, uint32 money);

class GuildFundsLootScript final : public LootScript
{
public:
    GuildFundsLootScript();
    void OnLootMoney(Player* player, uint32 gold) override;
};

class GuildFundsPlayerScript final : public PlayerScript
{
public:
    GuildFundsPlayerScript();
    void OnPlayerCompleteQuest(Player* player, Quest const* quest) override;
};

class GuildFundsWorldScript final : public WorldScript
{
public:
    GuildFundsWorldScript();
    void OnAfterConfigLoad(bool reload) override;
};

#endif
