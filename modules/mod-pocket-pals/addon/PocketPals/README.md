# PocketPals 4.8.5

PocketPals is a server-backed creature battler for the Wrath 3.3.5a client. Version 4.8.5 contains 78 collectible species, 146 evolution forms, 74 zone-aware battlefields, persistent five-Pal teams with battle swapping, persistent HP/MP and individual revival cooldowns, exact bag-potion use in and out of battle, a server-authoritative 15-second turn timer, level-scaled move MP costs, a level-80 cap, four-move loadouts, ailments, equipment, VFX, captures, trainers, and PvP challenges.

- **Server mode:** `mod-pocket-pals` owns pets, levels, moves, queued learning, equipment, inventory consumption, battle rolls, captures, records, and PvP.
- **Practice mode:** battles work without the module, but pets/records last only until reload or logout. Real bag potions, equipment consumption, and persistent move learning are intentionally unavailable.

Only sound, launcher visibility, practice fallback, window scale, and window position are SavedVariables.

## Installation and play

Copy the complete `PocketPals` folder to `Interface\AddOns\`, install the matching server module for persistent play, and restart the client. Adding/replacing TGA files requires a full restart rather than `/reload` because the 3.3.5 client can retain texture state.

Open from the character-screen dock, `/pals`, or `/petbattle`. Pick one of the original five starters, capture the other seventy-three species, and arrange up to five owned Pals in the paged Collection. The first team slot is the lead. Every mapped Kalimdor, Eastern Kingdoms, Outland, and Northrend zone has a common wild family plus any explicitly assigned uncommon, rare, or mythic visitors. Unmapped/custom zones retain the global base-species fallback.

Battle scenery follows the current real zone independently of wild-species selection. All eight Outland zones and all thirteen Northrend root zones have distinct battlefields; each continent's dungeons and raids use a shared fallback. Adding or replacing these TGA assets still requires a full client restart.

## Teams, swapping, and wild rarity

The persistent team contains at most five unique owned Pals. Assigning a Pal already on the team swaps its position instead of duplicating it. Existing profiles are seeded from the old active Pal and filled in stable collection order on first login after the team migration. Captures fill the first empty position but never displace a full team.

During battle, choose any conscious reserve from the five compact team buttons. A voluntary swap is the player's action for that round, so the opponent still acts. When a Pal faints, a replacement is mandatory; choosing it does not grant the opponent a second attack. HP, mana, major and volatile statuses, shields, delayed moves, and equipment effects remain attached to the outgoing Pal. Battle XP is divided among the Pals that actually participated.

After a server battle, each Pal keeps its ending HP and MP. Fainting starts a separate three-minute revival cooldown for that Pal, shown live in Collection and persisted through logout. Moving a conscious Pal into team slot 1 still lets the team continue immediately, but the fainted Pal cannot be revived by a potion or innkeeper until its timer expires. A blocked potion consumes nothing; innkeepers restore unaffected Pals while skipping and reporting those still recovering. Once ready, use a health/rejuvenation potion for its exact amount or speak to an innkeeper for a full restore. Every server-backed turn displays the authoritative 15-second clock; expiry selects a safe move or required reserve rather than leaving the battle open forever. The clock remains visible while an action is locked and inside the battle potion picker. Battle-only ailments and volatile effects do not persist. New encounters play both combatants' entrance animation before the first turn becomes selectable. All portrait assets use transparent backgrounds and one consistent left-facing presentation.

Capture attempts use a 3.6-second staged sequence: the seal launches, binds the target, holds for three suspense beats, and only then reveals the success or failure already supplied by the server event. A failed opponent reply and a successful battle-end card remain queued behind that reveal. The animation clock continues if the PocketPals window is closed or another tab is selected, so hiding the battle scene cannot strand the authoritative event queue.

Teleporting or changing maps interrupts a PvE battle without counting a loss; logout, death, and entering normal combat retain their normal server termination rules. During a world transition, the addon freezes the old controls, clears battle-bound animation and picker state, then performs a fresh HELLO after entering the world. HELLO reports the authoritative active battle ID: a surviving battle is reconstructed through BEGIN/STATE/TURN, while an idle reply discards any missed stale client battle so the encounter buttons become usable again.

Zone encounters use integer weights rather than flattening every assigned family into an equal pool:

| Wild tier | Weight per assigned family | Approximate chance when it is the only visitor |
|---|---:|---:|
| Common zone family | 1000 | 89.3% beside one uncommon |
| Uncommon | 120 | 10.7% beside the common |
| Rare | 25 | 2.44% beside the common |
| Mythic | 2 | 0.20% beside the common |

When several visitors share a zone, each keeps its listed weight and the exact percentage is that entry's weight divided by the zone's total. Evolution forms are never wild rolls.

## Evolution

Sixty-eight families use a Pokémon-style three-stage path: the base pal evolves into its intermediate form at level 28, then that form evolves into the final form at level 60. Collection lists both stages before capture and clearly marks their separate requirements, while only the immediate next stage can be selected. The ten earlier capturable non-starters retain one level-40 evolution. The server validates the exact next form, level, battle state, pending move queue, and current form before changing anything. Evolution keeps that pal's level, XP, three equipment imprints, active status, and four selected moves. Each step grants its signature move: an empty slot is filled automatically, otherwise the normal replace-or-decline dialog opens after the evolution animation.

| Base pal | Evolved form | Signature move |
|---|---|---|
| Lavapup | Magmahound / Emberfang | Magma Aegis / Wildfire Rend |
| Brookfin | Torrentail / Reefwarden | Riptide Reversal / Reef Restoration |
| Mossbite | Briarhowl / Groveguard | Bramble Stampede / Verdant Renewal |
| Pebblit | Monolithon / Cragcharger | Monolith Crush / Faultline Flurry |
| Voltuff | Thundermaw / Stormseer | Thunder Maul / Ion Tempest |
| Ashkit | Pyrelion | Solar Pounce |
| Cinderimp | Infernodrake | Caldera Burst |
| Rimefin | Glacifin | Permafrost Lance |
| Bubbletoad | Delugetoad | Monsoon Bulwark |
| Venomling | Thornmantis | Toxic Crescendo |
| Dreamoth | Lunamora | Eclipse Dream |
| Sandscarab | Scarabastion | Dune Cataclysm |
| Gearmite | Chronoclaw | Rewind Cycle |
| Manawyrm | Prismwyrm | Prismatic Nova |
| Cloudray | Tempestray | Skybreaker |
| Mooncub (Classic) | Starclaw / Duskmane | Starfall Rend / Eclipse Stalk |
| Cinderwhelp (Classic) | Obsidrake / Flamewing | Blackrock Aegis / Dragonfire Dive |
| Plaguegrub (Classic) | Blightmoth / Carrionguard | Blightstorm / Carrion Feast |
| Tidecrawler (Classic) | Deepclaw / Stormshell | Abyssal Pincer / Thunder Carapace |
| Netherkit (TBC) | Netherlynx / Voidmaw | Netherstep / Void Siphon |
| Sporebud (TBC) | Fungalord / Glowcap | Fungal Rebirth / Phosphor Dream |
| Felboarlet (TBC) | Felravager / Ironhide | Felstorm Charge / Adamant Guard |
| Frostbroodling (WotLK) | Rimewing / Glaciguard | Rime Tempest / Glacial Fortress |
| Runecub (WotLK) | Runebear / Stormursine | Runequake / Stormscript |
| Geistling (WotLK) | Soulreaper / Gravewarden | Soul Harvest / Tomb Ward |

### Kalimdor zone families

| Zone | Base pal | Evolution path | Base / evolution signatures |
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

| Zone | Base pal | Evolution path | Base / evolution signatures |
|---|---|---|---|
+| Alterac Mountains | Snowhare | Frostjack / Cragrunner | Snowshoe Kick / Avalanche Bound / Cragline Sprint |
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

Every evolution step has higher base HP, Attack, Defense, and Speed than the preceding form, plus a stronger form-specific passive. Evolved forms do not enter the wild encounter pool and do not consume another collection slot. Practice mode supports the same presentation for testing, but practice evolution remains session-only.

## Exact potion potency and eligibility

Potion tiers use the item's real required level as the pet-level requirement. During battle, **Health Item** or **Mana Item** opens an authoritative list of eligible carried items; the player chooses the exact potion that is consumed. The module never silently substitutes another item. Endless potions are excluded because they are intended to be reusable.

Each item entry has a fixed base restoration. Pet level changes resource maximums and unlocks entries, but never changes that base value into a percentage or shared band amount. Every picker row shows **Base**, **Will receive**, and **Wasted** before the player uses it; the latter two are calculated by the server from the active battle state. The server validates the exact stack again at resolution and consumes one only after the capped restoration succeeds. A removed last copy or an active faint cooldown consumes nothing. Mana-only potions cannot revive a Pal.

Average health uses the current progression `110 + 6 x level` (species bases vary). Mana uses `40 + 4 x (level - 1)`.

### Health (fixed healing per item ID)

| Eligible pet levels | Item entry and name | Base healing |
|---|---|---:|
| 1-80 | 118 Minor Healing Potion | 45 HP |
| 3-80 | 858 Lesser Healing Potion | 85 HP |
| 12-80 | 929 Healing Potion | 130 HP |
| 21-80 | 1710 Greater Healing Potion | 185 HP |
| 35-80 | 3928 Superior Healing Potion | 245 HP |
| 45-80 | 13446 Major Healing Potion | 310 HP |
| 55-80 | 22829 Super Healing Potion | 380 HP |
| 70-80 | 33447 Runic Healing Potion | 460 HP |

### Mana (fixed restoration per item ID)

| Eligible pet levels | Item entry and name | Base mana |
|---|---|---:|
| 1-4 | No eligible mana potion | - |
| 5-80 | 2455 Minor Mana Potion | 16 MP |
| 14-80 | 3385 Lesser Mana Potion | 30 MP |
| 22-80 | 3827 Mana Potion | 46 MP |
| 31-80 | 6149 Greater Mana Potion | 64 MP |
| 41-80 | 13443 Superior Mana Potion | 84 MP |
| 49-80 | 13444 Major Mana Potion | 106 MP |
| 55-80 | 22832 Super Mana Potion | 132 MP |
| 70-80 | 33448 Runic Mana Potion | 160 MP |

Rejuvenation entries are likewise fixed: 2456 at level 5 (32 HP/12 MP), 18253 at level 50 (150/58), 22850 at level 65 (220/88), and 40087 at level 70 (280/112).

## Moves, learning, and statuses

Every species has eight level milestones at 1, 1, 6, 12, 22, 34, 50, and 68. A pet carries at most four moves. When a fifth move is offered, a blocking FIFO modal shows the new move and all four equipped moves; choose a slot to replace or explicitly decline. The server persists both the loadout and pending offers, so relogging cannot discard a decision.

Move potency follows its authored learn milestone, which keeps early techniques intentionally modest and makes late techniques meaningfully exceptional. Damage, direct healing, drains, mana recovery, and applicable status reliability use the same table in server and Practice mode. The addon also scales charge density, projectile/contact size, motion, aftershocks, and guarded sounds from this tier, while preserving every move's authored element and pattern.

Move MP costs rise gently with the Pal using them. The authored value is the level 1-2 baseline, then costs gain 1 MP per completed two-level band (+1 at level 3, +9 at level 20, and +39 at level 80). Buttons, tooltips, local Practice AI, and the server all use the same calculation.

| Learn level | Technique tier | Damage/healing multiplier | Status chance bonus |
|---:|---|---:|---:|
| 1 | Basic | 78% | +0 |
| 6 | Trained | 88% | +0 |
| 12 | Reliable | 100% | +0 |
| 22 | Advanced | 110% | +3 points |
| 34 | Signature | 120% | +5 points |
| 50 | Masterwork | 132% | +8 points |
| 68 | Ultimate | 145% | +12 points |

One major ailment can exist at a time:

- **Burn:** round damage and reduced physical output.
- **Poison:** heavier round damage.
- **Paralysis:** reduced speed and a chance to lose an action.
- **Sleep:** prevents actions for its duration.
- **Freeze:** prevents actions until thawing; fire interactions can thaw it.

Shield, buffs, slow, and resistance can coexist with a major ailment. The battle cards, sprites, event text, VFX, and guarded `PlaySoundFile` calls identify each state without casting real world spells.

## Pet equipment

Each persistent pet has:

- **Charm:** speed, accuracy, critical, and status-focused effects.
- **Guard:** health, defense, and ailment protection.
- **Relic:** elemental, healing, mana, and proc effects.

Click a slot in Collection to enumerate eligible real bag items. The picker shows the item icon/name, count, required pet level, and authoritative effect summary. Confirmation clearly warns that one item is permanently consumed, the previous imprint is overwritten, and the old item is not returned. The server revalidates inventory and persistence before consuming anything.

## Commands

- `/pals` or `/petbattle` - toggle the window
- `/pals wild` - request a wild encounter
- `/pals trainer` - request a trainer encounter
- `/pals challenge` - challenge the selected nearby player
- `/pals collection` - open the collection/equipment page
- `/pals profile` - open the trainer card/settings
- `/pals starter` - show starter selection when eligible
- `/pals sync` - refresh authoritative state
- `/pals resetui` - reset only window position and scale
- `/pals help` - show command help

## Validation checklist

1. With the module disabled, verify its `HELLO|req|7|-|0` reply enters Practice immediately (or the handshake timeout does so when the module is absent). Also disable it through a live config reload and verify the next request's `ERR ... DISABLED` enters Practice and clears server-bound controls. Then verify each mapped Kalimdor and Eastern Kingdoms zone selects its own family, all 78 base opponents remain available through the fallback pool outside mapped zones, major statuses resolve, practice evolution is session-only, and `/reload` clears practice progress.
2. With the module enabled, verify a profile burst fills PET/MOVES/GEAR data and only the five starters appear in initial selection.
3. At levels 6/12 and across a multi-level gain, verify queued learn prompts chain in order, replacement persists, decline persists, and battles remain blocked until resolved.
4. Put multiple potion tiers/stacks in bags; verify every row shows base, received, and wasted values, restores the displayed capped amount, and consumes only the chosen entry. Repeat from an owned Pal's Collection panel outside battle, then visit an innkeeper and verify every Pal reaches full HP/MP.
5. Equip and replace each Charm/Guard/Relic candidate; verify cancel consumes nothing, success consumes one, relog restores the imprint, and the old item is never returned.
6. Exercise Burn, Poison, Paralysis, Sleep, Freeze, shields, misses, healing, drains, multi-hit/recoil, capture, forfeit, stale revision recovery, and 15-second Wild/Trainer/PvP deadlines.
7. Inspect Collection paging, expansion/zone labels, uncaptured desaturation, current four-move loadout, possible-evolution summaries, evolved passive/stat summary, all 224 portrait assets, sounds-disabled behavior, and the character-screen launcher.
8. Test both steps of all 68 three-stage families (level 28, then level 60), plus all ten single-evolution families. Verify the charge/flash/reveal sequence and portrait swap at each step, then relog and confirm the current form, gear, XP, active status, and chosen moves persist. Confirm a full move loadout presents each signature replacement only after the animation.
9. Build teams of one through five Pals, reorder them, relog, and swap repeatedly in wild, trainer, Practice, and PvP battles. Verify voluntary swaps consume the turn, forced faint replacements do not grant an extra enemy attack, and benched HP/MP/status/delayed-move state remains unchanged.
10. Sample common, uncommon, rare, and mythic assignments in representative zones and confirm server/Practice parity. Compare Basic through Ultimate damage/healing and presentation tiers, including sounds disabled.
11. During a Wild, Trainer, and PvP turn, teleport both within the same map and across maps. Verify battle controls freeze during loading, transient potion/gear/learn/evolution overlays close, the server interruption result is applied, and a new Wild encounter can start without `/reload`. Also reload during an active battle and verify HELLO reconstructs the authoritative battle instead of duplicating its entrance or leaving stale controls; confirm the four displayed player moves match the persisted loadout once the profile burst arrives.

See `PROTOCOL.md` for the exact PBAT1 v7 contract.
