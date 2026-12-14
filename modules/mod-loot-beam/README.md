# Per-viewer WarcraftXL loot colours

Adapted from manatactical/wxl-loot-beam commit fd75b76, GPL-3.0-or-later.
The client effect is integrated into our WarcraftXL core and independently toggled in both launchers.

`LootBeam.Enable = 1` in configs/modules/mod_loot_beam.conf enables creature colour hints.
The module uses native per-viewer loot eligibility and the reserved creature UNIT_FIELD_PADDING field.
It never writes player padding, changes loot rules/drop rates, or directs NPCBots. Remaining loot colours
refresh once per second and are patched per recipient after update-packet caching. The same refresh also
resends per-viewer lootability, including while a loot window remains open. Respawn/off clears hints.

Quest Loot Party copies use the existing personal quest lists. One viewer taking their copy does not
remove another viewer's hint; ordinary group rolls and round-robin ownership retain the native rules.

No SQL or DBC changes. Reconfigure and rebuild worldserver after adding the module. Deploy its executable,
PDB and config to the active Dinklepack and both G repack roots. Test solo, group rolls, round-robin,
quest/FFA loot, partial looting, bot looting, despawn and respawn in-game after startup verification.
