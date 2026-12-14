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

-- Dumping structure for table acore_world.creaturedisplayinfo_dbc
DROP TABLE IF EXISTS `creaturedisplayinfo_dbc`;
CREATE TABLE IF NOT EXISTS `creaturedisplayinfo_dbc` (
  `ID` int NOT NULL DEFAULT '0',
  `ModelID` int NOT NULL DEFAULT '0',
  `SoundID` int NOT NULL DEFAULT '0',
  `ExtendedDisplayInfoID` int NOT NULL DEFAULT '0',
  `CreatureModelScale` float NOT NULL DEFAULT '0',
  `CreatureModelAlpha` int NOT NULL DEFAULT '0',
  `TextureVariation_1` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `TextureVariation_2` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `TextureVariation_3` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `PortraitTextureName` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `BloodLevel` int NOT NULL DEFAULT '0',
  `BloodID` int NOT NULL DEFAULT '0',
  `NPCSoundID` int NOT NULL DEFAULT '0',
  `ParticleColorID` int NOT NULL DEFAULT '0',
  `CreatureGeosetData` int NOT NULL DEFAULT '0',
  `ObjectEffectPackageID` int NOT NULL DEFAULT '0',
  PRIMARY KEY (`ID`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Dumping data for table acore_world.creaturedisplayinfo_dbc: ~42 rows (approximately)
DELETE FROM `creaturedisplayinfo_dbc`;
INSERT INTO `creaturedisplayinfo_dbc` (`ID`, `ModelID`, `SoundID`, `ExtendedDisplayInfoID`, `CreatureModelScale`, `CreatureModelAlpha`, `TextureVariation_1`, `TextureVariation_2`, `TextureVariation_3`, `PortraitTextureName`, `BloodLevel`, `BloodID`, `NPCSoundID`, `ParticleColorID`, `CreatureGeosetData`, `ObjectEffectPackageID`) VALUES
	(972800, 972800, 0, 0, 1, 255, '', '', '', '', 0, 0, 0, 0, 0, 0),
	(972801, 972801, 0, 0, 1, 255, '', '', '', '', 0, 0, 0, 0, 0, 0),
	(972802, 972802, 0, 0, 1, 255, '', '', '', '', 0, 0, 0, 0, 0, 0),
	(972803, 972803, 0, 0, 1, 255, '', '', '', '', 0, 0, 0, 0, 0, 0),
	(972804, 972804, 0, 0, 1, 255, '', '', '', '', 0, 0, 0, 0, 0, 0),
	(972805, 972805, 0, 0, 1, 255, '', '', '', '', 0, 0, 0, 0, 0, 0),
	(972806, 972806, 0, 0, 1, 255, '', '', '', '', 0, 0, 0, 0, 0, 0),
	(972807, 972807, 0, 0, 1, 255, '', '', '', '', 0, 0, 0, 0, 0, 0),
	(972808, 972808, 0, 0, 1, 255, '', '', '', '', 0, 0, 0, 0, 0, 0),
	(972809, 972809, 0, 0, 1, 255, '', '', '', '', 0, 0, 0, 0, 0, 0),
	(972810, 972810, 0, 0, 1, 255, '', '', '', '', 0, 0, 0, 0, 0, 0),
	(972811, 972811, 0, 0, 1, 255, '', '', '', '', 0, 0, 0, 0, 0, 0),
	(972812, 972812, 0, 0, 1, 255, '', '', '', '', 0, 0, 0, 0, 0, 0),
	(972813, 972813, 0, 0, 1, 255, '', '', '', '', 0, 0, 0, 0, 0, 0),
	(972814, 972814, 0, 0, 1, 255, '', '', '', '', 0, 0, 0, 0, 0, 0),
	(972815, 972815, 0, 0, 1, 255, '', '', '', '', 0, 0, 0, 0, 0, 0),
	(972816, 972816, 0, 0, 1, 255, '', '', '', '', 0, 0, 0, 0, 0, 0),
	(972817, 972817, 0, 0, 1, 255, '', '', '', '', 0, 0, 0, 0, 0, 0),
	(972818, 972818, 0, 0, 1, 255, '', '', '', '', 0, 0, 0, 0, 0, 0),
	(972819, 972819, 0, 0, 1, 255, '', '', '', '', 0, 0, 0, 0, 0, 0),
	(972820, 972820, 0, 0, 1, 255, '', '', '', '', 0, 0, 0, 0, 0, 0),
	(972821, 972821, 0, 0, 1, 255, '', '', '', '', 0, 0, 0, 0, 0, 0),
	(972822, 972822, 0, 0, 1, 255, '', '', '', '', 0, 0, 0, 0, 0, 0),
	(972823, 972823, 0, 0, 1, 255, '', '', '', '', 0, 0, 0, 0, 0, 0),
	(972824, 972824, 0, 0, 1, 255, '', '', '', '', 0, 0, 0, 0, 0, 0),
	(972825, 972825, 0, 0, 1, 255, '', '', '', '', 0, 0, 0, 0, 0, 0),
	(972826, 972826, 0, 0, 1, 255, '', '', '', '', 0, 0, 0, 0, 0, 0),
	(972827, 972827, 0, 0, 1, 255, '', '', '', '', 0, 0, 0, 0, 0, 0),
	(972828, 972828, 0, 0, 1, 255, '', '', '', '', 0, 0, 0, 0, 0, 0),
	(972829, 972829, 0, 0, 1, 255, '', '', '', '', 0, 0, 0, 0, 0, 0),
	(972830, 972830, 0, 0, 1, 255, '', '', '', '', 0, 0, 0, 0, 0, 0),
	(972831, 972831, 0, 0, 1, 255, '', '', '', '', 0, 0, 0, 0, 0, 0),
	(972832, 972832, 0, 0, 1, 255, '', '', '', '', 0, 0, 0, 0, 0, 0),
	(972833, 972833, 0, 0, 1, 255, '', '', '', '', 0, 0, 0, 0, 0, 0),
	(972834, 972834, 0, 0, 1, 255, '', '', '', '', 0, 0, 0, 0, 0, 0),
	(972835, 972835, 0, 0, 1, 255, '', '', '', '', 0, 0, 0, 0, 0, 0),
	(972836, 972836, 0, 0, 1, 255, '', '', '', '', 0, 0, 0, 0, 0, 0),
	(972837, 972837, 0, 0, 1, 255, '', '', '', '', 0, 0, 0, 0, 0, 0),
	(972838, 972838, 0, 0, 1, 255, '', '', '', '', 0, 0, 0, 0, 0, 0),
	(972839, 972839, 0, 0, 1, 255, '', '', '', '', 0, 0, 0, 0, 0, 0),
	(972840, 972840, 0, 0, 1, 255, '', '', '', '', 0, 0, 0, 0, 0, 0),
	(972841, 972841, 0, 0, 1, 255, '', '', '', '', 0, 0, 0, 0, 0, 0);

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
