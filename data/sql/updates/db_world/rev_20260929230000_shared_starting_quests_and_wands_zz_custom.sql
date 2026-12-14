-- Shared starting-zone quests and starter caster wands for every installed playable race.
-- Racial abilities, narrative alternatives, advanced class chains and DK branches retain their masks.
START TRANSACTION;
-- 363: Rude Awakening
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 42009522
WHERE `ID` = 363;
-- 754: Winterhoof Cleansing
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 42009522
WHERE `ID` = 754;
-- 758: Thunderhorn Cleansing
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 42009522
WHERE `ID` = 758;
-- 760: Wildmane Cleansing
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 42009522
WHERE `ID` = 760;
-- 854: Journey to the Crossroads
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 42009522
WHERE `ID` = 854;
-- 2383: Simple Parchment
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 42009522
WHERE `ID` = 2383;
-- 3065: Simple Tablet
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 42009522
WHERE `ID` = 3065;
-- 3082: Etched Tablet
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 42009522
WHERE `ID` = 3082;
-- 3083: Encrypted Tablet
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 42009522
WHERE `ID` = 3083;
-- 3084: Rune-Inscribed Tablet
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 42009522
WHERE `ID` = 3084;
-- 3085: Hallowed Tablet
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 42009522
WHERE `ID` = 3085;
-- 3086: Glyphic Tablet
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 42009522
WHERE `ID` = 3086;
-- 3087: Etched Parchment
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 42009522
WHERE `ID` = 3087;
-- 3088: Encrypted Parchment
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 42009522
WHERE `ID` = 3088;
-- 3089: Rune-Inscribed Parchment
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 42009522
WHERE `ID` = 3089;
-- 3090: Tainted Parchment
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 42009522
WHERE `ID` = 3090;
-- 3100: Simple Letter
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 23077965
WHERE `ID` = 3100;
-- 3102: Encrypted Letter
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 23077965
WHERE `ID` = 3102;
-- 3103: Hallowed Letter
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 23077965
WHERE `ID` = 3103;
-- 3104: Glyphic Letter
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 23077965
WHERE `ID` = 3104;
-- 3105: Tainted Letter
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 23077965
WHERE `ID` = 3105;
-- 3106: Simple Rune
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 23077965
WHERE `ID` = 3106;
-- 3108: Etched Rune
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 23077965
WHERE `ID` = 3108;
-- 3109: Encrypted Rune
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 23077965
WHERE `ID` = 3109;
-- 3110: Hallowed Rune
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 23077965
WHERE `ID` = 3110;
-- 3112: Simple Memorandum
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 23077965
WHERE `ID` = 3112;
-- 3113: Encrypted Memorandum
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 23077965
WHERE `ID` = 3113;
-- 3114: Glyphic Memorandum
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 23077965
WHERE `ID` = 3114;
-- 3115: Tainted Memorandum
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 23077965
WHERE `ID` = 3115;
-- 5847: Welcome!
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 42009522
WHERE `ID` = 5847;
-- 6321: Supplying the Sepulcher
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 42009522
WHERE `ID` = 6321;
-- 6322: Michael Garrett
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 42009522
WHERE `ID` = 6322;
-- 6323: Ride to the Undercity
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 42009522
WHERE `ID` = 6323;
-- 6324: Return to Podrig
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 42009522
WHERE `ID` = 6324;
-- 8325: Reclaiming Sunstrider Isle
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 42009522
WHERE `ID` = 8325;
-- 8326: Unfortunate Measures
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 42009522
WHERE `ID` = 8326;
-- 8327: Report to Lanthan Perilon
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 42009522
WHERE `ID` = 8327;
-- 8328: Mage Training
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 42009522
WHERE `ID` = 8328;
-- 8330: Solanian's Belongings
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 42009522
WHERE `ID` = 8330;
-- 8334: Aggression
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 42009522
WHERE `ID` = 8334;
-- 8335: Felendren the Banished
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 42009522
WHERE `ID` = 8335;
-- 8336: A Fistful of Slivers
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 42009522
WHERE `ID` = 8336;
-- 8338: Tainted Arcane Sliver
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 42009522
WHERE `ID` = 8338;
-- 8345: The Shrine of Dath'Remar
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 42009522
WHERE `ID` = 8345;
-- 8347: Aiding the Outrunners
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 42009522
WHERE `ID` = 8347;
-- 8563: Warlock Training
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 42009522
WHERE `ID` = 8563;
-- 8564: Priest Training
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 42009522
WHERE `ID` = 8564;
-- 9130: Goods from Silvermoon City
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 42009522
WHERE `ID` = 9130;
-- 9133: Fly to Silvermoon City
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 42009522
WHERE `ID` = 9133;
-- 9134: Skymistress Gloaming
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 42009522
WHERE `ID` = 9134;
-- 9135: Return to Quartermaster Lymel
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 42009522
WHERE `ID` = 9135;
-- 9189: Delivery to the Sepulcher
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 42009522
WHERE `ID` = 9189;
-- 9279: You Survived!
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 23077965
WHERE `ID` = 9279;
-- 9287: Paladin Training
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 23077965
WHERE `ID` = 9287;
-- 9288: Hunter Training
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 23077965
WHERE `ID` = 9288;
-- 9290: Mage Training
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 23077965
WHERE `ID` = 9290;
-- 9291: Priest Training
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 23077965
WHERE `ID` = 9291;
-- 9328: Hero of the Sin'dorei
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 42009522
WHERE `ID` = 9328;
-- 9392: Rogue Training
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 42009522
WHERE `ID` = 9392;
-- 9393: Hunter Training
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 42009522
WHERE `ID` = 9393;
-- 9421: Shaman Training
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 23077965
WHERE `ID` = 9421;
-- 9463: Medicinal Purpose
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 23077965
WHERE `ID` = 9463;
-- 9473: An Alternative Alternative
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 23077965
WHERE `ID` = 9473;
-- 9505: The Prophecy of Velen
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 23077965
WHERE `ID` = 9505;
-- 9603: Beds, Bandages, and Beyond
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 23077965
WHERE `ID` = 9603;
-- 9604: On the Wings of a Hippogryph
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 23077965
WHERE `ID` = 9604;
-- 9605: Hippogryph Master Stephanos
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 23077965
WHERE `ID` = 9605;
-- 9606: Return to Topher Loaal
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 23077965
WHERE `ID` = 9606;
-- 9612: A Hearty Thanks!
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 23077965
WHERE `ID` = 9612;
-- 9753: What We Know...
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 23077965
WHERE `ID` = 9753;
-- 9756: What We Don't Know...
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 23077965
WHERE `ID` = 9756;
-- 9759: Ending Their World
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 23077965
WHERE `ID` = 9759;
-- 9760: Vindicator's Rest
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 23077965
WHERE `ID` = 9760;
-- 9761: Clearing the Way
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 23077965
WHERE `ID` = 9761;
-- 9762: The Unwritten Prophecy
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 23077965
WHERE `ID` = 9762;
-- 9811: Friend of the Sin'dorei
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 42009522
WHERE `ID` = 9811;
-- 10068: Well Watcher Solanian
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 42009522
WHERE `ID` = 10068;
-- 10070: Well Watcher Solanian
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 42009522
WHERE `ID` = 10070;
-- 10071: Well Watcher Solanian
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 42009522
WHERE `ID` = 10071;
-- 10072: Well Watcher Solanian
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 42009522
WHERE `ID` = 10072;
-- 10073: Well Watcher Solanian
UPDATE `quest_template` SET `AllowableRaces` = `AllowableRaces` | 42009522
WHERE `ID` = 10073;
-- Matching SQL DBC overrides, where present; loose DBCs supply all other outfit records.
UPDATE `charstartoutfit_dbc` SET `ItemID_11` = 811287,
    `DisplayItemID_11` = 21096, `InventoryType_11` = 26 WHERE `ID` = 35;
UPDATE `charstartoutfit_dbc` SET `ItemID_11` = 811287,
    `DisplayItemID_11` = 21096, `InventoryType_11` = 26 WHERE `ID` = 52;
UPDATE `charstartoutfit_dbc` SET `ItemID_9` = 811287,
    `DisplayItemID_9` = 21096, `InventoryType_9` = 26 WHERE `ID` = 474;
UPDATE `charstartoutfit_dbc` SET `ItemID_9` = 811287,
    `DisplayItemID_9` = 21096, `InventoryType_9` = 26 WHERE `ID` = 475;
UPDATE `charstartoutfit_dbc` SET `ItemID_9` = 811287,
    `DisplayItemID_9` = 21096, `InventoryType_9` = 26 WHERE `ID` = 476;
UPDATE `charstartoutfit_dbc` SET `ItemID_9` = 811287,
    `DisplayItemID_9` = 21096, `InventoryType_9` = 26 WHERE `ID` = 477;
UPDATE `charstartoutfit_dbc` SET `ItemID_10` = 811287,
    `DisplayItemID_10` = 21096, `InventoryType_10` = 26 WHERE `ID` = 488;
UPDATE `charstartoutfit_dbc` SET `ItemID_6` = 811287,
    `DisplayItemID_6` = 21096, `InventoryType_6` = 26 WHERE `ID` = 489;
UPDATE `charstartoutfit_dbc` SET `ItemID_10` = 811287,
    `DisplayItemID_10` = 21096, `InventoryType_10` = 26 WHERE `ID` = 492;
UPDATE `charstartoutfit_dbc` SET `ItemID_9` = 811287,
    `DisplayItemID_9` = 21096, `InventoryType_9` = 26 WHERE `ID` = 493;
UPDATE `charstartoutfit_dbc` SET `ItemID_9` = 811287,
    `DisplayItemID_9` = 21096, `InventoryType_9` = 26 WHERE `ID` = 550;
UPDATE `charstartoutfit_dbc` SET `ItemID_9` = 811287,
    `DisplayItemID_9` = 21096, `InventoryType_9` = 26 WHERE `ID` = 551;
UPDATE `charstartoutfit_dbc` SET `ItemID_9` = 811287,
    `DisplayItemID_9` = 21096, `InventoryType_9` = 26 WHERE `ID` = 558;
UPDATE `charstartoutfit_dbc` SET `ItemID_9` = 811287,
    `DisplayItemID_9` = 21096, `InventoryType_9` = 26 WHERE `ID` = 559;
UPDATE `charstartoutfit_dbc` SET `ItemID_10` = 811287,
    `DisplayItemID_10` = 21096, `InventoryType_10` = 26 WHERE `ID` = 614;
UPDATE `charstartoutfit_dbc` SET `ItemID_10` = 811287,
    `DisplayItemID_10` = 21096, `InventoryType_10` = 26 WHERE `ID` = 615;
UPDATE `charstartoutfit_dbc` SET `ItemID_10` = 811287,
    `DisplayItemID_10` = 21096, `InventoryType_10` = 26 WHERE `ID` = 620;
UPDATE `charstartoutfit_dbc` SET `ItemID_10` = 811287,
    `DisplayItemID_10` = 21096, `InventoryType_10` = 26 WHERE `ID` = 621;
UPDATE `charstartoutfit_dbc` SET `ItemID_10` = 811287,
    `DisplayItemID_10` = 21096, `InventoryType_10` = 26 WHERE `ID` = 622;
UPDATE `charstartoutfit_dbc` SET `ItemID_10` = 811287,
    `DisplayItemID_10` = 21096, `InventoryType_10` = 26 WHERE `ID` = 623;
UPDATE `charstartoutfit_dbc` SET `ItemID_10` = 811287,
    `DisplayItemID_10` = 21096, `InventoryType_10` = 26 WHERE `ID` = 642;
UPDATE `charstartoutfit_dbc` SET `ItemID_9` = 811287,
    `DisplayItemID_9` = 21096, `InventoryType_9` = 26 WHERE `ID` = 643;
UPDATE `charstartoutfit_dbc` SET `ItemID_9` = 811287,
    `DisplayItemID_9` = 21096, `InventoryType_9` = 26 WHERE `ID` = 733;
UPDATE `charstartoutfit_dbc` SET `ItemID_9` = 811287,
    `DisplayItemID_9` = 21096, `InventoryType_9` = 26 WHERE `ID` = 743;
UPDATE `charstartoutfit_dbc` SET `ItemID_9` = 811287,
    `DisplayItemID_9` = 21096, `InventoryType_9` = 26 WHERE `ID` = 753;
UPDATE `charstartoutfit_dbc` SET `ItemID_9` = 811287,
    `DisplayItemID_9` = 21096, `InventoryType_9` = 26 WHERE `ID` = 763;
UPDATE `charstartoutfit_dbc` SET `ItemID_9` = 811287,
    `DisplayItemID_9` = 21096, `InventoryType_9` = 26 WHERE `ID` = 793;
UPDATE `charstartoutfit_dbc` SET `ItemID_9` = 811287,
    `DisplayItemID_9` = 21096, `InventoryType_9` = 26 WHERE `ID` = 803;
COMMIT;
