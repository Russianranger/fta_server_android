-- From the Ashes: applied automatically by authserver/worldserver before gameplay.
-- Do not edit or delete updater/fta_release_updates receipts to force a rerun.
-- This wrapper retains the reviewed payload and recognizes earlier native/batch receipts.
SET NAMES utf8mb4;
SET @FTA_WRAPPER_OLD_SQL_MODE = @@SESSION.sql_mode;
SET SESSION sql_mode = 'NO_AUTO_VALUE_ON_ZERO';
CREATE TABLE IF NOT EXISTS `fta_release_updates` (
 release_id varchar(120) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
 name varchar(190) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
 sha256 char(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
 status enum('APPLYING','APPLIED') NOT NULL,
 once_only tinyint unsigned NOT NULL DEFAULT 1,
 started_at timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
 applied_at timestamp NULL DEFAULT NULL,
 PRIMARY KEY (release_id,name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

DELIMITER $$
DROP PROCEDURE IF EXISTS `fta_auto_20261020_00`$$
CREATE PROCEDURE `fta_auto_20261020_00`()
migration: BEGIN
    DECLARE previous_hash varchar(64) DEFAULT NULL;
    DECLARE previous_status varchar(16) DEFAULT NULL;
    DECLARE legacy_hash varchar(40) DEFAULT NULL;
    DECLARE legacy_count int DEFAULT 0;
    DECLARE EXIT HANDLER FOR SQLEXCEPTION BEGIN ROLLBACK; RESIGNAL; END;
    IF EXISTS (SELECT 1 FROM `fta_release_updates` WHERE name='Sql/fta_20261020_characters_schema_zz_custom.sql' AND once_only=1
        AND (sha256 <> '7791a40f37e62b12aed39151f27ad75bd8bb672c4962cbc0c5da124f2f114ea3' OR status <> 'APPLIED')) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='FTA migration requires review: fta_20261020_characters_schema_zz_custom.sql';
    END IF;
    IF EXISTS (SELECT 1 FROM `fta_release_updates` WHERE name='Sql/fta_20261020_characters_schema_zz_custom.sql'
        AND sha256='7791a40f37e62b12aed39151f27ad75bd8bb672c4962cbc0c5da124f2f114ea3' AND status='APPLIED') THEN
        LEAVE migration;
    END IF;
    INSERT INTO `fta_release_updates` (release_id,name,sha256,status,once_only,applied_at) VALUES ('fta_20261020_v1_cumulative','Sql/fta_20261020_characters_schema_zz_custom.sql','7791a40f37e62b12aed39151f27ad75bd8bb672c4962cbc0c5da124f2f114ea3','APPLYING',1,NULL);
    COMMIT;
    -- Original reviewed migration begins.
-- From the Ashes 2026-10-20: structural additions only.
-- Existing player/account rows are never imported or replaced.
SET NAMES utf8mb4;

CREATE TABLE IF NOT EXISTS `account_leveling_challenge_rewards` (
  `account` int unsigned NOT NULL,
  `completed_azeroth` int unsigned NOT NULL DEFAULT '0',
  `stack_azeroth` tinyint unsigned NOT NULL DEFAULT '0',
  `completed_outland` int unsigned NOT NULL DEFAULT '0',
  `stack_outland` tinyint unsigned NOT NULL DEFAULT '0',
  `completed_northrend` int unsigned NOT NULL DEFAULT '0',
  `stack_northrend` tinyint unsigned NOT NULL DEFAULT '0',
  `mastery` int unsigned NOT NULL DEFAULT '0',
  `full_stack` tinyint unsigned NOT NULL DEFAULT '0',
  PRIMARY KEY (`account`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `character_leveling_challenges` (
  `guid` int unsigned NOT NULL,
  `data` mediumtext CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL,
  PRIMARY KEY (`guid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `character_world_discovery` (
  `guid` int unsigned NOT NULL,
  `spawn_id` int unsigned NOT NULL,
  `entry` int unsigned NOT NULL,
  `experience` int unsigned NOT NULL DEFAULT '0',
  `discovered_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`guid`,`spawn_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='World Discoveries experience claims';

CREATE TABLE IF NOT EXISTS `custom_elf_arcane_r5_migration` (
  `Migration` varchar(64) NOT NULL,
  `AppliedAt` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`Migration`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS `custom_elf_paired_r7_migration` (
  `Migration` varchar(64) NOT NULL,
  `AppliedAt` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`Migration`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS `custom_ip_pending_progression_zz_custom` (
  `guid` int unsigned NOT NULL,
  `progression` tinyint unsigned NOT NULL,
  PRIMARY KEY (`guid`),
  CONSTRAINT `fk_ip_pending_progression_guid` FOREIGN KEY (`guid`) REFERENCES `characters` (`guid`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `custom_transmogrification_eye_halo` (
  `owner` int unsigned NOT NULL,
  `theme` tinyint unsigned NOT NULL DEFAULT '0' COMMENT '0 Off, 1 Fel, 2 White Arcane, 3 Sunfire, 4 Twilight, 5 Sanguine',
  PRIMARY KEY (`owner`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS `mod_npcbot_paperdoll_consumable_receipt` (
  `owner_guid` int unsigned NOT NULL,
  `operation_token` char(36) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
  PRIMARY KEY (`owner_guid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
    -- Original reviewed migration ends.
    COMMIT;
    UPDATE `fta_release_updates` SET status='APPLIED',applied_at=CURRENT_TIMESTAMP WHERE release_id='fta_20261020_v1_cumulative' AND name='Sql/fta_20261020_characters_schema_zz_custom.sql';
    COMMIT;
END$$
CALL `fta_auto_20261020_00`()$$
DROP PROCEDURE `fta_auto_20261020_00`$$
DELIMITER ;
SET SESSION sql_mode = @FTA_WRAPPER_OLD_SQL_MODE;
