# DK control revision 2 and empty-roster paperdoll

This revision responds to gameplay reports after the first 2026-10-09 release. That release's
installation checks did not establish working friendly-anchor gameplay, a visible stun, or an arc.
Final delivery and startup results are recorded separately in `Deployment.md` in the tools folder.

## Gorefiend's Grasp

- The selected unit is an explicit, neutral unit target: hostile, friendly, or the DK themselves.
- The area search uses that anchor's position. Self-targeting gathers enemies at the player.
- The callback runs after the cast using the explicit anchor, independently of the anchor's dummy
  hit/immunity result. Each prospective victim still goes through the movement eligibility checks.
- The hostile main target receives a collision-checked 0.75-unit tug toward the DK. Other enemies
  gather at the anchor's snapshotted location. A friendly or self anchor is never moved.
- A native Death Grip cast/chain runs from DK to anchor. The animation-free secondary chain runs
  from anchor to each eligible secondary victim, correcting the previously reversed direction.
- World/dungeon bosses, including the faction-champion exceptions to ordinary Death Grip, do not
  move. Totems, trigger creatures, evading/unreachable creatures, movement-disabled units, vehicles,
  taxi targets, invisible/invalid targets, and Death Grip/mechanic/effect-immune targets are excluded.
- Both caster-to-victim and anchor-to-victim line of sight are required. The 8-unit PvP dead zone
  remains; for the selected hostile player it is measured from the DK, otherwise from the anchor.
- Radius 20 yards, anchor range 30 yards, cooldown 45 seconds. No taunt effects were introduced.

## Gravehook

The main spell still receives the native charge preflight: root, range, LoS, navigation, short-path
and oversized-target landing checks. Its automatic ground charge is suppressed. A successful weapon
impact casts a separate charge helper which repeats that preflight at the target's current location.
The helper uses the resulting shortened path in a parabolic spline instead of a straight ground charge.

- Native equipped-weapon projectile: Heroic Throw visual 13222 / cast kit 172, copied into private rows.
- Spectral chain: the existing private Hookshot-derived chain 979613 appears during the throw and pull.
- Bloody impact: native kit 220 / effect 228 (`Spells\BloodyExplosion.mdx`), privately copied.
- Visible stun: spell 979614 now has the harmful-aura flag instead of hidden-client/combat-log flags.
  It uses native Bash-style stun pose 14 and overhead effect 50. Duration record 36 is 1000 ms.
- The stun goes through ordinary immunity checks; it is not the movement effect's mechanic.
- Low arc: 1.5 game units; pull speed 36 versus the former 30. The thrown weapon travels at 50.
- Landing: approximately 3 game units from the target center, on the approach side, retaining extra
  combat-reach clearance for large targets. An already-close DK is not pushed through the target.
- Range 35 yards and cooldown 30 seconds are unchanged. The movement helper has no extra cooldown.

The native chain links the caster and target. It is not a physics tether attached to the airborne
weapon model itself. The visual combines the native equipped-weapon missile and unit-to-unit chain;
an exact moving-projectile tether would need additional client work. No WXL binary hook is added here.
No `spell_linked_spell` rows are needed: script callbacks order the impact, immunity-sensitive stun,
and freshly validated movement. Stock donor spells and visuals are unchanged.

## Paperdoll

The empty `/botdoll` branch previously printed an instruction to target a bot instead of opening.
It now uses the same frame toggle as the launcher. `/botdoll hire` also opens the parent frame before
its hire pane. Zero-bot roster and bulk-sync commands return a successful `BOTDOLL_ROSTER_EMPTY`
message; the addon marks cached bots inactive and refreshes without discarding their saved equipment.
A background empty-roster response never opens a closed window. Hiring requires no existing bot.

## Files and validation

- Server source: `src/server/scripts/Custom/dk_control.cpp`, the paperdoll bridge, and one read-only
  `Spell::GetPreGeneratedPath()` accessor in `Spell.h`. Ordinary charge behavior is unchanged.
- Database: `data/sql/updates/pending_db_world/rev_20261009210000_dk_control_revision2_zz_custom.sql`.
  Four owned `spell_dbc` rows and one new helper script binding; starter-spell rows are unchanged.
- Client tables: `Spell`, `SpellVisual`, `SpellVisualKit`, merged individually into each Patch-I.
  All unowned records and the original string blocks are preserved.
- Addon source: `F:\Desktop\Dinklepack\Source\WarcraftXL\scripts\wxl-npcbot-enchant\addon\NPCBotPaperdoll`.
- Evidence: `G:\WoW Stuff\Tools-master\DK_Control_Revision2_20261009` and
  `G:\Codex_Workspace\DeploymentArtifacts\DK_Control_Revision2_20261009`.

Production callback fixtures cover anchor variants, chain direction, protected victims, movement
deferral, the impact helper, short-range behavior, fallback landing and preservation of the validated
path. Real migration SQL runs twice against temporary copies of the database tables. All eight Lua
test files pass, including empty-roster opening/hiring and background-refresh behavior. Existing hire
visibility fixture stubs were updated for the current cost and identity widgets. Repository-wide
linters have pre-existing findings; neither reports a finding in this revision's changed production files.

Fresh-client gameplay validation remains required: Grasp on a friendly ally, self, hostile trash and
a boss with nearby trash; a victim behind a wall; Gravehook at short/long range, on uneven terrain and
against a stun-immune target; thrown weapon/tether/blood/stun timing; `/botdoll` and `/botdoll hire` on
a character with zero bots. Build, fixture and startup success cannot prove those rendered results.

Delivery roots remain the three maintained clients and F Dinklepack / G Repack / G Repack Updates.
Changed source mirrors and pending migrations are included. Wraith Walk, its sound, client binaries,
patch-ZB assets, CreatureDisplayInfo, ItemDisplayInfo and SpellIcon are preserved. No full MPQ backup
is created by this revision.
