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

-- Dumping structure for table acore_characters.custom_transmogrification_enchant_visuals
DROP TABLE IF EXISTS `custom_transmogrification_enchant_visuals`;
CREATE TABLE IF NOT EXISTS `custom_transmogrification_enchant_visuals` (
  `GUID` int unsigned NOT NULL COMMENT 'Item guidLow',
  `EnchantID` int unsigned NOT NULL COMMENT 'SpellItemEnchantment.dbc entry used as the visible weapon enchant',
  `Owner` int unsigned NOT NULL COMMENT 'Player guidLow',
  PRIMARY KEY (`GUID`),
  KEY `Owner` (`Owner`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='Weapon enchant visuals for transmogrification';

-- Dumping data for table acore_characters.custom_transmogrification_enchant_visuals: ~6 rows (approximately)
DELETE FROM `custom_transmogrification_enchant_visuals`;
INSERT INTO `custom_transmogrification_enchant_visuals` (`GUID`, `EnchantID`, `Owner`) VALUES
	(32565988, 13, 2),
	(38314340, 13, 39),
	(39710061, 13, 43),
	(40495206, 13, 2),
	(40771095, 13, 2),
	(40836709, 65535, 2);

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
