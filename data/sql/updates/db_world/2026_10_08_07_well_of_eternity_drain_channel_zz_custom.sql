-- Peroth'arn: double Drain Essence's periodic damage and restore a caster-only channel visual.
-- Visual 8525 uses channel kit 2089, with shadow hand/body effects and no target/missile effects.
-- Fixed values are idempotent; the separate raid beams and native spells remain unchanged.
START TRANSACTION;

UPDATE `spell_dbc` SET `EffectBasePoints_2` = 1399 WHERE `ID` = 939109;
UPDATE `spell_dbc` SET `SpellVisualID_1` = 8525 WHERE `ID` = 939115;

COMMIT;
