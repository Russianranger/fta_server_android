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

-- Dumping structure for table acore_auth.account
DROP TABLE IF EXISTS `account`;
CREATE TABLE IF NOT EXISTS `account` (
  `id` int unsigned NOT NULL AUTO_INCREMENT COMMENT 'Identifier',
  `username` varchar(32) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT '',
  `salt` binary(32) NOT NULL,
  `verifier` binary(32) NOT NULL,
  `session_key` binary(40) DEFAULT NULL,
  `totp_secret` varbinary(128) DEFAULT NULL,
  `email` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT '',
  `reg_mail` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT '',
  `joindate` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `last_ip` varchar(15) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT '127.0.0.1',
  `last_attempt_ip` varchar(15) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT '127.0.0.1',
  `failed_logins` int unsigned NOT NULL DEFAULT '0',
  `locked` tinyint unsigned NOT NULL DEFAULT '0',
  `lock_country` varchar(2) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT '00',
  `last_login` timestamp NULL DEFAULT NULL,
  `online` int unsigned NOT NULL DEFAULT '0',
  `expansion` tinyint unsigned NOT NULL DEFAULT '2',
  `Flags` int unsigned NOT NULL DEFAULT '0',
  `mutetime` bigint NOT NULL DEFAULT '0',
  `mutereason` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT '',
  `muteby` varchar(50) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT '',
  `locale` tinyint unsigned NOT NULL DEFAULT '0',
  `os` varchar(3) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT '',
  `recruiter` int unsigned NOT NULL DEFAULT '0',
  `totaltime` int unsigned NOT NULL DEFAULT '0',
  PRIMARY KEY (`id`),
  UNIQUE KEY `idx_username` (`username`)
) ENGINE=InnoDB AUTO_INCREMENT=506 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='Account System';

-- Dumping data for table acore_auth.account: ~4 rows (approximately)
DELETE FROM `account`;
INSERT INTO `account` (`id`, `username`, `salt`, `verifier`, `session_key`, `totp_secret`, `email`, `reg_mail`, `joindate`, `last_ip`, `last_attempt_ip`, `failed_logins`, `locked`, `lock_country`, `last_login`, `online`, `expansion`, `Flags`, `mutetime`, `mutereason`, `muteby`, `locale`, `os`, `recruiter`, `totaltime`) VALUES
	(1, 'ADMIN', _binary 0x9c92ac96e2c350272e0b1d913432f69f3a83d995e1237e5ae0f929e74df99f84, _binary 0xa64a7c9a694276e8139bcc155634f4d5b262019bbaf2d241f4250ca22f65291f, _binary 0x837bf54990576c30818cc7c940ae20cd78f2636df016bf1c9962ea8f42019f3f31abe5e383dccbde, NULL, '', '', '2025-10-13 03:50:29', '127.0.0.1', '127.0.0.1', 0, 0, '00', '2026-10-20 14:25:21', 0, 2, 1, 0, '', '', 0, 'Win', 0, 5655009),
	(2, 'AHBOT', _binary 0x8a488709949a4e6b3b7d37cc556ff77c4cd0d7e6627516f23b7661b473384f2d, _binary 0x71c77d81d2508a791138420b9ddada539f5e3eaee151d9e027a84aa37b8e5f5f, _binary 0x1d2830b36d8653923631e12f46aaf421a10288987b0dcaff86f366d404f22a9a13b2b62f5eea4b35, NULL, '', '', '2025-11-05 16:51:01', '127.0.0.1', '127.0.0.1', 0, 0, '00', '2025-11-05 17:06:43', 0, 2, 1, 0, '', '', 0, 'Win', 0, 0),
	(3, 'BILLY', _binary 0xa7ec5f28fa89fe21d2790d624ae2edfcdf8e1ff458360e6794102dfb4a4c578e, _binary 0xe919808e6f56a11215395af792413c956d322492b80f2df71edc17ec84aa7433, _binary 0x83a2efdc00f1cecb6778e8ec306b4deaa1efcc400c0544ffae9012d5a759aec9faa9d81bf0f98d1c, NULL, '', '', '2026-07-28 05:42:53', '127.0.0.1', '127.0.0.1', 0, 0, '00', '2026-10-14 20:17:19', 0, 2, 0, 0, '', '', 0, 'Win', 0, 21623),
	(4, 'BILLY2', _binary 0x812a885db10755f83b17033e51e89d43e6f1af36d1f428d44c83a6d96155f12c, _binary 0x38ad9852df6446aff172a1a782e3cfa88e97a3ba406a9a11744de40ee0e3842b, _binary 0x93ab2c4e4d4651b568227108b65e76b1506697941038d48acb4973f87be4d930a44457423550da12, NULL, '', '', '2026-08-02 00:01:38', '127.0.0.1', '127.0.0.1', 0, 0, '00', '2026-08-02 06:19:06', 0, 2, 0, 0, '', '', 0, 'Win', 0, 3061);

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
