-- --------------------------------------------------------
-- Host:                         127.0.0.1
-- Server version:               8.4.2 - MySQL Community Server - GPL
-- Server OS:                    Win64
-- HeidiSQL Version:             12.17.0.7270
-- --------------------------------------------------------

/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!40101 SET NAMES utf8 */;
/*!50503 SET NAMES utf8mb4 */;
/*!40103 SET @OLD_TIME_ZONE=@@TIME_ZONE */;
/*!40103 SET TIME_ZONE='+00:00' */;
/*!40014 SET @OLD_FOREIGN_KEY_CHECKS=@@FOREIGN_KEY_CHECKS, FOREIGN_KEY_CHECKS=0 */;
/*!40101 SET @OLD_SQL_MODE=@@SQL_MODE, SQL_MODE='NO_AUTO_VALUE_ON_ZERO' */;
/*!40111 SET @OLD_SQL_NOTES=@@SQL_NOTES, SQL_NOTES=0 */;

-- Dumping structure for table acore_world.achievement_dbc
DROP TABLE IF EXISTS `achievement_dbc`;
CREATE TABLE IF NOT EXISTS `achievement_dbc` (
  `ID` int NOT NULL DEFAULT '0',
  `Faction` int NOT NULL DEFAULT '0',
  `Instance_Id` int NOT NULL DEFAULT '0',
  `Supercedes` int NOT NULL DEFAULT '0',
  `Title_Lang_enUS` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Title_Lang_enGB` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Title_Lang_koKR` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Title_Lang_frFR` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Title_Lang_deDE` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Title_Lang_enCN` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Title_Lang_zhCN` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Title_Lang_enTW` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Title_Lang_zhTW` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Title_Lang_esES` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Title_Lang_esMX` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Title_Lang_ruRU` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Title_Lang_ptPT` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Title_Lang_ptBR` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Title_Lang_itIT` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Title_Lang_Unk` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Title_Lang_Mask` int unsigned NOT NULL DEFAULT '0',
  `Description_Lang_enUS` varchar(200) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Description_Lang_enGB` varchar(200) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Description_Lang_koKR` varchar(200) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Description_Lang_frFR` varchar(200) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Description_Lang_deDE` varchar(200) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Description_Lang_enCN` varchar(200) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Description_Lang_zhCN` varchar(200) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Description_Lang_enTW` varchar(200) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Description_Lang_zhTW` varchar(200) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Description_Lang_esES` varchar(200) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Description_Lang_esMX` varchar(200) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Description_Lang_ruRU` varchar(200) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Description_Lang_ptPT` varchar(200) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Description_Lang_ptBR` varchar(200) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Description_Lang_itIT` varchar(200) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Description_Lang_Unk` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Description_Lang_Mask` int unsigned NOT NULL DEFAULT '0',
  `Category` int NOT NULL DEFAULT '0',
  `Points` int NOT NULL DEFAULT '0',
  `Ui_Order` int NOT NULL DEFAULT '0',
  `Flags` int NOT NULL DEFAULT '0',
  `IconID` int NOT NULL DEFAULT '0',
  `Reward_Lang_enUS` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Reward_Lang_enGB` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Reward_Lang_koKR` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Reward_Lang_frFR` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Reward_Lang_deDE` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Reward_Lang_enCN` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Reward_Lang_zhCN` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Reward_Lang_enTW` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Reward_Lang_zhTW` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Reward_Lang_esES` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Reward_Lang_esMX` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Reward_Lang_ruRU` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Reward_Lang_ptPT` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Reward_Lang_ptBR` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Reward_Lang_itIT` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Reward_Lang_Unk` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Reward_Lang_Mask` int unsigned NOT NULL DEFAULT '0',
  `Minimum_Criteria` int NOT NULL DEFAULT '0',
  `Shares_Criteria` int NOT NULL DEFAULT '0',
  PRIMARY KEY (`ID`) USING BTREE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Dumping data for table acore_world.achievement_dbc: ~52 rows (approximately)
DELETE FROM `achievement_dbc`;
INSERT INTO `achievement_dbc` (`ID`, `Faction`, `Instance_Id`, `Supercedes`, `Title_Lang_enUS`, `Title_Lang_enGB`, `Title_Lang_koKR`, `Title_Lang_frFR`, `Title_Lang_deDE`, `Title_Lang_enCN`, `Title_Lang_zhCN`, `Title_Lang_enTW`, `Title_Lang_zhTW`, `Title_Lang_esES`, `Title_Lang_esMX`, `Title_Lang_ruRU`, `Title_Lang_ptPT`, `Title_Lang_ptBR`, `Title_Lang_itIT`, `Title_Lang_Unk`, `Title_Lang_Mask`, `Description_Lang_enUS`, `Description_Lang_enGB`, `Description_Lang_koKR`, `Description_Lang_frFR`, `Description_Lang_deDE`, `Description_Lang_enCN`, `Description_Lang_zhCN`, `Description_Lang_enTW`, `Description_Lang_zhTW`, `Description_Lang_esES`, `Description_Lang_esMX`, `Description_Lang_ruRU`, `Description_Lang_ptPT`, `Description_Lang_ptBR`, `Description_Lang_itIT`, `Description_Lang_Unk`, `Description_Lang_Mask`, `Category`, `Points`, `Ui_Order`, `Flags`, `IconID`, `Reward_Lang_enUS`, `Reward_Lang_enGB`, `Reward_Lang_koKR`, `Reward_Lang_frFR`, `Reward_Lang_deDE`, `Reward_Lang_enCN`, `Reward_Lang_zhCN`, `Reward_Lang_enTW`, `Reward_Lang_zhTW`, `Reward_Lang_esES`, `Reward_Lang_esMX`, `Reward_Lang_ruRU`, `Reward_Lang_ptPT`, `Reward_Lang_ptBR`, `Reward_Lang_itIT`, `Reward_Lang_Unk`, `Reward_Lang_Mask`, `Minimum_Criteria`, `Shares_Criteria`) VALUES
	(533, -1, 533, 0, 'Naxxramas (Level 60)', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Defeat the classic, level 60 version of Kel\'Thuzad.', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 81, 0, 154, 0, 1898, '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712172, 1, 0),
	(3696, -1, -1, 0, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, 0, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, 0, 0, 0, 0, 2, 0, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, 0, 1, 0),
	(4788, -1, -1, 0, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, 0, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, 0, 0, 0, 0, 2, 0, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, 0, 1, 0),
	(4789, -1, -1, 0, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, 0, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, 0, 0, 0, 0, 2, 0, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, 0, 1, 0),
	(60010, -1, -1, 0, 'The Unfallen', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Complete the Azeroth campaign of Oath of the Unfallen.', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 92, 0, 10, 0, 3268, 'Title: the Unfallen', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 1, 0),
	(60011, -1, -1, 0, 'Deathless Beyond the Portal', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Complete the Outland campaign of Oath of the Unfallen.', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 92, 0, 11, 0, 3268, 'Title: the Deathless', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 1, 0),
	(60012, -1, -1, 0, 'Death Has No Claim', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Complete the Northrend campaign of Oath of the Unfallen.', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 92, 0, 12, 0, 3268, 'Title: the Unbroken', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 1, 0),
	(60013, -1, -1, 0, 'Not Yet', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Complete all three campaigns of Oath of the Unfallen.', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 81, 0, 13, 0, 3268, 'Title: Death\'s Denial', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 1, 0),
	(60014, -1, -1, 0, 'Made in Azeroth', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Complete the Azeroth campaign of Oath of the Self-Made.', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 92, 0, 14, 0, 1970, 'Title: the Self-Made', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 1, 0),
	(60015, -1, -1, 0, 'By My Own Hands', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Complete the Outland campaign of Oath of the Self-Made.', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 92, 0, 15, 0, 1970, 'Title: the Resourceful', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 1, 0),
	(60016, -1, -1, 0, 'Nothing Given', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Complete the Northrend campaign of Oath of the Self-Made.', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 92, 0, 16, 0, 1970, 'Title: Master of Means', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 1, 0),
	(60017, -1, -1, 0, 'From Nothing', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Complete all three campaigns of Oath of the Self-Made.', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 81, 0, 17, 0, 1970, 'Title: the Self-Sufficient', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 1, 0),
	(60018, -1, -1, 0, 'Through Adversity', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Complete the Azeroth campaign of Oath of Adversity.', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 92, 0, 18, 0, 332, 'Title: the Hardened', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 1, 0),
	(60019, -1, -1, 0, 'Tempered Beyond the Portal', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Complete the Outland campaign of Oath of Adversity.', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 92, 0, 19, 0, 332, 'Title: the Tempered', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 1, 0),
	(60020, -1, -1, 0, 'Against a Cruel World', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Complete the Northrend campaign of Oath of Adversity.', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 92, 0, 20, 0, 332, 'Title: the Relentless', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 1, 0),
	(60021, -1, -1, 0, 'Harder Than Steel', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Complete all three campaigns of Oath of Adversity.', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 81, 0, 21, 0, 332, 'Title: the Adversary', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 1, 0),
	(60022, -1, -1, 0, 'The Long Road', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Complete the Azeroth campaign of Oath of the Wanderer.', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 92, 0, 22, 0, 375, 'Title: the Wayfarer', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 1, 0),
	(60023, -1, -1, 0, 'On Foot Beyond the Portal', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Complete the Outland campaign of Oath of the Wanderer.', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 92, 0, 23, 0, 375, 'Title: the Farstrider', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 1, 0),
	(60024, -1, -1, 0, 'Across the Frozen World', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Complete the Northrend campaign of Oath of the Wanderer.', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 92, 0, 24, 0, 375, 'Title: the Worldwalker', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 1, 0),
	(60025, -1, -1, 0, 'Every Mile Earned', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Complete all three campaigns of Oath of the Wanderer.', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 81, 0, 25, 0, 375, 'Title: Walker of Worlds', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 1, 0),
	(60026, -1, -1, 0, 'Nothing Fancy', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Complete the Azeroth campaign of Oath of the Underdog.', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 92, 0, 26, 0, 262, 'Title: the Underdog', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 1, 0),
	(60027, -1, -1, 0, 'Against the Odds', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Complete the Outland campaign of Oath of the Underdog.', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 92, 0, 27, 0, 262, 'Title: Against the Odds', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 1, 0),
	(60028, -1, -1, 0, 'Victory in Rags', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Complete the Northrend campaign of Oath of the Underdog.', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 92, 0, 28, 0, 262, 'Title: the Triumphant', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 1, 0),
	(60029, -1, -1, 0, 'Who Needs Epics?', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Complete all three campaigns of Oath of the Underdog.', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 81, 0, 29, 0, 262, 'Title: Clad in Victory', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 1, 0),
	(60030, -1, -1, 0, 'Dungeon-Born', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Complete the Azeroth campaign of Oath of the Dungeoneer.', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 92, 0, 30, 0, 3819, 'Title: the Dungeoneer', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 1, 0),
	(60031, -1, -1, 0, 'Alone Below', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Complete the Outland campaign of Oath of the Dungeoneer.', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 92, 0, 31, 0, 3819, 'Title: the Delver', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 1, 0),
	(60032, -1, -1, 0, 'Depths Conquered', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Complete the Northrend campaign of Oath of the Dungeoneer.', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 92, 0, 32, 0, 3819, 'Title: Master of Depths', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 1, 0),
	(60033, -1, -1, 0, 'One Adventurer Required', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Complete all three campaigns of Oath of the Dungeoneer.', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 81, 0, 33, 0, 3819, 'Title: the Dungeonbreaker', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 1, 0),
	(60034, -1, -1, 0, 'A Copper Saved', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Complete the Azeroth campaign of Oath of Privation.', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 92, 0, 34, 0, 3300, 'Title: the Penniless', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 1, 0),
	(60035, -1, -1, 0, 'Lean Years', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Complete the Outland campaign of Oath of Privation.', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 92, 0, 35, 0, 3300, 'Title: the Frugal', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 1, 0),
	(60036, -1, -1, 0, 'Fortune Deferred', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Complete the Northrend campaign of Oath of Privation.', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 92, 0, 36, 0, 3300, 'Title: the Abstinent', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 1, 0),
	(60037, -1, -1, 0, 'Worth the Wait', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Complete all three campaigns of Oath of Privation.', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 81, 0, 37, 0, 3300, 'Title: Master of Fortune', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 1, 0),
	(60038, -1, -1, 0, 'Always Looking Back', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Complete the Azeroth campaign of The Hunted.', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 92, 0, 38, 0, 2740, 'Title: the Hunted', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 1, 0),
	(60039, -1, -1, 0, 'Still They Follow', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Complete the Outland campaign of The Hunted.', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 92, 0, 39, 0, 2740, 'Title: the Elusive', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 1, 0),
	(60040, -1, -1, 0, 'Nowhere Left to Run', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Complete the Northrend campaign of The Hunted.', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 92, 0, 40, 0, 2740, 'Title: the Uncatchable', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 1, 0),
	(60041, -1, -1, 0, 'Come and Find Me', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Complete all three campaigns of The Hunted.', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 81, 0, 41, 0, 2740, 'Title: the Untouchable', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 1, 0),
	(60042, -1, -1, 0, 'Twofold Trial: Azeroth', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Complete 2 eligible simultaneous challenges through the Azeroth campaign. Only the highest campaign stack grants its buff.', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 81, 0, 42, 0, 3268, 'Title: the Double-Bound', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 1, 0),
	(60043, -1, -1, 0, 'Fourfold Crucible: Azeroth', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Complete 4 eligible simultaneous challenges through the Azeroth campaign. Only the highest campaign stack grants its buff.', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 81, 0, 43, 0, 3268, 'Title: Bearer of Four', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 1, 0),
	(60044, -1, -1, 0, 'Sixfold Burden: Azeroth', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Complete 6 eligible simultaneous challenges through the Azeroth campaign. Only the highest campaign stack grants its buff.', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 81, 0, 44, 0, 3268, 'Title: the Iron-Oathed', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 1, 0),
	(60045, -1, -1, 0, 'The Impossible Road: Azeroth', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Complete 8 eligible simultaneous challenges through the Azeroth campaign. Only the highest campaign stack grants its buff.', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 81, 0, 45, 0, 3268, 'Title: the Oathforged', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 1, 0),
	(60046, -1, -1, 0, 'Twofold Trial: Outland', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Complete 2 eligible simultaneous challenges through the Outland campaign. Only the highest campaign stack grants its buff.', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 81, 0, 46, 0, 3268, 'Title: the Double-Bound', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 1, 0),
	(60047, -1, -1, 0, 'Fourfold Crucible: Outland', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Complete 4 eligible simultaneous challenges through the Outland campaign. Only the highest campaign stack grants its buff.', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 81, 0, 47, 0, 3268, 'Title: Bearer of Four', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 1, 0),
	(60048, -1, -1, 0, 'Sixfold Burden: Outland', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Complete 6 eligible simultaneous challenges through the Outland campaign. Only the highest campaign stack grants its buff.', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 81, 0, 48, 0, 3268, 'Title: the Iron-Oathed', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 1, 0),
	(60049, -1, -1, 0, 'The Impossible Road: Outland', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Complete 8 eligible simultaneous challenges through the Outland campaign. Only the highest campaign stack grants its buff.', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 81, 0, 49, 0, 3268, 'Title: the Oathforged', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 1, 0),
	(60050, -1, -1, 0, 'Twofold Trial: Northrend', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Complete 2 eligible simultaneous challenges through the Northrend campaign. Only the highest campaign stack grants its buff.', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 81, 0, 50, 0, 3268, 'Title: the Double-Bound', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 1, 0),
	(60051, -1, -1, 0, 'Fourfold Crucible: Northrend', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Complete 4 eligible simultaneous challenges through the Northrend campaign. Only the highest campaign stack grants its buff.', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 81, 0, 51, 0, 3268, 'Title: Bearer of Four', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 1, 0),
	(60052, -1, -1, 0, 'Sixfold Burden: Northrend', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Complete 6 eligible simultaneous challenges through the Northrend campaign. Only the highest campaign stack grants its buff.', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 81, 0, 52, 0, 3268, 'Title: the Iron-Oathed', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 1, 0),
	(60053, -1, -1, 0, 'The Impossible Road: Northrend', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Complete 8 eligible simultaneous challenges through the Northrend campaign. Only the highest campaign stack grants its buff.', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 81, 0, 53, 0, 3268, 'Title: the Oathforged', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 1, 0),
	(60054, -1, -1, 0, 'Two Oaths, One Life', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Complete the same 2 or more eligible challenges in all three campaigns. Full journey stack rewards accumulate through each achieved tier.', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 81, 0, 54, 0, 3268, 'Title: the Steadfast', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 1, 0),
	(60055, -1, -1, 0, 'Four Roads to Ruin', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Complete the same 4 or more eligible challenges in all three campaigns. Full journey stack rewards accumulate through each achieved tier.', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 81, 0, 55, 0, 3268, 'Title: the Resolute', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 1, 0),
	(60056, -1, -1, 0, 'Six Burdens Carried', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Complete the same 6 or more eligible challenges in all three campaigns. Full journey stack rewards accumulate through each achieved tier.', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 81, 0, 56, 0, 3268, 'Title: the Indomitable', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 1, 0),
	(60057, -1, -1, 0, 'The Eightfold Trial', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Complete the same 8 or more eligible challenges in all three campaigns. Full journey stack rewards accumulate through each achieved tier.', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 81, 0, 57, 0, 3268, 'Title: the Oathsworn', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 1, 0),
	(60058, -1, -1, 0, 'Slow and Steady', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Complete the Azeroth bracket of Oath of Slow and Steady.', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 92, 0, 58, 0, 1668, 'Title: the Patient', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 1, 0),
	(60059, -1, -1, 0, 'No Hurry Beyond the Portal', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Complete the Outland bracket of Oath of Slow and Steady.', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 92, 0, 59, 0, 1668, 'Title: the Steadfast', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 1, 0),
	(60060, -1, -1, 0, 'The Long Road North', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Complete the Northrend bracket of Oath of Slow and Steady.', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 92, 0, 60, 0, 1668, 'Title: the Tireless', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 1, 0),
	(60061, -1, -1, 0, 'The Long Road', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Complete all three brackets of Oath of Slow and Steady.', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 81, 0, 61, 0, 1668, 'Title: Master of the Long Road', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 1, 0);

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
