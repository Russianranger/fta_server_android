# mod-shared-professions

AzerothCore module that shares profession progression account-wide. All characters on the same account benefit from the highest skill level, tier, and learned recipes across all characters.

## How it works

- On **login**, the character's profession data is saved to an account-wide store, then the best values from the store are applied back
- On **skill gain**, the new value is saved to the account store
- On **learning a recipe**, the spell is saved to the account store
- On **training a profession**, account-wide data is synced on the next player event update after the
  trainer spell finishes, so its final skill effect cannot overwrite the restored tier or cap
- Profession rank spells are restored from the shared tier/cap even when the account recipe store
  is missing the rank spell. Existing inconsistent skill values are repaired on login or training
- Only base skill progress is shared; racial, equipment, and temporary skill bonuses stay character-specific

Characters must have the profession learned to receive synced data. The module does not grant new professions.

Data persists in the account store even if a character abandons a profession.

Account-wide rank sharing retains its existing behavior across character levels and factions.
Trainer restrictions remain unchanged. The character still needs any tool required to use the profession.

## Installation

1. Place this module in `modules/mod-shared-professions/`
2. Re-run cmake and rebuild
3. Copy `conf/mod_shared_professions.conf.dist` to your server's config directory
4. Run the SQL files from `data/sql/db-characters/` against your `acore_characters` database

## Configuration

| Setting | Default | Description |
|---------|---------|-------------|
| `SharedProfessions.Enable` | `1` | Enable the module |
| `SharedProfessions.SyncSecondary` | `1` | Also sync Cooking, First Aid, and Fishing |

## Regression checks

On Windows with the Visual Studio C++ tools, run `tests/run_regressions.py --dbc <server-dbc-folder>
--output <external-test-folder>`. Optionally pass `--baseline <original-SharedProfessions.cpp>` to
reproduce the original trainer overwrite. The fixture compiles the actual module source, checks all
14 installed professions and six tiers using the supplied DBCs, and covers login repair, missing ranks,
bonus isolation, secondary-profession settings, abandonment, account isolation, and logout cleanup.
Player/database fixtures do not replace an in-game low-level trainer and gathering test.
