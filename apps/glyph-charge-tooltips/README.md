# Glyph charge-recovery wording

This delivery updates existing Aimed Shot, Multi-Shot and Elemental Mastery glyph descriptions.
Both the equipped glyph and its item application spell receive the same wording: six English descriptions total.
The descriptions retain their existing dynamic glyph-amount tokens and explain independent shared-charge recovery.
Elemental Mastery's glyph explicitly excludes Nature's Swiftness uses.
No glyph, modifier value, charge capacity, recovery rule, SQL definition, executable or addon behavior is added/changed.

## Core and addon verification

The core applies glyph/talent cooldown modifiers after selecting the configured base recovery and before scheduling
the charge's independent return. The existing addon consumes server SCC1 remaining-time/duration pairs and displays
the available count and earliest pending recovery on every member's button. It does not subtract glyph bonuses again.
Changing glyphs affects future spends; already-spent charges retain their cast-time recovery durations.

Actual build-12340 native casts verify the following durations without other modifiers:

- Aimed Shot: 10 seconds normally, 8 with its glyph. The Multi-Shot glyph does not shorten Aimed Shot.
- Multi-Shot: 10 seconds normally, 9 with its glyph. The Aimed Shot glyph does not shorten Multi-Shot.
- Both Hunter glyphs: the same shared pool contains separate 8- and 9-second recoveries.
- Elemental Mastery: 180 seconds normally, 150 with its glyph.
- Nature's Swiftness: 120 seconds with or without Elemental Mastery's glyph.
- The same Shaman pool contains separate 150- and 120-second recoveries.

Native fixtures use real successful casts and receive authoritative snapshots for both linked spells.
Cooldown resets isolate test cases; the cooldown cheat is not enabled. All disposable fixtures are cleaned up.
The existing Lua 5.1 addon suite passes, as does a supplementary production-addon fixture for the exact modified
durations, shared counts and handover to the next timer without restarting it. All three installed addons match source.
No core rebuild or production addon change is needed for these corrections.

## Delivery

External evidence/rollback root:
`G:\Codex_Workspace\DeploymentArtifacts\Glyph_Charge_Tooltips_20261017`.

The maintained targets are the Spell.dbc member in ChromieCraft and both G: client Patch-I archives;
the loose Spell.dbc in Dinklepack and both G: repack roots; and the two existing spell-editor authoring/export DBCs.
Maintenance sources are mirrored to each server's `Source/AzerothCore/apps/glyph-charge-tooltips` directory.
Original strings, unrelated records and every numeric spell field remain exact.
Archive publication verifies every unrelated compressed block and its hash mapping.
There are no pre-existing SQL spell overrides for these six IDs; no override/migration is created.

Commands from the active source repository:

1. `py -3.13 apps/glyph-charge-tooltips/native_check.py hunter`
2. `py -3.13 apps/glyph-charge-tooltips/native_check.py shaman`
3. Run `test_display.py` with the existing Python 3.12/Lua 5.1 dependency environment.
4. `py -3.13 apps/glyph-charge-tooltips/delivery.py prepare`
5. `py -3.13 apps/glyph-charge-tooltips/delivery.py deploy`

See `Reports/Final.json` for installed hashes, native/addon evidence, preservation and source commit.
The normal worldserver is stopped gracefully and restarted with its unchanged executable/configuration.
A fresh WoW launch is required to load the updated MPQ descriptions.
Rendered tooltip/stock/ElvUI acceptance is separate.

## Rollback

Stop worldserver normally and close WoW/WarcraftXLHost. Acquire the same server/DBC/client publication leases.
Restore each loose DBC from its verified preimage only while the current hash matches this delivery's installed hash.
For each client, restore only the saved Spell.dbc member inside the existing Patch-I archive, with the same hash guard.
Do not replace whole archives. Restore both editor copies too. Source helper paths with null preimages are newly added.
If later work has edited a guarded file, merge only the six original description strings into that later DBC.
Verify readbacks before restarting. There is no SQL, executable or production addon rollback.
