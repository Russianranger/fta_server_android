-- Mark of the Illidari: currency record 364, Burning Crusade category 23, visibility bit 53.
-- Matching CurrencyTypes.dbc and Item.dbc must be installed on the server and in client Patch-I.mpq.
START TRANSACTION;
DELETE FROM `currencytypes_dbc` WHERE `ItemID` = 32897;
INSERT INTO `currencytypes_dbc` (`ID`, `ItemID`, `CategoryID`, `BitIndex`) VALUES
(364, 32897, 23, 53);
DELETE FROM `item_dbc` WHERE `ID` = 32897;
INSERT INTO `item_dbc` (`ID`, `ClassID`, `SubclassID`, `Sound_Override_Subclassid`, `Material`,
    `DisplayInfoID`, `InventoryType`, `SheatheType`) VALUES
(32897, 10, 0, 0, -1, 45597, 0, 0);
UPDATE `item_template` SET `class` = 10, `subclass` = 0, `BagFamily` = `BagFamily` | 8192,
    `stackable` = 2147483647 WHERE `entry` = 32897;
COMMIT;
