# Warrior shout duration

Set the nine player Battle Shout ranks and ten Commanding Shout ranks to a 30-minute base duration.
The Commanding Shout chain includes the seven custom early ranks, 601300-601306.

```text
python patch_shouts.py Spell.dbc SpellDuration.dbc output/Spell.dbc
```

The patch validates each spell's identity and changes only its DurationIndex (field 40).
It reuses a fixed 1,800,000 ms row from SpellDuration.dbc; it never edits that shared duration table.
Demoralizing Shout, Intimidating Shout, creature variants and unrelated spells retain their prior bytes.
Booming Voice and glyph modifiers retain their normal effects on the new base duration.

NPCBot warriors have a separate duration override in `bot_warrior_ai.cpp`. Its Battle/Commanding
Shout duration is also 30 minutes; the existing Demoralizing Shout multiplier is unchanged.
Deploy the rebuilt worldserver together with the server/client DBCs for this bot change.

Prepare server and client copies independently, preserve rollback files, then merge only
`DBFilesClient\Spell.dbc` into the current `Data\Patch-I.mpq`. Keep the client closed during archive
replacement. Restart worldserver to load its DBC; restart WoW to load the client DBC.
Verify the complete rank chains and SQL overrides against the live world database when available.
Archive readback and server startup do not replace an in-game cast check.
