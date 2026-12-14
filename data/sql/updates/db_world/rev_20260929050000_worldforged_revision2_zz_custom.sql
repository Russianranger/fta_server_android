-- Worldforged revision 2: native opening locks, distinct powers, class roles and readable icons.
-- Requires matching client/server DBCs and the quiet NPCBot evaluation bridge.
UPDATE `item_template` SET
    `name` = 'Sanguine Oath',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 9,
    `stat_value2` = 6,
    `dmg_min1` = 35.36,
    `dmg_max1` = 58.94,
    `spellppmRate_1` = 3,
    `spellcooldown_1` = 6000,
    `armor` = 0
WHERE `entry` = 990200;
UPDATE `gameobject_template` SET
    `name` = 'Sanguine Oath', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990200;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Sanguine Oath'
WHERE `Entry` = 990200 AND `Item` = 990200;
UPDATE `item_template` SET
    `name` = 'Gravefrost Fang',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 24,
    `stat_value2` = 12,
    `stat_value3` = 9,
    `stat_value4` = 6,
    `dmg_min1` = 78.84,
    `dmg_max1` = 131.4,
    `spellppmRate_1` = 3,
    `spellcooldown_1` = 8000,
    `armor` = 0
WHERE `entry` = 990201;
UPDATE `gameobject_template` SET
    `name` = 'Gravefrost Fang', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990201;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Gravefrost Fang'
WHERE `Entry` = 990201 AND `Item` = 990201;
UPDATE `item_template` SET
    `name` = 'Trailwarden''s Edge',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 6,
    `stat_value2` = 4,
    `dmg_min1` = 20.13,
    `dmg_max1` = 33.55,
    `spellppmRate_1` = 4,
    `spellcooldown_1` = 8000,
    `armor` = 0
WHERE `entry` = 990202;
UPDATE `gameobject_template` SET
    `name` = 'Trailwarden''s Edge', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990202;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Trailwarden''s Edge'
WHERE `Entry` = 990202 AND `Item` = 990202;
UPDATE `item_template` SET
    `name` = 'Coppercrest Saber',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 6,
    `stat_type2` = 31,
    `dmg_min1` = 25.83,
    `dmg_max1` = 43.05,
    `spellppmRate_1` = 3,
    `spellcooldown_1` = 8000,
    `armor` = 0
WHERE `entry` = 990203;
UPDATE `gameobject_template` SET
    `name` = 'Coppercrest Saber', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990203;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Coppercrest Saber'
WHERE `Entry` = 990203 AND `Item` = 990203;
UPDATE `item_template` SET
    `name` = 'Verdant Pursuit',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 11,
    `stat_type2` = 38,
    `stat_value2` = 14,
    `stat_type3` = 31,
    `stat_value3` = 4,
    `dmg_min1` = 41.05,
    `dmg_max1` = 68.42,
    `spellppmRate_1` = 3,
    `spellcooldown_1` = 8000,
    `armor` = 0
WHERE `entry` = 990204;
UPDATE `gameobject_template` SET
    `name` = 'Verdant Pursuit', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990204;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Verdant Pursuit'
WHERE `Entry` = 990204 AND `Item` = 990204;
UPDATE `item_template` SET
    `name` = 'Widowthorn',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 13,
    `stat_type2` = 32,
    `stat_value2` = 6,
    `stat_type3` = 31,
    `stat_value3` = 4,
    `dmg_min1` = 50.4,
    `dmg_max1` = 84.0,
    `spellppmRate_1` = 3,
    `spellcooldown_1` = 6000,
    `armor` = 0
WHERE `entry` = 990205;
UPDATE `gameobject_template` SET
    `name` = 'Widowthorn', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990205;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Widowthorn'
WHERE `Entry` = 990205 AND `Item` = 990205;
UPDATE `item_template` SET
    `name` = 'Loa''s Whisper',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 12,
    `stat_value2` = 14,
    `stat_value3` = 42,
    `stat_type4` = 43,
    `stat_value4` = 5,
    `dmg_min1` = 56.25,
    `dmg_max1` = 93.75,
    `armor` = 0
WHERE `entry` = 990206;
UPDATE `gameobject_template` SET
    `name` = 'Loa''s Whisper', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990206;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Loa''s Whisper'
WHERE `Entry` = 990206 AND `Item` = 990206;
UPDATE `item_template` SET
    `name` = 'Riftwake',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 19,
    `stat_value2` = 64,
    `stat_value3` = 12,
    `dmg_min1` = 61.2,
    `dmg_max1` = 102.0,
    `spellcooldown_1` = 35000,
    `armor` = 0
WHERE `entry` = 990207;
UPDATE `gameobject_template` SET
    `name` = 'Riftwake', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990207;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Riftwake'
WHERE `Entry` = 990207 AND `Item` = 990207;
UPDATE `item_template` SET
    `name` = 'Sunspire Vow',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 10,
    `stat_value2` = 32,
    `stat_value3` = 6,
    `dmg_min1` = 43.2,
    `dmg_max1` = 72.0,
    `spellcooldown_1` = 40000,
    `armor` = 0
WHERE `entry` = 990208;
UPDATE `gameobject_template` SET
    `name` = 'Sunspire Vow', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990208;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Sunspire Vow'
WHERE `Entry` = 990208 AND `Item` = 990208;
UPDATE `item_template` SET
    `name` = 'Midnight Verdict',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 24,
    `stat_type2` = 32,
    `stat_value2` = 16,
    `stat_type3` = 37,
    `stat_value3` = 12,
    `stat_type4` = 0,
    `stat_value4` = 0,
    `dmg_min1` = 110.25,
    `dmg_max1` = 183.75,
    `spellppmRate_1` = 2,
    `armor` = 0
WHERE `entry` = 990209;
UPDATE `gameobject_template` SET
    `name` = 'Midnight Verdict', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990209;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Midnight Verdict'
WHERE `Entry` = 990209 AND `Item` = 990209;
UPDATE `item_template` SET
    `name` = 'Stormhoof',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 15,
    `stat_type2` = 36,
    `stat_value2` = 10,
    `stat_type3` = 7,
    `stat_value3` = 9,
    `dmg_min1` = 69.38,
    `dmg_max1` = 115.62,
    `spellppmRate_1` = 3,
    `spellcooldown_1` = 8000,
    `armor` = 0
WHERE `entry` = 990210;
UPDATE `gameobject_template` SET
    `name` = 'Stormhoof', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990210;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Stormhoof'
WHERE `Entry` = 990210 AND `Item` = 990210;
UPDATE `item_template` SET
    `name` = 'Scarab King''s Sentence',
    `Flags` = `Flags` | 134217728,
    `stat_type1` = 4,
    `stat_value1` = 38,
    `stat_type2` = 7,
    `stat_value2` = 24,
    `stat_type3` = 31,
    `stat_value3` = 16,
    `stat_type4` = 37,
    `stat_value4` = 12,
    `dmg_min1` = 234.9,
    `dmg_max1` = 391.5,
    `spellppmRate_1` = 3,
    `spellcooldown_1` = 6000,
    `armor` = 0
WHERE `entry` = 990211;
UPDATE `gameobject_template` SET
    `name` = 'Scarab King''s Sentence', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990211;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Scarab King''s Sentence'
WHERE `Entry` = 990211 AND `Item` = 990211;
UPDATE `item_template` SET
    `name` = 'Tombwinter',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 42,
    `stat_value2` = 24,
    `stat_value3` = 14,
    `stat_type4` = 12,
    `stat_value4` = 10,
    `dmg_min1` = 153.56,
    `dmg_max1` = 255.94,
    `armor` = 0
WHERE `entry` = 990212;
UPDATE `gameobject_template` SET
    `name` = 'Tombwinter', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990212;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Tombwinter'
WHERE `Entry` = 990212 AND `Item` = 990212;
UPDATE `item_template` SET
    `name` = 'Hearthguard Greatblade',
    `Flags` = `Flags` | 134217728,
    `stat_type1` = 4,
    `stat_value1` = 8,
    `stat_type2` = 7,
    `stat_value2` = 5,
    `stat_type3` = 0,
    `stat_value3` = 0,
    `dmg_min1` = 42.0,
    `dmg_max1` = 70.0,
    `spelltrigger_1` = 2,
    `spellppmRate_1` = 3,
    `spellcooldown_1` = 6000,
    `armor` = 0
WHERE `entry` = 990213;
UPDATE `gameobject_template` SET
    `name` = 'Hearthguard Greatblade', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990213;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Hearthguard Greatblade'
WHERE `Entry` = 990213 AND `Item` = 990213;
UPDATE `item_template` SET
    `name` = 'Frontier Cleaver',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 14,
    `stat_value2` = 9,
    `stat_type3` = 31,
    `stat_value3` = 4,
    `dmg_min1` = 66.82,
    `dmg_max1` = 111.38,
    `spellppmRate_1` = 3,
    `spellcooldown_1` = 8000,
    `armor` = 0
WHERE `entry` = 990214;
UPDATE `gameobject_template` SET
    `name` = 'Frontier Cleaver', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990214;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Frontier Cleaver'
WHERE `Entry` = 990214 AND `Item` = 990214;
UPDATE `item_template` SET
    `name` = 'Lionheart''s Reprisal',
    `Flags` = `Flags` | 134217728,
    `stat_type1` = 4,
    `stat_value1` = 42,
    `stat_type2` = 7,
    `stat_type3` = 32,
    `stat_value3` = 18,
    `stat_type4` = 31,
    `stat_value4` = 12,
    `dmg_min1` = 236.25,
    `dmg_max1` = 393.75,
    `spellppmRate_1` = 2.5,
    `spellcooldown_1` = 10000,
    `armor` = 0
WHERE `entry` = 990215;
UPDATE `item_template` SET
    `name` = 'Jade Tempest',
    `Flags` = `Flags` | 134217728,
    `stat_type1` = 3,
    `stat_value1` = 26,
    `stat_type2` = 38,
    `stat_value2` = 40,
    `stat_type3` = 36,
    `stat_value3` = 12,
    `stat_type4` = 31,
    `stat_value4` = 8,
    `dmg_min1` = 136.43,
    `dmg_max1` = 227.38,
    `spelltrigger_1` = 2,
    `spellppmRate_1` = 2,
    `spellcooldown_1` = 10000,
    `armor` = 0
WHERE `entry` = 990216;
UPDATE `gameobject_template` SET
    `name` = 'Jade Tempest', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990216;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Jade Tempest'
WHERE `Entry` = 990216 AND `Item` = 990216;
UPDATE `item_template` SET
    `name` = 'Eventide Severance',
    `Flags` = `Flags` | 134217728,
    `stat_type1` = 4,
    `stat_value1` = 32,
    `stat_type2` = 7,
    `stat_value2` = 20,
    `stat_value3` = 16,
    `dmg_min1` = 181.12,
    `dmg_max1` = 301.88,
    `spellcooldown_1` = 35000,
    `armor` = 0
WHERE `entry` = 990217;
UPDATE `gameobject_template` SET
    `name` = 'Eventide Severance', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990217;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Eventide Severance'
WHERE `Entry` = 990217 AND `Item` = 990217;
UPDATE `item_template` SET
    `name` = 'Dawnkeeper',
    `Flags` = `Flags` | 134217728,
    `stat_type1` = 4,
    `stat_value1` = 22,
    `stat_type2` = 7,
    `stat_value2` = 12,
    `stat_type3` = 32,
    `stat_value3` = 10,
    `stat_type4` = 31,
    `stat_value4` = 6,
    `dmg_min1` = 95.29,
    `dmg_max1` = 158.81,
    `spelltrigger_1` = 2,
    `spellppmRate_1` = 3,
    `spellcooldown_1` = 8000,
    `armor` = 0
WHERE `entry` = 990218;
UPDATE `gameobject_template` SET
    `name` = 'Dawnkeeper', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990218;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Dawnkeeper'
WHERE `Entry` = 990218 AND `Item` = 990218;
UPDATE `item_template` SET
    `name` = 'Phoenix Standard',
    `Flags` = `Flags` | 134217728,
    `stat_type1` = 4,
    `stat_value1` = 24,
    `stat_type2` = 7,
    `stat_value2` = 16,
    `stat_value3` = 12,
    `dmg_min1` = 123.68,
    `dmg_max1` = 206.12,
    `spelltrigger_1` = 2,
    `spellppmRate_1` = 3,
    `spellcooldown_1` = 10000,
    `armor` = 0
WHERE `entry` = 990219;
UPDATE `gameobject_template` SET
    `name` = 'Phoenix Standard', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990219;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Phoenix Standard'
WHERE `Entry` = 990219 AND `Item` = 990219;
UPDATE `item_template` SET
    `name` = 'Emerald Inquisition',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 22,
    `stat_type2` = 37,
    `stat_value2` = 8,
    `stat_type3` = 32,
    `stat_value3` = 8,
    `dmg_min1` = 106.43,
    `dmg_max1` = 177.38,
    `spellppmRate_1` = 3,
    `spellcooldown_1` = 8000,
    `armor` = 0
WHERE `entry` = 990220;
UPDATE `gameobject_template` SET
    `name` = 'Emerald Inquisition', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990220;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Emerald Inquisition'
WHERE `Entry` = 990220 AND `Item` = 990220;
UPDATE `item_template` SET
    `name` = 'Felfire Schism',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 40,
    `stat_value2` = 22,
    `stat_value3` = 20,
    `stat_type4` = 36,
    `stat_value4` = 14,
    `dmg_min1` = 245.7,
    `dmg_max1` = 409.5,
    `spellppmRate_1` = 2.5,
    `spellcooldown_1` = 10000,
    `armor` = 0
WHERE `entry` = 990221;
UPDATE `item_template` SET
    `name` = 'Kingsunder',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 48,
    `stat_value2` = 26,
    `stat_value3` = 18,
    `dmg_min1` = 259.2,
    `dmg_max1` = 432.0,
    `spellppmRate_1` = 2.5,
    `spellcooldown_1` = 10000,
    `armor` = 0
WHERE `entry` = 990222;
UPDATE `item_template` SET
    `name` = 'Thunderhorn',
    `Flags` = `Flags` | 134217728,
    `stat_type1` = 4,
    `stat_value1` = 30,
    `stat_type2` = 7,
    `stat_value2` = 20,
    `stat_type3` = 36,
    `stat_value3` = 14,
    `stat_type4` = 31,
    `stat_value4` = 8,
    `dmg_min1` = 158.81,
    `dmg_max1` = 264.69,
    `spellppmRate_1` = 2,
    `spellcooldown_1` = 12000,
    `armor` = 0
WHERE `entry` = 990223;
UPDATE `gameobject_template` SET
    `name` = 'Thunderhorn', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990223;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Thunderhorn'
WHERE `Entry` = 990223 AND `Item` = 990223;
UPDATE `item_template` SET
    `name` = 'Candlewick Pickaxe',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 3,
    `stat_value2` = 3,
    `dmg_min1` = 14.04,
    `dmg_max1` = 23.4,
    `armor` = 0
WHERE `entry` = 990224;
UPDATE `gameobject_template` SET
    `name` = 'Candlewick Pickaxe', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990224;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Candlewick Pickaxe'
WHERE `Entry` = 990224 AND `Item` = 990224;
UPDATE `item_template` SET
    `name` = 'Homestead Hatchet',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 5,
    `dmg_min1` = 16.74,
    `dmg_max1` = 27.9,
    `armor` = 0
WHERE `entry` = 990225;
UPDATE `gameobject_template` SET
    `name` = 'Homestead Hatchet', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990225;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Homestead Hatchet'
WHERE `Entry` = 990225 AND `Item` = 990225;
UPDATE `item_template` SET
    `name` = 'Briarwatch Splitter',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 7,
    `stat_value2` = 3,
    `dmg_min1` = 22.14,
    `dmg_max1` = 36.9,
    `spellppmRate_1` = 4,
    `spellcooldown_1` = 0,
    `armor` = 0
WHERE `entry` = 990226;
UPDATE `gameobject_template` SET
    `name` = 'Briarwatch Splitter', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990226;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Briarwatch Splitter'
WHERE `Entry` = 990226 AND `Item` = 990226;
UPDATE `item_template` SET
    `name` = 'Windscar Longbow',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 13,
    `stat_value2` = 6,
    `stat_value3` = 20,
    `dmg_min1` = 57.71,
    `dmg_max1` = 96.19,
    `armor` = 0
WHERE `entry` = 990227;
UPDATE `gameobject_template` SET
    `name` = 'Windscar Longbow', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990227;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Windscar Longbow'
WHERE `Entry` = 990227 AND `Item` = 990227;
UPDATE `item_template` SET
    `name` = 'Talonwatch',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 19,
    `stat_value2` = 34,
    `stat_value3` = 12,
    `dmg_min1` = 79.99,
    `dmg_max1` = 133.31,
    `armor` = 0
WHERE `entry` = 990228;
UPDATE `gameobject_template` SET
    `name` = 'Talonwatch', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990228;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Talonwatch'
WHERE `Entry` = 990228 AND `Item` = 990228;
UPDATE `item_template` SET
    `name` = 'Stormlock Repeater',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 24,
    `stat_value2` = 13,
    `stat_value3` = 38,
    `stat_value4` = 14,
    `dmg_min1` = 105.7,
    `dmg_max1` = 176.18,
    `armor` = 0
WHERE `entry` = 990229;
UPDATE `gameobject_template` SET
    `name` = 'Stormlock Repeater', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990229;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Stormlock Repeater'
WHERE `Entry` = 990229 AND `Item` = 990229;
UPDATE `item_template` SET
    `name` = 'Witchbane Blunderbuss',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 18,
    `stat_value2` = 9,
    `stat_value3` = 28,
    `dmg_min1` = 79.82,
    `dmg_max1` = 133.04,
    `spellcooldown_1` = 25000,
    `armor` = 0
WHERE `entry` = 990230;
UPDATE `gameobject_template` SET
    `name` = 'Witchbane Blunderbuss', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990230;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Witchbane Blunderbuss'
WHERE `Entry` = 990230 AND `Item` = 990230;
UPDATE `item_template` SET
    `name` = 'Cairnkeeper''s Mallet',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 10,
    `stat_value2` = 8,
    `stat_value3` = 25,
    `dmg_min1` = 32.4,
    `dmg_max1` = 54.0,
    `armor` = 0
WHERE `entry` = 990231;
UPDATE `gameobject_template` SET
    `name` = 'Cairnkeeper''s Mallet', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990231;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Cairnkeeper''s Mallet'
WHERE `Entry` = 990231 AND `Item` = 990231;
UPDATE `item_template` SET
    `name` = 'Captain''s Last Laugh',
    `Flags` = `Flags` | 134217728,
    `InventoryType` = 21,
    `stat_value1` = 10,
    `stat_value2` = 5,
    `stat_value3` = 5,
    `dmg_min1` = 36.9,
    `dmg_max1` = 61.5,
    `spellppmRate_1` = 3,
    `spellcooldown_1` = 12000,
    `armor` = 0
WHERE `entry` = 990232;
UPDATE `gameobject_template` SET
    `name` = 'Captain''s Last Laugh', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990232;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Captain''s Last Laugh'
WHERE `Entry` = 990232 AND `Item` = 990232;
UPDATE `item_template` SET
    `name` = 'Dustglass Scalpel',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 13,
    `stat_value2` = 38,
    `stat_value3` = 9,
    `dmg_min1` = 33.75,
    `dmg_max1` = 56.25,
    `spellcooldown_1` = 35000,
    `armor` = 0
WHERE `entry` = 990233;
UPDATE `gameobject_template` SET
    `name` = 'Dustglass Scalpel', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990233;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Dustglass Scalpel'
WHERE `Entry` = 990233 AND `Item` = 990233;
UPDATE `item_template` SET
    `name` = 'Embervein',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 20,
    `stat_value2` = 12,
    `stat_value3` = 76,
    `stat_value4` = 14,
    `dmg_min1` = 51.3,
    `dmg_max1` = 85.5,
    `armor` = 0
WHERE `entry` = 990234;
UPDATE `gameobject_template` SET
    `name` = 'Embervein', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990234;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Embervein'
WHERE `Entry` = 990234 AND `Item` = 990234;
UPDATE `item_template` SET
    `name` = 'Dwarven Detailer',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 3,
    `stat_value2` = 7,
    `dmg_min1` = 9.45,
    `dmg_max1` = 15.75,
    `armor` = 0
WHERE `entry` = 990235;
UPDATE `gameobject_template` SET
    `name` = 'Dwarven Detailer', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990235;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Dwarven Detailer'
WHERE `Entry` = 990235 AND `Item` = 990235;
UPDATE `item_template` SET
    `name` = 'Dockside Shiv',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 5,
    `stat_value2` = 3,
    `dmg_min1` = 14.04,
    `dmg_max1` = 23.4,
    `spellppmRate_1` = 3,
    `spellcooldown_1` = 6000,
    `armor` = 0
WHERE `entry` = 990236;
UPDATE `gameobject_template` SET
    `name` = 'Dockside Shiv', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990236;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Dockside Shiv'
WHERE `Entry` = 990236 AND `Item` = 990236;
UPDATE `item_template` SET
    `name` = 'Ratchet Ratfang',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 12,
    `stat_value2` = 7,
    `dmg_min1` = 32.67,
    `dmg_max1` = 54.45,
    `spellppmRate_1` = 4,
    `spellcooldown_1` = 3000,
    `armor` = 0
WHERE `entry` = 990237;
UPDATE `gameobject_template` SET
    `name` = 'Ratchet Ratfang', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990237;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Ratchet Ratfang'
WHERE `Entry` = 990237 AND `Item` = 990237;
UPDATE `item_template` SET
    `name` = 'Nullthread Needle',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 22,
    `stat_value2` = 72,
    `stat_value3` = 14,
    `dmg_min1` = 48.6,
    `dmg_max1` = 81.0,
    `spellcooldown_1` = 25000,
    `armor` = 0
WHERE `entry` = 990238;
UPDATE `gameobject_template` SET
    `name` = 'Nullthread Needle', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990238;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Nullthread Needle'
WHERE `Entry` = 990238 AND `Item` = 990238;
UPDATE `item_template` SET
    `name` = 'Moonlit Pick',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 8,
    `stat_value2` = 4,
    `dmg_min1` = 21.2,
    `dmg_max1` = 35.33,
    `armor` = 0
WHERE `entry` = 990239;
UPDATE `gameobject_template` SET
    `name` = 'Moonlit Pick', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990239;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Moonlit Pick'
WHERE `Entry` = 990239 AND `Item` = 990239;
UPDATE `item_template` SET
    `name` = 'Fang of the Remembered',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 18,
    `stat_value2` = 19,
    `stat_value3` = 68,
    `dmg_min1` = 47.25,
    `dmg_max1` = 78.75,
    `armor` = 0
WHERE `entry` = 990240;
UPDATE `gameobject_template` SET
    `name` = 'Fang of the Remembered', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990240;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Fang of the Remembered'
WHERE `Entry` = 990240 AND `Item` = 990240;
UPDATE `item_template` SET
    `name` = 'Cataclysm''s Censer',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 19,
    `stat_value2` = 80,
    `stat_value3` = 15,
    `stat_value4` = 7,
    `dmg_min1` = 66.6,
    `dmg_max1` = 111.0,
    `armor` = 0
WHERE `entry` = 990241;
UPDATE `gameobject_template` SET
    `name` = 'Cataclysm''s Censer', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990241;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Cataclysm''s Censer'
WHERE `Entry` = 990241 AND `Item` = 990241;
UPDATE `item_template` SET
    `name` = 'Leek of Lesser Evils',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 5,
    `stat_value2` = 7,
    `dmg_min1` = 12.24,
    `dmg_max1` = 20.4,
    `spellcooldown_1` = 30000,
    `armor` = 0
WHERE `entry` = 990242;
UPDATE `gameobject_template` SET
    `name` = 'Leek of Lesser Evils', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990242;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Leek of Lesser Evils'
WHERE `Entry` = 990242 AND `Item` = 990242;
UPDATE `item_template` SET
    `name` = 'Candlewarden''s Knocker',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 5,
    `stat_value2` = 8,
    `dmg_min1` = 20.34,
    `dmg_max1` = 33.9,
    `spellppmRate_1` = 4,
    `spellcooldown_1` = 6000,
    `armor` = 0
WHERE `entry` = 990243;
UPDATE `gameobject_template` SET
    `name` = 'Candlewarden''s Knocker', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990243;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Candlewarden''s Knocker'
WHERE `Entry` = 990243 AND `Item` = 990243;
UPDATE `item_template` SET
    `name` = 'Wyrmrest Tender',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 9,
    `stat_value2` = 8,
    `stat_value3` = 22,
    `dmg_min1` = 30.6,
    `dmg_max1` = 51.0,
    `armor` = 0
WHERE `entry` = 990244;
UPDATE `gameobject_template` SET
    `name` = 'Wyrmrest Tender', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990244;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Wyrmrest Tender'
WHERE `Entry` = 990244 AND `Item` = 990244;
UPDATE `item_template` SET
    `name` = 'Silverblood Maul',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 22,
    `stat_value2` = 13,
    `stat_value3` = 8,
    `dmg_min1` = 94.5,
    `dmg_max1` = 157.5,
    `armor` = 0
WHERE `entry` = 990245;
UPDATE `gameobject_template` SET
    `name` = 'Silverblood Maul', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990245;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Silverblood Maul'
WHERE `Entry` = 990245 AND `Item` = 990245;
UPDATE `item_template` SET
    `name` = 'Gravedigger''s Courtesy',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 18,
    `stat_value2` = 10,
    `dmg_min1` = 58.8,
    `dmg_max1` = 98.0,
    `spellcooldown_1` = 40000,
    `sheath` = 0,
    `armor` = 0
WHERE `entry` = 990246;
UPDATE `gameobject_template` SET
    `name` = 'Gravedigger''s Courtesy', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990246;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Gravedigger''s Courtesy'
WHERE `Entry` = 990246 AND `Item` = 990246;
UPDATE `item_template` SET
    `name` = 'The Stern Correction',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 12,
    `stat_value2` = 7,
    `dmg_min1` = 49.88,
    `dmg_max1` = 83.12,
    `spellppmRate_1` = 4,
    `spellcooldown_1` = 6000,
    `armor` = 0
WHERE `entry` = 990247;
UPDATE `gameobject_template` SET
    `name` = 'The Stern Correction', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990247;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'The Stern Correction'
WHERE `Entry` = 990247 AND `Item` = 990247;
UPDATE `item_template` SET
    `name` = 'Quarryhead',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 6,
    `stat_value2` = 8,
    `dmg_min1` = 31.5,
    `dmg_max1` = 52.5,
    `spellppmRate_1` = 8,
    `armor` = 0
WHERE `entry` = 990248;
UPDATE `gameobject_template` SET
    `name` = 'Quarryhead', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990248;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Quarryhead'
WHERE `Entry` = 990248 AND `Item` = 990248;
UPDATE `item_template` SET
    `name` = 'Starfall Gavel',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 34,
    `stat_value2` = 22,
    `stat_value3` = 120,
    `stat_value4` = 22,
    `dmg_min1` = 162.75,
    `dmg_max1` = 271.25,
    `spellcooldown_1` = 60000,
    `armor` = 0
WHERE `entry` = 990249;
UPDATE `gameobject_template` SET
    `name` = 'Starfall Gavel', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990249;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Starfall Gavel'
WHERE `Entry` = 990249 AND `Item` = 990249;
UPDATE `item_template` SET
    `name` = 'Winterveil Hearthhammer',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 20,
    `stat_value2` = 24,
    `stat_value3` = 60,
    `dmg_min1` = 94.5,
    `dmg_max1` = 157.5,
    `spellcooldown_1` = 45000,
    `armor` = 0
WHERE `entry` = 990250;
UPDATE `gameobject_template` SET
    `name` = 'Winterveil Hearthhammer', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990250;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Winterveil Hearthhammer'
WHERE `Entry` = 990250 AND `Item` = 990250;
UPDATE `item_template` SET
    `name` = 'Ledger of Living Stone',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 12,
    `stat_value2` = 8,
    `stat_type3` = 13,
    `stat_value3` = 6,
    `armor` = 280
WHERE `entry` = 990251;
UPDATE `gameobject_template` SET
    `name` = 'Ledger of Living Stone', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990251;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Ledger of Living Stone'
WHERE `Entry` = 990251 AND `Item` = 990251;
UPDATE `item_template` SET
    `name` = 'Manual of Unfinished Storms',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 11,
    `stat_value2` = 28,
    `stat_value3` = 8,
    `spellcooldown_1` = 40000,
    `armor` = 0
WHERE `entry` = 990252;
UPDATE `gameobject_template` SET
    `name` = 'Manual of Unfinished Storms', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990252;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Manual of Unfinished Storms'
WHERE `Entry` = 990252 AND `Item` = 990252;
UPDATE `item_template` SET
    `name` = 'Prayerbook of Lost Names',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 15,
    `stat_value2` = 38,
    `stat_value3` = 6,
    `armor` = 0
WHERE `entry` = 990253;
UPDATE `gameobject_template` SET
    `name` = 'Prayerbook of Lost Names', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990253;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Prayerbook of Lost Names'
WHERE `Entry` = 990253 AND `Item` = 990253;
UPDATE `item_template` SET
    `name` = 'Index of Forbidden Doors',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 17,
    `stat_value2` = 52,
    `stat_value3` = 12,
    `spellcooldown_1` = 45000,
    `armor` = 0
WHERE `entry` = 990254;
UPDATE `gameobject_template` SET
    `name` = 'Index of Forbidden Doors', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990254;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Index of Forbidden Doors'
WHERE `Entry` = 990254 AND `Item` = 990254;
UPDATE `item_template` SET
    `name` = 'Canticle of Quiet Mercy',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 17,
    `stat_value2` = 44,
    `stat_value3` = 7,
    `armor` = 0
WHERE `entry` = 990255;
UPDATE `gameobject_template` SET
    `name` = 'Canticle of Quiet Mercy', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990255;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Canticle of Quiet Mercy'
WHERE `Entry` = 990255 AND `Item` = 990255;
UPDATE `item_template` SET
    `name` = 'Furrow''s End',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 3,
    `stat_value2` = 4,
    `dmg_min1` = 13.5,
    `dmg_max1` = 22.5,
    `armor` = 0
WHERE `entry` = 990256;
UPDATE `gameobject_template` SET
    `name` = 'Furrow''s End', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990256;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Furrow''s End'
WHERE `Entry` = 990256 AND `Item` = 990256;
UPDATE `item_template` SET
    `name` = 'Candlelit Spade',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 6,
    `stat_value2` = 4,
    `dmg_min1` = 18.54,
    `dmg_max1` = 30.9,
    `spellcooldown_1` = 25000,
    `armor` = 0
WHERE `entry` = 990257;
UPDATE `gameobject_template` SET
    `name` = 'Candlelit Spade', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990257;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Candlelit Spade'
WHERE `Entry` = 990257 AND `Item` = 990257;
UPDATE `item_template` SET
    `name` = 'Gilded Harvestfork',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 28,
    `stat_value2` = 15,
    `stat_value3` = 13,
    `dmg_min1` = 119.7,
    `dmg_max1` = 199.5,
    `armor` = 0
WHERE `entry` = 990258;
UPDATE `gameobject_template` SET
    `name` = 'Gilded Harvestfork', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990258;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Gilded Harvestfork'
WHERE `Entry` = 990258 AND `Item` = 990258;
UPDATE `item_template` SET
    `name` = 'Undertaker''s Patience',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 25,
    `stat_value2` = 12,
    `dmg_min1` = 73.5,
    `dmg_max1` = 122.5,
    `spellcooldown_1` = 35000,
    `armor` = 0
WHERE `entry` = 990259;
UPDATE `gameobject_template` SET
    `name` = 'Undertaker''s Patience', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990259;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Undertaker''s Patience'
WHERE `Entry` = 990259 AND `Item` = 990259;
UPDATE `item_template` SET
    `name` = 'String of Stubborn Garlic',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 7,
    `stat_value2` = 12,
    `armor` = 0
WHERE `entry` = 990260;
UPDATE `gameobject_template` SET
    `name` = 'String of Stubborn Garlic', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990260;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'String of Stubborn Garlic'
WHERE `Entry` = 990260 AND `Item` = 990260;
UPDATE `item_template` SET
    `name` = 'Orrery of Unspent Hours',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 20,
    `stat_value2` = 58,
    `stat_value3` = 16,
    `armor` = 0
WHERE `entry` = 990261;
UPDATE `gameobject_template` SET
    `name` = 'Orrery of Unspent Hours', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990261;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Orrery of Unspent Hours'
WHERE `Entry` = 990261 AND `Item` = 990261;
UPDATE `item_template` SET
    `name` = 'Loa''s Listening Effigy',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 22,
    `stat_value2` = 52,
    `stat_value3` = 8,
    `armor` = 0
WHERE `entry` = 990262;
UPDATE `gameobject_template` SET
    `name` = 'Loa''s Listening Effigy', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990262;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Loa''s Listening Effigy'
WHERE `Entry` = 990262 AND `Item` = 990262;
UPDATE `item_template` SET
    `name` = 'Dawnlance',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 28,
    `stat_value2` = 20,
    `stat_type3` = 32,
    `stat_value3` = 14,
    `stat_type4` = 31,
    `stat_value4` = 10,
    `dmg_min1` = 157.5,
    `dmg_max1` = 262.5,
    `spellppmRate_1` = 3,
    `spellcooldown_1` = 10000,
    `armor` = 0
WHERE `entry` = 990263;
UPDATE `gameobject_template` SET
    `name` = 'Dawnlance', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990263;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Dawnlance'
WHERE `Entry` = 990263 AND `Item` = 990263;
UPDATE `item_template` SET
    `name` = 'Bloodpetal Spear',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 21,
    `stat_value2` = 12,
    `stat_value3` = 8,
    `dmg_min1` = 93.71,
    `dmg_max1` = 156.19,
    `spellppmRate_1` = 3,
    `spellcooldown_1` = 8000,
    `armor` = 0
WHERE `entry` = 990264;
UPDATE `gameobject_template` SET
    `name` = 'Bloodpetal Spear', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990264;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Bloodpetal Spear'
WHERE `Entry` = 990264 AND `Item` = 990264;
UPDATE `item_template` SET
    `name` = 'Kodo-breaker',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 20,
    `stat_value2` = 14,
    `stat_value3` = 7,
    `dmg_min1` = 82.69,
    `dmg_max1` = 137.81,
    `spellppmRate_1` = 3,
    `spellcooldown_1` = 12000,
    `armor` = 0
WHERE `entry` = 990265;
UPDATE `gameobject_template` SET
    `name` = 'Kodo-breaker', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990265;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Kodo-breaker'
WHERE `Entry` = 990265 AND `Item` = 990265;
UPDATE `item_template` SET
    `name` = 'Wickspike',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 12,
    `stat_value2` = 8,
    `dmg_min1` = 52.76,
    `dmg_max1` = 87.94,
    `spellppmRate_1` = 4,
    `spellcooldown_1` = 6000,
    `armor` = 0
WHERE `entry` = 990266;
UPDATE `gameobject_template` SET
    `name` = 'Wickspike', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990266;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Wickspike'
WHERE `Entry` = 990266 AND `Item` = 990266;
UPDATE `item_template` SET
    `name` = 'Serpent''s Procession',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 40,
    `stat_value2` = 25,
    `stat_value3` = 20,
    `stat_value4` = 14,
    `dmg_min1` = 223.12,
    `dmg_max1` = 371.88,
    `spellcooldown_1` = 40000,
    `armor` = 0
WHERE `entry` = 990267;
UPDATE `gameobject_template` SET
    `name` = 'Serpent''s Procession', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990267;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Serpent''s Procession'
WHERE `Entry` = 990267 AND `Item` = 990267;
UPDATE `item_template` SET
    `name` = 'Tithekeeper',
    `Flags` = `Flags` | 134217728,
    `stat_type1` = 4,
    `stat_value1` = 29,
    `stat_type2` = 7,
    `stat_value2` = 21,
    `stat_type3` = 37,
    `stat_value3` = 12,
    `dmg_min1` = 140.44,
    `dmg_max1` = 234.06,
    `spellppmRate_1` = 3,
    `spellcooldown_1` = 6000,
    `armor` = 0
WHERE `entry` = 990268;
UPDATE `gameobject_template` SET
    `name` = 'Tithekeeper', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990268;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Tithekeeper'
WHERE `Entry` = 990268 AND `Item` = 990268;
UPDATE `item_template` SET
    `name` = 'Deepfurrow',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 14,
    `stat_value2` = 9,
    `dmg_min1` = 55.94,
    `dmg_max1` = 93.22,
    `armor` = 0
WHERE `entry` = 990269;
UPDATE `gameobject_template` SET
    `name` = 'Deepfurrow', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990269;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Deepfurrow'
WHERE `Entry` = 990269 AND `Item` = 990269;
UPDATE `item_template` SET
    `name` = 'Jubilee, Last Star of Winter',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 36,
    `stat_value2` = 34,
    `stat_value3` = 122,
    `stat_value4` = 20,
    `dmg_min1` = 152.21,
    `dmg_max1` = 253.69,
    `armor` = 0
WHERE `entry` = 990270;
UPDATE `gameobject_template` SET
    `name` = 'Jubilee, Last Star of Winter', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990270;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Jubilee, Last Star of Winter'
WHERE `Entry` = 990270 AND `Item` = 990270;
UPDATE `item_template` SET
    `name` = 'Cinderwatch Astrolabe',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 25,
    `stat_value2` = 72,
    `stat_value3` = 16,
    `dmg_min1` = 101.48,
    `dmg_max1` = 169.12,
    `armor` = 0
WHERE `entry` = 990271;
UPDATE `gameobject_template` SET
    `name` = 'Cinderwatch Astrolabe', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990271;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Cinderwatch Astrolabe'
WHERE `Entry` = 990271 AND `Item` = 990271;
UPDATE `item_template` SET
    `name` = 'Whispering Rainbranch',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 40,
    `stat_value2` = 24,
    `stat_value3` = 100,
    `stat_value4` = 10,
    `dmg_min1` = 131.18,
    `dmg_max1` = 218.62,
    `armor` = 0
WHERE `entry` = 990272;
UPDATE `gameobject_template` SET
    `name` = 'Whispering Rainbranch', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990272;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Whispering Rainbranch'
WHERE `Entry` = 990272 AND `Item` = 990272;
UPDATE `item_template` SET
    `name` = 'Rattleglass Thesis',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 36,
    `stat_value2` = 28,
    `stat_value3` = 116,
    `stat_value4` = 20,
    `dmg_min1` = 154.69,
    `dmg_max1` = 257.81,
    `armor` = 0
WHERE `entry` = 990273;
UPDATE `gameobject_template` SET
    `name` = 'Rattleglass Thesis', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990273;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Rattleglass Thesis'
WHERE `Entry` = 990273 AND `Item` = 990273;
UPDATE `item_template` SET
    `name` = 'Rootspeaker''s Crook',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 13,
    `stat_value2` = 17,
    `stat_value3` = 34,
    `dmg_min1` = 54.45,
    `dmg_max1` = 90.75,
    `armor` = 0
WHERE `entry` = 990274;
UPDATE `gameobject_template` SET
    `name` = 'Rootspeaker''s Crook', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990274;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Rootspeaker''s Crook'
WHERE `Entry` = 990274 AND `Item` = 990274;
UPDATE `item_template` SET
    `name` = 'Autumnwake',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 25,
    `stat_type2` = 4,
    `stat_value2` = 18,
    `stat_type3` = 7,
    `stat_value3` = 15,
    `dmg_min1` = 105.19,
    `dmg_max1` = 175.31,
    `spellcooldown_1` = 40000,
    `armor` = 0
WHERE `entry` = 990275;
UPDATE `gameobject_template` SET
    `name` = 'Autumnwake', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990275;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Autumnwake'
WHERE `Entry` = 990275 AND `Item` = 990275;
UPDATE `item_template` SET
    `name` = 'Violet Axiom',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 20,
    `stat_value2` = 50,
    `stat_value3` = 10,
    `dmg_min1` = 79.2,
    `dmg_max1` = 132.0,
    `armor` = 0
WHERE `entry` = 990276;
UPDATE `gameobject_template` SET
    `name` = 'Violet Axiom', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990276;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Violet Axiom'
WHERE `Entry` = 990276 AND `Item` = 990276;
UPDATE `item_template` SET
    `name` = 'Gravetide Lantern',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 29,
    `stat_value2` = 30,
    `stat_value3` = 86,
    `stat_value4` = 14,
    `dmg_min1` = 116.32,
    `dmg_max1` = 193.88,
    `spellcooldown_1` = 25000,
    `armor` = 0
WHERE `entry` = 990277;
UPDATE `gameobject_template` SET
    `name` = 'Gravetide Lantern', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990277;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Gravetide Lantern'
WHERE `Entry` = 990277 AND `Item` = 990277;
UPDATE `item_template` SET
    `name` = 'Sentinel of First Light',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 30,
    `stat_value2` = 18,
    `stat_value3` = 15,
    `stat_value4` = 35,
    `dmg_min1` = 100.8,
    `dmg_max1` = 168.0,
    `armor` = 0
WHERE `entry` = 990278;
UPDATE `gameobject_template` SET
    `name` = 'Sentinel of First Light', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990278;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Sentinel of First Light'
WHERE `Entry` = 990278 AND `Item` = 990278;
UPDATE `item_template` SET
    `name` = 'Spellweaver''s Needle',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 21,
    `stat_value2` = 74,
    `stat_value3` = 15,
    `dmg_min1` = 63.0,
    `dmg_max1` = 105.0,
    `armor` = 0
WHERE `entry` = 990279;
UPDATE `gameobject_template` SET
    `name` = 'Spellweaver''s Needle', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990279;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Spellweaver''s Needle'
WHERE `Entry` = 990279 AND `Item` = 990279;
UPDATE `item_template` SET
    `name` = 'Gilded Fang of Rezan',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 24,
    `stat_type2` = 38,
    `stat_value2` = 44,
    `stat_type3` = 32,
    `stat_value3` = 15,
    `stat_type4` = 37,
    `dmg_min1` = 104.4,
    `dmg_max1` = 174.0,
    `spellppmRate_1` = 3,
    `spellcooldown_1` = 10000,
    `armor` = 0
WHERE `entry` = 990280;
UPDATE `gameobject_template` SET
    `name` = 'Gilded Fang of Rezan', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990280;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Gilded Fang of Rezan'
WHERE `Entry` = 990280 AND `Item` = 990280;
UPDATE `item_template` SET
    `name` = 'Falling Reed',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 28,
    `stat_value2` = 16,
    `stat_type3` = 32,
    `stat_value3` = 12,
    `dmg_min1` = 122.06,
    `dmg_max1` = 203.44,
    `spellcooldown_1` = 35000,
    `armor` = 0
WHERE `entry` = 990281;
UPDATE `gameobject_template` SET
    `name` = 'Falling Reed', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990281;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Falling Reed'
WHERE `Entry` = 990281 AND `Item` = 990281;
UPDATE `item_template` SET
    `name` = 'Oath of the Forgotten',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 30,
    `stat_value2` = 18,
    `stat_value3` = 14,
    `dmg_min1` = 143.06,
    `dmg_max1` = 238.44,
    `spellppmRate_1` = 4,
    `spellcooldown_1` = 8000,
    `armor` = 0
WHERE `entry` = 990282;
UPDATE `gameobject_template` SET
    `name` = 'Oath of the Forgotten', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990282;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Oath of the Forgotten'
WHERE `Entry` = 990282 AND `Item` = 990282;
UPDATE `item_template` SET
    `name` = 'Emberquill',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 7,
    `stat_value2` = 17,
    `dmg_min1` = 30.6,
    `dmg_max1` = 51.0,
    `spellcooldown_1` = 25000,
    `armor` = 0
WHERE `entry` = 990283;
UPDATE `gameobject_template` SET
    `name` = 'Emberquill', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990283;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Emberquill'
WHERE `Entry` = 990283 AND `Item` = 990283;
UPDATE `item_template` SET
    `name` = 'Apprentice''s Last Spark',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 3,
    `stat_value2` = 5,
    `dmg_min1` = 15.3,
    `dmg_max1` = 25.5,
    `spellcooldown_1` = 30000,
    `armor` = 0
WHERE `entry` = 990284;
UPDATE `gameobject_template` SET
    `name` = 'Apprentice''s Last Spark', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990284;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Apprentice''s Last Spark'
WHERE `Entry` = 990284 AND `Item` = 990284;
UPDATE `item_template` SET
    `name` = 'Loa''s Lash',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 12,
    `stat_value2` = 34,
    `dmg_min1` = 62.47,
    `dmg_max1` = 104.12,
    `armor` = 0
WHERE `entry` = 990285;
UPDATE `gameobject_template` SET
    `name` = 'Loa''s Lash', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990285;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Loa''s Lash'
WHERE `Entry` = 990285 AND `Item` = 990285;
UPDATE `item_template` SET
    `name` = 'Starless Finger',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 14,
    `stat_value2` = 43,
    `stat_value3` = 8,
    `dmg_min1` = 84.15,
    `dmg_max1` = 140.25,
    `spellcooldown_1` = 40000,
    `armor` = 0
WHERE `entry` = 990286;
UPDATE `gameobject_template` SET
    `name` = 'Starless Finger', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990286;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Starless Finger'
WHERE `Entry` = 990286 AND `Item` = 990286;
UPDATE `item_template` SET
    `name` = 'Pearl of the Wandering Cloud',
    `Flags` = `Flags` | 134217728,
    `stat_value1` = 10,
    `stat_value2` = 25,
    `dmg_min1` = 47.17,
    `dmg_max1` = 78.62,
    `armor` = 0
WHERE `entry` = 990287;
UPDATE `gameobject_template` SET
    `name` = 'Pearl of the Wandering Cloud', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990287;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Pearl of the Wandering Cloud'
WHERE `Entry` = 990287 AND `Item` = 990287;
UPDATE `item_template` SET
    `name` = 'Last Hearth Ember',
    `Flags` = `Flags` | 134217728,
    `armor` = 0
WHERE `entry` = 990288;
UPDATE `gameobject_template` SET
    `name` = 'Last Hearth Ember', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990288;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Last Hearth Ember'
WHERE `Entry` = 990288 AND `Item` = 990288;
UPDATE `item_template` SET
    `name` = 'Wayfarer''s Folding Compass',
    `Flags` = `Flags` | 134217728,
    `armor` = 0
WHERE `entry` = 990289;
UPDATE `gameobject_template` SET
    `name` = 'Wayfarer''s Folding Compass', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990289;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Wayfarer''s Folding Compass'
WHERE `Entry` = 990289 AND `Item` = 990289;
UPDATE `item_template` SET
    `name` = 'Mourning Bell of Andorhal',
    `Flags` = `Flags` | 134217728,
    `armor` = 0
WHERE `entry` = 990290;
UPDATE `gameobject_template` SET
    `name` = 'Mourning Bell of Andorhal', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990290;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Mourning Bell of Andorhal'
WHERE `Entry` = 990290 AND `Item` = 990290;
UPDATE `item_template` SET
    `name` = 'Clockwork Scarab Heart',
    `Flags` = `Flags` | 134217728,
    `armor` = 0
WHERE `entry` = 990291;
UPDATE `gameobject_template` SET
    `name` = 'Clockwork Scarab Heart', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990291;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Clockwork Scarab Heart'
WHERE `Entry` = 990291 AND `Item` = 990291;
UPDATE `item_template` SET
    `name` = 'Pocket Stormglass',
    `Flags` = `Flags` | 134217728,
    `armor` = 0
WHERE `entry` = 990292;
UPDATE `gameobject_template` SET
    `name` = 'Pocket Stormglass', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990292;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Pocket Stormglass'
WHERE `Entry` = 990292 AND `Item` = 990292;
UPDATE `item_template` SET
    `name` = 'Oathkeeper''s Broken Seal',
    `Flags` = `Flags` | 134217728,
    `armor` = 0
WHERE `entry` = 990293;
UPDATE `gameobject_template` SET
    `name` = 'Oathkeeper''s Broken Seal', `Data0` = 57, `Data9` = 0
WHERE `entry` = 990293;
UPDATE `gameobject_loot_template` SET
    `Comment` = 'Oathkeeper''s Broken Seal'
WHERE `Entry` = 990293 AND `Item` = 990293;
DELETE FROM `spell_proc` WHERE `SpellId` BETWEEN 901200 AND 901293;
INSERT INTO `spell_proc` (
    `SpellId`,
    `SchoolMask`,
    `SpellFamilyName`,
    `SpellFamilyMask0`,
    `SpellFamilyMask1`,
    `SpellFamilyMask2`,
    `ProcFlags`,
    `SpellTypeMask`,
    `SpellPhaseMask`,
    `HitMask`,
    `AttributesMask`,
    `DisableEffectsMask`,
    `ProcsPerMinute`,
    `Chance`,
    `Cooldown`,
    `Charges`
) VALUES
(
    901206,
    0,
    0,
    0,
    0,
    0,
    17408,
    2,
    2,
    0,
    256,
    0,
    0,
    35,
    8000,
    0
),
(
    901212,
    0,
    0,
    0,
    0,
    0,
    40,
    0,
    0,
    32,
    256,
    0,
    0,
    60,
    12000,
    0
),
(
    901227,
    0,
    0,
    0,
    0,
    0,
    320,
    0,
    2,
    0,
    256,
    0,
    0,
    25,
    10000,
    0
),
(
    901229,
    0,
    0,
    0,
    0,
    0,
    320,
    0,
    2,
    0,
    256,
    0,
    0,
    30,
    8000,
    0
),
(
    901231,
    0,
    0,
    0,
    0,
    0,
    17408,
    2,
    2,
    0,
    256,
    0,
    0,
    40,
    6000,
    0
),
(
    901234,
    0,
    0,
    0,
    0,
    0,
    69632,
    1,
    2,
    2,
    256,
    0,
    0,
    100,
    12000,
    0
),
(
    901240,
    0,
    0,
    0,
    0,
    0,
    69632,
    1,
    2,
    0,
    256,
    0,
    0,
    35,
    14000,
    0
),
(
    901241,
    0,
    0,
    0,
    0,
    0,
    17408,
    2,
    2,
    2,
    256,
    0,
    0,
    100,
    8000,
    0
),
(
    901253,
    0,
    0,
    0,
    0,
    0,
    17408,
    2,
    2,
    0,
    256,
    0,
    0,
    50,
    6000,
    0
),
(
    901261,
    0,
    0,
    0,
    0,
    0,
    69632,
    1,
    2,
    0,
    256,
    0,
    0,
    30,
    16000,
    0
),
(
    901262,
    0,
    0,
    0,
    0,
    0,
    17408,
    2,
    2,
    0,
    256,
    0,
    0,
    40,
    8000,
    0
),
(
    901270,
    0,
    0,
    0,
    0,
    0,
    17408,
    2,
    2,
    2,
    256,
    0,
    0,
    100,
    14000,
    0
),
(
    901271,
    0,
    0,
    0,
    0,
    0,
    69632,
    1,
    2,
    2,
    256,
    0,
    0,
    100,
    14000,
    0
),
(
    901273,
    0,
    0,
    0,
    0,
    0,
    2,
    0,
    0,
    0,
    257,
    0,
    0,
    100,
    3000,
    0
),
(
    901276,
    0,
    0,
    0,
    0,
    0,
    69632,
    1,
    2,
    0,
    256,
    0,
    0,
    35,
    10000,
    0
),
(
    901278,
    0,
    0,
    0,
    0,
    0,
    40,
    0,
    0,
    64,
    256,
    0,
    0,
    60,
    8000,
    0
),
(
    901279,
    0,
    0,
    0,
    0,
    0,
    69632,
    1,
    2,
    0,
    256,
    0,
    0,
    35,
    10000,
    0
),
(
    901285,
    0,
    0,
    0,
    0,
    0,
    69632,
    1,
    2,
    0,
    256,
    0,
    0,
    35,
    10000,
    0
),
(
    901287,
    0,
    0,
    0,
    0,
    0,
    17408,
    2,
    2,
    0,
    256,
    0,
    0,
    45,
    8000,
    0
),
(
    901290,
    0,
    0,
    0,
    0,
    0,
    17408,
    2,
    2,
    2,
    256,
    0,
    0,
    35,
    45000,
    0
),
(
    901291,
    0,
    0,
    0,
    0,
    0,
    40,
    0,
    0,
    64,
    256,
    0,
    0,
    25,
    30000,
    0
);
DELETE FROM `spell_bonus_data` WHERE `entry` BETWEEN 901200 AND 901293;
DELETE FROM `spell_bonus_data` WHERE `entry` BETWEEN 902200 AND 902293;
INSERT INTO `spell_bonus_data` (
    `entry`,
    `direct_bonus`,
    `dot_bonus`,
    `ap_bonus`,
    `ap_dot_bonus`,
    `comments`
) VALUES
(
    901200,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901201,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901202,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901203,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901204,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901205,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901206,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    902206,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901207,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901208,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901209,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901210,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901211,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901212,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    902212,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901213,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901214,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901215,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901216,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901217,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901218,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901219,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901220,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901221,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901222,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901223,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901224,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901225,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901226,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901227,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    902227,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901228,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901229,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    902229,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901230,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901231,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    902231,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901232,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901233,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901234,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    902234,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901235,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901236,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901237,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901238,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901239,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901240,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    902240,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901241,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    902241,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901242,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901243,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901244,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901245,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901246,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901247,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901248,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901249,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901250,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901251,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901252,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901253,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    902253,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901254,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901255,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901256,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901257,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901258,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901259,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901260,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901261,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    902261,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901262,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    902262,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901263,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901264,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901265,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901266,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901267,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901268,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901269,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901270,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    902270,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901271,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    902271,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901272,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901273,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    902273,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901274,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901275,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901276,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    902276,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901277,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901278,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    902278,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901279,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    902279,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901280,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901281,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901282,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901283,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901284,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901285,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    902285,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901286,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901287,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    902287,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901288,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901289,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901290,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    902290,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901291,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    902291,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901292,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
),
(
    901293,
    0,
    0,
    0,
    0,
    'Bespoke relic power; fixed damage and healing'
);
