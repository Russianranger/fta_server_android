-- Well of Eternity: restore the original neutral Caverns of Time graveyard link.
-- CPP TDB 4.3.4.22011 links graveyard 1249 to zone 5788 with this exact row.
-- Reuse the native graveyard; preserve other links and any custom value at this primary key.
START TRANSACTION;

DELETE FROM `graveyard_zone`
WHERE `ID` = 1249 AND `GhostZone` = 5788 AND `Faction` = 0 AND BINARY `Comment` = BINARY 'Tanaris, CoT GY'
    AND EXISTS (
        SELECT 1 FROM `game_graveyard` WHERE `ID` = 1249 AND `Map` = 1
            AND ABS(`x` + 8159.51) < 0.01 AND ABS(`y` + 4628.7) < 0.01 AND ABS(`z` + 124.747) < 0.01
    ); -- This guarded DELETE replaces only the canonical link, preserving custom values.
INSERT INTO `graveyard_zone` (`ID`, `GhostZone`, `Faction`, `Comment`)
SELECT 1249, 5788, 0, 'Tanaris, CoT GY'
WHERE NOT EXISTS (
    SELECT 1 FROM `graveyard_zone` WHERE `ID` = 1249 AND `GhostZone` = 5788
)
AND EXISTS (
    SELECT 1 FROM `game_graveyard` WHERE `ID` = 1249 AND `Map` = 1
        AND ABS(`x` + 8159.51) < 0.01 AND ABS(`y` + 4628.7) < 0.01 AND ABS(`z` + 124.747) < 0.01
);

COMMIT;
