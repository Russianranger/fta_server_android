# From the Ashes server for AzeRRothMulti (Android)

This repository holds the From the Ashes (FTA) server as one AzerothCore source tree, so that
AzeRRothMulti (`Russianranger/esteria_android`, branch `azerrothmulti`) can take it in like any
other AzerothCore source. FTA is a customized AzerothCore 3.3.5a core (based on AzerothCore
`7086d18344ae00b39c2809e4f80411b804675cbe`) with NPCBots in the core and 52 modules, mod-ale
(the Lua engine) among them.

## What is where

- The root (`acore.json`, `CMakeLists.txt`, `src/`, `modules/`, `deps/`, `apps/`, `conf/`, `tools/`,
  `client-addons/`): the FTA core source, from `AzerothCore_Linux.zip`.
- `configs/`: FTA's portable configs (database passwords are `CHANGE_ME`), from the same zip.
- `data/sql/base/db_auth`, `db_characters`, `db_world`: the FTA database seed, a fully populated
  MySQL 8.4 export for fresh installs only. From `Database.zip` (`acore_auth`, `acore_characters`,
  `acore_world`).
- `data/sql/updates`, `archive`, `custom`: the seed's runtime update history and FTA's release
  guards, from `Database.zip` (`RuntimeSQL/Data/data/sql`).
- `lua_scripts/`: server Lua for mod-ale, the AIO server included, from `lua_scripts.zip`.
- `database/`: FTA's import helpers and README from `Database.zip`, pointed at this layout.

Not in this repository: the client data (`dbc`, `maps`, `vmaps`, `mmaps`, `Cameras`), which is
imported separately, and the game client.

## How AzeRRothMulti sees it

- **Recognition.** Options → Server sources → Get a source from GitHub, with
  `Russianranger/fta_server_android` and a commit (or `main`, which the app looks up once and
  pins to its commit). The app downloads `github.com/Russianranger/fta_server_android/archive/<commit>.zip`
  and recognises it as AzerothCore by `acore.json` at the root. There are no submodules.
  Import a source archive accepts the same ZIP.
- **Database.** This is AzerothCore's own layout, so the server's updater does the work with
  `SourceDirectory` set to the unpacked tree: an empty database is populated from
  `data/sql/base/db_*` (every `.sql` file in name order, so the tables come before the one
  trigger), then the updates under `data/sql/updates` are applied (the seed's `updates_include`
  rows name `$/data/sql/...`). That is the same mechanism as the Esteria profile's `dbimport`
  run (`Updates.AutoSetup = 1`, `Updates.EnableDatabases = 7`). `dbimport` is built with
  `TOOLS_BUILD=all` or `db-only`; FTA's own flow runs the same updater inside authserver and
  worldserver at startup.
- **Lua.** mod-ale reads `ALE.ScriptPath` (default `lua_scripts`, relative to the worldserver's
  working folder). Point it at `<tree>/lua_scripts`, as the Esteria profile does with
  `Eluna.ScriptPath`.

## Building it

FTA's own options (`BUILDING.txt`, `build-linux.sh`) with what the Esteria build kit adds for
an offline build on the device:

```
-DCMAKE_BUILD_TYPE=Release
-DSCRIPTS=static
-DMODULES=static
-DAPPS_BUILD=all
-DTOOLS_BUILD=db-only            # or all, to build the map extractors too
-DBUILD_TESTING=OFF
-DWITHOUT_GIT=ON                 # or GIT_EXECUTABLE=azm-revision, as in the Esteria kit
-DFETCHCONTENT_FULLY_DISCONNECTED=ON
-DFETCHCONTENT_SOURCE_DIR_LUA52=<unpacked lua-5.2.4>
```

The one download the build declares is mod-ale's Lua 5.2.4,
`https://www.lua.org/ftp/lua-5.2.4.tar.gz`, SHA-256
`b9e2e4aad6789b3b63a056d442f7b39f0ecfca3ae0f1fc0ae4e9614401b69f4b`: the same file and hash the
Esteria kit already carries. googletest is fetched only with `BUILD_TESTING=ON`. FTA asks for
Release builds only. The source subset for a build can leave out `data/**/sql/**`, as the
Esteria kit does.

## Client data the server reads

`DataDir` must hold `dbc/`, `maps/`, `vmaps/` and `mmaps/` (and `Cameras/`). This core reads
maps `MAPS` version 9, vmaps `VMAP_4.8` and mmaps version 20, the same formats the Esteria
profile checks. Use the `dbc` folder from your FTA data set, not one from a stock 3.3.5a client.
The seed's `*_dbc` tables (races, classes, spells, talents and more) are applied on top of it.

## First start on a fresh database

- The seed is a MySQL 8.4 export; the app's engine is MySQL 8.0. The dumps use plain syntax and
  their largest statement is 0.9 MB, under the app's `max-allowed-packet=64M`. A real import on
  MySQL 8.0 has not been run yet.
- If the databases are created ahead of the import, create them as FTA does
  (`database/CreateDatabases.sql`: `utf8mb4`, `utf8mb4_unicode_ci`). The updater's own
  auto-setup creates them with `utf8mb4_general_ci`.
- `db_world` has one trigger (`trg_ct_spellshim_bi`, no `DEFINER`). With binary logging on
  (MySQL 8.0's default), a user without `SUPER` or `SET_USER_ID` can create it only when
  `log_bin_trust_function_creators=1`, or with binary logging off (`--disable-log-bin`).
- At the first start the updater applies FTA's release markers and its cumulative update (three
  world files and three characters files, among them a talent reset for every character). 19
  characters updates whose bytes changed after the seed's receipts were taken run again and skip
  themselves through `fta_release_updates`. Keep updates enabled for that start, as FTA requires.
- The seed's receipts name about 3,000 older updates that FTA does not ship, so each start with
  updates enabled logs "missing in your update directory" warnings for them. The updater goes on;
  FTA's own release behaves the same way.
- The seed has four accounts (ADMIN and AHBOT with GM level 3, BILLY and BILLY2, all with the FTA
  author's passwords) and 12 characters. The realm is `127.0.0.1:8085`. Make your own account.

## Still missing

- **Client data** (`dbc`, `maps`, `vmaps`, `mmaps`, `Cameras`), to be imported separately.
- **Client side.** The Lua scripts use AIO, whose client half (`AIO_Client`) is not in this
  repository. The FTA client also needs the addons in `client-addons/` and
  `modules/mod-individual-progression/addon/DinkleIP`.
- **A Linux or ARM64 build.** FTA's `BUILDING.txt` says no Linux build is confirmed: its checks
  ran on Windows, without a Linux compiler. The first CI or device build will show whether GCC 13
  accepts it.
- **AzeRRothMulti support** (v9 at the time of writing). The app can fetch and recognise this
  source, but it cannot build or run it yet:
  - builds come only from the pinned Esteria kit. Builds from stored sources with an AzerothCore
    recipe are the next phase in `AZERROTHMULTI.md`;
  - profile templates accept only Stock 3.3.5a and Esteria custom, and refuse a repository or
    commit (`ProfileRegistry.validateRecipe`);
  - the server helpers are Esteria's (Eluna settings, content package, client pairing). FTA
    needs mod-ale's `ALE.ScriptPath`, this tree as `SourceDirectory`, and the FTA client;
  - the app's MySQL runs with binary logging on, so creating the seed's trigger needs one of the
    settings above.

## Changes from the zips

Everything is byte-for-byte as shipped except:

1. The layout above.
2. Three world tables are split to stay under GitHub's 100 MB file limit:
   `table-item_template` (3 parts), `table-broadcast_text_locale` (3) and
   `table-quest_template_locale` (2), as `table-<name>.partNN.sql`. Each part is a complete file
   (FTA's session settings, then whole statements); part 1 keeps `DROP`, `CREATE` and `DELETE`.
   The parts' bodies, joined, are byte-for-byte the originals' bodies.
3. `.gitattributes`: `* text eol=lf` became `* -text`, so Git does not rewrite the CRLF bytes in
   binary files or in the seed.
4. `.gitignore`: modules, `src/server/scripts/Custom` and patch files are no longer hidden.
5. The 124 scripts that start with `#!` are executable (the zips kept no Unix modes).
6. `.gitkeep` in the seven empty update folders that `updates_include` names.
7. `database/import-database.sh` and `Import-Database.ps1` read `data/sql/base/db_*` and find
   `CreateDatabases.sql` beside themselves. A note at the top of `database/README.txt` and
   `data/sql/README.txt` describes this layout.
8. Two client addon files, `DinkleIP.lua` and `DinkleIP.toc` in
   `modules/mod-individual-progression/addon/DinkleIP`, are stored with LF line endings, as that
   module's own `.gitattributes` requires.
