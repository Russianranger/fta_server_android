-- NPCBot route diversity first pass: Moonglade, Felwood and Winterspring (map 1).
-- Adds dry same-zone branch circuits and destination-specific pauses; no new spawn points.
-- Existing coordinates, levels, faction flags and links are preserved.
-- Ground-polygon corridors checked against installed mmap v20 / Detour v7 data.
-- Requires worldserver restart. No C++ rebuild or client update is required.

DELETE FROM `creature_template_npcbot_wander_nodes` WHERE `id` BETWEEN 64000 AND 64014 AND `name` LIKE 'FTA DV MG %';
INSERT INTO `creature_template_npcbot_wander_nodes`
    (`id`, `name`, `mapid`, `zoneid`, `areaid`, `minlevel`, `maxlevel`,
     `minwaittime`, `maxwaittime`, `proximity`, `flags`, `x`, `y`, `z`, `o`, `links`)
VALUES
(64000, 'FTA DV MG Nighthaven West Approach', 1, 493, 656, 46, 60,
    1000, 3000, 0, 0, 7703.9173, -2357.6021, 453.3079, 2.07365,
    '1199:0 64010:0 '),
(64001, 'FTA DV MG Herbalist Walk', 1, 493, 2361, 46, 60,
    8000, 18000, 0, 0, 7755.3502, -2435.6138, 486.9592, 0.58393,
    '64011:0 64002:0 '),
(64002, 'FTA DV MG Trade Supplies Walk', 1, 493, 2361, 46, 60,
    12000, 26000, 0, 0, 7860.7361, -2492.4911, 489.9065, 2.64669,
    '64001:0 64003:0 64009:0 '),
(64003, 'FTA DV MG Druid Gathering', 1, 493, 2361, 46, 60,
    14000, 30000, 0, 0, 7868.4554, -2576.2455, 487.2774, 1.66270,
    '64002:0 64004:0 '),
(64004, 'FTA DV MG Nighthaven South Walk', 1, 493, 2361, 46, 60,
    6000, 14000, 0, 0, 7798.3502, -2603.1577, 481.7545, 0.36654,
    '64003:0 64012:0 '),
(64005, 'FTA DV MG South Shore East', 1, 493, 656, 46, 60,
    6000, 14000, 0, 0, 7856.4905, -2750.7015, 467.0411, 0.25044,
    '64013:0 64014:0 '),
(64006, 'FTA DV MG South Shore Trail', 1, 493, 2363, 46, 60,
    1000, 3000, 0, 0, 7645.3796, -2850.1168, 459.2143, 0.29566,
    '64014:0 64007:0 '),
(64007, 'FTA DV MG West Shore Clearing', 1, 493, 656, 46, 60,
    10000, 22000, 0, 0, 7474.7362, -2771.2279, 462.6277, 5.85015,
    '64006:0 1200:0 1201:0 '),
(64008, 'FTA DV MG Shrine of Remulos Approach', 1, 493, 2362, 46, 60,
    14000, 28000, 0, 0, 7848.5958, -2210.1753, 472.9872, 3.12864,
    '1199:0 64009:0 '),
(64009, 'FTA DV MG Nighthaven North Walk', 1, 493, 2361, 46, 60,
    1000, 3000, 0, 0, 7889.2538, -2368.0262, 479.4284, 1.82289,
    '64008:0 64002:0 '),
(64010, 'FTA DV MG Path Connector 64010', 1, 493, 656, 46, 60,
    1000, 3000, 0, 0, 7725.2623, -2265.5437, 459.0293, 4.48455,
    '64000:0 64011:0 '),
(64011, 'FTA DV MG Path Connector 64011', 1, 493, 2361, 46, 60,
    1000, 3000, 0, 0, 7855.1748, -2369.6490, 470.7540, 2.46603,
    '64010:0 64001:0 '),
(64012, 'FTA DV MG Path Connector 64012', 1, 493, 2361, 46, 60,
    1000, 3000, 0, 0, 7942.1483, -2588.2016, 489.8799, 3.24523,
    '64004:0 64013:0 '),
(64013, 'FTA DV MG Path Connector 64013', 1, 493, 493, 46, 60,
    1000, 3000, 0, 0, 7984.7362, -2717.8945, 494.4719, 1.88808,
    '64012:0 64005:0 '),
(64014, 'FTA DV MG Path Connector 64014', 1, 493, 656, 46, 60,
    1000, 3000, 0, 0, 7797.0170, -2803.9296, 454.0861, 0.73004,
    '64005:0 64006:0 ');

DELETE FROM `creature_template_npcbot_wander_nodes` WHERE `id` BETWEEN 64100 AND 64101 AND `name` LIKE 'FTA DV FW %';
INSERT INTO `creature_template_npcbot_wander_nodes`
    (`id`, `name`, `mapid`, `zoneid`, `areaid`, `minlevel`, `maxlevel`,
     `minwaittime`, `maxwaittime`, `proximity`, `flags`, `x`, `y`, `z`, `o`, `links`)
VALUES
(64100, 'FTA DV FW Emerald Circle Upper Walk', 1, 361, 2479, 46, 56,
    1000, 3000, 0, 0, 3964.1227, -1256.1842, 247.5879, 5.29566,
    '1123:0 64101:0 '),
(64101, 'FTA DV FW Emerald Sanctuary Road Return', 1, 361, 2479, 46, 56,
    1000, 3000, 0, 0, 3992.9824, -1157.8948, 268.5793, 4.42680,
    '64100:0 1124:0 ');

DELETE FROM `creature_template_npcbot_wander_nodes` WHERE `id` BETWEEN 64200 AND 64206 AND `name` LIKE 'FTA DV WS %';
INSERT INTO `creature_template_npcbot_wander_nodes`
    (`id`, `name`, `mapid`, `zoneid`, `areaid`, `minlevel`, `maxlevel`,
     `minwaittime`, `maxwaittime`, `proximity`, `flags`, `x`, `y`, `z`, `o`, `links`)
VALUES
(64200, 'FTA DV WS Everlook North Walk', 1, 618, 2255, 53, 60,
    1000, 3000, 0, 0, 6715.7891, -4568.4209, 724.2831, 3.01554,
    '1218:0 64201:0 '),
(64201, 'FTA DV WS Everlook Stable Walk', 1, 618, 2255, 53, 60,
    8000, 18000, 0, 0, 6750.3942, -4631.0967, 721.8856, 2.07527,
    '64200:0 64202:0 '),
(64202, 'FTA DV WS Everlook Trade Walk', 1, 618, 2255, 53, 60,
    12000, 26000, 0, 0, 6770.2801, -4692.0350, 725.4530, 1.88623,
    '64201:0 64203:0 '),
(64203, 'FTA DV WS Everlook Inn Approach', 1, 618, 2255, 53, 60,
    14000, 30000, 0, 0, 6657.9380, -4673.5964, 721.6428, 6.12051,
    '64202:0 1239:0 56:0 '),
(64204, 'FTA DV WS Starfall Goods Clearing', 1, 618, 2253, 53, 60,
    10000, 20000, 0, 2, 7069.6488, -3964.3858, 746.3962, 5.15686,
    '1224:0 64206:0 '),
(64205, 'FTA DV WS Starfall North Clearing', 1, 618, 2253, 53, 60,
    8000, 18000, 0, 2, 7088.0112, -3831.8713, 738.4432, 5.77354,
    '64206:0 1223:0 '),
(64206, 'FTA DV WS Path Connector 64206', 1, 618, 2253, 53, 60,
    1000, 3000, 0, 2, 7146.3447, -3864.4736, 763.0605, 4.05770,
    '64204:0 64205:0 ');

-- Add only this migration's missing links; preserve every existing link and weight.
UPDATE `creature_template_npcbot_wander_nodes` SET `links` = IF(
    CONCAT(' ', `links`) LIKE '% 64203:%', `links`,
    CONCAT(RTRIM(`links`), ' 64203:0 '))
WHERE `id` = 56 AND `mapid` = 1 AND `zoneid` = 618;
UPDATE `creature_template_npcbot_wander_nodes` SET `links` = IF(
    CONCAT(' ', `links`) LIKE '% 64100:%', `links`,
    CONCAT(RTRIM(`links`), ' 64100:0 '))
WHERE `id` = 1123 AND `mapid` = 1 AND `zoneid` = 361;
UPDATE `creature_template_npcbot_wander_nodes` SET `links` = IF(
    CONCAT(' ', `links`) LIKE '% 64101:%', `links`,
    CONCAT(RTRIM(`links`), ' 64101:0 '))
WHERE `id` = 1124 AND `mapid` = 1 AND `zoneid` = 361;
UPDATE `creature_template_npcbot_wander_nodes` SET `links` = IF(
    CONCAT(' ', `links`) LIKE '% 64000:%', `links`,
    CONCAT(RTRIM(`links`), ' 64000:0 '))
WHERE `id` = 1199 AND `mapid` = 1 AND `zoneid` = 493;
UPDATE `creature_template_npcbot_wander_nodes` SET `links` = IF(
    CONCAT(' ', `links`) LIKE '% 64008:%', `links`,
    CONCAT(RTRIM(`links`), ' 64008:0 '))
WHERE `id` = 1199 AND `mapid` = 1 AND `zoneid` = 493;
UPDATE `creature_template_npcbot_wander_nodes` SET `links` = IF(
    CONCAT(' ', `links`) LIKE '% 64007:%', `links`,
    CONCAT(RTRIM(`links`), ' 64007:0 '))
WHERE `id` = 1200 AND `mapid` = 1 AND `zoneid` = 493;
UPDATE `creature_template_npcbot_wander_nodes` SET `links` = IF(
    CONCAT(' ', `links`) LIKE '% 64007:%', `links`,
    CONCAT(RTRIM(`links`), ' 64007:0 '))
WHERE `id` = 1201 AND `mapid` = 1 AND `zoneid` = 493;
UPDATE `creature_template_npcbot_wander_nodes` SET `links` = IF(
    CONCAT(' ', `links`) LIKE '% 64200:%', `links`,
    CONCAT(RTRIM(`links`), ' 64200:0 '))
WHERE `id` = 1218 AND `mapid` = 1 AND `zoneid` = 618;
UPDATE `creature_template_npcbot_wander_nodes` SET `links` = IF(
    CONCAT(' ', `links`) LIKE '% 64205:%', `links`,
    CONCAT(RTRIM(`links`), ' 64205:0 '))
WHERE `id` = 1223 AND `mapid` = 1 AND `zoneid` = 618;
UPDATE `creature_template_npcbot_wander_nodes` SET `links` = IF(
    CONCAT(' ', `links`) LIKE '% 64204:%', `links`,
    CONCAT(RTRIM(`links`), ' 64204:0 '))
WHERE `id` = 1224 AND `mapid` = 1 AND `zoneid` = 618;
UPDATE `creature_template_npcbot_wander_nodes` SET `links` = IF(
    CONCAT(' ', `links`) LIKE '% 64203:%', `links`,
    CONCAT(RTRIM(`links`), ' 64203:0 '))
WHERE `id` = 1239 AND `mapid` = 1 AND `zoneid` = 618;

-- Road connectors pause briefly; flightmasters, settlements and scenic stops linger longer.
UPDATE `creature_template_npcbot_wander_nodes` SET `minwaittime` = 12000, `maxwaittime` = 26000
WHERE `id` = 56 AND `mapid` = 1 AND `zoneid` = 618;
UPDATE `creature_template_npcbot_wander_nodes` SET `minwaittime` = 1000, `maxwaittime` = 3000
WHERE `id` = 1119 AND `mapid` = 1 AND `zoneid` = 361;
UPDATE `creature_template_npcbot_wander_nodes` SET `minwaittime` = 14000, `maxwaittime` = 30000
WHERE `id` = 1123 AND `mapid` = 1 AND `zoneid` = 361;
UPDATE `creature_template_npcbot_wander_nodes` SET `minwaittime` = 1000, `maxwaittime` = 3000
WHERE `id` = 1124 AND `mapid` = 1 AND `zoneid` = 361;
UPDATE `creature_template_npcbot_wander_nodes` SET `minwaittime` = 1000, `maxwaittime` = 3000
WHERE `id` = 1191 AND `mapid` = 1 AND `zoneid` = 361;
UPDATE `creature_template_npcbot_wander_nodes` SET `minwaittime` = 12000, `maxwaittime` = 26000
WHERE `id` = 1192 AND `mapid` = 1 AND `zoneid` = 361;
UPDATE `creature_template_npcbot_wander_nodes` SET `minwaittime` = 1000, `maxwaittime` = 3000
WHERE `id` = 1197 AND `mapid` = 1 AND `zoneid` = 493;
UPDATE `creature_template_npcbot_wander_nodes` SET `minwaittime` = 8000, `maxwaittime` = 18000
WHERE `id` = 1198 AND `mapid` = 1 AND `zoneid` = 493;
UPDATE `creature_template_npcbot_wander_nodes` SET `minwaittime` = 1000, `maxwaittime` = 3000
WHERE `id` = 1199 AND `mapid` = 1 AND `zoneid` = 493;
UPDATE `creature_template_npcbot_wander_nodes` SET `minwaittime` = 1000, `maxwaittime` = 3000
WHERE `id` = 1200 AND `mapid` = 1 AND `zoneid` = 493;
UPDATE `creature_template_npcbot_wander_nodes` SET `minwaittime` = 8000, `maxwaittime` = 18000
WHERE `id` = 1201 AND `mapid` = 1 AND `zoneid` = 493;
UPDATE `creature_template_npcbot_wander_nodes` SET `minwaittime` = 1000, `maxwaittime` = 3000
WHERE `id` = 1218 AND `mapid` = 1 AND `zoneid` = 618;
UPDATE `creature_template_npcbot_wander_nodes` SET `minwaittime` = 10000, `maxwaittime` = 22000
WHERE `id` = 1223 AND `mapid` = 1 AND `zoneid` = 618;
UPDATE `creature_template_npcbot_wander_nodes` SET `minwaittime` = 10000, `maxwaittime` = 22000
WHERE `id` = 1224 AND `mapid` = 1 AND `zoneid` = 618;
UPDATE `creature_template_npcbot_wander_nodes` SET `minwaittime` = 1000, `maxwaittime` = 3000
WHERE `id` = 1239 AND `mapid` = 1 AND `zoneid` = 618;
UPDATE `creature_template_npcbot_wander_nodes` SET `minwaittime` = 8000, `maxwaittime` = 18000
WHERE `id` = 1240 AND `mapid` = 1 AND `zoneid` = 618;
UPDATE `creature_template_npcbot_wander_nodes` SET `minwaittime` = 8000, `maxwaittime` = 18000
WHERE `id` = 1241 AND `mapid` = 1 AND `zoneid` = 618;
