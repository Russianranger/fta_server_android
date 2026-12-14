# Native 3.3.5a power-up pickups

This library creates visible floating GameObjects that living human players collect by walking into them.
The object grants a neutral self-cast buff, plays a separate pickup visual/sound, then disappears.
No item, click, original class spell, talent, invisible trigger creature, or retail AreaTrigger is required.

Authoring and delivery workspace: `G:\Codex_Workspace\PowerUps_20260930`.
ChromieCraft remains the authoritative maintained client.
The current brighter objects and player buff visuals are in `G:\Codex_Workspace\PowerUps_Enhancement_20260930`.
The current native donor geometry is in `G:\Codex_Workspace\PowerUps_NativeDonorRefinement_20260930`.

## Initial library

All defaults use a 2-yard horizontal radius measured from the player's center, with a 1.5-yard height tolerance.
Scripted spawns live for 60 seconds by default. Respawn is disabled unless the caller sets a nonzero delay.

| Name / command | GO entry / display | Buff | Pickup FX / visual | Effect | Duration | Respawn | Category | Theme |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Guardian Shield / guardian | 975000 | 975100 | 975200 | 25% less damage taken, all schools | 12 sec | Caller-configured | Defense | Physical / blue |
| Bulwark / bulwark | 975001 | 975101 | 975201 | 50% less damage taken, all schools | 6 sec | Caller-configured | Defense | Physical / blue |
| Holy Shield / holy-shield | 975002 | 975102 | 975202 | Absorbs 20% of maximum health at application | 15 sec | Caller-configured | Defense | Holy |
| Renew / renew | 975003 | 975103 | 975203 | Heals 3% of maximum health every 2 sec | 12 sec | Caller-configured | Healing | Holy |
| Berserker Blade / blade | 975004 | 975104 | 975204 | 25% more damage dealt, all schools | 10 sec | Caller-configured | Offense | Fire |
| Storm Orb / storm | 975005 | 975105 | 975205 | 20% melee/ranged/casting haste | 10 sec | Caller-configured | Offense | Storm |
| Life Orb / life | 975006 | 975106 / 975108 | 975206 | Injured: heal 30% maximum health; full: 30% more maximum health | Instant / 12 sec | Caller-configured | Healing | Nature |
| Windrunner / wind | 975007 | 975107 | 975207 | 40% movement speed | 8 sec | Caller-configured | Speed | Wind |

All persistent buffs have one stack. Refresh pickups reapply and restore the duration without increasing strength.
Holy Shield ignores a player who already has the custom shield, leaving the new object available for another player.
Life Orb heals an injured player for 30% of their current maximum health. At full health it instead grants
Life Surge (975108): 30% more maximum health for 12 seconds. Both outcomes consume the pickup and play its
visual and sound. Another full-health pickup refreshes Life Surge without stacking; an injured player with
Life Surge receives the instant heal without refreshing that buff. Bulwark replaces Guardian; Guardian cannot
downgrade an active Bulwark.
Other damage reductions and offensive buffs use normal native multiplicative combat rules.

Custom buffs use generic spell family 0, no class masks, no spell-family masks, no cooldown category, no resource cost,
no rank/level coefficient, zero spell/AP bonus coefficients, and suppressed caster/target proc dispatch.
Holy Shield calculates its absorb once in `aura_powerup_holy_shield`; it never casts Power Word: Shield or Weakened Soul.
Renew uses native `OBS_MOD_HEALTH`, so its base tick is maximum-health based. Life Orb uses native `HEAL_PCT` with zero
spell/AP coefficients. Standard healing received reductions and general healing modifiers still apply; these are
normal combat rules, not hidden priest/druid talent links. Life Surge uses native `MOD_INCREASE_HEALTH_PERCENT`
and preserves the player's health percentage when applied or removed. A full-health player remains full;
an injured player retains their health percentage when it expires, and removal cannot kill the player.
Pickup feedback has no additional gameplay effects.

## Files and IDs

Source:

- `PowerUpRules.h`: map-thread claim state and exact trigger geometry.
- `PowerUps.h`: definitions, spawn options, shared spawning/despawning API and encounter-owned GUID collection.
- `powerups.cpp`: shared GO AI, commands, Holy Shield aura script and startup validation.
- `custom_script_loader.cpp`: `AddSC_powerups()` declaration and registration.
- `src/server/game/AI/CoreAI/GameObjectAI.h`: optional scripted trap-target selection hook, default false.
- `src/server/game/Entities/GameObject/GameObject.cpp`: uses that hook before the original targeting branches.
- Pending migration: `data/sql/updates/pending_db_world/2026_09_30_04_powerups_zz_custom.sql`.

Exact allocations:

- `975000–975007`: `gameobject_template` entries and `GameObjectDisplayInfo` IDs.
- `975100–975107`: buff `Spell` IDs.
- `975108`: Life Surge, the full-health Life Orb reward.
- `975200–975207`: independent pickup `Spell` IDs and `SpellVisual` IDs.
- `975300–975307`: client `SpellVisualKit` IDs.
- `975400–975407`: player buff `SpellVisual` IDs.
- `975500–975507`: player buff `SpellVisualKit` IDs.
- Existing duration IDs 29 / 32 / 8 / 1 / 31 represent 12 / 6 / 15 / 10 / 8 seconds.
- No new item, skill, class spell, trainer, player-create, creature, sound-entry, or permanent world-spawn allocations.

Initial SQL changes 49 rows across `spell_dbc`, `gameobjectdisplayinfo_dbc`, `spellvisual_dbc`, `gameobject_template`,
`spell_script_names`, and `spell_bonus_data`. `SpellVisualKit` has no SQL mirror in this core; its DBC is supplied.
The scoped DELETE/INSERT migration is idempotent and touches only verified-new allocations. The repository's generic
SQL linter rejects all `gameobject_template` DELETE statements, including new custom allocations. That one exception
is recorded in `data_validation.json`; native temporary-table fixtures verify all columns and preserve unrelated rows.

## Object brightness and player effects

The brighter object revision preserves native lit body shading and lifts the body, trim and luminous inlays.
Six small white-centered stars per object orbit with the existing bone and twinkle in three staggered phases.
Their native global clock repeats every three seconds. Original geometry, UVs, normals, weights and movement
are preserved. All four animation states and existing model/display bounds remain unchanged. The new texture is
`World\PowerUps\Textures\Sparkle.blp`; install every revised M2 together with its matching SKIN.

The current equipment revision uses native Warcraft item geometry with matching native-era M2/SKIN pairs,
original material-to-texture assignments and authored UVs. Guardian and Bulwark use Ulduar shields; Holy Shield
uses the Argent Crusade shield; Renew uses a Ulduar off-hand relic; Berserker Blade uses a Ulduar two-handed
sword. Storm and Life use distinct blue/green magical off-hand relics; Windrunner uses a ranger bow. Its model
leans 32 degrees. The sword leans -24 degrees; Storm and Life lean +20 and -20 degrees; the book leans
back 18 degrees. Each pose rotates around its own center at the existing (0, 0, 1.5) spin pivot. The
original spin and vertical bob continue without adding an off-center orbit. Holy Shield remains unchanged.

Diffuse surfaces use their correct source UV set and textures under `World\PowerUps\Textures\NativeDonors\`.
Native reflection and layered shaders are not substituted for diffuse surfaces. The corrected shield imports
use the SKIN paired with the selected native M2, rather than a later client override's SKIN.

All models remain native MD20 version 264 with matched external SKIN files. All four GameObject animation
records, existing model/display bounds, rotation/bob tracks, ground rings, orbiting sparks and phased stars
retain their approved values. Geometry, UVs, normals and pulse values of the approved effects are checked
against the preceding models. The packed Blender file previews the actual native output; it is not a WoW
screenshot. This revision needs only client asset members in patch-ZB, with no SQL, DBC, core build or restart.

Life Orb collection accepts both injured and full-health players. The normal GM-mode exclusion remains: test
collection with `.gm off`. The Life Surge addition requires the matched worldserver build and spell 975108 in
the server SQL and maintained client/server Spell DBCs. Its existing player visual requires no new models.
The regression harness is `G:\Codex_Workspace\PowerUps_LifeCrashAudit_20260930\vitality\test_life.py`.
All eight live checks passed: maximum/current health growth, one-stack refresh, healthy and wounded expiry,
injured healing and GM exclusion using the test character's naturally computed maximum health. Test account,
character and objects were removed, and the initially stopped server state was restored. The caller's `AuraDurationMs` can override the
12-second default for scripted encounters, as with the other persistent power-up buffs.

Each buff uses a player visual. Persistent effects end with their aura; Life Orb's heal remains instant and
Life Surge uses the existing Renew healing glow for its duration.
These kits copy existing visual effects without donor character procedures, scaling, animations, sounds or shake.
The original pickup burst and sound remain separate from these effects.

| Pickup | Player appearance | Visual / kit | Donor spell |
| --- | --- | --- | --- |
| Guardian Shield | Blue protective aura | 975400 / 975500 | Aegis of Preservation 23780 |
| Bulwark | Protective shield | 975401 / 975501 | Burrower's Shell 29506 |
| Holy Shield | Golden absorb shield | 975402 / 975502 | Divine Aegis 47753 |
| Renew | Healing glow | 975403 / 975503 | Bloodfang 23580 |
| Berserker Blade | Red hand glow | 975404 / 975504 | Berserking 23505 |
| Storm Orb | Lightning orbs | 975405 / 975505 | Talisman of Binding 21991 |
| Life Orb | Brief healing impact | 975406 / 975506 | Gift of Life 23725 |
| Windrunner | Movement trail | 975407 / 975507 | Speed 23451 |

The follow-up migration is `data/sql/updates/pending_db_world/2026_09_30_05_powerup_player_visuals_zz_custom.sql`.
It updates only `SpellVisualID_1` for the eight buff rows and adds eight isolated `spellvisual_dbc` rows.
Matching `Spell`, `SpellVisual` and `SpellVisualKit` DBCs are required in each client and server deployment.
No C++ rebuild is needed; restart the server to refresh its DBC/SpellInfo data and WoW to load client changes.
Native packet tests verify awards and aura removal; the final appearance still needs a rendered WoW check.

## GM commands

```text
.powerup list
.powerup spawn guardian
.powerup spawn holy-shield 90
.powerup spawn storm 120 15 2.5
.powerup spawn life 0 30
.powerup debug
.powerup clear
```

Syntax: `.powerup spawn <name> [lifetimeSeconds=60] [respawnSeconds=0] [radiusYards=2]`.
Aliases: `shield`, `haste`, and `speed`. Lifetime 0 means until explicitly cleared or the logical owner disappears.
Each spawn is placed on the floor 4 yards in front of the GM. Invalid terrain, flying, swimming, and transport placement
are rejected. Lifetime/respawn are capped at one hour. A radius of 0 selects the definition's default; valid overrides
are above 0 through 10 yards. Run `.gm off` to collect; command permissions remain available to a GM account.

`clear` removes only the caller's pickups within 200 yards. `debug` lists nearby state, buff and radius and displays
a private 10-second radius ring using the existing telegraph library. This optional debug ring is the only helper
creature in this system. It has no role in normal collection. State values: Waiting 0, Available 1, Claimed 2,
CoolingDown 3, Expired 4.

## Shared C++ API

```cpp
#include "PowerUps.h"

PowerUps::SpawnOptions options;
options.LifetimeMs = 45000;
options.RespawnMs = 0;
options.TriggerRadius = 2.25f;
options.AllowMounted = true;
ObjectGuid pickup = PowerUps::SpawnPowerUp(*me, floorPosition,
    PowerUps::Type::GuardianShield, options);
```

Pass a ground-level `Position`, never the floating model's center. The native model itself provides the 1.5-yard hover.
The owner overload inherits the owner's phase and stores its GUID for cleanup; it does not set the native GO spell
owner. Buffs remain self-cast by the recipient. They do not credit damage/healing to the encounter boss or GM.
Owner death, despawn, logout, or leaving the map removes its pickups within 500 ms. Empty GUIDs represent map-owned
objects. Check the returned GUID: invalid data/options/placement or unsupported modes return an empty GUID.

Options also support: duration override, phase mask, minimum/maximum level, class mask, faction team, an incomplete
quest requirement, mounted-player eligibility, GM eligibility, and height tolerance. Defaults allow combat, stealth,
invisibility, and mounted players; exclude dead, charmed/mind-controlled, spectator, flying and transport riders.
Party/Raid/Personal collection modes are reserved and explicitly rejected. Only SinglePlayer is implemented.

### Encounter example

Keep a `PowerUps::Collection` in the encounter AI. This is a complete integration pattern using an existing boss's
positions and event schedule; it does not create a new boss entry or attach pickups to an existing encounter.

```cpp
PowerUps::Collection _powerUps;

void Reset() override
{
    _powerUps.Clear(*me);
    _Reset();
}

void SpawnShieldBeforeBurst(Position const& safeFloor)
{
    PowerUps::SpawnOptions options;
    options.LifetimeMs = 20000;
    _powerUps.Spawn(*me, safeFloor, PowerUps::Type::GuardianShield, options);
}

void JustDied(Unit* /*killer*/) override
{
    _powerUps.Clear(*me);
    _JustDied();
}
```

Call `Clear` from the existing evade/reset/death hooks. Do not retain a `Player*`, `GameObject*`, or cross-map collection.
Use `Prune` when keeping a long-lived encounter collection; `Spawn` already prunes expired/deleted GUIDs.
All operations must run on the owning map thread, as normal encounter AI updates do.

### World event example

```cpp
PowerUps::SpawnOptions options;
options.PhaseMask = eventPhase;
options.LifetimeMs = 180000;
options.RespawnMs = 30000;
options.QuestId = requiredIncompleteQuest;
ObjectGuid orb = PowerUps::SpawnPowerUp(*eventMap, groundPosition,
    PowerUps::Type::LifeOrb, options);

// At the event's cancellation/end, while running on this map's update thread:
PowerUps::DespawnPowerUp(*eventMap, orb);
```

Map-owned spawns deliberately have no unit owner and require a finite lifetime or explicit cancellation.
Do not call map mutations directly from an arbitrary global WorldScript callback or a worker thread; dispatch through
the event's existing map update context. No permanent placement rows are shipped. Native database-placed versions
use the same GO AI and persist until collection, with no scripted respawn options; use the API for managed respawns.

## Collection and lifecycle

The engine's native trap update selects a candidate. This NPCBot core normally falls back from players to NPCBot
creatures for environmental traps. The new optional AI hook supplies only eligible `Player` candidates and returns
true even when none exist, so normal pickups never enter the bot fallback. Ordinary hunter/environmental traps retain
their original behavior because the default hook returns false.

The shared AI scans the local grid/cell player list at most every 100 ms per pickup. It checks phase, floor height,
line of sight and eligibility before selecting a player. Pets, guardians and NPCBots are creatures, so the
`PlayerSearcher` never visits them. This avoids making an ineligible nearby player block another eligible player.
Each GO runs on its map thread and marks itself Claimed before casting; competing arrivals cannot duplicate awards.
A failed cast leaves the object available. Successful collection sends the native GO despawn animation and hides it.

State flow: Waiting (600-ms arm) → Available → Claimed → deletion, or CoolingDown → Waiting → Available.
Respawn reuses the same native GO and display, then arms again. A stationary player inside the radius can collect
again after respawn. Absolute lifetime continues while hidden and takes precedence over a later respawn.
Deletion uses the native map remove queue. There are no retained player pointers and no background collection threads.

The pickup's trigger center is its ground-level GO position. Horizontal geometry uses player centers and does not
inflate radius by combat reach/model size. The height/LOS guards reject other floors and walls. The 100-ms scan is a
discrete check, not swept-volume collision; unusually fast crossings shorter than one scan can be missed. Standard
running through a 2-yard radius is much longer than a scan. Teleports outside the radius do not collect along the path.

## Models, textures, UVs and sounds

Eight original models are under `World\PowerUps\`:
`GuardianShield`, `Bulwark`, `HolyShield`, `Renew`, `BerserkerBlade`, `StormOrb`, `LifeOrb`, `Windrunner`.
Each has an `.m2` and external `00.skin`. Three shared BLP2/DXT5 textures, including full mip chains, are under
`World\PowerUps\Textures\`: `Solid.blp`, `Halo.blp`, `RuneFlow.blp`.

The bodies use actual beveled/extruded geometry and lit opaque material so their depth survives normal world lighting
and the launcher's required specular-off setting. Transparent additive accents use material flags `0x13`: unlit,
two-sided, no depth writes, with depth testing retained. This prevents the telegraph missing-interior failure from
being repeated. Glows do not replace the solid model. UVs are newly authored for these meshes, not copied from an
unrelated spell model. Halo borders are fully transparent, preventing square spark cards.

Root bone 0 keeps the rune fixed. Bone 1 rotates the body/orbiting motes over 6000 ms and bobs ±0.12 yard over
3200 ms. Accent opacity pulses subtly over 3000 ms. All use native global-sequence clocks and remain animated after
long uptime. Bone rotations use the native compressed unsigned-16 quaternion format; UV transforms use float tracks.
Native GameObject animation sequences are Spawn 145, Stand 0, Opened 147 and Despawn 153, with no creature animation
lookup table. Constant color/opacity tracks cover all four sequence indices; animated global tracks have one entry.
Model and SKIN data blocks use Blizzard's 16-byte alignment. The native-format audit checks every range, parent,
bone palette, triangle, texture/material reference and animation alias before deployment.
The models contain no collision mesh or dynamic lights. Their geometry is approximately 672–1412 triangles each;
30 objects are at most about 42,360 model triangles, plus native pickup bursts when collected. Real client FPS has
not been measured. The small ground rune is planar and cannot conform to arbitrary terrain; choose a sensible floor.

Editable Blender source and an actual-native-model gallery are in the authoring workspace. The gallery is an offline
Blender rendering of imported native binaries, not a WoW screenshot. Native diffuse/glow appearance must be reviewed
in the maintained client. WarcraftXL is not required for this native-format pickup implementation.

| Pickup | Visual kit | Native sound ID | Sound reference |
| --- | --- | --- | --- |
| Guardian Shield | 975300 | 39 | Sound\Spells\DivineShield.wav |
| Bulwark | 975301 | 2562 | Sound\Spells\Cast\HolyCast.wav |
| Holy Shield | 975302 | 39 | Sound\Spells\DivineShield.wav |
| Renew | 975303 | 3155 | Sound\Spells\Renew.wav |
| Berserker Blade | 975304 | 10030 | Sound\Spells\bloodlust_player_cast_head.wav |
| Storm Orb | 975305 | 33 | Sound\Spells\LightningShieldImpact.wav |
| Life Orb | 975306 | 3229 | Sound\Spells\Rejuvenation.wav |
| Windrunner | 975307 | 3339 | Sound\Spells\BullRush.wav |

Audio is brief pickup feedback. Referencing Bloodlust's audio does not cast Bloodlust or give its cooldown/debuff.
SpellVisual uses only an ImpactKit; there is no looping StateKit sound. No new sound files are necessary.

## Install and extend

1. Compile the matched core changes, including loader registration and the optional trap-target hook.
2. Import the pending SQL into the world database; install its `_zz_custom.sql` file in each deployment's
   `Data\data\sql\updates\db_world` path.
3. Merge the new rows into current `Spell`, `GameObjectDisplayInfo`, `SpellVisual`, and `SpellVisualKit` DBCs.
   Preserve each deployment's existing rows/string block. Supplied full DBC variants are specific to the recorded
   deployment baselines; do not overwrite a subsequently changed client with an old full table.
4. Install server DBCs in `Data\dbc`; client DBC members in `Data\Patch-I.mpq` under `DBFilesClient\`.
5. Merge all 28 current model/SKIN/BLP members into client `Data\patch-ZB.mpq`, retaining archive-relative paths.
6. Restart worldserver and WoW. Expect `Power-ups initialized: 8/8 native trap pickups` in Server.log.
7. Use `.powerup list` and `.powerup spawn guardian`; turn GM mode off and walk into it. Review animation, brightness,
   audio, terrain placement and FPS before using the library in a live encounter.

Deployment roots: ChromieCraft, `G:\From_The_Ashes_Client`, `G:\From_The_Ashes_Client_Updates`,
`F:\Desktop\Dinklepack`, `G:\From_The_Ashes_Repack`, `G:\From_The_Ashes_Repack_Updates`.
Only deployable files belong in those roots; guides, receipts, staging and packages stay in the external workspace.
No new backup directories or full client archive copies are made.

To add another power-up: choose unused IDs, add a Type and Definition, increase LIBRARY_SIZE, create a native display
and independent buff/FX rows, and use `go_powerup_pickup` in its template. Set trap type 6, diameter 4, spellId 0,
charges 0, no stealth/invisibility, and an empty AIName. The shared AI applies the buff, so a native template spell
would duplicate the effect. Give the new buff generic family 0 and audit any intended mechanics in its AuraScript.
Configure category/theme/stacking/default radius centrally. Create a distinct readable silhouette; keep hover around
1.5 yards, native global clocks, correctly oriented faces, proper bone palettes and geometry bounds. A spell donor
is usable only after checking its animation, UV atlas, material/depth flags and required textures; merely assigning a
spell M2 to GameObjectDisplayInfo is insufficient. Validate actual native binaries and preserve unrelated MPQ members.

## Verification

Build, native packet tests, deployment readbacks, model/animation checks and test limitations are recorded in the
external workspace. See `build_receipt.json`, `data_validation.json`, `deployment_receipt.json`, `live_validation.json`
and `runtime_validation.json` for the final verified state. Temporary test accounts/characters must be removed.
Native packet tests prove server behavior; they do not prove visual appearance, audio playback, encounter balance,
NPCBot pathing around a real encounter, or client FPS. Use a fresh client for final visual acceptance.

The coordinated RelWithDebInfo build and live native sessions passed all eight pickup types, exact-center radius,
self-cast auras/feedback, shield priority, refresh/ignore policies, lifetime, timed respawn, two-player single claims,
GM exclusion, mounted/stealthed collection, radius overrides, overlapping distinct buffs and owner-only clearing.
An additional native stress pass spawned 30 simultaneous objects, cleared them, then spawned and collected 30:
30 feedback bursts and 30 despawns, with Guardian retained at one stack. Every disposable account/character was removed.
This measures server mechanics, not client rendering or FPS. See `native_stress_validation.json` for that distinction.
`merge_powerup_dbc.py` plus `dbc_definitions.json` provide a portable additive merge for future changed DBC baselines;
use a separate staged output. Conflicting allocated IDs require explicit `--replace-owned`; other rows stay byte-exact.

### Reported client freeze and compatibility repair

The first rendered client test of `.gobject add 975005` froze WoW. The repaired native payload preserves the visible
geometry/UVs/glow and adds the complete GameObject sequence contract, four-state constant tracks and native alignment.
It also corrects the rotation from two turns to one turn per six seconds. The original payload is not approved for use.
`native_compatibility_validation.json` records the repaired binary checks; `compatibility_deployment_receipt.json`
records exact MPQ readbacks in all three maintained clients. Rendered acceptance remains pending until a fresh WoW
session actually spawns and collects the repaired objects without freezing. Do not equate offline parsing or Blender
rendering with this proof.

The installed warcraft-rs validator fails an incomplete read on unchanged Blizzard native pickup donors as well as
models using native color/texture tracks. Its parser uses older generic animation blocks for some structures. That
limitation was reproduced on byte-exact `PVP_Rune_Restoration` and `PVP_Rune_Berserker` from `common-2.MPQ`;
those CLI failures alone do not establish that a WoW model is corrupt.

For the next client test, use `.powerup spawn storm 20` while GM mode is on, inspect it, then run `.gm off` and collect.
Temporary command spawns have a bounded lifetime and owner cleanup. Test the other seven models, continuous motion,
pickup audio, multiple nearby objects and normal hunter/environmental traps. `.gobject add` creates a persistent
placement, so use that command only when a saved world placement is intended.
