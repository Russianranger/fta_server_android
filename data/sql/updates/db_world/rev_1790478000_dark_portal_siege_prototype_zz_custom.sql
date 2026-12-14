-- Battle for the Dark Portal: level-70, 25-player private raid prototype (map 901).
-- Deploy only with the matching C++ scripts, client map/DBC patch and server terrain data.
-- Existing Outland creatures, paths, loot and event scripts are not changed.
-- Entries 68000-68009 are unused, below the NPCBot reserved range, and stored as uint32.
-- Creature spawn GUIDs 9100000-9100001 and dungeon access id 200 were audited as unused.
-- Boss loot is provisional existing Karazhan equipment; no new item templates are created.

-- Clone identities: 68000<-19229, 68001<-19005, 68002<-18946, 68003<-18945, 68004<-18944,
--                   68005<-19434, 68006<-18948, 68007<-18950, 68008<-18949, 68009<-18971.
-- Neutral faction 35 is used only by the marshal. Coalition faction 250 opposes demon faction 14.
-- Combat clones drop the outdoor event immunity flags. Marshal retains its source immunity flags.
-- Boss flags_extra=1 enables normal instance binding; outdoor no-XP/formation flags are not copied.
DELETE FROM `creature_template` WHERE `entry` BETWEEN 68000 AND 68009;
INSERT INTO `creature_template` (
    `entry`, `difficulty_entry_1`, `difficulty_entry_2`, `difficulty_entry_3`, `KillCredit1`,
    `KillCredit2`, `name`, `subname`, `IconName`, `gossip_menu_id`,
    `minlevel`, `maxlevel`, `exp`, `faction`, `npcflag`,
    `speed_walk`, `speed_run`, `speed_swim`, `speed_flight`, `detection_range`,
    `rank`, `dmgschool`, `DamageModifier`, `BaseAttackTime`, `RangeAttackTime`,
    `BaseVariance`, `RangeVariance`, `unit_class`, `unit_flags`, `unit_flags2`,
    `dynamicflags`, `family`, `type`, `type_flags`, `lootid`,
    `pickpocketloot`, `skinloot`, `PetSpellDataId`, `VehicleId`, `mingold`,
    `maxgold`, `AIName`, `MovementType`, `HoverHeight`, `HealthModifier`,
    `ManaModifier`, `ArmorModifier`, `ExperienceModifier`, `RacialLeader`, `movementId`,
    `RegenHealth`, `CreatureImmunitiesId`, `flags_extra`, `ScriptName`, `VerifiedBuild`) VALUES
(
    68000, 0, 0, 0, 0, 0, 'Marshal Auric Dawnward', 'Expedition Siege Marshal', NULL, 0, 70, 70, 1, 35, 1, 1,
    1.142857, 1.0, 1.0, 25, 1, 0, 1, 2000, 2000, 1.0, 1.0, 1, 33536, 2048, 0, 0, 7, 0, 0, 0, 0, 0, 0, 0, 0, '', 0,
    1.0, 100, 10, 1.0, 0, 0, 0, 1, 0, 2, 'npc_dark_portal_siege_marshal', 0
),
(
    68001, 0, 0, 0, 0, 0, 'Wrath-Lord Drazkul', '', NULL, 0, 73, 73, 1, 14, 0, 1, 1.142857, 1.0, 1.0, 25, 3, 0, 22,
    2000, 2000, 1.0, 1.0, 1, 0, 2048, 0, 0, 3, 8, 68001, 0, 0, 0, 0, 50000, 80000, '', 0, 1.0, 400, 10, 1.0, 0, 0,
    0, 1, -35, 1, 'boss_dark_portal_siege', 0
),
(
    68002, 0, 0, 0, 0, 0, 'Infernus the Siege Breaker', '', NULL, 0, 73, 73, 1, 14, 0, 1, 1.142857, 1.0, 1.0, 25,
    3, 0, 24, 2000, 2000, 1.0, 1.0, 1, 0, 2048, 0, 0, 3, 8, 68002, 0, 0, 0, 0, 80000, 100000, '', 0, 1.0, 500, 10,
    1.0, 0, 0, 0, 1, 0, 1, 'boss_dark_portal_siege', 0
),
(
    68003, 0, 0, 0, 0, 0, 'Pit Commander Vorath', '', NULL, 0, 73, 73, 1, 14, 0, 1, 1.142857, 1.0, 1.0, 25, 3, 0,
    26, 2000, 2000, 1.0, 1.0, 2, 0, 2048, 0, 0, 3, 8, 68003, 0, 0, 0, 0, 100000, 150000, '', 0, 1.0, 700, 10, 1.0,
    0, 0, 0, 1, -361, 1, 'boss_dark_portal_siege', 0
),
(
    68004, 0, 0, 0, 0, 0, 'Legion Siege Soldier', '', NULL, 0, 70, 70, 1, 14, 0, 1, 1.142857, 1.0, 1.0, 25, 1, 0,
    4.5, 2000, 2000, 1.0, 1.0, 1, 0, 2048, 0, 0, 3, 8, 0, 0, 0, 0, 0, 0, 0, '', 0, 1.0, 16, 10, 1.0, 0, 0, 0, 1, 0,
    0, 'npc_dark_portal_siege_enemy', 0
),
(
    68005, 0, 0, 0, 0, 0, 'Legion Dreadcaller', '', NULL, 0, 70, 70, 1, 14, 0, 1, 1.142857, 1.0, 1.0, 25, 1, 0, 2,
    2000, 2000, 1.0, 1.0, 2, 0, 2048, 0, 0, 3, 0, 0, 0, 0, 0, 0, 0, 0, '', 0, 1.0, 12, 10, 1.0, 0, 0, 0, 1, 0, 0,
    'npc_dark_portal_siege_enemy', 0
),
(
    68006, 0, 0, 0, 0, 0, 'Expedition Stormwind Soldier', '', NULL, 0, 70, 70, 1, 250, 0, 1, 1.142857, 1.0, 1.0,
    25, 1, 0, 0.9, 2000, 2000, 1.0, 1.0, 1, 0, 2048, 0, 0, 7, 0, 0, 0, 0, 0, 0, 0, 0, '', 0, 1.0, 5, 20, 1.0, 0, 0,
    0, 1, 0, 0, 'npc_dark_portal_siege_defender', 0
),
(
    68007, 0, 0, 0, 0, 0, 'Expedition Orgrimmar Grunt', '', NULL, 0, 70, 70, 1, 250, 0, 1, 1.142857, 1.0, 1.0, 25,
    1, 0, 0.9, 1250, 2000, 1.0, 1.0, 1, 0, 2048, 0, 0, 7, 0, 0, 0, 0, 0, 0, 0, 0, '', 0, 1.0, 5, 20, 1.0, 0, 0, 0,
    1, 0, 0, 'npc_dark_portal_siege_defender', 0
),
(
    68008, 0, 0, 0, 0, 0, 'Expedition Stormwind Mage', '', NULL, 0, 70, 70, 1, 250, 0, 1, 1.142857, 1.0, 1.0, 25,
    1, 0, 0.9, 2000, 2000, 1.0, 1.0, 8, 0, 2048, 0, 0, 7, 0, 0, 0, 0, 0, 0, 0, 0, '', 0, 1.0, 5, 20, 1.0, 0, 0, 0,
    1, 0, 0, 'npc_dark_portal_siege_defender', 0
),
(
    68009, 0, 0, 0, 0, 0, 'Expedition Undercity Mage', '', NULL, 0, 70, 70, 1, 250, 0, 1, 1.142857, 1.0, 1.0, 25,
    1, 0, 0.9, 2000, 2000, 1.0, 1.0, 8, 0, 2048, 0, 0, 7, 0, 0, 0, 0, 0, 0, 0, 0, '', 0, 1.0, 5, 20, 1.0, 0, 0, 0,
    1, 0, 0, 'npc_dark_portal_siege_defender', 0
);

DELETE FROM `creature_template_model` WHERE `CreatureID` BETWEEN 68000 AND 68009;
INSERT INTO `creature_template_model` (
    `CreatureID`, `Idx`, `CreatureDisplayID`, `DisplayScale`, `Probability`,
    `VerifiedBuild`) VALUES
(
    68000, 0, 18668, 1.0, 1.0, 12340
),
(
    68001, 0, 18531, 1.0, 1.0, 12340
),
(
    68002, 0, 7950, 0.75, 1.0, 51831
),
(
    68003, 0, 18622, 1.0, 1.0, 51831
),
(
    68004, 0, 18345, 1.0, 1.0, 12340
),
(
    68005, 0, 8610, 1.0, 1.0, 12340
),
(
    68006, 0, 3167, 1.0, 1.0, 12340
),
(
    68006, 1, 5446, 1.0, 1.0, 12340
),
(
    68007, 0, 4259, 1.0, 1.0, 12340
),
(
    68007, 1, 4260, 1.0, 1.0, 12340
),
(
    68007, 2, 4601, 1.0, 1.0, 12340
),
(
    68007, 3, 4602, 1.0, 1.0, 12340
),
(
    68008, 0, 18452, 1.0, 1.0, 12340
),
(
    68008, 1, 18453, 1.0, 1.0, 12340
),
(
    68009, 0, 18454, 1.0, 1.0, 51831
),
(
    68009, 1, 18455, 1.0, 1.0, 51831
);

DELETE FROM `creature_equip_template` WHERE `CreatureID` BETWEEN 68000 AND 68009;
INSERT INTO `creature_equip_template` (
    `CreatureID`, `ID`, `ItemID1`, `ItemID2`, `ItemID3`,
    `VerifiedBuild`) VALUES
(
    68000, 1, 21553, 0, 0, 18019
),
(
    68001, 1, 26003, 0, 0, 18019
),
(
    68003, 1, 13504, 0, 0, 18019
),
(
    68004, 1, 12902, 0, 0, 18019
),
(
    68006, 1, 1899, 143, 0, 18019
),
(
    68007, 1, 5289, 0, 0, 18019
),
(
    68008, 1, 14873, 0, 0, 18019
),
(
    68009, 1, 13050, 0, 0, 18019
);

DELETE FROM `creature_template_addon` WHERE `entry` BETWEEN 68000 AND 68009;
INSERT INTO `creature_template_addon` (
    `entry`, `path_id`, `mount`, `bytes1`, `bytes2`,
    `emote`, `visibilityDistanceType`, `auras`) VALUES
(
    68000, 0, 0, 0, 0, 0, 0, NULL
),
(
    68001, 0, 0, 0, 1, 0, 0, NULL
),
(
    68002, 0, 0, 0, 1, 0, 3, NULL
),
(
    68003, 0, 0, 0, 1, 0, 3, NULL
),
(
    68004, 0, 0, 0, 1, 0, 0, NULL
),
(
    68005, 0, 0, 0, 1, 0, 0, NULL
),
(
    68006, 0, 0, 0, 1, 0, 0, NULL
),
(
    68007, 0, 0, 0, 1, 0, 0, NULL
),
(
    68008, 0, 0, 0, 1, 0, 0, NULL
),
(
    68009, 0, 0, 0, 1, 0, 0, NULL
);

-- Only the two marshals are persistent spawns; the instance script owns armies, waves and bosses.
DELETE FROM `creature` WHERE `guid` IN (9100000, 9100001);
INSERT INTO `creature` (
    `guid`, `id`, `map`, `zoneId`, `areaId`,
    `spawnMask`, `phaseMask`, `equipment_id`, `position_x`, `position_y`,
    `position_z`, `orientation`, `spawntimesecs`, `wander_distance`, `currentwaypoint`,
    `curhealth`, `curmana`, `MovementType`, `npcflag`, `unit_flags`,
    `dynamicflags`, `ScriptName`, `VerifiedBuild`, `CreateObject`, `Comment`) VALUES
(
    9100000, 68000, 530, 3483, 3539, 1, 1, 1, -281.0, 1038.0, 54.4, 0.0, 30, 0, 0, 1, 0, 0, 0, 0, 0, '', 0, 0,
    'Battle for the Dark Portal prototype - expedition marshal'
),
(
    9100001, 68000, 901, 5100, 5103, 1, 1, 1, -258.0, 1038.0, 54.3, 1.570796, 30, 0, 0, 1, 0, 0, 0, 0, 0, '', 0, 0,
    'Battle for the Dark Portal prototype - expedition marshal'
);

DELETE FROM `instance_template` WHERE `map` = 901;
INSERT INTO `instance_template` (
    `map`, `parent`, `script`, `allowMount`) VALUES
(
    901, 530, 'instance_dark_portal_siege', 1
);

DELETE FROM `dungeon_access_template` WHERE `id` = 200;
INSERT INTO `dungeon_access_template` (
    `id`, `map_id`, `difficulty`, `min_level`, `max_level`,
    `min_avg_item_level`, `comment`) VALUES
(
    200, 901, 0, 70, 0, 0, 'Battle for the Dark Portal - 25-player prototype'
);

DELETE FROM `creature_loot_template` WHERE `Entry` IN (68001, 68002, 68003);
INSERT INTO `creature_loot_template` (
    `Entry`, `Item`, `Reference`, `Chance`, `QuestRequired`,
    `LootMode`, `GroupId`, `MinCount`, `MaxCount`, `Comment`) VALUES
(
    68001, 29434, 0, 100, 0, 1, 0, 1, 1, 'Prototype - Badge of Justice'
),
(
    68001, 28529, 0, 0, 0, 1, 1, 1, 1, 'Prototype - existing Karazhan equipment'
),
(
    68001, 28506, 0, 0, 0, 1, 1, 1, 1, 'Prototype - existing Karazhan equipment'
),
(
    68001, 28505, 0, 0, 0, 1, 1, 1, 1, 'Prototype - existing Karazhan equipment'
),
(
    68001, 28528, 0, 0, 0, 1, 2, 1, 1, 'Prototype - existing Karazhan equipment'
),
(
    68001, 28504, 0, 0, 0, 1, 2, 1, 1, 'Prototype - existing Karazhan equipment'
),
(
    68001, 28728, 0, 0, 0, 1, 2, 1, 1, 'Prototype - existing Karazhan equipment'
),
(
    68002, 29434, 0, 100, 0, 1, 0, 1, 1, 'Prototype - Badge of Justice'
),
(
    68002, 28729, 0, 0, 0, 1, 1, 1, 1, 'Prototype - existing Karazhan equipment'
),
(
    68002, 28732, 0, 0, 0, 1, 1, 1, 1, 'Prototype - existing Karazhan equipment'
),
(
    68002, 28730, 0, 0, 0, 1, 1, 1, 1, 'Prototype - existing Karazhan equipment'
),
(
    68002, 28727, 0, 0, 0, 1, 2, 1, 1, 'Prototype - existing Karazhan equipment'
),
(
    68002, 28731, 0, 0, 0, 1, 2, 1, 1, 'Prototype - existing Karazhan equipment'
),
(
    68002, 28728, 0, 0, 0, 1, 2, 1, 1, 'Prototype - existing Karazhan equipment'
),
(
    68003, 29434, 0, 100, 0, 1, 0, 2, 2, 'Prototype - Badge of Justice'
),
(
    68003, 28764, 0, 0, 0, 1, 1, 1, 1, 'Prototype - existing Karazhan equipment'
),
(
    68003, 28765, 0, 0, 0, 1, 1, 1, 1, 'Prototype - existing Karazhan equipment'
),
(
    68003, 28766, 0, 0, 0, 1, 1, 1, 1, 'Prototype - existing Karazhan equipment'
),
(
    68003, 28767, 0, 0, 0, 1, 2, 1, 1, 'Prototype - existing Karazhan equipment'
),
(
    68003, 28768, 0, 0, 0, 1, 2, 1, 1, 'Prototype - existing Karazhan equipment'
),
(
    68003, 28770, 0, 0, 0, 1, 2, 1, 1, 'Prototype - existing Karazhan equipment'
);

-- Matching DungeonEncounter.dbc rows provide the three saved encounter credits.
DELETE FROM `instance_encounters` WHERE `entry` IN (2000, 2001, 2002);
INSERT INTO `instance_encounters` (
    `entry`, `creditType`, `creditEntry`, `lastEncounterDungeon`, `comment`) VALUES
(
    2000, 0, 68001, 0, 'Wrath-Lord Drazkul'
),
(
    2001, 0, 68002, 0, 'Infernus the Siege Breaker'
),
(
    2002, 0, 68003, 0, 'Pit Commander Vorath'
);

-- Shared briefing for the outside entrance and the battlefield marshal.
DELETE FROM `npc_text` WHERE `ID` = 68000;
INSERT INTO `npc_text` (
    `ID`, `text0_0`, `text0_1`, `Probability0`, `VerifiedBuild`) VALUES
(68000, CONCAT(
    'We hold the Dark Portal together. Assemble up to 25 combatants, including your NPCBots.$B$B',
    'This private level-70 expedition has three objectives: hold the stairs, break the infernal siege, ',
    'and defeat the Pit Commander. Speak to me at each rally point to begin the next assault.$B$B',
    'Completed objectives are saved. After a defeat, regroup with me and try the current assault again.$B$B',
    'This expedition is a prototype, and its encounters and rewards are still being tested.'
), '', 1, 0);
