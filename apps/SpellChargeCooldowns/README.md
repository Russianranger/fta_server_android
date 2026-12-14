# Spell Charge Cooldowns

Server-authoritative player spell charges with an ElvUI/stock action-bar display.
The addon discovers configured spells from the server; instructions for adding
spells are also at the top of `SpellChargeCooldowns.lua`.

## Configuration

The WORLD database table `spell_charge_cooldowns` controls the feature:

| Column | Meaning |
| --- | --- |
| `spell` | First-rank spell ID; its entire rank chain shares one pool |
| `maxCharges` | Maximum available charges, from 1 through 8 |
| `recoveryTimeMs` | 0 uses RecoveryTime, falling back to CategoryRecoveryTime; otherwise base milliseconds |
| `comment` | Your description |

Cooldown modifiers apply to the base recharge when each charge is spent. Every
cast starts its own independent timer. With three charges and a 30-second
recharge, casts at t=0, t=3 and t=6 return at t=30, t=33 and t=36. Spending a
recovered charge leaves the other timers alone. This applies to every configured
spell; no per-spell Lua list is needed.

Stock and ElvUI buttons show the available count and one recharge sweep: the
charge due back next. On recovery, the sweep switches to the next pending timer
with its existing progress. Equal deadlines return together; a shorter modified
recharge can finish before an older timer. Spells with a GCD retain that display
while usable; off-GCD spells such as Grappling Hook keep their recharge sweep.

To add a spell, replace 12345 with its first-rank ID and run against the WORLD database:

```sql
DELETE FROM `spell_charge_cooldowns` WHERE `spell` = 12345;
INSERT INTO `spell_charge_cooldowns` (`spell`, `maxCharges`, `recoveryTimeMs`, `comment`)
VALUES (12345, 2, 0, 'My charge spell');
```

For six-second Crusader Strike recovery without a DBC edit:

```sql
UPDATE `spell_charge_cooldowns` SET `recoveryTimeMs` = 6000 WHERE `spell` = 35395;
```

Restart worldserver after changes, then relog or `/reload`. New spells need no
Lua edits or additional recompilation once this implementation is deployed.
The original installation migration seeds only Crusader Strike, using its existing recovery time.

### Shared category charges

`spell_charge_cooldown_links` links another first-rank spell to an existing
definition. Existing rows for both spells can remain:

| Table | Configuration |
| --- | --- |
| `spell_charge_cooldowns` | `spell=19434`, `maxCharges=2`, `recoveryTimeMs=0` |
| `spell_charge_cooldowns` | `spell=2643`, `maxCharges=2`, `recoveryTimeMs=0` |
| `spell_charge_cooldown_links` | `spell=2643`, `sharedSpell=19434` |

To add this link while retaining both existing definition rows and their values:

```sql
DELETE FROM `spell_charge_cooldown_links` WHERE `spell` = 2643;
INSERT INTO `spell_charge_cooldown_links` (`spell`, `sharedSpell`, `comment`)
VALUES (2643, 19434, 'Multi-Shot shares Aimed Shot charges');
```

For another shared pool:

1. Choose a main spell and configure its **first-rank ID** in
   `spell_charge_cooldowns`, with the desired capacity and recovery time.
2. Replace `2643` above with the other spell's first-rank ID and `19434` with the
   main spell's first-rank ID. Keep existing definition rows; if the linked spell
   has a row, its `maxCharges` and `recoveryTimeMs` must match the main row.
3. Additional members each link directly to that same main spell. Do not chain
   links or point a spell at itself. Leave unrelated definitions and character
   charge state unchanged.
4. Restart worldserver, then relog or `/reload`. Once this core version and the
   links-table migration are deployed, adding valid pools requires only SQL;
   no further C++ build or addon edit is needed.

Aimed Shot and Multi-Shot, including all their ranks, then share **two total
charges**. Either cast spends one. With casts at t=0 and t=3, charges return at
t=10 and t=13 before spell-specific cooldown modifiers. Both buttons show the
same count and the next return. Readiness restores the shared pool. Only knowing
Multi-Shot does not require knowing Aimed Shot to use or save that pool.

Change the canonical row to adjust capacity/recharge for both spells. If the
linked member also has a row, keep its capacity/recharge equal to the canonical
row; inconsistent definitions reject the pool with a server log error. For a
shared pool, `recoveryTimeMs=0` uses the cast spell's personal RecoveryTime when
present, otherwise its CategoryRecoveryTime, following normal core cooldown rules.
Aimed Shot has a personal recovery added by the core; Multi-Shot uses category
recovery. Both default to 10 seconds. Personal and category cooldown modifiers,
including the category exemption flag, retain their normal rules. Each spent
charge keeps the duration calculated for the spell that spent it. A positive
SQL override replaces both existing base cooldown components before modifiers.
The existing character table saves the pool once under its canonical spell ID.

Linked members must have the same spell family and nonzero cooldown category,
a category recovery time. A personal RecoveryTime is also supported. Links cannot
point to another link. A member row does not create an additional charge pool.
Unconfigured category spells retain their ordinary category restrictions.

Passive, channeled, cooldown-on-event, unlinked category cooldowns, invalid IDs,
non-first-rank IDs and unsupported charge counts are rejected in the server log.
Per-charge intervals are limited to one day. Existing spell-specific cooldown
reset scripts must be reviewed before registering their spells. In particular,
the old Blink dummy-spell scripts would reset the new pool and need migration
before Blink is enabled here. NPCBots keep their existing behavior.

## Installation and upgrade

For shared-category support, apply
`rev_1790018828_shared_spell_charge_pools_zz_custom.sql` to the WORLD database
before starting the new server. It creates the links table and links Multi-Shot
to Aimed Shot, preserving every existing spell definition and its values.
The Aimed Shot definition must already exist. The intended configuration keeps
both shot rows at two charges with recoveryTimeMs=0 (both default to 10 seconds).
Keep `character_spell_charges` unchanged. Install addon version 2.1.1,
build/deploy the updated worldserver, restart the server and fully restart WoW.
The addon timer implementation and protocol are unchanged from 2.1.0; the core
now sends updates and native cooldown corrections to all members of a pool.

The addon can be installed first: it still understands the previous sequential
server messages until the server is upgraded. The new server sends `SCC1` records
of the form `P<TAB>spell<TAB>maximum<TAB>available<TAB>usesGcd<TAB>remaining:duration,...`
with times in milliseconds (the final field is `0` when full). It requires the
new addon; older addons do not understand independent timer snapshots.

Existing saved deadlines are retained exactly during the upgrade. Charges
already saved under the old sequential rules keep their old deadlines until
they recover; every new cast uses independent recovery. Wait for full charges
before the first timing test. No character progress is reset during deployment.

For a fresh installation:

1. Apply `rev_1789776000_spell_charge_cooldowns_zz_custom.sql` to the WORLD database.
   Add the Aimed Shot/Multi-Shot definition rows shown above if absent.
   Then apply `rev_1790018828_shared_spell_charge_pools_zz_custom.sql`.
2. Retain the existing CHARACTERS table `character_spell_charges`. Its schema and
   existing Crusader Strike rows remain compatible. The original
   `rev_1789689600_crusader_strike_charges_zz_custom.sql` is needed only for a new
   installation without that table. Do not put spell definitions in this table.
3. Build/deploy the updated worldserver and restart it. The world table must
   exist before the new prepared statements are initialized.
4. Move the old `Interface/AddOns/CrusaderStrikeCharges` directory out of AddOns.
   Install `SpellChargeCooldowns` there and restart WoW. Do not run both addons.

The TOC contains `X-WarcraftXL-Required: 1`, the existing WarcraftXL policy tag
that enables and locks required addons in the addon managers. No DLL changes are
needed. The addon accepts the old Crusader Strike server messages during a staged
upgrade, but generic definitions and GCD repair need the new server.

## Behavior and fixes

ElvUI receives the effective timer through its button's `GetCooldown` method,
before its library draws the cooldown. The addon no longer paints over ElvUI's
native timer every 100 ms. Native item/spell behavior is restored when a button
changes actions. Stock bars retain their charge count and recharge display.
The addon keeps an observed GCD sweep through the brief native clear/restore
packet gap, without extending its deadline. Player cast failure/interruption
and world entry reset this visual cache. Unchanged cooldown events no longer
force full ElvUI button refreshes. Independent recovery requires both the updated
core and addon; an addon reload alone cannot change server recharge behavior.

The server sends addon snapshots separately from native cooldown corrections.
Queries never clear cooldowns. Corrections from casts, recovery, resets and login
wait until the spell's GCD category is inactive, preserving the native shared GCD
animation on other buttons. Charge exhaustion is always checked by the server.
When another spell starts immediately after a GCD, pending corrections are sent
before the new GCD and its native display is reasserted at the start. Chaining
other spells therefore cannot indefinitely postpone making a charge usable.
The GCD restoration packet uses an explicit one-millisecond spell cooldown when
charges remain, or the actual cooldown when exhausted. A zero packet duration
means "use the DBC cooldown" in the 3.3.5 client; it would incorrectly lock a
ready charge spell for its full normal cooldown. This is a core packet fix and
does not require changing either SQL table or the addon Lua.

Recoveries persist transactionally with character saves and continue offline.
Changing talents does not refill charges. Spell resets refill the shared rank
pool; arena resets respect the normal short-cooldown restriction. A crash can
lose unsaved changes, consistent with ordinary character-save durability.

## Verification

Run `tests/test_addon.py` using Python with `lupa.lua51` installed; an optional
argument supplies a separate Lupa module directory. It exercises the 30/33/36
example, earliest-deadline display, reusing recovered charges, equal and reordered
deadlines, relog snapshots, 1..8-charge configuration bounds, off-GCD spells,
GCD presentation, idle animation stability, repeated LAB updates, stock buttons,
macros, item paging, validation and legacy-server messages.

C++ timer regressions are in `src/test/server/game/Spells/SpellChargeStateTest.cpp`.
They require the repository test build. The source and Lua tests do not establish
that the server compiles or that packet behavior is correct in the native client.

After a server build and full WoW restart, test:

- First and second casts: all normal GCD spells show the GCD, with no ElvUI strobe.
- Alternate a charge spell with another GCD spell without pausing between GCDs.
- Cast after the GCD with one charge left; a third cast is blocked at zero charges.
- Recover, spend again, and verify that an existing recharge never restarts.
- From full charges, cast Grappling Hook 301668 at t=0, t=3 and t=6; verify returns
  at t=30, t=33 and t=36 and that a fourth cast before t=30 is rejected.
- Spend the t=30 charge immediately; verify the others still return at t=33 and
  t=36, while the reused charge returns 30 seconds after its new cast.
- Confirm the visible sweep follows the next pending timer without restarting.
- Configure another spell through SQL; confirm its capacity and recharge apply.
- Cast Aimed Shot and then Multi-Shot after the GCD: both buttons go 2 -> 1 -> 0.
  A third cast of either must fail; the two charges return independently.
- Downrank either shot and verify it uses the same two charges. Test a hunter
  who only knows Multi-Shot, including relogging with one charge missing.
- Use Readiness with both charges spent; both buttons must return to two.
- Test Multi-Shot cooldown modifiers: only that cast's recharge is modified.
- Downrank that spell and verify all ranks share the same pool.
- Log out/relog, `/reload`, page to items/macros, and unlearn/relearn a charge spell.
- Exercise cooldown reductions, `.cooldown`, and arena resets.

This revision still needs a server build and focused in-game verification.

Rollback: restore the previous server and the backed-up SpellChargeCooldowns
addon together. The new links table can remain for an older server, which ignores
it and rejects category-charge definitions. No original definition rows need
restoring; the shared-pool migration leaves them untouched. To avoid older server versions
misinterpreting independent saved deadlines (especially equal deadlines), return
all charges before saving/logout and rolling back the server.
