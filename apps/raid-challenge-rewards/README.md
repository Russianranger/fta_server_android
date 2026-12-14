# Raid challenge rewards

The existing raid-completion achievements (60100–60102) and Dark Portal hard-mode achievements
(60103–60104) remain available. Hard mode means neither Vindicator Seradus nor Warlord Kargan was called.

New achievements:

- **The Unbroken Line (10 player)**, 60105: hard mode with no coalition defender deaths during the
  expedition. Awards **the Portal Warden**.
- **The Unbroken Line (25 player)**, 60106: the same requirements at level 70. Awards **the Legionbreaker**.
- **Without the Blade**, 60107: defeat Mannoroth without using Varo'then's magical blade.

Titles are permanent character rewards for eligible participating raid members near Vorath's defeat.
They are no longer newly granted by hard mode alone. Previously earned titles are retained.
Defender losses and champion assistance persist for the saved expedition, including retries and server restarts.
V2–V6 saves remain readable; V7 also records whether a defender was ever lost. Existing casualties are carried forward.

Mannoroth becomes damageable after Varo'then dies. The sword remains optional throughout the fight,
including below 30% health. Throwing it forfeits the challenge immediately, even if Mannoroth dies before impact.
The normal Pierced Armor effect and sword impact remain unchanged. The unused-sword timeout is removed;
the encounter's ordinary berserk and overall timeout remain.

## Bonus loot

Each hard-mode Vorath corpse has one additional necklace, chosen with equal probability from four designs.
The normal corpse loot and raid distribution rules remain intact. A defender death prevents the title,
but does not remove hard-mode bonus loot. Previously looted bosses cannot produce fresh loot on a retry.

| Role | Necklace | Level 70 item | Level 60 item |
|---|---|---|---|
| AP damage, including ranged | Chain of the Unbroken Line | 901170 | 902170 |
| Caster damage | Pendant of the Sealed Rift | 901171 | 902171 |
| Healer | Light of the Last Watch | 901172 | 902172 |
| Tank | Gorget of the Last Defender | 901173 | 902173 |

All eight items are epic, bind on pickup and disenchantable. Item levels are 136 and 105 respectively.
Budgets derive from native TBC necklaces, scaled by `(target item level / reference item level)^1.5` and rounded down.
The AP necklaces provide attack power, crit and stamina, with no melee-only rating or proc.
AtlasLoot lists the necklaces under Hard Mode on Vorath's page, retaining the single raid-size checkbox.

## Deployment and verification

Build the matching worldserver. Apply `rev_20261011180000_raid_challenge_rewards_zz_custom.sql` through the
world updater and deploy the corresponding Item/Achievement DBCs to server data and client Patch-I.
No spell overrides or model/texture changes are introduced. Existing achievement criteria and title DBCs are preserved.
The native loot-group multiplier is 1 in all maintained server configs; a future global multiplier change also
affects this ordinary loot group.

`rewards.py` authors the data, stages record-level DBC merges, and generates AtlasLoot.
`verify.py` runs isolated repeatable SQL fixtures, production C++ method tests, V2–V7 save checks, DBC contracts
and scoped repository linters. `deploy.py` stages and hash-verifies the three server roots, three clients
and the existing complete loose release. Evidence and small preimages stay outside deployment folders.

Gameplay acceptance still requires a fresh client session: test a normal and hard-mode clear in each raid size,
verify exactly one extra neck and normal group loot, lose one defender and confirm the title is withheld,
then test a clean expedition. For Mannoroth, test both ignoring and throwing the sword, including a throw below
30% health. Nearby dead raid members remain eligible; remote players, spectators and GM test kills do not qualify.
