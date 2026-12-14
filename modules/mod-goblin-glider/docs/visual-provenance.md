# Goblin Glider visual provenance

The visual reproduces the seated Goblin Glider presentation. It is an aura visual with the player's
`ANIM_MOUNT` animation, rather than an actual mount or a flying movement state. All generated files
are staged separately; installing them and checking them in the game remain separate steps.

## Verified Legion reference

Source client: `D:\LegionClient`, build `7.3.5.26972`, locale enUS. The following records were read
from that client's CASC, using its actual WDC1 layout hashes and the local WoWDBDefs definitions:

| Record | Value |
| --- | --- |
| Spell | `126389`, Goblin Glider |
| SpellXSpellVisual | `83891`, visual `26338` |
| Active SpellVisualEvent | `56064`, start event `7`, end event `8`, kit `26973` |
| Model attachment | `15782`, effect name `13025`, player attachment `19` |
| Attachment offset | `(0, 0, -1)`, scale `1` |
| Effect-name model | FileDataID `609830`, `Creature\GoblinGlider\GoblinGlider.m2` |
| Attached-model animation | Start `148` (Open), loop `149` (Opened) |
| Player animation | Kit effect `50648` → SpellVisualAnim `9063` → loop `91` (Mount) |
| Spell icon | SpellMisc `100418`, FileDataID `237276` |

`ANIM_MOUNT = 91`, `ANIM_OPEN = 148`, and `ANIM_OPENED = 149` also exist in AzerothCore's
3.3.5 `SharedDefines.h`. The Legion spell itself has feather fall, trigger-spell `126408`, and
later-client aura `409`; its seated presentation does not depend on a mounted aura.

The source model's SHA256 is:

```
ecc241f51358063ba6d193b181af0b3a4cb094763bbc234fb1c58903469ee4f3
```

Reading CASC FileDataID `609830` and reading the model by its archive path produced identical bytes.
The extracted copy at `G:\WoW Stuff\WorkLegion\creature\goblinglider` also matches. Another copy is
available at `D:\NEWEST_WEAPONS_AND_CREATURES\creature\goblinglider`; that newer serialization adds
a TXID texture chunk, while its textures and skins match the selected Legion source. The Legion copy
already contains an explicit texture path and is used by the builder.

## Adaptation for the 3.3.5 visual system

`build_visual_data.py` reads the audited hybrid DBC snapshot described below. It adds separate
rows to `SpellVisual`, `SpellVisualKit`, `SpellVisualEffectName`, `SpellVisualKitModelAttach`, and
`SpellIcon`. It selects the first unused ID in `981300..981399` in each table; the inspected snapshot
allocates `981300` in all five tables. The manifest is authoritative if a future snapshot differs.

The donor is the native parachute aura visual `9999`, which uses state kit `8582`. The new kit removes
the parachute model and sound, sets the player's loop animation to `91`, and attaches the dedicated
glider model to player attachment `19` with the measured Legion offset. This uses native aura
lifetime behavior to remove both the model and pose when the aura disappears.

The 3.3.5 model-attachment table lacks Legion's per-model start/loop animation fields. The builder
therefore creates `Creature\DinkleGlider\DinkleGlider.m2`. In that private derivative, Stand animation
`0` becomes an M2 alias to the original Opened animation `149` at sequence index `2`. It retains the
Opened sequence's metadata and duration, sets alias flag `0x40`, and points `aliasNext` to index `2`.
The original bone/material animation tracks and geometry remain byte-identical.

This is deliberately an animation alias, not an edit to `sequenceLookup[0]`: the native sequence
lookup is a hash table whose entries must match the requested animation ID. The M2 alias mechanism
resolves to the original sequence's tracks. The builder emits and independently verifies a native
11-slot lookup for the five sequence IDs, using cumulative quadratic probing.

The model's texture is copied to the private path `Creature\DinkleGlider\Glider.blp`. Its optional
retail SFID chunk is removed so the private model uses the packaged `DinkleGlider00/01/02.skin` paths.
The original shared GoblinGlider files are never edited. The final package converts the private
derivative to native MD20/v264 with the existing local
`G:\WoW Stuff\retroport_tools\MultiConverter2\MultiConverter_Console.exe`. Its executable SHA256 is
`1c49bb5ca8abe1f4d915921bed7772ac486161260ac108b80beff4cabb1fc7e5`.

The converter preserves vertices, weights, UVs, bone records, sequence records, and skin topology.
It converts camera records to the native layout, adds texture-coordinate lookup data, and changes
each skin batch's shader ID from modern `16` to native `0`. The builder supplies the missing native
sequence lookup after conversion. Validation permits only those format changes plus the documented
animation alias and private texture-path replacement; it checks the unchanged model regions and
all skin records byte for byte. The final model is 79,722 bytes with SHA256
`362fa37d31a4579107f84258b795a74054b7599f817f59da082064b728254afd`.

The native visual assets load through ordinary 3.3.5 archive loading. Delivery imports the eight
DBC tables into the existing `Data\Patch-I.mpq` and the six visual assets into the existing
`Data\patch-ZB.mpq`, preserving unrelated contents in both archives. DBCs belong only in Patch-I;
ZB receives only the model, skins, texture, and icon. No standalone `patch-ZD.mpq` is installed.
This archive placement change does not require another model conversion. The movement feature's
separate client component remains necessary for gliding behavior.

The exact retail spell icon is copied as `Interface\Icons\INV_Dinkle_GoblinGlider.blp`.

The three expansion gliders use separate illustrated inventory icons. Their 64-pixel
source PNGs are in `assets/icons/` and are converted to BLP2 DXT5 at these existing
client paths:

- `Interface\Icons\INV_Dinkle_GliderClassic.blp` — Ironwing.
- `Interface\Icons\INV_Dinkle_GliderOutland.blp` — Felweave.
- `Interface\Icons\INV_Dinkle_GliderNorthrend.blp` — Frostwind.

The paths and SpellIcon IDs already exist in the variant data, so replacing these
three `patch-ZB.mpq` members does not require a DBC or server update. Keep the
source PNGs and converted BLPs together when packaging another client variant.

## Active client baseline

The client MPQ overlay was inspected before packaging. All nine relevant tables resolved from
`G:\WoW Stuff\ChromieCraft_3.3.5a\Data\Patch-I.mpq`; eight matched the server DBC snapshot byte for
byte. `SpellVisualEffectName` had one semantic difference: client row `3163` uses
`spells\judgement_impact_chest_sword.mdx`, while the server row used the non-sword impact. The many
other raw differences were string offsets, with identical resolved values.

The approved hybrid baseline preserves that client customization and uses the server snapshot for
every other table. Generated client and server copies must use the same final effect-name table.
Baseline extraction and payload generation left the original live DBCs and MPQs untouched.
`Research/hybrid-baseline/baseline-reconciliation.json` and
`Research/client-baseline/semantic-differences.json` retain that generation evidence. The active
client, full client mirror, and update mirror keep their distinct complete `Spell.dbc` snapshots;
each destination must receive its matching 14-member payload. Deployment is verified separately.

## Verification and remaining runtime checks

The staging build validates DBC headers and field counts, rejects occupied record IDs, and rereads its
outputs. Every existing record and the entire original string-table prefix must remain byte-identical.
The build manifest includes source/output hashes, new IDs, model edits, and copied-asset hashes.
`build_patch.py` requires the native model and exactly 14 payload members, then reopens its staged
archive and verifies every member's hash and the listfile. Its adjacent `.manifest.json` records
the archive hash and complete readback results. The output is a neutral staging bundle, such as
`glider-payload.mpq`, kept outside client `Data`; it is not a standalone client patch. Historical
`patch-ZD.manifest.json` receipts describe the withdrawn standalone packaging.

For deployment, use backed-up working copies of both existing archives and preserve their
formats. Import `DBFilesClient` into Patch-I and `Creature`/`Interface` into ZB. Read back all eight
DBCs from Patch-I and all six visual files from ZB; verify every unrelated stored payload block and
hash reference. If the earlier all-in-ZB merge was applied, remove only its eight verified glider
DBC entries from ZB after validating the Patch-I replacements. Check higher-priority archives for
shadows and preserve `patch-ZC.mpq`. Retire the known old glider-only `patch-ZD.mpq` after the split
merge; retain its backup outside client `Data`. Per-destination receipts record both before/after
archive hashes, intended changes, and unrelated-content preservation. A staging bundle readback
alone does not prove that either installed archive was merged correctly.

The inspected snapshot preserved 15,719 SpellVisual rows, 15,576 SpellVisualKit rows, 10,006 effect-name
rows, 5,256 model-attachment rows, and 44,874 SpellIcon rows. The Stand alias resolves without a cycle
to the original 2,000 ms Opened sequence. These are static package checks, not an in-game visual test.

A fresh client must still verify the seated pose, glider animation, scale/offset across character
races and sexes, and immediate visual cleanup after each termination condition. The 3.3.5 attachment
has no native per-model opening-animation field. The paired WarcraftXL module now reuses its existing
M2 attachment/update events and verified native `SetBoneSequence` API to play Open `148` once for the
model's measured 1,000 ms duration, then Opened `149`. It only targets initialized instances of the
private DinkleGlider path at attachment `19`; identity, buffer release and world teardown bound the
visual state. The unmodified Stand alias supplies the opened fallback when this optional presentation
is unavailable. No MPQ, model or DBC changes are required for this transition. Closing is not retained
after aura removal. Callback fixtures establish sequencing and cleanup, not rendered acceptance.
