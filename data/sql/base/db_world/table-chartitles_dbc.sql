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

-- Dumping structure for table acore_world.chartitles_dbc
DROP TABLE IF EXISTS `chartitles_dbc`;
CREATE TABLE IF NOT EXISTS `chartitles_dbc` (
  `ID` int NOT NULL DEFAULT '0',
  `Condition_ID` int NOT NULL DEFAULT '0',
  `Name_Lang_enUS` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Name_Lang_enGB` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Name_Lang_koKR` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Name_Lang_frFR` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Name_Lang_deDE` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Name_Lang_enCN` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Name_Lang_zhCN` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Name_Lang_enTW` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Name_Lang_zhTW` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Name_Lang_esES` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Name_Lang_esMX` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Name_Lang_ruRU` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Name_Lang_ptPT` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Name_Lang_ptBR` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Name_Lang_itIT` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Name_Lang_Unk` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Name_Lang_Mask` int unsigned NOT NULL DEFAULT '0',
  `Name1_Lang_enUS` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Name1_Lang_enGB` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Name1_Lang_koKR` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Name1_Lang_frFR` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Name1_Lang_deDE` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Name1_Lang_enCN` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Name1_Lang_zhCN` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Name1_Lang_enTW` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Name1_Lang_zhTW` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Name1_Lang_esES` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Name1_Lang_esMX` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Name1_Lang_ruRU` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Name1_Lang_ptPT` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Name1_Lang_ptBR` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Name1_Lang_itIT` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Name1_Lang_Unk` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Name1_Lang_Mask` int unsigned NOT NULL DEFAULT '0',
  `Mask_ID` int NOT NULL DEFAULT '0',
  PRIMARY KEY (`ID`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Dumping data for table acore_world.chartitles_dbc: ~44 rows (approximately)
DELETE FROM `chartitles_dbc`;
INSERT INTO `chartitles_dbc` (`ID`, `Condition_ID`, `Name_Lang_enUS`, `Name_Lang_enGB`, `Name_Lang_koKR`, `Name_Lang_frFR`, `Name_Lang_deDE`, `Name_Lang_enCN`, `Name_Lang_zhCN`, `Name_Lang_enTW`, `Name_Lang_zhTW`, `Name_Lang_esES`, `Name_Lang_esMX`, `Name_Lang_ruRU`, `Name_Lang_ptPT`, `Name_Lang_ptBR`, `Name_Lang_itIT`, `Name_Lang_Unk`, `Name_Lang_Mask`, `Name1_Lang_enUS`, `Name1_Lang_enGB`, `Name1_Lang_koKR`, `Name1_Lang_frFR`, `Name1_Lang_deDE`, `Name1_Lang_enCN`, `Name1_Lang_zhCN`, `Name1_Lang_enTW`, `Name1_Lang_zhTW`, `Name1_Lang_esES`, `Name1_Lang_esMX`, `Name1_Lang_ruRU`, `Name1_Lang_ptPT`, `Name1_Lang_ptBR`, `Name1_Lang_itIT`, `Name1_Lang_Unk`, `Name1_Lang_Mask`, `Mask_ID`) VALUES
	(60010, 0, '%s the Unfallen', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, '%s the Unfallen', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 144),
	(60011, 0, '%s the Deathless', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, '%s the Deathless', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 145),
	(60012, 0, '%s the Unbroken', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, '%s the Unbroken', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 146),
	(60013, 0, '%s Death\'s Denial', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, '%s Death\'s Denial', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 147),
	(60014, 0, '%s the Self-Made', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, '%s the Self-Made', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 148),
	(60015, 0, '%s the Resourceful', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, '%s the Resourceful', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 149),
	(60016, 0, '%s Master of Means', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, '%s Master of Means', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 150),
	(60017, 0, '%s the Self-Sufficient', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, '%s the Self-Sufficient', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 151),
	(60018, 0, '%s the Hardened', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, '%s the Hardened', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 152),
	(60019, 0, '%s the Tempered', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, '%s the Tempered', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 153),
	(60020, 0, '%s the Relentless', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, '%s the Relentless', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 154),
	(60021, 0, '%s the Adversary', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, '%s the Adversary', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 155),
	(60022, 0, '%s the Wayfarer', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, '%s the Wayfarer', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 156),
	(60023, 0, '%s the Farstrider', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, '%s the Farstrider', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 157),
	(60024, 0, '%s the Worldwalker', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, '%s the Worldwalker', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 158),
	(60025, 0, '%s Walker of Worlds', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, '%s Walker of Worlds', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 159),
	(60026, 0, '%s the Underdog', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, '%s the Underdog', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 160),
	(60027, 0, '%s Against the Odds', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, '%s Against the Odds', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 161),
	(60028, 0, '%s the Triumphant', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, '%s the Triumphant', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 162),
	(60029, 0, '%s Clad in Victory', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, '%s Clad in Victory', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 163),
	(60030, 0, '%s the Dungeoneer', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, '%s the Dungeoneer', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 164),
	(60031, 0, '%s the Delver', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, '%s the Delver', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 165),
	(60032, 0, '%s Master of Depths', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, '%s Master of Depths', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 166),
	(60033, 0, '%s the Dungeonbreaker', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, '%s the Dungeonbreaker', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 167),
	(60034, 0, '%s the Penniless', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, '%s the Penniless', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 168),
	(60035, 0, '%s the Frugal', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, '%s the Frugal', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 169),
	(60036, 0, '%s the Abstinent', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, '%s the Abstinent', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 170),
	(60037, 0, '%s Master of Fortune', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, '%s Master of Fortune', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 171),
	(60038, 0, '%s the Hunted', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, '%s the Hunted', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 172),
	(60039, 0, '%s the Elusive', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, '%s the Elusive', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 173),
	(60040, 0, '%s the Uncatchable', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, '%s the Uncatchable', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 174),
	(60041, 0, '%s the Untouchable', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, '%s the Untouchable', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 175),
	(60042, 0, '%s the Double-Bound', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, '%s the Double-Bound', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 176),
	(60043, 0, '%s Bearer of Four', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, '%s Bearer of Four', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 177),
	(60044, 0, '%s the Iron-Oathed', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, '%s the Iron-Oathed', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 178),
	(60045, 0, '%s the Oathforged', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, '%s the Oathforged', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 179),
	(60046, 0, '%s the Steadfast', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, '%s the Steadfast', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 180),
	(60047, 0, '%s the Resolute', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, '%s the Resolute', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 181),
	(60048, 0, '%s the Indomitable', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, '%s the Indomitable', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 182),
	(60049, 0, '%s the Oathsworn', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, '%s the Oathsworn', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 183),
	(60058, 0, '%s the Patient', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, '%s the Patient', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 184),
	(60059, 0, '%s the Steadfast', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, '%s the Steadfast', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 185),
	(60060, 0, '%s the Tireless', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, '%s the Tireless', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 186),
	(60061, 0, '%s Master of the Long Road', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, '%s Master of the Long Road', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 187);

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
