-- Add one Blood Plague tick to every Scourge Strike rank without rescheduling the disease.
-- Keep the existing Scourge Strike script and DBC damage/runic-power tuning.
DELETE FROM `spell_script_names` WHERE `spell_id` = -55090 AND `ScriptName` = 'spell_dk_scourge_strike_blood_plague';
INSERT INTO `spell_script_names` (`spell_id`, `ScriptName`) VALUES
(-55090, 'spell_dk_scourge_strike_blood_plague');
