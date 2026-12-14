# Selected cave: measured geometry and coordinate evidence

This study reads `World/wmo/Dungeon/MD_Goldmine/MD_Goldmine_1Room.wmo` and all five source groups.
The selected stock member resolves to `G:\WoW Stuff\ChromieCraft_3.3.5a\Data\common-2.MPQ`.
Its root-member SHA-256 is:

`4c5045c5c69b05c57a9bd9ec21dd8c1f7011a4aa640774d077a28a5e7e5a07d3`

The explicit stock archive precedence is patch-3, patch-2, patch, lichking, expansion, common-2, common.
Each group retains its own member hash and original triangle indices. Source files are read only.

## Definitive measurements

Definitive report ID: `cave-geometry:16b59fd37cc347201ff6a0cbeda859e2`.
Artifact root: `G:\WoW Stuff\Tools-master\World Authoring\cave-lab\geometry`.
The complete report is `final\cave-geometry-16b59fd37cc347201ff6a0cbeda859e2.json` under that root.

The actual MOVT geometry spans 106.104 by 65.011 by 27.554 WoW yards in canonical server coordinates:
X -45.675 to 60.429, Y -26.547 to 38.464, Z -4.387 to 23.167.
The source root bounds used for render framing are slightly larger than these measured vertex bounds.
The study contains 8,167 vertices, 9,190 source triangles and 1,700 triangles selected by the native VMAP
collision predicate. It classifies 467 upward floor candidates, 1,014 walls or steep surfaces and 219 ceilings.
Collision-only faces remain in physical measurements even when omitted from visual rendering.

At the configurable 35-degree floor limit, shared-edge matching yields 34 geometric floor islands.
The largest island has 357 triangles across all five groups and 1,690.389 square yards of projected floor.
Its evidence ID is `floor-island:234b5abcd3c938e2f167d898`.
The four-yard raster contains 131 floor samples; none of those samples fails the 2.5-yard headroom check.
This sampled result does not certify clearance between samples or around embedded objects.

| Measured interior subset | Floor samples | Sample XY extent | Projected main floor | Interpretation |
| --- | ---: | --- | ---: | --- |
| group 0, left10 | 23 | 28 by 16 yards | 383.750 square yards | Possible secondary interior space |
| group 1, new04 | 15 | 16 by 16 yards | 256.575 square yards | Possible secondary interior space |
| group 3, interior02 | 13 | 16 by 16 yards | 184.830 square yards | Possible secondary interior space |
| group 4, mini_end | 36 | 24 by 24 yards | 581.339 square yards | Possible primary chamber |

These subsets are render partitions, not established room boundaries. Four visibility portals connect groups;
the outdoor/indoor link provides one possible entrance. Portals do not establish physical passage or navigation.
Eight disconnected elevated surfaces are possible ledges; jumping, external terrain and native access are unknown.
Thirty conservative placement candidates passed a one-yard radius, 2.5-yard height static envelope check.
Every interpretation and candidate retains confidence, supporting measurements, triangle/sample IDs and unknowns.
The full interpretation is `Goldmine-1Room-geographic-interpretation.json`.
`cave-floor-diagnostic.svg` retains feature IDs in its SVG elements; it is a diagnostic projection.

## Coordinate boundary

Canonical server X/Y are horizontal and Z is height, in WoW yards. Noggit X/Z are horizontal and Y is height.
With `mid = 32 * (1600 / 3)`, the sole position conversion is:

```text
server_to_noggit(X, Y, Z) = (mid - Y, Z, mid - X)
noggit_to_server(X, Y, Z) = (mid - Z, mid - X, Y)
model_local_to_server = diag(-1,-1,1) * Rz(ADT.y) * Ry(ADT.x) * Rx(ADT.z) * scale + server_origin
```

The isolated scene uses origin (0,0,0), ADT rotation (0,0,0) and scale 1, so a raw WMO vertex becomes (-x,-y,z).
Rotation triples retain their ADT convention; applying the position conversion to Euler angles would be wrong.
MCNK terrain header positions already use server bases, unlike MDDF/MODF placement positions.
Native float constants can differ slightly from the tool's double-precision midpoint at distant coordinates.

The coordinate manifest records source paths and SHA-256 receipts from `VMapMgr2.cpp`, extractor `wmo.h`,
`adt.h`, `model.cpp`, `wmo.cpp`, `ModelInstance.cpp`, G3D `Matrix3.cpp` and installed Noggit vector documentation.
All eight local receipts were rehashed and matched during final review. Round-trip and rotation tests exercise
the same converter used by measurements and rendering, including positive and negative positions.

## Exact fixed capture poses

All six views use a 24 mm lens. Eye and target values below are canonical server X/Y/Z yards.
Their floor, ceiling, wall and static sight-segment measurements are in `Goldmine-1Room-camera-measurements.json`.

| View | Eye | Target |
| --- | --- | --- |
| entrance | (-30, -6, 1.948) | (-20, -4, 1.99) |
| passage | (-20, -4, 1.99) | (-12, -2, 0.7) |
| bend | (0, 4, 1.243) | (2, 12, 1.273) |
| chamber_entry | (30, 24, 2.33) | (48, 24, 3.05) |
| chamber_reverse | (48, 24, 3.05) | (36, 24, 1.99) |
| focal_detail | (46, 25, 3.0450658055769044) | (44, 15, 2.30619010435515) |

The exact focal target is its measured floor plus 1.0 yard. The earlier plus-1.5 proposal is an explicitly
unrendered alternate and must not be attached to the existing PNGs. All six tested static render-triangle
segments are clear; texture transparency, embedded doodads and dynamic occluders remain outside that query.
The pose source is `cave-lab\base\focal-inspection-scene.json`, with SHA-256:

`ba50e1f3ac9a55fc69c53e52e4eafcbe6146b42203297123e1750c56f46fc619`

## Persistence, retrieval and limits

Every `read_cave` call freshly reads and hashes the root and group members before deriving or reusing results.
The exact cache key includes source provenance, missing groups, placement, all measurement settings and frozen
implementation, coordinate and reader hashes. Checksummed envelopes use atomic replacement; changed code during
an analysis rejects cache reads/writes. Corrupt envelopes trigger measurement again. The definitive cache is under
`final\analysis-cache`, in:

`e185b0a48d0adf7fec415ab171ce4c8d4d7db921408ba3a3602e78c998883896.json`

`inspect_cave.py saved --kind cave-analysis` returns concise local-store IDs. Use `report --id STORE_ID` for a
summary, `evidence --report STORE_ID --id EVIDENCE_ID` for a checksummed record, or `report --id STORE_ID --full`
for the complete snapshot. Store IDs identify immutable serialized artifacts and differ from geometry report IDs.
Triangle IDs include their group member hash, group index and original triangle index. Floor samples and camera
receipts reference these IDs, preserving drilldown without repeatedly returning entire meshes.

The 56 focused geometry, coordinate and ADT metric tests passed. They cover collision flags, stacked floors,
overhangs, partial geometry, transforms, texture alpha decoding, changed dependencies and cache corruption.
Static mesh connectivity, sampled envelope checks and synthetic inspection images establish geometric evidence.
Native Detour, runtime liquid, dynamic collision, actor-specific traversal, embedded doodad collision and actual
combat remain unverified for this isolated cave. No map placement, world database change or original asset write
is part of this laboratory. Disconnected geometry is never reported as proven inaccessible.
