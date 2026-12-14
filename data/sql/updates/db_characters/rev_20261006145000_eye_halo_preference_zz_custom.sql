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
DROP PROCEDURE IF EXISTS `fta_auto_20261020_15`$$
CREATE PROCEDURE `fta_auto_20261020_15`()
migration: BEGIN
    DECLARE previous_hash varchar(64) DEFAULT NULL;
    DECLARE previous_status varchar(16) DEFAULT NULL;
    DECLARE legacy_hash varchar(40) DEFAULT NULL;
    DECLARE legacy_count int DEFAULT 0;
    DECLARE EXIT HANDLER FOR SQLEXCEPTION BEGIN ROLLBACK; RESIGNAL; END;
    IF EXISTS (SELECT 1 FROM `fta_release_updates` WHERE name='Sql/rev_20261006145000_eye_halo_preference_zz_custom.sql' AND once_only=1
        AND (sha256 <> 'f5a237709a4146d327b536bf072ffa61b5b6105fa8b8a9cf30f4d030bd5b8b18' OR status <> 'APPLIED')) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='FTA migration requires review: rev_20261006145000_eye_halo_preference_zz_custom.sql';
    END IF;
    IF EXISTS (SELECT 1 FROM `fta_release_updates` WHERE name='Sql/rev_20261006145000_eye_halo_preference_zz_custom.sql'
        AND sha256='f5a237709a4146d327b536bf072ffa61b5b6105fa8b8a9cf30f4d030bd5b8b18' AND status='APPLIED') THEN
        LEAVE migration;
    END IF;
    SELECT COUNT(*), MAX(COALESCE(hash,'')) INTO legacy_count, legacy_hash FROM `updates` WHERE name='rev_20261006145000_eye_halo_preference_zz_custom.sql';
    IF legacy_count > 0 THEN
        IF legacy_hash <> '' AND UPPER(legacy_hash) NOT IN ('0F69542C64F377072B60606A4BA9F15649A87361') THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='FTA migration requires review: rev_20261006145000_eye_halo_preference_zz_custom.sql';
        END IF;
        INSERT INTO `fta_release_updates` (release_id,name,sha256,status,once_only,applied_at) VALUES ('fta_20261020_v1_cumulative','Sql/rev_20261006145000_eye_halo_preference_zz_custom.sql','f5a237709a4146d327b536bf072ffa61b5b6105fa8b8a9cf30f4d030bd5b8b18','APPLIED',1,CURRENT_TIMESTAMP);
        LEAVE migration;
    END IF;
    INSERT INTO `fta_release_updates` (release_id,name,sha256,status,once_only,applied_at) VALUES ('fta_20261020_v1_cumulative','Sql/rev_20261006145000_eye_halo_preference_zz_custom.sql','f5a237709a4146d327b536bf072ffa61b5b6105fa8b8a9cf30f4d030bd5b8b18','APPLYING',1,NULL);
    COMMIT;
    -- Original reviewed migration begins.
-- Independent cosmetic preference; appearance bytes and existing transmog tables remain native.
CREATE TABLE IF NOT EXISTS `custom_transmogrification_eye_halo` (
  `owner` INT UNSIGNED NOT NULL,
  `theme` TINYINT UNSIGNED NOT NULL DEFAULT 0
    COMMENT '0 Off, 1 Fel, 2 White Arcane, 3 Sunfire, 4 Twilight, 5 Sanguine',
  PRIMARY KEY (`owner`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    -- Original reviewed migration ends.
    COMMIT;
    UPDATE `fta_release_updates` SET status='APPLIED',applied_at=CURRENT_TIMESTAMP WHERE release_id='fta_20261020_v1_cumulative' AND name='Sql/rev_20261006145000_eye_halo_preference_zz_custom.sql';
    COMMIT;
END$$
CALL `fta_auto_20261020_15`()$$
DROP PROCEDURE `fta_auto_20261020_15`$$
DELIMITER ;
SET SESSION sql_mode = @FTA_WRAPPER_OLD_SQL_MODE;
