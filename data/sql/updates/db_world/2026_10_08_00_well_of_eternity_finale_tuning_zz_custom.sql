-- Well of Eternity: +25% hostile health, larger council, faster and stronger spell impacts.
-- Fixed values preserve idempotency. Noncombat story actors, eyes, and bomb helpers retain their health.
START TRANSACTION;

UPDATE `creature_template` SET `HealthModifier` = CASE `entry`
    WHEN 939001 THEN 280.047435760
    WHEN 939002 THEN 353.040847778
    WHEN 939003 THEN 527.148132324
    WHEN 939004 THEN 107.076959610
    WHEN 939011 THEN 11.314580441
    WHEN 939012 THEN 11.189576387
    WHEN 939013 THEN 14.397019148
    WHEN 939014 THEN 11.314580441
    WHEN 939015 THEN 6.262525320
    WHEN 939016 THEN 33.875339031
    WHEN 939021 THEN 43.554005623
    WHEN 939022 THEN 43.554005623
    WHEN 939023 THEN 43.554005623
    WHEN 939024 THEN 5.367878675
    WHEN 939026 THEN 11.314580441
    WHEN 939033 THEN 11.314580441
    WHEN 939034 THEN 11.314580441
    WHEN 939035 THEN 5.367878675
    WHEN 939037 THEN 11.314580441
    WHEN 939038 THEN 11.189576387
    WHEN 939039 THEN 11.189576387
    WHEN 939040 THEN 3.729858696
    ELSE `HealthModifier` END
WHERE `entry` IN (
    939001, 939002, 939003, 939004, 939011, 939012, 939013, 939014, 939015, 939016, 939021, 939022,
    939023, 939024, 939026, 939033, 939034, 939035, 939037, 939038, 939039, 939040);

UPDATE `creature` SET `curhealth` = CASE `guid`
    WHEN 9390001 THEN 2125000
    WHEN 9390002 THEN 1875000
    WHEN 9390003 THEN 4000000
    WHEN 9390018 THEN 106250
    WHEN 9390019 THEN 106250
    WHEN 9390020 THEN 56250
    WHEN 9390021 THEN 106250
    WHEN 9390022 THEN 56250
    WHEN 9390023 THEN 106250
    WHEN 9390024 THEN 56250
    WHEN 9390025 THEN 106250
    WHEN 9390026 THEN 106250
    WHEN 9390027 THEN 106250
    WHEN 9390028 THEN 56250
    WHEN 9390029 THEN 106250
    WHEN 9390030 THEN 81250
    WHEN 9390031 THEN 81250
    WHEN 9390032 THEN 56250
    WHEN 9390033 THEN 81250
    WHEN 9390034 THEN 56250
    WHEN 9390035 THEN 56250
    WHEN 9390036 THEN 56250
    WHEN 9390037 THEN 81250
    WHEN 9390038 THEN 81250
    WHEN 9390039 THEN 81250
    WHEN 9390040 THEN 81250
    ELSE `curhealth` END
WHERE `map` = 939 AND `id` IN (
    939001, 939002, 939003, 939004, 939011, 939012, 939013, 939014, 939015, 939016, 939021, 939022,
    939023, 939024, 939026, 939033, 939034, 939035, 939037, 939038, 939039, 939040);

UPDATE `creature_template_model` SET `DisplayScale` = 1.4
WHERE `CreatureID` IN (939021, 939022, 939023);

-- These private spell copies do not change native spells or the C'Thun encounter.
UPDATE `spell_dbc` SET `EffectBasePoints_2` = 699 WHERE `ID` = 939109;
UPDATE `spell_dbc` SET `SpellVisualID_1` = 0 WHERE `ID` = 939115;
UPDATE `spell_dbc` SET `CastingTimeIndex` = 3 WHERE `ID` IN (939119, 939120);
UPDATE `spell_dbc` SET `EffectBasePoints_1` = 2499 WHERE `ID` = 939121;
UPDATE `spell_dbc` SET `EffectBasePoints_1` = 2749 WHERE `ID` = 939122;
UPDATE `spell_dbc` SET `EffectBasePoints_1` = 5624 WHERE `ID` = 939123;
UPDATE `spell_dbc` SET `DurationIndex` = 32 WHERE `ID` = 939126;
UPDATE `spell_dbc` SET `EffectBasePoints_2` = 2199 WHERE `ID` = 939127;

-- Search radius 130 includes the far corners; the script keeps actual damage inside 100 x 20 yards.
UPDATE `spell_dbc` SET `EffectRadiusIndex_1` = 55, `EffectRadiusIndex_2` = 55 WHERE `ID` = 939127;

-- Candidate selection covers all three directions; the private script restricts hits to the warning rectangles.
UPDATE `spell_cone` SET `ConeDegrees` = 360 WHERE `ID` = 939127;
DELETE FROM `spell_script_names` WHERE `spell_id` = 939127;
INSERT INTO `spell_script_names` (`spell_id`, `ScriptName`) VALUES
(939127, 'spell_fta_azshara_glacial_ray');

-- Separate harmless Drain Essence endpoints and a raid-range, dispellable Shadow Word: Pain.
DELETE FROM `spell_dbc` WHERE `ID` IN (939133, 939134);
INSERT INTO `spell_dbc` (
    `ID`, `Category`, `DispelType`, `Mechanic`, `Attributes`, `AttributesEx`, `AttributesEx2`, `AttributesEx3`,
    `AttributesEx4`, `AttributesEx5`, `AttributesEx6`, `AttributesEx7`, `ShapeshiftMask`, `unk_320_2`,
    `ShapeshiftExclude`, `unk_320_3`, `Targets`, `TargetCreatureType`, `RequiresSpellFocus`, `FacingCasterFlags`,
    `CasterAuraState`, `TargetAuraState`, `ExcludeCasterAuraState`, `ExcludeTargetAuraState`, `CasterAuraSpell`,
    `TargetAuraSpell`, `ExcludeCasterAuraSpell`, `ExcludeTargetAuraSpell`, `CastingTimeIndex`, `RecoveryTime`,
    `CategoryRecoveryTime`, `InterruptFlags`, `AuraInterruptFlags`, `ChannelInterruptFlags`, `ProcTypeMask`,
    `ProcChance`, `ProcCharges`, `MaxLevel`, `BaseLevel`, `SpellLevel`, `DurationIndex`, `PowerType`, `ManaCost`,
    `ManaCostPerLevel`, `ManaPerSecond`, `ManaPerSecondPerLevel`, `RangeIndex`, `Speed`, `ModalNextSpell`,
    `CumulativeAura`, `Totem_1`, `Totem_2`, `Reagent_1`, `Reagent_2`, `Reagent_3`, `Reagent_4`, `Reagent_5`,
    `Reagent_6`, `Reagent_7`, `Reagent_8`, `ReagentCount_1`, `ReagentCount_2`, `ReagentCount_3`, `ReagentCount_4`,
    `ReagentCount_5`, `ReagentCount_6`, `ReagentCount_7`, `ReagentCount_8`, `EquippedItemClass`,
    `EquippedItemSubclass`, `EquippedItemInvTypes`, `Effect_1`, `Effect_2`, `Effect_3`, `EffectDieSides_1`,
    `EffectDieSides_2`, `EffectDieSides_3`, `EffectRealPointsPerLevel_1`, `EffectRealPointsPerLevel_2`,
    `EffectRealPointsPerLevel_3`, `EffectBasePoints_1`, `EffectBasePoints_2`, `EffectBasePoints_3`,
    `EffectMechanic_1`, `EffectMechanic_2`, `EffectMechanic_3`, `ImplicitTargetA_1`, `ImplicitTargetA_2`,
    `ImplicitTargetA_3`, `ImplicitTargetB_1`, `ImplicitTargetB_2`, `ImplicitTargetB_3`, `EffectRadiusIndex_1`,
    `EffectRadiusIndex_2`, `EffectRadiusIndex_3`, `EffectAura_1`, `EffectAura_2`, `EffectAura_3`,
    `EffectAuraPeriod_1`, `EffectAuraPeriod_2`, `EffectAuraPeriod_3`, `EffectMultipleValue_1`,
    `EffectMultipleValue_2`, `EffectMultipleValue_3`, `EffectChainTargets_1`, `EffectChainTargets_2`,
    `EffectChainTargets_3`, `EffectItemType_1`, `EffectItemType_2`, `EffectItemType_3`, `EffectMiscValue_1`,
    `EffectMiscValue_2`, `EffectMiscValue_3`, `EffectMiscValueB_1`, `EffectMiscValueB_2`, `EffectMiscValueB_3`,
    `EffectTriggerSpell_1`, `EffectTriggerSpell_2`, `EffectTriggerSpell_3`, `EffectPointsPerCombo_1`,
    `EffectPointsPerCombo_2`, `EffectPointsPerCombo_3`, `EffectSpellClassMaskA_1`, `EffectSpellClassMaskA_2`,
    `EffectSpellClassMaskA_3`, `EffectSpellClassMaskB_1`, `EffectSpellClassMaskB_2`, `EffectSpellClassMaskB_3`,
    `EffectSpellClassMaskC_1`, `EffectSpellClassMaskC_2`, `EffectSpellClassMaskC_3`, `SpellVisualID_1`,
    `SpellVisualID_2`, `SpellIconID`, `ActiveIconID`, `SpellPriority`, `Name_Lang_enUS`, `Name_Lang_enGB`,
    `Name_Lang_koKR`, `Name_Lang_frFR`, `Name_Lang_deDE`, `Name_Lang_enCN`, `Name_Lang_zhCN`, `Name_Lang_enTW`,
    `Name_Lang_zhTW`, `Name_Lang_esES`, `Name_Lang_esMX`, `Name_Lang_ruRU`, `Name_Lang_ptPT`, `Name_Lang_ptBR`,
    `Name_Lang_itIT`, `Name_Lang_Unk`, `Name_Lang_Mask`, `NameSubtext_Lang_enUS`, `NameSubtext_Lang_enGB`,
    `NameSubtext_Lang_koKR`, `NameSubtext_Lang_frFR`, `NameSubtext_Lang_deDE`, `NameSubtext_Lang_enCN`,
    `NameSubtext_Lang_zhCN`, `NameSubtext_Lang_enTW`, `NameSubtext_Lang_zhTW`, `NameSubtext_Lang_esES`,
    `NameSubtext_Lang_esMX`, `NameSubtext_Lang_ruRU`, `NameSubtext_Lang_ptPT`, `NameSubtext_Lang_ptBR`,
    `NameSubtext_Lang_itIT`, `NameSubtext_Lang_Unk`, `NameSubtext_Lang_Mask`, `Description_Lang_enUS`,
    `Description_Lang_enGB`, `Description_Lang_koKR`, `Description_Lang_frFR`, `Description_Lang_deDE`,
    `Description_Lang_enCN`, `Description_Lang_zhCN`, `Description_Lang_enTW`, `Description_Lang_zhTW`,
    `Description_Lang_esES`, `Description_Lang_esMX`, `Description_Lang_ruRU`, `Description_Lang_ptPT`,
    `Description_Lang_ptBR`, `Description_Lang_itIT`, `Description_Lang_Unk`, `Description_Lang_Mask`,
    `AuraDescription_Lang_enUS`, `AuraDescription_Lang_enGB`, `AuraDescription_Lang_koKR`,
    `AuraDescription_Lang_frFR`, `AuraDescription_Lang_deDE`, `AuraDescription_Lang_enCN`,
    `AuraDescription_Lang_zhCN`, `AuraDescription_Lang_enTW`, `AuraDescription_Lang_zhTW`,
    `AuraDescription_Lang_esES`, `AuraDescription_Lang_esMX`, `AuraDescription_Lang_ruRU`,
    `AuraDescription_Lang_ptPT`, `AuraDescription_Lang_ptBR`, `AuraDescription_Lang_itIT`,
    `AuraDescription_Lang_Unk`, `AuraDescription_Lang_Mask`, `ManaCostPct`, `StartRecoveryCategory`,
    `StartRecoveryTime`, `MaxTargetLevel`, `SpellClassSet`, `SpellClassMask_1`, `SpellClassMask_2`,
    `SpellClassMask_3`, `MaxTargets`, `DefenseType`, `PreventionType`, `StanceBarOrder`, `EffectChainAmplitude_1`,
    `EffectChainAmplitude_2`, `EffectChainAmplitude_3`, `MinFactionID`, `MinReputation`, `RequiredAuraVision`,
    `RequiredTotemCategoryID_1`, `RequiredTotemCategoryID_2`, `RequiredAreasID`, `SchoolMask`, `RuneCostID`,
    `SpellMissileID`, `PowerDisplayID`, `EffectBonusMultiplier_1`, `EffectBonusMultiplier_2`,
    `EffectBonusMultiplier_3`, `SpellDescriptionVariableID`, `SpellDifficultyID`
) VALUES
(939133, 0, 0, 0, 0, 4, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 8, 0, 101,
    0, 0, 1, 1, 31, 0, 0, 0, 0, 0, 13, 0.0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -1, 0, 0, 6,
    0, 0, 1, 0, 0, 0.0, 0.0, 0.0, -1, 0, 0, 0, 0, 0, 25, 0, 0, 0, 0, 0, 0, 0, 0, 4, 0, 0, 0, 0, 0, 0.0, 0.0, 0.0, 0,
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.0, 0.0, 0.0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 12655, 0, 546, 0, 0,
    'Drain Essence', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 0, '', '', '', '', '', '', '', '',
    '', '', '', '', '', '', '', '', 0, 'Channels the raid''s essence until Illidan interrupts the spell.', '', '',
    '', '', '', '', '', '', '', '', '', '', '', '', '', 0, '', '', '', '', '', '', '', '', '', '', '', '', '', '',
    '', '', 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 1.0, 1.0, 1.0, 0, 0, 0, 0, 0, 0, 32, 0, 0, 0, 0.0, 0.0, 0.0, 0, 0),
(939134, 0, 1, 0, 327680, 0, 524288, 0, 1048576, 0, 8388608, 0, 134217728, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    0, 1, 0, 0, 8, 0, 0, 0, 100, 0, 84, 80, 80, 85, 0, 0, 0, 0, 0, 13, 0.0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 0, -1, 0, 0, 6, 0, 0, 1, 1, 1, 0.0, 0.0, 0.0, 599, -1, -1, 0, 0, 0, 6, 0, 0, 0, 0, 0, 0, 0, 0, 3,
    0, 0, 3000, 0, 0, 0.0, 0.0, 0.0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.0, 0.0, 0.0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 71, 0, 234, 0, 0, 'Shadow Word: Pain', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '',
    16712190, 'Rank 12', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190,
    'A word of darkness that causes $o1 Shadow damage over $d.', '', '', '', '', '', '', '', '', '', '', '', '', '',
    '', '', 16712190, '$s1 Shadow damage every $t1 seconds.', '', '', '', '', '', '', '', '', '', '', '', '', '', '',
    '', 16712190, 0, 133, 0, 0, 6, 32768, 0, 1024, 0, 1, 1, 0, 1.0, 1.0, 1.0, 0, 0, 0, 0, 0, 0, 32, 0, 0, 0, 0.0,
    0.0, 0.0, 0, 0);

COMMIT;
