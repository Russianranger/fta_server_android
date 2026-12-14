-- Clients cached the wardrobes with Lock 0. Refresh WDB data on their next worldserver connection.
-- Preserve any newer cache revision from subsequent content updates.
UPDATE `version` SET `cache_id` = 18 WHERE `cache_id` < 18;
