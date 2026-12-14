-- Native Spell.dbc owns the five-yard radius and normal/portal Firestorm damage.
-- Limit the destination-area effects to the raid and owned NPCBots, excluding story allies.
DELETE FROM `spell_script_names` WHERE `spell_id` IN (939150,939151) AND `ScriptName`='spell_fta_mannoroth_raid_pulse';
INSERT INTO `spell_script_names` (`spell_id`, `ScriptName`) VALUES
(939150, 'spell_fta_mannoroth_raid_pulse'),
(939151, 'spell_fta_mannoroth_raid_pulse');
