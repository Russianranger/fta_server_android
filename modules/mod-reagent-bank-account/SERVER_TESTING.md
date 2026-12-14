# Reagent Bank server validation

## Emptying stored items at startup

`ReagentBankAccount.EmptyOnStartup = 0` retains all contents and is the shipped default.
Back up the character database's `mod_reagent_bank_account` table before setting it to `1` for a restart.
The startup hook synchronously deletes all item rows, verifies the empty table, and resets storage revisions
before accepting bank requests. Character, account and shared banks are covered regardless of storage mode.
Ordinary inventories, sharing memberships/invitations, storage metadata and deposit exclusions are preserved.
Failure to read or verify the operation leaves the bank unavailable instead of serving stale data.

Return the setting to `0` after the intended restart: keeping it at `1` empties banks on every startup.
`.reload config` never performs this operation, even if the setting is changed to `1` while players are online.
The startup clear also runs when the bank command API is disabled. Verification must exercise both disabled
and enabled settings against a disposable database copy, not the live contents.

This checklist covers the server-side storage, migration, sharing, and paged
list protocol. Run it on a copy of the character database first. Keep both the
worldserver log and SQL general/error log while testing.

## Preflight database checks

The storage table must have exactly one owner key on every nonzero row:

```sql
SELECT account_id, guid, item_entry, item_subclass, amount
FROM mod_reagent_bank_account
WHERE amount = 0
   OR (account_id = 0 AND guid = 0)
   OR (account_id <> 0 AND guid <> 0);
```

The configured storage mode must agree with the row shape. `account` rows use
`account_id <> 0, guid = 0`; `character` rows use
`account_id = 0, guid <> 0`.

```sql
SELECT setting, value
FROM mod_reagent_bank_account_meta
WHERE setting = 'storage_mode';

SELECT
    SUM(account_id <> 0 AND guid = 0) AS account_rows,
    SUM(account_id = 0 AND guid <> 0) AS character_rows
FROM mod_reagent_bank_account;
```

Check share data for rows that require repair. Startup removes zero/self rows,
flattens chains to their terminal owner, and fails closed on cycles.

```sql
SELECT member_key, owner_key
FROM mod_reagent_bank_share_members
ORDER BY member_key;
```

At startup, review `ReagentBankAccount` warnings for stored entries whose live
item template is no longer a supported stackable trade good or gem. Those rows
are intentionally preserved for administrator recovery. Supported rows with a
stale `item_subclass` are repaired automatically from the live item template.

## Runtime cases

1. Put more than 15 distinct entries in one category. Open every category page
   and every search page, including the final partial page. Verify each item
   entry appears exactly once and the reported type/amount totals match SQL.
2. While one client is between page 0 and page 1, deposit or withdraw from the
   same resolved bank on another online character. The next request carrying
   the old revision must receive `RBANK:STALE`, and the client must restart at
   page 0 instead of combining two different snapshots.
3. Alternate deposits and withdrawals rapidly from two online characters on
   the same account with `AccountWide = 1`. After every operation, compare the
   item count in bags plus `mod_reagent_bank_account.amount` with the starting
   total. Repeat across logout/login and `/reload`.
4. Deposit an item, edit only its stored `item_subclass` to an incorrect value,
   and restart or reload server configuration. Verify startup repairs the value
   and the item remains listable and withdrawable.
5. Insert a legacy share chain such as `A -> B`, `B -> C`, then restart. Verify
   both rows resolve directly to C and all three clients see C's bank. Insert a
   cycle such as `A -> B`, `B -> A`; startup must keep storage unavailable and
   log the cycle without changing balances.
6. Before accepting a share invite, set the same item on owner and member so
   their sum exceeds 4,294,967,295. Acceptance must be rejected and neither
   balance nor membership may change.
7. Toggle `AccountWide` with `AutoMigrate = 1`. Verify every source balance is
   preserved and the metadata changes only after migration. Repeat with an
   orphan owner row and with a merge overflow; storage must fail closed and the
   original rows and metadata must remain unchanged.
8. Stop and restart worldserver, then log in and reopen the bank. Revisions may
   be regenerated, but the list and SQL balances must be unchanged.

## Protocol v2

Protocol v2 appends `revision:requestId:2` to `BEGIN` records and
`revision:requestId` to matching `END` records. Context-bearing requests use an
unambiguous marker:

```text
.rbank open ctx <requestId>
.rbank list <category> <page> <sort> ctx <expectedRevision> <requestId>
.rbank search <page> <sort> <category> ctx <expectedRevision> <requestId> <query...>
```

If a nonzero expected revision no longer matches the resolved storage owner,
the server sends `RBANK:STALE:<requestId>:<currentRevision>` without emitting a
mixed page. Legacy requests without `ctx` remain accepted.

## Build

Reconfigure only if module CMake inputs changed, then build the aggregate module
target followed by `worldserver` in the server's configured build tree. A
successful compile does not replace the two-client runtime and SQL balance
tests above.
