-- Single-use starter gliders share the established movement spell and airborne limits.
DELETE FROM `item_template` WHERE `entry` = 981316;
INSERT INTO `item_template`
(`entry`, `class`, `subclass`, `name`, `displayid`, `Quality`, `InventoryType`, `AllowableClass`, `AllowableRace`,
`ItemLevel`, `RequiredLevel`, `RequiredSkill`, `RequiredSkillRank`, `maxcount`, `stackable`, `BuyCount`,
`BuyPrice`, `SellPrice`, `spellid_1`, `spelltrigger_1`, `spellcharges_1`, `spellcooldown_1`,
`spellcategorycooldown_1`, `bonding`, `description`, `Material`, `VerifiedBuild`) VALUES
(981316, 0, 8, 'Beginner''s Glider', 981304, 1, 0, -1, -1, 1, 1, 0, 0, 0, 50, 1, 0, 0,
126389, 0, -1, 180000, -1, 1, 'A patched canvas glider, built for a single flight.', 4, 12340);

-- Wildcard race/class includes custom races through the core's normal character creation loader.
DELETE FROM `playercreateinfo_item` WHERE `itemid` = 981316;
INSERT INTO `playercreateinfo_item` (`race`, `class`, `itemid`, `amount`, `Note`) VALUES
(0, 0, 981316, 50, 'Starter stack of single-use gliders');

-- The presentation is temporary and must not persist independently of the movement grant.
DELETE FROM `spell_custom_attr` WHERE `spell_id` = 126427;
INSERT INTO `spell_custom_attr` (`spell_id`, `attributes`) VALUES
(126427, 16777216);
