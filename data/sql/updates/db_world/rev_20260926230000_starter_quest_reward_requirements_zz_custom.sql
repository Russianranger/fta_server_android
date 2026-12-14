-- Custom starting-zone quest rewards: cloaks use cloth proficiency for every class/race.
-- Preserve appearance, stats, armor, binding, quest selection and all real armor/weapon proficiencies.
UPDATE `item_template` SET `subclass` = 1
WHERE `class` = 4 AND `InventoryType` = 16 AND `entry` IN
(360003, 360011, 360019, 360024, 360032, 360040, 360053, 360061,
 360069, 360074, 360082, 360090, 360103, 360111, 360119, 360124,
 360132, 360140, 360145, 360153, 360161, 360174, 360182, 360190);

-- These 192 added rewards belong to 96 starter quests; the quests already gate acquisition.
UPDATE `item_template` SET `RequiredLevel` = 0 WHERE `entry` BETWEEN 360000 AND 360191;
