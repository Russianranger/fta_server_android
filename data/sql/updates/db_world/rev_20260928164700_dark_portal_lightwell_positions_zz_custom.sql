-- Both existing Dark Portal support objects use the clickable Holy Lightwell model.
-- Keep separate entries so the first offers Aegis and the second offers Field Mending.
-- Charges, cooldown, gossip confirmation and saved raid state remain in the existing script.
UPDATE `gameobject_template` SET `name` = 'Expedition Lightwell', `displayId` = 6671, `size` = 1.2
WHERE `entry` = 68001 AND `ScriptName` = 'go_dark_portal_siege_supplies';

UPDATE `gameobject` SET `position_x` = -226.51, `position_y` = 1101.00, `position_z` = 41.71,
    `Comment` = 'Battle for the Dark Portal - Aegis Expedition Lightwell'
WHERE `guid` = 9100020 AND `map` = 901 AND `id` = 68001;

UPDATE `gameobject` SET `position_x` = -276.06, `position_y` = 1099.13, `position_z` = 42.08,
    `Comment` = 'Battle for the Dark Portal - Mending Expedition Lightwell'
WHERE `guid` = 9100021 AND `map` = 901 AND `id` = 68002;
