# WarcraftXL UI Tracker bridge

Native AzerothCore replacement for `WXL-UI-Tracker/server/livescripts.ts`.
No TypeScript service is shipped or required. It uses the normal 3.3.5a
addon-message channel rather than custom client opcodes, validates the requested
quest against the player's 25-slot quest log, and resolves marker/objective data
from AzerothCore's loaded world data.

The creature/gameobject spawn index and item-to-loot-creature index are built
once at server startup (and rebuilt on a config reload). Kill-credit and
difficulty-template aliases are expanded so the objective IDs match the base
creature entries visible to the client. Requests do not query the database.

Protocol prefix: `WXLTRK1`. Client requests are `HELLO`, `SELECT`, `CORPSE`, or
`CLEAR`; replies are `CAP`, `DATA`, `CORPSE`, `CLEAR`, or `ERROR`.

The bridge clears stale state on map changes, ignores failed/abandoned quests,
limits objective-ring entries and addon payload length, filters static spawns by
map, phase, and difficulty, and only returns a corpse marker on the current map.
If unusually long custom entry IDs or coordinates would exceed the 3.3.5a addon
message limit, the response trims only the trailing ring entries until it fits;
the nearest marker target is retained.

No SQL migration is required. Rerun CMake so AzerothCore discovers the new
module, rebuild `worldserver`, and copy the generated module config if local
overrides are wanted.
