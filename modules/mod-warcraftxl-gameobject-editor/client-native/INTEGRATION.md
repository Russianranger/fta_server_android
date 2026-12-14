# WarcraftXL native client integration

This directory is the durable source package for the native mouse gizmo. It is not a second
WarcraftXL checkout. Copy `wxl-gameobject-editor` into WarcraftXL's `scripts/` directory, then
integrate it into the matching WarcraftXL core.

Version 1.4.0 requires the matching protocol-4 server and addon. Include both `GameObjectPreview.cpp`
and `GameObjectPreview.hpp` from this package. The server supplies the exact live GUID as a 16-digit
hexadecimal string; the addon passes it as the ninth `WarcraftXL_GOEditorSync` argument. Local preview
moves only the selected model and restores it on Cancel or deselection. Apply and Undo publish the
placement to the shared world. No additional global render hook or object scan is required.

Version 1.2.0 also requires `integration/ImGuizmoRotationHitAreas.patch`. Apply it from the
WarcraftXL root with `git apply <path-to-patch>` before building. It exposes separate rotation-ring
hit radii and an opt-in full-axis-ring mode so the editor can scale both the visible lines and
their clickable regions at high resolutions while keeping every clickable arc visible.

For wxl-core commit `9d981125e1ec8cf880ee65ad04c19fe3f925905e`,
`integration/warcraftxl-native-d3d9.patch` is the complete tested integration: it adds this editor,
the native-D3D9 build profile, the live control/native-render/outline sources, required client
bindings, event ordering, and subscriber-aware hook pruning. Apply it from a clean WarcraftXL root
with `git apply --check <patch>` followed by `git apply <patch>`; do not also copy the editor folder
when using the full patch because the patch already adds it.

## Required core surface

- Current `runtime/LuaBindings`, including `RegisterFunction`, `IsNumber`, `IsString`,
  `ToNumber`, `ToString`, `PushNumber`, `PushString`, `PushBoolean`, and `PushNil`.
- Event subscriptions with an integer priority and optional `bool (*)()` predicate. Dispatch is
  stable ascending priority. Native render uses 0, unit outline uses 100, and the GameObject editor
  uses 200 so its mouse overlay is last.
- `OnInput`, `OnEndScene`, `OnDeviceLost`, `OnDeviceReset`, and `OnWorldLeave`.
- ImGui Win32/DX9 backends and ImGuizmo compiled into `WarcraftXL.dll`.
- The configurable rotation hit-radius fields from `ImGuizmoRotationHitAreas.patch`.

The editor owns the only ImGui/ImGuizmo overlay in this production profile. Exclude
`wxl-mini-noggit`; compiling both creates competing contexts and input ownership.

## Native-D3D9 production profile

The deployed client proxy is the custom native-D3D9 `d3d9.dll`, not current WarcraftXL's
D3D9On12 proxy. A compatible Win32 Release profile must:

1. Exclude `src/runtime/storage/**` and `src/runtime/PhasingHooks.cpp`, and gate their calls in
   `core/Main.cpp`.
2. Gate `game::ReserveM2Memory()` and `game::InstallEarly()`; the editor does not need the async
   worker or modern-asset allocation hooks.
3. Make `GameHooks::Install()` subscriber-aware. This profile needs only `CWorldEnter` for the
   world leave/enter bridge and Lua-state refresh.
4. Make `RenderHooks::Install()` subscriber-aware. Keep the EndScene/reset device bridge,
   `M2DrawBatch` for the existing unit outline, and `WorldRenderFinalize` as the stable
   full-device-replacement rehook point. Install glue/depth boundary hooks only for active SSAO or
   supersampling; do not install ribbon or liquid hooks without subscribers.
5. Exclude all of `wxl-render-modern` except `src/grass/GrassMotion.cpp`, and do not include its
   D3D12 `module.cmake`.
6. Do not define or build the D3D9On12 `d3d9` target in this profile.
7. Generate an x86 import library from `integration/LiveD3D9Imports.def` (for example with
   `lib.exe /machine:x86 /def:LiveD3D9Imports.def /out:WarcraftXLLiveD3D9.lib`) and link that
   import library and `dxguid` into `WarcraftXL.dll`. `dxguid` supplies
   `IID_IDirect3DTexture9` used by the native SSAO path. The generated import library is link
   metadata only; never deploy a replacement `d3d9.dll` as part of the WarcraftXL DLL build.

The render profile is intentionally launch-selected. The live control API changes
`render.savedProfile`, while `WxlGetNativeRenderMode()` returns the read-only active launch
profile. The SSAO boundary predicate may therefore be evaluated once during hook installation.

## Build and verification

Configure Win32 Release with the native-D3D9 profile enabled and no live `CLIENT_PATH`, then build
only the `WarcraftXL` target. Before deployment:

- inspect imports and reject `WxlD3D12Device`, `WxlD3D12Queue`, or
  `WxlD3D12DrainDebug`;
- require every imported `Wxl*` name to appear in `LiveD3D9Imports.def`;
- confirm mini-noggit and the D3D12 render-modern sources are absent from the generated project;
- back up the live `WarcraftXL.dll` and copy only the rebuilt `WarcraftXL.dll`.

The matching addon Lua remains in `../client/WarcraftXLControl`; this native package does not
replace or duplicate it.
