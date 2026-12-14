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
DROP PROCEDURE IF EXISTS `fta_auto_20261020_09`$$
CREATE PROCEDURE `fta_auto_20261020_09`()
migration: BEGIN
    DECLARE previous_hash varchar(64) DEFAULT NULL;
    DECLARE previous_status varchar(16) DEFAULT NULL;
    DECLARE legacy_hash varchar(40) DEFAULT NULL;
    DECLARE legacy_count int DEFAULT 0;
    DECLARE EXIT HANDLER FOR SQLEXCEPTION BEGIN ROLLBACK; RESIGNAL; END;
    IF EXISTS (SELECT 1 FROM `fta_release_updates` WHERE name='Sql/rev_20260929230000_playable_race_city_friendliness_zz_custom.sql' AND once_only=1
        AND (sha256 <> 'fca9a085374b76c45f3a41060caced769499097ae5b0c9277b9917ab744be078' OR status <> 'APPLIED')) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='FTA migration requires review: rev_20260929230000_playable_race_city_friendliness_zz_custom.sql';
    END IF;
    IF EXISTS (SELECT 1 FROM `fta_release_updates` WHERE name='Sql/rev_20260929230000_playable_race_city_friendliness_zz_custom.sql'
        AND sha256='fca9a085374b76c45f3a41060caced769499097ae5b0c9277b9917ab744be078' AND status='APPLIED') THEN
        LEAVE migration;
    END IF;
    SELECT COUNT(*), MAX(COALESCE(hash,'')) INTO legacy_count, legacy_hash FROM `updates` WHERE name='rev_20260929230000_playable_race_city_friendliness_zz_custom.sql';
    IF legacy_count > 0 THEN
        IF legacy_hash <> '' AND UPPER(legacy_hash) NOT IN ('AF7714BD37AD7FB4E8B30AC621B7069D79294BE4') THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='FTA migration requires review: rev_20260929230000_playable_race_city_friendliness_zz_custom.sql';
        END IF;
        INSERT INTO `fta_release_updates` (release_id,name,sha256,status,once_only,applied_at) VALUES ('fta_20261020_v1_cumulative','Sql/rev_20260929230000_playable_race_city_friendliness_zz_custom.sql','fca9a085374b76c45f3a41060caced769499097ae5b0c9277b9917ab744be078','APPLIED',1,CURRENT_TIMESTAMP);
        LEAVE migration;
    END IF;
    INSERT INTO `fta_release_updates` (release_id,name,sha256,status,once_only,applied_at) VALUES ('fta_20261020_v1_cumulative','Sql/rev_20260929230000_playable_race_city_friendliness_zz_custom.sql','fca9a085374b76c45f3a41060caced769499097ae5b0c9277b9917ab744be078','APPLYING',1,NULL);
    COMMIT;
    -- Original reviewed migration begins.
-- Deploy the matching Faction.dbc before starting worldserver.
-- Preserve earned totals above Friendly when the DBC base changes; repair lower totals to 3000.
-- The updater receipt makes this base-offset conversion safe to re-run.
START TRANSACTION;
SELECT NOT EXISTS (SELECT 1 FROM `updates`
    WHERE `name` = 'rev_20260929230000_playable_race_city_friendliness_zz_custom.sql') INTO @repair_custom_race_cities;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(4000 + `r`.`standing`, 3000) - 4000,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 1 AND `r`.`faction` = 72;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 72,
    GREATEST(4000, 3000) - 4000, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 72
WHERE @repair_custom_race_cities AND `c`.`race` = 1 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(3100 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 1 AND `r`.`faction` = 47;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 47,
    GREATEST(3100, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 47
WHERE @repair_custom_race_cities AND `c`.`race` = 1 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(3100 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 1 AND `r`.`faction` = 69;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 69,
    GREATEST(3100, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 69
WHERE @repair_custom_race_cities AND `c`.`race` = 1 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(3100 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 1 AND `r`.`faction` = 54;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 54,
    GREATEST(3100, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 54
WHERE @repair_custom_race_cities AND `c`.`race` = 1 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(3000 + `r`.`standing`, 3000) - 3000,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 1 AND `r`.`faction` = 930;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 930,
    GREATEST(3000, 3000) - 3000, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 930
WHERE @repair_custom_race_cities AND `c`.`race` = 1 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(4000 + `r`.`standing`, 3000) - 4000,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 2 AND `r`.`faction` = 76;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 76,
    GREATEST(4000, 3000) - 4000, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 76
WHERE @repair_custom_race_cities AND `c`.`race` = 2 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(500 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 2 AND `r`.`faction` = 68;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 68,
    GREATEST(500, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 68
WHERE @repair_custom_race_cities AND `c`.`race` = 2 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(3100 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 2 AND `r`.`faction` = 81;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 81,
    GREATEST(3100, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 81
WHERE @repair_custom_race_cities AND `c`.`race` = 2 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(3100 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 2 AND `r`.`faction` = 530;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 530,
    GREATEST(3100, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 530
WHERE @repair_custom_race_cities AND `c`.`race` = 2 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(400 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 2 AND `r`.`faction` = 911;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 911,
    GREATEST(400, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 911
WHERE @repair_custom_race_cities AND `c`.`race` = 2 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(3100 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 3 AND `r`.`faction` = 72;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 72,
    GREATEST(3100, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 72
WHERE @repair_custom_race_cities AND `c`.`race` = 3 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(4000 + `r`.`standing`, 3000) - 4000,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 3 AND `r`.`faction` = 47;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 47,
    GREATEST(4000, 3000) - 4000, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 47
WHERE @repair_custom_race_cities AND `c`.`race` = 3 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(3100 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 3 AND `r`.`faction` = 69;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 69,
    GREATEST(3100, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 69
WHERE @repair_custom_race_cities AND `c`.`race` = 3 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(3100 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 3 AND `r`.`faction` = 54;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 54,
    GREATEST(3100, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 54
WHERE @repair_custom_race_cities AND `c`.`race` = 3 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(3000 + `r`.`standing`, 3000) - 3000,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 3 AND `r`.`faction` = 930;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 930,
    GREATEST(3000, 3000) - 3000, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 930
WHERE @repair_custom_race_cities AND `c`.`race` = 3 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(3100 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 4 AND `r`.`faction` = 72;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 72,
    GREATEST(3100, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 72
WHERE @repair_custom_race_cities AND `c`.`race` = 4 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(3100 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 4 AND `r`.`faction` = 47;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 47,
    GREATEST(3100, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 47
WHERE @repair_custom_race_cities AND `c`.`race` = 4 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(4000 + `r`.`standing`, 3000) - 4000,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 4 AND `r`.`faction` = 69;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 69,
    GREATEST(4000, 3000) - 4000, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 69
WHERE @repair_custom_race_cities AND `c`.`race` = 4 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(3100 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 4 AND `r`.`faction` = 54;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 54,
    GREATEST(3100, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 54
WHERE @repair_custom_race_cities AND `c`.`race` = 4 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(3000 + `r`.`standing`, 3000) - 3000,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 4 AND `r`.`faction` = 930;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 930,
    GREATEST(3000, 3000) - 3000, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 930
WHERE @repair_custom_race_cities AND `c`.`race` = 4 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(500 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 5 AND `r`.`faction` = 76;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 76,
    GREATEST(500, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 76
WHERE @repair_custom_race_cities AND `c`.`race` = 5 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(4000 + `r`.`standing`, 3000) - 4000,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 5 AND `r`.`faction` = 68;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 68,
    GREATEST(4000, 3000) - 4000, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 68
WHERE @repair_custom_race_cities AND `c`.`race` = 5 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(500 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 5 AND `r`.`faction` = 81;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 81,
    GREATEST(500, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 81
WHERE @repair_custom_race_cities AND `c`.`race` = 5 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(500 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 5 AND `r`.`faction` = 530;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 530,
    GREATEST(500, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 530
WHERE @repair_custom_race_cities AND `c`.`race` = 5 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(3100 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 5 AND `r`.`faction` = 911;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 911,
    GREATEST(3100, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 911
WHERE @repair_custom_race_cities AND `c`.`race` = 5 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(3100 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 6 AND `r`.`faction` = 76;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 76,
    GREATEST(3100, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 76
WHERE @repair_custom_race_cities AND `c`.`race` = 6 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(500 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 6 AND `r`.`faction` = 68;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 68,
    GREATEST(500, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 68
WHERE @repair_custom_race_cities AND `c`.`race` = 6 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(4000 + `r`.`standing`, 3000) - 4000,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 6 AND `r`.`faction` = 81;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 81,
    GREATEST(4000, 3000) - 4000, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 81
WHERE @repair_custom_race_cities AND `c`.`race` = 6 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(3100 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 6 AND `r`.`faction` = 530;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 530,
    GREATEST(3100, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 530
WHERE @repair_custom_race_cities AND `c`.`race` = 6 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(400 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 6 AND `r`.`faction` = 911;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 911,
    GREATEST(400, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 911
WHERE @repair_custom_race_cities AND `c`.`race` = 6 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(3100 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 7 AND `r`.`faction` = 72;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 72,
    GREATEST(3100, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 72
WHERE @repair_custom_race_cities AND `c`.`race` = 7 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(3100 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 7 AND `r`.`faction` = 47;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 47,
    GREATEST(3100, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 47
WHERE @repair_custom_race_cities AND `c`.`race` = 7 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(3100 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 7 AND `r`.`faction` = 69;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 69,
    GREATEST(3100, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 69
WHERE @repair_custom_race_cities AND `c`.`race` = 7 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(4000 + `r`.`standing`, 3000) - 4000,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 7 AND `r`.`faction` = 54;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 54,
    GREATEST(4000, 3000) - 4000, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 54
WHERE @repair_custom_race_cities AND `c`.`race` = 7 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(3000 + `r`.`standing`, 3000) - 3000,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 7 AND `r`.`faction` = 930;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 930,
    GREATEST(3000, 3000) - 3000, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 930
WHERE @repair_custom_race_cities AND `c`.`race` = 7 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(3100 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 8 AND `r`.`faction` = 76;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 76,
    GREATEST(3100, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 76
WHERE @repair_custom_race_cities AND `c`.`race` = 8 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(500 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 8 AND `r`.`faction` = 68;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 68,
    GREATEST(500, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 68
WHERE @repair_custom_race_cities AND `c`.`race` = 8 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(3100 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 8 AND `r`.`faction` = 81;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 81,
    GREATEST(3100, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 81
WHERE @repair_custom_race_cities AND `c`.`race` = 8 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(4000 + `r`.`standing`, 3000) - 4000,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 8 AND `r`.`faction` = 530;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 530,
    GREATEST(4000, 3000) - 4000, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 530
WHERE @repair_custom_race_cities AND `c`.`race` = 8 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(400 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 8 AND `r`.`faction` = 911;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 911,
    GREATEST(400, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 911
WHERE @repair_custom_race_cities AND `c`.`race` = 8 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(4000 + `r`.`standing`, 3000) - 4000,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 9 AND `r`.`faction` = 76;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 76,
    GREATEST(4000, 3000) - 4000, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 76
WHERE @repair_custom_race_cities AND `c`.`race` = 9 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(500 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 9 AND `r`.`faction` = 68;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 68,
    GREATEST(500, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 68
WHERE @repair_custom_race_cities AND `c`.`race` = 9 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(3100 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 9 AND `r`.`faction` = 81;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 81,
    GREATEST(3100, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 81
WHERE @repair_custom_race_cities AND `c`.`race` = 9 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(3100 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 9 AND `r`.`faction` = 530;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 530,
    GREATEST(3100, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 530
WHERE @repair_custom_race_cities AND `c`.`race` = 9 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(400 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 9 AND `r`.`faction` = 911;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 911,
    GREATEST(400, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 911
WHERE @repair_custom_race_cities AND `c`.`race` = 9 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(500 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 10 AND `r`.`faction` = 76;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 76,
    GREATEST(500, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 76
WHERE @repair_custom_race_cities AND `c`.`race` = 10 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(3100 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 10 AND `r`.`faction` = 68;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 68,
    GREATEST(3100, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 68
WHERE @repair_custom_race_cities AND `c`.`race` = 10 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(500 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 10 AND `r`.`faction` = 81;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 81,
    GREATEST(500, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 81
WHERE @repair_custom_race_cities AND `c`.`race` = 10 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(500 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 10 AND `r`.`faction` = 530;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 530,
    GREATEST(500, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 530
WHERE @repair_custom_race_cities AND `c`.`race` = 10 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(4000 + `r`.`standing`, 3000) - 4000,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 10 AND `r`.`faction` = 911;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 911,
    GREATEST(4000, 3000) - 4000, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 911
WHERE @repair_custom_race_cities AND `c`.`race` = 10 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(3100 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 11 AND `r`.`faction` = 72;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 72,
    GREATEST(3100, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 72
WHERE @repair_custom_race_cities AND `c`.`race` = 11 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(3100 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 11 AND `r`.`faction` = 47;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 47,
    GREATEST(3100, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 47
WHERE @repair_custom_race_cities AND `c`.`race` = 11 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(3100 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 11 AND `r`.`faction` = 69;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 69,
    GREATEST(3100, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 69
WHERE @repair_custom_race_cities AND `c`.`race` = 11 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(3100 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 11 AND `r`.`faction` = 54;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 54,
    GREATEST(3100, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 54
WHERE @repair_custom_race_cities AND `c`.`race` = 11 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(4000 + `r`.`standing`, 3000) - 4000,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 11 AND `r`.`faction` = 930;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 930,
    GREATEST(4000, 3000) - 4000, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 930
WHERE @repair_custom_race_cities AND `c`.`race` = 11 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(3100 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 14 AND `r`.`faction` = 72;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 72,
    GREATEST(3100, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 72
WHERE @repair_custom_race_cities AND `c`.`race` = 14 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(3100 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 14 AND `r`.`faction` = 47;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 47,
    GREATEST(3100, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 47
WHERE @repair_custom_race_cities AND `c`.`race` = 14 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(3100 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 14 AND `r`.`faction` = 69;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 69,
    GREATEST(3100, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 69
WHERE @repair_custom_race_cities AND `c`.`race` = 14 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(3100 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 14 AND `r`.`faction` = 54;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 54,
    GREATEST(3100, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 54
WHERE @repair_custom_race_cities AND `c`.`race` = 14 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(4000 + `r`.`standing`, 3000) - 4000,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 14 AND `r`.`faction` = 930;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 930,
    GREATEST(4000, 3000) - 4000, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 930
WHERE @repair_custom_race_cities AND `c`.`race` = 14 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(3100 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 17 AND `r`.`faction` = 76;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 76,
    GREATEST(3100, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 76
WHERE @repair_custom_race_cities AND `c`.`race` = 17 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(500 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 17 AND `r`.`faction` = 68;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 68,
    GREATEST(500, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 68
WHERE @repair_custom_race_cities AND `c`.`race` = 17 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(4000 + `r`.`standing`, 3000) - 4000,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 17 AND `r`.`faction` = 81;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 81,
    GREATEST(4000, 3000) - 4000, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 81
WHERE @repair_custom_race_cities AND `c`.`race` = 17 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(3100 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 17 AND `r`.`faction` = 530;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 530,
    GREATEST(3100, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 530
WHERE @repair_custom_race_cities AND `c`.`race` = 17 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(400 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 17 AND `r`.`faction` = 911;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 911,
    GREATEST(400, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 911
WHERE @repair_custom_race_cities AND `c`.`race` = 17 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(3100 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 22 AND `r`.`faction` = 72;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 72,
    GREATEST(3100, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 72
WHERE @repair_custom_race_cities AND `c`.`race` = 22 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(3100 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 22 AND `r`.`faction` = 47;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 47,
    GREATEST(3100, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 47
WHERE @repair_custom_race_cities AND `c`.`race` = 22 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(4000 + `r`.`standing`, 3000) - 4000,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 22 AND `r`.`faction` = 69;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 69,
    GREATEST(4000, 3000) - 4000, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 69
WHERE @repair_custom_race_cities AND `c`.`race` = 22 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(3100 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 22 AND `r`.`faction` = 54;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 54,
    GREATEST(3100, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 54
WHERE @repair_custom_race_cities AND `c`.`race` = 22 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(3000 + `r`.`standing`, 3000) - 3000,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 22 AND `r`.`faction` = 930;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 930,
    GREATEST(3000, 3000) - 3000, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 930
WHERE @repair_custom_race_cities AND `c`.`race` = 22 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(3100 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 23 AND `r`.`faction` = 72;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 72,
    GREATEST(3100, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 72
WHERE @repair_custom_race_cities AND `c`.`race` = 23 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(3100 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 23 AND `r`.`faction` = 47;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 47,
    GREATEST(3100, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 47
WHERE @repair_custom_race_cities AND `c`.`race` = 23 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(4000 + `r`.`standing`, 3000) - 4000,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 23 AND `r`.`faction` = 69;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 69,
    GREATEST(4000, 3000) - 4000, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 69
WHERE @repair_custom_race_cities AND `c`.`race` = 23 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(3100 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 23 AND `r`.`faction` = 54;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 54,
    GREATEST(3100, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 54
WHERE @repair_custom_race_cities AND `c`.`race` = 23 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(3000 + `r`.`standing`, 3000) - 3000,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 23 AND `r`.`faction` = 930;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 930,
    GREATEST(3000, 3000) - 3000, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 930
WHERE @repair_custom_race_cities AND `c`.`race` = 23 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(4000 + `r`.`standing`, 3000) - 4000,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 24 AND `r`.`faction` = 76;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 76,
    GREATEST(4000, 3000) - 4000, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 76
WHERE @repair_custom_race_cities AND `c`.`race` = 24 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(500 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 24 AND `r`.`faction` = 68;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 68,
    GREATEST(500, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 68
WHERE @repair_custom_race_cities AND `c`.`race` = 24 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(3100 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 24 AND `r`.`faction` = 81;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 81,
    GREATEST(3100, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 81
WHERE @repair_custom_race_cities AND `c`.`race` = 24 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(3100 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 24 AND `r`.`faction` = 530;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 530,
    GREATEST(3100, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 530
WHERE @repair_custom_race_cities AND `c`.`race` = 24 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(400 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 24 AND `r`.`faction` = 911;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 911,
    GREATEST(400, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 911
WHERE @repair_custom_race_cities AND `c`.`race` = 24 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(4000 + `r`.`standing`, 3000) - 4000,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 25 AND `r`.`faction` = 72;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 72,
    GREATEST(4000, 3000) - 4000, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 72
WHERE @repair_custom_race_cities AND `c`.`race` = 25 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(3100 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 25 AND `r`.`faction` = 47;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 47,
    GREATEST(3100, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 47
WHERE @repair_custom_race_cities AND `c`.`race` = 25 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(3100 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 25 AND `r`.`faction` = 69;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 69,
    GREATEST(3100, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 69
WHERE @repair_custom_race_cities AND `c`.`race` = 25 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(3100 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 25 AND `r`.`faction` = 54;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 54,
    GREATEST(3100, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 54
WHERE @repair_custom_race_cities AND `c`.`race` = 25 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(3000 + `r`.`standing`, 3000) - 3000,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 25 AND `r`.`faction` = 930;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 930,
    GREATEST(3000, 3000) - 3000, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 930
WHERE @repair_custom_race_cities AND `c`.`race` = 25 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(4000 + `r`.`standing`, 3000) - 4000,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 26 AND `r`.`faction` = 76;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 76,
    GREATEST(4000, 3000) - 4000, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 76
WHERE @repair_custom_race_cities AND `c`.`race` = 26 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(500 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 26 AND `r`.`faction` = 68;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 68,
    GREATEST(500, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 68
WHERE @repair_custom_race_cities AND `c`.`race` = 26 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(3100 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 26 AND `r`.`faction` = 81;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 81,
    GREATEST(3100, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 81
WHERE @repair_custom_race_cities AND `c`.`race` = 26 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(3100 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 26 AND `r`.`faction` = 530;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 530,
    GREATEST(3100, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 530
WHERE @repair_custom_race_cities AND `c`.`race` = 26 AND `r`.`guid` IS NULL;
UPDATE `character_reputation` AS `r` INNER JOIN `characters` AS `c`
    ON `c`.`guid` = `r`.`guid` SET
    `r`.`standing` = GREATEST(400 + `r`.`standing`, 3000) - 3100,
    `r`.`flags` = (`r`.`flags` | 17) & 65521
WHERE @repair_custom_race_cities AND `c`.`race` = 26 AND `r`.`faction` = 911;
REPLACE INTO `character_reputation` (`guid`, `faction`, `standing`, `flags`)
SELECT `c`.`guid`, 911,
    GREATEST(400, 3000) - 3100, 17
FROM `characters` AS `c` LEFT JOIN `character_reputation` AS `r`
    ON `r`.`guid` = `c`.`guid` AND `r`.`faction` = 911
WHERE @repair_custom_race_cities AND `c`.`race` = 26 AND `r`.`guid` IS NULL;
-- A standalone import also records completion; the normal updater fills the file hash.
REPLACE INTO `updates` (`name`, `hash`, `state`)
SELECT 'rev_20260929230000_playable_race_city_friendliness_zz_custom.sql', '', 'RELEASED'
WHERE @repair_custom_race_cities;
COMMIT;
    -- Original reviewed migration ends.
    COMMIT;
    UPDATE `fta_release_updates` SET status='APPLIED',applied_at=CURRENT_TIMESTAMP WHERE release_id='fta_20261020_v1_cumulative' AND name='Sql/rev_20260929230000_playable_race_city_friendliness_zz_custom.sql';
    COMMIT;
END$$
CALL `fta_auto_20261020_09`()$$
DROP PROCEDURE `fta_auto_20261020_09`$$
DELIMITER ;
SET SESSION sql_mode = @FTA_WRAPPER_OLD_SQL_MODE;
