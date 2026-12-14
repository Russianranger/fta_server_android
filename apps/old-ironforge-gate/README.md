# Old Ironforge stairway gate

Only Ironforge group 089's stairway door is removed (doodad 3114, static spawn 56686).
The other vault door (3115/56687), its collision wall, Stormwind prison and all
unrelated city geometry remain unchanged. The native group has two invisible wall
triangles behind the stairway door; both are removed along with their BSP references.
Native collision group 13202 is rebuilt with the existing vmap4 assembler. Its other
103 city groups and global BIH remain byte exact. Navigation tile 0004133 is regenerated
with the existing native generator and unchanged continent parameters/agent settings.

Gameobject **900950**, `Old Ironforge Gate`, uses native display 3076 and the original
scale/animation. Spawn **9903608** sits at the removed door's exact pivot and heading.
The door closes after 10 seconds. Normal right-click access currently requires no key.

`rev_20261019203000_old_ironforge_gate_keyless_zz_custom.sql` temporarily clears the door's
lock ID and only its locked flag. It preserves the template's other fields and the complete
placement. The existing reusable item **900950**, `Key to Old Ironforge`, and native lock
**1863** remain available for restoring keyed access later. No DBC, client archive, or core
build changes are required; restart worldserver to load the changed template and flags.

Its original native pivot and heading are recorded in the placement migration:

```text
.go xyz -4842.931641 -1061.818359 502.142517 0 1.35263017
```

For the retained keyed variant, both server and client have the supplied Lock/Item DBC
additions. Lock 1863 uses the native Unlock action (1) with GO_FLAG_LOCKED (2). Open action
(0) makes the client reject a locked door before checking for the key. Native Cell Door
lock 699 uses the same action/locked-flag pairing.

Apply the original template, placement/timer, and keyless migrations in order. The
placement/timer migration sets the native millisecond timer to 10000. Earlier installed
migrations remain unchanged; the keyless migration is a narrow forward update.

The complete native inputs, candidates, rollback preimages and proofs are retained at
`G:\Codex_Workspace\DeploymentArtifacts\City_Barriers_20261018`.
`Opening_Payload.zip` contains only the selected stairway asset changes. The source
migration lives in `data/sql/updates/pending_db_world/` with the custom suffix.

The following commands describe the original keyed asset workflow. Apply the keyless
forward migration after a fresh installation when current unrestricted access is wanted.

```text
python -B apps/old-ironforge-gate/release.py prepare ARTIFACT_ROOT
python -B apps/old-ironforge-gate/release.py install ARTIFACT_ROOT
python -B apps/old-ironforge-gate/native_check.py ARTIFACT_ROOT
python -B apps/old-ironforge-gate/rollback.py ARTIFACT_ROOT
```

Prepare records per-destination semantic DBC merges and backups. Installation requires
WoW, WarcraftXLHost and worldserver closed and takes the existing shared archive/server
leases. It preserves unrelated compressed archive blocks. The historical keyed native
check uses a temporary private-phase door, preserves existing permanent gates and deletes its
disposable account/character. It tests explicit native key use, wrong-key rejection
and the measured 10-second close; use it only while keyed access is enabled. It cannot
establish rendered-client clicking, appearance or live player passage. Those remain fresh WoW checks.

Rollback refuses to remove templates while placed gates or distributed keys still exist.
It removes only the owned DBC rows and restores hash-guarded geometry preimages; later
unrelated DBC additions remain intact. The SQL linter's generic warnings about deleting
item/gameobject templates are intentional for these three new, explicitly scoped IDs:
the matching DELETE/INSERT statements make the custom migration idempotent.
