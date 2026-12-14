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

-- Dumping structure for table acore_world.mod_configurable_boss_loot_once
DROP TABLE IF EXISTS `mod_configurable_boss_loot_once`;
CREATE TABLE IF NOT EXISTS `mod_configurable_boss_loot_once` (
  `keyname` varchar(191) NOT NULL,
  `dropped` tinyint(1) NOT NULL DEFAULT '0',
  `last_drop_time` bigint unsigned NOT NULL DEFAULT '0',
  `last_killer` varchar(64) DEFAULT NULL,
  `last_looter` varchar(64) DEFAULT NULL,
  `npc_entry` int unsigned NOT NULL DEFAULT '0',
  `item_entry` int unsigned NOT NULL DEFAULT '0',
  PRIMARY KEY (`keyname`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb3;

-- Dumping data for table acore_world.mod_configurable_boss_loot_once: ~0 rows (approximately)
DELETE FROM `mod_configurable_boss_loot_once`;
INSERT INTO `mod_configurable_boss_loot_once` (`keyname`, `dropped`, `last_drop_time`, `last_killer`, `last_looter`, `npc_entry`, `item_entry`) VALUES
	('geddon_17782_once', 0, 0, NULL, NULL, 12056, 17782);

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
