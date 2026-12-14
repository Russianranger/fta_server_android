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

-- Dumping structure for table acore_characters.mod_npcbot_paperdoll_consumable
DROP TABLE IF EXISTS `mod_npcbot_paperdoll_consumable`;
CREATE TABLE IF NOT EXISTS `mod_npcbot_paperdoll_consumable` (
  `id` bigint unsigned NOT NULL AUTO_INCREMENT,
  `owner_guid` int unsigned NOT NULL,
  `owner_account` int unsigned NOT NULL DEFAULT '0',
  `item_entry` int unsigned NOT NULL,
  `item_count` int unsigned NOT NULL DEFAULT '0',
  `created_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_owner_item` (`owner_guid`,`item_entry`),
  KEY `idx_owner_guid` (`owner_guid`)
) ENGINE=InnoDB AUTO_INCREMENT=168 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- Dumping data for table acore_characters.mod_npcbot_paperdoll_consumable: ~36 rows (approximately)
DELETE FROM `mod_npcbot_paperdoll_consumable`;
INSERT INTO `mod_npcbot_paperdoll_consumable` (`id`, `owner_guid`, `owner_account`, `item_entry`, `item_count`, `created_at`, `updated_at`) VALUES
	(5, 2, 1, 27501, 10, '2026-04-09 06:55:07', '2026-06-26 03:59:48'),
	(10, 2, 1, 27499, 19, '2026-04-09 06:55:26', '2026-06-26 04:00:13'),
	(13, 2, 1, 33458, 7, '2026-04-09 06:55:41', '2026-06-26 03:59:54'),
	(26, 2, 1, 33825, 41, '2026-04-19 04:49:10', '2026-05-05 07:53:54'),
	(27, 2, 1, 33460, 5, '2026-04-24 08:20:59', '2026-06-13 18:33:24'),
	(31, 2, 1, 10306, 1, '2026-04-26 07:58:59', '2026-04-26 07:58:59'),
	(32, 2, 1, 10305, 1, '2026-04-26 07:59:03', '2026-04-26 07:59:03'),
	(33, 2, 1, 13512, 5, '2026-04-26 08:07:27', '2026-06-10 12:00:38'),
	(36, 2, 1, 13510, 2, '2026-04-27 02:37:57', '2026-04-30 09:40:56'),
	(40, 2, 1, 45621, 1, '2026-04-30 09:39:33', '2026-08-19 04:57:53'),
	(44, 2, 1, 31673, 1, '2026-05-01 03:53:40', '2026-05-29 06:03:12'),
	(47, 2, 1, 33459, 10, '2026-05-05 16:31:35', '2026-06-18 03:37:40'),
	(48, 2, 1, 33461, 11, '2026-05-05 16:31:38', '2026-06-26 04:00:06'),
	(50, 2, 1, 27498, 12, '2026-05-05 16:31:45', '2026-06-26 04:00:09'),
	(52, 2, 1, 27502, 11, '2026-05-05 16:31:53', '2026-06-26 04:00:02'),
	(57, 2, 1, 27500, 16, '2026-05-08 11:54:58', '2026-06-20 05:03:48'),
	(94, 2, 1, 25539, 1, '2026-05-12 17:26:45', '2026-05-12 17:26:45'),
	(95, 2, 1, 28112, 17, '2026-05-12 17:26:54', '2026-05-12 17:26:54'),
	(112, 2, 1, 27666, 11, '2026-05-29 05:22:43', '2026-05-29 05:22:43'),
	(113, 2, 1, 27667, 9, '2026-05-29 05:22:48', '2026-05-29 05:22:48'),
	(118, 2, 1, 27657, 9, '2026-05-29 06:01:59', '2026-05-29 06:02:01'),
	(122, 2, 1, 22840, 1, '2026-06-05 15:28:31', '2026-06-05 15:28:31'),
	(123, 2, 1, 32901, 14, '2026-06-09 08:21:06', '2026-06-09 08:21:06'),
	(125, 2, 1, 30358, 20, '2026-06-09 08:21:47', '2026-06-09 08:21:47'),
	(126, 2, 1, 30357, 20, '2026-06-09 08:21:52', '2026-06-09 08:21:52'),
	(128, 2, 1, 30361, 20, '2026-06-09 08:22:02', '2026-06-09 08:22:02'),
	(129, 2, 1, 10307, 1, '2026-06-13 18:33:16', '2026-06-13 18:33:16'),
	(133, 2, 1, 33462, 3, '2026-06-13 18:33:26', '2026-06-20 05:03:37'),
	(134, 2, 1, 10309, 1, '2026-06-13 18:33:29', '2026-06-13 18:33:29'),
	(135, 2, 1, 27503, 18, '2026-06-13 18:33:32', '2026-06-26 03:59:59'),
	(154, 2, 1, 33457, 76, '2026-06-26 03:59:51', '2026-06-26 03:59:51'),
	(156, 2, 1, 4419, 1, '2026-06-26 03:59:57', '2026-06-26 03:59:57'),
	(162, 2, 1, 22824, 38, '2026-06-28 08:15:02', '2026-06-28 08:15:02'),
	(163, 2, 1, 21217, 43, '2026-07-04 06:30:27', '2026-07-04 06:30:27'),
	(166, 2, 1, 33004, 120, '2026-07-15 10:21:42', '2026-07-15 10:21:42'),
	(167, 2, 1, 3726, 110, '2026-08-19 04:58:18', '2026-08-19 04:58:18');

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
