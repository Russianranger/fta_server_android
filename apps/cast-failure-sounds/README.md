# Casting failure sound option

The Windows launcher source adds **Mute casting failure sounds** in the WarcraftXL features panel.
It saves `WXL_MUTE_CAST_FAILURE_SOUNDS=1` or `0` in the selected client's `WarcraftXL.cfg`, replaces any
conflicting inherited environment value, and defaults to off. Visual presets, Disable All Extras,
and performance profiling do not change this independent audio preference.

The existing WarcraftXL `PlaySoundKit` detour suppresses only build-12340 SoundEntries 1424–1428:
SpellFizzleFire, SpellFizzleFrost, SpellFizzleNature, SpellFizzleShadow, and SpellFizzleHoly.
No sound files, MPQs, DBCs, server settings, error text, or speech settings change. The native group
descriptor is an input and remains untouched. The optional output sound handle becomes zero when a
fizzle is suppressed, and the detour returns success without starting playback.

Canonical editable sources:

- `F:\Desktop\Dinklepack\Source\DinkleLauncher`
- `F:\Desktop\Dinklepack\Source\WarcraftXL`

The launcher has no separate Git repository; `launcher.patch` records this task's changes against its
backed-up source. WarcraftXL changes belong to that source repository. The older launcher under
`tools/DinkleLauncher` is not the current deployed launcher and is not replaced wholesale.

`prepare.py` checks all three clients' effective SoundEntries, records current source hashes, and
extracts the actual production hook into `hook_test.cpp`. It never builds or deploys. Evidence and
backups belong under `G:\Codex_Workspace\DeploymentArtifacts\Cast_Failure_Sounds_20261013`.

After authorization, `build_release.py freeze`, `core`, and `launchers` create and verify frozen source
builds. `deploy.py plan`, `install`, and `verify` stage and publish the resulting binaries and changed
source mirrors, preserving per-client audio preferences and unrelated runtime files. Launcher release
1.8.33 includes the new control in both Windows variants. No server restart is required.

Before release, with explicit build authorization:

1. Compile the extracted x86 hook fixture and run it separately with `on` and `off`.
2. Compile and run the updated `LauncherVisualOptionsTests.cpp` for both Windows launcher variants.
3. Freeze and build current WarcraftXL source using its release rules; build both launchers.
4. Close WoW and WarcraftXLHost before replacing runtime binaries. Preserve the renderer chain.
5. Deploy changed binaries and source mirrors to the maintained client/repack locations and read back
   hashes. Retain unrelated config keys and each client's existing audio preference.
6. In a restarted client, compare rapid cooldown presses and failed casts with the checkbox on/off.
   Verify ordinary casting, menu clicks, and spoken errors retain their existing behavior.

Preparation, compilation, deployment, and in-game listening are separate verification stages.

Release verification passed both Windows launcher UI suites, 80 production-hook cases across mute
on/off, and the four existing native WarcraftXL regression targets. Both launcher variants and the
native Win32 WarcraftXL core built successfully from frozen source. The in-game listening check
remains pending. Repository-wide style checks have pre-existing failures; no SQL is changed here.

## Production-profile installation repair

The user's follow-up recording still contained repeated Holy fizzle audio with the checkbox enabled
and error speech disabled. Audio comparison matched `FizzleHolyA.wav`. The first handler-level tests
missed a startup integration error: the native D3D9 profile skipped the legacy sound detour entirely.
The repair explicitly registers the opt-in filter in that production profile and checks the native
build-12340 prologue before patching. It logs registration and the first suppressed fizzle per session.
The sound IDs and launcher UI remain unchanged; the legitimate Resurrection sound alias stays intact.

`repair_install.py` freezes current source, builds the repair and exercises the real production hook
registry, MinHook, config reader and logger against native build-12340 sound code at its original
address in an isolated Win32 test executable. The executable owns the scratch section it modifies.
Default/off/on cases cover 120 calls through the actual patched entry; a mismatched prologue must
remain unpatched. Another 80 direct-handler cases retain argument-forwarding coverage. The four
existing native regression tests also passed. Live in-game listening remains a separate check.

Repair evidence, recording references, audio correlation, source baseline, tests and rollback:
`G:\Codex_Workspace\DeploymentArtifacts\Cast_Failure_Sounds_20261013_R2`.
