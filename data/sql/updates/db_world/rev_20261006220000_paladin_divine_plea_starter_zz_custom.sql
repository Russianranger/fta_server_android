-- Every supported paladin race starts with Divine Plea when a new character is created.
DELETE FROM `playercreateinfo_spell_custom` WHERE `racemask` = 0 AND `classmask` = 2 AND `Spell` = 54428;
INSERT INTO `playercreateinfo_spell_custom` (`racemask`, `classmask`, `Spell`, `Note`) VALUES
(0, 2, 54428, 'Paladin - Divine Plea (level 1 starter; all supported races)');

-- Retain the redundant trainer option, lowering only its existing level-71 entries.
UPDATE `trainer_spell` SET `ReqLevel` = 60 WHERE `SpellId` = 54428 AND `ReqLevel` = 71;
