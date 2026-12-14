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
DROP PROCEDURE IF EXISTS `fta_auto_20261020_17`$$
CREATE PROCEDURE `fta_auto_20261020_17`()
migration: BEGIN
    DECLARE previous_hash varchar(64) DEFAULT NULL;
    DECLARE previous_status varchar(16) DEFAULT NULL;
    DECLARE legacy_hash varchar(40) DEFAULT NULL;
    DECLARE legacy_count int DEFAULT 0;
    DECLARE EXIT HANDLER FOR SQLEXCEPTION BEGIN ROLLBACK; RESIGNAL; END;
    IF EXISTS (SELECT 1 FROM `fta_release_updates` WHERE name='Sql/rev_20261014120000_account_challenge_rewards_zz_custom.sql' AND once_only=1
        AND (sha256 <> 'e41d2e3c7c1d7ea78b426b921c3b007482d9303bc23e89ce9ac14822731085ef' OR status <> 'APPLIED')) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='FTA migration requires review: rev_20261014120000_account_challenge_rewards_zz_custom.sql';
    END IF;
    IF EXISTS (SELECT 1 FROM `fta_release_updates` WHERE name='Sql/rev_20261014120000_account_challenge_rewards_zz_custom.sql'
        AND sha256='e41d2e3c7c1d7ea78b426b921c3b007482d9303bc23e89ce9ac14822731085ef' AND status='APPLIED') THEN
        LEAVE migration;
    END IF;
    SELECT COUNT(*), MAX(COALESCE(hash,'')) INTO legacy_count, legacy_hash FROM `updates` WHERE name='rev_20261014120000_account_challenge_rewards_zz_custom.sql';
    IF legacy_count > 0 THEN
        IF legacy_hash <> '' AND UPPER(legacy_hash) NOT IN ('3DC18BFA9C5739B0272F7B19B0C8EBAABA3FDD83') THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='FTA migration requires review: rev_20261014120000_account_challenge_rewards_zz_custom.sql';
        END IF;
        INSERT INTO `fta_release_updates` (release_id,name,sha256,status,once_only,applied_at) VALUES ('fta_20261020_v1_cumulative','Sql/rev_20261014120000_account_challenge_rewards_zz_custom.sql','e41d2e3c7c1d7ea78b426b921c3b007482d9303bc23e89ce9ac14822731085ef','APPLIED',1,CURRENT_TIMESTAMP);
        LEAVE migration;
    END IF;
    INSERT INTO `fta_release_updates` (release_id,name,sha256,status,once_only,applied_at) VALUES ('fta_20261020_v1_cumulative','Sql/rev_20261014120000_account_challenge_rewards_zz_custom.sql','e41d2e3c7c1d7ea78b426b921c3b007482d9303bc23e89ce9ac14822731085ef','APPLYING',1,NULL);
    COMMIT;
    -- Original reviewed migration begins.
-- Account rewards are a separate monotonic ledger. Character runs and escrow remain untouched.
CREATE TABLE IF NOT EXISTS `account_leveling_challenge_rewards` (
    `account` INT UNSIGNED NOT NULL,
    `completed_azeroth` INT UNSIGNED NOT NULL DEFAULT 0,
    `stack_azeroth` TINYINT UNSIGNED NOT NULL DEFAULT 0,
    `completed_outland` INT UNSIGNED NOT NULL DEFAULT 0,
    `stack_outland` TINYINT UNSIGNED NOT NULL DEFAULT 0,
    `completed_northrend` INT UNSIGNED NOT NULL DEFAULT 0,
    `stack_northrend` TINYINT UNSIGNED NOT NULL DEFAULT 0,
    `mastery` INT UNSIGNED NOT NULL DEFAULT 0,
    `full_stack` TINYINT UNSIGNED NOT NULL DEFAULT 0,
    PRIMARY KEY (`account`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Prepared startup statements must be usable before the optional module's OnStartup hook.
-- Matches its existing storage schema; this does not change or clear an installed bank.
CREATE TABLE IF NOT EXISTS `mod_reagent_bank_account` (
    `account_id` INT UNSIGNED NOT NULL DEFAULT 0,
    `guid` INT UNSIGNED NOT NULL DEFAULT 0,
    `item_entry` INT UNSIGNED NOT NULL,
    `item_subclass` INT UNSIGNED NOT NULL,
    `amount` INT UNSIGNED NOT NULL DEFAULT 0,
    PRIMARY KEY (`account_id`, `guid`, `item_entry`),
    KEY `idx_mod_reagent_bank_owner_subclass` (`account_id`, `guid`, `item_subclass`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
    -- Original reviewed migration ends.
    COMMIT;
    UPDATE `fta_release_updates` SET status='APPLIED',applied_at=CURRENT_TIMESTAMP WHERE release_id='fta_20261020_v1_cumulative' AND name='Sql/rev_20261014120000_account_challenge_rewards_zz_custom.sql';
    COMMIT;
END$$
CALL `fta_auto_20261020_17`()$$
DROP PROCEDURE `fta_auto_20261020_17`$$
DELIMITER ;
SET SESSION sql_mode = @FTA_WRAPPER_OLD_SQL_MODE;
