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

-- Dumping structure for table acore_characters.custom_transmogrification_body_customization
DROP TABLE IF EXISTS `custom_transmogrification_body_customization`;
CREATE TABLE IF NOT EXISTS `custom_transmogrification_body_customization` (
  `Owner` int unsigned NOT NULL COMMENT 'Player guidLow',
  `FormatVersion` tinyint unsigned NOT NULL DEFAULT '2',
  `EyeEnabled` tinyint unsigned NOT NULL DEFAULT '0',
  `EyeRed` tinyint unsigned NOT NULL DEFAULT '90',
  `EyeGreen` tinyint unsigned NOT NULL DEFAULT '255',
  `EyeBlue` tinyint unsigned NOT NULL DEFAULT '120',
  `EyeStrength` tinyint unsigned NOT NULL DEFAULT '255',
  `SkinTintEnabled` tinyint unsigned NOT NULL DEFAULT '0',
  `SkinTintRed` tinyint unsigned NOT NULL DEFAULT '255',
  `SkinTintGreen` tinyint unsigned NOT NULL DEFAULT '255',
  `SkinTintBlue` tinyint unsigned NOT NULL DEFAULT '255',
  `SkinTintStrength` tinyint unsigned NOT NULL DEFAULT '255',
  PRIMARY KEY (`Owner`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='Per-character WarcraftXL body customization';

-- Dumping data for table acore_characters.custom_transmogrification_body_customization: ~2 rows (approximately)
DELETE FROM `custom_transmogrification_body_customization`;
INSERT INTO `custom_transmogrification_body_customization` (`Owner`, `FormatVersion`, `EyeEnabled`, `EyeRed`, `EyeGreen`, `EyeBlue`, `EyeStrength`, `SkinTintEnabled`, `SkinTintRed`, `SkinTintGreen`, `SkinTintBlue`, `SkinTintStrength`) VALUES
	(2, 2, 1, 170, 235, 255, 255, 0, 82, 154, 235, 255),
	(13, 2, 0, 90, 255, 120, 255, 0, 255, 255, 255, 255);

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
