-- Absolute modifiers make this update repeatable. Only the two raids' enemy templates are changed.
-- Spell damage is supplied by isolated, per-raid Spell.dbc records, without new SQL overrides.

UPDATE `creature_template` SET `HealthModifier` = 302.500000000, `DamageModifier` = 30.240000000
WHERE `entry` = 68001;

UPDATE `creature_template` SET `HealthModifier` = 536.250000000, `DamageModifier` = 35.640000000
WHERE `entry` = 68002;

UPDATE `creature_template` SET `HealthModifier` = 550.000000000, `DamageModifier` = 38.880000000
WHERE `entry` = 68003;

UPDATE `creature_template` SET `HealthModifier` = 17.600000000, `DamageModifier` = 4.860000000
WHERE `entry` = 68004;

UPDATE `creature_template` SET `HealthModifier` = 13.200000000, `DamageModifier` = 2.160000000
WHERE `entry` = 68005;

UPDATE `creature_template` SET `HealthModifier` = 17.600000000, `DamageModifier` = 4.860000000
WHERE `entry` = 68031;

UPDATE `creature_template` SET `HealthModifier` = 13.200000000, `DamageModifier` = 2.160000000
WHERE `entry` = 68032;

UPDATE `creature_template` SET `HealthModifier` = 17.600000000, `DamageModifier` = 4.860000000
WHERE `entry` = 68033;

UPDATE `creature_template` SET `HealthModifier` = 13.200000000, `DamageModifier` = 2.160000000
WHERE `entry` = 68034;

UPDATE `creature_template` SET `HealthModifier` = 17.600000000, `DamageModifier` = 4.860000000
WHERE `entry` = 68035;

UPDATE `creature_template` SET `HealthModifier` = 13.200000000, `DamageModifier` = 2.160000000
WHERE `entry` = 68036;

UPDATE `creature_template` SET `HealthModifier` = 213.990480000, `DamageModifier` = 14.400000000
WHERE `entry` = 68101;

UPDATE `creature_template` SET `HealthModifier` = 313.418950000, `DamageModifier` = 15.600000000
WHERE `entry` = 68102;

UPDATE `creature_template` SET `HealthModifier` = 445.778520000, `DamageModifier` = 16.800000000
WHERE `entry` = 68103;

UPDATE `creature_template` SET `HealthModifier` = 7.266058800, `DamageModifier` = 3.600000000
WHERE `entry` = 68104;

UPDATE `creature_template` SET `HealthModifier` = 7.135141200, `DamageModifier` = 1.800000000
WHERE `entry` = 68105;

UPDATE `creature_template` SET `HealthModifier` = 6.747048000, `DamageModifier` = 3.600000000
WHERE `entry` = 68131;

UPDATE `creature_template` SET `HealthModifier` = 6.486480000, `DamageModifier` = 1.440000000
WHERE `entry` = 68132;

UPDATE `creature_template` SET `HealthModifier` = 9.342062400, `DamageModifier` = 4.200000000
WHERE `entry` = 68133;

UPDATE `creature_template` SET `HealthModifier` = 9.081085200, `DamageModifier` = 2.400000000
WHERE `entry` = 68134;

UPDATE `creature_template` SET `HealthModifier` = 8.823064800, `DamageModifier` = 3.600000000
WHERE `entry` = 68135;

UPDATE `creature_template` SET `HealthModifier` = 9.081085200, `DamageModifier` = 1.800000000
WHERE `entry` = 68136;

-- The level-60 chassis uses its own ability anchors. All chassis scale to the pilot's level.
UPDATE `creature_template_spell` SET `Spell` = 977110 WHERE `CreatureID` = 999132 AND `Index` = 0;
UPDATE `creature_template_spell` SET `Spell` = 977112 WHERE `CreatureID` = 999132 AND `Index` = 1;
UPDATE `creature_template_spell` SET `Spell` = 977114 WHERE `CreatureID` = 999132 AND `Index` = 2;

DELETE FROM `spell_script_names` WHERE `spell_id` = 250889 AND `ScriptName` = 'spell_lightforged_damage';
DELETE FROM `spell_script_names` WHERE `spell_id` = 977105 AND `ScriptName` = 'spell_lightforged_damage';
DELETE FROM `spell_script_names` WHERE `spell_id` = 977110 AND `ScriptName` = 'spell_lightforged_judgment';
DELETE FROM `spell_script_names` WHERE `spell_id` = 977111 AND `ScriptName` = 'spell_lightforged_damage';
DELETE FROM `spell_script_names` WHERE `spell_id` = 977112 AND `ScriptName` = 'spell_lightforged_flame';
DELETE FROM `spell_script_names` WHERE `spell_id` = 977113 AND `ScriptName` = 'spell_lightforged_damage';
DELETE FROM `spell_script_names` WHERE `spell_id` = 977114 AND `ScriptName` = 'spell_lightforged_leap';
DELETE FROM `spell_script_names` WHERE `spell_id` = 977115 AND `ScriptName` = 'spell_lightforged_damage';
INSERT INTO `spell_script_names` (`spell_id`, `ScriptName`) VALUES
(250889, 'spell_lightforged_damage'),
(977105, 'spell_lightforged_damage'),
(977110, 'spell_lightforged_judgment'),
(977111, 'spell_lightforged_damage'),
(977112, 'spell_lightforged_flame'),
(977113, 'spell_lightforged_damage'),
(977114, 'spell_lightforged_leap'),
(977115, 'spell_lightforged_damage');
