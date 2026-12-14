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

-- Dumping structure for table acore_world.statbooster_enchant_scores
DROP TABLE IF EXISTS `statbooster_enchant_scores`;
CREATE TABLE IF NOT EXISTS `statbooster_enchant_scores` (
  `mod_type` tinyint unsigned NOT NULL DEFAULT '0' COMMENT '0=item stat / stat enchant arg, 1=aura type',
  `mod_id` int unsigned NOT NULL DEFAULT '0',
  `subclass` int unsigned NOT NULL DEFAULT '0' COMMENT '0=any item subclass',
  `tank_score` int unsigned NOT NULL DEFAULT '0',
  `phys_score` int unsigned NOT NULL DEFAULT '0',
  `spell_score` int unsigned NOT NULL DEFAULT '0',
  `hybrid_score` int unsigned NOT NULL DEFAULT '0',
  `comment` varchar(128) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT '',
  PRIMARY KEY (`mod_type`,`mod_id`,`subclass`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Dumping data for table acore_world.statbooster_enchant_scores: ~33 rows (approximately)
DELETE FROM `statbooster_enchant_scores`;
INSERT INTO `statbooster_enchant_scores` (`mod_type`, `mod_id`, `subclass`, `tank_score`, `phys_score`, `spell_score`, `hybrid_score`, `comment`) VALUES
	(0, 3, 0, 0, 5, 0, 4, 'Agility'),
	(0, 4, 0, 3, 5, 0, 3, 'Strength'),
	(0, 5, 0, 0, 0, 5, 4, 'Intellect'),
	(0, 6, 0, 0, 0, 4, 3, 'Spirit'),
	(0, 7, 0, 3, 2, 2, 2, 'Stamina'),
	(0, 12, 0, 7, 0, 0, 0, 'Defense Rating'),
	(0, 13, 0, 6, 0, 0, 1, 'Dodge Rating'),
	(0, 14, 0, 6, 0, 0, 0, 'Parry Rating'),
	(0, 15, 0, 6, 0, 0, 0, 'Block Rating'),
	(0, 16, 0, 1, 5, 0, 2, 'Melee Hit Rating'),
	(0, 17, 0, 0, 5, 0, 0, 'Ranged Hit Rating'),
	(0, 18, 0, 0, 0, 5, 3, 'Spell Hit Rating'),
	(0, 19, 0, 0, 5, 0, 2, 'Melee Crit Rating'),
	(0, 20, 0, 0, 5, 0, 0, 'Ranged Crit Rating'),
	(0, 21, 0, 0, 0, 5, 3, 'Spell Crit Rating'),
	(0, 28, 0, 0, 5, 0, 2, 'Melee Haste Rating'),
	(0, 29, 0, 0, 5, 0, 0, 'Ranged Haste Rating'),
	(0, 30, 0, 0, 0, 5, 3, 'Spell Haste Rating'),
	(0, 31, 0, 1, 4, 4, 3, 'Hit Rating'),
	(0, 32, 0, 0, 4, 4, 3, 'Crit Rating'),
	(0, 35, 0, 2, 2, 2, 2, 'Resilience Rating'),
	(0, 36, 0, 0, 4, 4, 3, 'Haste Rating'),
	(0, 37, 0, 2, 5, 0, 3, 'Expertise Rating'),
	(0, 38, 0, 1, 6, 0, 4, 'Attack Power'),
	(0, 39, 0, 0, 6, 0, 0, 'Ranged Attack Power'),
	(0, 41, 0, 0, 0, 4, 3, 'Healing Done'),
	(0, 42, 0, 0, 0, 4, 3, 'Spell Damage Done'),
	(0, 43, 0, 0, 0, 4, 4, 'Mana Regen'),
	(0, 44, 0, 0, 6, 0, 3, 'Armor Penetration Rating'),
	(0, 45, 0, 0, 0, 6, 4, 'Spell Power'),
	(0, 46, 0, 2, 1, 1, 1, 'Health Regen'),
	(0, 47, 0, 0, 0, 4, 3, 'Spell Penetration'),
	(0, 48, 0, 5, 0, 0, 0, 'Block Value');

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
