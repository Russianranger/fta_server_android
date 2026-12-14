# Central Stormwind island gate

This is the corrected repair for the barred archway in the user's screenshot.
The player confirmed Lina was standing at `-8677.61, 639.282, 96.428` on map 0.
The gate itself is around `-8674.2, 632.9, 97.0`, on the central canal island.
Actual native mesh renders were compared with the screenshot before deployment.

The bars are rendered geometry in Stormwind group ID 25477, rather than a doodad.
Remove only the six vertical bars and two crossbars (138 rendered triangles), plus
their twelve-triangle invisible collision box. Preserve the stone arch, steps,
interior doorway, other rendered triangles, vertices, UVs, normals, colors, liquids
and doodad references. Render-batch offsets/counts and BSP face references are remapped.

ChromieCraft uses group file 285; the full From the Ashes client uses group 284.
Their different native WMO roots and other groups are preserved. The update client
receives its matching full-client group. Never interchange these group files.

The earlier `stormwind-prison-opening` release targeted a different gate around
`-8639.38, 935.41, 85.77`. This correction deletes those erroneous client overrides,
restores the original collision group 25476 and static gate 11892 placements in all
sixteen VMAP tiles, then opens only the pictured entrance. The other 283 original
city collision groups, including that restored entrance, remain byte exact.

One MMAP tile, `0004830.mmtile`, covers both locations. Regenerate it with the original
recorded native settings (simplification error 1.5 and unchanged agent/grid parameters).
The navigation dependency closure includes the restored original gate model.

Use the bundled Python runtime with NumPy and the existing native assembler/generator:

```text
python -B apps/stormwind-vault-opening/prepare_vault.py CORRECTION_ROOT PREVIOUS_RELEASE_ROOT
python -B apps/stormwind-vault-opening/verify_vault.py CORRECTION_ROOT
python -B apps/stormwind-vault-opening/deploy_vault.py package CORRECTION_ROOT
```

Commit the scoped sources and native payload, then:

```text
python -B apps/stormwind-vault-opening/deploy_vault.py prepare CORRECTION_ROOT
python -B apps/stormwind-vault-opening/deploy_vault.py install CORRECTION_ROOT
python -B apps/stormwind-vault-opening/native_vault.py CORRECTION_ROOT
python -B apps/stormwind-vault-opening/deploy_vault.py verify CORRECTION_ROOT
python -B apps/stormwind-vault-opening/rollback_vault.py CORRECTION_ROOT
```

Installation requires closed clients and an idle server. It takes the existing shared
publication leases, stops worldserver gracefully, verifies every owned readback and
unrelated MPQ compressed block/hash mapping, and restarts the same executable.
Three client profiles, three server data roots and scoped source mirrors are updated.
There are no core builds, DBC edits, new GameObjects or content database migrations.
The Old Ironforge repair is preserved.

Rollback is read-only by default. With `--apply` and closed clients/server, it restores
both original closed entrances, never the prior mistaken opening. Corrected authoring
tools remain available. All preimages and receipts stay outside deployment roots.

Twenty exact gate-clearance probes, offline navigation and native server LOS/Detour
paths are checked. A live negative LOS test verifies the earlier wrong gate is blocked
again. Native render review is separate from a fresh WoW visual/walking/bot-follow check.

Evidence and renders:
`G:\Codex_Workspace\DeploymentArtifacts\Stormwind_Vault_Correction_20261019`.
