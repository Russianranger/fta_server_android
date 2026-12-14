# Starter outfit repair, 14 October 2026

Repairs seven starter glove variants whose palm/finger artwork contained unfinished flat grey areas.
The Orc and Undead male paladin examples are included. Each repair uses the matching outfit's existing
opposite-sex hand texture, copied losslessly into a private path. Original textures and race skins stay intact.

Also replaces the existing six-piece druid starter clothing for Tauren, Blood Elves and Tuskarr:

| Race | Design | Existing item entries |
| --- | --- | --- |
| Tauren male/female | Chestnut leather, sage cloth, bone and Earthmother motifs | 384200–384205, 384220–384225 |
| Blood Elf male/female | Forest green cloth, brown leather and restrained gold vines | 384320–384325, 384340–384345 |
| Tuskarr | Russet hide, cream fur, blue-green braids and ivory toggles | 384440–384445 |

Names, item identities, stats, requirements, starter selection, models, UV coordinates and geosets are preserved.
Existing characters wearing these items also receive the changed appearance. No new items are inserted into inventories.
The female clothing retains its original openings. Inventory icons are unchanged.

## Saved assets and evidence

- Authoring inputs, prompts, generated art, decoded BLPs, native model previews and the complete private payload:
  `G:\WoW Stuff\Tools-master\Starter_Outfit_Repair_20261014`
- Before-state, rollback members, per-destination staged DBCs, deployment and validation receipts:
  `G:\Codex_Workspace\DeploymentArtifacts\Starter_Outfit_Repair_20261014`
- `display_changes.json` records the exact before/after texture fields for 37 displays.
- `asset_manifest.json` records the 122 private member names and final SHA-256 hashes.

The artwork was generated with the built-in ImageGen tool. Prompts and original generated PNGs are retained
under `Artwork`. Technical fitting uses the native mirrored half-body layout and original clothing coverage.
New BLP2 components are native paletted A8 with complete mip chains. Donor hand files are copied byte-for-byte.

## Workflow

Use Python with Pillow and NumPy. The local bundled runtime is
`C:\Users\Randall\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe`.

1. `audit.py` records the current starter outfit references and inspects all starter glove textures.
2. `author.py` stages private `FTA_ST26_` textures and proposed display edits.
3. `preview.py`, then `preview.py --gloves`, render front/45-degree/back views on the native M2/SKIN.
   These are offline static previews, not screenshots from WoW. They do not reproduce the game lighting pipeline.
4. `deploy.py prepare` merges only the owned texture fields into each destination's current ItemDisplayInfo.
   It also writes the pending migration for the 33 overrides that already existed. Four glove repairs remain DBC-only.
5. `validate.py` checks BLP layout, all bindings, unchanged gameplay data, and the migration twice against a temporary table.
6. Stop WoW, WarcraftXLHost and worldserver safely. `deploy.py install` requires closed archives and shared locks.
7. Start the normal worldserver. `native_validation.py` creates, logs in and deletes five temporary druids,
   checking the six actual equipped item/display pairs for every supported race/sex combination.
8. `deploy.py verify` reads back every deployed member/file and checks protected item/start-outfit/config/binary hashes.

Do not rerun `audit.py` after installing and call that a before-state. Keep the existing research and rollback files.
Preparation rejects an existing plan; use a new task root for a separate revision. Deployment rejects stale destinations
and holds both established spellings of the shared client/server write locks. Archive writes use the existing
world-discoveries publisher's metadata and compressed-block preservation verification, including unnamed members.

## Deployment scope and rollback

Client assets go into `Data\patch-ZB.mpq`, with ItemDisplayInfo in `Data\Patch-I.mpq`, in ChromieCraft,
`G:\From_The_Ashes_Client` and `G:\From_The_Ashes_Client_Updates`. Server DBC/migration files go into
`F:\Desktop\Dinklepack`, `G:\From_The_Ashes_Repack` and `G:\From_The_Ashes_Repack_Updates`.
The two full server source mirrors receive the committed source and pending migration; the update-only repack receives
runtime files only. No C++/DLL rebuild or new client extension is needed.

For rollback, close the clients and stop worldserver, restore the saved ItemDisplayInfo archive members and server files
using the same shared locks, and restore only the saved texture columns of the 33 existing SQL overrides.
The new private BLPs can remain unreferenced. Never restore a whole shared archive from an older snapshot.

Native session validation proves creation, login and equipment delivery, not the rendered appearance.
A freshly restarted WoW client is still needed for final in-game visual confirmation.
