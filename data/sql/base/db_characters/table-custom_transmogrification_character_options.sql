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

-- Dumping structure for table acore_characters.custom_transmogrification_character_options
DROP TABLE IF EXISTS `custom_transmogrification_character_options`;
CREATE TABLE IF NOT EXISTS `custom_transmogrification_character_options` (
  `Owner` int unsigned NOT NULL COMMENT 'Player guidLow',
  `BackSheathFlip` tinyint unsigned NOT NULL DEFAULT '0',
  `MainHandWeaponFlip` tinyint unsigned NOT NULL DEFAULT '0',
  `OffHandWeaponFlip` tinyint unsigned NOT NULL DEFAULT '0',
  `MainHandReverseGrip` tinyint unsigned NOT NULL DEFAULT '0',
  `OffHandReverseGrip` tinyint unsigned NOT NULL DEFAULT '0',
  PRIMARY KEY (`Owner`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='Per-character WarcraftXL transmog presentation options';

-- Dumping data for table acore_characters.custom_transmogrification_character_options: ~6 rows (approximately)
DELETE FROM `custom_transmogrification_character_options`;
INSERT INTO `custom_transmogrification_character_options` (`Owner`, `BackSheathFlip`, `MainHandWeaponFlip`, `OffHandWeaponFlip`, `MainHandReverseGrip`, `OffHandReverseGrip`) VALUES
	(2, 0, 0, 0, 0, 0),
	(10, 1, 0, 0, 0, 0),
	(13, 0, 0, 0, 0, 0),
	(39, 1, 0, 0, 0, 0),
	(43, 1, 0, 0, 0, 0),
	(54, 0, 0, 0, 0, 0);

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
