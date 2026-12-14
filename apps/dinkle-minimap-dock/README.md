# Dinkle Minimap Dock

Versioned source for the installed WotLK launcher drawer. Questie's clickable, pooled map pins were
being classified as launchers by the direct-minimap-child fallback. Version 2.2 excludes pins by
their frame identity, persistent pin metadata, and Questie's active/world map registries. It keeps
the actual LibDBIcon Questie launcher and restores late-initialized pins still owned by the drawer.

The addon identity, saved settings, click handlers, and existing inward-opening layout are preserved.
No Questie, database, DBC, or server changes are required.

## Verification

`test_dock.py` executes the original and updated complete dock in Lua 5.1 using the installed
Questie frame factory and mocked WoW frame APIs. It reproduces 300 captured pins with version 2.1,
then checks marker ownership, pooling, late registration, launcher clicks, hidden/protected frames,
and bottom-right anchoring. The local Lupa dependency and original snapshot paths are in that script.
This harness does not establish in-game rendering or runtime behavior.

After `/reload`, open the drawer, change Questie map filters or zones, and reopen it after the pins
refresh. Quest markers should remain on the map and the Questie launcher should still open Questie.

## Delivery

Run `deploy.py` with Python after committing the source. It requires the recorded version 2.1 files
or the matching version 2.2 payload, backs up replaced files outside deployment roots, atomically
installs the three addon files in both clients and the client update payload, verifies SHA-256 hashes,
and creates a complete loose share folder. Live WoW can load the update with `/reload`.

Evidence and rollback: `G:\Codex_Workspace\DeploymentArtifacts\DinkleMinimapDock_Questie_20261011`.
