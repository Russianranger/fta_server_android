-- Use the selected Highmountain brown coat for male Tauren and white coat for female Tauren.
UPDATE `player_shapeshift_model` SET `ModelID` = 8571
WHERE `ShapeshiftID` = 1 AND `RaceID` = 6 AND `GenderID` = 0;

UPDATE `player_shapeshift_model` SET `ModelID` = 29409
WHERE `ShapeshiftID` = 1 AND `RaceID` = 6 AND `GenderID` = 1;
