# A Special Surprise kill credit

The execution prisoners spawn wounded. MapCreatureRates finalizes their damage requirement against maximum
health, so killing a freshly loaded prisoner can fail the loot/quest-credit threshold. Full-health respawns
can succeed, explaining the intermittent result. Eredar uses quest 12748 and Kug Ironjaw (29072).

The pending migration adds the existing `CREATURE_FLAG_EXTRA_NO_PLAYER_DAMAGE_REQ` flag only to the 12
execution prisoners. Normal killer, pet-owner and group credit remains in the core. It does not grant credit
for merely watching the dialogue or change race assignments, spawn health, dialogue, outfits or global scaling.
No C++ runtime, client asset, DBC or spell override change is required.

Run `verify.py` before publishing: it applies the actual SQL twice to a connection-local temporary table,
checks every creature's flags and runs the production damage-requirement functions against the live quest data.
`deploy.py publish` requires the server to be stopped; the existing updater applies the migration on startup.
`deploy.py verify` checks the applied SQL, protected quest data and all published copies.

Evidence, findings and the loose SQL package are under
`G:\WoW Stuff\Tools-master\Special_Surprise_Credit_20261009`.
Full server compilation is unnecessary. A fresh in-game execution remains the final gameplay check.
