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

-- Dumping structure for table acore_world.spawn_group
DROP TABLE IF EXISTS `spawn_group`;
CREATE TABLE IF NOT EXISTS `spawn_group` (
  `groupId` int unsigned NOT NULL,
  `spawnType` tinyint unsigned NOT NULL,
  `spawnId` int unsigned NOT NULL,
  PRIMARY KEY (`groupId`,`spawnType`,`spawnId`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- Dumping data for table acore_world.spawn_group: ~52 rows (approximately)
DELETE FROM `spawn_group`;
INSERT INTO `spawn_group` (`groupId`, `spawnType`, `spawnId`) VALUES
	(1, 0, 153154),
	(1, 0, 153155),
	(1, 0, 153156),
	(1, 0, 153157),
	(1, 0, 300000),
	(100, 0, 52417),
	(100, 0, 52418),
	(100, 0, 52419),
	(100, 0, 52420),
	(100, 0, 52421),
	(100, 0, 52422),
	(100, 0, 52423),
	(100, 0, 52424),
	(100, 0, 52425),
	(100, 0, 52426),
	(101, 0, 52427),
	(101, 0, 52428),
	(101, 0, 52429),
	(101, 0, 52430),
	(101, 0, 52431),
	(101, 0, 52432),
	(101, 0, 52433),
	(101, 0, 52434),
	(101, 0, 52435),
	(102, 0, 52437),
	(102, 0, 52438),
	(102, 0, 52439),
	(102, 0, 52440),
	(102, 0, 52441),
	(102, 0, 52442),
	(102, 0, 52443),
	(102, 0, 52444),
	(102, 0, 52445),
	(102, 0, 52446),
	(103, 0, 52447),
	(103, 0, 52448),
	(103, 0, 52449),
	(103, 0, 52450),
	(103, 0, 52451),
	(103, 0, 52452),
	(103, 0, 52453),
	(103, 0, 52454),
	(103, 0, 52455),
	(104, 0, 128902),
	(104, 0, 128903),
	(104, 0, 128904),
	(104, 0, 128905),
	(104, 0, 128906),
	(104, 0, 128907),
	(104, 0, 128908),
	(104, 0, 128909),
	(104, 0, 128921);

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
