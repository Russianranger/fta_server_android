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

-- Dumping structure for table acore_world.mod_timewalking_schedule
DROP TABLE IF EXISTS `mod_timewalking_schedule`;
CREATE TABLE IF NOT EXISTS `mod_timewalking_schedule` (
  `weekday` tinyint unsigned NOT NULL COMMENT '0 Sunday, 1 Monday, ... 6 Saturday',
  `map_id` mediumint unsigned NOT NULL,
  `weight` int unsigned NOT NULL DEFAULT '1',
  `enabled` tinyint unsigned NOT NULL DEFAULT '1',
  PRIMARY KEY (`weekday`,`map_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- Dumping data for table acore_world.mod_timewalking_schedule: ~62 rows (approximately)
DELETE FROM `mod_timewalking_schedule`;
INSERT INTO `mod_timewalking_schedule` (`weekday`, `map_id`, `weight`, `enabled`) VALUES
	(0, 309, 10, 1),
	(0, 409, 10, 1),
	(0, 509, 10, 1),
	(0, 532, 10, 1),
	(0, 564, 10, 1),
	(0, 565, 10, 1),
	(1, 33, 10, 1),
	(1, 34, 10, 1),
	(1, 36, 10, 1),
	(1, 90, 10, 1),
	(1, 109, 10, 1),
	(1, 189, 10, 1),
	(1, 229, 10, 1),
	(1, 230, 10, 1),
	(1, 289, 10, 1),
	(1, 329, 10, 1),
	(1, 389, 10, 1),
	(2, 33, 10, 1),
	(2, 34, 10, 1),
	(2, 36, 10, 1),
	(2, 90, 10, 1),
	(2, 109, 10, 1),
	(2, 189, 10, 1),
	(2, 229, 10, 1),
	(2, 230, 10, 1),
	(2, 289, 10, 1),
	(2, 329, 10, 1),
	(2, 389, 10, 1),
	(3, 33, 10, 1),
	(3, 34, 10, 1),
	(3, 36, 10, 1),
	(3, 90, 10, 1),
	(3, 109, 10, 1),
	(3, 189, 10, 1),
	(3, 229, 10, 1),
	(3, 230, 10, 1),
	(3, 289, 10, 1),
	(3, 329, 10, 1),
	(3, 389, 10, 1),
	(4, 33, 10, 1),
	(4, 34, 10, 1),
	(4, 36, 10, 1),
	(4, 90, 10, 1),
	(4, 109, 10, 1),
	(4, 189, 10, 1),
	(4, 229, 10, 1),
	(4, 230, 10, 1),
	(4, 289, 10, 1),
	(4, 329, 10, 1),
	(4, 389, 10, 1),
	(5, 309, 10, 1),
	(5, 409, 10, 1),
	(5, 509, 10, 1),
	(5, 532, 10, 1),
	(5, 564, 10, 1),
	(5, 565, 10, 1),
	(6, 33, 10, 1),
	(6, 34, 10, 1),
	(6, 36, 10, 1),
	(6, 90, 10, 1),
	(6, 109, 10, 1),
	(6, 189, 10, 1),
	(6, 229, 10, 1),
	(6, 230, 10, 1),
	(6, 289, 10, 1),
	(6, 329, 10, 1),
	(6, 389, 10, 1);

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
