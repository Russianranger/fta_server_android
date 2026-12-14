-- Private Arcane Sphere carrier. Flags and flight match native Magisters' Terrace creature 24708.
-- Keep the existing sphere aura and data-defined impact/slow; do not duplicate spells in spell_dbc.
DELETE FROM `creature_template` WHERE `entry` = 939041;
INSERT INTO `creature_template`
(`entry`, `name`, `subname`, `minlevel`, `maxlevel`, `exp`, `faction`, `speed_walk`, `speed_run`,
 `unit_class`, `unit_flags`, `unit_flags2`, `type`, `type_flags`, `DamageModifier`, `HealthModifier`,
 `ExperienceModifier`, `RegenHealth`, `flags_extra`, `ScriptName`, `VerifiedBuild`) VALUES
(939041, 'Arcane Bomb', 'Well of Eternity', 70, 70, 1, 14, 1.2, 0.571429,
 1, 33685504, 2048, 10, 1074790400, 0, 0.000143143, 0, 0, 130, 'npc_fta_arcane_bomb', 12340);

DELETE FROM `creature_template_model` WHERE `CreatureID` = 939041;
INSERT INTO `creature_template_model`
(`CreatureID`, `Idx`, `CreatureDisplayID`, `DisplayScale`, `Probability`, `VerifiedBuild`) VALUES
(939041, 0, 11686, 1, 1, 12340);

DELETE FROM `creature_template_movement` WHERE `CreatureId` = 939041;
INSERT INTO `creature_template_movement`
(`CreatureId`, `Ground`, `Swim`, `Flight`, `Rooted`, `Chase`, `Random`) VALUES
(939041, 0, 0, 1, 0, 0, 0);

DELETE FROM `creature_template_addon` WHERE `entry` = 939041;
INSERT INTO `creature_template_addon`
(`entry`, `path_id`, `mount`, `bytes1`, `bytes2`, `emote`, `visibilityDistanceType`, `auras`) VALUES
(939041, 0, 0, 0, 0, 0, 0, '939146');

-- The four private post-Azshara dragons were all scale 1.0; use an absolute value for idempotence.
UPDATE `creature_template_model` SET `DisplayScale` = 0.8
WHERE `CreatureID` IN (939028, 939029, 939030, 939031);

-- Keep the movement update from reverting cinematic actors to ground movement while they are in the air.
DELETE FROM `creature_template_movement` WHERE `CreatureId` IN (939028, 939029, 939030, 939031);
INSERT INTO `creature_template_movement`
(`CreatureId`, `Ground`, `Swim`, `Flight`, `Rooted`, `Chase`, `Random`) VALUES
(939028, 0, 0, 1, 0, 0, 0),
(939029, 0, 0, 1, 0, 0, 0),
(939030, 0, 0, 1, 0, 0, 0),
(939031, 0, 0, 1, 0, 0, 0);
