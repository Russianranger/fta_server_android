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

-- Dumping structure for table acore_characters.guild_bank_item
DROP TABLE IF EXISTS `guild_bank_item`;
CREATE TABLE IF NOT EXISTS `guild_bank_item` (
  `guildid` int unsigned NOT NULL DEFAULT '0',
  `TabId` tinyint unsigned NOT NULL DEFAULT '0',
  `SlotId` tinyint unsigned NOT NULL DEFAULT '0',
  `item_guid` int unsigned NOT NULL DEFAULT '0',
  PRIMARY KEY (`guildid`,`TabId`,`SlotId`),
  KEY `guildid_key` (`guildid`),
  KEY `Idx_item_guid` (`item_guid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Dumping data for table acore_characters.guild_bank_item: ~48 rows (approximately)
DELETE FROM `guild_bank_item`;
INSERT INTO `guild_bank_item` (`guildid`, `TabId`, `SlotId`, `item_guid`) VALUES
	(1, 0, 0, 17376369),
	(1, 0, 1, 27753546),
	(1, 0, 2, 28153760),
	(1, 0, 3, 17505018),
	(1, 0, 4, 4340919),
	(1, 0, 5, 4297345),
	(1, 0, 6, 4428385),
	(1, 0, 7, 30898048),
	(1, 0, 8, 31086734),
	(1, 0, 9, 31164738),
	(1, 0, 10, 29942327),
	(1, 0, 11, 33483332),
	(1, 0, 12, 33591236),
	(1, 0, 13, 31114953),
	(1, 0, 14, 30612841),
	(1, 0, 15, 30207160),
	(1, 0, 16, 33574403),
	(1, 0, 17, 27623486),
	(1, 0, 18, 30612503),
	(1, 0, 19, 30749460),
	(1, 0, 20, 33566009),
	(1, 0, 21, 35519506),
	(1, 0, 22, 34991991),
	(1, 0, 23, 34991853),
	(1, 0, 24, 35094391),
	(1, 0, 25, 35142718),
	(1, 0, 26, 35593844),
	(1, 0, 27, 33076929),
	(1, 0, 28, 35557867),
	(1, 0, 37, 33625411),
	(1, 0, 38, 29476264),
	(1, 0, 39, 29979759),
	(1, 0, 40, 32110722),
	(1, 0, 41, 29476773),
	(1, 0, 42, 29805909),
	(1, 0, 49, 34524886),
	(1, 0, 51, 35852563),
	(1, 0, 53, 29766725),
	(1, 0, 54, 29264444),
	(1, 0, 55, 31114906),
	(1, 0, 56, 29807321),
	(1, 0, 64, 29476510),
	(1, 0, 67, 33802336),
	(1, 0, 68, 31491259),
	(1, 0, 69, 34438817),
	(1, 0, 70, 30612871),
	(1, 0, 78, 31164629),
	(1, 0, 81, 29489511),
	(1, 0, 82, 30468730),
	(1, 0, 83, 30397177),
	(1, 0, 84, 29476847);

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
