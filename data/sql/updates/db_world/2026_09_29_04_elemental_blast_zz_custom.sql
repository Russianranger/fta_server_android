-- Elemental Blast: every supported new Shaman starts with the public spell; helpers and set bonuses remain ungranted.
DELETE FROM `playercreateinfo_spell_custom` WHERE `racemask` = 0 AND `classmask` = 64 AND `Spell` = 89088;
INSERT INTO `playercreateinfo_spell_custom` (`racemask`, `classmask`, `Spell`, `Note`) VALUES
(0, 64, 89088, 'Shaman - Elemental Blast (level 1 starter; all supported races)');

DELETE FROM `spell_script_names` WHERE `spell_id` IN (89088, 80088, 870811);
INSERT INTO `spell_script_names` (`spell_id`, `ScriptName`) VALUES
(89088, 'spell_sha_elemental_blast'),
(80088, 'spell_sha_elemental_blast_impact'),
(870811, 'spell_sha_elemental_blast_t25_cooldown');

-- The primary missile owns 150% of Lava Burst's raw budget. Cosmetic missiles add no damage or scaling.
DELETE FROM `spell_bonus_data` WHERE `entry` IN (89088, 80088, 88088, 88089);
INSERT INTO `spell_bonus_data` (`entry`, `direct_bonus`, `dot_bonus`, `ap_bonus`, `ap_dot_bonus`, `comments`) VALUES
(89088, 0, 0, 0, 0, 'Shaman - Elemental Blast (cast and missile launcher)'),
(80088, 0.8565, 0, 0, 0, 'Shaman - Elemental Blast (one complete elemental impact)'),
(88088, 0, 0, 0, 0, 'Shaman - Elemental Blast (Frost cosmetic missile)'),
(88089, 0, 0, 0, 0, 'Shaman - Elemental Blast (Nature cosmetic missile)');

-- Existing cast-time and cost auras consume their charge/stack on the public spell, never the damage helper.
UPDATE `spell_proc` SET `SpellFamilyMask2` = `SpellFamilyMask2` | 32768
WHERE `SpellId` IN (16166, 16246, 53817);

DELETE FROM `spell_proc` WHERE `SpellId` = 870811;
INSERT INTO `spell_proc` (`SpellId`, `SchoolMask`, `SpellFamilyName`, `SpellFamilyMask0`, `SpellFamilyMask1`,
`SpellFamilyMask2`, `ProcFlags`, `SpellTypeMask`, `SpellPhaseMask`, `HitMask`, `AttributesMask`,
`DisableEffectsMask`, `ProcsPerMinute`, `Chance`, `Cooldown`, `Charges`) VALUES
(870811, 4, 11, 0, 4096, 0, 65536, 1, 2, 3, 0, 0, 0, 100, 0, 0);
