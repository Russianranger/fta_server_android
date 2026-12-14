-- A Special Surprise: wounded execution prisoners must not require damage based on their full health.
-- MapCreatureRates resets that threshold after loading their deliberately low spawn health.
-- CREATURE_FLAG_EXTRA_NO_PLAYER_DAMAGE_REQ preserves normal killer/group credit without changing global scaling.
-- Includes the ten original prisoners and the custom Worgen/Goblin versions; preserve every other flag.
UPDATE `creature_template` SET `flags_extra` = `flags_extra` | 2097152
WHERE `entry` IN (29032, 29061, 29065, 29067, 29068, 29070, 29071, 29072, 29073, 29074, 49355, 49356);
