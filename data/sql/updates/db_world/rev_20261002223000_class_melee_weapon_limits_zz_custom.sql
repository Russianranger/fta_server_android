-- Start with every weapon proficiency permitted for the class, including its existing ranged types.
-- Two-handed swords, axes, maces and polearms: Warrior, Paladin, Hunter, Death Knight, Shaman and Druid.
-- Casters retain staves; Rogues use one-handed melee weapons. Armor, shields and dual wield are unchanged.
DELETE FROM `playercreateinfo_skills` WHERE `skill` IN (45, 46, 55, 136, 160, 172, 176, 226, 229);
INSERT INTO `playercreateinfo_skills` (`raceMask`, `classMask`, `skill`, `rank`, `comment`) VALUES
(0, 13, 45, 0, 'Bows - Warrior, Hunter and Rogue'),
(0, 13, 46, 0, 'Guns - Warrior, Hunter and Rogue'),
(0, 1127, 55, 0, 'Two-Handed Swords - Martial Classes, Shaman and Druid'),
(0, 1527, 136, 0, 'Staves - All Classes Except Rogue'),
(0, 1127, 160, 0, 'Two-Handed Maces - Martial Classes, Shaman and Druid'),
(0, 1127, 172, 0, 'Two-Handed Axes - Martial Classes, Shaman and Druid'),
(0, 13, 176, 0, 'Thrown - Warrior, Hunter and Rogue'),
(0, 13, 226, 0, 'Crossbows - Warrior, Hunter and Rogue'),
(0, 1127, 229, 0, 'Polearms - Martial Classes, Shaman and Druid');
