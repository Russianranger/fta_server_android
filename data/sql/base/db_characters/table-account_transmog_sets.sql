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

-- Dumping structure for table acore_characters.account_transmog_sets
DROP TABLE IF EXISTS `account_transmog_sets`;
CREATE TABLE IF NOT EXISTS `account_transmog_sets` (
  `account_id` int unsigned NOT NULL,
  `set_id` tinyint unsigned NOT NULL,
  `name` varchar(32) COLLATE utf8mb4_unicode_ci NOT NULL,
  `appearance_data` varchar(191) COLLATE utf8mb4_unicode_ci NOT NULL,
  PRIMARY KEY (`account_id`,`set_id`),
  UNIQUE KEY `account_name` (`account_id`,`name`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Dumping data for table acore_characters.account_transmog_sets: ~13 rows (approximately)
DELETE FROM `account_transmog_sets`;
INSERT INTO `account_transmog_sets` (`account_id`, `set_id`, `name`, `appearance_data`) VALUES
	(1, 1, 'Dreadwake', '0,822419,39322,822416,-1,0,822423,822421,822422,822417,822420,832693,-1,33503,13,0'),
	(1, 2, 'DK Set 1', '0,38663,39322,38665,-1,0,822423,38667,38668,38669,38670,832693,-1,33503,13,0'),
	(1, 3, 'Mythic Lightning', '386109,386110,386117,386111,365318,0,34431,386116,386112,386113,386114,420923,-1,33503,13,0'),
	(1, 4, 'Titanic Onslaught', '147190,147192,147188,147187,365318,0,0,147189,147429,147191,147059,420912,-1,33503,13,0'),
	(1, 5, 'Shammy Draenei', '0,0,0,351930,0,0,351932,351933,351935,351931,351934,353168,-1,33503,13,0'),
	(1, 6, 'Titanic Blue', '386000,386001,386027,386002,365318,0,386006,386007,386003,386004,386005,420968,-1,33503,13,0'),
	(1, 7, 'Titanic BT', '386400,386401,386408,386402,365318,0,386006,386407,386403,386404,386405,813913,-1,33503,13,0'),
	(1, 8, 'Titanic Mythic Void', '386100,386101,386029,386102,365318,0,386006,386107,386103,386104,386105,420913,-1,33503,13,0'),
	(1, 9, 'Titanic MC', '386409,386410,386417,386411,365318,0,386006,386416,386412,386413,386414,849623,-1,33503,13,0'),
	(1, 10, 'Titanic Mythic MC', '386418,386419,386426,386420,365318,0,386424,386425,386421,386422,386423,849623,-1,33503,13,0'),
	(1, 11, 'Blood DK Titanic', '386127,386128,386135,386129,-1,-1,386133,386134,386130,386131,386132,420970,-1,33503,13,0'),
	(1, 12, 'Frost  DK Titanic', '386118,386119,386126,386120,-1,-1,386124,386125,386121,386122,386123,420968,-1,33503,13,0'),
	(1, 13, 'Undead  DK Titanic', '386136,386137,386144,386138,-1,-1,386142,386143,386139,386140,386141,22691,-1,33503,13,0');

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
