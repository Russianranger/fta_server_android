-- Apply after rev_1790630000_seed_level_20_rank_one_zz_custom.sql, with matching DBCs and rebuilt server.
-- Corruption 4, Curse of Weakness 6, Seed 20, Incinerate 30, Shadowflame 40; full trainer toolkit by 60.
UPDATE `trainer_spell` SET `ReqLevel` = 6 WHERE `SpellId` = 702;
DELETE FROM `trainer_spell` WHERE `SpellId` IN (601339, 601340, 601341, 601352, 601353, 601354, 601355);
UPDATE `trainer_spell` SET `ReqLevel` = 30, `ReqAbility1` = 0, `ReqAbility2` = 0, `ReqAbility3` = 0
WHERE `SpellId` = 601342;
UPDATE `trainer_spell` SET `ReqLevel` = 40, `ReqAbility1` = 0, `ReqAbility2` = 0, `ReqAbility3` = 0
WHERE `SpellId` = 601356;

DELETE FROM `spell_ranks` WHERE `first_spell_id` IN (601339, 601342, 601352, 601356, 601423, 601427);
DELETE FROM `spell_ranks` WHERE `spell_id` IN (601339, 601340, 601341, 601342, 601343, 601344, 29722);
DELETE FROM `spell_ranks` WHERE `spell_id` IN (32231, 47837, 47838, 601352, 601353, 601354, 601355);
DELETE FROM `spell_ranks` WHERE `spell_id` IN (601356, 601357, 601358, 601359, 47897, 61290);
DELETE FROM `spell_ranks` WHERE `spell_id` IN (601423, 601424, 601425, 601426, 601427, 601428, 601429);
DELETE FROM `spell_ranks` WHERE `spell_id` IN (601430, 47960, 61291);
INSERT INTO `spell_ranks` (`first_spell_id`, `spell_id`, `rank`) VALUES
(601342, 601342, 1),
(601342, 601343, 2),
(601342, 601344, 3),
(601342, 29722, 4),
(601342, 32231, 5),
(601342, 47837, 6),
(601342, 47838, 7),
(601356, 601356, 1),
(601356, 601357, 2),
(601356, 601358, 3),
(601356, 601359, 4),
(601356, 47897, 5),
(601356, 61290, 6),
(601427, 601427, 1),
(601427, 601428, 2),
(601427, 601429, 3),
(601427, 601430, 4),
(601427, 47960, 5),
(601427, 61291, 6);

-- Shadowflame looks up its triggered DOT by rank; both chains now start at level 40.
DELETE FROM `spell_script_names` WHERE `spell_id` IN (-601352, 601352, 601353, 601354, 601355);
DELETE FROM `spell_script_names` WHERE `spell_id` = -601356 AND `ScriptName` = 'spell_warl_shadowflame';
INSERT INTO `spell_script_names` (`spell_id`, `ScriptName`) VALUES
(-601356, 'spell_warl_shadowflame');

-- Preserve glyph slow removal when each retained Shadowflame DOT expires or is removed.
DELETE FROM `spell_linked_spell` WHERE `spell_trigger` IN (-601423, -601424, -601425, -601426);
DELETE FROM `spell_linked_spell` WHERE `spell_effect` = -63311 AND `type` = 0
AND `spell_trigger` IN (-601427, -601428, -601429, -601430);
DELETE FROM `spell_linked_spell` WHERE `spell_effect` = -63311 AND `type` = 0 AND `spell_trigger` IN (-47960, -61291);
INSERT INTO `spell_linked_spell` (`spell_trigger`, `spell_effect`, `type`, `comment`) VALUES
(-601427, -63311, 0, 'Glyph of Shadowflame - remove slow for helper rank 1'),
(-601428, -63311, 0, 'Glyph of Shadowflame - remove slow for helper rank 2'),
(-601429, -63311, 0, 'Glyph of Shadowflame - remove slow for helper rank 3'),
(-601430, -63311, 0, 'Glyph of Shadowflame - remove slow for helper rank 4'),
(-47960, -63311, 0, 'Glyph of Shadowflame - remove slow for helper rank 5'),
(-61291, -63311, 0, 'Glyph of Shadowflame - remove slow for helper rank 6');

-- Preserve existing spell-power coefficients on the new first ranks; later custom ranks inherit them.
DELETE FROM `spell_bonus_data` WHERE `entry` IN (601339, 601340, 601341, 601342);
DELETE FROM `spell_bonus_data` WHERE `entry` IN (601352, 601353, 601354, 601355, 601356);
DELETE FROM `spell_bonus_data` WHERE `entry` IN (601423, 601424, 601425, 601426, 601427);
INSERT INTO `spell_bonus_data` (`entry`, `direct_bonus`, `dot_bonus`, `ap_bonus`, `ap_dot_bonus`, `comments`) VALUES
(601342, 0.714, 0, 0, 0, 'Warlock - Incinerate'),
(601356, 0.1064, 0, 0, 0, 'Warlock - Shadowflame DD'),
(601427, 0, 0.0667, 0, 0, 'Warlock - Shadowflame DOT');
UPDATE `spell_bonus_data` SET `comments` = 'Warlock - Shadowflame DD' WHERE `entry` IN (47897, 61290);
UPDATE `spell_bonus_data` SET `comments` = 'Warlock - Shadowflame DOT' WHERE `entry` IN (47960, 61291);

-- No retired-ID rows exist in these tables in the audited database; remove stale import residue.
DELETE FROM `spell_scripts` WHERE `id` IN (601339, 601340, 601341, 601352, 601353, 601354, 601355);
DELETE FROM `spell_scripts` WHERE `id` IN (601423, 601424, 601425, 601426);
DELETE FROM `spell_dbc` WHERE `ID` IN (601339, 601340, 601341, 601352, 601353, 601354, 601355);
DELETE FROM `spell_dbc` WHERE `ID` IN (601423, 601424, 601425, 601426);
DELETE FROM `playercreateinfo_spell_custom` WHERE `Spell` IN (601339, 601340, 601341, 601352, 601353, 601354, 601355);
