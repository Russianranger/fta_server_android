# WotLK MapDifficulty row ordering

The 3.3.5a client requires physical `MapDifficulty.dbc` records for each MapID to form one contiguous block.
It scans the first matching block, then returns null as soon as the MapID changes. Record-ID lookup in the server
does not have this restriction, so an apparently valid server DBC can still crash the client.

Appending Individual Progression's Naxx40/vanilla Onyxia records 754/755 after unrelated maps makes them
unreachable. Sorting the whole file by record ID also separates many original heroic/25-player records.
Keep map groups together when generating this table; do not sort it by ID.

The shipped 3.3.5a executable's lookup is at `0x00634950`; its difficulty notification dereferences the result
without a null check at `0x00524868`. Historical corroboration:
[Individual Progression issue 162](https://github.com/ZhengPeiRu21/mod-individual-progression/issues/162).
Addresses are version-specific. Validate the actual executable before using them for another build.

## Validate or repair

```sh
python apps/legacy-raid-login/mapdifficulty_order.py /path/to/MapDifficulty.dbc
python apps/legacy-raid-login/mapdifficulty_order.py /path/to/MapDifficulty.dbc --output /staging/MapDifficulty.dbc
python -m unittest discover -s apps/legacy-raid-login -p 'test_*.py' -v
```

Validation returns status 1 if any map/difficulty pair is unreachable. Repair writes a **new** file and refuses
to overwrite an existing output. It groups records stably by MapID, preserving every record byte, the complete
string block, all record IDs, and all custom maps. Invalid schema, duplicate IDs/pairs, truncated data and invalid
string offsets are rejected. No SQL, archive, executable, configuration, server process or live file is changed.

Prepare each installation from its own current DBC. Private-map records must not leak into public packages.
Back up externally, close WoW/WarcraftXL before replacing a client archive, then merge only the repaired member
into the existing DBC patch. Verify all other archive members are unchanged. Deploy the corresponding server
DBC using the installation's `Data/dbc/MapDifficulty.dbc` path.

The DBC repair is strictly a record-order correction. Capacity/label discrepancies and legacy LFG/encounter
metadata require separate review; they are not changed by this tool. The companion module changes remove the
teleport-out callbacks from both Individual Progression and mod-ony-naxx-logout-teleport; the latter keeps an
empty loader entry point for compatibility. Deploy the repaired client DBC before the updated worldserver.
The DBC change alone needs no rebuild; removing the callbacks requires rebuilding worldserver. No SQL migration
is required. Restart WoW and test legacy Naxxramas/Onyxia entry and
relogin, plus a stock heroic dungeon and 25-player raid. Native-lookup regression tests are not a substitute
for that final gameplay check.
