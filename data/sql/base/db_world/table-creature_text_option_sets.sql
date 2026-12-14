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

-- Dumping structure for table acore_world.creature_text_option_sets
DROP TABLE IF EXISTS `creature_text_option_sets`;
CREATE TABLE IF NOT EXISTS `creature_text_option_sets` (
  `SetID` tinyint unsigned NOT NULL,
  `Cooldown` int unsigned NOT NULL DEFAULT '0' COMMENT 'Group cooldown in ms before it can fire again',
  `TriggerChance` tinyint unsigned NOT NULL DEFAULT '100' COMMENT '0-100 pct chance to fire at all',
  `PlayerOnly` tinyint unsigned NOT NULL DEFAULT '0' COMMENT 'Only fire if target is a player',
  `comment` varchar(255) COLLATE utf8mb4_unicode_ci DEFAULT '',
  PRIMARY KEY (`SetID`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Dumping data for table acore_world.creature_text_option_sets: ~7 rows (approximately)
DELETE FROM `creature_text_option_sets`;
INSERT INTO `creature_text_option_sets` (`SetID`, `Cooldown`, `TriggerChance`, `PlayerOnly`, `comment`) VALUES
	(1, 6000, 100, 0, 'Standard kill yell: 6s cooldown'),
	(2, 6000, 100, 1, 'Player-only kill yell: 6s cooldown'),
	(3, 5000, 100, 1, 'Short cooldown player-only kill yell: 5s cooldown'),
	(4, 0, 30, 0, 'Chance-based: 30% trigger, no cooldown'),
	(5, 5000, 100, 0, 'Standard kill yell: 5s cooldown'),
	(6, 0, 25, 1, 'Chance-based: 25% trigger, player-only'),
	(7, 0, 50, 1, 'Chance-based: 50% trigger, player-only');

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
