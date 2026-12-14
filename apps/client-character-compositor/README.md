# Native 1024 character compositor

The audited 32-bit build-12340 client limits character composition to a 512-square atlas. Its lower-face
region is 256 by 128, so the 512-by-256 HD face textures in patch-ZB are composed from their smaller mip.
This patch adds `componentTextureLevel "10"`: a 1024-square atlas with a 512-by-256 lower face and a
512-by-128 upper face. It retains existing authored texture detail; it does not enlarge or repaint BLPs.
All ten body regions keep their normalized UV positions. The existing source textures and models are unchanged.

## Implementation

Eight guarded instruction/data sites change. A 1,898-byte native helper is appended in a read/execute
`.c1024` PE section, immediately after the existing image. No runtime DLL, addon, or WarcraftXL script
is added. The temporary DLL produced by the build is only a linker container; it is never installed.

- Raise the threaded/compressed quality cap from 9 to 10 and change the new-install default to 10.
- Replace the old `9 - level` right-shift layout with explicit left/right scaling. Raising only the cap
  would shift the coordinates by an invalid negative count.
- Keep the existing direct-copy and two-times interpolation routines. For smaller sources needing
  four-times or eight-times scaling, generate the extra top mips, then resume the native two-times
  routine and its authored mip-chain copy. This covers Tuskarr and classic clothing without overreads
  from pretending a four-times resize is a two-times resize.
- Retain the 128/256/512 modes and the original non-threaded/non-compressed low-resolution caps.
- Preserve the existing executable sections, custom repairs, WarcraftXL import, and Large Address Aware flag.
  The helper uses local working state and no new heap allocations.

The patch accepts only baseline SHA-256
`b5551ea77c1fa762947d60c03965eaa2116d48f255a19f5532f44d07bc25c81c`.
The published result is
`c4ea8503112878fa47d06580de9d936b184f9bb6b452f6931dfe793fe2f0a47e`.
An unknown executable is rejected. The supplied payload manifest recognizes the already-patched result.

## Build and patch

Python dependencies: `pefile==2024.8.26`; native tests also use `unicorn==2.1.4` and NumPy.
Use the x86 MSVC tools, an external output directory, and the current `compositor.c`:

```powershell
python build_payload.py --toolchain 'C:\path\to\MSVC\bin\Hostx64\x86' --output 'D:\CompositorBuild'
python patch_client.py 'D:\Backup\Wow.exe' 'D:\CompositorBuild' 'D:\Candidate\Wow.exe'
python test_native.py 'D:\Backup\Wow.exe' 'D:\CompositorBuild' 'D:\CompositorBuild\native_tests.json'
```

For the exact published helper, pass this source directory instead of `D:\CompositorBuild` to the patcher.
It creates a separate output without overwriting input or an existing candidate. Windows `SEC_IMAGE`
validation must pass before any installed file is replaced. Linker relocation processing places the
helper directly after the existing image; a gap between PE sections is rejected by the Windows loader.

Before deployment, close WoW and WarcraftXLHost. Back up and hash-verify each destination's `Wow.exe`
outside the client folders. Back up each existing `WTF\Config.wtf`, then change only this line:

```text
SET componentTextureLevel "10"
```

Install the checked EXE at the client root and read its SHA-256 back. Maintain the ChromieCraft client,
From the Ashes full client, and client Updates EXE. Do not ship someone else's full Config.wtf in an
update. An existing installation explicitly set to 9 keeps 512 until that setting is changed to 10;
the new EXE default applies when the setting is absent. No server restart or database change is needed.

For a quick quality rollback, set the line to `"9"` while WoW is closed. For a complete rollback, restore
that client's backed-up EXE and original config while both WoW and its asset host are closed.

## Verification and remaining acceptance

`test_native.py` executes the actual x86 client routines in guarded memory. It checks all ten rectangles,
all mip levels, unchanged 512 output, 64/128/256/512-wide source layers, palette alpha modes, base-skin
opacity, equipment/underwear section positions, stack/register preservation, native worker traversal,
real native allocation sizes, and both scalar/SIMD DXT1 compression branches. Packed-alpha direct-copy
behavior remains native and is compared against the unmodified routine rather than redefined here.
An optional fixture JSON supplies original BLPs extracted read-only from the client archives.

The 2026-10-14 final candidate passed 46 recorded groups, including original Night Elf and Blood Elf
HD lower faces and Tuskarr base/upper/lower textures. A real isolated client startup with the installed
WarcraftXL/DXVK chain confirmed level 10, a 1024-square atlas, the expected ten rectangles, and active
threaded/compressed composition. This is native-code and startup verification, not an in-world visual
or frame-time acceptance result.

In-game acceptance still needs close-up faces and zoomed-out characters, character creation, dressing
room, NPCs/bots, equipment and underwear changes, and a crowded-scene memory/frame-time comparison.
The atlas contains four times as many pixels. One full RGBA8 mip chain grows from about 1.33 to 5.33 MiB;
actual client memory use also depends on compression, texture sharing, and visible characters. Keep
the 512 setting available if the larger atlas causes memory pressure in this 32-bit client.

The native audit and original texture inventory are preserved under
`G:\WoW Stuff\Tools-master\Character_Compositor_Audit_20261014`.
Build, backups, tests, and startup evidence are under
`G:\Codex_Workspace\DeploymentArtifacts\Character_Compositor_1024_20261014`.
