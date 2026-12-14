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

-- Dumping structure for table acore_world.creaturemodeldata_dbc
DROP TABLE IF EXISTS `creaturemodeldata_dbc`;
CREATE TABLE IF NOT EXISTS `creaturemodeldata_dbc` (
  `ID` int NOT NULL DEFAULT '0',
  `Flags` int NOT NULL DEFAULT '0',
  `ModelName` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `SizeClass` int NOT NULL DEFAULT '0',
  `ModelScale` float NOT NULL DEFAULT '0',
  `BloodID` int NOT NULL DEFAULT '0',
  `FootprintTextureID` int NOT NULL DEFAULT '0',
  `FootprintTextureLength` float NOT NULL DEFAULT '0',
  `FootprintTextureWidth` float NOT NULL DEFAULT '0',
  `FootprintParticleScale` float NOT NULL DEFAULT '0',
  `FoleyMaterialID` int NOT NULL DEFAULT '0',
  `FootstepShakeSize` int NOT NULL DEFAULT '0',
  `DeathThudShakeSize` int NOT NULL DEFAULT '0',
  `SoundID` int NOT NULL DEFAULT '0',
  `CollisionWidth` float NOT NULL DEFAULT '0',
  `CollisionHeight` float NOT NULL DEFAULT '0',
  `MountHeight` float NOT NULL DEFAULT '0',
  `GeoBoxMinX` float NOT NULL DEFAULT '0',
  `GeoBoxMinY` float NOT NULL DEFAULT '0',
  `GeoBoxMinZ` float NOT NULL DEFAULT '0',
  `GeoBoxMaxX` float NOT NULL DEFAULT '0',
  `GeoBoxMaxY` float NOT NULL DEFAULT '0',
  `GeoBoxMaxZ` float NOT NULL DEFAULT '0',
  `WorldEffectScale` float NOT NULL DEFAULT '0',
  `AttachedEffectScale` float NOT NULL DEFAULT '0',
  `MissileCollisionRadius` float NOT NULL DEFAULT '0',
  `MissileCollisionPush` float NOT NULL DEFAULT '0',
  `MissileCollisionRaise` float NOT NULL DEFAULT '0',
  PRIMARY KEY (`ID`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Dumping data for table acore_world.creaturemodeldata_dbc: ~42 rows (approximately)
DELETE FROM `creaturemodeldata_dbc`;
INSERT INTO `creaturemodeldata_dbc` (`ID`, `Flags`, `ModelName`, `SizeClass`, `ModelScale`, `BloodID`, `FootprintTextureID`, `FootprintTextureLength`, `FootprintTextureWidth`, `FootprintParticleScale`, `FoleyMaterialID`, `FootstepShakeSize`, `DeathThudShakeSize`, `SoundID`, `CollisionWidth`, `CollisionHeight`, `MountHeight`, `GeoBoxMinX`, `GeoBoxMinY`, `GeoBoxMinZ`, `GeoBoxMaxX`, `GeoBoxMaxY`, `GeoBoxMaxZ`, `WorldEffectScale`, `AttachedEffectScale`, `MissileCollisionRadius`, `MissileCollisionPush`, `MissileCollisionRaise`) VALUES
	(972800, 0, 'World\\SpellTelegraphs\\Fire\\Telegraph_Fire_Circle_Danger.mdx', 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -5, -5, 0, 5, 5, 0.2, 1, 1, 0, 0, 0),
	(972801, 0, 'World\\SpellTelegraphs\\Frost\\Telegraph_Frost_Circle_Danger.mdx', 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -5, -5, 0, 5, 5, 0.2, 1, 1, 0, 0, 0),
	(972802, 0, 'World\\SpellTelegraphs\\Nature\\Telegraph_Nature_Circle_Danger.mdx', 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -5, -5, 0, 5, 5, 0.2, 1, 1, 0, 0, 0),
	(972803, 0, 'World\\SpellTelegraphs\\Void\\Telegraph_Void_Circle_Danger.mdx', 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -5, -5, 0, 5, 5, 0.2, 1, 1, 0, 0, 0),
	(972804, 0, 'World\\SpellTelegraphs\\Arcane\\Telegraph_Arcane_Circle_Danger.mdx', 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -5, -5, 0, 5, 5, 0.2, 1, 1, 0, 0, 0),
	(972805, 0, 'World\\SpellTelegraphs\\Void\\Telegraph_Void_Circle_Soak.mdx', 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -5, -5, 0, 5, 5, 0.2, 1, 1, 0, 0, 0),
	(972806, 0, 'World\\SpellTelegraphs\\Nature\\Telegraph_Nature_Circle_Soak.mdx', 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -5, -5, 0, 5, 5, 0.2, 1, 1, 0, 0, 0),
	(972807, 0, 'World\\SpellTelegraphs\\Fire\\Telegraph_Fire_Line_Danger.mdx', 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -2, 0, 20, 2, 0.2, 1, 1, 0, 0, 0),
	(972808, 0, 'World\\SpellTelegraphs\\Frost\\Telegraph_Frost_Cone_Danger.mdx', 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -5, 0, 10, 5, 0.2, 1, 1, 0, 0, 0),
	(972809, 0, 'World\\SpellTelegraphs\\Void\\Telegraph_Void_Cone_Danger.mdx', 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -5, 0, 10, 5, 0.2, 1, 1, 0, 0, 0),
	(972810, 0, 'World\\SpellTelegraphs\\Fire\\Telegraph_Fire_Cone_Danger.mdx', 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -5, 0, 10, 5, 0.2, 1, 1, 0, 0, 0),
	(972811, 0, 'World\\SpellTelegraphs\\Fire\\Telegraph_Fire_Circle_Soak.mdx', 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -5, -5, 0, 5, 5, 0.2, 1, 1, 0, 0, 0),
	(972812, 0, 'World\\SpellTelegraphs\\Fire\\Telegraph_Fire_Line_Soak.mdx', 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -2, 0, 20, 2, 0.2, 1, 1, 0, 0, 0),
	(972813, 0, 'World\\SpellTelegraphs\\Fire\\Telegraph_Fire_Cone_Soak.mdx', 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -5, 0, 10, 5, 0.2, 1, 1, 0, 0, 0),
	(972814, 0, 'World\\SpellTelegraphs\\Frost\\Telegraph_Frost_Line_Danger.mdx', 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -2, 0, 20, 2, 0.2, 1, 1, 0, 0, 0),
	(972815, 0, 'World\\SpellTelegraphs\\Frost\\Telegraph_Frost_Circle_Soak.mdx', 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -5, -5, 0, 5, 5, 0.2, 1, 1, 0, 0, 0),
	(972816, 0, 'World\\SpellTelegraphs\\Frost\\Telegraph_Frost_Line_Soak.mdx', 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -2, 0, 20, 2, 0.2, 1, 1, 0, 0, 0),
	(972817, 0, 'World\\SpellTelegraphs\\Frost\\Telegraph_Frost_Cone_Soak.mdx', 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -5, 0, 10, 5, 0.2, 1, 1, 0, 0, 0),
	(972818, 0, 'World\\SpellTelegraphs\\Nature\\Telegraph_Nature_Line_Danger.mdx', 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -2, 0, 20, 2, 0.2, 1, 1, 0, 0, 0),
	(972819, 0, 'World\\SpellTelegraphs\\Nature\\Telegraph_Nature_Cone_Danger.mdx', 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -5, 0, 10, 5, 0.2, 1, 1, 0, 0, 0),
	(972820, 0, 'World\\SpellTelegraphs\\Nature\\Telegraph_Nature_Line_Soak.mdx', 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -2, 0, 20, 2, 0.2, 1, 1, 0, 0, 0),
	(972821, 0, 'World\\SpellTelegraphs\\Nature\\Telegraph_Nature_Cone_Soak.mdx', 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -5, 0, 10, 5, 0.2, 1, 1, 0, 0, 0),
	(972822, 0, 'World\\SpellTelegraphs\\Void\\Telegraph_Void_Line_Danger.mdx', 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -2, 0, 20, 2, 0.2, 1, 1, 0, 0, 0),
	(972823, 0, 'World\\SpellTelegraphs\\Void\\Telegraph_Void_Line_Soak.mdx', 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -2, 0, 20, 2, 0.2, 1, 1, 0, 0, 0),
	(972824, 0, 'World\\SpellTelegraphs\\Void\\Telegraph_Void_Cone_Soak.mdx', 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -5, 0, 10, 5, 0.2, 1, 1, 0, 0, 0),
	(972825, 0, 'World\\SpellTelegraphs\\Arcane\\Telegraph_Arcane_Line_Danger.mdx', 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -2, 0, 20, 2, 0.2, 1, 1, 0, 0, 0),
	(972826, 0, 'World\\SpellTelegraphs\\Arcane\\Telegraph_Arcane_Cone_Danger.mdx', 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -5, 0, 10, 5, 0.2, 1, 1, 0, 0, 0),
	(972827, 0, 'World\\SpellTelegraphs\\Arcane\\Telegraph_Arcane_Circle_Soak.mdx', 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -5, -5, 0, 5, 5, 0.2, 1, 1, 0, 0, 0),
	(972828, 0, 'World\\SpellTelegraphs\\Arcane\\Telegraph_Arcane_Line_Soak.mdx', 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -2, 0, 20, 2, 0.2, 1, 1, 0, 0, 0),
	(972829, 0, 'World\\SpellTelegraphs\\Arcane\\Telegraph_Arcane_Cone_Soak.mdx', 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -5, 0, 10, 5, 0.2, 1, 1, 0, 0, 0),
	(972830, 0, 'World\\SpellTelegraphs\\Holy\\Telegraph_Holy_Circle_Danger.mdx', 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -5, -5, 0, 5, 5, 0.2, 1, 1, 0, 0, 0),
	(972831, 0, 'World\\SpellTelegraphs\\Holy\\Telegraph_Holy_Line_Danger.mdx', 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -2, 0, 20, 2, 0.2, 1, 1, 0, 0, 0),
	(972832, 0, 'World\\SpellTelegraphs\\Holy\\Telegraph_Holy_Cone_Danger.mdx', 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -5, 0, 10, 5, 0.2, 1, 1, 0, 0, 0),
	(972833, 0, 'World\\SpellTelegraphs\\Holy\\Telegraph_Holy_Circle_Soak.mdx', 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -5, -5, 0, 5, 5, 0.2, 1, 1, 0, 0, 0),
	(972834, 0, 'World\\SpellTelegraphs\\Holy\\Telegraph_Holy_Line_Soak.mdx', 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -2, 0, 20, 2, 0.2, 1, 1, 0, 0, 0),
	(972835, 0, 'World\\SpellTelegraphs\\Holy\\Telegraph_Holy_Cone_Soak.mdx', 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -5, 0, 10, 5, 0.2, 1, 1, 0, 0, 0),
	(972836, 0, 'World\\SpellTelegraphs\\Fel\\Telegraph_Fel_Circle_Danger.mdx', 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -5, -5, 0, 5, 5, 0.2, 1, 1, 0, 0, 0),
	(972837, 0, 'World\\SpellTelegraphs\\Fel\\Telegraph_Fel_Line_Danger.mdx', 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -2, 0, 20, 2, 0.2, 1, 1, 0, 0, 0),
	(972838, 0, 'World\\SpellTelegraphs\\Fel\\Telegraph_Fel_Cone_Danger.mdx', 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -5, 0, 10, 5, 0.2, 1, 1, 0, 0, 0),
	(972839, 0, 'World\\SpellTelegraphs\\Fel\\Telegraph_Fel_Circle_Soak.mdx', 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -5, -5, 0, 5, 5, 0.2, 1, 1, 0, 0, 0),
	(972840, 0, 'World\\SpellTelegraphs\\Fel\\Telegraph_Fel_Line_Soak.mdx', 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -2, 0, 20, 2, 0.2, 1, 1, 0, 0, 0),
	(972841, 0, 'World\\SpellTelegraphs\\Fel\\Telegraph_Fel_Cone_Soak.mdx', 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -5, 0, 10, 5, 0.2, 1, 1, 0, 0, 0);

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
