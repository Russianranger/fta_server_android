-- Hall of Thanes: recommended level 13, minimum entry level 10; no upper manual-entry limit.
-- Client/server DBCs supply matching map, area and dungeon-finder level data.
UPDATE `dungeon_access_template`
SET `min_level` = 10, `max_level` = 0,
    `comment` = 'Hall of Thanes - level 13, minimum level 10, five players, normal difficulty'
WHERE `id` = 203 AND `map_id` = 903 AND `difficulty` = 0;
