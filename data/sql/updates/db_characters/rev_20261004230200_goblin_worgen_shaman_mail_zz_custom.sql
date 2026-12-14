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
DROP PROCEDURE IF EXISTS `fta_auto_20261020_13`$$
CREATE PROCEDURE `fta_auto_20261020_13`()
migration: BEGIN
    DECLARE previous_hash varchar(64) DEFAULT NULL;
    DECLARE previous_status varchar(16) DEFAULT NULL;
    DECLARE legacy_hash varchar(40) DEFAULT NULL;
    DECLARE legacy_count int DEFAULT 0;
    DECLARE EXIT HANDLER FOR SQLEXCEPTION BEGIN ROLLBACK; RESIGNAL; END;
    IF EXISTS (SELECT 1 FROM `fta_release_updates` WHERE name='Sql/rev_20261004230200_goblin_worgen_shaman_mail_zz_custom.sql' AND once_only=1
        AND (sha256 <> '72a06f65771f9be6e143908a3e2755f86119dcc68034503210bf79a37ecb408b' OR status <> 'APPLIED')) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='FTA migration requires review: rev_20261004230200_goblin_worgen_shaman_mail_zz_custom.sql';
    END IF;
    IF EXISTS (SELECT 1 FROM `fta_release_updates` WHERE name='Sql/rev_20261004230200_goblin_worgen_shaman_mail_zz_custom.sql'
        AND sha256='72a06f65771f9be6e143908a3e2755f86119dcc68034503210bf79a37ecb408b' AND status='APPLIED') THEN
        LEAVE migration;
    END IF;
    SELECT COUNT(*), MAX(COALESCE(hash,'')) INTO legacy_count, legacy_hash FROM `updates` WHERE name='rev_20261004230200_goblin_worgen_shaman_mail_zz_custom.sql';
    IF legacy_count > 0 THEN
        IF legacy_hash <> '' AND UPPER(legacy_hash) NOT IN ('A12E1C2F007D385C9344980BC0C6A9B2B52BB6D1') THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='FTA migration requires review: rev_20261004230200_goblin_worgen_shaman_mail_zz_custom.sql';
        END IF;
        INSERT INTO `fta_release_updates` (release_id,name,sha256,status,once_only,applied_at) VALUES ('fta_20261020_v1_cumulative','Sql/rev_20261004230200_goblin_worgen_shaman_mail_zz_custom.sql','72a06f65771f9be6e143908a3e2755f86119dcc68034503210bf79a37ecb408b','APPLIED',1,CURRENT_TIMESTAMP);
        LEAVE migration;
    END IF;
    INSERT INTO `fta_release_updates` (release_id,name,sha256,status,once_only,applied_at) VALUES ('fta_20261020_v1_cumulative','Sql/rev_20261004230200_goblin_worgen_shaman_mail_zz_custom.sql','72a06f65771f9be6e143908a3e2755f86119dcc68034503210bf79a37ecb408b','APPLYING',1,NULL);
    COMMIT;
    -- Original reviewed migration begins.
-- Repair existing Goblin/Worgen shamans before inventory is checked on the next login.
-- The proficiency applies to both talent specs; mail is a mono skill (1/1).
-- Existing item positions are left intact; previously moved armor can be equipped normally afterwards.
DELETE `cs` FROM `character_spell` AS `cs`
INNER JOIN `characters` AS `c` ON `c`.`guid` = `cs`.`guid`
WHERE `c`.`race` IN (9, 22) AND `c`.`class` = 7 AND `cs`.`spell` = 8737;
INSERT INTO `character_spell` (`guid`, `spell`, `specMask`)
SELECT `guid`, 8737, 3 FROM `characters` WHERE `race` IN (9, 22) AND `class` = 7;

DELETE `cs` FROM `character_skills` AS `cs`
INNER JOIN `characters` AS `c` ON `c`.`guid` = `cs`.`guid`
WHERE `c`.`race` IN (9, 22) AND `c`.`class` = 7 AND `cs`.`skill` = 413;
INSERT INTO `character_skills` (`guid`, `skill`, `value`, `max`)
SELECT `guid`, 413, 1, 1 FROM `characters` WHERE `race` IN (9, 22) AND `class` = 7;
    -- Original reviewed migration ends.
    COMMIT;
    UPDATE `fta_release_updates` SET status='APPLIED',applied_at=CURRENT_TIMESTAMP WHERE release_id='fta_20261020_v1_cumulative' AND name='Sql/rev_20261004230200_goblin_worgen_shaman_mail_zz_custom.sql';
    COMMIT;
END$$
CALL `fta_auto_20261020_13`()$$
DROP PROCEDURE `fta_auto_20261020_13`$$
DELIMITER ;
SET SESSION sql_mode = @FTA_WRAPPER_OLD_SQL_MODE;
