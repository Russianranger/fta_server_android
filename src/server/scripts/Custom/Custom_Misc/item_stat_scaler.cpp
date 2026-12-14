#include "Config.h"
#include "DatabaseEnv.h"
#include "ItemTemplate.h"
#include "Log.h"
#include "ObjectMgr.h"
#include "ScriptMgr.h"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <limits>
#include <set>
#include <sstream>
#include <string>
#include <vector>

namespace
{
    constexpr char const* CONF_ENABLE = "ItemStatScaler.Enable";
    constexpr char const* CONF_DEBUG = "ItemStatScaler.Debug";
    constexpr char const* CONF_MAX_STAT_SLOTS = "ItemStatScaler.MaxStatSlots";
    constexpr char const* CONF_RULES = "ItemStatScaler.Rules";

    struct ScalingRule
    {
        std::set<uint32> StatTypes;
        uint32 MinItemLevel = 0;
        uint32 MaxItemLevel = 0;
        std::set<uint32> Qualities;
        float Multiplier = 1.0f;
        std::string RawText;
    };

    static std::string Trim(std::string text)
    {
        auto const first = text.find_first_not_of(" \t\r\n");

        if (first == std::string::npos)
            return "";

        auto const last = text.find_last_not_of(" \t\r\n");
        return text.substr(first, last - first + 1);
    }

    static std::vector<std::string> Split(std::string const& text, char delimiter)
    {
        std::vector<std::string> result;
        std::stringstream stream(text);
        std::string piece;

        while (std::getline(stream, piece, delimiter))
            result.push_back(Trim(piece));

        return result;
    }

    static bool ParseUInt32(std::string const& text, uint32& out)
    {
        std::string trimmed = Trim(text);

        if (trimmed.empty())
            return false;

        try
        {
            size_t parsed = 0;
            unsigned long value = std::stoul(trimmed, &parsed, 10);

            if (parsed != trimmed.size())
                return false;

            if (value > std::numeric_limits<uint32>::max())
                return false;

            out = static_cast<uint32>(value);
            return true;
        }
        catch (...)
        {
            return false;
        }
    }

    static bool ParseFloat(std::string const& text, float& out)
    {
        std::string trimmed = Trim(text);

        if (trimmed.empty())
            return false;

        try
        {
            size_t parsed = 0;
            float value = std::stof(trimmed, &parsed);

            if (parsed != trimmed.size())
                return false;

            out = value;
            return true;
        }
        catch (...)
        {
            return false;
        }
    }

    static bool ParseRange(std::string const& text, uint32& minValue, uint32& maxValue)
    {
        std::string trimmed = Trim(text);

        if (trimmed.empty())
            return false;

        std::vector<std::string> parts = Split(trimmed, '-');

        if (parts.size() == 1)
        {
            uint32 value = 0;

            if (!ParseUInt32(parts[0], value))
                return false;

            minValue = value;
            maxValue = value;
            return true;
        }

        if (parts.size() == 2)
        {
            uint32 left = 0;
            uint32 right = 0;

            if (!ParseUInt32(parts[0], left))
                return false;

            if (!ParseUInt32(parts[1], right))
                return false;

            minValue = std::min(left, right);
            maxValue = std::max(left, right);
            return true;
        }

        return false;
    }

    static bool ParseNumberSet(std::string const& text, std::set<uint32>& values)
    {
        values.clear();

        std::vector<std::string> pieces = Split(text, ',');

        for (std::string const& piece : pieces)
        {
            if (piece.empty())
                continue;

            uint32 minValue = 0;
            uint32 maxValue = 0;

            if (!ParseRange(piece, minValue, maxValue))
                return false;

            for (uint32 value = minValue; value <= maxValue; ++value)
                values.insert(value);
        }

        return !values.empty();
    }

    static bool ParseRule(std::string const& text, ScalingRule& rule)
    {
        std::vector<std::string> parts = Split(text, ':');

        if (parts.size() != 4)
            return false;

        std::set<uint32> statTypes;

        if (!ParseNumberSet(parts[0], statTypes))
            return false;

        uint32 minItemLevel = 0;
        uint32 maxItemLevel = 0;

        if (!ParseRange(parts[1], minItemLevel, maxItemLevel))
            return false;

        std::set<uint32> qualities;

        if (!ParseNumberSet(parts[2], qualities))
            return false;

        float multiplier = 1.0f;

        if (!ParseFloat(parts[3], multiplier))
            return false;

        if (multiplier <= 0.0f)
            return false;

        rule.StatTypes = statTypes;
        rule.MinItemLevel = minItemLevel;
        rule.MaxItemLevel = maxItemLevel;
        rule.Qualities = qualities;
        rule.Multiplier = multiplier;
        rule.RawText = text;

        return true;
    }

    static std::vector<ScalingRule> ParseRules(std::string const& rulesText)
    {
        std::vector<ScalingRule> rules;
        std::vector<std::string> ruleTexts = Split(rulesText, ';');

        for (std::string const& ruleText : ruleTexts)
        {
            if (ruleText.empty())
                continue;

            ScalingRule rule;

            if (!ParseRule(ruleText, rule))
            {
                LOG_ERROR(
                    "module",
                    "ItemStatScaler: Could not parse rule '{}'. Expected format: statTypes:minIlvl-maxIlvl:qualities:multiplier",
                    ruleText
                );
                continue;
            }

            rules.push_back(rule);
        }

        return rules;
    }

    static std::set<uint32> CollectConfiguredStatTypes(std::vector<ScalingRule> const& rules)
    {
        std::set<uint32> statTypes;

        for (ScalingRule const& rule : rules)
            statTypes.insert(rule.StatTypes.begin(), rule.StatTypes.end());

        return statTypes;
    }

    static bool SetContains(std::set<uint32> const& values, uint32 value)
    {
        return values.find(value) != values.end();
    }

    static ScalingRule const* FindMatchingRule(ItemTemplate const* itemTemplate, uint32 statType, std::vector<ScalingRule> const& rules)
    {
        if (!itemTemplate)
            return nullptr;

        for (ScalingRule const& rule : rules)
        {
            if (!SetContains(rule.StatTypes, statType))
                continue;

            if (itemTemplate->ItemLevel < rule.MinItemLevel)
                continue;

            if (itemTemplate->ItemLevel > rule.MaxItemLevel)
                continue;

            if (!SetContains(rule.Qualities, itemTemplate->Quality))
                continue;

            return &rule;
        }

        return nullptr;
    }

    static int32 ScaleStatValue(int32 originalValue, float multiplier)
    {
        if (originalValue == 0)
            return originalValue;

        double const scaled = static_cast<double>(originalValue) * static_cast<double>(multiplier);
        long long const rounded = std::llround(scaled);

        if (rounded > std::numeric_limits<int32>::max())
            return std::numeric_limits<int32>::max();

        if (rounded < std::numeric_limits<int32>::min())
            return std::numeric_limits<int32>::min();

        return static_cast<int32>(rounded);
    }

    static std::string BuildSqlInList(std::set<uint32> const& values)
    {
        std::stringstream stream;
        bool first = true;

        for (uint32 value : values)
        {
            if (!first)
                stream << ",";

            first = false;
            stream << value;
        }

        return stream.str();
    }

    static std::string BuildCandidateItemQuery(std::set<uint32> const& configuredStatTypes, uint32 maxStatSlots)
    {
        std::set<uint32> nonZeroStatTypes;

        for (uint32 statType : configuredStatTypes)
        {
            if (statType != 0)
                nonZeroStatTypes.insert(statType);
        }

        bool const includesManaStatTypeZero = SetContains(configuredStatTypes, 0);
        std::string const inList = BuildSqlInList(nonZeroStatTypes);

        std::stringstream query;
        query << "SELECT `entry` FROM `item_template` WHERE ";

        bool wroteAnyCondition = false;

        for (uint32 slot = 1; slot <= maxStatSlots; ++slot)
        {
            if (wroteAnyCondition)
                query << " OR ";

            query << "(";

            bool wroteSlotCondition = false;

            if (!nonZeroStatTypes.empty())
            {
                query << "`stat_type" << slot << "` IN (" << inList << ")";
                wroteSlotCondition = true;
            }

            if (includesManaStatTypeZero)
            {
                if (wroteSlotCondition)
                    query << " OR ";

                // stat_type 0 is valid for ITEM_MOD_MANA, but empty stat slots are
                // also usually stat_type = 0 and stat_value = 0. Therefore, only
                // treat stat_type 0 as real when stat_value is nonzero.
                query << "(`stat_type" << slot << "` = 0 AND COALESCE(`stat_value" << slot << "`, 0) <> 0)";
                wroteSlotCondition = true;
            }

            if (!wroteSlotCondition)
                query << "0";

            query << ")";

            wroteAnyCondition = true;
        }

        return query.str();
    }

    static char const* GetStatTypeName(uint32 statType)
    {
        switch (statType)
        {
        case 0:  return "ITEM_MOD_MANA";
        case 1:  return "ITEM_MOD_HEALTH";
        case 3:  return "ITEM_MOD_AGILITY";
        case 4:  return "ITEM_MOD_STRENGTH";
        case 5:  return "ITEM_MOD_INTELLECT";
        case 6:  return "ITEM_MOD_SPIRIT";
        case 7:  return "ITEM_MOD_STAMINA";
        case 12: return "ITEM_MOD_DEFENSE_SKILL_RATING";
        case 13: return "ITEM_MOD_DODGE_RATING";
        case 14: return "ITEM_MOD_PARRY_RATING";
        case 15: return "ITEM_MOD_BLOCK_RATING";
        case 16: return "ITEM_MOD_HIT_MELEE_RATING";
        case 17: return "ITEM_MOD_HIT_RANGED_RATING";
        case 18: return "ITEM_MOD_HIT_SPELL_RATING";
        case 19: return "ITEM_MOD_CRIT_MELEE_RATING";
        case 20: return "ITEM_MOD_CRIT_RANGED_RATING";
        case 21: return "ITEM_MOD_CRIT_SPELL_RATING";
        case 22: return "ITEM_MOD_HIT_TAKEN_MELEE_RATING";
        case 23: return "ITEM_MOD_HIT_TAKEN_RANGED_RATING";
        case 24: return "ITEM_MOD_HIT_TAKEN_SPELL_RATING";
        case 25: return "ITEM_MOD_CRIT_TAKEN_MELEE_RATING";
        case 26: return "ITEM_MOD_CRIT_TAKEN_RANGED_RATING";
        case 27: return "ITEM_MOD_CRIT_TAKEN_SPELL_RATING";
        case 28: return "ITEM_MOD_HASTE_MELEE_RATING";
        case 29: return "ITEM_MOD_HASTE_RANGED_RATING";
        case 30: return "ITEM_MOD_HASTE_SPELL_RATING";
        case 31: return "ITEM_MOD_HIT_RATING";
        case 32: return "ITEM_MOD_CRIT_RATING";
        case 33: return "ITEM_MOD_HIT_TAKEN_RATING";
        case 34: return "ITEM_MOD_CRIT_TAKEN_RATING";
        case 35: return "ITEM_MOD_RESILIENCE_RATING";
        case 36: return "ITEM_MOD_HASTE_RATING";
        case 37: return "ITEM_MOD_EXPERTISE_RATING";
        case 38: return "ITEM_MOD_ATTACK_POWER";
        case 39: return "ITEM_MOD_RANGED_ATTACK_POWER";
        case 40: return "ITEM_MOD_FERAL_ATTACK_POWER";
        case 41: return "ITEM_MOD_SPELL_HEALING_DONE";
        case 42: return "ITEM_MOD_SPELL_DAMAGE_DONE";
        case 43: return "ITEM_MOD_MANA_REGENERATION";
        case 44: return "ITEM_MOD_ARMOR_PENETRATION_RATING";
        case 45: return "ITEM_MOD_SPELL_POWER";
        case 46: return "ITEM_MOD_HEALTH_REGEN";
        case 47: return "ITEM_MOD_SPELL_PENETRATION";
        case 48: return "ITEM_MOD_BLOCK_VALUE";
        default: return "UNKNOWN_ITEM_MOD";
        }
    }

    class ItemStatScalerWorldScript : public WorldScript
    {
    public:
        ItemStatScalerWorldScript() : WorldScript("ItemStatScalerWorldScript")
        {
        }

        void OnStartup() override
        {
            if (!sConfigMgr->GetOption<bool>(CONF_ENABLE, true))
            {
                LOG_INFO("module", "ItemStatScaler: Disabled.");
                return;
            }

            uint32 maxStatSlots = sConfigMgr->GetOption<uint32>(CONF_MAX_STAT_SLOTS, MAX_ITEM_PROTO_STATS);
            bool const debug = sConfigMgr->GetOption<bool>(CONF_DEBUG, false);
            std::string const rulesText = sConfigMgr->GetOption<std::string>(
                CONF_RULES,
                "12:63-90:4,5,6:1.30"
            );

            if (maxStatSlots == 0)
            {
                LOG_ERROR("module", "ItemStatScaler: MaxStatSlots is 0. Nothing to do.");
                return;
            }

            maxStatSlots = std::min<uint32>(maxStatSlots, MAX_ITEM_PROTO_STATS);

            std::vector<ScalingRule> const rules = ParseRules(rulesText);

            if (rules.empty())
            {
                LOG_ERROR("module", "ItemStatScaler: No valid rules loaded. Nothing to do.");
                return;
            }

            std::set<uint32> const configuredStatTypes = CollectConfiguredStatTypes(rules);

            if (configuredStatTypes.empty())
            {
                LOG_ERROR("module", "ItemStatScaler: No configured stat types found. Nothing to do.");
                return;
            }

            std::string const queryText = BuildCandidateItemQuery(configuredStatTypes, maxStatSlots);
            QueryResult result = WorldDatabase.Query(queryText.c_str());

            if (!result)
            {
                LOG_INFO("module", "ItemStatScaler: No item_template rows found matching configured raw stat types in slots 1-{}.", maxStatSlots);
                return;
            }

            uint32 scannedItems = 0;
            uint32 modifiedItems = 0;
            uint32 modifiedStats = 0;

            do
            {
                Field* fields = result->Fetch();
                uint32 const itemEntry = fields[0].Get<uint32>();

                ItemTemplate const* constTemplate = sObjectMgr->GetItemTemplate(itemEntry);

                if (!constTemplate)
                    continue;

                ++scannedItems;

                ItemTemplate* itemTemplate = const_cast<ItemTemplate*>(constTemplate);
                bool modifiedThisItem = false;

                for (uint32 slot = 0; slot < maxStatSlots; ++slot)
                {
                    uint32 const statType = itemTemplate->ItemStat[slot].ItemStatType;
                    int32 const oldValue = itemTemplate->ItemStat[slot].ItemStatValue;

                    // Avoid treating empty stat slots as mana.
                    // Empty raw stat slots are commonly stat_type = 0 and stat_value = 0,
                    // while real ITEM_MOD_MANA uses stat_type = 0 with a nonzero value.
                    if (oldValue == 0)
                        continue;

                    ScalingRule const* rule = FindMatchingRule(itemTemplate, statType, rules);

                    if (!rule)
                        continue;

                    int32 const newValue = ScaleStatValue(oldValue, rule->Multiplier);

                    if (newValue == oldValue)
                        continue;

                    itemTemplate->ItemStat[slot].ItemStatValue = newValue;

                    modifiedThisItem = true;
                    ++modifiedStats;

                    if (debug)
                    {
                        LOG_INFO(
                            "module",
                            "ItemStatScaler: item {} '{}' slot {} stat {} ({}) itemLevel {} quality {} value {} -> {} multiplier {:.3f}",
                            itemTemplate->ItemId,
                            itemTemplate->Name1,
                            slot + 1,
                            statType,
                            GetStatTypeName(statType),
                            itemTemplate->ItemLevel,
                            itemTemplate->Quality,
                            oldValue,
                            newValue,
                            rule->Multiplier
                        );
                    }
                }

                if (modifiedThisItem)
                    ++modifiedItems;

            } while (result->NextRow());

            LOG_INFO(
                "module",
                "ItemStatScaler: scanned {} candidate items, modified {} items, modified {} stat values. Slots scanned: 1-{}. Rules loaded: {}.",
                scannedItems,
                modifiedItems,
                modifiedStats,
                maxStatSlots,
                static_cast<uint32>(rules.size())
            );

            LOG_INFO(
                "module",
                "ItemStatScaler: Reminder: this module only scales raw stat_type/stat_value item stats. It does not scale bonuses stored as item spellid_1 through spellid_5."
            );
        }
    };
}

void Addmod_item_stat_scalerScripts()
{
    new ItemStatScalerWorldScript();
}
