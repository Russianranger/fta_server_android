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

-- Dumping structure for table acore_characters.character_talent
DROP TABLE IF EXISTS `character_talent`;
CREATE TABLE IF NOT EXISTS `character_talent` (
  `guid` int unsigned NOT NULL,
  `spell` int unsigned NOT NULL,
  `specMask` tinyint unsigned NOT NULL DEFAULT '0',
  PRIMARY KEY (`guid`,`spell`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Dumping data for table acore_characters.character_talent: ~115 rows (approximately)
DELETE FROM `character_talent`;
INSERT INTO `character_talent` (`guid`, `spell`, `specMask`) VALUES
	(2, 20045, 1),
	(2, 20057, 1),
	(2, 20066, 1),
	(2, 20105, 1),
	(2, 20113, 1),
	(2, 20121, 1),
	(2, 20237, 1),
	(2, 20258, 1),
	(2, 20266, 1),
	(2, 20332, 1),
	(2, 20337, 1),
	(2, 20375, 1),
	(2, 25836, 1),
	(2, 25957, 1),
	(2, 26023, 1),
	(2, 31821, 1),
	(2, 31868, 1),
	(2, 31869, 1),
	(2, 31878, 1),
	(2, 31881, 1),
	(2, 35397, 1),
	(2, 53376, 1),
	(2, 53382, 1),
	(2, 53385, 1),
	(2, 53488, 1),
	(2, 53503, 1),
	(2, 53648, 1),
	(2, 300317, 1),
	(10, 12292, 1),
	(10, 12856, 1),
	(10, 12974, 1),
	(10, 13002, 1),
	(10, 13048, 1),
	(10, 16492, 1),
	(10, 20496, 1),
	(10, 20501, 1),
	(10, 20503, 1),
	(10, 23588, 1),
	(10, 23881, 1),
	(10, 29592, 1),
	(10, 29763, 1),
	(10, 29776, 1),
	(10, 29801, 1),
	(10, 46915, 1),
	(10, 46917, 1),
	(10, 56924, 1),
	(10, 56932, 1),
	(10, 60970, 1),
	(26, 19420, 1),
	(26, 19431, 1),
	(26, 19434, 1),
	(26, 19456, 1),
	(26, 19466, 1),
	(26, 19490, 1),
	(26, 19506, 1),
	(26, 19587, 1),
	(26, 19609, 1),
	(26, 23989, 1),
	(26, 24691, 1),
	(26, 34476, 1),
	(26, 34489, 1),
	(26, 34949, 1),
	(26, 35111, 1),
	(26, 53209, 1),
	(26, 53224, 1),
	(26, 53232, 1),
	(26, 53238, 1),
	(26, 53246, 1),
	(26, 601666, 1),
	(28, 16041, 1),
	(28, 16108, 1),
	(28, 16112, 1),
	(28, 16164, 1),
	(28, 16166, 1),
	(28, 16544, 1),
	(28, 16582, 1),
	(28, 28998, 1),
	(28, 29065, 1),
	(28, 29180, 1),
	(28, 30666, 1),
	(28, 30674, 1),
	(28, 30679, 1),
	(28, 30706, 1),
	(28, 51470, 1),
	(28, 51479, 1),
	(28, 51482, 1),
	(28, 51486, 1),
	(28, 60188, 1),
	(28, 62101, 1),
	(28, 883258, 1),
	(43, 48963, 1),
	(43, 49032, 1),
	(43, 49158, 1),
	(43, 49194, 1),
	(43, 49206, 1),
	(43, 49222, 1),
	(43, 49562, 1),
	(43, 49568, 1),
	(43, 49572, 1),
	(43, 49599, 1),
	(43, 49611, 1),
	(43, 49628, 1),
	(43, 49638, 1),
	(43, 49655, 1),
	(43, 50119, 1),
	(43, 50392, 1),
	(43, 51052, 1),
	(43, 51465, 1),
	(43, 51746, 1),
	(43, 52143, 1),
	(43, 55090, 1),
	(43, 55623, 1),
	(43, 55667, 1),
	(43, 63560, 1),
	(43, 66817, 1);

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
