# Ambient spawn suppression regressions

Generate the harness with:

```text
python apps/tests/ambient_spawn/generate_spawn_test.py --output <temp>/spawn_test.cpp
```

Compile the result as C++20 and run it with assertions enabled. This extracts the actual
CreatureScript default policy, ambient override/removal, script dispatch, per-spawn script-ID
selection, core creation/respawn gate statements and DressNPC config reader. Minimal objects
provide deterministic creation/visibility counters and configuration.

It verifies disabled creation, natural/forced respawn, unaffected ordinary creatures,
per-spawn script overrides, loaded-object removal after disable, re-enabling and ignored legacy
DressNPC.Enable values. Structural checks ensure the creation gate follows template selection
and the respawn gate precedes the force bypass. It does not simulate grid streaming, client
visibility, mirror-image packets or the full server startup; build and in-game checks remain necessary.
