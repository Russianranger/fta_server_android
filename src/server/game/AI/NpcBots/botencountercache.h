#ifndef NPCBOT_ENCOUNTER_CACHE_H
#define NPCBOT_ENCOUNTER_CACHE_H

#include "DataMap.h"
#include "Map.h"
#include <unordered_map>

// Access only from the owning map's update context. Different instances never share mutable state.
struct NpcBotEncounterCacheStore : DataMap::Base
{
    struct Encounter
    {
        DataMap values;
        uint64 generation = 0;
    };
    std::unordered_map<uint32, Encounter> encounters;
};

template<class T> struct NpcBotEncounterCacheValue : DataMap::Base
{
    T value;
};

inline NpcBotEncounterCacheStore& GetNpcBotEncounterCacheStore(Map* map)
{
    return *map->CustomData.GetDefault<NpcBotEncounterCacheStore>("npcbot.encounters");
}

template<class T> T& GetNpcBotEncounterCache(Map* map, uint32 encounter, char const* name)
{
    return GetNpcBotEncounterCacheStore(map).encounters[encounter].values
        .GetDefault<NpcBotEncounterCacheValue<T>>(name)->value;
}

inline uint64 GetNpcBotEncounterGeneration(Map* map, uint32 encounter)
{
    return GetNpcBotEncounterCacheStore(map).encounters[encounter].generation;
}

inline void ResetNpcBotEncounterCache(Map* map, uint32 encounter)
{
    if (auto* store = map->CustomData.Get<NpcBotEncounterCacheStore>("npcbot.encounters"))
    {
        auto it = store->encounters.find(encounter);
        if (it != store->encounters.end())
        {
            ++it->second.generation;
            it->second.values = DataMap{};
        }
    }
}

#endif
