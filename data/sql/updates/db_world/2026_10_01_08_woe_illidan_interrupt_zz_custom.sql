-- Illidan's story interrupt must target Peroth'arn through native target-any checks.
-- Effect68 is retained. Target25 preserves ordinary visibility/alive/LOS/range validation.
-- Drain channel939115 already has PreventionType1 and ChannelInterruptFlags8; it is unchanged.
START TRANSACTION;
UPDATE `spell_dbc` SET `ImplicitTargetA_1` = 25, `AttributesEx6` = 0
WHERE `ID` = 939131 AND `Effect_1` = 68 AND `Mechanic` = 0 AND `EffectMechanic_1` = 0
  AND `ImplicitTargetA_1` = 6 AND `AttributesEx6` = 8388608;
COMMIT;
