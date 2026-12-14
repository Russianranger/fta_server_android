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

-- Dumping structure for table acore_characters.custom_ip_progression_state_zz_custom
DROP TABLE IF EXISTS `custom_ip_progression_state_zz_custom`;
CREATE TABLE IF NOT EXISTS `custom_ip_progression_state_zz_custom` (
  `guid` int unsigned NOT NULL,
  `max_progression` tinyint unsigned NOT NULL DEFAULT '0',
  PRIMARY KEY (`guid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Dumping data for table acore_characters.custom_ip_progression_state_zz_custom: ~86 rows (approximately)
DELETE FROM `custom_ip_progression_state_zz_custom`;
INSERT INTO `custom_ip_progression_state_zz_custom` (`guid`, `max_progression`) VALUES
	(2, 13),
	(4, 0),
	(8, 0),
	(10, 13),
	(11, 8),
	(12, 13),
	(13, 0),
	(14, 0),
	(15, 0),
	(16, 0),
	(17, 0),
	(18, 0),
	(19, 0),
	(20, 0),
	(21, 0),
	(22, 0),
	(23, 0),
	(24, 0),
	(25, 8),
	(26, 0),
	(27, 0),
	(28, 13),
	(29, 0),
	(30, 0),
	(31, 0),
	(32, 0),
	(33, 0),
	(34, 0),
	(35, 0),
	(36, 0),
	(37, 0),
	(38, 0),
	(39, 0),
	(40, 8),
	(41, 8),
	(42, 8),
	(43, 13),
	(44, 8),
	(45, 0),
	(46, 13),
	(47, 13),
	(48, 13),
	(49, 13),
	(50, 13),
	(51, 13),
	(52, 13),
	(53, 13),
	(54, 13),
	(55, 13),
	(56, 13),
	(57, 13),
	(58, 13),
	(59, 13),
	(60, 13),
	(61, 0),
	(62, 0),
	(63, 0),
	(64, 13),
	(65, 0),
	(66, 0),
	(67, 0),
	(68, 0),
	(69, 0),
	(70, 0),
	(72, 0),
	(73, 0),
	(74, 0),
	(76, 0),
	(77, 13),
	(78, 13),
	(79, 13),
	(80, 13),
	(81, 13),
	(82, 13),
	(83, 13),
	(84, 13),
	(85, 13),
	(86, 13),
	(87, 13),
	(88, 13),
	(89, 13),
	(90, 13),
	(91, 13),
	(92, 13),
	(93, 13),
	(94, 13);

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
