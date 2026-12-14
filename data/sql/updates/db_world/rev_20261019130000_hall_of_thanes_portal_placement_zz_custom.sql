-- Preserve the portal placements adjusted in game by the user. Trigger destinations are unchanged.
UPDATE `gameobject` SET
`position_x` = -4822.9208984375, `position_y` = -931.5216064453125, `position_z` = 399.0400085449219,
`orientation` = 1.9180471897125244, `rotation0` = 0, `rotation1` = 0,
`rotation2` = -0.8186312317848206, `rotation3` = -0.5743196606636047
WHERE `guid` = 9030001 AND `id` = 903000 AND `map` = 0;
UPDATE `gameobject` SET
`position_x` = -110, `position_y` = 0, `position_z` = 11.045000076293945,
`orientation` = 0, `rotation0` = 0, `rotation1` = 0, `rotation2` = 0, `rotation3` = 1
WHERE `guid` = 9030002 AND `id` = 903000 AND `map` = 903;
UPDATE `gameobject` SET
`position_x` = -4771.5302734375, `position_y` = -964.7000122070312, `position_z` = 399.0400085449219,
`orientation` = 0.3072127103805542, `rotation0` = 0, `rotation1` = 0,
`rotation2` = -0.1530030369758606, `rotation3` = -0.9882258176803589
WHERE `guid` = 9030003 AND `id` = 903000 AND `map` = 0;
