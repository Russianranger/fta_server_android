-- From the Ashes exact-precision fresh-install snapshot, 2026-10-20.
-- Refreshed from the author's current database in a READ ONLY transaction.
-- Float values are widened to DOUBLE before serialization to preserve FLOAT bits.
-- FRESH INSTALL ONLY. This file replaces this table and its rows.
SET @FTA_OLD_FOREIGN_KEY_CHECKS=@@FOREIGN_KEY_CHECKS;
SET FOREIGN_KEY_CHECKS=0;
SET @FTA_OLD_SQL_MODE=@@SQL_MODE;
SET SQL_MODE='NO_AUTO_VALUE_ON_ZERO';
SET @FTA_OLD_TIME_ZONE=@@time_zone;
SET time_zone='+00:00';
SET NAMES utf8mb4;
DROP TABLE IF EXISTS `worldmaparea_dbc`;
CREATE TABLE `worldmaparea_dbc` (
  `ID` int NOT NULL DEFAULT '0',
  `MapID` int NOT NULL DEFAULT '0',
  `AreaID` int NOT NULL DEFAULT '0',
  `AreaName` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT NULL,
  `LocLeft` float NOT NULL DEFAULT '0',
  `LocRight` float NOT NULL DEFAULT '0',
  `LocTop` float NOT NULL DEFAULT '0',
  `LocBottom` float NOT NULL DEFAULT '0',
  `DisplayMapID` int NOT NULL DEFAULT '0',
  `DefaultDungeonFloor` int NOT NULL DEFAULT '0',
  `ParentWorldMapID` int NOT NULL DEFAULT '0',
  PRIMARY KEY (`ID`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
INSERT INTO `worldmaparea_dbc` (`ID`,`MapID`,`AreaID`,`AreaName`,`LocLeft`,`LocRight`,`LocTop`,`LocBottom`,`DisplayMapID`,`DefaultDungeonFloor`,`ParentWorldMapID`) VALUES
(1000,530,3479,CONVERT(X'5468655665696C6564536561' USING utf8mb4),-10075,-14570.8330078125,-758.3333129882812,-5508.3330078125,1,0,0),
(1001,530,3455,CONVERT(X'5468654E6F727468536561' USING utf8mb4),-4487.5,-9412.5,13568.75,6066.66650390625,0,0,0);
SET time_zone=@FTA_OLD_TIME_ZONE;
SET SQL_MODE=@FTA_OLD_SQL_MODE;
SET FOREIGN_KEY_CHECKS=@FTA_OLD_FOREIGN_KEY_CHECKS;
