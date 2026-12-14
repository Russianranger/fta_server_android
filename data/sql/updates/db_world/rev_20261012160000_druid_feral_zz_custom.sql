-- Native DBCs supply the spell definitions. Preserve existing scripts and unrelated proc/trainer rows.
DELETE FROM `spell_script_names` WHERE `spell_id` = -6807 AND `ScriptName` = 'spell_dru_maul_tooth_and_claw';
DELETE FROM `spell_script_names` WHERE `spell_id` = -779 AND `ScriptName` = 'spell_dru_swipe_bleed';
DELETE FROM `spell_script_names` WHERE `spell_id` = 979631 AND `ScriptName` = 'spell_dru_tooth_and_claw_debuff';
DELETE FROM `spell_script_names` WHERE `spell_id` = 979632 AND `ScriptName` = 'spell_dru_tooth_and_claw_absorb';
DELETE FROM `spell_script_names` WHERE `spell_id` = 979633 AND `ScriptName` = 'spell_dru_swipe_bleed_aura';
INSERT INTO `spell_script_names` (`spell_id`, `ScriptName`) VALUES
(-6807, 'spell_dru_maul_tooth_and_claw'),
(-779, 'spell_dru_swipe_bleed'),
(979631, 'spell_dru_tooth_and_claw_debuff'),
(979632, 'spell_dru_tooth_and_claw_absorb'),
(979633, 'spell_dru_swipe_bleed_aura');

-- Only the new dummy effect procs. Fear reduction and the Cat absorb remain passive.
DELETE FROM `spell_proc` WHERE `SpellId` IN (-33851, 979631);
INSERT INTO `spell_proc` (`SpellId`, `SchoolMask`, `SpellFamilyName`, `SpellFamilyMask0`, `SpellFamilyMask1`,
    `SpellFamilyMask2`, `ProcFlags`, `SpellTypeMask`, `SpellPhaseMask`, `HitMask`, `AttributesMask`,
    `DisableEffectsMask`, `ProcsPerMinute`, `Chance`, `Cooldown`, `Charges`) VALUES
(-33851, 0, 0, 0, 0, 0, 20, 1, 2, 1027, 0, 3, 0, 100, 0, 0),
(979631, 0, 0, 0, 0, 0, 4, 0, 0, 1027, 0, 0, 0, 100, 0, 0);

-- The shared Druid class trainer catalog serves every starting area and capital trainer.
DELETE FROM `trainer_spell` WHERE `TrainerId` = 33 AND `SpellId` = 979634;
INSERT INTO `trainer_spell` (`TrainerId`, `SpellId`, `MoneyCost`, `ReqSkillLine`, `ReqSkillRank`,
    `ReqAbility1`, `ReqAbility2`, `ReqAbility3`, `ReqLevel`, `VerifiedBuild`) VALUES
(33, 979634, 300, 0, 0, 0, 0, 0, 10, 12340);
