# Deferred NPCBot movement regressions

Generate the harness using:

```text
python apps/tests/npcbot_movement/generate_movement_test.py --output <temp>/movement_test.cpp
```

Compile the result as C++20 with `src/server/game/AI/NpcBots` on the include path;
run it with assertions enabled. The generated file contains the production queue
and sequence-start methods and includes the actual movement-token implementation.
Minimal game objects and a deterministic event queue provide controlled runtime state.

Cases cover staggered starts, a newer formation replacing an old route, repeated STAY,
FULLSTOP, owner logout/change, map/instance/phase changes, teleport, death, encounter
reset, boss disappearance/death/combat exit, tank changes, crowd control and range.
The normal multi-step route verifies that internal movement commands preserve the
remaining sequence. Server event processing, pathfinding and encounter gameplay still
need a full build and in-game checks.
