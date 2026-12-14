-- Remove only Shaman (class mask 64) from plate proficiency. Mail remains unchanged.
-- Delete Shaman-only rows before clearing the bit: zero means all classes in creation data.
DELETE FROM `playercreateinfo_skills` WHERE `skill` = 293 AND `classMask` = 64;
UPDATE `playercreateinfo_skills` SET `classMask` = IF(`classMask` = 0, 1471, `classMask` & ~64),
    `comment` = REPLACE(`comment`, ', Shaman', '')
WHERE `skill` = 293 AND (`classMask` = 0 OR (`classMask` & 64) <> 0);

DELETE FROM `playercreateinfo_spell_custom` WHERE `Spell` = 750 AND `classmask` = 64;
UPDATE `playercreateinfo_spell_custom` SET `classmask` = IF(`classmask` = 0, 1471, `classmask` & ~64),
    `Note` = REPLACE(`Note`, ', Shaman', '')
WHERE `Spell` = 750 AND (`classmask` = 0 OR (`classmask` & 64) <> 0);

-- Keep optional SQL DBC overrides consistent with the supplied client/server DBCs.
DELETE FROM `skillraceclassinfo_dbc` WHERE `SkillID` = 293 AND `ClassMask` = 64;
UPDATE `skillraceclassinfo_dbc` SET `ClassMask` = IF(`ClassMask` = 0, 1471, `ClassMask` & ~64)
WHERE `SkillID` = 293 AND (`ClassMask` = 0 OR (`ClassMask` & 64) <> 0);

DELETE FROM `skilllineability_dbc` WHERE (`SkillLine` = 293 OR `Spell` = 750) AND `ClassMask` = 64;
UPDATE `skilllineability_dbc` SET `ClassMask` = IF(`ClassMask` = 0, 1471, `ClassMask` & ~64)
WHERE (`SkillLine` = 293 OR `Spell` = 750) AND (`ClassMask` = 0 OR (`ClassMask` & 64) <> 0);

-- Preserve warrior/paladin trainers and remove any custom Shaman trainer grants.
DELETE `ts` FROM `trainer_spell` AS `ts`
INNER JOIN `trainer` AS `t` ON `t`.`Id` = `ts`.`TrainerId`
WHERE `ts`.`SpellId` = 750 AND `t`.`Type` = 0 AND `t`.`Requirement` = 7;
