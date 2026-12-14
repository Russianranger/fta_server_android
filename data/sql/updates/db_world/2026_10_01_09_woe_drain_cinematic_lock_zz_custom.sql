-- Drain Essence is a cinematic stun removed explicitly by the Well of Eternity script.
-- Keep the real stun and periodic damage; omit mechanic tags to prevent control-immunity purges.
-- NO_IMMUNITIES | NO_AURA_CANCEL protects native immunity/dispel and client cancellation paths.
-- The existing eight-second duration remains the failsafe if the scripted interruption is unavailable.
START TRANSACTION;
UPDATE `spell_dbc` SET `Attributes` = 2684354560, `Mechanic` = 0
WHERE `ID` = 939109 AND `Attributes` = 0 AND `Mechanic` = 12
  AND `EffectMechanic_1` = 0 AND `EffectMechanic_2` = 0 AND `EffectMechanic_3` = 0
  AND `Effect_1` = 6 AND `Effect_2` = 6 AND `EffectAura_1` = 12 AND `EffectAura_2` = 3
  AND `EffectBasePoints_2` = 349 AND `EffectAuraPeriod_2` = 1000
  AND `DurationIndex` = 31 AND `DispelType` = 0 AND `AuraInterruptFlags` = 0;
COMMIT;
