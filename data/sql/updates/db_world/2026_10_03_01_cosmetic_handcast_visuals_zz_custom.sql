-- Existing native hand-cast effects for the owned cosmetic visual collection.
-- Spell mechanics, target effects and Well of Eternity travel remain unchanged.
START TRANSACTION;
UPDATE `spellvisual_dbc` SET `CastKit` = 38
WHERE `ID` IN (977001, 977009, 977015) AND `CastKit` IN (0, 38);
UPDATE `spellvisual_dbc` SET `CastKit` = 7086
WHERE `ID` IN (977004, 977012, 977016) AND `CastKit` IN (0, 7086);
UPDATE `spellvisual_dbc` SET `CastKit` = 202
WHERE `ID` IN (977006, 977014, 977017) AND `CastKit` IN (0, 202);
UPDATE `spellvisual_dbc` SET `CastKit` = 37
WHERE `ID` IN (977000, 977011, 977020) AND `CastKit` IN (0, 37);
UPDATE `spellvisual_dbc` SET `CastKit` = 118
WHERE `ID` IN (977003, 977010, 977019) AND `CastKit` IN (0, 118);
UPDATE `spellvisual_dbc` SET `CastKit` = 730
WHERE `ID` IN (977002, 977008, 977018, 977021) AND `CastKit` IN (0, 730);
UPDATE `spellvisual_dbc` SET `CastKit` = 119
WHERE `ID` IN (977005, 977013) AND `CastKit` IN (0, 119);
COMMIT;
