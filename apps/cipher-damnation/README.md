# Cipher of Damnation: Cyrukh combat handoff

Quest 10588 uses Oronok 21685 and Cyrukh 21181 SmartAI. Cyrukh's spawn event applies the existing
player/NPC immunity mask 768. The original script removes it only after Oronok finishes escort path
21685 and Cyrukh finishes escort path 21181. Neither movement handoff had a timeout.

The repair preserves the ready gossip, introduction, normal destination callbacks, combat spells,
factions, quest credit and ending. After ready gossip, phase 1 arms Oronok's 30-second movement recovery.
His ordinary arrival or recovery runs the existing combat handoff and signals Cyrukh. Cyrukh has the
same recovery with a 12-second allowance. Recovery stops the stalled escort and uses the existing
home/immunity/attack chain from the actor's current location. Phase 2 suppresses late callbacks and
timeouts. Before the ready gossip neither recovery is armed. No shared movement code is changed.

This addresses the movement-dependent soft lock. The user's precise failed run was not reproduced;
forgetting Oronok's ready dialogue also intentionally leaves Cyrukh immune.

Run `cyrukh.py prepare`, `verify`, then `deploy` with the workspace Python. The migration rewrites only
the full `(21181,0)` and `(21685,0)` SmartAI blocks. The verifier checks normal and stalled handoffs,
late callbacks and no-gossip protection, executes the SQL twice in a rolled-back transaction, and runs
the repository SQL checks on this migration. Baselines and receipts stay in the external Cyrukh tool folder.

Deployment applies the live world database and the pending SQL/source mirrors in Dinklepack, the repack
and repack updates. It needs `reload smart_scripts` or a server restart, followed by a fresh event summon;
already running SmartAI instances keep their old event data. No rebuild, DBC or client edit is required.

In-game acceptance: summon the event with the Cipher, finish the introduction, speak to Oronok and choose
the ready option. Confirm Cyrukh becomes attackable, the three allies join combat, killing him grants quest
credit, and the ending runs. Repeat after a wipe. Static transition checks do not prove these gameplay steps.
