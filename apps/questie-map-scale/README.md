# Questie missing-map scaling repair

Questie's compatibility map lookup can return nil for an unknown map or during a loading transition.
`GetScaleValue()` used to index that result before processing either icon drawing queue.
This bounded repair defaults to normal scale 1 when map information is unavailable, retaining 0.85
for cosmic/world maps and 0.9 for continents. It does not add coordinates for unknown custom maps.

`apply_fix.py prepare` snapshots the three installed Questie copies and stages candidates outside deployment
roots. `test_fix.py` runs their actual Lua 5.1 scale/queue functions, reproduces the old failure, verifies
known scale factors and drains the reported pair of 36-entry queues. It uses the provisioned local
Lua 5.1 runtime from the existing NPCBotPaperdoll validation environment.

`apply_fix.py apply` requires successful matching candidate tests, verifies live preimages and replaces
only `Modules/Map/QuestieMap.lua`. `apply_fix.py verify` reads back the three installed hashes.
Backups and receipts are retained under `G:\Codex_Workspace\DeploymentArtifacts\Questie_Map_Scale_20261007`.

After installation, use `/reload` and test map opening/closing, quest markers and entering the affected zone.
Lua simulations are not a substitute for this in-game check.
