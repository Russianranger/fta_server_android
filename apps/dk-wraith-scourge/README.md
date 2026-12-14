# Wraith Walk aura, Scourge Strike tuning and free Death and Decay

Current Scourge Strike tuning, revised 2026-10-09: **85% weapon damage, 14% additional Shadow
damage per disease, 20 base RP** on all four ranks. `scourge_revision.py` and the later pending
`rev_20261009223000_scourge_strike_tuning_zz_custom.sql` apply this narrow correction. They change
only the two damage effect values, preserve every other DBC byte and rune-cost record, and
verify SQL idempotency, deployment copies and server startup. Findings are saved in the
`Scourge_85_14` subfolder of the tool/evidence roots below. Restart WoW for the revised tooltip;
live combat verification remains required. The original 90/16 revision is documented below
as history; do not replay the older authoring/deployment scripts over this correction.

This data-only revision supersedes Wraith Walk's failed native attack-cancellation workaround.
The user reported that attacking still produced "Can't attack while channeling" and authorized
an aura fallback. The installed build-12340 melee validator at 0x72C01F rejects a recognized
channel regardless of its allow-actions attribute. Its 0x1000 interrupt-bit test controls the
error message, not whether the attack succeeds. The earlier WXL hook's ready log and passing
stub fixture did not establish successful gameplay cancellation.

Wraith Walk (979600) becomes an instant, four-second aura with no channel bar. Both channel
bits, the channel-name bit, allow-actions-channel bit and ChannelInterruptFlags are cleared.
AuraInterruptFlags remains 0x3004. The existing compiled script stops prior autoattack at
activation, removes roots, ends the aura on casting or attacking, and also detects out-of-range
autoattack starts within 100 ms. Aura removal safely handles the absence of a channel object.
Incoming damage and ordinary movement do not end the aura. Speed remains +70%; cooldown remains
45 seconds with one use. Canceling does not refund the cooldown. `/stopcasting` no longer ends
this aura; right-click its buff or use `/cancelaura Wraith Walk` for manual cancellation.

SpellVisual, SpellVisualKit, SoundEntries and the sound asset are unchanged. The accepted ghost
particles, model transparency and cast sound belong to those retained records. WarcraftXL's
hover callback already reads the active aura, so it does not require a channel. Broken/Tuskarr
and Levitate presentation fallbacks are retained. The old Wraith-only attack hook is dormant
when this spell has no channel; no new client hook or runtime rebuild is required.

Scourge Strike's database rank chain contains 55090, 55265, 55270 and 55271. All four change:

| Component | Before | After |
| --- | --- | --- |
| Weapon damage | 70% | 90% |
| Additional Shadow damage per disease | 12% of physical damage dealt | 16% |
| Base Runic Power generated | 15 | 20 |

The native die-side offset makes the authored effect base points 89 and 15. The existing
rank-specific bonus-damage field is preserved; native weapon-percent scaling and tooltip
expressions remain in place. The damage script reads the disease percentage from its dummy
effect; glyphs, disease counting, talents and equipment bonuses retain their existing behavior.
The rank-exclusive SpellRuneCost rows 1145, 1174, 1176 and 1177 change RunicPower from 150 to 200
internal units. Rune costs stay one Frost and one Unholy. Players and NPCBots use this same
rune-cost store and their existing income multiplier. NPC-only Scourge Strike variants and
the Shadow trigger 70890 are untouched. No C++ code changes are needed.

Death and Decay ranks 43265, 49936, 49937 and 49938 become free by clearing Blood, Unholy and
Frost in their exclusive rune-cost rows 101, 791, 792 and 793. No mana/Runic Power costs exist
in those four spell records. Their 15 base Runic Power generation, 30-second base cooldown,
damage, talents, range and targeting remain intact.

NPCBot production methods are compiled into a focused fixture using the candidate data.
It verifies all four free Death and Decay ranks with every rune on cooldown, no runes consumed,
and unchanged 15 RP generation. Every Scourge Strike rank still requires and spends a Frost/
Unholy pair and generates 20 RP. The actual AoE decision still selects free Death and Decay
with depleted runes, retains target selection and Shadow-immunity checks, and Unholy still
prioritizes Scourge Strike on a diseased target. Two strikes provide 40 RP and the existing
Death Coil priority spends it when the runes are exhausted. No speculative AI rewrite is needed.

`data.py` prepares each destination's Spell and SpellRuneCost DBC independently and authors the
pending SQL migration. The sparse server Updates folder lacked SpellRuneCost.dbc, so its new
file is seeded from the current F: server DBC and receives only the eight owned row changes.
`verify.py` checks native attack rejection, exact data scope, real SQL applied twice to temporary
table copies, and compiled production Wraith callbacks including no-channel cleanup.
`deploy.py preflight`, `publish` and `validate` protect runtime binaries and visual tables,
merge only the requested MPQ members, verify every unrelated compressed block, and check live
SQL, its updater receipt and the restarted server. Stop the idle server gracefully before
publication and start that same executable afterward. No full archive backups are created.

Maintained clients: ChromieCraft, G: From_The_Ashes_Client and its Updates folder (Patch-I.mpq).
Maintained servers: F: Dinklepack, G: From_The_Ashes_Repack and its Updates folder (Data/dbc,
runtime pending SQL and source mirrors). Reports are external to deployment roots:

- `G:\WoW Stuff\Tools-master\DK_Wraith_Scourge_20261009`
- `G:\Codex_Workspace\DeploymentArtifacts\DK_Wraith_Scourge_20261009`

Fresh-client gameplay verification remains required. Restart WoW and check Wraith Walk's
right-click, Attack-button, `/startattack` and spell cancellation; moving/idle hover, ghost
state, root removal, expiration and cooldown. Verify Scourge Strike tooltips on each rank,
Runic Power gain with normal modifiers accounted for, and damage with zero, one and multiple
diseases for both players and DK NPCBots. Cast Death and Decay with all runes depleted and
check its cooldown, unchanged generation and damage. Data/callback/startup checks are not
combat-log or rendered gameplay proof.
