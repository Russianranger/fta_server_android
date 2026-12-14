-- Independent decorative dwarven brazier for Hall of Thanes; size edits leave stock entry 2558 alone.
DELETE FROM `gameobject_template` WHERE `entry` = 903010;
INSERT INTO `gameobject_template`
(`entry`, `type`, `displayId`, `name`, `IconName`, `castBarCaption`, `unk1`, `size`,
 `Data0`, `Data1`, `Data2`, `Data3`, `Data4`, `Data5`, `Data6`, `Data7`, `Data8`, `Data9`, `Data10`, `Data11`,
 `Data12`, `Data13`, `Data14`, `Data15`, `Data16`, `Data17`, `Data18`, `Data19`, `Data20`, `Data21`, `Data22`,
 `Data23`, `AIName`, `ScriptName`, `VerifiedBuild`) VALUES
(903010, 5, 197, 'Hall of Thanes Brazier', '', '', '', 1.36,
 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
 0, '', '', 12340);

DELETE FROM `gameobject_template_addon` WHERE `entry` = 903010;
INSERT INTO `gameobject_template_addon`
(`entry`, `faction`, `flags`, `mingold`, `maxgold`, `artkit0`, `artkit1`, `artkit2`, `artkit3`) VALUES
(903010, 0, 0, 0, 0, 0, 0, 0, 0);

-- Preserve every saved transform while giving braziers already placed in this dungeon the independent template.
UPDATE `gameobject` SET `id` = 903010 WHERE `map` = 903 AND `id` = 2558;
