# PocketPals level-80 balance reference

This document is the tuning contract shared by the server module and the
PocketPals addon. The server remains authoritative for inventory, equipment,
move loadouts, status effects, damage, healing, and progression.

## Growth and level cap

Pet level is hard-capped at 80. Experience is set to zero at the cap.

| Stat | Growth |
|---|---|
| Maximum health | species base health + `6 * (level - 1)` |
| Maximum mana | `40 + 4 * (level - 1)` |
| Move MP cost | authored base + `floor((level - 1) / 2)` |
| Attack | species base attack + `2 * (level - 1)` |
| Defense | species base defense + `2 * (level - 1)` |
| Speed | species base speed + `level - 1` |

Across the original five species, average maximum health is 116 at level 1,
230 at level 20, 410 at level 50, and 590 at level 80. Maximum mana is 40 at
level 1, 116 at level 20, 236 at level 50, and 356 at level 80.

An authored move cost is its level 1-2 baseline. It gains only 1 MP after each
completed two-level band: +1 at levels 3-4, +2 at levels 5-6, +9 at level 20,
+19 at level 40, +29 at level 60, and +39 at level 80. Affordability, AI move
selection, displayed costs, Practice mode, and authoritative battles all use
this same formula.

## Wild encounter levels

Mapped wild encounters do not scale from the active Pal. The current real
outdoor/capital zone selects a fixed 3.3.5 player progression band and the
server rolls uniformly between its inclusive minimum and maximum. The complete
seventy-four-zone table, special-capital policy, and unmapped-zone fallback are
documented in `ZONE_LEVELS.md`. Practice mode consumes the matching addon table;
trainer and PvP combat do not use these bands.

## Wild species rarity

Every one of the seventy-eight collectible base families has an explicit wild
home. Each mapped zone has one common family at weight 1000. The five starter
families are uncommon visitors at weight 120, the ten earlier specialist
families are rare at weight 25, and the ten Classic/TBC/WotLK apex families are
mythic at weight 2. A zone rolls once across the sum of its assigned weights;
there is no hidden normalization by family count. Evolution forms are excluded.

This makes one uncommon visitor approximately 10.7%, one rare visitor 2.44%,
and one mythic visitor 0.20% when paired only with the zone common. Zones with
multiple visitors use `entry weight / total zone weight` for the exact chance.

## Battle teams

Teams contain up to five unique owned base families. Slot 1 is the lead. A
voluntary swap has action priority but consumes that Pal's turn, allowing the
opponent's selected action to resolve normally. A fainted active Pal blocks all
other actions until a conscious reserve is chosen; that forced replacement does
not trigger an extra opposing attack. Every roster member retains its own HP,
mana, major/volatile statuses, shields, delayed move, and equipment-derived
state while benched. Victory XP is split evenly among participating team members.

## Evolution

Sixty-eight families evolve into an intermediate form at level 28 and then a
final form at level 60. The ten earlier capturable non-starters retain one
level-40 evolution. Evolution changes the species definition used by the growth formula; it
does not reset the pet's current level or XP. Current HP and MP are normalized
against the evolved maximums when the next combatant is constructed, never
allowed to exceed the new cap. Every target is compile-time audited to have
strictly higher level-1 HP, Attack, Defense, and Speed than its source.

### Expansion-themed base families

Each new base family has its own level-34 signature and passive profile. These
ten bases are the only new forms added to the explicit wild encounter pool;
their twenty evolved forms are never rolled as wild opponents.

| Expansion | Base family | World theme | Base signature | Base passive |
|---|---|---|---|---|
| Classic | Mooncub | Ashenvale lunar saber | Moonlit Pounce | +15% round-one Speed and +5 Accuracy |
| Classic | Cinderwhelp | Blackrock drake | Obsidian Cinder | 10% less Physical damage and +8% Fire damage |
| Classic | Plaguegrub | Plaguelands insect | Plague Bite | Poison immunity and +5 Poison chance |
| Classic | Tidecrawler | Great Sea crawler | Shell Surge | 10% less Physical damage and +5 ailment resistance |
| TBC | Netherkit | Netherstorm phase cat | Nether Claw | +5% Special damage and 2 MP when struck by Special |
| TBC | Sporebud | Zangarmarsh mushroom | Soporific Spores | +5% healing and 1/40 HP recovery outside Poison |
| TBC | Felboarlet | Hellfire fel boar | Fel Gore | +10% Physical damage and +5% Speed |
| WotLK | Frostbroodling | Northrend proto-drake | Frostbreath | Freeze immunity and +8% Defense |
| WotLK | Runecub | Storm Peaks rune bear | Rune Slam | Negative effects are one turn shorter; shields reduce 40% |
| WotLK | Geistling | Icecrown undead | Grave Chill | Sleep immunity and +10 drain percentage points |

### Kalimdor zone families

These twenty-four bases are selected ahead of the fallback wild pool whenever
the player is in their mapped zone. Capital zones are included because they are
distinct entries in the addon's Kalimdor battlefield catalog. Every row owns a
base signature, two stage signatures, and three separate passive profiles.

| Zone | Base | Evolution path | Base / evolution signatures |
|---|---|---|---|
| Ashenvale | Wispseed | Starbough / Sentinelroot | Forest Glimmer / Astral Barrage / Sentinel Grove |
| Azshara | Runescale | Tiderune / Tempestcoil | Ley Surge / Arcane Undertow / Shattered Leyline |
| Azuremyst Isle | Crystalhorn | Lightstride / Gemcrown | Naaru Prism / Exodar Radiance / Crystal Bastion |
| Bloodmyst Isle | Bloodspore | Corruptbloom / Ravagecap | Crimson Spores / Corruption Bloom / Bloodmyst Frenzy |
| Darkshore | Gloomcub | Shadowstalker / Moontide | Moonfall Ambush / Blackshore Pounce / Lunar Riptide |
| Desolace | Kodocalf | Rumbleback / Spiritback | Dust Trample / Desolation Quake / Ancestral Stampede |
| Durotar | Scorpidling | Razorclaw / Venomplate | Durotar Sting / Razorwind Sting / Red Dust Venom |
| Dustwallow Marsh | Mirecroaker | Dreadcroak / Marshwarden | Bog Belch / Witch Hill Wave / Theramore Mire |
| Felwood | Taintseed | Felbloom / Cleansprout | Fel Sap / Demonic Overgrowth / Cenarion Purge |
| Feralas | Faedart | Dreamwing / Prismtail | Faerie Blink / Emerald Dreamdust / Dire Maul Prism |
| Moonglade | Moonkinling | Lunaguard / Starseer | Moonfire Peck / Cenarion Moonward / Elune Starfall |
| Mulgore | Plainstrider | Sunrunner / Thunderplume | Prairie Kick / Sunwalk Charge / Mesa Thunder |
| Silithus | Qirajilarva | Hivereaver / Obsidrone | Hive Nibble / Silithid Frenzy / Aqir Bulwark |
| Stonetalon Mountains | Wyvernpup | Cragwing / Stormtalon | Crag Swoop / Talon Faultline / Peak Tempest |
| Tanaris | Sandkit | Miragefang / Dunestalker | Mirage Feint / Timeworn Mirage / Gadgetzan Ambush |
| Teldrassil | Owlet | Sentinelowl / Dreamfeather | Bough Dive / Shadowglen Watch / Worldtree Dream |
| The Barrens | Zhevrafoal | Thunderhoof / Duststripe | Stripe Charge / Crossroads Gallop / Savanna Stampede |
| Thousand Needles | Windserpent | Cloudcoil / Skyfang | Needle Dive / Sky Lash / Canyon Cyclone |
| Un'Goro Crater | Ravasaur | Venomjaw / Primeclaw | Crater Claw / Devilsaur Toxin / Primordial Rend |
| Winterspring | Frostsabercub | Shiverfang / Auroraprowler | Snow Pounce / Everlook Blizzard / Aurora Hunt |
| Darnassus | Templekit | Sentinelprowler / Moonwarden | Temple Prowl / Priestess Ambush / Darnassian Eclipse |
| Orgrimmar | Redwolfpup | Warsongworg / Doomhowler | Horde Howl / Warsong Rush / Doomhammer Echo |
| Thunder Bluff | Spiritcalf | Totemhoof / Windwalker | Totem Nudge / Elder Highmount / Sky Spirit Charge |
| The Exodar | Elekkcalf | Vindicatorelekk / Naaruelekk | Crystal Tusk / Vindicator Charge / Gift of Azure |

### Eastern Kingdoms zone families

These twenty-nine bases use the same server-first zone routing as Kalimdor.
The four capital cities are intentional encounter zones because each is also a
distinct PocketPals battlefield. Every base and evolution stage owns a unique signature
move and a separate passive profile.

| Zone | Base | Evolution path | Base / evolution signatures |
|---|---|---|---|
| Alterac Mountains | Snowhare | Frostjack / Cragrunner | Snowshoe Kick / Avalanche Bound / Cragline Sprint |
| Arathi Highlands | Highlandram | Warhorn / Stormcharger | Highland Ram / Stromgarde Charge / League Standard |
| Badlands | Rockvulture | Dustreaver / Bonescreecher | Carrion Gust / Dustbowl Dive / Fossil Screech |
| Blasted Lands | Rifthound | Doomfang / Riftstalker | Rift Bite / Doomfire Rend / Netherstep Ambush |
| Burning Steppes | Flamebeetle | Cinderplate / Magmawing | Ember Carapace / Cinderwall / Blackrock Eruption |
| Deadwind Pass | Manorbat | Cryptwing / Leyvamp | Tower Echolocation / Crypt Drain / Leyblood Burst |
| Dun Morogh | Snowcub | Iceclaw / Brewmaul | Snowbank Pounce / Iceclaw Maul / Kegbreaker Rush |
| Duskwood | Nightspider | Widowshade / Graveweb | Nightweb Snare / Widowshade Venom / Grave Silk |
| Eastern Plaguelands | Plaguehound | Rotfang / Argentmastiff | Plague Trail / Rotfang Fever / Argent Rally |
| Elwynn Forest | Fawn | Oakheart / Lionguard | Meadow Leap / Oakheart Mend / Lionguard Stand |
| Eversong Woods | Lynxcub | Sunprowler / Arcanelinx | Golden Pounce / Sunstrider Flare / Arcane Whisker |
| Ghostlands | Ghostclaw | Bansheefang / Tranquilspirit | Restless Claw / Banshee Wail / Tranquil Dawn |
| Hillsbrad Foothills | Farmfox | Harvesttail / Stormpelt | Furrow Dash / Harvest Pursuit / Foothill Thunder |
| Isle of Quel'Danas | Sunmote | Dawnspark / Sunwellseraph | Sunwell Spark / Dawnfire Nova / Plateau Radiance |
| Loch Modan | Lochling | Lochjaw / Damwarden | Loch Snap / Deepwater Crush / Damstone Guard |
| Redridge Mountains | Emberwhelp | Embercrest / Canyonwing | Kindled Peck / Lakeshire Blaze / Canyon Draft |
| Searing Gorge | Slagling | Furnacecore / Darkironbeast | Slag Spit / Furnace Crush / Dark Iron Heat |
| Silverpine Forest | Moonbat | Shadowwing / Plagueech | Moonsonar / Shadowflight / Plague Siphon |
| Stranglethorn Vale | Panthercub | Bloodstalker / Jungleking | Jungle Pounce / Blood Hunt / Gurubashi Roar |
| Swamp of Sorrows | Bogling | Boglurker / Templemoss | Murk Slap / Sorrowmire Drain / Temple Regrowth |
| The Hinterlands | Gryphlet | Aerieguard / Stormbeak | Aerie Swoop / Wildhammer Guard / Stormfeather Bolt |
| Tirisfal Glades | Graveworm | Blightcoil / Cryptburrower | Grave Burrow / Blight Digestion / Cryptstone Shell |
| Western Plaguelands | Cauldronrat | Plaguegnaw / Dawnwhisker | Cauldron Gnaw / Plague Feast / Dawnwatch Flash |
| Westfall | Harvestling | Reaperbot / Haywarden | Field Spark / Harvest Protocol / People's Bulwark |
| Wetlands | Mirecrab | Thandolclaw / Stormpincer | Marsh Pincer / Thandol Crush / Menethil Tempest |
| Stormwind City | Lioncub | Kingsmane / Magequarterlynx | Lionheart Paw / King's Charge / Mage Quarter Surge |
| Ironforge | Forgegoat | Anvilhorn / Deeprunram | Forge Headbutt / Anvil Drop / Deeprun Current |
| Undercity | Sewerrat | Apothecaryfang / Royalplague | Sewer Bite / Apothecary Mix / Royal Blight |
| Silvermoon City | Sunhawklet | Sunhawk / Magisterwing | Sunfeather Peck / Phoenix Hunt / Magister Flow |

The exact level-1 stats and passive fields for these content rows live in the
matching `Species`/`Passive` definitions in `PocketPals.cpp` and
`RegisterCreature` records in `Creatures.lua` or `EasternKingdoms.lua`; the parity test requires every
evolved HP, Attack, Defense, and Speed value to be strictly above its source.

| Base | Evolved form | Base HP | ATK | DEF | SPD | Signature | Evolved passive |
|---|---|---:|---:|---:|---:|---|---|
| Lavapup | Magmahound | 158 | 34 | 35 | 28 | Magma Aegis | 15% less Physical damage; 25% Burn on physical contact |
| Lavapup | Emberfang | 174 | 39 | 39 | 38 | Wildfire Rend | +15% Speed; +20% damage versus a major ailment |
| Brookfin | Torrentail | 140 | 34 | 25 | 39 | Riptide Reversal | +20% direct healing; Water drains gain 15 points |
| Brookfin | Reefwarden | 162 | 38 | 36 | 43 | Reef Restoration | 15% less Special damage; heals 1/32 max HP after shielded rounds |
| Mossbite | Briarhowl | 143 | 37 | 26 | 35 | Bramble Stampede | Poison immune; 30% Poison on physical contact |
| Mossbite | Groveguard | 164 | 41 | 36 | 39 | Verdant Renewal | +10% direct healing; heals 1/24 max HP each non-poisoned round |
| Pebblit | Monolithon | 176 | 32 | 41 | 20 | Monolith Crush | +30% Defense below half HP |
| Pebblit | Cragcharger | 192 | 39 | 45 | 32 | Faultline Flurry | +15% Physical damage; 40% less self-recoil |
| Voltuff | Thundermaw | 143 | 38 | 25 | 42 | Thunder Maul | 30% Paralysis on physical contact |
| Voltuff | Stormseer | 159 | 42 | 29 | 46 | Ion Tempest | +15% Special damage; restores 3 MP when hit by Special |
| Ashkit | Pyrelion | 132 | 36 | 22 | 38 | Solar Pounce | +15% Speed and Physical damage |
| Cinderimp | Infernodrake | 142 | 38 | 24 | 31 | Caldera Burst | +15% Fire damage; Burn immune |
| Rimefin | Glacifin | 152 | 31 | 31 | 25 | Permafrost Lance | +15% Defense; Freeze/Paralysis immune |
| Bubbletoad | Delugetoad | 166 | 29 | 34 | 18 | Monsoon Bulwark | Heals 1/24 max HP after a shielded round |
| Venomling | Thornmantis | 136 | 34 | 23 | 38 | Toxic Crescendo | +25% vs Poison; Poison immune; contact Poison |
| Dreamoth | Lunamora | 143 | 31 | 24 | 35 | Eclipse Dream | +30% vs Sleep; Sleep immune |
| Sandscarab | Scarabastion | 166 | 32 | 37 | 16 | Dune Cataclysm | +30% Defense below half HP |
| Gearmite | Chronoclaw | 150 | 36 | 34 | 22 | Rewind Cycle | Shorter ailments; healthy-round regeneration |
| Manawyrm | Prismwyrm | 130 | 39 | 21 | 42 | Prismatic Nova | +10% Special damage; restores 4 MP when hit by Special |
| Cloudray | Tempestray | 140 | 34 | 25 | 39 | Skybreaker | +10% Speed; 50% less Earth damage |
| Mooncub | Starclaw | 138 | 38 | 24 | 42 | Starfall Rend | +15% Speed; +20% damage versus Sleep |
| Mooncub | Duskmane | 154 | 42 | 29 | 46 | Eclipse Stalk | +10% Speed; first damaging hit reduced 30% |
| Cinderwhelp | Obsidrake | 170 | 33 | 39 | 25 | Blackrock Aegis | 20% less Physical damage; 15% Burn on physical contact |
| Cinderwhelp | Flamewing | 186 | 40 | 43 | 36 | Dragonfire Dive | +20% Fire damage and +10% Speed |
| Plaguegrub | Blightmoth | 146 | 37 | 25 | 35 | Blightstorm | Poison immune; +25% versus Poison; 20% contact Poison |
| Plaguegrub | Carrionguard | 168 | 41 | 36 | 39 | Carrion Feast | +25 drain points; 20% less periodic damage |
| Tidecrawler | Deepclaw | 176 | 34 | 41 | 20 | Abyssal Pincer | 20% less Physical damage; +20% Defense below half HP |
| Tidecrawler | Stormshell | 192 | 38 | 45 | 33 | Thunder Carapace | 15% less Special damage; 20% contact Paralysis |
| Netherkit | Netherlynx | 136 | 40 | 22 | 45 | Netherstep | 35% less Earth damage; +20% round-one Speed |
| Netherkit | Voidmaw | 152 | 44 | 27 | 49 | Void Siphon | +15% Special damage; 4 MP when struck by Special |
| Sporebud | Fungalord | 174 | 30 | 38 | 22 | Fungal Rebirth | +25% healing; 1/24 HP recovery outside Poison |
| Sporebud | Glowcap | 190 | 36 | 42 | 36 | Phosphor Dream | Sleep immune; +15% Special damage; +10 ailment resistance |
| Felboarlet | Felravager | 150 | 43 | 27 | 37 | Felstorm Charge | +20% Physical damage; +10 Burn chance; 25% less recoil |
| Felboarlet | Ironhide | 182 | 47 | 43 | 41 | Adamant Guard | +35% Defense below half HP; +15 ailment resistance |
| Frostbroodling | Rimewing | 146 | 39 | 27 | 41 | Rime Tempest | +20% Water damage; +10 Freeze chance; +10% Speed |
| Frostbroodling | Glaciguard | 180 | 43 | 45 | 45 | Glacial Fortress | +20% Defense; Freeze immune; 1/32 HP after shielded rounds |
| Runecub | Runebear | 178 | 40 | 40 | 24 | Runequake | +15% Physical damage; +10 Stun chance; 40% less recoil |
| Runecub | Stormursine | 194 | 44 | 44 | 39 | Stormscript | +20% Special damage; +10 Paralysis chance; 3 MP when struck by Special |
| Geistling | Soulreaper | 144 | 41 | 25 | 40 | Soul Harvest | +20% versus any major ailment; +30 drain points |
| Geistling | Gravewarden | 184 | 45 | 44 | 44 | Tomb Ward | 25% less periodic damage; +30% Defense below half; clear-round recovery |

The requested target is validated against the current form's immediate next
stage, so a crafted request cannot skip level 28 and jump directly to the final form.
Evolution forms never enter the random wild table. Their signature is offered
exactly once through the existing offered-move ledger. It fills an empty move
slot automatically; a full loadout creates the normal persistent replacement
choice and blocks another battle until resolved. If evolution is postponed
past level 50 or 68, evolved-form moves from those already-crossed milestones
are also offered in level order instead of becoming permanently missable.

## Supported potions

Every Pal that reaches zero HP receives an individual 180-second revival
cooldown. The server stores an absolute ready timestamp, so logout and
worldserver restarts do not bypass it. Potions and innkeepers may continue to
restore living Pals, but they cannot revive a fainted Pal until its own timer
expires. Afterward, health and rejuvenation potions revive for their normal
fixed amount; mana-only potions never revive. Innkeepers fully restore ready
Pals and skip only those still cooling down.

Only these ordinary consumable potion tiers are accepted. Battleground,
zone-restricted, quest, utility, and Endless potions are deliberately excluded.
At runtime the pet must meet the loaded `ItemTemplate::RequiredLevel`; the listed
stock level is used only if that template is unavailable. The player chooses an
exact carried item; the server never substitutes another potion.

Every supported item entry has one fixed base restoration value. Pet level only
sets maximum resources and unlocks item eligibility. It never converts two
eligible tiers into the same amount or a percentage of maximum health/mana.
The picker asks the server for the active battle state and shows all three
values before an item is selected:

- **Base**: the fixed restoration assigned to that item ID.
- **Will receive**: the capped amount that can actually fit in the active pet.
- **Wasted**: base minus received because the relevant resource is nearly full.

At resolution the server validates the exact carried stack and active battle
again, applies the capped result, then consumes precisely one selected item. If
the stack disappeared in the meantime, the temporary application is rolled back
and no item is substituted or consumed.

### Health

| Tier | Item entry | Item | Minimum pet level | Eligible levels | Fixed base healing |
|---|---:|---|---:|---|---:|
| Minor | 118 | Minor Healing Potion | 1 | 1-80 | 45 HP |
| Lesser | 858 | Lesser Healing Potion | 3 | 3-80 | 85 HP |
| Regular | 929 | Healing Potion | 12 | 12-80 | 130 HP |
| Greater | 1710 | Greater Healing Potion | 21 | 21-80 | 185 HP |
| Superior | 3928 | Superior Healing Potion | 35 | 35-80 | 245 HP |
| Major | 13446 | Major Healing Potion | 45 | 45-80 | 310 HP |
| Super | 22829 | Super Healing Potion | 55 | 55-80 | 380 HP |
| Runic | 33447 | Runic Healing Potion | 70 | 70-80 | 460 HP |

The sequence is intentionally strict: `45 < 85 < 130 < 185 < 245 < 310 < 380 < 460`.
At the same missing-health value, every lower health tier restores less than
every later tier (until an overfill cap is reached).

### Mana

| Tier | Item entry | Item | Minimum pet level | Eligible levels | Fixed base mana |
|---|---:|---|---:|---|---:|
| Minor | 2455 | Minor Mana Potion | 5 | 5-80 | 16 MP |
| Lesser | 3385 | Lesser Mana Potion | 14 | 14-80 | 30 MP |
| Regular | 3827 | Mana Potion | 22 | 22-80 | 46 MP |
| Greater | 6149 | Greater Mana Potion | 31 | 31-80 | 64 MP |
| Superior | 13443 | Superior Mana Potion | 41 | 41-80 | 84 MP |
| Major | 13444 | Major Mana Potion | 49 | 49-80 | 106 MP |
| Super | 22832 | Super Mana Potion | 55 | 55-80 | 132 MP |
| Runic | 33448 | Runic Mana Potion | 70 | 70-80 | 160 MP |

There is no ordinary supported mana potion at pet levels 1-4. The sequence is
also strict: `16 < 30 < 46 < 64 < 84 < 106 < 132 < 160`.

### Rejuvenation

| Tier | Item entry | Item | Minimum pet level | Eligible levels | Fixed base restoration |
|---|---:|---|---:|---|---|
| Minor | 2456 | Minor Rejuvenation Potion | 5 | 5-80 | 32 HP / 12 MP |
| Major | 18253 | Major Rejuvenation Potion | 50 | 50-80 | 150 HP / 58 MP |
| Super | 22850 | Super Rejuvenation Potion | 65 | 65-80 | 220 HP / 88 MP |
| Powerful | 40087 | Powerful Rejuvenation Potion | 70 | 70-80 | 280 HP / 112 MP |

## Major status effects

A pet can have one major status at a time. Volatile effects such as shields,
stuns, stat stages, and delayed moves remain separate.

| Status | Battle rule |
|---|---|
| Burn | Loses 1/16 maximum health after each round and deals 50% Physical damage. Fire species are immune except Cinderimp, whose Burn Fury passive deliberately permits Burn, ignores the Physical penalty, and grants its damage bonus while burned. |
| Poison | Loses 1/8 maximum health after each round. Venomling is immune. |
| Paralysis | Speed is halved and each action has a 25% failure chance. Storm species and Rimefin are immune. |
| Sleep | Cannot act for one to three attempted turns. Ordinary damage does not wake it; Dreamoth is immune. |
| Freeze | Cannot act and has a 20% thaw chance at action start. A Fire move used by or received by the pet thaws it. |

Any major status adds 5 percentage points to wild capture chance; Sleep and
Freeze add 10. Species passives and Guard equipment may add immunities or
shorten an applied duration.

## Equipment sockets

Socketing consumes one exact carried item. Replacing a socket consumes the new
item and permanently discards the previous imprint; no item is returned. The
addon must display this rule before confirmation.

### Charm

| Entry | Item | Pet level | Effect |
|---:|---|---:|---|
| 3300 | Rabbit's Foot | 1 | +3 percentage points Accuracy and critical chance |
| 5134 | Small Furry Paw | 1 | +5 Speed |
| 4582 | Soft Bushy Tail | 10 | +10 Speed |
| 1288 | Large Venom Sac | 20 | +5 percentage points Poison application chance |
| 5637 | Large Fang | 25 | +8 Attack |

### Guard

| Entry | Item | Pet level | Effect |
|---:|---|---:|---|
| 8165 | Worn Dragonscale | 40 | +10 Defense and 10% less periodic damage |
| 8170 | Rugged Leather | 45 | +35 maximum health |
| 15415 | Blue Dragonscale | 50 | +15 Defense and Freeze duration reduced by one |
| 15417 | Devilsaur Leather | 50 | +10 Attack and +5 Speed |
| 15416 | Black Dragonscale | 55 | +12 Defense and Burn immunity |
| 19767 | Primal Bat Leather | 60 | +45 maximum health and +8 Speed |

### Relic

| Entry | Item | Pet level | Effect |
|---:|---|---:|---|
| 7068 | Elemental Fire | 20 | +10% Fire damage and +5 points Burn chance |
| 7070 | Elemental Water | 20 | +10% Water damage and healing |
| 7075 | Core of Earth | 40 | +10% Earth damage; shields reduce 42% instead of 35% |
| 7082 | Essence of Air | 50 | +10% Storm damage and +5 points Paralysis chance |
| 19726 | Bloodvine | 60 | +10% Nature damage and +15 points drain percentage |
| 37700 | Crystallized Air | 70 | +15% Storm damage |
| 37701 | Crystallized Earth | 70 | +15% Earth damage |
| 37702 | Crystallized Fire | 70 | +15% Fire damage |
| 37704 | Crystallized Life | 70 | +15% Nature damage |
| 37705 | Crystallized Water | 70 | +15% Water damage |

## Move learning

Move output is intentionally tiered by the move's authored learn level. This
creates real progression rather than making every eight-move learnset a flat
collection of equivalent buttons.

| Learn level | Tier | Output | Status chance bonus |
|---:|---|---:|---:|
| 1 | Basic | 78% | +0 |
| 6 | Trained | 88% | +0 |
| 12 | Reliable | 100% | +0 |
| 22 | Advanced | 110% | +3 percentage points |
| 34 | Signature | 120% | +5 percentage points |
| 50 | Masterwork | 132% | +8 percentage points |
| 68 | Ultimate | 145% | +12 percentage points |

The output multiplier applies to damage, direct healing, HP/mana drains, and
move-authored mana recovery where present. Flail remains a fixed emergency
action. Server and Practice mode use the same lookup and rounding rules.

Each pet has a persistent four-slot loadout. A move learned while a slot is
empty fills it automatically. Otherwise the offer is persisted and the addon
asks which of the four moves to replace or whether to skip it. Offers crossed
in a multi-level gain are queued in level order and survive relogging. A pet
with an unresolved offer cannot start a new battle.
