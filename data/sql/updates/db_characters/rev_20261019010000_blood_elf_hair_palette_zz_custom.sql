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
DROP PROCEDURE IF EXISTS `fta_auto_20261020_18`$$
CREATE PROCEDURE `fta_auto_20261020_18`()
migration: BEGIN
    DECLARE previous_hash varchar(64) DEFAULT NULL;
    DECLARE previous_status varchar(16) DEFAULT NULL;
    DECLARE legacy_hash varchar(40) DEFAULT NULL;
    DECLARE legacy_count int DEFAULT 0;
    DECLARE EXIT HANDLER FOR SQLEXCEPTION BEGIN ROLLBACK; RESIGNAL; END;
    IF EXISTS (SELECT 1 FROM `fta_release_updates` WHERE name='Sql/rev_20261019010000_blood_elf_hair_palette_zz_custom.sql' AND once_only=1
        AND (sha256 <> 'a5fb8885bca938498dea79ad491f6e23d0c8fbad6781355e60ea216ff9d077fe' OR status <> 'APPLIED')) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='FTA migration requires review: rev_20261019010000_blood_elf_hair_palette_zz_custom.sql';
    END IF;
    IF EXISTS (SELECT 1 FROM `fta_release_updates` WHERE name='Sql/rev_20261019010000_blood_elf_hair_palette_zz_custom.sql'
        AND sha256='a5fb8885bca938498dea79ad491f6e23d0c8fbad6781355e60ea216ff9d077fe' AND status='APPLIED') THEN
        LEAVE migration;
    END IF;
    SELECT COUNT(*), MAX(COALESCE(hash,'')) INTO legacy_count, legacy_hash FROM `updates` WHERE name='rev_20261019010000_blood_elf_hair_palette_zz_custom.sql';
    IF legacy_count > 0 THEN
        IF legacy_hash <> '' AND UPPER(legacy_hash) NOT IN ('09D51624719AAE905B496E4D491A8AEDF611ACB4') THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='FTA migration requires review: rev_20261019010000_blood_elf_hair_palette_zz_custom.sql';
        END IF;
        INSERT INTO `fta_release_updates` (release_id,name,sha256,status,once_only,applied_at) VALUES ('fta_20261020_v1_cumulative','Sql/rev_20261019010000_blood_elf_hair_palette_zz_custom.sql','a5fb8885bca938498dea79ad491f6e23d0c8fbad6781355e60ea216ff9d077fe','APPLIED',1,CURRENT_TIMESTAMP);
        LEAVE migration;
    END IF;
    INSERT INTO `fta_release_updates` (release_id,name,sha256,status,once_only,applied_at) VALUES ('fta_20261020_v1_cumulative','Sql/rev_20261019010000_blood_elf_hair_palette_zz_custom.sql','a5fb8885bca938498dea79ad491f6e23d0c8fbad6781355e60ea216ff9d077fe','APPLYING',1,NULL);
    COMMIT;
    -- Original reviewed migration begins.
-- The reduced Blood Elf palette uses a new hair/eye byte mapping.
-- Reset every Blood Elf on every account, including offline characters, to a known valid pair.
-- Run together with the matching client metadata and CharSections.dbc release.
START TRANSACTION;

UPDATE `characters` SET `hairColor` = 1 WHERE `race` = 10 AND `hairColor` <> 1;

-- Wardrobe illusions have an independent appearance byte. Older repacks may not have this table yet.
SELECT IF(EXISTS (
    SELECT 1 FROM `information_schema`.`tables`
    WHERE `table_schema` = DATABASE() AND `table_name` = 'custom_transmogrification_race_illusion'
), 'UPDATE `custom_transmogrification_race_illusion` SET `HairColor` = 1 WHERE `Race` = 10 AND `HairColor` <> 1',
   'DO 0') INTO @blood_elf_illusion_update;
PREPARE blood_elf_illusion_update FROM @blood_elf_illusion_update;
EXECUTE blood_elf_illusion_update;
DEALLOCATE PREPARE blood_elf_illusion_update;

COMMIT;
    -- Original reviewed migration ends.
    COMMIT;
    UPDATE `fta_release_updates` SET status='APPLIED',applied_at=CURRENT_TIMESTAMP WHERE release_id='fta_20261020_v1_cumulative' AND name='Sql/rev_20261019010000_blood_elf_hair_palette_zz_custom.sql';
    COMMIT;
END$$
CALL `fta_auto_20261020_18`()$$
DROP PROCEDURE `fta_auto_20261020_18`$$
DELIMITER ;
SET SESSION sql_mode = @FTA_WRAPPER_OLD_SQL_MODE;
