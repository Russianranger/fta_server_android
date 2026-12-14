# Raid bot fixes: Vanilla and TBC

## Changes

- C'Thun: restrict stomach recognition to the deep floor; return only bots recorded as swallowed.
- Vaelastrasz and Gluth40: record temporary bot/pet commands and restore them on death/reset.
- Geddon: restore the bomb carrier and pet on aura removal, including while moving, casting, or dead.
- Leotheras: let the whisper aura own command restoration on every removal path. The demon's fixate
  loop no longer clears newly issued stop/no-cast orders. Reset/death of Leotheras clears the whisper.
- Jan'alai: retain one hatcher at a time, then mark hatchers for killing once eight live hatchlings
  accumulate. This decision stays latched for that hatcher. Off-tanks retain hatchling pickup priority.
  Selected hatchers are protected from incidental bot/pet damage; humans can still kill them.
  Bot/pet damage stops at 36% while eggs remain, avoiding an accidental 35% mass hatch. Human damage
  can deliberately trigger the transition. Hatchers continue their normal casts until killed.
  A cleared side is detected using the nearby platform's eggs, not the opposite platform's eggs.
- Vashj: pair generators with Vashj's actual barrier channels, tolerate unmatched grid objects, and
  end a claimed channel synchronously before consuming a core. This prevents two bots from consuming
  cores for the same pending despawn. Nearby living party players receive assistance in mixed raids.
- Nefarian: choose among present standard player/bot classes; include bots in each class-call filter
  and Wild Magic polymorph. Preserve the custom raid-wide Death Grip, scoped to nearby participants.
  Lock druid Cat Form and warrior Berserker stance until the call ends, then resume normal selection.
  Priests defer corrupted direct Holy heals in favor of other tools; shared spell handling also applies
  corruption if a bot casts one. Hunter bots receive 30 seconds of ranged disarm instead of ineffective
  player weapon durability damage. Their actual items are unchanged. Clean up boss-owned call auras.
  Custom hero bot classes have no invented retail class-call equivalent and remain excluded.

Chromaggus and Kael'thas are unchanged. No SQL or DBC changes are required: existing class-call bindings
are reused, including the server-side Corrupted Totems spell. The hunter fallback applies only the
ranged-disarm aura of existing spell 57590, not its script effect.

## Files and build

Core/shared AI changes are in bot_ai, bpet_ai, bot_druid_ai, bot_warrior_ai, SpellEffects, and the new
bot_encounter_commands.h helper. Encounter changes are in the corresponding boss scripts.
Gluth40 lives in the separate Git repository at modules/mod-individual-progression; include that
module commit `4fc38e4` and the core commit together when building. No configure/build/deployment was performed.

Temporary control uses GUIDs and checks whether control flags changed before restoring the snapshot.
An identical reissued command cannot be distinguished from the encounter's existing flags. This helper
is opt-in for these encounters; ordinary send-position semantics are unchanged.

## Static validation

- Checked-in AQ40 spawns: all 17 ordinary-floor false positives are excluded; the deep trigger and
  all four scripted stomach anchors remain inside. Eleven other raid map IDs remain outside.
- Checked-in Zul'Aman spawns: each 30-yard platform query includes its 20 eggs and excludes the other 20.
- Local Spell.dbc and checked-in spell_script_names: all nine class-call bindings exist; the hunter
  effect is durability-percent damage, spell 57590 has the ranged-disarm aura, and the warrior/druid
  call effects use the expected stance/form. No new binding is needed.
- git diff --check passes for both repositories. Root C++/SQL and module C++ linters report existing
  failures; changed-line diagnostics are checked separately. No build or gameplay results are implied.

## Validation required after the user's build

1. C'Thun: shallow AQ40 corridor combat, swallowed owner versus bot, pets, dead bots, both tentacle
   deaths, delayed swallow during vulnerability, wipe, and a second cycle.
2. Vaelastrasz/Geddon/Gluth: a live survivor, a dead bot, pets, a carrier still casting/moving on cleanup,
   original STAY versus FOLLOW, manual FULLSTOP/FOLLOW during control, wipe, then the next trash pull.
3. Jan'alai: two hatchers, human killing the selected hatcher, eight live hatchlings, next hatcher cycle,
   both egg platforms clearing, bot-only damage holding at 36%, human-triggered early transition,
   bombing during adds, and a pure-player raid retaining its normal hatching behavior.
4. Vashj: one and multiple humans with cores, two nearby bots, missing/extra triggers, all four
   generators, the phase-three transition, and no item loss when no valid generator exists.
5. Leotheras: demon death, whisper expiration, assigned bot death, boss reset/death, original no-cast
   restrictions, and a new manual stop order during the demon mechanic.
6. Nefarian: each standard class individually and in a mixed raid; forced forms through expiration;
   priest direct heals versus HoTs/shields; hunter shots stopping then recovering; mage polymorph,
   rogue teleport/root, hostile totems/infernals, paladin blessing, DK grip, and wipe/death cleanup.

Static checks validate source/data consistency only. Existing repository-wide style failures remain;
a successful user build and live encounter tests are still necessary.

## Kael'thas recommendation (no changes made)

The largest missing piece is phase five. Bot presence currently suppresses normal Gravity Lapse and
Nether Vapor, while Nether Beam uses a direct-damage fallback. Implement a dedicated airborne mode:
assign separated 3D positions within healer range, suspend ground chasing/following, handle pets,
avoid Vapor in three dimensions, and reliably land/restore flight and movement on expiration/reset.
Then remove the bot-presence bypasses and exercise mixed human/bot raids.

Next validate coordinated Shock Barrier burst plus a reserved Pyroblast interrupt, Phoenix/Egg target
handoffs that preserve tank coverage, and recovery when an assigned advisor/weapon specialist dies.
Preserve the current custom fire/frost mechanics and scoped Living Bomb code. These are coordination
and recovery checks; they do not imply the existing phases need wholesale replacement.
