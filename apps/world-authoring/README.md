# World Authoring: isolated cave and dungeon laboratories

Installed tool: `G:\WoW Stuff\Tools-master\World Authoring`.
The new generated dungeon is **Cindervein Foundry**, an isolated WMO-only instance prototype.
Open `dungeon-lab\Cindervein-Foundry.html` for its native roundtrip views and saved evidence.
See [DUNGEON.md](DUNGEON.md) for regeneration, native exports and testing boundaries.
The existing cave laboratory remains available with its original revision history.
Open `cave-lab\Cave-Lab.html` for side-by-side fixed views, revision history, placement purposes and evidence.
The local HTML uses no network service. The adjacent PNGs, JSON, SQLite evidence index and Blender scenes stay local.

The selected Blizzard cave is `World/wmo/Dungeon/MD_Goldmine/MD_Goldmine_1Room.wmo`.
Three treatments use the same original cave geometry: abandoned mine, Dark Iron hideout and cult ritual cave.
Editable scene JSON contains position, rotation, scale, cluster, purpose, protected space and evidence for each prop.
Every render copies stock source assets into an isolated output directory; it never writes an MPQ or the original WMO.

## Inspect persisted evidence

Run these commands from the installed tool directory. `Run-Python.cmd` uses the local bundled Python unless
`WORLD_AUTHORING_PYTHON` names another interpreter with NumPy and Pillow installed.

```bat
Run-Python.cmd inspect_cave.py overview
Run-Python.cmd inspect_cave.py saved --kind cave-analysis
Run-Python.cmd inspect_cave.py report --id CACHED_ARTIFACT_ID
Run-Python.cmd inspect_cave.py evidence --report CACHED_ARTIFACT_ID --limit 20
Run-Python.cmd inspect_cave.py evidence --report CACHED_ARTIFACT_ID --id MEASURED_FEATURE_ID
```

Default responses contain concise summaries and stable IDs. `report --full` explicitly retrieves the complete snapshot.
Evidence queries seek directly to a checksummed record instead of rereading all geometry.
The geometry cache verifies source members, coordinate implementation, reader implementation and measurement settings.
Changed inputs produce new analysis identities. Historical failed scenes and captures remain available for comparison.

## Regenerate an adjusted treatment

Copy a revision JSON to a new editable proposal. Change deliberate placements or lights while retaining the evidence
and purpose. Use a new output directory so the inspected previous revision remains intact.

```bat
Run-Python.cmd render_cave.py treatment --help
Run-Python.cmd render_cave.py treatment --client-data-dir "G:\WoW Stuff\ChromieCraft_3.3.5a\Data" ^
  --design "C:\your-work\adjusted-scene.json" --base-scene "cave-lab\base-neutral\scene.json" ^
  --output "cave-lab\your-new-revision"
```

The renderer uses the installed Blender and the verified 64-bit StormLib DLL. Its reader uses an explicit stock
3.3.5 archive profile; custom client patches are not silently included. The archive reader is part of this tool;
the sibling World Inspector is discovered for provenance. An AzerothCore process, database,
WorldInspectorRuntime module or server restart is unnecessary.

Render output includes PNGs, an editable `.blend`, source readback hashes, fixed cameras, omitted rendering features
and a captured worker fingerprint. Re-run physical checks with `critique_treatment` when changing prop transforms.
Rendering alone does not establish clearance. The current scenes retain this distinction in their validation records.

## Rebuild the gallery and evidence index

```bat
Run-Python.cmd package_cave_lab.py ^
  --geometry "cave-lab\geometry\final\cave-geometry-16b59fd37cc347201ff6a0cbeda859e2.json"
```

This verifies saved captures and design hashes and indexes the existing results. It does not extract or render again.
`cave-lab\package-receipt.json` identifies the definitive geometry, evidence store, gallery and manifest.
`CAVE_ANALYSIS.md` describes measurements and coordinate proof. `RENDERER.md` documents rendering limitations.

## Validation boundary

The isolated cave uses an unassigned map and canonical world origin, with source WMO coordinates converted into
Noggit and AzerothCore frames. No ADT, terrain, live map, world database, client archive or server deployment
is published.
Floor, wall, ceiling and prop-envelope checks establish geometric plausibility, with finite sampling limits.
Native Detour paths, dynamic collisions, actor-specific traversal and actual combat remain unverified for this scene.
Images use synthetic inspection lighting and static source meshes; they are diagnostics, not collision authority.

Terrain generation remains outside this cave experiment. The earlier Badlands runtime task still requires actual
walking observations; visits alone do not establish traversability.

Custom UV textures and donor models are supported through separate derived assets. The revised Dark Iron supply chest
uses native donor geometry, a generated forged-metal hammer panel, and a measured 2% inset of its original UVs.
Its original M2, skin and diffuse BLP are retained. The recipe records all 20 source and adjusted UVs, prompts
and hashes.
The chest surface is authored material art; it is not presented as an original Blizzard texture.

`material_override` supplies `texture_local_path` and `sha256` in a placement. `uv_transform` supplies scale, offset,
`rotation_degrees` and pivot; an explicit hashed native-vertex UV file is also supported.
These edits affect derived Blender
meshes and materials. They do not modify source model bytes. Use one UV edit method per prop and keep inputs under
the isolated tool's `cave-lab` directory. The worker verifies derived inputs before and after rendering.

`wmo_material_overrides` maps native cave material IDs to hashed diffuse files and optional `uv_transform`.
It edits only selected material bindings and their Blender UV loops. Unselected materials, original vertex positions,
triangle indices and raw WMO normals are checked for preservation. Imported Blender normals remain unchanged across
the edit; their encoding can slightly approximate native directions. Global cave tint must remain neutral when
using these edits. Detailed per-material UV readback files and source/applied image hashes accompany each render.

## Dependencies and checks

Python 3.12 with NumPy and Pillow; Blender 3.4.1; a matching local 3.3.5 client; 64-bit StormLib.
No C++ build or SQL migration is required. Source tests:

```bat
Run-Python.cmd -m unittest discover -s tests -v
```

The install manifest records matching source and installed code hashes. Research, assets and render caches are
kept under the installed tool directory and are excluded from source control.
