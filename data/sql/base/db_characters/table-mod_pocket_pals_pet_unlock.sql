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

-- Dumping structure for table acore_characters.mod_pocket_pals_pet_unlock
DROP TABLE IF EXISTS `mod_pocket_pals_pet_unlock`;
CREATE TABLE IF NOT EXISTS `mod_pocket_pals_pet_unlock` (
  `guid` int unsigned NOT NULL,
  `species` tinyint unsigned NOT NULL,
  `move_id` smallint unsigned NOT NULL,
  PRIMARY KEY (`guid`,`species`,`move_id`),
  CONSTRAINT `fk_pocket_pals_unlock_pet` FOREIGN KEY (`guid`, `species`) REFERENCES `mod_pocket_pals_pet` (`guid`, `species`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Dumping data for table acore_characters.mod_pocket_pals_pet_unlock: ~13 rows (approximately)
DELETE FROM `mod_pocket_pals_pet_unlock`;
INSERT INTO `mod_pocket_pals_pet_unlock` (`guid`, `species`, `move_id`) VALUES
	(2, 1, 1),
	(2, 1, 2),
	(2, 1, 11),
	(2, 1, 14),
	(2, 1, 15),
	(2, 5, 9),
	(2, 5, 10),
	(2, 5, 11),
	(2, 5, 12),
	(2, 5, 49),
	(2, 163, 7),
	(2, 163, 8),
	(2, 163, 11);

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
