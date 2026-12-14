# Instance encounter cache regression

Compile `cache_test.cpp` as a standalone C++20 program, placing this directory first on the include path,
followed by `src/common/Utilities` and `src/server/game/AI/NpcBots`. The test uses the actual DataMap and
NPCBot cache implementation with a minimal Map owner. Do not link this Map stub into the server.

It checks independent instances, per-encounter reset, retained generation numbers, independent concurrent
map updates, and destruction on map unload. It does not simulate encounters or prove thread-sanitizer coverage.

In game, run separate Black Temple/Sunwell/Naxxramas instances concurrently, wipe and repeat the affected
encounters, and unload/re-enter an instance. Check Mother attraction destinations, Illidan beam/perimeter
assignments, M'uru/Brutallus/Kil'jaeden consumables and Grobbulus route selection.
