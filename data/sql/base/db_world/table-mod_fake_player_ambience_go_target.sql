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

-- Dumping structure for table acore_world.mod_fake_player_ambience_go_target
DROP TABLE IF EXISTS `mod_fake_player_ambience_go_target`;
CREATE TABLE IF NOT EXISTS `mod_fake_player_ambience_go_target` (
  `go_entry` int unsigned NOT NULL DEFAULT '0' COMMENT 'gameobject_template.entry; 0 = any entry',
  `go_type` smallint NOT NULL DEFAULT '-1' COMMENT 'gameobject_template.type; -1 = any type',
  `enabled` tinyint unsigned NOT NULL DEFAULT '1',
  `weight` smallint unsigned NOT NULL DEFAULT '1',
  `stand_distance` float NOT NULL DEFAULT '2.3',
  `comment` varchar(255) NOT NULL DEFAULT '',
  PRIMARY KEY (`go_entry`,`go_type`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- Dumping data for table acore_world.mod_fake_player_ambience_go_target: ~3 rows (approximately)
DELETE FROM `mod_fake_player_ambience_go_target`;
INSERT INTO `mod_fake_player_ambience_go_target` (`go_entry`, `go_type`, `enabled`, `weight`, `stand_distance`, `comment`) VALUES
	(0, -1, 1, 2, 2.4, 'Low-weight fallback: any selectable GO'),
	(0, 19, 1, 6, 2.2, 'Mailbox - modest errand preference; crowding is enforced in C++'),
	(0, 34, 1, 8, 2.4, 'Guild bank - mild service preference; crowding is enforced in C++');

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
