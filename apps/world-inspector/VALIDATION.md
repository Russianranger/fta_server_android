# Runtime validation milestone, version 0.3.0

Validation resumed on 2026-10-01 after the earlier Computer Use stop.

- All 271 Python source tests passed again. These cover native protocol freshness,
  actor/profile uncertainty, dynamic blockage, evidence persistence, cached derivations,
  semantic evidence, and diagnostic rendering alongside the earlier checks.
- The native module was compiled and deployed through the coordinated server build.
  The live bridge returned loaded-grid terrain/liquid measurements and the actual
  Deydrel player profile. A GM profile taller than the baked navigation dimensions
  remains actor-reachability unknown; it is not accepted as normal-player proof.
- Three bounded Badlands diagnostic surveys are saved: central Badlands, Kargath,
  and Lethlor, each 400 yards square. Their original runtime coverage is unknown.
  Reports retain that state and do not claim an in-game comparison.
- Diagnostic HTML and PNG features retain evidence identifiers. They represent
  sampled data; they are not authoritative geometry or a rendered game scene.
- Default responses provide concise summaries and stable report identifiers.
  Explicit evidence queries use the persisted index. Static cache reuse requires
  matching inputs, implementation and source identity; runtime queries stay fresh.

The statically linked adapter defaults to disabled. The distributed config has
`Enable = 0`; external Inspector/Python files and its queue are not server runtime
dependencies. The enabled local configuration is excluded from repack distribution.
Disabled startup does not create or poll the tool queue. Missing optional module
configuration uses defaults under this deployment's normal configuration policy.

Detailed artifacts and logs are retained outside the server/client deployment:
`G:\Codex_Workspace\runtime-region-20261001`.
Installed surveys are in
`G:\WoW Stuff\Tools-master\World Inspector\reports\region-runtime-20261001-static`.

Repository-wide C++ and SQL checks have existing unrelated failures; this milestone
does not claim a clean global lint result. No world database rows or client map
assets were modified by the Inspector.

Remaining verification: fresh native routes across the three normally loaded
regions, compatible actor paths, and observed walking/visual comparisons in game.
No diagnostic survey is marked `in_game_compared` until observations are recorded.
Full-zone exploration remains disabled.

---

# Validation record — 2026-10-01

## Region Understanding milestone, version 0.2.0

The point operation is preserved. The new region operation was exercised on map 0,
Badlands, center `(-6600,-3300)`, a 400 × 400-yard rectangle: X `-6800..-6400`,
Y `-3500..-3100`, phase/spawn masks 1. The proving query explicitly uses a
1.5-yard-high, 0.5-yard-radius actor and a 20 × 20-yard footprint.

- 147 automated tests pass, including the original point/data checks and analytical
  terrain, segmentation, adaptive budget, occupancy, footprint and cache cases.
- 17 real-data acceptance checks pass: cold/warm surveys, fresh DB queries on both,
  unchanged source hashes, conserved cell density counts, bounded sampling,
  multiple fully sampled footprints, evidence references, actor-profile rejection,
  unavailable DB handling and no native-reachability overclaim.
- The proving survey used 946 unique observations and returned five spatially
  distinct footprints. Each checks 49 lattice points including edges/corners and
  the actor margin. A warm run reused all 946 static observations.
- Sampled MAP elevation ranges from approximately 229.4 to 402.8 yards, with an
  area-weighted mean around 268.5. Local ground support is estimated at 80%, with
  14% unresolved. Water coverage is estimated at 0%, with 14% unresolved.
- The rectangle contains 71 recorded creature origins and 42 GameObjects,
  13 configured patrol route overlaps, 10 structural clusters and one service
  cluster hint. No objective-population relation was found by the available
  adapter; this does not establish absence of collection or scripted quest use.
- The baked MMAP height/radius/climb are 1.5789473/0.5263157/1.0526315 yards.
  A separate query with the default 2-yard actor is conservatively rejected.
- Cache tests cover MAP/VMAP/MMAP/DBC source edits, preserved timestamps,
  added/deleted files, query/mask changes, implementation identity, corruption,
  source drift, payload checksums, containment and atomic-write rollback.

Reproduce the acceptance run with the installed `validate_region.py --output`
and an external directory. Reports, acceptance JSON, cache and raw point/content
evidence are preserved at:
`G:\Codex_Workspace\region-understanding-20261001\final-acceptance`.
The previous installed tool is backed up at:
`G:\Codex_Workspace\region-understanding-20261001\rollback-tool-0.1.0`.
Installation paths and before/after SHA-256 checks are recorded in
`G:\Codex_Workspace\region-understanding-20261001\installation.json`.

Both required repository linters exit 1 on existing, unrelated files. The C++
log has 252 diagnostics across 97 files. The SQL log has 1,736 diagnostics across
74 files and 1,867 historical-directory findings. Neither reports a World
Inspector file. Full logs, exit statuses, counts and hashes are stored in
`G:\Codex_Workspace\region-understanding-20261001\lint`.

**Remaining gate:** no in-game comparison or footprint walk was performed. WoW
was not running during inspection, and this session has no native game-control
surface. Native Detour reachability, live collision, scripted use and visual
road/cave/settlement identity are also unverified. The report records these
limits and keeps full-zone autonomous exploration disabled. No server build,
restart, client edit, C++/SQL change or database-row mutation was performed.

The following record describes the earlier point milestone.

The first milestone was checked against the active deployment's extracted files
in `F:\Desktop\Dinklepack\Data` and read-only `acore_world` queries using its
`configs\worldserver.conf`. Process inspection confirmed the running executable
at `F:\Desktop\Dinklepack\worldserver.exe` with that explicit configuration.
The startup log recorded MAP/VMAP loading and enabled height/LOS/indoor checks.

## Passed checks

- 60 automated tests, including independent analytical terrain planes and transforms,
  extracted binary fixtures, and installed-data geometry checks.
- 13 real coordinate reports across maps 0, 1, 530, 571, 34, 36 and a missing-map case.
- 14 real-data acceptance checks covering cave/terrain separation, water, steep ground,
  stacked floors, an elevated city, a terrain hole, global WMO maps and explicit unknowns.
- Live database access used read-only transactions and parameterized bounded queries.
- Installed command and JSON-lines smoke checks returned coherent reports.
- A JSON-lines `place` request was rejected; no modification operation exists.
- Installation SHA-256 comparison verified every copied source/tool file.
- Scoped formatting and diff whitespace checks passed.

The map inventory lists 137 DBC map entries and physical source files for 108 map IDs.
This is an availability inventory, not exhaustive successful inspection of every tile.
MAP v9, VMAP 4.8 and MMAP v20/Detour v7 with 64-bit references are supported;
incompatible or unavailable formats return explicit uncertainty.
Missing VMAP tile files may represent empty tiles or incomplete extraction. Without
a trusted coverage manifest/native query, absence conclusions remain conservative.

Independent stored-spawn comparisons gave these physical results:

| Location | Terrain Z | Collision floor Z | Stored spawn Z |
| --- | ---: | ---: | ---: |
| Badlands ridge | 267.42960 | — | 267.53000 |
| Goldshire inn | terrain hole | 56.96256 | 57.04590 |
| Fargodeep cave | 39.04038 | 3.03179 | 3.03206 |
| Dalaran | 163.58031 | 647.54641 | 647.63000 |
| Deadmines | 302.16519 | 55.59773 | 55.68110 |

Stored spawn Z commonly includes a small offset. These comparisons corroborate
the offline parser; they do not establish live `GetHeight` or movement parity.
The steep Badlands ridge is reported as a physical terrain contact and fails the
50-degree usable-floor screen. Ordinary Badlands ground at `(-6600,-3300)` returns
terrain Z `241.937` and matching local ground navigation support.

Full JSON reports, `map_inventory.json`, `validation.json` and installation hashes
are in `G:\WoW Stuff\Tools-master\World Inspector\reports`.
The external work/evidence copy is `G:\Codex_Workspace\world-inspector-20261001\reports`.

## Repository-wide checks and remaining gates

The existing C++ and SQL lint scripts were also run. Both returned failures in
unrelated existing repository files. C++ failures included formatting, type/helper
and qualifier checks; SQL failures included DELETE/INSERT safety, semicolons,
backticks and directory checks. The SQL script required Python UTF-8 mode after
an initial Windows console encoding error. Console output was truncated; exact
violation counts and saved full logs are unavailable. This delivery changes no
C++ or SQL files and does not claim that the dirty repository's global lint passes.

No AzerothCore configure/build, executable replacement, server restart, client
patch, or database-row modification was performed.

Still unverified: live dynamic collision, full native WMO group resolution,
complete cross-tile Detour/actor paths, actual player/NPC movement, in-game visual
placement, road/open-space classification and any world-editing workflow.
The next step is the read-only native/runtime query adapter and controlled
in-game comparisons described in `SOURCE_SURVEY.md`.
