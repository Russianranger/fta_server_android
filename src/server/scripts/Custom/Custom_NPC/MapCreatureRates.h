/*
 * MapCreatureRates.h
 * Scales creature HP/Damage/SpellDamage per map (by name) and rank.
 * - Keys live in worldserver.conf, e.g.:
 *     Rate.Creature.Map.Outland.Elite.HP = 1.0
 *     Rate.Creature.Map.Northrend.WorldBoss.Damage = 1.0
 * - We only list non-test, non-transport maps.
 * - NPCBots are never altered as attackers; they are skipped by ShouldSkip().
 * - Master toggle: Mcr.Enable (1=on [default], 0=off)
 */

#ifndef AZEROTHCORE_CUSTOM_MAPCREATURERATES_H
#define AZEROTHCORE_CUSTOM_MAPCREATURERATES_H

#include "Common.h"
#include "SharedDefines.h"
#include <array>
#include <atomic>
#include <shared_mutex>
#include <string>

enum class McrKind : uint8
{
    HP = 0,
    Damage = 1,
    SpellDamage = 2
};

class MapCreatureRates
{
public:
    static MapCreatureRates& Instance();

    void Reload(); // load master toggle + rates (invoked on startup and .reload config)
    void NotifyOverrideReload(); // publish a completed per-entry override cache swap

    // Pure multipliers; map 901 has tuned defaults, other maps default to 1.0.
    // Returns 1.0 for unknown maps/kinds; unknown ranks use Elite.
    float Get(uint32 mapId, int32 rank, McrKind kind) const;

    // Master toggle (true when module should be active)
    bool Enabled() const { return _enabled.load(std::memory_order_relaxed); }
    static bool IsEnabled() { return Instance().Enabled(); }
    uint32 GetConfigSerial() const { return _configSerial.load(std::memory_order_acquire); }

    // Helpers exposed for consumers
    static size_t RankToIndex(int32 rank);
    static constexpr size_t RANKS = 5; // Normal, Elite, RareElite, WorldBoss, Rare
    static constexpr size_t KINDS = 3; // HP, Damage, SpellDamage

private:
    MapCreatureRates();
    void LoadFromConfig();

    // Includes custom instances such as Battle for the Dark Portal (901).
    static constexpr uint32 MAX_MAP_ID_GUESS = 1024;

    struct MapRates
    {
        float v[RANKS][KINDS]; // [rank][kind]
        MapRates()
        {
            for (size_t r = 0; r < RANKS; ++r)
                for (size_t k = 0; k < KINDS; ++k)
                    v[r][k] = 1.0f;
        }
    };

    std::array<MapRates, MAX_MAP_ID_GUESS> _rates;
    std::atomic_bool _enabled; // master toggle from config (Mcr.Enable)
    std::atomic_uint32_t _configSerial{ 0 }; // changes on reload so existing creatures can refresh
    mutable std::shared_mutex _ratesMutex;
};

#endif // AZEROTHCORE_CUSTOM_MAPCREATURERATES_H
