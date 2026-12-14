-- Cindervein Foundry isolated test dungeon, Map.dbc ID 900 / normal MapDifficulty.dbc record 940.
-- Not applied. Audit client/server DBCs, map_dbc and mapdifficulty_dbc again before deployment.
-- Requires the separately staged matching client WDT/WMO and server VMAP/MMAP artifacts.
-- Preserve every existing instance_template row, including a byte-equivalent registration.
-- The empty script registers an instance without encounters, spawns or persistent boss state.
INSERT INTO `instance_template` (`map`, `parent`, `script`, `allowMount`)
SELECT 900, 0, '', 0
WHERE NOT EXISTS (SELECT 1 FROM `instance_template` WHERE `map` = 900);
