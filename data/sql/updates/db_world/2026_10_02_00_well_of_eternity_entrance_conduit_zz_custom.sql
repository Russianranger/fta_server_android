-- Keep the post-Peroth'arn conduit at his authored home. The instance gates visibility on his death.
UPDATE `gameobject` AS `go`
INNER JOIN `creature` AS `boss` ON `boss`.`guid` = 9390001 AND `boss`.`id` = 939001 AND `boss`.`map` = 939 SET
    `go`.`position_x` = `boss`.`position_x`, `go`.`position_y` = `boss`.`position_y`,
    `go`.`position_z` = `boss`.`position_z`, `go`.`orientation` = `boss`.`orientation`,
    `go`.`rotation0` = 0, `go`.`rotation1` = 0,
    `go`.`rotation2` = SIN(`boss`.`orientation` / 2), `go`.`rotation3` = COS(`boss`.`orientation` / 2)
WHERE `go`.`guid` = 9390101 AND `go`.`id` = 939000 AND `go`.`map` = 939;

-- Both existing Well of Eternity aliases enter beside Nozdormu rather than bypassing the courtyard.
UPDATE `game_tele` SET
    `position_x` = 3238.55, `position_y` = -4998.39, `position_z` = 194.093, `orientation` = 2.35619
WHERE `id` IN (2027, 2028) AND `map` = 939 AND `name` IN ('WellOfEternityRaid', 'wellofeternity');
