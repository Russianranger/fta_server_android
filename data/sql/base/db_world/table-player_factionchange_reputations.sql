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

-- Dumping structure for table acore_world.player_factionchange_reputations
DROP TABLE IF EXISTS `player_factionchange_reputations`;
CREATE TABLE IF NOT EXISTS `player_factionchange_reputations` (
  `alliance_id` int unsigned NOT NULL,
  `alliance_comment` text CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci,
  `horde_id` int unsigned NOT NULL,
  `horde_comment` text CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci,
  PRIMARY KEY (`alliance_id`,`horde_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Dumping data for table acore_world.player_factionchange_reputations: ~15 rows (approximately)
DELETE FROM `player_factionchange_reputations`;
INSERT INTO `player_factionchange_reputations` (`alliance_id`, `alliance_comment`, `horde_id`, `horde_comment`) VALUES
	(47, 'Ironforge', 530, 'Darkspear Trolls'),
	(54, 'Gnomeregan Exiles', 81, 'Thunder Bluff'),
	(69, 'Darnassus', 68, 'Undercity'),
	(72, 'Stormwind', 76, 'Orgrimmar'),
	(509, 'The League of Arathor', 510, 'The Defilers'),
	(730, 'Stormpike Guard', 729, 'Frostwolf Clan'),
	(890, 'Silverwing Sentinels', 889, 'Warsong Outriders'),
	(930, 'Exodar', 911, 'Silvermoon City'),
	(946, 'Honor Hold', 947, 'Thrallmar'),
	(978, 'Kurenai', 941, 'The Mag\'har'),
	(1037, 'Alliance Vanguard', 1052, 'Horde Expedition'),
	(1050, 'Valiance Expedition', 1085, 'Warsong Offensive'),
	(1068, 'Explorers\' League', 1064, 'The Taunka'),
	(1094, 'The Silver Covenant', 1124, 'The Sunreavers'),
	(1126, 'The Frostborn', 1067, 'The Hand of Vengeance');

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
