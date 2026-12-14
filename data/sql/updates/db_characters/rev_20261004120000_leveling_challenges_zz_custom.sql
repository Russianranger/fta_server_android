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
DROP PROCEDURE IF EXISTS `fta_auto_20261020_12`$$
CREATE PROCEDURE `fta_auto_20261020_12`()
migration: BEGIN
    DECLARE previous_hash varchar(64) DEFAULT NULL;
    DECLARE previous_status varchar(16) DEFAULT NULL;
    DECLARE legacy_hash varchar(40) DEFAULT NULL;
    DECLARE legacy_count int DEFAULT 0;
    DECLARE EXIT HANDLER FOR SQLEXCEPTION BEGIN ROLLBACK; RESIGNAL; END;
    IF EXISTS (SELECT 1 FROM `fta_release_updates` WHERE name='Sql/rev_20261004120000_leveling_challenges_zz_custom.sql' AND once_only=1
        AND (sha256 <> 'e195764a1f94a2b343dcba28e006570dc39299b8e34477489bbd8b370ed6d305' OR status <> 'APPLIED')) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='FTA migration requires review: rev_20261004120000_leveling_challenges_zz_custom.sql';
    END IF;
    IF EXISTS (SELECT 1 FROM `fta_release_updates` WHERE name='Sql/rev_20261004120000_leveling_challenges_zz_custom.sql'
        AND sha256='e195764a1f94a2b343dcba28e006570dc39299b8e34477489bbd8b370ed6d305' AND status='APPLIED') THEN
        LEAVE migration;
    END IF;
    SELECT COUNT(*), MAX(COALESCE(hash,'')) INTO legacy_count, legacy_hash FROM `updates` WHERE name='rev_20261004120000_leveling_challenges_zz_custom.sql';
    IF legacy_count > 0 THEN
        IF legacy_hash <> '' AND UPPER(legacy_hash) NOT IN ('F1EBBC74416CE88553AD3A21E19E3FBA5108B5A2') THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='FTA migration requires review: rev_20261004120000_leveling_challenges_zz_custom.sql';
        END IF;
        INSERT INTO `fta_release_updates` (release_id,name,sha256,status,once_only,applied_at) VALUES ('fta_20261020_v1_cumulative','Sql/rev_20261004120000_leveling_challenges_zz_custom.sql','e195764a1f94a2b343dcba28e006570dc39299b8e34477489bbd8b370ed6d305','APPLIED',1,CURRENT_TIMESTAMP);
        LEAVE migration;
    END IF;
    INSERT INTO `fta_release_updates` (release_id,name,sha256,status,once_only,applied_at) VALUES ('fta_20261020_v1_cumulative','Sql/rev_20261004120000_leveling_challenges_zz_custom.sql','e195764a1f94a2b343dcba28e006570dc39299b8e34477489bbd8b370ed6d305','APPLYING',1,NULL);
    COMMIT;
    -- Original reviewed migration begins.
-- Oath state and withheld money are saved alongside the character wallet in the same transaction.
-- The versioned payload retains campaign masks, rewards, counters and future extension state.
CREATE TABLE IF NOT EXISTS `character_leveling_challenges` (
    `guid` INT UNSIGNED NOT NULL,
    `data` MEDIUMTEXT NOT NULL,
    PRIMARY KEY (`guid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
    -- Original reviewed migration ends.
    COMMIT;
    UPDATE `fta_release_updates` SET status='APPLIED',applied_at=CURRENT_TIMESTAMP WHERE release_id='fta_20261020_v1_cumulative' AND name='Sql/rev_20261004120000_leveling_challenges_zz_custom.sql';
    COMMIT;
END$$
CALL `fta_auto_20261020_12`()$$
DROP PROCEDURE `fta_auto_20261020_12`$$
DELIMITER ;
SET SESSION sql_mode = @FTA_WRAPPER_OLD_SQL_MODE;
