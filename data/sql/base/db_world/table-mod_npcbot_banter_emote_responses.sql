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

-- Dumping structure for table acore_world.mod_npcbot_banter_emote_responses
DROP TABLE IF EXISTS `mod_npcbot_banter_emote_responses`;
CREATE TABLE IF NOT EXISTS `mod_npcbot_banter_emote_responses` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `enabled` tinyint unsigned NOT NULL DEFAULT '1',
  `weight` int unsigned NOT NULL DEFAULT '1',
  `chance_pct` tinyint unsigned NOT NULL DEFAULT '100',
  `cooldown_ms` int unsigned NOT NULL DEFAULT '0',
  `output_type` tinyint unsigned NOT NULL DEFAULT '4' COMMENT '0 say, 1 yell, 2 whisper, 3 text emote, 4 party, 5 raid, 6 guild, 7 world, 8 native say, 9 native yell, 10 native whisper',
  `speaker_entry` int unsigned NOT NULL DEFAULT '0' COMMENT '0 = any configured banter speaker. Use 91762 for Dawn-only.',
  `text_emote` int unsigned NOT NULL DEFAULT '0' COMMENT 'TEXT_EMOTE_* id from EmotesText.dbc / SharedDefines.h. 0 = any.',
  `emote_id` int unsigned NOT NULL DEFAULT '0' COMMENT 'Emote animation id received from the core. 0 = any.',
  `reply_emote` int unsigned NOT NULL DEFAULT '0' COMMENT 'Specific emote animation the bot should play. 0 = none unless mirror_emote=1.',
  `mirror_emote` tinyint unsigned NOT NULL DEFAULT '1' COMMENT 'If 1, bot plays the player emote animation that triggered this row.',
  `require_targeted` tinyint unsigned NOT NULL DEFAULT '1' COMMENT 'If 1, player must have the speaking creature targeted by the emote.',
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
  `require_player_combat` tinyint NOT NULL DEFAULT '-1' COMMENT '-1 any, 0 false, 1 true',
  `require_player_dead` tinyint NOT NULL DEFAULT '-1' COMMENT '-1 any, 0 false, 1 true',
  `require_los` tinyint unsigned NOT NULL DEFAULT '1',
  `text` text NOT NULL,
  `comment` varchar(255) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  KEY `idx_speaker_entry` (`speaker_entry`),
  KEY `idx_text_emote` (`text_emote`),
  KEY `idx_emote_id` (`emote_id`),
  KEY `idx_map_zone_area` (`map_id`,`zone_id`,`area_id`)
) ENGINE=InnoDB AUTO_INCREMENT=9179024 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- Dumping data for table acore_world.mod_npcbot_banter_emote_responses: ~24 rows (approximately)
DELETE FROM `mod_npcbot_banter_emote_responses`;
INSERT INTO `mod_npcbot_banter_emote_responses` (`id`, `enabled`, `weight`, `chance_pct`, `cooldown_ms`, `output_type`, `speaker_entry`, `text_emote`, `emote_id`, `reply_emote`, `mirror_emote`, `require_targeted`, `trigger_range`, `speaker_range`, `map_id`, `zone_id`, `area_id`, `player_class_mask`, `player_race_mask`, `min_player_level`, `max_player_level`, `min_group_size`, `max_group_size`, `require_player_combat`, `require_player_dead`, `require_los`, `text`, `comment`) VALUES
	(9179000, 1, 20, 100, 2500, 4, 91762, 34, 0, 0, 1, 1, 25, 35, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, 1, 'Oh. Are we dancing? Very well. One dignified paladin dance, for morale.', 'Dawn /dance response'),
	(9179001, 1, 20, 100, 2500, 4, 91762, 34, 0, 0, 1, 1, 25, 35, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, 1, 'If anyone asks, this is tactical footwork. Extremely holy tactical footwork.', 'Dawn /dance response'),
	(9179002, 1, 20, 100, 2500, 4, 91762, 34, 0, 0, 1, 1, 25, 35, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, 1, 'You are lucky I like you, {player}. I do not dance for just any battlefield menace.', 'Dawn /dance response'),
	(9179003, 1, 15, 100, 2500, 4, 91762, 101, 0, 0, 1, 1, 25, 35, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, 1, 'I see you. Try not to look so pleased with yourself.', 'Dawn /wave response'),
	(9179004, 1, 15, 100, 2500, 4, 91762, 101, 0, 0, 1, 1, 25, 35, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, 1, 'Hello, {player}. Yes, I am still here. Still armed. Still judging your pathing.', 'Dawn /wave response'),
	(9179005, 1, 15, 100, 2500, 4, 91762, 55, 0, 0, 1, 1, 25, 35, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, 1, 'Hello. I was beginning to miss the sound of your terrible plans.', 'Dawn /hello response'),
	(9179006, 1, 15, 100, 2500, 4, 91762, 17, 0, 0, 1, 1, 25, 35, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, 1, 'A bow? Careful. Courtesy is dangerously charming.', 'Dawn /bow response'),
	(9179007, 1, 15, 100, 2500, 4, 91762, 78, 0, 0, 1, 1, 25, 35, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, 1, 'A salute returned. Stand tall, {player}. Preferably behind the shield when appropriate.', 'Dawn /salute response'),
	(9179008, 1, 15, 100, 2500, 4, 91762, 21, 0, 0, 1, 1, 25, 35, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, 1, 'That enthusiasm is either inspiring or medically concerning. I have not decided.', 'Dawn /cheer response'),
	(9179009, 1, 15, 100, 2500, 4, 91762, 60, 0, 0, 1, 1, 25, 35, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, 1, 'Laugh while you can. The next pull may have opinions.', 'Dawn /laugh response'),
	(9179010, 1, 20, 100, 2500, 4, 91762, 56, 0, 0, 1, 1, 20, 35, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, 1, 'Come here. Just for a moment. Then back to pretending we are professionals.', 'Dawn /hug response'),
	(9179011, 1, 20, 100, 2500, 4, 91762, 56, 0, 0, 1, 1, 20, 35, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, 1, 'Fine. One hug. If something attacks during this, I am blaming you emotionally.', 'Dawn /hug response'),
	(9179012, 1, 20, 100, 2500, 4, 91762, 58, 0, 0, 1, 1, 20, 35, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, 1, 'Bold. Reckless. Very on brand for you.', 'Dawn /kiss response'),
	(9179013, 1, 20, 100, 2500, 4, 91762, 58, 0, 0, 1, 1, 20, 35, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, 1, 'Do that after the fight and I may have fewer objections. Fewer. Not none.', 'Dawn /kiss response'),
	(9179014, 1, 15, 100, 2500, 4, 91762, 97, 0, 0, 1, 1, 25, 35, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, 1, 'You are welcome. I am glad I could help.', 'Dawn /thank response'),
	(9179015, 1, 15, 100, 2500, 4, 91762, 31, 0, 0, 1, 1, 25, 35, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, 1, 'Oh, {player}. Come here. Not every wound belongs on a health bar.', 'Dawn /cry response'),
	(9179016, 1, 15, 100, 2500, 4, 91762, 110, 0, 0, 1, 1, 25, 35, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, 1, 'Thank you. Comfort is quieter than courage, but no less holy.', 'Dawn /comfort response'),
	(9179017, 1, 10, 100, 2500, 4, 91762, 77, 0, 0, 0, 1, 25, 35, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, 1, 'That was not necessary. Possibly accurate. Still not necessary.', 'Dawn /rude response'),
	(9179018, 1, 10, 100, 2500, 4, 91762, 41, 0, 0, 1, 1, 25, 35, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, 1, 'Yes, very impressive. Your muscles have filed a formal announcement.', 'Dawn /flex response'),
	(9179019, 1, 10, 100, 2500, 4, 91762, 74, 0, 0, 1, 1, 25, 35, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, 1, 'A prayer before battle is never wasted. Even when the battle is mostly against our own decisions.', 'Dawn /pray response'),
	(9179020, 1, 15, 100, 2500, 4, 91762, 84, 0, 0, 1, 1, 25, 35, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, 1, 'Shy now? Fascinating. I should mark the calendar.', 'Dawn /shy response'),
	(9179021, 1, 15, 100, 2500, 4, 91762, 163, 0, 0, 1, 1, 25, 35, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, 1, 'There. That smile is better than the worried face. Less useful tactically, but better.', 'Dawn /smile response'),
	(9179022, 1, 20, 100, 2500, 4, 91762, 225, 0, 0, 1, 1, 25, 35, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, 1, 'Careful with that word, {player}. I take devotion seriously.', 'Dawn /love response'),
	(9179023, 1, 10, 100, 2500, 4, 91762, 72, 0, 0, 1, 1, 25, 35, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, 1, 'Pointing noted. If that is the danger, I saw it. If that is the snack table, lead on.', 'Dawn /point response');

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
