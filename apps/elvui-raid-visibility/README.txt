ElvUI WotLK smart raid visibility repair

prepare.py stages three reviewed Lua files from the active addon and preserves
their original versions in Tools. It fails on an unexpected baseline.
verify.py uses the Lua 5.1 runtime in the Tools runtime directory to reproduce
the original visibility regression and exercise the patched production code.
deploy.py verifies every existing destination before writing only these files,
then records hashes and mirrors the repair sources to F: and G: source folders.
Do not rerun prepare.py after deployment; use the saved baseline/candidates.

Tools evidence: G:\WoW Stuff\Tools-master\ElvUI_Raid_Visibility_20261009
No server build, database change, profile reset, or MPQ update is required.
Reload ElvUI out of combat and test Onyxia60's 10hc mode with a 25-player roster.
The WoW instance capacity for that specific mode remains a gameplay check;
both 10-slot and 40-slot capacity scenarios are covered by the Lua fixtures.
