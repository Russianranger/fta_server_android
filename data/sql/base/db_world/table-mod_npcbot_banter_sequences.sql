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

-- Dumping structure for table acore_world.mod_npcbot_banter_sequences
DROP TABLE IF EXISTS `mod_npcbot_banter_sequences`;
CREATE TABLE IF NOT EXISTS `mod_npcbot_banter_sequences` (
  `id` int unsigned NOT NULL,
  `enabled` tinyint unsigned NOT NULL DEFAULT '1',
  `trigger_type` tinyint unsigned NOT NULL DEFAULT '0' COMMENT '0=event,1=response_intent,2=text_emote,3=emote_id',
  `trigger_id` int unsigned NOT NULL DEFAULT '0' COMMENT 'event_id, intent_id, TEXT_EMOTE id, or emote id. 0 can be used as wildcard for that trigger type.',
  `weight` int unsigned NOT NULL DEFAULT '1',
  `chance_pct` tinyint unsigned NOT NULL DEFAULT '100',
  `cooldown_ms` int unsigned NOT NULL DEFAULT '0',
  `per_player_cooldown_ms` int unsigned NOT NULL DEFAULT '0',
  `output_type` tinyint unsigned NOT NULL DEFAULT '0' COMMENT 'Default BanterOutputType for steps with output_type=-1',
  `speaker_entry` int unsigned NOT NULL DEFAULT '0',
  `trigger_range` float NOT NULL DEFAULT '20',
  `speaker_range` float NOT NULL DEFAULT '35',
  `map_id` int NOT NULL DEFAULT '-1',
  `zone_id` int NOT NULL DEFAULT '-1',
  `area_id` int NOT NULL DEFAULT '-1',
  `player_class_mask` int unsigned NOT NULL DEFAULT '0',
  `player_race_mask` int unsigned NOT NULL DEFAULT '0',
  `min_player_level` tinyint unsigned NOT NULL DEFAULT '0',
  `max_player_level` tinyint unsigned NOT NULL DEFAULT '0',
  `min_group_size` tinyint unsigned NOT NULL DEFAULT '0',
  `max_group_size` tinyint unsigned NOT NULL DEFAULT '0',
  `require_player_combat` tinyint NOT NULL DEFAULT '-1',
  `require_player_dead` tinyint NOT NULL DEFAULT '-1',
  `require_targeted` tinyint unsigned NOT NULL DEFAULT '0',
  `require_los` tinyint unsigned NOT NULL DEFAULT '1',
  `comment` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  KEY `idx_mod_npcbot_banter_sequences_trigger` (`trigger_type`,`trigger_id`),
  KEY `idx_mod_npcbot_banter_sequences_speaker` (`speaker_entry`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Dumping data for table acore_world.mod_npcbot_banter_sequences: ~35 rows (approximately)
DELETE FROM `mod_npcbot_banter_sequences`;
INSERT INTO `mod_npcbot_banter_sequences` (`id`, `enabled`, `trigger_type`, `trigger_id`, `weight`, `chance_pct`, `cooldown_ms`, `per_player_cooldown_ms`, `output_type`, `speaker_entry`, `trigger_range`, `speaker_range`, `map_id`, `zone_id`, `area_id`, `player_class_mask`, `player_race_mask`, `min_player_level`, `max_player_level`, `min_group_size`, `max_group_size`, `require_player_combat`, `require_player_dead`, `require_targeted`, `require_los`, `comment`) VALUES
	(917670000, 1, 0, 8, 10, 35, 900000, 1800000, 0, 91762, 20, 60, -1, -1, -1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 'Dawn idle sequence - cave real estate'),
	(917670001, 1, 0, 8, 10, 35, 900000, 1800000, 0, 91762, 20, 60, -1, -1, -1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 'Dawn idle sequence - fearless paladin'),
	(917670002, 1, 0, 8, 10, 35, 900000, 1800000, 0, 91762, 20, 60, -1, -1, -1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 'Dawn idle sequence - quick errand'),
	(917670003, 1, 0, 8, 10, 35, 900000, 1800000, 0, 91762, 20, 60, -1, -1, -1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 'Dawn idle sequence - destiny inventory'),
	(917670004, 1, 0, 8, 10, 35, 900000, 1800000, 0, 91762, 20, 60, -1, -1, -1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 'Dawn idle sequence - ominous altar'),
	(917670100, 1, 2, 329, 10, 100, 15000, 45000, 0, 91762, 30, 60, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, 0, 0, 1, 'Dawn /silly sequence - mage ladder'),
	(917670101, 1, 2, 329, 10, 100, 15000, 45000, 0, 91762, 30, 60, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, 0, 0, 1, 'Dawn /silly sequence - rogue punchline'),
	(917670102, 1, 2, 329, 10, 100, 15000, 45000, 0, 91762, 30, 60, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, 0, 0, 1, 'Dawn /silly sequence - death knight cold'),
	(917670103, 1, 2, 329, 10, 100, 15000, 45000, 0, 91762, 30, 60, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, 0, 0, 1, 'Dawn /silly sequence - tavern damages'),
	(917670200, 1, 1, 9176242, 10, 100, 15000, 45000, 0, 91762, 20, 60, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, 0, 0, 1, 'Dawn requested joke sequence - swords'),
	(917670201, 1, 1, 9176242, 10, 100, 15000, 45000, 0, 91762, 20, 60, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, 0, 0, 1, 'Dawn requested joke sequence - goblin finance'),
	(917670202, 1, 1, 9176242, 10, 100, 15000, 45000, 0, 91762, 20, 60, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, 0, 0, 1, 'Dawn requested joke sequence - humming treasure'),
	(917672000, 1, 0, 8, 12, 30, 1200000, 2400000, 0, 91762, 20, 60, -1, -1, -1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 'Dawn idle story - blue moth and the lamp'),
	(917672001, 1, 0, 8, 12, 30, 1200000, 2400000, 0, 91762, 20, 60, -1, -1, -1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 'Dawn idle story - old sword on the bridge'),
	(917672002, 1, 0, 8, 12, 30, 1200000, 2400000, 0, 91762, 20, 60, -1, -1, -1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 'Dawn idle story - the baker and the demon'),
	(917672003, 1, 0, 8, 12, 30, 1200000, 2400000, 0, 91762, 20, 60, -1, -1, -1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 'Dawn idle story - crystal that sang off key'),
	(917672004, 1, 0, 8, 12, 30, 1200000, 2400000, 0, 91762, 20, 60, -1, -1, -1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 'Dawn idle story - tiny shrine in the rain'),
	(917672005, 1, 0, 8, 12, 30, 1200000, 2400000, 0, 91762, 20, 60, -1, -1, -1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 'Dawn idle story - frightened gryphon'),
	(917672006, 1, 0, 8, 12, 30, 1200000, 2400000, 0, 91762, 20, 60, -1, -1, -1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 'Dawn idle story - coin in the fountain'),
	(917672007, 1, 0, 8, 12, 30, 1200000, 2400000, 0, 91762, 20, 60, -1, -1, -1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 'Dawn idle story - goblin saint of bad ideas'),
	(917672020, 1, 0, 8, 10, 35, 900000, 1800000, 0, 91762, 20, 60, -1, -1, -1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 'Dawn idle joke - suspicious mushrooms'),
	(917672021, 1, 0, 8, 10, 35, 900000, 1800000, 0, 91762, 20, 60, -1, -1, -1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 'Dawn idle joke - heroic posture'),
	(917672022, 1, 0, 8, 10, 35, 900000, 1800000, 0, 91762, 20, 60, -1, -1, -1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 'Dawn idle joke - ominous lever'),
	(917672023, 1, 0, 8, 10, 35, 900000, 1800000, 0, 91762, 20, 60, -1, -1, -1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 'Dawn idle joke - dungeon naming'),
	(917672024, 1, 0, 8, 10, 35, 900000, 1800000, 0, 91762, 20, 60, -1, -1, -1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 'Dawn idle joke - bags have politics'),
	(917672025, 1, 0, 8, 10, 35, 900000, 1800000, 0, 91762, 20, 60, -1, -1, -1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 'Dawn idle joke - dramatic skulls'),
	(917672040, 1, 0, 8, 9, 25, 1500000, 3000000, 0, 91762, 20, 60, -1, -1, -1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 'Dawn idle reflection - light in ruined places'),
	(917672041, 1, 0, 8, 9, 25, 1500000, 3000000, 0, 91762, 20, 60, -1, -1, -1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 'Dawn idle reflection - names of the fallen'),
	(917672042, 1, 0, 8, 9, 25, 1500000, 3000000, 0, 91762, 20, 60, -1, -1, -1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 'Dawn idle reflection - campfire mercy'),
	(917672100, 1, 0, 8, 3, 12, 7200000, 14400000, 0, 91762, 20, 60, -1, -1, -1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 'Dawn very long idle story - The Bell Beneath the Broken Road'),
	(917672110, 1, 0, 8, 3, 10, 7200000, 14400000, 0, 91762, 20, 60, -1, -1, -1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 'Dawn long idle story - The Lantern That Lied'),
	(917672111, 1, 0, 8, 3, 10, 7200000, 14400000, 0, 91762, 20, 60, -1, -1, -1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 'Dawn long idle story - The Apple Tree and the Ash Knight'),
	(917672112, 1, 0, 8, 3, 10, 7200000, 14400000, 0, 91762, 20, 60, -1, -1, -1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 'Dawn long idle story - The Cartographer of Lost Doors'),
	(917672113, 1, 0, 8, 3, 10, 7200000, 14400000, 0, 91762, 20, 60, -1, -1, -1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 'Dawn long idle story - The Saint of Small Repairs'),
	(917672114, 1, 0, 8, 3, 10, 7200000, 14400000, 0, 91762, 20, 60, -1, -1, -1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 'Dawn long idle story - The Moon Over Glass Harbor');

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
