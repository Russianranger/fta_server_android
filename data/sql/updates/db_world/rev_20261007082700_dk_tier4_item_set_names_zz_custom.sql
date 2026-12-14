-- DK Tier 4 set-piece names used by the set display loader.
-- Item stats, set bonuses, locales and offpieces are unchanged.
START TRANSACTION;
DELETE FROM `item_set_names` WHERE `entry` IN (931200, 931201, 931202, 931203, 931204);
DELETE FROM `item_set_names` WHERE `entry` IN (931208, 931209, 931210, 931211, 931212);
DELETE FROM `item_set_names` WHERE `entry` IN (931216, 931217, 931218, 931219, 931220);
INSERT INTO `item_set_names` (`entry`, `name`, `InventoryType`, `VerifiedBuild`)
VALUES
    (931200, 'Bloodforged Dreadplate Helm', 1, 0),
    (931201, 'Bloodforged Dreadplate Pauldrons', 3, 0),
    (931202, 'Bloodforged Dreadplate Chestguard', 5, 0),
    (931203, 'Bloodforged Dreadplate Handguards', 10, 0),
    (931204, 'Bloodforged Dreadplate Legguards', 7, 0),
    (931208, 'Rimebound Dreadplate Helm', 1, 0),
    (931209, 'Rimebound Dreadplate Pauldrons', 3, 0),
    (931210, 'Rimebound Dreadplate Battleplate', 5, 0),
    (931211, 'Rimebound Dreadplate Gauntlets', 10, 0),
    (931212, 'Rimebound Dreadplate Legplates', 7, 0),
    (931216, 'Graveborn Dreadplate Helm', 1, 0),
    (931217, 'Graveborn Dreadplate Pauldrons', 3, 0),
    (931218, 'Graveborn Dreadplate Battleplate', 5, 0),
    (931219, 'Graveborn Dreadplate Gauntlets', 10, 0),
    (931220, 'Graveborn Dreadplate Legplates', 7, 0);
COMMIT;
