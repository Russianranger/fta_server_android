-- Existing paladin mounts select the Forsaken models for Undead paladins only.
-- Model and sound definitions are in CreatureModelData.dbc and CreatureDisplayInfo.dbc.
DELETE FROM `spell_script_names` WHERE `spell_id` = 13819 AND `ScriptName` = 'spell_pal_forsaken_mount';
DELETE FROM `spell_script_names` WHERE `spell_id` = 23214 AND `ScriptName` = 'spell_pal_forsaken_mount';
DELETE FROM `spell_script_names` WHERE `spell_id` = 34769 AND `ScriptName` = 'spell_pal_forsaken_mount';
DELETE FROM `spell_script_names` WHERE `spell_id` = 34767 AND `ScriptName` = 'spell_pal_forsaken_mount';
INSERT INTO `spell_script_names` (`spell_id`, `ScriptName`) VALUES
(13819, 'spell_pal_forsaken_mount'),
(23214, 'spell_pal_forsaken_mount'),
(34769, 'spell_pal_forsaken_mount'),
(34767, 'spell_pal_forsaken_mount');
