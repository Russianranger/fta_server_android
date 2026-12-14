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
DROP PROCEDURE IF EXISTS `fta_seed_20261020_characters`$$
CREATE PROCEDURE `fta_seed_20261020_characters`()
BEGIN
    IF NOT EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema=DATABASE() AND table_name='account_leveling_challenge_rewards') THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='FTA full-seed marker cannot be used to update an older database';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema=DATABASE() AND table_name='character_leveling_challenges') THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='FTA full-seed marker cannot be used to update an older database';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema=DATABASE() AND table_name='character_world_discovery') THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='FTA full-seed marker cannot be used to update an older database';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema=DATABASE() AND table_name='custom_elf_arcane_r5_migration') THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='FTA full-seed marker cannot be used to update an older database';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema=DATABASE() AND table_name='custom_elf_paired_r7_migration') THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='FTA full-seed marker cannot be used to update an older database';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema=DATABASE() AND table_name='custom_ip_pending_progression_zz_custom') THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='FTA full-seed marker cannot be used to update an older database';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema=DATABASE() AND table_name='custom_transmogrification_eye_halo') THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='FTA full-seed marker cannot be used to update an older database';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema=DATABASE() AND table_name='mod_npcbot_paperdoll_consumable_receipt') THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='FTA full-seed marker cannot be used to update an older database';
    END IF;
    INSERT IGNORE INTO `fta_release_updates` (release_id,name,sha256,status,once_only,applied_at) VALUES ('fta_20261020_v1_cumulative','Sql/fta_20261020_characters_schema_zz_custom.sql','7791a40f37e62b12aed39151f27ad75bd8bb672c4962cbc0c5da124f2f114ea3','APPLIED',1,CURRENT_TIMESTAMP);
    INSERT IGNORE INTO `fta_release_updates` (release_id,name,sha256,status,once_only,applied_at) VALUES ('fta_20261020_v1_cumulative','Sql/2026_09_28_00_npcbot_consumable_integrity_zz_custom.sql','df0b7e4fd504c19e8fd339107cb600e455d3b5cdb49ec4a5655ef9e849c86ad6','APPLIED',1,CURRENT_TIMESTAMP);
    INSERT IGNORE INTO `fta_release_updates` (release_id,name,sha256,status,once_only,applied_at) VALUES ('fta_20261020_v1_cumulative','Sql/rev_1790630001_seed_retired_ranks_cleanup_zz_custom.sql','db23caad58db54d4f7c5e7437234b1064c986fad6bcaab5563182f7970ed5c32','APPLIED',1,CURRENT_TIMESTAMP);
    INSERT IGNORE INTO `fta_release_updates` (release_id,name,sha256,status,once_only,applied_at) VALUES ('fta_20261020_v1_cumulative','Sql/rev_1790631001_warlock_retired_ranks_zz_custom.sql','60ca0dda7b10a34158ecf897c46be93126c6e3b494a43f05d7e7dd95afbd28a7','APPLIED',1,CURRENT_TIMESTAMP);
    INSERT IGNORE INTO `fta_release_updates` (release_id,name,sha256,status,once_only,applied_at) VALUES ('fta_20261020_v1_cumulative','Sql/rev_1790632001_class_retired_ranks_zz_custom.sql','7b021dc5612ba819b1a1671e9ab6314ccc07f3e9be5332899511d7568346ef36','APPLIED',1,CURRENT_TIMESTAMP);
    INSERT IGNORE INTO `fta_release_updates` (release_id,name,sha256,status,once_only,applied_at) VALUES ('fta_20261020_v1_cumulative','Sql/rev_20260927210000_remove_shaman_plate_zz_custom.sql','3b295f5da73fdc8d6c553f62162eae9c3d09930ecff1686e38f6e6bd8cc28dfa','APPLIED',1,CURRENT_TIMESTAMP);
    INSERT IGNORE INTO `fta_release_updates` (release_id,name,sha256,status,once_only,applied_at) VALUES ('fta_20261020_v1_cumulative','Sql/rev_20260927233000_remove_rogue_grappling_hook_zz_custom.sql','7cdbbd235ff45dd65e4c706073a2424f297bdf05272efe5ea5d0a6caeacc517e','APPLIED',1,CURRENT_TIMESTAMP);
    INSERT IGNORE INTO `fta_release_updates` (release_id,name,sha256,status,once_only,applied_at) VALUES ('fta_20261020_v1_cumulative','Sql/rev_20260929020000_worldforged_bind_existing_zz_custom.sql','8f94174aeb42473272efac48a36cbd6d92b6c2e13672957c043900a6847ebe3d','APPLIED',1,CURRENT_TIMESTAMP);
    INSERT IGNORE INTO `fta_release_updates` (release_id,name,sha256,status,once_only,applied_at) VALUES ('fta_20261020_v1_cumulative','Sql/rev_20260929120000_world_discovery_claims_zz_custom.sql','417de58361c7c2c6fff86dd7af4339b2053bd3d5cc9be5fb3b80baf50d432ab5','APPLIED',1,CURRENT_TIMESTAMP);
    INSERT IGNORE INTO `fta_release_updates` (release_id,name,sha256,status,once_only,applied_at) VALUES ('fta_20261020_v1_cumulative','Sql/rev_20260929230000_playable_race_city_friendliness_zz_custom.sql','fca9a085374b76c45f3a41060caced769499097ae5b0c9277b9917ab744be078','APPLIED',1,CURRENT_TIMESTAMP);
    INSERT IGNORE INTO `fta_release_updates` (release_id,name,sha256,status,once_only,applied_at) VALUES ('fta_20261020_v1_cumulative','Sql/rev_20260930194000_world_discovery_guid_claims_zz_custom.sql','7b2c4c60a421d4b6001defdd2f5d154b345dc5fa9225012ca09d0c23381020f8','APPLIED',1,CURRENT_TIMESTAMP);
    INSERT IGNORE INTO `fta_release_updates` (release_id,name,sha256,status,once_only,applied_at) VALUES ('fta_20261020_v1_cumulative','Sql/rev_20261004095100_tigers_fury_rank_cleanup_zz_custom.sql','b512b885b7707f6e18b5b174362038acda81cca02572728d4a7dd04197be6f73','APPLIED',1,CURRENT_TIMESTAMP);
    INSERT IGNORE INTO `fta_release_updates` (release_id,name,sha256,status,once_only,applied_at) VALUES ('fta_20261020_v1_cumulative','Sql/rev_20261004120000_leveling_challenges_zz_custom.sql','e195764a1f94a2b343dcba28e006570dc39299b8e34477489bbd8b370ed6d305','APPLIED',1,CURRENT_TIMESTAMP);
    INSERT IGNORE INTO `fta_release_updates` (release_id,name,sha256,status,once_only,applied_at) VALUES ('fta_20261020_v1_cumulative','Sql/rev_20261004230200_goblin_worgen_shaman_mail_zz_custom.sql','72a06f65771f9be6e143908a3e2755f86119dcc68034503210bf79a37ecb408b','APPLIED',1,CURRENT_TIMESTAMP);
    INSERT IGNORE INTO `fta_release_updates` (release_id,name,sha256,status,once_only,applied_at) VALUES ('fta_20261020_v1_cumulative','Sql/rev_2026100501_remove_smart_judgement_zz_custom.sql','622273e2c6011efb24f1fb881c9653f25ac59eb447c3355caafeefeafdaa360b','APPLIED',1,CURRENT_TIMESTAMP);
    INSERT IGNORE INTO `fta_release_updates` (release_id,name,sha256,status,once_only,applied_at) VALUES ('fta_20261020_v1_cumulative','Sql/rev_20261006145000_eye_halo_preference_zz_custom.sql','f5a237709a4146d327b536bf072ffa61b5b6105fa8b8a9cf30f4d030bd5b8b18','APPLIED',1,CURRENT_TIMESTAMP);
    INSERT IGNORE INTO `fta_release_updates` (release_id,name,sha256,status,once_only,applied_at) VALUES ('fta_20261020_v1_cumulative','Sql/rev_20261006162000_ip_pending_progression_zz_custom.sql','82ed0dd68e8f36061077effd6b6aaf8b752b093ddd7d8a307fdd1602570b1751','APPLIED',1,CURRENT_TIMESTAMP);
    INSERT IGNORE INTO `fta_release_updates` (release_id,name,sha256,status,once_only,applied_at) VALUES ('fta_20261020_v1_cumulative','Sql/rev_20261014120000_account_challenge_rewards_zz_custom.sql','e41d2e3c7c1d7ea78b426b921c3b007482d9303bc23e89ce9ac14822731085ef','APPLIED',1,CURRENT_TIMESTAMP);
    INSERT IGNORE INTO `fta_release_updates` (release_id,name,sha256,status,once_only,applied_at) VALUES ('fta_20261020_v1_cumulative','Sql/rev_20261019010000_blood_elf_hair_palette_zz_custom.sql','a5fb8885bca938498dea79ad491f6e23d0c8fbad6781355e60ea216ff9d077fe','APPLIED',1,CURRENT_TIMESTAMP);
    INSERT IGNORE INTO `fta_release_updates` (release_id,name,sha256,status,once_only,applied_at) VALUES ('fta_20261020_v1_cumulative','Sql/fta_20261020_all_player_talent_reset_zz_custom.sql','b4c72124666fe750cf2345c4402515dd3ebe12da1d0a3e3210750a7e3e03d99e','APPLIED',1,CURRENT_TIMESTAMP);
END$$
CALL `fta_seed_20261020_characters`()$$
DROP PROCEDURE `fta_seed_20261020_characters`$$
DELIMITER ;
