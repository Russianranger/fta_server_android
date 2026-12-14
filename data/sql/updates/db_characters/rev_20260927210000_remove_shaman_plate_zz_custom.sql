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
DROP PROCEDURE IF EXISTS `fta_auto_20261020_05`$$
CREATE PROCEDURE `fta_auto_20261020_05`()
migration: BEGIN
    DECLARE previous_hash varchar(64) DEFAULT NULL;
    DECLARE previous_status varchar(16) DEFAULT NULL;
    DECLARE legacy_hash varchar(40) DEFAULT NULL;
    DECLARE legacy_count int DEFAULT 0;
    DECLARE EXIT HANDLER FOR SQLEXCEPTION BEGIN ROLLBACK; RESIGNAL; END;
    IF EXISTS (SELECT 1 FROM `fta_release_updates` WHERE name='Sql/rev_20260927210000_remove_shaman_plate_zz_custom.sql' AND once_only=1
        AND (sha256 <> '3b295f5da73fdc8d6c553f62162eae9c3d09930ecff1686e38f6e6bd8cc28dfa' OR status <> 'APPLIED')) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='FTA migration requires review: rev_20260927210000_remove_shaman_plate_zz_custom.sql';
    END IF;
    IF EXISTS (SELECT 1 FROM `fta_release_updates` WHERE name='Sql/rev_20260927210000_remove_shaman_plate_zz_custom.sql'
        AND sha256='3b295f5da73fdc8d6c553f62162eae9c3d09930ecff1686e38f6e6bd8cc28dfa' AND status='APPLIED') THEN
        LEAVE migration;
    END IF;
    SELECT COUNT(*), MAX(COALESCE(hash,'')) INTO legacy_count, legacy_hash FROM `updates` WHERE name='rev_20260927210000_remove_shaman_plate_zz_custom.sql';
    IF legacy_count > 0 THEN
        IF legacy_hash <> '' AND UPPER(legacy_hash) NOT IN ('904D3CE2F86D8903A3A7213D98E801B3E2633AAD') THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='FTA migration requires review: rev_20260927210000_remove_shaman_plate_zz_custom.sql';
        END IF;
        INSERT INTO `fta_release_updates` (release_id,name,sha256,status,once_only,applied_at) VALUES ('fta_20261020_v1_cumulative','Sql/rev_20260927210000_remove_shaman_plate_zz_custom.sql','3b295f5da73fdc8d6c553f62162eae9c3d09930ecff1686e38f6e6bd8cc28dfa','APPLIED',1,CURRENT_TIMESTAMP);
        LEAVE migration;
    END IF;
    INSERT INTO `fta_release_updates` (release_id,name,sha256,status,once_only,applied_at) VALUES ('fta_20261020_v1_cumulative','Sql/rev_20260927210000_remove_shaman_plate_zz_custom.sql','3b295f5da73fdc8d6c553f62162eae9c3d09930ecff1686e38f6e6bd8cc28dfa','APPLYING',1,NULL);
    COMMIT;
    -- Original reviewed migration begins.
-- Remove plate proficiency from existing Shamans without touching their items or mail proficiency.
DELETE `s` FROM `character_skills` AS `s`
INNER JOIN `characters` AS `c` ON `c`.`guid` = `s`.`guid`
WHERE `c`.`class` = 7 AND `s`.`skill` = 293;

DELETE `s` FROM `character_spell` AS `s`
INNER JOIN `characters` AS `c` ON `c`.`guid` = `s`.`guid`
WHERE `c`.`class` = 7 AND `s`.`spell` = 750;

DELETE `a` FROM `character_aura` AS `a`
INNER JOIN `characters` AS `c` ON `c`.`guid` = `a`.`guid`
WHERE `c`.`class` = 7 AND `a`.`spell` = 750;
    -- Original reviewed migration ends.
    COMMIT;
    UPDATE `fta_release_updates` SET status='APPLIED',applied_at=CURRENT_TIMESTAMP WHERE release_id='fta_20261020_v1_cumulative' AND name='Sql/rev_20260927210000_remove_shaman_plate_zz_custom.sql';
    COMMIT;
END$$
CALL `fta_auto_20261020_05`()$$
DROP PROCEDURE `fta_auto_20261020_05`$$
DELIMITER ;
SET SESSION sql_mode = @FTA_WRAPPER_OLD_SQL_MODE;
