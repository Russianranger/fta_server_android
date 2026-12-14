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

-- Dumping structure for table acore_world.arena_season_reward_group
DROP TABLE IF EXISTS `arena_season_reward_group`;
CREATE TABLE IF NOT EXISTS `arena_season_reward_group` (
  `id` int NOT NULL AUTO_INCREMENT,
  `arena_season` tinyint unsigned NOT NULL,
  `criteria_type` enum('pct','abs') CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT 'pct' COMMENT 'Determines how rankings are evaluated: "pct" - percentage-based (e.g., top 20% of the ladder), "abs" - absolute position-based (e.g., top 10 players).',
  `min_criteria` float NOT NULL,
  `max_criteria` float NOT NULL,
  `reward_mail_template_id` int unsigned DEFAULT NULL,
  `reward_mail_subject` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `reward_mail_body` text CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci,
  `gold_reward` int unsigned DEFAULT NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=40 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Dumping data for table acore_world.arena_season_reward_group: ~39 rows (approximately)
DELETE FROM `arena_season_reward_group`;
INSERT INTO `arena_season_reward_group` (`id`, `arena_season`, `criteria_type`, `min_criteria`, `max_criteria`, `reward_mail_template_id`, `reward_mail_subject`, `reward_mail_body`, `gold_reward`) VALUES
	(1, 8, 'abs', 1, 1, 0, '', '', 0),
	(2, 8, 'pct', 0, 0.5, 287, '', '', 0),
	(3, 8, 'pct', 0.5, 3, 0, '', '', 0),
	(4, 8, 'pct', 3, 10, 0, '', '', 0),
	(5, 8, 'pct', 10, 35, 0, '', '', 0),
	(6, 7, 'abs', 1, 1, 0, '', '', 0),
	(7, 7, 'pct', 0, 0.5, 286, '', '', 0),
	(8, 7, 'pct', 0.5, 3, 0, '', '', 0),
	(9, 7, 'pct', 3, 10, 0, '', '', 0),
	(10, 7, 'pct', 10, 35, 0, '', '', 0),
	(11, 6, 'abs', 1, 1, 0, '', '', 0),
	(12, 6, 'pct', 0, 0.5, 267, '', '', 0),
	(13, 6, 'pct', 0.5, 3, 0, '', '', 0),
	(14, 6, 'pct', 3, 10, 0, '', '', 0),
	(15, 6, 'pct', 10, 35, 0, '', '', 0),
	(16, 5, 'abs', 1, 1, 0, '', '', 0),
	(17, 5, 'pct', 0, 0.5, 266, '', '', 0),
	(18, 5, 'pct', 0.5, 3, 0, '', '', 0),
	(19, 5, 'pct', 3, 10, 0, '', '', 0),
	(20, 5, 'pct', 10, 35, 0, '', '', 0),
	(21, 4, 'abs', 1, 1, 0, '', '', 0),
	(22, 4, 'pct', 0, 0.5, 262, '', '', 0),
	(23, 4, 'pct', 0.5, 3, 0, '', '', 0),
	(24, 4, 'pct', 3, 10, 0, '', '', 0),
	(25, 4, 'pct', 10, 35, 0, '', '', 0),
	(26, 3, 'abs', 1, 1, 0, '', '', 0),
	(27, 3, 'pct', 0, 0.5, 211, '', '', 0),
	(28, 3, 'pct', 0.5, 3, 0, '', '', 0),
	(29, 3, 'pct', 3, 10, 0, '', '', 0),
	(30, 3, 'pct', 10, 35, 0, '', '', 0),
	(31, 2, 'abs', 1, 1, 0, '', '', 0),
	(32, 2, 'pct', 0, 0.5, 0, 'Congratulations!', 'On behalf of the Steamwheedle Fighting Circuit, we congratulate you for your successes in this arena season.$B$BIn recognition of your skill and savagery, we hereby bestow upon you this Merciless Nether Drake.  May it serve you well.', 0),
	(33, 2, 'pct', 0.5, 3, 0, '', '', 0),
	(34, 2, 'pct', 3, 10, 0, '', '', 0),
	(35, 2, 'pct', 10, 35, 0, '', '', 0),
	(36, 1, 'pct', 0, 0.5, 0, 'Congratulations!', 'On behalf of the Steamwheedle Fighting Circuit, we congratulate you for your successes in this arena season.$B$BIn recognition of your skill and savagery, we hereby bestow upon you this Swift Nether Drake.  May it serve you well.', 0),
	(37, 1, 'pct', 0.5, 3, 0, '', '', 0),
	(38, 1, 'pct', 3, 10, 0, '', '', 0),
	(39, 1, 'pct', 10, 35, 0, '', '', 0);

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
