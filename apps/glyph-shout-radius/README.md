# Battle and Command glyph radius bonuses

The existing Glyph of Battle (58095) and Glyph of Command (68164) now increase their matching shout's radius
by 50%, replacing the flat two-minute duration bonus. Their existing spell-family masks and glyph identities remain.
Both glyph descriptions and their item application descriptions (58276 and 68163) use the new dynamic amount.

Only Spell.dbc changes: each glyph's first effect becomes a percentage radius spell modifier
(aura 108, operation 6, base points 49 plus the existing die side of 1).
The core already applies radius modifiers when selecting shout targets and sends them to the client.
The 30-yard base radius becomes 45 yards. Rank-2 Booming Voice and the matching glyph add to 60 yards.
The glyph adds no duration; the existing 30-minute base and Booming Voice duration bonus remain.
No core rebuild, SQL override, addon change or new glyph is required.

## Delivery

Run `py -3.13 apps/glyph-shout-radius/delivery.py prepare`, then `deploy` from the active repository.
Preparation verifies that no SQL override owns these four spells and saves per-destination preimages.
Publication uses the shared server/DBC/archive locks, a normal server shutdown and an unchanged executable restart.

Updated targets are the Spell.dbc member in ChromieCraft and both maintained G: client Patch-I archives;
the loose DBC in Dinklepack and both G: repacks; and the two existing spell-editor authoring/export copies.
This maintenance folder is mirrored into all three server source trees.
The merge changes only six numeric cells and four English description pointers per DBC.
All other record bytes and original string bytes remain exact, including the earlier glyph repairs.
Archive publication verifies preservation of all unrelated compressed blocks.

External evidence, installed hashes and rollback preimages:
`G:\Codex_Workspace\DeploymentArtifacts\Warrior_Shout_Glyphs_20261017`.
See `Reports/Final.json` for delivery and verification results.
A fresh WoW launch is required to load the edited MPQ. Rendered tooltip acceptance is separate.

## Rollback

Stop worldserver normally, close WoW/WarcraftXLHost, and acquire the same publication locks.
Restore the saved loose DBC preimages only while their current hashes match the installed receipt.
Restore only the saved Spell.dbc member in each existing Patch-I archive; retain the other archive members.
Restore both editor copies too. Verify readbacks before restarting worldserver.
If a later delivery has changed a guarded DBC, merge only this delivery's original owned fields into that later file.
There is no executable, SQL or addon rollback.
