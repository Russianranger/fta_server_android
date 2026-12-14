-- Native Spell.dbc owns the two new spells. No spell_dbc overrides are inserted.
DELETE FROM `spell_script_names` WHERE `spell_id` IN (939147, 939148);
INSERT INTO `spell_script_names` (`spell_id`, `ScriptName`) VALUES
(939147, 'spell_fta_mannoroth_raid_pulse'),
(939147, 'spell_fta_mannoroth_withering_flames'),
(939148, 'spell_fta_mannoroth_raid_pulse');

-- Cast link: one cosmetic nova at Mannoroth, rather than a visual for each struck target.
DELETE FROM `spell_linked_spell` WHERE `spell_trigger` = 939148 AND `spell_effect` = 977016 AND `type` = 0;
INSERT INTO `spell_linked_spell` (`spell_trigger`, `spell_effect`, `type`, `comment`) VALUES
(939148, 977016, 0, 'Mannoroth Fire Nova - cast-linked fel blast visual');
