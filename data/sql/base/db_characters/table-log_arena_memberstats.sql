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

-- Dumping structure for table acore_characters.log_arena_memberstats
DROP TABLE IF EXISTS `log_arena_memberstats`;
CREATE TABLE IF NOT EXISTS `log_arena_memberstats` (
  `fight_id` int unsigned NOT NULL,
  `member_id` tinyint unsigned NOT NULL,
  `name` char(20) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL,
  `guid` int unsigned NOT NULL,
  `team` int unsigned NOT NULL,
  `account` int unsigned NOT NULL,
  `ip` char(15) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL,
  `damage` int unsigned NOT NULL,
  `heal` int unsigned NOT NULL,
  `kblows` int unsigned NOT NULL,
  PRIMARY KEY (`fight_id`,`member_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Dumping data for table acore_characters.log_arena_memberstats: ~53 rows (approximately)
DELETE FROM `log_arena_memberstats`;
INSERT INTO `log_arena_memberstats` (`fight_id`, `member_id`, `name`, `guid`, `team`, `account`, `ip`, `damage`, `heal`, `kblows`) VALUES
	(1, 1, 'Lina', 2, 1, 1, '127.0.0.1', 0, 0, 0),
	(2, 1, 'Lina', 2, 1, 1, '127.0.0.1', 0, 0, 0),
	(3, 1, 'Lina', 2, 1, 1, '127.0.0.1', 0, 0, 0),
	(4, 1, 'Lina', 2, 1, 1, '127.0.0.1', 0, 0, 0),
	(5, 1, 'Lina', 2, 1, 1, '127.0.0.1', 0, 0, 0),
	(6, 1, 'Lina', 2, 1, 1, '127.0.0.1', 0, 0, 0),
	(7, 1, 'Lina', 2, 1, 1, '127.0.0.1', 67254, 1360, 3),
	(8, 1, 'Lina', 2, 1, 1, '127.0.0.1', 42852, 0, 3),
	(9, 1, 'Lina', 2, 1, 1, '127.0.0.1', 0, 0, 0),
	(10, 1, 'Lina', 2, 1, 1, '127.0.0.1', 35376, 238, 3),
	(11, 1, 'Lina', 2, 1, 1, '127.0.0.1', 88853, 3335, 3),
	(12, 1, 'Lina', 2, 1, 1, '127.0.0.1', 62431, 322, 3),
	(13, 1, 'Lina', 2, 3, 1, '127.0.0.1', 113668, 117, 5),
	(14, 1, 'Lina', 2, 3, 1, '127.0.0.1', 0, 0, 0),
	(15, 1, 'Lina', 2, 3, 1, '127.0.0.1', 59548, 6795, 0),
	(16, 1, 'Lina', 2, 3, 1, '127.0.0.1', 0, 0, 0),
	(17, 1, 'Lina', 2, 3, 1, '127.0.0.1', 95399, 713, 4),
	(18, 1, 'Lina', 2, 3, 1, '127.0.0.1', 86962, 11204, 1),
	(19, 1, 'Lina', 2, 3, 1, '127.0.0.1', 61976, 2374, 0),
	(20, 1, 'Lina', 2, 3, 1, '127.0.0.1', 104710, 516, 4),
	(21, 1, 'Lina', 2, 3, 1, '127.0.0.1', 119860, 189, 4),
	(22, 1, 'Lina', 2, 3, 1, '127.0.0.1', 113569, 2701, 5),
	(23, 1, 'Lina', 2, 3, 1, '127.0.0.1', 0, 0, 0),
	(24, 1, 'Lina', 2, 3, 1, '127.0.0.1', 37246, 671, 0),
	(25, 1, 'Lina', 2, 3, 1, '127.0.0.1', 112766, 1525, 4),
	(26, 1, 'Lina', 2, 3, 1, '127.0.0.1', 100832, 2682, 4),
	(27, 1, 'Lina', 2, 3, 1, '127.0.0.1', 118284, 0, 4),
	(28, 1, 'Lina', 2, 1, 1, '127.0.0.1', 65393, 881, 2),
	(29, 1, 'Lina', 2, 1, 1, '127.0.0.1', 49515, 2632, 3),
	(30, 1, 'Lina', 2, 1, 1, '127.0.0.1', 47713, 352, 2),
	(31, 1, 'Lina', 2, 1, 1, '127.0.0.1', 57213, 924, 2),
	(32, 1, 'Lina', 2, 1, 1, '127.0.0.1', 57019, 1452, 3),
	(33, 1, 'Lina', 2, 1, 1, '127.0.0.1', 59742, 732, 2),
	(34, 1, 'Lina', 2, 1, 1, '127.0.0.1', 57083, 4054, 0),
	(35, 1, 'Lina', 2, 1, 1, '127.0.0.1', 73921, 1397, 2),
	(36, 1, 'Lina', 2, 1, 1, '127.0.0.1', 98179, 2435, 3),
	(37, 1, 'Lina', 2, 1, 1, '127.0.0.1', 65770, 173, 3),
	(38, 1, 'Lina', 2, 1, 1, '127.0.0.1', 1727, 4253, 0),
	(39, 1, 'Lina', 2, 1, 1, '127.0.0.1', 67342, 342, 3),
	(40, 1, 'Lina', 2, 3, 1, '127.0.0.1', 288222, 5108, 7),
	(41, 1, 'Lina', 2, 3, 1, '127.0.0.1', 92064, 3203, 4),
	(42, 1, 'Lina', 2, 3, 1, '127.0.0.1', 105266, 1990, 4),
	(43, 1, 'Lina', 2, 3, 1, '127.0.0.1', 104045, 410, 5),
	(44, 1, 'Lina', 2, 3, 1, '127.0.0.1', 101582, 4374, 5),
	(45, 1, 'Lina', 2, 3, 1, '127.0.0.1', 97220, 727, 5),
	(46, 1, 'Lina', 2, 3, 1, '127.0.0.1', 100026, 2956, 4),
	(47, 1, 'Lina', 2, 3, 1, '127.0.0.1', 88420, 1255, 4),
	(48, 1, 'Lina', 2, 3, 1, '127.0.0.1', 88911, 0, 4),
	(49, 1, 'Lina', 2, 3, 1, '127.0.0.1', 92491, 3074, 4),
	(50, 1, 'Lina', 2, 3, 1, '127.0.0.1', 108214, 817, 5),
	(51, 1, 'Lina', 2, 3, 1, '127.0.0.1', 63230, 1271, 5),
	(52, 1, 'Lina', 2, 3, 1, '127.0.0.1', 73616, 288, 4),
	(53, 1, 'Lina', 2, 3, 1, '127.0.0.1', 84922, 1559, 4),
	(54, 1, 'Lina', 2, 3, 1, '127.0.0.1', 77820, 332, 4),
	(55, 1, 'Lina', 2, 3, 1, '127.0.0.1', 150522, 7162, 4),
	(56, 1, 'Lina', 2, 3, 1, '127.0.0.1', 79726, 1629, 4),
	(57, 1, 'Lina', 2, 3, 1, '127.0.0.1', 90033, 1814, 4),
	(58, 1, 'Lina', 2, 3, 1, '127.0.0.1', 88783, 324, 5),
	(59, 1, 'Lina', 2, 1, 1, '127.0.0.1', 47952, 11, 3),
	(60, 1, 'Lina', 2, 1, 1, '127.0.0.1', 40369, 1501, 2),
	(61, 1, 'Lina', 2, 2, 1, '127.0.0.1', 48182, 0, 1),
	(62, 1, 'Lina', 2, 2, 1, '127.0.0.1', 28387, 898, 1);

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
