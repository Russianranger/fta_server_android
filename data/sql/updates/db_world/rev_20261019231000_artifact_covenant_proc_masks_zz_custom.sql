-- Taken-damage procs do not use spell type/phase masks; keep the shield row warning-free.
UPDATE `spell_proc`
SET `SpellTypeMask` = 0, `SpellPhaseMask` = 0
WHERE `SpellId` = 901612;
