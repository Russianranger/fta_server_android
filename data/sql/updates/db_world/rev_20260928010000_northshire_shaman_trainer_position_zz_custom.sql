-- Carry the current Dinklepack placement into upgrades from the September 25 release.
-- Match both the custom spawn GUID and trainer entry; preserve all other spawn settings.
UPDATE `creature` SET `position_x` = -8907.576171875,
    `position_y` = -212.89260864257812,
    `position_z` = 82.12008666992188,
    `orientation` = 2.698751926422119
WHERE `guid` = 6100000 AND `id` = 17089;
