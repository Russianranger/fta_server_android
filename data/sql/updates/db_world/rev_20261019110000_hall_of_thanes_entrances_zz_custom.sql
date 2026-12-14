-- Hall of Thanes: both Old Ironforge entrances share the same five-player instance landing.
-- This core loads trigger geometry from `areatrigger`, not AreaTrigger.dbc. These server rows
-- are required in addition to the matching client DBC triggers; they are not DBC overrides.
DELETE FROM `areatrigger` WHERE `entry` IN (60090, 60091, 60092);
INSERT INTO `areatrigger`
(`entry`, `map`, `x`, `y`, `z`, `radius`, `length`, `width`, `height`, `orientation`) VALUES
(60090, 0, -4822.64, -932.07, 399.04, 2.5, 0, 0, 0, 0),
(60091, 903, -110, 0, 11.045, 2.5, 0, 0, 0, 0),
(60092, 0, -4772.54, -965.09, 399.04, 2.5, 0, 0, 0, 0);

DELETE FROM `areatrigger_teleport` WHERE `ID` IN (60090, 60091, 60092);
INSERT INTO `areatrigger_teleport`
(`ID`, `Name`, `target_map`, `target_position_x`, `target_position_y`, `target_position_z`, `target_orientation`) VALUES
(60090, 'Hall of Thanes - western Old Ironforge entrance', 903, -100, 0, 11.045, 0),
(60091, 'Hall of Thanes - exit to Old Ironforge', 0, -4822.47, -937.22, 399.14, 4.712389),
(60092, 'Hall of Thanes - eastern Old Ironforge entrance', 903, -100, 0, 11.045, 0);

-- Private decoration uses the blue instance portal actually present in build 12340 (display 672).
-- Do not modify the unrelated shared portal template 19527, whose display 9527 is absent here.
REPLACE INTO `gameobject_template` (`entry`, `type`, `displayId`, `name`, `size`, `VerifiedBuild`) VALUES
(903000, 5, 672, 'Hall of Thanes Portal', 1, 12340);

DELETE FROM `gameobject` WHERE `guid` IN (9030001, 9030002, 9030003) AND `id` IN (19527, 903000);
INSERT INTO `gameobject`
(`guid`, `id`, `map`, `zoneId`, `areaId`, `spawnMask`, `phaseMask`, `position_x`, `position_y`, `position_z`,
 `orientation`, `rotation0`, `rotation1`, `rotation2`, `rotation3`, `spawntimesecs`, `animprogress`, `state`,
 `ScriptName`, `VerifiedBuild`, `Comment`) VALUES
(9030001, 903000, 0, 1537, 1537, 1, 1, -4822.64, -932.07, 399.04,
 1.570796, 0, 0, 0.7071067, 0.7071069, 300, 0, 1, '', 12340, 'Hall of Thanes western entrance'),
(9030002, 903000, 903, 51930, 51930, 1, 1, -110, 0, 11.045,
 0, 0, 0, 0, 1, 300, 0, 1, '', 12340, 'Hall of Thanes exit'),
(9030003, 903000, 0, 1537, 1537, 1, 1, -4772.54, -965.09, 399.04,
 1.570796, 0, 0, 0.7071067, 0.7071069, 300, 0, 1, '', 12340, 'Hall of Thanes eastern entrance');
