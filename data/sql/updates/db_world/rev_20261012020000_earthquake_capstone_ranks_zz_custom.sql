-- Earthquake occupies Thunderstorm's original level-60 capstone slot in Talent.dbc.
-- These five spell_dbc rows already exist; keep their runtime levels aligned with the DBC.
UPDATE `spell_dbc` SET `BaseLevel` = 60, `SpellLevel` = 60, `MaxLevel` = 60 WHERE `ID` = 883258;
UPDATE `spell_dbc` SET `BaseLevel` = 65, `SpellLevel` = 65, `MaxLevel` = 65 WHERE `ID` = 883259;
UPDATE `spell_dbc` SET `BaseLevel` = 70, `SpellLevel` = 70, `MaxLevel` = 70 WHERE `ID` = 883260;
UPDATE `spell_dbc` SET `BaseLevel` = 75, `SpellLevel` = 75, `MaxLevel` = 75 WHERE `ID` = 883261;
UPDATE `spell_dbc` SET `BaseLevel` = 80, `SpellLevel` = 80, `MaxLevel` = 80 WHERE `ID` = 883262;

-- Each trainer upgrade requires the preceding rank; the first rank remains talent-only.
DELETE FROM `trainer_spell` WHERE `TrainerId` = 14 AND `SpellId` IN (883259, 883260, 883261, 883262);
INSERT INTO `trainer_spell` (`TrainerId`, `SpellId`, `MoneyCost`, `ReqSkillLine`, `ReqSkillRank`, `ReqAbility1`, `ReqAbility2`, `ReqAbility3`, `ReqLevel`, `VerifiedBuild`) VALUES
(14, 883259, 30000, 0, 0, 883258, 0, 0, 65, 0),
(14, 883260, 50000, 0, 0, 883259, 0, 0, 70, 0),
(14, 883261, 120000, 0, 0, 883260, 0, 0, 75, 0),
(14, 883262, 180000, 0, 0, 883261, 0, 0, 80, 0);
