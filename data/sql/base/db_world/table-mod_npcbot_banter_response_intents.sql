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

-- Dumping structure for table acore_world.mod_npcbot_banter_response_intents
DROP TABLE IF EXISTS `mod_npcbot_banter_response_intents`;
CREATE TABLE IF NOT EXISTS `mod_npcbot_banter_response_intents` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `enabled` tinyint unsigned NOT NULL DEFAULT '1',
  `intent_name` varchar(64) NOT NULL,
  `priority` int NOT NULL DEFAULT '0',
  `chance_pct` tinyint unsigned NOT NULL DEFAULT '100',
  `cooldown_ms` int unsigned NOT NULL DEFAULT '0',
  `per_player_cooldown_ms` int unsigned NOT NULL DEFAULT '0',
  `min_score` int NOT NULL DEFAULT '1',
  `speaker_range` float NOT NULL DEFAULT '35',
  `output_type` tinyint unsigned NOT NULL DEFAULT '4' COMMENT 'Default response channel. 4=mirror incoming party-style default; response line may override',
  `max_responses` tinyint unsigned NOT NULL DEFAULT '1',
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
  `required_chat_type` int NOT NULL DEFAULT '-1' COMMENT '-1=any allowed incoming chat type; otherwise raw ChatMsg enum value',
  `comment` varchar(255) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  KEY `idx_enabled_priority` (`enabled`,`priority`),
  KEY `idx_map_zone_area` (`map_id`,`zone_id`,`area_id`)
) ENGINE=InnoDB AUTO_INCREMENT=9176411 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='Intent buckets for phrase/cluster-based bot responses';

-- Dumping data for table acore_world.mod_npcbot_banter_response_intents: ~72 rows (approximately)
DELETE FROM `mod_npcbot_banter_response_intents`;
INSERT INTO `mod_npcbot_banter_response_intents` (`id`, `enabled`, `intent_name`, `priority`, `chance_pct`, `cooldown_ms`, `per_player_cooldown_ms`, `min_score`, `speaker_range`, `output_type`, `max_responses`, `map_id`, `zone_id`, `area_id`, `player_class_mask`, `player_race_mask`, `min_player_level`, `max_player_level`, `min_group_size`, `max_group_size`, `require_player_combat`, `require_player_dead`, `required_chat_type`, `comment`) VALUES
	(1, 1, 'GREETING', 100, 95, 2500, 12000, 3, 35, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'hello/hi/sup/how are you'),
	(2, 1, 'GOODBYE_AFK_BRB', 95, 90, 3000, 18000, 3, 35, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'brb/afk/gtg/goodbye'),
	(3, 1, 'THANKS', 90, 90, 2500, 12000, 3, 35, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'thanks/ty/thx'),
	(4, 1, 'PRAISE_GJ', 85, 85, 3000, 15000, 3, 35, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'nice/gj/well done'),
	(5, 1, 'LAUGHTER', 75, 60, 5000, 20000, 3, 35, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'lol/lmao/haha'),
	(6, 1, 'READY_PULL_GO', 95, 90, 2500, 10000, 4, 35, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'ready/pull/go'),
	(7, 1, 'WAIT_HOLD', 110, 95, 2000, 10000, 3, 35, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'wait/hold/one sec'),
	(8, 1, 'MANA_OOM_DRINK', 95, 90, 2500, 12000, 3, 35, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'oom/mana/drink'),
	(9, 1, 'HEAL_REQUEST', 105, 95, 2000, 10000, 4, 35, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'heal me/need heals'),
	(10, 1, 'TANK_AGGRO_TAUNT', 100, 95, 2000, 10000, 4, 35, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'tank/aggro/taunt/threat'),
	(11, 1, 'BUFF_REQUEST', 85, 85, 3000, 15000, 4, 35, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'buffs/fort/kings/mark/int'),
	(12, 1, 'FOOD_WATER', 80, 85, 3000, 15000, 4, 35, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'food/water/conjure'),
	(13, 1, 'SUMMON_PORTAL', 85, 90, 3000, 15000, 4, 35, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'summon/portal/lock/mage'),
	(14, 1, 'LFG_LFM_DUNGEON', 70, 65, 5000, 25000, 5, 35, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'lfg/lfm/dungeon roles'),
	(15, 1, 'LOST_DIRECTIONS', 85, 80, 4000, 20000, 4, 35, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'lost/where/how get/entrance'),
	(16, 1, 'QUEST_HELP', 80, 75, 5000, 25000, 4, 35, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'quest/help/elite/escort'),
	(17, 1, 'WIPE_DEATH_RUNBACK', 95, 90, 2500, 12000, 4, 35, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'wipe/dead/release/run back'),
	(18, 1, 'LOOT_RNG_ROLL', 75, 70, 5000, 25000, 4, 35, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'loot/drop/roll/need/greed/ninja'),
	(19, 1, 'DPS_METERS_PARSE', 70, 70, 5000, 25000, 4, 35, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'dps/recount/details/parse'),
	(20, 1, 'CC_REQUEST', 90, 90, 3000, 15000, 4, 35, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'cc/sheep/sap/trap'),
	(21, 1, 'PVP_BG_ARENA', 65, 65, 6000, 30000, 4, 35, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'bg/arena/wsg/av/ab'),
	(22, 1, 'FARMING_GOLD_MATS', 60, 55, 8000, 30000, 5, 35, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'farm/gold/herb/ore/leather'),
	(23, 1, 'BUG_BROKEN_GM', 75, 70, 5000, 25000, 4, 35, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'bug/broken/not working/gm'),
	(24, 1, 'INSULT_SALT', 120, 80, 5000, 30000, 4, 35, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'insults/salt'),
	(25, 1, 'CONFUSION', 80, 75, 4000, 20000, 3, 35, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'what/huh/idk/confused'),
	(26, 1, 'THUNDERFURY', 130, 100, 2000, 30000, 6, 35, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'Thunderfury meme'),
	(27, 1, 'RETAIL_BAD', 60, 60, 10000, 45000, 4, 35, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'retail complaints'),
	(28, 1, 'GEARSCORE_ADDON', 55, 60, 8000, 30000, 4, 35, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'gs/addons/weakauras'),
	(29, 1, 'CLASS_ADVICE', 60, 55, 8000, 30000, 5, 35, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'class/spec/talent advice'),
	(30, 1, 'TIME_CHECK', 50, 55, 8000, 30000, 4, 35, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'time/reset/lockout'),
	(31, 1, 'TRADE_BUY_SELL', 50, 45, 10000, 45000, 5, 35, 7, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'wts/wtb/sell/buy'),
	(32, 1, 'MOUNT_PET_FARM', 55, 55, 8000, 30000, 4, 35, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'mount/pet/farm'),
	(33, 1, 'STAND_IN_FIRE', 90, 85, 3000, 15000, 5, 35, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'fire/void zone/move'),
	(34, 1, 'HUNGRY_SNACKS', 45, 55, 8000, 30000, 4, 35, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'food snacks irl'),
	(35, 1, 'BOT_COMMANDISH', 80, 70, 4000, 20000, 4, 35, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'follow/stay/assist commands'),
	(9176201, 1, 'DAWN_DIRECT_ADDRESS', 120, 100, 1000, 2500, 2, 60, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'Direct Dawn attention only; kept deliberately low so meaningful intents win'),
	(9176202, 1, 'DAWN_AFFECTION_FLIRT', 190, 100, 1000, 4000, 3, 55, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'Affectionate/flirty Dawn interaction'),
	(9176203, 1, 'DAWN_PROTECT_ME', 185, 100, 1000, 3500, 3, 55, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'Player asks Dawn for protection'),
	(9176204, 1, 'DAWN_REASSURE_FEAR', 185, 100, 1000, 3500, 3, 55, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'Player expresses fear/anxiety'),
	(9176205, 1, 'DAWN_PRAISE_HER', 175, 100, 1000, 3500, 3, 55, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'Player praises Dawn'),
	(9176206, 1, 'DAWN_APOLOGY', 180, 100, 1000, 3500, 3, 55, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'Player apologizes to Dawn'),
	(9176207, 1, 'DAWN_LIGHT_FAITH', 170, 100, 1000, 3500, 3, 55, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'Light / paladin / faith talk'),
	(9176208, 1, 'DAWN_DRAENEI_ARGUS', 170, 100, 1000, 4500, 3, 55, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'Draenei / Argus / Exodar talk'),
	(9176209, 1, 'DAWN_COMMAND_FOLLOW', 180, 100, 800, 2500, 3, 55, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'Dawn follow/stay/come commandish talk'),
	(9176210, 1, 'DAWN_COMBAT_DANGER', 180, 100, 800, 2500, 3, 55, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'Dawn danger / mechanics'),
	(9176211, 1, 'DAWN_JEALOUS_TEASE', 165, 100, 1000, 4500, 3, 55, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'Playful jealousy/teasing'),
	(9176212, 1, 'DAWN_TIRED_REST', 165, 100, 1000, 4500, 3, 55, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'Rest / tired / camp talk'),
	(9176213, 1, 'DAWN_ASK_PERSONAL', 160, 100, 1000, 4500, 3, 55, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'Asking Dawn how she feels/about herself'),
	(9176214, 1, 'DAWN_HEAL_BLESS', 180, 100, 800, 2500, 3, 55, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'Heal/bless me Dawn'),
	(9176215, 1, 'DAWN_STRATEGY', 165, 100, 1000, 4500, 3, 55, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'Strategy/plans'),
	(9176216, 1, 'DAWN_LOYALTY', 180, 100, 1000, 4500, 3, 55, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'Stay with me / don\'t leave'),
	(9176217, 1, 'DAWN_PLAYER_BRAVE', 170, 100, 1000, 4500, 3, 55, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'Player claims bravery/recklessness'),
	(9176218, 1, 'DAWN_PLAYER_HURT', 185, 100, 800, 2500, 3, 55, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'Player hurt / dying / low hp'),
	(9176219, 1, 'DAWN_WAIFU_META', 190, 100, 1000, 4500, 3, 55, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'Waifu/meta playful lines'),
	(9176220, 1, 'DAWN_DUNGEON_RAID', 165, 100, 1000, 4500, 3, 55, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'Dungeon/raid talk with Dawn'),
	(9176230, 1, 'DAWN_PLAYER_SAD_LONELY', 188, 100, 1000, 3500, 3, 60, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'Natural player sadness/loneliness comfort'),
	(9176231, 1, 'DAWN_PLAYER_TIRED_BURNED_OUT', 176, 100, 1000, 3500, 3, 60, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'Natural tired/burned out/rest talk'),
	(9176232, 1, 'DAWN_PLAYER_ANGRY_TILTED', 178, 100, 1000, 3500, 3, 60, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'Natural angry/tilted/salty player talk'),
	(9176233, 1, 'DAWN_BORED_IDLE_SMALLTALK', 155, 100, 1000, 4500, 3, 60, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'Natural boredom and small talk'),
	(9176234, 1, 'DAWN_LOOT_RNG_SALT', 162, 100, 1000, 4500, 3, 60, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'Natural loot/RNG complaints'),
	(9176235, 1, 'DAWN_QUEST_OBJECTIVE_HELP', 172, 100, 1000, 3500, 3, 60, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'Natural quest/objective confusion'),
	(9176236, 1, 'DAWN_TRAVEL_DIRECTION_HELP', 170, 100, 1000, 3500, 3, 60, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'Natural travel/direction/path questions'),
	(9176237, 1, 'DAWN_MOUNT_PET_FUN', 150, 100, 1000, 5000, 3, 60, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'Natural mount/pet/farming talk'),
	(9176238, 1, 'DAWN_FOOD_DRINK_SUPPLIES', 165, 100, 1000, 3500, 3, 60, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'Natural food/water/supplies talk'),
	(9176239, 1, 'DAWN_RESURRECT_RUNBACK', 175, 100, 1000, 3500, 3, 60, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'Natural rez/runback/corpse talk'),
	(9176240, 1, 'DAWN_PLAYER_CHECK_IN', 190, 100, 800, 2500, 3, 60, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'Player checks whether Dawn can hear/respond'),
	(9176241, 1, 'DAWN_TRUST_DOUBT', 174, 100, 1000, 4000, 3, 60, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'Natural trust/doubt/are we okay talk'),
	(9176242, 1, 'DAWN_JOKE_BANTER', 180, 100, 1000, 5000, 3, 60, 0, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'Dawn timed joke banter sequence trigger'),
	(9176243, 1, 'DAWN_ASK_OPINION', 160, 100, 1000, 4500, 3, 60, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'Player asks Dawn what she thinks'),
	(9176244, 1, 'DAWN_COMPLAIN_ABOUT_BOTS', 150, 100, 1000, 5000, 3, 60, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'Player complains about bots/AI/pathing'),
	(9176245, 1, 'DAWN_PLAYER_NEEDS_ATTENTION', 184, 100, 800, 3000, 3, 60, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'Player wants attention/reassurance'),
	(9176410, 1, 'DAWN_RUDE_ACCUSATION', 170, 100, 1000, 3500, 3, 60, 4, 1, -1, -1, -1, 0, 0, 0, 0, 0, 0, -1, -1, -1, 'Player says Dawn or her line was rude; exact-first relevance bucket');

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
