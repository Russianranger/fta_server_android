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

-- Dumping structure for table acore_characters.log_money
DROP TABLE IF EXISTS `log_money`;
CREATE TABLE IF NOT EXISTS `log_money` (
  `sender_acc` int unsigned NOT NULL,
  `sender_guid` int unsigned NOT NULL,
  `sender_name` text CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL,
  `sender_ip` text CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL,
  `receiver_acc` int unsigned NOT NULL,
  `receiver_name` text CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL,
  `money` bigint unsigned NOT NULL,
  `topic` text CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL,
  `date` datetime NOT NULL,
  `type` tinyint NOT NULL COMMENT '1=COD,2=AH,3=GB DEPOSIT,4=GB WITHDRAW,5=MAIL,6=TRADE'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Dumping data for table acore_characters.log_money: ~89 rows (approximately)
DELETE FROM `log_money`;
INSERT INTO `log_money` (`sender_acc`, `sender_guid`, `sender_name`, `sender_ip`, `receiver_acc`, `receiver_name`, `money`, `topic`, `date`, `type`) VALUES
	(2, 5, 'Ahbot', '', 1, 'Lina', 14000000, 'profit: 1051g, bidder: Ahbot 60 lvl (guid: 5), seller: Lina 66 lvl (guid: 2), item 17011 (20)', '2026-04-01 13:47:37', 2),
	(2, 5, 'Ahbot', '', 1, 'Lina', 14000000, 'profit: 1051g, bidder: Ahbot 60 lvl (guid: 5), seller: Lina 66 lvl (guid: 2), item 17011 (20)', '2026-04-01 13:47:37', 2),
	(2, 5, 'Ahbot', '', 1, 'Lina', 5100000, 'profit: 383g, bidder: Ahbot 60 lvl (guid: 5), seller: Lina 66 lvl (guid: 2), item 17010 (10)', '2026-04-01 13:47:37', 2),
	(2, 5, 'Ahbot', '', 1, 'Lina', 22000000, 'profit: 1650g, bidder: Ahbot 60 lvl (guid: 5), seller: Lina 66 lvl (guid: 2), item 20725 (200)', '2026-04-01 13:47:37', 2),
	(2, 5, 'Ahbot', '', 1, 'Lina', 5100000, 'profit: 383g, bidder: Ahbot 60 lvl (guid: 5), seller: Lina 66 lvl (guid: 2), item 17010 (10)', '2026-04-01 13:47:37', 2),
	(2, 5, 'Ahbot', '', 1, 'Lina', 5100000, 'profit: 383g, bidder: Ahbot 60 lvl (guid: 5), seller: Lina 66 lvl (guid: 2), item 17010 (10)', '2026-04-01 13:47:37', 2),
	(2, 5, 'Ahbot', '', 1, 'Lina', 5100000, 'profit: 383g, bidder: Ahbot 60 lvl (guid: 5), seller: Lina 66 lvl (guid: 2), item 17010 (10)', '2026-04-01 13:47:37', 2),
	(2, 5, 'Ahbot', '', 1, 'Lina', 5100000, 'profit: 383g, bidder: Ahbot 60 lvl (guid: 5), seller: Lina 66 lvl (guid: 2), item 17010 (10)', '2026-04-01 13:47:37', 2),
	(2, 5, 'Ahbot', '', 1, 'Lina', 5100000, 'profit: 383g, bidder: Ahbot 60 lvl (guid: 5), seller: Lina 66 lvl (guid: 2), item 17010 (10)', '2026-04-01 13:47:37', 2),
	(2, 5, 'Ahbot', '', 1, 'Lina', 5100000, 'profit: 383g, bidder: Ahbot 60 lvl (guid: 5), seller: Lina 66 lvl (guid: 2), item 17010 (10)', '2026-04-01 13:47:37', 2),
	(2, 5, 'Ahbot', '', 1, 'Lina', 14000000, 'profit: 1051g, bidder: Ahbot 60 lvl (guid: 5), seller: Lina 66 lvl (guid: 2), item 17011 (20)', '2026-04-01 13:47:37', 2),
	(2, 5, 'Ahbot', '', 1, 'Lina', 5100000, 'profit: 383g, bidder: Ahbot 60 lvl (guid: 5), seller: Lina 66 lvl (guid: 2), item 17010 (10)', '2026-04-01 13:47:37', 2),
	(2, 5, 'Ahbot', '', 1, 'Lina', 5100000, 'profit: 383g, bidder: Ahbot 60 lvl (guid: 5), seller: Lina 66 lvl (guid: 2), item 17010 (10)', '2026-04-01 13:47:37', 2),
	(2, 5, 'Ahbot', '', 1, 'Lina', 5100000, 'profit: 383g, bidder: Ahbot 60 lvl (guid: 5), seller: Lina 66 lvl (guid: 2), item 17010 (10)', '2026-04-01 13:47:37', 2),
	(2, 5, 'Ahbot', '', 1, 'Lina', 5100000, 'profit: 383g, bidder: Ahbot 60 lvl (guid: 5), seller: Lina 66 lvl (guid: 2), item 17010 (10)', '2026-04-01 13:47:37', 2),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 6938620, 'profit: 589g, bidder: Lina 66 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 23448 (19)', '2026-04-09 01:17:15', 2),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 10266827, 'profit: 770g, bidder: Lina 67 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 13512 (0)', '2026-04-18 22:44:57', 2),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 9466868, 'profit: 710g, bidder: Lina 67 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 13512 (0)', '2026-04-18 22:45:01', 2),
	(2, 5, 'Ahbot', '', 1, 'Lina', 10080000, 'profit: 856g, bidder: Ahbot 60 lvl (guid: 5), seller: Lina 68 lvl (guid: 2), item 20725 (84)', '2026-04-22 23:33:30', 2),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 5047049, 'profit: 429g, bidder: Lina 68 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 23620 (0)', '2026-04-25 15:13:30', 2),
	(2, 5, 'Ahbot', '', 1, 'Lina', 30400000, 'profit: 2644g, bidder: Ahbot 60 lvl (guid: 5), seller: Lina 68 lvl (guid: 2), item 12360 (80)', '2026-04-26 12:53:25', 2),
	(2, 5, 'Ahbot', '', 1, 'Lina', 5400000, 'profit: 549g, bidder: Ahbot 60 lvl (guid: 5), seller: Lina 68 lvl (guid: 2), item 18562 (6)', '2026-04-26 12:53:25', 2),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 9374995, 'profit: 796g, bidder: Lina 68 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 22450 (0)', '2026-04-27 02:22:11', 2),
	(2, 5, 'Ahbot', '', 1, 'Lina', 11000000, 'profit: 935g, bidder: Ahbot 60 lvl (guid: 5), seller: Lina 68 lvl (guid: 2), item 20725 (100)', '2026-04-27 08:39:40', 2),
	(2, 5, 'Ahbot', '', 1, 'Lina', 6500000, 'profit: 555g, bidder: Ahbot 60 lvl (guid: 5), seller: Lina 70 lvl (guid: 2), item 7078 (50)', '2026-05-05 02:33:04', 2),
	(2, 5, 'Ahbot', '', 1, 'Lina', 11196000, 'profit: 951g, bidder: Ahbot 60 lvl (guid: 5), seller: Lina 70 lvl (guid: 2), item 20725 (90)', '2026-05-05 02:33:04', 2),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 6063067, 'profit: 515g, bidder: Lina 70 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 31890 (1)', '2026-05-06 11:03:28', 2),
	(2, 5, 'Ahbot', '', 1, 'Lina', 7050000, 'profit: 599g, bidder: Ahbot 60 lvl (guid: 5), seller: Lina 70 lvl (guid: 2), item 20725 (47)', '2026-05-07 07:10:17', 2),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 5086610, 'profit: 458g, bidder: Lina 70 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 23636 (0)', '2026-05-10 01:38:08', 2),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 5712935, 'profit: 514g, bidder: Lina 70 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 23571 (0)', '2026-05-11 19:34:57', 2),
	(1, 2, 'Lina', '127.0.0.1', 1, 'Fat Kids Lag IRL', 740966, '(guild members: 1, new amount: 1083521, leader guid low: 2, sender level: 70)', '2026-05-12 01:12:51', 3),
	(1, 2, 'Lina', '127.0.0.1', 1, 'Fat Kids Lag IRL', 748876, '(guild members: 1, new amount: 1865196, leader guid low: 2, sender level: 70)', '2026-05-12 12:23:57', 3),
	(2, 5, 'Ahbot', '', 1, 'Lina', 9880000, 'profit: 889g, bidder: Ahbot 60 lvl (guid: 5), seller: Lina 70 lvl (guid: 2), item 17010 (19)', '2026-05-12 20:11:08', 2),
	(2, 5, 'Ahbot', '', 1, 'Lina', 7480000, 'profit: 673g, bidder: Ahbot 60 lvl (guid: 5), seller: Lina 70 lvl (guid: 2), item 17011 (11)', '2026-05-12 20:11:08', 2),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 19914786, 'profit: 1793g, bidder: Lina 70 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 23571 (18)', '2026-05-14 11:23:41', 2),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 5273723, 'profit: 475g, bidder: Lina 70 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 24272 (20)', '2026-05-15 01:38:46', 2),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 5312687, 'profit: 478g, bidder: Lina 70 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 24272 (20)', '2026-05-15 01:38:53', 2),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 20493357, 'profit: 1845g, bidder: Lina 70 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 23571 (19)', '2026-05-15 01:45:56', 2),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 5898635, 'profit: 531g, bidder: Lina 70 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 24271 (19)', '2026-05-15 02:51:11', 2),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 6030142, 'profit: 543g, bidder: Lina 70 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 24271 (19)', '2026-05-19 01:21:47', 2),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 5372331, 'profit: 483g, bidder: Lina 70 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 24271 (19)', '2026-05-19 01:21:50', 2),
	(2, 5, 'Ahbot', '', 1, 'Lina', 24900000, 'profit: 2241g, bidder: Ahbot 60 lvl (guid: 5), seller: Lina 70 lvl (guid: 2), item 20725 (83)', '2026-05-19 02:12:05', 2),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 5096074, 'profit: 458g, bidder: Lina 70 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 24303 (1)', '2026-05-19 03:27:30', 2),
	(2, 5, 'Ahbot', '', 1, 'Lina', 7820000, 'profit: 703g, bidder: Ahbot 60 lvl (guid: 5), seller: Lina 70 lvl (guid: 2), item 22450 (23)', '2026-05-20 15:16:28', 2),
	(2, 5, 'Ahbot', '', 1, 'Lina', 17500000, 'profit: 1579g, bidder: Ahbot 60 lvl (guid: 5), seller: Lina 70 lvl (guid: 2), item 12360 (50)', '2026-05-20 15:21:28', 2),
	(1, 2, 'Lina', '127.0.0.1', 1, 'Fat Kids Lag IRL', 746764, '(guild members: 1, new amount: 3021172, leader guid low: 2, sender level: 70)', '2026-05-20 15:24:57', 3),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 5908935, 'profit: 532g, bidder: Lina 70 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 24271 (19)', '2026-05-21 08:27:11', 2),
	(1, 2, 'Lina', '127.0.0.1', 1, 'Fat Kids Lag IRL', 238198, '(guild members: 1, new amount: 3469318, leader guid low: 2, sender level: 70)', '2026-05-23 01:28:17', 3),
	(1, 2, 'Lina', '127.0.0.1', 1, 'Fat Kids Lag IRL', 178375, '(guild members: 1, new amount: 3677981, leader guid low: 2, sender level: 70)', '2026-05-23 01:34:35', 3),
	(1, 2, 'Lina', '127.0.0.1', 1, 'Fat Kids Lag IRL', 181213, '(guild members: 1, new amount: 3866437, leader guid low: 2, sender level: 70)', '2026-05-23 01:42:11', 3),
	(2, 5, 'Ahbot', '', 1, 'Lina', 9300000, 'profit: 837g, bidder: Ahbot 60 lvl (guid: 5), seller: Lina 70 lvl (guid: 2), item 20725 (31)', '2026-05-23 01:50:57', 2),
	(1, 2, 'Lina', '127.0.0.1', 1, 'Fat Kids Lag IRL', 763200, '(guild members: 1, new amount: 4630166, leader guid low: 2, sender level: 70)', '2026-05-23 09:12:19', 3),
	(1, 2, 'Lina', '127.0.0.1', 1, 'Fat Kids Lag IRL', 762316, '(guild members: 1, new amount: 5449870, leader guid low: 2, sender level: 70)', '2026-05-26 16:25:06', 3),
	(1, 2, 'Lina', '127.0.0.1', 1, 'Fat Kids Lag IRL', 716044, '(guild members: 1, new amount: 6172514, leader guid low: 2, sender level: 70)', '2026-05-26 17:17:05', 3),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 6837438, 'profit: 618g, bidder: Lina 70 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 25867 (19)', '2026-05-28 00:50:07', 2),
	(2, 5, 'Ahbot', '', 1, 'Lina', 7699998, 'profit: 695g, bidder: Ahbot 60 lvl (guid: 5), seller: Lina 70 lvl (guid: 2), item 30183 (6)', '2026-06-03 22:17:52', 2),
	(2, 5, 'Ahbot', '', 1, 'Lina', 16500000, 'profit: 1485g, bidder: Ahbot 60 lvl (guid: 5), seller: Lina 70 lvl (guid: 2), item 20725 (55)', '2026-06-03 22:17:52', 2),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 5179458, 'profit: 468g, bidder: Lina 70 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 23439 (0)', '2026-06-06 05:07:05', 2),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 6385627, 'profit: 577g, bidder: Lina 70 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 23439 (19)', '2026-06-11 00:49:22', 2),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 6641364, 'profit: 600g, bidder: Lina 70 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 23439 (20)', '2026-06-11 00:49:25', 2),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 22480691, 'profit: 2027g, bidder: Lina 70 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 32217 (15)', '2026-06-14 23:55:24', 2),
	(0, 1, 'Fat Kids Lag IRL', '127.0.0.1', 1, 'Lina', 4770000, '(guild, members: 1, new amount: 8237, leader guid low: 2, withdrawer level: 70)', '2026-06-15 00:25:06', 4),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 5051780, 'profit: 455g, bidder: Lina 70 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 32193 (3)', '2026-06-18 09:35:49', 2),
	(2, 5, 'Ahbot', '', 1, 'Lina', 12100000, 'profit: 1092g, bidder: Ahbot 60 lvl (guid: 5), seller: Lina 70 lvl (guid: 2), item 30183 (10)', '2026-06-18 21:50:42', 2),
	(2, 5, 'Ahbot', '', 1, 'Lina', 30250000, 'profit: 2731g, bidder: Ahbot 60 lvl (guid: 5), seller: Lina 70 lvl (guid: 2), item 30183 (25)', '2026-06-18 22:28:45', 2),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 28232848, 'profit: 2546g, bidder: Lina 70 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 32217 (20)', '2026-06-20 20:03:49', 2),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 8757726, 'profit: 789g, bidder: Lina 70 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 32214 (4)', '2026-06-20 20:04:09', 2),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 5069885, 'profit: 457g, bidder: Lina 70 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 32193 (3)', '2026-06-24 22:02:09', 2),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 10951828, 'profit: 987g, bidder: Lina 70 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 32210 (6)', '2026-06-24 22:02:44', 2),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 8671192, 'profit: 782g, bidder: Lina 70 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 32208 (7)', '2026-06-24 22:03:07', 2),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 6267934, 'profit: 565g, bidder: Lina 70 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 32204 (4)', '2026-06-24 22:03:25', 2),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 8462645, 'profit: 763g, bidder: Lina 70 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 32200 (6)', '2026-06-24 22:04:32', 2),
	(2, 5, 'Ahbot', '', 1, 'Lina', 34000000, 'profit: 3060g, bidder: Ahbot 60 lvl (guid: 5), seller: Lina 70 lvl (guid: 2), item 22450 (100)', '2026-06-24 22:35:13', 2),
	(2, 5, 'Ahbot', '', 1, 'Lina', 5600000, 'profit: 504g, bidder: Ahbot 60 lvl (guid: 5), seller: Lina 70 lvl (guid: 2), item 20725 (20)', '2026-06-24 22:35:13', 2),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 5328827, 'profit: 479g, bidder: Lina 70 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 24271 (17)', '2026-06-25 22:25:50', 2),
	(2, 5, 'Ahbot', '', 1, 'Lina', 6000000, 'profit: 547g, bidder: Ahbot 60 lvl (guid: 5), seller: Lina 70 lvl (guid: 2), item 22682 (20)', '2026-06-28 19:59:09', 2),
	(2, 5, 'Ahbot', '', 1, 'Lina', 6000000, 'profit: 547g, bidder: Ahbot 60 lvl (guid: 5), seller: Lina 70 lvl (guid: 2), item 22682 (20)', '2026-06-28 19:59:09', 2),
	(2, 5, 'Ahbot', '', 1, 'Lina', 190000000, 'profit: 17136g, bidder: Ahbot 60 lvl (guid: 5), seller: Lina 70 lvl (guid: 2), item 32428 (100)', '2026-06-28 19:59:09', 2),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 17888765, 'profit: 1612g, bidder: Lina 70 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 37503 (10)', '2026-06-29 10:11:15', 2),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 6676695, 'profit: 601g, bidder: Lina 70 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 35128 (9)', '2026-06-29 13:35:48', 2),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 9920243, 'profit: 893g, bidder: Lina 70 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 35128 (14)', '2026-06-29 13:35:51', 2),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 10000153, 'profit: 900g, bidder: Lina 70 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 35128 (14)', '2026-06-29 13:35:57', 2),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 14977479, 'profit: 1350g, bidder: Lina 70 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 32197 (9)', '2026-06-29 13:47:20', 2),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 12874453, 'profit: 1161g, bidder: Lina 70 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 32193 (8)', '2026-06-29 13:47:28', 2),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 22067747, 'profit: 1989g, bidder: Lina 70 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 32196 (12)', '2026-06-29 13:47:41', 2),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 13621444, 'profit: 1229g, bidder: Lina 70 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 32207 (11)', '2026-06-29 13:47:50', 2),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 26753505, 'profit: 2412g, bidder: Lina 70 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 32210 (15)', '2026-06-29 13:47:56', 2),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 8602797, 'profit: 775g, bidder: Lina 70 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 37503 (5)', '2026-06-29 13:48:16', 2),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 11202955, 'profit: 1010g, bidder: Lina 70 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 32211 (8)', '2026-06-29 13:48:26', 2),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 13133569, 'profit: 1184g, bidder: Lina 70 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 32213 (8)', '2026-06-29 13:48:40', 2),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 18029756, 'profit: 1626g, bidder: Lina 70 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 32218 (12)', '2026-06-30 02:58:55', 2),
	(2, 5, 'Ahbot', '', 1, 'Lina', 6600000, 'profit: 594g, bidder: Ahbot 60 lvl (guid: 5), seller: Lina 70 lvl (guid: 2), item 32753 (1)', '2026-06-30 03:17:09', 2),
	(2, 5, 'Ahbot', '', 1, 'Lina', 18800000, 'profit: 1695g, bidder: Ahbot 60 lvl (guid: 5), seller: Lina 70 lvl (guid: 2), item 32428 (10)', '2026-06-30 09:36:09', 2),
	(2, 5, 'Ahbot', '', 1, 'Lina', 11800000, 'profit: 1065g, bidder: Ahbot 60 lvl (guid: 5), seller: Lina 70 lvl (guid: 2), item 30183 (10)', '2026-06-30 09:36:09', 2),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 17789623, 'profit: 1604g, bidder: Lina 70 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 37503 (10)', '2026-07-03 13:33:35', 2),
	(1, 2, 'Lina', '127.0.0.1', 1, 'Fat Kids Lag IRL', 723225, '(guild members: 1, new amount: 748493, leader guid low: 2, sender level: 70)', '2026-07-03 13:49:57', 3),
	(1, 2, 'Lina', '127.0.0.1', 1, 'Fat Kids Lag IRL', 762662, '(guild members: 1, new amount: 1511155, leader guid low: 2, sender level: 70)', '2026-07-03 13:50:12', 3),
	(1, 2, 'Lina', '127.0.0.1', 1, 'Fat Kids Lag IRL', 767040, '(guild members: 1, new amount: 2278195, leader guid low: 2, sender level: 70)', '2026-07-03 13:50:28', 3),
	(1, 2, 'Lina', '127.0.0.1', 1, 'Fat Kids Lag IRL', 761356, '(guild members: 1, new amount: 3039551, leader guid low: 2, sender level: 70)', '2026-07-03 13:50:47', 3),
	(1, 2, 'Lina', '127.0.0.1', 1, 'Fat Kids Lag IRL', 785356, '(guild members: 1, new amount: 3824907, leader guid low: 2, sender level: 70)', '2026-07-03 14:01:45', 3),
	(1, 2, 'Lina', '127.0.0.1', 1, 'Fat Kids Lag IRL', 375000, '(guild members: 1, new amount: 4199907, leader guid low: 2, sender level: 70)', '2026-07-03 14:18:04', 3),
	(1, 2, 'Lina', '127.0.0.1', 1, 'Fat Kids Lag IRL', 375000, '(guild members: 1, new amount: 4383375, leader guid low: 2, sender level: 70)', '2026-07-09 22:19:46', 3),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 27453653, 'profit: 2475g, bidder: Lina 70 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 37503 (15)', '2026-07-09 23:46:31', 2),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 17356665, 'profit: 1565g, bidder: Lina 70 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 32211 (12)', '2026-07-09 23:46:42', 2),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 13634576, 'profit: 1229g, bidder: Lina 70 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 32213 (8)', '2026-07-09 23:46:53', 2),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 13861657, 'profit: 1250g, bidder: Lina 70 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 32217 (9)', '2026-07-09 23:48:47', 2),
	(0, 1, 'Fat Kids Lag IRL', '127.0.0.1', 1, 'Lina', 100740, '(guild, members: 1, new amount: 4015954, leader guid low: 2, withdrawer level: 70)', '2026-07-10 00:13:34', 4),
	(2, 5, 'Ahbot', '', 1, 'Lina', 6760000, 'profit: 608g, bidder: Ahbot 60 lvl (guid: 5), seller: Lina 70 lvl (guid: 2), item 32753 (1)', '2026-07-10 00:27:59', 2),
	(1, 2, 'Lina', '127.0.0.1', 1, 'Fat Kids Lag IRL', 776716, '(guild members: 1, new amount: 4792103, leader guid low: 2, sender level: 70)', '2026-07-14 00:39:17', 3),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 6925710, 'profit: 624g, bidder: Lina 70 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 32194 (4)', '2026-07-14 02:05:58', 2),
	(2, 5, 'Ahbot', '', 1, 'Lina', 12100000, 'profit: 1091g, bidder: Ahbot 60 lvl (guid: 5), seller: Lina 70 lvl (guid: 2), item 34664 (5)', '2026-08-05 10:52:58', 2),
	(2, 5, 'Ahbot', '', 1, 'Lina', 76400000, 'profit: 6890g, bidder: Ahbot 60 lvl (guid: 5), seller: Lina 70 lvl (guid: 2), item 32428 (40)', '2026-08-05 10:52:58', 2),
	(2, 5, 'Ahbot', '', 1, 'Lina', 19680000, 'profit: 1784g, bidder: Ahbot 60 lvl (guid: 5), seller: Lina 70 lvl (guid: 2), item 32213 (12)', '2026-08-05 18:24:50', 2),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 11352675, 'profit: 1023g, bidder: Lina 70 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 32196 (6)', '2026-08-15 17:39:19', 2),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 12862803, 'profit: 1160g, bidder: Lina 70 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 32193 (8)', '2026-08-15 17:39:26', 2),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 8711068, 'profit: 785g, bidder: Lina 70 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 32194 (5)', '2026-08-15 17:39:33', 2),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 11431907, 'profit: 1031g, bidder: Lina 70 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 32205 (8)', '2026-08-15 17:39:45', 2),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 5489509, 'profit: 494g, bidder: Lina 70 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 32213 (3)', '2026-08-15 17:58:48', 2),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 5494955, 'profit: 495g, bidder: Lina 70 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 32213 (3)', '2026-08-15 17:58:51', 2),
	(1, 2, 'Lina', '127.0.0.1', 2, 'Ahbot', 6770622, 'profit: 610g, bidder: Lina 70 lvl (guid: 2), seller: Ahbot 60 lvl (guid: 5), item 32213 (4)', '2026-08-15 17:58:53', 2),
	(2, 5, 'Ahbot', '', 1, 'Lina', 6000000, 'profit: 540g, bidder: Ahbot 60 lvl (guid: 5), seller: Lina 70 lvl (guid: 2), item 32753 (1)', '2026-09-19 06:03:45', 2),
	(2, 5, 'Ahbot', '', 1, 'Lina', 6000000, 'profit: 540g, bidder: Ahbot 60 lvl (guid: 5), seller: Lina 70 lvl (guid: 2), item 32753 (1)', '2026-09-19 06:03:45', 2);

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
