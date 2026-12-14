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

-- Dumping structure for table acore_characters.attriboost_attributes
DROP TABLE IF EXISTS `attriboost_attributes`;
CREATE TABLE IF NOT EXISTS `attriboost_attributes` (
  `guid` int unsigned NOT NULL,
  `unallocated` int DEFAULT NULL,
  `stamina` int unsigned DEFAULT NULL,
  `strength` int unsigned DEFAULT NULL,
  `agility` int unsigned DEFAULT NULL,
  `intellect` int unsigned DEFAULT NULL,
  `spirit` int unsigned DEFAULT NULL,
  `spellpower` int unsigned DEFAULT '0',
  `achievement_granted` int unsigned NOT NULL DEFAULT '0',
  `settings` int DEFAULT NULL,
  `comment` varchar(50) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci DEFAULT NULL,
  PRIMARY KEY (`guid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

-- Dumping data for table acore_characters.attriboost_attributes: ~94 rows (approximately)
DELETE FROM `attriboost_attributes`;
INSERT INTO `attriboost_attributes` (`guid`, `unallocated`, `stamina`, `strength`, `agility`, `intellect`, `spirit`, `spellpower`, `achievement_granted`, `settings`, `comment`) VALUES
	(1, 16, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(2, 33821, 0, 0, 0, 0, 0, 0, 177, 177, NULL),
	(3, 16, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(4, 206, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(5, 10, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(6, 51, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(7, 36, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(8, 86, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(9, 7, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(10, 119, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(11, 14, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(12, 44, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(13, 19, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(14, 3, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(15, 2, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(16, 14, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(17, 4, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(18, 3, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(19, 3, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(20, 4, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(21, 17, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(22, 10, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(23, 21, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(24, 3, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(25, 12, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(26, 78, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(27, 7, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(28, 97, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(29, 9, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(30, 3, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(31, 2, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(32, 3, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(33, 1, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(34, 1, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(35, 8, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(36, 3, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(37, 9, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(38, 9, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(39, 61, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(40, 44, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(41, 135, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(42, 143, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(43, 209, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(44, 348, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(45, 288, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(46, 242, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(47, 381, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(48, 357, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(49, 291, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(50, 253, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(51, 172, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(52, 147, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(53, 133, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(54, 92, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(55, 181, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(56, 155, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(57, 126, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(58, 100, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(59, 103, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(60, 74, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(61, 71, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(62, 57, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(63, 36, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(64, 27, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(65, 30, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(66, 18, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(67, 18, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(68, 18, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(69, 9, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(70, 9, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(71, 9, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(72, 9, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(73, 9, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(74, 9, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(75, 12, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(76, 9, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(77, 12, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(78, 9, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(79, 9, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(80, 9, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(81, 9, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(82, 9, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(83, 12, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(84, 9, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(85, 9, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(86, 12, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(87, 9, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(88, 12, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(89, 12, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(90, 12, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(91, 9, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(92, 9, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(93, 9, 0, 0, 0, 0, 0, 0, 0, 0, NULL),
	(94, 9, 0, 0, 0, 0, 0, 0, 0, 0, NULL);

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
