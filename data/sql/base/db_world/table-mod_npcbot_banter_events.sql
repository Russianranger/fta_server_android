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

-- Dumping structure for table acore_world.mod_npcbot_banter_events
DROP TABLE IF EXISTS `mod_npcbot_banter_events`;
CREATE TABLE IF NOT EXISTS `mod_npcbot_banter_events` (
  `event_id` tinyint unsigned NOT NULL,
  `event_name` varchar(64) NOT NULL,
  `enabled` tinyint unsigned NOT NULL DEFAULT '1',
  `chance_pct` tinyint unsigned NOT NULL DEFAULT '100',
  `global_cooldown_ms` int unsigned NOT NULL DEFAULT '0',
  `per_player_cooldown_ms` int unsigned NOT NULL DEFAULT '0',
  `speaker_range` float NOT NULL DEFAULT '35',
  `max_lines_per_event` tinyint unsigned NOT NULL DEFAULT '1',
  `allow_in_combat` tinyint unsigned NOT NULL DEFAULT '1',
  `comment` varchar(255) NOT NULL DEFAULT '',
  PRIMARY KEY (`event_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='mod-npcbot-banter event config';

-- Dumping data for table acore_world.mod_npcbot_banter_events: ~11 rows (approximately)
DELETE FROM `mod_npcbot_banter_events`;
INSERT INTO `mod_npcbot_banter_events` (`event_id`, `event_name`, `enabled`, `chance_pct`, `global_cooldown_ms`, `per_player_cooldown_ms`, `speaker_range`, `max_lines_per_event`, `allow_in_combat`, `comment`) VALUES
	(1, 'LOGIN', 1, 35, 0, 300000, 45, 1, 1, 'Player logs in'),
	(2, 'LOGOUT', 1, 25, 0, 300000, 45, 1, 1, 'Player logs out'),
	(3, 'LEVEL_UP', 1, 80, 0, 0, 45, 1, 1, 'Player levels up'),
	(4, 'CREATURE_KILL', 1, 12, 15000, 45000, 45, 1, 1, 'Player kills a creature'),
	(5, 'PLAYER_DEATH', 1, 75, 0, 60000, 45, 1, 1, 'Player dies'),
	(6, 'PLAYER_RESURRECT', 1, 55, 0, 60000, 45, 1, 1, 'Player resurrects'),
	(7, 'LOW_HEALTH', 1, 35, 15000, 45000, 45, 1, 1, 'Player is low health in combat'),
	(8, 'IDLE', 1, 55, 30000, 120000, 60, 1, 0, 'Player is idle/out of combat'),
	(9, 'ENTER_COMBAT', 1, 18, 15000, 60000, 45, 1, 1, 'Player enters combat'),
	(10, 'LEAVE_COMBAT', 1, 18, 15000, 60000, 45, 1, 1, 'Player leaves combat'),
	(11, 'AREA_CHANGE', 1, 12, 30000, 120000, 45, 1, 0, 'Player changes map/zone/area');

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
