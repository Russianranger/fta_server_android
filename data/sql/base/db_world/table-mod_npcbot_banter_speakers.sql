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

-- Dumping structure for table acore_world.mod_npcbot_banter_speakers
DROP TABLE IF EXISTS `mod_npcbot_banter_speakers`;
CREATE TABLE IF NOT EXISTS `mod_npcbot_banter_speakers` (
  `entry` int unsigned NOT NULL,
  `enabled` tinyint unsigned NOT NULL DEFAULT '1',
  `name_override` varchar(64) NOT NULL DEFAULT '' COMMENT 'Optional forced fake player name for this speaker entry',
  `use_name_pool` tinyint unsigned NOT NULL DEFAULT '0' COMMENT 'If 1, assign stable fake player names from mod_npcbot_banter_names per creature guid',
  `fallback_class` tinyint unsigned NOT NULL DEFAULT '0' COMMENT '0=use creature class/name pool; otherwise player class id for class-colored links',
  `fallback_race` tinyint unsigned NOT NULL DEFAULT '0' COMMENT '0=use creature race/name pool; otherwise player race id',
  `comment` varchar(255) NOT NULL DEFAULT '',
  PRIMARY KEY (`entry`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='Creature entries allowed to speak when a banter line does not specify speaker_entry';

-- Dumping data for table acore_world.mod_npcbot_banter_speakers: ~2 rows (approximately)
DELETE FROM `mod_npcbot_banter_speakers`;
INSERT INTO `mod_npcbot_banter_speakers` (`entry`, `enabled`, `name_override`, `use_name_pool`, `fallback_class`, `fallback_race`, `comment`) VALUES
	(91762, 1, 'Dawn', 0, 2, 11, 'Dawn - Draenei Paladin companion personality'),
	(832714, 1, '', 1, 0, 0, 'Example fake-player / cosmetic player creature entry. Replace or add your NPCBot entries.');

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
