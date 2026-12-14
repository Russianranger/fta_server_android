-- Marrowguard uses taken melee hit flags (40), which do not use spell phase filtering.
UPDATE `spell_proc` SET `SpellPhaseMask` = 0
WHERE `SpellId` = 970326 AND `ProcFlags` = 40 AND `SpellPhaseMask` = 2;
