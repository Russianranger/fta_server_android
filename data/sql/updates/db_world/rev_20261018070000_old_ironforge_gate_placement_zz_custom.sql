-- Preserve the original stairway gate's native pivot, heading, quaternion and closed state.
-- The template uses native milliseconds and closes again ten seconds after opening.
UPDATE `gameobject_template` SET `Data2` = 10000 WHERE `entry` = 900950 AND `type` = 0 AND `Data1` = 1863;

DELETE FROM `gameobject` WHERE `guid` = 9903608 AND `id` = 900950;
INSERT INTO `gameobject` (`guid`, `id`, `map`, `zoneId`, `areaId`, `spawnMask`, `phaseMask`, `position_x`,
    `position_y`, `position_z`, `orientation`, `rotation0`, `rotation1`, `rotation2`, `rotation3`,
    `spawntimesecs`, `animprogress`, `state`, `ScriptName`, `VerifiedBuild`, `Comment`) VALUES
(9903608, 900950, 0, 0, 0, 1, 1, -4842.931640625, -1061.818359375, 502.14251708984375, 1.3526301383972168,
    0, 0, 0.6259234547615051, 0.7798845171928406, 300, 0, 1, '', 12340, 'Old Ironforge keyed stairway gate');
