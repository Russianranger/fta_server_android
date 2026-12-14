-- Scourge Strike ranks 1-4: 85% weapon damage and 14% additional Shadow damage per disease.
-- EffectDieSides contributes one. Keep the existing 20 RP generation and all other fields.
UPDATE `spell_dbc` SET `EffectBasePoints_2` = 84, `EffectBasePoints_3` = 13
WHERE `ID` IN (55090,55265,55270,55271);
