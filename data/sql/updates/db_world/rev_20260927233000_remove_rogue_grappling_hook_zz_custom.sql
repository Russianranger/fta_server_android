-- Import into the world database with worldserver stopped, then restart worldserver.
-- Remove Grappling Hook (100192) from every race's Rogue starter spells.
-- Rogue class mask is 8; zero means all playable classes (1535), not no classes.
START TRANSACTION;

DELETE FROM `playercreateinfo_spell_custom` WHERE `Spell` = 100192 AND `classmask` = 8;

-- Preserve other classes in shared rows without colliding with an existing primary key.
DELETE `source` FROM `playercreateinfo_spell_custom` AS `source`
INNER JOIN `playercreateinfo_spell_custom` AS `keep`
    ON `keep`.`racemask` = `source`.`racemask` AND `keep`.`Spell` = `source`.`Spell`
    AND `keep`.`classmask` = (`source`.`classmask` & ~8)
WHERE `source`.`Spell` = 100192 AND (`source`.`classmask` & 8) <> 0;

UPDATE `playercreateinfo_spell_custom` SET `classmask` = `classmask` & ~8
WHERE `Spell` = 100192 AND (`classmask` & 8) <> 0;

DELETE `source` FROM `playercreateinfo_spell_custom` AS `source`
INNER JOIN `playercreateinfo_spell_custom` AS `keep`
    ON `keep`.`racemask` = `source`.`racemask` AND `keep`.`Spell` = `source`.`Spell`
    AND `keep`.`classmask` = 1527
WHERE `source`.`Spell` = 100192 AND `source`.`classmask` = 0;

UPDATE `playercreateinfo_spell_custom` SET `classmask` = 1527
WHERE `Spell` = 100192 AND `classmask` = 0;

-- Remove only Rogue spell buttons, not items or macros with the same numeric ID.
DELETE FROM `playercreateinfo_action` WHERE `class` = 4 AND `action` = 100192 AND `type` = 0;

COMMIT;
