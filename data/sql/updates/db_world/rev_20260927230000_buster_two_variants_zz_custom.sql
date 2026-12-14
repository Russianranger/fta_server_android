-- Two custom Cloud-inspired Buster Sword variants. Match the existing Dragon Slayer's
-- two-hand weapon behavior and stats, changing only identity and display.
DROP TEMPORARY TABLE IF EXISTS `tmp_buster_two_variants`;
CREATE TEMPORARY TABLE `tmp_buster_two_variants` LIKE `item_template`;
DELETE FROM `tmp_buster_two_variants` WHERE `entry` IN (23499, 990100);
INSERT INTO `tmp_buster_two_variants`
SELECT * FROM `item_template` WHERE `entry` IN (23499, 990100);

UPDATE `tmp_buster_two_variants` SET
    `entry` = 990102,
    `name` = 'custom - Buster Sword (Classic)',
    `displayid` = 493052
WHERE `entry` = 990100;
UPDATE `tmp_buster_two_variants` SET
    `entry` = 990103,
    `name` = 'custom - Buster Sword (Materia)',
    `displayid` = 493053
WHERE `entry` = 23499;

REPLACE INTO `item_template`
SELECT * FROM `tmp_buster_two_variants`;
DROP TEMPORARY TABLE `tmp_buster_two_variants`;
