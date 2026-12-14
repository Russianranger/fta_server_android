# Account challenge rewards and reagent-bank startup clearing

Both options ship disabled:

```ini
LevelingChallenges.AccountWideRewards = 0
ReagentBankAccount.EmptyOnStartup = 0
```

The first belongs in `configs/worldserver.conf`. Setting it to `1` shares earned challenge completions,
achievements, titles and bonuses within the same account. Active selections, failures, restrictions,
hunters, XP and Privation reserves remain personal. Config reload changes bonus scope; native achievements
and titles already granted remain learned. The persistent account ledger is maintained even when sharing
is disabled, so later enabling includes earlier earnings and survives deletion of an earning character.

Individual completion masks are combined, but stack tiers use only the highest tier actually earned
by one character. Mastery is copied only from a completed personal full run. Combining separate
characters cannot manufacture simultaneous stack rewards or full-run mastery. Personal serialized
records retain their existing format and are never populated from account earnings.

The second option belongs in `configs/modules/mod_reagent_bank_account.conf`. Back up the character
database's `mod_reagent_bank_account` table before enabling it for an intended restart. It empties
stored items for every character/account/shared owner, verifies the result and resets storage revisions.
It preserves bag inventory, sharing memberships/invitations, metadata and exclusions. Reloading config
never clears items. Return the setting to `0` afterward: leaving it enabled clears banks on every startup.
Read/delete verification failures make the bank unavailable instead of serving stale contents.

## Verification and deployment

Use Python 3.12+ with `-X utf8`. The tools use the existing local CMake/Visual Studio installation,
Google Test source and Lua 5.1/Lupa runtime. They read SQL credentials from the server config in process;
credentials are not command-line arguments or console output. Evidence and original-file snapshots are
kept outside deployment roots at:

`G:\Codex_Workspace\DeploymentArtifacts\Account_Challenge_Rewards_20261014`

Run `maintenance.py backup` once before installation. `maintenance.py database-tests` restores that
backup into a uniquely named disposable database, replays the migration twice, tests concurrent account
upserts and bank deletion, verifies preservation of live data and removes only its own fixture database.

`maintenance.py native` compiles the production rules and extracts actual manager/reagent startup methods
into controlled native fixtures. The tests cover completion delivery, failed/forfeited challenges, repeated
clears, config toggles, restart/import, account isolation, gold/reserve rules, corrupt records, genuine stacks,
and bank failures/reload behavior. Player/DB sinks in these fixtures are mocked; this is not an in-game test.

`check.py` runs scoped repository C++/SQL codestyle checks and the actual Lua UI under Lua 5.1 with mocked
WoW frames. `maintenance.py build` builds worldserver and checks that native source inputs stayed unchanged.

`deploy.py stage` prepares narrow merges for all three maintained server roots and the two full source mirrors.
The update pack receives runtime files without adding a source tree or task tools.
`deploy.py publish` requires a stopped worldserver, no online players, passed checks and unchanged build
inputs. It saves the affected original files, applies the idempotent table-creation migration, publishes
the binary/symbols and scoped Lua/config/SQL/source files, and verifies their hashes. Existing unrelated
configuration is preserved. `deploy.py verify` checks installed hashes, disabled options and bank contents.

After startup, `native_validation.py` exercises actual build-12340 sessions using disposable accounts and
characters. A normal quest XP reward completes a prepared campaign; native achievement/title grants,
live bonus aura effects, account isolation, config off/on/off and real quest gold payments are checked.
These passive auras are rebuilt from the challenge ledger; they are not expected in `character_aura`.
Temporary config changes are restored, fixture characters are removed through the native protocol, and
fixture-only account data is cleaned up. The live reagent bank is never emptied. These packet tests do
not render the client. Restart after cleanup to discard the temporary accounts' in-memory reward cache.

With the regular worldserver stopped, `bank_startup.py` clones the character database and module configs,
starts the installed executable on loopback port 18085 with clearing enabled only in that copy, verifies
the native startup deletion and preserved sharing metadata, then stops it and removes its temporary database.
The live bank and live configuration remain untouched. Start the normal worldserver again afterward.

The new pending character migration creates the account ledger and ensures the existing bank storage
schema exists before prepared statements initialize. It does not alter existing bank rows. No client
MPQ, DBC, launcher, WarcraftXL or authserver changes are needed.
