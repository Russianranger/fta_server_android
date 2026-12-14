# mod-dress-npc

A small AzerothCore module that lets ordinary creatures render as dressed player-model NPCs using the 3.3.5 mirror-image packet path.

This is a module version of the useful part of SylCore's Dress NPC work, with the feature data isolated into a module-owned table named `mod_dress_npc_outfit` instead of patching `ObjectMgr` directly.

## What it does

- Loads outfit rows from `mod_dress_npc_outfit` after `creature_template` data is loaded.
- Marks matching creature templates with `UNIT_FLAG2_MIRROR_IMAGE` so the 3.3.5 client asks for mirror-image data.
- Optionally replaces the creature's in-memory model list with the proper player race/gender model from `ChrRaces.dbc`.
- Answers `CMSG_GET_MIRRORIMAGE_DATA` through a tiny new `GlobalScript` hook.

Dressed appearances are always enabled for valid outfit rows. The former `DressNPC.Enable`
option is no longer read; an old `DressNPC.Enable = 0` line cannot disable outfit loading or
mirror-image responses. Model replacement and debug logging remain configurable.

## Install

1. Copy this folder to:

   `azerothcore-wotlk/modules/mod-dress-npc`

2. Apply the core hook patch from:

   `core_hook_patch/0001-add-mirror-image-data-request-hook.patch`

3. Re-run CMake and rebuild worldserver.

4. Import the SQL from:

   `data/sql/db-world/base/mod_dress_npc.sql`

   I also included compatibility copies under `data/sql/base/db_world/` and `data/sql/updates/db_world/` for older/forked layouts.

5. Copy `conf/mod_dress_npc.conf.dist` to your final server config folder if it is not copied automatically, then tune the values in `worldserver.conf` or the installed module config.

## Table notes

The visible gear columns are item display IDs, not item entries.

For example, use:

```sql
SELECT entry, name, DisplayInfoID FROM item_template WHERE entry = 22416;
```

Then put the `DisplayInfoID` value into the desired outfit column.

The supported visible slots are, in packet order:

`head`, `shoulders`, `body`, `chest`, `waist`, `legs`, `feet`, `wrists`, `hands`, `back`, `tabard`

## Example outfit row

This dresses creature entry `900001` as a male Human with no visible gear:

```sql
REPLACE INTO `mod_dress_npc_outfit`
(`entry`, `race`, `gender`, `skin`, `face`, `hair`, `haircolor`, `facialhair`)
VALUES
(900001, 1, 0, 0, 0, 0, 0, 0);
```

Add gear by filling the visible slot columns with item display IDs.

## Optional SylCore migration

If you already imported SylCore's `creature_outfits` table, run:

`data/sql/db-world/custom/import_from_sylcore_creature_outfits.sql`

That copies rows into `mod_dress_npc_outfit` and leaves the old table alone.
