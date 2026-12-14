# HD elf spell-effect bounds repair

The active Blood Elf, High Elf, and Void Elf player models include global M2 bounds spanning
roughly 18-21 units horizontally. Their actual unanimated meshes fit inside the original Wrath
Blood Elf bounds. The enlarged global bounds also include newer animation envelopes (notably
animation IDs 1056, 1058, and 1062). These are the identified model-side cause candidate for the
oversized nets, roots, and freezing visuals reported on these three races.

This repair copies the original male/female Blood Elf global bounding box and radius from the
client's stock `patch-3.MPQ` into the corresponding six HD player models in `patch-ZB.mpq`.
Only the 28-byte global bounds region, offsets `0xA0` through `0xBB`, is replaced. Each audited
model differs by 27 bytes. Every byte outside that region is preserved, including collision bounds,
vertices, UVs, bones, animations, animation bounds, attachments, and texture references.

`manifest.json` records the exact source, donor, and repaired hashes. The active race mappings are:

| Race | Male display/model | Female display/model |
| --- | --- | --- |
| Blood Elf (10) | 15476 / 60016 | 15475 / 60017 |
| Void Elf (23) | 960230 / 960230 | 960231 / 960231 |
| High Elf (25) | 960250 / 960250 | 960251 / 960251 |

These were read from the current `ChrRaces.dbc`, `CreatureDisplayInfo.dbc`, and
`CreatureModelData.dbc` in `Patch-I.mpq`. Their model, world-effect, and attached-effect scale
values are already 1.0. No DBC, spell, server, SQL, or character-size change is needed.

## Reproduce

Extract the six manifest members from the audited pre-repair `patch-ZB.mpq`, preserving their
`Character/` paths. Run with Python 3.9 or later:

```powershell
py -3.13 apps/elf-effect-bounds/repair.py 'G:\ExtractedElfModels' 'G:\RepairedElfModels'
```

The output must be a new directory. The script rejects unexpected source hashes, validates that
all unanimated vertices fit inside the replacement bounds, proves all other bytes are identical,
and checks idempotence. It does not overwrite the source or write to an MPQ.

Merge only the six output members into a staged copy of `patch-ZB.mpq`. Before deployment,
verify the member/locale set, all unrelated compressed blocks, and the six decompressed payloads.
Close WoW and WarcraftXLHost, preserve the full old archive, then swap in the verified stage.
Do not replace another installation's entire archive with this client's archive.

## Verification and remaining gameplay check

The byte-preservation, original-geometry containment, idempotence, and unexpected-input rejection
checks passed for all six actual assets. Archive staging and deployment receipts are external:

`G:\WoW Stuff\_Codex_Staging\Elf_Effect_Scale_20260929`

The model correction is not a completed gameplay test. After a fresh WoW launch, check male and
female characters of all three races with a Defias Trapper net, Entangling Roots, Frost Nova, and
a freezing/ice-block effect. Confirm ordinary spell attachments, selection, and camera-edge
visibility. The global render bounds are smaller, so also check the modern animation mappings
used by Animation Studio for unexpected culling at screen edges; their per-animation bounds and
animation data are preserved. No server rebuild or restart is required.
