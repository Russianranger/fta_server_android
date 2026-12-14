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
DROP PROCEDURE IF EXISTS `fta_auto_20261020_01`$$
CREATE PROCEDURE `fta_auto_20261020_01`()
migration: BEGIN
    DECLARE previous_hash varchar(64) DEFAULT NULL;
    DECLARE previous_status varchar(16) DEFAULT NULL;
    DECLARE legacy_hash varchar(40) DEFAULT NULL;
    DECLARE legacy_count int DEFAULT 0;
    DECLARE EXIT HANDLER FOR SQLEXCEPTION BEGIN ROLLBACK; RESIGNAL; END;
    IF EXISTS (SELECT 1 FROM `fta_release_updates` WHERE name='Sql/2026_09_28_00_npcbot_consumable_integrity_zz_custom.sql' AND once_only=1
        AND (sha256 <> 'df0b7e4fd504c19e8fd339107cb600e455d3b5cdb49ec4a5655ef9e849c86ad6' OR status <> 'APPLIED')) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='FTA migration requires review: 2026_09_28_00_npcbot_consumable_integrity_zz_custom.sql';
    END IF;
    IF EXISTS (SELECT 1 FROM `fta_release_updates` WHERE name='Sql/2026_09_28_00_npcbot_consumable_integrity_zz_custom.sql'
        AND sha256='df0b7e4fd504c19e8fd339107cb600e455d3b5cdb49ec4a5655ef9e849c86ad6' AND status='APPLIED') THEN
        LEAVE migration;
    END IF;
    SELECT COUNT(*), MAX(COALESCE(hash,'')) INTO legacy_count, legacy_hash FROM `updates` WHERE name='2026_09_28_00_npcbot_consumable_integrity_zz_custom.sql';
    IF legacy_count > 0 THEN
        IF legacy_hash <> '' AND UPPER(legacy_hash) NOT IN ('0EC395A81DA890C2D26212E955CC601F05EF82E1') THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='FTA migration requires review: 2026_09_28_00_npcbot_consumable_integrity_zz_custom.sql';
        END IF;
        INSERT INTO `fta_release_updates` (release_id,name,sha256,status,once_only,applied_at) VALUES ('fta_20261020_v1_cumulative','Sql/2026_09_28_00_npcbot_consumable_integrity_zz_custom.sql','df0b7e4fd504c19e8fd339107cb600e455d3b5cdb49ec4a5655ef9e849c86ad6','APPLIED',1,CURRENT_TIMESTAMP);
        LEAVE migration;
    END IF;
    INSERT INTO `fta_release_updates` (release_id,name,sha256,status,once_only,applied_at) VALUES ('fta_20261020_v1_cumulative','Sql/2026_09_28_00_npcbot_consumable_integrity_zz_custom.sql','df0b7e4fd504c19e8fd339107cb600e455d3b5cdb49ec4a5655ef9e849c86ad6','APPLYING',1,NULL);
    COMMIT;
    -- Original reviewed migration begins.
-- Preserve existing balances; install the bank on databases that do not yet have the custom table.
CREATE TABLE IF NOT EXISTS `mod_npcbot_paperdoll_consumable` (
  `id` bigint unsigned NOT NULL AUTO_INCREMENT,
  `owner_guid` int unsigned NOT NULL,
  `owner_account` int unsigned NOT NULL DEFAULT 0,
  `item_entry` int unsigned NOT NULL,
  `item_count` int unsigned NOT NULL DEFAULT 0,
  `created_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP(),
  `updated_at` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP() ON UPDATE CURRENT_TIMESTAMP(),
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_owner_item` (`owner_guid`, `item_entry`),
  KEY `idx_owner_guid` (`owner_guid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- One receipt per owner resolves an ambiguous COMMIT acknowledgement without replaying a transfer.
CREATE TABLE IF NOT EXISTS `mod_npcbot_paperdoll_consumable_receipt` (
  `owner_guid` int unsigned NOT NULL,
  `operation_token` char(36) CHARACTER SET `ascii` COLLATE `ascii_bin` NOT NULL,
  PRIMARY KEY (`owner_guid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    -- Original reviewed migration ends.
    COMMIT;
    UPDATE `fta_release_updates` SET status='APPLIED',applied_at=CURRENT_TIMESTAMP WHERE release_id='fta_20261020_v1_cumulative' AND name='Sql/2026_09_28_00_npcbot_consumable_integrity_zz_custom.sql';
    COMMIT;
END$$
CALL `fta_auto_20261020_01`()$$
DROP PROCEDURE `fta_auto_20261020_01`$$
DELIMITER ;
SET SESSION sql_mode = @FTA_WRAPPER_OLD_SQL_MODE;
