-- Battle for the Dark Portal: limited shared supplies, stronger defenders and explicit assistance.
-- Requires matching C++ plus client/server Spell.dbc IDs 900202-900208.
-- Fixed assignments are idempotent; no global creature rates or existing raid loot are changed.

UPDATE `creature_template` SET `HealthModifier` = 7.5 WHERE `entry` BETWEEN 68006 AND 68009;

UPDATE `creature_template` SET `HealthModifier` = 1.875 WHERE `entry` BETWEEN 68010 AND 68027;

DELETE FROM `gameobject_template` WHERE `entry` IN (68001);
INSERT INTO `gameobject_template` (
    `entry`, `type`, `displayId`, `name`, `IconName`,
    `castBarCaption`, `unk1`, `size`, `Data0`, `Data1`,
    `Data2`, `Data3`, `Data4`, `Data5`, `Data6`,
    `Data7`, `Data8`, `Data9`, `Data10`, `Data11`,
    `Data12`, `Data13`, `Data14`, `Data15`, `Data16`,
    `Data17`, `Data18`, `Data19`, `Data20`, `Data21`,
    `Data22`, `Data23`, `AIName`, `ScriptName`, `VerifiedBuild`) VALUES
(
    68001, 2, 335, 'Expedition Aid Cache', 'Interact', '', '', 1.5, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 0, '', 'go_dark_portal_siege_supplies', 0
);

DELETE FROM `gameobject` WHERE `guid` IN (9100020, 9100021);
INSERT INTO `gameobject` (
    `guid`, `id`, `map`, `zoneId`, `areaId`,
    `spawnMask`, `phaseMask`, `position_x`, `position_y`, `position_z`,
    `orientation`, `rotation0`, `rotation1`, `rotation2`, `rotation3`,
    `spawntimesecs`, `animprogress`, `state`, `ScriptName`, `VerifiedBuild`,
    `Comment`) VALUES
(
    9100020, 68001, 901, 5100, 5103, 1, 1, -270.0, 1060.0, 54.2, 1.5708, 0.0, 0.0, 0.707107, 0.707107, 300, 255, 1,
    '', 0, 'Battle for the Dark Portal - shared expedition aid cache'
),
(
    9100021, 68001, 901, 5100, 5103, 1, 1, -231.0, 1060.0, 54.2, 1.5708, 0.0, 0.0, 0.707107, 0.707107, 300, 255, 1,
    '', 0, 'Battle for the Dark Portal - shared expedition aid cache'
);

DELETE FROM `npc_text` WHERE `ID` = 68000;
INSERT INTO `npc_text` (`ID`, `text0_0`, `Probability0`) VALUES
(
    68000, CONCAT(
        'Our defenders can endure only so much. Spend the four shared supply charges wisely across all ',
        'three assaults.$B$BAfter a failed assault, your raid leader may reform the expedition. Our ',
        'defenders and supplies will be restored, but commanders already slain will yield no further ',
        'spoils.'
    ), 1.0
);

DELETE FROM `npc_text` WHERE `ID` = 68029;
INSERT INTO `npc_text` (`ID`, `text0_0`, `Probability0`) VALUES
(
    68029, CONCAT(
        'I will call upon the Light every twenty-five seconds to quench Infernus and restore our ',
        'wounded defenders.$B$BMy own wounds cannot be healed. Your raid leader or an assistant may ',
        'call me for one assault. Accepting either adventurer forfeits an unaided victory for this ',
        'saved raid.'
    ), 1.0
);

DELETE FROM `npc_text` WHERE `ID` = 68030;
INSERT INTO `npc_text` (`ID`, `text0_0`, `Probability0`) VALUES
(
    68030, CONCAT(
        'Every twenty-five seconds my war cry will weaken the demons and brace our defenders against ',
        'their blows.$B$BNo healer can mend my wounds. Your raid leader or an assistant may call me for',
        ' one assault. Accepting either adventurer forfeits an unaided victory for this saved raid.'
    ), 1.0
);

DELETE FROM `npc_text` WHERE `ID` = 68038;
INSERT INTO `npc_text` (`ID`, `text0_0`, `Probability0`) VALUES
(
    68038, CONCAT(
        'Only four charges remain in these caches. Both caches draw from the same stock for all three ',
        'assaults.$B$BAn Aegis charge shields all living defenders for fifteen seconds. Field mending ',
        'restores their health over twelve seconds. Neither can revive the fallen or heal an ',
        'adventurer.$B$BAllow twenty seconds between deployments. A completely restarted expedition ',
        'receives fresh supplies.'
    ), 1.0
);
