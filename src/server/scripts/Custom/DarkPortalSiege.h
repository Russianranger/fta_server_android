#ifndef DARK_PORTAL_SIEGE_H
#define DARK_PORTAL_SIEGE_H

#include "Define.h"
#include "Position.h"

namespace DarkPortalSiege
{
    constexpr uint32 MapId = 901;
    constexpr uint32 VanguardMapId = 902;
    constexpr uint32 OutlandMapId = 530;
    constexpr uint32 EncounterCount = 3;
    constexpr uint32 MinimumLevel = 70;
    constexpr uint32 MaximumPlayers = 25;
    constexpr uint32 VanguardMinimumLevel = 60;
    constexpr uint32 VanguardMaximumPlayers = 10;
    constexpr uint32 VanguardEntryOffset = 100;
    constexpr uint32 AchievementUnassisted10 = 60103;
    constexpr uint32 AchievementUnassisted25 = 60104;
    constexpr uint32 AchievementUnbroken10 = 60105;
    constexpr uint32 AchievementUnbroken25 = 60106;

    constexpr bool IsSiegeMap(uint32 mapId)
    {
        return mapId == MapId || mapId == VanguardMapId;
    }

    constexpr uint32 BaseEntry(uint32 entry)
    {
        return entry >= 68100 && entry <= 68138 ? entry - VanguardEntryOffset : entry;
    }

    constexpr uint32 EntryForMap(uint32 mapId, uint32 entry)
    {
        return mapId == VanguardMapId && entry >= 68000 && entry <= 68038 ?
            entry + VanguardEntryOffset : entry;
    }

    enum Encounters : uint32
    {
        DATA_WRATH_LORD,
        DATA_INFERNUS,
        DATA_PIT_COMMANDER
    };

    enum Creatures : uint32
    {
        NPC_MARSHAL = 68000,
        NPC_WRATH_LORD = 68001,
        NPC_INFERNUS = 68002,
        NPC_PIT_COMMANDER = 68003,
        NPC_FEL_SOLDIER = 68004,
        NPC_DREADCALLER = 68005,
        NPC_ALLIANCE_INFANTRY = 68006,
        NPC_HORDE_GRUNT = 68007,
        NPC_ALLIANCE_MAGE = 68008,
        NPC_HORDE_MAGE = 68009,
        NPC_GARRISON_FIRST = 68010,
        NPC_GARRISON_ARCHER = 68010,
        NPC_GARRISON_AXE_THROWER = 68011,
        NPC_GARRISON_ALLIANCE_MAGE = 68012,
        NPC_GARRISON_HORDE_MAGE = 68013,
        NPC_GARRISON_COMBAT_LAST = 68017,
        NPC_GARRISON_CONJUROR = 68018,
        NPC_GARRISON_MAGISTER = 68019,
        NPC_GARRISON_MEDIC = 68022,
        NPC_GARRISON_CLERIC = 68023,
        NPC_GARRISON_LAST = 68027,
        NPC_RIFTWARDEN = 68028,
        NPC_VINDICATOR_SERADUS = 68029,
        NPC_WARLORD_KARGAN = 68030,
        NPC_LEGION_NETHERHOUND = 68031,
        NPC_LEGION_FLAME_IMP = 68032,
        NPC_LEGION_FELGUARD = 68033,
        NPC_LEGION_DOOMGUARD = 68034,
        NPC_LEGION_SHIVAN = 68035,
        NPC_LEGION_EREDAR = 68036,
        NPC_NETHER_PORTAL = 68037,
        NPC_FEL_COMMAND_BANNER = 68038,
        NPC_PERSONAL_WARFRAME = 999130,
        NPC_WARFRAME_60 = 999132,
        NPC_WARFRAME_70 = 999133
    };

    enum Actions : int32
    {
        ACTION_BEGIN_ASSAULT = 1,
        ACTION_RESET_ASSAULT,
        ACTION_REINFORCEMENTS,
        ACTION_REACQUIRE_ALLIES,
        ACTION_RESTORE_GARRISON,
        ACTION_HOLD_FORMATION,
        ACTION_ACTIVATE_CHAMPION,
        ACTION_DISMISS_CHAMPION,
        ACTION_RESTART_EXPEDITION,
        ACTION_SERADUS_SUPPORT,
        ACTION_KARGAN_SUPPORT,
        ACTION_COOL_INFERNUS,
        ACTION_INFERNUS_PULSE,
        ACTION_START_COMMAND_ORDERS,
        ACTION_CLEAR_COMMAND_ORDERS,
        ACTION_DISRUPT_COMMAND_ORDERS,
        ACTION_COMMAND_FAILURE,
        ACTION_READY_DEFENDER,
        ACTION_CLEAR_SIEGE_MECHANICS,
        ACTION_USE_WARFRAME
    };

    enum Data : uint32
    {
        DATA_CURRENT_STAGE = 10,
        DATA_MARSHAL,
        DATA_MARCH_STAGE,
        DATA_MARCH_SLOT,
        DATA_DEFENSE_FAILED,
        DATA_HARD_MODE,
        DATA_MODE_LOCKED,
        DATA_RAID_PARTICIPATED,
        DATA_GM_DEFEAT,
        DATA_REACQUIRE_ENEMY_TARGET,
        DATA_CHAMPION_ACTIVE,
        DATA_CHAMPION_AVAILABLE,
        DATA_CALL_SERADUS,
        DATA_CALL_KARGAN,
        DATA_RESTART_AVAILABLE,
        DATA_SUPPLY_CHARGES,
        DATA_SUPPLY_COOLDOWN,
        DATA_USE_WARD,
        DATA_USE_MENDING,
        DATA_INFERNUS_HEAT,
        DATA_COMMAND_BANNER,
        DATA_DESTROY_COMMAND_BANNER,
        DATA_BEGIN_ASSAULT,
        DATA_MEDICAL_SUPPLIES_ISSUED,
        DATA_MEDICAL_SUPPLIES_REMAINING,
        DATA_COLLECT_MEDICAL_SUPPLIES,
        DATA_WARFRAME_USED,
        DATA_GARRISON_DEAD_BASE = 100
    };

    inline Position const Entrance = { -249.0f, 1021.0f, 54.32f, 1.57f };
    inline Position const Exit = { -264.77f, 964.45f, 84.36f, 1.57f };
    inline Position const Rally = { -250.98f, 1074.22f, 54.31f, 1.57f };
    inline Position const EnemySpawn = { -248.52f, 1185.80f, 42.41f, 4.71f };
}

#endif
