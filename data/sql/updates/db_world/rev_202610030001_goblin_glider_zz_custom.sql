-- Goblin Glider for build 12340. Requires the matching DBCs, server module and WarcraftXL component.
-- Reusable traversal item; no vendor or loot distribution is added here.
DELETE FROM `item_template` WHERE `entry` = 109076;
INSERT INTO `item_template`
(`entry`, `class`, `subclass`, `name`, `displayid`, `Quality`, `InventoryType`, `AllowableClass`, `AllowableRace`,
`ItemLevel`, `RequiredLevel`, `maxcount`, `stackable`, `spellid_1`, `spelltrigger_1`, `spellcharges_1`,
`spellcooldown_1`, `spellcategorycooldown_1`, `bonding`, `description`, `Material`, `VerifiedBuild`) VALUES
(109076, 15, 0, 'Goblin Glider', 981300, 2, 0, -1, -1, 1, 1, 1, 1, 126389, 0, 0, -1, -1, 1,
'Folding wings packed into a battered metal frame.', 4, 12340);

DELETE FROM `spell_script_names` WHERE `spell_id` IN (126389, 126408);
INSERT INTO `spell_script_names` (`spell_id`, `ScriptName`) VALUES
(126389, 'spell_goblin_glider'),
(126408, 'spell_goblin_glider_forward_thrust');

-- Never restore a glide aura after reconnect, crash or character reload.
DELETE FROM `spell_custom_attr` WHERE `spell_id` IN (126389, 126408);
INSERT INTO `spell_custom_attr` (`spell_id`, `attributes`) VALUES
(126389, 16777216),
(126408, 16777216);
