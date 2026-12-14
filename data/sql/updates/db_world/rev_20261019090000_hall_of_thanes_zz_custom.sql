-- Hall of Thanes: level 30, normal five-player dungeon framework on custom map 903.
-- Map, difficulty, area, trigger, LFG and graveyard definitions are supplied by the matching native DBCs.
-- Encounter content is intentionally empty; the core instance script provides its future attachment point.

DELETE FROM `instance_template` WHERE `map` = 903;
INSERT INTO `instance_template` (`map`, `parent`, `script`, `allowMount`) VALUES
(903, 0, 'instance_hall_of_thanes', 0);

DELETE FROM `dungeon_access_template` WHERE `id` = 203 AND `map_id` = 903;
INSERT INTO `dungeon_access_template`
(`id`, `map_id`, `difficulty`, `min_level`, `max_level`, `min_avg_item_level`, `comment`) VALUES
(203, 903, 0, 30, 0, 0, 'Hall of Thanes - level 30, five players, normal difficulty');

DELETE FROM `areatrigger_teleport` WHERE `ID` IN (60090, 60091);
INSERT INTO `areatrigger_teleport`
(`ID`, `Name`, `target_map`, `target_position_x`, `target_position_y`, `target_position_z`, `target_orientation`) VALUES
(60090, 'Hall of Thanes - entrance from Old Ironforge', 903, -100, 0, 11.045, 0),
(60091, 'Hall of Thanes - exit to Old Ironforge', 0, -4822.47, -937.22, 399.14, 4.712389);

DELETE FROM `lfg_dungeon_template` WHERE `dungeonId` = 1002;
INSERT INTO `lfg_dungeon_template`
(`dungeonId`, `name`, `position_x`, `position_y`, `position_z`, `orientation`, `VerifiedBuild`) VALUES
(1002, 'Hall of Thanes', -100, 0, 11.045, 0, 12340);

DELETE FROM `graveyard_zone` WHERE `ID` = 9030 AND `GhostZone` = 51930;
INSERT INTO `graveyard_zone` (`ID`, `GhostZone`, `Faction`, `Comment`) VALUES
(9030, 51930, 0, 'Hall of Thanes - neutral ghost return beside the Old Ironforge entrance');

DELETE FROM `game_graveyard` WHERE `ID` = 9030;
INSERT INTO `game_graveyard` (`ID`, `Map`, `x`, `y`, `z`, `Comment`) VALUES
(9030, 0, -4822.47, -937.22, 399.14, 'Hall of Thanes entrance');

-- Existing native blue instance-portal decoration. Area triggers handle actual instance access.
DELETE FROM `gameobject` WHERE `guid` IN (9030001, 9030002) AND `id` = 19527;
INSERT INTO `gameobject`
(`guid`, `id`, `map`, `zoneId`, `areaId`, `spawnMask`, `phaseMask`, `position_x`, `position_y`, `position_z`,
 `orientation`, `rotation0`, `rotation1`, `rotation2`, `rotation3`, `spawntimesecs`, `animprogress`, `state`,
 `ScriptName`, `VerifiedBuild`, `Comment`) VALUES
(9030001, 19527, 0, 1537, 1537, 1, 1, -4822.47, -932.22, 399.04,
 1.570796, 0, 0, 0.7071067, 0.7071069, 300, 0, 1, '', 12340, 'Hall of Thanes entrance'),
(9030002, 19527, 903, 51930, 51930, 1, 1, -110, 0, 11.045,
 0, 0, 0, 0, 1, 300, 0, 1, '', 12340, 'Hall of Thanes exit');
