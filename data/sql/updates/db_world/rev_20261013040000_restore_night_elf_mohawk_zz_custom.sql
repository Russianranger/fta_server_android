-- Restore the Night Elf Mohawk (Mr. T) permanently at his eight original Wrath camps.
-- Positions and rotations: NeatElves/wotlk-ytdbdb, revision ac876fabbb2eac0e3f6d31c3b3438babb10072a4.
-- Source: Full_DB/YTDB_0.15.4_R667_cMaNGOS_R14092_RuDB_R74.sql.gz.
-- Reuse the existing NPCs, sleeping Frostsaber, tent, stone seat, and complete grenade gossip.
-- Only these custom spawn GUIDs are owned; the original timed promotion is not re-enabled.
START TRANSACTION;

DELETE FROM `creature` WHERE `guid` BETWEEN 9903100 AND 9903115 AND `id` IN (31111, 36778);
INSERT INTO `creature`
(`guid`, `id`, `map`, `spawnMask`, `phaseMask`, `equipment_id`, `position_x`, `position_y`, `position_z`,
 `orientation`, `spawntimesecs`, `wander_distance`, `MovementType`, `Comment`) VALUES
-- Azuremyst Isle - Night Elf Mohawk
(9903100, 31111, 530, 1, 1, 1,
    -4233.33007812, -13026.90039062, 0.12966099, 6.01990986,
    300, 0, 0, 'Mr. T restoration - Azuremyst Isle'),
-- Azuremyst Isle - Mighty Frostsaber
(9903101, 36778, 530, 1, 1, 0,
    -4243.75, -13018.90039062, 0.446619, 5.11906004,
    300, 0, 0, 'Mr. T restoration - Azuremyst Isle'),
-- Dun Morogh - Night Elf Mohawk
(9903102, 31111, 0, 1, 1, 1,
    -6250.25976562, 127.57700348, 431.32699585, 0.73620999,
    300, 0, 0, 'Mr. T restoration - Dun Morogh'),
-- Dun Morogh - Mighty Frostsaber
(9903103, 36778, 0, 1, 1, 0,
    -6253.35009766, 129.71200562, 431.60299683, 0.0175703,
    300, 0, 0, 'Mr. T restoration - Dun Morogh'),
-- Durotar - Night Elf Mohawk
(9903104, 31111, 1, 1, 1, 1,
    -682.99499512, -4729.66992188, 37.39580154, 5.06580019,
    300, 0, 0, 'Mr. T restoration - Durotar'),
-- Durotar - Mighty Frostsaber
(9903105, 36778, 1, 1, 1, 0,
    -679.6920166, -4727.72021484, 37.76129913, 4.6612401,
    300, 0, 0, 'Mr. T restoration - Durotar'),
-- Elwynn Forest - Night Elf Mohawk
(9903106, 31111, 0, 1, 1, 1,
    -9080.48046875, -62.24430084, 86.6115036, 2.21387005,
    300, 0, 0, 'Mr. T restoration - Elwynn Forest'),
-- Elwynn Forest - Mighty Frostsaber
(9903107, 36778, 0, 1, 1, 0,
    -9083.23046875, -64.57050323, 86.41570282, 1.58554995,
    300, 0, 0, 'Mr. T restoration - Elwynn Forest'),
-- Eversong Woods - Night Elf Mohawk
(9903108, 31111, 530, 1, 1, 1,
    9947.5703125, -6490.68994141, 8.40106964, 6.11345005,
    300, 0, 0, 'Mr. T restoration - Eversong Woods'),
-- Eversong Woods - Mighty Frostsaber
(9903109, 36778, 530, 1, 1, 0,
    9948.29003906, -6487.18994141, 8.5567503, 5.52048016,
    300, 0, 0, 'Mr. T restoration - Eversong Woods'),
-- Mulgore - Night Elf Mohawk
(9903110, 31111, 1, 1, 1, 1,
    -2951.2800293, 204.522995, 71.5684967, 4.78518009,
    300, 0, 0, 'Mr. T restoration - Mulgore'),
-- Mulgore - Mighty Frostsaber
(9903111, 36778, 1, 1, 1, 0,
    -2947.39990234, 205.39500427, 71.5931015, 3.85448003,
    300, 0, 0, 'Mr. T restoration - Mulgore'),
-- Teldrassil - Night Elf Mohawk
(9903112, 31111, 1, 1, 1, 1,
    10051.40039062, 570.29199219, 1320.5300293, 1.84316003,
    300, 0, 0, 'Mr. T restoration - Teldrassil'),
-- Teldrassil - Mighty Frostsaber
(9903113, 36778, 1, 1, 1, 0,
    10048.79980469, 568.86798096, 1320.16003418, 1.19519997,
    300, 0, 0, 'Mr. T restoration - Teldrassil'),
-- Tirisfal Glades - Night Elf Mohawk
(9903114, 31111, 0, 1, 1, 1,
    2221.12988281, 1156.91003418, 36.9720993, 2.63712001,
    300, 0, 0, 'Mr. T restoration - Tirisfal Glades'),
-- Tirisfal Glades - Mighty Frostsaber
(9903115, 36778, 0, 1, 1, 0,
    2219.04003906, 1154.25, 36.94810104, 1.72997999,
    300, 0, 0, 'Mr. T restoration - Tirisfal Glades');

-- The Azuremyst Mohawk fishes in the river; retain the source animation using the native fishing emote.
DELETE FROM `creature_addon` WHERE `guid` = 9903100;
INSERT INTO `creature_addon` (`guid`, `path_id`, `mount`, `bytes1`, `bytes2`, `emote`, `auras`) VALUES
(9903100, 0, 0, 0, 1, 379, NULL);

DELETE FROM `gameobject` WHERE `guid` BETWEEN 9903100 AND 9903115 AND `id` IN (201388, 182077);
INSERT INTO `gameobject`
(`guid`, `id`, `map`, `spawnMask`, `phaseMask`, `position_x`, `position_y`, `position_z`, `orientation`,
 `rotation0`, `rotation1`, `rotation2`, `rotation3`, `spawntimesecs`, `animprogress`, `state`, `Comment`) VALUES
-- Azuremyst Isle - Night Elf Tent
(9903100, 201388, 530, 1, 1, -4238.54003906,
    -13018.5, 0.50124598, 1.29024005, 0,
    0, 0.60129398, 0.79902798, 300, 255, 1, 'Mr. T restoration - Azuremyst Isle'),
-- Azuremyst Isle - Night Elf Stool
(9903101, 182077, 530, 1, 1, -4238.47998047,
    -13018.40039062, 0.50321102, 4.42397022, 0,
    0, 0.80138499, -0.598149, 300, 255, 1, 'Mr. T restoration - Azuremyst Isle'),
-- Dun Morogh - Night Elf Tent
(9903102, 201388, 0, 1, 1, -6252.83007812,
    125.9509964, 431.53601074, 3.77570009, 0,
    0, 0.950158, -0.311768, 300, 255, 1, 'Mr. T restoration - Dun Morogh'),
-- Dun Morogh - Night Elf Stool
(9903103, 182077, 0, 1, 1, -6252.18994141,
    126.25800323, 431.46798706, 0.63018101, 0,
    0, 0.309903, 0.95076799, 300, 255, 1, 'Mr. T restoration - Dun Morogh'),
-- Durotar - Night Elf Tent
(9903104, 201388, 1, 1, 1, -684.38702393,
    -4725.91992188, 37.26900101, 1.93206, 0,
    0, 0.82263499, 0.56857002, 300, 255, 1, 'Mr. T restoration - Durotar'),
-- Durotar - Night Elf Stool
(9903105, 182077, 1, 1, 1, -684.18499756,
    -4725.97021484, 37.27330017, 5.2660799, 0,
    0, 0.48691401, -0.87344998, 300, 255, 1, 'Mr. T restoration - Durotar'),
-- Elwynn Forest - Night Elf Tent
(9903106, 201388, 0, 1, 1, -9079.05957031,
    -64.63150024, 86.91649628, 5.30047989, 0,
    0, 0.47181901, -0.88169497, 300, 255, 1, 'Mr. T restoration - Elwynn Forest'),
-- Elwynn Forest - Night Elf Stool
(9903107, 182077, 0, 1, 1, -9079.4296875,
    -64.14849854, 86.84590149, 1.93113005, 0,
    0, 0.82237101, 0.56895202, 300, 255, 1, 'Mr. T restoration - Elwynn Forest'),
-- Eversong Woods - Night Elf Tent
(9903108, 201388, 530, 1, 1, 9944.37988281,
    -6489.58984375, 8.73939037, 2.90510011, 0,
    0, 0.99301702, 0.117971, 300, 255, 1, 'Mr. T restoration - Eversong Woods'),
-- Eversong Woods - Night Elf Stool
(9903109, 182077, 530, 1, 1, 9945.04003906,
    -6489.68994141, 8.6575098, 6.09774017, 0,
    0, 0.0925898, -0.995704, 300, 255, 1, 'Mr. T restoration - Eversong Woods'),
-- Mulgore - Night Elf Tent
(9903110, 201388, 1, 1, 1, -2951.55004883,
    208.03100586, 72.05190277, 1.69464004, 0,
    0, 0.74950898, 0.66199398, 300, 255, 1, 'Mr. T restoration - Mulgore'),
-- Mulgore - Night Elf Stool
(9903111, 182077, 1, 1, 1, -2951.63989258,
    207.30499268, 71.95130157, 4.9815402, 0,
    0, 0.60584098, -0.79558599, 300, 255, 1, 'Mr. T restoration - Mulgore'),
-- Teldrassil - Night Elf Tent
(9903112, 201388, 1, 1, 1, 10052.79980469,
    567.67498779, 1320.61999512, 5.05150986, 0,
    0, 0.57764298, -0.81629002, 300, 255, 1, 'Mr. T restoration - Teldrassil'),
-- Teldrassil - Night Elf Stool
(9903113, 182077, 1, 1, 1, 10052.70019531,
    568.09997559, 1320.59997559, 1.99082005, 0,
    0, 0.83898199, 0.544159, 300, 255, 1, 'Mr. T restoration - Teldrassil'),
-- Tirisfal Glades - Night Elf Tent
(9903114, 201388, 0, 1, 1, 2223.92993164,
    1155.16003418, 37.22439957, 5.65304995, 0,
    0, 0.309881, -0.95077503, 300, 255, 1, 'Mr. T restoration - Tirisfal Glades'),
-- Tirisfal Glades - Night Elf Stool
(9903115, 182077, 0, 1, 1, 2223.31005859,
    1155.36999512, 37.19120026, 2.55857992, 0,
    0, 0.95781201, 0.287395, 300, 255, 1, 'Mr. T restoration - Tirisfal Glades');

COMMIT;
