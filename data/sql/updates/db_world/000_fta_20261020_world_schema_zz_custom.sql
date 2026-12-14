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
DROP PROCEDURE IF EXISTS `fta_auto_20261020_20`$$
CREATE PROCEDURE `fta_auto_20261020_20`()
migration: BEGIN
    DECLARE previous_hash varchar(64) DEFAULT NULL;
    DECLARE previous_status varchar(16) DEFAULT NULL;
    DECLARE legacy_hash varchar(40) DEFAULT NULL;
    DECLARE legacy_count int DEFAULT 0;
    DECLARE EXIT HANDLER FOR SQLEXCEPTION BEGIN ROLLBACK; RESIGNAL; END;
    IF EXISTS (SELECT 1 FROM `fta_release_updates` WHERE name='Sql/fta_20261020_world_schema_zz_custom.sql' AND once_only=1
        AND (sha256 <> '55f05d2d81989a3a619299728f5926c5583e73a0449e597785eaac411a222c9b' OR status <> 'APPLIED')) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='FTA migration requires review: fta_20261020_world_schema_zz_custom.sql';
    END IF;
    IF EXISTS (SELECT 1 FROM `fta_release_updates` WHERE name='Sql/fta_20261020_world_schema_zz_custom.sql'
        AND sha256='55f05d2d81989a3a619299728f5926c5583e73a0449e597785eaac411a222c9b' AND status='APPLIED') THEN
        LEAVE migration;
    END IF;
    INSERT INTO `fta_release_updates` (release_id,name,sha256,status,once_only,applied_at) VALUES ('fta_20261020_v1_cumulative','Sql/fta_20261020_world_schema_zz_custom.sql','55f05d2d81989a3a619299728f5926c5583e73a0449e597785eaac411a222c9b','APPLYING',1,NULL);
    COMMIT;
    -- Original reviewed migration begins.
-- From the Ashes 2026-10-20: structural additions only.
-- Existing player/account rows are never imported or replaced.
SET NAMES utf8mb4;

CREATE TABLE IF NOT EXISTS `mod_warcraftxl_go_template_size_history` (
  `id` bigint unsigned NOT NULL AUTO_INCREMENT,
  `gameobject_entry` int unsigned NOT NULL,
  `spawn_guid` int unsigned NOT NULL,
  `editor_account` int unsigned NOT NULL,
  `editor_guid` int unsigned NOT NULL,
  `action` tinyint unsigned NOT NULL COMMENT '1 apply, 2 undo, 3 failed-live-update rollback',
  `before_size` float NOT NULL,
  `after_size` float NOT NULL,
  `created_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_entry_time` (`gameobject_entry`,`created_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `world_discovery_template` (
  `entry` int unsigned NOT NULL,
  `min_xp` int unsigned NOT NULL DEFAULT '5',
  `max_xp` int unsigned NOT NULL DEFAULT '60',
  `enabled` tinyint unsigned NOT NULL DEFAULT '1',
  PRIMARY KEY (`entry`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='World Discoveries content-derived experience catalogue';
    -- Original reviewed migration ends.
    COMMIT;
    UPDATE `fta_release_updates` SET status='APPLIED',applied_at=CURRENT_TIMESTAMP WHERE release_id='fta_20261020_v1_cumulative' AND name='Sql/fta_20261020_world_schema_zz_custom.sql';
    COMMIT;
END$$
CALL `fta_auto_20261020_20`()$$
DROP PROCEDURE `fta_auto_20261020_20`$$
DELIMITER ;
SET SESSION sql_mode = @FTA_WRAPPER_OLD_SQL_MODE;
