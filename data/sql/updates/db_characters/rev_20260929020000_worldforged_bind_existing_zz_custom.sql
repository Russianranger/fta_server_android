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
DROP PROCEDURE IF EXISTS `fta_auto_20261020_07`$$
CREATE PROCEDURE `fta_auto_20261020_07`()
migration: BEGIN
    DECLARE previous_hash varchar(64) DEFAULT NULL;
    DECLARE previous_status varchar(16) DEFAULT NULL;
    DECLARE legacy_hash varchar(40) DEFAULT NULL;
    DECLARE legacy_count int DEFAULT 0;
    DECLARE EXIT HANDLER FOR SQLEXCEPTION BEGIN ROLLBACK; RESIGNAL; END;
    IF EXISTS (SELECT 1 FROM `fta_release_updates` WHERE name='Sql/rev_20260929020000_worldforged_bind_existing_zz_custom.sql' AND once_only=1
        AND (sha256 <> '8f94174aeb42473272efac48a36cbd6d92b6c2e13672957c043900a6847ebe3d' OR status <> 'APPLIED')) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='FTA migration requires review: rev_20260929020000_worldforged_bind_existing_zz_custom.sql';
    END IF;
    IF EXISTS (SELECT 1 FROM `fta_release_updates` WHERE name='Sql/rev_20260929020000_worldforged_bind_existing_zz_custom.sql'
        AND sha256='8f94174aeb42473272efac48a36cbd6d92b6c2e13672957c043900a6847ebe3d' AND status='APPLIED') THEN
        LEAVE migration;
    END IF;
    SELECT COUNT(*), MAX(COALESCE(hash,'')) INTO legacy_count, legacy_hash FROM `updates` WHERE name='rev_20260929020000_worldforged_bind_existing_zz_custom.sql';
    IF legacy_count > 0 THEN
        IF legacy_hash <> '' AND UPPER(legacy_hash) NOT IN ('96C8297981AC5980084B4B74C6A6C4E0F13996BB') THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='FTA migration requires review: rev_20260929020000_worldforged_bind_existing_zz_custom.sql';
        END IF;
        INSERT INTO `fta_release_updates` (release_id,name,sha256,status,once_only,applied_at) VALUES ('fta_20261020_v1_cumulative','Sql/rev_20260929020000_worldforged_bind_existing_zz_custom.sql','8f94174aeb42473272efac48a36cbd6d92b6c2e13672957c043900a6847ebe3d','APPLIED',1,CURRENT_TIMESTAMP);
        LEAVE migration;
    END IF;
    INSERT INTO `fta_release_updates` (release_id,name,sha256,status,once_only,applied_at) VALUES ('fta_20261020_v1_cumulative','Sql/rev_20260929020000_worldforged_bind_existing_zz_custom.sql','8f94174aeb42473272efac48a36cbd6d92b6c2e13672957c043900a6847ebe3d','APPLYING',1,NULL);
    COMMIT;
    -- Original reviewed migration begins.
-- Bind existing Worldforged instances; preserve every other instance flag.
UPDATE `item_instance` SET `flags` = `flags` | 1 WHERE `itemEntry` BETWEEN 990200 AND 990293;
    -- Original reviewed migration ends.
    COMMIT;
    UPDATE `fta_release_updates` SET status='APPLIED',applied_at=CURRENT_TIMESTAMP WHERE release_id='fta_20261020_v1_cumulative' AND name='Sql/rev_20260929020000_worldforged_bind_existing_zz_custom.sql';
    COMMIT;
END$$
CALL `fta_auto_20261020_07`()$$
DROP PROCEDURE `fta_auto_20261020_07`$$
DELIMITER ;
SET SESSION sql_mode = @FTA_WRAPPER_OLD_SQL_MODE;
