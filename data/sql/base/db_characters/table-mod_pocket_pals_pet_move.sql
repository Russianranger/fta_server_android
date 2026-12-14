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

-- Dumping structure for table acore_characters.mod_pocket_pals_pet_move
DROP TABLE IF EXISTS `mod_pocket_pals_pet_move`;
CREATE TABLE IF NOT EXISTS `mod_pocket_pals_pet_move` (
  `guid` int unsigned NOT NULL,
  `species` tinyint unsigned NOT NULL,
  `slot` tinyint unsigned NOT NULL,
  `move_id` smallint unsigned NOT NULL,
  PRIMARY KEY (`guid`,`species`,`slot`),
  UNIQUE KEY `uq_pocket_pals_pet_move` (`guid`,`species`,`move_id`),
  CONSTRAINT `fk_pocket_pals_move_pet` FOREIGN KEY (`guid`, `species`) REFERENCES `mod_pocket_pals_pet` (`guid`, `species`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Dumping data for table acore_characters.mod_pocket_pals_pet_move: ~11 rows (approximately)
DELETE FROM `mod_pocket_pals_pet_move`;
INSERT INTO `mod_pocket_pals_pet_move` (`guid`, `species`, `slot`, `move_id`) VALUES
	(2, 1, 1, 1),
	(2, 1, 2, 2),
	(2, 1, 3, 15),
	(2, 1, 4, 14),
	(2, 5, 1, 9),
	(2, 5, 2, 10),
	(2, 5, 3, 11),
	(2, 5, 4, 49),
	(2, 163, 1, 7),
	(2, 163, 2, 8),
	(2, 163, 3, 11);

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
