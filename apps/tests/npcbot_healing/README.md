# NPCBot healing forecast regressions

Generate the harness from current production BotMgr helpers:

```text
python apps/tests/npcbot_healing/generate_forecast_test.py --output <temp>/forecast_test.cpp
```

Compile that file and `src/server/game/AI/NpcBots/botdpstracker.cpp` as C++20, with
`apps/tests/npcbot_healing` and `src/server/game/AI/NpcBots` on the include path.
Run the resulting executable with assertions enabled.

The harness extracts the real incoming-heal, target/effect selection, periodic-heal,
and cross-owner damage lookup functions. It compiles the actual damage tracker and
forecast arithmetic. Minimal game objects provide deterministic spell and aura state.

Cases cover cast completion boundaries, finite direct heals, nonzero effect indices,
selected target masks/misses, self-targeting, conservative area-heal prediction,
HoT timing/expiry, cross-owner group/map boundaries, multi-bucket delays, long stalls,
and saturation. This does not simulate live spell execution, healer decisions, or
map threading; those still require a server build and in-game testing.
