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
DROP PROCEDURE IF EXISTS `fta_auto_20261020_04`$$
CREATE PROCEDURE `fta_auto_20261020_04`()
migration: BEGIN
    DECLARE previous_hash varchar(64) DEFAULT NULL;
    DECLARE previous_status varchar(16) DEFAULT NULL;
    DECLARE legacy_hash varchar(40) DEFAULT NULL;
    DECLARE legacy_count int DEFAULT 0;
    DECLARE EXIT HANDLER FOR SQLEXCEPTION BEGIN ROLLBACK; RESIGNAL; END;
    IF EXISTS (SELECT 1 FROM `fta_release_updates` WHERE name='Sql/rev_1790632001_class_retired_ranks_zz_custom.sql' AND once_only=1
        AND (sha256 <> '7b021dc5612ba819b1a1671e9ab6314ccc07f3e9be5332899511d7568346ef36' OR status <> 'APPLIED')) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='FTA migration requires review: rev_1790632001_class_retired_ranks_zz_custom.sql';
    END IF;
    IF EXISTS (SELECT 1 FROM `fta_release_updates` WHERE name='Sql/rev_1790632001_class_retired_ranks_zz_custom.sql'
        AND sha256='7b021dc5612ba819b1a1671e9ab6314ccc07f3e9be5332899511d7568346ef36' AND status='APPLIED') THEN
        LEAVE migration;
    END IF;
    SELECT COUNT(*), MAX(COALESCE(hash,'')) INTO legacy_count, legacy_hash FROM `updates` WHERE name='rev_1790632001_class_retired_ranks_zz_custom.sql';
    IF legacy_count > 0 THEN
        IF legacy_hash <> '' AND UPPER(legacy_hash) NOT IN ('2252BBA8B7DD6B67201D8699A68D1CAF4CD75ED2') THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='FTA migration requires review: rev_1790632001_class_retired_ranks_zz_custom.sql';
        END IF;
        INSERT INTO `fta_release_updates` (release_id,name,sha256,status,once_only,applied_at) VALUES ('fta_20261020_v1_cumulative','Sql/rev_1790632001_class_retired_ranks_zz_custom.sql','7b021dc5612ba819b1a1671e9ab6314ccc07f3e9be5332899511d7568346ef36','APPLIED',1,CURRENT_TIMESTAMP);
        LEAVE migration;
    END IF;
    INSERT INTO `fta_release_updates` (release_id,name,sha256,status,once_only,applied_at) VALUES ('fta_20261020_v1_cumulative','Sql/rev_1790632001_class_retired_ranks_zz_custom.sql','7b021dc5612ba819b1a1671e9ab6314ccc07f3e9be5332899511d7568346ef36','APPLYING',1,NULL);
    COMMIT;
    -- Original reviewed migration begins.
-- Apply while worldserver is stopped, after the Seed and Warlock cleanup migrations.
-- Remove retired ranks across all specs; preserve retained spells and non-spell action buttons.
DELETE FROM `character_spell` WHERE `spell` IN (601300, 601301, 601307, 601308, 601309, 601310);
DELETE FROM `character_spell` WHERE `spell` IN (601315, 601316, 601317, 601318, 601319, 601324);
DELETE FROM `character_spell` WHERE `spell` IN (601325, 601331, 601332, 601333, 601360, 601361);
DELETE FROM `character_spell` WHERE `spell` IN (601362, 601366, 601367, 601372, 601373, 601374);
DELETE FROM `character_spell` WHERE `spell` IN (601375, 601380, 601381, 601382, 601384, 601385);
DELETE FROM `character_spell` WHERE `spell` IN (601391, 601392, 601393, 601400, 601401, 601402);
DELETE FROM `character_spell` WHERE `spell` IN (601403, 601408, 601409, 601410, 601411, 601412);
DELETE FROM `character_spell` WHERE `spell` IN (601431, 601432, 601433, 601435, 601436);
DELETE FROM `character_action` WHERE `type` = 0 AND `action` IN (601300, 601301, 601307, 601308, 601309, 601310);
DELETE FROM `character_action` WHERE `type` = 0 AND `action` IN (601315, 601316, 601317, 601318, 601319, 601324);
DELETE FROM `character_action` WHERE `type` = 0 AND `action` IN (601325, 601331, 601332, 601333, 601360, 601361);
DELETE FROM `character_action` WHERE `type` = 0 AND `action` IN (601362, 601366, 601367, 601372, 601373, 601374);
DELETE FROM `character_action` WHERE `type` = 0 AND `action` IN (601375, 601380, 601381, 601382, 601384, 601385);
DELETE FROM `character_action` WHERE `type` = 0 AND `action` IN (601391, 601392, 601393, 601400, 601401, 601402);
DELETE FROM `character_action` WHERE `type` = 0 AND `action` IN (601403, 601408, 601409, 601410, 601411, 601412);
DELETE FROM `character_action` WHERE `type` = 0 AND `action` IN (601431, 601432, 601433, 601435, 601436);
DELETE FROM `character_aura` WHERE `spell` IN (601300, 601301, 601307, 601308, 601309, 601310);
DELETE FROM `character_aura` WHERE `spell` IN (601315, 601316, 601317, 601318, 601319, 601324);
DELETE FROM `character_aura` WHERE `spell` IN (601325, 601331, 601332, 601333, 601360, 601361);
DELETE FROM `character_aura` WHERE `spell` IN (601362, 601366, 601367, 601372, 601373, 601374);
DELETE FROM `character_aura` WHERE `spell` IN (601375, 601380, 601381, 601382, 601384, 601385);
DELETE FROM `character_aura` WHERE `spell` IN (601391, 601392, 601393, 601400, 601401, 601402);
DELETE FROM `character_aura` WHERE `spell` IN (601403, 601408, 601409, 601410, 601411, 601412);
DELETE FROM `character_aura` WHERE `spell` IN (601431, 601432, 601433, 601435, 601436);
DELETE FROM `character_spell_cooldown` WHERE `spell` IN (601300, 601301, 601307, 601308, 601309, 601310);
DELETE FROM `character_spell_cooldown` WHERE `spell` IN (601315, 601316, 601317, 601318, 601319, 601324);
DELETE FROM `character_spell_cooldown` WHERE `spell` IN (601325, 601331, 601332, 601333, 601360, 601361);
DELETE FROM `character_spell_cooldown` WHERE `spell` IN (601362, 601366, 601367, 601372, 601373, 601374);
DELETE FROM `character_spell_cooldown` WHERE `spell` IN (601375, 601380, 601381, 601382, 601384, 601385);
DELETE FROM `character_spell_cooldown` WHERE `spell` IN (601391, 601392, 601393, 601400, 601401, 601402);
DELETE FROM `character_spell_cooldown` WHERE `spell` IN (601403, 601408, 601409, 601410, 601411, 601412);
DELETE FROM `character_spell_cooldown` WHERE `spell` IN (601431, 601432, 601433, 601435, 601436);
    -- Original reviewed migration ends.
    COMMIT;
    UPDATE `fta_release_updates` SET status='APPLIED',applied_at=CURRENT_TIMESTAMP WHERE release_id='fta_20261020_v1_cumulative' AND name='Sql/rev_1790632001_class_retired_ranks_zz_custom.sql';
    COMMIT;
END$$
CALL `fta_auto_20261020_04`()$$
DROP PROCEDURE `fta_auto_20261020_04`$$
DELIMITER ;
SET SESSION sql_mode = @FTA_WRAPPER_OLD_SQL_MODE;
