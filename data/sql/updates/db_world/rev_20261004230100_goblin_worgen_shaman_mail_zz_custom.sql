-- Goblin (race 9) and Worgen (race 22) shamans need the same starting mail proficiency as other shamans.
-- Mask 2097408 = (1 << 8) | (1 << 21); class mask 64 = Shaman; spell 8737 = Mail.
-- Player creation learns custom starting spells before attempting to equip the starting outfit.
-- Resetting spells also restores this proficiency through the same engine path.
DELETE FROM `playercreateinfo_spell_custom`
WHERE `racemask` = 2097408 AND `classmask` = 64 AND `Spell` = 8737;
INSERT INTO `playercreateinfo_spell_custom` (`racemask`, `classmask`, `Spell`, `Note`) VALUES
(2097408, 64, 8737, 'Mail - Goblin and Worgen Shaman starter proficiency');
