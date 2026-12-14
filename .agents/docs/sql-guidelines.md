# SQL guidelines

## Adding SQL updates

1. `cd data/sql/updates/pending_db_world/` (or `pending_db_auth` / `pending_db_characters`).
2. `./create_sql.sh` generates an empty `rev_<timestamp>.sql` to write into.
3. Conventions (linted): every `INSERT` preceded by a matching `DELETE` (idempotency); no double semicolons; no multiple blank lines; InnoDB engine.

Run the linter before claiming a change is done: `python apps/codestyle/codestyle-sql.py` (compares to origin/master).

## Data conventions

- `smart_scripts` edits always rewrite the full block — `DELETE` + `INSERT` of every row for the `(entryorguid, source_type)` pair, with the `DELETE` matching both columns — never a partial `UPDATE`, not even for a comment-only fix.
- `creature_immunities`: negative ids are curated shared sets — reference them via `creature_template.CreatureImmunitiesId`, never edit them or allocate new ones. Positive ids are single-creature sets — reuse an existing set only on an exact match; to extend a creature's immunities, insert a superset under a new id and point the creature's `CreatureImmunitiesId` at it.

## DBC edits and database overrides

- Inspect the deployed DBC and the live override table before changing spell data. Save which rows already existed.
- When the DBC supplies the definition, update the relevant client/server DBCs. Do not create `spell_dbc`,
  `spellrunecost_dbc`, or other duplicate override rows merely to mirror a DBC edit or package it as SQL.
- Preserve required pre-existing overrides, including our latest changes to those rows. A DELETE/INSERT replacement
  of a pre-existing row is still an update for this rule; the row's before-state determines ownership.
- Introduce a new override only for a concrete runtime requirement that the deployed DBC does not already satisfy.
  Document that requirement. A new custom spell is not, by itself, a reason to duplicate its complete DBC definition.
- To remove accidental duplicates, establish that they were newly added and that every maintained DBC retains the
  intended values. Use a narrow forward cleanup migration in `pending_db_*`, deploy it to maintained source/runtime
  SQL folders, and preserve all unrelated rows and required pre-existing overrides.

## The three databases

- `acore_auth` — accounts, realm list, IP/account bans, session keys. Shared across all realms.
- `acore_characters` — per-character state: characters, inventory, in-progress quests, mail, guilds, arena teams, achievements. One per realm.
- `acore_world` — static game content: creature/gameobject/item/quest templates, spawn lists, loot tables, SmartAI scripts, gossip, conditions. Read-mostly; rebuilt from SQL.
