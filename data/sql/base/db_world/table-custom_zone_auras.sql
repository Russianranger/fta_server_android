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

-- Dumping structure for table acore_world.custom_zone_auras
DROP TABLE IF EXISTS `custom_zone_auras`;
CREATE TABLE IF NOT EXISTS `custom_zone_auras` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `zoneId` int unsigned NOT NULL,
  `spellId` int unsigned NOT NULL,
  `enabled` tinyint unsigned NOT NULL DEFAULT '1',
  `comment` varchar(255) DEFAULT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_custom_zone_auras_zone` (`zoneId`),
  KEY `idx_custom_zone_auras_spell` (`spellId`),
  KEY `idx_custom_zone_auras_enabled` (`enabled`)
) ENGINE=InnoDB AUTO_INCREMENT=8 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- Dumping data for table acore_world.custom_zone_auras: ~7 rows (approximately)
DELETE FROM `custom_zone_auras`;
INSERT INTO `custom_zone_auras` (`id`, `zoneId`, `spellId`, `enabled`, `comment`) VALUES
	(1, 3430, 300318, 1, NULL),
	(2, 3483, 300353, 1, NULL),
	(3, 3521, 300384, 1, NULL),
	(4, 3519, 300389, 1, NULL),
	(5, 3518, 502634, 1, NULL),
	(6, 3522, 502635, 1, NULL),
	(7, 3523, 502637, 1, NULL);

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
