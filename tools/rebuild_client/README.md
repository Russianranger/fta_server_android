# RebuildClient

`RebuildClient` performs a positive, provenance-tracked rebuild of a loose WoW 3.3.5a
client asset warehouse. It never mutates the warehouse or authoritative project data.

It indexes the warehouse once, analyzes the authoritative WotLK build-12340 DBC graph and
project map evidence, resolves case-insensitive logical client paths, then follows M2, WDT,
ADT, and WMO dependencies to a fixed point. Output is staged and hash-verified before a
transactional directory swap. Dry runs leave the normal output untouched and write reports
to a sibling `RebuildClientReports` run directory.

## Build and test

```powershell
dotnet restore .\RebuildClient.sln
dotnet build .\RebuildClient.sln -c Release --no-restore
dotnet run --project .\RebuildClient.Tests\RebuildClient.Tests.csproj -c Release --no-build
```

## Use

Run `RebuildClient --help` for every override. The installed production launcher is:

```text
G:\WoW Stuff\RebuildClient.bat
```

The repository's `RebuildClient.bat` is the deployment template; keep it beside the
installed `RebuildClientTool` directory.

Use `G:\WoW Stuff\RebuildClient.bat --dry-run` for analysis only. Normal rebuilds prompt
before replacing a populated `G:\WoW Stuff\Rebuilt`; pass `--yes` only for intentional
noninteractive replacement.

The report set includes `summary.json`, `summary.txt`, `manifest.csv`, `roots.csv`,
`dependencies.csv`, `missing.csv`, `ambiguous.csv`, `duplicates.csv`, `unused.csv`,
`map_roots.csv`, and parser/DBC/catalog diagnostic CSVs.
