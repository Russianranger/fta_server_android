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
DROP PROCEDURE IF EXISTS `fta_auto_20261020_11`$$
CREATE PROCEDURE `fta_auto_20261020_11`()
migration: BEGIN
    DECLARE previous_hash varchar(64) DEFAULT NULL;
    DECLARE previous_status varchar(16) DEFAULT NULL;
    DECLARE legacy_hash varchar(40) DEFAULT NULL;
    DECLARE legacy_count int DEFAULT 0;
    DECLARE EXIT HANDLER FOR SQLEXCEPTION BEGIN ROLLBACK; RESIGNAL; END;
    IF EXISTS (SELECT 1 FROM `fta_release_updates` WHERE name='Sql/rev_20261004095100_tigers_fury_rank_cleanup_zz_custom.sql' AND once_only=1
        AND (sha256 <> 'b512b885b7707f6e18b5b174362038acda81cca02572728d4a7dd04197be6f73' OR status <> 'APPLIED')) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='FTA migration requires review: rev_20261004095100_tigers_fury_rank_cleanup_zz_custom.sql';
    END IF;
    IF EXISTS (SELECT 1 FROM `fta_release_updates` WHERE name='Sql/rev_20261004095100_tigers_fury_rank_cleanup_zz_custom.sql'
        AND sha256='b512b885b7707f6e18b5b174362038acda81cca02572728d4a7dd04197be6f73' AND status='APPLIED') THEN
        LEAVE migration;
    END IF;
    SELECT COUNT(*), MAX(COALESCE(hash,'')) INTO legacy_count, legacy_hash FROM `updates` WHERE name='rev_20261004095100_tigers_fury_rank_cleanup_zz_custom.sql';
    IF legacy_count > 0 THEN
        IF legacy_hash <> '' AND UPPER(legacy_hash) NOT IN ('E57D4C339BBF5D415749D9D30919832119C4CD0E') THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='FTA migration requires review: rev_20261004095100_tigers_fury_rank_cleanup_zz_custom.sql';
        END IF;
        INSERT INTO `fta_release_updates` (release_id,name,sha256,status,once_only,applied_at) VALUES ('fta_20261020_v1_cumulative','Sql/rev_20261004095100_tigers_fury_rank_cleanup_zz_custom.sql','b512b885b7707f6e18b5b174362038acda81cca02572728d4a7dd04197be6f73','APPLIED',1,CURRENT_TIMESTAMP);
        LEAVE migration;
    END IF;
    INSERT INTO `fta_release_updates` (release_id,name,sha256,status,once_only,applied_at) VALUES ('fta_20261020_v1_cumulative','Sql/rev_20261004095100_tigers_fury_rank_cleanup_zz_custom.sql','b512b885b7707f6e18b5b174362038acda81cca02572728d4a7dd04197be6f73','APPLYING',1,NULL);
    COMMIT;
    -- Original reviewed migration begins.
-- Retire Tiger's Fury ranks while preserving learned specs and the longest spent recovery.
-- Temporary InnoDB tables are connection-local; their DDL does not commit the surrounding transaction.
DROP TEMPORARY TABLE IF EXISTS `cc_tiger_fury_spells`;
CREATE TEMPORARY TABLE `cc_tiger_fury_spells` (
    `guid` INT UNSIGNED NOT NULL,
    `specMask` TINYINT UNSIGNED NOT NULL,
    PRIMARY KEY (`guid`)
) ENGINE=InnoDB;
DELETE FROM `cc_tiger_fury_spells`;
INSERT INTO `cc_tiger_fury_spells` (`guid`, `specMask`)
SELECT `guid`, BIT_OR(`specMask`) FROM `character_spell`
WHERE `spell` IN (5217, 6793, 9845, 9846, 50212, 50213)
GROUP BY `guid` HAVING SUM(`spell` <> 5217) > 0;
DELETE FROM `character_spell` WHERE `spell` IN (5217, 6793, 9845, 9846, 50212, 50213)
AND `guid` IN (SELECT `guid` FROM `cc_tiger_fury_spells`);
INSERT INTO `character_spell` (`guid`, `spell`, `specMask`)
SELECT `guid`, 5217, `specMask` FROM `cc_tiger_fury_spells`;
DROP TEMPORARY TABLE `cc_tiger_fury_spells`;
DROP TEMPORARY TABLE IF EXISTS `cc_tiger_fury_cooldowns`;
CREATE TEMPORARY TABLE `cc_tiger_fury_cooldowns` (
    `guid` INT UNSIGNED NOT NULL,
    `category` INT UNSIGNED NOT NULL,
    `item` INT UNSIGNED NOT NULL,
    `time` BIGINT UNSIGNED NOT NULL,
    `needSend` TINYINT UNSIGNED NOT NULL,
    PRIMARY KEY (`guid`)
) ENGINE=InnoDB;
DELETE FROM `cc_tiger_fury_cooldowns`;
INSERT INTO `cc_tiger_fury_cooldowns` (`guid`, `category`, `item`, `time`, `needSend`)
SELECT `guid`, MAX(`category`), MAX(`item`), MAX(`time`), MAX(`needSend`) FROM `character_spell_cooldown`
WHERE `spell` IN (5217, 6793, 9845, 9846, 50212, 50213) GROUP BY `guid` HAVING SUM(`spell` <> 5217) > 0;
DELETE FROM `character_spell_cooldown` WHERE `spell` IN (5217, 6793, 9845, 9846, 50212, 50213)
AND `guid` IN (SELECT `guid` FROM `cc_tiger_fury_cooldowns`);
INSERT INTO `character_spell_cooldown` (`guid`, `spell`, `category`, `item`, `time`, `needSend`)
SELECT `guid`, 5217, `category`, `item`, `time`, `needSend` FROM `cc_tiger_fury_cooldowns`;
DROP TEMPORARY TABLE `cc_tiger_fury_cooldowns`;
-- Spell buttons must follow the replacement rank; nonspell action types remain untouched.
UPDATE `character_action` SET `action` = 5217
WHERE `type` = 0 AND `action` IN (6793, 9845, 9846, 50212, 50213);
    -- Original reviewed migration ends.
    COMMIT;
    UPDATE `fta_release_updates` SET status='APPLIED',applied_at=CURRENT_TIMESTAMP WHERE release_id='fta_20261020_v1_cumulative' AND name='Sql/rev_20261004095100_tigers_fury_rank_cleanup_zz_custom.sql';
    COMMIT;
END$$
CALL `fta_auto_20261020_11`()$$
DROP PROCEDURE `fta_auto_20261020_11`$$
DELIMITER ;
SET SESSION sql_mode = @FTA_WRAPPER_OLD_SQL_MODE;
