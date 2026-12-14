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

-- Dumping structure for table acore_characters.mod_pocket_pals_pet
DROP TABLE IF EXISTS `mod_pocket_pals_pet`;
CREATE TABLE IF NOT EXISTS `mod_pocket_pals_pet` (
  `guid` int unsigned NOT NULL,
  `species` tinyint unsigned NOT NULL,
  `level` tinyint unsigned NOT NULL DEFAULT '1',
  `xp` int unsigned NOT NULL DEFAULT '0',
  `form_species` tinyint unsigned NOT NULL DEFAULT '0',
  `current_health` int unsigned DEFAULT NULL,
  `current_mana` int unsigned DEFAULT NULL,
  `revive_available_at` int unsigned NOT NULL DEFAULT '0',
  PRIMARY KEY (`guid`,`species`),
  CONSTRAINT `fk_mod_pocket_pals_pet_character` FOREIGN KEY (`guid`) REFERENCES `characters` (`guid`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Dumping data for table acore_characters.mod_pocket_pals_pet: ~3 rows (approximately)
DELETE FROM `mod_pocket_pals_pet`;
INSERT INTO `mod_pocket_pals_pet` (`guid`, `species`, `level`, `xp`, `form_species`, `current_health`, `current_mana`, `revive_available_at`) VALUES
	(2, 1, 11, 107, 0, 0, 63, 1789973193),
	(2, 5, 7, 45, 0, 0, 64, 1789973147),
	(2, 163, 7, 14, 0, 164, 64, 0);

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
