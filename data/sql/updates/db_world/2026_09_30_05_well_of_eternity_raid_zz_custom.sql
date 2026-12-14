-- Well of Eternity: empty level 70, ten-player raid for custom population.
-- Client/server Map.dbc and MapDifficulty.dbc define map 939 and its player cap.
-- Entry is on verified walkable ground at Z 181.119; teleport one unit above it.
DELETE FROM `instance_template` WHERE `map` = 939;
INSERT INTO `instance_template` (`map`, `parent`, `script`, `allowMount`) VALUES
(939, 1, '', 1);

DELETE FROM `dungeon_access_template` WHERE `map_id` = 939 AND `difficulty` = 0;
INSERT INTO `dungeon_access_template`
(`id`, `map_id`, `difficulty`, `min_level`, `max_level`, `min_avg_item_level`, `comment`) VALUES
(201, 939, 0, 70, 0, 0, 'Well of Eternity - level 70, 10-player raid');

DELETE FROM `game_tele` WHERE `id` = 2027;
INSERT INTO `game_tele` (`id`, `position_x`, `position_y`, `position_z`, `orientation`, `map`, `name`) VALUES
(2027, 3334.50, -4891.40, 182.00, 1.57, 939, 'WellOfEternityRaid');
