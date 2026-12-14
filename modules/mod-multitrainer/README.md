# mod-multitrainer

An AzerothCore 3.3.5a module that exposes comprehensive native trainer catalogs through one NPC.
The gossip menu, curated source policy, selected-trainer state, and purchase routing are implemented
in C++; there is no module-owned trainer mapping or spell table.

The design adapts the multitrainer concept originally attributed to CyberMist2/Asandru and published
for TrinityCore by Rochet2. The audited upstream implementation is available at
[Rochet2/TrinityCore, multitrainer_3.3.5][upstream-multitrainer].

[upstream-multitrainer]: https://github.com/Rochet2/TrinityCore/tree/multitrainer_3.3.5

## Features

- Automatically offers the player's own class catalog.
- Adds faction-appropriate teleport and portal training to the Mage catalog.
- Offers all primary and secondary professions in a C++ submenu.
- Combines normal expansion tiers and applicable profession-specialization trainers.
- Combines the native weapon-master lists into one weapon catalog.
- Deduplicates every combined catalog by `SpellId` while retaining the full native
  `Trainer::Spell` price and prerequisite data.
- Offers riding/flying training and Hunter pet training.
- Optionally limits profession and riding catalogs to each player's current Individual Progression
  expansion, including later-expansion recipes that happen to have low skill requirements.
- Independently controls whether Jewelcrafting is hidden before TBC and Inscription is hidden before
  WotLK without coupling that visibility policy to catalog filtering.
- Uses AzerothCore's native trainer availability, cost, prerequisite, level, skill, class/race,
  primary-profession-slot, reputation discount, success, and failure logic.
- Revalidates the NPC, distance, trainer flag, gossip sender, route, and player eligibility on every
  purchase.
- Clears stale selections on logout, map change, teleport, config reload, mismatched trainer packets,
  and timeout.
- Requires no core patch and does not modify normal trainer behavior.

## How it works

Rochet2's original patch adds an alternate trainer entry to `WorldSession::SendTrainerList` and keeps
that entry in session state for purchases. This module reaches the same result without changing core:

1. The shell template binds the dedicated `npc_multitrainer` `CreatureScript`, which owns Rakka's
   gossip.
2. A C++ whitelist maps each menu action to one or more existing trainer-source creature entries.
3. Class, profession, weapon, and riding routes copy native `Trainer::Spell` rows into a temporary
   `Trainer::Trainer`, apply the configured progression policy, deduplicate by `SpellId`, and sort by
   spell ID.
4. The synthetic trainer sends its native trainer window using the multi-trainer NPC as the visible
   trainer GUID.
5. A narrowly scoped packet hook handles `CMSG_TRAINER_BUY_SPELL` only while that player has an active
   multi-trainer selection.
6. The module rebuilds and revalidates the selected catalog, including the player's live progression
   stage, invokes native `Trainer::TeachSpell`, and suppresses the stock handler for that one purchase
   packet.

The spell rows still come from AzerothCore's normal `trainer`, `trainer_spell`, and
`creature_default_trainer` data. The module stores curated source entries and small
expansion-classification lists; it does not copy spell prices, skill ranks, required abilities,
required levels, or whole trainer tables into C++. This keeps database updates and `.reload trainer`
authoritative for the actual trainer rows.

When `MultiTrainer.RespectIndividualProgression` is enabled, the module reads Individual
Progression's rewarded stage quests directly. This avoids a hard build or runtime dependency on that
module while following the same stage contract and global progression limit used elsewhere in this
repository. Class catalogs stop at required level 60 in Vanilla and 70 in TBC. Explicit class-spell
deny lists audited against stock 1.12 and 2.4.3 spell data cover expansion-added trainer abilities,
talent ranks, and mage destinations, including when the optional level-adjustment SQL is not installed.
Vanilla professions use curated complete-era sources that remain intact when Individual Progression's
tiered trainer data is installed, plus a 300 cap. TBC uses Master-era sources and a 375 cap; WotLK uses
the complete catalogs.
The cap detector follows native `SPELL_EFFECT_LEARN_SPELL` wrappers to the skill spell they teach.
Small explicit deny lists handle later-expansion recipes placed on old trainers with requirements below
the previous cap. These IDs
classify catalog rows only; learning, pricing, and prerequisites still run through the full native
`Trainer::Spell` data and `Trainer::TeachSpell`.

Jewelcrafting and Inscription visibility is a separate policy. Their dedicated hide settings inspect
the same live player stage even when `MultiTrainer.RespectIndividualProgression` is disabled. If a
route is visible while catalog filtering remains enabled, it still receives the appropriate numeric
cap and expansion deny list. In particular, a TBC-stage Jewelcrafting catalog uses its Master-era
source, stops at 375, and excludes the audited WotLK additions with lower skill requirements.

Mage portal sources are selected by the player's faction. Profession catalogs use complete normal
trainer tiers plus explicit specialization sources whose native `ReqAbility` fields continue to gate
specialization-only recipes. When two sources contain the same spell, the first curated source wins.

## Configuration

Copy `conf/mod_multitrainer.conf.dist` to the server's module configuration directory as
`mod_multitrainer.conf`.

```ini
[worldserver]

MultiTrainer.Enable = 1
MultiTrainer.SelectionTimeoutSeconds = 300

MultiTrainer.EnableClassTraining = 1
MultiTrainer.EnableProfessionTraining = 1
MultiTrainer.EnableWeaponTraining = 1
MultiTrainer.EnableRidingTraining = 1
MultiTrainer.EnablePetTraining = 1

MultiTrainer.HideJewelcraftingBeforeTBC = 1
MultiTrainer.HideInscriptionBeforeWotLK = 1

MultiTrainer.RespectIndividualProgression = 0

MultiTrainer.Debug = 0
```

The settings are hot-reloadable with `.reload config`. Reloading config intentionally expires all
active server-side routes; reopen the NPC afterward. Creature identity is database-bound through
`ScriptName = 'npc_multitrainer'`, so there is no duplicate NPC-entry configuration.

`MultiTrainer.RespectIndividualProgression` defaults to `0`. If enabled together with
`IndividualProgression.Enable`, class, profession, and riding catalogs follow the player's live stage:

- Stages `0-7` (Vanilla): class spells through level 60, profession skill through 300, and basic riding.
- Stages `8-12` (TBC): class spells through level 70, profession skill through 375, and Outland flying.
- Stages `13-18` (WotLK): complete class, Grand Master profession, and riding/flying catalogs.

`IndividualProgression.ProgressionLimit` caps the effective stage before these expansion buckets are
selected.

Weapon and Hunter pet training remain unrestricted by progression. Game Masters bypass the limiter.
If the setting is enabled while Individual Progression is unavailable or disabled, the module logs
one warning at config load and does not apply progression catalog limits.

The two visibility settings default to `1` and are evaluated independently from the catalog limiter:

- `MultiTrainer.HideJewelcraftingBeforeTBC` hides Jewelcrafting at stages `0-7`.
- `MultiTrainer.HideInscriptionBeforeWotLK` hides Inscription at stages `0-12`.

They fail open when Individual Progression is disabled or unavailable, and Game Masters bypass them.
Setting either option to `0` exposes that route at every stage. If catalog filtering is also enabled,
the exposed profession still receives the player's 300/375/450 cap and audited era exclusions.

## Database installation

The module-owned world SQL at
`data/sql/db-world/base/mod_multitrainer_zz_custom.sql` creates the default shell template:

- Entry: `601061`
- Name: `Rakka`
- Subname: `Multi-Trainer`
- Display ID: `5080`
- NPC flags: `17` (`GOSSIP | TRAINER`)
- Extra flags: `16777216` (`CREATURE_FLAG_EXTRA_MODULE`)
- Script name: `npc_multitrainer`

The file does not create trainer, trainer-spell, routing, or spawn rows. AzerothCore's module database
updater applies it to the world database when this module is enabled and world updates are enabled.
It is rerunnable and deterministically owns creature template `601061`; change the SQL entry before
installation if that ID belongs to another custom system.

After the update is applied, place the NPC where desired with:

```text
.npc add 601061
```

Any additional creature template with `npcflag 17` and `ScriptName = 'npc_multitrainer'` uses the same
module behavior without another config entry.

## Installation

1. Keep `modules/mod-multitrainer` in the AzerothCore `modules/` directory.
2. Copy and edit the module config as described above.
3. Re-run CMake so the new module, config, and module database path are discovered.
4. Build and deploy `worldserver`.
5. Start the server with world database updates enabled so it applies the module-owned SQL.
6. Add entry `601061` at the desired location.

## Test checklist

1. Open Rakka on each playable class and confirm only that character's class option appears.
2. On Alliance and Horde Mages, confirm the trainer window offers that faction's five city travel pairs
   (including Theramore or Stonard), plus the appropriate Shattrath and Dalaran pairs.
3. Buy multiple class spells from one open window and verify money, level, race, and prerequisite checks.
4. With progression integration disabled, open each profession catalog and confirm all normal ranks
   through Grand Master are present.
5. Test profession-specialization recipes with a matching and nonmatching specialization.
6. Test a first-rank primary profession with zero and with one free profession slot.
7. Learn several allowed weapon skills and confirm class-ineligible weapon skills are absent.
8. Test basic, expert, artisan, master, grand master, cold-weather, and fast flying requirements.
9. Confirm pet training appears only for Hunters.
10. Move out of interaction range after opening a list and confirm a purchase is rejected.
11. Open a normal trainer after Rakka and confirm its list and purchases remain native.
12. Test logout, teleport, map change, `.reload config`, `.reload trainer`, and timeout while a window is
    open, then confirm reopening works.
13. Enable `MultiTrainer.RespectIndividualProgression` and test a non-GM character at a Vanilla,
    TBC, and WotLK stage. Confirm class spells stop at required levels 60, 70, and 80; profession caps
    are 300, 375, and 450; and riding expands from basic riding to Outland flying to the complete
    WotLK list. In particular, confirm Vanilla Alchemy includes Artisan spell `11612` and the retained
    trainer recipes above 215 skill. Lower `IndividualProgression.ProgressionLimit` below the rewarded
    stage and confirm the lower effective catalog is used.
14. At Vanilla and TBC stages, verify later-expansion low-level class spells and low-rank profession
    additions remain absent, not merely the level 61/71 and 375/450 upgrades. Change the progression
    stage while a trainer window is open and confirm a purchase newly disallowed by the lower stage is
    rejected without charging money.
15. With both hide settings enabled, confirm Jewelcrafting is hidden only at Vanilla stages and
    Inscription is hidden until WotLK, including when catalog filtering is disabled.
16. Disable each hide setting and confirm its route becomes visible without changing other profession
    routes. With catalog filtering enabled on a TBC-stage player, verify Jewelcrafting still stops at
    375 and contains none of the audited WotLK low-rank additions.
17. Change a hide setting or progression stage while its trainer window is open and confirm a newly
    hidden route cannot complete a purchase.
18. Repeat the progression and visibility tests as a Game Master and confirm the full catalogs remain
    available.
19. Enable `MultiTrainer.Debug` and verify rejected or stale routes do not deduct money or teach spells.

## Known behavior and risks

- Prices use the visible multi-trainer NPC's faction for reputation discounts, matching Rochet2's
  design. The default shell uses neutral faction `35`, so it normally grants no faction discount.
- Main-menu labels and synthetic trainer greetings are English C++ strings. Spell names remain the
  client's localized spell names.
- The Mining catalog deliberately excludes the special Blackrock Depths `Smelt Dark Iron` trainer;
  that recipe retains its encounter-specific acquisition path.
- A few specialization-trainer recipes have no specialization prerequisite in the stock
  `trainer_spell` data. Combining those sources makes those trainer-local recipes available at
  Rakka; recipes with `ReqAbility` specialization gates remain unavailable to the wrong specialty.
- The module consumes matching trainer-buy packets before later `ServerScript` packet hooks can see
  them. Unrelated trainer and network packets continue normally.
- Trainer-source creature entries are based on this repository's current AzerothCore world data. A
  missing source is skipped; a route is hidden or rejected only when none of its curated sources load.
- Class-era and low-rank profession classifications were audited against this repository's current
  trainer data. If custom SQL adds later-expansion spells to a class, Artisan, or Master donor, add
  their trainer spell IDs to the corresponding era deny list before relying on progression isolation.
