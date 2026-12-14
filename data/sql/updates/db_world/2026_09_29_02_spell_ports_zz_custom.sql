-- Complete spell port from J:\WOW KHYLE HD; old AshenOrder source remains read-only.
-- The client patch and server DBC payload must accompany these database records.
-- Time Warp is trainable at 40. Glacial Ray and Earthquake are deliberately not granted.

DELETE FROM `item_dbc` WHERE `ID` IN (940000, 940001);
INSERT INTO `item_dbc` (
    `ID`, `ClassID`, `SubclassID`, `Sound_Override_Subclassid`, `Material`, `DisplayInfoID`, `InventoryType`,
    `SheatheType`
) VALUES
(940000, 9, 8, -1, -1, 7798, 0, 0),
(940001, 0, 6, -1, 8, 811, 0, 0);

DELETE FROM `skilllineability_dbc` WHERE `ID` IN (950000, 950001);
INSERT INTO `skilllineability_dbc` (
    `ID`, `SkillLine`, `Spell`, `RaceMask`, `ClassMask`, `ExcludeRace`, `ExcludeClass`, `MinSkillLineRank`,
    `SupercededBySpell`, `AcquireMethod`, `TrivialSkillLineRankHigh`, `TrivialSkillLineRankLow`,
    `CharacterPoints_1`, `CharacterPoints_2`
) VALUES
(950000, 237, 832182, 0, 128, 0, 0, 1, 0, 0, 0, 0, 0, 0),
(950001, 333, 80051, 0, 0, 0, 0, 300, 0, 0, 340, 310, 0, 0);

DELETE FROM `soundentries_dbc` WHERE `ID` IN (950000, 950001, 950002, 950003, 950004, 950005, 950006, 950007, 950008, 950009, 950010, 950011, 950012, 950013);
INSERT INTO `soundentries_dbc` (
    `ID`, `SoundType`, `Name`, `File_1`, `File_2`, `File_3`, `File_4`, `File_5`, `File_6`, `File_7`, `File_8`,
    `File_9`, `File_10`, `Freq_1`, `Freq_2`, `Freq_3`, `Freq_4`, `Freq_5`, `Freq_6`, `Freq_7`, `Freq_8`, `Freq_9`,
    `Freq_10`, `DirectoryBase`, `Volumefloat`, `Flags`, `MinDistance`, `DistanceCutoff`, `EAXDef`,
    `SoundEntriesAdvancedID`
) VALUES
(950000, 1, 'Precast Fire Low', 'PreCastFireLow.wav', '', '', '', '', '', '', '', '', '', 1, 1, 1, 1, 1, 1, 1, 1, 1,
    1, 'Sound\\Ports335a\\20260929\\Spells', 0.800000011920929, 512, 8.0, 45.0, 2, 0),
(950001, 1, 'Fire Cast', 'FireCast.wav', '', '', '', '', '', '', '', '', '', 1, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    'Sound\\Ports335a\\20260929\\Spells\\Cast', 0.800000011920929, 0, 8.0, 45.0, 2, 0),
(950002, 1, 'Molten Blast Impact', 'MoltenBlastImpact.wav', 'FireBallImpactA.wav', 'FireBallImpactB.wav',
    'FireBallImpactC.wav', '', '', '', '', '', '', 1, 1, 1, 1, 0, 0, 0, 0, 0, 0,
    'Sound\\Ports335a\\20260929\\Spells', 0.800000011920929, 0, 8.0, 45.0, 2, 0),
(950003, 1, 'MissileFireLoop', 'FireMissileLoop.wav', '', '', '', '', '', '', '', '', '', 1, 0, 0, 0, 0, 0, 0, 0, 0,
    0, 'Sound\\Ports335a\\20260929\\Spells\\Missile', 0.800000011920929, 512, 8.0, 45.0, 2, 0),
(950004, 1, 'Precast Nature High', 'PreCastNatureMagicHigh.wav', '', '', '', '', '', '', '', '', '', 1, 1, 1, 1, 1,
    1, 1, 1, 1, 1, 'Sound\\Ports335a\\20260929\\Spells', 0.800000011920929, 512, 8.0, 45.0, 2, 0),
(950005, 1, 'Conjure Item', 'PutDownGems.wav', '', '', '', '', '', '', '', '', '', 1, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    'Sound\\Ports335a\\20260929\\interface\\PickUp', 0.6899999976158142, 0, 8.0, 45.0, 2, 0),
(950006, 1, 'PrecastMagicLow', 'PreCastMageLow.wav', '', '', '', '', '', '', '', '', '', 1, 0, 0, 0, 0, 0, 0, 0, 0,
    0, 'Sound\\Ports335a\\20260929\\Spells', 0.800000011920929, 512, 8.0, 45.0, 2, 0),
(950007, 1, 'ConeOfCold', 'ConeofColdHand.wav', '', '', '', '', '', '', '', '', '', 1, 1, 1, 1, 1, 1, 1, 1, 1, 1,
    'Sound\\Ports335a\\20260929\\Spells', 0.800000011920929, 0, 8.0, 45.0, 0, 0),
(950008, 1, 'Teleport', 'Teleport.wav', '', '', '', '', '', '', '', '', '', 1, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    'Sound\\Ports335a\\20260929\\Spells', 0.800000011920929, 0, 8.0, 45.0, 2, 0),
(950009, 1, 'Magic Cast', 'ShadowCast.wav', '', '', '', '', '', '', '', '', '', 1, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    'Sound\\Ports335a\\20260929\\Spells\\Cast', 0.800000011920929, 0, 8.0, 45.0, 2, 0),
(950010, 1, 'Timewarp_Cast', 'SPELL_MA_Timewarp_Impact_02.wav', '', '', '', '', '', '', '', '', '', 1, 1, 1, 1, 1,
    1, 1, 1, 1, 1, 'Sound\\Ports335a\\20260929\\Spells', 0.800000011920929, 0, 10.0, 50.0, 0, 0),
(950011, 1, 'spell_sh_lavaburst_precast_05', 'spell_sh_lavaburst_precast_01.ogg',
    'spell_sh_lavaburst_precast_02.ogg', 'spell_sh_lavaburst_precast_03.ogg', 'spell_sh_lavaburst_precast_04.ogg',
    'spell_sh_lavaburst_precast_05.ogg', '', '', '', '', '', 1, 1, 1, 1, 1, 1, 1, 1, 1, 1,
    'Sound\\Ports335a\\20260929\\Spells', 0.800000011920929, 512, 8.0, 45.0, 2, 0),
(950012, 1, 'earthshock_cast', 'spell_sh_revamp_earthshock_cast_01.ogg', 'spell_sh_revamp_earthshock_cast_02.ogg',
    'spell_sh_revamp_earthshock_cast_03.ogg', '', '', '', '', '', '', '', 1, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    'Sound\\Ports335a\\20260929\\Spells', 0.3499999940395355, 0, 8.0, 45.0, 2, 0),
(950013, 1, 'SPELL_SH_Earthquake_Loop_Persistant_01', 'SPELL_SH_Earthquake_Loop_Persistant_01.ogg', '', '', '', '',
    '', '', '', '', '', 1, 0, 0, 1, 1, 1, 1, 1, 1, 1, 'Sound\\Ports335a\\20260929\\spells', 10.0, 0, 8.0, 48.0, 0, 0);

DELETE FROM `spell_dbc` WHERE `ID` IN (80051, 820089, 832182, 832183, 883256, 920032, 920033, 920034, 920089, 920090);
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
(80051, 0, 0, 0, 65568, 1024, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 16, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 6, 0, 0, 15, 0, 0,
    0, 101, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0.0, 0, 0, 0, 0, 14344, 16204, 16203, 7078, 0, 0, 0, 0, 4, 12, 4, 4, 0,
    0, 0, 0, 2, 189939, 0, 53, 0, 0, 1, 0, 0, 0.0, 0.0, 0.0, -1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 0.0, 0.0, 0.0, 0, 0, 0, 940001, 0, 0, 94000, 0, 0, 15, 0, 0, 0, 0, 0, 0.0, 0.0, 0.0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 950001, 0, 950000, 0, 0, 'Enchant Weapon - Burning Weapons', '', '', '', '', '', '', '', '', '', '',
    '', '', '', '', '', 16712190, '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712188,
    'Permanently enchants a melee weapon to unleash fire on a successful attack, affecting the target and up to 2 nearby enemies. Deals $920033s1 Fire damage and burns for $920033s2 Fire damage every $920033t2 sec for $920033d. Can occur once every 25 sec. Requires Enchanting (300).',
    '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, '', '', '', '', '', '', '', '', '', '',
    '', '', '', '', '', '', 16712188, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1.0, 1.0, 1.0, 0, 0, 0, 10, 0, 0, 1, 0, 0,
    0, 0.0, 0.0, 0.0, 0, 0),
(820089, 0, 0, 0, 2216755200, 140, 0, 270336, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 27, 0, 0,
    0, 0, 0, 0, 101, 0, 80, 60, 60, 32, 0, 0, 0, 0, 0, 1, 0.0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, -1, 0, 0, 6, 0, 0, 1, 1, 0, 0.0, 0.0, 0.0, -1, -1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 23, 0, 0, 400,
    0, 0, 0.0, 0.0, 0.0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 920090, 0, 0, 0.0, 0.0, 0.0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    950003, 0, 950002, 0, 50, 'Glacial Ray', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190,
    '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190,
    'Channels a ray of intense cold, inflicting $920090s2 Frost damage every $t1 sec in a line, also reduce movement speed by $920090s1% (up to $920090u stacks) of all damaged targets for $920090d.\n\n|cffffffffCannot move while casting.|r',
    '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Channeling a ray of intense cold.', '',
    '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 0, 133, 1500, 0, 0, 0, 0, 0, 0, 1, 0, 0, 1.0,
    1.0, 1.0, 0, 0, 0, 0, 0, 0, 16, 0, 0, 0, 0.0, 1.0, 0.0, 0, 0),
(832182, 0, 1, 0, 327680, 131072, 4, 0, 0, 0, 67108864, 256, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 57724, 1,
    300000, 0, 0, 0, 0, 0, 101, 0, 0, 40, 40, 64, 0, 0, 0, 0, 0, 1, 0.0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 0, -1, 0, 0, 6, 6, 6, 1, 1, 1, 0.0, 0.0, 0.0, 29, 29, 29, 0, 0, 0, 56, 56, 56, 0, 0, 0, 12, 12,
    12, 192, 61, 65, 0, 0, 0, 0.0, 0.0, 0.0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.0, 0.0, 0.0, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 950004, 0, 950003, 0, 0, 'Time Warp', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '',
    16712190, '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190,
    'Increases melee, ranged, and spell casting speed by $s1% for all party and raid members. Lasts $d.\n\nAffected allies become Sated and cannot benefit from Bloodlust, Heroism, or Time Warp for $57724d.',
    '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190,
    'Melee, ranged, and spell casting speed increased by $s1%.', '', '', '', '', '', '', '', '', '', '', '', '', '',
    '', '', 16712190, 26, 133, 1500, 0, 3, 0, 0, 0, 0, 0, 1, 0, 1.0, 1.0, 1.0, 0, 0, 0, 0, 0, 0, 64, 0, 0, 0, 1.0,
    0.0, 1.0, 0, 0),
(832183, 0, 1, 0, 327680, 131072, 0, 0, 0, 0, 67108864, 512, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1,
    300000, 0, 0, 0, 0, 0, 101, 0, 74, 60, 60, 0, 0, 0, 0, 0, 0, 1, 0.0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 0, -1, 0, 0, 3, 6, 6, 1, 1, 1, 0.0, 0.0, 0.0, 29, 29, 29, 0, 0, 0, 56, 56, 56, 0, 0, 0, 12, 12,
    12, 192, 61, 65, 0, 0, 0, 0.0, 0.0, 0.0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.0, 0.0, 0.0, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 950005, 0, 950003, 950003, 0, 'Time Warp Dummy Visual part 2', '', '', '', '', '', '', '', '',
    '', '', '', '', '', '', '', 16712190, '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190,
    'Increases melee, ranged, and spell casting speed by $s1% for all party and raid members.  Lasts $d.\n\nAfter the completion of this effect, those affected will become Exhausted and unable to benefit from Heroism or Timewarp again for $57723d.',
    '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190,
    'Melee, ranged, and spell casting speed increased by $s1%.', '', '', '', '', '', '', '', '', '', '', '', '', '',
    '', '', 16712190, 26, 133, 1500, 0, 11, 0, 64, 0, 0, 0, 1, 0, 1.0, 1.0, 1.0, 0, 0, 0, 0, 0, 0, 8, 0, 0, 0, 1.0,
    0.0, 1.0, 0, 0),
(883256, 0, 0, 0, 0, 136, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 64, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 5, 30000, 0, 15, 0, 0,
    0, 101, 0, 60, 60, 60, 31, 0, 0, 0, 0, 0, 5, 0.0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    -1, 0, 0, 27, 0, 0, 1, 0, 0, 0.0, 0.0, 0.0, 124, 0, 0, 0, 0, 0, 28, 0, 0, 0, 0, 0, 13, 0, 0, 3, 0, 0, 1000, 0,
    0, 0.0, 0.0, 0.0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.0, 0.0, 0.0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 950006,
    0, 950004, 0, 0, 'Earthquake', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Rank 1',
    '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190,
    'Causes the earth to tremble within 10 yards of the target location for $d, dealing $s1 Physical damage every $t1 sec to enemies in the area. Damage is reduced by armor.',
    '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190,
    '$s1 Physical damage every $t1 sec while in the area.', '', '', '', '', '', '', '', '', '', '', '', '', '', '',
    '', 16712190, 20, 133, 1500, 0, 11, 0, 0, 0, 0, 1, 1, 0, 1.0, 1.0, 1.0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0.0, 0.0,
    0.0, 0, 0),
(920032, 0, 0, 0, 328192, 131072, 8, 0, 0, 0, 0, 0, 0, 0, 0, 0, 16, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0,
    0, 0, 101, 0, 84, 30, 30, 0, 0, 0, 0, 0, 0, 1, 0.0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    -1, 0, 0, 54, 0, 0, 1, 0, 0, 0.0, 0.0, 0.0, 1799, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    0.0, 0.0, 0.0, 0, 0, 0, 0, 0, 0, 94000, 0, 0, 0, 0, 0, 0, 0, 0, 0.0, 0.0, 0.0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    950007, 0, 950001, 0, 0, 'Burning Weapons', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '',
    16712190, '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190,
    'Imbue your Swords with the power of fire making your melee attacks have a $920034h% chance to deal fire damage to your target and 3 nearby enemies dealing $920033s1 instantly fire damage, also causing them to take $920033s2 fire damage every $920033t2 for $920033d.',
    '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, '', '', '', '', '', '', '', '', '', '',
    '', '', '', '', '', '', 16712190, 0, 133, 1500, 0, 0, 0, 0, 0, 0, 1, 1, 0, 1.0, 1.0, 1.0, 0, 0, 0, 0, 0, 0, 4,
    0, 0, 0, 0.0, 0.0, 0.0, 0, 0),
(920033, 19, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 25000, 0, 0, 0, 0, 0,
    101, 0, 0, 0, 0, 35, 0, 0, 0, 0, 0, 1, 0.0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -1, 0,
    0, 2, 6, 0, 105, 31, 0, 0.0, 0.0, 0.0, 204, 86, 0, 0, 0, 0, 22, 22, 0, 16, 16, 0, 14, 14, 0, 0, 3, 0, 0, 1000,
    0, 0.0, 0.0, 0.0, 3, 3, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.0, 0.0, 0.0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 950000,
    0, 950001, 0, 0, 'Burning Weapons', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, '',
    '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190,
    'Deals $s1 Fire damage to the target and up to 2 nearby enemies, then burns for $s2 Fire damage every $t2 sec for $d.',
    '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190,
    '$s2 Fire damage inflicted every $t2 sec.', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '',
    16712190, 0, 0, 0, 0, 0, 0, 0, 0, 3, 1, 1, 0, 0.0, 0.0, 1.0, 0, 0, 0, 0, 0, 0, 4, 0, 0, 0, 0.0, 0.0, 0.0, 0, 0),
(920034, 0, 0, 0, 464, 268435456, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0,
    0, 20, 101, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0.0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    -1, 0, 0, 0, 6, 0, 0, 1, 0, 0.0, 0.0, 0.0, 0, -1, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 42, 0, 0, 0, 0, 0.0,
    0.0, 0.0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 920033, 0, 0.0, 0.0, 0.0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    950001, 0, 0, 'Burning Weapons', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, '', '',
    '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190,
    'Imbue your Swords with the power of fire making your melee attacks have a $920034h% chance to deal fire damage to your target and 3 nearby enemies dealing $920033s1 instantly fire damage, also causing them to take $920033s2 fire damage every $920033t2 for $920033d.',
    '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, '', '', '', '', '', '', '', '', '', '',
    '', '', '', '', '', '', 16712190, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1.0, 1.0, 1.0, 0, 0, 0, 0, 0, 0, 1, 0, 0,
    0, 1.0, 1.0, 1.0, 0, 0),
(920089, 0, 0, 0, 2216755200, 140, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 19, 120000, 0,
    3, 0, 0, 0, 101, 0, 80, 80, 80, 32, 0, 0, 0, 0, 0, 1, 0.0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, -1, 0, 0, 6, 6, 0, 1, 1, 0, 0.0, 0.0, 0.0, -1, -1, 0, 0, 0, 0, 1, 1, 0, 0, 0, 0, 0, 0, 0, 23, 26, 0, 400,
    0, 0, 0.0, 0.0, 0.0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 920090, 0, 0, 0.0, 0.0, 0.0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    950003, 0, 950002, 0, 50, 'Glacial Ray', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190,
    '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190,
    'Channels a ray of intense cold, inflicting $920090s2 Frost damage every $t1 sec in a line, while also slowing affected targets'' movement speed by 5% for 6 seconds, stackable up to 50 times.\n\n|cffffffffCannot move while casting.|r',
    '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Channeling a ray of intense cold.', '',
    '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 8, 133, 1500, 0, 0, 0, 0, 0, 0, 1, 0, 0, 1.0,
    1.0, 1.0, 0, 0, 0, 0, 0, 0, 16, 0, 0, 0, 0.0, 1.0, 0.0, 0, 0),
(920090, 0, 1, 0, 589824, 136, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0,
    0, 101, 0, 0, 10, 10, 32, 0, 0, 0, 0, 0, 6, 0.0, 0, 50, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    -1, 0, 0, 6, 2, 0, 1, 83, 0, 0.0, 0.0, 0.0, -6, 242, 0, 0, 0, 0, 24, 24, 0, 0, 0, 0, 12, 12, 0, 33, 0, 0, 0, 0,
    0, 0.0, 0.0, 0.0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.0, 0.0, 0.0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 950002,
    0, 950002, 0, 50, 'Glacial Ray', '', '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, '', '',
    '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190,
    'Inflicts Frost damage to enemies in a line in front of the caster, reducing their movement speed for $d.', '',
    '', '', '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 'Movement speed reduced by $s1%.', '', '', '',
    '', '', '', '', '', '', '', '', '', '', '', '', 16712190, 0, 0, 0, 0, 18, 1, 0, 0, 0, 1, 0, 0, 1.0, 1.0, 1.0, 0,
    0, 0, 0, 0, 0, 16, 0, 0, 0, 0.0, 1.0, 0.0, 0, 0);

DELETE FROM `spellvisual_dbc` WHERE `ID` IN (950000, 950001, 950002, 950003, 950004, 950005, 950006, 950007);
INSERT INTO `spellvisual_dbc` (
    `ID`, `PrecastKit`, `CastKit`, `ImpactKit`, `StateKit`, `StateDoneKit`, `ChannelKit`, `HasMissile`,
    `MissileModel`, `MissilePathType`, `MissileDestinationAttachment`, `MissileSound`, `AnimEventSoundID`, `Flags`,
    `CasterImpactKit`, `TargetImpactKit`, `MissileAttachment`, `MissileFollowGroundHeight`,
    `MissileFollowGroundDropSpeed`, `MissileFollowGroundApproach`, `MissileFollowGroundFlags`, `MissileMotion`,
    `MissileTargetingKit`, `InstantAreaKit`, `ImpactAreaKit`, `PersistentAreaKit`, `MissileCastOffsetX`,
    `MissileCastOffsetY`, `MissileCastOffsetZ`, `MissileImpactOffsetX`, `MissileImpactOffsetY`,
    `MissileImpactOffsetZ`
) VALUES
(950000, 950000, 950001, 950002, 0, 0, 0, 1, 950003, 0, 1, 950003, 0, 0, 0, 0, -1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.0,
    0.0, 0.0, 0.0, 0.0, 0.0),
(950001, 950003, 950004, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, -1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.0, 0.0, 0.0, 0.0,
    0.0, 0.0),
(950002, 0, 0, 0, 950005, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, -1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.0, 0.0, 0.0, 0.0, 0.0,
    0.0),
(950003, 950006, 0, 0, 950007, 0, 950008, 0, 0, 0, 1, 0, 0, 0, 0, 0, -1, 0, 0, 0, 0, 0, 0, 950009, 0, 0, 0.0, 0.0,
    0.0, 0.0, 0.0, 0.0),
(950004, 950010, 950011, 950012, 950013, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, -1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.0, 0.0,
    0.0, 0.0, 0.0, 0.0),
(950005, 0, 0, 950012, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.0, 0.0, 0.0, 0.0, 0.0,
    0.0),
(950006, 950014, 950015, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, -1, 0, 0, 0, 0, 0, 0, 950016, 0, 950016, 0.0, 0.0,
    0.0, 0.0, 0.0, 0.0),
(950007, 0, 950017, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, -1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.0, 0.0, 0.0, 0.0, 0.0,
    0.0);

DELETE FROM `spell_script_names` WHERE `spell_id` = 832182;
INSERT INTO `spell_script_names` (
    `spell_id`, `ScriptName`
) VALUES
(832182, 'spell_sha_bloodlust');

DELETE FROM `trainer_spell` WHERE `TrainerId` = 16 AND `SpellId` = 832182;
INSERT INTO `trainer_spell` (
    `TrainerId`, `SpellId`, `MoneyCost`, `ReqSkillLine`, `ReqSkillRank`, `ReqAbility1`, `ReqAbility2`,
    `ReqAbility3`, `ReqLevel`, `VerifiedBuild`
) VALUES
(16, 832182, 15000, 0, 0, 0, 0, 0, 40, 0);

DELETE FROM `spell_bonus_data` WHERE `entry` IN (883256, 920033);
INSERT INTO `spell_bonus_data` (
    `entry`, `direct_bonus`, `dot_bonus`, `ap_bonus`, `ap_dot_bonus`, `comments`
) VALUES
(883256, 0, 0.04, 0, 0, 'Earthquake - future level 60 area spell, 4% spell power per tick'),
(920033, 0, 0, 0, 0, 'Burning Weapons - preserve fixed old enchant damage, no spell/AP scaling');

DELETE FROM `spell_custom_attr` WHERE `spell_id` = 920090;
INSERT INTO `spell_custom_attr` (
    `spell_id`, `attributes`
) VALUES
(920090, 4);
