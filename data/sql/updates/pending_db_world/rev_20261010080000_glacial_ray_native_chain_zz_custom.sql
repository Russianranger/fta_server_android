-- Glacial Ray definitions now come exclusively from the matching deployed Spell.dbc.
-- 920089 channels visual 950003 and triggers 920090 (650 base Frost damage) every 400 ms.
DELETE FROM `spell_dbc` WHERE `ID` IN (820089,920089,920090,939125,939126,939127,939141);

-- C'Thun filters every cone-targeted effect; the additional filter only runs for Azshara's owned ray casters.
DELETE FROM `spell_script_names` WHERE `spell_id` = 920090 AND `ScriptName` = 'spell_cthun_dark_glare';
DELETE FROM `spell_script_names` WHERE `spell_id` = 920090 AND `ScriptName` = 'spell_fta_azshara_glacial_ray';
INSERT INTO `spell_script_names` (`spell_id`,`ScriptName`) VALUES
(920090, 'spell_cthun_dark_glare'),
(920090, 'spell_fta_azshara_glacial_ray');
