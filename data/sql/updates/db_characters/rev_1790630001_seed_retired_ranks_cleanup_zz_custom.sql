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
DROP PROCEDURE IF EXISTS `fta_auto_20261020_02`$$
CREATE PROCEDURE `fta_auto_20261020_02`()
migration: BEGIN
    DECLARE previous_hash varchar(64) DEFAULT NULL;
    DECLARE previous_status varchar(16) DEFAULT NULL;
    DECLARE legacy_hash varchar(40) DEFAULT NULL;
    DECLARE legacy_count int DEFAULT 0;
    DECLARE EXIT HANDLER FOR SQLEXCEPTION BEGIN ROLLBACK; RESIGNAL; END;
    IF EXISTS (SELECT 1 FROM `fta_release_updates` WHERE name='Sql/rev_1790630001_seed_retired_ranks_cleanup_zz_custom.sql' AND once_only=1
        AND (sha256 <> 'db23caad58db54d4f7c5e7437234b1064c986fad6bcaab5563182f7970ed5c32' OR status <> 'APPLIED')) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='FTA migration requires review: rev_1790630001_seed_retired_ranks_cleanup_zz_custom.sql';
    END IF;
    IF EXISTS (SELECT 1 FROM `fta_release_updates` WHERE name='Sql/rev_1790630001_seed_retired_ranks_cleanup_zz_custom.sql'
        AND sha256='db23caad58db54d4f7c5e7437234b1064c986fad6bcaab5563182f7970ed5c32' AND status='APPLIED') THEN
        LEAVE migration;
    END IF;
    SELECT COUNT(*), MAX(COALESCE(hash,'')) INTO legacy_count, legacy_hash FROM `updates` WHERE name='rev_1790630001_seed_retired_ranks_cleanup_zz_custom.sql';
    IF legacy_count > 0 THEN
        IF legacy_hash <> '' AND UPPER(legacy_hash) NOT IN ('AF0331B9D7C89BE66023C4B0B446E17CCBA84583') THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='FTA migration requires review: rev_1790630001_seed_retired_ranks_cleanup_zz_custom.sql';
        END IF;
        INSERT INTO `fta_release_updates` (release_id,name,sha256,status,once_only,applied_at) VALUES ('fta_20261020_v1_cumulative','Sql/rev_1790630001_seed_retired_ranks_cleanup_zz_custom.sql','db23caad58db54d4f7c5e7437234b1064c986fad6bcaab5563182f7970ed5c32','APPLIED',1,CURRENT_TIMESTAMP);
        LEAVE migration;
    END IF;
    INSERT INTO `fta_release_updates` (release_id,name,sha256,status,once_only,applied_at) VALUES ('fta_20261020_v1_cumulative','Sql/rev_1790630001_seed_retired_ranks_cleanup_zz_custom.sql','db23caad58db54d4f7c5e7437234b1064c986fad6bcaab5563182f7970ed5c32','APPLYING',1,NULL);
    COMMIT;
    -- Original reviewed migration begins.
-- Run while worldserver is stopped, together with the Seed level-20 world/DBC update.
-- Remove old ranks 1/2, including hidden detonation spells if learned manually.
-- Existing rank 3+ spells retain their IDs. This does not grant Seed below level 20.
DELETE FROM `character_spell` WHERE `spell` IN (601345, 601346, 601416, 601417);
DELETE FROM `character_action` WHERE `type` = 0 AND `action` IN (601345, 601346, 601416, 601417);
DELETE FROM `character_aura` WHERE `spell` IN (601345, 601346, 601416, 601417);
DELETE FROM `character_spell_cooldown` WHERE `spell` IN (601345, 601346, 601416, 601417);
    -- Original reviewed migration ends.
    COMMIT;
    UPDATE `fta_release_updates` SET status='APPLIED',applied_at=CURRENT_TIMESTAMP WHERE release_id='fta_20261020_v1_cumulative' AND name='Sql/rev_1790630001_seed_retired_ranks_cleanup_zz_custom.sql';
    COMMIT;
END$$
CALL `fta_auto_20261020_02`()$$
DROP PROCEDURE `fta_auto_20261020_02`$$
DELIMITER ;
SET SESSION sql_mode = @FTA_WRAPPER_OLD_SQL_MODE;
