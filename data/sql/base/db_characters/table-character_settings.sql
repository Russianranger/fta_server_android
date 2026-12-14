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

-- Dumping structure for table acore_characters.character_settings
DROP TABLE IF EXISTS `character_settings`;
CREATE TABLE IF NOT EXISTS `character_settings` (
  `guid` int unsigned NOT NULL,
  `source` varchar(40) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL,
  `data` text CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci,
  PRIMARY KEY (`guid`,`source`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='Player Settings';

-- Dumping data for table acore_characters.character_settings: ~20 rows (approximately)
DELETE FROM `character_settings`;
INSERT INTO `character_settings` (`guid`, `source`, `data`) VALUES
	(2, 'mod-transmog', '0 1 0 '),
	(2, 'wxl-underwear', '365280 365281 '),
	(10, 'mod-transmog', '0 1 '),
	(10, 'wxl-underwear', '0 0 '),
	(13, 'mod-transmog', '0 1 '),
	(13, 'wxl-underwear', '0 0 '),
	(14, 'mod-transmog', '0 1 '),
	(15, 'mod-transmog', '0 1 '),
	(26, 'mod-transmog', '0 1 '),
	(26, 'wxl-underwear', '0 0 '),
	(27, 'mod-transmog', '0 1 '),
	(27, 'wxl-underwear', '0 0 '),
	(28, 'mod-transmog', '0 1 '),
	(28, 'wxl-underwear', '0 0 '),
	(39, 'mod-transmog', '0 1 '),
	(39, 'wxl-underwear', '0 0 '),
	(43, 'mod-transmog', '0 1 '),
	(43, 'wxl-underwear', '0 0 '),
	(54, 'mod-transmog', '0 1 '),
	(54, 'wxl-underwear', '0 0 ');

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
