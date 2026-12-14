/*
 * This file is part of the WarheadCore Project. See AUTHORS file for Copyright information
 *
 * This program is free software; you can redistribute it and/or modify it
 * under the terms of the GNU General Public License as published by the
 * Free Software Foundation; either version 2 of the License, or (at your
 * option) any later version.
 *
 * This program is distributed in the hope that it will be useful, but WITHOUT
 * ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or FITNESS
 * FOR A PARTICULAR PURPOSE. See the GNU General Public License for more details.
 *
 * You should have received a copy of the GNU General Public License along
 * with this program. If not, see <http://www.gnu.org/licenses/>.
 */

#include "Battleground.h"
#include "Configuration/Config.h"
#include "Player.h"
#include "ScriptMgr.h"

#include <algorithm>
#include <cerrno>
#include <cctype>
#include <cstdlib>
#include <limits>
#include <sstream>
#include <string>
#include <vector>

class BGScript_BattlegroundsReward : public BGScript
{
public:
    BGScript_BattlegroundsReward() : BGScript("BGScript_BattlegroundsReward", {
        ALLBATTLEGROUNDHOOK_ON_BATTLEGROUND_END_REWARD
    }) {}

    void OnBattlegroundEndReward(Battleground* bg, Player* player, TeamId winnerTeamId) override
    {
        TeamId bgTeamId = player->GetBgTeamId();
        bool const isWinner = bgTeamId == winnerTeamId;

        if (sConfigMgr->GetOption<bool>("Battleground.Reward.Enable", true) && !bg->isArena())
        {
            uint32 const fallbackCount = GetConfiguredCount(
                isWinner ? "Battleground.Reward.WinnerTeam.Count" : "Battleground.Reward.LoserTeam.Count",
                isWinner ? 2 : 1);

            switch (player->GetZoneId())
            {
                case 3277: // Warsong Gulch
                    AddBattlegroundRewards(player, isWinner, "WS", fallbackCount, 20558);
                    break;
                case 3358: // Arathi Basin
                    AddBattlegroundRewards(player, isWinner, "AB", fallbackCount, 20559);
                    break;
                case 3820: // Eye of the Storm
                    AddBattlegroundRewards(player, isWinner, "EY", fallbackCount, 29024);
                    break;
                case 4710: // Isle of Conquest
                    AddBattlegroundRewards(player, isWinner, "IC", fallbackCount, 47395);
                    break;
                case 4384: // Strand of the Ancients
                    AddBattlegroundRewards(player, isWinner, "SA", fallbackCount, 42425);
                    break;
                case 2597: // Alterac Valley
                    AddBattlegroundRewards(player, isWinner, "AV", fallbackCount, 20560);
                    break;
                default:
                    break;
            }
        }

        if (sConfigMgr->GetOption<bool>("Arena.Reward.Enable", true) && bg->isArena() && bg->isRated())
        {
            uint32 const fallbackCount = GetConfiguredCount(
                isWinner ? "Arena.Reward.WinnerTeam.Count" : "Arena.Reward.LoserTeam.Count",
                isWinner ? 2 : 1);

            switch (bg->GetArenaType())
            {
                case ARENA_TEAM_2v2:
                    AddArenaRewards(player, isWinner, "2v2", fallbackCount, 29434);
                    break;
                case ARENA_TEAM_3v3:
                    AddArenaRewards(player, isWinner, "3v3", fallbackCount, 29434);
                    break;
                case ARENA_TEAM_5v5:
                    AddArenaRewards(player, isWinner, "5v5", fallbackCount, 29434);
                    break;
                default:
                    break;
            }
        }
    }

private:
    struct RewardItem
    {
        uint32 ItemId = 0;
        uint32 Count = 0;
    };

    static uint32 GetConfiguredCount(std::string const& optionName, uint32 defaultValue)
    {
        int32 const configuredValue = sConfigMgr->GetOption<int32>(optionName, static_cast<int32>(defaultValue));
        return configuredValue > 0 ? static_cast<uint32>(configuredValue) : 0;
    }

    static std::string Trim(std::string value)
    {
        value.erase(value.begin(), std::find_if(value.begin(), value.end(), [](unsigned char c)
        {
            return !std::isspace(c);
        }));

        value.erase(std::find_if(value.rbegin(), value.rend(), [](unsigned char c)
        {
            return !std::isspace(c);
        }).base(), value.end());

        return value;
    }

    static std::string TrimAndUnquote(std::string value)
    {
        value = Trim(value);

        if (value.size() >= 2)
        {
            char const first = value.front();
            char const last = value.back();

            if ((first == '"' && last == '"') || (first == '\'' && last == '\''))
                value = value.substr(1, value.size() - 2);
        }

        return Trim(value);
    }

    static bool TryReadUInt32(std::string const& rawText, uint32& value)
    {
        std::string const text = TrimAndUnquote(rawText);
        if (text.empty() || text.front() == '-')
            return false;

        errno = 0;
        char* end = nullptr;
        unsigned long const result = std::strtoul(text.c_str(), &end, 10);

        if (errno != 0 || end == text.c_str() || *end != '\0' || result > std::numeric_limits<uint32>::max())
            return false;

        value = static_cast<uint32>(result);
        return true;
    }

    static std::vector<RewardItem> ParseRewardList(std::string rewardList, uint32 fallbackCount)
    {
        std::vector<RewardItem> rewards;

        rewardList = TrimAndUnquote(rewardList);
        std::replace(rewardList.begin(), rewardList.end(), ';', ',');

        std::stringstream stream(rewardList);
        std::string token;

        while (std::getline(stream, token, ','))
        {
            token = TrimAndUnquote(token);
            if (token.empty())
                continue;

            std::string itemText = token;
            std::string countText;

            std::size_t const separator = token.find(':');
            if (separator != std::string::npos)
            {
                itemText = token.substr(0, separator);
                countText = token.substr(separator + 1);
            }

            uint32 itemId = 0;
            if (!TryReadUInt32(itemText, itemId) || itemId == 0)
                continue;

            uint32 count = fallbackCount;
            if (!countText.empty() && !TryReadUInt32(countText, count))
                continue;

            if (count == 0)
                continue;

            rewards.push_back({ itemId, count });
        }

        return rewards;
    }

    static void AddConfiguredRewards(Player* player, std::string const& rewardList, uint32 fallbackCount)
    {
        for (RewardItem const& reward : ParseRewardList(rewardList, fallbackCount))
            player->AddItem(reward.ItemId, reward.Count);
    }

    static void AddLegacyReward(Player* player, std::string const& optionName, uint32 defaultItemId, uint32 fallbackCount)
    {
        if (fallbackCount == 0)
            return;

        int32 const configuredItemId = sConfigMgr->GetOption<int32>(optionName, static_cast<int32>(defaultItemId));
        if (configuredItemId <= 0)
            return;

        player->AddItem(static_cast<uint32>(configuredItemId), fallbackCount);
    }

    static void AddBattlegroundRewards(Player* player, bool isWinner, std::string const& battlegroundKey, uint32 fallbackCount, uint32 legacyDefaultItemId)
    {
        std::string const teamKey = isWinner ? "Winner" : "Loser";
        std::string const rewardListKey = "Battleground.Reward." + teamKey + ".Items." + battlegroundKey;
        std::string const rewardList = sConfigMgr->GetOption<std::string>(rewardListKey, "");

        if (!TrimAndUnquote(rewardList).empty())
        {
            AddConfiguredRewards(player, rewardList, fallbackCount);
            return;
        }

        // Backward compatibility for the original one-item config keys.
        AddLegacyReward(player, "Battleground.Reward.ItemID." + battlegroundKey, legacyDefaultItemId, fallbackCount);
    }

    static void AddArenaRewards(Player* player, bool isWinner, std::string const& arenaType, uint32 fallbackCount, uint32 legacyDefaultItemId)
    {
        std::string const teamKey = isWinner ? "Winner" : "Loser";
        std::string const rewardListKey = "Arena.Reward." + teamKey + ".Items." + arenaType;
        std::string const rewardList = sConfigMgr->GetOption<std::string>(rewardListKey, "");

        if (!TrimAndUnquote(rewardList).empty())
        {
            AddConfiguredRewards(player, rewardList, fallbackCount);
            return;
        }

        // Backward compatibility for the original one-item config keys.
        AddLegacyReward(player, "Arena.Reward." + teamKey + ".ItemID." + arenaType, legacyDefaultItemId, fallbackCount);
    }
};

void AddSC_BattlegroundsReward()
{
    new BGScript_BattlegroundsReward();
}
