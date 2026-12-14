-- Independent, usable Hall doors. Stock portcullises retain their keys and dungeon restrictions.
-- This core reads door Data2 in milliseconds: keep a passage open for 30 seconds before closing.
DELETE FROM `gameobject_template` WHERE `entry` IN (903011, 903012);
INSERT INTO `gameobject_template`
(`entry`, `type`, `displayId`, `name`, `size`, `Data0`, `Data1`, `Data2`, `Data3`, `Data4`, `Data5`, `Data6`,
 `AIName`, `ScriptName`, `VerifiedBuild`) VALUES
(903011, 0, 401, 'Hall of Thanes Portcullis', 1, 0, 0, 30000, 0, 0, 0, 0, '', '', 12340),
(903012, 0, 2752, 'Hall of Thanes Iron Door', 1, 0, 0, 30000, 0, 0, 0, 0, '', '', 12340);

DELETE FROM `gameobject_template_addon` WHERE `entry` IN (903011, 903012);
INSERT INTO `gameobject_template_addon`
(`entry`, `faction`, `flags`, `mingold`, `maxgold`, `artkit0`, `artkit1`, `artkit2`, `artkit3`) VALUES
(903011, 0, 0, 0, 0, 0, 0, 0, 0),
(903012, 0, 0, 0, 0, 0, 0, 0, 0);
