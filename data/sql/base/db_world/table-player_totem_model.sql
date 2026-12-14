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

-- Dumping structure for table acore_world.player_totem_model
DROP TABLE IF EXISTS `player_totem_model`;
CREATE TABLE IF NOT EXISTS `player_totem_model` (
  `TotemID` tinyint unsigned NOT NULL,
  `RaceID` tinyint unsigned NOT NULL,
  `ModelID` int unsigned NOT NULL,
  PRIMARY KEY (`TotemID`,`RaceID`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci PACK_KEYS=0;

-- Dumping data for table acore_world.player_totem_model: ~64 rows (approximately)
DELETE FROM `player_totem_model`;
INSERT INTO `player_totem_model` (`TotemID`, `RaceID`, `ModelID`) VALUES
	(1, 1, 30754),
	(1, 2, 30758),
	(1, 3, 30754),
	(1, 4, 30754),
	(1, 5, 30758),
	(1, 6, 4589),
	(1, 7, 30754),
	(1, 8, 30762),
	(1, 9, 30758),
	(1, 10, 30758),
	(1, 11, 19074),
	(1, 14, 19074),
	(1, 17, 4589),
	(1, 22, 30754),
	(1, 23, 30754),
	(1, 24, 30758),
	(1, 25, 30754),
	(1, 26, 30758),
	(2, 1, 30753),
	(2, 2, 30757),
	(2, 3, 30753),
	(2, 4, 30753),
	(2, 5, 30757),
	(2, 6, 4588),
	(2, 7, 30753),
	(2, 8, 30761),
	(2, 9, 30757),
	(2, 10, 30757),
	(2, 11, 19073),
	(2, 14, 19073),
	(2, 17, 4588),
	(2, 22, 30753),
	(2, 23, 30753),
	(2, 24, 30757),
	(2, 25, 30753),
	(2, 26, 30757),
	(3, 1, 30755),
	(3, 2, 30759),
	(3, 3, 30755),
	(3, 4, 30755),
	(3, 5, 30759),
	(3, 6, 4587),
	(3, 7, 30755),
	(3, 8, 30763),
	(3, 9, 30759),
	(3, 10, 30759),
	(3, 11, 19075),
	(3, 14, 19075),
	(3, 17, 4587),
	(3, 22, 30755),
	(3, 23, 30755),
	(3, 24, 30759),
	(3, 25, 30755),
	(3, 26, 30759),
	(4, 1, 30736),
	(4, 2, 30756),
	(4, 3, 30736),
	(4, 4, 30736),
	(4, 5, 30756),
	(4, 6, 4590),
	(4, 7, 30736),
	(4, 8, 30760),
	(4, 9, 30756),
	(4, 10, 30756),
	(4, 11, 19071),
	(4, 14, 19071),
	(4, 17, 4590),
	(4, 22, 30736),
	(4, 23, 30736),
	(4, 24, 30756),
	(4, 25, 30736),
	(4, 26, 30756);

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
