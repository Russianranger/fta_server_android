# Dark Portal Vanguard and raid achievements

Riftwarden Vaelira now offers two separate Battle for the Dark Portal raids. The menu and confirmation identify
the level, combatant limit, reward tier, and unassisted title. NPCBots count toward the limit.

| Raid | Map | Level | Combatants | Rewards |
| --- | --- | --- | --- | --- |
| Dark Portal Vanguard | 902 | 60+ | 10 | Item-level 95 rares |
| Existing Dark Portal siege | 901 | 70+ | 25 | Existing item-level 115-125 epics |

The new map has independent instance saves and lockouts. It reuses the battlefield geometry with private area IDs,
map files, navigation files, lighting records, minimap aliases, and recovery routes. The existing map's tuning,
loot, medical-supply ledger, and V2-V6 saves remain compatible.

## Encounters and rewards

- The three assaults use waves of 6, 8, and 10 enemies instead of 12, 15, and 18.
- Twelve garrison troops and six stair defenders protect the new battle. Six ambient camp NPCs remain.
  The follow-up Vanguard repair raises all level-60 NPC template health by 20%, keeps separate neutral
  `DarkPortalVanguard` MCR settings, and adds a three-second work cast to tear down command banners.
- Level 63 commanders have approximately 450,000, 600,000, and 750,000 health before optional rate overrides.
  Level 60 combat adds have 10,000-18,000 health. Creature health and melee tuning live in SQL templates.
- Private Spell.dbc records 902300-902314 contain reduced spell damage/healing, including Rain of Fire's triggered
  burn. No spell_dbc mirrors are inserted. Vanguard medical supplies 902401 heal 3,000 health on up to three
  wounded defenders, retaining the five-use expedition ledger and three-minute cooldown.
- Forty-nine permanent rewards: four complete eight-piece armor sets, eleven weapons/shields, and six accessories.
  Every permanent reward is rare, item level 95, requires level 60, binds on pickup, and is disenchantable at
  Enchanting 225 using the database's native item-level 91-97 rare disenchant table (ID 50).
- Each commander drops one armor piece and one weapon/accessory through separate equal-chance loot groups.
  Armor stats are allocated by slot and role. Weapon DPS and accessory budgets use existing database blues near
  item level 95. No inherited sockets, PvP resilience, random suffixes, or unrelated item procs are added.

| Collection | Role | Item IDs | Cataclysm appearance donors |
| --- | --- | --- | --- |
| Riftbinder | Cloth caster/healer | 902100-902107 | Fireweave, 70052-70059 |
| Ashtrail | Leather agility | 902108-902115 | 70020-70027 |
| Gatewatch | Mail agility | 902116-902123 | 70036-70043 |
| Firststand | Plate tank | 902124-902131 | 70004-70011 |
| Weapons/shields | Physical, caster, healer, tank | 902140-902150 | See Loot_Design.json |
| Accessories | Neck, ring, cloak | 902160-902165 | Existing database references |

## Artwork

All eight armor slots in each collection were repainted together on the native UV layout, including male/female
body layers, every installed racial helmet variant, and both shoulders. Weapons, shields, and both cloaks were
also repainted. The model geometry, UV coordinates, skin indices, and existing fit transforms are unchanged.

Armor, shields, and cloaks are at most 512 pixels per side; weapons are at most 1024. All 78 new BLP2 textures use
native PalA8 with full mip chains. Their alpha planes exactly retain the native alpha for each matching mip;
new larger levels use nearest-neighbor alpha enlargement. Generated-image alpha is never substituted.
All 143 cloned model/skin pairs preserve geometry and UV bytes. Only private texture paths are rebound where needed.
Existing particle/ribbon definitions and their texture dependencies remain intact.

The native mesh review contains complete male/female sets, cloak back views, and all weapons. This is an offline
UV/attachment review, not a claim that every race, animation, or live encounter has been tested in WoW.

## Achievements and titles

| ID | Achievement | Requirement/reward |
| --- | --- | --- |
| 60100 | Well of Eternity | Defeat Peroth'arn, Azshara, and Mannoroth |
| 60101 | Battle for the Dark Portal (10 player) | Defeat all three level 60 commanders |
| 60102 | Battle for the Dark Portal (25 player) | Defeat all three level 70 commanders |
| 60103 | Our Own Strength (10 player) | No reserve adventurers; title **the Portal Warden** |
| 60104 | Our Own Strength (25 player) | No reserve adventurers; title **the Legionbreaker** |

Calling either Seradus or Kargan permanently marks that expedition assisted, including after a restart/reload.
Hard-mode credit is awarded on a genuine final kill to nearby eligible players. Loading an already completed save
does not retroactively grant it. Azshara's scripted surrender now contributes the normal creature-kill criterion.

## Deployment and loose share

Maintained servers: `F:\Desktop\Dinklepack`, `G:\From_The_Ashes_Repack`, `G:\From_The_Ashes_Repack_Updates`.
Maintained clients: `G:\WoW Stuff\ChromieCraft_3.3.5a`, `G:\From_The_Ashes_Client`, `G:\From_The_Ashes_Client_Updates`.

The share is an update for an already matching custom server/client, including WarcraftXL and the existing raid
assets. It is not a clean stock-client installation. Stop the server and close WoW before installing.

1. `Server` contains the compiled worldserver, data files, and the exact pending world SQL update. Copy its normal
   deployment files into the server folder. Apply the one configuration line in `Server/Configuration.txt`.
2. Apply `rev_20261010150000_dark_portal_60_zz_custom.sql` to the world database, or let the pending updater apply it.
   It only owns the new private records and the two new title rewards. It creates no spell_dbc rows.
3. `Client/MPQ_Source/Patch-I` contains member paths to merge into the existing `Data/Patch-I.mpq`.
   `Client/MPQ_Source/patch-ZB` contains member paths to merge into the existing `Data/patch-ZB.mpq`.
   These are loose archive members, not ready-to-drop replacement MPQs. On a divergent recipient's installation,
   merge the owned rows from `Final_DBC_Rows.json` instead of replacing newer unrelated DBC records.
4. `Source/AzerothCore` contains the implementation and pending SQL. Rebuild if that server has other native changes.
5. Fully restart the server and client. Use `Armor_Weapon_Review.html` to inspect the artwork offline.

No full MPQ backups are generated. Deployment checks preserve every unrelated archive block, verify effective
member precedence and all copied hashes, and specifically retain the current CreatureDisplayInfo.dbc.

## Validation and remaining gameplay checks

Automated checks cover two isolated SQL passes, untouched unrelated records, native save compatibility, entry
translation, complete loot collections, rarity/BoP/disenchant flags, DBC contracts, exact alpha, and terrain hashes.
Release build and installed startup evidence are saved outside deployment roots with the delivery receipts.

In-game acceptance still needs a level 60 run: check entry with ten combatants and rejection with eleven, all three
assaults, a wipe/reload, medical supplies, loot/disenchanting, and both assisted/unassisted outcomes. Also verify
the existing 25-player raid and WoE achievement credit. Inspect equipment while moving on the races you play;
numerical balance and static previews alone cannot prove the final combat difficulty or every animated fit.
