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

-- Dumping structure for table acore_characters.custom_transmogrification_dyes
DROP TABLE IF EXISTS `custom_transmogrification_dyes`;
CREATE TABLE IF NOT EXISTS `custom_transmogrification_dyes` (
  `Owner` int unsigned NOT NULL COMMENT 'Player guidLow',
  `Slot` tinyint unsigned NOT NULL COMMENT 'WoW equipment slot',
  `FormatVersion` tinyint unsigned NOT NULL DEFAULT '1',
  `Mode` tinyint unsigned NOT NULL DEFAULT '0',
  `Preset` varchar(32) NOT NULL DEFAULT '',
  `DyeData` varchar(192) NOT NULL COMMENT 'Validated byte-valued dye recipe',
  PRIMARY KEY (`Owner`,`Slot`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='Per-character WarcraftXL gear dyes';

-- Dumping data for table acore_characters.custom_transmogrification_dyes: ~26 rows (approximately)
DELETE FROM `custom_transmogrification_dyes`;
INSERT INTO `custom_transmogrification_dyes` (`Owner`, `Slot`, `FormatVersion`, `Mode`, `Preset`, `DyeData`) VALUES
	(2, 0, 1, 2, 'crimson', '3,1,38,4,7,159,18,28,255,110,110,140'),
	(2, 2, 1, 2, 'crimson', '3,1,38,4,7,159,18,28,255,110,110,153'),
	(13, 0, 1, 2, 'violet', '3,1,28,11,52,107,40,184,217,156,255'),
	(13, 2, 1, 2, 'violet', '3,1,28,11,52,107,40,184,217,156,255'),
	(13, 3, 1, 2, 'violet', '3,1,28,11,52,107,40,184,217,156,255'),
	(13, 4, 1, 2, 'violet', '3,1,28,11,52,107,40,184,217,156,255'),
	(13, 5, 1, 2, 'violet', '3,1,28,11,52,107,40,184,217,156,255'),
	(13, 6, 1, 2, 'violet', '3,1,28,11,52,107,40,184,217,156,255'),
	(13, 7, 1, 2, 'violet', '3,1,28,11,52,107,40,184,217,156,255'),
	(13, 8, 1, 2, 'violet', '3,1,28,11,52,107,40,184,217,156,255'),
	(13, 9, 1, 2, 'violet', '3,1,28,11,52,107,40,184,217,156,255'),
	(13, 15, 1, 2, 'violet', '3,1,28,11,52,107,40,184,217,156,255'),
	(13, 16, 1, 2, 'violet', '3,1,28,11,52,107,40,184,217,156,255'),
	(13, 17, 1, 2, 'violet', '3,1,28,11,52,107,40,184,217,156,255'),
	(15, 0, 1, 2, 'violet', '3,1,28,11,52,107,40,184,217,156,255'),
	(15, 2, 1, 2, 'violet', '3,1,28,11,52,107,40,184,217,156,255'),
	(15, 3, 1, 2, 'violet', '3,1,28,11,52,107,40,184,217,156,255'),
	(15, 4, 1, 2, 'violet', '3,1,28,11,52,107,40,184,217,156,255'),
	(15, 5, 1, 2, 'violet', '3,1,28,11,52,107,40,184,217,156,255'),
	(15, 6, 1, 2, 'violet', '3,1,28,11,52,107,40,184,217,156,255'),
	(15, 7, 1, 2, 'violet', '3,1,28,11,52,107,40,184,217,156,255'),
	(15, 8, 1, 2, 'violet', '3,1,28,11,52,107,40,184,217,156,255'),
	(15, 9, 1, 2, 'violet', '3,1,28,11,52,107,40,184,217,156,255'),
	(15, 15, 1, 2, 'violet', '3,1,28,11,52,107,40,184,217,156,255'),
	(15, 16, 1, 2, 'violet', '3,1,28,11,52,107,40,184,217,156,255'),
	(15, 17, 1, 2, 'violet', '3,1,28,11,52,107,40,184,217,156,255');

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
