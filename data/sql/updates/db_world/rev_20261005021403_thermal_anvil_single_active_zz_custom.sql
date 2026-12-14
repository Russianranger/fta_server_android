-- Limit each engineer to one active Thermal Anvil.
-- Keep the item tooltip from duplicating the schematic effect description.
UPDATE `item_template` SET `description` = '' WHERE `entry` = 811501;

DELETE FROM `spell_script_names` WHERE `spell_id` = 978100 AND `ScriptName` = 'spell_thermal_anvil_single_active';
INSERT INTO `spell_script_names` (`spell_id`, `ScriptName`) VALUES
(978100, 'spell_thermal_anvil_single_active');
