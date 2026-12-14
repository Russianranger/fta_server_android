-- Fierce Deity variants, preserving the existing custom greatsword stats.
DROP TEMPORARY TABLE IF EXISTS `tmp_fierce_deity`;
CREATE TEMPORARY TABLE `tmp_fierce_deity` LIKE `item_template`;
DELETE FROM `tmp_fierce_deity` WHERE `entry` IN (990102, 990103);
INSERT INTO `tmp_fierce_deity`
SELECT * FROM `item_template` WHERE `entry` IN (990102, 990103);

UPDATE `tmp_fierce_deity` SET `entry` = 990104, `name` = 'custom - Fierce Deity Sword (Jade)',
    `displayid` = 493054 WHERE `entry` = 990102;
UPDATE `tmp_fierce_deity` SET `entry` = 990105, `name` = 'custom - Fierce Deity Sword (Emerald)',
    `displayid` = 493055 WHERE `entry` = 990103;

REPLACE INTO `item_template` SELECT * FROM `tmp_fierce_deity`;
DROP TEMPORARY TABLE `tmp_fierce_deity`;
