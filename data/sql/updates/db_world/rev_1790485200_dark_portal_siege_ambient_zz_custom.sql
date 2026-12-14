-- Battle for the Dark Portal prototype: 36 ambient NPCs around the portal and stairs only.
-- Requires rev_1790478000_dark_portal_siege_prototype_zz_custom.sql and the map 901 assets.
-- Prototype deployment: Dinklepack only. No client data or executable changes required.
-- New templates 68010-68027 and spawn GUIDs 9100100-9100135 were audited as unused.
-- Positions, facing, models, equipment and idle poses come from existing map 530 spawns.
-- NullCreatureAI is passive. Faction 35 matches the neutral marshal; unit_flags 768 copies
-- the PC/NPC immunity of portal support NPCs Brother Daniels (19447) and Quartermaster Drake (19452).
-- These independent garrison clones never enter the six-defender counter or stage/wave resets.
-- No services, rewards, original event scripts, combat auras or outdoor formation links are copied.
-- Original map 530 spawns and the existing 68000-68009 encounter templates remain unchanged.

DELETE FROM `creature_template` WHERE `entry` BETWEEN 68010 AND 68027;
INSERT INTO `creature_template` (
    `entry`, `difficulty_entry_1`, `difficulty_entry_2`, `difficulty_entry_3`, `KillCredit1`, `KillCredit2`,
    `name`, `subname`, `IconName`, `gossip_menu_id`, `minlevel`, `maxlevel`, `exp`, `faction`, `npcflag`,
    `speed_walk`, `speed_run`, `speed_swim`, `speed_flight`, `detection_range`, `rank`, `dmgschool`,
    `DamageModifier`, `BaseAttackTime`, `RangeAttackTime`, `BaseVariance`, `RangeVariance`, `unit_class`,
    `unit_flags`, `unit_flags2`, `dynamicflags`, `family`, `type`, `type_flags`, `lootid`, `pickpocketloot`,
    `skinloot`, `PetSpellDataId`, `VehicleId`, `mingold`, `maxgold`, `AIName`, `MovementType`, `HoverHeight`,
    `HealthModifier`, `ManaModifier`, `ArmorModifier`, `ExperienceModifier`, `RacialLeader`, `movementId`,
    `RegenHealth`, `CreatureImmunitiesId`, `flags_extra`, `ScriptName`, `VerifiedBuild`) VALUES
(
    68010, 0, 0, 0, 0, 0, 'Expedition Darnassian Archer', 'Portal Garrison', NULL, 0, 67, 68, 1, 35, 0, 1.0,
    1.14286, 1.0, 1.0, 30.0, 1, 0, 2.5, 2000, 2000, 1.0, 1.0, 1, 768, 2048, 0, 0, 7, 0, 0, 0, 0, 0, 0, 0, 0,
    'NullCreatureAI', 0, 1.0, 2.0, 1.0, 1.0, 0, 0, 0, 1, 0, 0, '', 0
),
(
    68011, 0, 0, 0, 0, 0, 'Expedition Darkspear Axe Thrower', 'Portal Garrison', NULL, 0, 67, 68, 1, 35, 0, 1.0,
    1.14286, 1.0, 1.0, 30.0, 1, 0, 4.4, 2000, 2000, 1.0, 1.0, 1, 768, 2048, 0, 0, 7, 0, 0, 0, 0, 0, 0, 0, 0,
    'NullCreatureAI', 0, 1.0, 2.0, 1.0, 0.975775, 0, 0, 0, 1, 0, 0, '', 0
),
(
    68012, 0, 0, 0, 0, 0, 'Expedition Stormwind Mage', 'Portal Garrison', NULL, 0, 68, 68, 1, 35, 0, 1.0, 1.14286,
    1.0, 1.0, 30.0, 1, 0, 3.0, 2000, 2000, 1.0, 1.0, 8, 768, 2048, 0, 0, 7, 0, 0, 0, 0, 0, 0, 0, 0,
    'NullCreatureAI', 0, 1.0, 2.0, 10.0, 1.0, 0, 0, 0, 1, 0, 0, '', 0
),
(
    68013, 0, 0, 0, 0, 0, 'Expedition Undercity Mage', 'Portal Garrison', NULL, 0, 68, 68, 1, 35, 0, 1.0, 1.14286,
    1.0, 1.0, 30.0, 1, 0, 3.0, 2000, 2000, 1.0, 1.0, 8, 768, 2048, 0, 0, 7, 0, 0, 0, 0, 0, 0, 0, 0,
    'NullCreatureAI', 0, 1.0, 2.0, 10.0, 1.0, 0, 0, 0, 1, 0, 0, '', 0
),
(
    68014, 0, 0, 0, 0, 0, 'Expedition Stormwind Soldier', 'Portal Garrison', NULL, 0, 67, 68, 1, 35, 0, 1.0,
    1.14286, 1.0, 1.0, 20.0, 1, 0, 2.5, 2000, 2000, 1.0, 1.0, 1, 768, 2048, 0, 0, 7, 0, 0, 0, 0, 0, 0, 0, 0,
    'NullCreatureAI', 0, 1.0, 2.0, 1.0, 1.0, 0, 0, 0, 1, 0, 0, '', 0
),
(
    68015, 0, 0, 0, 0, 0, 'Expedition Orgrimmar Grunt', 'Portal Garrison', NULL, 0, 67, 68, 1, 35, 0, 1.0, 1.14286,
    1.0, 1.0, 18.0, 1, 0, 2.5, 1250, 2000, 1.0, 1.0, 1, 768, 2048, 0, 0, 7, 0, 0, 0, 0, 0, 0, 0, 0,
    'NullCreatureAI', 0, 1.0, 2.0, 1.0, 1.0, 0, 0, 0, 1, 0, 0, '', 0
),
(
    68016, 0, 0, 0, 0, 0, 'Expedition Ironforge Paladin', 'Portal Garrison', NULL, 0, 67, 68, 1, 35, 0, 1.0,
    1.14286, 1.0, 1.0, 20.0, 1, 0, 3.0, 2000, 2000, 1.0, 1.0, 2, 768, 2048, 0, 0, 7, 0, 0, 0, 0, 0, 0, 0, 0,
    'NullCreatureAI', 0, 1.0, 2.5, 10.0, 1.0, 0, 0, 0, 1, 0, 0, '', 0
),
(
    68017, 0, 0, 0, 0, 0, 'Expedition Orgrimmar Shaman', 'Portal Garrison', NULL, 0, 67, 68, 1, 35, 0, 1.0,
    1.14286, 1.0, 1.0, 20.0, 1, 0, 2.0, 2000, 2000, 1.0, 1.0, 2, 768, 2048, 0, 0, 7, 0, 0, 0, 0, 0, 0, 0, 0,
    'NullCreatureAI', 0, 1.0, 1.5, 10.0, 1.0, 0, 0, 0, 1, 0, 0, '', 0
),
(
    68018, 0, 0, 0, 0, 0, 'Expedition Gnomeregan Conjuror', 'Portal Garrison', NULL, 0, 70, 70, 1, 35, 0, 1.0,
    1.14286, 1.0, 1.0, 20.0, 1, 0, 2.0, 2000, 2000, 1.0, 1.0, 2, 768, 2048, 0, 0, 7, 0, 0, 0, 0, 0, 0, 0, 0,
    'NullCreatureAI', 0, 1.0, 10.0, 10.0, 1.0, 0, 0, 0, 1, 0, 0, '', 0
),
(
    68019, 0, 0, 0, 0, 0, 'Expedition Silvermoon Magister', 'Portal Garrison', NULL, 0, 70, 70, 1, 35, 0, 1.0,
    1.14286, 1.0, 1.0, 20.0, 1, 0, 2.0, 2000, 2000, 1.0, 1.0, 2, 768, 2048, 0, 0, 7, 0, 0, 0, 0, 0, 0, 0, 0,
    'NullCreatureAI', 0, 1.0, 10.0, 10.0, 1.0, 0, 0, 121, 1, 0, 0, '', 0
),
(
    68020, 0, 0, 0, 0, 0, 'Expedition Peasant Worker', 'Portal Garrison', NULL, 0, 55, 55, 0, 35, 0, 1.0, 1.14286,
    1.0, 1.0, 20.0, 0, 0, 0.7, 2000, 2000, 1.0, 1.0, 1, 768, 2048, 0, 0, 10, 0, 0, 0, 0, 0, 0, 0, 0,
    'NullCreatureAI', 0, 1.0, 2.0, 1.0, 1.0, 0, 0, 0, 1, 0, 0, '', 0
),
(
    68021, 0, 0, 0, 0, 0, 'Expedition Orgrimmar Peon', 'Portal Garrison', NULL, 0, 50, 51, 0, 35, 0, 1.0, 1.14286,
    1.0, 1.0, 20.0, 0, 0, 0.7, 2000, 2000, 1.0, 1.0, 1, 768, 2048, 0, 0, 7, 0, 0, 0, 0, 0, 0, 0, 0,
    'NullCreatureAI', 0, 1.0, 1.0, 1.0, 1.0, 0, 0, 0, 1, 0, 0, '', 0
),
(
    68022, 0, 0, 0, 0, 0, 'Expedition Field Medic', 'Portal Garrison', NULL, 0, 55, 55, 0, 35, 0, 1.0, 1.14286,
    1.0, 1.0, 20.0, 0, 0, 1.0, 1000, 2000, 1.0, 1.0, 1, 768, 2048, 0, 0, 7, 0, 0, 0, 0, 0, 0, 0, 0,
    'NullCreatureAI', 0, 1.0, 1.2, 1.0, 1.0, 0, 0, 0, 1, 0, 0, '', 0
),
(
    68023, 0, 0, 0, 0, 0, 'Expedition Dark Cleric', 'Portal Garrison', NULL, 0, 68, 68, 1, 35, 0, 1.0, 1.14286,
    1.0, 1.0, 20.0, 0, 0, 1.0, 2000, 2000, 1.0, 1.0, 8, 768, 2048, 0, 0, 7, 0, 0, 0, 0, 0, 0, 0, 0,
    'NullCreatureAI', 0, 1.0, 1.0, 1.0, 1.0, 0, 0, 0, 1, 0, 0, '', 0
),
(
    68024, 0, 0, 0, 0, 0, 'Expedition Wounded Stormwind Infantry', 'Portal Garrison', NULL, 0, 57, 58, 0, 35, 0,
    1.0, 1.14286, 1.0, 1.0, 20.0, 0, 0, 0.6, 2000, 2000, 1.0, 1.0, 1, 768, 2048, 0, 0, 7, 0, 0, 0, 0, 0, 0, 0, 0,
    'NullCreatureAI', 0, 1.0, 1.0, 1.0, 1.0, 0, 0, 0, 1, 0, 0, '', 0
),
(
    68025, 0, 0, 0, 0, 0, 'Expedition Injured Grunt', 'Portal Garrison', NULL, 0, 57, 58, 0, 35, 0, 1.0, 1.14286,
    1.0, 1.0, 20.0, 0, 0, 1.0, 2000, 2000, 1.0, 1.0, 1, 768, 2048, 0, 0, 7, 0, 0, 0, 0, 0, 0, 0, 0,
    'NullCreatureAI', 0, 1.0, 3.0, 1.0, 1.0, 0, 0, 0, 1, 0, 0, '', 0
),
(
    68026, 0, 0, 0, 0, 0, 'Expedition Quartermaster', 'Portal Garrison', NULL, 0, 65, 65, 1, 35, 0, 1.0, 1.14286,
    1.0, 1.0, 20.0, 0, 0, 1.0, 2000, 2000, 1.0, 1.0, 1, 768, 2048, 0, 0, 7, 0, 0, 0, 0, 0, 0, 0, 0,
    'NullCreatureAI', 0, 1.0, 1.0, 1.0, 1.0, 0, 0, 0, 1, 0, 0, '', 0
),
(
    68027, 0, 0, 0, 0, 0, 'Expedition Supply Officer', 'Portal Garrison', NULL, 0, 65, 65, 1, 35, 0, 1.0, 1.14286,
    1.0, 1.0, 20.0, 0, 0, 1.0, 2000, 2000, 1.0, 1.0, 1, 768, 2048, 0, 0, 7, 0, 0, 0, 0, 0, 0, 0, 0,
    'NullCreatureAI', 0, 1.0, 1.0, 1.0, 1.0, 0, 0, 0, 1, 0, 0, '', 0
);

DELETE FROM `creature_template_model` WHERE `CreatureID` BETWEEN 68010 AND 68027;
INSERT INTO `creature_template_model` (
    `CreatureID`, `Idx`, `CreatureDisplayID`, `DisplayScale`, `Probability`, `VerifiedBuild`) VALUES
(
    68014, 0, 3167, 1.0, 1.0, 12340
),
(
    68014, 1, 5446, 1.0, 1.0, 12340
),
(
    68012, 0, 18452, 1.0, 1.0, 12340
),
(
    68012, 1, 18453, 1.0, 1.0, 12340
),
(
    68015, 0, 4259, 1.0, 1.0, 12340
),
(
    68015, 1, 4260, 1.0, 1.0, 12340
),
(
    68015, 2, 4601, 1.0, 1.0, 12340
),
(
    68015, 3, 4602, 1.0, 1.0, 12340
),
(
    68010, 0, 2306, 1.0, 1.0, 51831
),
(
    68010, 1, 14613, 1.0, 1.0, 51831
),
(
    68010, 2, 14614, 1.0, 1.0, 51831
),
(
    68010, 3, 14615, 1.0, 1.0, 51831
),
(
    68011, 0, 15574, 1.0, 1.0, 51831
),
(
    68011, 1, 15577, 1.0, 1.0, 51831
),
(
    68011, 2, 15578, 1.0, 1.0, 51831
),
(
    68011, 3, 15579, 1.0, 1.0, 51831
),
(
    68013, 0, 18454, 1.0, 1.0, 51831
),
(
    68013, 1, 18455, 1.0, 1.0, 51831
),
(
    68017, 0, 18408, 1.0, 1.0, 12340
),
(
    68017, 1, 18456, 1.0, 1.0, 12340
),
(
    68016, 0, 18457, 1.0, 1.0, 51831
),
(
    68016, 1, 18458, 1.0, 1.0, 51831
),
(
    68019, 0, 19792, 1.0, 1.0, 51831
),
(
    68018, 0, 10215, 1.0, 1.0, 51831
),
(
    68021, 0, 16310, 1.0, 1.0, 51831
),
(
    68021, 1, 16312, 1.0, 1.0, 51831
),
(
    68025, 0, 4259, 1.0, 1.0, 12340
),
(
    68025, 1, 4602, 1.0, 1.0, 12340
),
(
    68025, 2, 16307, 1.0, 1.0, 12340
),
(
    68025, 3, 16308, 1.0, 1.0, 12340
),
(
    68023, 0, 1602, 1.0, 1.0, 51831
),
(
    68027, 0, 1377, 1.0, 1.0, 51831
),
(
    68020, 0, 18889, 1.0, 1.0, 51831
),
(
    68020, 1, 18890, 1.0, 1.0, 51831
),
(
    68022, 0, 18893, 1.0, 1.0, 51831
),
(
    68026, 0, 3336, 1.0, 1.0, 51831
),
(
    68024, 0, 20741, 1.0, 1.0, 51831
),
(
    68024, 1, 20742, 1.0, 1.0, 51831
),
(
    68024, 2, 20740, 1.0, 1.0, 51831
);

DELETE FROM `creature_equip_template` WHERE `CreatureID` BETWEEN 68010 AND 68027;
INSERT INTO `creature_equip_template` (
    `CreatureID`, `ID`, `ItemID1`, `ItemID2`, `ItemID3`, `VerifiedBuild`) VALUES
(
    68014, 1, 1899, 143, 0, 18019
),
(
    68012, 1, 14873, 0, 0, 18019
),
(
    68015, 1, 5289, 0, 0, 18019
),
(
    68010, 1, 0, 0, 14105, 18019
),
(
    68011, 1, 0, 0, 28023, 18019
),
(
    68013, 1, 13050, 0, 0, 18019
),
(
    68017, 1, 5600, 11505, 0, 18019
),
(
    68016, 1, 14082, 0, 0, 18019
),
(
    68018, 1, 6230, 0, 0, 18019
),
(
    68021, 1, 1903, 0, 0, 1
),
(
    68020, 1, 1903, 0, 0, 1
);

DELETE FROM `creature_template_addon` WHERE `entry` BETWEEN 68010 AND 68027;
INSERT INTO `creature_template_addon` (
    `entry`, `path_id`, `mount`, `bytes1`, `bytes2`, `emote`, `visibilityDistanceType`, `auras`) VALUES
(
    68014, 0, 0, 0, 1, 333, 0, NULL
),
(
    68012, 0, 0, 0, 1, 0, 0, NULL
),
(
    68015, 0, 0, 0, 1, 333, 0, NULL
),
(
    68010, 0, 0, 0, 2, 0, 0, NULL
),
(
    68011, 0, 0, 0, 2, 0, 0, NULL
),
(
    68013, 0, 0, 0, 1, 0, 0, NULL
),
(
    68017, 0, 0, 0, 1, 333, 0, NULL
),
(
    68016, 0, 0, 0, 1, 333, 0, NULL
),
(
    68019, 0, 0, 0, 1, 0, 0, NULL
),
(
    68018, 0, 0, 0, 1, 0, 0, NULL
),
(
    68021, 0, 0, 0, 1, 69, 0, NULL
),
(
    68025, 0, 0, 7, 1, 0, 0, NULL
),
(
    68023, 0, 0, 0, 1, 0, 0, NULL
),
(
    68027, 0, 0, 0, 1, 0, 0, NULL
),
(
    68020, 0, 0, 0, 1, 173, 0, NULL
),
(
    68022, 0, 0, 0, 1, 0, 0, NULL
),
(
    68026, 0, 0, 0, 1, 0, 0, NULL
),
(
    68024, 0, 0, 1, 1, 0, 0, NULL
);

DELETE FROM `creature` WHERE `guid` BETWEEN 9100100 AND 9100135 AND `map` = 901;
INSERT INTO `creature` (
    `guid`, `id`, `map`, `zoneId`, `areaId`, `spawnMask`, `phaseMask`, `equipment_id`, `position_x`, `position_y`,
    `position_z`, `orientation`, `spawntimesecs`, `wander_distance`, `currentwaypoint`, `curhealth`, `curmana`,
    `MovementType`, `npcflag`, `unit_flags`, `dynamicflags`, `ScriptName`, `VerifiedBuild`, `CreateObject`,
    `Comment`) VALUES
(
    9100100, 68010, 901, 5100, 5103, 1, 1, 1, -269.932, 1083.3, 48.3159, 1.5708, 300, 0, 0, 12652, 0, 0, 0, 0, 0,
    '', 0, 0, 'Dark Portal siege ambient - Hellfire source spawn 68112'
),
(
    9100101, 68010, 901, 5100, 5103, 1, 1, 1, -265.322, 1083.37, 48.3161, 1.5708, 300, 0, 0, 12652, 0, 0, 0, 0, 0,
    '', 0, 0, 'Dark Portal siege ambient - Hellfire source spawn 68115'
),
(
    9100102, 68010, 901, 5100, 5103, 1, 1, 1, -260.593, 1083.48, 48.1924, 1.5708, 300, 0, 0, 12652, 0, 0, 0, 0, 0,
    '', 0, 0, 'Dark Portal siege ambient - Hellfire source spawn 68114'
),
(
    9100103, 68011, 901, 5100, 5103, 1, 1, 1, -239.247, 1084.99, 47.4066, 1.5708, 300, 0, 0, 12652, 0, 0, 0, 0, 0,
    '', 0, 0, 'Dark Portal siege ambient - Hellfire source spawn 68126'
),
(
    9100104, 68011, 901, 5100, 5103, 1, 1, 1, -235.748, 1085.1, 47.3696, 1.5708, 300, 0, 0, 12652, 0, 0, 0, 0, 0,
    '', 0, 0, 'Dark Portal siege ambient - Hellfire source spawn 68123'
),
(
    9100105, 68011, 901, 5100, 5103, 1, 1, 1, -232.25, 1085.21, 47.3327, 1.5708, 300, 0, 0, 12652, 0, 0, 0, 0, 0,
    '', 0, 0, 'Dark Portal siege ambient - Hellfire source spawn 68122'
),
(
    9100106, 68012, 901, 5100, 5103, 1, 1, 1, -272.632, 1075.0, 54.3557, 1.5708, 300, 0, 0, 9160, 68820, 0, 0, 0,
    0, '', 0, 0, 'Dark Portal siege ambient - Hellfire source spawn 68015'
),
(
    9100107, 68012, 901, 5100, 5103, 1, 1, 1, -275.911, 1083.75, 54.3343, 1.5708, 300, 0, 0, 9160, 68820, 0, 0, 0,
    0, '', 0, 0, 'Dark Portal siege ambient - Hellfire source spawn 68016'
),
(
    9100108, 68013, 901, 5100, 5103, 1, 1, 1, -228.478, 1074.47, 54.3336, 2.51033, 300, 0, 0, 9160, 68820, 0, 0, 0,
    0, '', 0, 0, 'Dark Portal siege ambient - Hellfire source spawn 68128'
),
(
    9100109, 68013, 901, 5100, 5103, 1, 1, 1, -225.987, 1083.23, 54.3374, 2.71726, 300, 0, 0, 9160, 68820, 0, 0, 0,
    0, '', 0, 0, 'Dark Portal siege ambient - Hellfire source spawn 68127'
),
(
    9100110, 68014, 901, 5100, 5103, 1, 1, 1, -272.049, 1097.78, 42.0366, 1.5708, 300, 0, 0, 12652, 0, 0, 0, 0, 0,
    '', 0, 0, 'Dark Portal siege ambient - Hellfire source spawn 68011'
),
(
    9100111, 68014, 901, 5100, 5103, 1, 1, 1, -267.365, 1098.02, 41.8145, 1.5708, 300, 0, 0, 12652, 0, 0, 0, 0, 0,
    '', 0, 0, 'Dark Portal siege ambient - Hellfire source spawn 68010'
),
(
    9100112, 68015, 901, 5100, 5103, 1, 1, 1, -233.684, 1098.06, 41.7682, 1.5708, 300, 0, 0, 12652, 0, 0, 0, 0, 0,
    '', 0, 0, 'Dark Portal siege ambient - Hellfire source spawn 68024'
),
(
    9100113, 68015, 901, 5100, 5103, 1, 1, 1, -229.442, 1098.11, 41.7682, 1.5708, 300, 0, 0, 12652, 0, 0, 0, 0, 0,
    '', 0, 0, 'Dark Portal siege ambient - Hellfire source spawn 68017'
),
(
    9100114, 68016, 901, 5100, 5103, 1, 1, 1, -265.912, 1092.97, 41.8355, 1.5708, 300, 0, 0, 12650, 29330, 0, 0, 0,
    0, '', 0, 0, 'Dark Portal siege ambient - Hellfire source spawn 68262'
),
(
    9100115, 68016, 901, 5100, 5103, 1, 1, 1, -261.812, 1092.96, 41.9816, 1.5708, 300, 0, 0, 12650, 29330, 0, 0, 0,
    0, '', 0, 0, 'Dark Portal siege ambient - Hellfire source spawn 68265'
),
(
    9100116, 68017, 901, 5100, 5103, 1, 1, 1, -231.307, 1094.23, 41.7682, 1.5708, 300, 0, 0, 7590, 29330, 0, 0, 0,
    0, '', 0, 0, 'Dark Portal siege ambient - Hellfire source spawn 86070'
),
(
    9100117, 68017, 901, 5100, 5103, 1, 1, 1, -236.089, 1094.24, 41.7682, 1.5708, 300, 0, 0, 7590, 29330, 0, 0, 0,
    0, '', 0, 0, 'Dark Portal siege ambient - Hellfire source spawn 86071'
),
(
    9100118, 68018, 901, 5100, 5103, 1, 1, 1, -342.73, 962.337, 54.366, 0.034907, 300, 0, 0, 55890, 31550, 0, 0, 0,
    0, '', 0, 0, 'Dark Portal siege ambient - Hellfire source spawn 68318'
),
(
    9100119, 68018, 901, 5100, 5103, 1, 1, 1, -331.704, 962.338, 54.3824, 3.15905, 300, 0, 0, 55890, 31550, 0, 0,
    0, 0, '', 0, 0, 'Dark Portal siege ambient - Hellfire source spawn 68317'
),
(
    9100120, 68019, 901, 5100, 5103, 1, 1, 0, -167.153, 963.885, 54.3764, 0.017453, 300, 0, 0, 55890, 31550, 0, 0,
    0, 0, '', 0, 0, 'Dark Portal siege ambient - Hellfire source spawn 68316'
),
(
    9100121, 68019, 901, 5100, 5103, 1, 1, 0, -156.077, 965.009, 54.3643, 3.40339, 300, 0, 0, 55890, 31550, 0, 0,
    0, 0, '', 0, 0, 'Dark Portal siege ambient - Hellfire source spawn 68315'
),
(
    9100122, 68020, 901, 5100, 5103, 1, 1, 1, -348.094, 989.834, 54.325, 3.28122, 300, 0, 0, 5228, 0, 0, 0, 0, 0,
    '', 0, 0, 'Dark Portal siege ambient - Hellfire source spawn 69635'
),
(
    9100123, 68020, 901, 5100, 5103, 1, 1, 1, -340.292, 997.676, 54.3519, 0.244346, 300, 0, 0, 5228, 0, 0, 0, 0, 0,
    '', 0, 0, 'Dark Portal siege ambient - Hellfire source spawn 69637'
),
(
    9100124, 68020, 901, 5100, 5103, 1, 1, 1, -331.22, 1003.41, 54.3701, 3.61283, 300, 0, 0, 5228, 0, 0, 0, 0, 0,
    '', 0, 0, 'Dark Portal siege ambient - Hellfire source spawn 69638'
),
(
    9100125, 68021, 901, 5100, 5103, 1, 1, 1, -158.892, 982.346, 54.372, 1.39626, 300, 0, 0, 2215, 0, 0, 0, 0, 0,
    '', 0, 0, 'Dark Portal siege ambient - Hellfire source spawn 69487'
),
(
    9100126, 68021, 901, 5100, 5103, 1, 1, 1, -180.787, 983.169, 54.381, 0.139626, 300, 0, 0, 2215, 0, 0, 0, 0, 0,
    '', 0, 0, 'Dark Portal siege ambient - Hellfire source spawn 69486'
),
(
    9100127, 68021, 901, 5100, 5103, 1, 1, 1, -183.589, 986.225, 54.383, 3.88686, 300, 0, 0, 2215, 0, 0, 0, 0, 0,
    '', 0, 0, 'Dark Portal siege ambient - Hellfire source spawn 69483'
),
(
    9100128, 68022, 901, 5100, 5103, 1, 1, 0, -369.141, 977.486, 54.1879, 3.99375, 300, 0, 0, 3137, 0, 0, 0, 0, 0,
    '', 0, 0, 'Dark Portal siege ambient - Hellfire source spawn 69643'
),
(
    9100129, 68023, 901, 5100, 5103, 1, 1, 0, -140.467, 982.053, 54.2479, 2.32129, 300, 0, 0, 4580, 6882, 0, 0, 0,
    0, '', 0, 0, 'Dark Portal siege ambient - Hellfire source spawn 69505'
),
(
    9100130, 68024, 901, 5100, 5103, 1, 1, 0, -360.984, 966.723, 54.3109, 1.0472, 300, 0, 0, 2784, 0, 0, 0, 0, 0,
    '', 0, 0, 'Dark Portal siege ambient - Hellfire source spawn 70046'
),
(
    9100131, 68024, 901, 5100, 5103, 1, 1, 0, -359.89, 974.222, 54.3196, 0.959931, 300, 0, 0, 2784, 0, 0, 0, 0, 0,
    '', 0, 0, 'Dark Portal siege ambient - Hellfire source spawn 70047'
),
(
    9100132, 68025, 901, 5100, 5103, 1, 1, 0, -134.761, 1027.76, 54.2358, 1.06465, 300, 0, 0, 8352, 0, 0, 0, 0, 0,
    '', 0, 0, 'Dark Portal siege ambient - Hellfire source spawn 69493'
),
(
    9100133, 68025, 901, 5100, 5103, 1, 1, 0, -132.742, 1026.0, 54.2345, 4.17134, 300, 0, 0, 8352, 0, 0, 0, 0, 0,
    '', 0, 0, 'Dark Portal siege ambient - Hellfire source spawn 69494'
),
(
    9100134, 68026, 901, 5100, 5103, 1, 1, 0, -320.57, 974.388, 54.3557, 2.16421, 300, 0, 0, 5914, 0, 0, 0, 0, 0,
    '', 0, 0, 'Dark Portal siege ambient - Hellfire source spawn 69667'
),
(
    9100135, 68027, 901, 5100, 5103, 1, 1, 0, -182.049, 1000.29, 54.4135, 0.349066, 300, 0, 0, 5914, 0, 0, 0, 0, 0,
    '', 0, 0, 'Dark Portal siege ambient - Hellfire source spawn 69506'
);

DELETE FROM `creature_addon` WHERE `guid` BETWEEN 9100100 AND 9100135;
INSERT INTO `creature_addon` (
    `guid`, `path_id`, `mount`, `bytes1`, `bytes2`, `emote`, `visibilityDistanceType`, `auras`) VALUES
(
    9100123, 0, 0, 0, 1, 69, 0, NULL
),
(
    9100124, 0, 0, 0, 1, 69, 0, NULL
),
(
    9100126, 0, 0, 0, 1, 0, 0, NULL
),
(
    9100127, 0, 0, 0, 1, 69, 0, NULL
),
(
    9100130, 0, 0, 1, 1, 0, 0, NULL
),
(
    9100132, 0, 0, 7, 1, 0, 0, NULL
),
(
    9100133, 0, 0, 3, 1, 0, 0, NULL
);
