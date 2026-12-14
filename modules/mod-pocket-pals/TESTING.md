# PocketPals expansion test matrix

Run these checks on a copied character database first. Import the character DB
update before starting a rebuilt worldserver, then install the matching addon.
Protocol v7 is intentionally not compatible with the previous addon build.

## Upgrade and profile

1. Log in a character that already owns one or more of the original five pals.
2. Open PocketPals and confirm every old pet, level, XP value, active pet,
   capture seal, win/loss total, and trainer rank remains present.
3. Confirm each old pet receives a valid four-move loadout once and does not
   receive duplicate move rows after a second relog.
4. Temporarily seed a pet above level 80 in the test DB. Confirm it loads at
   level 80 with zero XP and is repaired in persistence.
5. Confirm an upgraded row with `form_species = 0` displays the base form and
   all old move/equipment rows unchanged.
6. Apply `2026_08_05_00_mod_pocket_pals_resources.sql` once to an existing
   characters database. Confirm legacy NULL resources load as full and become
   explicit numeric values after that Pal battles, consumes a potion, or rests.
7. Apply `2026_08_05_01_mod_pocket_pals_revive_cooldown_zz_custom.sql` once to
   an existing characters database and confirm `revive_available_at` exists.
8. With the worldserver stopped, apply
   `2026_08_06_00_mod_pocket_pals_mana_growth_zz_custom.sql` once. Confirm a
   full level-80 Pal changes from 277/277 to 356/356, while a Pal missing 25 MP
   changes from 252/277 to 331/356. NULL legacy mana must remain NULL until its
   normal full-resource initialization path runs.

## Persistent resources and recovery

1. Finish a battle at partial HP and MP, start another battle, and confirm the
   same exact values are used. Repeat after relogging.
2. End through win, loss, capture, forfeit, disconnect, map change, death, and
   entering normal combat. Confirm every participating team member preserves
   its final HP/MP and battle-only statuses do not leak into the next encounter.
3. Faint the lead and attempt another encounter. It must be rejected. Collection
   must count down from 3:00 for only that Pal; moving a conscious Pal to slot 1
   must permit another encounter without changing the fainted Pal's timer.
4. Open Collection outside battle, choose Health Item and Mana Item on a damaged
   owned Pal, and confirm the exact previewed bag item is the only stack consumed.
   Full or mismatched resources must offer no useful row and consume nothing.
5. Before the three-minute timer expires, attempt a health potion and open
   several innkeepers. The potion must not be consumed, the fainted Pal must
   remain at zero HP, living Pals must still be restored, and chat must report
   the skipped Pal and remaining time. Relog and restart worldserver during the
   timer; neither may reset or bypass it.
6. After expiration, confirm a mana-only potion cannot revive, a selected health
   or rejuvenation potion revives by its exact fixed amount, and an innkeeper
   instead restores full HP/MP. Repeat with two Pals fainted at different times
   to prove their cooldowns are independent.
7. Start wild, trainer, Practice, and PvP battles. Both portraits must slide and
   fade into the scene before the first action unlocks, with no one-frame opaque
   square or mirrored player-side portrait.
8. Across profile, Collection, authoritative combat, and Practice mode, verify
   maximum MP is exactly 40 at level 1, 116 at level 20, 236 at level 50, and
   356 at level 80. Relog once and confirm current MP remains unchanged.

## Teams and battle swapping

1. Apply `2026_08_04_02_mod_pocket_pals_team.sql`, then log in profiles with
   one, three, five, and more than five owned Pals. Confirm slot 1 preserves the
   old active Pal, remaining slots fill in stable ownership order to a maximum
   of five, and a second relog does not reorder them.
2. In Collection, assign an owned Pal to every team slot. Moving a Pal already
   on the team must swap positions without duplicating it. Assigning a sixth
   owned Pal must replace only the selected slot. Confirm the DB has at most one
   row per `(guid, species)` and slots stay contiguous.
3. Start a wild battle, damage a Pal, spend mana, apply each major ailment and
   at least one shield/volatile effect, then swap out and back. Confirm its HP,
   mana, status duration, shield, delayed move, and equipment effects are the
   exact values it had when benched; swapping must not heal, cleanse, or reset.
4. Voluntarily swap while the opponent is conscious. Confirm the swap resolves
   first, consumes the player's action, and the opponent attacks the incoming
   Pal exactly once. Repeat with both PvP players swapping in the same round.
5. Faint the active Pal with at least one conscious reserve. Moves, potions, and
   capture must remain disabled until a reserve is selected. Confirm the forced
   replacement does not grant the opponent an extra action. In PvP, allow the
   forced-swap timer to expire and confirm the first conscious reserve is chosen
   without a deadlock.
6. Faint several team members, swap repeatedly, and finish by direct damage and
   periodic damage. Victory/defeat must occur only when a side has no living
   reserve. Confirm XP is divided among participants only and every queued move
   offer is attributed to its stable base-species ownership row.
7. Capture with an open team slot and confirm the new Pal fills the first empty
   slot. Relog, then confirm both the new `mod_pocket_pals_pet` parent and its
   `mod_pocket_pals_team` slot persisted without MySQL errno 1452. Repeat with
   open slots 2 through 5. Capture with a full team and confirm ownership is
   saved without silently displacing any team member.

## Turn deadline

1. Confirm Wild, Trainer, and both sides of PvP begin at 15.0 seconds, count down
   smoothly, and never restart because an action locks, an animation plays, the
   addon reloads, or `SYNC` is requested.
2. Let a normal turn expire with affordable damaging moves, only affordable
   status moves, and no affordable equipped move. Confirm the server chooses the
   first valid damaging slot, first valid status slot, and Flail respectively.
3. Let a forced replacement expire and confirm the first conscious reserve is
   selected without an extra enemy attack. Repeat when both PvP sides require a
   replacement.
4. Open the battle potion picker at 1 second remaining. At zero it must close,
   consume nothing, disable turn actions, and wait for the server. A late packet
   arriving during the server's 500 ms update interval must not be accepted.
5. Miss the configured number of PvP turns on one side and then both sides.
   Winner, loser, and draw clients must all play their result and leave the battle
   even when the final HP values are nonzero.

## Evolution

1. For each of the sixty-eight three-stage families, set the owned base pal to level 27. Confirm
   Collection names the complete path but disables the first evolution with a level-28 label.
   The ten legacy two-stage families should retain their level-40 label.
2. For the five original starters, ten expansion-themed families, twenty-four Kalimdor zone families, and twenty-nine Eastern Kingdoms zone families, inspect the uncaptured
   and owned Collection records. Confirm the level-28 intermediate and level-60 final forms are both named.
3. Evolve all sixty-eight families at level 28, then again at level 60. Confirm the server accepts only
   the immediate next form and cannot skip the intermediate stage by sending the final token early.
4. Reach each required level and evolve. Confirm exactly one request changes the portrait,
   name, passive, and all four displayed base stats after the charge/flash/reveal
   sequence. Compare the values against `BALANCE.md`.
5. Relog and confirm form, level, XP, active selection, three equipment imprints,
   and four chosen moves survive. Confirm no second collection slot appears and
   a repeated or out-of-order crafted `EVOLVE` request is rejected without mutation.
6. Evolve once with an empty move slot and confirm the signature fills it. Then
   evolve another pal with four moves and confirm the persisted replacement
   modal opens only after the evolution animation; replace and decline in
   separate tests and verify both persist through relog.
7. Attempt evolution during an active battle and with a pre-existing pending
   move. Both must fail without changing `form_species`.
8. Exercise every intermediate/final passive and signature mechanic, including immunities,
   periodic recovery, adaptive type, delayed Skybreaker, Rewind Cycle's
   three-turn shield, and all expansion/Kalimdor/Eastern Kingdoms stage signatures and passives.
   Verify the event animation and guarded sound for each.
9. Run at least 500 fallback-pool wild encounters from an unmapped zone. None may select evolution-only
   species IDs 16-35, 46-65, 90-137, or 167-224; base IDs 1-15, 36-45, 66-89,
   and 138-166 must all remain eligible.
   Complete trainer ranks 9-15 and confirm their intended evolved opponents do
   appear and serialize with the evolved portrait/name.
10. In Practice, perform both stages of all sixty-eight three-stage families at least once, confirm the same
    animation/combat form works, then `/reload` and verify that
    practice evolution disappears.
11. Delay evolution until level 68. Confirm the signature plus the evolved
    level-50 and level-68 moves enter the ordinary persisted learning queue in
    level order, with no duplicate offers after relogging.

## Potions

1. On one level-80 pet, carry every supported standard health and mana tier,
   plus a rejuvenation potion; leave another supported potion in the bank.
   Reduce HP by at least 460 and MP by at least 160 before opening the picker.
2. Confirm only carried, level-eligible, useful entries appear. For health the
   base rows must be exactly `45, 85, 130, 185, 245, 310, 380, 460 HP`; for
   mana they must be exactly `16, 30, 46, 64, 84, 106, 132, 160 MP`. Confirm
   each lower tier restores less than the next tier for this same pet.
3. Confirm every row shows all three server values before click: fixed **Base**,
   capped **Will receive**, and **Wasted**. With the deficits above, received
   must equal base and wasted must be zero.
4. Leave a pet missing exactly 25 HP, request the picker, and inspect Runic
   Healing Potion: it must show Base `460 HP`, Will receive `25 HP`, and Wasted
   `435 HP`. Use it and confirm the pet stops exactly at maximum health.
5. Select the weaker potion. Confirm that exact entry is consumed and no other
   stack changes. Repeat with the stronger potion and a rejuvenation potion.
6. In PvP, select a potion and move/delete its last copy before the opponent
   locks an action. Resolution must fail safely rather than consuming or
   substituting another entry, and its ITEM event must carry `success=0` with
   `result=missing_item` rather than looking like a valid zero-point restore.
7. In PvP, have the opponent fill the selected resource before resolution.
   Confirm the action returns `no_effect`, consumes nothing, and cannot restore
   past the active pet's maximum resource.
8. Confirm an Endless, battleground, or zone-only potion is never offered.

## Equipment

1. For each slot, put one below-level and one eligible whitelisted item in bags.
2. Confirm the picker explains the bonus and permanent consumption rule.
3. Socket an eligible item and verify one exact item is removed, the imprint is
   shown after relog, and its battle stats/effect match `BALANCE.md`.
4. Replace it. Confirm the new item is consumed and the old imprint is not
   returned. Try equipping during a battle and confirm the server rejects it.
5. Try imprinting the exact item already in that socket. Confirm it returns an
   `UNCHANGED` error and consumes nothing.
6. Test an invalid arbitrary item ID by crafting an addon message; the server
   must reject it without removing anything.

## Moves and progression

1. Level a new pal across level 6 with fewer than four moves and confirm the
   learned move fills an empty slot automatically.
2. Cross level 12 with four moves. Confirm the replacement dialog lists the
   offered move and all four current moves, supports Replace 1-4 and Skip, and
   updates the battle buttons immediately.
3. Log out with the dialog pending. Confirm it returns after login and blocks a
   new battle until resolved.
4. Grant enough XP to cross multiple learn levels. Confirm offers are queued in
   ascending level order and no move can appear twice in one loadout. Replace
   the same numbered slot in two consecutive prompts and confirm the second
   prompt names the move learned by the first prompt, not the original move.
5. While a replacement prompt is open, change that slot through a second client
   action or a controlled DB/runtime test, then submit the stale prompt. Confirm
   the server returns `STALE_LEARN`, refreshes the profile, consumes no pending
   offer, and does not alter any move slot.
6. Replay the same `LEARN` profile row and request overlapping profile refreshes.
   Confirm only one dialog appears for each `(species, offered move)` pair and
   queued prompts remain in server order.
7. At level 80, confirm XP remains zero and no additional level is awarded.
8. Exercise move IDs 255 through 261 on both server and addon paths. Confirm
   lookup, token serialization, equipped-slot persistence, pending replacement,
   battle events, and Practice mode preserve the full 16-bit ID; no value may
   wrap to 0-5 or alias an older move.
9. For moves authored at levels 1, 6, 12, 22, 34, 50, and 68, compare server and
   Practice mode on identical stats and deterministic rolls. Confirm output
   multipliers are `78, 88, 100, 110, 120, 132, 145%` and status bonuses are
   `0, 0, 0, 3, 5, 8, 12` percentage points. Lower-tier output must remain lower
   than higher-tier output for the same base magnitude.
10. Inspect at least one Physical, Special, Status, healing, drain, multi-hit,
    recoil, delayed, and signature move at every presentation tier. Confirm the
    authored element/pattern remains recognizable while charge density, sprite
    motion, projectile/contact scale, impact aftershock, and guarded sound grow
    with the tier. Disable addon sounds and confirm no move bypasses the setting.

## Battle-end ordering

1. Win and lose through a direct killing blow, recoil, Burn, Poison, and
   Overclock damage. Confirm the lethal HP update and animation finish before
   Victory, Defeat, or Draw appears or its sound plays.
2. Test a lethal event whose round revision is newer than the last `STATE`.
   Confirm `END` remains behind every move/tick event despite its locally stale
   fallback revision.
3. Win while crossing several move milestones. Confirm the result presentation
   completes before the first queued move-learning dialog opens.
4. Capture and forfeit with both pals alive. Confirm those result messages still
   appear without requiring either HP value to reach zero.
5. Feed a malformed Win/Defeat `END` with both authoritative HP values above
   zero. Confirm the addon suppresses the result instead of announcing it.

## Status engine

Test Burn, Poison, Paralysis, Sleep, and Freeze independently. Verify that only
one major status is present, immunities and Guard modifiers work, replacement by
a second ailment is rejected, and the exact periodic/action behavior in
`BALANCE.md` is used. Also verify volatile Shield/Slow/Buff/Stun effects can
coexist with a major status.

Special cases:

- Burn reduces Physical but not Special damage.
- Paralysis halves speed and can cancel an action.
- Sleep decrements on attempted actions.
- Freeze thaws at action start or immediately around a Fire move.
- Poison deals more periodic damage than Burn.
- Sleep/Freeze provide the larger capture bonus.

## New content and presentation

1. Encounter and capture Mooncub, Cinderwhelp, Plaguegrub, Tidecrawler,
   Netherkit, Sporebud, Felboarlet, Frostbroodling, Runecub, and Geistling.
   For a level-68 or higher capture, confirm its stored loadout is the newest
   four eligible learnset moves and that no older move prompt is queued.
2. For each one, exercise all eight learnset entries through a level-adjusted
   test pet and verify name, icon, description, mana cost, animation, sound,
   combat event, and resulting state agree.
3. Confirm the collection has 78 ownership rows without overlap, lists
   possible evolutions for owned and unowned families, swaps evolved rows to
   their selected form portrait/name, and the starter screen still offers only
   the original five. Inspect all 224 portrait assets and verify Classic, TBC,
   WotLK, Kalimdor, Eastern Kingdoms, and zone labels remain readable in both
   list and comparison views.
4. Complete the fifteen-rank trainer ladder through level 80 and verify rank
   advancement and rewards do not overflow the old five-rank UI.
5. Run one practice battle. Inventory/equipment mutation must remain disabled,
   while species, loadout, status, and move presentation remain functional.
6. Visit all twenty-four mapped Kalimdor zones: Ashenvale, Azshara, Azuremyst
   Isle, Bloodmyst Isle, Darkshore, Desolace, Durotar, Dustwallow Marsh,
   Felwood, Feralas, Moonglade, Mulgore, Silithus, Stonetalon Mountains,
   Tanaris, Teldrassil, The Barrens, Thousand Needles, Un'Goro Crater,
   Winterspring, Darnassus, Orgrimmar, Thunder Bluff, and The Exodar. Start at
   least three wild battles in each and confirm only that zone's base family is
   selected. Repeat in Practice mode using the same visible zone names.
7. Move from a mapped zone into an unmapped zone without reloading. Confirm the
   next server wild battle returns to the global base pool and that no stale
   zone lock survives a map change, hearth, teleport, or capital portal.
8. Visit all twenty-nine mapped Eastern Kingdoms zones: Alterac Mountains,
   Arathi Highlands, Badlands, Blasted Lands, Burning Steppes, Deadwind Pass,
   Dun Morogh, Duskwood, Eastern Plaguelands, Elwynn Forest, Eversong Woods,
   Ghostlands, Hillsbrad Foothills, Isle of Quel'Danas, Loch Modan, Redridge
   Mountains, Searing Gorge, Silverpine Forest, Stranglethorn Vale, Swamp of
   Sorrows, The Hinterlands, Tirisfal Glades, Western Plaguelands, Westfall,
   Wetlands, Stormwind City, Ironforge, Undercity, and Silvermoon City. Start
   at least three server wild battles and three Practice battles in each;
   confirm the same zone-specific base family is selected on both paths.
9. Visit all eight Outland battlefield zones: Hellfire Peninsula, Zangarmarsh,
   Terokkar Forest, Nagrand, Blade's Edge Mountains, Netherstorm, Shadowmoon
   Valley, and Shattrath City. Start or reopen a battle in each and confirm the
   scene changes to that zone's distinct 1024x512 background without requiring
   `/reload`. Confirm each zone also uses its documented common wild family and
   only its explicitly assigned uncommon/rare/mythic visitors.
10. Enter at least one instance from each Outland complex (Hellfire Citadel,
    Coilfang Reservoir, Auchindoun, Gruul's Lair, Tempest Keep, and Black
    Temple). Confirm each uses `Battlefield_Outland.tga`.
11. Visit all thirteen Northrend root zones confirmed by the 3.3.5 AreaTable:
    Borean Tundra, Crystalsong Forest, Dragonblight, Grizzly Hills, Howling
    Fjord, Icecrown, Sholazar Basin, The Storm Peaks, The Frozen Sea,
    Wintergrasp, Zul'Drak, Hrothgar's Landing, and Dalaran. Start or reopen a
    battle in each and confirm its distinct background appears. Confirm each
    zone's common family and explicitly assigned visitors match server and
    Practice mode.
12. Enter Northrend dungeons from at least the Utgarde, Nexus, Azjol-Nerub,
    Drak'Tharon/Gundrak, Ulduar, and Icecrown groups, then enter one Northrend
    raid and one Northrend battleground. Confirm every listed instance uses
    `Battlefield_Northrend.tga`.
13. Enter an intentionally unlisted custom area such as GM Island and confirm
   it still uses the universal fallback rather than retaining the last
   continent background.
14. Run `node tools/validate_content.js` and confirm all seventy-four C++ zone
    IDs, addon zone names, battlefield entries, and inclusive level bounds
    match. Use `ZONE_LEVELS.md` as the player-facing expectation.
15. With both a level-1 active Pal and a level-80 active Pal, start at least
    twenty-five server wild battles and twenty-five Practice wild battles in a
    representative starter zone, mid-level Classic zone, Outland zone, and
    Northrend zone. Every enemy level must remain inside that zone's documented
    band regardless of active-Pal level.
16. Verify the single-level boundaries explicitly: Isle of Quel'Danas always
    produces level 70 and Hrothgar's Landing always produces level 80. Verify
    Shattrath, Dalaran, The Frozen Sea, Moonglade, Wintergrasp, and the eight
    faction capitals stay within their documented special-zone bands.
17. Start a wild battle in an unlisted custom zone such as GM Island with
    active Pals at levels 1, 40, and 80. Confirm the legacy fallback remains
    active level -1..+1, clamped at 1 and 80. Then temporarily set
    `PocketPals.MaxLevel` below a mapped zone's minimum, reload the config, and
    confirm the global administrative cap wins without an invalid random range.
18. Confirm trainer battles, accepted PvP battles, capture level persistence,
    and all continent zone-family selections are unchanged by map transitions.
    Run at least 20,000 deterministic/test-harness selections for representative
    zones and verify each entry trends to `weight / total zone weight`: common
    1000, uncommon 120, rare 25, mythic 2. No evolved form may appear.
19. Run `node tools/validate_content.js`. It must prove all seventy-eight base
    families have at least one explicit common/variant assignment, server and
    Practice tables match, all weights match their rarity constants, all five
    team/swap protocol paths exist, and move progression endpoints agree.

## Abuse and lifecycle

1. Send replayed request IDs, stale battle revisions, invalid species/move/item
   tokens, invalid gear slots, invalid replacement slots, and overlong payloads.
2. During separate Wild and Trainer battles, teleport within the current map,
   then teleport to another map. In each case the server must record a no-result
   interruption, persist every team member's current HP/MP, and the addon must
   close transient pickers, leave the stale battle, and permit a new Wild battle
   after loading without `/reload`.
3. Repeat the cross-map test with a teleport that fails its destination/admission
   checks. The still-valid battle must remain active because no map change
   occurred. Then complete or forfeit it normally.
4. During PvP, repeat same-map and cross-map teleports for each participant.
   The mover must forfeit exactly once, the opponent must receive one win, and
   neither player may remain indexed as busy afterward.
5. Start a server battle, spend HP/MP, change the active Pal's persisted four-move
   loadout, and run `/reload`. The HELLO recovery must remain locked until a
   matching-revision STATE and TURN plus that Pal's MOVES row have arrived. The
   restored buttons must name the persisted moves and use the original deadline.
6. Repeat the preceding recovery while deliberately dropping or reordering one
   STATE, TURN, or MOVES frame in a packet test harness. A mismatched revision
   must never unlock stale controls; one bounded profile retry and/or SYNC must
   repair it, then fail closed rather than polling forever if repair is impossible.
7. Remove all affordable moves by spending the active Pal below every move's MP
   cost. Let the turn timer choose Flail and also submit slot zero manually where
   valid. Run at least ten Flail rounds across physical/special passives and major
   statuses; no null move definition may be read and recoil must apply once.
8. Enter normal combat, die, and log out during Wild, Trainer, and PvP battles.
   The normal loss/forfeit rules must apply without corrupting persisted loadouts,
   resources, team state, or gear.
9. Reload configuration from enabled to disabled with active PvE and PvP battles.
   Every battle must end as an interruption/draw with no competitive result,
   resource state must persist, all indexes must clear, and HELLO must report
   `features=-` plus active battle `0`. Re-enable and start a new Wild battle.
10. Have both PvP players submit simultaneously, miss deadlines, use a removed
    potion, and disconnect. No duplicated consumption or stuck battle may result.
11. While stun, a stat debuff, ward/spikes, Overclock, or a delayed defensive move
    is active, run `/reload`. Confirm the recovered STATE shows the same transient
    effects and the server completes the pending turn without resetting them.
