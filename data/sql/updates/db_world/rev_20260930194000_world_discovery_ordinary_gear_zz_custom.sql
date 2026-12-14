-- Ordinary discovery boots and Cataclysm quest chest armor may be collected at multiple saved placements.
-- Account binding, unique-equipped flags, stats, effects and unique weapon/trinket limits are preserved.
UPDATE `item_template` SET `maxcount` = 0, `flagsCustom` = `flagsCustom` & ~8
WHERE `entry` IN (57386, 57398, 57530, 57579, 58912, 59090, 59106, 60899, 60934, 61114,
    60709, 57202, 57206, 57390, 57478, 57531, 57580, 58913, 59088, 60896,
    57828, 56845, 62942, 63154, 63185, 63670, 62956, 64523, 64603, 65351,
    990540, 990541, 990542, 990543, 990544)
    AND `class` = 4;
