-- Discovery equipment: installed Molten Core anchors and local native slot/quality comparisons.
-- Only raw stats, armor, block and weapon damage change. Spell effects and speeds are preserved.
START TRANSACTION;
-- 56845: Blood Speaker Tunic
UPDATE `item_template` SET
    `stat_value1` = 3,
    `stat_value2` = 1,
    `stat_value3` = 1
WHERE `entry` = 56845;
-- 57202: Scarred Battleboar Chest
UPDATE `item_template` SET
    `stat_value1` = 2,
    `stat_value2` = 4,
    `armor` = 73
WHERE `entry` = 57202;
-- 57206: Earthmother's Vest
UPDATE `item_template` SET
    `stat_value1` = 6,
    `stat_value2` = 4,
    `stat_value3` = 4,
    `stat_value4` = 5
WHERE `entry` = 57206;
-- 57282: Corecrusher Gloves
UPDATE `item_template` SET
    `stat_value1` = 3,
    `stat_value2` = 2,
    `stat_value3` = 1
WHERE `entry` = 57282;
-- 57283: Rockbreaker Robes
UPDATE `item_template` SET
    `stat_value1` = 8,
    `stat_value2` = 5,
    `stat_value3` = 5,
    `stat_value4` = 8
WHERE `entry` = 57283;
-- 57289: Flamesear Leggings
UPDATE `item_template` SET
    `stat_value1` = 4,
    `stat_value2` = 2,
    `stat_value3` = 1
WHERE `entry` = 57289;
-- 57302: Maggotproof Gloves
UPDATE `item_template` SET
    `stat_value1` = 3,
    `stat_value2` = 1,
    `stat_value3` = 1,
    `stat_value4` = 3
WHERE `entry` = 57302;
-- 57327: Deer-Savior Leggings
UPDATE `item_template` SET
    `stat_value1` = 7,
    `stat_value2` = 3,
    `stat_value3` = 1
WHERE `entry` = 57327;
-- 57343: Leggings of Fiery Travail
UPDATE `item_template` SET
    `stat_value1` = 5,
    `stat_value2` = 3,
    `stat_value3` = 1
WHERE `entry` = 57343;
-- 57351: Gutrip Gauntlets
UPDATE `item_template` SET
    `stat_value1` = 2,
    `stat_value2` = 1,
    `stat_value3` = 1
WHERE `entry` = 57351;
-- 57386: Northshire Abbot's Robe
UPDATE `item_template` SET
    `stat_value1` = 2,
    `stat_value2` = 1,
    `stat_value3` = 2
WHERE `entry` = 57386;
-- 57390: Goldshire Heavy Jacket
UPDATE `item_template` SET
    `stat_value1` = 3,
    `stat_value2` = 3,
    `stat_value3` = 6
WHERE `entry` = 57390;
-- 57398: Candlewax Streaked Robe
UPDATE `item_template` SET
    `stat_value1` = 3,
    `stat_value2` = 2,
    `stat_value3` = 1
WHERE `entry` = 57398;
-- 57478: Vest of Ashes
UPDATE `item_template` SET
    `stat_value1` = 4,
    `stat_value2` = 4,
    `stat_value3` = 2
WHERE `entry` = 57478;
-- 57579: Airfield Defender's Garb
UPDATE `item_template` SET
    `stat_value1` = 4,
    `stat_value2` = 3,
    `stat_value3` = 2
WHERE `entry` = 57579;
-- 57580: Tunic of Dark Leather
UPDATE `item_template` SET
    `stat_value1` = 5,
    `stat_value2` = 4,
    `stat_value3` = 3
WHERE `entry` = 57580;
-- 57828: Brogg's Better Battle Harness
UPDATE `item_template` SET
    `stat_value1` = 2,
    `stat_value2` = 1,
    `stat_value3` = 1
WHERE `entry` = 57828;
-- 57925: Shield of the Mists
UPDATE `item_template` SET
    `stat_value1` = 3,
    `stat_value2` = 3,
    `stat_value3` = 2,
    `stat_value4` = 6
WHERE `entry` = 57925;
-- 58912: Sentinel Hill Surcoat
UPDATE `item_template` SET
    `stat_value1` = 4,
    `stat_value2` = 4,
    `stat_value3` = 2
WHERE `entry` = 58912;
-- 58913: Sentinel Hill Vest
UPDATE `item_template` SET
    `stat_value1` = 6,
    `stat_value2` = 5,
    `stat_value3` = 2
WHERE `entry` = 58913;
-- 59088: Snellig's Vest
UPDATE `item_template` SET
    `stat_value3` = 14
WHERE `entry` = 59088;
-- 59090: Steelbrow's Old Robe
UPDATE `item_template` SET
    `stat_value1` = 8,
    `stat_value2` = 6,
    `stat_value3` = 12
WHERE `entry` = 59090;
-- 59106: Floodlily Robes
UPDATE `item_template` SET
    `stat_value1` = 5,
    `stat_value2` = 4,
    `stat_value3` = 3
WHERE `entry` = 59106;
-- 59591: Shield of the Barrens
UPDATE `item_template` SET
    `stat_value1` = 4,
    `stat_value2` = 5,
    `stat_value3` = 2,
    `stat_value4` = 1
WHERE `entry` = 59591;
-- 59593: Deathgate Shield
UPDATE `item_template` SET
    `stat_value1` = 6,
    `stat_value2` = 5,
    `stat_value3` = 2,
    `stat_value4` = 2
WHERE `entry` = 59593;
-- 60899: Doublet of Deception
UPDATE `item_template` SET
    `stat_value1` = 5,
    `stat_value2` = 4,
    `stat_value3` = 4
WHERE `entry` = 60899;
-- 62956: Sweet-Tempered Breastplate
UPDATE `item_template` SET
    `stat_value1` = 5,
    `stat_value2` = 5,
    `stat_value3` = 2
WHERE `entry` = 62956;
-- 63154: Fuselight Chainmail
UPDATE `item_template` SET
    `stat_value1` = 5,
    `stat_value2` = 3,
    `stat_value3` = 1
WHERE `entry` = 63154;
-- 63185: Counterfeit Chainmail
UPDATE `item_template` SET
    `stat_value1` = 5,
    `stat_value2` = 3,
    `stat_value3` = 1
WHERE `entry` = 63185;
-- 63438: Baroness Silverlaine's Locket
UPDATE `item_template` SET
    `stat_value1` = 3,
    `stat_value2` = 4,
    `stat_value3` = 2,
    `armor` = 45
WHERE `entry` = 63438;
-- 63441: Pendant of the Keep
UPDATE `item_template` SET
    `stat_value1` = 5,
    `stat_value2` = 3,
    `stat_value3` = 3,
    `stat_value4` = 1
WHERE `entry` = 63441;
-- 64523: Combat Training Vest
UPDATE `item_template` SET
    `stat_value1` = 7,
    `stat_value2` = 4,
    `stat_value3` = 2
WHERE `entry` = 64523;
-- 65169: Lavishly Jeweled Ring
UPDATE `item_template` SET
    `stat_value1` = 6,
    `stat_value2` = 4,
    `stat_value3` = 4,
    `stat_value4` = 2
WHERE `entry` = 65169;
-- 990200: Sanguine Oath
UPDATE `item_template` SET
    `stat_value1` = 6,
    `stat_value2` = 4
WHERE `entry` = 990200;
-- 990201: Gravefrost Fang
UPDATE `item_template` SET
    `stat_value1` = 13,
    `stat_value2` = 6,
    `stat_value3` = 5,
    `stat_value4` = 3
WHERE `entry` = 990201;
-- 990202: Trailwarden's Edge
UPDATE `item_template` SET
    `stat_value1` = 3,
    `stat_value2` = 2
WHERE `entry` = 990202;
-- 990204: Verdant Pursuit
UPDATE `item_template` SET
    `stat_value1` = 6,
    `stat_value2` = 8,
    `stat_value3` = 2
WHERE `entry` = 990204;
-- 990205: Widowthorn
UPDATE `item_template` SET
    `stat_value1` = 8,
    `stat_value2` = 4,
    `stat_value3` = 2
WHERE `entry` = 990205;
-- 990206: Loa's Whisper
UPDATE `item_template` SET
    `stat_value1` = 10,
    `stat_value2` = 11,
    `stat_value3` = 26,
    `stat_value4` = 4
WHERE `entry` = 990206;
-- 990207: Riftwake
UPDATE `item_template` SET
    `stat_value2` = 39
WHERE `entry` = 990207;
-- 990208: Sunspire Vow
UPDATE `item_template` SET
    `stat_value2` = 24
WHERE `entry` = 990208;
-- 990209: Midnight Verdict
UPDATE `item_template` SET
    `stat_value1` = 15,
    `stat_value2` = 10,
    `stat_value3` = 7,
    `dmg_min1` = 97.23,
    `dmg_max1` = 162.05
WHERE `entry` = 990209;
-- 990210: Stormhoof
UPDATE `item_template` SET
    `stat_value1` = 9,
    `stat_value2` = 6,
    `stat_value3` = 5
WHERE `entry` = 990210;
-- 990211: Scarab King's Sentence
UPDATE `item_template` SET
    `stat_value1` = 31,
    `stat_value2` = 19,
    `stat_value3` = 13,
    `stat_value4` = 9,
    `dmg_min1` = 180.27,
    `dmg_max1` = 300.45
WHERE `entry` = 990211;
-- 990212: Tombwinter
UPDATE `item_template` SET
    `stat_value1` = 27,
    `stat_value2` = 15,
    `stat_value3` = 9,
    `stat_value4` = 6
WHERE `entry` = 990212;
-- 990215: Lionheart's Reprisal
UPDATE `item_template` SET
    `stat_value1` = 33,
    `stat_value2` = 15,
    `stat_value3` = 14,
    `stat_value4` = 9,
    `dmg_min1` = 175.26,
    `dmg_max1` = 292.11
WHERE `entry` = 990215;
-- 990216: Jade Tempest
UPDATE `item_template` SET
    `stat_value1` = 21,
    `stat_value2` = 33,
    `stat_value3` = 10,
    `stat_value4` = 6
WHERE `entry` = 990216;
-- 990217: Eventide Severance
UPDATE `item_template` SET
    `dmg_min1` = 162.74,
    `dmg_max1` = 271.25
WHERE `entry` = 990217;
-- 990218: Dawnkeeper
UPDATE `item_template` SET
    `stat_value1` = 16,
    `stat_value2` = 8,
    `stat_value3` = 7,
    `stat_value4` = 4
WHERE `entry` = 990218;
-- 990221: Felfire Schism
UPDATE `item_template` SET
    `stat_value1` = 31,
    `stat_value2` = 17,
    `stat_value3` = 15,
    `stat_value4` = 10,
    `dmg_min1` = 180.27,
    `dmg_max1` = 300.45
WHERE `entry` = 990221;
-- 990222: Kingsunder
UPDATE `item_template` SET
    `stat_value1` = 35,
    `stat_value2` = 19,
    `stat_value3` = 13,
    `dmg_min1` = 180.27,
    `dmg_max1` = 300.45
WHERE `entry` = 990222;
-- 990223: Thunderhorn
UPDATE `item_template` SET
    `stat_value1` = 25,
    `stat_value2` = 16,
    `stat_value3` = 11,
    `stat_value4` = 6
WHERE `entry` = 990223;
-- 990224: Candlewick Pickaxe
UPDATE `item_template` SET
    `stat_value1` = 1,
    `stat_value2` = 1,
    `dmg_min1` = 11.31,
    `dmg_max1` = 18.85
WHERE `entry` = 990224;
-- 990225: Homestead Hatchet
UPDATE `item_template` SET
    `stat_value1` = 1,
    `stat_value2` = 1,
    `dmg_min1` = 13.19,
    `dmg_max1` = 21.99
WHERE `entry` = 990225;
-- 990226: Briarwatch Splitter
UPDATE `item_template` SET
    `stat_value1` = 2,
    `stat_value2` = 1,
    `dmg_min1` = 18.62,
    `dmg_max1` = 31.03
WHERE `entry` = 990226;
-- 990227: Windscar Longbow
UPDATE `item_template` SET
    `stat_value1` = 4,
    `stat_value2` = 2,
    `stat_value3` = 6
WHERE `entry` = 990227;
-- 990228: Talonwatch
UPDATE `item_template` SET
    `stat_value1` = 5,
    `stat_value2` = 10,
    `stat_value3` = 3,
    `dmg_min1` = 74.54,
    `dmg_max1` = 124.23
WHERE `entry` = 990228;
-- 990229: Stormlock Repeater
UPDATE `item_template` SET
    `stat_value1` = 7,
    `stat_value2` = 4,
    `stat_value3` = 12,
    `stat_value4` = 4,
    `dmg_min1` = 79.96,
    `dmg_max1` = 133.28
WHERE `entry` = 990229;
-- 990230: Witchbane Blunderbuss
UPDATE `item_template` SET
    `stat_value1` = 5,
    `stat_value2` = 2,
    `stat_value3` = 9,
    `dmg_min1` = 74.27,
    `dmg_max1` = 123.79
WHERE `entry` = 990230;
-- 990231: Cairnkeeper's Mallet
UPDATE `item_template` SET
    `stat_value1` = 4,
    `stat_value2` = 3,
    `stat_value3` = 4
WHERE `entry` = 990231;
-- 990232: Captain's Last Laugh
UPDATE `item_template` SET
    `stat_value1` = 4,
    `stat_value2` = 2,
    `stat_value3` = 2
WHERE `entry` = 990232;
-- 990233: Dustglass Scalpel
UPDATE `item_template` SET
    `stat_value1` = 6,
    `stat_value2` = 5,
    `stat_value3` = 4
WHERE `entry` = 990233;
-- 990234: Embervein
UPDATE `item_template` SET
    `stat_value1` = 16,
    `stat_value2` = 9,
    `stat_value3` = 30,
    `stat_value4` = 11
WHERE `entry` = 990234;
-- 990235: Dwarven Detailer
UPDATE `item_template` SET
    `stat_value2` = 1
WHERE `entry` = 990235;
-- 990236: Dockside Shiv
UPDATE `item_template` SET
    `stat_value1` = 1,
    `stat_value2` = 1,
    `dmg_min1` = 11.64,
    `dmg_max1` = 19.41
WHERE `entry` = 990236;
-- 990237: Ratchet Ratfang
UPDATE `item_template` SET
    `stat_value1` = 7,
    `stat_value2` = 4
WHERE `entry` = 990237;
-- 990238: Nullthread Needle
UPDATE `item_template` SET
    `stat_value2` = 37
WHERE `entry` = 990238;
-- 990239: Moonlit Pick
UPDATE `item_template` SET
    `stat_value1` = 3,
    `stat_value2` = 1,
    `dmg_min1` = 16.44,
    `dmg_max1` = 27.4
WHERE `entry` = 990239;
-- 990240: Fang of the Remembered
UPDATE `item_template` SET
    `stat_value1` = 15,
    `stat_value2` = 16,
    `stat_value3` = 30
WHERE `entry` = 990240;
-- 990241: Cataclysm's Censer
UPDATE `item_template` SET
    `stat_value1` = 14,
    `stat_value2` = 26,
    `stat_value3` = 11,
    `stat_value4` = 5
WHERE `entry` = 990241;
-- 990242: Leek of Lesser Evils
UPDATE `item_template` SET
    `stat_value1` = 1,
    `stat_value2` = 1
WHERE `entry` = 990242;
-- 990243: Candlewarden's Knocker
UPDATE `item_template` SET
    `stat_value1` = 1,
    `stat_value2` = 2,
    `dmg_min1` = 18.4,
    `dmg_max1` = 30.66
WHERE `entry` = 990243;
-- 990244: Wyrmrest Tender
UPDATE `item_template` SET
    `stat_value1` = 4,
    `stat_value2` = 3,
    `stat_value3` = 4
WHERE `entry` = 990244;
-- 990245: Silverblood Maul
UPDATE `item_template` SET
    `stat_value1` = 17,
    `stat_value2` = 10,
    `stat_value3` = 6
WHERE `entry` = 990245;
-- 990246: Gravedigger's Courtesy
UPDATE `item_template` SET
    `stat_value1` = 8,
    `stat_value2` = 4,
    `dmg_min1` = 47.86,
    `dmg_max1` = 79.77
WHERE `entry` = 990246;
-- 990247: The Stern Correction
UPDATE `item_template` SET
    `stat_value1` = 6,
    `stat_value2` = 3,
    `dmg_min1` = 38.75,
    `dmg_max1` = 64.57
WHERE `entry` = 990247;
-- 990248: Quarryhead
UPDATE `item_template` SET
    `stat_value1` = 2,
    `stat_value2` = 3,
    `dmg_min1` = 24.6,
    `dmg_max1` = 41.01
WHERE `entry` = 990248;
-- 990249: Starfall Gavel
UPDATE `item_template` SET
    `stat_value3` = 44,
    `dmg_min1` = 148.4,
    `dmg_max1` = 247.34
WHERE `entry` = 990249;
-- 990250: Winterveil Hearthhammer
UPDATE `item_template` SET
    `stat_value1` = 13,
    `stat_value2` = 15,
    `stat_value3` = 17
WHERE `entry` = 990250;
-- 990251: Ledger of Living Stone
UPDATE `item_template` SET
    `stat_value1` = 5,
    `stat_value2` = 3,
    `stat_value3` = 2,
    `armor` = 117
WHERE `entry` = 990251;
-- 990252: Manual of Unfinished Storms
UPDATE `item_template` SET
    `stat_value1` = 7,
    `stat_value2` = 8,
    `stat_value3` = 5
WHERE `entry` = 990252;
-- 990253: Prayerbook of Lost Names
UPDATE `item_template` SET
    `stat_value1` = 7,
    `stat_value2` = 7,
    `stat_value3` = 3
WHERE `entry` = 990253;
-- 990254: Index of Forbidden Doors
UPDATE `item_template` SET
    `stat_value1` = 13,
    `stat_value2` = 17,
    `stat_value3` = 9
WHERE `entry` = 990254;
-- 990255: Canticle of Quiet Mercy
UPDATE `item_template` SET
    `stat_value1` = 9,
    `stat_value2` = 8,
    `stat_value3` = 3
WHERE `entry` = 990255;
-- 990256: Furrow's End
UPDATE `item_template` SET
    `stat_value1` = 1,
    `stat_value2` = 1,
    `dmg_min1` = 11.31,
    `dmg_max1` = 18.85
WHERE `entry` = 990256;
-- 990257: Candlelit Spade
UPDATE `item_template` SET
    `stat_value1` = 1,
    `stat_value2` = 1,
    `dmg_min1` = 15.74,
    `dmg_max1` = 26.24
WHERE `entry` = 990257;
-- 990258: Gilded Harvestfork
UPDATE `item_template` SET
    `stat_value1` = 21,
    `stat_value2` = 11,
    `stat_value3` = 10
WHERE `entry` = 990258;
-- 990259: Undertaker's Patience
UPDATE `item_template` SET
    `stat_value1` = 10,
    `stat_value2` = 4,
    `dmg_min1` = 57.58,
    `dmg_max1` = 95.96
WHERE `entry` = 990259;
-- 990260: String of Stubborn Garlic
UPDATE `item_template` SET
    `stat_value1` = 1,
    `stat_value2` = 3
WHERE `entry` = 990260;
-- 990261: Orrery of Unspent Hours
UPDATE `item_template` SET
    `stat_value1` = 15,
    `stat_value2` = 18,
    `stat_value3` = 12
WHERE `entry` = 990261;
-- 990262: Loa's Listening Effigy
UPDATE `item_template` SET
    `stat_value1` = 14,
    `stat_value2` = 14,
    `stat_value3` = 5
WHERE `entry` = 990262;
-- 990263: Dawnlance
UPDATE `item_template` SET
    `stat_value1` = 22,
    `stat_value2` = 15,
    `stat_value3` = 11,
    `stat_value4` = 7,
    `dmg_min1` = 138.1,
    `dmg_max1` = 230.17
WHERE `entry` = 990263;
-- 990264: Bloodpetal Spear
UPDATE `item_template` SET
    `stat_value1` = 16,
    `stat_value2` = 9,
    `stat_value3` = 6
WHERE `entry` = 990264;
-- 990265: Kodo-breaker
UPDATE `item_template` SET
    `stat_value1` = 14,
    `stat_value2` = 9,
    `stat_value3` = 4
WHERE `entry` = 990265;
-- 990266: Wickspike
UPDATE `item_template` SET
    `stat_value1` = 6,
    `stat_value2` = 4,
    `dmg_min1` = 42.54,
    `dmg_max1` = 70.91
WHERE `entry` = 990266;
-- 990267: Serpent's Procession
UPDATE `item_template` SET
    `stat_value1` = 23,
    `stat_value2` = 14,
    `stat_value3` = 11,
    `stat_value4` = 8,
    `dmg_min1` = 176.97,
    `dmg_max1` = 294.96
WHERE `entry` = 990267;
-- 990268: Tithekeeper
UPDATE `item_template` SET
    `stat_value1` = 21,
    `stat_value2` = 15,
    `stat_value3` = 9,
    `dmg_min1` = 126.78,
    `dmg_max1` = 211.3
WHERE `entry` = 990268;
-- 990269: Deepfurrow
UPDATE `item_template` SET
    `stat_value1` = 7,
    `stat_value2` = 5,
    `dmg_min1` = 46.36,
    `dmg_max1` = 77.25
WHERE `entry` = 990269;
-- 990270: Jubilee, Last Star of Winter
UPDATE `item_template` SET
    `stat_value3` = 46,
    `dmg_min1` = 138.41,
    `dmg_max1` = 230.69
WHERE `entry` = 990270;
-- 990271: Cinderwatch Astrolabe
UPDATE `item_template` SET
    `stat_value1` = 18,
    `stat_value2` = 21,
    `stat_value3` = 12
WHERE `entry` = 990271;
-- 990272: Whispering Rainbranch
UPDATE `item_template` SET
    `stat_value1` = 34,
    `stat_value2` = 20,
    `stat_value3` = 35,
    `stat_value4` = 8
WHERE `entry` = 990272;
-- 990273: Rattleglass Thesis
UPDATE `item_template` SET
    `stat_value3` = 46,
    `dmg_min1` = 138.41,
    `dmg_max1` = 230.68
WHERE `entry` = 990273;
-- 990274: Rootspeaker's Crook
UPDATE `item_template` SET
    `stat_value1` = 7,
    `stat_value2` = 10,
    `stat_value3` = 12
WHERE `entry` = 990274;
-- 990275: Autumnwake
UPDATE `item_template` SET
    `stat_value1` = 16,
    `stat_value2` = 11,
    `stat_value3` = 9
WHERE `entry` = 990275;
-- 990276: Violet Axiom
UPDATE `item_template` SET
    `stat_value1` = 16,
    `stat_value2` = 18,
    `stat_value3` = 8
WHERE `entry` = 990276;
-- 990277: Gravetide Lantern
UPDATE `item_template` SET
    `stat_value3` = 38
WHERE `entry` = 990277;
-- 990278: Sentinel of First Light
UPDATE `item_template` SET
    `stat_value1` = 12,
    `stat_value2` = 7,
    `stat_value3` = 6,
    `stat_value4` = 14,
    `dmg_min1` = 93.34,
    `dmg_max1` = 155.57
WHERE `entry` = 990278;
-- 990279: Spellweaver's Needle
UPDATE `item_template` SET
    `stat_value2` = 41
WHERE `entry` = 990279;
-- 990280: Gilded Fang of Rezan
UPDATE `item_template` SET
    `stat_value1` = 12,
    `stat_value2` = 22,
    `stat_value3` = 7,
    `stat_value4` = 5,
    `dmg_min1` = 93.34,
    `dmg_max1` = 155.57
WHERE `entry` = 990280;
-- 990281: Falling Reed
UPDATE `item_template` SET
    `stat_value1` = 20,
    `stat_value2` = 11,
    `stat_value3` = 8
WHERE `entry` = 990281;
-- 990282: Oath of the Forgotten
UPDATE `item_template` SET
    `stat_value1` = 22,
    `stat_value2` = 13,
    `stat_value3` = 10,
    `dmg_min1` = 127.2,
    `dmg_max1` = 212.02
WHERE `entry` = 990282;
-- 990283: Emberquill
UPDATE `item_template` SET
    `stat_value1` = 3,
    `stat_value2` = 3
WHERE `entry` = 990283;
-- 990284: Apprentice's Last Spark
UPDATE `item_template` SET
    `stat_value2` = 1
WHERE `entry` = 990284;
-- 990285: Loa's Lash
UPDATE `item_template` SET
    `stat_value1` = 7,
    `stat_value2` = 6
WHERE `entry` = 990285;
-- 990286: Starless Finger
UPDATE `item_template` SET
    `stat_value1` = 9,
    `stat_value2` = 8,
    `stat_value3` = 5
WHERE `entry` = 990286;
-- 990287: Pearl of the Wandering Cloud
UPDATE `item_template` SET
    `stat_value1` = 5,
    `stat_value2` = 5
WHERE `entry` = 990287;
-- 990292: Pocket Stormglass
UPDATE `item_template` SET
    `stat_value2` = 8
WHERE `entry` = 990292;
-- 990421: Creekwhisper
UPDATE `item_template` SET
    `stat_value1` = 1,
    `stat_value2` = 1
WHERE `entry` = 990421;
-- 990422: Lanternlight, Little Beacon
UPDATE `item_template` SET
    `stat_value1` = 1,
    `stat_value2` = 1,
    `stat_value3` = 1
WHERE `entry` = 990422;
-- 990423: Inkblot Twig
UPDATE `item_template` SET
    `stat_value1` = 1,
    `stat_value2` = 1
WHERE `entry` = 990423;
-- 995003: Abbey Kitchen Apron
UPDATE `item_template` SET
    `armor` = 15
WHERE `entry` = 995003;
-- 995043: Plainstrider Trail Vest
UPDATE `item_template` SET
    `armor` = 44
WHERE `entry` = 995043;
-- 995053: Bell-Rope Handwraps
UPDATE `item_template` SET
    `armor` = 9
WHERE `entry` = 995053;
-- 995063: Evensong Cuffs
UPDATE `item_template` SET
    `armor` = 6
WHERE `entry` = 995063;
-- 995073: Salvager's Chain Belt
UPDATE `item_template` SET
    `armor` = 41
WHERE `entry` = 995073;
-- 996135: Leather Hunting Hat
UPDATE `item_template` SET
    `armor` = 38
WHERE `entry` = 996135;
COMMIT;
