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

-- Dumping structure for table acore_world.soundentries_dbc
DROP TABLE IF EXISTS `soundentries_dbc`;
CREATE TABLE IF NOT EXISTS `soundentries_dbc` (
  `ID` int NOT NULL DEFAULT '0',
  `SoundType` int NOT NULL DEFAULT '0',
  `Name` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `File_1` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `File_2` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `File_3` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `File_4` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `File_5` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `File_6` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `File_7` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `File_8` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `File_9` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `File_10` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Freq_1` int NOT NULL DEFAULT '0',
  `Freq_2` int NOT NULL DEFAULT '0',
  `Freq_3` int NOT NULL DEFAULT '0',
  `Freq_4` int NOT NULL DEFAULT '0',
  `Freq_5` int NOT NULL DEFAULT '0',
  `Freq_6` int NOT NULL DEFAULT '0',
  `Freq_7` int NOT NULL DEFAULT '0',
  `Freq_8` int NOT NULL DEFAULT '0',
  `Freq_9` int NOT NULL DEFAULT '0',
  `Freq_10` int NOT NULL DEFAULT '0',
  `DirectoryBase` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `Volumefloat` float NOT NULL DEFAULT '0',
  `Flags` int NOT NULL DEFAULT '0',
  `MinDistance` float NOT NULL DEFAULT '0',
  `DistanceCutoff` float NOT NULL DEFAULT '0',
  `EAXDef` int NOT NULL DEFAULT '0',
  `SoundEntriesAdvancedID` int NOT NULL DEFAULT '0',
  PRIMARY KEY (`ID`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Dumping data for table acore_world.soundentries_dbc: ~28 rows (approximately)
DELETE FROM `soundentries_dbc`;
INSERT INTO `soundentries_dbc` (`ID`, `SoundType`, `Name`, `File_1`, `File_2`, `File_3`, `File_4`, `File_5`, `File_6`, `File_7`, `File_8`, `File_9`, `File_10`, `Freq_1`, `Freq_2`, `Freq_3`, `Freq_4`, `Freq_5`, `Freq_6`, `Freq_7`, `Freq_8`, `Freq_9`, `Freq_10`, `DirectoryBase`, `Volumefloat`, `Flags`, `MinDistance`, `DistanceCutoff`, `EAXDef`, `SoundEntriesAdvancedID`) VALUES
	(950000, 1, 'Precast Fire Low', 'PreCastFireLow.wav', '', '', '', '', '', '', '', '', '', 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 'Sound\\Ports335a\\20260929\\Spells', 0.8, 512, 8, 45, 2, 0),
	(950001, 1, 'Fire Cast', 'FireCast.wav', '', '', '', '', '', '', '', '', '', 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 'Sound\\Ports335a\\20260929\\Spells\\Cast', 0.8, 0, 8, 45, 2, 0),
	(950002, 1, 'Molten Blast Impact', 'MoltenBlastImpact.wav', 'FireBallImpactA.wav', 'FireBallImpactB.wav', 'FireBallImpactC.wav', '', '', '', '', '', '', 1, 1, 1, 1, 0, 0, 0, 0, 0, 0, 'Sound\\Ports335a\\20260929\\Spells', 0.8, 0, 8, 45, 2, 0),
	(950003, 1, 'MissileFireLoop', 'FireMissileLoop.wav', '', '', '', '', '', '', '', '', '', 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 'Sound\\Ports335a\\20260929\\Spells\\Missile', 0.8, 512, 8, 45, 2, 0),
	(950004, 1, 'Precast Nature High', 'PreCastNatureMagicHigh.wav', '', '', '', '', '', '', '', '', '', 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 'Sound\\Ports335a\\20260929\\Spells', 0.8, 512, 8, 45, 2, 0),
	(950005, 1, 'Conjure Item', 'PutDownGems.wav', '', '', '', '', '', '', '', '', '', 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 'Sound\\Ports335a\\20260929\\interface\\PickUp', 0.69, 0, 8, 45, 2, 0),
	(950006, 1, 'PrecastMagicLow', 'PreCastMageLow.wav', '', '', '', '', '', '', '', '', '', 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 'Sound\\Ports335a\\20260929\\Spells', 0.8, 512, 8, 45, 2, 0),
	(950007, 1, 'ConeOfCold', 'ConeofColdHand.wav', '', '', '', '', '', '', '', '', '', 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 'Sound\\Ports335a\\20260929\\Spells', 0.8, 0, 8, 45, 0, 0),
	(950008, 1, 'Teleport', 'Teleport.wav', '', '', '', '', '', '', '', '', '', 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 'Sound\\Ports335a\\20260929\\Spells', 0.8, 0, 8, 45, 2, 0),
	(950009, 1, 'Magic Cast', 'ShadowCast.wav', '', '', '', '', '', '', '', '', '', 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 'Sound\\Ports335a\\20260929\\Spells\\Cast', 0.8, 0, 8, 45, 2, 0),
	(950010, 1, 'Timewarp_Cast', 'SPELL_MA_Timewarp_Impact_02.wav', '', '', '', '', '', '', '', '', '', 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 'Sound\\Ports335a\\20260929\\Spells', 0.8, 0, 10, 50, 0, 0),
	(950011, 1, 'spell_sh_lavaburst_precast_05', 'spell_sh_lavaburst_precast_01.ogg', 'spell_sh_lavaburst_precast_02.ogg', 'spell_sh_lavaburst_precast_03.ogg', 'spell_sh_lavaburst_precast_04.ogg', 'spell_sh_lavaburst_precast_05.ogg', '', '', '', '', '', 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 'Sound\\Ports335a\\20260929\\Spells', 0.8, 512, 8, 45, 2, 0),
	(950012, 1, 'earthshock_cast', 'spell_sh_revamp_earthshock_cast_01.ogg', 'spell_sh_revamp_earthshock_cast_02.ogg', 'spell_sh_revamp_earthshock_cast_03.ogg', '', '', '', '', '', '', '', 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 'Sound\\Ports335a\\20260929\\Spells', 0.35, 0, 8, 45, 2, 0),
	(950013, 1, 'SPELL_SH_Earthquake_Loop_Persistant_01', 'SPELL_SH_Earthquake_Loop_Persistant_01.ogg', '', '', '', '', '', '', '', '', '', 1, 0, 0, 1, 1, 1, 1, 1, 1, 1, 'Sound\\Ports335a\\20260929\\spells', 10, 0, 8, 48, 0, 0),
	(960100, 1, 'Earthquake Ground Rumble', 'FX_Turtle_Ground_Shake_Rumble_06.ogg', '', '', '', '', '', '', '', '', '', 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 'Sound\\Ports335a\\20260929Expansion\\Supplied', 0.7, 512, 8, 45, 2, 0),
	(960101, 1, 'Time Warp Impact', 'SPELL_MA_Timewarp_Impact_02.ogg', '', '', '', '', '', '', '', '', '', 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 'Sound\\Ports335a\\20260929Expansion\\Supplied', 0.8, 0, 8, 45, 0, 0),
	(960600, 1, 'Void Ray - Shadow Precast Loop', 'PreCastShadowMagicLow.wav', '', '', '', '', '', '', '', '', '', 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 'Sound\\Custom335a\\20260929\\VoidRay', 0.8, 512, 8, 45, 2, 0),
	(960601, 1, 'Void Ray - Provided Void Channel Loop', 'SPELL_VoidMagic_NPC_Channel_loop_02.ogg', '', '', '', '', '', '', '', '', '', 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 'Sound\\Custom335a\\20260929\\VoidRay', 0.8, 512, 8, 45, 2, 0),
	(961000, 1, 'Burning Intellect Impact', 'BurningSpirit.wav', '', '', '', '', '', '', '', '', '', 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 'Sound\\Ports335a\\20260929Expansion\\Elemental\\Spells', 0.69, 0, 8, 45, 2, 0),
	(961001, 1, 'Fire Cast', 'FireCast.wav', '', '', '', '', '', '', '', '', '', 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 'Sound\\Ports335a\\20260929Expansion\\Elemental\\Spells\\Cast', 0.8, 0, 8, 45, 2, 0),
	(961002, 1, 'MissileFireLoop', 'FireMissileLoop.wav', '', '', '', '', '', '', '', '', '', 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 'Sound\\Ports335a\\20260929Expansion\\Elemental\\Spells\\Missile', 0.8, 512, 8, 45, 2, 0),
	(961003, 1, 'fx_frost_ice_impact_large01', 'fx_frost_ice_impact_large01.ogg', 'fx_frost_ice_impact_large02.ogg', 'fx_frost_ice_impact_large03.ogg', 'fx_frost_ice_impact_large04.ogg', '', '', '', '', '', '', 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 'Sound\\Ports335a\\20260929Expansion\\Elemental\\Spells', 1, 0, 8, 45, 2, 0),
	(961004, 1, 'Frost Precast', 'spell_ma_revamp_frostbolt_precast_loop_01.ogg', 'spell_ma_revamp_frostbolt_precast_loop_02.ogg', 'spell_ma_revamp_frostbolt_precast_loop_03.ogg', 'spell_ma_revamp_frostbolt_precast_loop_04.ogg', '', '', '', '', '', '', 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 'Sound\\Ports335a\\20260929Expansion\\Elemental\\Spells', 0.4, 512, 8, 45, 2, 0),
	(961005, 1, 'Ice Cast', 'spell_ma_revamp_frostbolt_cast_01.ogg', 'spell_ma_revamp_frostbolt_cast_02.ogg', 'spell_ma_revamp_frostbolt_cast_03.ogg', 'spell_ma_revamp_frostbolt_cast_04.ogg', '', '', '', '', '', '', 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 'Sound\\Ports335a\\20260929Expansion\\Elemental\\Spells', 0.8, 0, 8, 45, 2, 0),
	(961006, 1, 'lightningbolt_precast', 'spell_sha_lightningbolt_precast_01.ogg', 'spell_sha_lightningbolt_precast_02.ogg', 'spell_sha_lightningbolt_precast_03.ogg', '', '', '', '', '', '', '', 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 'Sound\\Ports335a\\20260929Expansion\\Elemental\\Spells', 0.5, 512, 8, 45, 2, 0),
	(961007, 1, 'lightningbolt_cast', 'spell_sha_lightningbolt_cast_01.ogg', 'spell_sha_lightningbolt_cast_02.ogg', 'spell_sha_lightningbolt_cast_03.ogg', '', '', '', '', '', '', '', 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 'Sound\\Ports335a\\20260929Expansion\\Elemental\\Spells', 0.8, 0, 8, 45, 2, 0),
	(961008, 1, 'lightningbolt_impact', 'spell_sha_lightningbolt_impact_11.ogg', 'spell_sha_lightningbolt_impact_12.ogg', 'spell_sha_lightningbolt_impact_03.ogg', '', '', '', '', '', '', '', 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 'Sound\\Ports335a\\20260929Expansion\\Elemental\\Spells', 2.4, 0, 8, 400, 2, 0),
	(961009, 1, 'SPELL_SH_Revamp_ElementalBlast_PreCast03', 'SPELL_SH_Revamp_ElementalBlast_PreCast01.ogg', 'SPELL_SH_Revamp_ElementalBlast_PreCast02.ogg', 'SPELL_SH_Revamp_ElementalBlast_PreCast03.ogg', '', '', '', '', '', '', '', 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 'Sound\\Ports335a\\20260929Expansion\\Elemental\\Spells', 0.5, 512, 8, 45, 2, 0);

/*!40103 SET TIME_ZONE=IFNULL(@OLD_TIME_ZONE, 'system') */;
/*!40101 SET SQL_MODE=IFNULL(@OLD_SQL_MODE, '') */;
/*!40014 SET FOREIGN_KEY_CHECKS=IFNULL(@OLD_FOREIGN_KEY_CHECKS, 1) */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40111 SET SQL_NOTES=IFNULL(@OLD_SQL_NOTES, 1) */;
