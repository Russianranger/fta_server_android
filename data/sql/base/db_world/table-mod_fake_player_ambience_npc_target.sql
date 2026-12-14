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

-- Dumping structure for table acore_world.mod_fake_player_ambience_npc_target
DROP TABLE IF EXISTS `mod_fake_player_ambience_npc_target`;
CREATE TABLE IF NOT EXISTS `mod_fake_player_ambience_npc_target` (
  `creature_entry` int unsigned NOT NULL DEFAULT '0' COMMENT 'creature_template.entry; 0 = any creature',
  `required_npcflag` int unsigned NOT NULL DEFAULT '0' COMMENT 'creature_template.npcflag bit required; 0 = any NPC',
  `enabled` tinyint unsigned NOT NULL DEFAULT '1',
  `weight` smallint unsigned NOT NULL DEFAULT '1',
  `stand_distance` float NOT NULL DEFAULT '2.4',
  `comment` varchar(255) NOT NULL DEFAULT '',
  PRIMARY KEY (`creature_entry`,`required_npcflag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- Dumping data for table acore_world.mod_fake_player_ambience_npc_target: ~15 rows (approximately)
DELETE FROM `mod_fake_player_ambience_npc_target`;
INSERT INTO `mod_fake_player_ambience_npc_target` (`creature_entry`, `required_npcflag`, `enabled`, `weight`, `stand_distance`, `comment`) VALUES
	(0, 0, 1, 6, 2.5, 'Any nearby NPC'),
	(0, 1, 1, 8, 2.5, 'Gossip NPC'),
	(0, 16, 1, 7, 2.5, 'Trainer'),
	(0, 64, 1, 7, 2.4, 'Profession trainer'),
	(0, 128, 1, 7, 2.5, 'Vendor'),
	(0, 256, 1, 5, 2.5, 'Ammo or general-goods vendor'),
	(0, 512, 1, 7, 2.4, 'Food or drink vendor'),
	(0, 2048, 1, 6, 2.4, 'Reagent vendor'),
	(0, 4096, 1, 7, 2.5, 'Repair NPC'),
	(0, 8192, 1, 7, 2.5, 'Flight master'),
	(0, 65536, 1, 8, 2.4, 'Innkeeper'),
	(0, 131072, 1, 11, 2.4, 'Banker - mild service preference'),
	(0, 2097152, 1, 12, 2.5, 'Auctioneer - mild service preference'),
	(0, 4194304, 1, 6, 2.5, 'Stable master'),
	(0, 8388608, 1, 10, 2.4, 'Guild banker - mild service preference');

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
