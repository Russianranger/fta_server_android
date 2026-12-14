# Account-wide addon sets

The Wardrobe Sets tab uses `Transmogrification.EnableSets` and
`Transmogrification.MaxSets` (default 50, capped at 50). Disabling transmog or sets
blocks all set operations. Lowering the limit blocks new saves at that count but
keeps existing outfits available for loading, updating, renaming, and deleting.
Save new captures the current preview in the characters database, including
original equipment appearances, hidden pieces, and main-hand/off-hand weapon glows. Update replaces a
selected outfit after confirmation; rename and confirmed delete are also available.
Loading changes the addon draft only. Apply Look uses the existing server handlers,
which still check appearance ownership, equipment compatibility, and normal costs.
Empty equipment slots are skipped. Race, underwear, and weapon placement options
remain separate. The legacy NPC `custom_transmogrification_sets` table is untouched. Its menu
pages through 20 presets at a time, reserving room for navigation and actions.
The existing unsigned tinyint IDs support 50 sets without a schema migration.

## Installation

Apply the core pending characters update
`rev_1789879200_account_transmog_sets_zz_custom.sql` before starting the rebuilt
server. It creates `account_transmog_sets` without changing existing tables. The
core CharacterDatabase prepared statements and this module must be built together;
reconfigure CMake to discover `TransmogAccountSets.cpp`. The module loader registers
the transaction completion hook. Update the Transmogrification addon including its
TOC and new `transmogrification_sets.lua`, then fully restart WoW.

## Protocol and persistence

All requests use self-whispers on `DinkleTmog`. The server derives the account from
the authenticated session; clients never supply an owner. Requests carry IDs in
1..9999999, and replies echo them. Payloads are bounded to 230 bytes, names to 32 UTF-8
bytes, and set IDs to 1..50. Set names cannot contain pipes or control characters.
Database uniqueness is case-insensitive per account. A name may contain quotes or
percent signs; all CRUD statements use prepared parameters.

- `SetsList|request`: `SETS_BEGIN|request|configuredLimit`, zero or more `SETS_ROW`,
  then `SETS_END`. The addon adopts the limit only with a complete list.
- `SetsSave|request|id|name|data`: ID 0 allocates a free slot; other IDs replace an
  existing set. `SETS_OK` is sent only after a successful transaction.
- `SetsLoad|request|id`: returns `SETS_DATA` for the requested account's set.
- `SetsRename|request|id|name` and `SetsDelete|request|id`: existing sets only.
- `SETS_ERROR|request|code`: no optimistic local success or automatic write retry.
  `DISABLED` blocks the UI except Refresh, allowing it to recover after config reload.

Data consists of 16 comma-separated integers: Head, Shoulder, Back, Chest, Shirt,
Tabard, Wrist, Hands, Waist, Legs, Feet, MainHand, SecondaryHand, Ranged, main-hand
glow, off-hand glow. Appearance -1 restores the equipped item's original appearance;
0 hides it; positive values name item entries. Glow 0 clears the visual override.
Storage is not an unlock: loading a saved entry cannot bypass the apply handlers.

Async operations are serialized per account. Transaction guards survive logout
until the database completes the write. Read callbacks belong to the session;
write callbacks resolve a GUID and verify the session before replying. The client
ignores stale request IDs, rejects malformed snapshots, and refuses to overwrite a
draft that changed during loading. A timeout asks the user to refresh before retrying
a write, since the transaction may have completed.

## Validation

`tests/test_account_sets_database.py --mysql <mysql.exe> --port <isolated-port>`
exercises the real core prepared SQL and migration on a disposable local MySQL
instance, including account isolation, quotes/Unicode, duplicate names, and rollback.
It creates a uniquely named fixture database and retains it for inspection.

The WarcraftXL addon test `scripts/wxl-gear-recolor/tests/test_sets.py` requires
Python with `lupa.lua51`. It covers the UI protocol, hidden/default/glow drafts,
missing gear, save/update/rename/delete confirmations, limits, stale replies, and
timeouts. Mock tests and database fixtures are not gameplay proof.

In game, save a mixed visible/hidden outfit with both glows, load it after relog,
and load it on another character on the same account. Check a second account cannot
see it. Test incompatible gear, empty slots, Apply Look costs, duplicate names,
update/delete cancellation, the configured slot limit, disconnect during save,
and tab switching with the preview docked and detached. Recheck individual
Hide/Restore and Weapon Glow.

Also test limits 0, 2, 10, 25, and 50; lower the limit with higher-numbered sets already
saved and verify they remain accessible. Disable sets while a read is pending,
then enable them and Refresh. A zero limit stops new saves but permits existing-set
operations. Config changes are rechecked after the asynchronous read.
After rebuilding for this fix, `.reload config` refreshes the cached transmog rules
and collections as well. Refresh the Sets list or request an appearance page again
to see the updated settings.
