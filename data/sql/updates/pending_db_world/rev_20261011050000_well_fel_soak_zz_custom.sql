-- Native Spell.dbc owns nova damage/burn, Withering Flames stacks and Pierced Armor tuning.
-- Stop the burn on encounter cleanup for NPCBots as well as players.
START TRANSACTION;
DELETE FROM `spell_script_names` WHERE `spell_id` = 939148 AND `ScriptName` = 'spell_fta_mannoroth_fel_burn';
INSERT INTO `spell_script_names` (`spell_id`, `ScriptName`) VALUES
(939148, 'spell_fta_mannoroth_fel_burn');
-- The encounter casts this unchanged visual at the failed circle. Cast links discard the destination.
DELETE FROM `spell_linked_spell` WHERE `spell_trigger` = 939148 AND `spell_effect` = 977016 AND `type` = 0;
COMMIT;
