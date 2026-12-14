-- FRESH FULL REPACK / MATCHING DATABASE SEED ONLY. Never copy this marker to an older realm.
-- Current seed content is already compatible. Register its release baseline without resetting player data.
SET NAMES utf8mb4;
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
DROP PROCEDURE IF EXISTS `fta_seed_20261020_world`$$
CREATE PROCEDURE `fta_seed_20261020_world`()
BEGIN
    IF NOT EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema=DATABASE() AND table_name='mod_warcraftxl_go_template_size_history') THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='FTA full-seed marker cannot be used to update an older database';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema=DATABASE() AND table_name='world_discovery_template') THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='FTA full-seed marker cannot be used to update an older database';
    END IF;
    INSERT IGNORE INTO `fta_release_updates` (release_id,name,sha256,status,once_only,applied_at) VALUES ('fta_20261020_v1_cumulative','Sql/fta_20261020_world_schema_zz_custom.sql','55f05d2d81989a3a619299728f5926c5583e73a0449e597785eaac411a222c9b','APPLIED',1,CURRENT_TIMESTAMP);
    INSERT IGNORE INTO `fta_release_updates` (release_id,name,sha256,status,once_only,applied_at) VALUES ('fta_20261020_v1_cumulative','Sql/fta_20261020_cumulative_world_zz_custom.sql','934ccc7f018ba34a24ca1e0875aed8e6999accfd17d59c8ed3091f71bdc616fb','APPLIED',1,CURRENT_TIMESTAMP);
END$$
CALL `fta_seed_20261020_world`()$$
DROP PROCEDURE `fta_seed_20261020_world`$$
DELIMITER ;
