# Superseded: this first attempt opened the wrong entrance

The user confirmed the pictured gate is at the central canal island near
`-8674.2, 632.9, 97.0`, rather than the entrance targeted below. Do not deploy this
retained first payload. Its public installer is disabled. Use
`apps/stormwind-vault-opening`, which restores the incorrectly opened entrance and
removes the actual bars shown in the screenshot. The text below is historical.

## Original first-attempt description

Removes the fixed wrought-iron gate at the prison entrance on the canal island,
approximately `-8639.38, 935.41, 85.77` on map 0. The entrance stays open.

ChromieCraft's installed Stormwind variant attaches gate doodad 5964 to group 284.
The full From the Ashes client attaches the same model at the same coordinates as
doodad 5836 in group 283. Their different native WMO roots and surrounding city
geometry are preserved. The update client receives the full client's matching group.
Do not mix the group files between these variants or blindly overwrite the WMO root.

The full client and server also contain fourteen invisible collision triangles
across this doorway. Those are removed, including their client BSP references.
Rendered triangle batches, vertex positions, UVs, normals, colors and liquids are
retained. The server's triangle BIH is regenerated with the existing native assembler;
the other 283 city collision groups and global BIH remain byte exact. Static gate
spawn 11892 is unlinked from every containing VMAP tile, retaining all other records.

Only navigation tile `0004830.mmtile` is regenerated. The staged generator config
uses the installed tile's recorded simplification error of 1.5; the newer global
default of 1.0 exceeds the native 16-bit vertex limit in this dense city tile.
The original agent settings, native format, grid origin and continent parameters
are verified unchanged. Production generator configuration is not modified.

No new GameObject, key, database update, core build or WarcraftXL change is required.
The existing Old Ironforge keyed gate is preserved.

Use the bundled World Inspector Python runtime (Python with NumPy):

```text
python -B apps/stormwind-prison-opening/prepare.py ARTIFACT_ROOT
python -B apps/stormwind-prison-opening/verify.py ARTIFACT_ROOT
python -B apps/stormwind-prison-opening/release.py package ARTIFACT_ROOT
```

Commit the scoped application and native payload before preparing deployment:

```text
python -B apps/stormwind-prison-opening/release.py prepare ARTIFACT_ROOT
python -B apps/stormwind-prison-opening/release.py install ARTIFACT_ROOT
python -B apps/stormwind-prison-opening/native_check.py ARTIFACT_ROOT
python -B apps/stormwind-prison-opening/release.py verify ARTIFACT_ROOT
python -B apps/stormwind-prison-opening/rollback.py ARTIFACT_ROOT
```

Installation requires WoW and WarcraftXLHost closed and no online characters. It
takes the shared archive/server publication leases, stops the idle worldserver
gracefully and restarts the same executable after verified publication. It updates
three maintained clients, three server data roots and the scoped source mirrors.
Archive writes verify that unrelated compressed blocks and hash mappings survive.
Backups, preparation inputs, preservation evidence and reports stay outside deployments.

`Opening_Payload.zip` retains the two native client variants and server assets.
`Reports/Deployment_Plan.json` records every destination and preimage. Rollback is
read-only by default; `--apply` restores guarded preimages with clients and server
closed. It refuses to discard later changes to an owned file or WMO group.

The site checks compare twenty before/after clearance rays through the doorway and
require an offline ground navigation corridor. The disposable native session checks
live server line of sight and normal Detour paths through the opening in both directions;
its private-phase temporary creature, character and account are removed afterward.
These checks do not establish rendered
client appearance or live player traversal. After a fresh WoW launch, check the
archway and walk through, then bring bots across in both directions.

Delivery evidence: `G:\Codex_Workspace\DeploymentArtifacts\Stormwind_Prison_Opening_20261019`.
