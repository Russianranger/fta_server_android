-- Seed of Corruption begins at level 20. Apply with matching DBCs and rebuilt worldserver.
-- Keep cast and detonation ranks aligned: the aura script looks up damage by cast rank.
DELETE FROM `spell_ranks` WHERE `first_spell_id` IN (601345, 601347, 601416, 601418);
DELETE FROM `spell_ranks` WHERE `spell_id` IN (601345, 601346, 601347, 601348, 601349, 601350, 601351);
DELETE FROM `spell_ranks` WHERE `spell_id` IN (601416, 601417, 601418, 601419, 601420, 601421, 601422);
DELETE FROM `spell_ranks` WHERE `spell_id` IN (27243, 47835, 47836, 27285, 47833, 47834);
INSERT INTO `spell_ranks` (`first_spell_id`, `spell_id`, `rank`) VALUES
(601347, 601347, 1),
(601347, 601348, 2),
(601347, 601349, 3),
(601347, 601350, 4),
(601347, 601351, 5),
(601347, 27243, 6),
(601347, 47835, 7),
(601347, 47836, 8),
(601418, 601418, 1),
(601418, 601419, 2),
(601418, 601420, 3),
(601418, 601421, 4),
(601418, 601422, 5),
(601418, 27285, 6),
(601418, 47833, 7),
(601418, 47834, 8);

-- Catalog 32 is the starter trainer; the level-20 spell belongs to the full catalog 31.
DELETE FROM `trainer_spell` WHERE `SpellId` IN (601345, 601346, 601416, 601417);
UPDATE `trainer_spell` SET `ReqLevel` = 20, `ReqAbility1` = 0, `ReqAbility2` = 0, `ReqAbility3` = 0
WHERE `SpellId` = 601347;

-- Negative IDs bind the whole rank chain, so move both bindings to their new roots.
DELETE FROM `spell_script_names` WHERE `spell_id` IN (-601345, -601346, -601416, -601417,
601345, 601346, 601416, 601417);
DELETE FROM `spell_script_names` WHERE `spell_id` = -601347 AND `ScriptName` = 'spell_warl_seed_of_corruption_dummy';
DELETE FROM `spell_script_names` WHERE `spell_id` = -601418 AND `ScriptName` = 'spell_warl_seed_of_corruption_damage';
INSERT INTO `spell_script_names` (`spell_id`, `ScriptName`) VALUES
(-601347, 'spell_warl_seed_of_corruption_dummy'),
(-601418, 'spell_warl_seed_of_corruption_damage');

DELETE FROM `spell_proc` WHERE `SpellId` IN (601345, 601346, 601416, 601417);
DELETE FROM `spell_proc` WHERE `SpellId` IN (-601345, -601346, -601416, -601417, -601347);
INSERT INTO `spell_proc` (`SpellId`, `SchoolMask`, `SpellFamilyName`, `SpellFamilyMask0`, `SpellFamilyMask1`,
`SpellFamilyMask2`, `ProcFlags`, `SpellTypeMask`, `SpellPhaseMask`, `HitMask`, `AttributesMask`,
`DisableEffectsMask`, `ProcsPerMinute`, `Chance`, `Cooldown`, `Charges`) VALUES
(-601347, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0);

DELETE FROM `spell_bonus_data` WHERE `entry` IN (601345, 601346, 601416, 601417, 601347, 601418);
INSERT INTO `spell_bonus_data` (`entry`, `direct_bonus`, `dot_bonus`, `ap_bonus`, `ap_dot_bonus`, `comments`) VALUES
(601347, 0, 0.25, 0, 0, 'Warlock - Seed of Corruption DOT'),
(601418, 0.2129, 0, 0, 0, 'Warlock - Seed of Corruption DD');

-- Current spell_scripts and DBC overrides have no Seed rows; discard any retired-ID residue.
DELETE FROM `spell_scripts` WHERE `id` IN (601345, 601346, 601416, 601417);
DELETE FROM `spell_dbc` WHERE `ID` IN (601345, 601346, 601416, 601417);
DELETE FROM `playercreateinfo_spell_custom` WHERE `Spell` IN (601345, 601346, 601416, 601417);
