-- Native projected-circle art is delivered in ZB; the new ranged spell lives only in Spell.dbc.
-- The private large portal is independent of the three small demon-wave portals.
DELETE FROM `gameobject_template` WHERE `entry` = 939004;
INSERT INTO `gameobject_template` (`entry`, `type`, `displayId`, `name`, `size`, `VerifiedBuild`)
VALUES (939004, 5, 939153, 'Nether Breach', 1.0, 12340);

-- Absolute scale is idempotent: the previous private Malfurion display scale was 1.0.
UPDATE `creature_template_model` SET `DisplayScale` = 1.25 WHERE `CreatureID` = 939008 AND `Idx` = 0;

-- Native Interact cursor (cog), no overhead object name/nameplate, and interaction during combat.
-- Retain the existing validated gossip click handler; IconName controls its cursor independently.
UPDATE `creature_template` SET `IconName` = 'Interact', `subname` = '',
`type_flags` = `type_flags` | 0x40140000 WHERE `entry` = 939025;
DELETE FROM `creature_template_addon` WHERE `entry` = 939025;
INSERT INTO `creature_template_addon` (`entry`, `auras`) VALUES (939025, '57718');

-- Two encounter-owned Highguard riders use the installed Night Elf captain art and native bat mount.
-- Health and damage budgets match an existing level-71 Legion Riftguard; no combat stats in C++.
DELETE FROM `creature_template` WHERE `entry` = 939042;
INSERT INTO `creature_template` (`entry`, `name`, `subname`, `minlevel`, `maxlevel`, `exp`, `faction`,
`rank`, `type`, `type_flags`, `unit_class`, `BaseAttackTime`, `RangeAttackTime`,
`HealthModifier`, `DamageModifier`, `ExperienceModifier`, `ScriptName`, `VerifiedBuild`)
VALUES (939042, 'Highguard Bat Rider', 'Well of Eternity', 71, 71, 1, 14,
1, 7, 0x800, 1, 2000, 2000, 11.3146, 5.5, 0.0, 'npc_fta_finale_bat_rider', 12340);
DELETE FROM `creature_template_model` WHERE `CreatureID` = 939042;
INSERT INTO `creature_template_model` (`CreatureID`, `Idx`, `CreatureDisplayID`, `DisplayScale`,
`Probability`, `VerifiedBuild`) VALUES (939042, 0, 939007, 1.0, 1.0, 12340);
DELETE FROM `creature_template_addon` WHERE `entry` = 939042;
INSERT INTO `creature_template_addon` (`entry`, `mount`) VALUES (939042, 1566);
DELETE FROM `creature_template_movement` WHERE `CreatureId` = 939042;
INSERT INTO `creature_template_movement` (`CreatureId`, `Ground`, `Swim`, `Flight`)
VALUES (939042, 0, 0, 2);
