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

-- Dumping structure for table acore_characters.mail
DROP TABLE IF EXISTS `mail`;
CREATE TABLE IF NOT EXISTS `mail` (
  `id` int unsigned NOT NULL DEFAULT '0' COMMENT 'Identifier',
  `messageType` tinyint unsigned NOT NULL DEFAULT '0',
  `stationery` tinyint NOT NULL DEFAULT '41',
  `mailTemplateId` smallint unsigned NOT NULL DEFAULT '0',
  `sender` int unsigned NOT NULL DEFAULT '0' COMMENT 'Character Global Unique Identifier',
  `receiver` int unsigned NOT NULL DEFAULT '0' COMMENT 'Character Global Unique Identifier',
  `subject` longtext CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci,
  `body` longtext CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci,
  `has_items` tinyint unsigned NOT NULL DEFAULT '0',
  `expire_time` int unsigned NOT NULL DEFAULT '0',
  `deliver_time` int unsigned NOT NULL DEFAULT '0',
  `money` int unsigned NOT NULL DEFAULT '0',
  `cod` int unsigned NOT NULL DEFAULT '0',
  `checked` tinyint unsigned NOT NULL DEFAULT '0',
  PRIMARY KEY (`id`),
  KEY `idx_receiver` (`receiver`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='Mail System';

-- Dumping data for table acore_characters.mail: ~9 rows (approximately)
DELETE FROM `mail`;
INSERT INTO `mail` (`id`, `messageType`, `stationery`, `mailTemplateId`, `sender`, `receiver`, `subject`, `body`, `has_items`, `expire_time`, `deliver_time`, `money`, `cod`, `checked`) VALUES
	(10, 3, 41, 0, 34337, 2, 'Scroll of Naxxramas, the Eye of Eternity and the Obsidian Sanctum', 'Enclosed are 100 scrolls to share with characters on your account. Send them by mail, then use a scroll to advance their progression. Your character level will not change.', 0, 1793774252, 1791182252, 0, 0, 1),
	(11, 0, 41, 0, 2, 28, 'Scroll of Naxxramas, the Eye of Eternity and the Obsidian Sanctu', 'qweqew', 0, 1799054063, 1791278063, 0, 0, 17),
	(12, 3, 41, 0, 34337, 2, 'Scroll of Naxxramas, the Eye of Eternity and the Obsidian Sanctum', 'Enclosed are 100 scrolls to share with characters on your account. Send them by mail, then use a scroll to advance their progression. Your character level will not change.', 1, 1793870092, 1791278092, 0, 0, 1),
	(15, 3, 41, 0, 34337, 10, 'Scroll of Karazhan, Gruul\'s Lair and Magtheridon\'s Lair', 'Enclosed are 100 scrolls to share with characters on your account. Send them by mail, then use a scroll to advance their progression. Your character level will not change.', 0, 1793899822, 1791307822, 0, 0, 1),
	(16, 3, 41, 0, 34337, 43, 'Scroll of Naxxramas, the Eye of Eternity and the Obsidian Sanctum', 'Enclosed are 100 scrolls to share with characters on your account. Send them by mail, then use a scroll to advance their progression. Your character level will not change.', 1, 1793949224, 1791357224, 0, 0, 0),
	(17, 3, 41, 0, 34337, 28, 'Scroll of Naxxramas, the Eye of Eternity and the Obsidian Sanctum', 'Enclosed are 100 scrolls to share with characters on your account. Send them by mail, then use a scroll to advance their progression. Your character level will not change.', 1, 1793990977, 1791398977, 0, 0, 0),
	(18, 3, 41, 236, 28930, 43, '', '', 1, 1794163349, 1791571349, 0, 0, 16),
	(25, 3, 41, 0, 34337, 2, 'Recovered Item', 'We recovered a lost item in the twisting nether and noted that it was yours.$B$BPlease find said object enclosed.', 1, 1794457847, 1791865847, 0, 0, 1),
	(33, 3, 41, 0, 34337, 54, 'Scroll of Naxxramas, the Eye of Eternity and the Obsidian Sanctum', 'Enclosed are 100 scrolls to share with characters on your account. Send them by mail, then use a scroll to advance their progression. Your character level will not change.', 1, 1794951481, 1792359481, 0, 0, 0);

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
