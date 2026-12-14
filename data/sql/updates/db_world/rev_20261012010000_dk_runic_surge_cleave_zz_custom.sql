-- Spell definitions and tooltips live in Spell.dbc, without duplicate spell_dbc overrides.
DELETE FROM `spell_script_names` WHERE `ScriptName` = 'spell_dk_scourge_strike_cleave';
DELETE FROM `spell_script_names` WHERE `ScriptName` = 'spell_dk_scourge_cleave_damage';
DELETE FROM `spell_script_names` WHERE `ScriptName` = 'spell_dk_runic_surge_trigger';
DELETE FROM `spell_script_names` WHERE `ScriptName` = 'spell_dk_runic_surge';
DELETE FROM `spell_script_names` WHERE `ScriptName` = 'spell_dk_runic_surge_presence';
INSERT INTO `spell_script_names` (`spell_id`, `ScriptName`) VALUES
(-55090, 'spell_dk_scourge_strike_cleave'),
(70890, 'spell_dk_scourge_strike_cleave'),
(979618, 'spell_dk_scourge_cleave_damage'),
(979619, 'spell_dk_scourge_cleave_damage'),
(-47541, 'spell_dk_runic_surge_trigger'),
(-49143, 'spell_dk_runic_surge_trigger'),
(979616, 'spell_dk_runic_surge'),
(48265, 'spell_dk_runic_surge_presence');
