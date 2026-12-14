-- Three cosmetic gunblade colors. Preserve the existing custom one-hand sword's stats.
-- Requires custom Black Swordsman Sword 990101 and client displays 493056-493058.
DROP TEMPORARY TABLE IF EXISTS `tmp_gnomish_gunblade`;
CREATE TEMPORARY TABLE `tmp_gnomish_gunblade` LIKE `item_template`;
DELETE FROM `tmp_gnomish_gunblade` WHERE `entry` = 990101;
INSERT INTO `tmp_gnomish_gunblade`
SELECT * FROM `item_template` WHERE `entry` = 990101;

UPDATE `tmp_gnomish_gunblade` SET
    `entry` = 990106, `name` = 'custom - Gnomish Gunblade (Blue)', `displayid` = 493056,
    `class` = 2, `subclass` = 7, `InventoryType` = 13, `sheath` = 3
WHERE `entry` = 990101;
REPLACE INTO `item_template` SELECT * FROM `tmp_gnomish_gunblade`;

UPDATE `tmp_gnomish_gunblade` SET
    `entry` = 990107, `name` = 'custom - Gnomish Gunblade (Red)', `displayid` = 493057
WHERE `entry` = 990106;
REPLACE INTO `item_template` SELECT * FROM `tmp_gnomish_gunblade`;

UPDATE `tmp_gnomish_gunblade` SET
    `entry` = 990108, `name` = 'custom - Gnomish Gunblade (Green)', `displayid` = 493058
WHERE `entry` = 990107;
REPLACE INTO `item_template` SELECT * FROM `tmp_gnomish_gunblade`;
DROP TEMPORARY TABLE `tmp_gnomish_gunblade`;
