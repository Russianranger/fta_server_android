# WarcraftXL GameObject Editor

GM-only in-game positioning, rotation and template sizing for existing database-backed
GameObjects. The server owns selection, validation, persistence, locking, and
undo. A native WarcraftXL module renders mouse-draggable 3D handles, while
`WarcraftXLControl` supplies the editor panel and authenticated bridge.

Size changes update `gameobject_template.size`, so every spawn of the same entry is affected.
Position and rotation edits remain specific to the selected database spawn.

## Install

1. Configure and rebuild AzerothCore with modules enabled.
2. Copy `conf/WarcraftXLGameObjectEditor.conf.dist` to the server's module
   configuration directory if the build/install step does not do so already.
3. Build WarcraftXL with `scripts/wxl-gameobject-editor` included and with
   `wxl-mini-noggit` excluded, then install the rebuilt `WarcraftXL.dll`.
4. Merge the files in `client/WarcraftXLControl` into the installed
   `WarcraftXLControl` addon and restart the client.
5. Start worldserver. AzerothCore's module SQL updater creates
   `mod_warcraftxl_go_edit_history` automatically.

Template sizing also requires the matching core database statements/cache setter and the forward
`rev_20261019160000_wxl_gameobject_template_scale_zz_custom.sql` world migration, which creates its
separate audit table. Existing template sizes are not changed by that migration. The numeric size
controls work with the existing native bridge 1.4; no new WarcraftXL DLL is needed.

The editor reuses the stock `.gobject move` and `.gobject turn` RBAC
permissions. No new RBAC rows are required. A player must have a GM account,
have active GM mode enabled (`.gm on`), and possess both permissions.

## Use

1. Open WarcraftXL Control with `/wxl` and select **Objects**, or use
   `/wxl objects`.
2. For an interactive object, click **Select GameObject** and then use/click it
   in the world. That one interaction is consumed so a mailbox, door, or other
   clickable does not also activate.
3. For decorative or otherwise non-usable objects, click **Refresh nearby** and
   choose the database GameObject by name, entry, spawn GUID, and distance.
4. Choose **Move** or **Rotate**, choose world or local axes, then drag the
   colored axis or rotation ring attached to the object with the mouse.
5. Click **Apply** to persist once, **Cancel Preview** to discard uncommitted
   changes, or **Undo Last Apply** to restore the preceding committed
   transform.
6. For size, first apply or cancel any position preview, then click **Template size...**. Enter a
   template size or adjust it with **-10% / +10%**, then click **Apply size**. Adjusting the number alone
   does not save or change the world. **Undo size** restores this session's preceding template size.
   Size undo is separate from position undo and is unavailable after another GM changes that template.

Sizes from 0.01 to 100 are accepted. The selected object is reloaded with a fresh runtime GUID, other
loaded database spawns receive their scale and collision updates on their own map update, and later
spawns read the updated template cache. Persistence is committed synchronously and read back before
success is reported. A failed selected-object reload attempts to restore the previous database size.
The optional audit setting records size changes in `mod_warcraftxl_go_template_size_history`.

Protocol 4 remains compatible with older addons. Capability field 4 advertises template sizing;
`SIZE|nonce|spawn|size|canUndo|revision|min|max` augments the existing selection/state messages.
`SET_SIZE|nonce|spawn|sequence|size` and `UNDO_SIZE|nonce|spawn|sequence` validate the selected identity
and preview sequence, GM permissions, loaded object restrictions and absence of unsaved transforms.

The native gizmo and model preview are rendered locally and do not summon
creatures or edit map doodads. Protocol 4 correlates preview updates to the
server-owned selection with a per-selection nonce. The server validates and
holds the candidate transform while the live GameObject, spawn cache, and
database remain at the last applied transform. Apply replaces the live object
once and persists the accepted transform; Undo restores the preceding applied
transform. Cancel, Deselect, logout, teleport, timeout, or loss of GM
authorization discards an uncommitted candidate and clears the local preview.

Selection and state replies include the exact runtime GUID as a 16-digit
hexadecimal string. The matching native client uses this identity to bind the
preview to the selected object, including the new GUID after Apply or Undo.
The addon, native DLL, and server module must all support this protocol.

Rotation-ring line widths and their separate mouse hit regions scale with the
client's render height, up to 2x at 4K. Colored axis rings are complete 360-degree
loops with matching full-ring hit testing, so no intentionally invisible half is
clickable. Rings stay on the GameObject's true database/model pivot; models
authored with an offset origin can therefore have a pivot that is not their
visual midpoint.

## Safety and limitations

- Non-GMs cannot use the editor; every request is authorized by the server
  rather than trusting the addon. Turning GM mode off also closes an active
  session and restores any uncommitted preview.
- One GM may edit a spawn at a time.
- The nearby picker scans only loaded, same-phase GameObjects inside the
  configured selection radius. It returns at most 50 selectable permanent
  spawns, sorted nearest first, and revalidates the chosen spawn server-side.
- Temporary, pooled, event-managed, manual spawn-group, scripted, and instance
  GameObjects are blocked by default. The restrictions are configurable.
- Position persistence updates only transform and zone/area columns in `gameobject`.
  It does not use `GameObject::SaveToDB()`, so custom metadata such as
  `ScriptName`, `VerifiedBuild`, and comments is preserved.
- Size persistence updates only `gameobject_template.size`; it does not clone templates or alter other fields.
- Pitch and roll affect the rendered GameObject quaternion. AzerothCore/VMAP
  collision for static GameObjects remains yaw-oriented, so heavily tilted
  collidable objects can have a visual/collision mismatch.
- The gizmo and uncommitted model preview are visible only in the editing GM's
  client. Other players and server collision retain the last applied transform
  until Apply or Undo updates the shared world object.
- The mouse handles require the matching native WarcraftXL client DLL. The
  addon reports an explicit error instead of falling back to panel nudges when
  the native bridge is absent.
