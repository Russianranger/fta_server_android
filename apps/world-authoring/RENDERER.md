# Renderer

The installed detailed receipt is `research\RENDERER-PROVENANCE.md`.

The headless Blender renderer imports the real WMO root and every declared group, M2 first-SKIN static geometry,
native diffuse BLP textures, UVs and WMO source normals. M2 meshes use Blender-derived normals.
Reference doodads use an explicitly recorded MODS selection.
Stock archive priority is patch-3, patch-2, patch, lichking, expansion, common-2, common, highest first.
Custom client patches are excluded from this reference profile.

Each copied source file is hash-checked before and after rendering. The worker fingerprint is captured before launch,
verified by Blender at startup and completion, and echoed into the receipt. Fixed camera poses, image hashes,
engine/version, missing assets and warnings accompany every render.

Synthetic inspection lighting and Blender diffuse shaders omit native fog, baked WMO illumination, special shader
passes, particles, animation, replacement skins and water. These limitations are explicit in the receipts.
Collision-only material-255 triangles are absent from visible meshes and remain available in geometry measurements.
Native traversal, actor movement and dynamic object collisions are separate validation gates.

Use `render_cave.py treatment`, `base` or `scene`; each has `--help`. Treatment regeneration rejects a changed cave
source, archive precedence or fixed camera poses. Supply a new isolated output directory to retain previous revisions.
The selected cave has six measured views; initial revision one has the original five views and no focal-detail capture.

Thirteen executed boundary/smoke checks are retained at `research\renderer_smoke_checks.py`, including Blender rejecting
a corrupted copied-asset checksum before import. A source CLI smoke render produced six small test images with no
missing assets or warnings. The inspected full-resolution gallery captures have separate receipts.

The geometry uses a canonical unassigned world origin. No live server, SQL migration, C++ build, ADT export,
client archive write or map publication is performed by this renderer.

Donor props can use `material_override`, with a local texture and required SHA-256, plus `uv_transform` or a hashed
`vertex_uv_override` file. The worker applies the edit to a separate mesh/material instance. Source M2/SKIN/BLP bytes
remain unchanged. Derived inputs are checked before and after rendering, with their original paths and recipe retained.
Prior and current renderer code versions are archived by SHA-256 under `research\renderer-versions`.

Selected cave surfaces support `wmo_material_overrides`, either a native material-ID map or a list with `material_id`.
Each row requires `texture_local_path` and `sha256`, with optional `source_diffuse_member`, `source_diffuse_sha256`
and `uv_transform`. Inputs and snapshots remain beneath `cave-lab` and are hash-checked before and after rendering.
The override changes only the selected material's diffuse and Blender UV loops; shared mesh vertices are unchanged.
The worker retains original source triangle indices, checks all geometry positions and raw MONR vectors, and confirms
unselected material bindings and UVs remain native.
It rejects nonneutral global `cave_tint` alongside per-material edits.
Receipts retain complete per-material source/applied loop UV JSON, hashes, bounds, triangle counts, native bindings and
the actual connected diffuse image. Up to 64 material IDs and 100,000 edited loops are supported per bounded cave.
Exact native MONR vectors remain in a `source_wmo_normal` point attribute. Blender's imported custom-normal encoding
can approximate their directions; measured angular deviation is reported separately. Actual imported loop normals
are checked for equality before and after the surface edit. This verifies preservation without claiming client shading.
