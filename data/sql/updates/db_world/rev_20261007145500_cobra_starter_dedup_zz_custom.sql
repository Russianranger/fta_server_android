-- Race mask zero grants the one-rank baseline shot to every playable Hunter race.
-- Keep one starter row instead of repeating the grant in race-specific support rows.
DELETE FROM `playercreateinfo_spell_custom` WHERE `classmask` = 4 AND `Spell` = 601650;
INSERT INTO `playercreateinfo_spell_custom` (`racemask`, `classmask`, `Spell`, `Note`) VALUES
(0, 4, 601650, 'Hunter - Cobra Shot');
