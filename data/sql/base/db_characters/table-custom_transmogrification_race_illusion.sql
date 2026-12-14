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

-- Dumping structure for table acore_characters.custom_transmogrification_race_illusion
DROP TABLE IF EXISTS `custom_transmogrification_race_illusion`;
CREATE TABLE IF NOT EXISTS `custom_transmogrification_race_illusion` (
  `Owner` int unsigned NOT NULL COMMENT 'Player guidLow',
  `Race` tinyint unsigned NOT NULL COMMENT 'Client-facing playable race display',
  `Skin` tinyint unsigned DEFAULT NULL,
  `Face` tinyint unsigned DEFAULT NULL,
  `HairStyle` tinyint unsigned DEFAULT NULL,
  `HairColor` tinyint unsigned DEFAULT NULL,
  `FacialStyle` tinyint unsigned DEFAULT NULL,
  PRIMARY KEY (`Owner`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='Per-character visual race illusion';

-- Dumping data for table acore_characters.custom_transmogrification_race_illusion: ~1 rows (approximately)
DELETE FROM `custom_transmogrification_race_illusion`;
INSERT INTO `custom_transmogrification_race_illusion` (`Owner`, `Race`, `Skin`, `Face`, `HairStyle`, `HairColor`, `FacialStyle`) VALUES
	(13, 3, 5, 1, 1, 3, 6);

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
