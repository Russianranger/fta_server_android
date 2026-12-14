-- Ulduar progression and rewards, adapted from AzerothCore PRs #27582, #27853, #27926, #27928 and #27624.
-- Keep custom creature flags, unrelated loot rows, and progression emblems intact.

-- Hodir must hard reset so the shattered Rare Cache returns with the next attempt.
UPDATE `creature_template` SET `flags_extra` = `flags_extra` | 0x80000000 WHERE `entry` IN (32845, 32846);

-- Sara owns the six cloud spawns; other Voice summon groups and other creature entries are unchanged.
UPDATE `creature_summon_groups` SET `summonerId` = 33134
WHERE `summonerId` = 33280 AND `summonerType` = 0 AND `groupId` = 0 AND `entry` = 33292;

-- Sif uses the 10-player spell IDs in the script and resolves the 25-player variants through difficulty data.
DELETE FROM `spelldifficulty_dbc` WHERE `ID` IN (62580,62583,62597);
INSERT INTO `spelldifficulty_dbc`
(`ID`, `DifficultySpellID_1`, `DifficultySpellID_2`, `DifficultySpellID_3`, `DifficultySpellID_4`) VALUES
(62580, 62580, 62604, 0, 0),
(62583, 62583, 62601, 0, 0),
(62597, 62597, 62605, 0, 0);

-- The Lich King in Yogg-Saron's Icecrown illusion is immune to players (sniff-backed UNIT_FLAG_IMMUNE_TO_PC).
UPDATE `creature_template` SET `unit_flags` = `unit_flags` | 256 WHERE `entry` = 33441;

-- Guardian of Life: move only the incorrect reference, preserving the existing glyph row and custom additions.
UPDATE `creature_loot_template` SET `Reference` = 34112
WHERE `Entry` = 33528 AND `Item` = 1 AND `Reference` = 34156 AND `GroupId` = 0;
DELETE FROM `creature_loot_template` WHERE `Entry`=33733 AND `Item`=1 AND `Reference`=34156 AND `GroupId`=0;
INSERT INTO `creature_loot_template`
(`Entry`, `Item`, `Reference`, `Chance`, `QuestRequired`, `LootMode`, `GroupId`,
 `MinCount`, `MaxCount`, `Comment`) VALUES
(33733, 1, 34156, 100, 0, 1, 0, 1, 1, 'Guardian of Life (1) - (ReferenceTable)');

-- Winter Jormungar must not share the Guardian epic pool; populate its own generic trash references.
UPDATE `creature_template` SET `lootid` = 34137 WHERE `entry` = 34137 AND `lootid` = 33528;
DELETE FROM `creature_loot_template` WHERE `Entry`=34137 AND `Item`=1 AND `Reference`=34106 AND `GroupId`=0;
DELETE FROM `creature_loot_template` WHERE `Entry`=34137 AND `Item`=2 AND `Reference`=34106 AND `GroupId`=0;
DELETE FROM `creature_loot_template` WHERE `Entry`=34137 AND `Item`=3 AND `Reference`=34107 AND `GroupId`=0;
DELETE FROM `creature_loot_template` WHERE `Entry`=34137 AND `Item`=4 AND `Reference`=34108 AND `GroupId`=0;
DELETE FROM `creature_loot_template` WHERE `Entry`=34137 AND `Item`=5 AND `Reference`=34109 AND `GroupId`=0;
DELETE FROM `creature_loot_template` WHERE `Entry`=34137 AND `Item`=6 AND `Reference`=34110 AND `GroupId`=0;
DELETE FROM `creature_loot_template` WHERE `Entry`=34140 AND `Item`=1 AND `Reference`=34106 AND `GroupId`=0;
DELETE FROM `creature_loot_template` WHERE `Entry`=34140 AND `Item`=2 AND `Reference`=34106 AND `GroupId`=0;
DELETE FROM `creature_loot_template` WHERE `Entry`=34140 AND `Item`=3 AND `Reference`=34107 AND `GroupId`=0;
DELETE FROM `creature_loot_template` WHERE `Entry`=34140 AND `Item`=4 AND `Reference`=34108 AND `GroupId`=0;
DELETE FROM `creature_loot_template` WHERE `Entry`=34140 AND `Item`=5 AND `Reference`=34109 AND `GroupId`=0;
DELETE FROM `creature_loot_template` WHERE `Entry`=34140 AND `Item`=6 AND `Reference`=34110 AND `GroupId`=0;
INSERT INTO `creature_loot_template`
(`Entry`, `Item`, `Reference`, `Chance`, `QuestRequired`, `LootMode`, `GroupId`,
 `MinCount`, `MaxCount`, `Comment`) VALUES
(34137, 1, 34106, 40, 0, 1, 0, 1, 1, 'Winter Jormungar - (ReferenceTable)'),
(34137, 2, 34106, 40, 0, 1, 0, 1, 1, 'Winter Jormungar - (ReferenceTable)'),
(34137, 3, 34107, 20, 0, 1, 0, 1, 1, 'Winter Jormungar - (ReferenceTable)'),
(34137, 4, 34108, 7, 0, 1, 0, 1, 1, 'Winter Jormungar - (ReferenceTable)'),
(34137, 5, 34109, 10, 0, 1, 0, 1, 1, 'Winter Jormungar - (ReferenceTable)'),
(34137, 6, 34110, 3, 0, 1, 0, 1, 1, 'Winter Jormungar - (ReferenceTable)'),
(34140, 1, 34106, 40, 0, 1, 0, 1, 1, 'Winter Jormungar (1) - (ReferenceTable)'),
(34140, 2, 34106, 40, 0, 1, 0, 1, 1, 'Winter Jormungar (1) - (ReferenceTable)'),
(34140, 3, 34107, 30, 0, 1, 0, 1, 1, 'Winter Jormungar (1) - (ReferenceTable)'),
(34140, 4, 34108, 15, 0, 1, 0, 1, 1, 'Winter Jormungar (1) - (ReferenceTable)'),
(34140, 5, 34109, 20, 0, 1, 0, 1, 1, 'Winter Jormungar (1) - (ReferenceTable)'),
(34140, 6, 34110, 5, 0, 1, 0, 1, 1, 'Winter Jormungar (1) - (ReferenceTable)');
DELETE FROM `creature_loot_template` WHERE `Entry`=34137 AND `Item`=45912 AND `Reference`=0 AND `GroupId`=0;
INSERT INTO `creature_loot_template`
(`Entry`, `Item`, `Reference`, `Chance`, `QuestRequired`, `LootMode`, `GroupId`,
 `MinCount`, `MaxCount`, `Comment`) VALUES
(34137, 45912, 0, 0.1, 0, 1, 0, 1, 1, 'Winter Jormungar - Book of Glyph Mastery');

-- Faceless Horror: each difficulty receives its own pool without deleting the existing glyph/custom drops.
UPDATE `creature_template` SET `lootid` = 33773 WHERE `entry` = 33773 AND `lootid` = 33772;
DELETE FROM `creature_loot_template` WHERE `Entry`=33772 AND `Item`=1 AND `Reference`=34112 AND `GroupId`=0;
DELETE FROM `creature_loot_template` WHERE `Entry`=33773 AND `Item`=1 AND `Reference`=34156 AND `GroupId`=0;
INSERT INTO `creature_loot_template`
(`Entry`, `Item`, `Reference`, `Chance`, `QuestRequired`, `LootMode`, `GroupId`,
 `MinCount`, `MaxCount`, `Comment`) VALUES
(33772, 1, 34112, 100, 0, 1, 0, 1, 1, 'Faceless Horror - (ReferenceTable)'),
(33773, 1, 34156, 100, 0, 1, 0, 1, 1, 'Faceless Horror (1) - (ReferenceTable)');
DELETE FROM `creature_loot_template` WHERE `Entry`=33773 AND `Item`=45912 AND `Reference`=0 AND `GroupId`=0;
INSERT INTO `creature_loot_template`
(`Entry`, `Item`, `Reference`, `Chance`, `QuestRequired`, `LootMode`, `GroupId`,
 `MinCount`, `MaxCount`, `Comment`) VALUES
(33773, 45912, 0, 0.1, 0, 1, 0, 1, 1, 'Faceless Horror (1) - Book of Glyph Mastery');

-- Correct only the affected 10-player epic and Hodir cache slots.
DELETE FROM `reference_loot_template` WHERE `Entry`=34111 AND `Item` IN (45538,46339) AND `Reference`=0 AND `GroupId`=1;
INSERT INTO `reference_loot_template`
(`Entry`, `Item`, `Reference`, `Chance`, `QuestRequired`, `LootMode`, `GroupId`,
 `MinCount`, `MaxCount`, `Comment`) VALUES
(34111, 46339, 0, 0, 0, 1, 1, 1, 1, 'Mimiron''s Repeater');
DELETE FROM `reference_loot_template` WHERE `Entry`=34367 AND `Item` IN (45454,45464) AND `Reference`=0 AND `GroupId`=1;
INSERT INTO `reference_loot_template`
(`Entry`, `Item`, `Reference`, `Chance`, `QuestRequired`, `LootMode`, `GroupId`,
 `MinCount`, `MaxCount`, `Comment`) VALUES
(34367, 45464, 0, 0, 0, 1, 1, 1, 1, 'Cowl of Icy Breaths');
UPDATE `gameobject_loot_template` SET `MinCount` = 2, `MaxCount` = 2
WHERE `Entry` = 26946 AND `Item` = 2 AND `Reference` = 12029 AND `MinCount` = 1 AND `MaxCount` = 1;

-- Move normal-mode weapons out of Vezax's hard-mode group and Leviathan's four-tower group.
DELETE FROM `creature_loot_template` WHERE `Entry` = 33449 AND `Item` IN (45498, 45511)
AND `Reference` = 0 AND `GroupId` = 1 AND `LootMode` = 2;
DELETE FROM `reference_loot_template` WHERE `Entry`=34374 AND `Item` IN (45498,45511) AND `Reference`=0 AND `GroupId`=1;
INSERT INTO `reference_loot_template`
(`Entry`, `Item`, `Reference`, `Chance`, `QuestRequired`, `LootMode`, `GroupId`,
 `MinCount`, `MaxCount`, `Comment`) VALUES
(34374, 45498, 0, 0, 0, 1, 1, 1, 1, 'Lotrafen, Spear of the Damned'),
(34374, 45511, 0, 0, 0, 1, 1, 1, 1, 'Scepter of Lost Souls');
DELETE FROM `creature_loot_template` WHERE `Entry` = 34003 AND `Item` IN (45086, 45110)
AND `Reference` = 0 AND `GroupId` = 1 AND `LootMode` = 16;
DELETE FROM `reference_loot_template` WHERE `Entry`=34352 AND `Item` IN (45086,45110) AND `Reference`=0 AND `GroupId`=1;
INSERT INTO `reference_loot_template`
(`Entry`, `Item`, `Reference`, `Chance`, `QuestRequired`, `LootMode`, `GroupId`,
 `MinCount`, `MaxCount`, `Comment`) VALUES
(34352, 45086, 0, 0, 0, 1, 1, 1, 1, 'Rising Sun'),
(34352, 45110, 0, 0, 0, 1, 1, 1, 1, 'Titanguard');

-- Add the missing 25-player hard-mode cache rewards while preserving its existing equipment and custom drops.
DELETE FROM `gameobject_loot_template` WHERE `Entry`=26950 AND `Item`=1 AND `Reference`=34154 AND `GroupId`=0;
DELETE FROM `gameobject_loot_template` WHERE `Entry`=26950 AND `Item`=45038 AND `Reference`=0 AND `GroupId`=0;
DELETE FROM `gameobject_loot_template` WHERE `Entry`=26950 AND `Item`=45087 AND `Reference`=0 AND `GroupId`=0;
INSERT INTO `gameobject_loot_template`
(`Entry`, `Item`, `Reference`, `Chance`, `QuestRequired`, `LootMode`, `GroupId`,
 `MinCount`, `MaxCount`, `Comment`) VALUES
(26950, 1, 34154, 10, 0, 1, 0, 1, 1, 'Rare Cache of Winter - (ReferenceTable)'),
(26950, 45038, 0, 18, 0, 1, 0, 1, 1, 'Rare Cache of Winter - Fragment of Val''anyr'),
(26950, 45087, 0, 10, 0, 1, 0, 1, 1, 'Rare Cache of Winter - Runed Orb');
