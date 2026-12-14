-- Native combat vehicle. Spell definitions and presentation live exclusively in the deployed DBCs.
-- These previously unused entries and their child rows are owned by this migration.
DELETE FROM `creature_model_info` WHERE `DisplayID` = 999130;
INSERT INTO `creature_model_info` (`DisplayID`, `BoundingRadius`, `CombatReach`, `Gender`,
    `DisplayID_Other_Gender`) VALUES
(999130, 1.5, 3, 2, 0);

DELETE FROM `creature_template` WHERE `entry` IN (999130, 999131);
INSERT INTO `creature_template` (`entry`, `name`, `minlevel`, `maxlevel`, `faction`, `speed_walk`,
    `speed_run`, `speed_flight`, `rank`, `unit_class`, `unit_flags`, `unit_flags2`, `type`, `VehicleId`,
    `HealthModifier`, `ManaModifier`, `ArmorModifier`, `ExperienceModifier`, `RegenHealth`, `flags_extra`,
    `ScriptName`, `VerifiedBuild`, `DamageModifier`, `BaseAttackTime`) VALUES
(999130, 'Lightforged Warframe', 70, 70, 35, 1, 1.5, 2, 1, 1, 0, 2048, 9, 4900, 1, 1, 1, 0, 0, 0,
    'npc_lightforged_warframe', 12340, 2.5, 2000),
-- Same immunity, selection and trigger flags as stock World Trigger (22515).
(999131, 'Judgment Blast', 1, 80, 35, 1, 1, 1, 0, 1, 33555200, 2048, 10, 0, 1, 1, 1, 0, 0, 130,
    'npc_lightforged_judgment', 12340, 1, 2000);

DELETE FROM `creature_template_model` WHERE `CreatureID` IN (999130, 999131);
INSERT INTO `creature_template_model` (`CreatureID`, `Idx`, `CreatureDisplayID`, `DisplayScale`,
    `Probability`, `VerifiedBuild`) VALUES
(999130, 0, 999130, 1, 1, 12340),
(999131, 0, 11686, 1, 1, 12340);

DELETE FROM `creature_template_movement` WHERE `CreatureId` IN (999130, 999131);
INSERT INTO `creature_template_movement` (`CreatureId`, `Ground`, `Swim`, `Flight`, `Rooted`,
    `Chase`, `Random`) VALUES
(999130, 1, 1, 1, 0, 0, 0),
(999131, 0, 0, 1, 0, 0, 0);

DELETE FROM `creature_template_spell` WHERE `CreatureID` IN (999130, 999131);
INSERT INTO `creature_template_spell` (`CreatureID`, `Index`, `Spell`, `VerifiedBuild`) VALUES
(999130, 0, 250433, 12340),
(999130, 1, 251699, 12340),
(999130, 2, 250434, 12340),
(999130, 3, 251569, 12340);

DELETE FROM `spell_script_names` WHERE `ScriptName` LIKE 'spell_lightforged_%';
INSERT INTO `spell_script_names` (`spell_id`, `ScriptName`) VALUES
(250436, 'spell_lightforged_summon'),
(250433, 'spell_lightforged_judgment'),
(251699, 'spell_lightforged_flame'),
(251569, 'spell_lightforged_vindication'),
(250434, 'spell_lightforged_leap'),
(251700, 'spell_lightforged_damage'),
(251691, 'spell_lightforged_damage');

-- Wrath has three effects per spell. Keep Vindication's fourth Legion aura as a linked aura.
DELETE FROM `spell_linked_spell` WHERE `spell_trigger` = 251569 AND `spell_effect` = 977102 AND `type` = 2;
INSERT INTO `spell_linked_spell` (`spell_trigger`, `spell_effect`, `type`, `comment`) VALUES
(251569, 977102, 2, 'Vindication - pacify and silence while repairing');
