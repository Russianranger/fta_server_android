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

-- Dumping structure for table acore_world.mod_timewalking_map
DROP TABLE IF EXISTS `mod_timewalking_map`;
CREATE TABLE IF NOT EXISTS `mod_timewalking_map` (
  `map_id` mediumint unsigned NOT NULL,
  `enabled` tinyint unsigned NOT NULL DEFAULT '1',
  `min_player_level` tinyint unsigned NOT NULL DEFAULT '70',
  `max_player_level` tinyint unsigned NOT NULL DEFAULT '80',
  `min_target_level` tinyint unsigned NOT NULL DEFAULT '70',
  `max_target_level` tinyint unsigned NOT NULL DEFAULT '80',
  `source_min_level` tinyint unsigned NOT NULL DEFAULT '0' COMMENT 'Original bottom creature level for preserving relative level spread. 0 = discover dynamically.',
  `source_max_level` tinyint unsigned NOT NULL DEFAULT '0' COMMENT 'Original top creature/boss level for preserving relative level spread. 0 = discover dynamically.',
  `team` tinyint unsigned NOT NULL DEFAULT '0' COMMENT '0 both, 1 Alliance, 2 Horde',
  `instance_mode` varchar(8) NOT NULL DEFAULT 'normal' COMMENT 'normal/heroic for dungeons; 10m/25m/10h/25h for raids. Use 10h for Individual Progression legacy Naxx40/Onyxia40.',
  `min_group_members` tinyint unsigned NOT NULL DEFAULT '1' COMMENT 'Minimum active group members required to start, counting online players and active NPCBots',
  `max_group_members` tinyint unsigned NOT NULL DEFAULT '40' COMMENT 'Maximum active group members allowed to start, counting online players and active NPCBots',
  `weight` int unsigned NOT NULL DEFAULT '1',
  `scale_health` float NOT NULL DEFAULT '1' COMMENT 'Per-map health multiplier. Combines with config as map + config - 1.',
  `scale_mana` float NOT NULL DEFAULT '1' COMMENT 'Per-map mana multiplier. Combines with config as map + config - 1.',
  `scale_armor` float NOT NULL DEFAULT '1' COMMENT 'Per-map armor multiplier. Combines with config as map + config - 1.',
  `scale_damage` float NOT NULL DEFAULT '1' COMMENT 'Per-map damage multiplier. Combines with config as map + config - 1.',
  `scale_boss_health` float NOT NULL DEFAULT '1' COMMENT 'Per-map boss health multiplier. Combines with config as map + config - 1, then applies as the boss-only layer.',
  `scale_boss_damage` float NOT NULL DEFAULT '1' COMMENT 'Per-map boss damage multiplier. Combines with config as map + config - 1, then applies as the boss-only layer.',
  `scale_boss_armor` float NOT NULL DEFAULT '1' COMMENT 'Per-map boss armor multiplier. Combines with config as map + config - 1, then applies as the boss-only layer.',
  `teleport_x` float NOT NULL DEFAULT '0',
  `teleport_y` float NOT NULL DEFAULT '0',
  `teleport_z` float NOT NULL DEFAULT '0',
  `teleport_o` float NOT NULL DEFAULT '0',
  `comment` varchar(120) NOT NULL DEFAULT '',
  PRIMARY KEY (`map_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- Dumping data for table acore_world.mod_timewalking_map: ~17 rows (approximately)
DELETE FROM `mod_timewalking_map`;
INSERT INTO `mod_timewalking_map` (`map_id`, `enabled`, `min_player_level`, `max_player_level`, `min_target_level`, `max_target_level`, `source_min_level`, `source_max_level`, `team`, `instance_mode`, `min_group_members`, `max_group_members`, `weight`, `scale_health`, `scale_mana`, `scale_armor`, `scale_damage`, `scale_boss_health`, `scale_boss_damage`, `scale_boss_armor`, `teleport_x`, `teleport_y`, `teleport_z`, `teleport_o`, `comment`) VALUES
	(33, 1, 70, 80, 70, 80, 0, 26, 0, 'normal', 5, 5, 10, 1.2, 1, 1, 1.8, 1.2, 2, 1, -229.135, 2109.18, 76.8898, 1.267, 'Shadowfang Keep'),
	(34, 1, 70, 80, 70, 80, 0, 25, 0, 'normal', 5, 5, 10, 1.3, 1, 1, 1.8, 1.3, 2, 1, 54.23, 0.28, -18.34, 6.26, 'The Stockade'),
	(36, 1, 70, 80, 70, 80, 0, 21, 0, 'normal', 5, 5, 10, 1.4, 1, 1, 2, 1.4, 2, 1, -16.4, -383.07, 61.78, 1.86, 'The Deadmines'),
	(90, 1, 70, 80, 70, 80, 0, 34, 0, 'normal', 5, 5, 10, 1.3, 1, 1, 1.5, 1.34, 1.4, 1, -332.22, -2.28, -150.86, 2.77, 'Gnomeregan'),
	(109, 1, 70, 80, 70, 80, 0, 55, 0, 'normal', 5, 5, 10, 1.28, 1, 1, 1.3, 1.28, 1, 1, -319.24, 99.9, -131.85, 3.19, 'Sunken Temple'),
	(189, 1, 70, 80, 70, 80, 0, 44, 0, 'normal', 5, 5, 10, 1.26, 1, 1, 1.3, 1.26, 1, 1, 1688.99, 1053.48, 18.68, 0, 'Scarlet Monastery'),
	(229, 1, 70, 80, 70, 80, 0, 62, 0, 'normal', 5, 5, 10, 1.25, 1, 1, 1.3, 1.26, 1, 1, 78.5083, -225.044, 49.839, 5.1, 'Blackrock Spire'),
	(230, 1, 70, 80, 70, 80, 0, 59, 0, 'normal', 5, 5, 10, 1.28, 1, 1, 1.1, 1.23, 1, 1, 456.929, 34.0923, -68.0896, 4.71239, 'Blackrock Depths'),
	(289, 1, 70, 80, 70, 80, 0, 61, 0, 'normal', 5, 5, 10, 1.28, 1, 1, 1.3, 1.3, 1, 1, 196.37, 127.05, 134.91, 6.09, 'Scholomance'),
	(309, 1, 70, 80, 70, 80, 0, 63, 0, '25m', 20, 25, 10, 2.7, 1, 1, 1.35, 1.2, 1, 1, -11916.1, -1230.53, 92.5334, 4.71867, 'Zul Gurub'),
	(329, 1, 70, 80, 70, 80, 0, 62, 0, 'normal', 5, 5, 10, 1.23, 1, 1, 1.3, 1.3, 1, 1, 3593.15, -3646.56, 138.5, 5.33, 'Stratholme Undead'),
	(389, 1, 70, 80, 70, 80, 0, 16, 0, 'normal', 5, 5, 10, 1.45, 1, 1.25, 2, 1.45, 1.3, 1, 3.81, -14.82, -17.84, 4.39, 'Ragefire Chasm'),
	(409, 1, 70, 80, 70, 80, 0, 63, 0, '25m', 20, 25, 10, 1.2, 1, 1, 1.3, 1.4, 1, 1, 1091.89, -466.985, -105.084, 3.14159, 'Molten Core'),
	(509, 1, 70, 80, 70, 80, 0, 63, 0, '25m', 20, 25, 10, 1.35, 1, 1, 1.15, 1.2, 1, 1, -8429.74, 1512.14, 31.91, 2.58, 'Ruins of AhnQiraj'),
	(532, 1, 80, 80, 80, 80, 0, 73, 0, '10m', 8, 10, 10, 1.24, 1, 1, 1.3, 1.41129, 1, 1, -11100, -2003.98, 49.8927, 0.577268, 'Karazhan'),
	(564, 1, 80, 80, 80, 80, 0, 73, 0, '25m', 20, 25, 10, 1.2, 1, 1, 1.1, 1, 1, 1, 96.4462, 1002.35, -86.9984, 6.15675, 'Black Temple'),
	(565, 1, 80, 80, 80, 80, 0, 73, 0, '25m', 20, 25, 10, 1.2, 1, 1, 1.1, 1, 1, 1, 62.7842, 35.462, -3.9835, 1.41844, 'Gruuls Lair');

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
