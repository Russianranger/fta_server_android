# Selected class toolkit levels

This release moves 51 audited first-rank/unranked abilities to level 60 and Army of the Dead (42650) to 70.
The exact 52 spell IDs are in `spells.json`. All teleports and portals are excluded. Higher ranks, costs,
prerequisites, damage/effect fields, and unrelated data remain unchanged.

`prepare.py prepare OUTPUT` reads the configured local world database and current server/client DBCs,
creates the pending trainer migration, patches only BaseLevel and SpellLevel, and verifies SQL
install/reinstall/rollback against a temporary table. `prepare.py stage OUTPUT` snapshots rollback data
and merges the client DBC into a copy of the existing patch-ZC, checking every unrelated archive member.
Server and client DBCs are patched independently to preserve any pre-existing differences.

Seal of Corruption (53736) is removed from the multitrainer's hard-coded Wrath exclusion list. It then
uses the same level-based availability as Seal of Vengeance. This source change requires a rebuild.

After a successful build and clean shutdown of worldserver and the client,
`deploy.py OUTPUT BUILT_WORLDSERVER_EXE` checks baseline hashes and trainer rows, backs up the current
executable, deploys the verified files, applies SQL transactionally, and verifies exact results. The
script restores its changes if deployment fails. Restart worldserver after deployment; restart WoW
before testing. The deployed SQL mirror is idempotent when processed by the server updater.

Rollback: stop worldserver and WoW, restore `Spell.dbc`, `patch-ZC.mpq`, and `worldserver.exe` from the
manifest's backup directory to their original locations. Restore only the recorded trainer ReqLevel
values from `changed-trainer-rows.json`. Remove this migration from the deployment pending directory
before restarting so it cannot reapply. Coordinate updater history if intentionally reinstalling later.

Validate with ordinary non-GM level-60 characters at class trainers and the multitrainer. Confirm class
and faction eligibility, prerequisites, purchase, persistence after relog, and successful casts. Army
of the Dead must be unavailable at 60 and learnable at 70. Teleport/portal requirements must remain as
before. File/database validation and server startup are not in-game proof.
