-- Two custom Berserk-inspired swords. Preserve the source weapon behavior and stats;
-- only assign new IDs, models, icons (via ItemDisplayInfo.dbc), and requested names.
DROP TEMPORARY TABLE IF EXISTS `tmp_berserk_two_swords`;
CREATE TEMPORARY TABLE `tmp_berserk_two_swords` LIKE `item_template`;
DELETE FROM `tmp_berserk_two_swords` WHERE `entry` IN (23499, 29913);
INSERT INTO `tmp_berserk_two_swords`
SELECT * FROM `item_template` WHERE `entry` IN (23499, 29913);

UPDATE `tmp_berserk_two_swords` SET
    `entry` = 990100,
    `name` = 'custom - Dragon Slayer',
    `displayid` = 493050
WHERE `entry` = 23499;
UPDATE `tmp_berserk_two_swords` SET
    `entry` = 990101,
    `name` = 'custom - Black Swordsman Sword',
    `displayid` = 493051
WHERE `entry` = 29913;

REPLACE INTO `item_template`
SELECT * FROM `tmp_berserk_two_swords`;
DROP TEMPORARY TABLE `tmp_berserk_two_swords`;
