-- Place the Battle for the Dark Portal passage keeper on the upper Outland approach.
-- Keep the custom spawn ID stable so existing gossip and graveyard routing still find her.
DELETE FROM `creature` WHERE `guid` = 9100000 AND `map` = 530 AND `id` IN (68000, 68028);
INSERT INTO `creature` (
    `guid`, `id`, `map`, `zoneId`, `areaId`,
    `spawnMask`, `phaseMask`, `equipment_id`, `position_x`, `position_y`,
    `position_z`, `orientation`, `spawntimesecs`, `wander_distance`, `currentwaypoint`,
    `curhealth`, `curmana`, `MovementType`, `npcflag`, `unit_flags`,
    `dynamicflags`, `ScriptName`, `VerifiedBuild`, `CreateObject`, `Comment`) VALUES
(
    9100000, 68028, 530, 3483, 3539, 1, 1, 1, -264.77, 964.45, 84.36, 1.570796, 30, 0, 0, 1, 0, 0, 0, 0, 0, '', 0, 0,
    'Battle for the Dark Portal - Riftwarden Vaelira, exterior entrance'
);
