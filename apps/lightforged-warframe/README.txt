LIGHTFORGED WARFRAME - AZEROTHCORE 3.3.5a + WARCRAFTXL

Access: .learn 250436, then cast Lightforged Warframe from your spellbook.
Use the native vehicle action bar: Judgment Blast, Purifying Flame, Crusader Leap,
and Vindication, the original circular Holy shield.
Use the normal vehicle exit button to leave. Only the summoner can pilot it.
Free flight is disabled by default. Ground movement, jumping and Crusader Leap remain available.

Defaults and configuration
  45-second summon, 10-minute summon cooldown, unrestricted zones.
  20,000 base health plus 10 per point of pilot Stamina, sampled on summon.
  Ground speed 1.5 and flight speed 2.0 when enabled.
  Copy Server/configs/lightforged_warframe.conf.dist settings into worldserver.conf.
  DurationMs=0 makes the vehicle permanent until exit, death, logout or teleport.
  CooldownSeconds=0 removes the summon cooldown. FreeFlight=1 enables optional free flight.
  AllowedZones is a comma-separated allow-list; empty allows every zone.
  Reload config to change future summons. Disabling the feature or excluding a
  pilot's zone also dismisses existing Warframes. Other settings apply on summon.

Original Legion reference
  Local complete client D:/LegionClient, build 7.3.5.26972.
  Creature 126143, display 75584, model FDID 1582829.
  Judgment Blast: 250433, 1.5s cooldown, moving 60yd projectile, 6yd collision,
    5,000,000 Holy damage (250889), each enemy once per projectile.
  Purifying Flame: 251699, 6s cooldown, 1.5s channel, 5 ticks at 300ms,
    60-degree frontal cone, 14yd, 1,462,500-1,537,500 Holy/Fire damage (251700).
  Crusader Leap: 250434, 10s cooldown, ground target at 10-60yd,
    5,000,000 Holy landing damage within 15yd (251691), knockback within 10yd.
  The original Legion damage above is a reference, not the deployed tuning.
  Level-70 tuning: Judgment Blast 1,600; Purifying Flame 400 per tick (3,200 total);
  Crusader Leap 2,000. These are base values before enemy mitigation.
  Judgment travels 70yd at 24yd/sec; each enemy is struck once per projectile.
  Its path clears small terrain rises without following every dip; walls still block it.
  Purifying Flame reaches 16yd, roots the vehicle for its 2.5-second channel and has
  no hit pushback. Eight damage ticks retain the original 300ms interval.
  Crusader Leap uses a higher 5-12yd native arc.
  Vindication (251569): 30s cooldown, 6s shield, 50% reduced incoming damage,
  heals 5% maximum health each second, and prevents movement and attacks.
  The vehicle does not damage players or player-controlled units.
  Damage is defined in Spell.dbc, not C++ or spell_dbc.
  Attacks generate 10 times normal threat. Lightforged Armor prevents critical hits.
  Right-click melee is controlled by the pilot; melee damage uses creature template data.

Implementation and assets
  Native AzerothCore Vehicle/VehicleSeat possession, action bar and movement.
  Native periodic channel and existing validated landing leap movement generator.
  Moving Judgment helper replaces Legion's unavailable AreaTrigger effect.
  Server filters enemies, line of sight, projectile collision and leap paths.
  Native free flight synchronizes client movement with the vehicle on the server.
  Exit, expiry, death, logout and teleport release vehicle control.
  Native outdoor vehicle parachute is retained; an instance fallback is included.
  Armour geometry, UVs, source texture files and audio are preserved, apart from the
  wing frames' gold inlays: their 0.035-unit clearance removes nearly coplanar overlap
  with the underlying armour. The chest and left-arm glow retain their original geometry.
  Flight/leap light bands use the original Legion geometry and back-wing attachments.
  Their scrolling secondary texture uses a private 3.333-second global clock with
  the original UV keys and speed. Other bone, particle and texture clocks are unchanged.
  Dedicated feather and flow textures give the airborne wings fuller, alpha-blended
  cores with soft edges. The secondary texture keeps its exact original colour blocks
  and scrolling pattern, while the feather mask controls the transparent silhouette.
  Original ground visibility, animation fades and transparent silhouette remain.
  Arm glow is reduced separately.
  Skin-section bounds contain the restored light wings and separated gold inlays.
  Legion multi-texture particles are adapted into coloured native atlas textures
  with their primary alpha intact, instead of dropping the original colour layers.
  New paths
  are below Creature/Custom, Spells/Custom, Sound/Custom/LightforgedWarframe.
  Original 64x64 icons have complete native mip chains.
  WarcraftXL is required: its existing modern material conversion finishes the
  staged v264 models. No new WarcraftXL DLL or addon changes are installed.

Fidelity limits and validation
  Original scripted Argus quest flight routes are not reproduced on Wrath maps.
  Free controlled flight is a separate custom feature, disabled by default.
  Native particle atlases retain the coloured layers, shapes and flipbook timing;
  independently scrolling secondary Legion particle UVs are baked into those
  atlases, so their separate motion is not reproduced by the Wrath particle engine.
  Legion AnimKit's 3x cast animation playback speed has no native SpellVisualKit
  field; the matching cast animation is selected at the native playback rate.
  Unavailable Legion server-side spell variant conditions are not invented:
  Purifying Flame uses its canonical 251700 damage variant.
  Build, geometry/skin indices, sampled animation tracks, texture references,
  BLP icons, Ogg containers and additive DBC preservation are checked separately.
  See external Reports/Native_Validation.json for real server packet results.
  Native packet checks cover summoning, four vehicle buttons, stationary Flame ticks,
  Judgment collisions, melee, leap, shield cooldown and exit/death/expiry/logout cleanup.
  Rendered effects, rider/camera appearance and audible synchronization require
  testing inside the WarcraftXL WoW client; packet checks do not prove these.

Accompanying Death Knight update
  Scourge Strike hits other enemies within 8yd for 50% of the original physical and
  Shadow damage while standing in the caster's own Death and Decay. Its immediate
  Blood Plague tick, 85% weapon damage, 14% Shadow damage per disease and 20 RP remain.
  Unholy Presence grants 35% faster rune recharge for 3sec after Death Coil or Frost
  Strike, once per 5sec. Improved Unholy Presence extends this by 1sec per rank.
  Current rune progress is preserved when the effect begins or ends. NPCBots use
  the same spell scripts and gain the matching recharge rate in their rune timers.
  The separate pending DK migration adds eight script bindings, without spell_dbc rows.
  Native DK checks cover damage shares, presence gating and 3/4/5sec recharge buffs.
  NPCBot spell bindings and rune timers are compiled; an actual NPCBot combat run
  remains an in-game check.

Accompanying Shaman correction
  Earthquake returns to Thunderstorm's original Elemental capstone: row 11, column 2.
  The talent requires 50 Elemental points. Its trainer upgrades require the previous
  Earthquake rank and levels 65, 70, 75 and 80. Thunderstorm remains trainer-learned.
  The forward migration updates five pre-existing spell overrides and four trainer rows.
  Moonfire's existing Cat, Bear and Dire Bear permissions are retained for all 14 ranks.
  Native trainer checks cover blocked purchases, learning the capstone and upgrades,
  and removing all ranks on a talent reset. The shared trainer is used by 17 NPCs.
  Moonfire casts were checked in Cat, Bear and Dire Bear without cancelling the form.

Deployment and loose package
  Client/ contains loose assets and full merged DBCs for the maintained custom
  client. Merge models/textures/sounds into patch-ZB.mpq and DBCs into Patch-I.mpq.
  Full DBCs and worldserver binaries target this customized server, not arbitrary
  third-party clients. For a different fork, rebuild source and merge additions.json.
  Server/ contains the matching binary/PDB, 21 DBCs, SQL and configuration template.
  Source/ contains reproducible definitions, preparation/validation/deployment code.
  The migration adds two creature templates, seven script bindings and a linked
  aura for Vindication's fourth Legion effect; no permanent
  world spawns or spell_dbc rows are added. SourceCommit.txt and Manifest.json
  identify delivered source and file hashes. Backups and archive-preservation
  evidence are kept outside all live client/server roots.

Reconstruction tools
  prepare_assets.py uses CascLib and the WarcraftXL-source converter under the
  external Lightforged_Warframe_20261012/Tools directory. It reads the Legion CASC
  client without modifying it. prepare_data.py uses the original data graph,
  native DBC schemas and before-state stored beside that external evidence.
  validate_data.py checks new DBC references, including all startup object-effect
  groups. A negative fixture rejects the missing groups that caused Error 132.
  The source reference.json records the selected Legion visual/audio data.
