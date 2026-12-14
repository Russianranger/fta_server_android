-- These spells must be learned before Player::Create validates the initial action buttons.
-- A zero race mask includes every supported and subsequently added race for these classes.
DELETE FROM `playercreateinfo_spell_custom` WHERE `classmask` = 2 AND `Spell` IN (35395, 100108);
INSERT INTO `playercreateinfo_spell_custom` (`racemask`, `classmask`, `Spell`, `Note`) VALUES
(0, 2, 35395, 'Crusader Strike - all Paladin races at character creation'),
(0, 2, 100108, 'Holy Leap - all Paladin races at character creation');

DELETE FROM `playercreateinfo_spell_custom` WHERE `classmask` = 64 AND `Spell` = 100112;
INSERT INTO `playercreateinfo_spell_custom` (`racemask`, `classmask`, `Spell`, `Note`) VALUES
(0, 64, 100112, 'Gust of Wind - all Shaman races at character creation');

-- Prefer clear main-bar slots; fall back to the first empty button without replacing another action.
-- Button IDs are zero-based. Wrath accepts buttons 0 through 143.
DROP TEMPORARY TABLE IF EXISTS `_starter_action_slots`;
CREATE TEMPORARY TABLE `_starter_action_slots` (
    `button` SMALLINT UNSIGNED NOT NULL,
    PRIMARY KEY (`button`)
) ENGINE=InnoDB;
DELETE FROM `_starter_action_slots`;
INSERT INTO `_starter_action_slots` (`button`) VALUES
(0), (1), (2), (3), (4), (5), (6), (7), (8), (9), (10), (11),
(12), (13), (14), (15), (16), (17), (18), (19), (20), (21), (22), (23),
(24), (25), (26), (27), (28), (29), (30), (31), (32), (33), (34), (35),
(36), (37), (38), (39), (40), (41), (42), (43), (44), (45), (46), (47),
(48), (49), (50), (51), (52), (53), (54), (55), (56), (57), (58), (59),
(60), (61), (62), (63), (64), (65), (66), (67), (68), (69), (70), (71),
(72), (73), (74), (75), (76), (77), (78), (79), (80), (81), (82), (83),
(84), (85), (86), (87), (88), (89), (90), (91), (92), (93), (94), (95),
(96), (97), (98), (99), (100), (101), (102), (103), (104), (105), (106), (107),
(108), (109), (110), (111), (112), (113), (114), (115), (116), (117), (118), (119),
(120), (121), (122), (123), (124), (125), (126), (127), (128), (129), (130), (131),
(132), (133), (134), (135), (136), (137), (138), (139), (140), (141), (142), (143);

-- Crusader Strike: Paladin main-bar slot 6.
-- Materialize the plan before insertion, including when the verification uses temporary action tables.
DROP TEMPORARY TABLE IF EXISTS `_starter_action_pending`;
CREATE TEMPORARY TABLE `_starter_action_pending` ENGINE=InnoDB AS
SELECT `free`.`race`, `free`.`class`,
    COALESCE(MIN(CASE WHEN `free`.`button` = 5 THEN `free`.`button` END), MIN(`free`.`button`)) AS `button`
FROM (
    SELECT `info`.`race`, `info`.`class`, `slots`.`button`
    FROM `playercreateinfo` AS `info`
    CROSS JOIN `_starter_action_slots` AS `slots`
    LEFT JOIN `playercreateinfo_action` AS `existing`
        ON `existing`.`race` = `info`.`race` AND `existing`.`class` = `info`.`class`
    WHERE `info`.`class` = 2
    GROUP BY `info`.`race`, `info`.`class`, `slots`.`button`
    HAVING SUM(IF(`existing`.`button` = `slots`.`button`
        AND NOT (`existing`.`button` = 5 AND `existing`.`action` = 35395 AND `existing`.`type` = 0), 1, 0)) = 0
        AND SUM(IF(`existing`.`action` = 35395 AND `existing`.`type` = 0
            AND `existing`.`button` <> 5, 1, 0)) = 0
) AS `free`
GROUP BY `free`.`race`, `free`.`class`;

-- Planned buttons are empty or already contain this exact requested action.
DELETE FROM `playercreateinfo_action` WHERE (`race`, `class`, `button`) IN (SELECT * FROM `_starter_action_pending`);
INSERT INTO `playercreateinfo_action` (`race`, `class`, `button`, `action`, `type`)
SELECT `race`, `class`, `button`, 35395, 0 FROM `_starter_action_pending`;

-- Holy Leap: Paladin main-bar slot 7.
-- Materialize the plan before insertion, including when the verification uses temporary action tables.
DROP TEMPORARY TABLE IF EXISTS `_starter_action_pending`;
CREATE TEMPORARY TABLE `_starter_action_pending` ENGINE=InnoDB AS
SELECT `free`.`race`, `free`.`class`,
    COALESCE(MIN(CASE WHEN `free`.`button` = 6 THEN `free`.`button` END), MIN(`free`.`button`)) AS `button`
FROM (
    SELECT `info`.`race`, `info`.`class`, `slots`.`button`
    FROM `playercreateinfo` AS `info`
    CROSS JOIN `_starter_action_slots` AS `slots`
    LEFT JOIN `playercreateinfo_action` AS `existing`
        ON `existing`.`race` = `info`.`race` AND `existing`.`class` = `info`.`class`
    WHERE `info`.`class` = 2
    GROUP BY `info`.`race`, `info`.`class`, `slots`.`button`
    HAVING SUM(IF(`existing`.`button` = `slots`.`button`
        AND NOT (`existing`.`button` = 6 AND `existing`.`action` = 100108 AND `existing`.`type` = 0), 1, 0)) = 0
        AND SUM(IF(`existing`.`action` = 100108 AND `existing`.`type` = 0
            AND `existing`.`button` <> 6, 1, 0)) = 0
) AS `free`
GROUP BY `free`.`race`, `free`.`class`;

-- Planned buttons are empty or already contain this exact requested action.
DELETE FROM `playercreateinfo_action` WHERE (`race`, `class`, `button`) IN (SELECT * FROM `_starter_action_pending`);
INSERT INTO `playercreateinfo_action` (`race`, `class`, `button`, `action`, `type`)
SELECT `race`, `class`, `button`, 100108, 0 FROM `_starter_action_pending`;

-- Gust of Wind: Shaman main-bar slot 6.
-- Materialize the plan before insertion, including when the verification uses temporary action tables.
DROP TEMPORARY TABLE IF EXISTS `_starter_action_pending`;
CREATE TEMPORARY TABLE `_starter_action_pending` ENGINE=InnoDB AS
SELECT `free`.`race`, `free`.`class`,
    COALESCE(MIN(CASE WHEN `free`.`button` = 5 THEN `free`.`button` END), MIN(`free`.`button`)) AS `button`
FROM (
    SELECT `info`.`race`, `info`.`class`, `slots`.`button`
    FROM `playercreateinfo` AS `info`
    CROSS JOIN `_starter_action_slots` AS `slots`
    LEFT JOIN `playercreateinfo_action` AS `existing`
        ON `existing`.`race` = `info`.`race` AND `existing`.`class` = `info`.`class`
    WHERE `info`.`class` = 7
    GROUP BY `info`.`race`, `info`.`class`, `slots`.`button`
    HAVING SUM(IF(`existing`.`button` = `slots`.`button`
        AND NOT (`existing`.`button` = 5 AND `existing`.`action` = 100112 AND `existing`.`type` = 0), 1, 0)) = 0
        AND SUM(IF(`existing`.`action` = 100112 AND `existing`.`type` = 0
            AND `existing`.`button` <> 5, 1, 0)) = 0
) AS `free`
GROUP BY `free`.`race`, `free`.`class`;

-- Planned buttons are empty or already contain this exact requested action.
DELETE FROM `playercreateinfo_action` WHERE (`race`, `class`, `button`) IN (SELECT * FROM `_starter_action_pending`);
INSERT INTO `playercreateinfo_action` (`race`, `class`, `button`, `action`, `type`)
SELECT `race`, `class`, `button`, 100112, 0 FROM `_starter_action_pending`;

-- Beginner's Glider: main-bar slot 9 for every supported race/class pair.
-- Materialize the plan before insertion, including when the verification uses temporary action tables.
DROP TEMPORARY TABLE IF EXISTS `_starter_action_pending`;
CREATE TEMPORARY TABLE `_starter_action_pending` ENGINE=InnoDB AS
SELECT `free`.`race`, `free`.`class`,
    COALESCE(MIN(CASE WHEN `free`.`button` = 8 THEN `free`.`button` END), MIN(`free`.`button`)) AS `button`
FROM (
    SELECT `info`.`race`, `info`.`class`, `slots`.`button`
    FROM `playercreateinfo` AS `info`
    CROSS JOIN `_starter_action_slots` AS `slots`
    LEFT JOIN `playercreateinfo_action` AS `existing`
        ON `existing`.`race` = `info`.`race` AND `existing`.`class` = `info`.`class`
    GROUP BY `info`.`race`, `info`.`class`, `slots`.`button`
    HAVING SUM(IF(`existing`.`button` = `slots`.`button`
        AND NOT (`existing`.`button` = 8 AND `existing`.`action` = 981316 AND `existing`.`type` = 128), 1, 0)) = 0
        AND SUM(IF(`existing`.`action` = 981316 AND `existing`.`type` = 128
            AND `existing`.`button` <> 8, 1, 0)) = 0
) AS `free`
GROUP BY `free`.`race`, `free`.`class`;

-- Planned buttons are empty or already contain this exact requested action.
DELETE FROM `playercreateinfo_action` WHERE (`race`, `class`, `button`) IN (SELECT * FROM `_starter_action_pending`);
INSERT INTO `playercreateinfo_action` (`race`, `class`, `button`, `action`, `type`)
SELECT `race`, `class`, `button`, 981316, 128 FROM `_starter_action_pending`;

DROP TEMPORARY TABLE `_starter_action_pending`;
DROP TEMPORARY TABLE `_starter_action_slots`;
