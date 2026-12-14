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

-- Dumping structure for table acore_characters.guild_bank_eventlog
DROP TABLE IF EXISTS `guild_bank_eventlog`;
CREATE TABLE IF NOT EXISTS `guild_bank_eventlog` (
  `guildid` int unsigned NOT NULL DEFAULT '0' COMMENT 'Guild Identificator',
  `LogGuid` int unsigned NOT NULL DEFAULT '0' COMMENT 'Log record identificator - auxiliary column',
  `TabId` tinyint unsigned NOT NULL DEFAULT '0' COMMENT 'Guild bank TabId',
  `EventType` tinyint unsigned NOT NULL DEFAULT '0' COMMENT 'Event type',
  `PlayerGuid` int unsigned NOT NULL DEFAULT '0',
  `ItemOrMoney` int unsigned NOT NULL DEFAULT '0',
  `ItemStackCount` smallint unsigned NOT NULL DEFAULT '0',
  `DestTabId` tinyint unsigned NOT NULL DEFAULT '0' COMMENT 'Destination Tab Id',
  `TimeStamp` int unsigned NOT NULL DEFAULT '0' COMMENT 'Event UNIX time',
  PRIMARY KEY (`guildid`,`LogGuid`,`TabId`),
  KEY `guildid_key` (`guildid`),
  KEY `Idx_PlayerGuid` (`PlayerGuid`),
  KEY `Idx_LogGuid` (`LogGuid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Dumping data for table acore_characters.guild_bank_eventlog: ~54 rows (approximately)
DELETE FROM `guild_bank_eventlog`;
INSERT INTO `guild_bank_eventlog` (`guildid`, `LogGuid`, `TabId`, `EventType`, `PlayerGuid`, `ItemOrMoney`, `ItemStackCount`, `DestTabId`, `TimeStamp`) VALUES
	(1, 0, 0, 1, 2, 19258, 1, 0, 1786168878),
	(1, 0, 1, 1, 2, 8766, 1, 0, 1778684825),
	(1, 0, 100, 4, 2, 4, 0, 0, 1791308121),
	(1, 1, 0, 1, 2, 19272, 1, 0, 1786168881),
	(1, 1, 1, 2, 2, 8766, 1, 0, 1778684827),
	(1, 1, 100, 4, 2, 528, 0, 0, 1791363374),
	(1, 2, 0, 1, 2, 19281, 1, 0, 1786168887),
	(1, 2, 1, 1, 2, 22829, 197, 0, 1792127988),
	(1, 2, 100, 4, 2, 490, 0, 0, 1791363562),
	(1, 3, 0, 1, 2, 19235, 1, 0, 1786168888),
	(1, 3, 1, 2, 2, 22829, 197, 0, 1792127991),
	(1, 3, 100, 4, 2, 26, 0, 0, 1791363564),
	(1, 4, 0, 1, 2, 19283, 2, 0, 1786168890),
	(1, 4, 100, 4, 2, 204, 0, 0, 1791363579),
	(1, 5, 0, 1, 2, 31896, 1, 0, 1786168895),
	(1, 5, 100, 4, 2, 6600, 0, 0, 1791389138),
	(1, 6, 0, 1, 2, 19269, 1, 0, 1786168898),
	(1, 6, 100, 4, 2, 6600, 0, 0, 1791389141),
	(1, 7, 0, 1, 2, 19283, 1, 0, 1786785116),
	(1, 7, 100, 4, 2, 53337, 0, 0, 1791441247),
	(1, 8, 0, 1, 2, 19273, 1, 0, 1786785118),
	(1, 8, 100, 4, 2, 40435, 0, 0, 1791513060),
	(1, 9, 0, 1, 2, 19282, 1, 0, 1786785120),
	(1, 9, 100, 4, 2, 48268, 0, 0, 1791613070),
	(1, 10, 0, 1, 2, 31908, 1, 0, 1786785122),
	(1, 10, 100, 4, 2, 55411, 0, 0, 1791613657),
	(1, 11, 0, 1, 2, 31902, 1, 0, 1789820505),
	(1, 11, 100, 4, 2, 59136, 0, 0, 1791641921),
	(1, 12, 0, 1, 2, 31893, 1, 0, 1789820507),
	(1, 12, 100, 4, 2, 63782, 0, 0, 1791679140),
	(1, 13, 0, 1, 2, 31884, 1, 0, 1789820508),
	(1, 13, 100, 4, 2, 52300, 0, 0, 1791854972),
	(1, 14, 0, 1, 2, 31903, 1, 0, 1789820511),
	(1, 14, 100, 4, 2, 62668, 0, 0, 1791855449),
	(1, 15, 0, 1, 2, 31912, 2, 0, 1789820513),
	(1, 15, 100, 4, 2, 46233, 0, 0, 1791862963),
	(1, 16, 0, 1, 2, 31886, 2, 0, 1789820515),
	(1, 16, 100, 4, 2, 14, 0, 0, 1791876736),
	(1, 17, 0, 1, 2, 31905, 1, 0, 1789820517),
	(1, 17, 100, 4, 2, 16891, 0, 0, 1792314376),
	(1, 18, 0, 1, 2, 31916, 1, 0, 1789820518),
	(1, 18, 100, 4, 2, 80, 0, 0, 1787484596),
	(1, 19, 0, 1, 2, 31898, 1, 0, 1789820520),
	(1, 19, 100, 4, 2, 106, 0, 0, 1787484646),
	(1, 20, 0, 1, 2, 31901, 1, 0, 1784216297),
	(1, 20, 100, 4, 2, 9149, 0, 0, 1790451888),
	(1, 21, 0, 1, 2, 31905, 1, 0, 1784216304),
	(1, 21, 100, 4, 2, 8482, 0, 0, 1790498202),
	(1, 22, 0, 1, 2, 31911, 2, 0, 1784216356),
	(1, 22, 100, 4, 2, 14075, 0, 0, 1790498323),
	(1, 23, 0, 1, 2, 31886, 1, 0, 1784216358),
	(1, 23, 100, 4, 2, 684, 0, 0, 1791047649),
	(1, 24, 0, 1, 2, 31915, 1, 0, 1784216360),
	(1, 24, 100, 4, 2, 1, 0, 0, 1791266488);

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
