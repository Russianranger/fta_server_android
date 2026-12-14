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

-- Dumping structure for table acore_world.creature_text_options
DROP TABLE IF EXISTS `creature_text_options`;
CREATE TABLE IF NOT EXISTS `creature_text_options` (
  `CreatureID` int unsigned NOT NULL,
  `GroupID` tinyint unsigned NOT NULL,
  `OptionSetID` tinyint unsigned NOT NULL,
  PRIMARY KEY (`CreatureID`,`GroupID`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Dumping data for table acore_world.creature_text_options: ~49 rows (approximately)
DELETE FROM `creature_text_options`;
INSERT INTO `creature_text_options` (`CreatureID`, `GroupID`, `OptionSetID`) VALUES
	(11502, 9, 6),
	(12018, 2, 6),
	(15687, 2, 3),
	(16061, 1, 4),
	(17257, 2, 5),
	(17767, 1, 2),
	(17808, 1, 2),
	(17842, 1, 2),
	(17888, 0, 2),
	(18805, 2, 7),
	(18831, 3, 5),
	(19044, 3, 5),
	(19516, 1, 5),
	(21212, 6, 1),
	(21213, 3, 1),
	(21214, 5, 1),
	(21216, 2, 1),
	(21216, 5, 1),
	(22871, 2, 2),
	(22887, 2, 3),
	(22917, 1, 1),
	(22947, 3, 1),
	(22948, 1, 1),
	(22949, 3, 1),
	(22950, 3, 1),
	(22951, 3, 1),
	(22952, 3, 1),
	(23418, 2, 1),
	(23419, 1, 1),
	(23420, 1, 1),
	(24850, 1, 7),
	(24882, 6, 7),
	(25038, 1, 7),
	(26630, 1, 1),
	(26631, 1, 1),
	(26632, 1, 1),
	(26723, 1, 1),
	(26731, 1, 1),
	(26794, 5, 1),
	(28684, 1, 1),
	(29120, 1, 1),
	(29304, 1, 1),
	(29305, 1, 1),
	(29306, 1, 1),
	(36597, 10, 3),
	(39746, 1, 1),
	(39747, 3, 1),
	(39751, 2, 1),
	(39863, 6, 2);

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
