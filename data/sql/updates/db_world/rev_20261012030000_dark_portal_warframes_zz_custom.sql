-- Encounter-owned chassis share the existing native vehicle and model. No duplicate spell DBC overrides.
DELETE FROM `creature_template` WHERE `entry` IN (999132, 999133);
INSERT INTO `creature_template` (`entry`, `name`, `minlevel`, `maxlevel`, `faction`, `speed_walk`,
    `speed_run`, `speed_flight`, `rank`, `unit_class`, `unit_flags`, `unit_flags2`, `type`, `VehicleId`,
    `HealthModifier`, `ManaModifier`, `ArmorModifier`, `ExperienceModifier`, `RegenHealth`, `flags_extra`,
    `ScriptName`, `VerifiedBuild`, `DamageModifier`, `BaseAttackTime`) VALUES
(999132, 'Lightforged Warframe', 60, 60, 35, 1, 1.5, 2, 1, 1, 0, 2048, 9, 4900, 1, 1, 1, 0, 0, 0,
    'npc_lightforged_warframe', 12340, 2.5, 2000),
(999133, 'Lightforged Warframe', 70, 70, 35, 1, 1.5, 2, 1, 1, 0, 2048, 9, 4900, 1, 1, 1, 0, 0, 0,
    'npc_lightforged_warframe', 12340, 2.5, 2000);

DELETE FROM `creature_template_model` WHERE `CreatureID` IN (999132, 999133);
INSERT INTO `creature_template_model` (`CreatureID`, `Idx`, `CreatureDisplayID`, `DisplayScale`,
    `Probability`, `VerifiedBuild`) VALUES
(999132, 0, 999130, 1, 1, 12340),
(999133, 0, 999130, 1, 1, 12340);

DELETE FROM `creature_template_movement` WHERE `CreatureId` IN (999132, 999133);
INSERT INTO `creature_template_movement` (`CreatureId`, `Ground`, `Swim`, `Flight`, `Rooted`,
    `Chase`, `Random`) VALUES
(999132, 1, 1, 1, 0, 0, 0),
(999133, 1, 1, 1, 0, 0, 0);

DELETE FROM `creature_template_spell` WHERE `CreatureID` IN (999132, 999133);
INSERT INTO `creature_template_spell` (`CreatureID`, `Index`, `Spell`, `VerifiedBuild`) VALUES
(999132, 0, 250433, 12340),
(999132, 1, 251699, 12340),
(999132, 2, 250434, 12340),
(999132, 3, 251569, 12340),
(999133, 0, 977104, 12340),
(999133, 1, 977106, 12340),
(999133, 2, 977108, 12340),
(999133, 3, 251569, 12340);

-- Native ride aura used by Unit::EnterVehicle. The clicker is the caster and the chassis the target.
DELETE FROM `npc_spellclick_spells` WHERE `npc_entry` IN (999132, 999133);
INSERT INTO `npc_spellclick_spells` (`npc_entry`, `spell_id`, `cast_flags`, `user_type`) VALUES
(999132, 46598, 1, 0),
(999133, 46598, 1, 0);

DELETE FROM `spell_script_names` WHERE `spell_id` IN (977104, 977106, 977107, 977108, 977109)
    AND `ScriptName` IN ('spell_lightforged_judgment', 'spell_lightforged_flame',
        'spell_lightforged_damage', 'spell_lightforged_leap');
INSERT INTO `spell_script_names` (`spell_id`, `ScriptName`) VALUES
(977104, 'spell_lightforged_judgment'),
(977106, 'spell_lightforged_flame'),
(977107, 'spell_lightforged_damage'),
(977108, 'spell_lightforged_leap'),
(977109, 'spell_lightforged_damage');
