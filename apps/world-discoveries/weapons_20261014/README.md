# World Discovery weapons, 14 October 2026

Adds 25 uncommon, bind-on-pickup weapons and matching lootable discoveries, entries **996160-996184**.
Required levels cover every level from 8 through 22; item levels are 13-27. No permanent spawns are added.
Each object guarantees exactly one matching weapon and uses the existing per-character discovery claim system.
The workbook supplies suggested zones and preserves existing placement checks and notes.

Damage and speed come from the median native green weapon of the same subclass at the nearest required level
at or below the new weapon's level. Fixed, modest primary stats replace donor stats, random properties and procs.
Later-expansion item donors supply appearances only. Class weapon proficiencies still apply normally.

## Artwork and client contracts

- Private scenery paths: `World/Custom/WorldDiscoveries/Weapons20261014/WD22_*`.
- Private equipped paths: `Item/ObjectComponents/Weapon/WDWeapons20261014/WD22_*`.
- Private icons: `Interface/Icons/INV_WD22_*.blp`; display IDs 796160-796184 in their respective DBC tables.
- Built-in ImageGen refreshes the primary painted UV atlases up to 1024 pixels and makes 25 matching icons.
  `Artwork/Manifest.json` records prompts and generated sources. Original UVs, topology, alpha masks and secondary
  reflection/effect textures remain intact. Native paletted BLP2 files contain a complete mip chain.
- Equipped models retain original vertices, grip pivots and effect anchors. Scenery copies translate mesh, pivots
  and anchors together to place the discovery at ground level. Native animation selection bounds are conservative.
- Modern models remain in their installed native format and use the existing WarcraftXL loader. This task changes
  no DLL, core C++, spell or server configuration and requires no core build.

Evidence, originals, generated artwork, complete payload and rollback data live outside deployment roots at:
`G:\Codex_Workspace\DeploymentArtifacts\World_Discoveries_Weapons_20261014` (ROOT below).

## Workflow

Use the bundled Python/Node runtimes and existing `expansion_20261013` readers and publishers.

1. Save native low-level weapon benchmarks, verify unused IDs and run `batch.py prepare` once.
2. Inspect each source atlas, generate each refresh separately, and record prompts in `Artwork/Manifest.json`.
3. Run `art.py textures`, render with `../render.py`, inspect the models, and generate each matching icon separately.
4. Run `art.py models` and `art.py icons`, then `deploy.py freeze` and `validate_assets.py`.
5. Run `deploy.py sql-check`: replays the migration twice against connection-local temporary tables and confirms
   that live tables remain unchanged. Native asset validation emulates the installed x86 selection gate for every
   model animation and four selection modes; it is not a rendered game-client hover test.
6. Run `workbook_data.py`. Copy `workbook.mjs` to ROOT with the bundled Artifact Tool module resolution available.
   Author with Node, transplant the authored additions with `../expansion_20261013/preserve_workbook.py ROOT`, then
   run the Node script with `--verify`. Preserve the original attachment; export a separate updated workbook.
7. Review, commit source, and run `deploy.py prepare`. Inspect its destination plan and semantic DBC merge proofs.
8. With clients/WarcraftXLHost/worldserver closed and no online characters, run `deploy.py install`. Existing shared
   leases serialize client archives and server data. The publisher checks every untouched compressed archive block.
9. Start the maintained worldserver normally, then run `native_validation.py test`. Disposable Warrior and Priest
   fixtures use appropriate weapon proficiencies, loot and equip every weapon at its required level, check soulbinding
   and repeat-claim denial, and delete their characters, accounts, claims and temporary spawns. After a cleaned-up
   partial test, `--resume` retains completed discovery checks while creating fresh fixtures for the remaining weapons.

The deployment plan covers all three maintained clients, all three server data/runtime-SQL roots, the two full source
SQL mirrors, and compatible existing editor DBCs. It merges new rows into each destination's own current tables.

## Rollback and remaining visual check

Stop the server first. `Rollback/World.sql` removes only this new batch and its updater receipt; remove or replace
any acquired new items before removing definitions. Restore saved DBC members and loose files from the deployment
plan, and remove only the listed new private MPQ members/registry lines. Preserve later unrelated changes rather
than restoring an entire older archive. The installation receipts record before/after hashes and preservation proof.

`Reports/Native_Validation.json` records the real server session result; `Reports/Native_Asset_Validation.json`
records offline client-code/binary checks. Blender previews verify UV registration. A fresh rendered WoW session
must still confirm the mouse highlight, held weapon appearance and all animations on actual player races.

Both repository linters are run during review. The SQL linter's prohibition on deleting item/GO templates flags
the intentional idempotent replacement of these 25 previously unused custom IDs; all other SQL checks pass.
The full C++ tree has pre-existing lint findings; this collection changes no C++ files. See the external review logs.
