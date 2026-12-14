/*
 * mod-daily-dungeon-rewards
 *
 * Builds config-backed reward quest clones for Random Dungeon Finder rewards.
 * The original reward quests stay untouched and remain the fallback/source of
 * daily lockout state, while scripts can choose a cloned reward quest per player.
 */

#include "Config.h"
#include "DatabaseEnv.h"
#include "Define.h"
#include "Log.h"
#include "Player.h"
#include "ScriptMgr.h"

#include <algorithm>
#include <array>
#include <cerrno>
#include <cctype>
#include <cstdlib>
#include <limits>
#include <map>
#include <set>
#include <sstream>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <vector>

namespace DailyDungeonRewards
{
    constexpr char CONFIG_PREFIX[] = "DailyDungeonRewards.";
    constexpr char TIER_PREFIX[] = "DailyDungeonRewards.Tier.";
    constexpr char QUEST_PREFIX[] = "DailyDungeonRewards.Quest.";
    constexpr uint8 MAX_REWARD_ITEMS = 4;
    constexpr uint8 MAX_CHOICE_ITEMS = 6;
    constexpr uint32 MAX_SMALLINT_UNSIGNED = 65535;
    constexpr uint32 DEFAULT_CLONE_BASE_ID = 9000000;
    constexpr uint32 DEFAULT_CLONE_STRIDE = 1000;

    constexpr std::array<uint32, 22> DefaultQuestIds =
    {
        24788, // Daily Heroic Random (1st)
        24789, // Daily Heroic Random (Nth)
        24790, // Daily Normal Random (1st)
        24791, // Daily Normal Random (Nth)
        24881, // Classic Random 5-15 (1st)
        24882, // Classic Random 15-25 (1st)
        24883, // Classic Random 24-34 (1st)
        24884, // Classic Random 35-45 (1st)
        24885, // Classic Random 46-55 (1st)
        24886, // Classic Random 56-60 (1st)
        24887, // Classic Random 60-64 (1st)
        24888, // Classic Random 65-70 (1st)
        24889, // Classic Random 5-15 (Nth)
        24890, // Classic Random 15-25 (Nth)
        24891, // Classic Random 24-34 (Nth)
        24892, // Classic Random 35-45 (Nth)
        24893, // Classic Random 46-55 (Nth)
        24894, // Classic Random 56-60 (Nth)
        24895, // Classic Random 60-64 (Nth)
        24896, // Classic Random 65-70 (Nth)
        24922, // Classic Random Heroic (1st)
        24923  // Burning Crusade Random Heroic (Nth)
    };

    struct RewardItem
    {
        uint32 ItemId = 0;
        uint32 Count = 0;
    };

    struct TierConfig
    {
        uint32 Index = 0;
        std::string Name;
        int32 Priority = 0;
        std::vector<uint32> RequiredAchievements;
        bool MatchAnyAchievement = false;
    };

    struct RewardRule
    {
        uint32 TierIndex = 0;
        std::string TierName;
        int32 Priority = 0;
        std::vector<uint32> RequiredAchievements;
        bool MatchAnyAchievement = false;
        uint32 RewardQuestId = 0;
    };

    std::unordered_map<uint32, std::vector<RewardRule>> RewardRules;

    std::string Trim(std::string value)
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

    std::string TrimAndUnquote(std::string value)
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

    std::string ToLower(std::string value)
    {
        std::transform(value.begin(), value.end(), value.begin(), [](unsigned char c)
        {
            return static_cast<char>(std::tolower(c));
        });

        return value;
    }

    bool TryParseUInt32(std::string const& rawText, uint32& value)
    {
        std::string const text = TrimAndUnquote(rawText);
        if (text.empty() || text.front() == '-')
            return false;

        errno = 0;
        char* end = nullptr;
        unsigned long const parsed = std::strtoul(text.c_str(), &end, 10);

        if (errno != 0 || end == text.c_str() || *end != '\0' || parsed > std::numeric_limits<uint32>::max())
            return false;

        value = static_cast<uint32>(parsed);
        return true;
    }

    bool IsAllowedQuestId(uint32 questId)
    {
        return std::find(DefaultQuestIds.begin(), DefaultQuestIds.end(), questId) != DefaultQuestIds.end();
    }

    bool ConfigKeyExists(std::unordered_set<std::string> const& keys, std::string const& key)
    {
        return keys.find(key) != keys.end();
    }

    bool HasKeyWithPrefix(std::unordered_set<std::string> const& keys, std::string const& prefix)
    {
        return std::any_of(keys.begin(), keys.end(), [&prefix](std::string const& key)
        {
            return key.compare(0, prefix.size(), prefix) == 0;
        });
    }

    std::vector<std::string> SplitList(std::string text)
    {
        std::replace(text.begin(), text.end(), ';', ',');

        std::vector<std::string> tokens;
        std::stringstream stream(text);
        std::string token;

        while (std::getline(stream, token, ','))
            tokens.push_back(TrimAndUnquote(token));

        return tokens;
    }

    std::vector<uint32> ParseUIntList(std::string const& rawText, std::string const& label)
    {
        std::vector<uint32> values;
        std::string text = TrimAndUnquote(rawText);
        if (text.empty() || ToLower(text) == "none")
            return values;

        for (std::string const& rawToken : SplitList(text))
        {
            if (rawToken.empty())
                continue;

            uint32 value = 0;
            if (!TryParseUInt32(rawToken, value) || value == 0)
            {
                LOG_WARN("module", "mod-daily-dungeon-rewards: '{}' contains invalid id '{}' and it was ignored.", label, rawToken);
                continue;
            }

            values.push_back(value);
        }

        return values;
    }

    std::vector<RewardItem> ParseRewardItems(uint32 questId, std::string rewardList, uint8 maxSlots)
    {
        std::vector<RewardItem> rewards;

        rewardList = TrimAndUnquote(rewardList);
        std::string const lower = ToLower(rewardList);
        if (rewardList.empty() || lower == "none" || lower == "clear")
            return rewards;

        for (std::string const& rawToken : SplitList(rewardList))
        {
            if (rawToken.empty())
                continue;

            if (rewards.size() >= maxSlots)
            {
                LOG_WARN("module", "mod-daily-dungeon-rewards: quest {} has more than {} reward item(s); extra token '{}' ignored.",
                    questId, uint32(maxSlots), rawToken);
                continue;
            }

            std::string itemText = rawToken;
            std::string countText;

            std::size_t separator = rawToken.find(':');
            if (separator == std::string::npos)
                separator = rawToken.find('=');
            if (separator == std::string::npos)
                separator = rawToken.find('x');

            if (separator != std::string::npos)
            {
                itemText = rawToken.substr(0, separator);
                countText = rawToken.substr(separator + 1);
            }

            uint32 itemId = 0;
            if (!TryParseUInt32(itemText, itemId) || itemId == 0)
            {
                LOG_WARN("module", "mod-daily-dungeon-rewards: quest {} reward token '{}' has an invalid item id and was ignored.",
                    questId, rawToken);
                continue;
            }

            uint32 count = 1;
            if (!countText.empty() && (!TryParseUInt32(countText, count) || count == 0 || count > MAX_SMALLINT_UNSIGNED))
            {
                LOG_WARN("module", "mod-daily-dungeon-rewards: quest {} reward token '{}' has an invalid count and was ignored.",
                    questId, rawToken);
                continue;
            }

            rewards.push_back({ itemId, count });
        }

        return rewards;
    }

    void AddItemAssignments(std::vector<std::string>& assignments, char const* itemPrefix, char const* countPrefix, std::vector<RewardItem> const& items, uint8 maxSlots)
    {
        for (uint8 i = 0; i < maxSlots; ++i)
        {
            uint32 const itemId = i < items.size() ? items[i].ItemId : 0;
            uint32 const count = i < items.size() ? items[i].Count : 0;

            assignments.push_back(std::string("`") + itemPrefix + std::to_string(i + 1) + "` = " + std::to_string(itemId));
            assignments.push_back(std::string("`") + countPrefix + std::to_string(i + 1) + "` = " + std::to_string(count));
        }
    }

    template <typename T>
    void AddNumericAssignment(std::vector<std::string>& assignments, std::unordered_set<std::string> const& keys, std::string const& key, char const* column, T defaultValue)
    {
        if (!ConfigKeyExists(keys, key))
            return;

        T const value = sConfigMgr->GetOption<T>(key, defaultValue);
        assignments.push_back(std::string("`") + column + "` = " + std::to_string(value));
    }

    std::vector<std::string> BuildRewardAssignments(uint32 questId, std::unordered_set<std::string> const& keys, std::string const& base)
    {
        std::vector<std::string> assignments;

        if (ConfigKeyExists(keys, base + "RewardItems"))
        {
            std::vector<RewardItem> items = ParseRewardItems(questId, sConfigMgr->GetOption<std::string>(base + "RewardItems", "", false), MAX_REWARD_ITEMS);
            AddItemAssignments(assignments, "RewardItem", "RewardAmount", items, MAX_REWARD_ITEMS);
        }

        if (ConfigKeyExists(keys, base + "ChoiceItems"))
        {
            std::vector<RewardItem> items = ParseRewardItems(questId, sConfigMgr->GetOption<std::string>(base + "ChoiceItems", "", false), MAX_CHOICE_ITEMS);
            AddItemAssignments(assignments, "RewardChoiceItemID", "RewardChoiceItemQuantity", items, MAX_CHOICE_ITEMS);
        }

        AddNumericAssignment<int32>(assignments, keys, base + "Money", "RewardMoney", 0);
        AddNumericAssignment<uint32>(assignments, keys, base + "MoneyDifficulty", "RewardMoneyDifficulty", 0);
        AddNumericAssignment<uint32>(assignments, keys, base + "XPDifficulty", "RewardXPDifficulty", 0);
        AddNumericAssignment<int32>(assignments, keys, base + "Honor", "RewardHonor", 0);
        AddNumericAssignment<float>(assignments, keys, base + "KillHonor", "RewardKillHonor", 0.0f);
        AddNumericAssignment<uint32>(assignments, keys, base + "DisplaySpell", "RewardDisplaySpell", 0);
        AddNumericAssignment<int32>(assignments, keys, base + "Spell", "RewardSpell", 0);
        AddNumericAssignment<uint32>(assignments, keys, base + "Talents", "RewardTalents", 0);
        AddNumericAssignment<uint32>(assignments, keys, base + "ArenaPoints", "RewardArenaPoints", 0);

        return assignments;
    }

    std::string JoinAssignments(std::vector<std::string> const& assignments)
    {
        std::string joined;

        for (std::string const& assignment : assignments)
        {
            if (!joined.empty())
                joined += ", ";

            joined += assignment;
        }

        return joined;
    }

    std::string QuoteIdentifier(std::string const& identifier)
    {
        std::string quoted = "`";
        for (char c : identifier)
        {
            if (c == '`')
                quoted += "``";
            else
                quoted += c;
        }

        quoted += "`";
        return quoted;
    }

    std::string JoinQuotedColumns(std::vector<std::string> const& columns)
    {
        std::string joined;

        for (std::string const& column : columns)
        {
            if (!joined.empty())
                joined += ", ";

            joined += QuoteIdentifier(column);
        }

        return joined;
    }

    std::set<uint32> FindConfiguredQuestIds(std::vector<std::string> const& keys)
    {
        std::set<uint32> questIds;
        std::string const prefix = QUEST_PREFIX;

        for (std::string const& key : keys)
        {
            if (key.compare(0, prefix.size(), prefix) != 0)
                continue;

            std::size_t const idStart = prefix.size();
            std::size_t const idEnd = key.find('.', idStart);
            if (idEnd == std::string::npos || idEnd == idStart)
                continue;

            uint32 questId = 0;
            if (TryParseUInt32(key.substr(idStart, idEnd - idStart), questId) && questId)
                questIds.insert(questId);
        }

        return questIds;
    }

    std::set<uint32> FindConfiguredTierIndexes(std::vector<std::string> const& keys)
    {
        std::set<uint32> tierIndexes;
        std::string const prefix = TIER_PREFIX;

        for (std::string const& key : keys)
        {
            if (key.compare(0, prefix.size(), prefix) != 0)
                continue;

            std::size_t const indexStart = prefix.size();
            std::size_t const indexEnd = key.find('.', indexStart);
            if (indexEnd == std::string::npos || indexEnd == indexStart)
                continue;

            uint32 tierIndex = 0;
            if (TryParseUInt32(key.substr(indexStart, indexEnd - indexStart), tierIndex))
                tierIndexes.insert(tierIndex);
        }

        tierIndexes.insert(0);
        return tierIndexes;
    }

    std::vector<TierConfig> LoadTiers(std::vector<std::string> const& keys)
    {
        std::vector<TierConfig> tiers;

        for (uint32 tierIndex : FindConfiguredTierIndexes(keys))
        {
            std::string const base = std::string(TIER_PREFIX) + std::to_string(tierIndex) + ".";
            TierConfig tier;
            tier.Index = tierIndex;
            tier.Name = sConfigMgr->GetOption<std::string>(base + "Name", tierIndex == 0 ? "Original" : ("Tier" + std::to_string(tierIndex)), false);
            tier.Priority = sConfigMgr->GetOption<int32>(base + "Priority", int32(tierIndex));
            tier.RequiredAchievements = ParseUIntList(sConfigMgr->GetOption<std::string>(base + "RequiredAchievements", "", false), base + "RequiredAchievements");

            std::string const matchMode = ToLower(sConfigMgr->GetOption<std::string>(base + "MatchMode", "all", false));
            tier.MatchAnyAchievement = matchMode == "any";

            tiers.push_back(tier);
        }

        std::sort(tiers.begin(), tiers.end(), [](TierConfig const& left, TierConfig const& right)
        {
            if (left.Priority != right.Priority)
                return left.Priority > right.Priority;

            return left.Index > right.Index;
        });

        return tiers;
    }

    bool RowExists(char const* tableName, uint32 id)
    {
        QueryResult result = WorldDatabase.Query("SELECT 1 FROM `{}` WHERE `ID` = {} LIMIT 1", tableName, id);
        return bool(result);
    }

    std::vector<std::string> GetTableColumns(char const* tableName)
    {
        std::vector<std::string> columns;

        QueryResult result = WorldDatabase.Query("SELECT `COLUMN_NAME` FROM `INFORMATION_SCHEMA`.`COLUMNS` WHERE `TABLE_SCHEMA` = DATABASE() AND `TABLE_NAME` = '{}' ORDER BY `ORDINAL_POSITION`", tableName);
        if (!result)
            return columns;

        do
        {
            Field* fields = result->Fetch();
            columns.push_back(fields[0].Get<std::string>());
        }
        while (result->NextRow());

        return columns;
    }

    bool InsertClonedRow(char const* tableName, std::vector<std::string> const& columns, uint32 baseId, uint32 cloneId)
    {
        if (columns.empty())
            return false;

        bool hasIdColumn = false;
        std::string selectColumns;
        for (std::string const& column : columns)
        {
            if (!selectColumns.empty())
                selectColumns += ", ";

            if (column == "ID")
            {
                hasIdColumn = true;
                selectColumns += std::to_string(cloneId);
            }
            else
                selectColumns += QuoteIdentifier(column);
        }

        if (!hasIdColumn)
        {
            LOG_WARN("module", "mod-daily-dungeon-rewards: table {} has no ID column; cannot clone rows from it.", tableName);
            return false;
        }

        WorldDatabase.DirectExecute("INSERT INTO `" + std::string(tableName) + "` (" + JoinQuotedColumns(columns) + ") SELECT " + selectColumns +
            " FROM `" + std::string(tableName) + "` WHERE `ID` = " + std::to_string(baseId));

        return RowExists(tableName, cloneId);
    }

    bool CalculateCloneQuestId(uint32 questId, uint32 tierIndex, uint32 cloneBaseId, uint32 cloneStride, uint32& cloneQuestId)
    {
        if (!cloneStride)
        {
            LOG_WARN("module", "mod-daily-dungeon-rewards: DailyDungeonRewards.CloneQuestStride must be greater than 0.");
            return false;
        }

        if (tierIndex >= cloneStride)
        {
            LOG_WARN("module", "mod-daily-dungeon-rewards: tier {} cannot use clone stride {}; increase DailyDungeonRewards.CloneQuestStride.",
                tierIndex, cloneStride);
            return false;
        }

        uint64 const rawCloneId = uint64(cloneBaseId) + uint64(questId) * uint64(cloneStride) + uint64(tierIndex);
        if (rawCloneId > std::numeric_limits<uint32>::max() || rawCloneId == questId)
        {
            LOG_WARN("module", "mod-daily-dungeon-rewards: clone quest id calculation overflowed for quest {} tier {}.", questId, tierIndex);
            return false;
        }

        cloneQuestId = uint32(rawCloneId);
        return true;
    }

    bool CreateRewardQuestClone(uint32 baseQuestId, uint32 cloneQuestId, std::vector<std::string> const& assignments,
        std::vector<std::string> const& questTemplateColumns, std::vector<std::string> const& questTemplateAddonColumns)
    {
        WorldDatabase.DirectExecute("DELETE FROM `quest_template_addon` WHERE `ID` = {}", cloneQuestId);
        WorldDatabase.DirectExecute("DELETE FROM `quest_template` WHERE `ID` = {}", cloneQuestId);

        if (!InsertClonedRow("quest_template", questTemplateColumns, baseQuestId, cloneQuestId))
        {
            LOG_WARN("module", "mod-daily-dungeon-rewards: failed to clone quest_template row {} to {}.", baseQuestId, cloneQuestId);
            return false;
        }

        if (!questTemplateAddonColumns.empty())
            InsertClonedRow("quest_template_addon", questTemplateAddonColumns, baseQuestId, cloneQuestId);

        if (!assignments.empty())
            WorldDatabase.DirectExecute("UPDATE `quest_template` SET " + JoinAssignments(assignments) + " WHERE `ID` = " + std::to_string(cloneQuestId));

        return true;
    }

    bool AchievementsMatch(Player* player, RewardRule const& rule)
    {
        if (rule.RequiredAchievements.empty())
            return true;

        if (!player)
            return false;

        if (rule.MatchAnyAchievement)
            return std::any_of(rule.RequiredAchievements.begin(), rule.RequiredAchievements.end(), [player](uint32 achievementId)
            {
                return player->HasAchieved(achievementId);
            });

        return std::all_of(rule.RequiredAchievements.begin(), rule.RequiredAchievements.end(), [player](uint32 achievementId)
        {
            return player->HasAchieved(achievementId);
        });
    }

    uint32 SelectRewardQuestId(Player* player, uint32 baseQuestId)
    {
        auto const rulesItr = RewardRules.find(baseQuestId);
        if (rulesItr == RewardRules.end())
            return baseQuestId;

        for (RewardRule const& rule : rulesItr->second)
        {
            if (!AchievementsMatch(player, rule))
                continue;

            return rule.RewardQuestId ? rule.RewardQuestId : baseQuestId;
        }

        return baseQuestId;
    }

    void PrepareConfiguredRewards(bool reload)
    {
        if (!sConfigMgr->GetOption<bool>("DailyDungeonRewards.Enable", false))
        {
            RewardRules.clear();
            return;
        }

        if (sConfigMgr->isDryRun())
        {
            LOG_INFO("module", "mod-daily-dungeon-rewards: dry run active; reward clones were not prepared.");
            return;
        }

        if (reload)
        {
            LOG_WARN("module", "mod-daily-dungeon-rewards: config reload detected. Reward tiers are prepared only at startup so quest and LFG reward caches stay consistent. Restart worldserver after changing enabled rules.");
            return;
        }

        RewardRules.clear();

        std::vector<std::string> keys = sConfigMgr->GetKeysByString(CONFIG_PREFIX);
        std::unordered_set<std::string> keySet(keys.begin(), keys.end());
        std::vector<TierConfig> tiers = LoadTiers(keys);
        std::set<uint32> questIds = FindConfiguredQuestIds(keys);

        std::vector<std::string> questTemplateColumns = GetTableColumns("quest_template");
        if (questTemplateColumns.empty())
        {
            LOG_WARN("module", "mod-daily-dungeon-rewards: could not read quest_template columns; reward tiers are disabled.");
            return;
        }

        std::vector<std::string> questTemplateAddonColumns = GetTableColumns("quest_template_addon");
        uint32 const cloneBaseId = sConfigMgr->GetOption<uint32>("DailyDungeonRewards.CloneQuestBaseId", DEFAULT_CLONE_BASE_ID);
        uint32 const cloneStride = sConfigMgr->GetOption<uint32>("DailyDungeonRewards.CloneQuestStride", DEFAULT_CLONE_STRIDE);
        bool const allowCustomQuestIds = sConfigMgr->GetOption<bool>("DailyDungeonRewards.AllowCustomQuestIds", false);

        uint32 cloned = 0;
        uint32 inherited = 0;

        for (uint32 questId : questIds)
        {
            std::string const questBase = std::string(QUEST_PREFIX) + std::to_string(questId) + ".";

            if (!sConfigMgr->GetOption<bool>(questBase + "Enable", false, false))
                continue;

            if (!allowCustomQuestIds && !IsAllowedQuestId(questId))
            {
                LOG_WARN("module", "mod-daily-dungeon-rewards: quest {} is not in the default random-dungeon reward allow-list. Set DailyDungeonRewards.AllowCustomQuestIds = 1 to configure it.",
                    questId);
                continue;
            }

            if (!RowExists("quest_template", questId))
            {
                LOG_WARN("module", "mod-daily-dungeon-rewards: quest {} does not exist in quest_template; skipping.", questId);
                continue;
            }

            for (TierConfig const& tier : tiers)
            {
                std::string const tierBase = questBase + "Tier." + std::to_string(tier.Index) + ".";
                std::vector<std::string> assignments = BuildRewardAssignments(questId, keySet, tierBase);

                if (tier.Index == 0 && assignments.empty())
                    assignments = BuildRewardAssignments(questId, keySet, questBase);

                bool const inheritOriginal = sConfigMgr->GetOption<bool>(tierBase + "InheritOriginal", false, false);
                bool const hasTierKeys = HasKeyWithPrefix(keySet, tierBase);

                if (assignments.empty() && !inheritOriginal)
                {
                    if (hasTierKeys)
                        LOG_WARN("module", "mod-daily-dungeon-rewards: quest {} tier {} is configured but has no reward fields and does not inherit original rewards; skipping this tier.",
                            questId, tier.Index);
                    continue;
                }

                RewardRule rule;
                rule.TierIndex = tier.Index;
                rule.TierName = tier.Name;
                rule.Priority = tier.Priority;
                rule.RequiredAchievements = tier.RequiredAchievements;
                rule.MatchAnyAchievement = tier.MatchAnyAchievement;

                if (assignments.empty())
                {
                    rule.RewardQuestId = 0;
                    ++inherited;
                }
                else
                {
                    uint32 cloneQuestId = 0;
                    if (!CalculateCloneQuestId(questId, tier.Index, cloneBaseId, cloneStride, cloneQuestId))
                        continue;

                    if (!CreateRewardQuestClone(questId, cloneQuestId, assignments, questTemplateColumns, questTemplateAddonColumns))
                        continue;

                    rule.RewardQuestId = cloneQuestId;
                    ++cloned;
                }

                RewardRules[questId].push_back(rule);
            }
        }

        for (auto& pair : RewardRules)
        {
            std::sort(pair.second.begin(), pair.second.end(), [](RewardRule const& left, RewardRule const& right)
            {
                if (left.Priority != right.Priority)
                    return left.Priority > right.Priority;

                return left.TierIndex > right.TierIndex;
            });
        }

        LOG_INFO("module", "mod-daily-dungeon-rewards: prepared {} cloned reward quest(s) and {} original reward fallback rule(s) for {} base quest(s).",
            cloned, inherited, uint32(RewardRules.size()));
    }

    class DailyDungeonRewardsWorldScript : public WorldScript
    {
    public:
        DailyDungeonRewardsWorldScript() : WorldScript("DailyDungeonRewardsWorldScript", {
            WORLDHOOK_ON_AFTER_CONFIG_LOAD
        }) { }

        void OnAfterConfigLoad(bool reload) override
        {
            PrepareConfiguredRewards(reload);
        }
    };

    class DailyDungeonRewardsPlayerScript : public PlayerScript
    {
    public:
        DailyDungeonRewardsPlayerScript() : PlayerScript("DailyDungeonRewardsPlayerScript", {
            PLAYERHOOK_ON_SELECT_LFG_REWARD_QUEST
        }) { }

        void OnPlayerSelectLfgRewardQuest(Player* player, uint32 /*rDungeonId*/, bool /*done*/, uint32 baseQuestId, uint32& rewardQuestId) override
        {
            rewardQuestId = SelectRewardQuestId(player, baseQuestId);
        }
    };
}

void AddSC_mod_daily_dungeon_rewards()
{
    new DailyDungeonRewards::DailyDungeonRewardsWorldScript();
    new DailyDungeonRewards::DailyDungeonRewardsPlayerScript();
}
