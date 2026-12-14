-- Local Tier 3 boost NPCs retain npc_boost60_outland and all existing eligibility rules.
-- Five existing spawn GUIDs keep their positions. Add the three previously missing starting areas.
-- DressNPC gear fields use item display IDs. Fake-player entry 832714 is unrelated and preserved.
START TRANSACTION;
DELETE FROM `creature_template` WHERE `entry` BETWEEN 732715 AND 732721;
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
    732715, 0, 0, 0, 0, 0, 'Mickey', 'You So Fine', '', 0, 70, 70, 2, 35, 1, 1.0, 1.14286, 1.0, 1.0, 20.0, 0,
    0, 1.0, 2000, 2000, 1.0, 1.0, 8, 0, 2048, 0, 0, 7, 4096, 0, 0, 0, 0, 0, 0, 0, '', 0, 1.0, 1.0, 1.0, 1.0,
    1.0, 0, 0, 1, 0, 0, 'npc_boost60_outland', 12340
),
(
    732716, 0, 0, 0, 0, 0, 'Mickie', 'You Blow My Mind', '', 0, 70, 70, 2, 35, 1, 1.0, 1.14286, 1.0, 1.0,
    20.0, 0, 0, 1.0, 2000, 2000, 1.0, 1.0, 8, 0, 2048, 0, 0, 7, 4096, 0, 0, 0, 0, 0, 0, 0, '', 0, 1.0, 1.0,
    1.0, 1.0, 1.0, 0, 0, 1, 0, 0, 'npc_boost60_outland', 12340
),
(
    732717, 0, 0, 0, 0, 0, 'Mik''ki', 'You So Fine', '', 0, 70, 70, 2, 35, 1, 1.0, 1.14286, 1.0, 1.0, 20.0, 0,
    0, 1.0, 2000, 2000, 1.0, 1.0, 8, 0, 2048, 0, 0, 7, 4096, 0, 0, 0, 0, 0, 0, 0, '', 0, 1.0, 1.0, 1.0, 1.0,
    1.0, 0, 0, 1, 0, 0, 'npc_boost60_outland', 12340
),
(
    732718, 0, 0, 0, 0, 0, 'Nikki', 'You Blow My Mind', '', 0, 70, 70, 2, 35, 1, 1.0, 1.14286, 1.0, 1.0, 20.0,
    0, 0, 1.0, 2000, 2000, 1.0, 1.0, 8, 0, 2048, 0, 0, 7, 4096, 0, 0, 0, 0, 0, 0, 0, '', 0, 1.0, 1.0, 1.0,
    1.0, 1.0, 0, 0, 1, 0, 0, 'npc_boost60_outland', 12340
),
(
    732719, 0, 0, 0, 0, 0, 'Mikki', 'You So Fine', '', 0, 70, 70, 2, 35, 1, 1.0, 1.14286, 1.0, 1.0, 20.0, 0,
    0, 1.0, 2000, 2000, 1.0, 1.0, 8, 0, 2048, 0, 0, 7, 4096, 0, 0, 0, 0, 0, 0, 0, '', 0, 1.0, 1.0, 1.0, 1.0,
    1.0, 0, 0, 1, 0, 0, 'npc_boost60_outland', 12340
),
(
    732720, 0, 0, 0, 0, 0, 'Nicky', 'You Blow My Mind', '', 0, 70, 70, 2, 35, 1, 1.0, 1.14286, 1.0, 1.0, 20.0,
    0, 0, 1.0, 2000, 2000, 1.0, 1.0, 8, 0, 2048, 0, 0, 7, 4096, 0, 0, 0, 0, 0, 0, 0, '', 0, 1.0, 1.0, 1.0,
    1.0, 1.0, 0, 0, 1, 0, 0, 'npc_boost60_outland', 12340
),
(
    732721, 0, 0, 0, 0, 0, 'Nikkai', 'You So Fine', '', 0, 70, 70, 2, 35, 1, 1.0, 1.14286, 1.0, 1.0, 20.0, 0,
    0, 1.0, 2000, 2000, 1.0, 1.0, 8, 0, 2048, 0, 0, 7, 4096, 0, 0, 0, 0, 0, 0, 0, '', 0, 1.0, 1.0, 1.0, 1.0,
    1.0, 0, 0, 1, 0, 0, 'npc_boost60_outland', 12340
);
DELETE FROM `creature_template_model` WHERE `CreatureID` BETWEEN 732714 AND 732721;
INSERT INTO `creature_template_model` (
    `CreatureID`, `Idx`, `CreatureDisplayID`, `DisplayScale`, `Probability`, `VerifiedBuild`
) VALUES
(
    732714, 0, 56, 1, 1, 12340
),
(
    732715, 0, 49, 1, 1, 12340
),
(
    732716, 0, 53, 1, 1, 12340
),
(
    732717, 0, 51, 1, 1, 12340
),
(
    732718, 0, 58, 1, 1, 12340
),
(
    732719, 0, 59, 1, 1, 12340
),
(
    732720, 0, 15475, 1, 1, 12340
),
(
    732721, 0, 16126, 1, 1, 12340
);
DELETE FROM `creature_equip_template` WHERE `CreatureID` BETWEEN 732714 AND 732721;
INSERT INTO `creature_equip_template` (
    `CreatureID`, `ID`, `ItemID1`, `ItemID2`, `ItemID3`, `VerifiedBuild`
) VALUES
(
    732714, 1, 22807, 0, 22812, 12340
),
(
    732715, 1, 22809, 0, 0, 12340
),
(
    732716, 1, 22815, 0, 0, 12340
),
(
    732717, 1, 18803, 0, 0, 12340
),
(
    732718, 1, 22800, 0, 22821, 12340
),
(
    732719, 1, 18803, 0, 0, 12340
),
(
    732720, 1, 19356, 0, 22821, 12340
),
(
    732721, 1, 18608, 0, 22821, 12340
);
DELETE FROM `mod_dress_npc_outfit` WHERE `entry` BETWEEN 732714 AND 732721;
INSERT INTO `mod_dress_npc_outfit` (
    `entry`, `race`, `gender`, `skin`, `face`, `hair`, `haircolor`, `facialhair`, `head`, `shoulders`, `body`,
    `chest`, `waist`, `legs`, `feet`, `wrists`, `hands`, `back`, `tabard`
) VALUES
(
    732714, 4, 1, 0, 0, 0, 0, 0, 35601, 35611, 0, 35415, 35410, 35413, 35409, 35416, 35411, 0, 0
),
(
    732715, 1, 0, 0, 0, 0, 0, 0, 36972, 35617, 0, 35618, 35614, 35616, 35613, 35619, 35615, 0, 0
),
(
    732716, 3, 0, 0, 0, 0, 0, 0, 36730, 35177, 0, 35049, 35058, 35051, 35067, 35044, 35050, 0, 0
),
(
    732717, 2, 0, 0, 0, 0, 0, 0, 42115, 35751, 0, 35752, 35747, 35754, 35746, 35753, 35748, 0, 0
),
(
    732718, 5, 1, 0, 0, 0, 0, 0, 35182, 35187, 0, 35185, 35179, 35184, 35186, 35180, 35183, 0, 0
),
(
    732719, 6, 0, 0, 0, 0, 0, 0, 35162, 35160, 0, 35159, 35164, 35161, 35173, 35158, 35167, 0, 0
),
(
    732720, 10, 1, 0, 0, 0, 0, 0, 36440, 35326, 0, 35523, 35519, 35522, 35525, 35677, 35521, 0, 0
),
(
    732721, 11, 1, 0, 0, 0, 0, 0, 56051, 35149, 0, 36354, 35143, 35154, 35148, 35144, 35145, 0, 0
);
UPDATE `creature` SET `id` = 732715 WHERE `guid` = 5504396 AND `id` IN (732714, 732715);
UPDATE `creature` SET `id` = 732717 WHERE `guid` = 6105018 AND `id` IN (732714, 732717);
UPDATE `creature` SET `id` = 732718 WHERE `guid` = 6105019 AND `id` IN (732714, 732718);
UPDATE `creature` SET `id` = 732719 WHERE `guid` = 6105020 AND `id` IN (732714, 732719);
UPDATE `creature` SET `id` = 732720 WHERE `guid` = 6105021 AND `id` IN (732714, 732720);
DELETE FROM `creature` WHERE `guid` IN (7327141, 7327142, 7327143);
INSERT INTO `creature` (
    `guid`, `id`, `map`, `zoneId`, `areaId`, `spawnMask`, `phaseMask`, `equipment_id`, `position_x`,
    `position_y`, `position_z`, `orientation`, `spawntimesecs`, `wander_distance`, `currentwaypoint`,
    `curhealth`, `curmana`, `MovementType`, `npcflag`, `unit_flags`, `dynamicflags`, `ScriptName`,
    `VerifiedBuild`, `CreateObject`, `Comment`
) VALUES
(
    7327142, 732714, 1, 141, 0, 1, 1, 1, 10307.3, 833.463, 1326.41, 6.01016, 300, 0.0, 0, 0, 0, 0, 0, 0, 0,
    '', 12340, 0, NULL
),
(
    7327141, 732716, 0, 1, 0, 1, 1, 1, -6244.32, 332.033, 382.758, 6.01016, 300, 0.0, 0, 0, 0, 0, 0, 0, 0, '',
    12340, 0, NULL
),
(
    7327143, 732721, 530, 3526, 0, 1, 1, 1, -3957.64, -13931.2, 100.615, 3.14159, 300, 0.0, 0, 0, 0, 0, 0, 0,
    0, '', 12340, 0, NULL
);
COMMIT;
