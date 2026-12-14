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

-- Dumping structure for table acore_characters.custom_transmogrification
DROP TABLE IF EXISTS `custom_transmogrification`;
CREATE TABLE IF NOT EXISTS `custom_transmogrification` (
  `GUID` int unsigned NOT NULL COMMENT 'Item guidLow',
  `FakeEntry` int unsigned NOT NULL COMMENT 'Item entry',
  `Owner` int unsigned NOT NULL COMMENT 'Player guidLow',
  PRIMARY KEY (`GUID`),
  KEY `Owner` (`Owner`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='6_2';

-- Dumping data for table acore_characters.custom_transmogrification: ~38 rows (approximately)
DELETE FROM `custom_transmogrification`;
INSERT INTO `custom_transmogrification` (`GUID`, `FakeEntry`, `Owner`) VALUES
	(12202152, 1, 2),
	(24961161, 21387, 10),
	(24961168, 21391, 10),
	(24961171, 21710, 10),
	(24961174, 21389, 10),
	(24961184, 21623, 10),
	(24961187, 21606, 10),
	(24961190, 21390, 10),
	(24961194, 21388, 10),
	(28828201, 386136, 2),
	(28829026, 386143, 2),
	(30692535, 386137, 2),
	(30692536, 386138, 2),
	(32150706, 386142, 2),
	(32300233, 386403, 2),
	(32565988, 832693, 2),
	(33802602, 386144, 2),
	(33958330, 386141, 2),
	(36853205, 386140, 2),
	(38314344, 386129, 39),
	(38314346, 386131, 39),
	(38314348, 386133, 39),
	(38314350, 386134, 39),
	(38314352, 386132, 39),
	(38314354, 386130, 39),
	(39710061, 832696, 43),
	(39715701, 386126, 43),
	(39715727, 386118, 43),
	(39715728, 386119, 43),
	(39715729, 386120, 43),
	(39715730, 386125, 43),
	(39715731, 386122, 43),
	(39715732, 386124, 43),
	(39715733, 386121, 43),
	(39715734, 386123, 43),
	(40495196, 386139, 2),
	(40495206, 420968, 2),
	(40771095, 832693, 2);

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
