# mod-pocket-pals

`mod-pocket-pals` is the authoritative AzerothCore half of PocketPals, a turn-based companion battle system for the 3.3.5a client. The server owns collection data, progression, combat rolls, captures, trainer unlocks, PvP invitations, deadlines, and results. The addon renders the Game Boy Color-style battle scene and never decides outcomes.

## Features

- Seventy-eight collectible base species plus one hundred forty-six evolution forms. Sixty-eight three-stage families, including one family for each of the fifty-three mapped Kalimdor and Eastern Kingdoms outdoor/capital zones, advance at levels 28 and 60; the ten earlier wild additions retain one level-40 evolution. No evolution loses XP, equipment, active status, or the chosen move loadout.
- Two hundred sixty-one server-authored moves with Physical/Special/Status categories, level learnsets, four persistent loadout slots, one hundred forty-six evolution signature moves, and queued replacement/skip decisions.
- Server-authoritative evolution with persistent form storage, strictly higher evolved base stats, stronger species passives, and a blocking charge/flash/reveal animation in the addon.
- Burn, Poison, Paralysis, Sleep, and Freeze as mutually exclusive major ailments, plus volatile shields, stat changes, stuns, wards, and move-specific mechanics.
- Three persistent equipment sockets (Charm, Guard, and Relic). Socketing consumes the exact carried world item and replacing an imprint does not refund the old item.
- An exact-item potion picker backed by a curated, level-gated list of ordinary Wrath consumables. It shows fixed base potency, capped received amount, and overfill waste before selection; no automatic tier substitution is performed.
- Persistent per-Pal HP and MP between battles. Fainting starts a persistent three-minute cooldown on that individual Pal; health potions and innkeepers can revive it only after the timer expires. Exact bag potions can be used from Collection outside combat, while innkeepers restore all living or revive-ready Pals and report any still recovering.
- Wild encounters with HP/status/level-based capture rolls and consumable Capture Seals.
- Server-authoritative wild levels for all seventy-four mapped world zones. Each encounter rolls inside the zone's documented 3.3.5 player progression band; Practice mode mirrors the same table and unknown/custom zones retain the legacy active-Pal +/-1 fallback.
- Explicit homes for all seventy-eight base families. Every mapped Kalimdor, Eastern Kingdoms, Outland, and Northrend zone has a common family; the remaining starter, specialist, and apex families use steep uncommon/rare/mythic weights. Unmapped zones retain the global pool and evolution forms are never selected in the wild.
- Persistent teams of up to five unique owned Pals. Voluntary swaps consume the round; faint replacements are mandatory without a free enemy attack, and every benched member retains its complete battle state.
- Seventy-four zone-specific Eastern Kingdoms, Kalimdor, Outland, and Northrend battlefields, refreshed on zone changes, with continent fallbacks for known instances and a universal fallback everywhere else.
- Fifteen-rank trainer ladder with persistent unlock progression through level 80.
- A server-authoritative 15-second decision clock for every online Wild, Trainer, and PvP turn, with deterministic timeout moves/replacements and cumulative PvP missed-turn forfeits.
- Per-character active companion, collection, level, XP, wins, losses, captures, seals, and trainer rank in the characters database.
- PBAT1 self-whisper bridge. All payloads are ASCII-safe and capped at 230 bytes.
- Request replay checks plus battle-id/revision stale-action checks. `/reload` starts a new HELLO request session and resends any active battle.

## Install and build

1. Place this directory at `modules/mod-pocket-pals` in the AzerothCore checkout.
2. Re-run CMake configure so the new module and loader are discovered.
3. Build and install `worldserver` normally. No core-file edit is required.
4. Ensure `PocketPals.conf.dist` is installed beside the other module configs and set the desired values in the active worldserver config tree.
5. Let the AzerothCore database updater import the module character SQL. Existing pre-expansion installs require `2026_08_04_00_mod_pocket_pals_expansion.sql`, every existing PocketPals 3.x install requires `2026_08_04_01_mod_pocket_pals_evolution.sql`, every pre-4.7 install requires `2026_08_04_02_mod_pocket_pals_team.sql`, every pre-4.8 install requires `2026_08_05_00_mod_pocket_pals_resources.sql`, and existing installs require `2026_08_05_01_mod_pocket_pals_revive_cooldown_zz_custom.sql`, the one-time `2026_08_06_00_mod_pocket_pals_mana_growth_zz_custom.sql` resource adjustment, and the idempotent `2026_08_06_01_mod_pocket_pals_team_fk_repair_zz_custom.sql` integrity repair. Clean installs use the updated base SQL plus harmless idempotent updates. Apply these to the **characters** database before starting the rebuilt worldserver if module SQL is not imported automatically.
6. Install the matching `PocketPals` addon in the 3.3.5a client's `Interface/AddOns` directory and restart the client.

A full worldserver rebuild and restart are required for C++ changes. Config values support normal config reload, but active battles retain the state with which they started. Reloading with `PocketPals.Enable = 0` interrupts every active PvE and PvP battle without a competitive result, persists current roster resources, and clears the in-memory battle indexes.

## Gameplay

Open PocketPals and claim one starter. The chosen species is permanent collection data; additional species come from successful wild captures. Build a team of up to five owned species in Collection; slot 1 is the lead. Existing active-Pal profiles are automatically filled in stable collection order the first time they load after the team migration.

Starter pets begin with two level-1 moves, learn their third and fourth moves at levels 6 and 12, and receive replacement choices at levels 22, 34, 50, and 68. A captured wild pet retains the newest four moves it was eligible to use in that encounter; its older eligible moves are recorded as considered rather than generating a stale replacement backlog. Pending choices survive relogging and must be resolved before another battle. Upgraded legacy pets are offered every already-eligible expansion move once; the offered-move ledger prevents skipped moves from returning every login. Multi-level gains queue choices in milestone order. Each replacement request identifies both the offered move and the move shown in the selected slot, so a stale or duplicated dialog cannot delete the same previously displayed move twice.

Lavapup, Brookfin, Mossbite, Pebblit, Voltuff, all ten Classic/TBC/WotLK themed additions, all twenty-four Kalimdor zone families, and all twenty-nine Eastern Kingdoms zone families now follow a three-stage path: base form to intermediate form at level 28, then intermediate to final form at level 60. Collection shows the complete path and enables only the next step. The ten earlier wild families retain a single level-40 evolution. Evolution changes the persistent combat form but deliberately keeps the base species as the ownership key, so no pet, gear, XP, or move-row migration is needed. Each step's signature move fills an empty move slot or enters the normal persisted replacement queue when all four slots are occupied. Evolution-only forms never appear as wild captures.

Potions and socket items are selected from the character's carried backpack/bags only. Banked, equipped, mailed, or traded items are not eligible. Potion pet-level eligibility comes from the server's loaded item-template RequiredLevel, with the curated stock level retained only as a missing-template fallback. Each eligible potion entry has a fixed restoration amount; pet level does not normalize it into a shared band value or a percentage of maximum health/mana. Before selection, the picker shows the server-calculated base, actual capped restoration, and overfill waste. The same exact-item picker is available beside an owned Pal in Collection between battles. The server revalidates usefulness and the exact carried stack before consuming it; a filled resource produces `no_effect` and consumes nothing.

Battles begin with a staged two-sided entrance before the first action unlocks. Every server-backed player decision has a live 15-second clock. Expiry chooses the first affordable damaging move, then the first affordable status move, or Flail; a required replacement chooses the first conscious reserve. The clock is server-authoritative, continues through client animations and a locked PvP choice, and never resets on `/reload` or `SYNC`. A voluntary swap has priority but uses that action, so the opponent still attacks; a fainted Pal must be replaced before any other action and the replacement does not trigger a second attack. Each roster member's ending HP and MP is persisted after every win, loss, capture, forfeit, disconnect, map change, or normal-combat interruption. Major/volatile battle statuses still end with the battle. A Pal receives its own 180-second revival timer at the moment it reaches zero HP. The absolute ready time persists through logout and server restart; repeated innkeeper visits and failed potion attempts do not reset it or consume an item. Once ready, a health/rejuvenation potion restores its exact fixed amount, while an innkeeper fully restores it. Innkeepers continue restoring unaffected Pals and skip only fainted Pals still cooling down. Victory XP is divided among participating Pals. For PvP, select a nearby player, send a challenge, and wait for acceptance. Both players lock an action without seeing the opponent's choice. The server resolves when both are locked or when the deadline supplies a default move/replacement. Reaching the configured cumulative missed-turn limit forfeits the match.

Starting normal combat, dying, or logging out ends an active battle. In PvP this is a forfeit; in PvE it is a loss. Teleporting, including a same-map teleport, also ends the battle: PvP treats it as a forfeit, while PvE persists every roster member's current HP/MP as an interruption without changing wins, losses, XP, or captures. Ordinary same-map separation does not end an accepted PvP battle; proximity is enforced when the challenge is created and accepted. Invites and battles are intentionally in memory and disappear on a worldserver restart; collection and progression remain persisted.

## Balance and content

The level-80 growth formula, wild rarity, team/swap contract, tiered move potency, all Classic/TBC/WotLK/Kalimdor/Eastern Kingdoms family stages and passives, exact per-item potion potency table, equipment whitelist/effects, and status rules are documented in `BALANCE.md`. `WILD_RARITY.md` is the readable common/visitor assignment ledger, and the complete wild level bands are in `ZONE_LEVELS.md`. Move tokens, numeric definitions, categories, species learnsets, learn-tier scaling, and presentation tiers are shared with the addon; the C++ module remains authoritative for outcomes. Version 4.7 adds the team table and therefore requires `2026_08_04_02_mod_pocket_pals_team.sql` on existing installs. Persisted species columns remain within their existing unsigned-byte range, while move rows use unsigned `SMALLINT` for move IDs 175-261.

Each level after 1 adds 6 HP, 2 Attack, 2 Defense, and 1 Speed. XP needed for the next level is `50 + level * 25`; XP is set to zero at the hard level-80 cap.

## PBAT1 protocol

Transport is a same-character whisper with `LANG_ADDON`. The chat body is `PBAT1<TAB>payload`. Fields are pipe-separated, never contain unescaped pipes, and every client and server payload must be at most 230 bytes.

Client requests:

- `HELLO|req`
- `PROFILE|req`
- `POTIONS|req[|species]`
- `POTIONUSE|req|species|itemEntry` (outside battle)
- `STARTER|req|species`
- `ACTIVE|req|species`
- `TEAMSET|req|slot|species`
- `EVOLVE|req|species|targetForm` (`species` remains the collection's base key and `targetForm` must be the immediate next stage; the short form remains valid when only one next stage exists)
- `GEARITEMS|req|species|slot`
- `EQUIP|req|species|slot|itemEntry`
- `LEARN|req|species|replacementSlot` (`0` skips, `1-4` replaces)
- `START|req|WILD`
- `START|req|TRAINER|rank`
- `CHALLENGE|req`
- `ACCEPT|req|offerId`
- `DECLINE|req|offerId`
- `ACT|req|battleId|revision|MOVE|slot`
- `ACT|req|battleId|revision|ITEM|itemEntry`
- `ACT|req|battleId|revision|SWAP|slot`
- `ACT|req|battleId|revision|CAPTURE`
- `FORFEIT|req|battleId|revision`
- `SYNC|req|battleId`

Server replies:

- `HELLO|req|7|features|activeBattleId` (`R` advertises persistent resources and recovery; `activeBattleId` is `0` when the server has no active battle for the player, and is always `0` with features `-` while the module is disabled).
- `PROFILE|req|active|wins|losses|captures|seals|rank|petCount|pendingCount`
- `PET|req|species|level|xp|form|canEvolve|evolutionLevel|hp|maxHP|mp|maxMP`, one row per owned base species.
- `TEAM|req|slot|species`, exactly five rows per profile burst (`none` for an empty slot).
- `EVOCHOICE|req|species|targetForm|requiredLevel|eligible`, one row for the currently available next stage.
- `MOVES|req|species|move1|move2|move3|move4`
- `GEAR|req|species|slot|itemEntry|summary`
- `LEARN|req|species|moveToken|learnLevel`
- `EVOLVED|req|species|oldForm|newForm|level`
- `POTION|req|itemEntry|kind|baseHealth|baseMana|count|requiredPetLevel|actualHealth|actualMana|wastedHealth|wastedMana`, followed by `POTIONS_END|req`.
- `RECOVERED|req|POTION|species|itemEntry|receivedHP|receivedMP|hp|maxHP|mp|maxMP` or `RECOVERED|0|INNKEEPER|restoredCount|cooldownBlockedCount|longestReviveSeconds`.
- `GEARITEM|req|species|slot|itemEntry|count|requiredPetLevel|summary`, followed by `GEARITEMS_END|req`.
- `OK|req|operation` (challenge OK also appends `offerId`).
- `ERR|req|code|safeText`
- `OFFER|offerId|challengerName|expiresSec`
- `BEGIN|battleId|mode|revision`
- `STATE|battleId|revision|ownSpecies|ownLevel|ownHP|ownMaxHP|ownMP|ownMaxMP|ownMajor|ownMajorTurns|ownShield|ownBuff|ownSlow|ownResist|enemySpecies|enemyLevel|enemyHP|enemyMaxHP|enemyMP|enemyMaxMP|enemyMajor|enemyMajorTurns|enemyShield|enemyBuff|enemySlow|enemyResist|ownVolatile|enemyVolatile` (the last two compact fields preserve the remaining transient effects across `/reload`; older v3 clients ignore them).
- `BTEAM|battleId|revision|owner|slot|species|level|hp|maxHP|mp|maxMP|fainted|active`, one row per roster member.
- `FORCESWAP|battleId|revision|owner` when a fainted active Pal has a conscious reserve.
- `TURN|battleId|revision|deadlineSec`
- `LOCKED|req|battleId|revision`
- `EVT|battleId|revision|seq|actor|MOVE|move|hit|damage|heal|effect|turns|actorHP|targetHP|actorMP|targetMP|manaCost|recoil`
- `EVT|battleId|revision|seq|actor|ITEM|itemEntry|health|mana|actorHP|actorMP|success|result|baseHealth|baseMana|wastedHealth|wastedMana` (`health` and `mana` are the actual capped gains; the appended values document the exact result for current clients while old v3 parsers safely retain the original fields).
- `EVT|battleId|revision|seq|target|TICK|status|damage|hp`
- `EVT|battleId|revision|seq|P|CAPTURE|success|chance|roll|species|seals`
- `END|battleId|result|xpGain|newLevel|wins|losses|captures|seals|rank|revision|ownHP|enemyHP|endReason`, where the reason is `KO`, `FORFEIT`, `INTERRUPTED`, or `CAPTURE`.

Normal battle ordering is `BEGIN`, `STATE`, `BTEAM...`, `TURN`; after an action it is one or more `EVT` rows, then `STATE`, `BTEAM...`, and `TURN`, or `END`. The server follows `END` with a fresh profile burst. A HELLO during an active battle also sends the complete state/team/turn sequence to recover after `/reload`.

`req` must increase strictly after each HELLO. A new HELLO deliberately begins a new request-id session so an addon reload can recover. Combat mutation additionally requires the active battle id and exact revision; stale actions receive `ERR ... STALE` plus current state.

## Database and security notes

The profile/pet tables plus move loadout, offered-move ledger, pending-move queue, and equipment tables use numeric character GUID/species keys with cascade cleanup. Runtime SQL interpolates only server-owned numeric values. Player names are used only in sanitized OFFER payloads and are never interpolated into SQL. The client cannot submit damage, HP, XP, capture odds, target species, equipment bonuses, potion strength, or results.

## Validation checklist

Use `TESTING.md` for the upgrade, persistent-resource, team/swap, rarity, evolution, potion, equipment, progression, status, new-species, abuse, and lifecycle test matrix. A C++ rebuild, character-DB migration, worldserver restart, matching protocol-v7 addon, and live end-to-end team battle test are required before calling the expansion production-ready.
