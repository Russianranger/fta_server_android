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

-- Dumping structure for table acore_characters.character_aura
DROP TABLE IF EXISTS `character_aura`;
CREATE TABLE IF NOT EXISTS `character_aura` (
  `guid` int unsigned NOT NULL DEFAULT '0' COMMENT 'Global Unique Identifier',
  `casterGuid` bigint unsigned NOT NULL DEFAULT '0' COMMENT 'Full Global Unique Identifier',
  `itemGuid` bigint unsigned NOT NULL DEFAULT '0',
  `spell` int unsigned NOT NULL DEFAULT '0',
  `effectMask` tinyint unsigned NOT NULL DEFAULT '0',
  `recalculateMask` tinyint unsigned NOT NULL DEFAULT '0',
  `stackCount` tinyint unsigned NOT NULL DEFAULT '1',
  `amount0` int NOT NULL DEFAULT '0',
  `amount1` int NOT NULL DEFAULT '0',
  `amount2` int NOT NULL DEFAULT '0',
  `base_amount0` int NOT NULL DEFAULT '0',
  `base_amount1` int NOT NULL DEFAULT '0',
  `base_amount2` int NOT NULL DEFAULT '0',
  `maxDuration` int NOT NULL DEFAULT '0',
  `remainTime` int NOT NULL DEFAULT '0',
  `remainCharges` tinyint unsigned NOT NULL DEFAULT '0',
  PRIMARY KEY (`guid`,`casterGuid`,`itemGuid`,`spell`,`effectMask`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='Player System';

-- Dumping data for table acore_characters.character_aura: ~56 rows (approximately)
DELETE FROM `character_aura`;
INSERT INTO `character_aura` (`guid`, `casterGuid`, `itemGuid`, `spell`, `effectMask`, `recalculateMask`, `stackCount`, `amount0`, `amount1`, `amount2`, `base_amount0`, `base_amount1`, `base_amount2`, `maxDuration`, `remainTime`, `remainCharges`) VALUES
	(2, 2, 0, 27150, 7, 7, 1, 96, 0, 0, 61, -1, -1, -1, -1, 0),
	(2, 2, 0, 53736, 7, 7, 1, 0, 10, 53733, -1, -1, 53732, -1, -1, 0),
	(2, 2, 0, 63531, 6, 6, 1, 0, 3, 3, 0, -1, -1, -1, -1, 0),
	(2, 2, 0, 300316, 1, 1, 2, 30, 0, 0, 14, 0, 0, 10000, 9410, 1),
	(2, 2, 0, 300333, 7, 7, 10, 500, 500, 500, 49, 49, 49, -1, -1, 0),
	(2, 2, 0, 300341, 4, 4, 1, 0, 0, 3, 0, 0, 2, -1, -1, 0),
	(2, 2, 0, 300345, 7, 7, 1, 3, 5, 3, 2, 4, 2, -1, -1, 0),
	(2, 2, 0, 600750, 1, 1, 1, 6, 0, 0, 6, 0, 0, 2000, 1403, 0),
	(5, 5, 0, 63624, 2, 2, 1, 0, 0, 0, 0, -1, 0, 30000, 25050, 0),
	(5, 5, 0, 89501, 1, 1, 1, 0, 0, 0, -1, 0, 0, -1, -1, 0),
	(5, 5, 0, 89505, 1, 1, 1, 0, 0, 0, 0, 0, 0, -1, -1, 0),
	(5, 5, 0, 300341, 4, 4, 1, 0, 0, 3, 0, 0, 2, -1, -1, 0),
	(5, 5, 0, 300345, 7, 7, 1, 3, 5, 3, 2, 4, 2, -1, -1, 0),
	(5, 17379414015326839412, 0, 1243, 1, 1, 1, 3, 0, 0, 2, 0, 0, 3600000, 3296708, 0),
	(5, 17379414143253103949, 0, 1459, 1, 1, 1, 2, 0, 0, 1, 0, 0, 3600000, 3574207, 0),
	(10, 10, 0, 2457, 3, 3, 1, 0, 10, 0, -1, 9, 0, -1, -1, 0),
	(10, 10, 0, 89513, 1, 1, 1, 0, 0, 0, -1, 0, 0, -1, -1, 0),
	(10, 10, 0, 300333, 7, 7, 5, 250, 250, 250, 49, 49, 49, -1, -1, 0),
	(10, 10, 0, 300341, 4, 4, 1, 0, 0, 3, 0, 0, 2, -1, -1, 0),
	(10, 10, 0, 300346, 7, 7, 1, 3, 10, 3, 2, 9, 2, -1, -1, 0),
	(10, 10, 4611686018461788428, 28282, 3, 3, 1, 1, 0, 0, 0, 0, 0, -1, -1, 0),
	(10, 17379455013910221562, 0, 19740, 3, 3, 1, 20, 20, 0, 19, 19, 0, 3600000, 1690991, 0),
	(10, 17379483145241370234, 0, 1126, 1, 0, 1, 35, 0, 0, 24, 0, 0, 3600000, 2862996, 0),
	(10, 17379488968126506683, 0, 1243, 1, 1, 1, 3, 0, 0, 2, 0, 0, 3600000, 3300056, 0),
	(13, 13, 0, 168, 3, 3, 1, 30, 0, 0, 29, 0, 0, 1800000, 382805, 0),
	(13, 13, 0, 300341, 4, 4, 1, 0, 0, 3, 0, 0, 2, -1, -1, 0),
	(13, 13, 0, 300345, 7, 7, 1, 3, 5, 3, 2, 4, 2, -1, -1, 0),
	(14, 14, 0, 300340, 7, 7, 1, 15, 5, 15, 14, 4, 14, -1, -1, 0),
	(14, 14, 0, 300347, 7, 7, 1, 2, 2, -5, 1, 1, -6, -1, -1, 0),
	(15, 15, 0, 300340, 7, 7, 1, 15, 5, 15, 14, 4, 14, -1, -1, 0),
	(15, 15, 0, 300346, 7, 7, 1, 3, 10, 3, 2, 9, 2, -1, -1, 0),
	(26, 26, 0, 14320, 3, 3, 1, 70, 0, 0, 69, -1, 0, -1, -1, 0),
	(26, 26, 0, 19506, 3, 3, 1, 10, 10, 0, 9, 9, 0, -1, -1, 0),
	(26, 26, 0, 300341, 4, 4, 1, 0, 0, 3, 0, 0, 2, -1, -1, 0),
	(26, 26, 0, 300347, 7, 7, 1, 2, 2, -5, 1, 1, -6, -1, -1, 0),
	(26, 26, 0, 601666, 7, 7, 1, 15, -5, 8, 14, -6, 7, -1, -1, 0),
	(27, 27, 0, 21084, 7, 7, 1, 0, 0, 20187, -1, -1, 20186, -1, -1, 0),
	(27, 27, 0, 300341, 4, 4, 1, 0, 0, 3, 0, 0, 2, -1, -1, 0),
	(27, 27, 0, 300345, 7, 7, 1, 3, 5, 3, 2, 4, 2, -1, -1, 0),
	(28, 28, 0, 300341, 4, 4, 1, 0, 0, 3, 0, 0, 2, -1, -1, 0),
	(28, 28, 0, 300346, 7, 7, 1, 3, 10, 3, 2, 9, 2, -1, -1, 0),
	(28, 17379487789661296428, 0, 1243, 1, 1, 1, 3, 0, 0, 2, 0, 0, 3600000, 2866019, 0),
	(28, 17379487795499767599, 0, 1459, 1, 1, 1, 2, 0, 0, 1, 0, 0, 3600000, 2724737, 0),
	(39, 39, 0, 24858, 3, 3, 1, 0, 0, 0, -1, -1, 0, -1, -1, 0),
	(39, 39, 0, 24907, 3, 3, 1, 5, 0, 0, 4, 0, 0, -1, -1, 0),
	(39, 39, 0, 89511, 1, 1, 1, 0, 0, 0, -1, 0, 0, -1, -1, 0),
	(39, 39, 0, 300341, 4, 4, 1, 0, 0, 3, 0, 0, 2, -1, -1, 0),
	(39, 39, 0, 300347, 7, 7, 1, 2, 2, -5, 1, 1, -6, -1, -1, 0),
	(43, 43, 0, 48266, 7, 7, 1, 15, 0, -20, 14, -1, -21, -1, -1, 0),
	(43, 43, 0, 49772, 1, 1, 1, 15, 0, 0, 14, 0, 0, -1, -1, 0),
	(43, 43, 0, 63611, 2, 2, 1, 0, 4, 0, 0, 3, 0, -1, -1, 0),
	(43, 43, 0, 300341, 4, 4, 1, 0, 0, 3, 0, 0, 2, -1, -1, 0),
	(43, 43, 0, 300347, 7, 7, 1, 2, 2, -5, 1, 1, -6, -1, -1, 0),
	(54, 54, 0, 2457, 3, 3, 1, 0, 10, 0, -1, 9, 0, -1, -1, 0),
	(54, 54, 0, 300341, 4, 4, 1, 0, 0, 3, 0, 0, 2, -1, -1, 0),
	(54, 54, 0, 300347, 7, 7, 1, 2, 2, -5, 1, 1, -6, -1, -1, 0);

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
