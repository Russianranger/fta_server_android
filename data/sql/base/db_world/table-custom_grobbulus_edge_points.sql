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

-- Dumping structure for table acore_world.custom_grobbulus_edge_points
DROP TABLE IF EXISTS `custom_grobbulus_edge_points`;
CREATE TABLE IF NOT EXISTS `custom_grobbulus_edge_points` (
  `idx` int NOT NULL,
  `x` float NOT NULL,
  `y` float NOT NULL,
  `z` float NOT NULL,
  PRIMARY KEY (`idx`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- Dumping data for table acore_world.custom_grobbulus_edge_points: ~11 rows (approximately)
DELETE FROM `custom_grobbulus_edge_points`;
INSERT INTO `custom_grobbulus_edge_points` (`idx`, `x`, `y`, `z`) VALUES
	(0, 3243.85, -3326.88, 292.596),
	(1, 3243.02, -3300.85, 292.596),
	(2, 3242.03, -3260.99, 292.596),
	(3, 3269.49, -3264.29, 292.596),
	(4, 3299.03, -3264.5, 292.596),
	(5, 3326.74, -3272, 292.596),
	(6, 3328.02, -3295.99, 292.596),
	(7, 3328.23, -3327.6, 292.596),
	(8, 3306.4, -3356.82, 292.596),
	(9, 3281.41, -3354.98, 292.596),
	(10, 3251.9, -3349.36, 292.596);

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
