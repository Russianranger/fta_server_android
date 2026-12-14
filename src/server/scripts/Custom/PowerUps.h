#ifndef CUSTOM_POWER_UPS_H
#define CUSTOM_POWER_UPS_H

#include "ObjectGuid.h"
#include "Position.h"
#include "PowerUpRules.h"

#include <array>
#include <string_view>
#include <vector>

class GameObject;
class Map;
class WorldObject;

namespace PowerUps
{
    enum class Type : uint8
    {
        GuardianShield, Bulwark, HolyShield, Renew, BerserkerBlade, StormOrb, LifeOrb, Windrunner
    };
    enum class Category : uint8 { Defense, Healing, Offense, Speed, Resource, Utility };
    enum class Theme : uint8
    {
        Physical, Fire, Frost, Nature, Arcane, Holy, Void, Fel, Unholy, Blood, Storm, Earth, Water, Wind
    };
    struct Definition
    {
        Type Id;
        std::string_view Name;
        uint32 GameObjectEntry;
        uint32 DisplayId;
        uint32 BuffSpell;
        uint32 PickupSpell;
        Category Group;
        Theme School;
        StackingPolicy Stacking;
        float DefaultRadius;
    };
    struct SpawnOptions
    {
        uint32 LifetimeMs = 60000; // Absolute lifetime, including hidden respawn time; 0 means until cancellation.
        uint32 RespawnMs = 0;      // 0 means collected permanently. Encounter reset uses Collection::Clear.
        uint32 AuraDurationMs = 0; // 0 uses Spell.dbc; instant heals ignore this option.
        float TriggerRadius = 0.0f; // 0 uses definition, otherwise exact horizontal player-center distance.
        float HeightTolerance = 1.5f;
        uint32 PhaseMask = 1;
        uint32 ClassMask = 0;
        uint32 QuestId = 0;        // Requires an incomplete quest when nonzero.
        uint8 MinLevel = 1;
        uint8 MaxLevel = 80;
        int8 Team = -1;            // -1 either, 0 alliance, 1 horde.
        bool AllowGameMasters = false;
        bool AllowMounted = true;
        CollectionMode Mode = CollectionMode::SinglePlayer;
    };

    constexpr std::size_t LIBRARY_SIZE = 8;
    constexpr uint32 MAX_LIFETIME_MS = 3600000;
    constexpr uint32 MAX_RESPAWN_MS = 3600000;
    std::array<Definition, LIBRARY_SIZE> const& GetDefinitions();
    Definition const* GetDefinition(Type type);
    Definition const* GetDefinition(std::string_view name);
    ObjectGuid SpawnPowerUp(Map& map, Position const& floor, Type type, SpawnOptions const& options = {});
    ObjectGuid SpawnPowerUp(WorldObject& owner, Position const& floor, Type type, SpawnOptions options = {});
    bool DespawnPowerUp(Map& map, ObjectGuid guid);
    bool DespawnPowerUp(WorldObject& owner, ObjectGuid guid);

    // Keep the collection with its map/encounter owner and clear on reset, evade, death, or cancellation.
    class Collection
    {
    public:
        ObjectGuid Spawn(WorldObject& owner, Position const& floor, Type type, SpawnOptions options = {});
        void Clear(WorldObject& owner);
        void Prune(WorldObject const& owner);
    private:
        std::vector<ObjectGuid> _guids;
    };
}

#endif
