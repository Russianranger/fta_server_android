# Night Elf and Tauren attached-effect bounds

The male and female HD Night Elf models have global bounds roughly 20 units across and render
radii of 16.80 and 16.05. These inflate the size of effects such as roots, nets, and Frost Nova.
Restore each model's corresponding stock Wrath bounds, including radii of 2.97 and 3.85.
For both Tauren models, the first revision reduced the global bounds and radius by 15%.
Revision 2 reduces those already-adjusted values by another 25%, leaving 63.75% of the original
bounds. The Night Elf correction stays unchanged. Other races are outside this repair's scope.

Only the 28 bytes at M2 offsets `0xA0` through `0xBB` change. Character size, collision bounds,
geometry, UVs, texture references, alpha, skins, bones, attachments, animations, and per-animation
bounds remain byte-identical. No spell, DBC, SQL, server rebuild, or server restart is required.

`manifest.json` identifies the exact original and repaired model revisions. `repair.py` rejects
unexpected revisions and verifies that the unchanged mesh fits in the new bounds and radius.
Revision 2 accepts Tauren models from the first revision or its own repaired output. It accepts
already-repaired input without shrinking it again. Preparation also uses these fixed audited
outputs instead of multiplying whatever bounds happen to be installed.

```powershell
py -3 apps/player-effect-bounds/repair.py 'G:\ExtractedModels' 'G:\RepairedModels'
```

The source directory must contain the manifest's `Character/` hierarchy; the output must be new.
`prepare.py` captures the three maintained clients and verifies mappings, geometry, idempotence,
unexpected-input rejection, and byte preservation. Its output must be an external new directory.
`deploy.py` requires closed WoW/WarcraftXLHost processes, takes both shared archive locks, merges
only the four model members into each client's own `patch-ZB.mpq`, and verifies every unrelated
compressed block and member mapping. It also verifies that the three relevant DBCs stay unchanged.
Small member preimages and verification receipts are retained externally; no full MPQ copy is made.

Current delivery: `G:\WoW Stuff\Tools-master\Player_Effect_Bounds_20261011_Tauren_R2`.
The `Share/Character/` folder contains the four loose repaired models. Preserve their archive paths
when importing them into `patch-ZB.mpq`; close the target client first. Only the two Tauren members
change in revision 2. For rollback, merge those models from `Original/` back into that same archive.

After a fresh WoW launch, check both sexes of Night Elf and Tauren with Entangling Roots, a net,
and Frost Nova. Confirm ordinary spell attachments and visibility near the camera edges during
modern animations. Asset verification does not establish the final visual result in the game.
