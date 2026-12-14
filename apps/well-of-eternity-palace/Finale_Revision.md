# Well of Eternity: riders, Varo'then and low magical rims

The bat riders now receive an explicit combat action when Mannoroth engages. They acquire raid players
and NPCBots, pursue at caster distance, reacquire lost targets and retry obstructed shots after one second.
Tyrande is their fallback opponent if there is no valid raid target. A rider losing its own target no longer
resets Mannoroth; the boss retains its existing raid wipe detection. Fel Flame remains spell 939154 with
unchanged native damage, range, cast time and visuals. No spell_dbc overrides are added.

Varo'then (939004) uses native male Night Elf display 55 through mod-dress-npc at base scale 1.3.
His face, hair, armor display IDs and weapon are preserved from the existing captain appearance.
SQL changes only his outfit row and his primary model/scale row.

The 14 circle warning models retain their projected ground pass and original flat artwork. The previous
tall extruded perimeter is removed. Four tapered, translucent energy filaments rotate in opposing directions
on native global animation clocks; all geometry stays below 0.4 yards. Their texture is the existing native
soft glow with clamp addressing. Original BLP bytes/alpha are preserved. No particles or new emitter load
are introduced; each model adds two draw calls and 512 triangles, bounded even for 40 Firestorm circles.
CreatureModelData bounds are reduced to 0.5 yards. The five-yard damage boundary is unchanged.

Evidence and the loose share folder are outside deployments:
`G:\WoW Stuff\Tools-master\Well_Of_Eternity_Finale_Revision_20261010`.

## Deployment and verification

- Source driver: `apps/well-of-eternity-palace/finale_revision.py`.
- Modes: prepare, verify, stage, build, publish, start, installed. Build requires user authorization.
- Server binary/DBC/SQL/source mirrors: Dinklepack, From_The_Ashes_Repack, From_The_Ashes_Repack_Updates.
- Client DBCs merge into Patch-I.mpq; native models/skins merge into patch-ZB.mpq in all three clients.
- Preserve concurrent archive additions; fail on unexpected preimage drift. Close clients before publication.
- SQL tests run twice in a transaction and roll back; no transaction delimiters are executed inside the test.
- Native tests extract the production AI and native EventMap; they cover empty starting threat, NPCBot target
  selection, pursuit, retry cadence, target loss, ally fallback and wipe ownership. Existing encounter tests run too.
- Native model/skin contracts and timed offline renders verify geometry, alpha bindings and animation.
- Offline previews do not prove terrain projection or in-game combat. Verify the two riders casting/moving,
  Varo's outfit/scale and all 40 warning circles on a fresh client after deployment.

## Loose package

`Share/Server` overlays matching server deployments while worldserver is stopped. Apply the included pending
world SQL, or let the configured pending updater apply it at startup. `Share/Client_Loose` is an MPQ member
tree, not an automatic WoW loose-file install: merge DBFilesClient into Patch-I.mpq and World into patch-ZB.mpq.
Use only with the matching customized FTA client/server baseline. Restart the client and server after installation.
