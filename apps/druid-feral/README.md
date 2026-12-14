# Feral Druid abilities and Warframe wing shortening

This release adds Tooth and Claw to Primal Tenacity, a hidden bleed to Bear Swipe, and
level-10 Stampeding Roar. It also shortens the Warframe's animated light wings by 20%.

## Gameplay

| Ability | Behavior |
| --- | --- |
| Primal Tenacity | Existing Fear reduction and Cat stunned-damage reduction remain 10/20/30%. Bear and Dire Bear melee hits have a 7/14/20% chance to grant Tooth and Claw. |
| Tooth and Claw | The next successful Maul places a 25% reduction on that enemy's next melee auto-attack against this Druid. Other victims and damaging abilities do not consume it. |
| Swipe (Bear) | Original cost, cooldown and initial damage remain unchanged at all eight ranks. Successfully damaged enemies receive Thrash. |
| Thrash | Four Physical bleed ticks over 12 seconds, initially totaling approximately 35% of the triggering Swipe hit. Each Druid has a separate snapshot; repeated Swipes renew its duration without stacking, changing that snapshot, or resetting the next tick. |
| Stampeding Roar | Trainable at level 10 for 3 silver. In Cat, Bear or Dire Bear Form, grants nearby party and raid members 60% movement speed for 6 seconds. Radius 10 yards, cooldown 60 seconds, no resource cost, normal 1.5-second global cooldown. |

Tooth and Claw's ready buff and unused protection expire after 30 seconds. A Glyph of Maul
cleave applies protection to each successfully damaged enemy using the same ready charge.
A fresh proc caused by that Maul is preserved for the following Maul.

Thrash is a separate hidden periodic aura, not another spellbook ability. Its bleed mechanic
qualifies the target for Rend and Tear. Normal target-side modifiers such as Mangle apply
to the ticks. It cannot critically strike, including with Primal Gore. Integer rounding may
slightly change the 35% total. NPCBot outgoing damage is already included in the Swipe hit
and is not applied to the derived bleed a second time.

Feral NPCBots learn Stampeding Roar from level 10, can use it through manual orders, and
can use it to close a 12-35 yard gap while in Cat or Bear Form. Stay and stealth commands
prevent that automatic use. The existing core raid checks include hired NPCBots.

## Spell data and descriptions

Native `Spell.dbc` owns the definitions. No `spell_dbc` overrides were added. Primal
Tenacity ranks are 33851, 33852 and 33957. Bear Swipe ranks are 779, 780, 769, 9754,
9908, 26997, 48561 and 48562.

| Custom ID | Definition |
| --- | --- |
| 979630 | Tooth and Claw ready buff |
| 979631 | Enemy's pending melee reduction |
| 979632 | Hidden, enemy-specific absorb on the Druid |
| 979633 | Hidden Thrash bleed |
| 979634 | Stampeding Roar |

Rank-three Primal Tenacity description:

> Reduces the duration of Fear effects by 30% and reduces all damage taken while stunned
> by 30% while in Cat Form. Your melee attacks in Bear or Dire Bear Form have a 20% chance
> to empower your next Maul, reducing the damage of the target's next melee attack against
> you by 25%.

Swipe description (the initial damage remains a normal spell tooltip substitution):

> Swipe nearby enemies, dealing $s1 Physical damage and causing them to bleed for an
> additional 35% of the damage dealt over 12 sec. Subsequent Swipes refresh the duration.
> Damage increased by attack power.

Stampeding Roar description:

> Let out a wild roar, increasing the movement speed of all party and raid members within
> 10 yards by 60% for 6 sec.

The exported `D:\wowexport\spells\druid_stampeding_roar_01.m2` is converted for the
WarcraftXL client and references four unchanged source textures under
`Spells\Custom\DruidFeral\`. The roar uses its own spell visual, kit and effect-name
rows; existing assets are not replaced. The existing Stampeding Roar icon is reused.
The kit uses native `SpellVisualKit.dbc` `HeadEffect`, with `BaseEffect` cleared,
so the visual follows the head in Cat, Bear and Dire Bear Form. No WarcraftXL
attachment hook or DLL change is used.

## Trainer and movement repairs

The multi-trainer uses the normal trainer purchase path. A character who knows
Dire Bear Form without the original Bear Form now satisfies the additional Bear
Form prerequisite for Demoralizing Roar, Enrage, Bash and Challenging Roar. The
trainer checks the required spell first, then its higher ranks. Original Bear
Form therefore remains valid. Level, class, skill and previous-rank requirements
remain separate checks; this does not grant spells or alter Delindis's records.

Configuration reloads previously multiplied already scaled NPC base movement
speeds, which also affected the next player-speed calculation. `World.cpp` now
calculates both from an immutable copy of the original speeds. Existing movement
rate settings remain unchanged. Stampeding Roar uses only its ordinary speed aura
for both players and NPCBots; no special bot movement-rate adjustment is added.

## Dark Portal objectives

Pilots of either raid Warframe can tear down Drazkul's command banner and complete
Infernus's cooling or Vorath's sealing circle. Range, elevation, phase, battlefield
and line-of-sight checks use the living chassis occupied by that player in seat 0.
Empty or destroyed vehicles do not count. Players on foot retain the existing checks.

Banner interaction still starts the native three-second work cast. The vehicle
exception bypasses only the mounted/vehicle casting restriction; it preserves cast
time, interruption, the active-banner check and validation at completion. Soaks
still require three continuous seconds inside the circle. Exiting its bounds,
dying or losing the valid vehicle/pilot state interrupts progress.

## Warframe

Only 42 vertices belonging to the two light-wing bones are shortened. Each wing's outward
axis is scaled to 80% around its back attachment. Normals and skin-section bounds follow
the change. Vertex weights, UVs, textures, material opacity and animation tracks remain
unchanged. The light wings retain their flight/leap visibility and animation; ground
animations are not made to display them.

## Implementation and delivery

- `spell_druid.cpp` supplies shared player/NPCBot proc, Maul and bleed scripts.
- `SpellAuraEffects.cpp` respects the existing ignore-caster-modifiers attribute when
  applying NPCBot periodic damage modifiers, matching the direct-damage path.
- `bot_druid_ai.cpp` registers and uses Stampeding Roar for Feral bots.
- `Trainer.cpp` accepts the required spell or its higher rank for additional
  trainer prerequisites, preserving base Bear Form and ordinary trainer gates.
- `World.cpp` makes movement-rate reloads repeatable without changing configuration.
- `dark_portal_siege.cpp` uses occupied raid Warframes for banner and soak checks.
- `rev_20261012160000_druid_feral_zz_custom.sql` adds five script bindings, two proc rows
  and one trainer row. It preserves unrelated bindings and supplies no spell overrides.
- `feral_data.py` prepares the five native DBC tables and the unique roar assets.
- `head_visual.py` publishes the scoped native head-attachment correction.
- `release.py` merges only the owned fields and members, preserves unrelated compressed
  archive blocks, publishes source/runtime SQL and binary mirrors, and verifies readback.

Maintained clients: ChromieCraft, From The Ashes Client, and Client Updates. DBCs are in
`Data\Patch-I.mpq`; custom visuals are in `Data\patch-ZB.mpq`.

Maintained server packs: `F:\Desktop\Dinklepack`, `G:\From_The_Ashes_Repack`, and
`G:\From_The_Ashes_Repack_Updates`. Relevant DBCs and existing spell-editor DBC/export
folders are synchronized. The migration is applied to the active world database and
packaged in each server's `Data\data\sql\updates\db_world` folder. Source mirrors
are under `Source\AzerothCore`.

Release evidence and rollback data are external to those roots:
`G:\Codex_Workspace\DeploymentArtifacts\Druid_Bear_Wings_20261012`.
`Plan.json` records destination hashes and backups; `Before\SQL.json` preserves the
affected database rows. Subsequent binary and SQL refinements have their own receipts
and rollback copies. Restore only this release's owned fields, members and rows after
checking for later changes; do not blindly replace an archive changed by another release.

## Verification

`build.py` builds the already configured worldserver and rejects C++ source drift.
`validate.py` checks native spell contracts, assets, topology, sampled animation data,
and the exact wing-change scope. `release.py sql-check` applies the migration twice on
temporary full-table copies and confirms unrelated rows remain unchanged.

`native_check.py swipe`, `native_check.py tooth`, and `native_check.py roar` use disposable
build-12340 game sessions in a private phase. They exercise real spell casts, combat
packets, trainer purchases, group targeting, speed changes and aura lifetimes. Test
characters, accounts and temporary enemies are cleaned up afterward. Results are in
the external `Reports\Native_Feral_*.json` files.

All 12 native player checks passed: level-9 rejection and level-10 purchase, speed and
duration, all three forms, cooldown rejection, party/raid/range targeting, Swipe refresh
timing and expiration, Mangle amplification, non-critical ticks with Primal Gore, natural
Tooth and Claw procs, and exactly one 25% melee reduction.

The native sessions do not render the game. Final appearance of the shortened wings
during a leap and of the exported roar requires a fresh graphical client session.
A separate hired Feral NPCBot check verified that its learned Stampeding Roar can be
ordered and buffs its owner. The NPCBot Swipe combat check did not observe a successful
Swipe cast in the fixture, so its bleed and Tooth and Claw remain unverified on bots.
The automatic gap-closing Roar behavior also requires an in-game combat check.

`native_trainers.py standard` passed four purchases/catalog checks through Rakka's
actual Druid gossip route. `bear` and `bear-base` each passed seven checks: all four
affected spells train with Dire Bear Form alone or Bear Form alone; having neither
form still blocks them; form knowledge does not bypass level or previous-rank gates.
All disposable characters and accounts were removed.

`native_speed.py` confirmed the same 7.7 run speed before and after two configuration
reloads, with unchanged configuration hashes. `test_objectives.py` compiles unchanged
production methods against isolated core API doubles; all 189 banner, pilot/body,
cooling, sealing, interruption and expiry checks passed. This harness does not verify
native in-game banner or soak interactions; those still need an occupied Warframe
check in each raid version. The head attachment and shortened wings also require
rendered confirmation in WoW.
