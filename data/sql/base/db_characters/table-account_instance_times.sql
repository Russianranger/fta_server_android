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

-- Dumping structure for table acore_characters.account_instance_times
DROP TABLE IF EXISTS `account_instance_times`;
CREATE TABLE IF NOT EXISTS `account_instance_times` (
  `accountId` int unsigned NOT NULL,
  `instanceId` int unsigned NOT NULL DEFAULT '0',
  `releaseTime` bigint unsigned NOT NULL DEFAULT '0',
  PRIMARY KEY (`accountId`,`instanceId`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Dumping data for table acore_characters.account_instance_times: ~47 rows (approximately)
DELETE FROM `account_instance_times`;
INSERT INTO `account_instance_times` (`accountId`, `instanceId`, `releaseTime`) VALUES
	(1, 4, 1792485574),
	(29, 2, 1790798282),
	(162, 1, 1791817412),
	(164, 2, 1791817506),
	(165, 3, 1791818196),
	(166, 4, 1791818308),
	(167, 5, 1791818441),
	(167, 6, 1791818472),
	(168, 7, 1791818605),
	(170, 1, 1791821549),
	(170, 2, 1791821581),
	(171, 3, 1791821677),
	(216, 2, 1791852320),
	(216, 3, 1791852326),
	(218, 4, 1791852408),
	(218, 5, 1791852414),
	(222, 2, 1791854089),
	(222, 3, 1791854095),
	(223, 2, 1791861564),
	(226, 2, 1791862404),
	(227, 3, 1791862637),
	(231, 1, 1791869246),
	(234, 1, 1791869836),
	(450, 3, 1792411405),
	(451, 4, 1792411506),
	(452, 5, 1792411508),
	(453, 6, 1792411510),
	(454, 7, 1792411511),
	(455, 8, 1792411513),
	(456, 9, 1792411515),
	(457, 10, 1792412024),
	(466, 3, 1792413354),
	(469, 4, 1792413461),
	(470, 4, 1792413463),
	(471, 4, 1792413466),
	(472, 4, 1792413468),
	(473, 4, 1792413470),
	(475, 2, 1792427179),
	(476, 2, 1792429912),
	(477, 4, 1792430018),
	(478, 4, 1792430021),
	(479, 4, 1792430023),
	(480, 4, 1792430025),
	(481, 4, 1792430028),
	(486, 2, 1792434997),
	(489, 4, 1792435502),
	(490, 5, 1792435535);

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
