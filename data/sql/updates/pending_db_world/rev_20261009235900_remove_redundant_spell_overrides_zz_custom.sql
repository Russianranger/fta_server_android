-- Remove only duplicate overrides introduced by the recent Scourge Strike / Cobra Shot updates.
-- Saved preimages confirm these rows did not exist before those updates. Existing overrides are preserved.
-- Deploy the matching Spell.dbc and SpellRuneCost.dbc first; they retain every intended spell/rune value.
START TRANSACTION;
DELETE FROM `spell_dbc` WHERE `ID` IN (19498, 19499, 19500, 55090, 55265, 55270, 55271, 601650);
DELETE FROM `spellrunecost_dbc` WHERE `ID` IN (101, 791, 792, 793, 1145, 1174, 1176, 1177);
COMMIT;
