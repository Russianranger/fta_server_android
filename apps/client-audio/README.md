# Client audio repairs

Offline, explicit repairs for client audio. The `repair_*.py` tools never modify
their input files or deploy archives. The separate raptor delivery tool requires
an explicit `deploy --apply` or `rollback --apply` action to write archives.

## Music

Run `repair_music_dbcs.py SOURCE OUTPUT MANIFEST --report REPORT.json` against an
extracted directory containing SoundEntries, AreaTable, WMOAreaTable and ZoneMusic.
Each installation must use its own baseline: the Chromie client and Dinklepack
contain private raid additions that must not be copied into the public repack.

The manifest corrects only named music file/directory fields and music references.
It preserves unrelated records, existing string bytes, timing, volume and sound
effect definitions. Broken custom playlists use their intact day/night partner or
the original area's music assignment; valid custom music at that assignment stays
in place. Audio downloads are identified in the accompanying provenance manifest.

## Gnolls

Run `repair_gnoll_events.py SOURCE OUTPUT MANIFEST` against the exact extracted
modern Gnoll2 and Gnoll2Caster baselines. Baseline and result hashes are mandatory.
Only audited event-array descriptors are modified: duplicate imported attack
callbacks and caster attack callbacks on wound animations. Geometry, animation
data, legitimate attack impact timing, sound definitions and samples are preserved.

## Raptor mount calls

The regular and swift RidingRaptor2 models have `$CAH` events in their repeating
Stand and Run sequences. With no attack target, build 12340 routes these events
to the mount's `CreatureSoundData.SoundExertionID`: sound 704, `RaptorAttack`.
The calls recur every 2.4 seconds standing and 1.2 seconds running. Multiple bot
mounts make them overlap. The October 1 repair cleared a different `$HIT` count
and left these calls active; its existing changes remain preserved.

`repair_raptor_events.py SOURCE OUTPUT` accepts the exact revisions in
`2026-10-11-raptor-events.json`, or their already-repaired outputs. It clears only
the two `$CAH` timestamp counts on animation IDs 0 and 5 in each model: four
changed bytes total. Timestamp storage, other event tracks, animation 94 and its
`$FD1` rearing call, footsteps, movement, skins, geometry and all other bytes stay
unchanged. Player mounts sharing these models also receive the correction.

```powershell
py -3 apps/client-audio/deliver_raptor_events.py prepare 'G:\ExternalRaptorDelivery'
py -3 apps/client-audio/deliver_raptor_events.py deploy 'G:\ExternalRaptorDelivery' --apply
```

Preparation captures each client's own model preimages, verifies idempotence,
unexpected-input rejection and preservation, and writes a loose `Share/Creature/`
package with import instructions. Deployment takes both shared archive locks,
requires closed WoW/WarcraftXLHost processes and exclusive archive access, and
merges only these two members into each maintained client's own `patch-ZB.mpq`.
Every unrelated compressed block and member mapping is checked, as are the
effective model paths and the five DBCs used by the sound routing. Receipts and
rollback members remain outside deployment roots. `rollback ROOT --apply` restores
the captured preimages using the same guards and preservation checks.

No SQL, DBC, server rebuild or restart is needed. After a fresh client launch,
listen for at least 60 seconds standing and running on both regular and swift
raptors, check footsteps and spacebar/rearing, and compare another mount family.
Static model and archive checks cannot establish the final audible result.

## Deployment and verification

- Merge music DBCs into each client's own Patch-I.mpq.
- Merge the two gnoll models into patch-ZB.mpq and missing music into Patch-5.mpq.
- Mirror each server's corrected DBCs to Data/dbc; repack updates use that same
  installation-relative path, without wrapper folders or work artifacts.
- Stop WoW before archive replacement. Keep full rollback copies outside deployment
  roots. Verify changed members by readback and every untouched archive block.
- No server rebuild or SQL is needed for these data changes.
- Restart WoW and test sustained day/night zone music and melee/caster gnoll attacks
  without returning damage, then normal injury and death sounds. Static verification
  does not replace this audible gameplay check.
