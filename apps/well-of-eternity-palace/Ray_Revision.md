# Five Glacial Rays and summoned magi

This revision supersedes the three-ray C'Thun-model rendering change in `README.md`.

Azshara fires five fixed directions after a three-second warning. Each lane is 100 yards long and
5 yards wide, with four 2,200-base-damage Frost ticks over four seconds. Targets are filtered into the
straight lanes; overlaps still hit once per tick. Four contiguous 25-by-5 telegraph segments describe
each lane. Existing NPCBot warning coverage reads their actual scale and follows the same width.

The visual uses spell 820089's existing Glacial Ray channel kit 950008, its model attachment 950002,
and effect 950016. Spell 939141 is a harmless four-second channel, defined only in Spell.dbc; its private
visual 939141 retains that original channel attachment. Five invisible native casters at unit scale
play the effect. No ray art is used as a creature model, and the Queen's enlarged scale does not scale
the effect. The original 820089 spell, model, textures, particle settings, alpha, attachment offsets,
and effect scale are unchanged. A failed carrier/channel cancels the damage instead of leaving an
unmarked lane. Warning, reset, evade, and defeat cleanup remain bounded and own all their helpers.

The magi entries 939021-939023 already had the correct race-4 outfits and display 55 in the live database.
The active client and server also agree on the current Night Elf model and skin records. The client's
creature cache already selects display 55 for the observed Flame and Frost magi; another cache clear
or restart is not an established solution. CreatureDisplayInfo.dbc is preserved, including unrelated
NPCs that still use the old baked displays. Their persistent templates now retain the same native
mirror-image request flag that the dress module sets at startup. A single delayed appearance refresh
uses the existing dress module to send their outfit after the summon is visible to each nearby client.
It is canceled on reset, evade, or death, and never sends an unknown creature to a client. This covers
a missed initial outfit request without changing clothing, customization, or combat statistics.
Summon-time logging records actual display, native display, mirror flag, and refresh recipients.
Missing initial outfit delivery remains a hypothesis; native inspection is still required to confirm
whether this resolves the reported distortion. The database records alone do not prove client rendering.

The supplied October 9 22:10:53 crash is an access violation at 0x004EFE21 while reading a flag at
ESI+0x3c. The pasted stack does not establish which spell or NPC caused it. No WarcraftXL, driver, global
particle settings, or unrelated assets were changed based on that stack alone.

Preparation: `ray_revision.py prepare`, `ray_revision.py verify`, `ray_revision.py stage`, commit and
`ray_revision.py build`. Close WoW, WarcraftXLHost, and worldserver before `ray_revision.py publish`.
The normal server updater applies the small pending SQL update; it creates no spell overrides.

The loose Share folder overlays Source/AzerothCore and Server. Import Client/DBFilesClient members into
Patch-I.mpq with their complete relative paths. This payload expects the existing matching custom client
and spell-820089 assets. Merge owned DBC records first when a recipient's tables differ.

Native acceptance: restart WoW; inspect all three summoned magi; test all five rays inside and just
outside the warnings, overlaps, NPCBot avoidance, and wipe/cancel cleanup. Confirm both visible beam
scale and client stability. Automated tests, compilation, and startup do not prove native rendering.
