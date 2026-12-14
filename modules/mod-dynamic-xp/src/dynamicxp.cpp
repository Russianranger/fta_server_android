/*
Credits
Script reworked by Micrah/Milestorme and Poszer (Poszer is the Best)
Module Created by Micrah/Milestorme
Original Script from AshmaneCore https://github.com/conan513 Single Player Project
*/

#include "Chat.h"
#include "Configuration/Config.h"
#include "Player.h"
#include "ScriptMgr.h"
#include "StringFormat.h"

#include <array>
#include <cmath>

namespace
{
    bool dynamicXpEnabled = true;
    std::array<float, 8> dynamicXpRates = {1.0f, 2.0f, 3.0f, 4.0f, 5.0f, 6.0f, 7.0f, 8.0f};

    float GetDynamicXpRate(Player const* player)
    {
        if (!dynamicXpEnabled || player->GetLevel() >= 80)
            return 1.0f;
        return dynamicXpRates[player->GetLevel() / 10];
    }
}

class DynamicXPConfig : public WorldScript
{
public:
    DynamicXPConfig() : WorldScript("DynamicXPConfig") { }

    void OnBeforeConfigLoad(bool /*reload*/) override
    {
        dynamicXpEnabled = sConfigMgr->GetOption<bool>("Dynamic.XP.Rate", true);
        for (uint32 bracket = 0; bracket < dynamicXpRates.size(); ++bracket)
        {
            uint32 const firstLevel = bracket ? bracket * 10 : 1;
            uint32 const lastLevel = bracket * 10 + 9;
            dynamicXpRates[bracket] = sConfigMgr->GetOption<float>(
                Acore::StringFormat("Dynamic.XP.Rate.{}-{}", firstLevel, lastLevel), float(bracket + 1));
        }
    }
};

class spp_dynamic_xp_rate : public PlayerScript
{
public:
    spp_dynamic_xp_rate() : PlayerScript("spp_dynamic_xp_rate", {
        PLAYERHOOK_ON_LOGIN,
        PLAYERHOOK_ON_GIVE_EXP,
        PLAYERHOOK_ON_APPLY_XP_RATE
    }) { };

    void OnPlayerLogin(Player* player) override
    {
        if (sConfigMgr->GetOption<bool>("Dynamic.XP.Rate.Announce", true))
            ChatHandler(player->GetSession()).SendSysMessage("This server is running the |cff4CFF00Level Dynamic XP |rmodule.");
    }

    void OnPlayerGiveXP(Player* player, uint32& amount, Unit* /*victim*/, uint8 /*xpSource*/) override
    {
        ApplyRate(player, amount);
    }

    void OnPlayerApplyXPRate(Player* player, uint32& amount) override
    {
        ApplyRate(player, amount);
    }

private:
    static void ApplyRate(Player* player, uint32& amount)
    {
        float const rate = GetDynamicXpRate(player);
        if (rate != 1.0f)
            amount = static_cast<uint32>(std::round(static_cast<float>(amount) * rate));
    }
};

void AddSC_dynamic_xp_rate()
{
    new DynamicXPConfig();
    new spp_dynamic_xp_rate();
}
