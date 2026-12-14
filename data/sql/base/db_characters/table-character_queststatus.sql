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

-- Dumping structure for table acore_characters.character_queststatus
DROP TABLE IF EXISTS `character_queststatus`;
CREATE TABLE IF NOT EXISTS `character_queststatus` (
  `guid` int unsigned NOT NULL DEFAULT '0' COMMENT 'Global Unique Identifier',
  `quest` int unsigned NOT NULL DEFAULT '0' COMMENT 'Quest Identifier',
  `status` tinyint unsigned NOT NULL DEFAULT '0',
  `explored` tinyint unsigned NOT NULL DEFAULT '0',
  `timer` int unsigned NOT NULL DEFAULT '0',
  `mobcount1` smallint unsigned NOT NULL DEFAULT '0',
  `mobcount2` smallint unsigned NOT NULL DEFAULT '0',
  `mobcount3` smallint unsigned NOT NULL DEFAULT '0',
  `mobcount4` smallint unsigned NOT NULL DEFAULT '0',
  `itemcount1` smallint unsigned NOT NULL DEFAULT '0',
  `itemcount2` smallint unsigned NOT NULL DEFAULT '0',
  `itemcount3` smallint unsigned NOT NULL DEFAULT '0',
  `itemcount4` smallint unsigned NOT NULL DEFAULT '0',
  `itemcount5` smallint unsigned NOT NULL DEFAULT '0',
  `itemcount6` smallint unsigned NOT NULL DEFAULT '0',
  `playercount` smallint unsigned NOT NULL DEFAULT '0',
  PRIMARY KEY (`guid`,`quest`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='Player System';

-- Dumping data for table acore_characters.character_queststatus: ~12 rows (approximately)
DELETE FROM `character_queststatus`;
INSERT INTO `character_queststatus` (`guid`, `quest`, `status`, `explored`, `timer`, `mobcount1`, `mobcount2`, `mobcount3`, `mobcount4`, `itemcount1`, `itemcount2`, `itemcount3`, `itemcount4`, `itemcount5`, `itemcount6`, `playercount`) VALUES
	(2, 9170, 3, 0, 1789574216, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0),
	(2, 10270, 3, 0, 1778154961, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0),
	(2, 10345, 3, 0, 1791772398, 1, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0),
	(2, 10836, 3, 0, 1780946034, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0),
	(2, 10882, 3, 0, 1784354824, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0),
	(2, 11389, 3, 0, 1784216289, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0),
	(2, 11544, 3, 0, 1782197789, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0),
	(2, 12492, 1, 0, 1791526372, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0),
	(2, 12513, 3, 0, 1778393462, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0),
	(13, 8325, 3, 0, 1789619700, 7, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0),
	(28, 9303, 3, 0, 1790631288, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0),
	(28, 9305, 3, 0, 1790631288, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0);

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
