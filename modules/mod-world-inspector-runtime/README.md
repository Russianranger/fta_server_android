# World Inspector native runtime bridge

This module calls the current server's native terrain, liquid, static collision,
dynamic collision, Detour and PathGenerator APIs. It observes existing maps and
actors. It never loads a grid, spawns or moves an actor, updates a database, changes
GameObjects, or creates a map. It has no network listener.

The module is discovered by the normal AzerothCore module loader. It is disabled
by default. Build it with the server's existing module configuration, install the
matching worldserver, and explicitly enable its configuration during a planned
restart. An already running executable does not gain the module when source files
are added. Preserve the previous executable and configuration for rollback.

Create an absolute diagnostic queue directory outside server deployment and data
directories. Restrict its operating-system ACL to the worldserver account and
trusted local diagnostic operators. Set `WorldInspectorRuntime.Enable = 1` and
`WorldInspectorRuntime.QueueDir` in the matching module configuration. The adapter
uses the trusted local queue as its privilege boundary. Do not expose that folder
as a public share. No RA or SOAP service needs to be enabled.

## Protocol

The protocol is `world-inspector-runtime/v1`, module version `1.0.0`. Atomic client
writes publish `<request_id>.request.json`, where the ID is 32 lowercase hexadecimal
characters. The server claims it by renaming it to `.processing.json`, publishes
`.response.json` through a temporary-file rename, and preserves the original as `.completed.json`.
Rejected input is preserved as `.rejected.json`; failed processing is retained.
The client should preserve its request and response as evidence. A response already
present for an ID prevents replay. IDs must be fresh for every new observation.

`runtime.status.json` is a heartbeat, written every two seconds. It contains
`protocol`, `module_version`, `enabled`, `status`, `boot_id`, `server_id`,
`generated_at_epoch`, `data_dir`, `source_revision`, `build_hash`, `build_identity`,
`server_started_epoch`, `server_uptime_seconds`, capabilities and budgets. A stale
heartbeat is not proof that the current server can answer a request.
Heartbeat replacement removes the old file before renaming on Windows; a reader may
briefly see no heartbeat and must keep that readiness result unknown. New response
publication uses a fresh filename and does not replace an existing response.

Request example, with all coordinates and dimensions in server yards:

```json
{
  "protocol": "world-inspector-runtime/v1",
  "request_id": "c76a497d833c4843aa0a0ea5ad9fc701",
  "boot_id": "copy-current-heartbeat-boot-id",
  "created_at_epoch": 1790900000.0,
  "map_id": 0,
  "instance_id": 0,
  "phase_mask": 1,
  "spawn_mask": 1,
  "bounds": {"min_x": -6800, "max_x": -6400, "min_y": -3500, "max_y": -3100},
  "collision_height_yards": 1.5,
  "collision_radius_yards": 0.5,
  "actor": null,
  "points": [
    {"id": "p-start", "x": -6600, "y": -3300, "z": 150.5, "expected_floor_z": 150},
    {"id": "p-end", "x": -6580, "y": -3300, "z": 150.5, "expected_floor_z": 150}
  ],
  "paths": [{"id": "route-1", "from_sample_id": "p-start", "to_sample_id": "p-end"}]
}
```

The example timestamp and elevations are illustrative. Use current time and measured
coordinates. `boot_id` must match the current heartbeat; foreign or previous server
process requests are rejected. `points[].z` is an explicit reference Z; region integration supplies
the selected offline floor plus 0.5 yard. `expected_floor_z` is optional. Its presence
enables native/offline floor agreement within 0.5 yard. It does not certify every
triangle or the complete actor volume.

An actor may be `{"kind":"player","guid":123,"collision_height_yards":1.5,
"collision_radius_yards":0.5}` or use `"kind":"creature"`. A player GUID is the
character's low GUID; a creature GUID is its database spawn GUID. The creature must
resolve unambiguously in the requested live map. The actor is never relocated.
Its exact live phase and map must match the request. The requested height and radius
must match its native collision dimensions within 0.01 yard. Dimensions that exceed
the baked navigation profile leave actor reachability unknown.

Limits are 128 points, 32 paths, 512 serialized path points, 256 KiB per request,
1000 yards per rectangle side, and a request age of at most 300 seconds. Points must
fall inside the rectangle. Paths refer to points from the same request. Unknown,
duplicate, malformed and out-of-range fields are rejected. Default scheduling is
eight terrain queries and one path query per 100 ms, with a five millisecond soft
tick budget; an individual native query cannot be preempted.

## Output and interpretation

Replies echo the normalized request as `query` and identify map, instance, phase,
spawn mask, boot, build, data directory, start/completion timestamps and duration.
Each point retains its original `id`, `x`, `y`, `z`, `grid_loaded`,
`runtime_floor_z`, `terrain_z`, `dynamic_height_z`, native `liquid`,
`geometry_confirmed`, `dynamic_blocked`, headroom ray evidence and unknowns.
The nested `terrain` also records area, outdoors, static/native floor and liquid.

Each path retains original endpoint evidence IDs and exposes
`native_detour_reachable`, `pathgenerator_accepted`, `runtime_reachable`,
`actor_reachable`, `dynamic_blocked`, `native_static_blocked`, and the raw
`native_detour`, `actor_path`, `dynamic_collision` objects. Detour records statuses,
polygon references, tile identities, profile bounds, corridor completeness, endpoint
snap distances, route grid coverage, cross-tile status and diagnostic path points.
Corridor entries are capped at 128 and explicitly marked if truncated.

Native Detour uses a ground filter and the existing mesh/query, including links
between loaded tiles. A full corridor is separate from dynamic/static ray clearance.
Absent polygons, incomplete corridors, budget exhaustion, disabled pathfinding,
unloaded route grids and missing actors stay `null`, with reasons. They are not
reported as proven walls or unreachable terrain. Off-mesh links require additional
movement validation and do not gain a ground runtime claim.

PathGenerator uses the real actor and the core's explicit-start overload, without
changing its position. Its smooth path enables slope checks. Shortcut, incomplete,
no-path, non-MMAP, short or far-from-polygon results cannot become actor reachable.
All currently loaded native mesh tile bounds must have loaded terrain grids before
PathGenerator runs: its normalization calls terrain APIs that would otherwise create
grids. Flying, falling, transported or ignore-pathfinding actors remain unknown for
ground walking. Actor state changes during the request invalidate all actor claims.

Collision diagnostics use native static and dynamic segment rays at three heights
and center/left/right radius offsets, plus point headroom rays. A hit provides a
measured obstruction. A clear finite ray set does not prove an exhaustive swept
capsule or guarantee locomotion. `runtime_reachable` and `actor_reachable` describe
the bounded computational diagnostic only. They are not an observed in-game walk.

Requests span multiple world ticks. Start/end timestamps and the boot ID matter;
the reply explicitly sets `atomic_world_snapshot = false`. Dynamic objects may
change during or after the observation. Do not cache these results as current world
state, and retain pending visual/traversal comparisons before wider exploration.

Optional `paths[].candidate_id` is retained in the normalized query and path result.

Module source identity is reported through the executable's GitRevision. The
compatibility field `build_hash` explicitly has `build_hash_kind = source_revision`;
it is not the executable's binary digest. All responses have `read_only = true`. A binary
built from a dirty checkout requires its external build manifest/hash as well; a
GitRevision alone cannot prove the exact contents of uncommitted source.
