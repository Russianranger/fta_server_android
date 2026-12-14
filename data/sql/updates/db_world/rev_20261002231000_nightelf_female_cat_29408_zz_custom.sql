-- Female Night Elf cat appearance 29408 selected by Randall; preserve other mappings.
DELETE FROM `player_shapeshift_model` WHERE (`ShapeshiftID`, `RaceID`, `CustomizationID`, `GenderID`) = (1, 4, 0, 1);
DELETE FROM `player_shapeshift_model` WHERE (`ShapeshiftID`, `RaceID`, `CustomizationID`, `GenderID`) = (1, 4, 1, 1);
DELETE FROM `player_shapeshift_model` WHERE (`ShapeshiftID`, `RaceID`, `CustomizationID`, `GenderID`) = (1, 4, 2, 1);
DELETE FROM `player_shapeshift_model` WHERE (`ShapeshiftID`, `RaceID`, `CustomizationID`, `GenderID`) = (1, 4, 3, 1);
DELETE FROM `player_shapeshift_model` WHERE (`ShapeshiftID`, `RaceID`, `CustomizationID`, `GenderID`) = (1, 4, 4, 1);
DELETE FROM `player_shapeshift_model` WHERE (`ShapeshiftID`, `RaceID`, `CustomizationID`, `GenderID`) = (1, 4, 5, 1);
DELETE FROM `player_shapeshift_model` WHERE (`ShapeshiftID`, `RaceID`, `CustomizationID`, `GenderID`) = (1, 4, 6, 1);
DELETE FROM `player_shapeshift_model` WHERE (`ShapeshiftID`, `RaceID`, `CustomizationID`, `GenderID`) = (1, 4, 7, 1);
DELETE FROM `player_shapeshift_model` WHERE (`ShapeshiftID`, `RaceID`, `CustomizationID`, `GenderID`) = (1, 4, 255, 1);
INSERT INTO `player_shapeshift_model` (`ShapeshiftID`, `RaceID`, `CustomizationID`, `GenderID`, `ModelID`) VALUES
(1, 4, 0, 1, 29408),
(1, 4, 1, 1, 29408),
(1, 4, 2, 1, 29408),
(1, 4, 3, 1, 29408),
(1, 4, 4, 1, 29408),
(1, 4, 5, 1, 29408),
(1, 4, 6, 1, 29408),
(1, 4, 7, 1, 29408),
(1, 4, 255, 1, 29408);
