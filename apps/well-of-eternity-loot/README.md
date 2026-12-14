# Well of Eternity: Black Temple progression tier

The raid remains level 70 and ten-player. Individual Progression stage 10 (Hyjal / Black Temple) is required
for ordinary accounts. The gate covers all teleport routes and recovery on login/map changes. Existing GM,
disabled-module and excluded-account behavior is retained. Completing this raid does not advance progression.

There are 50 item-level 138 epic rewards: four complete eight-piece armor appearances, fourteen weapons,
offhands and shields, and four trinkets (tank, physical, caster, healer). Twelve existing item IDs are retained;
thirty-eight are added. Every item is BoP,
disenchantable with skill 300, and uses a slot/role-matched TBC database stat reference. The former Illidan shield
and healing-mace procs were replaced with proc-free references. Existing two guaranteed rewards plus a 25% third
reward per boss are retained. `Items.json` records every appearance donor and stat comparison.

Appearances come from installed later-expansion items, including Hellfire Citadel. All fourteen weapon meshes
differ from both current and historical Dark Portal reward choices. Repainted sheets preserve native UV geometry,
alpha at every mip and native model fit. Armor textures are at most 512 pixels per side; weapon textures
are at most 1024. The marked Highborne robe/chest joins are repaired. Native emissive UV regions retain their
original RGB values. The raid presentation follow-up softens selected private weapon effects and corrects their
colors; the Spire tip has separate opacity without changing UVs, vertices or triangle indices. Four cloned helms recover
missing visor/reflection bindings from the same helmet family. The original imported gear is unchanged.

Renamed model clones carry an available donor PHYS companion under the same private basename.
The shared Dark Portal authoring helper preserves the exact payload and records its source/hash in
the model proof. Models without authored PHYS remain static; motion is not synthesized.

Ten-player health and all previously agreed spell damage/mechanics remain in place. Selected hostile melee
templates gain tank pressure through `creature_template.DamageModifier`, with no scripted damage multipliers.
`Encounter_Tuning.json` compares the values with native Black Temple bosses. Actual raid tuning still requires
a ten-player gameplay run.

Seven custom cat forms lose their five artifact emitters (floating shoulder orbs, eyes and mouth). The affected
races are Troll, Goblin, Blood Elf, Draenei, Dark Iron, High Elf and Eredar. Every other model byte, all skins,
textures and animation data remain unchanged; other forms are untouched.

AtlasLoot has one Well of Eternity entry and one Battle for the Dark Portal entry in BC Instances.
Dark Portal uses one checkbox in the native Heroic slot to switch between 10-player level 60 and 25-player level 70
rewards, retaining the selection during boss navigation. Its label shows the selected mode.
Nine boss pages use ordinary equipment labels, with internal loot-group and item-budget text removed.
Illidan's existing page gains Edge of the Betrayer (Calamity's Edge appearance, two-handed tank sword) and
Felwake Greatblade (green Ka'graz's Burning Blade, installed donor 813913/display 133401), both item level 151.
The green blade retains its central fel effect; only its drifting hilt-smoke emitter is disabled. They enter his two epic
loot groups; token and legendary rolls are unchanged. Both Dark Portal versions use Hans'gar's Forgehammer
for their renamed healing mace, retaining each version's existing stats.

## Dark Portal repairs

The level-60 raid has twelve garrison troops plus six stair defenders. Garrison templates initialize at full scaled
health before their AI disables regeneration: loading a zero-health DB spawn with regeneration already disabled had
left living AI in a client-visible corpse state. Actual casualties, medical supplies, saves and loot locks remain intact.
All 38 level-60 creature templates gain exactly 20% health, including allies. The map 902 MCR profile is explicit
and separate from map 901, with neutral multipliers to avoid applying the increase twice. Twenty-five-player
template stats and MCR rates are unchanged. Both raids' command banners use a cog cursor and a three-second
interruptible native work cast before destruction, with state, range and line-of-sight checks at completion.

## Loose package

This package targets the matching From the Ashes client/server with its existing WarcraftXL and imported assets.
Close WoW before merging `Client/MPQ_Source/Patch-I` into Patch-I.mpq and `Client/MPQ_Source/patch-ZB` into
patch-ZB.mpq, retaining internal paths and unrelated members. Copy `Client/Interface` into the client folder.
Restart WoW. Do not replace whole MPQs with these loose directories. The full DBCs are snapshots of this custom
deployment; the source and owned-row manifests support a fresh semantic merge for a different baseline.

Stop worldserver before copying the `Server` tree. The pending world migration is idempotent and is picked up
by the existing updater. It creates no spell_dbc overrides. `Source/AzerothCore` contains the implementation and
reproducible authoring tools. The separate mod-individual-progression repository carries the access-gate commit.
Append the supplied `Server/Config_Append/worldserver.conf.fragment` settings to the recipient's own config;
do not replace their full configuration. The native banner spell is 901402 and has no spell_dbc override.
`Armor_Weapon_Review.html` is a standalone native mesh review; it does not simulate in-game particles.

Authoring uses the built-in ImageGen tool; prompts and selected sheets are retained in the external task folder
`G:\WoW Stuff\Tools-master\Well_Of_Eternity_T6_20261010\Art`. Only alpha-preserving converted BLPs are deployed.

## Validation

The task folder contains native C++ access-boundary tests, two isolated SQL migration passes, untouched-row
checks, native model/skin/alpha proofs, emissive-pixel preservation, Lua 5.1 AtlasLoot tests, native geometry
renders, build provenance, deployment hashes and startup evidence. These do not substitute for in-game testing.
Check stage 9 denial / stage 10 admission, login recovery, each boss/chest's loot, equip/disenchant behavior,
AtlasLoot uncached search and both Dark Portal entries, and the affected druid forms after a full client restart.
Also test fresh and saved level-60 defender counts, live/dead poses, running, banner cast interruption/completion,
and both Illidan sword drops. Static checks and startup evidence do not claim gameplay balance verification.
