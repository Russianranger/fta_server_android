-- Light's Celerity: restrict all three modifiers to Flash of Light.
-- SpellEntry consumes these nine fields as effect 1 (A,B,C), effect 2 (A,B,C), effect 3 (A,B,C).
-- The legacy spell_dbc column names are grouped A_1,A_2,A_3,B_1,B_2,B_3,C_1,C_2,C_3.
-- Its loader reads physical columns sequentially, so A_1/B_1/C_1 are the three native A words.
-- Keep instant casts, 25% extra healing and 6-second recovery; remove broad Paladin cooldown/heal modifiers.
UPDATE `spell_dbc`
SET `EffectSpellClassMaskA_1` = 1073741824,
    `EffectSpellClassMaskA_2` = 0,
    `EffectSpellClassMaskA_3` = 0,
    `EffectSpellClassMaskB_1` = 1073741824,
    `EffectSpellClassMaskB_2` = 0,
    `EffectSpellClassMaskB_3` = 0,
    `EffectSpellClassMaskC_1` = 1073741824,
    `EffectSpellClassMaskC_2` = 0,
    `EffectSpellClassMaskC_3` = 0
WHERE `ID` = 940303;
