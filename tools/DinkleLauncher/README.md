# Dinklepack Server Launcher

Native Windows and Linux launcher for the portable Dinklepack server bundle.
Place it beside `worldserver`/`worldserver.exe` and
`authserver`/`authserver.exe`. Version 1.7 uses the From the Ashes phoenix as
the executable/window icon without drawing it inside the control panel.

It discovers every path relative to itself and can:

- start MySQL, authserver, and worldserver in dependency order;
- show the live status of only the processes belonging to this pack;
- gracefully stop worldserver, then authserver, then MySQL;
- restart worldserver without touching the database or authserver;
- display the running worldserver's process uptime;
- optionally restart worldserver three seconds after an unexpected exit, while
  MySQL and authserver are still running and the launcher remains open;
- open the pack's Logs and configs folders.
- remember a manually selected WoW client folder and launch that client.
- delete the selected Windows client's Cache folder while WoW is closed; folder links are refused,
  and WoW recreates the cache on the next launch. This leaves WTF, addons, and DXVK caches intact.
- open the official Pizza Hut site from the intentionally unserious `ORDER PIZZA` button.
- open the Dinklepack Patreon page from the `PATREON` button.

The client selection is stored in the UTF-8 text file
`DinklepackLauncher.conf` beside the launcher. Windows and Linux use separate
keys, so a shared pack can remember an appropriate location for each operating
system. Paths are passed directly to the operating system rather than through a
shell. On Linux, native `Wow`/`wow` executables launch directly and `Wow.exe`
launches through Wine when Wine is available.

The launcher deliberately never force-kills a component. On Windows it sends
Ctrl+Break to the component's console. On Linux it sends SIGINT to AzerothCore
and SIGTERM to MySQL. It waits for each component to exit before signaling the
next dependency. If signaling fails or a component does not respond within its
timeout, that component and its dependencies remain running for inspection
instead of risking database or character-state damage.

Portability is path-based: the launcher resolves `mysql`, server executables,
`Logs`, and `configs` from its own directory and only recognizes processes whose
full executable path belongs to that copy of Dinklepack. Do not run the old
`Start-AutoRestart.bat` at the same time because it can respawn a component that
the launcher has intentionally stopped.

## Windows build

The Windows binary uses the native Win32 interface, embeds the multi-resolution
`.ico`, and statically links the Microsoft C++ runtime:

```powershell
cmake -S . -B build -A x64
cmake --build build --config Release
```

Copy `build\Release\DinklepackLauncher.exe` into the Dinklepack root.

## Linux build

The Linux interface uses GTK 3. Install its development package first:

```bash
# Debian/Ubuntu
sudo apt install build-essential cmake pkg-config libgtk-3-dev

cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --parallel
```

Copy both `build/DinklepackLauncher` and
`build/DinklepackLauncher.png` into the Linux Dinklepack root. The PNG supplies
the title-bar/task-switcher icon and is not rendered in the launcher content.
The Linux pack must contain executable native Linux binaries at:

```text
authserver
worldserver
mysql/bin/mysqld
```

The launcher writes detached Linux process output to
`Logs/launcher-*.log`. If the transferred binaries lost their executable bit,
restore it with:

```bash
chmod +x DinklepackLauncher authserver worldserver mysql/bin/mysqld
```

The launcher is cross-platform source, not an emulator: the Windows `.exe`
cannot run natively on Linux, and the Linux build cannot launch Windows server
binaries.
