-- Chimera's original Sting handling stays bound; the extra script restores Hunter resources.
DELETE FROM `spell_script_names` WHERE `spell_id` = 53209 AND `ScriptName` = 'spell_hun_chimera_shot_resources';
INSERT INTO `spell_script_names` (`spell_id`, `ScriptName`) VALUES
(53209, 'spell_hun_chimera_shot_resources');
