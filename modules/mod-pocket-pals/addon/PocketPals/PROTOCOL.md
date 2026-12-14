# PBAT1 protocol v7

PBAT1 uses `SendAddonMessage("PBAT1", payload, "WHISPER", UnitName("player"))`. Payloads are pipe-delimited, must remain at or below 230 bytes, and use the lowercase species/move tokens in `Creatures.lua`. The client accepts only self-whispers on the `PBAT1` prefix and rejects malformed, oversized, stale, or unknown replies.

## Requests

```text
HELLO|0
PROFILE|req
STARTER|req|species
ACTIVE|req|species
TEAMSET|req|teamSlot|species
EVOLVE|req|species
EVOLVE|req|species|targetForm
START|req|WILD
START|req|TRAINER|rank
CHALLENGE|req
ACCEPT|req|offerId
DECLINE|req|offerId
ACT|req|battleId|revision|MOVE|slot
ACT|req|battleId|revision|ITEM|itemEntry
ACT|req|battleId|revision|SWAP|teamSlot
ACT|req|battleId|revision|CAPTURE
FORFEIT|req|battleId|revision
SYNC|req|battleId
POTIONS|req
POTIONS|req|species
POTIONUSE|req|species|itemEntry
GEARITEMS|req|species|slot
EQUIP|req|species|slot|itemEntry
LEARN|req|species|slot
LEARN|req|species|offeredMove|slot|displayedOldMove
```

Move and replacement slots are 1-4; team slots are 1-5. `LEARN` slot 0 explicitly declines the pending move. A server advertising feature `Q` uses the second, identity-checked form: `offeredMove` must still be the head pending offer for that pal and `displayedOldMove` must still occupy the chosen slot (`none` when declining). A stale dialog is rejected and followed by a fresh profile rather than deleting a different move. The short learning form remains accepted for staged rollout compatibility. `ACTIVE` is the compatibility alias for moving a species into the lead; `TEAMSET` edits a specific persistent team position outside battle. Gear slot tokens are `CHARM`, `GUARD`, and `RELIC`. Potion and equipment actions identify the exact real bag item the player selected. `POTIONS|req|species` previews an owned Pal outside battle and `POTIONUSE` consumes the selected item only after ownership, level, usefulness, and carried inventory all validate. Restoration is capped to that Pal's missing resource. The short `POTIONS|req` form previews only the active battling Pal.

## Profile burst

```text
HELLO|req|7|featureFlags|activeBattleId
PROFILE|req|active|wins|losses|captures|seals|rank|petCount|pendingCount
PET|req|species|level|xp|form|canEvolve|evolutionLevel|hp|maxHP|mp|maxMP|reviveSeconds
TEAM|req|teamSlot|species
EVOCHOICE|req|species|targetForm|requiredLevel|eligible
MOVES|req|species|move1|move2|move3|move4
GEAR|req|species|slot|itemEntry|summary
LEARN|req|species|moveToken|learnLevel
EVOLVED|req|species|oldForm|newForm|level
```

`PROFILE` is followed by `petCount` `PET` rows plus that pet's `EVOCHOICE`, `MOVES`, and three `GEAR` rows, then exactly five `TEAM` rows. Empty team positions use species `none`. `species` remains the stable owned base-species key; `form` is the current combat/display form or the base token before evolution. `hp/maxHP/mp/maxMP` are the authoritative persistent resources used by Collection. `reviveSeconds` is the server-calculated remainder of that individual fainted Pal's persistent three-minute revival cooldown, or `0` when ready/alive. `canEvolve` is `1` only when the immediate next step meets its level requirement, while `evolutionLevel` is that next step's level or `0` for a final/no-evolution form. Each `EVOCHOICE` names a currently valid next target and states whether it can be selected. `EVOLVED` and successful out-of-battle recovery are followed by a fresh profile burst. Pending `LEARN` rows are FIFO and must be resolved before starting another battle. `summary` is display-only; all bonuses remain server-authoritative.

Feature flags are capability letters. Version 7 emits `WTPELSIVQBSR` when PvP is enabled and `WTELSIVQBSR` otherwise: Wild, Trainer, PvP, Equipment, Learning, Statuses, exact Items, eVolution, identity-checked queued move replacement (`Q`), explicit Branch choices (`B`), five-Pal teams/Swapping (`S`), and persistent Resources/recovery (`R`). `-` means the module answered but PocketPals is disabled; the addon enters Practice immediately, deliberately does not request a profile, and ignores delayed non-handshake frames for that disabled session. An authoritative `ERR|req|DISABLED|...` after a live config reload performs the same sticky transition while still releasing the failed request. The addon gates encounter buttons from `W`, `T`, and `P`, the evolution control from `V`, branching choices from `B`, strict replacement requests from `Q`, server team controls from `S`, and Collection recovery controls from `R`. `activeBattleId` is the authoritative active battle for this character or `0` when idle. It lets the addon discard a battle whose map-change `END` was missed during loading; a nonzero value is followed by the ordinary `BEGIN`, `STATE`, roster, and `TURN` reconstruction. New clients retain a four-field fallback during mixed deployment with an older v7 module.

`EVOLVE` is rejected while the pal is below the immediate step's level, in battle, has an unresolved move choice, or names anything other than the current form's next stage. A successful request changes only the persistent form field. The stable base ownership key keeps existing XP, equipment, move loadout, and collection references intact through both level-28 and level-60 steps. The new stage's signature move is then processed by the ordinary persisted learning queue.

## Bag-item enumeration

```text
POTION|req|itemEntry|kind|baseHP|baseMP|count|requiredPetLevel|receivedHP|receivedMP|wastedHP|wastedMP
POTIONS_END|req
RECOVERED|req|POTION|species|itemEntry|receivedHP|receivedMP|hp|maxHP|mp|maxMP
RECOVERED|0|INNKEEPER|restoredCount|cooldownBlockedCount|longestReviveSeconds
GEARITEM|req|species|slot|itemEntry|count|requiredPetLevel|summary
GEARITEMS_END|req
```

Potion kind is `H`, `M`, or `R` (health, mana, rejuvenation). `baseHP` and `baseMP` are fixed per exact item entry. `received*` and `wasted*` are calculated by the server for the selected battle or Collection state and shown before the player selects an item. `RECOVERED ... POTION` confirms the exact post-consumption resources. A Pal that reaches zero HP receives its own persistent 180-second cooldown. Until it expires, neither a health potion nor an innkeeper can revive that Pal and no potion is consumed. Once ready, a health or rejuvenation potion revives it by the exact item amount; mana-only potions cannot revive. Innkeepers restore living/ready Pals while reporting and skipping any still cooling down. The client displays item names/icons through `GetItemInfo`; the server supplies authoritative entry, potency, count, eligibility, and preview. Equipping permanently consumes one item and replacing an imprint never returns the old item.

## Battle replies

```text
OK|req|operation
ERR|req|code|safeText
OFFER|offerId|challengerName|expiresSeconds
BEGIN|battleId|mode|revision
STATE|battleId|revision|ownSpecies|ownLevel|ownHP|ownMaxHP|ownMP|ownMaxMP|ownMajor|ownMajorTurns|ownShield|ownBuff|ownSlow|ownResist|enemySpecies|enemyLevel|enemyHP|enemyMaxHP|enemyMP|enemyMaxMP|enemyMajor|enemyMajorTurns|enemyShield|enemyBuff|enemySlow|enemyResist|ownVolatile|enemyVolatile
BTEAM|battleId|revision|owner|teamSlot|species|level|hp|maxHP|mp|maxMP|fainted|active
FORCESWAP|battleId|revision|owner
TURN|battleId|revision|deadlineSeconds
LOCKED|req|battleId|revision
EVT|battleId|revision|sequence|actor|MOVE|moveId|hit|damage|heal|effect|turns|actorHP|targetHP|actorMP|targetMP|mpCost|recoil
EVT|battleId|revision|sequence|actor|ITEM|itemEntry|hpRestore|mpRestore|actorHP|actorMP|success|result|baseHP|baseMP|wastedHP|wastedMP
EVT|battleId|revision|sequence|target|TICK|status|damage|hp
EVT|battleId|revision|sequence|P|CAPTURE|success|chance|roll|species|seals
END|battleId|result|xpGain|newLevel|wins|losses|captures|seals|rank|revision|ownHP|enemyHP|endReason
```

`endReason` is `KO`, `FORFEIT`, `INTERRUPTED`, or `CAPTURE`. Matching addons keep `END` behind every queued combat event and require either the corresponding zero-health state or an explicit nonlethal reason before presenting Victory, Defeat, or Draw. This prevents a premature result while still allowing timeout, disconnect, map-change, and manual-forfeit endings to complete cleanly. `BTEAM` owner is `P` or `E`; it supplies the authoritative per-member resources and active/fainted flags after every state. `FORCESWAP` disables moves/items/capture until a conscious reserve is chosen. A voluntary `SWAP` is serialized as an ordinary MOVE event whose move ID is `swap`, effect token is the incoming species, and turns field is the one-based team slot.

Major status tokens are `none`, `burn`, `poison`, `paralysis`, `sleep`, and `freeze`. Shield, attack buff, slow, and resistance are independent counters. The optional reconnect fields `ownVolatile` and `enemyVolatile` are comma-packed in this order: attack debuff, speed buff, accuracy down, stun, Ember Ward, spikes, Overclock, protected, evading, priority, delayed move ID. They preserve the complete live battle presentation across an addon reload; older v3 addons safely ignore them. Battle modes are `WILD`, `TRAINER`, and `PVP`; sides are `P` (receiver) and `E` (opponent). END results are `WIN`, `LOSS`, `DRAW`, `CAPTURE`, or `FORFEIT`.

The final ITEM fields are retained from the v3 extension. `hpRestore` and `mpRestore` are the actual capped gains; the appended base/wasted fields document the exact selected potion's result. `success` is `1` only after the exact selected stack is consumed; a `0|missing_item` result means inventory changed before resolution, the temporary restoration was rolled back, and nothing was consumed. The exact protocol version handshake prevents mixed live operation.

## Ordering and replay safety

```text
BEGIN -> STATE -> BTEAM... -> TURN
LOCKED -> EVT... -> STATE -> BTEAM... -> TURN
FORCESWAP -> ACT SWAP -> EVT swap -> STATE -> BTEAM... -> TURN
LOCKED -> EVT... -> END -> PROFILE burst
HELLO(active battle) -> BEGIN -> STATE -> BTEAM... -> TURN
```

Every mutating battle request carries the current battle revision. The server rejects duplicate, stale, locked, expired, and invalid actions. Every online Wild, Trainer, and PvP human-input phase has the configured server deadline; `TURN` reports its current remaining seconds without resetting it during `SYNC`. At expiry the server selects the first affordable damaging move, then the first affordable status move, or Flail. A forced-swap timeout selects the first conscious reserve. PvP retains cumulative missed-turn forfeits. The addon queues events by revision/sequence and defers the later state snapshot until animations drain, preventing bars/statuses from jumping ahead of their visual result. PvP choices remain hidden until both sides choose or the deadline resolves. Voluntary swaps participate in normal action resolution and therefore consume the round; forced faint replacements are state transitions and never grant the opponent an extra action.

The parser retains limited pre-v4 names only so mismatched development copies fail softly. Version 7 is the sole emitted contract.
