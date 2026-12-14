/*
 * mod-map-gold-multiplier
 *
 * Multiplies loot gold by map ID before the money is displayed and paid out.
 * This does not use OnPlayerMoneyChanged, because that would also catch
 * quests, vendors, mail, commands, and other money changes. This module
 * touches only money sitting inside a Loot object.
 */

#include "Config.h"
#include "Corpse.h"
#include "Creature.h"
#include "GameObject.h"
#include "Item.h"
#include "Log.h"
#include "LootMgr.h"
#include "Map.h"
#include "ObjectAccessor.h"
#include "Player.h"
#include "ScriptMgr.h"
#include "Define.h"

#include <algorithm>
#include <cerrno>
#include <cmath>
#include <cstdlib>
#include <limits>
#include <mutex>
#include <sstream>
#include <string>
#include <unordered_map>

namespace MapGoldMultiplier
{
    constexpr float MIN_MULTIPLIER = 0.0f;
    constexpr float MAX_MULTIPLIER = 1000.0f;

    static std::string Trim(std::string value)
    {
        std::size_t first = value.find_first_not_of(" \t\r\n");
        if (first == std::string::npos)
            return std::string();

        std::size_t last = value.find_last_not_of(" \t\r\n");
        return value.substr(first, last - first + 1);
    }

    static bool TryParseUInt32(std::string const& text, uint32& value)
    {
        std::string trimmed = Trim(text);
        if (trimmed.empty())
            return false;

        char* end = nullptr;
        errno = 0;
        unsigned long parsed = std::strtoul(trimmed.c_str(), &end, 10);

        if (errno != 0 || end == trimmed.c_str() || *end != '\0' || parsed > std::numeric_limits<uint32>::max())
            return false;

        value = static_cast<uint32>(parsed);
        return true;
    }

    static bool TryParseFloat(std::string const& text, float& value)
    {
        std::string trimmed = Trim(text);
        if (trimmed.empty())
            return false;

        char* end = nullptr;
        errno = 0;
        float parsed = std::strtof(trimmed.c_str(), &end);

        if (errno != 0 || end == trimmed.c_str() || *end != '\0' || !std::isfinite(parsed))
            return false;

        value = parsed;
        return true;
    }

    static float SanitizeMultiplier(float multiplier, float fallback, std::string const& context)
    {
        if (!std::isfinite(multiplier))
        {
            LOG_WARN("module", "mod-map-gold-multiplier: {} is not finite. Using {}.", context, fallback);
            return fallback;
        }

        if (multiplier < MIN_MULTIPLIER)
        {
            LOG_WARN("module", "mod-map-gold-multiplier: {} is below {}. Using {}.", context, MIN_MULTIPLIER, fallback);
            return fallback;
        }

        if (multiplier > MAX_MULTIPLIER)
        {
            LOG_WARN("module", "mod-map-gold-multiplier: {} is above {}. Clamping to {}.", context, MAX_MULTIPLIER, MAX_MULTIPLIER);
            return MAX_MULTIPLIER;
        }

        return multiplier;
    }

    static uint32 ApplyMultiplier(uint32 baseGold, float multiplier)
    {
        if (!baseGold)
            return 0;

        if (multiplier == 1.0f)
            return baseGold;

        double adjusted = std::round(static_cast<double>(baseGold) * static_cast<double>(multiplier));

        if (adjusted <= 0.0)
            return 0;

        if (adjusted >= static_cast<double>(std::numeric_limits<uint32>::max()))
            return std::numeric_limits<uint32>::max();

        return static_cast<uint32>(adjusted);
    }

    static WorldObject const* GetLootSourceObject(Player const* player, ObjectGuid source)
    {
        if (!player || source.IsEmpty())
            return nullptr;

        if (source.IsGameObject())
            return player->GetMap()->GetGameObject(source);

        if (source.IsCorpse())
            return ObjectAccessor::GetCorpse(*player, source);

        if (source.IsCreatureOrVehicle())
            return player->GetMap()->GetCreature(source);

        return nullptr;
    }

    static uint32 GetLootMapId(Player const* player, Loot const* loot, ObjectGuid source)
    {
        if (WorldObject const* sourceObject = GetLootSourceObject(player, source))
            return sourceObject->GetMapId();

        if (loot && !loot->sourceWorldObjectGUID.IsEmpty())
            if (WorldObject const* sourceObject = GetLootSourceObject(player, loot->sourceWorldObjectGUID))
                return sourceObject->GetMapId();

        return player ? player->GetMapId() : 0;
    }

    static Loot* GetLootForSource(Player const* player, ObjectGuid source)
    {
        if (!player || source.IsEmpty())
            return nullptr;

        if (source.IsGameObject())
            if (GameObject* go = player->GetMap()->GetGameObject(source))
                return &go->loot;

        if (source.IsItem())
            if (Item* item = player->GetItemByGuid(source))
                return &item->loot;

        if (source.IsCorpse())
            if (Corpse* corpse = ObjectAccessor::GetCorpse(*player, source))
                return &corpse->loot;

        if (source.IsCreatureOrVehicle())
            if (Creature* creature = player->GetMap()->GetCreature(source))
                return &creature->loot;

        return nullptr;
    }

    class Settings
    {
    public:
        void Load(bool reload)
        {
            bool enabled = sConfigMgr->GetOption<bool>("MapGoldMultiplier.Enable", false);
            bool debug = sConfigMgr->GetOption<bool>("MapGoldMultiplier.Debug", false);
            float defaultMultiplier = sConfigMgr->GetOption<float>("MapGoldMultiplier.Default", 1.0f);
            std::string rulesText = sConfigMgr->GetOption<std::string>("MapGoldMultiplier.Rules", "");

            defaultMultiplier = SanitizeMultiplier(defaultMultiplier, 1.0f, "MapGoldMultiplier.Default");

            std::unordered_map<uint32, float> parsedRules;
            ParseRules(rulesText, parsedRules);

            {
                std::lock_guard<std::mutex> lock(_mutex);
                _enabled = enabled;
                _debug = debug;
                _defaultMultiplier = defaultMultiplier;
                _rules = std::move(parsedRules);
            }

            LOG_INFO("module", "mod-map-gold-multiplier: {}{} Default multiplier: {}. Loaded {} map rule(s).",
                enabled ? "enabled" : "disabled",
                reload ? " after config reload." : ".",
                defaultMultiplier,
                GetRuleCount());
        }

        float GetMultiplier(uint32 mapId) const
        {
            std::lock_guard<std::mutex> lock(_mutex);

            if (!_enabled)
                return 1.0f;

            auto itr = _rules.find(mapId);
            if (itr != _rules.end())
                return itr->second;

            return _defaultMultiplier;
        }

        bool IsDebugEnabled() const
        {
            std::lock_guard<std::mutex> lock(_mutex);
            return _debug;
        }

        std::size_t GetRuleCount() const
        {
            std::lock_guard<std::mutex> lock(_mutex);
            return _rules.size();
        }

    private:
        static void ParseRules(std::string rulesText, std::unordered_map<uint32, float>& parsedRules)
        {
            std::replace(rulesText.begin(), rulesText.end(), ';', ',');

            std::stringstream stream(rulesText);
            std::string entry;

            while (std::getline(stream, entry, ','))
            {
                entry = Trim(entry);
                if (entry.empty())
                    continue;

                std::size_t separator = entry.find_first_of(":=");
                if (separator == std::string::npos)
                {
                    LOG_WARN("module", "mod-map-gold-multiplier: Ignoring invalid rule '{}'. Expected mapId:multiplier.", entry);
                    continue;
                }

                uint32 mapId = 0;
                float multiplier = 1.0f;

                if (!TryParseUInt32(entry.substr(0, separator), mapId))
                {
                    LOG_WARN("module", "mod-map-gold-multiplier: Ignoring invalid rule '{}'. Invalid map ID.", entry);
                    continue;
                }

                if (!TryParseFloat(entry.substr(separator + 1), multiplier))
                {
                    LOG_WARN("module", "mod-map-gold-multiplier: Ignoring invalid rule '{}'. Invalid multiplier.", entry);
                    continue;
                }

                multiplier = SanitizeMultiplier(multiplier, 1.0f, "rule '" + entry + "'");

                if (parsedRules.find(mapId) != parsedRules.end())
                    LOG_WARN("module", "mod-map-gold-multiplier: Duplicate rule for map {}. Last value wins.", mapId);

                parsedRules[mapId] = multiplier;
            }
        }

        mutable std::mutex _mutex;
        bool _enabled = false;
        bool _debug = false;
        float _defaultMultiplier = 1.0f;
        std::unordered_map<uint32, float> _rules;
    };

    static Settings sSettings;

    static bool ApplyToLoot(Player const* player, Loot* loot, ObjectGuid source, char const* reason)
    {
        if (!player || !loot || !loot->gold)
            return false;

        if (loot->goldProcessedByScript)
            return false;

        uint32 const mapId = GetLootMapId(player, loot, source);
        float const multiplier = sSettings.GetMultiplier(mapId);

        loot->goldProcessedByScript = true;

        if (multiplier == 1.0f)
            return false;

        uint32 const originalGold = loot->gold;
        uint32 const multipliedGold = ApplyMultiplier(originalGold, multiplier);

        loot->gold = multipliedGold;

        if (sSettings.IsDebugEnabled())
        {
            LOG_INFO("module", "mod-map-gold-multiplier: Player {} {} on map {}. Gold {} -> {} using multiplier {}.",
                player->GetName(), reason, mapId, originalGold, multipliedGold, multiplier);
        }

        return true;
    }
}

class map_gold_multiplier_worldscript : public WorldScript
{
public:
    map_gold_multiplier_worldscript() : WorldScript("map_gold_multiplier_worldscript") { }

    void OnAfterConfigLoad(bool reload) override
    {
        MapGoldMultiplier::sSettings.Load(reload);
    }
};

class map_gold_multiplier_globalscript : public GlobalScript
{
public:
    map_gold_multiplier_globalscript() : GlobalScript("map_gold_multiplier_globalscript", { GLOBALHOOK_ON_ALLOWED_TO_LOOT_CONTAINER_CHECK }) { }

    bool OnAllowedToLootContainerCheck(Player const* player, ObjectGuid source) override
    {
        MapGoldMultiplier::ApplyToLoot(player, MapGoldMultiplier::GetLootForSource(player, source), source, "prepared loot money");

        // This hook is veto-style in this core: false means "do not block normal looting".
        return false;
    }
};

class map_gold_multiplier_playerscript : public PlayerScript
{
public:
    map_gold_multiplier_playerscript() : PlayerScript("map_gold_multiplier_playerscript", { PLAYERHOOK_ON_BEFORE_LOOT_MONEY }) { }

    void OnPlayerBeforeLootMoney(Player* player, Loot* loot) override
    {
        MapGoldMultiplier::ApplyToLoot(player, loot, ObjectGuid::Empty, "looted money");
    }
};

void AddSC_map_gold_multiplier()
{
    new map_gold_multiplier_worldscript();
    new map_gold_multiplier_globalscript();
    new map_gold_multiplier_playerscript();
}
