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
DROP TABLE IF EXISTS `character_entry_point`;
CREATE TABLE `character_entry_point` (
  `guid` int unsigned NOT NULL DEFAULT '0' COMMENT 'Global Unique Identifier',
  `joinX` float NOT NULL DEFAULT '0',
  `joinY` float NOT NULL DEFAULT '0',
  `joinZ` float NOT NULL DEFAULT '0',
  `joinO` float NOT NULL DEFAULT '0',
  `joinMapId` int unsigned NOT NULL DEFAULT '0' COMMENT 'Map Identifier',
  `taxiPath0` int unsigned NOT NULL DEFAULT '0',
  `taxiPath1` int unsigned NOT NULL DEFAULT '0',
  `mountSpell` int unsigned NOT NULL DEFAULT '0',
  PRIMARY KEY (`guid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='Player System';
INSERT INTO `character_entry_point` (`guid`,`joinX`,`joinY`,`joinZ`,`joinO`,`joinMapId`,`taxiPath0`,`taxiPath1`,`mountSpell`) VALUES
(2,2120.82421875,1328.9442138671875,55.32170486450195,5.157073974609375,0,0,0,0);
SET time_zone=@FTA_OLD_TIME_ZONE;
SET SQL_MODE=@FTA_OLD_SQL_MODE;
SET FOREIGN_KEY_CHECKS=@FTA_OLD_FOREIGN_KEY_CHECKS;
