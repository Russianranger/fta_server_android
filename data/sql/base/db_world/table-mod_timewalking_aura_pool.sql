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

-- Dumping structure for table acore_world.mod_timewalking_aura_pool
DROP TABLE IF EXISTS `mod_timewalking_aura_pool`;
CREATE TABLE IF NOT EXISTS `mod_timewalking_aura_pool` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `enabled` tinyint unsigned NOT NULL DEFAULT '1',
  `map_id` mediumint unsigned NOT NULL DEFAULT '0' COMMENT '0 = default pool for any Timewalking map; nonzero rows override the default pool for that map and target_type',
  `target_type` tinyint unsigned NOT NULL DEFAULT '0' COMMENT '0 = player/NPCBot debuff aura, 1 = NPC buff aura',
  `spell_id` mediumint unsigned NOT NULL DEFAULT '0' COMMENT '0 = no aura outcome',
  `chance` float NOT NULL DEFAULT '100' COMMENT 'Chance/weight within the map_id + target_type pool. Use rows totaling 100.',
  `comment` varchar(120) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  KEY `idx_mod_tw_aura_pool_lookup` (`map_id`,`target_type`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- Dumping data for table acore_world.mod_timewalking_aura_pool: ~0 rows (approximately)
DELETE FROM `mod_timewalking_aura_pool`;

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
