/*
 * mod-timewalking for AzerothCore
 * Scales old instances upward to level 70/80 brackets and exposes a server-driven addon entry point.
 */

#ifndef MOD_TIMEWALKING_MGR_H
#define MOD_TIMEWALKING_MGR_H

#include "Common.h"
#include "ObjectGuid.h"

#include <cstddef>
#include <cstdint>
#include <string>
#include <string_view>
#include <unordered_map>
#include <unordered_set>
#include <vector>

class Creature;
class Map;
class Player;
class SpellInfo;
class Unit;
struct CreatureTemplate;

namespace Timewalking
{
    enum TeamMask : uint8
    {
        TEAM_MASK_BOTH = 0,
        TEAM_MASK_ALLIANCE = 1,
        TEAM_MASK_HORDE = 2
    };

    struct RuntimeConfig
    {
        bool Enabled = true;
        bool Debug = false;
        bool RequireGroupLeader = true;
        bool RequireSameBracket = true;
        bool RewardEnabled = true;
        bool AnnounceSelection = true;
        bool AutoDetectNpcBotEntries = true;

        uint32 PendingRunSeconds = 300;
        uint32 NpcBotMinEntry = 70000;
        uint32 NpcBotMaxEntry = 70586;

        float HealthMultiplier = 1.00f;
        float ManaMultiplier = 1.00f;
        float ArmorMultiplier = 1.00f;
        float DamageMultiplier = 1.00f;
        float BossHealthMultiplier = 1.25f;
        float BossDamageMultiplier = 1.10f;
        float BossArmorMultiplier = 1.00f;
        float RewardChanceMultiplier = 1.00f;

        uint8 DynamicLevelFloor = 0;      // non-boss level spread can start this far under target level
        uint8 DynamicLevelCeiling = 2;    // non-boss level spread can end this far over target level
        uint8 BossLevelOffset = 3;        // bosses default to target + 3
    };

    struct MapConfig
    {
        uint32 MapId = 0;
        bool Enabled = true;
        uint8 MinPlayerLevel = 70;
        uint8 MaxPlayerLevel = 80;
        uint8 MinTargetLevel = 70;
        uint8 MaxTargetLevel = 80;
        uint8 SourceMinLevel = 0;         // 0 = derive from loaded spawn data at activation when possible
        uint8 SourceMaxLevel = 0;         // 0 = derive from loaded spawn data at activation when possible
        uint8 Team = TEAM_MASK_BOTH;
        uint8 Difficulty = 0;             // raid: 0 10m, 1 25m, 2 10h, 3 25h; dungeon: 0 normal, 1 heroic
        uint8 MinGroupMembers = 1;
        uint8 MaxGroupMembers = 40;
        uint32 Weight = 1;
        float HealthMultiplier = 1.00f;
        float ManaMultiplier = 1.00f;
        float ArmorMultiplier = 1.00f;
        float DamageMultiplier = 1.00f;
        float BossHealthMultiplier = 1.00f;
        float BossDamageMultiplier = 1.00f;
        float BossArmorMultiplier = 1.00f;
        float X = 0.0f;
        float Y = 0.0f;
        float Z = 0.0f;
        float O = 0.0f;
        std::string InstanceMode = "normal";
        std::string Comment;
    };

    struct ScheduleEntry
    {
        uint8 Weekday = 0;                // std::tm::tm_wday: 0 Sunday, 6 Saturday
        uint32 MapId = 0;
        uint32 Weight = 1;
        bool Enabled = true;
    };

    struct RewardConfig
    {
        uint32 MapId = 0;                 // 0 = any timewalking map
        uint32 CreatureEntry = 0;         // 0 = any dungeon/raid boss
        uint8 PlayerLevel = 80;           // 70 or 80
        uint32 ItemEntry = 0;
        uint32 MinCount = 1;
        uint32 MaxCount = 1;
        float Chance = 100.0f;
    };

    struct SpellSwapConfig
    {
        uint32 MapId = 0;                 // 0 = any timewalking map
        uint32 SourceSpellId = 0;
        uint32 DungeonNormalSpellId = 0;
        uint32 DungeonHeroicSpellId = 0;
        uint32 Raid10SpellId = 0;
        uint32 Raid25SpellId = 0;
        uint32 Raid10HeroicSpellId = 0;
        uint32 Raid25HeroicSpellId = 0;
    };

    enum AuraTargetType : uint8
    {
        AURA_TARGET_PLAYER_BOT = 0,
        AURA_TARGET_NPC = 1
    };

    struct AuraConfig
    {
        uint32 MapId = 0;                 // 0 = any timewalking map
        uint8 TargetType = AURA_TARGET_PLAYER_BOT;
        uint32 SpellId = 0;               // 0 = no aura outcome
        float Chance = 100.0f;
    };

    struct PendingRun
    {
        uint32 MapId = 0;
        uint8 TargetLevel = 80;
        uint64 Expires = 0;
    };

    struct PreparedRun
    {
        MapConfig const* Map = nullptr;
        uint32 MapId = 0;
        uint8 TargetLevel = 0;
        std::string MapName;
        size_t MemberCount = 0;
        std::vector<Player*> Members;
    };

    class TimewalkingMgr
    {
    public:
        static TimewalkingMgr* instance();

        void LoadConfig(bool reload);
        void LoadFromDB();

        bool IsEnabled() const { return _config.Enabled; }
        bool IsEligibleLevel(uint8 level) const { return level == 70 || level == 80; }
        void HandleAddonRequest(Player* player, std::string_view payload);

        void OnPlayerEnterMap(Map* map, Player* player);
        void OnPlayerLeaveMap(Map* map, Player* player);
        void OnMapUpdate(Map* map, uint32 diff);
        void OnPlayerReleasedGhost(Player* player);
        bool OnPlayerCanRepopAtGraveyard(Player* player);
        void OnBeforeCreatureSelectLevel(Creature* creature, uint8& level);
        void OnCreatureSelectLevel(Creature* creature);
        void OnCreatureUpdate(Creature* creature, uint32 diff);
        void OnUnitDeath(Unit* unit, Unit* killer);

        uint32 GetSpellReplacement(Unit* caster, uint32 spellId) const;
        void ModifyPeriodicDamage(Unit* target, Unit* attacker, uint32& damage, SpellInfo const* spellInfo);
        void ModifyMeleeDamage(Unit* target, Unit* attacker, uint32& damage);
        void ModifySpellDamageTaken(Unit* target, Unit* attacker, int32& damage, SpellInfo const* spellInfo);
        void ModifyHealReceived(Unit* target, Unit* healer, uint32& heal, SpellInfo const* spellInfo);

    private:
        RuntimeConfig _config;
        uint32 _configSerial = 1;
        std::unordered_map<uint32, MapConfig> _maps;
        std::vector<ScheduleEntry> _schedule;
        std::vector<RewardConfig> _rewards;
        std::unordered_map<uint32, std::vector<SpellSwapConfig>> _spellSwapsBySource;
        std::vector<AuraConfig> _auraPool;
        std::unordered_set<uint32> _managedPlayerAuraSpellIds;
        std::unordered_set<uint32> _managedNpcAuraSpellIds;
        std::unordered_set<uint32> _npcBotEntries;
        std::unordered_map<ObjectGuid::LowType, PendingRun> _pendingRuns;
        std::unordered_set<ObjectGuid::LowType> _blockedGraveyardRepopPlayers;

        TimewalkingMgr() = default;

        uint64 Now() const;
        uint32 CurrentDayNumber() const;
        uint8 CurrentWeekday() const;

        bool ValidatePlayerAndGroup(Player* player, uint8& targetLevel, std::vector<Player*>& members, size_t& memberCount, std::string& error) const;
        MapConfig const* SelectDailyMap(Player const* player, uint8 targetLevel) const;
        bool IsMapEligibleForToday(MapConfig const& mapConfig, Player const* player, uint8 targetLevel, uint32& effectiveWeight) const;
        bool ValidateSelectedMapForStart(Player* player, MapConfig const& mapConfig, std::vector<Player*> const& members, size_t memberCount, std::string& error) const;
        bool PrepareRun(Player* player, uint32 confirmedMapId, bool requireConfirmation, PreparedRun& prepared, std::string& error) const;
        void SendAddonState(Player* player, uint32 requestId);
        bool ApplyMapDifficulty(Player* player, MapConfig const& mapConfig, std::string& error) const;
        bool StartRun(Player* player, uint32 confirmedMapId, std::string& error, uint32& mapId, uint8& targetLevel, std::string& mapName, size_t& memberCount);
        void ActivateTimewalkingMap(Map* map, MapConfig const& mapConfig, uint8 targetLevel);
        void DeactivateTimewalkingMap(Map* map);
        void RestoreCreatureNativeStats(Creature* creature, uint32 npcAuraSpellId, uint32 playerAuraSpellId);
        bool RespawnPlayerAtEntrance(Player* player);
        uint32 SelectSpellSwapTarget(SpellSwapConfig const& swap, MapConfig const& mapConfig) const;
        uint32 SelectAuraForMap(uint32 mapId, uint8 targetType) const;
        void ApplyManagedAura(Unit* unit, uint32 selectedSpellId, std::unordered_set<uint32> const& managedSpellIds) const;
        void RemoveManagedAuras(Unit* unit, std::unordered_set<uint32> const& managedSpellIds) const;
        void ApplyPlayerBotAura(Unit* unit) const;
        void ApplyNpcAura(Creature* creature) const;

        bool IsTimewalkingActive(Map const* map) const;
        bool IsCreatureExcluded(Creature const* creature) const;
        bool IsNpcBotCreature(Creature const* creature) const;
        bool IsNpcBotUnit(Unit const* unit) const;
        bool IsOwnedNpcBotUnit(Unit const* unit) const;
        bool IsRewardBoss(Creature const* creature) const;
        bool IsRewardBossTemplate(uint32 mapId, CreatureTemplate const* creatureTemplate) const;
        Player* GetPlayerRewardSource(Unit* killer) const;
        bool TryBuildSourceRange(MapConfig const& mapConfig, uint8& sourceMinLevel, uint8& sourceMaxLevel) const;
        uint8 ComputeSelectedLevel(Creature* creature, uint8 originalLevel);
        void ScaleCreature(Creature* creature, bool force);
        void RewardBoss(Creature* creature, Unit* killer);
        float GetCreatureOutputMultiplier(Unit* source) const;
        float GetCreatureDamageMultiplier(Unit* attacker, Unit* target) const;
    };
}

#define sTimewalking Timewalking::TimewalkingMgr::instance()

#endif // MOD_TIMEWALKING_MGR_H
