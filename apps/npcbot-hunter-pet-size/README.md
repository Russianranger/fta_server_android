# NPCBot hunter pet sizes

Keep the existing fixed sizes. Reduce only silithids by 25% relative to their previous size:

| Pet | Previous scale | New scale |
| --- | --- | --- |
| Silithid | 1.0 | 0.75 |

Wasps and all other pet sizes remain unchanged. Player hunter pets already use family/level scaling;
NPCBot hunter pets retain their fixed summon-time overrides at the user's request.
No database, DBC, client archive or character data changes are required.

`maintain.py` stages narrow source patches, builds the existing worldserver configuration,
and publishes the matching binary, symbols and source to the three maintained server folders.
It requires an explicit build/deploy instruction, an empty stopped worldserver for publishing,
and verifies the saved build inputs and destination hashes before replacement.
Backups, logs and the loose share folder are saved outside deployment folders at
`G:\WoW Stuff\Tools-master\NPCBot_Hunter_Pet_Size_20261011`.

After restarting the server, summon or re-summon the affected pets to see the size change.
Check silithids in game; startup and package verification do not prove appearance.
