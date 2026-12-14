# Well of Eternity encounter revision

This release changes only Azshara's final council pair, Illidan's vial preparation,
Mannoroth's Fel Nova soak placement and the Dragon Soul's final fall.

- Azshara creates one cosmetic mirror image when the third council pair appears.
  Both positions aim five snapshotted Glacial Rays at the same player, with the
  existing three-second warning and six-second native channel. Overlapping lanes
  still damage each participant only once per tick. Wipes and victory remove the
  image, channels and warnings. Warnings cover the palace, including players
  beyond the server's ordinary text-emote listening range. Her original `vo_woe_azshara_event_02.ogg`
  announces the split through existing SoundEntries ID 26015.
- Private Spell/SpellVisual ID 939155 uses native alchemy kit 163: animation 123
  and the two potion objects. Illidan channels it on himself; no recipe, reagent,
  item creation or WarcraftXL change is involved. All previous DBC rows remain
  byte-identical. The updates pack uses the standard potion assets from its base
  client, as intended for that distribution.
- Mannoroth's green soak appears 20-40 yards from his current position, with a
  raid warning and the existing six-second deadline and ten-yard circle. Ground
  height and collision are checked, and consecutive positions are separated by
  at least 18 yards. If no valid position or warning can be created, that attempt
  does not punish the raid. Existing damage and player-only eligibility remain.
  Its boss warning reaches participants throughout the 125-yard encounter arena.
- The Dragon Soul falls vertically from `(3421.29, -5467.88, 64.59)` to Z `-267`
  using a native accelerating falling spline, without navigation projection.

`release.py` authors append-only DBC rows and the pending custom SQL migration.
The new image template is 939043, cloned from the deployed cosmetic helper's
flags and Azshara's existing display. No SQL spell override is added.

`verify.py` compiles actual production methods into a deterministic regression
fixture, checks all maintained DBC inputs, runs the migration twice against
temporary full-table copies and compares scoped style findings against HEAD.
The regression fixture covers 6,394 geometry/effect/soak cases, both ray counts,
transition timing, overlap ownership, failed summons, cleanup and scene movement.
`build.py` records a guarded worldserver build and broad source-input hashes.

After committing, write the exact HEAD to the external `Reports/Commit.json`,
then use `deploy.py prepare`, `stop` if needed, `install`, `start` and `verify`.
The start command holds worldserver's input stream open and remains running.
For a subsequent checked source/binary revision, use `stop`, `refresh`, `start`
and `verify`; the already-published client archives are retained.
The deployment checks input drift, saves backups outside deployment roots and
publishes to all three clients, all three server packs, source mirrors and the
existing DBC editor files. Existing configuration, executables other than
worldserver and WarcraftXL are protected. Shared archive/publication locks are
required, and the clients and worldserver must be closed during installation.

`native_check.py` checks a disposable private instance through real build-12340
packets; `--scenes-only` independently checks the authored Illidan actor and
Dragon Soul outro. Test accounts, characters and their collected appearances
are removed. These checks cannot verify rendered animation, heard audio or visual
quality. A restarted rendered client must still confirm the image, alchemy
presentation, soak terrain and the Dragon Soul's fall in the actual raid.

Evidence, before-state files and receipts are stored in:
`G:\Codex_Workspace\DeploymentArtifacts\Well_Azshara_Split_20261012`.
