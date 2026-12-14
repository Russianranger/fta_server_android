# Arena banner back attachment

The active client replaces the four arena banner models in `patch-R.mpq`, while
the spell visual kits in `patch-ZB.mpq` still use `ChestEffect`. Route these effects
through explicit back attachments (attachment ID 12) instead.

| Spell | Visual kit | Effect |
| --- | --- | --- |
| 32724 | 7151 | 3228 |
| 32725 | 7153 | 3269 |
| 35774 | 7152 | 3268 |
| 35775 | 7154 | 3270 |

Run `py -3 repair.py ORIGINAL_DIRECTORY NEW_OUTPUT_DIRECTORY` against extracted
`SpellVisualKit.dbc` and `SpellVisualKitModelAttach.dbc`. The input files remain
unchanged. The script validates the original records, clears only their four
chest-effect fields, and appends four collision-free model attachments with zero
offset and rotation. Existing rows, string blocks, effect models, and scales are
preserved. Already repaired inputs are rejected rather than duplicated. Do not
run Python with `-O`, because the validation uses assertions.

Back up the active client archive before replacing these two members under
`DBFilesClient\`. Apply the same transformation separately to authoring DBCs;
their other custom records may differ from the active client's records.

Deployment on 2026-09-21 updates the active client's `Data\patch-ZB.mpq` and the
two authoring files under `F:\Desktop\Dinklepack\Data\dbc`. Rollback is under
`F:\Desktop\Dinklepack\backups\deployments\20260921-arena-banner-back`.
The complete original archive and both sets of original DBCs are retained.

No SQL or server rebuild is required. Fully restart WoW, enter rated arena, and
check both team colors and factions on players and NPCBots, including movement
and combat animations. Package/DBC verification does not establish in-game
placement; that check remains pending.
