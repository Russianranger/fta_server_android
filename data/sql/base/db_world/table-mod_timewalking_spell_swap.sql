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

-- Dumping structure for table acore_world.mod_timewalking_spell_swap
DROP TABLE IF EXISTS `mod_timewalking_spell_swap`;
CREATE TABLE IF NOT EXISTS `mod_timewalking_spell_swap` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `enabled` tinyint unsigned NOT NULL DEFAULT '1',
  `map_id` mediumint unsigned NOT NULL DEFAULT '0' COMMENT '0 = any Timewalking map; nonzero = only that map',
  `source_spell_id` mediumint unsigned NOT NULL COMMENT 'Spell cast by a Timewalking NPC inside an activated Timewalking instance',
  `dungeon_normal_spell_id` mediumint unsigned NOT NULL DEFAULT '0' COMMENT '0 = keep source spell',
  `dungeon_heroic_spell_id` mediumint unsigned NOT NULL DEFAULT '0' COMMENT '0 = keep source spell',
  `raid_10_spell_id` mediumint unsigned NOT NULL DEFAULT '0' COMMENT '0 = keep source spell; also used by legacy 20/40-player classic raids configured as 10m',
  `raid_25_spell_id` mediumint unsigned NOT NULL DEFAULT '0' COMMENT '0 = keep source spell',
  `raid_10h_spell_id` mediumint unsigned NOT NULL DEFAULT '0' COMMENT '0 = keep source spell',
  `raid_25h_spell_id` mediumint unsigned NOT NULL DEFAULT '0' COMMENT '0 = keep source spell',
  `comment` varchar(120) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  KEY `idx_mod_tw_spell_swap_lookup` (`source_spell_id`,`map_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- Dumping data for table acore_world.mod_timewalking_spell_swap: ~0 rows (approximately)
DELETE FROM `mod_timewalking_spell_swap`;

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
