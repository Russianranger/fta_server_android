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

-- Dumping structure for table acore_auth.updates
DROP TABLE IF EXISTS `updates`;
CREATE TABLE IF NOT EXISTS `updates` (
  `name` varchar(200) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL COMMENT 'filename with extension of the update.',
  `hash` char(40) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT '' COMMENT 'sha1 hash of the sql file.',
  `state` enum('RELEASED','CUSTOM','MODULE','ARCHIVED','PENDING') CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL DEFAULT 'RELEASED' COMMENT 'defines if an update is released or archived.',
  `timestamp` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT 'timestamp when the query was applied.',
  `speed` int unsigned NOT NULL DEFAULT '0' COMMENT 'time the query takes to apply in ms.',
  PRIMARY KEY (`name`) USING BTREE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='List of all applied updates in this database.';

-- Dumping data for table acore_auth.updates: ~11 rows (approximately)
DELETE FROM `updates`;
INSERT INTO `updates` (`name`, `hash`, `state`, `timestamp`, `speed`) VALUES
	('2023_04_24_00.sql', 'D164A70B22B2462464484614018C3218B3259AE4', 'ARCHIVED', '2024-01-20 21:23:45', 26),
	('2024_01_20_00.sql', '41678119235D993DEF719C168B20867F781A3A5F', 'RELEASED', '2024-01-20 21:23:45', 36),
	('2024_11_15_00.sql', '7F15CD3FF0C3D98918DA8860BC3CFB6B9D5146BB', 'RELEASED', '2024-12-18 04:51:20', 93),
	('2024_12_15_00.sql', '8CC811CF48ADF26D279E4A8F2D06AD94C11F43BE', 'RELEASED', '2024-12-18 04:55:57', 133),
	('2025_01_26_00.sql', 'CA6884F4BDBBC60C08CD52480FD4B3FAC945C3CF', 'RELEASED', '2025-07-19 16:16:14', 166),
	('2025_02_16_00.sql', 'D59DF568B412F0A17B0ACC5C350420B81C87AAB2', 'RELEASED', '2025-07-19 16:16:15', 148),
	('2025_02_16_01.sql', '6788795A29BFD097EE5D00E548EFF3831F9CFBCF', 'RELEASED', '2025-07-19 16:16:15', 103),
	('2025_07_03_00.sql', 'C28996618006B516134EC7FA4E1D58F2DF410548', 'RELEASED', '2025-07-19 16:16:15', 135),
	('2025_07_24_00.sql', 'FCC937F180EFFAA5B991D9B7CF9E2223B6C0C4D3', 'RELEASED', '2025-10-13 02:47:24', 39),
	('2026_05_01_00.sql', '66CFB76A3289DF9F2C10DAFEB39828665B075AB4', 'RELEASED', '2026-05-12 23:42:31', 318),
	('2026_05_03_00.sql', '3815EC8BE2EBA3E7E2D620B5D613B5E448DD017D', 'RELEASED', '2026-05-12 23:42:31', 60),
	('rev_1790446352_gm_level4_rbac_defaults_zz_custom.sql', '82F30994833BFA871C1369499988A93DD7D9693A', 'RELEASED', '2026-09-26 18:40:30', 66);

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
