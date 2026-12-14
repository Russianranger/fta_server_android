-- Local Tier 1 adventure guides; all eight existing spawn GUIDs and coordinates are preserved.
-- Entries 750003-750009 were unallocated. Lua supplies the existing challenges and zone selector.
-- DressNPC armor fields use item display IDs, not item entries. No spell overrides are required.
START TRANSACTION;
DELETE FROM `creature_template` WHERE `entry` BETWEEN 750003 AND 750009;
INSERT INTO `creature_template` (
    `entry`, `difficulty_entry_1`, `difficulty_entry_2`, `difficulty_entry_3`, `KillCredit1`, `KillCredit2`,
    `name`, `subname`, `IconName`, `gossip_menu_id`, `minlevel`, `maxlevel`, `exp`, `faction`, `npcflag`,
    `speed_walk`, `speed_run`, `speed_swim`, `speed_flight`, `detection_range`, `rank`, `dmgschool`,
    `DamageModifier`, `BaseAttackTime`, `RangeAttackTime`, `BaseVariance`, `RangeVariance`, `unit_class`,
    `unit_flags`, `unit_flags2`, `dynamicflags`, `family`, `type`, `type_flags`, `lootid`, `pickpocketloot`,
    `skinloot`, `PetSpellDataId`, `VehicleId`, `mingold`, `maxgold`, `AIName`, `MovementType`, `HoverHeight`,
    `HealthModifier`, `ManaModifier`, `ArmorModifier`, `ExperienceModifier`, `RacialLeader`, `movementId`,
    `RegenHealth`, `CreatureImmunitiesId`, `flags_extra`, `ScriptName`, `VerifiedBuild`
) VALUES
(
    750003, 0, 0, 0, 0, 0, 'Marshal Aldric', 'Embark on your Adventure', NULL, 0, 60, 60, 0, 35, 1, 1.0,
    1.14286, 1.0, 1.0, 20.0, 0, 0, 1.122, 1500, 2000, 1.0, 1.0, 8, 2, 2048, 0, 0, 7, 134217728, 0, 0, 0, 0, 0,
    0, 0, '', 1, 1.0, 1.2978, 1.0, 0.215054, 1.0, 0, 0, 1, 0, 0, '', 12340
),
(
    750004, 0, 0, 0, 0, 0, 'Thane Brannoc', 'Embark on your Adventure', NULL, 0, 60, 60, 0, 35, 1, 1.0,
    1.14286, 1.0, 1.0, 20.0, 0, 0, 1.122, 1500, 2000, 1.0, 1.0, 8, 2, 2048, 0, 0, 7, 134217728, 0, 0, 0, 0, 0,
    0, 0, '', 1, 1.0, 1.2978, 1.0, 0.215054, 1.0, 0, 0, 1, 0, 0, '', 12340
),
(
    750005, 0, 0, 0, 0, 0, 'Far Seer Gharok', 'Embark on your Adventure', NULL, 0, 60, 60, 0, 35, 1, 1.0,
    1.14286, 1.0, 1.0, 20.0, 0, 0, 1.122, 1500, 2000, 1.0, 1.0, 8, 2, 2048, 0, 0, 7, 134217728, 0, 0, 0, 0, 0,
    0, 0, '', 1, 1.0, 1.2978, 1.0, 0.215054, 1.0, 0, 0, 1, 0, 0, '', 12340
),
(
    750006, 0, 0, 0, 0, 0, 'Darkcaller Maera', 'Embark on your Adventure', NULL, 0, 60, 60, 0, 35, 1, 1.0,
    1.14286, 1.0, 1.0, 20.0, 0, 0, 1.122, 1500, 2000, 1.0, 1.0, 8, 2, 2048, 0, 0, 7, 134217728, 0, 0, 0, 0, 0,
    0, 0, '', 1, 1.0, 1.2978, 1.0, 0.215054, 1.0, 0, 0, 1, 0, 0, '', 12340
),
(
    750007, 0, 0, 0, 0, 0, 'Huntmaster Ranu', 'Embark on your Adventure', NULL, 0, 60, 60, 0, 35, 1, 1.0,
    1.14286, 1.0, 1.0, 20.0, 0, 0, 1.122, 1500, 2000, 1.0, 1.0, 8, 2, 2048, 0, 0, 7, 134217728, 0, 0, 0, 0, 0,
    0, 0, '', 1, 1.0, 1.2978, 1.0, 0.215054, 1.0, 0, 0, 1, 0, 0, '', 12340
),
(
    750008, 0, 0, 0, 0, 0, 'Magister Valessa', 'Embark on your Adventure', NULL, 0, 60, 60, 0, 35, 1, 1.0,
    1.14286, 1.0, 1.0, 20.0, 0, 0, 1.122, 1500, 2000, 1.0, 1.0, 8, 2, 2048, 0, 0, 7, 134217728, 0, 0, 0, 0, 0,
    0, 0, '', 1, 1.0, 1.2978, 1.0, 0.215054, 1.0, 0, 0, 1, 0, 0, '', 12340
),
(
    750009, 0, 0, 0, 0, 0, 'Anchorite Selara', 'Embark on your Adventure', NULL, 0, 60, 60, 0, 35, 1, 1.0,
    1.14286, 1.0, 1.0, 20.0, 0, 0, 1.122, 1500, 2000, 1.0, 1.0, 8, 2, 2048, 0, 0, 7, 134217728, 0, 0, 0, 0, 0,
    0, 0, '', 1, 1.0, 1.2978, 1.0, 0.215054, 1.0, 0, 0, 1, 0, 0, '', 12340
);
DELETE FROM `creature_template_model` WHERE `CreatureID` BETWEEN 750002 AND 750009;
INSERT INTO `creature_template_model` (
    `CreatureID`, `Idx`, `CreatureDisplayID`, `DisplayScale`, `Probability`, `VerifiedBuild`
) VALUES
(
    750002, 0, 56, 1, 1, 12340
),
(
    750003, 0, 49, 1, 1, 12340
),
(
    750004, 0, 53, 1, 1, 12340
),
(
    750005, 0, 51, 1, 1, 12340
),
(
    750006, 0, 58, 1, 1, 12340
),
(
    750007, 0, 59, 1, 1, 12340
),
(
    750008, 0, 15475, 1, 1, 12340
),
(
    750009, 0, 16126, 1, 1, 12340
);
DELETE FROM `mod_dress_npc_outfit` WHERE `entry` BETWEEN 750002 AND 750009;
INSERT INTO `mod_dress_npc_outfit` (
    `entry`, `race`, `gender`, `skin`, `face`, `hair`, `haircolor`, `facialhair`, `head`, `shoulders`, `body`,
    `chest`, `waist`, `legs`, `feet`, `wrists`, `hands`, `back`, `tabard`
) VALUES
(
    750002, 4, 1, 0, 0, 0, 0, 0, 32790, 32016, 0, 31797, 31722, 31729, 31724, 31725, 31726, 0, 0
),
(
    750003, 1, 0, 0, 0, 0, 0, 0, 31506, 31510, 0, 31505, 31353, 31352, 31354, 31509, 31507, 0, 0
),
(
    750004, 3, 0, 0, 0, 0, 0, 0, 41847, 31024, 0, 31021, 31019, 31023, 31025, 31020, 31022, 0, 0
),
(
    750005, 2, 0, 0, 0, 0, 0, 0, 31835, 31833, 0, 31832, 31829, 31836, 31830, 31831, 31834, 0, 0
),
(
    750006, 5, 1, 0, 0, 0, 0, 0, 31987, 31974, 0, 31973, 31969, 31972, 31975, 31970, 31971, 0, 0
),
(
    750007, 6, 0, 0, 0, 0, 0, 0, 32028, 32030, 0, 32022, 32019, 32029, 32040, 32021, 32024, 0, 0
),
(
    750008, 10, 1, 0, 0, 0, 0, 0, 31517, 30586, 0, 30581, 30583, 30582, 30587, 30584, 30585, 0, 0
),
(
    750009, 11, 1, 0, 0, 0, 0, 0, 31371, 30623, 0, 31490, 30621, 28198, 31718, 30617, 30620, 0, 0
);
UPDATE `creature` SET `id` = 750002 WHERE `guid` = 5300510 AND `id` IN (750002, 750002);
UPDATE `creature` SET `id` = 750003 WHERE `guid` = 5300508 AND `id` IN (750002, 750003);
UPDATE `creature` SET `id` = 750004 WHERE `guid` = 5300509 AND `id` IN (750002, 750004);
UPDATE `creature` SET `id` = 750005 WHERE `guid` = 5300506 AND `id` IN (750002, 750005);
UPDATE `creature` SET `id` = 750006 WHERE `guid` = 5300507 AND `id` IN (750002, 750006);
UPDATE `creature` SET `id` = 750007 WHERE `guid` = 5300504 AND `id` IN (750002, 750007);
UPDATE `creature` SET `id` = 750008 WHERE `guid` = 5300505 AND `id` IN (750002, 750008);
UPDATE `creature` SET `id` = 750009 WHERE `guid` = 5300511 AND `id` IN (750002, 750009);
COMMIT;
