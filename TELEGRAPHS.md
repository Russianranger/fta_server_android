# Encounter telegraphs for WoW 3.3.5a

The library supplies 42 native cosmetic warnings: Circle, Line and Cone, each in Danger and Soak variants, for Fire,
Frost, Nature, Void, Arcane, Holy and Fel. The neon revision brightens every original model and adds the missing
combinations. All original IDs 972800–972809 remain assigned to their original spell, model and display. New identities
972810–972841 extend the library; 972842–972899 remain reserved, subject to a fresh collision check before allocation.

The six schools requested for full coverage are Nature, Void, Fire, Holy, Arcane and Fel. Frost is also complete so its
existing variants remain useful. Danger means move out; Soak means gather inside. These assets do not implement damage,
healing, player grants or an encounter mechanic. The caller decides when the separate gameplay spell resolves.

The authoritative client is `G:\WoW Stuff\ChromieCraft_3.3.5a`. Source/evidence is in
`G:\Codex_Workspace\Telegraphs_Neon_20260930`; deployment roots contain only installed files. The old core and
`J:\WOW KHYLE HD` are read-only references. Native MD20 v264/SKIN assets work without WarcraftXL; no retail model
format, AreaTrigger fields or terrain-draping capability is assumed.

## Complete matrix

| Theme | Danger Circle | Danger Line | Danger Cone | Soak Circle | Soak Line | Soak Cone | Ring/Donut | Safe/Stack/Spread |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Fire | Yes | Yes | Yes | Yes | Yes | Yes | Planned | Planned |
| Frost | Yes | Yes | Yes | Yes | Yes | Yes | Planned | Planned |
| Nature | Yes | Yes | Yes | Yes | Yes | Yes | Planned | Planned |
| Void | Yes | Yes | Yes | Yes | Yes | Yes | Planned | Planned |
| Arcane | Yes | Yes | Yes | Yes | Yes | Yes | Planned | Planned |
| Holy | Yes | Yes | Yes | Yes | Yes | Yes | Planned | Planned |
| Fel | Yes | Yes | Yes | Yes | Yes | Yes | Planned | Planned |

Other school families (Blood, Earth, Storm, Water, Wind, Unholy and Psychic) remain planned. Independent line width,
arbitrary cone angle and donut inner/outer radii are unsupported by this fixed-geometry implementation. A future asset
variant or deliberate client extension could add them. A supported combination returns an owned temporary GUID; an
unsupported combination returns an empty GUID.

## Exact identities and GM names

Spell, CreatureDisplayInfo and CreatureModelData are separate namespaces; the same numeric ID is deliberately used in
each. The shared passive helper creature remains entry 972800. Every spell has the registered
`spell_encounter_telegraph` binding. Every model path is
`World\SpellTelegraphs\<Theme>\Telegraph_<Theme>_<Shape>_<Purpose>.m2`, with matching `00.skin`.

| Spell/display/model ID | GM name | Theme | Purpose | Shape | Base footprint |
| --- | --- | --- | --- | --- | --- |
| 972800 | `fire-danger-circle` | Fire | Danger | Circle | Radius 5 yd |
| 972801 | `frost-danger-circle` | Frost | Danger | Circle | Radius 5 yd |
| 972802 | `nature-danger-circle` | Nature | Danger | Circle | Radius 5 yd |
| 972803 | `void-danger-circle` | Void | Danger | Circle | Radius 5 yd |
| 972804 | `arcane-danger-circle` | Arcane | Danger | Circle | Radius 5 yd |
| 972805 | `void-soak-circle` | Void | Soak | Circle | Radius 5 yd |
| 972806 | `nature-soak-circle` | Nature | Soak | Circle | Radius 5 yd |
| 972807 | `fire-danger-line` | Fire | Danger | Line | Length 20 yd; width 4 yd |
| 972808 | `frost-danger-cone` | Frost | Danger | Cone | Reach 10 yd; full angle 60° |
| 972809 | `void-danger-cone` | Void | Danger | Cone | Reach 10 yd; full angle 60° |
| 972810 | `fire-danger-cone` | Fire | Danger | Cone | Reach 10 yd; full angle 60° |
| 972811 | `fire-soak-circle` | Fire | Soak | Circle | Radius 5 yd |
| 972812 | `fire-soak-line` | Fire | Soak | Line | Length 20 yd; width 4 yd |
| 972813 | `fire-soak-cone` | Fire | Soak | Cone | Reach 10 yd; full angle 60° |
| 972814 | `frost-danger-line` | Frost | Danger | Line | Length 20 yd; width 4 yd |
| 972815 | `frost-soak-circle` | Frost | Soak | Circle | Radius 5 yd |
| 972816 | `frost-soak-line` | Frost | Soak | Line | Length 20 yd; width 4 yd |
| 972817 | `frost-soak-cone` | Frost | Soak | Cone | Reach 10 yd; full angle 60° |
| 972818 | `nature-danger-line` | Nature | Danger | Line | Length 20 yd; width 4 yd |
| 972819 | `nature-danger-cone` | Nature | Danger | Cone | Reach 10 yd; full angle 60° |
| 972820 | `nature-soak-line` | Nature | Soak | Line | Length 20 yd; width 4 yd |
| 972821 | `nature-soak-cone` | Nature | Soak | Cone | Reach 10 yd; full angle 60° |
| 972822 | `void-danger-line` | Void | Danger | Line | Length 20 yd; width 4 yd |
| 972823 | `void-soak-line` | Void | Soak | Line | Length 20 yd; width 4 yd |
| 972824 | `void-soak-cone` | Void | Soak | Cone | Reach 10 yd; full angle 60° |
| 972825 | `arcane-danger-line` | Arcane | Danger | Line | Length 20 yd; width 4 yd |
| 972826 | `arcane-danger-cone` | Arcane | Danger | Cone | Reach 10 yd; full angle 60° |
| 972827 | `arcane-soak-circle` | Arcane | Soak | Circle | Radius 5 yd |
| 972828 | `arcane-soak-line` | Arcane | Soak | Line | Length 20 yd; width 4 yd |
| 972829 | `arcane-soak-cone` | Arcane | Soak | Cone | Reach 10 yd; full angle 60° |
| 972830 | `holy-danger-circle` | Holy | Danger | Circle | Radius 5 yd |
| 972831 | `holy-danger-line` | Holy | Danger | Line | Length 20 yd; width 4 yd |
| 972832 | `holy-danger-cone` | Holy | Danger | Cone | Reach 10 yd; full angle 60° |
| 972833 | `holy-soak-circle` | Holy | Soak | Circle | Radius 5 yd |
| 972834 | `holy-soak-line` | Holy | Soak | Line | Length 20 yd; width 4 yd |
| 972835 | `holy-soak-cone` | Holy | Soak | Cone | Reach 10 yd; full angle 60° |
| 972836 | `fel-danger-circle` | Fel | Danger | Circle | Radius 5 yd |
| 972837 | `fel-danger-line` | Fel | Danger | Line | Length 20 yd; width 4 yd |
| 972838 | `fel-danger-cone` | Fel | Danger | Cone | Reach 10 yd; full angle 60° |
| 972839 | `fel-soak-circle` | Fel | Soak | Circle | Radius 5 yd |
| 972840 | `fel-soak-line` | Fel | Soak | Line | Length 20 yd; width 4 yd |
| 972841 | `fel-soak-cone` | Fel | Soak | Cone | Reach 10 yd; full angle 60° |

## Brightness, purpose and motion

Palette saturation and additive glow are increased across the whole library. Colors remain school-specific: orange
Fire, cyan Frost, bright emerald Nature, violet Void, magenta Arcane, gold Holy and acid yellow-green Fel. Brightness
comes from native unlit/additive materials, stronger authored opacity and white energy textures tinted per school.
There are no dynamic lights, particle storms, opaque screen-sized quads or specular-lighting dependencies.

Danger has a continuous perimeter, outward flowing energy and a visibly denser spiral interior. The new center is a
five-arm swirl with secondary curved filaments; its native UV rotation repeats every 4,200 ms. The mesh itself stays
inside the measured warning footprint while the sampled texture rotates. The extra interior density distinguishes it
from a gathering marker without becoming a solid opaque disk.

Soak retains a segmented perimeter and inward flow. Circle markers have inward forked accents and a central gathering
rune; Line and Cone also get a gathering rune and broken lateral borders. There is no Danger swirl in a Soak marker.
Purpose is expressed through border structure and motion as well as color. Holy Danger is still a move-out warning;
Void Soak still means gather inside. Theme never dictates the gameplay instruction.

All markers keep their existing 2,400 ms UV flow and existing opacity animation. A separate faint additive veil pulses
on a 3,100 ms global sequence: its authored opacity varies from about 0.0468 to 0.065, so its contribution stays subtle.
Danger's existing opacity cycle is 82–100% of the layer maximum over 2,400 ms; Soak's is 92–100% over 3,600 ms. Global
clock tracks repeat independently of a creature's one-shot animation. Parser/evaluator checks cover 0–120 seconds,
positive opacity, continued rotation and the loop seam. This verifies encoded animation, not native-client appearance.

Fire retains crack/flame motifs; Frost crystal/snowflake forms; Nature leaf/vine shapes; Void twisted wisps; Arcane
geometric glyphs. Holy adds light-ray shapes, Fel sharp hooked accents. Eight shared Wrath donor textures are retained
byte-for-byte. Three new 256×256 white-energy textures use native BLP2 DXT5 with full mip chains: EnergyFlow, SwirlCore
and PulseGlow. Alpha decode error is checked during authoring. The entire visual payload is 95 archive members: 42 M2s,
42 SKINs and 11 shared BLPs, totaling about 3.73 MB uncompressed.

## Native rendering and geometry contract

Models use MD20 version 264, one external SKIN, one root bone, unlit material flags 0x13 and blend mode 4. There are
eight batches for Danger and seven for Soak. The extra batches provide swirl and pulse while the old art remains. UV
rotation uses float XYZW quaternions around the native texture center, on global sequence 2. No gameplay bones move.
No model has collision geometry, emitters, ribbons, sound events or light objects. Triangles face +Z.

The 2026-09-30 material repair adds bit 0x10 to disable depth writes on these transparent additive layers. Depth
testing remains enabled: bit 0x08 stays clear. The former 0x03 material allowed a faint upper pulse/flow layer to
write depth and suppress the stronger artwork underneath it. Actual player screenshots showed almost empty Line,
Cone and Circle interiors. Blender's blended preview did not reproduce those depth writes, so it hid this defect.
The repair changes one material byte in each of the 42 M2 files. SKIN, textures, geometry, animation, colors, opacity,
IDs, DBCs, SQL and server code remain identical to the neon revision. It is not an opacity or brightness reduction.

The renderer reconstruction's material setup explicitly uses `(flags & 0x10) == 0` for depth writing and
`(flags & 0x08) == 0` for depth testing. This is also consistent with the native Consecration material 0x13.
Reference: [whoa CM2SceneRender::SetupMaterial](https://github.com/whoahq/whoa/blob/master/src/model/CM2SceneRender.cpp).
An offline regression reads actual M2/SKIN/BLP inputs, reproduces the hollow result with the former flags, and checks
both batch orders with corrected flags for all 42 models. It also checks a foreground depth occluder. This is an
engineering diagnostic, not a native WoW screenshot. A fresh-client visual check remains the acceptance gate.

The passive temporary creature carrier hosts a measured display and object scale. Set the selected display first,
because native SetDisplayId resets scale, and apply the requested scale second. The template deliberately does not
use the trigger bit: native trigger handling can replace the art with an invisible model for ordinary players. An
initial invisible display prevents another combination's default circle flashing before the selected display is set.

| Shape | Scale-1 footprint | Runtime scale | Origin and heading |
| --- | --- | --- | --- |
| Circle | Radius 5 yd | requested radius / 5 | Center at supplied position |
| Line | X 0..20, Y -2..2 yd | requested length / 20 | Near end at supplied position, forward +X |
| Cone | Reach 10 yd, full angle 60° | requested reach / 10 | Apex at supplied position, forward +X |

All template/display/model multipliers remain 1 before object scale. A radius-10 circle uses scale 2. A 40-yard line
uses scale 2 and is therefore 8 yards wide; width is not independently configurable. A reach-20 cone remains 60°.
The server's ContainsPoint2D uses these same dimensions. It tests the point itself, without adding combat reach or a
unit's bounding radius. Damage selection, height, line of sight, immunities and healing remain encounter decisions.

Orientation is in radians. Local +X transforms to world `(cos(heading), sin(heading))`; +Y transforms to
`(-sin(heading), cos(heading))`. At zero heading a directional marker points toward increasing world X. The carrier
keeps its supplied heading. Save the floor, position, heading and dimensions for the separate attack; retargeting at
impact can make the actual damage disagree with the warning.

These are horizontal floor meshes, not terrain projectors. The supplied Position Z is the caller's chosen floor.
Local layer heights are 0.045–0.089 yards, and uniform scaling multiplies Z as well as XY. At radius 20 (scale 4),
layers sit about 0.18–0.356 yards above the supplied floor. Large markers, stairs, slopes, stacked WMO floors, water,
depressions and walls need careful testing. The command rejects flying, levitating, swimming and transported players;
that does not establish slope detection. Native terrain draping remains unimplemented.

## API, timing and cleanup

Include `src/server/scripts/Custom/EncounterTelegraph.h`. The unchanged public API is:

```cpp
ObjectGuid SpawnTelegraph(WorldObject& owner, Position const& position,
    Geometry geometry, Purpose purpose, Theme theme, float extent, uint32 durationMs);
bool DespawnTelegraph(WorldObject& owner, ObjectGuid guid);
```

Extent means radius, line length or cone reach as above. Allowed extent is 0.5–100 yards and lifetime 250–120,000 ms;
default cosmetic spell duration is five seconds. These limits are input bounds, not a guarantee that huge markers fit
sloped floors. Spawning requires a living, available owner, a known definition, matched loaded DBCs and the registered
helper. Failure returns an empty GUID. No spellbook/trainer/playercreateinfo entries are added.

```cpp
Position warning = me->GetPosition();
ObjectGuid guid = EncounterTelegraph::SpawnTelegraph(*me, warning,
    EncounterTelegraph::Geometry::Cone, EncounterTelegraph::Purpose::Danger,
    EncounterTelegraph::Theme::Fel, 20.0f, 2500);
```

The warning does not deal damage when its lifetime ends. Use EventMap or TaskScheduler for the separate attack, saving
the same origin and heading. Do not retain raw player/creature pointers across delayed callbacks. Collection stores
owned GUIDs, prunes stale summons and clears them on reset, evade, death or cast cancellation. Despawn checks the helper
entry and summoner GUID, so a cancellation cannot remove another owner's telegraph. The helper also disappears if its
owner goes away or dies. Native timed despawn handles the requested warning lifetime.

The original reusable `examples/telegraph_warning_window.h` remains applicable. It captures an immutable warning
snapshot and generation token, preventing a stale scheduled attack from resolving or clearing a replacement warning.
The previous reviewed example is in `G:\Codex_Workspace\Telegraphs_20260930\examples` and is included in the package.

## Testing commands

```text
.telegraph list
.telegraph spawn void-danger-circle 10 15000
.telegraph spawn nature-soak-circle 10 15000
.telegraph spawn holy-danger-cone 20 15000
.telegraph spawn fel-danger-line 40 15000
.telegraph clear
```

Spawn arguments are combination name, extent in yards and duration in milliseconds. Line/cone heading is the player's
current facing. Clear removes only that player's nearby owned helpers within 200 yards. GM permissions use the existing
temporary-NPC command permission. No permanent test NPC or encounter placement is installed.

Spells 972800–972841 are instant, free cosmetic selectors with one DUMMY effect and DEST_CASTER target (18).
SpellVisualID remains zero, because the selected creature display contains the complete effect. They have no damage,
mana cost, recovery or aura effect. A triggered server cast can spawn the matching base-size marker for five seconds.
To control custom dimensions or lifetime, use the C++ API instead.

## DBC, SQL and deployment

Three DBCs append 32 identities each: Spell, CreatureDisplayInfo and CreatureModelData. All existing records and the
original string-table prefix are preserved separately for each maintained client/server baseline. The original ten
spell/display/model rows are preserved byte-for-byte; their associated art changes. The new pending migration is
`data/sql/updates/pending_db_world/2026_09_30_02_telegraphs_neon_extension_zz_custom.sql`.

The extension adds 160 SQL rows across spell_dbc, creaturemodeldata_dbc, creaturedisplayinfo_dbc, creature_model_info
and spell_script_names. It touches only IDs 972810–972841. Existing helper/template data is retained. The SQL passes
the repository linter; a connection-local native MySQL fixture verifies applying it twice and preserving unrelated
sentinels. Production application uses a guarded transaction with exact preimage/postimage checks. The original helper
migration remains a prerequisite on a fresh installation; both migrations are included in the complete package.

Install the three DBC members as `DBFilesClient\<Table>.dbc` inside Patch-I.mpq. Install the 95 visual members at their
exact `World\SpellTelegraphs\...` paths inside patch-ZB.mpq. Loose files beside an archive are not installation.
The installer replaces only intended existing telegraph members, adds new members, and verifies all untouched
compressed blocks and hash mappings. It creates no backups or complete MPQ staging copies.

Maintained client roots: ChromieCraft, `G:\From_The_Ashes_Client`, and `G:\From_The_Ashes_Client_Updates`. Maintained
server roots: `F:\Desktop\Dinklepack`, `G:\From_The_Ashes_Repack`, and `G:\From_The_Ashes_Repack_Updates`.
Each server gets its own prepared DBC variant, the matched rebuilt worldserver and pending SQL payload under its
existing `Data\data\sql\updates\db_world` deployment path. Older SQL base/archive files are not modified.

Coordinate other writers before merging. Close WoW and WarcraftXLHost before MPQ updates. Pause launcher automatic
restart during the controlled worldserver replacement, stop the world gracefully, install the matched payload, apply
the SQL, then start the world using its existing config and restore the launcher preference. Auth/MySQL stay running.
Startup must report `Encounter telegraphs initialized: 42/42 cosmetic combinations, helper 972800`. Restart WoW to
reload models and DBCs. The launcher's required specular-off setting remains in place.

## Source, authoring and evidence

`assets_work/create_assets.py` creates native M2/SKIN/BLP files; `library.py` defines the stable ID matrix and palettes.
The editable `assets_work/Telegraph_Library.blend` contains all 42 variants, packed textures, school-specific meshes,
separate non-export gallery labels, a 60-second timeline and repeating UV motion. The native generator remains the
export authority. Gallery layout offsets must never enter the exported models. The offline renders are art diagnostics,
not WoW screenshots or proof of terrain projection. Blender uses approximate additive material previews.

Evidence files include manifest.json (all per-root DBC/preimage hashes), asset_manifest.json, asset_validation.json,
animation_validation.json, data_validation.json, build_receipt.json, geometry_ctest.log, deployment_receipt.json,
archive_evidence, runtime_verification.json and live_spawns_validation.json. The latter records disposable-session GM
spawns/owned cleanup and timed despawn; no screenshot or gameplay-rendering claim follows from a packet test.

Geometry tests cover 1,553 rotated/scaled shape cases. Native parsers check all 42 models, texture references, array
bounds, SKIN indices, front-face winding and every vertex staying inside its shape. Animation checks cover uninterrupted
global-clock flow, a faint secondary pulse, continuing Danger rotation and positive alpha through 120 seconds. Exact
installed-file and startup tests are separate from appearance and performance.

## Native-client review and performance

Use a freshly restarted client to review circles at 5/10/15 yd, lines at 20/40 yd and cones at 10/20 yd, facing several
headings. Compare Danger against Soak for every school on bright grass and dark indoor stone. Let each effect last at
least 15 seconds to see several swirl/pulse cycles. Check normal-player visibility, floor/wall occlusion, perceived
boundary, cancellation/reset/owner death and ten to twenty overlapping markers. Do not accept a GM-only view as proof
of player visibility. Native brightness, blending, visual depth, slope clipping and raid frame time still need review.

There are zero emitters and dynamic lights. Each instance is seven/eight simple additive mesh batches with shared
256-level textures and small school silhouettes. Additional center and pulse layers add some overdraw; this revision
does not claim a measured live-client FPS cost. Keep active counts controlled and choose correct floor heights. The
library still deliberately separates warning art from the encounter's damage and timing logic.
