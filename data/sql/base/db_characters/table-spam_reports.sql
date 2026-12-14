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

-- Dumping structure for table acore_characters.spam_reports
DROP TABLE IF EXISTS `spam_reports`;
CREATE TABLE IF NOT EXISTS `spam_reports` (
  `ID` int unsigned NOT NULL AUTO_INCREMENT,
  `SpamType` tinyint unsigned NOT NULL COMMENT '0 = mail, 1 = chat, 2 = calendar',
  `SpammerGuid` int unsigned NOT NULL DEFAULT '0',
  `Unk1` int unsigned DEFAULT '0',
  `MailIdOrMessageType` int unsigned DEFAULT '0',
  `ChannelId` int unsigned DEFAULT NULL COMMENT 'Only used if SpamType = 1',
  `SecondsSinceMessage` int unsigned DEFAULT NULL COMMENT 'Only used if SpamType = 1',
  `Description` longtext CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci,
  `Time` int DEFAULT NULL COMMENT 'Time of report',
  PRIMARY KEY (`ID`) USING BTREE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Dumping data for table acore_characters.spam_reports: ~0 rows (approximately)
DELETE FROM `spam_reports`;

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
