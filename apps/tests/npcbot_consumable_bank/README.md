# Consumable bank regressions

Generate a standalone C++20 harness from the current production bank helpers:

    python apps/tests/npcbot_consumable_bank/generate_bank_harness.py --output /scratch/bank_harness.cpp

Compile the generated file with a C++20 compiler and run it. On MSVC use `/std:c++20 /EHsc`.
The harness executes the actual reservation, transaction, deposit, withdrawal and spell-use helpers with
deterministic database, inventory and spell stubs. It covers delayed acknowledgement, concurrent requests,
partial/full deposits, rollback, full bags, last-row withdrawal, logout/reload persistence, failed preparation,
lost acknowledgement recovery and charging only once for multiple item spells.

Test the actual prepared SQL and idempotent migration against MySQL:

    python apps/tests/npcbot_consumable_bank/test_bank_sql.py --config /server/configs/worldserver.conf --mysql /mysql/bin/mysql

This requires permission to create and drop an isolated database. It creates a uniquely named
`codex_bank_test_20260928_*` schema, copies only table definitions from the configured character database,
and removes its test schema afterwards. It never edits live character rows. Credentials are read from
the supplied configuration and passed through the child process environment, not printed.

These tests do not simulate live spell scripts, networking, map updates or gameplay. Also test in game:
two stacks of the same food, deposit from the second stack, relog; full bags; immediate repeated withdrawal;
last-item use; wrong class/level and combat restrictions; an interrupted food cast; multi-spell flask buffs.
Use a disposable test character for database-disconnect fault injection.

Bank operations deliberately wait for database acknowledgement on the command thread. Their reservation
therefore outlives the save and logout cannot destroy the player during an unfinished callback. An async
conversion must provide equivalent inventory and logout exclusion. Keep the configured character database
worker count at one, as in both supplied deployments, to preserve ordering with existing inventory autosaves.
