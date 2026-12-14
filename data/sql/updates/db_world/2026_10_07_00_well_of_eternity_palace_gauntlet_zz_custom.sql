-- Well of Eternity: three bridge packs and the palace handmaidens, scaled for the level-70 raid.
-- Original ramp/terrace coordinates: CPP TDB434.22011 creature spawns on map 939.
-- Mechanics reference: Project-Neltharion boss_queen_azshara.cpp and native NPC spell data.
-- Reuses installed WotLK/FTA Highborne displays and spells; no client DBC changes are required.
-- Apply alongside the matching palace AI source after rebuilding worldserver.
-- Template replacement is intentional and limited to these four new custom identities.
START TRANSACTION;

DELETE FROM `creature_template` WHERE `entry` IN (939037, 939038, 939039, 939040);
INSERT INTO `creature_template` (
  `entry`, `name`, `subname`, `minlevel`, `maxlevel`, `exp`, `faction`, `npcflag`, `rank`, `unit_class`, `type`,
  `speed_walk`, `speed_run`, `BaseAttackTime`, `RangeAttackTime`, `DamageModifier`, `HealthModifier`,
  `ManaModifier`, `ArmorModifier`, `ExperienceModifier`, `RegenHealth`, `lootid`, `mingold`, `maxgold`,
  `CreatureImmunitiesId`, `flags_extra`, `AIName`, `ScriptName`, `VerifiedBuild`
) VALUES
(
  939037, 'Eternal Champion', 'The Queen''s Royal Guard', 71, 71, 1, 14, 0, 1, 1, 7, 1, 1.14286,
  2000, 2000, 5.5, 9.05166411, 1, 1, 0, 1, 0, 0, 0, 0, 0, '', 'npc_fta_eternal_champion', 12340
),
(
  939038, 'Enchanted Highmistress', 'The Queen''s Royal Guard', 71, 71, 1, 14, 0, 1, 8, 7, 1, 1.14286,
  2000, 2000, 3, 8.95166103, 8, 1, 0, 1, 0, 0, 0, 0, 0, '', 'npc_fta_enchanted_highmistress', 12340
),
(
  939039, 'Royal Handmaiden', 'The Queen''s Court', 71, 71, 1, 14, 0, 1, 8, 7, 1, 1.14286,
  2000, 2000, 3, 8.95166103, 8, 1, 0, 1, 0, 0, 0, 0, 0, '', 'npc_fta_royal_handmaiden', 12340
),
(
  939040, 'Enchanted Reflection', '', 71, 71, 1, 14, 0, 0, 8, 7, 1, 1.14286,
  2000, 2000, 0, 2.98388701, 8, 1, 0, 0, 0, 0, 0, 0, 0, '', 'npc_fta_enchanted_reflection', 12340
);

DELETE FROM `creature_template_model` WHERE `CreatureID` IN (939037, 939038, 939039, 939040);
INSERT INTO `creature_template_model` (
  `CreatureID`, `Idx`, `CreatureDisplayID`, `DisplayScale`, `Probability`, `VerifiedBuild`
) VALUES
(939037, 0, 939007, 0.59, 1, 12340),
(939038, 0, 11208, 1.3, 1, 12340),
(939039, 0, 14410, 1.3, 1, 12340),
(939040, 0, 11208, 1.3, 1, 12340);

DELETE FROM `creature_equip_template` WHERE `CreatureID` = 939037;
INSERT INTO `creature_equip_template` (`CreatureID`, `ID`, `ItemID1`, `ItemID2`, `ItemID3`, `VerifiedBuild`)
VALUES (939037, 1, 29993, 0, 0, 12340);

-- Preserve the first pull's bridge position. Restore both missing ramp packs to native walkable positions.
-- Only the seven old palace-approach spawns and one previously unused raid spawn are owned here.
DELETE FROM `creature` WHERE `map` = 939 AND (`guid` BETWEEN 9390030 AND 9390036 OR `guid` = 9390040);
INSERT INTO `creature` (
  `guid`, `id`, `map`, `zoneId`, `areaId`, `spawnMask`, `phaseMask`, `equipment_id`, `position_x`, `position_y`,
  `position_z`, `orientation`, `spawntimesecs`, `wander_distance`, `curhealth`, `curmana`, `MovementType`,
  `VerifiedBuild`, `Comment`
) VALUES
(9390030, 939037, 939, 0, 0, 1, 1, 1, 3460.27, -5080.96, 213.648, 2.14675, 604800, 0, 65000, 0, 0, 12340,
  'FTA Well of Eternity bridge pack 1'),
(9390031, 939037, 939, 0, 0, 1, 1, 1, 3454.30, -5084.91, 213.680, 2.14675, 604800, 0, 65000, 0, 0, 12340,
  'FTA Well of Eternity bridge pack 1'),
(9390032, 939038, 939, 0, 0, 1, 1, 0, 3547.15, -5051.16, 216.884, 6.10994, 604800, 0, 45000, 0, 0, 12340,
  'FTA Well of Eternity bridge pack 2'),
(9390033, 939037, 939, 0, 0, 1, 1, 1, 3550.69, -5046.04, 217.297, 2.96848, 604800, 0, 65000, 0, 0, 12340,
  'FTA Well of Eternity bridge pack 2'),
(9390034, 939038, 939, 0, 0, 1, 1, 0, 3590.26, -5145.58, 236.875, 4.24874, 604800, 0, 45000, 0, 0, 12340,
  'FTA Well of Eternity bridge pack 3'),
(9390040, 939037, 939, 0, 0, 1, 1, 1, 3600.16, -5137.16, 235.116, 1.21452, 604800, 0, 65000, 0, 0, 12340,
  'FTA Well of Eternity bridge pack 3'),
(9390035, 939039, 939, 0, 0, 1, 1, 0, 3536.25, -5201.64, 236.372, 0.567957, 604800, 0, 45000, 0, 0, 12340,
  'FTA Well of Eternity palace handmaidens'),
(9390036, 939039, 939, 0, 0, 1, 1, 0, 3533.57, -5197.41, 236.370, 0.566734, 604800, 0, 45000, 0, 0, 12340,
  'FTA Well of Eternity palace handmaidens');

COMMIT;
