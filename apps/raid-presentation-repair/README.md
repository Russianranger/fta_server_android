# Raid presentation and garrison follow-up

This complete loose release includes the earlier Well of Eternity/Black Temple/Dark Portal package plus these repairs:

- Both Dark Portal garrisons initialize at full scaled health. Zero-health database spawns previously retained living
  server AI while appearing as corpses. Their existing AI still disables regeneration; casualties, medical supplies,
  saved raids, the 18-defender level-60 roster and separate 10/25-player tuning remain intact.
- AtlasLoot uses one Battle for the Dark Portal menu entry and one checkbox to switch between 10-player level 60
  and 25-player level 70, positioned in the native Heroic slot clear of the other controls.
  Well of Eternity has its ordinary raid name. Equipment labels match the stock addon, including Two-Hand, Sword.
- Selected private weapon effects are softer and use matching colors. The Spire's forward glow has 28% opacity while
  its circular runes retain their original strength. The gold-and-green mace now samples its actual particle texture.
  Banner-Cutter's Fang receives a private model so the imported donor stays unchanged.
- Felwake Greatblade's original emitter is restored. Only the separate haze billboard around its guard is hidden;
  its green central blade effect is unchanged. Ward of the Last Moonwell's particle opacity is raised from 38% to
  75% of its original fade curve, keeping the repaired texture bindings and softer color intensity.
- All 50 Well of Eternity rewards were compared with native TBC donors and 212 SSC/TK/BT loot anchors, normalized
  for item level. Stat/socket/DPS budgets and native trinket cooldowns remain intact. The four trinkets regain their
  donors' Unique-Equipped restriction. No new spell_dbc override is created.

All weapon surface textures, BLP alpha, native UVs, vertices, bone bindings and triangle indices are preserved.
The staff SKIN only separates existing draw ranges for opacity. The sword SKIN omits the haze draw without changing
its geometry. Nine M2s and three SKIN members are supplied.
ItemDisplayInfo changes cover five owned displays. Spell and creature-display DBCs are unchanged by this follow-up.

## Install

This release targets the matching From the Ashes server/client with its installed WarcraftXL and imported assets.
The prior release's full files are included; its historical notes are in Baseline_Release_Notes.md.

1. Close WoW and stop worldserver. Retain the recipient's own configurations and unrelated MPQ members.
2. Merge Client/MPQ_Source/Patch-I into Patch-I.mpq and Client/MPQ_Source/patch-ZB into patch-ZB.mpq, using their
   relative internal paths. These are loose archive members, not replacement MPQ archives.
3. Copy Client/Interface into the client's Interface directory. Remove only Cache/**/itemcache.wdb if present.
4. Copy Server/Data into the server's Data directory. Pending SQL is idempotent and the server updater applies it.
   Server/worldserver.exe is the same binary as the preceding release; this follow-up needs no new C++ build.
   If installing the preceding release for the first time, follow its configuration and progression-module notes too.
5. Restart worldserver and WoW. Existing saved casualties remain casualties; a fresh raid is best for checking the
   initial garrison. Check running defenders, medical healing, both AtlasLoot modes and all adjusted weapon effects.

Full DBC snapshots are for this matching deployment. For a different baseline, use Source/AzerothCore and
Display_Changes.json to merge only the owned records, retaining that deployment's other rows.

## Validation and reproducibility

Verification includes temporary-table SQL fixtures and repeat application, the actual core creature-loading branch,
the production WarcraftXL particle converter, native staff material rendering and Lua 5.1 addon navigation/search.
Archive publication verifies every unrelated compressed block. Changed members and files have small external
preimages; no full MPQ backup is made. In-game behavior and appearance still require a fresh client check.

Authoring order: effects.py, verify.py, balance.py, then deploy.py stage/seal/share. Publishing uses deploy.py
clients/servers/start/verify after the relevant processes have closed. Existing audit snapshots are immutable
baselines; regenerate a new task baseline before using these scripts on a later release.

The subsequent checkbox, sword-haze and shield-strength correction is prepared and published by visual_followup.py.
It preserves the preceding release receipts and supplies a three-member client patch plus the single-checkbox Lua.
This correction needs a client restart for the models; it makes no server, database or DBC changes.
