-- Snapshot caster-owned diseases before Death Coil damage for the Unholy tier 4 bonus.
-- Preserve every existing Death Coil binding and all tier spell/proc definitions.
DELETE FROM `spell_script_names` WHERE `spell_id` = 47632 AND `ScriptName` = 'spell_dk_tier4_death_coil';
INSERT INTO `spell_script_names` (`spell_id`, `ScriptName`) VALUES
(47632, 'spell_dk_tier4_death_coil');
