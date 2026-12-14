# Glyph of Envenom repair

> Historical maintenance notes: the recorded builds below predate this shipment.
> Build this source distribution with the root build helper using Release.

This delivery implements the existing glyph's promise: Envenom does not consume the caster's Deadly Poison
when that caster has Glyph of Envenom (aura 64199, item 45908, glyph property 791).
The check covers player and NPCBot Envenom handlers in `src/server/game/Spells/SpellEffects.cpp`.
Damage still uses the existing poison-dose/combo-point calculations. Combo points are spent normally.
Master Poisoner retains its independent poison-preservation behavior. Unglyphed consumption is unchanged.
This supersedes the earlier Mage delivery's finding that Envenom's glyph had no implementation.
No new glyph ideas are implemented.

The correct glyph application, property mapping and text already exist in all three maintained clients.
This repair needs a server executable update; client archives and server/editor DBCs require no edits.
No SQL migration or override is added. Existing Mage and Death Strike fixes remain included in the build.

## Build, delivery and evidence

The user explicitly requested a rebuild and deployment on October 17, 2026.
Run from the active repository with the established Python 3.13/local WoW tooling:

1. `py -3.13 apps/glyph-envenom/native_check.py before`
2. `py -3.13 apps/glyph-envenom/delivery.py build`
3. `py -3.13 apps/glyph-envenom/delivery.py deploy`
4. `py -3.13 apps/glyph-envenom/native_check.py after`
5. `py -3.13 apps/glyph-envenom/native_check.py mage`
6. `py -3.13 apps/glyph-envenom/delivery.py verify`

The fixed evidence root and fail-closed guards protect this delivery from accidental reuse:
`G:\Codex_Workspace\DeploymentArtifacts\Envenom_Glyph_20261017`.

The existing RelWithDebInfo configuration is built incrementally with a frozen complete source-input manifest.
Binaries/PDBs and scoped source mirrors are delivered to `F:\Desktop\Dinklepack`,
`G:\From_The_Ashes_Repack` and `G:\From_The_Ashes_Repack_Updates`.
The normal Dinklepack worldserver is stopped gracefully and restarted with its existing configuration.

Client glyph definitions are verified in `G:\WoW Stuff\ChromieCraft_3.3.5a`,
`G:\From_The_Ashes_Client` and `G:\From_The_Ashes_Client_Updates`. Archive size/timestamps and selected
Spell/GlyphProperties member hashes remain exact. Server/editor DBCs, authserver and configurations are protected.

`Build/Receipt.json` records compiler results and binary hashes. `Rollback/Delivery.json` holds file preimages.
`Reports/Installed.json` records all delivery readbacks, client verification and startup ownership.
`Reports/Native_Envenom_before.json` reproduces the original bug. The after report checks the glyph alone,
Master Poisoner alone, both together, normal unglyphed consumption, one-combo-point consumption and rank-4
Envenom with fewer poison doses than combo points. Every check requires a real hit and combo-point expenditure.
The separate Mage regression checks Fireball, controlled/uncontrolled Fire Blast and glyphed Frostbolt.
Native combat fixtures are temporary and their character/account/NPC cleanup is verified.
`Reports/Final.json` is the final evidence receipt. Rendered client/socket UI acceptance remains separate.

## Rollback

Stop the worldserver normally. Under the same server publication leases, restore each old executable/PDB/source
from `Rollback/Delivery.json` only if its current hash still matches this delivery's installed hash.
New source helper files have a null preimage. Restore the matching binary pair and source together.
If later work changed a guarded file, merge only the two Envenom consumption checks into that later version.
Verify file hashes, then restart the normal server. Client archives, DBCs and SQL require no rollback.
