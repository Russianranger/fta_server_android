-- Every playable class receives two-handed swords, axes, maces and polearms on creation and login.
-- Existing one-handed, staff and fist grants already include all classes.
-- Armor, shields, ranged skills, dual wield, relic slots and individual item class restrictions are unchanged.
DELETE FROM `playercreateinfo_skills` WHERE `skill` IN (55, 160, 172, 229);
INSERT INTO `playercreateinfo_skills` (`raceMask`, `classMask`, `skill`, `rank`, `comment`) VALUES
(0, 1535, 55, 0, 'Two-Handed Swords - All Classes'),
(0, 1535, 160, 0, 'Two-Handed Maces - All Classes'),
(0, 1535, 172, 0, 'Two-Handed Axes - All Classes'),
(0, 1535, 229, 0, 'Polearms - All Classes');
