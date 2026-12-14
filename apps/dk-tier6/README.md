# Death Knight Tier 6 and Veyra Dawnforged

Built and deployed October 9, 2026 across all three clients and three server/repack folders.
**Client, database, executable and startup checks passed. In-game appearance and player/NPCBot combat still
need verification.**

The working artifacts and findings are in:
`G:\WoW Stuff\Tools-master\DK_Tier6_Gravebound_20261009`.

## Sets and acquisition

| Spec | Set | Item entries / display IDs | ItemSet |
| --- | --- | --- | --- |
| Blood | Crimson Revenant Dreadplate | 931400–931407 | 9330 |
| Frost | Hoarfrost Reaper Dreadplate | 931408–931415 | 9331 |
| Unholy | Viridian Harbinger Dreadplate | 931416–931423 | 9332 |

Each set contains helm, shoulders, chest, gloves, legs, bracers, belt and boots, in that ID order.
They require level 70 and the Death Knight class, are epic and bind on pickup, and use live database Onslaught
stat budgets: item level 146 for the original five slots, 154 for the three Sunwell slots.
Blood converts shield-only stats to useful Strength/expertise. Frost emphasizes hit, expertise and haste;
Unholy emphasizes haste. Existing armor, socket budgets and appropriate donor stats are retained.
`Database/Item_Plan.json` records every original and resulting stat individually.

All eight pieces count toward their spec's 2/4-piece bonuses. They use the existing Forgotten Vanquisher tokens:

| Slot | Token | Existing extended cost | Original vendor |
| --- | --- | --- | --- |
| Helm | 31096 | 1521 | Tydormu 23381 |
| Shoulders | 31102 | 1524 | Tydormu 23381 |
| Chest | 31090 | 1522 | Tydormu 23381 |
| Gloves | 31093 | 1520 | Tydormu 23381 |
| Legs | 31099 | 1523 | Tydormu 23381 |
| Bracers | 34852 | 2321 | Theremis 25976 |
| Belt | 34855 | 2325 | Theremis 25976 |
| Boots | 34858 | 2327 | Theremis 25976 |

Each cost consumes one corresponding token. The migration adds the DK class bit to these tokens while retaining
every existing class. It does not change token drops or prices. Veyra also stocks all 24 DK pieces at those costs.
AtlasLoot gains three eight-piece pages, shared-token references, vendor information and searchable uncached names.
Existing T4/T5 pages and search data are retained. The already crowded free catalog is not extended.

## Bonuses

| Spec | 2 pieces | 4 pieces |
| --- | --- | --- |
| Blood | **Crimson Court:** successful main-hand Death Strike heals the wearer and two most injured group allies within 15 yards for 4% of the wearer's maximum health; 6-second cooldown. | **Deathless Reign:** absorb a lethal hit, heal 35% maximum health, then take 20% less damage for 6 seconds; 90-second cooldown. |
| Frost | **Rimeblade Rhythm:** alternate successful main-hand Obliterate and Frost Strike within 8 seconds to gain 12% Strength for 8 seconds. | **Whiteout:** a main-hand Obliterate critical creates an 8-second blizzard around the wearer, dealing 30% AP Frost damage every 2 seconds to up to five enemies within 8 yards; 15-second cooldown. |
| Unholy | **Grave Rot:** successful physical main-hand Scourge Strike applies a separate disease dealing 10% AP Shadow damage every 2 seconds for 8 seconds. | **Contagion Crown:** Death Coil consumes the wearer's Grave Rot, deals its remaining damage immediately, and infects up to four other enemies within 8 yards; 4-second cooldown. |

Spell IDs are 970350–970366. Eight spell-script bindings, five proc rows and five zero-coefficient payload rows
accompany the C++ implementation. No server-only `spell_dbc` override replaces the client Spell rows.
The mechanisms differ from existing DK T4/T5: no copied bone-charge, Frost Strike charge or Death Coil echo bonuses.

The scripts accept both player DKs and DK NPCBots. They use the existing NPCBot item-set application path, AP/stat
calculation and cooldown API. Group healing recognizes bot owners. Hand and caster checks prevent offhand duplication
and other casters' diseases from being consumed. Temporary buffs clear on death/evade or set removal; Deathless Repose
and its cooldown survive gear swapping/death. Existing bot rotations already use the triggering DK abilities.
The complete worldserver build with NPCBots passed. Actual combat is still required to prove these paths end to end.

## Female Eredar vendor

**Veyra Dawnforged**, entry and spawn GUID **931490**, is placed three yards to Halduron's left outside Sunwell.
Map 530, position approximately **12559.091, -6780.327, 15.0185**, orientation 0.0698132.
She uses Halduron's existing phase mask 524288 and spawn mask 1. A World Inspector collision query located the
walkable facade floor below her spawn; that is geometry evidence, not an in-game placement test.

She uses `mod_dress_npc_outfit`: race 26, female, skin 10, native Eredar display 960261, no helmet/shirt/cloak/tabard.
The outfit contains actual item **display IDs**, not item entries:

| Slot | Appearance item | Display |
| --- | --- | --- |
| Shoulders | Onslaught Shoulderblades 30979 | 45661 |
| Chest | Onslaught Breastplate 30975 | 45658 |
| Gloves | Onslaught Gauntlets 30969 | 45659 |
| Legs | Onslaught Greaves 30977 | 45660 |
| Belt | Girdle of Stability 32333 | 45299 |
| Boots | Dreadboots of the Legion 32345 | 45287 |
| Bracers | Eternium Shell Bracers 32232 | 45289 |

The Black Temple offpieces share `Plate_RaidWarrior_F_01Black` with Onslaught. The later Sunwell items named
Onslaught use different red/silver textures, so they were unsuitable for the requested matching NPC appearance.
This changes only the NPC outfit; DK stat donors and vendor merchandise are unaffected.

Halduron's current stock contains 164 rows, beyond the core's 150-item limit. The migration moves exactly his last
14 offers in the core's order (`slot, item, ExtendedCost`): item IDs **34562–34575**, retaining prices, stock settings
and verification fields. Halduron retains 150; Veyra has 38 (14 moved + 24 DK).
`Database/Vendor_Plan.json` lists all moved names and exact rows. No stock is silently discarded.

**Preview correction:** old ItemDisplayInfo rows can have generic Plate_A textures in body regions that the
equipment slot never uses. Compositing all eight fields let glove/bracer placeholders overwrite Onslaught's chest,
legs and boots. The vendor renderer now applies slot-specific regions. The final preview is
`NPC_Preview/Veyra_Review.png`; the matching interactive view is under `NPC_Preview/Viewer`.

## Models, artwork and transparency

All new model geometry comes from **non-mythic `plate_raiddeathknight_s_01`**. Native UV coordinates, vertex positions,
weights, normals, SKIN topology and materials remain exact. Artwork is painted into the existing UV layout.
The private copies receive spec-specific body, armor, icon, reflection and scrolling-glow textures:
Blood crimson/bronze; Frost silver/cyan; Unholy green/gold.

The non-mythic native helm references a shared texture whose filename contains `raiddeathknightmythic_s_01_blue`.
The non-mythic shoulder/buckle also reference a Demon Hunter scroll texture with `mythic` in its filename.
These are shared texture dependencies, **not mythic model donors**. All are copied to private DKT6 texture names.
The native family has **zero particle emitters and zero ribbons**. Its visible glows use material/UV animation;
their texture RGB is recolored with the armor. No nonexistent emitters were invented.

There are **207 private M2s, 207 matching SKINs and 90 BLPs: 504 assets, about 29.1 MiB**.
Decoded alpha is byte-exact to the source for **all 753 texture mip levels**, not just the top mip. Native dimensions
are retained. Output BLP2 uses full 8-bit alpha. Shared reflection/scroll aliases were independently byte-compared.

Some original models have an overlapped static sequence/lookup controller. Private copies receive a valid Stand
controller only after all tracks are proven static. Some native head texture slots have empty hardcoded filenames;
those private bindings are completed from the identical same-family layout. Existing native files are not rewritten.

Native race fits are retained, including the installed Gnome/Goblin fits. Broken has explicit Draenei-derived helm
aliases and private helmet-visibility masks hiding its facial tendrils under the closed faceplate. No WXL helm height
offsets or overrides are added. Existing WXL behavior excludes Broken/Tuskarr collection attachments; previews obey
that restriction and use their body glove geosets/textures. Existing Tuskarr helm/boot hiding remains unchanged.
Only native glove collection geometry exists in this family; a misleading native boot collection placeholder is
removed from the new boot displays. No shared collection loader or race eligibility is changed.

`Previews/Race_3D_Preview_Standalone.html` contains twelve native-model scenes: three specs, male/female Blood Elf
and Broken. Reflections are an offline approximation; these are not screenshots from a restarted WoW client.

## Validation and deployment

- `verify_assets.py`: exact native model/SKIN provenance, complete texture dependencies, 753 alpha mip comparisons,
  all private asset hashes, native race variants, shared aliases, zero emitter/ribbon counts.
- `verify_database.py`: actual SQL executed against connection-local shadow tables; repeat application is identical;
  13 deliberate collisions are rejected without modifying data. Live targeted rows remain unchanged.
- `verify_references.py`: all eight token costs, set thresholds, spell durations/auras/bindings and Onslaught outfit family.
- `atlasloot.py`: actual Lua 5.1 registration, uncached search, all 24 items, preservation of native and T4/T5 data,
  page limits and idempotent reload.
- `prepare_delivery.py`: independent additive merges for five DBCs across three clients and three server folders;
  all existing raw records and the original string blocks remain exact. CreatureDisplayInfo is recorded as protected.
- `lint_owned.py`: unmodified repository checks restricted to owned files. All C++ checks pass. SQL reports two
  intentional template DELETE warnings for strictly guarded private IDs, and false positives treating `ABS`/`COUNT`
  as unquoted column names. Other SQL checks pass. The actual guarded statements pass MySQL replay/collision tests.

The user explicitly authorized building and deployment. The shared worldserver configure/build passed with
`dk_tier6_sets.cpp`, its loader registration and the other chat's Shaman changes. A before/after manifest covered
2,952 source/header/CMake files, including ignored custom scripts and module files outside `src` directories.
The final executable SHA256 is `647809318bfbfde2a42b55e4db1cc389a2a1dbab59f4c0de5bc087385eb4d84a`.
`Delivery/Build/Receipt.json` records the exact binary, PDB and build-input manifest.

Deployment targets are the active ChromieCraft client, `G:\From_The_Ashes_Client`, client updates, the F: Dinklepack
server, and the two G: repack folders. Merge the five DBCs into each target's current state; add only the 504 manifest
assets to ZB and append the two AtlasLoot overlays to their current TOCs. Copy the pending SQL and owned source files
to relevant source/update mirrors. Never copy an older whole Patch-I or ZB over a target. No full MPQ backup is needed.

The client publication was checked across all six MPQs: 504 private assets and five DBCs per client. All 928,305
unrelated compressed blocks and their hash mappings remained exact. CreatureDisplayInfo remained byte-exact in
all three clients and server DBC folders. No full MPQ backups were created. The active client's small generated
`itemcache.wdb` was cleared to refresh the changed Vanquisher class eligibility; other client state was retained.

The live database transaction was checked before commit and read back afterward. All 24 items, eight token class
updates, 62 vendor offers, Veyra's spawn/outfit and script/proc rows match the prepared payload. Unrelated selected
rows and existing native vendor stock were preserved. Source mirrors merge only the two new loader lines.
Pending SQL is mirrored under `Data/data/sql/updates/pending_db_world`, matching the live updater configuration.

`Delivery/Client_Deployment.json`, `Server_Data.json`, `Database_Activation.json` and `Source_Mirrors.json` are
installation receipts. `Delivery/Plan.json` remains a preparation record. Respect the shared build, archive,
DBC, server-publish and changelog leases for subsequent releases. Fresh DBC merges preserve the other chat's work.

The shared EXE/PDB are hash-identical in the F: Dinklepack and both G: repack folders. The combined DK/Shaman runtime
started as PID 28156 from `F:\Desktop\Dinklepack\worldserver.exe` with its existing configuration and reached readiness
on port 8085. Its startup validated 3,741 scripts; `Errors.log` was empty. The original authserver PID 19296 remained
running. The updater registered the DK migration as PENDING with matching SHA1
`6f5f7b430df876a8f5b5d6eee47c1cce121fe665`. `Delivery/Startup.json`, `Server_Binary.json`, `Updater_Readback.json`
and `Final_Readback.json` retain the runtime and final installation evidence. Subsequent Shaman DBC changes preserve
all owned DK rows and private assets.

In a fresh client session, verify Veyra's appearance/position and all 38 exchanges, Halduron's
150 offers, Tydormu/Theremis prices, each set's 2/4 thresholds, Deathless cooldown/unequip behavior, Frost hand filtering,
Unholy disease ownership and damage, and equip/cast behavior on both players and NPCBots. No in-game proof is claimed.

## Reproduction

Scripts run with the bundled Python runtime. Native I/O, BLP and mesh helpers live in the existing Tools-master
SpellVisualAuthoring and DK T4/T5 tooling; retain those referenced dependencies. Regeneration order before first install:
`audit.py`, `prepare_art.py`, `build_art.py`, `build_models.py`, `build_data.py`, `preview.py --render`,
`vendor_preview.py`, `verify_assets.py`, `verify_database.py`, `verify_references.py`, `atlasloot.py`,
`lint_owned.py`, `prepare_delivery.py`.

Publication tools are `build_server.py`, `deploy_clients.py`, `deploy_server.py`, `start_server.py` and
`verify_release.py`. Server data, binary and source-only publication are separate modes so coordinated tasks can
activate their data before one shared startup. Final verification compares owned DBC rows semantically, allowing
later unrelated additive deployments while still checking private assets and source mirrors exactly.

The authored artwork and retained native sources are already present; do not regenerate them merely to deploy.
After installation, `build_data.py` deliberately rejects occupied IDs. Future revisions need an ownership-aware
update against the installed receipt, not an unchecked regeneration of an initial-release baseline.
Always deploy the explicit asset manifest, never every file found under `Visuals/Loose`.
