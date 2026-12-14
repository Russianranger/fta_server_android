-- Mail proficiency is learned before starting outfits are equipped.
-- A zero race mask includes every supported Shaman race and future additions.
-- Keep other classes' grants and the existing trainer progression unchanged.
DELETE FROM `playercreateinfo_spell_custom` WHERE `classmask` = 64 AND `Spell` = 8737;
INSERT INTO `playercreateinfo_spell_custom` (`racemask`, `classmask`, `Spell`, `Note`) VALUES
(0, 64, 8737, 'Mail - all Shaman races at character creation');
