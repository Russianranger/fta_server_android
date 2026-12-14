# Battle for the Dark Portal

Map 901, `FtaDarkPortalSiege`, is a custom level-70 raid for **25 combatants including NPCBots**.
The normal Hellfire event remains separate. Fifteen unchanged-coordinate Hellfire ADTs (X27-31, Y31-33)
provide the portal battlefield, with separate areas 5100-5119 and matching server maps, VMAPs and MMAPs.

## Current encounter

The instance has a five-track music cycle for each player. It starts two seconds after entry, plays
Beyond the Obsidian Gate, Demon Hunter Part 1, Tomb of Sargeras, Fel Titan, and Argus Part 2 in order,
then repeats. Playback is private to map 901; a late entrant starts at the beginning, and leaving the
instance removes that player's timer. SoundEntries IDs 992300–992304 are stored in the server DBC and
Chromie `Patch-I.mpq`; `Patch-M.mpq` holds the five MP3 files. Keep the two archives together.

Riftwarden Vaelira (68028) is the neutral, custom-dressed Eredar entrance NPC in Hellfire.
Her gossip creates a normal raid if needed and checks level, raid bindings and the 25-combatant cap.
There is no difficulty-choice gossip. Inside, the leader speaks to Marshal Auric Dawnward (68000)
at **(-250.98, 1074.22, 54.31)** to begin each assault:

| Assault | Enemies per wave | New enemy | Boss |
| --- | --- | --- | --- |
| 1 | 12 | Six existing Legion types | Wrath-Lord Drazkul (68001) |
| 2 | 15 | Legion Shivan Blade-Dancer (68035) | Infernus the Siege Breaker (68002) |
| 3 | 18 | Legion Eredar Riftcaller (68036) | Pit Commander Vorath (68003) |

Each assault has three waves followed by its boss. Wave 1 starts after five seconds; subsequent waves
arrive 60 seconds apart even if attackers remain. Clearing the current attackers accelerates the next
arrival to eight seconds without delaying an imminent wave. The boss waits until all three waves die.
Boss reinforcements add up to four enemies, capped at eight living adds. Both Assault and Wave stay visible.

### Drazkul: break his orders

Drazkul raises his first **Fel Command Banner** eight seconds into combat, then every 35 seconds.
The banner is passive NPC 68038, using creature display 901400 for the same native FelOrcBanner01 model
at scale 2. It appears 16-24 yards from Drazkul, at least 15 yards away.
Placement checks the battlefield boundary, elevation, player distance/LOS and existing ground warnings.
A living player must **right-click and finish its three-second work cast within 12 seconds**,
within normal NPC interaction range and LOS. There is no second menu selection. Movement or an
interrupted cast does not tear it down; the active banner and interaction checks run again on completion.
It remains passive and immune to player/NPC attacks. NPCBots cannot complete it, and GM mode must be off.
The matching CreatureModelData and CreatureDisplayInfo DBC rows are required on both server and client.
Pilots of the level-60 or level-70 raid Warframe can perform this interaction. Range and LOS use the
living chassis occupied in seat 0; only the vehicle casting restriction is bypassed, not the work cast.

Tearing it down cancels the next Cleave or Rend, reduces accumulated command pressure,
and exposes Drazkul to **25% extra damage for 10 seconds**. Failure adds two Fel Soldiers and two Felguards,
focuses Legion troops on the marked defender group for 15 seconds, and adds 15% boss damage (four-stack cap).
The next successful objective removes one pressure stack. One short announcement explains that the banner
calls reinforcements and tearing it down leaves Drazkul vulnerable; no countdown tutorial is broadcast.
Late, stale, duplicate, dead-player, GM-mode and out-of-range interactions cannot grant success.
Boss death, wipe and expedition reset remove the banner and temporary focus. Banners are not persisted.

### Ground warnings and player objectives

The former Legion seal health floors are removed. Bosses can die through normal damage regardless of
objective completion; an unavailable or missed objective cannot lock a commander at low health.
Objectives remain valuable through exposure windows, interrupting attacks, reducing Heat and preventing
reinforcements. Failed objectives still add command pressure. Existing GM `.die` testing bypasses damage
handling as before.

Bombardment begins six seconds into combat and repeats every 22 seconds, or 15 below 30% health.
Two six-yard danger circles lock onto current raid/defender positions, prioritizing a living human;
three appear below 30%. Move out before the explosion five seconds later. Vorath staggers impacts by
one second. Base damage is 8000 before encounter modifiers and mitigation. Ordinary soldiers receive a
4000 base cast, which their existing 50% reduction reduces to 2000 before boss pressure and further mitigation.
No spawned warning means no invisible hit. NPCBots recognize and avoid danger circles, while ordinary
soldiers need player protection.
Baiting circles away from the defender line preserves the expedition. Active objective circles are excluded.

Infernus creates a blue cooling circle; Vorath creates a purple sealing circle. One living player must
remain inside its 4.5-yard radius for **three continuous seconds**, within a 16-second window. Leaving,
dying, changing map/phase or entering GM mode interrupts progress. An occupied raid Warframe counts
using its chassis position, elevation and phase. Empty, destroyed or invalidly piloted Warframes do not
count; the pilot must still be a living player. NPCBots cannot channel these circles.
The player making progress receives green Renew visual pulses once per second, followed by a brighter
Flash Heal visual flash on success. These are cosmetic packets using existing native visual kits;
they do not apply a spell, change healing or replace the player's normal cast/channel. Leaving the circle
stops the pulses and cancels progress. Both cooling and sealing use the same feedback.
The next objective arrives 22 seconds after completion or expiry. Each success grants
the same 10-second exposure window. Cooling removes five Heat stacks; sealing delays reinforcements.
Failure adds 15% boss damage, and either three Heat stacks or an extra reinforcement wave.
Circle instructions, countdowns and seal tutorials are not sent as raid warnings or private chat messages.
Short encounter flavor messages signal vents opening and breaches forming, succeeding or failing.
All pending explosions, circles, channels and timers are cleared on death, true evade or expedition reset.

The central approach is (-248.52, 1185.80, 42.41); side approaches are (-307, 1145, 41.7) and
(-184, 1146, 41.6). Each wave is split evenly across them. Temporary side portals (68037) use the
Jaraxxus portal display 30039 and new visual-only spell **900201**, cloned from 66263 with its periodic
summon removed. Side attackers also retain arrival visual 19484. Stock ToC summon spells are not cast.
The Shivan slash (66378) scales from weapon damage rather than a level-80 fixed damage amount.

## Coalition and adventurers

**Defenders is 24 total:** six regular stair troops plus 18 fighting Portal Garrison NPCs at spawn IDs
9100100-9100117. Camp personnel at 9100118-9100135 remain passive at their original posts: portal attendants,
workers, camp medics, wounded troops and supply officers never fight, march, receive raid support or count
toward failure. Original work/sitting/sleeping poses are restored. Old save casualty bits for these camp
NPCs are ignored, and their old respawn delays are cleared once on instance load.
The marshal, entrance NPC, portals and optional adventurers do not count. Garrison troops engage incoming
attackers immediately; stair troops retain their nearby-target and line-of-sight checks.

After the battlefield clears, survivors form ranks around their current position. Downstairs and
platform troops form separately to avoid a formation crossing the stair drop. Ground and boundary
checks limit formation destinations; home positions, injuries and casualties remain unchanged.
After a boss dies, survivors return to the stair platform, sit and play eating/drinking animations.
Meals restore 10% maximum health every five seconds; drinking mages also restore 10% maximum mana.
Only living, seated, out-of-combat ordinary troops recover, and meals do not resurrect casualties. Beginning
the next assault or attacking clears the meal pose and its repeating timer. Losing one target never resets
the army. The final ambient camp restoration retains its original guard/worker/wounded poses.

Vindicator Seradus (68029) and Warlord Kargan Ironbound (68030) wait in reserve near the marshal.
During an active assault, the raid leader or an assistant may request one through a two-choice gossip
menu and a confirmation dialog, including while in combat. Only one may be called per assault, and each
adventurer can be used once per expedition attempt. The selection is saved before activation. Adventurers
cannot receive healing and depart when the assault ends or fails. A full expedition restart restores their
availability, but never refunds hard-mode eligibility for the saved raid.

Seradus uses **Reprieve** five seconds after recruitment and every 25 seconds thereafter: removes up to
three Gathering Heat stacks from Infernus (minimum one) and heals wounded ordinary defenders for 10% of
maximum health. Kargan's **Breaking Roar** follows the same schedule: living Legion attackers deal 25%
less damage for 10 seconds, while ordinary defenders take 20% less damage for eight seconds.

## Infernus and expedition supplies

Login recovery uses server-only area triggers 61000/61001: an expired saved instance relocates to the
raid's entrance; failed instance admission exits to neutral Hellfire graveyard 1041 at
(-249.765, 1023.32, 54.3254), directly below Vaelira. Raid zone 5100 is also linked to that graveyard.
These SQL records prevent fallback to the character's hearth bind (which may be on Quel'Danas).
No client area triggers are added, so normal entrance still requires Vaelira's confirmation gossip.
The existing scripted ghost-release destination beside Vaelira is unchanged.

Infernus replaces his Rain of Fire with **Gathering Heat**. It begins at one stack, gains one every 15
seconds (maximum 30), and pulses battlefield-wide fire every three seconds. Base pulse damage is
325 on the first Heat stack, plus 75 per additional stack, with a further 25% pulse damage increase.
The scripted damage is `(325 + 75 * (Heat - 1)) * 125 / 100` (406 on the first pulse),
before mitigation and encounter damage modifiers.
Infernus also has 50% more template health (HealthModifier 325 -> 487.5) and 10% more base damage
(DamageModifier 30 -> 33). The pulse hits living players,
owned NPCBots, defenders and the recruited adventurer; inactive reserve adventurers are excluded.
His stack aura and pulse have fire visuals. Seradus can reduce the stacks; the supplies can mitigate or
repair their damage. His stomp, reinforcements and eight-minute berserk remain.
All ordinary stair and combat-garrison defenders take **50% less damage from every damage source**
through their shared AI, including melee, spells and periodic damage. The previous special 90% reduction
for Pulse/Stomp is removed. Odd amounts round upward, so one damage cannot become immunity.
Players, NPCBots, optional adventurers and passive camp personnel do not inherit this modifier.
Stair and garrison battle mages cast rank-6 Fire Ward (27128) on themselves after engaging and every
35 seconds of active combat; their casting state can delay a ward until the current cast finishes.

### Planned level-60 version

Remake or provide separate level-60 versions of the encounter spells before adapting this raid.
The level-70 Scorching Pulse, heat ramp, support/healing values and rank-6 Fire Ward must not be copied
unchanged into the level-60/5-player version. Review damage, absorption, mana costs, spell levels,
cooldowns, defender durability and NPCBot behavior together, while preserving the level-70 raid's tuning.

Ordinary defenders have **15% more health than the previous installed version**: stair troops use
HealthModifier 8.625 (previously 7.5), and combat garrison uses 2.15625 (previously 1.875).
Two **Expedition Lightwells** use the clickable Holy Lightwell display 6671. The Aegis Lightwell stands at
(-226.51, 1101.00, 41.71), and the Mending Lightwell stands at (-276.06, 1099.13, 42.08). Their **four shared
charges last across all three assaults**, with a shared 20-second cooldown. A living raid member chooses
and confirms Aegis at the first Lightwell (40% damage reduction for 15 seconds), or Field Mending at the second
(4% maximum health every
two seconds for 12 seconds). All living ordinary defenders receive visible shield/healing effects;
fallen defenders and adventurers are excluded. Charges are saved before applying effects. The menu and
raid messages report remaining charges. These supplies do not forfeit hard mode.

Lightwell selection uses the same interaction distance as opening the menu, without tracing LOS from the
game object's origin. Activation works in combat and reports the number of affected defenders;
cooldown, exhausted charges and inactive assaults now give explicit feedback. Support auras are applied
directly to the entire living defender roster, with fixed durations and healing independent of the
clicker's spell modifiers. Each recipient also plays an activation visual. Spell.dbc entries 900204 and
900205 use AttributesEx2 `0x20000004` (cannot crit, ignore LOS) and range 13 (Anywhere, 50,000 yards);
the matching client data belongs in Patch-I.mpq. Duration indexes remain 8 (15s) and 29 (12s).

Calling neither adventurer preserves hard-mode eligibility. The HUD displays **Hard Mode: No adventurers
called** until one is requested. Ordinary defenders remain healable. There is no separate hard-mode
loot table or achievement in this prototype; this state is ready for future reward tuning.

## Failure, persistence and recovery

The assault fails when all 24 ordinary defenders die, or after five consecutive one-second checks with
no living player or owned NPCBot. Spirit of Redemption does not count. Last-defender loss takes precedence
over a same-update boss completion. No automatic new wave begins after failure.

The raid leader can confirm **Reform the expedition** at Marshal Auric Dawnward. This returns progress to
Assault 1 and restores defenders, adventurers and all four supply charges. Casualties are otherwise
preserved between waves and successful assaults. Previously killed bosses remain loot-ineligible for the
saved instance, including gold and kill rewards: new copies are marked before combat so core loot
creation is suppressed. Existing corpses remain lootable as originally generated. A persistent mask is
recorded on boss death, including simultaneous failure; relogging cannot refund it. Hard-mode loss is
also permanent for that save, even after recruiting an adventurer during a failed attempt.

V5 data stores loot history, irreversible assistance history, charges and pending failure restart in
addition to V4's adventurer usage, casualties and six stair defenders' current health. V2-V4 saves remain
readable; their DONE bosses populate the loot mask. Garrison survivor health still does not persist across
unloading; its death mask does. Passive health regeneration remains disabled.

Eight seconds after the final victory, the ambient portal scene returns: surviving garrison troops
walk home, missing/dead garrison personnel return and their original poses resume. They never return
between waves or successful assaults. A confirmed full restart also restores them. The six stair troops and used adventurers are excluded from restoration.

Return portals at (-161.38, 964.68, 54.30) and (-337.20, 961.90, 54.30), or marshal gossip, return players
to Vaelira outside combat and between assaults. Entrance is (-249, 1021, 54.32); external exit/ghost
destination is (-264.77, 964.45, 84.36) on map530. EasyRespawn now handles released players at the map901
entrance, with its configured health percentage. The instance no longer intercepts release or blocks
ghost resurrection. A total player-and-bot wipe recorded on player death still schedules assault failure
before entrance recovery can hide it. Dead players remaining inside are recovered after an assault ends.
Ordinary battle resurrection, core entry and raid-binding checks remain in force.

## Difficulty and loot

All enemies are immune to banish. All three bosses, felguards, doomguards, Shivans and Eredar riftcallers
are stun immune; soldiers, dreadcallers, netherhounds and imps remain stunnable.

The Dinklepack MCR settings for every rank on this map are **1.80 HP / 1.375 Damage / 1.375 SpellDamage**.
These are 1.5x health and 1.25x damage relative to the previous 1.20/1.10/1.10 profile. Neutral services,
coalition NPCs and NPCBots retain their existing exclusions. Positive per-entry MCR overrides take
precedence; none existed for these encounter entries at deployment preflight. Code fallback defaults
are still 1.20/1.10/1.10, so keep the active config with this private test build.

The provisional Karazhan equipment drops are replaced by **49 custom level-70 BoP epics**, including four
complete eight-piece armor families. Item-level 115-125 budgets come from installed Karazhan, Gruul and
Magtheridon references, retaining their weapon DPS, sockets, armor and durability. Demonline boots swap
Windshear Boots' 18 hit rating for 18 crit rating to support their healing role at the same budget.
Emberwatch Spellward adds a caster shield using Dragonheart Flameshield's budget, with 9 mana per 5 seconds
exchanged for 22 crit rating. Aegis of the Last Threshold remains the tank shield.
All new rewards use TBC disenchant table 67 and require Enchanting 300. Jewelry/trinkets have no durability,
matching native slot behavior. Reference items, existing inventories and badge rewards are unchanged.

Each boss awards three items from separate equal-chance groups. Vorath always awards one weapon/shield,
one armor piece and one of four unique-equipped trinkets. New item/display IDs are 901100-901148; custom spells are
901300-901307, and the four trinket icon IDs are 901116-901119. The exact item list, reference budgets,
drop groups and roles live in `apps/dark-portal-raid/loot_design.json`.

| Trinket | Static bonus | Effect |
| --- | --- | --- |
| Severed Chain of Command | 40 attack power | 10% damaging melee/ranged proc: 192 AP + 48 haste for 10s; 45s ICD |
| Heart of the Boundless Breach | 29 spell power | Three damaging spell crits discharge 550 Shadow; 2.5s charge ICD |
| Last Light of the Expedition | 26 spell power | Effective direct heal leaving an ally below 50%: 900 absorb/15s; 45s ICD |
| Bulwark's Dying Ember | 40 stamina | Use: 1800 absorb + 1100 armor for 10s; 120s cooldown |

Breach charges expire after 20 seconds and clear when unequipped. The discharge cannot crit or scale
with spell power. Last Light accepts NPCBots and ordinary friendly soldiers; overhealing does not consume
the cooldown. Absorbs use fixed amounts. The tank use shares the normal offensive/defensive trinket category.

Coalition damage still contributes to loot thresholds, but a player, controlled unit or NPCBot must damage
the boss. Existing saved loot/casualty/supply masks are preserved; restarting cannot farm already-killed bosses.
No alternate hard-mode loot table has been introduced.

## Sources and deployment

- `dark_portal_siege.cpp` and `DarkPortalSiege.h`: encounter, roster, save, gossip and AI changes.
- `data/sql/updates/pending_db_world/rev_20260928020000_dark_portal_champions_formations_zz_custom.sql`:
  new level70 templates/models, adventurer script binding and lore gossip.
- Earlier instance, ambient, boundary, tuning and combatant migrations remain prerequisites.
- `Custom_NPC/MapCreatureRates*`: existing map profile/friendly exclusions, unchanged here.
- Private asset and verification workspace: `D:\Codex_Workspace\DarkPortalChampions_20260927`.
- Large archive staging/rollback: `F:\Codex_Workspace\DarkPortalChampions_20260927`.

The October 8 rework is authorized for Dinklepack, the full/updates repack, ChromieCraft and both
full/updates clients. Apply the two pending migrations ending `dark_portal_raid_rework_zz_custom.sql`
and `dark_portal_custom_loot_zz_custom.sql`, then restart the built worldserver with the matching DBCs.
Server payload includes Item, ItemDisplayInfo, Spell and SpellIcon DBCs. The same owned rows are merged
into each client's Patch-I.mpq; unrelated records retain their original bytes. New native textures,
trinket icons and the isolated left-mail-shoulder model/skin alias belong in patch-ZB.mpq.
The 13 visible appearances reuse installed Hellfire Citadel meshes with newly painted 1024px atlases,
unchanged UV coordinates/geometry and exact native base alpha masks. Donor appearances remain intact.
Patch-ZC and configurations are preserved. Stop clients before replacement and restart for new DBCs.
Keep staging, backups, reports, dialogue exports and changelogs outside deployment roots.

## Verification

The current production-method harness exercises roster masks, V3/V4 migration, adventurer guards and
combat gossip, once-only use across wipes, healing rejection, wave escalation, formation positions,
attrition, boss/HUD progression, immunity selection, failure races and raid participation. It compiles
unchanged production methods against isolated core API doubles. SQL is applied twice to temporary
fixture tables with unrelated-row preservation checks. DBC records retain ordering and all unrelated
records/strings; MPQ preservation checks cover unrelated compressed members.

These checks and successful server startup do not substitute for gameplay. In a fresh saved instance,
check both adventurers in combat, one-per-assault denial, no healing, departure after success/wipe,
formation movement near walls and on stairs, all three waves in each assault, portal appearance,
24-defender counts, seated meal transitions, uniform 50% defender damage, ordinary healing, stun/banish behavior,
boss loot, and final ambient restoration.
Check 25-combatant admission, 26-combatant rejection, separate group copies, death/release and relogging.
Tuning for the intended raid duration still needs a level70 25-combatant run. Specifically check ordinary
(non-GM) banner clicks within 12 seconds, normal lethal damage without objectives, baited explosions,
soldier recovery between assaults, interrupted/completed cooling and sealing,
all four trinkets on players/NPCBots, disenchanting, repair bills, loot rolls and every equipped appearance.
Offline mesh previews omit runtime particles/animation and are not a substitute for client rendering.

The October 12 vehicle-objective refinement has 189 passing checks in
`apps/druid-feral/test_objectives.py`, compiling unchanged production methods against isolated API doubles.
These cover both chassis entries, normal players, banner cast flags and completion, continuous cooling
and sealing, interruption and expiry. Native in-game banner/soak interactions with occupied Warframes
remain a separate gameplay check.

The complete speaker/trigger dialogue export is `Dark_Portal_Voiceover_Script.md` in the private workspace.
The raid leader receives one stack of five Expedition Medical Supplies (item/spell 901401) when starting
the first assault. Each right-click instantly restores up to 20,000 health to each of the five living,
wounded combat soldiers with the lowest health percentage. Camp workers, adventurers, players and NPCBots
are excluded. No wounded soldiers means no consumption. Normal missing-health limits still apply.
There are five total uses for the entire saved raid; wipes, expedition restarts, splitting items and relogs
never refund spent uses. Supplies disappear when leaving and the current leader can reclaim only the
remaining uses on reentry or through the Marshal between assaults. Leadership transfers preserve the
shared budget and three-minute cooldown. Each successful use starts the native item cooldown, also stored
in the instance ledger so leaving, relogging or changing leader cannot bypass it. Failed uses cost nothing.
A full bag blocks the initial assault until one slot is freed. Using these supplies does
not count as adventurer assistance. V6 saves retain all V2-V5 fields and add the remaining-use ledger.
Install `2026_10_08_05_dark_portal_medical_supplies_zz_custom.sql`, matching Item/Spell DBC rows, and the
rebuilt worldserver together. Test five-use exhaustion, interrupted/reloaded raids, leader transfer,
stack splitting and the no-wounded-target case in-game as well as banner/circle mechanics above.

Append completed delivery to `G:\Codex_Workspace\Changelogs\From_The_Ashes_Running_Changelog.md`.
