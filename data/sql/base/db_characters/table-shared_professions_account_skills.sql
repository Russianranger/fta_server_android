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

-- Dumping structure for table acore_characters.shared_professions_account_skills
DROP TABLE IF EXISTS `shared_professions_account_skills`;
CREATE TABLE IF NOT EXISTS `shared_professions_account_skills` (
  `account_id` int unsigned NOT NULL,
  `skill_id` smallint unsigned NOT NULL,
  `value` smallint unsigned NOT NULL DEFAULT '0',
  `max_value` smallint unsigned NOT NULL DEFAULT '0',
  `step` smallint unsigned NOT NULL DEFAULT '0',
  PRIMARY KEY (`account_id`,`skill_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- Dumping data for table acore_characters.shared_professions_account_skills: ~62 rows (approximately)
DELETE FROM `shared_professions_account_skills`;
INSERT INTO `shared_professions_account_skills` (`account_id`, `skill_id`, `value`, `max_value`, `step`) VALUES
	(1, 129, 375, 375, 5),
	(1, 164, 375, 375, 5),
	(1, 165, 375, 375, 5),
	(1, 171, 375, 375, 5),
	(1, 182, 375, 375, 5),
	(1, 185, 337, 375, 5),
	(1, 186, 375, 375, 5),
	(1, 197, 375, 375, 5),
	(1, 202, 375, 375, 5),
	(1, 333, 385, 375, 5),
	(1, 356, 327, 375, 5),
	(1, 393, 375, 375, 5),
	(1, 755, 375, 375, 5),
	(1, 773, 360, 375, 5),
	(150, 129, 270, 300, 4),
	(151, 129, 270, 300, 4),
	(153, 129, 270, 300, 4),
	(154, 129, 270, 300, 4),
	(155, 129, 270, 300, 4),
	(156, 129, 270, 300, 4),
	(157, 129, 270, 300, 4),
	(160, 129, 270, 300, 4),
	(306, 129, 270, 300, 4),
	(307, 129, 270, 300, 4),
	(308, 129, 270, 300, 4),
	(309, 129, 270, 300, 4),
	(310, 129, 270, 300, 4),
	(328, 129, 270, 300, 4),
	(331, 129, 270, 300, 4),
	(342, 773, 300, 375, 1),
	(344, 773, 343, 375, 5),
	(346, 129, 270, 300, 4),
	(348, 129, 270, 300, 4),
	(352, 129, 270, 300, 4),
	(358, 129, 270, 300, 4),
	(360, 129, 270, 300, 4),
	(365, 129, 270, 300, 4),
	(371, 129, 270, 300, 4),
	(374, 129, 270, 300, 4),
	(376, 129, 270, 300, 4),
	(377, 129, 270, 300, 4),
	(378, 129, 270, 300, 4),
	(384, 129, 270, 300, 4),
	(391, 129, 270, 300, 4),
	(399, 129, 270, 300, 4),
	(403, 129, 270, 300, 4),
	(404, 129, 270, 300, 4),
	(405, 129, 270, 300, 4),
	(406, 129, 270, 300, 4),
	(407, 129, 270, 300, 4),
	(408, 129, 270, 300, 4),
	(412, 129, 270, 300, 4),
	(413, 129, 270, 300, 4),
	(414, 129, 270, 300, 4),
	(415, 129, 270, 300, 4),
	(416, 129, 270, 300, 4),
	(422, 129, 270, 300, 4),
	(427, 129, 270, 300, 4),
	(428, 129, 270, 300, 4),
	(429, 129, 270, 300, 4),
	(484, 129, 270, 300, 4),
	(500, 129, 270, 300, 4);

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
