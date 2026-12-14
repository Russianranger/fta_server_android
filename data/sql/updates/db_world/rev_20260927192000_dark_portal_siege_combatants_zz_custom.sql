-- Battle for the Dark Portal: preserve attrition and add four distinct Legion wave enemies.
-- Requires the existing map 901 prototype/expansion and matching wave-script update.
-- Entries 68031-68034 were unused. Only these new IDs and the listed custom battle templates are changed.
-- Safe level-70 siege-add stats come from 68004/68005; stock appearances and equipment remain unchanged.
-- Netherhound: stock 16950/display 6172. Flame Imp: stock 19136/display 18878.
-- Felguard: stock 18977/display 18251, weapon item 12902. Doomguard: stock 19853/display 16269, weapon 12889.
-- No new client assets, spell records, loot, services, static spawns, or unrelated NPCs are introduced.

-- Preserve battle attrition when combatants temporarily have no victim.
-- Explicit healing remains available in normal mode; entry/rally NPCs are unchanged.
UPDATE `creature_template` SET `RegenHealth` = 0
WHERE (`entry` BETWEEN 68001 AND 68003 AND `ScriptName` = 'boss_dark_portal_siege')
    OR (`entry` BETWEEN 68004 AND 68005 AND `ScriptName` = 'npc_dark_portal_siege_enemy')
    OR ((`entry` BETWEEN 68006 AND 68009 OR `entry` IN (68029, 68030))
        AND `ScriptName` = 'npc_dark_portal_siege_defender')
    OR (`entry` BETWEEN 68010 AND 68027 AND `ScriptName` = 'npc_dark_portal_siege_garrison');

DELETE FROM `creature_template` WHERE `entry` BETWEEN 68031 AND 68034;
INSERT INTO `creature_template` (
    `entry`, `difficulty_entry_1`, `difficulty_entry_2`, `difficulty_entry_3`, `KillCredit1`,
    `KillCredit2`, `name`, `subname`, `IconName`, `gossip_menu_id`,
    `minlevel`, `maxlevel`, `exp`, `faction`, `npcflag`,
    `speed_walk`, `speed_run`, `speed_swim`, `speed_flight`, `detection_range`,
    `rank`, `dmgschool`, `DamageModifier`, `BaseAttackTime`, `RangeAttackTime`,
    `BaseVariance`, `RangeVariance`, `unit_class`, `unit_flags`, `unit_flags2`,
    `dynamicflags`, `family`, `type`, `type_flags`, `lootid`,
    `pickpocketloot`, `skinloot`, `PetSpellDataId`, `VehicleId`, `mingold`,
    `maxgold`, `AIName`, `MovementType`, `HoverHeight`, `HealthModifier`,
    `ManaModifier`, `ArmorModifier`, `ExperienceModifier`, `RacialLeader`, `movementId`,
    `RegenHealth`, `CreatureImmunitiesId`, `flags_extra`, `ScriptName`, `VerifiedBuild`) VALUES
(
    68031, 0, 0, 0, 0, 0, 'Legion Netherhound', '', NULL, 0, 70, 70, 1, 14, 0, 1.0, 1.14286, 1.0, 1.0, 25.0, 1, 0,
    4.5, 2000, 2000, 1.0, 1.0, 1, 0, 2048, 0, 0, 3, 8, 0, 0, 0, 0, 0, 0, 0, '', 0, 1.0, 16.0, 10.0, 1.0, 0.0, 0, 0,
    0, 0, 0, 'npc_dark_portal_siege_enemy', 0
),
(
    68032, 0, 0, 0, 0, 0, 'Legion Flame Imp', '', NULL, 0, 70, 70, 1, 14, 0, 1.0, 1.14286, 1.0, 1.0, 25.0, 1, 0,
    2.0, 2000, 2000, 1.0, 1.0, 2, 0, 2048, 0, 0, 3, 0, 0, 0, 0, 0, 0, 0, 0, '', 0, 1.0, 12.0, 10.0, 1.0, 0.0, 0, 0,
    0, 0, 0, 'npc_dark_portal_siege_enemy', 0
),
(
    68033, 0, 0, 0, 0, 0, 'Legion Felguard Destroyer', '', NULL, 0, 70, 70, 1, 14, 0, 1.0, 1.14286, 1.0, 1.0, 25.0,
    1, 0, 4.5, 2000, 2000, 1.0, 1.0, 1, 0, 2048, 0, 0, 3, 8, 0, 0, 0, 0, 0, 0, 0, '', 0, 1.0, 16.0, 10.0, 1.0, 0.0,
    0, 0, 0, 0, 0, 'npc_dark_portal_siege_enemy', 0
),
(
    68034, 0, 0, 0, 0, 0, 'Legion Doomguard Sorcerer', '', NULL, 0, 70, 70, 1, 14, 0, 1.0, 1.14286, 1.0, 1.0, 25.0,
    1, 0, 2.0, 2000, 2000, 1.0, 1.0, 2, 0, 2048, 0, 0, 3, 0, 0, 0, 0, 0, 0, 0, 0, '', 0, 1.0, 12.0, 10.0, 1.0, 0.0,
    0, 0, 0, 0, 0, 'npc_dark_portal_siege_enemy', 0
);

DELETE FROM `creature_template_model` WHERE `CreatureID` BETWEEN 68031 AND 68034;
INSERT INTO `creature_template_model` (
    `CreatureID`, `Idx`, `CreatureDisplayID`, `DisplayScale`, `Probability`,
    `VerifiedBuild`) VALUES
(
    68031, 0, 6172, 1.0, 1.0, 12340
),
(
    68032, 0, 18878, 1.0, 1.0, 12340
),
(
    68033, 0, 18251, 1.0, 1.0, 12340
),
(
    68034, 0, 16269, 1.0, 1.0, 12340
);

DELETE FROM `creature_equip_template` WHERE `CreatureID` BETWEEN 68031 AND 68034;
INSERT INTO `creature_equip_template` (
    `CreatureID`, `ID`, `ItemID1`, `ItemID2`, `ItemID3`,
    `VerifiedBuild`) VALUES
(
    68033, 1, 12902, 0, 0, 18019
),
(
    68034, 1, 12889, 0, 0, 18019
);

DELETE FROM `creature_template_addon` WHERE `entry` BETWEEN 68031 AND 68034;
INSERT INTO `creature_template_addon` (
    `entry`, `path_id`, `mount`, `bytes1`, `bytes2`,
    `emote`, `visibilityDistanceType`, `auras`) VALUES
(
    68031, 0, 0, 0, 1, 0, 0, NULL
),
(
    68032, 0, 0, 0, 1, 0, 0, NULL
),
(
    68033, 0, 0, 0, 1, 0, 0, NULL
),
(
    68034, 0, 0, 0, 1, 0, 0, NULL
);
