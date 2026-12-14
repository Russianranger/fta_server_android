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
DROP PROCEDURE IF EXISTS `fta_auto_20261020_03`$$
CREATE PROCEDURE `fta_auto_20261020_03`()
migration: BEGIN
    DECLARE previous_hash varchar(64) DEFAULT NULL;
    DECLARE previous_status varchar(16) DEFAULT NULL;
    DECLARE legacy_hash varchar(40) DEFAULT NULL;
    DECLARE legacy_count int DEFAULT 0;
    DECLARE EXIT HANDLER FOR SQLEXCEPTION BEGIN ROLLBACK; RESIGNAL; END;
    IF EXISTS (SELECT 1 FROM `fta_release_updates` WHERE name='Sql/rev_1790631001_warlock_retired_ranks_zz_custom.sql' AND once_only=1
        AND (sha256 <> '60ca0dda7b10a34158ecf897c46be93126c6e3b494a43f05d7e7dd95afbd28a7' OR status <> 'APPLIED')) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='FTA migration requires review: rev_1790631001_warlock_retired_ranks_zz_custom.sql';
    END IF;
    IF EXISTS (SELECT 1 FROM `fta_release_updates` WHERE name='Sql/rev_1790631001_warlock_retired_ranks_zz_custom.sql'
        AND sha256='60ca0dda7b10a34158ecf897c46be93126c6e3b494a43f05d7e7dd95afbd28a7' AND status='APPLIED') THEN
        LEAVE migration;
    END IF;
    SELECT COUNT(*), MAX(COALESCE(hash,'')) INTO legacy_count, legacy_hash FROM `updates` WHERE name='rev_1790631001_warlock_retired_ranks_zz_custom.sql';
    IF legacy_count > 0 THEN
        IF legacy_hash <> '' AND UPPER(legacy_hash) NOT IN ('6729586E7F4718E934569CDDCBC2587229D32704') THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='FTA migration requires review: rev_1790631001_warlock_retired_ranks_zz_custom.sql';
        END IF;
        INSERT INTO `fta_release_updates` (release_id,name,sha256,status,once_only,applied_at) VALUES ('fta_20261020_v1_cumulative','Sql/rev_1790631001_warlock_retired_ranks_zz_custom.sql','60ca0dda7b10a34158ecf897c46be93126c6e3b494a43f05d7e7dd95afbd28a7','APPLIED',1,CURRENT_TIMESTAMP);
        LEAVE migration;
    END IF;
    INSERT INTO `fta_release_updates` (release_id,name,sha256,status,once_only,applied_at) VALUES ('fta_20261020_v1_cumulative','Sql/rev_1790631001_warlock_retired_ranks_zz_custom.sql','60ca0dda7b10a34158ecf897c46be93126c6e3b494a43f05d7e7dd95afbd28a7','APPLYING',1,NULL);
    COMMIT;
    -- Original reviewed migration begins.
-- Run while worldserver is stopped, alongside the Seed and Warlock progression world/DBC updates.
-- Remove obsolete Incinerate and Shadowflame ranks; retained ranks keep their spell IDs.
DELETE FROM `character_spell` WHERE `spell` IN (601339, 601340, 601341, 601352, 601353, 601354, 601355);
DELETE FROM `character_spell` WHERE `spell` IN (601423, 601424, 601425, 601426);
DELETE FROM `character_action` WHERE `type` = 0 AND `action` IN (601339, 601340, 601341, 601352, 601353, 601354, 601355);
DELETE FROM `character_action` WHERE `type` = 0 AND `action` IN (601423, 601424, 601425, 601426);
DELETE FROM `character_aura` WHERE `spell` IN (601339, 601340, 601341, 601352, 601353, 601354, 601355);
DELETE FROM `character_aura` WHERE `spell` IN (601423, 601424, 601425, 601426);
DELETE FROM `character_spell_cooldown` WHERE `spell` IN (601339, 601340, 601341, 601352, 601353, 601354, 601355);
DELETE FROM `character_spell_cooldown` WHERE `spell` IN (601423, 601424, 601425, 601426);
    -- Original reviewed migration ends.
    COMMIT;
    UPDATE `fta_release_updates` SET status='APPLIED',applied_at=CURRENT_TIMESTAMP WHERE release_id='fta_20261020_v1_cumulative' AND name='Sql/rev_1790631001_warlock_retired_ranks_zz_custom.sql';
    COMMIT;
END$$
CALL `fta_auto_20261020_03`()$$
DROP PROCEDURE `fta_auto_20261020_03`$$
DELIMITER ;
SET SESSION sql_mode = @FTA_WRAPPER_OLD_SQL_MODE;
