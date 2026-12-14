# Cindervein Foundry: generated native dungeon prototype

All reusable tools, editable designs, source receipts, native files and diagnostic renders live beneath
`G:\WoW Stuff\Tools-master\World Authoring`. Generated revisions remain isolated and immutable.
Deployment is a separate explicit step, with matching client/server registration and rollback evidence.
The request to generate a new dungeon begins a separate experiment after the earlier cave authoring study.

The map has an entrance gallery, checkpoint encounter space, ore-handling gallery, maintenance recess and final
forge chamber. Its shell is original geometry with a continuous floor, offset passages, chamfered rock boundaries
and a varied ceiling. Props have measured Blizzard model envelopes, deliberate task clusters and individual purposes.
Protected route and combat reserves are measurements of the generated construction; they are not actor paths.

The native payload uses WDT version 18 and WMO version 17. One connected indoor WMO group contains the shell,
collision faces and BSP references. MODD carries the actual decorative model poses; MOLT carries authored lights.
Stock BLP and M2 dependencies retain their original asset paths and hashes. This bounded WMO-only map has no ADTs.
One group avoids unproved portal/PVS generation and is an explicit optimization limit of the prototype.

Map ID 900 and normal five-player difficulty record 940 were checked against all 33 installed client archives,
server DBCs and the live world database. Registration is staged separately; existing rows and strings are retained.
The `instance_template` insertion is guarded. No encounter scripts or creature spawns are
included. Encounter names describe intended use of the spaces.

## Cached inspection

```bat
Run-Python.cmd inspect_dungeon.py overview
Run-Python.cmd inspect_dungeon.py overview --full
Run-Python.cmd inspect_dungeon.py saved --kind dungeon-v2-plan
Run-Python.cmd inspect_dungeon.py report --id SAVED_ID
Run-Python.cmd inspect_dungeon.py report --id SAVED_ID --full
Run-Python.cmd inspect_dungeon.py evidence --report SAVED_ID --limit 20
Run-Python.cmd inspect_dungeon.py evidence --report SAVED_ID --id FEATURE_ID
```

Default responses read concise checksummed summaries and SQLite indexes. Full snapshots and individual measured
features require explicit drill-down. The saved plan, mesh, export, source dependency hashes, visual critiques and
native validation receipts are indexed separately. Rebuilding the gallery does not rerender or derive geometry.
If one source ID appears in separate contexts, drill-down retains each original record and its JSON path.
Conflicting definitions within the same named collection are rejected.

```bat
Run-Python.cmd package_dungeon.py
```

## Adjust and regenerate

Copy the latest accepted `dungeon-plan.json` to a new proposal. Edit region polygons, passage centerlines,
object transforms, cameras or fixtures deliberately. Geometry content determines its identity. Source bounds and
floor probes are recomputed for changed object poses, so stale placement measurements cannot certify an edit.
Use `--ground` only when the intention is to reseat objects on the changed floor.

```bat
Run-Python.cmd generate_dungeon.py prepare --plan "dungeon-lab\my-proposal.json" ^
  --palette "dungeon-lab\verified-native-palette.json" --output "dungeon-lab\my-revision" --ground
Run-Python.cmd generate_dungeon.py export --design "dungeon-lab\my-revision\dungeon-native-design.json" ^
  --output "dungeon-lab\my-revision\native-export"
Run-Python.cmd generate_dungeon.py render --plan "dungeon-lab\my-revision\dungeon-plan.json" ^
  --export-receipt "dungeon-lab\my-revision\native-export\export-receipt.json" ^
  --output "dungeon-lab\my-revision\capture-pass-01"
```

Outputs require fresh directories. Accepted native versions and captures are immutable. `prepare` uses cached
source measurements; export and rendering use an explicit stock client archive profile and verify actual dependencies.
The renderer reimports the exported WMO and its embedded model poses. The top-down view removes only the roof
material in Blender and adds a documented inspection light. Player-height views retain the closed native roof.
Every frame records its fixed camera, source checksums and evidence IDs.

For an edited export, run the same bounded native validation chain with an independently staged Map.dbc:

```bat
Run-Python.cmd generate_dungeon.py validate ^
  --export-receipt "dungeon-lab\my-revision\native-export\export-receipt.json" ^
  --staged-map-dbc "dungeon-lab\delivery\client-payload\DBFilesClient\Map.dbc" ^
  --output "dungeon-lab\my-revision\native-validation"
```

The cached `native-guards\0002035.map` is a byte-exact stock preflight dependency for the installed MMAP tool.
It is not dungeon terrain and is explicitly excluded from generated and delivered server map files.

Package only the native WDT/WMO payload in a new client archive:

```bat
Run-Python.cmd generate_dungeon.py patch --payload "dungeon-lab\my-revision\native-export\native-payload" ^
  --output "dungeon-lab\delivery\patch-X.MPQ"
```

The installed native StormLib writer preserves complete archive member paths. It creates a new MPQ v1 archive,
then independently reopens and hashes every member. The installed warcraft-rs create command flattens paths and
therefore is not used to construct this client patch.

Client registration DBCs belong in the existing **Patch-I.mpq**, retaining all other members.
Do not put Map.dbc or MapDifficulty.dbc in patch-X, where they could mask later Patch-I updates.
The initial revision03 deployment synchronized the two DBC members and geometry-only patch-X
into ChromieCraft, From_The_Ashes_Client and From_The_Ashes_Client_Updates. Matching server DBCs,
VMAP/MMAP files and SQL were synchronized to Dinklepack and both G: repack directories.
The live server's console lookup confirmed map900 after restart; actor traversal remains pending.
Receipts and reusable deployment helpers are in `dungeon-lab\deployments\live-map900-20261002`.

Revision04 repairs the native client chunk-order contract: optional MOLR and MODR arrays precede
MOBN, MOBR and MOCV, matching two measured Blizzard caves and the
[pywowlib WMO writer](https://github.com/wowdev/pywowlib/blob/master/wmo_file.py).
ID-based readers had accepted the previous order; the native crash dump instead showed light references
where collision face references belonged. All subchunk payloads and all 15 generated server VMAP/MMAP
files are byte-identical. Only the group chunk order and three deployed geometry archives changed.
The 177-test suite covers rejection of the old order and all four light/doodad presence combinations.
Client crash regression and ordinary walking remain pending a fresh client login.

The construction overview retains its historical diagnostic state. Current activation and revision04
evidence have separate immutable SQLite reports; default queries return concise summaries:

```bat
Run-Python.cmd inspect_dungeon.py saved --kind dungeon-v2-activation
Run-Python.cmd inspect_dungeon.py saved --kind dungeon-v2-order-repair
```

`activation-current.json` in the deployment directory identifies current client hashes, the running
server PID, native map lookup, repack ZIP and indexed report IDs. Original deployment receipts and
earlier deliveries remain preserved. The ready client update directory is
`G:\From_The_Ashes_Client_Updates`; the server ZIP is `delivery\Cindervein-Foundry-Repack-Update.zip`.

## Native and gameplay boundaries

Binary readback and independent WMO/WDT parsers establish format checks. The installed AzerothCore extractor chain
is exercised in a separate fixture with an explicitly reduced map list. These results have saved logs and hashes.
Final generated navigation and collision artifacts, where available, are identified in the delivery receipt.
Fixture-only files used to satisfy tool startup checks must never enter the delivered map payload.

Images and static envelopes do not establish native client shading, visibility, dynamic collision or actor reachability.
Actual player walking, NPCBot paths, doorway clearance, ceiling occlusion and combat still require the new map to be
loaded in a native test client and server. Outdoor entrance, death/corpse behavior, minimap and instance progression
are further authoring work. The earlier Badlands walking observations are a separate pending task.

The generated map requires ordinary native server map data after deployment. World Authoring, Python and
WorldInspectorRuntime are authoring/diagnostic tools and are not repack runtime dependencies.
No worldserver build is required by these Python tools or native map exports.
