# wxl-gameobject-editor

Native WarcraftXL mouse handles for moving and rotating a server-authorized existing GameObject.
The module renders an ImGuizmo transform control at the transform supplied by the addon, consumes
clicks on that control through WarcraftXL's existing `OnInput` hook, and moves the selected model
locally while dragging. It exposes coalesced drag updates back to Lua. It does not pick client
doodads, edit map placements, persist data, or change the object's scale.

The server remains authoritative. The addon must call `WarcraftXL_GOEditorSync` only after the
server has authorized the GM and returned a selected spawn identity, selection nonce, and exact
runtime GUID. Protocol 4 validates completed gestures as editor-session candidates. Apply publishes
the candidate to the shared world and database; Cancel restores the local model. Loading this DLL
does not grant permission to edit anything.

## Lua API

All angles are degrees. `selectionId` and `nonce` must be non-empty strings. `runtimeGuidHex` is the
server's exact 16-digit hexadecimal runtime GUID; it must remain a string so Lua cannot round it.
The addon requires native bridge version 1.4 or newer for model previews.

```lua
local version = WarcraftXL_GOEditorVersion()

local ok = WarcraftXL_GOEditorSync(
    selectionId, nonce,
    x, y, z,
    yaw, pitch, roll, runtimeGuidHex
)

WarcraftXL_GOEditorSetTool("translate") -- or "rotate"
WarcraftXL_GOEditorSetSpace("world")     -- or "local"
WarcraftXL_GOEditorSetAxis("all")        -- or "x", "y", "z" for one full rotation ring

local phase, seq, x, y, z, yaw, pitch, roll, selectionId, nonce =
    WarcraftXL_GOEditorPoll()

WarcraftXL_GOEditorClear()
```

`phase` is `begin`, `update`, or `end`. Polling is deliberately coalesced: if several render frames
occur between addon polls, only the newest transform is returned. The mouse-up result is always
published as `end` and remains pending until polled or the selection is explicitly cleared/replaced.
`seq` is monotonically increasing for the lifetime of the DLL and lets the addon reject stale data.

A same-selection server echo cannot overwrite a newer local gesture. If Apply or Undo replaces
the runtime object, the preview rebinds to the new exact GUID while preserving any newer gesture.
A different selection is deferred until the current `end` has been captured. `Clear` immediately
restores the original model transform, when that exact owner and model still exist, and ends capture.

Model work is confined to the existing selected-editor callback. There is no general object scan,
new world-render hook, or extra work when no object is selected. Unchanged transforms are skipped.
The preview preserves the existing model scale and updates the selected model's spatial bounds.

The rotation axis selector isolates one full ring, so its entire circumference can be grabbed.
The default All mode keeps the front-facing half-rings. The rotation gizmo is 30% larger than
the stock ImGuizmo control, with a wider invisible pickup area; the visible lines stay thin.
Changing axes during a drag is rejected. Translation always shows all three axes.

## Runtime integration

The module subscribes to the core's `OnInput`, `OnEndScene`, `OnDeviceLost`, `OnDeviceReset`, and
`OnWorldLeave` events. It does not subclass the game window itself. Mouse messages are fed to the
ImGui Win32 backend; clicks on or during a handle drag are swallowed, while `WM_MOUSEMOVE` continues
to the game so WoW owns the one visible native cursor. Its handlers use event priority 200, after the
native renderer (0) and unit outline (100), so the gizmo is the final overlay and input consumer.

Capture/focus loss queues explicit ImGui mouse-button releases, preventing a missed mouse-up from
leaving a handle stuck. The renderer also tracks the exact `IDirect3DDevice9*`; a full device
replacement shuts down and rebinds only the DX9 backend while preserving the Win32/context state.

`wxl-mini-noggit` must be excluded from the production DLL. Both modules own an ImGui/ImGuizmo editor
overlay and mini-noggit's client-doodad editor is unrelated to the server GameObject workflow.

## Build

The root build discovers `scripts/*/src/*.cpp` automatically. Configure the restored WarcraftXL tree
for Win32 with `WXL_NATIVE_D3D9_PROFILE=ON` and build only the `WarcraftXL` target; no
module-specific CMake hook is required. The production profile excludes mini-noggit, the D3D12
render-modern path, storage, phasing hooks, and the incompatible proxy target, while retaining the
standalone grass-motion source.
