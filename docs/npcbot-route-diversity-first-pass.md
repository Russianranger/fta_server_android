# Wandering NPCBot route diversity: first pass

This world migration adds same-zone branches to the existing Moonglade, Felwood and Winterspring graphs.
It changes route data only. It adds no spawn points, changes no population settings and needs no C++ build
or client update.

| Zone | Existing nodes | Added nodes | Result | Main additions |
| --- | ---: | ---: | ---: | --- |
| Moonglade | 5 | 15 | 20 | Nighthaven, Shrine of Remulos, dry southern shore and flight clearing return |
| Felwood | 82 | 2 | 84 | Emerald Sanctuary upper walk and road return |
| Winterspring | 72 | 7 | 79 | Everlook settlement circuit and Alliance-only Starfall clearing circuit |

Migration: `data/sql/updates/pending_db_world/rev_20261001143000_npcbot_route_diversity_first_pass_zz_custom.sql`.

## Route behavior

The migration adds 24 nodes and 31 reciprocal links. New paths branch from and rejoin the original network.
Moonglade's Alliance and Horde routes each reach 19 nodes at levels 46-60, compared with four before this change.
The opposite faction's flightmaster point remains excluded. Starfall additions remain Alliance-only.

All new links stay on map 1 and in the same zone. Existing cross-zone links remain unchanged and are still filtered
by `NpcBot.WanderingBots.StayInAssignedZone`. The Timbermaw tunnel itself is unchanged.
New nodes retain each zone's existing travel levels: Moonglade 46-60, Felwood 46-56 and Winterspring 53-60.

There are 17 existing-node pause changes. Configured waits are 1-3 seconds on selected connectors,
8-18 seconds at flightmaster/stable approaches and approximately 10-30 seconds at settlement or scenic destinations.
These are configured node waits; actual observed stopping time also depends on AI scheduling, combat and recovery.
New endpoints have zero proximity radius, so the checked destination is not randomly displaced onto nearby terrain.

Links retain the current all-zero, equal-choice weighting convention. Adding genuine junctions creates route variety
without making existing zero-weight branches inaccessible. No existing link, weight, coordinate, level or faction
flag is overwritten. Adding new branch nodes does not change the number of eligible spawn markers.

## Import and activation

1. Back up `creature_template_npcbot_wander_nodes` in the destination world database.
2. Verify new IDs 64000-64014, 64100-64101 and 64200-64206 are unused or belong to these `FTA DV` routes.
3. Verify the existing junction IDs referenced by the migration match this checkout's routes.
4. Import the migration into the world database, or install it in the deployment's normal world-update directory.
5. Restart worldserver during a suitable maintenance window; the graph is loaded at startup.
6. Visit all three zones. With inactive empty-zone bots enabled, a player must be present to activate their population.

The migration is idempotent. Its DELETE statements replace only its named nodes within the exact added ID ranges.
An unrelated collision causes an INSERT failure. Existing junction updates append only missing new links, preserving
additional custom links and weights. Use a transaction when importing manually.

## Validation and gameplay checks

- Every new edge has a recorded dry, same-zone ground-polygon corridor from the installed mmap v20 / Detour v7 data.
- 36 edges were checked, including all 31 new edges; serialized link distances remain within the 50-800 yard range.
- Long terrain corridors use intermediate connectors; the longest resulting checked corridor is under 429 yards.
- Hashes of all 41 consulted mmap tiles were rechecked after planning.
- 106 spawn-level-faction combinations retain their previous reachable nodes; every new node has suitable spawn access.
- The serialized SQL passed repository SQL lint and was applied twice to a temporary MySQL fixture.
- All 5,354 unrelated existing rows remained identical. Additional custom links and nonzero weights survived
  reapplication.

Offline polygon connectivity does not prove the live server's PathGenerator, dynamic collision or rendered movement.
Observe Alliance and Horde bots entering Nighthaven and returning through different branches; watch the southern shore
for swimming or unnecessary hearth recovery. Check both factions at Everlook, Alliance access to Starfall, and longer
hub pauses followed by resumed travel. Combat, death/revival and empty-zone parking must still interrupt/resume
normally.

Creation evidence, terrain corridors, source snapshot and validators are retained outside deployment roots:
`G:\Codex_Workspace\npcbot-route-diversity-20261001`.
Deployment backup, guarded rollback and receipts are under
`G:\Codex_Workspace\DeploymentArtifacts\NPCBot_Route_Diversity_20261001`.

## Local deployment and rollback

The installed migration belongs directly in `Data\data\sql\updates\db_world` in Dinklepack,
the active From the Ashes repack and the repack update directory. Delivery contains the SQL and this guide:
`F:\Desktop\Dinklepack\Packages\NPCBot_Route_Diversity_First_Pass_20261001.zip`.

The deployment receipt records database and installed-file readback separately from runtime and gameplay checks.
For this installation, the guarded rollback command is:

```powershell
py -B G:\Codex_Workspace\DeploymentArtifacts\NPCBot_Route_Diversity_20261001\deploy_routes.py --rollback
```

It verifies the affected rows still match their deployed values, rejects new external links to the added nodes,
restores the 17 original junctions and removes the 24 new nodes. It also removes unchanged migration copies created
by this deployment. A worldserver restart is required after rollback. If a guard rejects subsequent route edits,
review those changes before restoring; the full-table backup is retained separately for recovery.

## Future settlement activities

A subsequent opt-in activity system can use these settlement destinations to approach a suitable NPC, face it,
play a brief greeting or browsing animation, linger, then resume the route. Different bot personalities can favor
vendors, trainers, resting spots or occasional social exchanges, with individual cooldowns and a small occupancy limit.

Existing NPCBot code provides emote animations and the banter module provides configurable emote/chat responses.
Outdoor settlement activities still need an explicit arrival/activity/resume state; node pause data alone does not
create NPC interactions. Combat, ownership changes, death, relocation and parking must clear or suspend that state.

Start with bot-side animations and brief reactions from selected ambient NPCs. Keep vendor and quest services available.
Visual spell tricks should use verified cosmetic effects, with short duration and cleanup, before considering temporary
NPC appearance changes. This migration enables route destinations and waits only; settlement activities remain
future work.
