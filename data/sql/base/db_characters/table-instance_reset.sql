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

-- Dumping structure for table acore_characters.instance_reset
DROP TABLE IF EXISTS `instance_reset`;
CREATE TABLE IF NOT EXISTS `instance_reset` (
  `mapid` smallint unsigned NOT NULL DEFAULT '0',
  `difficulty` tinyint unsigned NOT NULL DEFAULT '0',
  `resettime` int unsigned NOT NULL DEFAULT '0',
  PRIMARY KEY (`mapid`,`difficulty`),
  KEY `difficulty` (`difficulty`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Dumping data for table acore_characters.instance_reset: ~76 rows (approximately)
DELETE FROM `instance_reset`;
INSERT INTO `instance_reset` (`mapid`, `difficulty`, `resettime`) VALUES
	(249, 0, 1792814400),
	(249, 1, 1792814400),
	(249, 2, 1792987200),
	(269, 1, 1792555200),
	(309, 0, 1792555200),
	(409, 0, 1792814400),
	(469, 0, 1792814400),
	(509, 0, 1792555200),
	(531, 0, 1792814400),
	(532, 0, 1792814400),
	(533, 0, 1792814400),
	(533, 1, 1792814400),
	(533, 2, 1792987200),
	(534, 0, 1792814400),
	(540, 1, 1792555200),
	(542, 1, 1792555200),
	(543, 1, 1792555200),
	(544, 0, 1792814400),
	(545, 1, 1792555200),
	(546, 1, 1792555200),
	(547, 1, 1792555200),
	(548, 0, 1792814400),
	(550, 0, 1792814400),
	(552, 1, 1792555200),
	(553, 1, 1792555200),
	(554, 1, 1792555200),
	(555, 1, 1792555200),
	(556, 1, 1792555200),
	(557, 1, 1792555200),
	(558, 1, 1792555200),
	(560, 1, 1792555200),
	(564, 0, 1792814400),
	(565, 0, 1792814400),
	(568, 0, 1792555200),
	(574, 1, 1792555200),
	(575, 1, 1792555200),
	(576, 1, 1792555200),
	(578, 1, 1792555200),
	(580, 0, 1792814400),
	(585, 1, 1792555200),
	(595, 1, 1792555200),
	(598, 1, 1792555200),
	(599, 1, 1792555200),
	(600, 1, 1792555200),
	(601, 1, 1792555200),
	(602, 1, 1792555200),
	(603, 0, 1792814400),
	(603, 1, 1792814400),
	(604, 1, 1792555200),
	(608, 1, 1792555200),
	(615, 0, 1792814400),
	(615, 1, 1792814400),
	(616, 0, 1792814400),
	(616, 1, 1792814400),
	(619, 1, 1792555200),
	(624, 0, 1792814400),
	(624, 1, 1792814400),
	(631, 0, 1792814400),
	(631, 1, 1792814400),
	(631, 2, 1792814400),
	(631, 3, 1792814400),
	(632, 1, 1792555200),
	(649, 0, 1792814400),
	(649, 1, 1792814400),
	(649, 2, 1792814400),
	(649, 3, 1792814400),
	(650, 1, 1792555200),
	(658, 1, 1792555200),
	(668, 1, 1792555200),
	(724, 0, 1792814400),
	(724, 1, 1792814400),
	(724, 2, 1792814400),
	(724, 3, 1792814400),
	(901, 0, 1792555200),
	(902, 0, 1792555200),
	(939, 0, 1792555200);

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
