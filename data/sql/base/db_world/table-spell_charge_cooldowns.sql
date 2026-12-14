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

-- Dumping structure for table acore_world.spell_charge_cooldowns
DROP TABLE IF EXISTS `spell_charge_cooldowns`;
CREATE TABLE IF NOT EXISTS `spell_charge_cooldowns` (
  `spell` int unsigned NOT NULL,
  `maxCharges` tinyint unsigned NOT NULL DEFAULT '2' COMMENT 'Supported range: 1 through 8',
  `recoveryTimeMs` int unsigned NOT NULL DEFAULT '0' COMMENT '0 = normal spell recovery; otherwise milliseconds',
  `comment` varchar(255) NOT NULL DEFAULT '',
  PRIMARY KEY (`spell`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- Dumping data for table acore_world.spell_charge_cooldowns: ~10 rows (approximately)
DELETE FROM `spell_charge_cooldowns`;
INSERT INTO `spell_charge_cooldowns` (`spell`, `maxCharges`, `recoveryTimeMs`, `comment`) VALUES
	(2643, 2, 0, 'Multi-Shot'),
	(8050, 2, 0, 'Flame Shock '),
	(16166, 3, 0, 'Elemental Mastery / Nature\'s Swiftness - shared 3 charges, native recovery per cast'),
	(16188, 3, 0, 'Elemental Mastery / Nature\'s Swiftness - shared 3 charges, native recovery per cast'),
	(19434, 2, 0, 'Aimed Shot'),
	(35395, 2, 0, 'Crusader Strike'),
	(301668, 3, 0, 'Grappling Hook'),
	(601394, 2, 12000, 'Shadow Word: Death - all seven ranks share two independent 12 second charges'),
	(940304, 2, 60000, 'Divine Steed - two independent 60 second charges');

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
