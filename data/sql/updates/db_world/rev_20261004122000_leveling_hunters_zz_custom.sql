-- Private, level-scaled pursuers for The Hunted. No loot, gold, or leveling XP.
-- Models and animations reuse a native humanoid; behavior requires the bundled custom script.
-- Intentional custom template replacement: these three IDs are reserved and preflight checks they are unused.
DELETE FROM `creature_template` WHERE `entry` BETWEEN 748000 AND 748002;
INSERT INTO `creature_template` (
    `entry`, `difficulty_entry_1`, `difficulty_entry_2`, `difficulty_entry_3`, `KillCredit1`, `KillCredit2`, `name`,
    `subname`, `IconName`, `gossip_menu_id`, `minlevel`, `maxlevel`, `exp`, `faction`, `npcflag`, `speed_walk`,
    `speed_run`, `speed_swim`, `speed_flight`, `detection_range`, `rank`, `dmgschool`, `DamageModifier`,
    `BaseAttackTime`, `RangeAttackTime`, `BaseVariance`, `RangeVariance`, `unit_class`, `unit_flags`, `unit_flags2`,
    `dynamicflags`, `family`, `type`, `type_flags`, `lootid`, `pickpocketloot`, `skinloot`, `PetSpellDataId`,
    `VehicleId`, `mingold`, `maxgold`, `AIName`, `MovementType`, `HoverHeight`, `HealthModifier`, `ManaModifier`,
    `ArmorModifier`, `ExperienceModifier`, `RacialLeader`, `movementId`, `RegenHealth`, `CreatureImmunitiesId`,
    `flags_extra`, `ScriptName`, `VerifiedBuild`
) VALUES
    (748000, 0, 0, 0, 0, 0, 'Relentless Tracker', 'The Hunted', NULL, 0, 1, 80, 0, 14, 0, 1.0e0, 1.14286e0, 1.0e0,
    1.0e0, 18.0e0, 0, 0, 1, 2000, 2000, 1.0e0, 1.0e0, 1, 0, 2048, 0, 0, 7, 0, 0, 0, 0, 0, 0, 0, 0, '', 0, 1.0e0, 1,
    1.0e0, 1.0e0, 0, 0, 0, 1, 0, 64, 'npc_leveling_challenge_hunter', 12340),
    (748001, 0, 0, 0, 0, 0, 'Patient Marksman', 'The Hunted', NULL, 0, 1, 80, 0, 14, 0, 1.0e0, 1.14286e0, 1.0e0,
    1.0e0, 18.0e0, 0, 0, 1, 2000, 2000, 1.0e0, 1.0e0, 1, 0, 2048, 0, 0, 7, 0, 0, 0, 0, 0, 0, 0, 0, '', 0, 1.0e0, 1,
    1.0e0, 1.0e0, 0, 0, 0, 1, 0, 64, 'npc_leveling_challenge_hunter', 12340),
    (748002, 0, 0, 0, 0, 0, 'Oathbreaker Arcanist', 'The Hunted', NULL, 0, 1, 80, 0, 14, 0, 1.0e0, 1.14286e0, 1.0e0,
    1.0e0, 18.0e0, 0, 0, 1, 2000, 2000, 1.0e0, 1.0e0, 1, 0, 2048, 0, 0, 7, 0, 0, 0, 0, 0, 0, 0, 0, '', 0, 1.0e0, 1,
    1.0e0, 1.0e0, 0, 0, 0, 1, 0, 64, 'npc_leveling_challenge_hunter', 12340);
DELETE FROM `creature_template_model` WHERE `CreatureID` BETWEEN 748000 AND 748002;
INSERT INTO `creature_template_model` (
    `CreatureID`, `Idx`, `CreatureDisplayID`, `DisplayScale`, `Probability`, `VerifiedBuild`
) VALUES
    (748000, 0, 2340, 1.0e0, 1.0e0, 51831),
    (748000, 1, 2341, 1.0e0, 1.0e0, 51831),
    (748001, 0, 2340, 1.0e0, 1.0e0, 51831),
    (748001, 1, 2341, 1.0e0, 1.0e0, 51831),
    (748002, 0, 2340, 1.0e0, 1.0e0, 51831),
    (748002, 1, 2341, 1.0e0, 1.0e0, 51831);
