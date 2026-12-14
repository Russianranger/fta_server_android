# Scarlet Courier quest trigger audit

Use Makeshift Cover (item 39645) at the overlook for quest 12754. Spell 53061 creates the player's
tree and triggers 53063, which summons Scarlet Courier 29076 about 18 yards in front of the player.
There is no permanent courier spawn or ordinary respawn timer to wait for.

The user clarified that they had not tried the item. No courier bug was established. A speculative
timing change had already reached the server; all 17 original SmartAI rows were then restored and
reloaded without a restart. The original three-second pauses, walking approach, summoner targeting,
owned-tree cleanup, dialogue and guaranteed quest drops are preserved.

Automatic approval review blocked removal of the published files. The retained migration therefore
contains the original rows, so the next updater run preserves the baseline. It touches only blocks
`(29076, 0)`, `(2907600, 9)` and `(2907601, 9)`. No client, DBC, spell override or executable changed.

Run `verify.py` with the configured local Python runtime to compare the live database with the saved
baseline and run the retained SQL twice on a temporary copy of SmartAI. Both runs must leave every
row unchanged. `deploy.py` is retained as a read-only compatibility entry point and cannot deploy
the withdrawn timing change. Findings and restoration receipts are in the Tools folder and
`G:\Codex_Workspace\DeploymentArtifacts\Scarlet_Courier_Ambush_20261009`.

An in-game attempt using Makeshift Cover is still needed before diagnosing any spawn or path issue.
