DROP TEMPORARY TABLE IF EXISTS `tmp_disenchant_repairs`;
CREATE TEMPORARY TABLE `tmp_disenchant_repairs` (
    `entry` MEDIUMINT UNSIGNED NOT NULL,
    `expected_class` TINYINT UNSIGNED NOT NULL,
    `expected_subclass` TINYINT UNSIGNED NOT NULL,
    `expected_quality` TINYINT UNSIGNED NOT NULL,
    `expected_item_level` SMALLINT UNSIGNED NOT NULL,
    `expected_inventory_type` TINYINT UNSIGNED NOT NULL,
    `expected_required_level` SMALLINT UNSIGNED NOT NULL,
    `old_loot_id` MEDIUMINT UNSIGNED NOT NULL,
    `old_skill` SMALLINT NOT NULL,
    `new_loot_id` MEDIUMINT UNSIGNED NOT NULL,
    `new_skill` SMALLINT NOT NULL,
    PRIMARY KEY (`entry`)
) ENGINE=InnoDB;
DELETE FROM `tmp_disenchant_repairs`;
INSERT INTO `tmp_disenchant_repairs` (
    `entry`, `expected_class`, `expected_subclass`, `expected_quality`, `expected_item_level`,
    `expected_inventory_type`, `expected_required_level`, `old_loot_id`, `old_skill`,
    `new_loot_id`, `new_skill`
) VALUES
    -- Rockslicer
    (872, 2, 1, 3, 21, 17, 16, 23, 25, 41, 25),
    -- Overseer's Ring
    (1189, 4, 0, 2, 20, 11, 15, 0, 1, 2, 1),
    -- Buzz Saw
    (1937, 2, 7, 3, 21, 13, 16, 23, 25, 41, 25),
    -- Ring of Forlorn Spirits
    (2043, 4, 0, 3, 35, 11, 0, 5, 75, 43, 75),
    -- Crescent of Forlorn Spirits
    (2044, 2, 0, 3, 35, 13, 0, 25, 75, 43, 75),
    -- Buzzer Blade
    (2169, 2, 15, 3, 21, 13, 16, 22, 25, 41, 25),
    -- Kam's Walking Stick
    (2280, 2, 10, 3, 27, 17, 22, 24, 50, 42, 50),
    -- Fine Leather Boots
    (2307, 4, 2, 2, 18, 8, 13, 0, 1, 2, 1),
    -- Embossed Leather Cloak
    (2310, 4, 1, 2, 13, 16, 8, 0, 1, 1, 1),
    -- White Leather Jerkin
    (2311, 4, 2, 2, 13, 5, 8, 0, 1, 1, 1),
    -- Toughened Leather Armor
    (2314, 4, 2, 3, 24, 5, 19, 0, 25, 41, 25),
    -- Dark Leather Boots
    (2315, 4, 2, 2, 20, 8, 15, 0, 1, 2, 1),
    -- Dark Leather Cloak
    (2316, 4, 1, 2, 22, 16, 17, 0, 25, 3, 25),
    -- Linen Boots
    (2569, 4, 1, 2, 13, 8, 8, 0, 1, 1, 1),
    -- Reinforced Linen Cape
    (2580, 4, 1, 2, 12, 16, 7, 0, 1, 1, 1),
    -- Green Woolen Vest
    (2582, 4, 1, 2, 17, 5, 12, 0, 1, 2, 1),
    -- Bronze Mace
    (2848, 2, 4, 2, 22, 21, 17, 0, 25, 23, 25),
    -- Bronze Axe
    (2849, 2, 0, 2, 23, 21, 18, 0, 25, 23, 25),
    -- Bronze Shortsword
    (2850, 2, 7, 2, 24, 21, 19, 0, 25, 23, 25),
    -- Runed Copper Bracers
    (2854, 4, 3, 2, 19, 9, 14, 0, 1, 2, 1),
    -- Runed Copper Belt
    (2857, 4, 3, 2, 18, 6, 13, 0, 1, 2, 1),
    -- Rough Bronze Cuirass
    (2866, 4, 3, 2, 23, 5, 18, 0, 25, 3, 25),
    -- Rough Bronze Bracers
    (2867, 4, 3, 2, 23, 9, 18, 0, 25, 3, 25),
    -- Naga Heartpiercer
    (3078, 2, 2, 3, 26, 15, 21, 24, 50, 42, 50),
    -- Arced War Axe
    (3191, 2, 1, 3, 26, 17, 21, 24, 50, 42, 50),
    -- Wicked Dagger
    (3222, 2, 15, 2, 19, 13, 14, 0, 0, 22, 0),
    -- Black Wolf Bracers
    (3230, 4, 2, 3, 26, 9, 21, 4, 50, 42, 50),
    -- Runed Copper Gauntlets
    (3472, 4, 3, 2, 12, 10, 7, 0, 1, 1, 1),
    -- Rough Bronze Shoulders
    (3480, 4, 3, 2, 22, 3, 17, 0, 25, 3, 25),
    -- Hillman's Cloak
    (3719, 4, 1, 2, 30, 16, 25, 0, 50, 4, 50),
    -- Robe of Crystal Waters
    (4120, 4, 1, 3, 40, 20, 0, 6, 100, 44, 100),
    -- Nimboya's Mystical Staff
    (4134, 2, 10, 3, 46, 17, 0, 28, 150, 46, 150),
    -- Embossed Leather Gloves
    (4239, 4, 2, 2, 13, 10, 8, 0, 1, 1, 1),
    -- Fine Leather Belt
    (4246, 4, 2, 2, 16, 6, 11, 0, 1, 2, 1),
    -- Heavy Linen Gloves
    (4307, 4, 1, 2, 10, 10, 5, 0, 1, 1, 1),
    -- Green Linen Bracers
    (4308, 4, 1, 2, 12, 9, 7, 0, 1, 1, 1),
    -- Double-stitched Woolen Shoulders
    (4314, 4, 1, 2, 22, 3, 17, 0, 25, 3, 25),
    -- Reinforced Woolen Shoulders
    (4315, 4, 1, 2, 24, 3, 19, 0, 25, 3, 25),
    -- Brown Linen Pants
    (4343, 4, 1, 2, 10, 7, 5, 0, 1, 1, 1),
    -- Pit Fighter's Shield
    (4507, 4, 6, 3, 42, 14, 0, 27, 125, 45, 125),
    -- Blood-tinged Armor
    (4508, 4, 3, 3, 42, 5, 0, 7, 125, 45, 125),
    -- Pulsating Crystalline Shard
    (4743, 4, 0, 3, 50, 2, 0, 8, 150, 46, 150),
    -- Vigilant Buckler
    (4975, 4, 6, 3, 39, 14, 0, 26, 100, 44, 100),
    -- Burning Obsidian Band
    (4988, 4, 0, 2, 50, 11, 0, 0, 0, 8, 0),
    -- Mage Dragon Robe
    (4989, 4, 1, 2, 50, 20, 0, 0, 0, 8, 0),
    -- Scorched Bands
    (4990, 4, 1, 2, 50, 9, 0, 0, 0, 8, 0),
    -- Mark of the Kirin Tor
    (5004, 4, 0, 2, 35, 2, 30, 0, 0, 5, 0),
    -- Inscribed Gold Ring
    (5010, 4, 0, 2, 40, 11, 35, 0, 0, 6, 0),
    -- Rhahk'Zor's Hammer
    (5187, 2, 5, 3, 20, 17, 15, 22, 25, 41, 25),
    -- Thief's Blade
    (5192, 2, 7, 3, 22, 13, 17, 23, 25, 41, 25),
    -- Gold-flecked Gloves
    (5195, 4, 1, 3, 22, 10, 17, 3, 25, 41, 25),
    -- Smite's Reaver
    (5196, 2, 0, 3, 22, 13, 17, 23, 25, 41, 25),
    -- Cookie's Tenderizer
    (5197, 2, 4, 3, 21, 13, 16, 23, 25, 41, 25),
    -- Smelting Pants
    (5199, 4, 2, 3, 21, 7, 16, 3, 25, 41, 25),
    -- Impaling Harpoon
    (5200, 2, 6, 3, 22, 17, 20, 23, 25, 41, 25),
    -- Rugged Spaulders
    (5254, 4, 2, 3, 20, 3, 15, 22, 25, 41, 25),
    -- Serpent's Shoulders
    (5404, 4, 2, 3, 23, 3, 18, 22, 25, 41, 25),
    -- Runescale Girdle
    (5425, 4, 3, 3, 20, 6, 15, 2, 25, 41, 25),
    -- Miner's Cape
    (5444, 4, 1, 3, 19, 16, 14, 2, 25, 41, 25),
    -- Barbaric Harness
    (5739, 4, 2, 2, 38, 5, 33, 0, 100, 6, 100),
    -- Gemstone Dagger
    (5742, 2, 15, 2, 40, 13, 35, 0, 100, 26, 100),
    -- Prismstone Ring
    (5743, 4, 0, 2, 40, 11, 35, 0, 100, 6, 100),
    -- Rift Bracers
    (5943, 4, 3, 3, 25, 9, 20, 3, 25, 41, 25),
    -- Guardian Gloves
    (5966, 4, 2, 2, 38, 10, 33, 0, 100, 6, 100),
    -- Serpent Gloves
    (5970, 4, 1, 3, 23, 10, 18, 3, 25, 41, 25),
    -- Golden Scale Bracers
    (6040, 4, 3, 2, 37, 9, 32, 0, 100, 6, 100),
    -- Heavy Copper Maul
    (6214, 2, 5, 2, 16, 17, 11, 0, 1, 22, 1),
    -- Bloody Apron
    (6226, 4, 1, 3, 23, 20, 18, 3, 25, 41, 25),
    -- Green Woolen Robe
    (6243, 4, 1, 2, 18, 20, 13, 0, 1, 2, 1),
    -- Wolfmaster Cape
    (6314, 4, 1, 3, 27, 16, 22, 4, 50, 42, 50),
    -- Girdle of the Blindwatcher
    (6319, 4, 2, 3, 26, 6, 21, 4, 50, 42, 50),
    -- Baron's Scepter
    (6323, 2, 4, 3, 25, 13, 20, 23, 25, 41, 25),
    -- Fenrus' Hide
    (6340, 4, 1, 3, 26, 16, 21, 4, 50, 42, 50),
    -- Eerie Stable Lantern
    (6341, 4, 0, 3, 19, 23, 14, 22, 25, 41, 25),
    -- Rough Bronze Boots
    (6350, 4, 3, 2, 18, 8, 13, 0, 1, 2, 1),
    -- Worn Turtle Shell Shield
    (6447, 4, 6, 3, 20, 14, 15, 22, 25, 41, 25),
    -- Tail Spike
    (6448, 2, 15, 3, 22, 13, 17, 23, 25, 41, 25),
    -- Savage Trodders
    (6459, 4, 3, 3, 23, 8, 18, 3, 25, 41, 25),
    -- Robe of the Moccasin
    (6465, 4, 1, 3, 22, 20, 17, 3, 25, 41, 25),
    -- Armor of the Fang
    (6473, 4, 2, 3, 23, 5, 18, 3, 25, 41, 25),
    -- Rat Stompers
    (6478, 4, 1, 2, 23, 8, 0, 0, 0, 3, 0),
    -- Sporid Cape
    (6629, 4, 1, 3, 23, 16, 18, 3, 25, 41, 25),
    -- Feyscale Cloak
    (6632, 4, 1, 3, 20, 16, 15, 2, 25, 41, 25),
    -- Butcher's Slicer
    (6633, 2, 7, 3, 23, 13, 18, 23, 25, 41, 25),
    -- Haunting Blade
    (6641, 2, 8, 3, 26, 17, 21, 24, 50, 42, 50),
    -- Armor Piercer
    (6679, 2, 6, 3, 29, 17, 24, 24, 50, 42, 50),
    -- Thornspike
    (6681, 2, 15, 3, 32, 13, 27, 23, 75, 43, 75),
    -- Death Speaker Robes
    (6682, 4, 1, 3, 31, 20, 26, 5, 75, 43, 75),
    -- Death Speaker Mantle
    (6685, 4, 1, 3, 30, 3, 25, 4, 50, 42, 50),
    -- Tusken Helm
    (6686, 4, 3, 3, 33, 1, 28, 5, 75, 43, 75),
    -- Whisperwind Headdress
    (6688, 4, 2, 3, 32, 1, 27, 5, 75, 43, 75),
    -- Ferine Leggings
    (6690, 4, 2, 3, 34, 7, 29, 5, 75, 43, 75),
    -- Medal of Courage
    (6723, 4, 0, 3, 45, 2, 0, 7, 125, 45, 125),
    -- Ironforge Chain
    (6730, 4, 3, 2, 16, 5, 11, 0, 1, 2, 1),
    -- Ironforge Gauntlets
    (6733, 4, 3, 2, 28, 10, 23, 0, 50, 4, 50),
    -- Windstorm Hammer
    (6804, 2, 4, 3, 34, 13, 0, 26, 75, 43, 75),
    -- Dancing Flame
    (6806, 2, 19, 3, 40, 26, 0, 26, 100, 44, 100),
    -- Bands of Serra'kis
    (6902, 4, 2, 3, 27, 9, 22, 4, 50, 42, 50),
    -- Gaze Dreamer Pants
    (6903, 4, 1, 3, 28, 7, 23, 4, 50, 42, 50),
    -- Coral Reef Axe
    (6905, 2, 1, 3, 27, 17, 22, 24, 50, 42, 50),
    -- Ghamoo-ra's Bind
    (6908, 4, 1, 3, 25, 6, 20, 3, 25, 41, 25),
    -- Azure Silk Hood
    (7048, 4, 1, 2, 29, 1, 24, 0, 50, 4, 50),
    -- Silk Headband
    (7050, 4, 1, 2, 32, 1, 27, 0, 75, 5, 75),
    -- Crimson Silk Vest
    (7058, 4, 1, 2, 35, 5, 32, 0, 75, 5, 75),
    -- Crimson Silk Pantaloons
    (7062, 4, 1, 2, 39, 7, 34, 0, 100, 6, 100),
    -- Stormwind Guard Shield
    (7188, 4, 6, 2, 24, 14, 19, 0, 0, 23, 0),
    -- Light Leather Bracers
    (7281, 4, 2, 2, 14, 9, 9, 0, 1, 1, 1),
    -- Fletcher's Gloves
    (7348, 4, 2, 3, 25, 10, 20, 3, 25, 41, 25),
    -- Warrior's Honor
    (7550, 4, 0, 2, 47, 2, 42, 0, 0, 8, 0),
    -- Bloody Brass Knuckles
    (7683, 2, 13, 3, 34, 13, 29, 23, 75, 43, 75),
    -- Bloodmage Mantle
    (7684, 4, 1, 3, 35, 3, 30, 5, 75, 43, 75),
    -- Robe of Doan
    (7711, 4, 1, 3, 38, 20, 33, 6, 100, 44, 100),
    -- Mantle of Doan
    (7712, 4, 1, 3, 38, 3, 33, 6, 100, 44, 100),
    -- Dog Training Gloves
    (7756, 4, 2, 3, 34, 10, 29, 5, 75, 43, 75),
    -- Steel Plate Helm
    (7922, 4, 4, 3, 43, 1, 40, 0, 125, 45, 125),
    -- Mithril Scale Gloves
    (7925, 4, 3, 2, 44, 10, 39, 0, 125, 7, 125),
    -- Bronze Warhammer
    (7956, 2, 5, 2, 25, 17, 20, 0, 25, 23, 25),
    -- Bronze Greatsword
    (7957, 2, 8, 2, 26, 17, 21, 0, 50, 24, 50),
    -- Bronze Battle Axe
    (7958, 2, 1, 2, 27, 17, 22, 0, 50, 24, 50),
    -- Comfortable Leather Hat
    (8174, 4, 2, 3, 40, 1, 35, 6, 100, 44, 100),
    -- Nightscape Cloak
    (8195, 4, 1, 2, 46, 16, 41, 0, 150, 8, 150),
    -- Revelosh's Boots
    (9387, 4, 4, 3, 41, 8, 40, 7, 125, 45, 125),
    -- Revelosh's Armguards
    (9388, 4, 3, 3, 40, 9, 35, 6, 100, 44, 100),
    -- Revelosh's Spaulders
    (9389, 4, 2, 3, 41, 3, 36, 7, 125, 45, 125),
    -- Revelosh's Gloves
    (9390, 4, 1, 3, 40, 10, 35, 6, 100, 44, 100),
    -- Worn Running Boots
    (9398, 4, 2, 3, 40, 8, 35, 6, 100, 44, 100),
    -- Baelog's Shortbow
    (9400, 2, 2, 3, 41, 15, 36, 0, 125, 45, 125),
    -- Battered Viking Shield
    (9403, 4, 6, 3, 40, 14, 35, 0, 100, 44, 100),
    -- Rockshard Pauldrons
    (9411, 4, 3, 3, 45, 3, 40, 7, 125, 45, 125),
    -- Oilskin Leggings
    (9414, 4, 2, 3, 46, 7, 41, 8, 150, 46, 150),
    -- Galgann's Firehammer
    (9419, 2, 4, 3, 46, 13, 41, 28, 150, 46, 150),
    -- Spidertank Oilrag
    (9448, 4, 1, 3, 33, 9, 28, 5, 75, 43, 75),
    -- Gnomebot Operating Boots
    (9450, 4, 2, 3, 33, 8, 28, 5, 75, 43, 75),
    -- Gahz'rilla Fang
    (9467, 2, 15, 3, 47, 13, 42, 28, 150, 46, 150),
    -- Royal Highmark Vestments
    (9649, 4, 1, 3, 55, 20, 0, 9, 175, 47, 175),
    -- Honorguard Chestpiece
    (9650, 4, 3, 3, 55, 5, 0, 9, 175, 47, 175),
    -- Gryphon Rider's Stormhammer
    (9651, 2, 4, 3, 53, 13, 0, 29, 175, 47, 175),
    -- Gryphon Rider's Leggings
    (9652, 4, 2, 3, 53, 7, 0, 9, 175, 47, 175),
    -- Strength of the Treant
    (9683, 2, 10, 3, 51, 17, 0, 28, 175, 47, 175),
    -- Force of the Hippogryph
    (9684, 2, 0, 3, 51, 13, 0, 29, 175, 47, 175),
    -- Spirit of the Faerie Dragon
    (9686, 2, 4, 3, 51, 13, 0, 29, 175, 47, 175),
    -- Stormcloth Pants
    (10010, 4, 1, 2, 44, 7, 39, 0, 125, 7, 125),
    -- Stormcloth Gloves
    (10011, 4, 1, 2, 44, 10, 39, 0, 125, 7, 125),
    -- Stormcloth Vest
    (10020, 4, 1, 2, 45, 5, 40, 0, 125, 7, 125),
    -- Stormcloth Headband
    (10032, 4, 1, 2, 48, 1, 43, 0, 150, 8, 150),
    -- Stormcloth Shoulders
    (10038, 4, 1, 2, 49, 3, 44, 0, 150, 8, 150),
    -- Stormcloth Boots
    (10039, 4, 1, 2, 50, 8, 45, 0, 150, 8, 150),
    -- Simple Kilt
    (10047, 4, 1, 2, 15, 7, 10, 0, 1, 1, 1),
    -- Blackened Defias Belt
    (10403, 4, 2, 3, 22, 6, 17, 3, 25, 41, 25),
    -- Footpads of the Fang
    (10411, 4, 2, 3, 23, 8, 18, 3, 25, 41, 25),
    -- Belt of the Fang
    (10412, 4, 2, 3, 21, 6, 16, 3, 25, 41, 25),
    -- Gloves of the Fang
    (10413, 4, 2, 3, 19, 10, 14, 2, 25, 41, 25),
    -- Will of the Mountain Giant
    (10652, 2, 1, 3, 51, 17, 0, 29, 175, 47, 175),
    -- Aegis of Battle
    (10686, 4, 6, 3, 55, 14, 0, 29, 175, 47, 175),
    -- Swine Fists
    (10760, 4, 2, 3, 39, 10, 34, 6, 100, 44, 100),
    -- Bonefingers
    (10765, 4, 2, 3, 43, 10, 38, 7, 125, 45, 125),
    -- Glutton's Cleaver
    (10772, 2, 0, 3, 41, 13, 36, 27, 125, 45, 125),
    -- Atal'ai Leggings
    (10785, 4, 2, 3, 52, 7, 47, 9, 175, 47, 175),
    -- Atal'ai Boots
    (10786, 4, 3, 3, 52, 8, 47, 9, 175, 47, 175),
    -- Atal'ai Girdle
    (10788, 4, 4, 3, 52, 6, 47, 9, 175, 47, 175),
    -- Wingveil Cloak
    (10802, 4, 1, 3, 52, 16, 47, 9, 175, 47, 175),
    -- Blade of the Wretched
    (10803, 2, 7, 3, 54, 13, 49, 29, 175, 47, 175),
    -- Fist of the Damned
    (10804, 2, 4, 3, 54, 13, 49, 29, 175, 47, 175),
    -- Eater of the Dead
    (10805, 2, 0, 3, 54, 13, 49, 29, 175, 47, 175),
    -- Darkwater Talwar
    (11121, 2, 7, 3, 26, 13, 21, 24, 50, 42, 50),
    -- Emberscale Cape
    (11311, 4, 1, 3, 46, 16, 41, 8, 150, 46, 150),
    -- Dark Iron Plate
    (11604, 4, 4, 3, 65, 5, 54, 48, 200, 48, 225),
    -- Incendic Bracers
    (11768, 4, 1, 3, 57, 9, 52, 10, 200, 48, 200),
    -- Dark Iron Ring
    (11945, 4, 0, 3, 53, 11, 48, 9, 175, 47, 175),
    -- Fire Opal Necklace
    (11946, 4, 0, 3, 52, 2, 47, 9, 175, 47, 175),
    -- Brindlethorn Tunic
    (12104, 4, 2, 2, 60, 5, 0, 0, 0, 10, 0),
    -- Boulderskin Breastplate
    (12106, 4, 4, 2, 60, 5, 0, 0, 0, 10, 0),
    -- Whispersilk Leggings
    (12107, 4, 1, 2, 60, 7, 0, 0, 0, 10, 0),
    -- Dawnbringer Shoulders
    (12625, 4, 4, 4, 65, 3, 53, 48, 200, 65, 225),
    -- Thorium Greatsword
    (12764, 2, 8, 2, 52, 17, 47, 0, 175, 29, 175),
    -- Bleakwood Hew
    (12769, 2, 1, 3, 54, 17, 49, 0, 175, 47, 175),
    -- Rune Edge
    (12779, 2, 0, 2, 57, 13, 52, 0, 200, 30, 200),
    -- Arcanite Reaper
    (12784, 2, 1, 4, 70, 17, 58, 49, 225, 65, 225),
    -- Arcanite Champion
    (12790, 2, 8, 4, 70, 17, 58, 49, 225, 65, 225),
    -- Masterwork Stormhammer
    (12794, 2, 4, 4, 69, 13, 57, 49, 225, 65, 225),
    -- Blood Talon
    (12795, 2, 13, 3, 60, 21, 55, 0, 200, 48, 200),
    -- Hammer of the Titans
    (12796, 2, 5, 4, 70, 17, 58, 49, 225, 65, 225),
    -- Darkspear
    (12802, 2, 6, 3, 60, 17, 55, 0, 200, 48, 200),
    -- General's Ceremonial Plate
    (12970, 4, 4, 3, 63, 5, 58, 0, 0, 48, 0),
    -- Widow's Clutch
    (13080, 4, 1, 3, 63, 20, 58, 0, 0, 48, 0),
    -- Breastplate of the Chosen
    (13090, 4, 3, 3, 63, 5, 58, 0, 0, 48, 0),
    -- Smokey's Lighter
    (13171, 4, 0, 2, 61, 12, 0, 49, 225, 11, 225),
    -- Ring of the Dawn
    (13812, 4, 0, 2, 58, 11, 0, 0, 0, 10, 0),
    -- Mooncloth Vest
    (14138, 4, 1, 3, 63, 5, 55, 49, 200, 48, 225),
    -- Cursed Felblade
    (14145, 2, 7, 3, 18, 13, 13, 22, 25, 41, 25),
    -- Cavedweller Bracers
    (14147, 4, 3, 3, 18, 9, 13, 2, 25, 41, 25),
    -- Crystalline Cuffs
    (14148, 4, 1, 3, 18, 9, 13, 2, 25, 41, 25),
    -- Subterranean Cape
    (14149, 4, 1, 3, 18, 16, 13, 2, 25, 41, 25),
    -- Robe of Evocation
    (14150, 4, 1, 3, 18, 20, 13, 2, 25, 41, 25),
    -- Chanting Blade
    (14151, 2, 15, 3, 18, 13, 13, 22, 25, 41, 25),
    -- Black Dragonscale Breastplate
    (15050, 4, 3, 3, 65, 5, 53, 48, 200, 48, 225),
    -- Black Dragonscale Shoulders
    (15051, 4, 3, 3, 65, 3, 55, 49, 200, 48, 225),
    -- Black Dragonscale Leggings
    (15052, 4, 3, 3, 65, 7, 57, 49, 200, 48, 225),
    -- Volcanic Breastplate
    (15053, 4, 2, 3, 65, 5, 52, 10, 200, 48, 225),
    -- Volcanic Leggings
    (15054, 4, 2, 3, 60, 7, 49, 9, 175, 48, 200),
    -- Volcanic Shoulders
    (15055, 4, 2, 3, 63, 3, 56, 11, 225, 48, 225),
    -- Devilcore Leggings
    (15062, 4, 2, 4, 65, 7, 55, 49, 200, 65, 225),
    -- Devilcore Gauntlets
    (15063, 4, 2, 4, 65, 10, 53, 48, 200, 65, 225),
    -- Warbear Harness
    (15064, 4, 2, 4, 65, 5, 50, 47, 175, 65, 225),
    -- Warbear Woolies
    (15065, 4, 2, 4, 65, 7, 52, 48, 200, 65, 225),
    -- Wingborne Boots
    (15104, 4, 1, 3, 39, 8, 0, 6, 100, 44, 100),
    -- Heroic Commendation Medal
    (15799, 4, 0, 3, 58, 2, 0, 10, 200, 48, 200),
    -- Intrepid Shortsword
    (15800, 2, 7, 3, 58, 13, 0, 30, 200, 48, 200),
    -- Valiant Shortsword
    (15801, 2, 7, 3, 58, 13, 0, 30, 200, 48, 200),
    -- Mooncloth Boots
    (15802, 4, 1, 4, 65, 8, 51, 48, 200, 65, 225),
    -- Aquarius Belt
    (16608, 4, 2, 3, 21, 6, 0, 2, 25, 41, 25),
    -- Corehound Boots
    (16982, 4, 2, 4, 71, 8, 54, 64, 200, 65, 225),
    -- Dark Iron Leggings
    (17013, 4, 4, 4, 71, 7, 55, 64, 200, 65, 225),
    -- Dark Iron Bracers
    (17014, 4, 4, 4, 71, 9, 54, 64, 200, 65, 225),
    -- Dark Iron Destroyer
    (17016, 2, 0, 4, 70, 13, 60, 49, 225, 65, 225),
    -- Chloromesh Girdle
    (17750, 4, 1, 3, 51, 6, 46, 9, 175, 47, 175),
    -- Brusslehide Leggings
    (17751, 4, 2, 3, 51, 7, 46, 9, 175, 47, 175),
    -- Timbermaw Brawlers
    (19049, 4, 2, 4, 65, 10, 59, 49, 225, 65, 225),
    -- Mantle of the Timbermaw
    (19050, 4, 1, 4, 65, 3, 59, 49, 225, 65, 225),
    -- Girdle of the Dawn
    (19051, 4, 4, 4, 65, 6, 53, 48, 200, 65, 225),
    -- Dawn Treaders
    (19052, 4, 2, 4, 65, 8, 53, 48, 200, 65, 225),
    -- Gloves of the Dawn
    (19057, 4, 4, 4, 65, 10, 59, 49, 225, 65, 225),
    -- Everglowing Robe
    (19129, 4, 1, 2, 49, 20, 0, 0, 150, 8, 150),
    -- Dusty Mail Boots
    (19509, 4, 3, 3, 41, 8, 36, 7, 125, 45, 125),
    -- Primalist's Seal
    (19863, 4, 0, 4, 67, 11, 60, 49, 225, 65, 225),
    -- Blooddrenched Grips
    (19869, 4, 2, 4, 67, 10, 60, 49, 225, 65, 225),
    -- Hakkari Loa Cloak
    (19870, 4, 1, 4, 67, 16, 60, 49, 225, 65, 225),
    -- Talisman of Protection
    (19871, 4, 0, 4, 65, 2, 60, 49, 225, 65, 225),
    -- Overlord's Crimson Band
    (19873, 4, 0, 4, 67, 11, 60, 49, 225, 65, 225),
    -- Bloodstained Coif
    (19875, 4, 3, 4, 67, 1, 60, 49, 225, 65, 225),
    -- Animist's Leggings
    (19877, 4, 2, 4, 67, 7, 60, 49, 225, 65, 225),
    -- Bloodsoaked Pauldrons
    (19878, 4, 4, 4, 67, 3, 60, 49, 225, 65, 225),
    -- The Hexxer's Cover
    (19886, 4, 1, 4, 67, 1, 60, 49, 225, 65, 225),
    -- Bloodstained Legplates
    (19887, 4, 3, 4, 67, 7, 60, 49, 225, 65, 225),
    -- Overlord's Embrace
    (19888, 4, 1, 4, 67, 16, 60, 49, 225, 65, 225),
    -- Blooddrenched Leggings
    (19889, 4, 2, 4, 67, 7, 60, 49, 225, 65, 225),
    -- Animist's Boots
    (19892, 4, 2, 4, 67, 8, 60, 49, 225, 65, 225),
    -- Zanzil's Seal
    (19893, 4, 0, 4, 67, 11, 60, 49, 225, 65, 225),
    -- Bloodsoaked Gauntlets
    (19894, 4, 4, 4, 67, 10, 60, 49, 225, 65, 225),
    -- Bloodtinged Kilt
    (19895, 4, 1, 4, 67, 7, 60, 49, 225, 65, 225),
    -- Seal of Jin
    (19898, 4, 0, 4, 65, 11, 60, 49, 225, 65, 225),
    -- Ritualistic Legguards
    (19899, 4, 1, 4, 65, 7, 60, 49, 225, 65, 225),
    -- Zulian Stone Axe
    (19900, 2, 1, 4, 65, 17, 60, 49, 225, 65, 225),
    -- Zulian Slicer
    (19901, 2, 7, 4, 65, 13, 60, 49, 225, 65, 225),
    -- Zanzil's Band
    (19905, 4, 0, 4, 65, 11, 60, 49, 225, 65, 225),
    -- Blooddrenched Footpads
    (19906, 4, 2, 4, 65, 8, 60, 49, 225, 65, 225),
    -- Zulian Tigerhide Cloak
    (19907, 4, 1, 4, 65, 16, 60, 49, 225, 65, 225),
    -- Overlord's Onyx Band
    (19912, 4, 0, 4, 65, 11, 60, 49, 225, 65, 225),
    -- Bloodsoaked Greaves
    (19913, 4, 4, 4, 65, 8, 60, 49, 225, 65, 225),
    -- Zulian Defender
    (19915, 4, 6, 4, 65, 14, 60, 49, 225, 65, 225),
    -- Bloodstained Greaves
    (19919, 4, 3, 4, 65, 8, 60, 49, 225, 65, 225),
    -- Primalist's Band
    (19920, 4, 0, 4, 65, 11, 60, 49, 225, 65, 225),
    -- Arlokk's Hoodoo Stick
    (19922, 4, 0, 4, 65, 23, 60, 49, 225, 65, 225),
    -- Jeklik's Opaline Talisman
    (19923, 4, 0, 4, 65, 2, 60, 49, 225, 65, 225),
    -- Band of Jin
    (19925, 4, 0, 4, 65, 11, 60, 49, 225, 65, 225),
    -- Animist's Spaulders
    (19928, 4, 2, 4, 65, 3, 60, 49, 225, 65, 225),
    -- Bloodtinged Gloves
    (19929, 4, 1, 4, 67, 10, 60, 49, 225, 65, 225),
    -- Mar'li's Eye
    (19930, 4, 0, 4, 65, 12, 60, 49, 225, 65, 225),
    -- Tigule's Harpoon
    (19946, 2, 6, 4, 68, 17, 60, 49, 225, 65, 225),
    -- Nat Pagle's Broken Reel
    (19947, 4, 0, 4, 65, 12, 60, 49, 225, 65, 225),
    -- Gri'lek's Grinder
    (19961, 2, 4, 4, 65, 13, 60, 49, 225, 65, 225),
    -- Gri'lek's Carver
    (19962, 2, 1, 4, 65, 17, 60, 49, 225, 65, 225),
    -- Pitchfork of Madness
    (19963, 2, 6, 4, 68, 17, 60, 49, 225, 65, 225),
    -- Renataki's Soul Conduit
    (19964, 2, 7, 4, 65, 21, 60, 49, 225, 65, 225),
    -- Wushoolay's Poker
    (19965, 2, 15, 4, 65, 21, 60, 49, 225, 65, 225),
    -- Thoughtblighter
    (19967, 2, 19, 4, 65, 26, 60, 49, 225, 65, 225),
    -- Hoodoo Hunting Bow
    (19993, 2, 2, 4, 65, 15, 60, 49, 225, 65, 225),
    -- Seafury Leggings
    (20260, 4, 3, 4, 65, 7, 60, 49, 225, 65, 225),
    -- Seafury Boots
    (20262, 4, 3, 4, 65, 8, 60, 49, 225, 65, 225),
    -- Peacekeeper Boots
    (20265, 4, 4, 4, 65, 8, 60, 49, 225, 65, 225),
    -- Peacekeeper Leggings
    (20266, 4, 4, 4, 65, 7, 60, 49, 225, 65, 225),
    -- Green Dragonscale Gauntlets
    (20296, 4, 3, 3, 56, 10, 51, 48, 175, 48, 200),
    -- Sandstalker Bracers
    (20476, 4, 3, 4, 75, 9, 57, 49, 225, 65, 225),
    -- Sandstalker Gauntlets
    (20477, 4, 3, 4, 75, 10, 57, 49, 225, 65, 225),
    -- Sandstalker Breastplate
    (20478, 4, 3, 4, 75, 5, 57, 49, 225, 65, 225),
    -- Spitfire Breastplate
    (20479, 4, 3, 4, 75, 5, 57, 49, 225, 65, 225),
    -- Spitfire Gauntlets
    (20480, 4, 3, 4, 75, 10, 57, 49, 225, 65, 225),
    -- Spitfire Bracers
    (20481, 4, 3, 4, 75, 9, 57, 49, 225, 65, 225),
    -- Sturdy Male Dwarf Mask
    (20591, 4, 0, 2, 45, 1, 0, 0, 125, 7, 125),
    -- Sturdy Male Tauren Mask
    (20596, 4, 0, 2, 45, 1, 0, 0, 125, 7, 125),
    -- Sandstrider's Mark
    (20646, 2, 2, 3, 59, 15, 0, 30, 200, 48, 200),
    -- Black Crystal Dagger
    (20647, 2, 15, 3, 59, 21, 0, 30, 200, 48, 200),
    -- Gloves of Earthen Power
    (21178, 4, 2, 4, 65, 10, 0, 49, 225, 65, 225),
    -- Band of Earthen Wrath
    (21179, 4, 0, 4, 65, 11, 0, 49, 225, 65, 225),
    -- Grace of Earth
    (21181, 4, 0, 4, 70, 12, 0, 49, 225, 65, 225),
    -- Band of Earthen Might
    (21182, 4, 0, 4, 70, 11, 0, 49, 225, 65, 225),
    -- Earthpower Vest
    (21183, 4, 1, 4, 70, 5, 0, 49, 225, 65, 225),
    -- Earthweave Cloak
    (21187, 4, 1, 4, 65, 16, 0, 49, 225, 65, 225),
    -- Stormshroud Gloves
    (21278, 4, 2, 3, 62, 10, 57, 49, 175, 48, 225),
    -- Southwind Helm
    (21455, 4, 2, 4, 75, 1, 60, 49, 225, 65, 225),
    -- Mantle of Maz'Nadir
    (21468, 4, 1, 4, 75, 3, 60, 49, 225, 65, 225),
    -- Gauntlets of Southwind
    (21469, 4, 2, 4, 75, 10, 60, 49, 225, 65, 225),
    -- Cloak of the Savior
    (21470, 4, 1, 4, 75, 16, 60, 49, 225, 65, 225),
    -- Eye of Moam
    (21473, 4, 0, 4, 75, 12, 60, 49, 225, 65, 225),
    -- Chitinous Shoulderguards
    (21474, 4, 2, 4, 75, 3, 60, 49, 225, 65, 225),
    -- Legplates of the Destroyer
    (21475, 4, 4, 4, 75, 7, 60, 49, 225, 65, 225),
    -- Obsidian Scaled Leggings
    (21476, 4, 3, 4, 75, 7, 60, 49, 225, 65, 225),
    -- Ring of Fury
    (21477, 4, 0, 4, 75, 11, 60, 49, 225, 65, 225),
    -- Scaled Silithid Gauntlets
    (21480, 4, 3, 4, 75, 10, 60, 49, 225, 65, 225),
    -- Boots of the Desert Protector
    (21481, 4, 4, 4, 75, 8, 60, 49, 225, 65, 225),
    -- Boots of the Fiery Sands
    (21482, 4, 3, 4, 75, 8, 60, 49, 225, 65, 225),
    -- Ring of the Desert Winds
    (21483, 4, 0, 4, 75, 11, 60, 49, 225, 65, 225),
    -- Helm of Regrowth
    (21484, 4, 2, 4, 75, 1, 60, 49, 225, 65, 225),
    -- Fetish of Chitinous Spikes
    (21488, 4, 0, 4, 75, 12, 60, 49, 225, 65, 225),
    -- Quicksand Waders
    (21489, 4, 1, 4, 75, 8, 60, 49, 225, 65, 225),
    -- Slime Kickers
    (21490, 4, 4, 4, 75, 8, 60, 49, 225, 65, 225),
    -- Scaled Bracers of the Gorger
    (21491, 4, 2, 4, 75, 9, 60, 49, 225, 65, 225),
    -- Southwind's Grasp
    (21494, 4, 2, 4, 75, 6, 60, 49, 225, 65, 225),
    -- Legplates of the Qiraji Command
    (21495, 4, 4, 4, 75, 7, 60, 49, 225, 65, 225),
    -- Bracers of Qiraji Command
    (21496, 4, 1, 4, 75, 9, 60, 49, 225, 65, 225),
    -- Boots of the Qiraji General
    (21497, 4, 3, 4, 75, 8, 60, 49, 225, 65, 225),
    -- Belt of the Inquisition
    (21500, 4, 1, 4, 75, 6, 60, 49, 225, 65, 225),
    -- Toughened Silithid Hide Gloves
    (21501, 4, 2, 4, 75, 10, 60, 49, 225, 65, 225),
    -- Sand Reaver Wristguards
    (21502, 4, 3, 4, 75, 9, 60, 49, 225, 65, 225),
    -- Belt of the Sand Reaver
    (21503, 4, 4, 4, 75, 6, 60, 49, 225, 65, 225),
    -- Wristguards of Elemental Fury
    (21588, 4, 3, 4, 88, 9, 60, 0, 0, 65, 0),
    -- Silithid Husked Launcher
    (21800, 2, 3, 4, 75, 26, 60, 49, 225, 65, 225),
    -- Antenna of Invigoration
    (21801, 2, 19, 4, 75, 26, 60, 49, 225, 65, 225),
    -- The Lost Kris of Zedd
    (21802, 2, 15, 4, 75, 21, 60, 49, 225, 65, 225),
    -- Helm of the Holy Avenger
    (21803, 4, 4, 4, 75, 1, 60, 49, 225, 65, 225),
    -- Coif of Elemental Fury
    (21804, 4, 3, 4, 75, 1, 60, 49, 225, 65, 225),
    -- Gavel of Qiraji Authority
    (21806, 2, 5, 4, 75, 17, 60, 49, 225, 65, 225),
    -- Fury of the Forgotten Swarm
    (21809, 4, 0, 4, 75, 2, 60, 49, 225, 65, 225),
    -- Treads of the Wandering Nomad
    (21810, 4, 1, 4, 75, 8, 60, 49, 225, 65, 225),
    -- Gloves of the Fallen Prophet
    (21890, 4, 3, 4, 78, 10, 60, 0, 225, 65, 225),
    -- Gauntlets of Heroism
    (21998, 4, 4, 4, 55, 10, 0, 63, 200, 63, 175),
    -- Darkmantle Gloves
    (22006, 4, 2, 4, 55, 10, 0, 63, 200, 63, 175),
    -- Beastmaster's Gloves
    (22015, 4, 3, 4, 55, 10, 0, 63, 200, 63, 175),
    -- Sorcerer's Gloves
    (22066, 4, 1, 4, 55, 10, 0, 63, 200, 63, 175),
    -- Deathmist Wraps
    (22077, 4, 1, 4, 55, 10, 0, 63, 200, 63, 175),
    -- Virtuous Gloves
    (22081, 4, 1, 4, 55, 10, 0, 63, 200, 63, 175),
    -- Soulforge Gauntlets
    (22090, 4, 4, 4, 55, 10, 0, 63, 200, 63, 175),
    -- Gauntlets of The Five Thunders
    (22099, 4, 3, 4, 55, 10, 0, 63, 200, 63, 175),
    -- Feralheart Gloves
    (22110, 4, 2, 4, 55, 10, 0, 63, 200, 63, 175),
    -- Light Obsidian Belt
    (22195, 4, 3, 4, 75, 6, 60, 49, 225, 65, 225),
    -- Heavy Obsidian Belt
    (22197, 4, 4, 4, 75, 6, 60, 49, 225, 65, 225),
    -- Fahrad's Reloading Repeater
    (22347, 2, 18, 4, 70, 26, 0, 49, 225, 65, 225),
    -- Doomulus Prime
    (22348, 2, 5, 4, 70, 17, 0, 49, 225, 65, 225),
    -- The Thunderwood Poker
    (22377, 2, 15, 4, 70, 13, 0, 49, 225, 65, 225),
    -- Ravenholdt Slicer
    (22378, 2, 7, 4, 70, 13, 0, 49, 225, 65, 225),
    -- Shivsprocket's Shiv
    (22379, 2, 15, 4, 70, 21, 0, 49, 225, 65, 225),
    -- Simone's Cultivating Hammer
    (22380, 2, 4, 4, 70, 21, 0, 49, 225, 65, 225),
    -- The Purifier
    (22656, 2, 3, 4, 77, 26, 0, 64, 200, 65, 225),
    -- Amulet of the Dawn
    (22657, 4, 0, 4, 77, 2, 0, 64, 200, 65, 225),
    -- Medallion of the Dawn
    (22659, 4, 0, 4, 77, 2, 0, 64, 200, 65, 225),
    -- Bracers of Hope
    (22667, 4, 1, 4, 77, 9, 0, 64, 200, 65, 225),
    -- Bracers of Subterfuge
    (22668, 4, 2, 4, 77, 9, 0, 64, 200, 65, 225),
    -- Talisman of Ascendance
    (22678, 4, 0, 4, 77, 12, 0, 64, 200, 65, 225),
    -- Band of Resolution
    (22680, 4, 0, 4, 75, 11, 0, 49, 225, 65, 225),
    -- Band of Piety
    (22681, 4, 0, 4, 75, 11, 0, 49, 225, 65, 225),
    -- Verimonde's Last Resort
    (22688, 2, 15, 4, 75, 21, 0, 49, 225, 65, 225),
    -- Sanctified Leather Helm
    (22689, 4, 2, 4, 75, 1, 0, 49, 225, 65, 225),
    -- Leggings of the Plague Hunter
    (22690, 4, 3, 4, 75, 7, 0, 49, 225, 65, 225),
    -- Cloak of the Hakkari Worshippers
    (22711, 4, 1, 4, 65, 16, 60, 49, 225, 65, 225),
    -- Might of the Tribe
    (22712, 4, 1, 4, 65, 16, 60, 49, 225, 65, 225),
    -- Sacrificial Gauntlets
    (22714, 4, 4, 4, 65, 10, 60, 49, 225, 65, 225),
    -- Gloves of the Tormented
    (22715, 4, 3, 4, 65, 10, 60, 49, 225, 65, 225),
    -- Belt of Untapped Power
    (22716, 4, 1, 4, 65, 6, 60, 49, 225, 65, 225),
    -- Blooddrenched Mask
    (22718, 4, 2, 4, 65, 1, 60, 49, 225, 65, 225),
    -- Zulian Headdress
    (22720, 4, 1, 4, 65, 1, 60, 49, 225, 65, 225),
    -- Sylvan Vest
    (22756, 4, 1, 4, 75, 5, 60, 49, 225, 65, 225),
    -- Sylvan Crown
    (22757, 4, 1, 4, 75, 1, 60, 49, 225, 65, 225),
    -- Sylvan Shoulders
    (22758, 4, 1, 4, 75, 3, 60, 49, 225, 65, 225),
    -- Bramblewood Helm
    (22759, 4, 2, 4, 75, 1, 60, 49, 225, 65, 225),
    -- Bramblewood Boots
    (22760, 4, 2, 4, 75, 8, 60, 49, 225, 65, 225),
    -- Bramblewood Belt
    (22761, 4, 2, 4, 75, 6, 60, 49, 225, 65, 225),
    -- Ironvine Breastplate
    (22762, 4, 4, 4, 75, 5, 60, 49, 225, 65, 225),
    -- Ironvine Gloves
    (22763, 4, 4, 4, 75, 10, 60, 49, 225, 65, 225),
    -- Ironvine Belt
    (22764, 4, 4, 4, 75, 6, 60, 49, 225, 65, 225),
    -- Fists of the Unrelenting
    (23072, 4, 4, 4, 90, 10, 60, 0, 300, 65, 300),
    -- Robe of Undead Cleansing
    (23085, 4, 1, 4, 70, 20, 58, 49, 225, 65, 225),
    -- Breastplate of Undead Slaying
    (23087, 4, 4, 4, 70, 5, 58, 49, 225, 65, 225),
    -- Chestguard of Undead Slaying
    (23088, 4, 3, 4, 70, 5, 58, 49, 225, 65, 225),
    -- Tunic of Undead Slaying
    (23089, 4, 2, 4, 70, 5, 58, 49, 225, 65, 225),
    -- Blood-Tempered Ranseur
    (25464, 2, 6, 3, 23, 17, 0, 41, 50, 41, 25),
    -- Vicious Hawkstrider Hauberk
    (34228, 4, 3, 4, 159, 5, 70, 0, 300, 67, 300),
    -- Aegis of Angelic Fortune
    (34231, 4, 6, 4, 154, 14, 70, 0, 300, 67, 300),
    -- Fel Conquerer Raiments
    (34232, 4, 1, 4, 159, 20, 70, 0, 300, 67, 300),
    -- Cloak of Unforgivable Sin
    (34241, 4, 1, 4, 164, 16, 70, 0, 300, 67, 300),
    -- Tattered Cape of Antonidas
    (34242, 4, 1, 4, 164, 16, 70, 0, 300, 67, 300),
    -- Apolyon, the Soul-Render
    (34247, 2, 8, 4, 164, 17, 70, 0, 300, 67, 300),
    -- Crux of the Apocalypse
    (34329, 2, 15, 4, 164, 13, 70, 0, 300, 67, 300),
    -- Hand of the Deceiver
    (34331, 2, 13, 4, 164, 21, 70, 0, 300, 67, 300),
    -- Coif of Alleria
    (34333, 4, 3, 4, 164, 1, 70, 0, 300, 67, 300),
    -- Hammer of Sanctification
    (34335, 2, 4, 4, 164, 21, 70, 0, 300, 67, 300),
    -- Sunflare
    (34336, 2, 15, 4, 164, 21, 70, 0, 300, 67, 300),
    -- Golden Staff of the Sin'dorei
    (34337, 2, 10, 4, 164, 17, 70, 0, 300, 67, 300),
    -- Dark Conjuror's Collar
    (34340, 4, 1, 4, 164, 1, 70, 0, 300, 67, 300),
    -- Borderland Paingrips
    (34341, 4, 4, 4, 164, 10, 70, 0, 300, 67, 300),
    -- Thalassian Ranger Gauntlets
    (34343, 4, 3, 4, 164, 10, 70, 0, 300, 67, 300),
    -- Handguards of Defiled Worlds
    (34344, 4, 1, 4, 164, 10, 70, 0, 300, 67, 300),
    -- Lightning Etched Specs
    (34355, 4, 3, 4, 159, 1, 70, 0, 300, 67, 300),
    -- Leather Gauntlets of the Sun
    (34372, 4, 2, 4, 159, 10, 70, 0, 300, 67, 300),
    -- Fletcher's Gloves of the Phoenix
    (34374, 4, 3, 4, 159, 10, 70, 0, 300, 67, 300),
    -- Sun-Drenched Scale Gloves
    (34376, 4, 3, 4, 159, 10, 70, 0, 300, 67, 300),
    -- Hard Khorium Battlefists
    (34378, 4, 4, 4, 159, 10, 70, 0, 300, 67, 300),
    -- Blackened Naaru Sliver
    (34427, 4, 0, 4, 154, 12, 70, 0, 300, 67, 300),
    -- Glimmering Naaru Sliver
    (34430, 4, 0, 4, 154, 12, 70, 0, 300, 67, 300),
    -- Sin'dorei Band of Dominance
    (35282, 4, 0, 4, 141, 11, 70, 0, 300, 67, 300),
    -- Sin'dorei Band of Salvation
    (35283, 4, 0, 4, 141, 11, 70, 0, 300, 67, 300),
    -- Sin'dorei Band of Triumph
    (35284, 4, 0, 4, 141, 11, 70, 0, 300, 67, 300),
    -- Sin'dorei Pendant of Conquest
    (35290, 4, 0, 4, 141, 2, 70, 0, 300, 67, 300),
    -- Sin'dorei Pendant of Salvation
    (35291, 4, 0, 4, 141, 2, 70, 0, 300, 67, 300),
    -- Sin'dorei Pendant of Triumph
    (35292, 4, 0, 4, 141, 2, 70, 0, 300, 67, 300),
    -- Frostscythe of Lord Ahune
    (35514, 2, 10, 4, 110, 17, 70, 0, 300, 67, 300),
    -- Direbrew's Shanker
    (37597, 2, 15, 4, 115, 13, 70, 0, 300, 67, 300),
    -- Don Carlos' Famous Hat
    (38506, 4, 1, 3, 115, 1, 0, 0, 275, 52, 275),
    -- Draenor's Honor
    (111006, 2, 19, 3, 85, 26, 60, 32, 225, 50, 225),
    -- Boots of the Portal Guardian
    (314800, 4, 3, 3, 115, 8, 70, 54, 325, 52, 275),
    -- Stormwind Sabre
    (360016, 2, 7, 2, 16, 21, 0, 21, 1, 22, 1),
    -- Stormwind Mantle
    (360017, 4, 1, 2, 16, 3, 0, 1, 1, 2, 1),
    -- Stormwind Staff
    (360018, 2, 10, 2, 16, 17, 0, 21, 1, 22, 1),
    -- Stormwind Cloak
    (360019, 4, 1, 2, 16, 16, 0, 1, 1, 2, 1),
    -- King's Road Dirk
    (360020, 2, 15, 2, 16, 13, 0, 21, 1, 22, 1),
    -- King's Road Wristguards
    (360021, 4, 3, 2, 16, 9, 0, 1, 1, 2, 1),
    -- King's Road Mace
    (360022, 2, 4, 2, 16, 21, 0, 21, 1, 22, 1),
    -- King's Road Treads
    (360023, 4, 3, 2, 16, 8, 0, 1, 1, 2, 1),
    -- Thunderbrew Treads
    (360036, 4, 3, 2, 16, 8, 0, 1, 1, 2, 1),
    -- Thunderbrew Sabre
    (360037, 2, 7, 2, 16, 21, 0, 21, 1, 22, 1),
    -- Thunderbrew Mantle
    (360038, 4, 1, 2, 16, 3, 0, 1, 1, 2, 1),
    -- Thunderbrew Staff
    (360039, 2, 10, 2, 16, 17, 0, 21, 1, 22, 1),
    -- Bronzebeard Cloak
    (360040, 4, 1, 2, 16, 16, 0, 1, 1, 2, 1),
    -- Bronzebeard Dirk
    (360041, 2, 15, 2, 16, 13, 0, 21, 1, 22, 1),
    -- Bronzebeard Wristguards
    (360042, 4, 3, 2, 16, 9, 0, 1, 1, 2, 1),
    -- Bronzebeard Mace
    (360043, 2, 4, 2, 16, 21, 0, 21, 1, 22, 1),
    -- Ironforge Treads
    (360044, 4, 3, 2, 18, 8, 0, 1, 1, 2, 1),
    -- Ironforge Sabre
    (360045, 2, 7, 2, 18, 21, 0, 21, 1, 22, 1),
    -- Ironforge Mantle
    (360046, 4, 1, 2, 18, 3, 0, 1, 1, 2, 1),
    -- Ironforge Staff
    (360047, 2, 10, 2, 18, 17, 0, 21, 1, 22, 1),
    -- Grovewarden Dirk
    (360062, 2, 15, 2, 16, 13, 0, 21, 1, 22, 1),
    -- Grovewarden Wristguards
    (360063, 4, 3, 2, 16, 9, 0, 1, 1, 2, 1),
    -- Starbreeze Mace
    (360064, 2, 4, 2, 16, 21, 0, 21, 1, 22, 1),
    -- Starbreeze Treads
    (360065, 4, 3, 2, 16, 8, 0, 1, 1, 2, 1),
    -- Starbreeze Sabre
    (360066, 2, 7, 2, 16, 21, 0, 21, 1, 22, 1),
    -- Starbreeze Mantle
    (360067, 4, 1, 2, 16, 3, 0, 1, 1, 2, 1),
    -- Oracle's Staff
    (360068, 2, 10, 2, 16, 17, 0, 21, 1, 22, 1),
    -- Oracle's Cloak
    (360069, 4, 1, 2, 16, 16, 0, 1, 1, 2, 1),
    -- Oracle's Dirk
    (360070, 2, 15, 2, 16, 13, 0, 21, 1, 22, 1),
    -- Oracle's Wristguards
    (360071, 4, 3, 2, 16, 9, 0, 1, 1, 2, 1),
    -- Valley Cloak
    (360074, 4, 1, 2, 16, 16, 0, 1, 1, 2, 1),
    -- Valley Dirk
    (360075, 2, 15, 2, 16, 13, 0, 21, 1, 22, 1),
    -- Razor Hill Wristguards
    (360076, 4, 3, 2, 16, 9, 0, 1, 1, 2, 1),
    -- Razor Hill Mace
    (360077, 2, 4, 2, 16, 21, 0, 21, 1, 22, 1),
    -- Razor Hill Treads
    (360078, 4, 3, 2, 16, 8, 0, 1, 1, 2, 1),
    -- Razor Hill Sabre
    (360079, 2, 7, 2, 16, 21, 0, 21, 1, 22, 1),
    -- Darkspear Mantle
    (360080, 4, 1, 2, 16, 3, 0, 1, 1, 2, 1),
    -- Darkspear Staff
    (360081, 2, 10, 2, 16, 17, 0, 21, 1, 22, 1),
    -- Darkspear Cloak
    (360082, 4, 1, 2, 16, 16, 0, 1, 1, 2, 1),
    -- Darkspear Dirk
    (360083, 2, 15, 2, 16, 13, 0, 21, 1, 22, 1),
    -- Burning Blade Wristguards
    (360084, 4, 3, 2, 16, 9, 0, 1, 1, 2, 1),
    -- Burning Blade Mace
    (360085, 2, 4, 2, 16, 21, 0, 21, 1, 22, 1),
    -- Burning Blade Treads
    (360086, 4, 3, 2, 18, 8, 0, 1, 1, 2, 1),
    -- Burning Blade Sabre
    (360087, 2, 7, 2, 18, 21, 0, 21, 1, 22, 1),
    -- Dustwind Mantle
    (360088, 4, 1, 2, 18, 3, 0, 1, 1, 2, 1),
    -- Dustwind Staff
    (360089, 2, 10, 2, 18, 17, 0, 21, 1, 22, 1),
    -- Dustwind Cloak
    (360090, 4, 1, 2, 18, 16, 0, 1, 1, 2, 1),
    -- Dustwind Dirk
    (360091, 2, 15, 2, 18, 13, 0, 21, 1, 22, 1),
    -- Trial-Born Wristguards
    (360092, 4, 3, 2, 18, 9, 0, 1, 1, 2, 1),
    -- Trial-Born Mace
    (360093, 2, 4, 2, 18, 21, 0, 21, 1, 22, 1),
    -- Trial-Born Treads
    (360094, 4, 3, 2, 18, 8, 0, 1, 1, 2, 1),
    -- Trial-Born Sabre
    (360095, 2, 7, 2, 18, 21, 0, 21, 1, 22, 1),
    -- Earthmother's Mace
    (360106, 2, 4, 2, 16, 21, 0, 21, 1, 22, 1),
    -- Earthmother's Treads
    (360107, 4, 3, 2, 16, 8, 0, 1, 1, 2, 1),
    -- Kodo Sabre
    (360108, 2, 7, 2, 16, 21, 0, 21, 1, 22, 1),
    -- Kodo Mantle
    (360109, 4, 1, 2, 16, 3, 0, 1, 1, 2, 1),
    -- Kodo Staff
    (360110, 2, 10, 2, 16, 17, 0, 21, 1, 22, 1),
    -- Kodo Cloak
    (360111, 4, 1, 2, 16, 16, 0, 1, 1, 2, 1),
    -- Windfury Dirk
    (360112, 2, 15, 2, 18, 13, 0, 21, 1, 22, 1),
    -- Windfury Wristguards
    (360113, 4, 3, 2, 18, 9, 0, 1, 1, 2, 1),
    -- Windfury Mace
    (360114, 2, 4, 2, 18, 21, 0, 21, 1, 22, 1),
    -- Windfury Treads
    (360115, 4, 3, 2, 18, 8, 0, 1, 1, 2, 1),
    -- Sunwalker Sabre
    (360116, 2, 7, 2, 18, 21, 0, 21, 1, 22, 1),
    -- Sunwalker Mantle
    (360117, 4, 1, 2, 18, 3, 0, 1, 1, 2, 1),
    -- Sunwalker Staff
    (360118, 2, 10, 2, 18, 17, 0, 21, 1, 22, 1),
    -- Sunwalker Cloak
    (360119, 4, 1, 2, 18, 16, 0, 1, 1, 2, 1),
    -- Agamand Treads
    (360128, 4, 3, 2, 16, 8, 0, 1, 1, 2, 1),
    -- Agamand Sabre
    (360129, 2, 7, 2, 16, 21, 0, 21, 1, 22, 1),
    -- Agamand Mantle
    (360130, 4, 1, 2, 16, 3, 0, 1, 1, 2, 1),
    -- Agamand Staff
    (360131, 2, 10, 2, 16, 17, 0, 21, 1, 22, 1),
    -- Gravewatch Cloak
    (360132, 4, 1, 2, 16, 16, 0, 1, 1, 2, 1),
    -- Gravewatch Dirk
    (360133, 2, 15, 2, 16, 13, 0, 21, 1, 22, 1),
    -- Gravewatch Wristguards
    (360134, 4, 3, 2, 16, 9, 0, 1, 1, 2, 1),
    -- Gravewatch Mace
    (360135, 2, 4, 2, 16, 21, 0, 21, 1, 22, 1),
    -- Lordaeron Treads
    (360136, 4, 3, 2, 18, 8, 0, 1, 1, 2, 1),
    -- Lordaeron Sabre
    (360137, 2, 7, 2, 18, 21, 0, 21, 1, 22, 1),
    -- Lordaeron Mantle
    (360138, 4, 1, 2, 18, 3, 0, 1, 1, 2, 1),
    -- Lordaeron Staff
    (360139, 2, 10, 2, 18, 17, 0, 21, 1, 22, 1),
    -- Forsaken Cloak
    (360140, 4, 1, 2, 18, 16, 0, 1, 1, 2, 1),
    -- Forsaken Dirk
    (360141, 2, 15, 2, 18, 13, 0, 21, 1, 22, 1),
    -- Forsaken Wristguards
    (360142, 4, 3, 2, 18, 9, 0, 1, 1, 2, 1),
    -- Forsaken Mace
    (360143, 2, 4, 2, 18, 21, 0, 21, 1, 22, 1),
    -- Exodar Mace
    (360156, 2, 4, 2, 16, 21, 0, 21, 1, 22, 1),
    -- Exodar Treads
    (360157, 4, 3, 2, 16, 8, 0, 1, 1, 2, 1),
    -- Exodar Sabre
    (360158, 2, 7, 2, 16, 21, 0, 21, 1, 22, 1),
    -- Exodar Mantle
    (360159, 4, 1, 2, 16, 3, 0, 1, 1, 2, 1),
    -- Crystalwarden Staff
    (360160, 2, 10, 2, 16, 17, 0, 21, 1, 22, 1),
    -- Crystalwarden Cloak
    (360161, 4, 1, 2, 16, 16, 0, 1, 1, 2, 1),
    -- Crystalwarden Dirk
    (360162, 2, 15, 2, 16, 13, 0, 21, 1, 22, 1),
    -- Crystalwarden Wristguards
    (360163, 4, 3, 2, 16, 9, 0, 1, 1, 2, 1),
    -- Naaru-Blessed Mace
    (360164, 2, 4, 2, 18, 21, 0, 21, 1, 22, 1),
    -- Naaru-Blessed Treads
    (360165, 4, 3, 2, 18, 8, 0, 1, 1, 2, 1),
    -- Naaru-Blessed Sabre
    (360166, 2, 7, 2, 18, 21, 0, 21, 1, 22, 1),
    -- Naaru-Blessed Mantle
    (360167, 4, 1, 2, 18, 3, 0, 1, 1, 2, 1),
    -- Libram of Burning Zeal
    (823202, 4, 7, 3, 58, 28, 60, 50, 225, 48, 200),
    -- Doom Matrix
    (910000, 4, 0, 4, 120, 12, 70, 0, -1, 67, 300),
    -- Trophy of the Shattered Legion
    (910001, 4, 0, 4, 120, 12, 70, 0, -1, 67, 300),
    -- Primal Orb
    (910002, 4, 0, 4, 71, 12, 60, 0, -1, 65, 225);
START TRANSACTION;
UPDATE `item_template` AS `i`
INNER JOIN `tmp_disenchant_repairs` AS `r` ON `i`.`entry` = `r`.`entry`
INNER JOIN (SELECT DISTINCT `Entry` FROM `disenchant_loot_template`) AS `l`
    ON `l`.`Entry` = `r`.`new_loot_id` SET `i`.`DisenchantID` = `r`.`new_loot_id`,
    `i`.`RequiredDisenchantSkill` = `r`.`new_skill`
WHERE `i`.`SellPrice` > 0 AND (`i`.`Flags` & 32784) = 0
    AND `i`.`class` = `r`.`expected_class` AND `i`.`subclass` = `r`.`expected_subclass`
    AND `i`.`Quality` = `r`.`expected_quality` AND `i`.`ItemLevel` = `r`.`expected_item_level`
    AND `i`.`InventoryType` = `r`.`expected_inventory_type`
    AND `i`.`RequiredLevel` = `r`.`expected_required_level`
    AND `i`.`DisenchantID` = `r`.`old_loot_id` AND `i`.`RequiredDisenchantSkill` = `r`.`old_skill`;
COMMIT;
DROP TEMPORARY TABLE `tmp_disenchant_repairs`;
