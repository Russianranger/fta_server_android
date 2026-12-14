-- Expansion-themed reusable gliders; all share native movement spell 126389 and configured timers.
-- Engineering is required to learn and craft, never to use the finished bind-on-use glider.
-- Retire the legacy item's testing-only zero timer overrides so its tooltip inherits the shared spell default.
UPDATE `item_template` SET `spellcooldown_1` = -1, `spellcategorycooldown_1` = -1
WHERE `entry` = 109076 AND `spellid_1` = 126389;

DELETE FROM `item_template` WHERE `entry` IN (981310, 981311, 981312, 981313, 981314, 981315);
INSERT INTO `item_template`
(`entry`, `class`, `subclass`, `name`, `displayid`, `Quality`, `InventoryType`, `AllowableClass`, `AllowableRace`,
`ItemLevel`, `RequiredLevel`, `RequiredSkill`, `RequiredSkillRank`, `maxcount`, `stackable`, `BuyCount`,
`BuyPrice`, `SellPrice`, `spellid_1`, `spelltrigger_1`, `spellcharges_1`, `spellcooldown_1`,
`spellcategorycooldown_1`, `spellid_2`, `spelltrigger_2`, `spellcharges_2`, `bonding`, `description`,
`Material`, `VerifiedBuild`) VALUES
(981310, 15, 0, 'Ironwing Glider', 981301, 3, 0, -1, -1, 60, 1, 0, 0, 1, 1, 1, 0, 0,
126389, 0, 0, -1, -1, 0, 0, 0, 3, 'Sturdy arcanite struts support a broad pair of runecloth wings.', 4, 12340),
(981311, 15, 0, 'Felweave Glider', 981302, 3, 0, -1, -1, 70, 1, 0, 0, 1, 1, 1, 0, 0,
126389, 0, 0, -1, -1, 0, 0, 0, 3, 'Netherweave sails stretched taut over an adamantite frame.', 4, 12340),
(981312, 15, 0, 'Frostwind Glider', 981303, 3, 0, -1, -1, 80, 1, 0, 0, 1, 1, 1, 0, 0,
126389, 0, 0, -1, -1, 0, 0, 0, 3, 'Frostweave wings reinforced with titansteel bracing.', 4, 12340),
(981313, 9, 3, 'Schematic: Ironwing Glider', 1301, 3, 0, -1, -1, 60, 0, 202, 300, 0, 1, 1, 250000, 62500,
483, 0, -1, -1, -1, 126424, 6, 0, 0, 'Teaches you how to make an Ironwing Glider.', 4, 12340),
(981314, 9, 3, 'Schematic: Felweave Glider', 1301, 3, 0, -1, -1, 70, 0, 202, 350, 0, 1, 1, 1000000, 250000,
483, 0, -1, -1, -1, 126425, 6, 0, 0, 'Teaches you how to make a Felweave Glider.', 4, 12340),
(981315, 9, 3, 'Schematic: Frostwind Glider', 1301, 3, 0, -1, -1, 80, 0, 202, 425, 0, 1, 1, 2500000, 625000,
483, 0, -1, -1, -1, 126426, 6, 0, 0, 'Teaches you how to make a Frostwind Glider.', 4, 12340);

-- Neutral engineering supply vendors available from the beginning of each expansion.
DELETE FROM `npc_vendor` WHERE `entry` = 11185 AND `item` = 981313;
INSERT INTO `npc_vendor` (`entry`, `slot`, `item`, `maxcount`, `incrtime`, `ExtendedCost`, `VerifiedBuild`) VALUES
(11185, 0, 981313, 0, 0, 0, 12340);
DELETE FROM `npc_vendor` WHERE `entry` = 19661 AND `item` = 981314;
INSERT INTO `npc_vendor` (`entry`, `slot`, `item`, `maxcount`, `incrtime`, `ExtendedCost`, `VerifiedBuild`) VALUES
(19661, 0, 981314, 0, 0, 0, 12340);
DELETE FROM `npc_vendor` WHERE `entry` = 28722 AND `item` = 981315;
INSERT INTO `npc_vendor` (`entry`, `slot`, `item`, `maxcount`, `incrtime`, `ExtendedCost`, `VerifiedBuild`) VALUES
(28722, 0, 981315, 0, 0, 0, 12340);

DELETE FROM `spell_script_names` WHERE `spell_id` IN (126424, 126425, 126426);
INSERT INTO `spell_script_names` (`spell_id`, `ScriptName`) VALUES
(126424, 'spell_goblin_glider_crafting'),
(126425, 'spell_goblin_glider_crafting'),
(126426, 'spell_goblin_glider_crafting');

-- Presentation auras must never survive reconnect independently of the common movement grant.
DELETE FROM `spell_custom_attr` WHERE `spell_id` IN (126420, 126421, 126422, 126423);
INSERT INTO `spell_custom_attr` (`spell_id`, `attributes`) VALUES
(126420, 16777216), (126421, 16777216), (126422, 16777216), (126423, 16777216);
